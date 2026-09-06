import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("topic and script guidance is anchored to the exact offer name", () => {
  const studio = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const topic = studio.slice(studio.indexOf("const topicInstructionPlaceholder"), studio.indexOf("const history", studio.indexOf("const topicInstructionPlaceholder")));
  const script = studio.slice(studio.indexOf("const textTopicPlaceholder"), studio.indexOf("const history", studio.indexOf("const textTopicPlaceholder")));

  assert.match(topic, /base\.selectedOffer\?\.name\?\.trim\(\)/, "topic placeholder should use the product name");
  assert.match(script, /base\.selectedOffer\?\.name\?\.trim\(\)/, "script placeholder should use the product name");
  assert.doesNotMatch(topic, /getOfferContextSummary|getStrategyContextSummary/, "topic placeholder must not leak a clipped description");
  assert.doesNotMatch(script, /getOfferContextSummary|getStrategyContextSummary/, "script placeholder must not leak a clipped description");
});

test("strategy simulation removes redundant navigation and disclaimer copy", () => {
  const source = read("frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx");

  assert.doesNotMatch(source, /ArrowLeft|href="\/content"/, "strategy simulation should not show an up-level control");
  assert.doesNotMatch(source, /评审结论只辅助发布判断/, "the redundant simulation disclaimer should be removed");
  assert.match(source, /NativeSelect/, "strategy filters should use the shared shadcn select");
  assert.doesNotMatch(source, /。/, "strategy simulation interface copy should not use terminal Chinese periods");
});

test("brand assets aligns with enterprise content pages and removes display periods", () => {
  const source = read("frontend/src/app/(dashboard)/content/brands/page.tsx");

  assert.match(source, /max-w-\[1640px\] px-1/, "brand assets should share the enterprise page content origin");
  assert.doesNotMatch(source, /max-w-\[1440px\] px-4 py-6 md:px-8/, "brand assets should not add a second page gutter");
  assert.doesNotMatch(source, /。/, "brand asset list interface copy should not use terminal Chinese periods");
});

test("studio dropdowns use the shared shadcn native select", () => {
  const studio = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const nativeSelect = read("frontend/src/components/ui/native-select.tsx");
  const globals = read("frontend/src/app/globals.css");

  assert.doesNotMatch(studio, /<select\b/, "studio pages should not keep one-off native select markup");
  assert.match(studio, /<NativeSelect/, "studio pages should use the shared select component");
  assert.match(nativeSelect, /focus-visible:ring-3/, "shared select should expose the shadcn focus treatment");
  assert.match(globals, /select:not\(\[multiple\]\):not\(\[data-slot="native-select"\]\)/, "remaining native selects should inherit the same visual baseline");
  assert.match(globals, /@supports \(appearance: base-select\)/, "supported browsers should use the customizable select picker");
  assert.match(
    globals,
    /select:not\(\[multiple\]\):not\(\[data-slot="native-select"\]\),\s*select\[data-slot="native-select"\]:not\(\[multiple\]\)/,
    "base-select must override both the legacy global appearance rule and the shared component"
  );
  assert.match(globals, /::picker\(select\)/, "expanded dropdowns should share the global popover surface");
  assert.match(globals, /option:checked/, "selected options should use the shared brand state");
  assert.match(globals, /position-area:\s*block-end span-inline-end/, "pickers should stay below their controls");
  assert.match(globals, /position-try-fallbacks:\s*none/, "pickers should not flip above the control");
  assert.match(globals, /scrollbar-width:\s*none/, "picker scrollbars should be visually hidden");
  assert.match(globals, /min-height:\s*2\.25rem/, "picker options should use compact rows");
});
