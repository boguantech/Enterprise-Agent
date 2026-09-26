import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

const studioPages = [
  "frontend/src/app/(dashboard)/content/topic/page.tsx",
  "frontend/src/app/(dashboard)/content/script/page.tsx",
  "frontend/src/app/(dashboard)/content/article/page.tsx",
  "frontend/src/app/(dashboard)/content/image/page.tsx",
  "frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx",
];

test("studio pages do not keep inline mock data or simulated generation", () => {
  for (const file of studioPages) {
    const source = read(file);
    assert.doesNotMatch(source, /mockOffers|mockStrategyUnits|mockGenerated|mockRecent|loadMockData/i, `${file} must not keep mock data`);
    assert.doesNotMatch(source, /images\.unsplash|unsplash\.com/i, `${file} must not render stock mock images`);
    assert.doesNotMatch(
      source,
      /setTimeout\s*\([\s\S]{0,800}(?:mock|setCurrentJob|setGenerated|setResult|setHistory|setImageJobs)/i,
      `${file} must not simulate generation results with timers`
    );
    if (/setTimeout\s*\(/.test(source)) {
      assert.match(source, /SCRIPT_BATCH_RESULT_TIMEOUT_MS|markBatchTerminalFailure/, `${file} may only use timers for explicit terminal wait handling`);
    }
  }
});

test("studio page entrypoints delegate to API-backed components", () => {
  for (const file of studioPages.slice(0, 4)) {
    const source = read(file);
    assert.match(source, /StudioRealPage/, `${file} should render the real API-backed studio component`);
    assert.doesNotMatch(source, /fetch\s*\(/, `${file} must not use raw fetch`);
  }
});

test("shared studio component uses existing API helpers and current runtime paths", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  for (const helper of ["offersApi", "strategyUnitsApi", "appsApi", "topicPlansApi", "creationsApi", "imageGenerationApi", "assetsApi"]) {
    assert.match(source, new RegExp(helper), `shared studio component should use ${helper}`);
  }
  assert.doesNotMatch(source, /\/api\/v1\/content\//, "studio component must not call future /api/v1/content paths");
});

test("shared studio component honors strategy_unit_id query and image references", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  assert.match(source, /searchParams\.get\("strategy_unit_id"\)/, "studio base should read strategy_unit_id from URL");
  assert.match(source, /urlStrategyUnitId/, "studio base should keep a URL strategy id");
  assert.match(source, /selectedReferenceAssetIds/, "image studio should track selected reference assets");
  assert.match(source, /reference_asset_ids/, "brief image jobs should send selected reference asset ids");
  assert.match(source, /suggestReferences/, "image studio should use backend reference suggestions");
  assert.match(source, /scope_type:\s*"offer"/, "image studio reference assets should come from offer-scoped Content assets");
});

test("studio option catalogues come from the API, never a silent shipped fallback", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  // Built-in option lists masked API outages with possibly-stale values.
  assert.doesNotMatch(source, /SHIPPED_PLATFORM_OPTIONS/);
  assert.doesNotMatch(source, /SHIPPED_PERSONA_OPTIONS/);
  assert.doesNotMatch(source, /SHIPPED_STRUCTURE_OPTIONS/);
  assert.doesNotMatch(source, /SHIPPED_GOAL_OPTIONS/);
  assert.match(source, /topicPlatformsUnavailable/);
  assert.match(source, /scriptOptionsUnavailable/);
});
