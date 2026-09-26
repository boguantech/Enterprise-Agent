import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), "utf8");

const assetsApi = read("src/lib/api/assets.ts");
const publishApi = read("src/lib/api/publish.ts");
const contentPage = read("src/app/(dashboard)/content/page.tsx");
const publishPage = read("src/app/(dashboard)/content/publish/page.tsx");
const strategyPage = read("src/app/(dashboard)/content/strategy-simulations/page.tsx");
const strategyApi = read("src/lib/api/strategy-simulations.ts");
const rootLayout = read("src/app/layout.tsx");
const globalsCss = read("src/app/globals.css");
const contentLayout = read("src/app/(dashboard)/content/layout.tsx");
const loginLayout = read("src/app/(auth)/login/layout.tsx");
const publishLayout = read("src/app/(dashboard)/content/publish/layout.tsx");
const dashboardLayout = read("src/app/(dashboard)/layout.tsx");
// The unified stack. This used to read the legacy docker/content/ project,
// which is not the file that gets deployed.
const contentCompose = read("../docker-compose.yml");
const frontendDockerfile = read("Dockerfile");
const damApi = read("src/lib/api/dam.ts");
const damPage = read("src/app/(dashboard)/dam/page.tsx");
const damAuditsPage = read("src/app/(dashboard)/dam/audits/page.tsx");
const loginPage = read("src/app/(auth)/login/page.tsx");
const requestCore = read("src/lib/request/core.ts");

test("Content integration reuses contentApi modules and removes the legacy synchronous review call", () => {
  assert.match(assetsApi, /import \{ contentApi \} from "@\/lib\/request"/);
  assert.match(publishApi, /import \{ contentApi \} from "@\/lib\/request"/);
  assert.match(assetsApi, /\/api\/v1\/assets\/dam-references/);
  assert.match(assetsApi, /\/api\/v1\/assets\/dam-candidates/);
  assert.match(publishApi, /\/api\/v1\/publish\/finished-videos/);
  assert.match(publishApi, /\/api\/v1\/publish\/jobs\/from-dam-finished-video/);
  assert.doesNotMatch(publishApi, /submitDamReview/);
  assert.doesNotMatch(publishApi, /\/dam-review/);
});

