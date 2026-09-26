import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");
const exists = (relativePath) => fs.existsSync(path.join(repoRoot, relativePath));

const pageFiles = [
  "frontend/src/app/(dashboard)/content/kols/page.tsx",
  "frontend/src/app/(dashboard)/content/reports/page.tsx",
  "frontend/src/app/(dashboard)/content/assistant/page.tsx",
  "frontend/src/app/(dashboard)/content/proposals/page.tsx",
];

test("Content four-page implementation files and admin guard exist", () => {
  for (const file of pageFiles) {
    assert.equal(exists(file), true, `${file} should exist`);
  }

  const contentLayout = read("frontend/src/app/(dashboard)/content/layout.tsx");
  const contentLayoutClient = read("frontend/src/app/(dashboard)/content/content-admin-layout-client.tsx");
  assert.match(contentLayout, /ContentAdminLayoutClient/, "content layout should delegate its client-side access state");
  assert.match(contentLayoutClient, /authApi\.me/, "content access should derive from authApi.me");
  assert.match(contentLayoutClient, /content_access_enabled/, "content access should use the canonical domain-aware enablement field");
  assert.match(contentLayoutClient, /无权限|没有权限/, "content access should render a stable denied state");

  const dashboardLayout = read("frontend/src/app/(dashboard)/layout.tsx");
  assert.match(dashboardLayout, /isAdmin/, "dashboard layout should track admin status");
  assert.match(dashboardLayout, /Content 内容生产域/, "dashboard layout should still define the Content group");
});

