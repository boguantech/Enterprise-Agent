import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const page = readFileSync(new URL('../src/app/(dashboard)/dam/page.tsx', import.meta.url), 'utf8');
const ast = ts.createSourceFile('page.tsx', page, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
const uploadFunction = ast.statements.find((statement) =>
  ts.isFunctionDeclaration(statement) && statement.name?.text === 'runUploadTask');
assert.ok(uploadFunction, 'Exercise the actual media upload function');
const script = ts.transpileModule(uploadFunction.getText(ast), {
  compilerOptions: { target: ts.ScriptTarget.ES2022 },
}).outputText;

function createHarness(status = 204) {
  const calls = [];
  const toasts = [];
  // Explicit stub fields: no real credentials, policy, signature, or object URL.
  const policy = { task_id: 'stub-task', upload_url: 'https://storage.invalid/stub', fields: { key: 'stub-object', policy: 'stub-policy' } };
  const file = new Blob(['stub-image'], { type: 'image/png' });
  const context = vm.createContext({
    FormData,
    console: { error() {} },
    damService: { async confirmUploadTask(workspaceId, taskId) { calls.push(['confirm', workspaceId, taskId]); } },
    async fetch(url, options) {
      assert.equal(url, policy.upload_url);
      assert.equal(options.method, 'POST');
      const form = options.body;
      const unsignedFields = [...form.keys()].filter((key) => key !== 'file' && !(key in policy.fields));
      calls.push(['post', unsignedFields]);
      // S3 POST rejects form fields absent from the signed policy contract.
      if (unsignedFields.length) return { ok: false, status: 403 };
      for (const [key, value] of Object.entries(policy.fields)) assert.equal(form.get(key), value);
      assert.equal(await form.get('file').text(), 'stub-image');
      return { ok: status >= 200 && status < 300, status };
    },
  });
  vm.runInContext(script, context);
  return {
    calls, toasts,
    run: () => context.runUploadTask('stub-workspace', policy, file,
      (busy) => calls.push(['busy', busy]), (message) => toasts.push(message),
      async () => calls.push(['reload'])),
  };
}

test('media upload sends only signed fields and file; 204 confirms then rereads', async () => {
  const harness = createHarness();
  assert.equal(await harness.run(), true);
  assert.deepEqual(harness.calls, [
    ['post', []], ['confirm', 'stub-workspace', 'stub-task'], ['reload'], ['busy', false],
  ]);
  assert.deepEqual(harness.toasts, ['素材上传完成，已写入素材库。']);
});

test('storage rejection never confirms or reports a successful upload', async () => {
  const harness = createHarness(403);
  assert.equal(await harness.run(), false);
  assert.deepEqual(harness.calls, [['post', []], ['busy', false]]);
  assert.equal(harness.toasts.length, 1);
  assert.match(harness.toasts[0], /素材上传未完成/);
});
