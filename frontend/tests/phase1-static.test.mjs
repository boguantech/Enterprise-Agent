import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");
const exists = (relativePath) => fs.existsSync(path.join(repoRoot, relativePath));

const apiFiles = [
  "frontend/src/lib/api/offers.ts",
  "frontend/src/lib/api/brands.ts",
  "frontend/src/lib/api/knowledge.ts",
];

const phase1Pages = [
  "frontend/src/app/(dashboard)/content/offers/page.tsx",
  "frontend/src/app/(dashboard)/content/offers/[id]/page.tsx",
  "frontend/src/app/(dashboard)/content/brands/page.tsx",
  "frontend/src/app/(dashboard)/content/brands/[id]/page.tsx",
  "frontend/src/app/(dashboard)/content/knowledge/page.tsx",
];

test("Phase 1 API helpers exist and use contentApi", () => {
  for (const file of apiFiles) {
    assert.equal(exists(file), true, `${file} should exist`);
    const source = read(file);
    assert.match(source, /contentApi/, `${file} should use contentApi`);
    assert.doesNotMatch(source, /\/api\/v1\/content\//, `${file} must not call future /api/v1/content paths`);
  }
});

test("Phase 1 pages use SWR API helpers instead of inline fetch or mock data", () => {
  for (const file of phase1Pages) {
    const source = read(file);
    assert.match(source, /useSWR/, `${file} should use SWR`);
    assert.doesNotMatch(source, /\bfetch\s*\(/, `${file} should not use inline fetch`);
    assert.doesNotMatch(source, /loadMockData|mockOffers|mockKnowledge|mockScores|mockOffer|mockOverview|mockAssets|mockStrategy|mockMemories/, `${file} should not keep hidden mock data`);
    assert.doesNotMatch(source, /mock_[a-z0-9_]+/i, `${file} should not route or persist mock ids`);
  }
});

test("Phase 1 documentation records runtime path conflicts explicitly", () => {
  const apiDoc = read("docs/Content/07-API契约.md");
  const handover = read("docs/Content/00-AGENT-HANDOVER.md");
  assert.match(apiDoc, /\/api\/v1\/\*/);
  assert.match(handover, /Content 主链/);
  assert.match(handover, /offers\/[[]id[]]|offers\/\[id\]/);
});
