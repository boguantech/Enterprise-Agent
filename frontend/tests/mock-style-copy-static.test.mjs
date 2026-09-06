import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("AI workshop pages use the mock layout language while keeping user-facing copy clean", () => {
  const studio = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  for (const token of [
    "创作上下文",
    "商品完整度",
    "知识沉淀",
    "绑定素材",
    "行业实时热点/背景输入",
    "外部爆款脚本/热点引入",
    "智能推荐参考图",
    "参考图库",
    "补充参考",
    "近期图片",
    "一键批量生成分镜脚本",
    "一键生成结构化图文",
    "一键绘制高保真原创配图",
  ]) {
    assert.match(studio, new RegExp(token), `studio page should expose mock-style copy: ${token}`);
  }

  for (const forbidden of ["ROI P50", "image-jobs", "NextJS", "Oransim", "Prompt"]) {
    assert.doesNotMatch(studio, new RegExp(forbidden), `studio page should not expose technical copy: ${forbidden}`);
  }

  const http = read("frontend/src/lib/api/http.ts");
  for (const forbidden of ["Invalid API Key", "AuthenticationError", "bad_response_status_code"]) {
    assert.match(http, /toUserFacingErrorMessage/, "API errors should pass through a user-facing sanitizer");
    assert.doesNotMatch(studio, new RegExp(forbidden), `studio page should not expose provider error copy: ${forbidden}`);
  }
});

test("image studio follows the mock two-column workbench instead of a long narrow stack", () => {
  const studio = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const imageSection = studio.slice(studio.indexOf("export function ImageStudioRealPage"), studio.indexOf("function Pager"));

  assert.match(imageSection, /xl:grid-cols-\[320px_minmax\(0,1fr\)\]/, "image studio must use the remocked fixed control rail and wide canvas grid");
  assert.match(imageSection, /min-h-\[700px\]/, "image studio result canvas must dominate the first desktop viewport");
  assert.match(imageSection, /图片输出/, "image studio should label the right side as the primary image canvas");
  assert.match(studio, /const referenceChoices = [\s\S]*\.slice\(0,\s*4\)/, "reference assets should be curated on-page instead of dumping every image");
  assert.match(studio, /selectedChoices[\s\S]*suggestedChoices[\s\S]*libraryChoices/, "reference assets should be chosen from selected, suggested, and library-backed sources");
  assert.match(imageSection, /aspect-\[9\/16\]/, "history and reference tiles should preserve the mock image ratio");
  assert.match(imageSection, /imageGenerationApi\.suggestReferences/, "image studio must use the real reference suggestion endpoint");
  assert.match(imageSection, /assetsApi\.get/, "image studio must hydrate suggested reference assets before rendering thumbnails");
  assert.match(imageSection, /imageGenerationApi\.uploadReference/, "image studio must support temporary local reference upload");
  assert.match(imageSection, /assetsApi\.upload/, "image studio must support saving local references into the asset library");
  assert.doesNotMatch(imageSection, /知识库视觉推荐词|buildImageInspirations|compactImageChipLabel/, "image studio must not treat text inspirations as image references");
  assert.doesNotMatch(imageSection, /<StrategyContextCard/, "image studio should not prepend the generic context card stack");
  assert.doesNotMatch(imageSection, /<div className="mt-1 truncate text-\[10px\] text-slate-400">\{job\.id\}<\/div>/, "image history must not visibly expose internal job ids");
});

test("creation center and BrandKit pages avoid audit and technical product words", () => {
  const creationCenter = read("frontend/src/app/(dashboard)/content/page.tsx");
  const brandList = read("frontend/src/app/(dashboard)/content/brands/page.tsx");
  const brandDetail = read("frontend/src/app/(dashboard)/content/brands/[id]/page.tsx");

  for (const token of ["内容工坊", "创作列表", "审核队列", "提交审核", "写图文", "写脚本"]) {
    assert.match(creationCenter, new RegExp(token), `creation center should keep mock-style action: ${token}`);
  }

  for (const forbidden of ["提审", "Creation ", "MCP 外部代理", "DAM 审核", "真实接口"]) {
    assert.doesNotMatch(creationCenter, new RegExp(forbidden), `creation center should not expose audit/technical copy: ${forbidden}`);
  }

  for (const forbidden of ["BrandKits", "Brand Voice", "Brand Visual Specification Poster", "MERCHANT LEVEL", "OFFER LEVEL"]) {
    assert.doesNotMatch(`${brandList}\n${brandDetail}`, new RegExp(forbidden), `brand pages should not expose technical copy: ${forbidden}`);
  }
});
