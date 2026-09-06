import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { randomUUID } from "node:crypto";
import { Agent, type AgentTool } from "@earendil-works/pi-agent-core";
import { createAssistantMessageEventStream, type AssistantMessage, type AssistantMessageEvent, type AssistantMessageEventStream, type Context, type Model, type SimpleStreamOptions, type ToolCall } from "@earendil-works/pi-ai";
import { Type } from "typebox";
import { ScopedMcpClient, type DiscoveredTool } from "./mcp-client.js";
import { type RuntimeEvent, type RuntimeMessage, type TurnRequest } from "./contracts.js";
import { requiresConfirmation, safeActionEvent, visibleToolsFromServer } from "./runtime-policy.js";
import { emitTraceEvent } from "./trace-event.js";
import { persistedHistoryToPiMessages, terminalModelError, toOpenAiMessages } from "./model-messages.js";

const port = Number(process.env.PI_RUNTIME_PORT ?? 8787);
const mcpUrl = new URL(process.env.PI_MCP_URL ?? "http://api:8000/mcp");
const modelGatewayUrl = new URL(process.env.PI_MODEL_GATEWAY_URL ?? "http://api:8000/internal/assistant/model-stream");

function writeEvent(response: ServerResponse, event: RuntimeEvent): void {
  if (!response.writableEnded) response.write(`${JSON.stringify(event)}\n`);
}

async function readBody(request: IncomingMessage): Promise<TurnRequest> {
  let raw = "";
  for await (const chunk of request) raw += chunk;
  const parsed = JSON.parse(raw) as TurnRequest;
  if (!parsed.delegation || !Array.isArray(parsed.messages)) throw new Error("INVALID_PI_TURN_REQUEST");
  return parsed;
}

const model: Model<"openai-completions"> = {
  id: "assistant-gateway",
  name: "Assistant Python model gateway",
  api: "openai-completions",
  provider: "openai",
  baseUrl: modelGatewayUrl.toString(),
  reasoning: true,
  input: ["text"],
  cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
  contextWindow: 128_000,
  maxTokens: 8_192,
};

function toOpenAiTool(tool: DiscoveredTool): Record<string, unknown> {
  return {
    type: "function",
    function: {
      name: tool.name,
      description: tool.description ?? "",
      parameters: tool.inputSchema ?? { type: "object", properties: {} },
    },
  };
}

function createAssistantMessage(): AssistantMessage {
  return {
    role: "assistant",
    content: [],
    api: "openai-completions",
    provider: "openai",
    model: model.id,
    usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
    stopReason: "pending",
    timestamp: Date.now(),
  };
}

