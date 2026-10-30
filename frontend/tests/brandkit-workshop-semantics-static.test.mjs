import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");
const exists = (relativePath) => fs.existsSync(path.join(repoRoot, relativePath));

test("BrandKit list follows legacy singleton and offer-following semantics", () => {
  const page = read("frontend/src/app/(dashboard)/content/brands/page.tsx");
  const api = read("frontend/src/lib/api/brands.ts");
  const offers = read("frontend/src/app/(dashboard)/content/offers/page.tsx");

  assert.match(api, /interface BrandKitWorkspaceBundle/, "brands API should type the for-workspace bundle");
  assert.match(api, /workspace_kit/, "for-workspace helper should expose workspace_kit");
  assert.match(api, /offer_kits/, "for-workspace helper should expose offer_kits");
  assert.match(page, /brandsApi\.listForWorkspace/, "brand list should read the legacy for-workspace endpoint");
  assert.match(page, /ensureWorkspaceBrandKit/, "brand list should auto-ensure the singleton workspace kit");
  assert.doesNotMatch(page, /workspace_name/, "brand list should not rely on a non-existent auth workspace_name field");
  assert.doesNotMatch(page, /<form[\s\S]*onSubmit=\{createKit\}/, "brand list must not expose arbitrary create form");
  assert.doesNotMatch(page, /setScopeType|scopeType|scopeId|选择 Offer/, "brand list must not allow offer kit creation");
  assert.doesNotMatch(page, /onDelete=\{deleteKit\}|删除品牌套件/, "brand list must not expose list-level kit deletion");
  assert.match(offers, /ensureOfferBrandKit/, "Offer creation should ensure its offer-level BrandKit");
});

