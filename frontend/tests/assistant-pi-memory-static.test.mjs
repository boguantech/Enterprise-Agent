import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("Assistant confirmation, cancellation and Memory governance reuse existing clients", () => {
  const page = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");
  const api = read("frontend/src/lib/api/assistant.ts");

  assert.match(page, /assistantApi\.confirmAction/);
  assert.match(page, /assistantApi\.cancelAction/);
  assert.match(page, /pendingActions\(item\)/);
  assert.match(page, /确认执行/);
  assert.match(page, /取消/);
  assert.match(page, /assistantApi\.acceptMemory/);
  assert.match(page, /assistantApi\.rejectMemory/);
  assert.match(page, /assistantApi\.updateMemory/);
  assert.match(page, /assistantApi\.deleteMemory/);
  assert.match(api, /contentApi\.post<AssistantActionResponse>/);
  assert.doesNotMatch(api, /\bfetch\s*\(/);
  assert.doesNotMatch(api, /assistant_memories/);
});

test("Assistant browser projection does not type server-only action arguments or traces", () => {
  const api = read("frontend/src/lib/api/assistant.ts");
  const page = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");
  const pendingAction = api.match(/export interface AssistantPendingAction \{([\s\S]*?)\n\}/)?.[1] || "";
  assert.doesNotMatch(pendingAction, /\bargs\??:/);
  assert.doesNotMatch(pendingAction, /traceparent/);
  assert.match(page, /if \(item\.role === "tool"\) return false/);
});

test("Assistant and Settings keep current routes and scoped MCP management", () => {
  const api = read("frontend/src/lib/api/assistant.ts");
  const settings = read("frontend/src/app/(dashboard)/settings/page.tsx");
  const settingsApi = read("frontend/src/lib/api/settings.ts");

  assert.match(api, /\/api\/v1\/assistant\/threads/);
  assert.match(settings, /assistant/);
  assert.match(settings, /tool_profiles/);
  assert.match(settings, /workspace_id/);
  assert.match(settingsApi, /\/api\/v1\/settings\/mcp-tokens/);
  assert.doesNotMatch(settings, /localStorage[^\n]*mock/i);
});

test("Assistant SSE starts a W3C trace in the shared stream request helper", () => {
  const stream = read("frontend/src/lib/request/stream.ts");
  assert.match(stream, /crypto\.getRandomValues/);
  assert.match(stream, /traceparent:\s*newTraceparent\(\)/);
  assert.match(stream, /`00-\$\{hex\(traceId\)\}-\$\{hex\(spanId\)\}-01`/);
});

test("Assistant renders assistant replies as safe GFM markdown", () => {
  const page = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");
  const markdown = read("frontend/src/app/(dashboard)/content/assistant/_components/markdown-message.tsx");

  assert.match(page, /MarkdownMessage/);
  assert.match(markdown, /ReactMarkdown/);
  assert.match(markdown, /remarkGfm/);
  assert.match(markdown, /components=\{components\}/);
  assert.doesNotMatch(markdown, /rehypeRaw/);
});

// Transpile the public TSX component in memory; keep the existing Node runner.
async function renderMarkdown(content) {
  const source = read("frontend/src/app/(dashboard)/content/assistant/_components/markdown-message.tsx");
  const compiled = ts.transpileModule(source, {
    compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  }).outputText.replace(/from "([^"]+)"/g, (_, specifier) => `from ${JSON.stringify(import.meta.resolve(specifier))}`);
  const { MarkdownMessage } = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString("base64")}`);
  return renderToStaticMarkup(createElement(MarkdownMessage, { content }));
}

test("Assistant displays unlabelled and incomplete fenced code as block code", async () => {
  for (const content of ["```\n  first\n  second\n```", "```\n  first\n  second"]) {
    const html = await renderMarkdown(content);
    assert.match(html, /<pre[^>]*class="[^"]*bg-slate-900[^"]*">.*<code/s);
    assert.match(html, /  first\n  second\n/);
  }
});

test("Assistant renders CommonMark and GFM into readable semantic elements", async () => {
  const html = await renderMarkdown([
    "# 标题", "", "**粗体** *斜体* ~~删除~~ `行内代码`", "",
    "- 第一项", "- 第二项", "", "1. 有序项", "", "> 引用", "", "---", "",
    "[文档](https://example.com/docs)", "", "![图片](https://example.com/image.png)", "",
    "| 功能 | 状态 |", "| --- | --- |", "| Markdown | 已支持 |", "",
    "- [x] 完成", "- [ ] 待办", "", "```js", "const answer = 42;", "```",
  ].join("\n"));
  for (const fragment of ["<strong>粗体</strong>", "<em>斜体</em>", "<del>删除</del>", "<ul", "<ol", "<blockquote", "<hr", "<table", "<th", "<td"]) {
    assert.ok(html.includes(fragment), `Expected semantic element ${fragment}`);
  }
  assert.match(html, /<h\d[^>]*>标题<\/h\d>/);
  assert.match(html, /<code[^>]*>行内代码<\/code>/);
  assert.match(html, /href="https:\/\/example.com\/docs"[^>]*target="_blank"[^>]*rel="noreferrer"/);
  assert.match(html, /<img[^>]*src="https:\/\/example.com\/image.png"[^>]*alt="图片"/);
  assert.match(html, /<input[^>]*type="checkbox"[^>]*checked=""/);
  assert.match(html, /language-js/);
  assert.match(html, /const answer = 42;/);
});

test("Assistant ignores raw HTML and rejects javascript links", async () => {
  const html = await renderMarkdown('[危险链接](javascript:alert%281%29)\n\n<script>alert(1)</script>\n\n<img src=x onerror=alert(1)>\n\n正常 **正文**');
  assert.doesNotMatch(html, /<script|onerror|javascript:/i);
  assert.match(html, /<strong>正文<\/strong>/);
});
