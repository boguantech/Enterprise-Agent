import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import test from 'node:test';
import vm from 'node:vm';
import axios from 'axios';
import ts from 'typescript';

function moduleFrom(path, dependencies) {
  const code = ts.transpileModule(readFileSync(new URL(path, import.meta.url), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true },
  }).outputText;
  const context = vm.createContext({ exports: {}, require: (name) => dependencies[name] });
  vm.runInContext(code, context);
  return context.exports;
}

test('cover suggestion survives a 16-second synchronous response using the existing request layer', async () => {
  let timer;
  const server = createServer((_request, response) => {
    timer = setTimeout(() => {
      response.writeHead(200, { 'Content-Type': 'application/json' });
      response.end(JSON.stringify({ brief: 'stub cover', tags: ['stub'], suggested_asset_ids: ['stub-asset'], aspect_ratio: '1:1' }));
    }, 16_000);
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const { createApiInstance } = moduleFrom('../src/lib/request/core.ts', { axios });
    const contentApi = createApiInstance(`http://127.0.0.1:${server.address().port}`, 'stub');
    const { imageGenerationApi } = moduleFrom('../src/lib/api/image-generation.ts', {
      '@/lib/request': { contentApi }, './http': { unwrapData: (response) => response.data },
      './types': { normalizePage: (page) => page },
    });
    const result = await imageGenerationApi.suggestArticleCover('stub-creation');
    assert.equal(result.brief, 'stub cover');
    assert.equal(contentApi.defaults.timeout, 15000);
  } finally {
    clearTimeout(timer);
    server.closeAllConnections();
    await new Promise((resolve) => server.close(resolve));
  }
});

const source = readFileSync(new URL('../src/app/(dashboard)/content/_components/studio-real-pages.tsx', import.meta.url), 'utf8');
const ast = ts.createSourceFile('page.tsx', source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
let declaration;
const buttons = [];
function visit(node) {
  if (ts.isVariableDeclaration(node) && node.name.getText(ast) === 'suggestArticleCover') declaration = node;
  if (ts.isJsxElement(node) && node.openingElement.tagName.getText(ast) === 'button' &&
      node.openingElement.attributes.getText(ast).includes('onClick={suggestArticleCover}')) buttons.push(node);
  ts.forEachChild(node, visit);
}
visit(ast);
assert.ok(declaration);
const handler = ts.transpileModule(`const ${declaration.getText(ast)};`, { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText;

function harness() {
  let resolve, reject;
  const pending = new Promise((yes, no) => { resolve = yes; reject = no; });
  const state = { calls: 0, busy: '', brief: '', references: [], empty: false, error: '' };
  const context = vm.createContext({
    currentCreation: { id: 'stub-creation' }, mode: 'article', platformId: 'stub', busyId: '',
    coverSuggestionPendingRef: { current: false },
    imageGenerationApi: { suggestArticleCover() { state.calls++; return pending; } },
    setBusyId: (v) => { state.busy = v; }, setError: (v) => { state.error = v; },
    setCoverBrief: (v) => { state.brief = v; }, setCoverReferences: (v) => { state.references = [...v]; },
    setCoverSuggestionEmpty: (v) => { state.empty = v; }, getApiErrorMessage: () => 'stub failed',
  });
  vm.runInContext(handler, context);
  return { state, resolve, reject, run: () => vm.runInContext('suggestArticleCover()', context) };
}

test('rapid repeated clicks issue one suggestion and preserve the server reference fields', async () => {
  const h = harness();
  const first = h.run();
  const second = h.run();
  assert.equal(h.state.calls, 1);
  assert.equal(h.state.busy, 'suggest-cover');
  h.resolve({ brief: ' stub cover ', tags: ['oat'], suggested_asset_ids: ['stub-asset'] });
  await Promise.all([first, second]);
  assert.equal(h.state.brief, 'stub cover');
  assert.deepEqual(h.state.references, ['stub-asset']);
  assert.equal(h.state.busy, '');
});

test('failure releases the pending guard without automatic retry', async () => {
  const h = harness();
  const call = h.run();
  h.reject(new Error('stub timeout'));
  await call;
  assert.equal(h.state.calls, 1);
  assert.equal(h.state.busy, '');
  assert.equal(h.state.error, 'stub failed');
  await h.run();
  assert.equal(h.state.calls, 2, 'An explicit later click is allowed after failure');
});

test('both suggestion buttons disable during pending work and expose loading copy', () => {
  assert.equal(buttons.length, 2);
  for (const button of buttons) {
    assert.match(button.openingElement.attributes.getText(ast), /disabled=\{Boolean\(busyId\)\}/);
    assert.match(button.getText(ast), /正在获取建议/);
  }
});

test('an explicitly unstarted prediction is never displayed as queued', () => {
  const functions = ast.statements.filter((node) => ts.isFunctionDeclaration(node) &&
    ['getPredictionStatusLabel', 'getPredictionStatusTone'].includes(node.name?.text));
  const code = ts.transpileModule(functions.map((node) => node.getText(ast)).join('\n'), {
    compilerOptions: { target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const context = vm.createContext({});
  vm.runInContext(code, context);
  assert.equal(context.getPredictionStatusLabel('not_started'), '预测未启动');
  assert.equal(context.getPredictionStatusTone('not_started'), 'text-slate-500');
  assert.equal(context.getPredictionStatusLabel('pending'), '预测排队中');
});
