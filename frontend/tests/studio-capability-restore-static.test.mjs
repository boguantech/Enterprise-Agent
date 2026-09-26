import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("login defaults to the real acceptance account", () => {
  const source = read("frontend/src/app/(auth)/login/page.tsx");
  assert.match(source, /\[email, setEmail\] = useState\(""\)/);
  assert.match(source, /\[password, setPassword\] = useState\(""\)/);
});

test("studio controls are visible without internal scrollboxes or disclosure widgets", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  for (const forbidden of [
    "xl:overflow-y-auto",
    "overflow-y-auto",
    "overflow-x-auto",
    "<details",
    "<summary",
  ]) {
    assert.doesNotMatch(source, new RegExp(forbidden.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")), `${forbidden} should not remain in studio shell`);
  }

  assert.match(source, /StudioParameterBar/, "studio should expose a shared parameter bar");
  assert.match(source, /appsApi\.listScriptPlatforms/, "studio should read backend platform options");
  assert.match(source, /appsApi\.listScriptPersonas/, "studio should read backend persona options");
  assert.match(source, /appsApi\.listScriptStructures/, "studio should read backend structure options");
  assert.match(source, /appsApi\.listScriptGoals/, "studio should read backend goal options");
});

test("topic channel selector is backed by all script platforms", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  assert.match(source, /topicPlatformOptions/, "topic studio should keep a platform-backed option list");
  assert.doesNotMatch(source, /<option value="douyin">抖音<\/option>\s*<option value="xiaohongshu">小红书<\/option>\s*<option value="wechat_video">视频号<\/option>/);
});

test("topic studio hides internal generation state and exposes saved-plan cleanup", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  for (const forbidden of ["record.phase", "阶段：", "calling_llm", "preparing", "FAQ", "🤖", "🐦"]) {
    assert.doesNotMatch(source, new RegExp(forbidden), `topic studio must not expose internal or adapter copy: ${forbidden}`);
  }

  assert.match(source, /topicPlansApi\.delete/, "topic studio should expose real deletion for saved topic plans");
  assert.match(source, /删除选题/, "topic studio should label saved-plan deletion in business Chinese");
});

test("article and script studios use business-facing generation copy", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const textStudio = source.slice(source.indexOf("function TextStudioRealPage"), source.indexOf("function BatchPredictionList"));

  for (const forbidden of ["AI 自动推荐选题", "帮助 AI", "AI 将自动", "AI 将输出", "AI 重写", "封面 brief"]) {
    assert.doesNotMatch(textStudio, new RegExp(forbidden), `text studios must not expose internal generation copy: ${forbidden}`);
  }

  for (const expected of ["自动推荐选题", "系统将结合商品卖点", "重新组织段落", "封面说明"]) {
    assert.match(textStudio, new RegExp(expected), `text studios should use business-facing copy: ${expected}`);
  }
});

test("studio option labels are resolved through migrated Chinese i18n instead of raw ids", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  assert.match(source, /STUDIO_OPTION_I18N_ZH/, "studio should carry migrated zh labels for backend option ids");
  assert.match(source, /getOptionLabel/, "studio should use a shared option label resolver");
  assert.match(source, /getLanguageLabel/, "studio should localize language labels through the same display layer");

  for (const internalValue of [
    "douyin",
    "wechat_gzh",
    "friendly_storyteller",
    "hook_body_cta",
    "reach_growth",
    "text_post",
    "article cover",
    "pending",
    "done",
  ]) {
    assert.doesNotMatch(
      source,
      new RegExp(`>\\{[^}]*\\|\\|\\s*["']?${internalValue}["']?\\}<|>\\{[^}]*\\.${internalValue}\\}<`),
      `${internalValue} should not be used as a visible fallback`
    );
  }

  assert.doesNotMatch(source, />\{platform\.name\}<|>\{persona\.name\}<|>\{goal\.name\}<|>\{structure\.name\}</);
  assert.doesNotMatch(source, />\{plan\.channel\}</);
  assert.doesNotMatch(source, />\{creation\.content_type \|\| "creation"\}</);
  assert.doesNotMatch(source, />\{status \|\| "-"\}</);
});
