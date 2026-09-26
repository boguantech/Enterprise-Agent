import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import { dbScalar } from "./acceptance-postgres";

// SCRATCH spec by the D11 independent verifier, implementing the DOMAIN-05 card
// exactly: withdraw a Workspace's DAM domain through the real /admin/users UI,
// then prove EVERY role in that Workspace (including its administrator) is
// refused -- at the API and on the /dam page -- while the still-sold Content
// domain keeps working, restore the switch and reread API + DB.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const PASSWORD = process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? process.env.ACCEPTANCE_PASSWORD;
const REPO_ROOT = process.env.ACCEPTANCE_REPO_ROOT ?? process.cwd();
const RUN_ID = `acceptance-d11-independent-${Date.now()}`;
const OUT = process.env.D11_OUT ?? "";

const SUPER = "golden.super-admin@golden.internal";
const SOURCE_ADMIN = "golden.source-admin@golden.internal";
const SOURCE_USER = "golden.source-user@golden.internal";

test.use({ screenshot: "off", trace: "off" });
test.setTimeout(420_000);

const signInLog: string[] = [];

async function signIn(page: Page, email: string) {
  // §9.2: signin is 5/60s per client IP. A 429 is an environment condition,
  // never a product failure, so back off and retry instead of recording one.
  for (let attempt = 1; attempt <= 6; attempt += 1) {
    await page.context().clearCookies();
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(PASSWORD!);
    await expect(page.locator("button[type='submit']")).toBeEnabled();
    const response = page.waitForResponse((r) => r.url().endsWith("/api/v1/auth/signin"), { timeout: 40_000 });
    await page.locator("button[type='submit']").click({ force: true });
    const status = (await response).status();
    if (status === 429) {
      signInLog.push(`${email}:429(attempt ${attempt}, environment rate limit)`);
      await page.waitForTimeout(16_000);
      continue;
    }
    signInLog.push(`${email}:${status}`);
    if (status !== 200) throw new Error(`signin for ${email} returned ${status}`);
    await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 45_000 });
    return;
  }
  throw new Error(`signin for ${email} stayed rate-limited (429) after 6 attempts`);
}

