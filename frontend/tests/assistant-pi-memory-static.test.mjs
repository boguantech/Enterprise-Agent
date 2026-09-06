import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("Assistant confirmation, cancellation and Memory governance reuse existing clients", () => {
  const page = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");
  const api = read("frontend/src/lib/api/assistant.ts");

  assert.match(page, /assistantApi\.confirmAction/);
  assert.match(page, /assistantApi\.cancelAction/);
  assert.match(page, /pendingActions\(item\)/);
  assert.match(page, /确认执行/);
  assert.match(page, /取消/);
  assert.match(page, /assistantApi\.acceptMemory/);
  assert.match(page, /assistantApi\.rejectMemory/);
  assert.match(page, /assistantApi\.updateMemory/);
  assert.match(page, /assistantApi\.deleteMemory/);
  assert.match(api, /contentApi\.post<AssistantActionResponse>/);
  assert.doesNotMatch(api, /\bfetch\s*\(/);
  assert.doesNotMatch(api, /assistant_memories/);
});

test("Assistant browser projection does not type server-only action arguments or traces", () => {
  const api = read("frontend/src/lib/api/assistant.ts");
  const page = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");
  const pendingAction = api.match(/export interface AssistantPendingAction \{([\s\S]*?)\n\}/)?.[1] || "";
  assert.doesNotMatch(pendingAction, /\bargs\??:/);
  assert.doesNotMatch(pendingAction, /traceparent/);
  assert.match(page, /if \(item\.role === "tool"\) return false/);
});

test("Assistant and Settings keep current routes and scoped MCP management", () => {
  const api = read("frontend/src/lib/api/assistant.ts");
  const settings = read("frontend/src/app/(dashboard)/settings/page.tsx");
  const settingsApi = read("frontend/src/lib/api/settings.ts");

  assert.match(api, /\/api\/v1\/assistant\/threads/);
  assert.match(settings, /assistant/);
  assert.match(settings, /tool_profiles/);
  assert.match(settings, /workspace_id/);
  assert.match(settingsApi, /\/api\/v1\/settings\/mcp-tokens/);
  assert.doesNotMatch(settings, /localStorage[^\n]*mock/i);
});

test("Assistant SSE starts a W3C trace in the shared stream request helper", () => {
  const stream = read("frontend/src/lib/request/stream.ts");
  assert.match(stream, /crypto\.getRandomValues/);
  assert.match(stream, /traceparent:\s*newTraceparent\(\)/);
  assert.match(stream, /`00-\$\{hex\(traceId\)\}-\$\{hex\(spanId\)\}-01`/);
});
