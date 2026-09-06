import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

const contentMainChainPages = [
  "frontend/src/app/(dashboard)/content/offers/page.tsx",
  "frontend/src/app/(dashboard)/content/offers/[id]/page.tsx",
  "frontend/src/app/(dashboard)/content/knowledge/page.tsx",
  "frontend/src/app/(dashboard)/content/assistant/page.tsx",
  "frontend/src/app/(dashboard)/content/brands/page.tsx",
  "frontend/src/app/(dashboard)/content/topic/page.tsx",
  "frontend/src/app/(dashboard)/content/article/page.tsx",
  "frontend/src/app/(dashboard)/content/script/page.tsx",
  "frontend/src/app/(dashboard)/content/image/page.tsx",
  "frontend/src/app/(dashboard)/content/reports/page.tsx",
  "frontend/src/app/(dashboard)/content/proposals/page.tsx",
  "frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx",
];

test("content main chain keeps inline mock and demo-id data out of shipped pages", () => {
  const forbidden = [
    /mockOffers/,
    /mockKnowledge/,
    /mockAssets/,
    /mockGenerated/,
    /Mock Data/,
    /Mock 数据兜底/,
    /模拟成功/,
    /offer_1/,
    /泽山生态/,
  ];

  for (const pagePath of contentMainChainPages) {
    const source = read(pagePath);
    for (const pattern of forbidden) {
      assert.doesNotMatch(source, pattern, `${pagePath} must not contain ${pattern}`);
    }
  }
});

test("offer detail page reuses existing content APIs for context, assets, brandkit, and strategy units", () => {
  const source = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");

  assert.match(source, /offersApi\.context/, "offer detail must use the existing context endpoint");
  assert.match(source, /offersApi\.coverageReview/, "offer detail must use the existing coverage review endpoint");
  assert.match(source, /assetsApi\.search|assetsApi\.list/, "offer assets must read real assets");
  assert.match(source, /assetsApi\.upload/, "offer assets tab must upload through the real assets API");
  assert.match(source, /assetThumbnailUrl/, "image assets must use the real thumbnail endpoint");
  assert.match(source, /brandsApi\./, "brandkit tab must reuse the existing brandkit API");
  assert.match(source, /strategyUnitsApi\.list/, "strategy tab must reuse the existing strategy unit API");
});

test("knowledge and assistant are split into separate real API backed routes", () => {
  const layout = read("frontend/src/app/(dashboard)/layout.tsx");
  const knowledge = read("frontend/src/app/(dashboard)/content/knowledge/page.tsx");
  const assistant = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");

  assert.match(layout, /name:\s*"知识库", href:\s*"\/content\/knowledge"/, "sidebar must expose knowledge as its own route");
  assert.match(layout, /name:\s*"AI助手", href:\s*"\/content\/assistant"/, "sidebar must expose assistant as its own route");
  assert.match(layout, /strategy-simulations/, "strategy simulation entry must remain in the content sidebar");
  assert.match(knowledge, /offersApi\.list/, "knowledge page must read real offers");
  assert.match(knowledge, /knowledgeApi\.list/, "knowledge page must read real knowledge items");
  assert.match(knowledge, /knowledgeApi\.create|knowledgeApi\.batchUpsert/, "knowledge page writes must use the real knowledge API");
  assert.match(assistant, /assistantApi\.listRoles/, "assistant page must read real roles");
  assert.match(assistant, /assistantApi\.streamMessage/, "assistant page must use the real streaming chat endpoint");
  assert.match(assistant, /assistantApi\.listMemories/, "assistant page must read real memories");
});

