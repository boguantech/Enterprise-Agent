import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const source = fs.readFileSync(
  path.join(repoRoot, "frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx"),
  "utf8"
);
const imageStudioSource = source.slice(
  source.indexOf("export function ImageStudioRealPage"),
  source.indexOf("function Pager")
);

function indexOfRequired(label, needle = label) {
  const index = imageStudioSource.indexOf(needle);
  assert.notEqual(index, -1, `image studio must render "${label}"`);
  return index;
}

test("image studio left rail follows the mock workflow order", () => {
  const order = [
    ["图片简述"],
    ["图片画面宽高比例"],
    ["一键绘制高保真原创配图"],
    ["知识灵感"],
    ["参考图库", "ReferenceAssetsPanel"],
    ["补充参考", 'block text-sm font-semibold text-slate-700">补充参考'],
  ].map(([label, needle]) => indexOfRequired(label, needle));

  for (let index = 1; index < order.length; index += 1) {
    assert.ok(order[index - 1] < order[index], "left rail sections must follow the image-studio mock order");
  }

  assert.match(source, />参考图库</, "reference assets panel must use the mock gallery heading");
});

test("image studio keeps the primary action in the first desktop viewport", () => {
  assert.match(imageStudioSource, /IMAGE_STUDIO_FIRST_VIEWPORT_TARGET/, "image studio should document the first-viewport layout target");
  assert.ok(
    imageStudioSource.indexOf("一键绘制高保真原创配图") < imageStudioSource.indexOf('block text-sm font-semibold text-slate-700">补充参考'),
    "primary image generation action must appear before optional drawers"
  );
  assert.match(imageStudioSource, /<StudioCard className="overflow-hidden p-0">/, "image controls should share one aligned rail card");
  assert.match(imageStudioSource, /divide-y divide-slate-100/, "the unified rail should separate controls without stacking shadows");
  assert.match(imageStudioSource, /embedded/, "the reference gallery should embed into the unified rail");
});

test("image studio gives the first viewport back to the canvas", () => {
  assert.match(
    imageStudioSource,
    /xl:grid-cols-\[320px_minmax\(0,1fr\)\]/,
    "desktop image studio should use a narrow control rail and a dominant canvas column"
  );
  assert.match(
    imageStudioSource,
    /min-h-\[700px\]/,
    "image canvas should reserve enough vertical space to act as the first-viewport focal point"
  );
  assert.match(imageStudioSource, /近期图片/, "history should be presented as a secondary recent-image strip");
  assert.ok(
    imageStudioSource.indexOf("图片输出") < imageStudioSource.indexOf("近期图片"),
    "canvas output must appear before image history"
  );
});

test("image refinement is a one-line expandable control without a visible label column", () => {
  assert.match(imageStudioSource, /rows=\{1\}/, "refinement should begin as a single line");
  assert.match(imageStudioSource, /h-9 min-h-9[\s\S]*resize-y/, "refinement should align with the action and remain vertically expandable");
  assert.match(imageStudioSource, /inline-flex h-9/, "refinement action should match the input height");
  assert.doesNotMatch(imageStudioSource, />精修指令<\/span>/, "refinement should not render an extra visible label column");
});

test("image studio does not expose technical capability copy", () => {
  for (const forbidden of ["provider", "model", "HTTP", "webhook", "内部 id", "UUID", "默认能力", "供应商", "模型选择"]) {
    assert.doesNotMatch(imageStudioSource, new RegExp(forbidden, "i"), `image studio must not expose technical copy: ${forbidden}`);
  }
});

test("image history thumbnails hide broken image details", () => {
  assert.match(imageStudioSource, /hasImageOutput\(job\)/, "history tiles must only reserve image aspect ratio for completed images");
  assert.doesNotMatch(
    imageStudioSource,
    /alt=\{getImageJobBrief\(job\)\}\s+className="h-full w-full object-cover"/,
    "history thumbnails must not render long prompt text inside broken image icons"
  );
});

test("reference asset cards use the availability projection without a retry chain", () => {
  assert.match(source, /assetHasUsableFile\(asset\)/, "reference cards must gate reuse on the original file projection");
  assert.match(source, /assetHasUsablePreview\(asset\)/, "reference cards must gate image rendering on the preview projection");
  assert.match(source, /assetThumbnailUrl\(asset\.id\)/, "available previews should use the existing thumbnail endpoint");
  assert.doesNotMatch(source, /image\.src = assetFileUrl\(asset\.id\)/, "thumbnail failure must not launch a second file request");
  assert.match(source, /历史文件不可用/, "missing original files must render a stable business state");
  assert.match(source, /disabled=\{!fileAvailable\}/, "file-dependent reference reuse must be disabled");
});
