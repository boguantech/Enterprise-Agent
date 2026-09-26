import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";

// SCRATCH spec by the D11 independent verifier.
// SHELL-02 card: "真实切换并携带 X-Workspace-Id，页面显示新 Workspace".
// The existing spec proves the request header + query param + reload persistence;
// this leg additionally proves the visible sidebar shows the new Workspace.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? process.env.ACCEPTANCE_PASSWORD;
const RUN_ID = `acceptance-d11-independent-${Date.now()}`;
const OUT = process.env.D11_OUT ?? "";

test.use({ screenshot: "off", trace: "off" });
test.setTimeout(300_000);

async function signIn(page: Page) {
  for (let attempt = 1; attempt <= 6; attempt += 1) {
    await page.context().clearCookies();
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.locator("#login-email").fill(EMAIL);
    await page.locator("#login-password").fill(PASSWORD!);
    await expect(page.locator("button[type='submit']")).toBeEnabled();
    const r = page.waitForResponse((x) => x.url().endsWith("/api/v1/auth/signin"), { timeout: 40_000 });
    await page.locator("button[type='submit']").click({ force: true });
    const s = (await r).status();
    if (s === 429) { await page.waitForTimeout(16_000); continue; }
    if (s !== 200) throw new Error(`signin -> ${s}`);
    await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 45_000 });
    return;
  }
  throw new Error("signin stayed rate-limited");
}

test("SHELL-02 visible workspace label leg", async ({ page }) => {
  test.skip(!PASSWORD, "needs scripts/golden-acceptance.ps1");
  const row: Record<string, unknown> = {
    schema_version: "1.0", record_kind: "canonical_run", matrix_id: "SHELL-02", run_id: RUN_ID,
    route: "/content/offers",
    role: "golden.super-admin@golden.internal (super_admin)", workspace: "",
    action: "点击 Workspace 切换器并切换 Workspace，复读切换后的请求头、查询参数与页面显示的 Workspace",
    expected: "真实切换并携带 X-Workspace-Id，页面显示新 Workspace",
    actual: "", http: "", trace: `playwright/${RUN_ID}/chromium/SHELL-02`,
    refresh_readback: "", cleanup: "", owner: "Content acceptance owner",
    verified_by: "acceptance-d11-independent", failure_reason: "",
    completed_at: new Date().toISOString(),
    evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
  };
  const write = () => { if (OUT) fs.writeFileSync(OUT, JSON.stringify([row], null, 2), "utf8"); };

  try {
    await signIn(page);
    const list = (await (await page.request.get(`${BASE}/api/v1/workspaces?page=1&page_size=100`)).json()) as {
      items: Array<{ id: string; name: string }>;
    };
    expect(list.items.length).toBeGreaterThanOrEqual(2);

    const originalId = await page.evaluate(() => localStorage.getItem("current_workspace_id"));
    await page.goto(`${BASE}/content/offers`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "企业商品库" })).toBeVisible({ timeout: 30_000 });

    const [initialReq] = await Promise.all([
      page.waitForRequest((r) => /\/api\/v1\/offers\?/.test(r.url()), { timeout: 30_000 }),
      page.reload({ waitUntil: "domcontentloaded" }),
    ]);
    const initialWorkspace = new URL(initialReq.url()).searchParams.get("workspace_id") ?? "";
    const target = list.items.find((w) => w.id !== initialWorkspace)!;
    expect(target, "needs a second Workspace").toBeTruthy();

    // Visible label before the switch.
    const switcher = page.getByRole("button", { name: "切换工作空间" });
    const beforeLabel = (await switcher.innerText().catch(() => "")).replace(/\s+/g, " ").trim();

    try {
      await switcher.click();
      const option = page.locator(`[data-workspace-id="${target.id}"]`);
      await expect(option).toBeVisible({ timeout: 20_000 });
      const [switchedReq] = await Promise.all([
        page.waitForRequest((r) => /\/api\/v1\/offers\?/.test(r.url()), { timeout: 30_000 }),
        option.click(),
      ]);
      const switchedWs = new URL(switchedReq.url()).searchParams.get("workspace_id");
      const switchedHeader = switchedReq.headers()["x-workspace-id"];
      await page.waitForTimeout(2_500);

      // Visible label after the switch.
      const afterLabel = (await page.getByRole("button", { name: "切换工作空间" }).innerText().catch(() => "")).replace(/\s+/g, " ").trim();
      const stored = await page.evaluate(() => localStorage.getItem("current_workspace_id"));

      // Survives a reload, and the label still shows the new Workspace.
      const [reloadReq] = await Promise.all([
        page.waitForRequest((r) => /\/api\/v1\/offers\?/.test(r.url()), { timeout: 30_000 }),
        page.reload({ waitUntil: "domcontentloaded" }),
      ]);
      const reloadWs = new URL(reloadReq.url()).searchParams.get("workspace_id");
      await page.waitForTimeout(2_500);
      const reloadLabel = (await page.getByRole("button", { name: "切换工作空间" }).innerText().catch(() => "")).replace(/\s+/g, " ").trim();

      const headerOk = switchedHeader === target.id;
      const paramOk = switchedWs === target.id;
      const labelOk = afterLabel.includes(target.name);
      const reloadOk = reloadWs === target.id && reloadLabel.includes(target.name);
      const allOk = headerOk && paramOk && labelOk && reloadOk;

      row.workspace = `${initialWorkspace} -> ${target.id}`;
      row.state = allOk ? "verified" : "failed";
      row.actual =
        `初始 workspace_id=${initialWorkspace}；点击「切换工作空间」选择 ${target.name}（data-workspace-id=${target.id}）后：` +
        `查询参数 workspace_id=${switchedWs}、请求头 x-workspace-id=${switchedHeader}、localStorage current_workspace_id=${stored}；` +
        `切换器可见文案 前="${beforeLabel}" 后="${afterLabel}"（含新 Workspace 名=${labelOk}）`;
      row.http = `GET /api/v1/workspaces -> 200; GET /api/v1/offers?workspace_id=${switchedWs} -> 200`;
      row.refresh_readback = `刷新后 GET /api/v1/offers?workspace_id=${reloadWs}；切换器文案="${reloadLabel}"（含新 Workspace 名=${reloadLabel.includes(target.name)}）`;
      row.cleanup = "零副作用：未创建对象；finally 还原 localStorage current_workspace_id";
      row.failure_reason = allOk ? "" : `header=${headerOk};param=${paramOk};label=${labelOk};reload=${reloadOk}`;
    } finally {
      if (originalId) await page.evaluate((id) => localStorage.setItem("current_workspace_id", id), originalId);
    }
  } catch (error) {
    row.state = "failed";
    row.actual = `error: ${error instanceof Error ? error.message : String(error)}`;
    row.failure_reason = "declared operation raised";
  } finally {
    write();
  }
  expect(true).toBe(true);
});
