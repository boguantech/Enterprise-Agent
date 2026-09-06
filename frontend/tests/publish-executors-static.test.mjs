import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("publish API helper exposes Phase F control-plane endpoints through shared contentApi", () => {
  const source = read("frontend/src/lib/api/publish.ts");

  assert.match(source, /contentApi/, "helper should reuse the shared Content API instance");
  assert.match(source, /PublishExternalPollTaskParams/, "helper should expose Phase G poll task params");
  assert.match(source, /draft_polling_enabled/, "helper should expose safe draft-to-public polling readiness");
  assert.match(source, /listPlatformAccounts/, "helper should expose platform account list");
  assert.match(source, /createPlatformAccount/, "helper should expose platform account creation");
  assert.match(source, /loginPlatformAccount/, "helper should expose platform account login tasks");
  assert.match(source, /verifyPlatformAccount/, "helper should expose platform account verification tasks");
  assert.match(source, /getPlatformAccountTask/, "helper should expose platform account task polling");
  assert.match(source, /getExecutorCapabilities/, "helper should expose executor capabilities");
  assert.match(source, /browser_handoff_enabled/, "executor capabilities should expose browser handoff readiness");
  assert.match(source, /browser_runtime_configured/, "executor capabilities should expose cloud browser runtime readiness");
  assert.match(source, /opencli_configured/, "executor capabilities should expose OpenCLI readiness");
  assert.match(source, /novnc_assets_ready/, "executor capabilities should expose noVNC asset readiness");
  assert.match(source, /legacy_read_only/, "platform accounts should expose the server-owned legacy marker");
  assert.match(source, /handoff_url\?: string \| null/, "login task should expose only its scoped handoff URL");
  assert.match(source, /probeBrowserGateway/, "helper should probe the authenticated same-origin gateway");
  assert.doesNotMatch(source, /submitDamReview/, "ordinary publish helper must not expose an external approval mutation");
  assert.match(source, /submitExecutorJob/, "helper should expose executor submission");
  assert.match(source, /scheduled_at\?: string \| null/, "executor submission should expose optional scheduled_at");
  assert.doesNotMatch(source, /getExecutorArtifacts/, "ordinary frontend must not request server-only artifacts");
  assert.match(source, /getMetricsCatalog/, "helper should expose the backend-owned metrics catalog");
  assert.match(source, /confirmJobSent/, "helper should expose audited user send confirmation");
  assert.match(source, /content_performance\?: Record<string, number>/, "manual metrics should carry catalog field values");
  assert.match(source, /unavailable_fields/, "manual metrics should distinguish unavailable from observed zero");
  assert.doesNotMatch(source, /syncExecutorMetrics|confirmExecutorDraft|restartExecutorPoll|confirmPublicCandidate/, "ordinary frontend helper must not expose superseded automation actions");
  const publicCandidate = source.match(/export interface PublicContentCandidate[\s\S]*?\n\}/)?.[0] || "";
  assert.match(publicCandidate, /public_url/, "public candidates should be addressed by their public URL");
  assert.doesNotMatch(publicCandidate, /remote_id|note_id/, "public candidate DTO must keep raw platform IDs server-side");
  assert.match(source, /\/api\/v1\/platform-accounts/, "platform accounts should use current /api/v1 path");
  assert.match(source, /\/api\/v1\/publishing-executors\/jobs/, "executors should use current /api/v1 control-plane path");
  assert.doesNotMatch(source, /\/api\/v1\/content\//, "helper must not use future /api/v1/content paths");
  assert.doesNotMatch(source, /fetch\s*\(/, "helper must not introduce raw fetch");
});

test("content publish page remains the single product entry and does not claim public auto-send is done", () => {
  const page = read("frontend/src/app/(dashboard)/content/publish/page.tsx");

  assert.match(page, /发布中心/, "page should expose the documented publish-center name");
  assert.match(page, /可发布内容/, "page should separate publishable content from history");
  assert.match(page, /发布历史/, "page should retain a history view");
  assert.match(page, /平台账号与审批\/通知渠道请在设置页维护/, "page should keep account and channel maintenance out of publish center");
  assert.match(page, /手工累计表现/, "page should keep catalog-driven manual performance visible");
  assert.match(page, /executionHistoryStatuses[\s\S]*draft_saved[\s\S]*manual_required/, "history should be limited to external executor ledger statuses");
  assert.match(page, /isExecutionHistory/, "history and available tabs should use executor history filtering");
  assert.match(page, /仅保留审核与查看/, "script cards should not offer platform publishing");
  assert.match(page, /配置草稿/, "non-script approved content should keep the draft action");
  assert.match(page, /请先在设置页重新验证平台账号/, "publish center should block unverified or expired platform accounts");
  assert.match(page, /account\.verification_status === "verified"/, "publish center should exclude expired verification records");
  assert.match(page, /平台草稿服务未就绪/, "publish center should explain missing runner readiness in business language");
  assert.doesNotMatch(page, /["'`][^"'`]*\bOpenCLI\b[^"'`]*["'`]/i, "publish center must not expose CLI implementation wording");
  assert.match(page, /getExecutorDisabledReason/, "publish center should use one gating path for draft submission");
  assert.match(page, /scheduled_at:\s*publishConfig\.scheduledAt\s*\?\s*new Date/, "scheduled publish should be submitted to executor payload");
  assert.match(page, /setTransientNotice[\s\S]*setTimeout[\s\S]*5000/, "account/capability read failures should be transient notices");
  assert.doesNotMatch(page, /账号读取失败\)\}/, "account errors must not remain as persistent page body banners");
  assert.doesNotMatch(page, /JSON\.stringify/, "evidence drawer should not expose raw JSON");
  assert.doesNotMatch(page, /getReviewReferenceId|审核引用|external\.remote_id|external\?\.evidence_refs/, "evidence drawer must not expose technical task, remote IDs, or evidence refs");
  assert.match(page, /evidence_available/, "evidence drawer should use the safe evidence-presence flag");
  assert.match(page, /platform_timestamp/, "evidence drawer should show the safe platform timestamp");
  assert.match(page, /window_started_at/, "evidence drawer should show the bounded confirmation window");
  assert.match(page, /publicObservationLabel[\s\S]*核验中[\s\S]*已确认公开/, "public observation states should use business-facing labels");
  assert.match(page, /预计创建草稿时间[\s\S]*立即创建草稿/, "scheduled execution copy should describe draft creation rather than sending");
  assert.match(page, /确认已发送/, "draft-backed history should expose user-controlled send confirmation");
  assert.match(page, /用户已发送（未由平台核验）/, "user confirmation must never claim platform verification");
  assert.match(page, /confirmJobSent/, "user confirmation should use the existing publish API helper");
  assert.match(page, /getMetricsCatalog/, "manual performance fields should come from the backend catalog");
  assert.match(page, /平台未提供/, "manual performance should distinguish unavailable fields");
  assert.match(page, /成本留空或填 0[\s\S]*不计算 ROI/, "zero-cost organic performance should remain non-ROI");
  assert.doesNotMatch(page, /同步内容表现|重新核验草稿|已发布，重新核验|确认此候选/, "superseded automatic actions must be absent");
  assert.doesNotMatch(page, /confirmExecutorDraft|restartExecutorPoll|confirmPublicCandidate|syncExecutorMetrics/, "page must not call superseded automation helpers");
  assert.match(page, /历史记录包含[\s\S]*候选地址与平台 ID 保持隐藏/, "historical candidates should remain summarized without exposing identities");
  assert.doesNotMatch(page, /candidate\.(?:remote_id|note_id)/, "candidate UI must not read a raw platform ID");
  assert.doesNotMatch(page, /DAM/, "publish center UI must not expose DAM wording");
  assert.doesNotMatch(page, /\/publishing-executors/, "page should not become a second executor workspace in Phase F");
});

