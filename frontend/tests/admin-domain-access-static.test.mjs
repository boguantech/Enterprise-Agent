import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), "utf8");

const usersPage = read("src/app/(dashboard)/admin/users/page.tsx");
const adminApi = read("src/lib/api/admin.ts");

test("admin account creation exposes the three domain access forms", () => {
  assert.match(usersPage, /access: "content" \| "dam" \| "both"/);
  assert.match(usersPage, /<option value="content">纯 Content<\/option>/);
  assert.match(usersPage, /<option value="dam">纯 DAM<\/option>/);
  assert.match(usersPage, /<option value="both">跨域<\/option>/);
});

test("the Content role selector is hidden for a pure-DAM account", () => {
  // The Content role block must be gated on anything other than "dam".
  assert.match(usersPage, /form\.access !== "dam" && \(/);
  // ...and the DAM role selector is gated on anything other than "content".
  assert.match(usersPage, /form\.access !== "content" && \(/);
  assert.match(usersPage, /DAM 角色/);
});

test("a pure-DAM account sends an explicit dam_role", () => {
  // The backend rejects access="dam" without dam_role, so the payload must
  // carry one whenever the Content domain is not the only one selected.
  assert.match(usersPage, /\.\.\.\(form\.access !== "content" \? \{ dam_role: form\.dam_role \} : \{\}\)/);
  assert.match(adminApi, /dam_role\?: DamRole;/);
  assert.match(adminApi, /export type DamRole =/);
  for (const role of [
    "dam_admin",
    "dam_operator",
    "dam_editor",
    "dam_copywriter",
    "dam_downloader",
  ]) {
    assert.match(adminApi, new RegExp(`"${role}"`));
  }
});

test("the account list renders the domain form and the DAM binding status", () => {
  assert.match(usersPage, /域形态/);
  assert.match(usersPage, /function domainFormLabel\(/);
  assert.match(usersPage, /function domainFormTone\(/);
  assert.match(usersPage, /纯 DAM/);
  assert.match(usersPage, /纯 Content/);
  assert.match(usersPage, /DAM 绑定：\{account\.dam_binding_status\}/);
  // The new column must be accounted for in the empty/loading rows.
  assert.doesNotMatch(usersPage, /colSpan=\{6\}/);
});

test("a pure-DAM identity is not rendered as a Content role select", () => {
  // `none` is not an option of the inline role <select>, so rendering one would
  // make the browser fall back to the first entry and show "Content 用户".
  assert.match(usersPage, /account\.content_role === "none" \?/);
  assert.match(usersPage, /该身份未开通 Content 域/);
  assert.match(usersPage, /未开通/);
});
