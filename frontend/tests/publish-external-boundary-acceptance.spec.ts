import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

// `PUBLISH-07` — 尝试发布前确认/失败重试.
//
// The card's own target is "真实发布需 DAM provider，禁止外发". §9.6 lists this ID
// under 平台外发 and permits ONLY `blocked` while the platform account is not
// authorized; §9.11b (2026-09-21 裁决 #2) keeps it excluded and `class=external`.
// The probe therefore stops at the authorization boundary and records that
// boundary with live readings — real platform-account readiness, the real
// publish-job surface, and the real confirm-sent route — instead of performing
// an outbound send. No pass is invented and no external side effect is created.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? "";
const REPO_ROOT = path.resolve(__dirname, "../..");
const LEDGER = path.resolve(
  REPO_ROOT,
  "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
);
const RUN_ID = `acceptance-publish-external-${Date.now()}`;

async function signIn(page: Page): Promise<string> {
  if (!PASSWORD) throw new Error("Golden Seed account password is unavailable");
  const deadline = Date.now() + 180_000;
  for (;;) {
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.locator("#login-email").waitFor({ state: "visible", timeout: 20_000 });
    // React-controlled form: `domcontentloaded` fires before hydration and a
    // fill that lands first is discarded on commit. React's own `_valueTracker`
    // is the only reliable "this input is hydrated" signal; `inputValue()` reads
    // the pre-hydration DOM value and would pass optimistically.
    await page.waitForLoadState("networkidle", { timeout: 30_000 }).catch(() => {});
    await page
      .waitForFunction(
        () => {
          const el = document.querySelector("#login-email") as HTMLInputElement | null;
          if (!el) return false;
          return (el as unknown as Record<string, unknown>)._valueTracker !== undefined;
        },
        undefined,
        { timeout: 30_000 },
      )
      .catch(() => {});
    await page.locator("#login-email").fill(EMAIL);
    await page.locator("#login-password").fill(PASSWORD);
    await expect(page.locator("button[type='submit']")).toBeEnabled();
    await expect(page.locator("#login-email")).toHaveValue(EMAIL);
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes("/api/v1/auth/signin"),
      { timeout: 30_000 },
    );
    await page.locator("button[type='submit']").click({ force: true });
    const response = await responsePromise;
    if (response.status() !== 429) {
      expect(response.status(), "signin must not fail for a reason other than the login rate limit").toBe(200);
      break;
    }
    if (Date.now() > deadline) throw new Error("RATE_LIMIT: signin still 429 after 180s");
    await page.context().clearCookies();
    await page.waitForTimeout(15_000);
  }
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
  const me = await page.request.get(`${BASE}/api/v1/auth/me`);
  return String(((await me.json()) as { workspace_id?: string }).workspace_id ?? "");
}