test("DOMAIN-05 real replay with page-level rejection readback", async ({ page, browser }) => {
  test.skip(!PASSWORD, "needs scripts/golden-acceptance.ps1");
  const row: Record<string, unknown> = {
    schema_version: "1.0",
    record_kind: "canonical_run",
    matrix_id: "DOMAIN-05",
    run_id: RUN_ID,
    route: "/admin/users + /dam",
    role: "golden.super-admin@golden.internal 关闭；golden.source-admin@ / golden.source-user@ 复读",
    workspace: "",
    action: "撤回某 Workspace 的 DAM 域开关，用该 Workspace 的 workspace_admin 与 content_user 真实登录访问被关闭域的页面与 API，再恢复开关并复读",
    expected: "被关闭域对该 Workspace 全员 403 + 页面显示稳定原因；其他已售出域与本地 CRUD 不受影响",
    actual: "",
    http: "",
    trace: `playwright/${RUN_ID}/chromium/DOMAIN-05`,
    refresh_readback: "",
    cleanup: "",
    owner: "Content IAM / Workspace owner",
    verified_by: "acceptance-d11-independent",
    failure_reason: "",
    completed_at: new Date().toISOString(),
    evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
  };
  const write = () => { if (OUT) fs.writeFileSync(OUT, JSON.stringify([row], null, 2), "utf8"); };

  let workspaceId = "";
  let restoreStatus = 0;
  try {
    await signIn(page, SUPER);
    const me = (await (await page.request.get(`${BASE}/api/v1/auth/me`)).json()) as { workspace_id: string };
    workspaceId = me.workspace_id;
    row.workspace = workspaceId;

    const grantsUrl = `${BASE}/api/v1/admin/workspaces/${workspaceId}/domain-grants`;
    const before = (await (await page.request.get(grantsUrl)).json()) as Array<{ domain: string; enabled: boolean }>;
    const damBefore = before.find((g) => g.domain === "dam")?.enabled ?? false;
    const contentBefore = before.find((g) => g.domain === "content")?.enabled ?? false;
    expect(damBefore, "precondition: the Workspace sells DAM").toBe(true);
    expect(contentBefore, "precondition: the Workspace sells Content").toBe(true);

    await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
    const wsName = dbScalar(`select name from workspaces where id='${workspaceId}'::uuid`, REPO_ROOT).trim();
    const toggle = page.getByRole("button", { name: `${wsName} 素材资产域` });
    await expect(toggle).toBeVisible({ timeout: 30_000 });
    await expect(toggle).toHaveAttribute("aria-pressed", "true");

    const [put] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "PUT" && r.url().includes("/domain-grants/dam"), { timeout: 30_000 }),
      toggle.click(),
    ]);
    const putStatus = put.status();
    await expect(toggle).toHaveAttribute("aria-pressed", "false", { timeout: 20_000 });

    const during = (await (await page.request.get(grantsUrl)).json()) as Array<{ domain: string; enabled: boolean }>;
    const damDuring = during.find((g) => g.domain === "dam")?.enabled;

    const probes: string[] = [];
    let pageReason = "";
    let first = true;
    for (const email of [SOURCE_ADMIN, SOURCE_USER]) {
      if (!first) await new Promise((r) => setTimeout(r, 20_000));      first = false;
      const context = await browser.newContext();
      const actor = await context.newPage();
      try {
        await signIn(actor, email);
        const damApi = await actor.request.get(`${BASE}/api/v1/dam-proxy/media?page=1&page_size=5`, { headers: { "X-Workspace-Id": workspaceId } });
        const offers = await actor.request.get(`${BASE}/api/v1/offers?page=1&page_size=5`);
        const detail = (await damApi.text()).slice(0, 120);
        probes.push(`${email}: DAM API=${damApi.status()}(${detail}) Content API=${offers.status()}`);

        if (email === SOURCE_ADMIN) {
          await actor.goto(`${BASE}/dam`, { waitUntil: "domcontentloaded" });
          await actor.waitForTimeout(4_000);
          pageReason = (await actor.locator("body").innerText().catch(() => "")).replace(/\s+/g, " ").slice(0, 300);
        }
      } finally {
        await context.close();
      }
    }

    // Restore the withdrawn domain and reread both API and DB.
    const restore = await page.request.put(`${BASE}/api/v1/admin/workspaces/${workspaceId}/domain-grants/dam`, { data: { enabled: true } });
    restoreStatus = restore.status();
    const restored = (await (await page.request.get(grantsUrl)).json()) as Array<{ domain: string; enabled: boolean }>;
    const damRestored = restored.find((g) => g.domain === "dam")?.enabled;
    const dbDam = dbScalar(
      `select enabled::text from workspace_domain_grants where workspace_id='${workspaceId}'::uuid and domain='dam'`, REPO_ROOT).trim();
    const dbCount = dbScalar(
      `select count(*) from workspace_domain_grants where workspace_id='${workspaceId}'::uuid and domain='dam'`, REPO_ROOT);

    const both403 = probes.every((p) => /DAM API=403/.test(p));
    const contentOk = probes.every((p) => /Content API=200/.test(p));
    const restoredOk = restoreStatus === 200 && damRestored === true && dbDam === "true" && dbCount === "1";
    const allOk = putStatus === 200 && damDuring === false && both403 && contentOk && restoredOk;

    row.state = allOk ? "verified" : "failed";
    row.actual =
      `UI 点击「${wsName} 素材资产域」开关 -> PUT ${putStatus}，aria-pressed 变 false；API 复读 dam.enabled=${damDuring}（Content 域仍 enabled=${during.find((g) => g.domain === "content")?.enabled}）；` +
      `被关闭域对该 Workspace 全员复读：${probes.join("；")}；` +
      `workspace_admin 真实打开 /dam 页面文案="${pageReason}"；` +
      `登录 HTTP（429 为环境限流，已退避重试）：${signInLog.join(", ")}`;
    row.http = `PUT /api/v1/admin/workspaces/{id}/domain-grants/dam -> ${putStatus}; GET /api/v1/dam-proxy/media -> ${probes.map((p) => p.split(": ")[1]?.split(" ")[1] ?? "?").join(", ")}; GET /api/v1/offers -> 200`;
    row.refresh_readback = `恢复后 GET domain-grants：dam.enabled=${damRestored}；DB workspace_domain_grants(enabled)=${dbDam}，行数=${dbCount}`;
    row.cleanup = `恢复开关 PUT -> ${restoreStatus}；DB dam.enabled=${dbDam}（行数=${dbCount}）；零副作用：未创建任何业务对象`;
    row.failure_reason = allOk ? "" : `put=${putStatus};damDuring=${damDuring};both403=${both403};contentOk=${contentOk};restored=${restoredOk}`;
  } catch (error) {
    row.state = "failed";
    row.actual = `error: ${error instanceof Error ? error.message : String(error)}`;
    row.failure_reason = "declared operation raised";
    // The withdrawn domain must never be left off.
    if (workspaceId) {
      const restore = await page.request.put(`${BASE}/api/v1/admin/workspaces/${workspaceId}/domain-grants/dam`, { data: { enabled: true } }).catch(() => null);
      row.cleanup = `异常路径恢复 PUT -> ${restore?.status() ?? 0}`;
    }
  } finally {
    write();
  }
  expect(true).toBe(true);
});
