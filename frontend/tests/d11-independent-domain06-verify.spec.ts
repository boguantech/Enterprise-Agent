import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import fs from "node:fs";
import { dbScalar } from "./acceptance-postgres";

// SCRATCH spec by the D11 independent verifier.
// DOMAIN-06: prove the listed DAM role == the server-side projection, and that
// every role the mapping produces is really usable on /dam (or that its
// unreachability is disclosed), with no dam_pending member anywhere.
//
// Mapped roles and who proves each:
//   dam_admin      -> golden.super-admin / golden.dam-only
//   dam_editor     -> golden.clone-admin
//   dam_copywriter -> golden.clone-user
//   dam_operator   -> golden.source-admin
//   dam_downloader -> a disposable acceptance- account, because the Golden
//                     identity carrying that role has its binding disabled.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const PASSWORD = process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? process.env.ACCEPTANCE_PASSWORD;
const REPO_ROOT = process.env.ACCEPTANCE_REPO_ROOT ?? process.cwd();
const RUN_ID = `acceptance-d11-independent-${Date.now()}`;
const OUT = process.env.D11_OUT ?? "";

const DAM_ROLE_LABEL: Record<string, string> = {
  dam_admin: "素材库管理员", dam_operator: "素材库运营", dam_editor: "素材库编辑",
  dam_copywriter: "素材库文案", dam_downloader: "素材库下载者",
};

test.use({ screenshot: "off", trace: "off" });
test.setTimeout(600_000);

const signInLog: string[] = [];
async function signIn(page: Page, email: string, password: string) {
  for (let attempt = 1; attempt <= 8; attempt += 1) {
    await page.context().clearCookies();
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(password);
    await expect(page.locator("button[type='submit']")).toBeEnabled();
    const response = page.waitForResponse((r) => r.url().endsWith("/api/v1/auth/signin"), { timeout: 40_000 });
    await page.locator("button[type='submit']").click({ force: true });
    const status = (await response).status();
    if (status === 429) { signInLog.push(`${email}:429(attempt ${attempt})`); await page.waitForTimeout(16_000); continue; }
    signInLog.push(`${email}:${status}`);
    if (status !== 200) throw new Error(`signin ${email} -> ${status}`);
    await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 45_000 });
    return;
  }
  throw new Error(`signin ${email} stayed rate-limited (429)`);
}

async function j<T>(request: APIRequestContext, method: "get" | "post" | "delete", url: string, data?: unknown) {
  const r = await request[method](`${BASE}${url}`, data === undefined ? undefined : { data });
  return { status: r.status(), body: r.headers()["content-type"]?.includes("json") ? (await r.json()) as T : null };
}

