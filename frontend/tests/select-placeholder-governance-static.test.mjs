import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

function assertPromptIsNotSelectable(source, promptPattern, message) {
  const option = new RegExp(`<option\\b(?=[^>]*\\bdisabled\\b)(?=[^>]*\\bhidden\\b)[^>]*>[\\s\\S]*?${promptPattern}[\\s\\S]*?<\\/option>`);
  assert.match(source, option, message);
}

test("pure select prompts are disabled and hidden from option pickers", () => {
  const adminUsers = read("frontend/src/app/(dashboard)/admin/users/page.tsx");
  const knowledge = read("frontend/src/app/(dashboard)/content/knowledge/page.tsx");
  const kols = read("frontend/src/app/(dashboard)/content/kols/page.tsx");
  const offer = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");
  const publish = read("frontend/src/app/(dashboard)/content/publish/page.tsx");
  const studio = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const settings = read("frontend/src/app/(dashboard)/settings/page.tsx");

  assertPromptIsNotSelectable(adminUsers, "选择 Workspace", "workspace prompt must not be an available choice");
  assertPromptIsNotSelectable(knowledge, "选择商品", "knowledge product prompt must not be an available choice");
  assertPromptIsNotSelectable(kols, "请选择达人", "KOL prompt must not be an available choice");
  assertPromptIsNotSelectable(offer, "请选择", "knowledge-derived strategy prompts must not be available choices");
  assertPromptIsNotSelectable(publish, "选择平台账号", "platform-account prompt must not be an available choice");
  assertPromptIsNotSelectable(studio, "选择商品", "studio product prompt must not be an available choice");
  assertPromptIsNotSelectable(settings, "选择审批定义流程", "approval-flow prompt must not be an available choice");
});

test("loading and unavailable status rows cannot be selected", () => {
  const studio = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const settings = read("frontend/src/app/(dashboard)/settings/page.tsx");

  assert.match(studio, /<option\s+value=""\s+disabled>暂无人设选项<\/option>/);
  assert.match(studio, /<option\s+value=\{goalId\}\s+disabled>\{getOptionLabel\(goalId, "暂无目标选项"\)\}<\/option>/);
  assert.match(studio, /<option\s+value=""\s+disabled>暂无可用模板<\/option>/);
  assert.match(settings, /<option\s+disabled>正在读取可用模型<\/option>/);
});

test("semantic empty values stay selectable", () => {
  const contentHome = read("frontend/src/app/(dashboard)/content/page.tsx");
  const simulation = read("frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx");
  const studio = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const settings = read("frontend/src/app/(dashboard)/settings/page.tsx");

  assert.match(contentHome, /<option value="">全部商品<\/option>/);
  assert.match(simulation, /<option value="">全部商品\/服务<\/option>/);
  assert.match(studio, /<option value="">不限渠道<\/option>/);
  assert.match(studio, /<option value="">不绑定创作方向<\/option>/);
  assert.match(settings, /<option value="">跟随全局默认<\/option>/);
});
