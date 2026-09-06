import assert from "node:assert/strict";
import test from "node:test";

import { persistedHistoryToPiMessages, terminalModelError, toOpenAiMessages } from "./model-messages.js";

test("persisted Assistant history becomes valid PI messages", () => {
  const messages = persistedHistoryToPiMessages([
    { role: "user", content: "第一问" },
    { role: "assistant", content: "第一答" },
    { role: "tool", content: "历史工具结果不具备 call id" },
  ]);
  assert.equal(messages.length, 2);
  assert.deepEqual(messages[0], { role: "user", content: [{ type: "text", text: "第一问" }], timestamp: 0 });
  assert.equal(messages[1]?.role, "assistant");
  assert.deepEqual(messages[1]?.content, [{ type: "text", text: "第一答" }]);
});

test("terminal PI model errors fail the turn instead of reporting ok", () => {
  assert.equal(terminalModelError([{ role: "assistant", stopReason: "error", errorMessage: "MODEL_GATEWAY_502" }]), "MODEL_GATEWAY_502");
  assert.equal(terminalModelError([{ role: "assistant", stopReason: "stop" }]), undefined);
});

test("PI thinking and tool results become OpenAI-compatible messages", () => {
  const messages = toOpenAiMessages([
    { role: "user", content: "读取产品", timestamp: 1 },
    {
      role: "assistant",
      content: [
        { type: "thinking", thinking: "先查产品" },
        { type: "toolCall", id: "call-1", name: "list_offers", arguments: { page: 1 } },
      ],
      api: "openai-completions",
      provider: "openai",
      model: "assistant-gateway",
      usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
      stopReason: "toolUse",
      timestamp: 2,
    },
    {
      role: "toolResult",
      toolCallId: "call-1",
      toolName: "list_offers",
      content: [{ type: "text", text: "{\"total\":4}" }],
      isError: false,
      timestamp: 3,
    },
  ]);

  assert.deepEqual(messages, [
    { role: "user", content: "读取产品" },
    {
      role: "assistant",
      content: null,
      reasoning_content: "先查产品",
      tool_calls: [{ id: "call-1", type: "function", function: { name: "list_offers", arguments: "{\"page\":1}" } }],
    },
    { role: "tool", tool_call_id: "call-1", content: "{\"total\":4}" },
  ]);
  assert.equal(JSON.stringify(messages).includes('"type":"thinking"'), false);
});