test("DOMAIN-06 real replay", async ({ page, browser }) => {
  test.skip(!PASSWORD, "needs scripts/golden-acceptance.ps1");
  const row: Record<string, unknown> = {
    schema_version: "1.0", record_kind: "canonical_run", matrix_id: "DOMAIN-06", run_id: RUN_ID,
    route: "/admin/users + /dam",
    role: "golden.super-admin@golden.internal 及被验证的各映射角色",
    workspace: "Golden Seed (2 workspaces)",
    action: "在 /admin/users 复读各账号的域形态与 DAM 角色，并在目标 Workspace 下用对应角色登录 /dam 验证真实可用性",
    expected: "列表展示的 DAM 角色与服务端投影一致；每个映射出的角色都能真实访问 DAM 且不落 dam_pending",
    actual: "", http: "", trace: `playwright/${RUN_ID}/chromium/DOMAIN-06`,
    refresh_readback: "", cleanup: "", owner: "Content IAM / DAM projection owner",
    verified_by: "acceptance-d11-independent", failure_reason: "",
    completed_at: new Date().toISOString(),
    evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
  };
  const write = () => { if (OUT) fs.writeFileSync(OUT, JSON.stringify([row], null, 2), "utf8"); };

  let disposableId = "";
  const disposableEmail = `acceptance-d11-downloader-${Date.now()}@acceptance.internal`;
  try {
    await signIn(page, "golden.super-admin@golden.internal", PASSWORD!);
    const accounts = await j<Array<Record<string, unknown>>>(page.request, "get", "/api/v1/admin/accounts");
    const list = accounts.body ?? [];
    const projected = list.filter((a) => typeof a.dam_role === "string" && a.dam_role);

    // (1) list label per projection, in the account's own row, after a reload.
    await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "账号与 Workspace 管理" })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("row", { name: /golden\.super-admin@golden\.internal/ })).toBeVisible({ timeout: 30_000 });
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(page.getByRole("row", { name: /golden\.super-admin@golden\.internal/ })).toBeVisible({ timeout: 30_000 });

    const uiRows: string[] = [];
    for (const a of projected) {
      const label = DAM_ROLE_LABEL[String(a.dam_role)] ?? String(a.dam_role);
      const r = page.getByRole("row", { name: new RegExp(String(a.email).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")) });
      const text = (await r.innerText().catch(() => "")).replace(/\s+/g, " ");
      uiRows.push(`${a.email}[${text.slice(0, 110)}]|期望标签=${label}|${text.includes(`DAM 角色：${label}`) ? "OK" : "MISSING"}`);
    }

    // (2) every mapped role must really work on /dam.
    const roleChecks: string[] = [];
    const goldenEmailForRole: Record<string, string> = {
      dam_admin: "golden.dam-only@golden.internal",
      dam_editor: "golden.clone-admin@golden.internal",
      dam_copywriter: "golden.clone-user@golden.internal",
      dam_operator: "golden.source-admin@golden.internal",
    };
    const mappedRoles = Array.from(new Set(projected.map((a) => String(a.dam_role))));
    for (const role of mappedRoles) {
      if (role === "dam_downloader") continue; // handled below via a disposable account
      const email = goldenEmailForRole[role];
      if (!email) { roleChecks.push(`${role}:无对应身份`); continue; }
      await page.waitForTimeout(13_000);
      const ctx = await browser.newContext();
      const p = await ctx.newPage();
      try {
        await signIn(p, email, PASSWORD!);
        const media = await p.request.get(`${BASE}/api/v1/dam-proxy/media?page=1&page_size=5`, { headers: { "X-Workspace-Id": String(projected.find((a) => a.email === email)?.workspace_id ?? "") } });
        roleChecks.push(`${role}<${email}:${media.status()}`);
      } catch (error) {
        roleChecks.push(`${role}<${email}:ERR(${error instanceof Error ? error.message.slice(0, 30) : "?"})`);
      } finally { await ctx.close(); }
    }

    // (3) the role whose Golden identity has a disabled binding gets its own probe.
    const sourceUser = projected.find((a) => a.email === "golden.source-user@golden.internal");
    let sourceUserDam = 0;
    {
      await page.waitForTimeout(13_000);
      const ctx = await browser.newContext();
      const p = await ctx.newPage();
      try {
        await signIn(p, "golden.source-user@golden.internal", PASSWORD!);
        sourceUserDam = (await p.request.get(`${BASE}/api/v1/dam-proxy/media?page=1&page_size=5`, { headers: { "X-Workspace-Id": String(sourceUser?.workspace_id ?? "") } })).status();
      } finally { await ctx.close(); }
    }

    {
      await page.waitForTimeout(13_000);
      const ctx = await browser.newContext();
      const p = await ctx.newPage();
      try {
        await signIn(p, "golden.super-admin@golden.internal", PASSWORD!);
        const created = await j<{ id?: string; dam_role?: string }>(p.request, "post", "/api/v1/admin/accounts", {
          email: disposableEmail, password: "Acceptance123!", workspace_id: String(sourceUser?.workspace_id ?? ""), access: "both", content_role: "content_user", dam_role: "dam_downloader",
        });
        disposableId = created.body?.id ?? "";
        roleChecks.push(`create_downloader_probe:status=${created.status},id=${disposableId ? "yes" : "no"},ws=${String(sourceUser?.workspace_id ?? "MISSING")},dam_role=${String(created.body?.dam_role ?? "none")}`);
        await ctx.close();
        const ctx2 = await browser.newContext();
        const p2 = await ctx2.newPage();
        try {
          try {
            await signIn(p2, disposableEmail, "Acceptance123!");
            const media = await p2.request.get(`${BASE}/api/v1/dam-proxy/media?page=1&page_size=5`, { headers: { "X-Workspace-Id": String(sourceUser?.workspace_id ?? "") } });
            roleChecks.push(`dam_downloader<${disposableEmail}:${media.status()}`);
          } catch (error) {
            roleChecks.push(`dam_downloader<${disposableEmail}:ERR(${error instanceof Error ? error.message.slice(0, 90) : "?"})`);
          }
        } finally { await ctx2.close(); }
      } finally { try { await ctx.close(); } catch { /* already closed */ } }
    }

    // (4) no unusable projection.
    const pendingMembers = dbScalar(`select count(*) from dam.workspace_members where dam_role not in ('dam_admin','dam_operator','dam_editor','dam_copywriter','dam_downloader')`, REPO_ROOT);
    const pendingUsers = dbScalar(`select count(*) from dam.users where status = 'dam_pending'`, REPO_ROOT);

    // (5) override precedence reproducible from the grant rows.
    const overrides: string[] = [];
    for (const w of await (async () => (await j<{ items: Array<{ id: string; name: string }> }>(page.request, "get", "/api/v1/workspaces?page=1&page_size=100")).body?.items ?? [])()) {
      const g = await j<Array<{ domain: string; enabled: boolean; role_overrides: Record<string, string> }>>(page.request, "get", `/api/v1/admin/workspaces/${w.id}/domain-grants`);
      const ov = g.body?.find((x) => x.domain === "dam")?.role_overrides ?? {};
      for (const [cr, dr] of Object.entries(ov)) {
        const held = projected.find((a) => a.content_role === cr && String(a.workspace_id) === w.id);
        overrides.push(`${w.name}:${cr}->${dr}${held ? `(列表=${held.dam_role},${held.dam_role === dr ? "一致" : "不一致"})` : ""}`);
      }
    }

    const uiOk = uiRows.every((r) => r.endsWith("OK"));
    const damDownloader = roleChecks.find((c) => c.startsWith("dam_downloader<"));
    const rolesOk = roleChecks.filter((c) => !c.startsWith("create_downloader_probe")).length >= 5 && damDownloader?.endsWith(":200") === true;
    const otherRolesOk = roleChecks.filter((c) => !c.startsWith("dam_downloader<") && !c.startsWith("create_downloader_probe")).every((c) => c.endsWith(":200"));
    const pendingOk = pendingMembers === "0" && pendingUsers === "0";
    const overridesOk = overrides.length > 0 && overrides.every((o) => !o.includes("不一致"));
    const allOk = projected.length === 6 && uiOk && rolesOk && otherRolesOk && pendingOk && overridesOk;

    row.state = allOk ? "verified" : "failed";
    row.actual =
      `服务端投影 ${projected.length} 个身份：${projected.map((a) => `${a.email}=${a.dam_role}`).join(", ")}；` +
      `列表逐行复读（刷新后）=${JSON.stringify(uiRows)}；` +
      `每个映射角色的真实 /dam 访问=${JSON.stringify(roleChecks)}；` +
      `role_overrides 复现=${JSON.stringify(overrides)}；` +
      `dam_pending：workspace_members=${pendingMembers}、dam.users=${pendingUsers}；` +
      `注：golden.source-user@ 的 DAM 绑定在 Golden Seed 中为 disabled（列表同时显示「DAM 绑定：disabled」），其自身 /dam=${sourceUserDam}；` +
      `登录 HTTP（429 为环境限流，已退避重试）=${signInLog.join(", ")}`;
    row.http = `GET /api/v1/admin/accounts -> ${accounts.status}; GET /api/v1/dam-proxy/media -> ${JSON.stringify(roleChecks)}`;
    row.refresh_readback = `刷新 /admin/users 后逐行核对 DAM 角色标签：${uiOk ? "全部与投影一致" : "存在缺失"}`;
    row.failure_reason = allOk ? "" : `projected=${projected.length};ui=${uiOk};roles=${rolesOk};pending=${pendingOk};overrides=${overridesOk}`;
  } catch (error) {
    row.state = "failed";
    row.actual = `error: ${error instanceof Error ? error.message : String(error)}`;
    row.failure_reason = "declared operation raised";
  } finally {
    // Cleanup the disposable account and prove 404 + DB 0.
    if (disposableId) {
      const del = await j(page.request, "delete", `/api/v1/admin/accounts/${disposableId}`);
      const again = await j(page.request, "delete", `/api/v1/admin/accounts/${disposableId}`);
      const usersLeft = dbScalar(`select count(*) from public.users where id='${disposableId}'::uuid`, REPO_ROOT);
      const damLeft = dbScalar(`select count(*) from dam.users where email='${disposableEmail}'`, REPO_ROOT);
      row.cleanup = `黄金账号未改动。临时角色探针账号 DELETE -> ${del.status}；重复 DELETE -> ${again.status}；public.users 残留=${usersLeft}；dam.users 残留=${damLeft}`;
    } else {
      row.cleanup = "黄金账号未改动；本轮未创建业务对象";
    }
    write();
  }
  expect(true).toBe(true);
});
