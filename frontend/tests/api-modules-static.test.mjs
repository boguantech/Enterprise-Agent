import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");
const exists = (relativePath) => fs.existsSync(path.join(repoRoot, relativePath));

const apiDir = "frontend/src/lib/api";
const requiredApiFiles = [
  "types.ts",
  "assets.ts",
  "capabilities.ts",
  "topic-plans.ts",
  "creations.ts",
  "image-generation.ts",
  "videos.ts",
  "kols.ts",
  "reports.ts",
  "assistant.ts",
  "strategy-units.ts",
  "apps.ts",
];

const jsonApiFiles = requiredApiFiles.filter((file) => file !== "types.ts");
const pageFiles = [
  "frontend/src/app/(dashboard)/content/topic/page.tsx",
  "frontend/src/app/(dashboard)/content/script/page.tsx",
  "frontend/src/app/(dashboard)/content/article/page.tsx",
  "frontend/src/app/(dashboard)/content/image/page.tsx",
];

test("API foundation files exist", () => {
  for (const file of requiredApiFiles) {
    assert.equal(exists(`${apiDir}/${file}`), true, `${file} should exist in ${apiDir}`);
  }
});

test("API modules use contentApi and current /api/v1 runtime paths", () => {
  for (const file of jsonApiFiles) {
    const source = read(`${apiDir}/${file}`);
    assert.match(source, /contentApi/, `${file} should use contentApi`);
    assert.doesNotMatch(source, /\/api\/v1\/content\//, `${file} must not call future /api/v1/content paths`);
  }
});

test("offer knowledge inference stream is centralized in offers API helper", () => {
  const offersSource = read(`${apiDir}/offers.ts`);

  assert.match(offersSource, /contentApiStream/, "offers helper should reuse the shared SSE request layer");
  assert.match(offersSource, /streamInferOfferKnowledge/, "offers helper should expose streamInferOfferKnowledge");
  assert.match(offersSource, /\/api\/v1\/ai\/infer-offer-knowledge-stream/, "offers helper should target the existing stream endpoint");
  assert.doesNotMatch(offersSource, /new EventSource|fetch\s*\(/, "offers helper must not introduce a separate stream stack");
});

test("shared pagination helpers are extracted from offers", () => {
  const typesSource = read(`${apiDir}/types.ts`);
  const offersSource = read(`${apiDir}/offers.ts`);
  assert.match(typesSource, /export interface PaginatedResponse<T>/);
  assert.match(typesSource, /export interface NormalizedPage<T>/);
  assert.match(typesSource, /export function normalizePage<T>/);
  assert.match(offersSource, /from "\.\/types"/);
  assert.doesNotMatch(offersSource, /export interface PaginatedResponse<T>/);
  assert.doesNotMatch(offersSource, /export function normalizePage<T>/);
});

test("ordinary JSON API modules unwrap response data", () => {
  for (const file of jsonApiFiles) {
    const source = read(`${apiDir}/${file}`);
    assert.match(source, /unwrapData/, `${file} should import or use unwrapData`);
  }

  const assistantSource = read(`${apiDir}/assistant.ts`);
  assert.match(assistantSource, /streamMessage/, "assistant.ts should expose streamMessage");
  assert.match(assistantSource, /SSE exception/, "assistant stream exception should be documented");
});

test("script topic suggestion helper carries optional channel and background context", () => {
  const appsSource = read(`${apiDir}/apps.ts`);

  assert.match(appsSource, /channel\?: string \| null/, "suggest-topic payload should allow the selected channel");
  assert.match(appsSource, /external_context_text\?: string \| null/, "suggest-topic payload should allow supplemental background text");
  assert.match(appsSource, /external_context_url\?: string \| null/, "suggest-topic payload should allow supplemental background URL");
  assert.match(appsSource, /\/api\/v1\/apps\/script-writer\/suggest-topic/, "suggest-topic helper should keep the existing endpoint");
  assert.match(appsSource, /suggest-topic[\s\S]*timeout:\s*90_000/, "suggest-topic should allow the real LLM response window");
  assert.doesNotMatch(appsSource, /suggest-topic\/stream|suggestTopicStream/, "suggest-topic must not introduce a parallel stream endpoint");
});

test("list helpers expose page and page_size pagination", () => {
  const listFiles = [
    "assets.ts",
    "topic-plans.ts",
    "creations.ts",
    "image-generation.ts",
    "videos.ts",
    "kols.ts",
    "strategy-units.ts",
  ];
  for (const file of listFiles) {
    const source = read(`${apiDir}/${file}`);
    assert.match(source, /page\?: number/, `${file} list params should expose page`);
    assert.match(source, /page_size\?: number/, `${file} list params should expose page_size`);
  }
});

test("topic plans only expose backend-backed CRUD and new modules avoid proposals naming", () => {
  const topicPlansSource = read(`${apiDir}/topic-plans.ts`);
  assert.doesNotMatch(topicPlansSource, /\bcreate\s*:/, "topic-plans.ts should not invent create");
  assert.doesNotMatch(topicPlansSource, /\bupdate\s*:/, "topic-plans.ts should not invent update");
  assert.match(topicPlansSource, /\bdelete\s*:\s*\(topicId: string\)/, "topic-plans.ts should expose delete helper");
  assert.match(topicPlansSource, /\/api\/v1\/topic-plans\/\$\{topicId\}/, "topic-plans.ts should expose real DELETE path");

  for (const file of jsonApiFiles) {
    const source = read(`${apiDir}/${file}`);
    assert.doesNotMatch(source, /proposals/i, `${file} should not introduce proposals naming`);
  }
});

test("image and video API helpers expose backend-real fields", () => {
  const imageSource = read(`${apiDir}/image-generation.ts`);
  const videoSource = read(`${apiDir}/videos.ts`);
  const mediaProvidersSource = read(`${apiDir}/media-providers.ts`);
  const capabilitiesSource = read(`${apiDir}/capabilities.ts`);
  const assetsSource = read(`${apiDir}/assets.ts`);

  for (const field of ["reference_asset_ids", "extra_asset_ids", "extra_uploads", "qr_asset_id"]) {
    assert.match(imageSource, new RegExp(field), `image-generation.ts should expose ${field}`);
  }
  for (const field of ["template_id", "selling_point", "slot_values"]) {
    assert.match(imageSource, new RegExp(field), `poster mode should expose ${field}`);
  }
  for (const field of ["avatar_id", "voice_id", "aspect_ratio", "caption", "provider_extras"]) {
    assert.match(videoSource, new RegExp(field), `videos.ts should expose ${field}`);
  }
  assert.match(mediaProvidersSource, /avatars/, "media-providers.ts should expose avatar listing");
  assert.match(mediaProvidersSource, /voices/, "media-providers.ts should expose voice listing");
  assert.match(capabilitiesSource, /\/api\/v1\/capabilities/, "capabilities.ts should call public capability endpoint");
  assert.match(assetsSource, /\/api\/v1\/assets\/upload/, "assets.ts should expose asset upload");
  assert.match(assetsSource, /\/api\/v1\/assets\/search/, "assets.ts should expose asset search");
  assert.match(assetsSource, /\/api\/v1\/assets\/tag-analytics/, "assets.ts should expose tag analytics");
  assert.match(assetsSource, /\/parse/, "assets.ts should expose re-parse");
});

test("strategy helper matches backend coverage and link contracts", () => {
  const strategySource = read(`${apiDir}/strategy-units.ts`);

  for (const field of [
    "workspace_id",
    "audience_segment",
    "scenario",
    "marketing_objective",
    "channel",
    "language",
    "asset_count",
    "topic_count",
    "coverage_score",
    "trend_status",
    "knowledge_item",
    "asset?",
    "total_offer_knowledge",
    "linked_knowledge",
    "knowledge_coverage",
    "total_offer_assets",
    "linked_assets",
    "asset_coverage",
    "is_ready_to_generate",
  ]) {
    assert.match(strategySource, new RegExp(field.replace("?", "\\?")), `strategy-units.ts should expose ${field}`);
  }

  assert.match(strategySource, /\/review-coverage/, "strategy-units.ts should expose unit coverage review");
  assert.match(strategySource, /\/recommended-knowledge/, "strategy-units.ts should expose recommended knowledge");
  assert.match(strategySource, /\/recommended-assets/, "strategy-units.ts should expose recommended assets");
  assert.match(strategySource, /\/generate-topics/, "strategy-units.ts should expose topic generation");
  assert.doesNotMatch(strategySource, /\bdescription\?:/, "strategy units should not keep old proposal-style description field");
  assert.doesNotMatch(strategySource, /\bunit_type\?:/, "strategy units should not keep old unit_type field");
  assert.doesNotMatch(strategySource, /\bmetadata_json\?:/, "strategy units should not keep old metadata_json field");
});

test("studio pages do not keep inline mocks", () => {
  const forbidden = [
    /mockOffers/,
    /mockInspirations/,
    /mockPickerAssets/,
    /mockRecentJobs/,
    /loadMockData/,
    /setTimeout\(/,
    /https:\/\/images\.unsplash\.com/,
  ];
  for (const file of pageFiles) {
    assert.equal(exists(file), true, `${file} should exist`);
    const source = read(file);
    for (const pattern of forbidden) {
      assert.doesNotMatch(source, pattern, `${file} should not keep ${pattern}`);
    }
  }
});

test("documentation records API helper foundation drift", () => {
  const handover = read("docs/Content/00-AGENT-HANDOVER.md");
  const apiDoc = read("docs/Content/07-API契约.md");
  const playbook = read("docs/playbook/browser-click-acceptance.md");

  assert.match(handover, /API helper 基建收口/);
  assert.match(handover, /图片生成工作室/);
  assert.match(handover, /商品详情.*素材/);
  assert.match(apiDoc, /OpenAPI 漂移/);
  assert.match(apiDoc, /reports、assistant、KOL/);
  assert.match(apiDoc, /图片\/视频\/素材二次打标/);
  assert.match(playbook, /API helper 基建收口/);
  assert.match(playbook, /\/content\/image/);
  assert.match(playbook, /工作室页面真实接线/);
});
