import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("Offer preparation is actionable and slices are video-only", () => {
  const page = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");

  assert.match(page, /asset\.asset_type === "video"[\s\S]*查看视频分段/);
  assert.doesNotMatch(page, />\s*查看片段\s*</);
  assert.match(page, /已选知识/);
  assert.match(page, /已选素材/);
  assert.match(page, /已有选题/);
  assert.doesNotMatch(page, /知识覆盖|素材覆盖|生成就绪|total_offer_knowledge|total_offer_assets/);
});

test("Reports groups the date range and resolves metric labels without raw-key fallback", () => {
  const reports = read("frontend/src/app/(dashboard)/content/reports/page.tsx");
  const publish = read("frontend/src/app/(dashboard)/content/publish/page.tsx");
  const labels = read("frontend/src/lib/content-labels.ts");
  const dateRange = read("frontend/src/components/ui/date-range-field.tsx");

  assert.match(reports, /<DateRangeField/);
  assert.doesNotMatch(reports, /开始日期[\s\S]*结束日期/);
  assert.doesNotMatch(reports, /数据范围：/);
  assert.match(reports, /publishApi\.getMetricsCatalog/);
  assert.match(reports, /platformMetricLabel/);
  assert.match(publish, /platformMetricLabel/);
  assert.doesNotMatch(publish, /function metricDisplayLabel/);
  assert.match(labels, /export function platformMetricLabel/);
  assert.match(labels, /return null/);
  assert.match(dateRange, /aria-label="日期区间"/);
  assert.match(dateRange, /type="date"/);
});

test("Strategy simulations resolve content types through shared Chinese labels", () => {
  const strategy = read("frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx");
  const labels = read("frontend/src/lib/content-labels.ts");

  assert.match(strategy, /contentTypeLabel\(creation\.content_type\)/);
  assert.doesNotMatch(strategy, /creation\.content_type\s*\|\|\s*"creation"/);
  assert.match(labels, /export function contentTypeLabel/);
  assert.match(labels, /article:\s*"图文"/);
  assert.match(labels, /script_video:\s*"视频脚本"/);
  assert.match(labels, /return "其他内容"/);
});

test("Image studio omits platform-controlled read-only settings", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const page = source.slice(source.indexOf("export function ImageStudioRealPage"), source.indexOf("function Pager"));

  assert.doesNotMatch(page, /高级设置/);
  assert.doesNotMatch(page, /底层生成配置由平台统一管理/);
  assert.doesNotMatch(page, /生成质量[\s\S]*高保真/);
});

test("Content Workbench keeps one batch picker and view-specific controls", () => {
  const source = read("frontend/src/app/(dashboard)/content/page.tsx");
  const reviewWorkspace = source.slice(source.indexOf("function ReviewWorkspace"), source.indexOf("function ControlRail"));
  const controlRail = source.slice(source.indexOf("function ControlRail"), source.indexOf("export default function CreationsPage"));

  assert.doesNotMatch(reviewWorkspace, /<select[\s\S]*value=\{selectedReviewBatchId\}/);
  assert.doesNotMatch(source, /当前使用兼容审核流程，确认后可前往发布中心继续处理。/);
  assert.match(reviewWorkspace, /内容级预估回报/);
  assert.match(reviewWorkspace, /href="\/content\/strategy-simulations"[\s\S]*打开策略仿真/);
  assert.match(controlRail, /view === "creations"[\s\S]*data-testid="creation-filters"/);
  assert.match(controlRail, /view === "review"[\s\S]*data-testid="review-batch-picker"/);
  assert.doesNotMatch(controlRail, /最近审核/);
});

test("Offer strategy associations use flat secondary groups", () => {
  const source = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");
  const links = source.slice(source.indexOf("function LinkColumn"), source.indexOf("function RecommendationColumn"));
  const recommendations = source.slice(source.indexOf("function RecommendationColumn"), source.indexOf("function MemoryTab"));

  assert.match(links, /aria-label=\{title\}/);
  assert.match(recommendations, /aria-label=\{title\}/);
  assert.match(links, /border-b border-slate-100/);
  assert.match(recommendations, /border-b border-slate-100/);
  assert.doesNotMatch(links, /rounded-lg border/);
  assert.doesNotMatch(recommendations, /rounded-lg border/);
});
