import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

const frontendFiles = [
  "frontend/src/lib/api/auth.ts",
  "frontend/src/lib/api/workspaces.ts",
  "frontend/src/lib/api/admin.ts",
  "frontend/src/app/(dashboard)/layout.tsx",
  "frontend/src/app/(dashboard)/admin/users/page.tsx",
];

test("frontend exposes workspace contracts instead of legacy tenant contracts", () => {
  const legacyTenantId = "mer" + "chant_id";
  const legacyTenantTable = "mer" + "chants";
  for (const file of frontendFiles) {
    const source = read(file);
    const forbidden = new RegExp(`\\b${legacyTenantId}\\b|\\b${legacyTenantTable}\\b|mockUsers|模拟成功|乐观更新`);
    assert.doesNotMatch(source, forbidden, file);
  }
});

test("content request layer sends X-Workspace-Id from selected workspace", () => {
  const contentClient = read("frontend/src/lib/request/content.ts");
  const requestCore = read("frontend/src/lib/request/core.ts");
  assert.match(contentClient, /workspaceHeader:\s*true/);
  assert.match(requestCore, /X-Workspace-Id/);
  assert.match(requestCore, /current_workspace_id/);
});

test("admin users page uses real admin API", () => {
  const page = read("frontend/src/app/(dashboard)/admin/users/page.tsx");
  assert.match(page, /adminApi\.listAccounts/);
  assert.match(page, /adminApi\.createAccount/);
  assert.match(page, /adminApi\.updateAccount/);
  assert.match(page, /adminApi\.resetPassword/);
  assert.match(page, /adminApi\.deactivateAccount/);
  assert.match(page, /workspacesApi\.list/);
});

test("global admin layout loads real workspaces for the switcher", () => {
  const layout = read("frontend/src/app/(dashboard)/layout.tsx");
  assert.match(layout, /me\.is_global_admin/);
  assert.match(layout, /workspacesApi\.list/);
  assert.match(layout, /setCurrentWorkspace/);
});