function streamFromGateway(context: Context, options: SimpleStreamOptions | undefined, delegation: string, traceparent: string | undefined, signal: AbortSignal, configId?: string, modelOverride?: string): AssistantMessageEventStream {
  const stream = createAssistantMessageEventStream();
  void (async () => {
    const message = createAssistantMessage();
    const textParts: string[] = [];
    const thinkingParts: string[] = [];
    const calls = new Map<number, { id: string; name: string; arguments: string }>();
    let textOpen = false;
    let thinkingOpen = false;
    const emit = (event: AssistantMessageEvent) => stream.push(event);
    try {
      const response = await fetch(modelGatewayUrl, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "x-assistant-delegation": delegation,
          ...(traceparent ? { traceparent } : {}),
        },
        body: JSON.stringify({
          messages: toOpenAiMessages(context.messages),
          tools: (context.tools ?? []).map((tool) => ({ type: "function", function: { name: tool.name, description: tool.description, parameters: tool.parameters } })),
          tool_choice: "auto",
          temperature: options?.temperature ?? 0.35,
          max_tokens: options?.maxTokens ?? model.maxTokens,
          config_id: configId,
          model_override: modelOverride,
        }),
        signal,
      });
      if (!response.ok || !response.body) throw new Error(`MODEL_GATEWAY_${response.status}`);
      emitTraceEvent(traceparent, {
        span: "model.selection",
        component: "node-pi",
        status: "ok",
        operation: "assistant.scene",
        model: modelOverride ?? "scene-default",
      });
      emit({ type: "start", partial: message });
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      const closeText = () => {
        if (textOpen) { message.content.push({ type: "text", text: textParts.join("") }); emit({ type: "text_end", contentIndex: message.content.length - 1, content: textParts.join(""), partial: message }); textOpen = false; }
      };
      const closeThinking = () => {
        if (thinkingOpen) { message.content.push({ type: "thinking", thinking: thinkingParts.join("") }); emit({ type: "thinking_end", contentIndex: message.content.length - 1, content: thinkingParts.join(""), partial: message }); thinkingOpen = false; }
      };
      const handle = (event: Record<string, unknown>) => {
        if (event.type === "text" && typeof event.text === "string") {
          closeThinking();
          if (!textOpen) { textOpen = true; emit({ type: "text_start", contentIndex: message.content.length, partial: message }); }
          textParts.push(event.text); emit({ type: "text_delta", contentIndex: message.content.length, delta: event.text, partial: message }); return;
        }
        if (event.type === "thinking" && typeof event.text === "string") {
          closeText();
          if (!thinkingOpen) { thinkingOpen = true; emit({ type: "thinking_start", contentIndex: message.content.length, partial: message }); }
          thinkingParts.push(event.text); emit({ type: "thinking_delta", contentIndex: message.content.length, delta: event.text, partial: message }); return;
        }
        if (event.type === "tool_call") {
          const index = Number(event.index ?? 0);
          const call = calls.get(index) ?? { id: String(event.id ?? randomUUID()), name: String(event.name ?? ""), arguments: "" };
          if (event.id) call.id = String(event.id);
          if (event.name) call.name = String(event.name);
          call.arguments += String(event.arguments ?? ""); calls.set(index, call); return;
        }
        if (event.type === "usage" && event.usage && typeof event.usage === "object") {
          const usage = event.usage as Record<string, number>;
          message.usage = { input: usage.input_tokens ?? usage.prompt_tokens ?? 0, output: usage.output_tokens ?? usage.completion_tokens ?? 0, cacheRead: 0, cacheWrite: 0, totalTokens: (usage.input_tokens ?? usage.prompt_tokens ?? 0) + (usage.output_tokens ?? usage.completion_tokens ?? 0), cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } };
        }
        if (event.type === "stop") message.rawStopReason = String(event.reason ?? "stop");
        if (event.type === "error") throw new Error(String(event.message ?? "MODEL_GATEWAY_ERROR"));
      };
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += value;
        let newline = buffer.indexOf("\n");
        while (newline >= 0) { const line = buffer.slice(0, newline).trim(); buffer = buffer.slice(newline + 1); if (line) handle(JSON.parse(line) as Record<string, unknown>); newline = buffer.indexOf("\n"); }
      }
      closeThinking(); closeText();
      for (const call of calls.values()) {
        let args: Record<string, unknown> = {};
        try { args = JSON.parse(call.arguments || "{}"); } catch { throw new Error("MODEL_TOOL_ARGUMENTS_INVALID"); }
        const toolCall: ToolCall = { type: "toolCall", id: call.id, name: call.name, arguments: args };
        message.content.push(toolCall); emit({ type: "toolcall_end", contentIndex: message.content.length - 1, toolCall, partial: message });
      }
      message.stopReason = calls.size ? "toolUse" : "stop";
      emit({ type: "done", reason: message.stopReason, message }); stream.end(message);
    } catch (error) {
      message.stopReason = signal.aborted ? "aborted" : "error";
      const errorCode = error instanceof Error
        ? (error.message.match(/[A-Z][A-Z0-9_]{2,}/)?.[0] ?? error.name)
        : "PI_RUNTIME_ERROR";
      message.errorMessage = errorCode.slice(0, 120);
      console.warn(JSON.stringify({ event: "pi.model.gateway.error", code: message.errorMessage }));
      emit({ type: "error", reason: message.stopReason, error: message }); stream.end(message);
    }
  })();
  return stream;
}

function runtimeTools(
  discovered: DiscoveredTool[],
  mcp: ScopedMcpClient,
  response: ServerResponse,
  requestSignal: AbortSignal,
  traceparent?: string,
): AgentTool[] {
  return discovered.map((tool) => {
    const write = requiresConfirmation(tool);
    return {
      name: tool.name,
      label: tool.name,
      description: tool.description ?? "",
      parameters: (tool.inputSchema ?? Type.Object({})) as never,
      execute: async (callId: string, args: Record<string, unknown>, toolSignal?: AbortSignal, onUpdate?: (update: unknown) => void) => {
        if (write) throw new Error("ACTION_REQUIRES_CONFIRMATION");
        if (requestSignal.aborted || toolSignal?.aborted) throw new DOMException("Assistant turn aborted", "AbortError");
        writeEvent(response, { type: "tool_start", name: tool.name, id: callId });
        const result = await mcp.callTool(
          tool.name,
          args,
          traceparent,
          toolSignal ?? requestSignal,
          (progress) => onUpdate?.({ content: [], details: { progress } }),
        );
        if (requestSignal.aborted || toolSignal?.aborted) throw new DOMException("Assistant turn aborted", "AbortError");
        writeEvent(response, { type: "tool_end", name: tool.name, id: callId, result });
        return { content: [{ type: "text", text: JSON.stringify(result) }], details: result };
      },
    } as AgentTool;
  });
}

