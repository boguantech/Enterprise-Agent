import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";
import ts from "typescript";

// Stub only the transport; exercise the real service's paging and projection.
function serviceWithTransport(get) {
  const source = readFileSync(new URL("../src/lib/api/dam.ts", import.meta.url), "utf8");
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  });
  const exports = {};
  runInNewContext(outputText, {
    exports,
    require: () => ({ damApi: { get } }),
  });
  return exports.damService;
}

test("approved sources include confirmed Content and approved local scripts across pages", async () => {
  const calls = [];
  const service = serviceWithTransport(async (path, { params }) => {
    calls.push([path, params.workspace_id, params.page]);
    if (path.endsWith("/scripts")) {
      return { data: { data: [{ publishing_job_id: "content-script", title: "Content script" }], total: 1 } };
    }
    return { data: { data: params.page === 1
      ? [
        { id: "local-approved", status: "approved", title: "Local approved" },
        { id: "local-pending", status: "pending_review" },
        { id: "local-rejected", status: "rejected" },
        { status: "approved" },
      ]
      : [{ id: "local-page-two", status: "approved", title: "Second page" }], total: 101 } };
  });
  const result = await service.getApprovedScripts("workspace-stub");
  assert.equal(result.data.map((s) => s.publishing_job_id || s.id).join(","),
    "content-script,local-approved,local-page-two");
  assert.equal(result.total, 3);
  assert.deepEqual(calls, [
    ["/api/v1/dam-proxy/scripts", "workspace-stub", 1],
    ["/api/v1/dam-proxy/scripts/local", "workspace-stub", 1],
    ["/api/v1/dam-proxy/scripts/local", "workspace-stub", 2],
  ]);
});

test("source read failures propagate instead of claiming an empty or complete list", async () => {
  const service = serviceWithTransport(async (path) => {
    if (path.endsWith("/scripts")) return { data: { data: [], total: 0 } };
    throw new Error("stub local list unavailable");
  });
  await assert.rejects(service.getApprovedScripts("workspace-stub"), /local list unavailable/);
});

test("media and finished video selectors use the same approved source contract", () => {
  for (const path of ["src/app/(dashboard)/dam/page.tsx", "src/app/(dashboard)/dam/videos/page.tsx"]) {
    const source = readFileSync(new URL(`../${path}`, import.meta.url), "utf8");
    assert.match(source, /damService\.getApprovedScripts\(workspaceId\)/);
  }
});
