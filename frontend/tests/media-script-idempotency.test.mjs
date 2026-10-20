import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import test from 'node:test';
import vm from 'node:vm';
import axios from 'axios';
import ts from 'typescript';

test('media link operations use distinct keys and explicit retries preserve the key', async () => {
  const calls = [];
  const damApi = axios.create({ adapter: async (config) => {
    calls.push({ key: config.headers.get('Idempotency-Key'), body: JSON.parse(config.data) });
    return { status: 200, config, headers: {}, data: { data: JSON.parse(config.data) } };
  } });
  const source = readFileSync(new URL('../src/lib/api/dam.ts', import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS } }).outputText;
  const context = vm.createContext({ exports: {}, crypto: { randomUUID }, require: () => ({ damApi }) });
  vm.runInContext(code, context);
  const link = context.exports.damService.linkMediaScripts;
  for (const ids of [['local'], ['local', 'content'], [], ['local']]) {
    assert.deepEqual(await link('stub-workspace', 'stub-media', ids), ids);
  }
  assert.equal(new Set(calls.map((call) => call.key)).size, 4);
  assert.ok(calls.every((call) => call.key && call.key.length <= 160));
  const retryKey = randomUUID();
  await link('stub-workspace', 'stub-media', ['content'], retryKey);
  await link('stub-workspace', 'stub-media', ['content'], retryKey);
  assert.equal(calls[4].key, retryKey);
  assert.deepEqual(calls[5], calls[4]);
});
