import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("offer creation follows the legacy three-step interaction while keeping the atomic command", () => {
  const source = read("frontend/src/app/(dashboard)/content/offers/page.tsx");

  for (const required of [
    "创建商品/服务的营销画像",
    "基本信息",
    "智能填充",
    "确认创建",
    "选择向客户提供价值的方式，而非行业分类",
    "offersApi.createWithKnowledge",
  ]) {
    assert.match(source, new RegExp(required.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")), `offer wizard should include ${required}`);
  }

  assert.match(source, /offerTypeChoices\.map/, "offer types should use selectable cards instead of a generic select");
  assert.match(source, /<FileExtractDropzone/, "offer creation should use the shared extraction dropzone");
});

test("offer and knowledge file extraction share the legacy full-width upload component", () => {
  const offers = read("frontend/src/app/(dashboard)/content/offers/page.tsx");
  const knowledge = read("frontend/src/app/(dashboard)/content/knowledge/page.tsx");
  const dropzone = read("frontend/src/app/(dashboard)/content/_components/file-extract-dropzone.tsx");

  assert.match(offers, /FileExtractDropzone/, "offers should reuse the extraction dropzone");
  assert.match(knowledge, /FileExtractDropzone/, "knowledge should reuse the extraction dropzone");
  assert.match(dropzone, /h-20 w-full/, "the shared upload control should use the legacy long rectangle");
  assert.match(dropzone, /border-2 border-dashed/, "the shared upload control should expose a clear drop target");
});
