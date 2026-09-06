import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");
const exists = (relativePath) => fs.existsSync(path.join(repoRoot, relativePath));

test("strategy simulation API helper uses shared contentApi and current runtime paths", () => {
  const source = read("frontend/src/lib/api/strategy-simulations.ts");

  assert.match(source, /contentApi/, "helper should reuse the shared Content API instance");
  assert.match(source, /unwrapData/, "helper should unwrap response data consistently");
  for (const endpoint of [
    "/api/v1/strategy-simulations/reviews",
    "/api/v1/strategy-simulations/ranked-creations",
    "/api/v1/strategy-simulations/learning-status",
  ]) {
    assert.match(source, new RegExp(endpoint.replaceAll("/", "\\/")), `helper should expose ${endpoint}`);
  }
  assert.doesNotMatch(source, /fetch\s*\(/, "helper must not introduce raw fetch");
  assert.doesNotMatch(source, /\/api\/v1\/content\//, "helper must not use future /api/v1/content paths");
});

test("strategy simulation page is a real Content dashboard page without inline mock data", () => {
  const pagePath = "frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx";
  assert.equal(exists(pagePath), true, "strategy simulation page should exist");

  const source = read(pagePath);
  assert.match(source, /strategySimulationsApi/, "page should use the strategy simulation helper");
  assert.match(source, /offersApi\.list/, "page should reuse offers API helper");
  assert.match(source, /creationsApi\.list/, "page should reuse creations API helper");
  assert.match(source, /Button/, "page should reuse shared Button component");
  assert.match(source, /开始仿真/, "page should expose the initial simulation action");
  assert.match(source, /仿真进行中/, "page should expose the pending simulation state");
  assert.match(source, /重新评审/, "page should expose the completed-state review action");
  assert.match(source, /展示排序/, "page should show ranked creations");
  assert.match(source, /学习权重|平台权重/, "page should show learning weight status");

  for (const forbidden of [/mock/i, /fallback/i, /loadMockData/, /fetch\s*\(/]) {
    assert.doesNotMatch(source, forbidden, `page should not contain ${forbidden}`);
  }
});

test("dashboard sidebar exposes strategy simulation under the Content knowledge group", () => {
  const layout = read("frontend/src/app/(dashboard)/layout.tsx");

  assert.match(layout, /\/content\/strategy-simulations/, "sidebar should link to the strategy simulation page");
  assert.match(layout, /策略仿真/, "sidebar should use the agreed Chinese label");
  assert.match(layout, /LineChart/, "sidebar should use lucide icon instead of custom SVG");
});

test("docs and acceptance playbook record traceable strategy simulation delivery", () => {
  const handover = read("docs/Content/00-AGENT-HANDOVER.md");
  const plan = read("docs/Content/12-策略仿真与学习闭环实现方案.md");
  const playbook = read("docs/playbook/browser-click-acceptance.md");

  assert.match(handover, /真实验收与文件追踪纪律/);
  assert.match(plan, /追踪与交付资产/);
  assert.match(plan, /content-capability-audit-2026-06-04\.html/);
  assert.match(playbook, /策略仿真/);
  assert.match(playbook, /\/content\/strategy-simulations/);
  assert.match(playbook, /PATCH \/api\/v1\/publishing-jobs\/\{id\}\/metrics/);
});

test("publish metrics helper uses the manual cumulative PATCH contract", () => {
  const source = read("frontend/src/lib/api/publish.ts");
  const publishPage = read("frontend/src/app/(dashboard)/content/publish/page.tsx");

  assert.match(source, /platform_key\?:\s*string \| null/, "metrics payload must include the normalized platform when the catalog contract is used");
  assert.match(source, /content_type_key\?:\s*string \| null/, "metrics payload must include the catalog content type when the catalog contract is used");
  assert.match(source, /snapshot_at\?:\s*string \| null/, "metrics payload must include the cumulative cutoff when the catalog contract is used");
  assert.match(source, /content_performance\?:\s*Record<string, number> \| null/, "metrics payload must carry catalog-driven content performance");
  assert.match(source, /unavailable_fields\?:\s*Record<string, string>/, "metrics payload must preserve unavailable markers");
  assert.match(source, /cost\?:\s*number \| null/, "metrics payload must allow zero or absent cost");
  assert.match(source, /revenue\?:\s*number \| null/, "metrics payload should allow revenue");
  assert.match(source, /conversions\?:\s*number \| null/, "metrics payload should allow conversions");
  assert.doesNotMatch(source, /impressions\?:\s*number \| null/, "catalog payload must not bypass platform applicability with generic impressions");
  assert.doesNotMatch(source, /interactions\?:\s*number \| null/, "catalog payload must not bypass platform applicability with generic interactions");
  assert.match(source, /contentApi\.patch<PublishJob>\(`\/api\/v1\/publishing-jobs\/\$\{id\}\/metrics`/, "metrics helper must call the new PATCH endpoint");
  assert.doesNotMatch(source, /put<PublishJob>\(`\/api\/v1\/publish\/jobs\/\$\{id\}\/metrics`/, "metrics helper must not call the deprecated PUT endpoint");
  assert.match(publishPage, /成本（元）/, "metrics dialog must collect optional cost");
  assert.match(publishPage, /成交金额/, "metrics dialog must collect revenue");
  assert.match(publishPage, /成交数/, "metrics dialog must collect conversions");
  assert.match(publishPage, /平台未提供/, "metrics dialog must distinguish unavailable from observed zero");
  assert.match(publishPage, /成本留空或填 0 时只保存内容表现，不计算 ROI/, "metrics dialog must explain non-ROI organic snapshots");
  assert.match(publishPage, /manualSourceReferenceError/, "metrics dialog must reject private source URLs before submission");
  assert.doesNotMatch(publishPage, /syncExecutorMetrics|metricsTaskByJobId/, "metrics entry must not create or poll an automatic metrics TaskRun");
});

test("offer API helper and OpenAPI expose ROI configuration contract", () => {
  const offers = read("frontend/src/lib/api/offers.ts");
  const openapi = JSON.parse(read("docs/Content/api-contracts/openapi-schema.json"));

  for (const field of [
    "conv_value_cny",
    "platform_budget_json",
    "learning_rate_gamma",
    "platform_target_roi_json",
  ]) {
    assert.match(offers, new RegExp(`${field}\\?:`), `frontend offer types should expose ${field}`);
    assert.ok(openapi.components.schemas.OfferCreate.properties[field], `OfferCreate should expose ${field}`);
    assert.ok(openapi.components.schemas.OfferUpdate.properties[field], `OfferUpdate should expose ${field}`);
    assert.ok(openapi.components.schemas.OfferResponse.properties[field], `OfferResponse should expose ${field}`);
  }
});

test("OpenAPI marks deprecated publish metrics PUT as gone", () => {
  const openapi = JSON.parse(read("docs/Content/api-contracts/openapi-schema.json"));
  const put = openapi.paths["/api/v1/publish/jobs/{job_id}/metrics"].put;
  const patch = openapi.paths["/api/v1/publishing-jobs/{job_id}/metrics"].patch;

  assert.equal(put.deprecated, true, "deprecated PUT operation should be marked deprecated");
  assert.ok(put.responses["410"], "deprecated PUT operation should document 410 Gone");
  assert.equal(put.responses["200"], undefined, "deprecated PUT operation must not advertise 200 success");
  assert.equal(
    put.requestBody.content["application/json"].schema.$ref,
    "#/components/schemas/PublishJobMetricsUpdate",
    "deprecated PUT should still validate the current metrics body before returning 410"
  );
  assert.ok(patch.responses["200"], "new PATCH operation should remain the successful write path");
});

test("reports page compares predicted ROI with actual ROI instead of interaction-rate proxy", () => {
  const reportsApi = read("frontend/src/lib/api/reports.ts");
  const reportsPage = read("frontend/src/app/(dashboard)/content/reports/page.tsx");

  assert.match(reportsApi, /direct_attribution_roi\?:\s*number \| null/, "report item should expose direct-attribution ROI");
  assert.match(reportsApi, /direct_attributed_net_revenue_cny\?:\s*number \| null/, "report item should expose direct-attributed net revenue");
  assert.match(reportsApi, /conversion_estimate_roi\?:\s*number \| null/, "report item should expose labeled conversion estimate");
  assert.match(reportsPage, /预估 ROI/, "reports page should label predicted ROI explicitly");
  assert.match(reportsPage, /直接归因 ROI/, "reports page should label direct-attribution ROI explicitly");
  assert.match(reportsPage, /互动率暂不可用|内容互动率/, "reports page should show engagement availability semantics");
  assert.doesNotMatch(reportsPage, /真实互动表现/, "reports page must not describe ROI report as interaction-rate comparison");
  assert.doesNotMatch(reportsPage, /预估效果/, "reports page must not keep the old ambiguous predicted-effect label");
});

test("OpenAPI publish metrics schema matches manual cumulative and optional ROI contract", () => {
  const openapi = JSON.parse(read("docs/Content/api-contracts/openapi-schema.json"));
  const metrics = openapi.components.schemas.PublishJobMetricsUpdate;

  assert.deepEqual(metrics.required, ["source"]);
  assert.equal(metrics.properties.total_commission, undefined, "unwired total_commission must not be exposed");
  assert.ok(metrics.properties.snapshot_at.anyOf, "snapshot cutoff should be nullable for legacy compatibility");
  assert.ok(metrics.properties.platform_key.anyOf, "normalized platform should be exposed");
  assert.ok(metrics.properties.content_type_key.anyOf, "catalog content type should be exposed");
  assert.ok(metrics.properties.content_performance.anyOf, "catalog performance should use the existing nested contract");
  assert.ok(metrics.properties.unavailable_fields, "unavailable markers should be exposed");
  assert.ok(metrics.properties.cost.anyOf, "cost should be nullable and optional");
  assert.ok(metrics.properties.impressions.anyOf, "impressions should be nullable optional display data");
  assert.equal(metrics.properties.interactions, undefined, "legacy interactions must be removed from the schema");
  assert.match(metrics.description, /catalog snapshots/, "schema should document the cumulative catalog contract");
});

test("strategy simulation types expose platform-level learning explanation", () => {
  const helper = read("frontend/src/lib/api/strategy-simulations.ts");
  const openapi = JSON.parse(read("docs/Content/api-contracts/openapi-schema.json"));
  const status = openapi.components.schemas.StrategyLearningStatusResponse.properties;
  const ranked = openapi.components.schemas.RankedCreationResponse.properties;

  for (const field of ["platform_sample_count", "platform_learning_active", "platform_multiplier"]) {
    assert.match(helper, new RegExp(`${field}\\?:`), `frontend strategy helper should expose ${field}`);
    assert.ok(status[field], `learning status schema should expose ${field}`);
  }
  assert.ok(ranked.platform_sample_count, "ranked schema should expose platform_sample_count");
  assert.ok(ranked.platform_learning_active, "ranked schema should expose platform_learning_active");
});

test("strategy simulation page explains offer-level and platform-level learning separately", () => {
  const source = read("frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx");

  assert.match(source, /Offer\s*级|商品级|总样本阈值/, "page should explain the offer-level learning threshold");
  assert.match(source, /平台样本|平台级|platform_learning_active/, "page should explain platform-specific activation");
  assert.match(source, /Oransim 原始 ROI|原始 ROI/, "page should say when raw Oransim ROI is used");
  assert.doesNotMatch(source, /value:\s*"wechat"/, "page must not expose an unsupported ambiguous wechat platform value");
});

test("strategy simulation page consumes normalized platform learning fields", () => {
  const source = read("frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx");

  assert.match(source, /function normalizePlatformValue/, "page should normalize platform aliases before reading map fields");
  assert.match(source, /normalizedPlatform/, "page should derive a normalized platform key for learning status fallback");
  assert.match(
    source,
    /learningStatus\?\.platform_sample_counts\?\.\[normalizedPlatform\]/,
    "page should fallback to platform_sample_counts using the normalized platform key",
  );
  assert.match(
    source,
    /learningStatus\?\.platform_multipliers\?\.\[normalizedPlatform\]/,
    "page should fallback to platform_multipliers using the normalized platform key",
  );
  assert.doesNotMatch(source, /value:\s*"wechat"/, "unsupported wechat platform must stay out of selectable options");
});
