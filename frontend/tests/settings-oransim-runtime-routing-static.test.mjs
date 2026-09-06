import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("settings exposes one scene selector and no obsolete runtime controls", () => {
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");

  for (const obsolete of [
    "精简版面",
    "Compact",
    "isCompact",
    "key: {s.scene_key}",
    "Oransim 环境变量投影",
    "oransimEnvSWR",
    "LLM Provider 决策引擎",
  ]) {
    assert.doesNotMatch(page, new RegExp(obsolete.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  }

  assert.match(page, /handleSceneSelectionChange/);
  assert.match(page, /<NativeSelect/);
  assert.match(page, /OverflowMarquee/);
  assert.match(page, /跟随全局默认/);
});

test("settings exposes only business prediction profiles and inheritance state", () => {
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");
  const settingsApi = read("frontend/src/lib/api/settings.ts");
  const infoTip = read("frontend/src/components/ui/info-tip.tsx");

  assert.match(settingsApi, /effective:\s*PredictionSettingsValues/);
  assert.match(settingsApi, /source:\s*"workspace_override" \| "global_default"/);
  assert.match(page, /快速仿真/);
  assert.match(page, /人格仿真/);
  assert.match(page, /当前生效值/);
  assert.match(page, /当前来源/);
  assert.match(page, /恢复继承/);
  assert.match(page, /SETTINGS_ACCESS_DENIED_MESSAGE/);
  assert.doesNotMatch(page, /process_memory_bytes|inflight_predictions|Oransim|Legacy|Hawkes|OpenCLI/);
  assert.match(infoTip, /aria-label/);
  assert.match(infoTip, /role="tooltip"/);
});

test("settings navigation remains one line and clips safely on narrow screens", () => {
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");
  const overflow = read("frontend/src/components/ui/overflow-marquee.tsx");
  const styles = read("frontend/src/app/globals.css");

  assert.match(page, /whitespace-nowrap/);
  assert.match(page, /truncate/);
  assert.match(page, /overflow-x-auto/);
  assert.match(overflow, /textOverflow:\s*"ellipsis"|text-ellipsis/);
  assert.match(overflow, /data-overflow/);
  assert.match(overflow, /tabIndex=\{overflowDistance > 0 \? 0 : -1\}/);
  assert.match(styles, /\.overflow-marquee:hover/);
  assert.match(styles, /overflow-marquee-scroll/);
});