test("signed browser handoff still requires the authenticated owner cookie", () => {
  const main = read("apps/api/content/app/main.py");
  const publicBlock = main.match(/PUBLIC\s*=\s*\{[\s\S]*?\n\s*\}/)?.[0] || "";
  assert.doesNotMatch(publicBlock, /browser-handoff\/open/, "handoff open must not bypass owner authentication");
  const api = read("apps/api/content/app/api/platform_accounts.py");
  assert.match(api, /handoff_consumed_at/, "handoff token must be consumed once");
  assert.match(api, /content_browser_session/, "gateway must use a scoped HttpOnly session cookie");
  assert.match(api, /last_binding_check/, "gateway must revalidate the account binding while the WebSocket remains connected");
  assert.match(api, /time\.monotonic\(\) - last_binding_check >= 15/, "gateway binding checks must run at most every 15 seconds");
});

test("draft handoff and evidence drawer consume the latest safe TaskRun projection", () => {
  const page = read("frontend/src/app/(dashboard)/content/publish/page.tsx");
  const api = read("frontend/src/lib/api/publish.ts");

  assert.match(page, /const createdTask = await publishApi\.submitExecutorJob[\s\S]*setExecutorTaskByJobId/, "submission must retain the returned TaskRun instead of dropping its identity");
  assert.match(page, /Promise\.allSettled\(taskIds\.map\(\(taskRunId\) => publishApi\.getExecutorJob\(taskRunId\)\)\)/, "active executor jobs must poll the existing TaskRun endpoint");
  assert.match(page, /jobs\.find\(\(job\) => job\.id === drawer\.job\.id\)[\s\S]*setDrawer/, "open evidence drawer must follow the latest SWR job instead of its opening snapshot");
  assert.match(page, /const executorTask = executorTaskByJobId\[drawer\.job\.id\]/, "drawer must combine the latest safe TaskRun projection with the latest job");
  assert.match(page, /openLocalDraft[\s\S]*task\?\.platform_account_id[\s\S]*loginPlatformAccount\(accountId\)[\s\S]*handoff_url/, "same-Profile handoff must route through the associated account login TaskRun and scoped handoff URL");
  assert.match(page, /系统不会执行发布/, "same-Profile handoff copy must preserve the human-only publish boundary");
  assert.doesNotMatch(page, /local_draft_id|s:<uuid>|s:\$\{/, "frontend must not consume or construct a server-only local draft identity");

  const executorJob = api.match(/export interface PublishingExecutorJob[\s\S]*?\n\}/)?.[0] || "";
  assert.match(executorJob, /failure_message/, "safe stage failure must be exposed without raw debug details");
  assert.doesNotMatch(executorJob, /remote_id|local_draft_id|evidence_refs|debug_refs|last_error/, "ordinary TaskRun DTO must redact platform/local identities and artifact/debug references");
});

