import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import test from 'node:test';
import vm from 'node:vm';
import axios from 'axios';
import ts from 'typescript';

function loadModule(relativePath, dependencies) {
  const code = ts.transpileModule(readFileSync(new URL(relativePath, import.meta.url), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true },
  }).outputText;
  const context = vm.createContext({ exports: {}, require: (name) => {
    assert.ok(name in dependencies, `Unexpected dependency: ${name}`);
    return dependencies[name];
  } });
  vm.runInContext(code, context);
  return context.exports;
}

test('both strategy generation clients receive a real HTTP result after the normal 15s deadline', async () => {
  const requests = [];
  const timers = [];
  const server = createServer((request, response) => {
    requests.push({ method: request.method, path: request.url });
    timers.push(setTimeout(() => {
      response.writeHead(201, { 'Content-Type': 'application/json' });
      response.end(JSON.stringify({ count: 1, plans: [{ id: 'stub-plan', title: 'stub delayed topic' }] }));
    }, 16_000));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const { createApiInstance } = loadModule('../src/lib/request/core.ts', { axios });
    const contentApi = createApiInstance(`http://127.0.0.1:${server.address().port}`, 'stub');
    const dependencies = {
      '@/lib/request': { contentApi },
      './http': { unwrapData: (response) => response.data },
      './types': { normalizePage: (page) => page },
    };
    const { strategyUnitsApi } = loadModule('../src/lib/api/strategy-units.ts', dependencies);
    const { topicPlansApi } = loadModule('../src/lib/api/topic-plans.ts', dependencies);
    const results = await Promise.all([
      strategyUnitsApi.generateTopics('stub-unit', { count: 1 }),
      topicPlansApi.generateForStrategyUnit('stub-unit', { count: 1 }),
    ]);
    assert.deepEqual(results.map((result) => result.count), [1, 1]);
    assert.equal(contentApi.defaults.timeout, 15000, 'Ordinary queries keep their short timeout');
    assert.deepEqual(requests, [
      { method: 'POST', path: '/api/v1/strategy-units/stub-unit/generate-topics' },
      { method: 'POST', path: '/api/v1/strategy-units/stub-unit/generate-topics' },
    ]);
  } finally {
    timers.forEach(clearTimeout);
    server.closeAllConnections();
    await new Promise((resolve) => server.close(resolve));
  }
});

const page = readFileSync(new URL('../src/app/(dashboard)/content/offers/[id]/page.tsx', import.meta.url), 'utf8');
const ast = ts.createSourceFile('page.tsx', page, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
let declaration;
function findHandler(node) {
  if (ts.isVariableDeclaration(node) && node.name.getText(ast) === 'generateTopics') declaration = node;
  ts.forEachChild(node, findHandler);
}
findHandler(ast);
assert.ok(declaration);
const handler = ts.transpileModule(`const ${declaration.getText(ast)};`, {
  compilerOptions: { target: ts.ScriptTarget.ES2022 },
}).outputText;

async function runHandler(error, refreshError) {
  const calls = [];
  const messages = [];
  const context = vm.createContext({
    selectedUnit: { id: 'stub-unit', channel: 'stub-channel' },
    strategyUnitsApi: { async generateTopics() {
      calls.push('generate');
      if (error) throw error;
      return { count: 2, plans: [{ id: 'stub-1' }, { id: 'stub-2' }] };
    } },
    async refresh() { calls.push('refresh'); if (refreshError) throw refreshError; },
    setWorking(value) { calls.push(['working', value]); },
    setMessage(value) { if (value) messages.push(value); },
    isAxiosError: axios.isAxiosError,
    getApiErrorMessage: () => 'stub backend error',
  });
  vm.runInContext(handler, context);
  await vm.runInContext('generateTopics()', context);
  return { calls, messages };
}

test('strategy UI reports the confirmed result count after rereading', async () => {
  const { calls, messages } = await runHandler();
  assert.equal(calls.filter((call) => call === 'generate').length, 1);
  assert.equal(calls.filter((call) => call === 'refresh').length, 1);
  assert.equal(messages.at(-1).text, '已生成 2 个选题');
});

test('strategy timeout rereads once and leaves the outcome unconfirmed without retrying', async () => {
  const { calls, messages } = await runHandler(new axios.AxiosError('stub timeout', 'ECONNABORTED'));
  assert.equal(calls.filter((call) => call === 'generate').length, 1);
  assert.equal(calls.filter((call) => call === 'refresh').length, 1);
  assert.match(messages.at(-1).text, /生成结果尚未确认/);
  assert.match(messages.at(-1).text, /避免重复提交/);
  assert.equal(messages.at(-1).type, 'error');
});

test('failed timeout reread also stays explicit', async () => {
  const { messages } = await runHandler(new axios.AxiosError('stub timeout', 'ETIMEDOUT'), new Error('stub list unavailable'));
  assert.match(messages.at(-1).text, /列表刷新也未完成/);
  assert.equal(messages.at(-1).type, 'error');
});