async function streamTurn(request: TurnRequest, response: ServerResponse, signal: AbortSignal): Promise<void> {
  const turnStarted = performance.now();
  emitTraceEvent(request.traceparent, { span: "pi.turn", component: "node-pi", status: "started" });
  const mcp = new ScopedMcpClient(mcpUrl, request.delegation, request.traceparent);
  try {
    await mcp.connect();
    const discovered = visibleToolsFromServer(await mcp.listTools());
  let pendingAction = false;
  const tools = runtimeTools(discovered, mcp, response, signal, request.traceparent);
  const systemMessage = request.messages.find((item) => item.role === "system");
  const history = request.messages.filter((item) => item.role !== "system");
  // ``prompt`` appends the current user turn. Do not seed it twice in the
  // stateless Agent context or providers will see duplicate user messages.
  const currentUserIndex = [...history].reverse().findIndex((item) => item.role === "user");
  const priorMessages = currentUserIndex < 0 ? history : history.slice(0, history.length - currentUserIndex - 1);
  const agent = new Agent({
    initialState: {
      systemPrompt: `${String(systemMessage?.content ?? "你是企业内容助手。")}
写操作必须先展示结构化计划并等待管理员确认；不得声称已执行未确认的写入。`,
      model,
      thinkingLevel: "medium",
      tools,
      messages: persistedHistoryToPiMessages(priorMessages),
    },
    streamFn: (activeModel, context, options) => streamFromGateway(context, options, request.delegation, request.traceparent, signal, request.config_id, request.model_override),
    beforeToolCall: async ({ toolCall }, agentSignal) => {
      if (signal.aborted || agentSignal?.aborted) throw new DOMException("Assistant turn aborted", "AbortError");
      const policy = discovered.find((item) => item.name === toolCall.name)?.policy;
      if (policy?.requires_confirmation) {
        pendingAction = true;
        writeEvent(response, { type: "action_required", action: { ...safeActionEvent(toolCall.name, randomUUID()), args: toolCall.arguments } });
        return { block: true, reason: "action_required" };
      }
      return undefined;
    },
    afterToolCall: async ({ toolCall }) => {
      if (pendingAction && discovered.find((item) => item.name === toolCall.name)?.policy?.requires_confirmation) return { terminate: true };
      return undefined;
    },
  });
  agent.subscribe((event) => {
    if (event.type === "message_update") {
      const update = event.assistantMessageEvent;
      if (update.type === "text_delta") writeEvent(response, { type: "text", text: update.delta });
      else if (update.type === "thinking_delta") writeEvent(response, { type: "thinking", text: update.delta });
    }
  });
    try {
    const abortAgent = () => agent.abort();
    signal.addEventListener("abort", abortAgent, { once: true });
    try {
      await agent.prompt(String(history.at(-1)?.content ?? ""));
      const modelError = terminalModelError(agent.state.messages);
      if (modelError) throw new Error(modelError);
    } finally {
      signal.removeEventListener("abort", abortAgent);
    }
    } finally {
      await mcp.close();
    }
    emitTraceEvent(request.traceparent, { span: "pi.turn", component: "node-pi", status: signal.aborted ? "aborted" : "ok", duration_ms: performance.now() - turnStarted });
  } catch (error) {
    emitTraceEvent(request.traceparent, { span: "pi.turn", component: "node-pi", status: "error", duration_ms: performance.now() - turnStarted, error_code: error instanceof Error ? error.name : "Error" });
    throw error;
  }
}

const server = createServer(async (request, response) => {
  if (request.method === "GET" && request.url === "/health") {
    response.writeHead(200, { "content-type": "application/json" });
    response.end(JSON.stringify({ ok: true, runtime: "pi", stateful: false, version: "0.83.0" }));
    return;
  }
  if (request.method !== "POST" || request.url !== "/internal/turn/stream") { response.writeHead(404).end(); return; }
  const authorization = request.headers.authorization;
  const controller = new AbortController();
  // IncomingMessage "close" also fires after a normally-consumed request body
  // on current Node versions. Abort only when the response connection closes
  // before the turn has completed.
  response.on("close", () => {
    if (!response.writableEnded) controller.abort();
  });
  try {
    const turn = await readBody(request);
    if (!authorization || authorization !== `Bearer ${turn.delegation}`) throw new Error("PI_DELEGATION_HEADER_MISMATCH");
    response.writeHead(200, { "content-type": "application/x-ndjson", "cache-control": "no-cache", connection: "keep-alive" });
    await streamTurn(turn, response, controller.signal);
    if (!controller.signal.aborted) writeEvent(response, { type: "stop", reason: "complete" });
  } catch (error) {
    if (!response.headersSent) response.writeHead(401, { "content-type": "application/x-ndjson" });
    writeEvent(response, { type: "error", code: "PI_RUNTIME_FAILURE", message: error instanceof Error ? error.message.slice(0, 240) : "PI runtime failure" });
  } finally { response.end(); }
});

server.listen(port, "0.0.0.0", () => console.log(`PI runtime listening on ${port}`));
