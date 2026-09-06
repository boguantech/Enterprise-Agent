import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("BrandKit logo uploads use the kit's supported asset scope", () => {
  const page = read("frontend/src/app/(dashboard)/content/brands/[id]/page.tsx");
  assert.match(page, /scope_type:\s*kit\.scope_type/);
  assert.match(page, /scope_id:\s*kit\.scope_id/);
  assert.doesNotMatch(page, /scope_type:\s*["']brandkit["']/);
});

test("KOL fit score is rejected client-side with a field-level message", () => {
  const page = read("frontend/src/app/(dashboard)/content/kols/page.tsx");
  assert.match(page, /fitScore\s*<\s*0\s*\|\|\s*fitScore\s*>\s*1/);
  assert.match(page, /<form[^>]*onSubmit=\{submitRelation\}[^>]*noValidate/);
  assert.match(page, /data-testid=["']kol-fit-score-error["']/);
  assert.match(page, /匹配度必须在 0–1 之间/);
});

test("KOL inactive filtering is server-owned and Modal saves have an immediate reentry lock", () => {
  const page = read("frontend/src/app/(dashboard)/content/kols/page.tsx");
  const api = read("frontend/src/lib/api/kols.ts");

  assert.match(api, /activity\?:\s*["']active["']\s*\|\s*["']inactive["']\s*\|\s*["']all["']/);
  assert.match(page, /activity:\s*activeFilter/);
  assert.doesNotMatch(page, /rows\.filter\(\(item\)\s*=>\s*!item\.is_active\)/);
  assert.match(page, /submitLockRef\.current/);
  assert.match(page, /disabled=\{submitting\}/);
  assert.match(page, /提交中/);
  assert.match(page, /该平台账号已存在，请勿重复创建。/);
  assert.match(page, /当前企业已存在该达人合作关系，请勿重复创建。/);
});

test("unsupported Oransim platforms are mapped to stable business copy", () => {
  const http = read("frontend/src/lib/api/http.ts");
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  assert.match(http, /Unsupported Oransim platform/i);
  assert.match(http, /当前渠道暂不支持效果预测/);
  assert.match(page, /data-testid=["']script-history-prediction-error["']/);
  assert.match(page, /toUserFacingErrorMessage\(predictionError/);
});

test("context preview exposes safe layer states without private prompt fields", () => {
  const api = read("frontend/src/lib/api/apps.ts");
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  assert.match(api, /surface\?:\s*["']topic["']\s*\|\s*["']script["']\s*\|\s*["']image["']/);
  assert.match(api, /brandkit:\s*GenerationLayerPreview/);
  assert.match(api, /memory:\s*GenerationLayerPreview/);
  assert.doesNotMatch(api, /brand_voice|memory_text|prompt_text/);
  assert.match(page, /preview\.brandkit/);
  assert.match(page, /preview\.memory/);
  assert.doesNotMatch(page, /contextPreview\.error\s*&&\s*<TopicContextPreviewCard/);
  assert.match(page, /<TopicContextPreviewCard\s+preview=\{contextPreview\.data\}/);
});

test("Topic result and history merge only by persisted id", () => {
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  assert.match(page, /generatedIds\s*=\s*new Set\(generated\.map\(\(plan\)\s*=>\s*plan\.id\)\)/);
  assert.match(page, /!generatedIds\.has\(plan\.id\)/);
  assert.doesNotMatch(page, /generatedTitles|plan\.title\s*===/);
});

test("cover suggestions expose an empty state and clear stale values before retry", () => {
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  assert.match(page, /setCoverBrief\(["']{2}\)/);
  assert.match(page, /setCoverReferences\(\[\]\)/);
  assert.match(page, /data-testid=["']cover-suggestion-empty["']/);
  assert.match(page, /暂无可用封面建议/);
  assert.match(page, /重新获取建议/);
});

test("image mode and reference changes clear transient failure state", () => {
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  assert.match(page, /const changeImageMode/);
  assert.match(page, /setError\(["']{2}\)/);
  assert.match(page, /setReferenceMessage\(["']{2}\)/);
  assert.match(page, /setFailedImageUrls\(new Set\(\)\)/);
  assert.match(page, /onClick=\{\(\) => void changeImageMode\(mode\)\}/);
  assert.match(page, /deleteReferenceUpload/);
});

test("temporary upload deletion stays in the existing image API helper", () => {
  const api = read("frontend/src/lib/api/image-generation.ts");
  assert.match(api, /deleteReferenceUpload/);
  assert.match(api, /contentApi\.delete\(["']\/api\/v1\/image-jobs\/reference-upload["']/);
  assert.doesNotMatch(api, /fetch\(|axios\.create/);
});
