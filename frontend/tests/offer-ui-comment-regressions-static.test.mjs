import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("Offer creation never exposes model thinking or raw knowledge keys", () => {
  const offers = read("frontend/src/app/(dashboard)/content/offers/page.tsx");
  const wizard = offers.slice(offers.indexOf("function CreateWizardModal"), offers.indexOf("function EmptyState"));

  assert.doesNotMatch(wizard, /StreamThinkingPanel/, "Offer inference must not render provider thinking events");
  assert.doesNotMatch(wizard, /\?\? group/, "knowledge labels must never fall back to a raw backend key");
  assert.match(offers, /knowledgeTypeLabel/, "Offer knowledge labels should use the shared business mapping");
});

test("Offer detail removes implementation copy and redundant workspace filler", () => {
  const detail = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");

  assert.doesNotMatch(detail, /后端/, "Offer detail must not expose implementation ownership");
  assert.doesNotMatch(detail, /商品资料已接入当前工作空间/, "Offer header must not render redundant workspace filler");
});

test("Offer coverage and knowledge types use centralized Chinese business labels", () => {
  const detail = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");
  const labels = read("frontend/src/lib/content-labels.ts");

  assert.match(detail, /offerCoverageMissingLabel\(item\)/, "coverage gaps should not collapse into one fallback label");
  assert.match(labels, /pain_point: "用户痛点"/, "internal knowledge keys need a stable Chinese mapping");
  assert.doesNotMatch(detail, /knowledge_type\]\s*\?\?\s*item\.knowledge_type/, "raw knowledge keys must not reach the UI");
});

test("Strategy creation opens a real modal and reads targeting choices from offer knowledge", () => {
  const detail = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");
  const strategy = detail.slice(detail.indexOf("function StrategyTab"), detail.indexOf("function BrandKitTab"));

  assert.match(strategy, /setFormOpen\(true\)/, "the New button should cause an observable modal transition");
  assert.match(strategy, /uniqueKnowledgeTitles\([\s\S]*?knowledgeItems,[\s\S]*?"audience"/, "audience choices should come from knowledge");
  assert.match(strategy, /uniqueKnowledgeTitles\([\s\S]*?knowledgeItems,[\s\S]*?"scenario"/, "scenario choices should come from knowledge");
  assert.match(strategy, /knowledgeChannelOptions\(knowledgeItems/, "channel choices should be extracted from knowledge signals");
  assert.doesNotMatch(strategy, /placeholder="渠道，例如/, "channel must not remain an unconstrained free-text field");
});

test("Offer list uses the shared pager and its selected API page", () => {
  const offers = read("frontend/src/app/(dashboard)/content/offers/page.tsx");
  const pager = read("frontend/src/components/ui/pager.tsx");

  assert.match(offers, /const \[offerPageNumber, setOfferPageNumber\] = useState\(1\)/, "Offer page must own the selected page");
  assert.match(offers, /offersApi\.list\(\{ workspace_id: workspaceId, page: offerPageNumber, page_size: OFFER_PAGE_SIZE \}\)/, "Offer request must use the selected page");
  assert.match(offers, /<Pager[\s\S]*?onPage=\{setOfferPageNumber\}/, "Offer list must render the common pager");
  assert.match(offers, /const handleCreated = \(\) => \{[\s\S]*?setOfferPageNumber\(1\)/, "a changed result set must return to the first page");
  assert.match(pager, /const totalPages = Math\.max\(1, Math\.ceil\(total \/ pageSize\)\)/, "shared pager must calculate legal page bounds");
});