test("manual feedback loop is catalog-driven for all shipped labels and keeps automation removed", () => {
  const catalog = read("apps/api/content/app/application/platform_metrics_catalog.py");
  const page = read("frontend/src/app/(dashboard)/content/publish/page.tsx");
  const fieldsComponent = read("frontend/src/app/(dashboard)/content/publish/_components/manual-metric-fields.ts");
  const api = read("frontend/src/lib/api/publish.ts");
  for (const label of [
    "blog", "discord", "douyin", "instagram_carousel", "linkedin", "reddit", "substack",
    "tiktok", "wechat_gzh", "wechat_video", "x_twitter", "xiaohongshu", "youtube_shorts",
  ]) {
    assert.match(catalog, new RegExp(`"${label}"`), `backend catalog should cover ${label}`);
  }
  assert.match(page, /metricsCatalog\?\.entries/, "page should render server catalog entries");
  assert.match(page, /<ManualMetricFields[\s\S]*fields=\{selectedMetricFields\}/, "page should pass the selected catalog entry to the shared field component");
  assert.match(fieldsComponent, /fields\.map/, "field controls should be generated from the selected catalog entry");
  assert.match(fieldsComponent, /required_when_visible/, "catalog-required fields should expose their required state");
  assert.match(fieldsComponent, /requiredness === "provisional"/, "provisional fields should remain visibly non-writable");
  assert.match(page, /evidenceAssets\.map/, "optional screenshots should reuse existing Asset records");
  assert.match(api, /confirm-sent/, "user send confirmation should use the publishing-job surface");
  assert.doesNotMatch(page, /sync-metrics|restart-poll|confirm-public-candidate|confirm-draft/, "ordinary UI should not call dormant automation routes");
});

test("publish acceptance replay stays Content-only and reuses existing contracts", () => {
  const page = read("frontend/src/app/(dashboard)/content/publish/page.tsx");
  const publishApi = read("frontend/src/lib/api/publish.ts");
  const reports = read("frontend/src/lib/api/reports.ts");
  const assistant = read("frontend/src/lib/api/assistant.ts");
  const simulation = read("frontend/src/lib/api/strategy-simulations.ts");
  const router = read("apps/api/content/app/api/router.py");

  assert.match(page, /没有可用的已验证平台账号|请先在设置页重新验证平台账号/);
  assert.match(page, /草稿|本地草稿/);
  assert.match(page, /确认已发送[\s\S]*user_confirmed_sent|confirmJobSent/);
  assert.match(page, /成本留空或填 0[\s\S]*不计算 ROI/);
  assert.doesNotMatch(page, /创建 acceptance|acceptance fixture|fixture endpoint/i);
  assert.match(publishApi, /confirm-sent/);
  assert.match(publishApi, /publishing-jobs\/\$\{id\}\/metrics/);
  assert.match(reports, /prediction-vs-actual/);
  assert.match(assistant, /threads\/\$\{threadId\}\/messages\/stream/);
  assert.match(simulation, /strategy-simulations\/reviews/);
  assert.doesNotMatch(router, /acceptance[-_]fixture|fixture[-_]acceptance/);
});

test("reports, simulation, and assistant acceptance surfaces keep fixture scope and persistence paths", () => {
  const reportsPage = read("frontend/src/app/(dashboard)/content/reports/page.tsx");
  const simulationPage = read("frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx");
  const assistantPage = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");

  assert.match(reportsPage, /reportsApi\.predictionVsActual/);
  assert.match(reportsPage, /roi_eligible|actual_roi/);
  assert.match(reportsPage, /暂无|没有|空/);
  assert.doesNotMatch(reportsPage, /mock|模拟成功|setTimeout\(/i);

  assert.match(simulationPage, /strategySimulationsApi\.createReview/);
  assert.match(simulationPage, /refresh:\s*latestReview\?\.status === "completed" \|\| latestReview\?\.status === "failed"/);
  assert.match(simulationPage, /strategySimulationsApi\.listReviews|strategySimulationsApi\.getReview/);
  assert.doesNotMatch(simulationPage, /mock|模拟成功/i);

  assert.match(assistantPage, /assistantApi\.streamMessage/);
  assert.match(assistantPage, /assistantApi\.listMessages/);
  assert.match(assistantPage, /assistantApi\.deleteThread/);
  assert.match(assistantPage, /assistantApi\.(acceptMemory|rejectMemory)/);
  assert.doesNotMatch(assistantPage, /mock|模拟成功|setTimeout\(/i);
});
