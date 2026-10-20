import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("offer detail exposes real strategy coverage and asset tag loops", () => {
  const source = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");

  for (const token of [
    "StrategyTab",
    "strategyUnitsApi.list",
    "strategyUnitsApi.create",
    "strategyUnitsApi.update",
    "strategyUnitsApi.delete",
    "strategyUnitsApi.reviewCoverage",
    "strategyUnitsApi.recommendedKnowledge",
    "strategyUnitsApi.recommendedAssets",
    "strategyUnitsApi.createKnowledgeLink",
    "strategyUnitsApi.createAssetLink",
    "strategyUnitsApi.generateTopics",
    "assetsApi.tagAnalytics",
    "strategy_unit_id",
  ]) {
    assert.match(source, new RegExp(token.replace(".", "\\.")), `offer detail should include ${token}`);
  }

  assert.doesNotMatch(source, /策略单元详情未在 Phase 1 接线/, "strategy tab should not remain a phase notice");
});

test("offer asset tab exposes search, copy assets, and video-only slice drawer through real APIs", () => {
  const source = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");
  const assetsApi = read("frontend/src/lib/api/assets.ts");

  for (const token of [
    "assetsApi.search",
    "assetsApi.copy",
    "assetsApi.slices",
    "新建文案素材",
    "查看视频分段",
    "视频分段",
    "lg:grid-cols-[320px_minmax(0,1fr)]",
  ]) {
    assert.match(source, new RegExp(token.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")), `asset tab should include ${token}`);
  }

  for (const endpoint of ["/api/v1/assets/search", "/api/v1/assets/copy", "/api/v1/assets/${assetId}/slices"]) {
    assert.match(assetsApi, new RegExp(endpoint.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")), `assets helper should call ${endpoint}`);
  }

  assert.doesNotMatch(source, /重新打标/, "asset tab should use business-facing recognition copy");
  assert.match(source, /asset\.asset_type === "video"/, "only video assets should expose the segment drawer");
  assert.match(source, /asset\.asset_type === "copy"/, "copy assets should use an inline text preview instead of a file URL");
  assert.match(source, /查看文案/, "copy assets should expose a business-facing preview action");
  assert.match(source, /文案正文已从素材记录读取/, "copy preview should explain that no file download exists");
});

test("offer detail hides internal phase, api, and raw enum labels from the UI", () => {
  const source = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");

  assert.doesNotMatch(source, /素材来自 Content 侧 [`'"]?\/api\/v1\/assets/, "asset tab should explain business behavior, not API paths");
  assert.doesNotMatch(source, />Coverage 检查</, "strategy coverage title should be business-facing Chinese");
  assert.doesNotMatch(source, />active<\/option>|>paused<\/option>|>archived<\/option>/, "strategy status options must not show raw enum values");
  assert.doesNotMatch(source, /Phase 1 不接线|未在 Phase 1 接线/, "offer detail should not expose phase/audit wording");
  assert.match(source, /sourceTypeLabel/, "knowledge and consumption sources should be mapped to business labels");
  assert.match(source, /strategyTextLabel/, "strategy titles and metadata should be cleaned before display");
});

test("reports page can turn real prediction deviation into strategy adjustment", () => {
  const source = read("frontend/src/app/(dashboard)/content/reports/page.tsx");

  for (const token of [
    "creationsApi.get",
    "strategyUnitsApi.list",
    "strategyUnitsApi.create",
    "strategyUnitsApi.update",
    "StrategyAdjustmentDrawer",
    "ReportRow",
    "ReportFact",
    "该内容未绑定商品",
    "沉淀方向",
  ]) {
    assert.match(source, new RegExp(token.replace(".", "\\.")), `reports page should include ${token}`);
  }

  assert.doesNotMatch(source, /mock/i, "reports page must not introduce mock strategy adjustment data");
  assert.doesNotMatch(source, /<table className=/, "reports page must not use a wide table that hides actions on mobile");
});

test("phase 3 docs record strategy coverage and Oransim boundaries", () => {
  const featureList = read("docs/Content/08-功能清单与覆盖核对.md");
  const playbook = read("docs/playbook/browser-click-acceptance.md");

  assert.match(featureList, /商品详情策略 Tab/, "feature list should record strategy coverage frontend surface");
  assert.match(featureList, /Oransim.*独立.*未完成/s, "feature list should keep Oransim independent workflow boundary");
  assert.match(playbook, /Phase 3 策略、二次打标与效果分析闭环验收/, "playbook should add phase 3 acceptance rows");
  assert.match(playbook, /\/content\/offers\/\[id\].*策略/s, "playbook should cover offer strategy tab");
  assert.match(playbook, /\/content\/reports.*沉淀方向/s, "playbook should cover reports strategy adjustment");
});