test("BrandKit list cards render color surfaces from real palette data", () => {
  const page = read("frontend/src/app/(dashboard)/content/brands/page.tsx");

  assert.match(page, /buildBrandColorSurface/, "brand list should derive card surface styles from BrandKit colors");
  assert.match(page, /linear-gradient\(135deg/, "multi-color BrandKit cards should render a gradient surface");
  assert.match(page, /palette\.length === 1/, "single-color BrandKit cards should render a single-color surface");
  assert.match(page, /background:\s*colorSurface\.background/, "hero surface background must come from derived color data");
  assert.doesNotMatch(page, /tone === "workspace" \? "bg-blue-600 text-white" : "bg-pink-600 text-white"/, "brand list must not hardcode workspace/offer card colors");
  assert.doesNotMatch(page, /bg-(?:blue|pink|purple|indigo)-600 text-white/, "brand card hero surface must not use hardcoded Tailwind color classes");
});

test("BrandKit detail keeps editing primitives but hides whole-kit destruction", () => {
  const detail = read("frontend/src/app/(dashboard)/content/brands/_components/brand-kit-editor.tsx");

  for (const token of [
    "voicePresets",
    "primaryLogo",
    "alternateLogos",
    "setNamedColor",
    "setNamedFont",
    "fontOptions",
    "suggestVoiceFromFile",
  ]) {
    assert.match(detail, new RegExp(token), `brand detail should expose ${token}`);
  }

  assert.doesNotMatch(detail, /deleteKit|删除品牌套件|确认删除这个品牌套件/, "brand detail should not expose whole-kit deletion");
});

test("BrandKit voice suggestion uses one persistent async job without a success fallback", () => {
  const detail = read("frontend/src/app/(dashboard)/content/brands/_components/brand-kit-editor.tsx");
  const api = read("frontend/src/lib/api/brands.ts");

  for (const token of [
    "createVoiceSuggestionJob",
    "getVoiceSuggestionJob",
    "cancelVoiceSuggestionJob",
    "deleteVoiceSuggestionJob",
    "pollBrandVoiceSuggestion",
    "voice-suggestion-jobs",
  ]) {
    assert.match(api, new RegExp(token), `brands API should expose ${token}`);
  }
  assert.match(detail, /createVoiceSuggestionJob/);
  assert.match(detail, /pollBrandVoiceSuggestion/);
  assert.match(detail, /result\.status !== "completed"/);
  assert.match(detail, /取消生成/);
  assert.doesNotMatch(detail, /brandsApi\.suggestVoice\(/, "shipped UI must not use the synchronous compatibility request");
  assert.doesNotMatch(detail, /setBrandVoice\([^)]*(?:mock|fallback|示例)/i, "failure must not synthesize a voice");
});

test("workshop pages are split into focused components with legacy option surfaces", () => {
  const focusedFiles = [
    "frontend/src/app/(dashboard)/content/_components/studio-shell.tsx",
    "frontend/src/app/(dashboard)/content/_components/topic-studio.tsx",
    "frontend/src/app/(dashboard)/content/_components/script-studio.tsx",
    "frontend/src/app/(dashboard)/content/_components/article-studio.tsx",
    "frontend/src/app/(dashboard)/content/_components/image-studio.tsx",
  ];
  for (const file of focusedFiles) assert.equal(exists(file), true, `${file} should exist`);

  const topic = read("frontend/src/app/(dashboard)/content/_components/topic-studio.tsx");
  for (const token of [
    "appsApi.listLLMOptions",
    "appsApi.topicContextPreview",
    "offersApi.extractText",
    "appsApi.suggestScriptTopic",
    "appsApi.streamTopicStudio",
    "hotspot",
    "topic_plan_id",
    "topic_plan_id",
  ]) {
    assert.match(topic, new RegExp(token.replace("/", "\\/")), `topic studio should expose ${token}`);
  }

  const script = read("frontend/src/app/(dashboard)/content/_components/script-studio.tsx");
  for (const token of [
    "appsApi.listScriptPlatforms",
    "appsApi.listScriptPersonas",
    "appsApi.listScriptStructures",
    "appsApi.listScriptGoals",
    "appsApi.streamScriptWriterBatch",
    "creationsApi.updateSection",
    "creationsApi.refineSections",
    "versionCount",
  ]) {
    assert.match(script, new RegExp(token), `script studio should expose ${token}`);
  }

  const article = read("frontend/src/app/(dashboard)/content/_components/article-studio.tsx");
  for (const token of [
    "content_type !== \"video\"",
    "imageGenerationApi.suggestArticleCover",
    "imageGenerationApi.createArticleCover",
    "imageGenerationApi.uploadReference",
    "creationsApi.updateSection",
    "creationsApi.refineSections",
  ]) {
    assert.match(article, new RegExp(token.replace("!", "\\!")), `article studio should expose ${token}`);
  }

  const image = read("frontend/src/app/(dashboard)/content/_components/image-studio.tsx");
  for (const token of [
    "inspirations",
    "imageGenerationApi.suggestReferences",
    "imageGenerationApi.uploadReference",
    "imageGenerationApi.createBrief",
    "imageGenerationApi.createPoster",
    "imageGenerationApi.refine",
    "imageGenerationApi.lineage",
  ]) {
    assert.match(image, new RegExp(token), `image studio should expose ${token}`);
  }

  const shared = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  for (const token of [
    "knowledgeApi.list",
    "assetsApi.tagAnalytics",
    "imageGenerationApi.uploadReference",
    "extra_uploads",
    'type="file"',
    "灵感",
    "临时参考图",
  ]) {
    assert.match(shared, new RegExp(token.replace(".", "\\.")), `image real page should expose ${token}`);
  }
});

test("The studio route hosts the shared real pages and the retired routes are gone", () => {
  const studioPage = read("frontend/src/app/(dashboard)/content/studio/page.tsx");
  assert.match(studioPage, /TopicStudioRealPage/, "the studio hosts the topic step");
  for (const retired of ["topic", "article", "script"]) {
    assert.equal(
      fs.existsSync(path.join(repoRoot, `frontend/src/app/(dashboard)/content/${retired}/page.tsx`)),
      false,
      `${retired} route should redirect through the studio instead of keeping its own page`,
    );
  }
});

test("Article cover submits once and polls the exact ImageJob without a success fallback", () => {
  const api = read("frontend/src/lib/api/image-generation.ts");
  const shared = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  assert.match(api, /createArticleCoverAndWait/);
  assert.match(api, /const submitted = await imageGenerationApi\.generateCover/);
  assert.match(api, /options\.onUpdate\?\.\(submitted\)/, "the pending job must reach the UI before polling");
  assert.match(api, /return pollImageJob\(submitted\.id,\s*options\)/);
  assert.match(api, /maxPolls = options\.maxPolls \?\? 30/);
  assert.match(api, /intervalMs = options\.intervalMs \?\? 5_000/);
  assert.match(api, /options\.onUpdate\?\.\(job\)/, "every exact-ID reread must update the UI");
  assert.match(api, /job\.status === "completed" \|\| job\.status === "failed"/);
  assert.match(shared, /createArticleCoverAndWait/);
  assert.match(shared, /onUpdate:\s*setCoverJob/, "Article Studio must render pending and processing states");
  assert.match(shared, /imageGenerationApi\.list\(\{[\s\S]{0,120}creation_id:/, "refresh must rediscover the exact persisted cover job");
  assert.match(shared, /pollImageJob\(latestCoverJob\.id/, "refresh must resume exact-ID polling without resubmission");
  assert.match(shared, /job\.status === "failed"/);
  assert.doesNotMatch(api, /catch[\s\S]{0,180}generateCover/, "poll failure must not resubmit the cover");
});
