import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';
import { AxiosError, isAxiosError } from 'axios';

const source = readFileSync(new URL('../src/lib/api/dam.ts', import.meta.url), 'utf8');
const script = ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
}).outputText;

function createHarness(status = 204, loseConfirmResponse = false) {
  const calls = [];
  const readStatus = loseConfirmResponse === 'ready' ? 'ready' : 'pending';
  const policy = { task_id: 'stub-task', upload_url: 'https://storage.invalid/stub', fields: { key: 'stub-object', policy: 'stub-policy' } };
  const file = new Blob(['stub-image'], { type: 'image/png' });
  const session = { workspaceId: 'stub-workspace', key: 'stub-submission', stored: false };
  const exports = {};
  const context = vm.createContext({
    exports, FormData, Date, crypto: { randomUUID: () => 'stub-renewal' },
    require: (name) => name === 'axios' ? { isAxiosError } : ({ damApi: {
      async post(path, body, options) {
        calls.push([path.endsWith('/confirm') ? 'confirm' : path.endsWith('/policy') ? 'renew' : 'create', options.headers['Idempotency-Key']]);
        if (!path.endsWith('/confirm')) return { data: { data: policy } };
        if (loseConfirmResponse) {
          const forbidden = loseConfirmResponse === 403;
          loseConfirmResponse = false;
          throw new AxiosError(forbidden ? 'stub forbidden' : 'stub confirmation response lost',
            forbidden ? 'ERR_BAD_REQUEST' : 'ECONNABORTED', undefined, undefined, forbidden ? { status: 403 } : undefined);
        }
        return { data: { data: {} } };
      },
      async get() { calls.push(['read']); return { data: { data: { status: readStatus } } }; },
    } }),
    async fetch(url, options) {
      assert.equal(url, policy.upload_url);
      assert.equal(options.method, 'POST');
      const form = options.body;
      assert.deepEqual([...form.keys()], [...Object.keys(policy.fields), 'file']);
      for (const [key, value] of Object.entries(policy.fields)) assert.equal(form.get(key), value);
      assert.equal(await form.get('file').text(), 'stub-image');
      calls.push(['store']);
      const code = status; status = 204;
      return { ok: code < 300, status: code, text: async () => '<Code>AccessDenied</Code>' };
    },
  });
  vm.runInContext(script, context);
  return { calls, session, file, run: () => exports.uploadDamFile(session, file, { resource_type: 'media' }) };
}

test('lost confirmation response resumes the same task without storing the object twice', async () => {
  const ready = createHarness(204, 'ready');
  await ready.run();
  assert.deepEqual(ready.calls, [
    ['create', 'stub-submission'], ['store'], ['confirm', 'dam-upload-confirm:stub-task'], ['read'],
  ]);
  const forbidden = createHarness(204, 403);
  await assert.rejects(forbidden.run(), /stub forbidden/);
  assert.deepEqual(forbidden.calls, [
    ['create', 'stub-submission'], ['store'], ['confirm', 'dam-upload-confirm:stub-task'],
  ]);
  const h = createHarness(204, true);
  await assert.rejects(h.run(), /response lost/);
  await h.run();
  assert.deepEqual(h.calls, [
    ['create', 'stub-submission'], ['store'], ['confirm', 'dam-upload-confirm:stub-task'], ['read'],
    ['read'], ['confirm', 'dam-upload-confirm:stub-task'],
  ]);
});

test('storage rejection never confirms; retry keeps the task and sends only signed fields', async () => {
  const h = createHarness(403);
  await assert.rejects(h.run(), /403/);
  assert.equal(h.session.stored, false);
  h.session.policy.expire_at = '2000-01-01T00:00:00Z';
  await h.run();
  assert.deepEqual(h.calls, [
    ['create', 'stub-submission'], ['store'], ['read'], ['renew', 'stub-renewal'], ['store'], ['confirm', 'dam-upload-confirm:stub-task'],
  ]);
  Object.defineProperty(h.file, 'size', { value: 500 * 1024 * 1024 + 1 });
  const previousCalls = h.calls.length;
  await assert.rejects(h.run(), /500 MiB/);
  assert.equal(h.calls.length, previousCalls, 'oversized metadata is rejected before any request');
});