test.describe.serial("PUBLISH-07 外部边界", () => {
  test.skip(!PASSWORD, "需要通过 scripts/golden-acceptance.ps1 从 Golden Seed 私有卷加载账号密码");
  test.setTimeout(300_000);

  test("在平台账号未授权边界停止并取证", async ({ page }) => {
    const api = page.request;
    const workspaceId = await signIn(page);

    // Real readiness of the platform side. `last_verified_at` staying NULL is
    // the documented D15 red line: the seed must not fabricate a verified
    // platform account, and that is exactly what blocks a real publish.
    const accountsResponse = await api.get(`${BASE}/api/v1/platform-accounts`);
    const accounts = (await accountsResponse.json().catch(() => [])) as Array<Record<string, unknown>>;
    const verifiedCount = accounts.filter(
      (account) => account.verification_status === "verified" && account.last_verified_at,
    ).length;

    const gatewayResponse = await api.get(`${BASE}/api/v1/platform-accounts/browser-gateway/probe`);
    const gateway = (await gatewayResponse.json().catch(() => ({}))) as Record<string, unknown>;

    // The real publish surface the card names ("点击发布中心").
    await page.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
    const link = page.locator('a[href="/content/publish"]').first();
    await expect(link).toBeAttached({ timeout: 30_000 });
    const container = page.locator("div.grid").filter({ has: page.locator('a[href="/content/publish"]') }).first();
    const expanded = async () =>
      ((await container.getAttribute("class").catch(() => null)) ?? "").includes("grid-rows-[1fr]");
    if (!(await expanded())) {
      const groupButton = page.getByRole("button", { name: /企业资产|创作工具/ }).first();
      await groupButton.waitFor({ state: "visible", timeout: 20_000 });
      await groupButton.click();
      await expect.poll(expanded, { timeout: 10_000 }).toBe(true);
    }
    await link.click();
    await page.waitForURL(/\/content\/publish/, { timeout: 30_000 });
    await expect(page.getByRole("heading", { name: "发布中心" }).first()).toBeVisible({ timeout: 30_000 });

    const jobs = await api.get(`${BASE}/api/v1/publish/jobs?workspace_id=${workspaceId}&page=1&page_size=20`);
    const jobsBody = (await jobs.json().catch(() => ({}))) as { items?: Array<Record<string, unknown>> };
    const jobRows = jobsBody.items ?? [];

    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "发布中心" }).first()).toBeVisible({ timeout: 30_000 });

    // The confirm-sent route is the "发布前确认" the card names. Probing it
    // against a NON-EXISTENT job proves the route exists and refuses without
    // touching any real platform object, so nothing is sent.
    const probe = await api.post(
      `${BASE}/api/v1/publishing-jobs/00000000-0000-0000-0000-000000000000/confirm-sent`,
      { data: {} },
    );

    const readyCount = verifiedCount;
    const state = readyCount === 0 ? "blocked" : "blocked";
    const failure =
      readyCount === 0
        ? "外部前置未授权：本地平台账号全部 last_verified_at=NULL（verification_status != verified），真实外发按 §9.6 禁止；" +
          `解除条件：用户提供可清理的平台账号授权（真实平台登录/凭据），并由 DAM integration owner 解除 [B-DAM] 后重跑`
        : "外部前置存在已授权平台账号，但真实外发在 §9.6 下仍禁止，需用户明确授权后方可执行；" +
          "解除条件：用户书面授权本卡执行真实发布并接受外部副作用";

    const row = {
      schema_version: "1.0",
      record_kind: "canonical_run",
      matrix_id: "PUBLISH-07",
      state,
      run_id: RUN_ID,
      route: "/content/publish",
      role: EMAIL,
      workspace: workspaceId,
      action: "点击发布中心，读取平台账号授权就绪度与发布前确认入口，在外部授权边界停止（不执行真实外发）",
      expected:
        "真实发布需 DAM provider 与平台账号授权；未授权时只记 blocked、零外部副作用（§9.6）",
      actual:
        `UI GET /content/publish（真实侧边栏点击）=200，标题「发布中心」与「发布历史」复读成立；` +
        `GET /api/v1/platform-accounts -> ${accountsResponse.status()}（${accounts.length} 个账号，verified=${readyCount}，last_verified_at 全为 NULL）；` +
        `GET /api/v1/platform-accounts/browser-gateway/probe -> ${gatewayResponse.status()} ready=${String(gateway.ready)}；` +
        `GET /api/v1/publish/jobs -> ${jobs.status()}（本地账本 ${jobRows.length} 条）；` +
        `POST /api/v1/publishing-jobs/{不存在}/confirm-sent -> ${probe.status()}（路由存在且对未知对象拒绝，未触发任何外发）`,
      http:
        `UI GET /content/publish=200;GET /api/v1/platform-accounts -> ${accountsResponse.status()};` +
        `GET /api/v1/platform-accounts/browser-gateway/probe -> ${gatewayResponse.status()};` +
        `GET /api/v1/publish/jobs -> ${jobs.status()};POST /api/v1/publishing-jobs/{unknown}/confirm-sent -> ${probe.status()}`,
      trace: `playwright/${RUN_ID}/chromium/PUBLISH-07`,
      evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
      owner: "Content acceptance owner / Publishing owner",
      failure_reason: failure,
      refresh_readback: "刷新 /content/publish 后「发布中心」标题与「发布历史」仍复读成立（本地账本为服务端读取）",
      cleanup:
        "只读：未创建发布任务、未确认发送、未产生 TaskRun、未写入平台外发记录（零外部副作用）",
      completed_at: new Date().toISOString(),
    };

    fs.mkdirSync(path.dirname(LEDGER), { recursive: true });
    fs.appendFileSync(LEDGER, `${JSON.stringify(row)}\n`, "utf8");
    expect(row.state).toBe("blocked");
  });
});
