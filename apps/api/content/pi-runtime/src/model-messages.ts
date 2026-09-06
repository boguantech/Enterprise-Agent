import type { Message } from "@earendil-works/pi-ai";

import type { RuntimeMessage } from "./contracts.js";

type OpenAiMessage = Record<string, unknown>;

const emptyUsage = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } };

function textContent(content: unknown): string {
  if (typeof content === "string") return content;
  if (!Array.isArray(content)) return String(content ?? "");
  return content
    .filter((block): block is { type: "text"; text: string } => Boolean(block && typeof block === "object" && (block as { type?: string }).type === "text"))
    .map((block) => block.text)
    .join("\n");
}

/** Convert PI's internal message blocks at the existing Python gateway seam. */
export function toOpenAiMessages(messages: Message[]): OpenAiMessage[] {
  return messages.map((message) => {
    if (message.role === "user") return { role: "user", content: textContent(message.content) };
    if (message.role === "toolResult") {
      return { role: "tool", tool_call_id: message.toolCallId, content: textContent(message.content) };
    }
    const text = message.content.filter((block) => block.type === "text").map((block) => block.text).join("");
    const thinking = message.content.filter((block) => block.type === "thinking").map((block) => block.thinking).join("\n");
    const calls = message.content.filter((block) => block.type === "toolCall");
    return {
      role: "assistant",
      content: text || null,
      ...(thinking ? { reasoning_content: thinking } : {}),
      ...(calls.length ? {
        tool_calls: calls.map((call) => ({
          id: call.id,
          type: "function",
          function: { name: call.name, arguments: JSON.stringify(call.arguments ?? {}) },
        })),
      } : {}),
    };
  });
}

/** Rehydrate persisted text history into the PI Core message contract. */
export function persistedHistoryToPiMessages(messages: RuntimeMessage[]): Message[] {
  return messages.flatMap((message): Message[] => {
    const text = textContent(message.content);
    if (!text || message.role === "system" || message.role === "tool") return [];
    if (message.role === "user") return [{ role: "user", content: [{ type: "text", text }], timestamp: 0 }];
    return [{
      role: "assistant",
      content: [{ type: "text", text }],
      api: "openai-completions",
      provider: "openai",
      model: "assistant-gateway",
      usage: emptyUsage,
      stopReason: "stop",
      timestamp: 0,
    }];
  });
}

export function terminalModelError(messages: Array<{ role?: string; stopReason?: string; errorMessage?: string }>): string | undefined {
  const lastAssistant = [...messages].reverse().find((message) => message.role === "assistant");
  return lastAssistant?.stopReason === "error" ? (lastAssistant.errorMessage || "PI model gateway failed") : undefined;
}
