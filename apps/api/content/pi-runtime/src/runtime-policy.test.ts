import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

import { requiresConfirmation, safeActionEvent, visibleToolsFromServer } from "./runtime-policy.js";
import { safeTraceEvent } from "./trace-event.js";

test("server manifest is the only visibility and confirmation policy", () => {
  const tools = visibleToolsFromServer([
    { name: "read_offer", policy: { group: "read", requires_confirmation: false } },
    { name: "future_write", policy: { group: "content_create", requires_confirmation: true } },
    { name: "unknown_without_server_policy" },
  ]);
  assert.deepEqual(tools.map((tool) => tool.name), ["read_offer", "future_write"]);
  assert.equal(requiresConfirmation(tools[0]), false);
  assert.equal(requiresConfirmation(tools[1]), true);
});

test("read and candidate-memory tools execute without a write gate while content writes are gated", () => {
  const tools = visibleToolsFromServer([
    { name: "read_offer", policy: { group: "read", requires_confirmation: false } },
    { name: "propose_memory_candidate", policy: { group: "memory", requires_confirmation: false } },
    { name: "generate_image", policy: { group: "content_create", requires_confirmation: true } },
    { name: "publish_creation", policy: { group: "external", requires_confirmation: true, assistant_visible: false } },
  ]).filter((tool) => tool.policy?.assistant_visible !== false);
  assert.deepEqual(tools.map((tool) => tool.name), ["read_offer", "propose_memory_candidate", "generate_image"]);
  assert.equal(requiresConfirmation(tools[0]), false);
  assert.equal(requiresConfirmation(tools[1]), false);
  assert.equal(requiresConfirmation(tools[2]), true);
});

test("browser action event never carries tool arguments", () => {
  assert.deepEqual(safeActionEvent("future_write", "action-1"), {
    id: "action-1",
    tool_name: "future_write",
    summary: "准备执行 future_write",
  });
});

test("runtime source has no persistence or checkpoint dependency", async () => {
  const here = dirname(fileURLToPath(import.meta.url));
  const source = await readFile(resolve(here, "..", "src", "index.ts"), "utf8");
  assert.doesNotMatch(source, /sqlite|postgres|checkpoint|session(store|backend)/i);
  assert.match(source, /signal\.addEventListener\("abort", abortAgent/);
  assert.match(source, /agent\.abort\(\)/);
});

test("Node trace events expose only W3C trace id and allowlisted span fields", () => {
  assert.deepEqual(
    safeTraceEvent(
      "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
      { span: "pi.turn", component: "node-pi", status: "ok", duration_ms: 12.5, delegation: "secret", payload: { secret: true } },
    ),
    { trace_id: "4bf92f3577b34da6a3ce929d0e0e4736", span: "pi.turn", component: "node-pi", status: "ok", duration_ms: 12.5 },
  );
});
