import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import axios from 'axios';
import ts from 'typescript';

const source = readFileSync(new URL('../src/lib/api/knowledge.ts', import.meta.url), 'utf8');
const compiled = ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
}).outputText;

async function queryFor(params) {
  let query;
  // Real Axios serialization; adapter stub avoids network and business data.
  const contentApi = axios.create({ adapter: async (config) => {
    query = new URL(contentApi.getUri(config), 'https://stub.invalid').searchParams;
    return { data: { items: [], total: 0, page: 1, page_size: 8 }, status: 200, headers: {}, config };
  } });
  const context = vm.createContext({
    exports: {},
    require(name) {
      if (name === '@/lib/request') return { contentApi };
      if (name === './http') return { unwrapData: (response) => response.data };
      if (name === './types') return { normalizePage: (page) => page };
      throw new Error(`Unexpected dependency: ${name}`);
    },
  });
  vm.runInContext(compiled, context);
  await context.exports.knowledgeApi.list(params);
  return query;
}

test('knowledge search/type intersection retains scope and pagination on the wire', async () => {
  const query = await queryFor({ scope_type: 'offer', scope_id: 'stub-offer', q: '手册验收', knowledge_type: ['faq'], page: 2, page_size: 8 });
  assert.deepEqual(query.getAll('knowledge_type'), ['faq']);
  assert.equal(query.has('knowledge_type[]'), false);
  assert.equal(query.get('q'), '手册验收');
  assert.equal(query.get('scope_type'), 'offer');
  assert.equal(query.get('scope_id'), 'stub-offer');
  assert.equal(query.get('page'), '2');
  assert.equal(query.get('page_size'), '8');
});

test('multiple knowledge types use repeated FastAPI query keys', async () => {
  const query = await queryFor({ knowledge_type: ['faq', 'general'], page: 1 });
  assert.deepEqual(query.getAll('knowledge_type'), ['faq', 'general']);
});

test('all types and cleared search omit optional filters', async () => {
  const query = await queryFor({ knowledge_type: undefined, q: null, page: 1, page_size: 8 });
  assert.equal(query.has('knowledge_type'), false);
  assert.equal(query.has('knowledge_type[]'), false);
  assert.equal(query.has('q'), false);
});
