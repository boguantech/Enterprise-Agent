import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("Wave 4 settings keeps effective/source projection and stable denied state", () => {
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");
  const api = read("frontend/src/lib/api/settings.ts");

  assert.match(page, /useSWR\(/, "settings reads must use SWR");
  assert.match(page, /predictionSettings\.effective/, "settings must render the server effective projection");
  assert.match(page, /predictionSettings\.source/, "settings must render the server source projection");
  assert.match(page, /当前账号无权查看或修改此设置/, "settings must expose a stable denied business state");
  assert.match(page, /setPredictionAccessDenied\(true\)/, "read and write authorization failures must enter one denied state");
  assert.match(page, /setPredictionSettings\(null\)[\s\S]*setPredictionDraft\(null\)/, "authorization failures must clear stale effective and draft state");
  assert.match(page, /!predictionAccessDenied/, "denied settings must hide the writable form");
  assert.match(page, /settingsApi\.clearWorkspacePrediction/, "restore inheritance must use the existing DELETE helper");
  assert.match(api, /X-Workspace-ID/, "workspace prediction requests must carry explicit scope");
  assert.doesNotMatch(page, /process_memory_bytes|inflight_predictions|Oransim 环境变量投影/, "settings must not expose runtime technical parameters");
});

test("Wave 4 reports projects content engagement and separates conversion estimates", () => {
  const page = read("frontend/src/app/(dashboard)/content/reports/page.tsx");
  const api = read("frontend/src/lib/api/reports.ts");

  assert.match(page, /内容互动率/, "reports must use the content engagement business label");
  assert.match(page, /contentPlatformLabel/, "reports must reuse the shared platform label helper");
  assert.doesNotMatch(page, /const platformLabel\s*=|function platformLabel\(/, "reports must not maintain a page-local platform alias table");
  assert.match(page, /平台目录尚无适用规则或回传字段不足/, "reports must explain unavailable engagement without raw context");
  assert.match(page, /转化估算（非真实 ROI）/, "conversion estimates must be explicitly separated");
  assert.doesNotMatch(page, /item\.(?:engagement_rate_context|rate_key|numerator_fields|denominator_field|total_interactions|actual_interactions)/, "reports must not render raw metric context");
  assert.match(api, /engagement_metric_label_zh/, "report DTO must retain the Chinese metric label");
});

test("Wave 4 publish performance drawer uses catalog Chinese labels only", () => {
  const page = read("frontend/src/app/(dashboard)/content/publish/page.tsx");

  assert.match(page, /visiblePerformanceMetrics/, "publish must centralize performance projection");
  assert.match(page, /platformMetricLabel\(key, entries\)/, "performance labels must come from the catalog");
  assert.match(page, /contentPlatformLabel/, "publish must reuse the shared platform label helper");
  assert.match(page, /内容互动率（%）/, "content engagement must be displayed as a percentage");
  assert.doesNotMatch(page, /TaskRun<\/span>|remote_id，也不会自动发布|版本 \{(?:video|media)\.resource_version\}/, "technical identifiers and versions must stay hidden");
  assert.match(page, /任务执行未完成，请稍后重试或联系管理员处理/, "raw executor errors must be sanitized");
  assert.doesNotMatch(page, /Object\.entries\(performance\)[\s\S]*?\.map\(\(\[key, value\]\) => \(\{ key, label: key/, "unknown numeric fields must not fall through to raw labels");
});