test("Content four pages use real API helpers and no inline mock or fetch", () => {
  for (const file of pageFiles) {
    const source = read(file);
    assert.doesNotMatch(source, /\bmock[A-Z_]|mock_[a-z0-9_]+|setTimeout\s*\(/, `${file} must not keep mock data or simulated async`);
    assert.doesNotMatch(source, /\bfetch\s*\(/, `${file} must not use inline fetch`);
    assert.match(source, /useSWR|assistantApi\.streamMessage/, `${file} should read through SWR or the controlled assistant stream helper`);
    assert.doesNotMatch(source, /\/api\/v1\/content\//, `${file} must not call future /api/v1/content paths`);
  }
});

test("KOL page and helper align with real KOL backend contract", () => {
  const page = read("frontend/src/app/(dashboard)/content/kols/page.tsx");
  const api = read("frontend/src/lib/api/kols.ts");

  assert.match(page, /kolsApi\.listProfiles/, "KOL page should list real KOL profiles");
  assert.match(page, /kolsApi\.listRelations/, "KOL page should list real workspace-KOL relations");
  assert.match(page, /createProfile|updateProfile|deleteProfile/, "KOL page should expose profile mutations");
  assert.match(page, /createRelation|updateRelation|deleteRelation/, "KOL page should expose relation mutations");
  assert.match(api, /active_only/, "KOL helper should send active_only to backend");
  assert.doesNotMatch(api, /is_active\?: boolean \| null;\s*page/, "KOL list params should not expose stale is_active query name");
});

test("Reports page uses prediction-vs-actual with date and platform filters", () => {
  const page = read("frontend/src/app/(dashboard)/content/reports/page.tsx");
  const api = read("frontend/src/lib/api/reports.ts");

  assert.match(api, /prediction-vs-actual/, "reports helper should call prediction-vs-actual");
  assert.match(page, /reportsApi\.predictionVsActual/, "reports page should use reports API helper");
  assert.match(page, /startDate/, "reports page should expose start date state");
  assert.match(page, /endDate/, "reports page should expose end date state");
  assert.match(page, /platform/, "reports page should expose platform filtering");
});

test("Assistant page uses controlled POST SSE helper and memory/thread APIs", () => {
  const page = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");
  const api = read("frontend/src/lib/api/assistant.ts");
  const stream = read("frontend/src/lib/request/stream.ts");

  assert.match(stream, /ReadableStream/, "stream helper should use ReadableStream");
  assert.match(stream, /credentials:\s*["']include["']/, "stream helper should reuse the HttpOnly Cookie session");
  assert.doesNotMatch(stream, /content_token|Authorization\s*:/, "stream helper must not forward browser bearer tokens");
  assert.match(api, /contentApiStream/, "assistant API should use controlled stream helper");
  assert.match(page, /assistantApi\.listRoles/, "assistant page should list roles");
  assert.match(page, /assistantApi\.createThread/, "assistant page should create threads");
  assert.match(page, /assistantApi\.streamMessage/, "assistant page should stream replies");
  assert.match(page, /eventName === "answer_done"/, "assistant page should unlock follow-up on answer_done, not wait for the stream tail");
  assert.match(page, /isAnswerDone/, "assistant local stream bubble should track whether the visible answer has finished");
  assert.match(page, /setSending\(false\)/, "assistant send button should be released as soon as answer_done arrives");
  assert.doesNotMatch(page, /disabled=\{Boolean\(assistantUnavailableReason\) \|\| streaming \|\| !message\.trim\(\)\}/, "assistant send button must not stay disabled until backend done");
  assert.match(page, /StreamThinkingPanel/, "assistant should render the shared compact thinking panel");
  assert.match(page, /thinking\?: string;/, "assistant thinking state should be one accumulated string");
  assert.doesNotMatch(page, /thinking\?: string\[\]/, "assistant thinking state must not be chunk arrays");
  assert.match(page, /appendThinkingText/, "assistant should reuse the shared thinking text accumulator");
  assert.doesNotMatch(page, /thinking:\s*\[\.\.\.\(item\.thinking \?\? \[\]\), data\]/, "assistant must not render thinking chunks as separate list items");
  assert.match(page, /eventName === "answer_done"[\s\S]*thinking:\s*""/, "assistant should remove thinking when visible answer is complete");
  assert.match(page, /eventName === "error"[\s\S]*thinking:\s*""/, "assistant should remove thinking after stream errors");
  assert.match(page, /tool_end/, "assistant should keep rendering tool completion hints from the stream");
  assert.match(page, /memory_candidate/, "assistant should keep handling background memory candidates");
  assert.match(page, /acceptMemory|rejectMemory|updateMemory/, "assistant page should manage memories");
  assert.match(page, /aria-label="接受记忆"/, "assistant memory accept action should be accessible and stable for browser replay");
  assert.match(page, /aria-label="拒绝记忆"/, "assistant memory reject action should be accessible and stable for browser replay");
  assert.match(page, /aria-label="编辑记忆"/, "assistant memory edit action should be accessible and stable for browser replay");
  assert.match(page, /assistantUnavailableReason/, "assistant page should compute a real unavailable reason");
  assert.match(page, /rolesError/, "assistant unavailable state should include role loading failures");
  assert.match(page, /disabled=\{Boolean\(assistantUnavailableReason\) \|\| sending \|\| !message\.trim\(\)\}/, "assistant send button should be disabled while required context is unavailable");
});

test("Assistant page keeps organization tools inside a collapsible session rail", () => {
  const page = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");

  assert.doesNotMatch(page, /lg:grid-cols-\[280px_minmax\(0,1fr\)_320px\]/, "assistant page must not keep the old three-column layout");
  assert.match(page, /sessionRailOpen/, "assistant page should expose a collapsible session rail state");
  assert.match(page, /railPanel/, "assistant page should switch the rail between sessions and organization panels");
  assert.match(page, /railPanel === "thread-actions"/, "thread organization should render inside the session rail");
  assert.match(page, /railPanel === "memories"/, "memory organization should render inside the session rail");
  assert.match(page, /返回会话列表/, "organization panels should offer a return path to the conversation list");
  assert.doesNotMatch(page, /<aside className="order-3 space-y-4">/, "assistant organization tools must not occupy a standalone right column");
});

test("Knowledge page can ask KB-QA through the streaming runtime", () => {
  const page = read("frontend/src/app/(dashboard)/content/knowledge/page.tsx");
  const api = read("frontend/src/lib/api/apps.ts");
  const service = read("apps/api/content/app/application/kb_qa_service.py");

  assert.match(api, /contentApiStream/, "apps API should reuse the shared Content stream helper");
  assert.match(api, /streamKbQa/, "apps API should expose KB-QA streaming helper");
  assert.match(api, /\/api\/v1\/apps\/kb-qa\/ask\/stream/, "KB-QA stream helper should call the documented stream endpoint");
  assert.doesNotMatch(page, /qaUseStream|setQaUseStream|流式回答/, "knowledge page should not expose a stream-mode toggle");
  assert.match(page, /appsApi\.streamKbQa/, "knowledge page should submit questions through appsApi.streamKbQa by default");
  assert.doesNotMatch(page, /appsApi\.askKbQa\(payload\)/, "knowledge page should not downgrade question answering to final JSON mode");
  assert.match(service, /event: answer_token/, "KB-QA stream service should emit answer_token chunks before the final result");
  assert.match(page, /qaStreamingAnswer/, "knowledge page should keep an incremental streaming answer buffer");
  assert.match(page, /StreamThinkingPanel/, "knowledge page should reuse the shared compact thinking panel");
  assert.match(page, /qaThinking/, "knowledge page should keep a thinking buffer for KB-QA");
  assert.match(page, /eventName === "thinking"/, "knowledge page should append KB-QA thinking chunks");
  assert.match(page, /eventName === "thinking_done"/, "knowledge page should collapse KB-QA thinking after thinking_done");
  assert.match(page, /appendThinkingText/, "knowledge page should reuse the shared thinking text accumulator");
  assert.match(page, /text=\{qaThinking\}/, "knowledge page should pass one thinking string to the panel");
  assert.match(page, /eventName === "result"[\s\S]*setQaThinking\(""\)/, "knowledge page should remove thinking after the final answer result");
  assert.match(page, /eventName === "error"[\s\S]*setQaThinking\(""\)/, "knowledge page should remove thinking after stream errors");
  assert.match(page, /eventName === "answer_token"/, "knowledge page should append answer_token events as they arrive");
  assert.match(page, /setQaStreamingAnswer\(\(current\) => current \+ chunk\)/, "knowledge page should render stream chunks incrementally");
});

test("Offer creation wizard uses the real offer knowledge stream", () => {
  const page = read("frontend/src/app/(dashboard)/content/offers/page.tsx");
  const api = read("frontend/src/lib/api/offers.ts");

  assert.match(api, /contentApiStream/, "offers API should reuse the shared Content stream helper");
  assert.match(api, /streamInferOfferKnowledge/, "offers API should expose the stream inference helper");
  assert.match(api, /\/api\/v1\/ai\/infer-offer-knowledge-stream/, "offer inference stream should call the real backend endpoint");
  assert.match(page, /offersApi\.streamInferOfferKnowledge/, "offer creation should stream knowledge inference");
  assert.doesNotMatch(page, /offersApi\.inferOfferKnowledge\(/, "offer creation should not use the one-shot inference endpoint");
  assert.doesNotMatch(page, /StreamThinkingPanel|inferThinking|eventName === "thinking"/, "offer creation must not expose provider thinking logs");
  assert.match(page, /正在整理商品信息并生成知识建议/, "offer creation should show business progress while inference runs");
  assert.match(page, /eventName === "result"/, "offer creation should materialize final suggestions from the stream result");
  assert.match(page, /eventName === "error"[\s\S]*已阻断创建/, "offer inference should fail closed with business copy");
});

test("Proposals page is a documented retirement page, not local Proposal CRUD", () => {
  const page = read("frontend/src/app/(dashboard)/content/proposals/page.tsx");
  const apiDir = fs.readdirSync(path.join(repoRoot, "frontend/src/lib/api")).join("\n");

  assert.doesNotMatch(apiDir, /^proposals\.ts$/m, "must not create proposals helper");
  assert.doesNotMatch(page, /useState<ProposalItem|handleCreateSubmit|handleApprove|UploadCloud/, "proposals page should not keep local CRUD");
  assert.match(page, /\/content/, "proposals retirement page should link to content workspace");
  assert.match(page, /Creation review batch|最终产物审核|退场|旧口径/, "proposals page should explain the retirement/conflict");
});

test("Documentation records this page wiring conflict and verification gap", () => {
  const apiDoc = read("docs/Content/07-API契约.md");
  const handover = read("docs/Content/00-AGENT-HANDOVER.md");
  const acceptance = read("docs/playbook/browser-click-acceptance.md");

  assert.match(apiDoc, /\/api\/v1\/\*/);
  assert.match(handover, /Content 主链/);
  assert.match(handover, /proposals/);
  assert.match(acceptance, /Content 四页真实接线验收/);
  assert.match(acceptance, /compose 文件/);
  assert.match(handover, /contentApi/);
  assert.match(apiDoc, /OpenAPI/);
  assert.match(acceptance, /KB-QA/);
});