test("DAM upload uses the provider-neutral proxy-policy-direct-storage-confirm chain", () => {
  assert.match(damApi, /\/api\/v1\/dam-proxy\/upload-tasks/);
  assert.match(damApi, /confirmUploadTask/);
  assert.match(damApi, /Idempotency-Key/);
  assert.match(damPage, /createUploadTask/);
  assert.match(damPage, /Object\.entries\(policy\.fields\)/);
  assert.match(damPage, /fetch\(policy\.upload_url/);
  assert.match(damPage, /confirmUploadTask\(workspaceId, policy\.task_id\)/);
  assert.doesNotMatch(damPage, /NEXT_PUBLIC_DAM_API_URL/);
  assert.doesNotMatch(damPage, /S3 Key|media\/ws_1\//);
  assert.doesNotMatch(damPage, /生态建筑外立面|大理石纹理细致/);
});

test("DAM audit UI renders persisted review facts and retries real detail reads", () => {
  assert.match(damAuditsPage, /getReviewTaskDetail/);
  for (const field of ["sourceSubmissionId", "snapshotHash", "snapshotSchemaVersion", "taskVersion", "resourceVersion", "attachmentRefs"]) {
    assert.match(damAuditsPage, new RegExp(field));
  }
  assert.match(damAuditsPage, /pending_review/);
  assert.match(damAuditsPage, /审核详情暂不可用/);
  assert.match(damAuditsPage, /重试/);
  assert.doesNotMatch(damAuditsPage, /initialAudit|mockAudit|模拟成功/);
});

test("Browser authentication relies on the HttpOnly Content cookie", () => {
  assert.doesNotMatch(loginPage, /localStorage\.setItem\(["']auth_token/);
  assert.doesNotMatch(requestCore, /Authorization["']?\s*[:=][^\n]*Bearer/);
  assert.match(requestCore, /withCredentials:\s*true/);
});

test("Content pages do not import the independent DAM client or bypass contentApi", () => {
  for (const source of [contentPage, publishPage]) {
    assert.doesNotMatch(source, /\bdamApi\b/);
    assert.doesNotMatch(source, /dam_token/);
    assert.doesNotMatch(source, /\bfetch\s*\(/);
  }
});

test("Existing Content surfaces expose real review, source and finished-video states", () => {
  for (const label of ["等待送审", "正在送审", "审核中", "审核通过", "已驳回", "审批失败"]) {
    assert.match(contentPage + publishPage, new RegExp(label));
  }
  for (const label of ["已审核成片", "可引用素材", "暂无当前可用的来源素材", "当前不会创建"]) {
    assert.match(publishPage, new RegExp(label));
  }
  assert.doesNotMatch(publishPage, /模拟成功/);
  assert.doesNotMatch(publishPage, /HMAC/);
});

test("Content workshop branches review submission through the existing integration status", () => {
  assert.match(contentPage, /publishApi\.getDamIntegrationStatus/);
  // The page now fail-closes on a missing status before reading the mode, so
  // direct property access is safe and keeps the branch easy to audit.
  assert.match(contentPage, /!integrationStatus/);
  assert.match(contentPage, /integrationStatus\.mode === "real"/);
  assert.match(contentPage, /integrationStatus\.ready/);
  assert.match(contentPage, /integrationStatus\.review_submission_enabled/);
  assert.match(contentPage, /跨域审核前置尚未就绪/);
  assert.match(contentPage, /内容已提交审核，请在审核队列查看结果/);
});

test("Capability gates are operation-scoped and do not globally block local Content", () => {
  assert.match(publishPage, /integrationStatus\.finished_video_enabled/);
  assert.match(publishPage, /integrationStatus\.media_reference_enabled/);
  assert.match(publishPage, /成片能力未开启|来源素材引用能力未开启/);
  assert.match(publishPage, /发布任务读取失败|创作内容读取失败/);
  assert.doesNotMatch(publishPage, /integrationStatusError[\s\S]{0,500}return null/);
  assert.match(contentPage, /审核能力状态读取失败，当前已停止提交/);
  assert.match(contentPage, /创作列表|内容工坊/);
});

test("Strategy Simulation reuses the existing async review API and exposes explicit lifecycle actions", () => {
  assert.doesNotMatch(strategyApi, /timeout:\s*180000/);
  for (const label of ["未仿真", "开始仿真", "重新评审", "仿真进行中"]) {
    assert.match(strategyPage, new RegExp(label));
  }
  assert.match(strategyPage, /全部商品\/服务/);
  assert.match(strategyPage, /window\.setInterval/);
  assert.match(strategyPage, /latestReview\?\.status === "pending"/);
  assert.match(strategyPage, /latestReview\?\.status === "running"/);
  assert.match(strategyPage, /strategySimulationsApi\.listReviews/);
  assert.match(strategyPage, /refresh:\s*latestReview\?\.status === "completed" \|\| latestReview\?\.status === "failed"/);
});

test("New DAM controls reuse button semantics and the existing card visual contract", () => {
  assert.match(publishPage, /import \{ Button \} from "@\/components\/ui\/button"/);
  assert.match(publishPage, /focus-visible:ring-2/);
  assert.match(publishPage, /active:translate-y-px/);
  assert.match(publishPage, /bg-white rounded-xl border border-slate-200 shadow-sm/);
  assert.match(publishPage, /<Button[\s\S]*?onClick=\{createFinishedVideoJob\}/);
  assert.match(publishPage, /<Button[\s\S]*?onClick=\{\(\) => referenceSourceMedia\(media\.id\)\}/);
});

test("Next metadata uses the 钱言AI template and route-specific server metadata", () => {
  assert.match(rootLayout, /default:\s*"钱言AI"/);
  assert.match(rootLayout, /template:\s*"%s \| 钱言AI"/);
  assert.doesNotMatch(rootLayout, /Create Next App/);
  assert.match(loginLayout, /title:\s*"登录"/);
  assert.match(contentLayout, /default:\s*"内容工坊"/);
  assert.match(contentLayout, /template:\s*"%s \| 钱言AI"/);
  assert.match(publishLayout, /title:\s*"发布中心"/);
});

test("Production build does not require a network font download", () => {
  assert.doesNotMatch(rootLayout, /next\/font\/google/);
  assert.match(globalsCss, /--font-sans:\s*ui-sans-serif,\s*system-ui/);
  assert.match(globalsCss, /--font-mono:\s*ui-monospace/);
});

test("Frontend Compose builds the frontend image and reaches the API by service name", () => {
  // The legacy assertions here described the retired nginx stack: a
  // `content-frontend:local` image tag, a `_next/static` nginx location, and a
  // `start_period: 120s` nginx health gate. None of those exist in the unified
  // stack, which serves the frontend container directly (or behind the opt-in
  // `edge` profile). Assert what this repo actually deploys.
  assert.match(contentCompose, /frontend:\r?\n\s+build: \{context: \.\/frontend, dockerfile: Dockerfile\}/);
  assert.match(contentCompose, /CONTENT_API_INTERNAL_URL: http:\/\/content-api:8001/);
  assert.doesNotMatch(contentCompose, /\.\.\/\.\.\/frontend:\/app|frontend_next:\/app\/\.next|frontend_node_modules:\/app\/node_modules/);
  assert.match(frontendDockerfile, /pnpm install --frozen-lockfile --ignore-scripts/);
  assert.match(frontendDockerfile, /RUN pnpm build/);
  assert.match(contentCompose, /frontend:[\s\S]*?depends_on: \[content-api, dam-api\]/);
  assert.match(contentCompose, /frontend:[\s\S]*?ports: \["127\.0\.0\.1:3005:3000"\]/);
});

test("Workspace switcher keeps long tenant lists reachable in the viewport", () => {
  assert.match(dashboardLayout, /max-h-\[min\(calc\(100vh-\d+px\),\d+px\)\]/);
  assert.match(dashboardLayout, /overflow-y-auto/);
});