test("assistant stream exposes cancel and rejects stale generations", () => {
  const assistant = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");

  assert.match(assistant, /new AbortController\(\)/, "each Assistant stream must be abortable");
  assert.match(
    assistant,
    /const controller = new AbortController\(\);[\s\S]*?await createThread\(\)/,
    "a new-thread preflight must install its controller before awaiting thread creation",
  );
  assert.match(assistant, /streamControllerRef\.current\?\.abort\(\)/, "stop and teardown must abort the active stream");
  assert.match(assistant, /streamGenerationRef/, "Assistant must track the active stream generation");
  assert.match(assistant, /signal:\s*controller\.signal/, "the active AbortSignal must reach the shared stream helper");
  assert.match(assistant, /停止生成/, "the UI must expose a user-visible stop action while streaming");
  assert.match(
    assistant,
    /streamGenerationRef\.current\s*!==\s*generation/,
    "old stream callbacks must reject stale generation updates",
  );
  assert.match(
    assistant,
    /catch\s*\([^)]*\)\s*\{[\s\S]*?if\s*\(!isCurrentGeneration\(\)\)\s*return/,
    "an old stream rejection must not publish an error into the current generation",
  );
  assert.match(
    assistant,
    /finally\s*\{[\s\S]*?if\s*\(!isCurrentGeneration\(\)\)\s*return/,
    "an old stream finally block must not clear the current generation state",
  );
});

test("Content list paging uses server totals and clamps stale pages", () => {
  const knowledge = read("frontend/src/app/(dashboard)/content/knowledge/page.tsx");
  const kols = read("frontend/src/app/(dashboard)/content/kols/page.tsx");
  const publish = read("frontend/src/app/(dashboard)/content/publish/page.tsx");

  assert.match(knowledge, /q:\s*search\.trim\(\)\s*\|\|\s*null/);
  assert.match(knowledge, /knowledge_type:\s*typeFilter\s*===\s*"all"\s*\?\s*undefined\s*:\s*\[typeFilter\]/);
  assert.match(knowledge, /page:\s*knowledgePageNumber/);
  assert.match(knowledge, /setKnowledgePageNumber\(totalPages\)/);
  assert.match(kols, /profiles\.length\s*===\s*1\s*&&\s*profilePage\s*>\s*1/);
  assert.match(kols, /setProfilePage\(nextPage\)/);
  assert.match(kols, /if \(profilePage > totalPages\) setProfilePage\(totalPages\)/);
  assert.match(publish, /q:\s*search\.trim\(\)\s*\|\|\s*null/);
  assert.match(publish, /page:\s*jobPage/);
  assert.match(publish, /<Pager/);
  assert.match(publish, /setJobPage\(totalPages\)/);
});

test("content remock source of truth is documented", () => {
  const handover = read("docs/Content/00-AGENT-HANDOVER.md");
  const apiContract = read("docs/Content/07-API契约.md");
  const acceptance = read("docs/playbook/browser-click-acceptance.md");

  assert.match(handover, /Content 主链真实接线与 Remock 清扫/, "handover must document the remock cleanup scope");
  assert.match(apiContract, /Content 前端接线口径/, "API contract must document reuse of existing endpoints");
  assert.match(acceptance, /Content 主链真实接线与 UI 回归/, "browser acceptance must include this round's manual checks");
});

test("publish page copy keeps internal workflow separate from public-platform auto publishing", () => {
  const source = read("frontend/src/app/(dashboard)/content/publish/page.tsx");

  assert.match(source, /发布中心/, "publish page should expose the documented user-facing name");
  assert.match(source, /可发布内容/, "publish page should separate publishable content");
  assert.match(source, /发布历史/, "publish page should separate history content");
  assert.match(source, /平台账号与审批\/通知渠道请在设置页维护/, "publish page should read platform accounts from settings instead of maintaining them inline");
  assert.match(source, /手工累计表现/, "publish page should label platform metrics as manual cumulative feedback");
  assert.match(source, /仅保留审核与查看/, "script content should not present a platform publish action");
  assert.match(source, /scheduled_at:\s*publishConfig\.scheduledAt\s*\?\s*new Date/, "scheduled publish should be wired into executor payload");
  assert.match(source, /executionHistoryStatuses[\s\S]*submitted[\s\S]*manual_required/, "publish history should only include real external execution ledger statuses");
  assert.match(source, /setExecutorTaskByJobId[\s\S]*createdTask\.publishing_job_id/, "publish submission should retain the returned TaskRun by publishing job");
  assert.match(source, /publishApi\.getExecutorJob/, "publish center should poll the existing executor TaskRun endpoint");
  assert.doesNotMatch(source, /metricsTaskByJobId|syncExecutorMetrics/, "automatic metrics pulls must not remain in the ordinary publish UI");
  assert.match(source, /visiblePerformanceMetrics\(performance, metricsCatalog\?\.entries \?\? \[\]\)/, "content performance drawer should render catalog-driven observations");
  assert.match(source, /task \|\| job\.last_error/, "failed jobs without external success refs should remain in publish history");
  assert.match(source, /配置草稿/, "draft configuration dialog should use draft terminology");
  assert.doesNotMatch(source, /配置发布/, "draft configuration dialog should not use publish terminology");
  assert.match(source, /setTransientNotice[\s\S]*5000/, "account and capability failures should be surfaced as short-lived notices");
  assert.doesNotMatch(source, /<span className="text-xs font-bold text-slate-700">发送渠道<\/span>/, "bare send-channel copy is ambiguous");
  for (const forbidden of [/公域直发已完成/, /自动回传已完成/, /自动发布已完成/, /模拟成功/, /offer_1/, /mock fallback/i]) {
    assert.doesNotMatch(source, forbidden, `publish page must not contain ${forbidden}`);
  }
  assert.doesNotMatch(source, /JSON\.stringify/, "publish page must not render raw JSON into the evidence drawer");
  assert.doesNotMatch(source, /DAM/, "publish center must not expose DAM as user-facing copy");
});

test("creation center uses explicit DAM compatibility approval without a hidden review channel", () => {
  const source = read("frontend/src/app/(dashboard)/content/page.tsx");
  assert.match(source, /已审核待发送/);
  assert.doesNotMatch(source, /平台内确认/);
  assert.doesNotMatch(source, /publishApi\.confirmJob/);
  assert.doesNotMatch(source, /selectedReviewChannelId/);
  assert.doesNotMatch(source, /review_channel_id:/);
  const creationSchema = read("apps/api/content/app/schemas/creation.py");
  const creationApi = read("apps/api/content/app/api/creations.py");
  assert.match(creationSchema, /review_batch_id:\s*uuid\.UUID/);
  assert.match(creationApi, /"review_batch_id": creation\.review_batch_id/);
});

test("production preview keeps Next static chunks within the frontend project root", () => {
  const config = read("frontend/next.config.ts");

  assert.match(config, /projectRoot/, "Next config should name the frontend project root explicitly");
  assert.doesNotMatch(
    config,
    /resolve\(dirname\(fileURLToPath\(import\.meta\.url\)\),\s*"\.\."\)/,
    "container builds must not point Turbopack root at the parent directory, which becomes /app/.. inside Docker",
  );
});
