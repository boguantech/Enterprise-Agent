import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import axios from 'axios';
import ts from 'typescript';

const source = readFileSync(new URL('../src/app/(dashboard)/content/page.tsx', import.meta.url), 'utf8');
const ast = ts.createSourceFile('page.tsx', source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
const nodes = ast.statements.filter((node) =>
  (ts.isFunctionDeclaration(node) && ['QueueView', 'labelPublishStatus', 'getReviewStatusConfig'].includes(node.name?.text)) ||
  (ts.isVariableStatement(node) && node.declarationList.declarations.some((d) => d.name.getText(ast) === 'publishStatusConfigMap')));
const queueCode = ts.transpileModule(nodes.map((node) => node.getText(ast)).join('\n'), {
  compilerOptions: { target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React },
}).outputText;
function renderQueue(approval_status) {
  const context = vm.createContext({ React, Link: 'a', jobTitle: () => 'stub review' });
  vm.runInContext(queueCode, context);
  return renderToStaticMarkup(context.QueueView({ loading: false, error: null, jobs: [{
    id: 'stub-job', review_status: 'delivered', approval_status, dispatch_status: 'not_requested',
  }] }));
}

test('confirmed approval controls the queue badge while delivery stays delivered', () => {
  const html = renderQueue('confirmed');
  assert.match(html, /送审 已送达 \/ 审批 审核通过/);
  assert.doesNotMatch(html, /审核中/);
  assert.match(html, /text-emerald-600/);
});
test('rejected approval controls the queue badge', () => {
  const html = renderQueue('rejected');
  assert.doesNotMatch(html, /审核中/);
  assert.match(html, /已驳回/);
});
test('delivered content awaiting an approval remains under review', () => {
  assert.match(renderQueue('pending'), /审核中/);
});

test('DAM pending query excludes approved history before page totals are computed', async () => {
  const tasks = [
    { review_task_id: 'stub-pending', status: 'pending_review', target_type: 'script' },
    { review_task_id: 'stub-approved', status: 'approved', target_type: 'script' },
  ];
  const damApi = axios.create({ adapter: async (config) => {
    const query = new URL(damApi.getUri(config), 'https://stub.invalid').searchParams;
    assert.equal(query.get('review_status'), 'pending_review');
    assert.equal(query.has('status'), false);
    assert.equal(query.get('page'), '1');
    assert.equal(query.get('page_size'), '100');
    const matching = tasks.filter((task) => task.status === query.get('review_status'));
    return { status: 200, headers: {}, config, data: { data: matching, total: matching.length } };
  } });
  const code = ts.transpileModule(readFileSync(new URL('../src/lib/api/dam.ts', import.meta.url), 'utf8'), {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
  }).outputText;
  const context = vm.createContext({ exports: {}, require: () => ({ damApi }) });
  vm.runInContext(code, context);
  const response = await context.exports.damService.getReviewTasks({ workspace_id: 'stub-workspace', status: 'pending_review', page: 1, page_size: 100 });
  assert.equal(response.total, 1);
  assert.deepEqual(Array.from(response.data, (task) => task.id), ['stub-pending']);
});

test('DAM detail reread removes a concurrently approved task from pending work', async () => {
  const auditSource = readFileSync(new URL('../src/app/(dashboard)/dam/audits/page.tsx', import.meta.url), 'utf8');
  const auditAst = ts.createSourceFile('audits.tsx', auditSource, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  let handler;
  function visit(node) {
    if (ts.isVariableDeclaration(node) && node.name.getText(auditAst) === 'handleSelectAudit') handler = node;
    ts.forEachChild(node, visit);
  }
  visit(auditAst);
  assert.ok(handler);
  const code = ts.transpileModule(`const ${handler.getText(auditAst)};`, { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText;
  const item = { id: 'stub-task', status: 'pending_review', details: {} };
  let selected, pending = [item];
  const context = vm.createContext({
    workspaceId: 'stub-workspace',
    statusFilter: 'pending_review',
    damService: { getReviewTaskDetail: async () => ({ status: 'approved' }) },
    setSelectedAudit: (value) => { selected = typeof value === 'function' ? value(selected) : value; },
    setAudits: (value) => { pending = value(pending); },
    setShowRejectForm() {},
    setVideoPreview() {},
    triggerToast() { assert.fail('No error toast expected'); }, console,
  });
  vm.runInContext(code, context);
  context.item = item;
  await vm.runInContext('handleSelectAudit(item)', context);
  assert.equal(selected.status, 'approved');
  assert.equal(pending.length, 0);
});

test('DAM detail reread keeps an approved history row visible in the approved tab', async () => {
  const auditSource = readFileSync(new URL('../src/app/(dashboard)/dam/audits/page.tsx', import.meta.url), 'utf8');
  const auditAst = ts.createSourceFile('audits.tsx', auditSource, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  let handler;
  function visit(node) {
    if (ts.isVariableDeclaration(node) && node.name.getText(auditAst) === 'handleSelectAudit') handler = node;
    ts.forEachChild(node, visit);
  }
  visit(auditAst);
  const code = ts.transpileModule(`const ${handler.getText(auditAst)};`, { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText;
  const item = { id: 'stub-approved', status: 'approved', details: {} };
  let pending = [item];
  const context = vm.createContext({
    workspaceId: 'stub-workspace',
    statusFilter: 'approved',
    damService: { getReviewTaskDetail: async () => ({ status: 'approved' }) },
    setSelectedAudit() {},
    setAudits: (value) => { pending = value(pending); },
    setShowRejectForm() {},
    setVideoPreview() {},
    triggerToast() { assert.fail('No error toast expected'); }, console,
  });
  vm.runInContext(code, context);
  context.item = item;
  await vm.runInContext('handleSelectAudit(item)', context);
  assert.equal(pending.length, 1);
});
