import { expect, test, type Page, type Response } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".settings-security-auth.json");
const EVIDENCE_PATH = path.resolve(__dirname, "../../output/playwright/settings-security-replay-evidence.json");

type LlmRow = {
  id: string;
  label: string;
  has_key: boolean;
  base_url: string;
  is_active: boolean;
};

type ReplayEvidence = {
  fixture_prefix: string;
  request_summaries: Array<{ method: string; path: string; status: number }>;
  persisted_read_back: {
    created_id: string | null;
    label_visible: boolean;
    has_key: boolean;
    is_active: boolean;
    safe_projection: boolean;
  };
  activation: { status: number; active: boolean };
  failed_validation: { status: number; no_bearer_error: boolean; no_fixture_created: boolean };
  cleanup: { attempted_ids: string[]; deleted_ids: string[]; final_remaining_ids: string[] };
  browser: { desktop_safe_projection: boolean; mobile_scroll_width: number; mobile_client_width: number; screenshot: string };
};

test.use({ storageState: AUTH_STATE, trace: "off", screenshot: "off" });

test.beforeAll(async ({ browser }) => {
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await page.locator("button[type='submit']").click();
  // Post-login landing is the first area the account can actually open, which
  // for a global admin is /content (see firstOpenableArea in lib/route-access.ts).
  // Asserting /settings here stopped being true when that ordering changed, and
  // the failure surfaced as a signin timeout rather than as a stale expectation.
  // Wait on the real contract — the router leaving /login — then go where this
  // suite needs to be.
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 20_000 });
  await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
  await page.locator("h1, h2").first().waitFor({ state: "visible", timeout: 20_000 });
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(async () => {
  try {
    fs.unlinkSync(AUTH_STATE);
  } catch {
    // The auth state is disposable test material.
  }
});

async function listLlm(page: Page): Promise<{ response: Awaited<ReturnType<Page["request"]["get"]>>; rows: LlmRow[] }> {
  const response = await page.request.get(`${BASE}/api/v1/settings/llm`);
  const rows = response.ok() ? ((await response.json()) as LlmRow[]) : [];
  return { response, rows };
}

test("settings CRUD replays through a disposable fixture and leaves safe browser evidence", async ({ page }) => {
  test.setTimeout(120_000);
  const fixturePrefix = `acceptance-settings-security-${Date.now()}`;
  const secret = `acceptance-secret-${Date.now()}-${Math.random().toString(36).slice(2)}`;
  const requestSummaries: ReplayEvidence["request_summaries"] = [];
  const attemptedIds: string[] = [];
  const deletedIds: string[] = [];
  let fixtureId: string | null = null;
  let originalActiveId: string | null = null;
  let failedValidationStatus = 0;
  let failedValidationBody = "";
  let activationStatus = 0;
  let activationActive = false;
  let finalRemainingIds: string[] = [];
  let desktopSafeProjection = false;
  let persistedLabelVisible = false;
  let persistedHasKey = false;
  let persistedIsActive = false;
  let failedValidationNoFixtureCreated = false;
  let mobileScrollWidth = 0;
  let mobileClientWidth = 0;
  let screenshot = "";

  const record = (method: string, requestPath: string, status: number) => {
    requestSummaries.push({ method, path: requestPath, status });
  };

  try {
    const initial = await listLlm(page);
    record("GET", "/api/v1/settings/llm", initial.response.status());
    expect(initial.response.ok()).toBeTruthy();
    originalActiveId = initial.rows.find((row) => row.is_active)?.id ?? null;

    const invalid = await page.request.post(`${BASE}/api/v1/settings/llm/validate`, {
      data: {
        api_key: " ",
        base_url: "https://provider.example/v1",
        model_name: "acceptance-safe",
        provider: "custom",
      },
    });
    failedValidationStatus = invalid.status();
    failedValidationBody = await invalid.text();
    record("POST", "/api/v1/settings/llm/validate", invalid.status());
    expect(invalid.status()).toBe(400);
    expect(failedValidationBody).not.toMatch(/Bearer\s*['`]?\s*['`]?/i);

    const afterInvalid = await listLlm(page);
    record("GET", "/api/v1/settings/llm", afterInvalid.response.status());
    failedValidationNoFixtureCreated = !afterInvalid.rows.some((row) => row.label.startsWith(fixturePrefix));
    expect(failedValidationNoFixtureCreated).toBeTruthy();

    const created = await page.request.post(`${BASE}/api/v1/settings/llm`, {
      data: {
        label: fixturePrefix,
        provider: "custom",
        api_key: secret,
        base_url: "https://provider.example/v1",
        model_name: "acceptance-safe",
      },
    });
    record("POST", "/api/v1/settings/llm", created.status());
    expect(created.status()).toBe(201);
    const createdBody = (await created.json()) as LlmRow;
    fixtureId = createdBody.id;
    attemptedIds.push(fixtureId);
    expect(createdBody.has_key).toBeTruthy();
    expect(JSON.stringify(createdBody)).not.toContain(secret);

    const reread = await listLlm(page);
    record("GET", "/api/v1/settings/llm", reread.response.status());
    const persisted = reread.rows.find((row) => row.id === fixtureId);
    expect(persisted?.label).toBe(fixturePrefix);
    expect(persisted?.has_key).toBeTruthy();
    persistedLabelVisible = persisted?.label === fixturePrefix;
    persistedHasKey = persisted?.has_key === true;
    persistedIsActive = persisted?.is_active === true;

    const activated = await page.request.post(`${BASE}/api/v1/settings/llm/${fixtureId}/activate`);
    activationStatus = activated.status();
    record("POST", `/api/v1/settings/llm/${fixtureId}/activate`, activated.status());
    expect(activated.ok()).toBeTruthy();
    activationActive = ((await activated.json()) as LlmRow).is_active;
    expect(activationActive).toBeTruthy();

    await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
    await expect(page.getByText(fixturePrefix)).toBeVisible({ timeout: 20_000 });
    const desktopBody = await page.locator("body").innerText();
    desktopSafeProjection = !desktopBody.includes(secret) && !desktopBody.includes("?key=") && !desktopBody.includes("api_key=");
    expect(desktopSafeProjection).toBeTruthy();

    await page.setViewportSize({ width: 390, height: 800 });
    for (const tab of ["API 凭证", "单场景覆盖", "MCP 接入", "预测设置", "发布配置", "本机界面语言"]) {
      await page.getByRole("button", { name: tab }).click();
      await expect(page.getByRole("button", { name: tab })).toBeVisible();
    }
    mobileScrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    mobileClientWidth = await page.evaluate(() => document.documentElement.clientWidth);
    expect(mobileScrollWidth).toBeLessThanOrEqual(mobileClientWidth);
    screenshot = path.resolve(__dirname, "../../output/playwright/settings-security-replay-mobile.png");
    fs.mkdirSync(path.dirname(screenshot), { recursive: true });
    await page.screenshot({ path: screenshot, fullPage: true });

    const deleted = await page.request.delete(`${BASE}/api/v1/settings/llm/${fixtureId}`);
    record("DELETE", `/api/v1/settings/llm/${fixtureId}`, deleted.status());
    expect(deleted.status()).toBe(204);
    deletedIds.push(fixtureId);
    fixtureId = null;

    const afterDelete = await listLlm(page);
    record("GET", "/api/v1/settings/llm", afterDelete.response.status());
    finalRemainingIds = afterDelete.rows.filter((row) => row.id === attemptedIds[0]).map((row) => row.id);
    expect(finalRemainingIds).toEqual([]);
  } finally {
    if (fixtureId) {
      const cleanup = await page.request.delete(`${BASE}/api/v1/settings/llm/${fixtureId}`);
      record("DELETE", `/api/v1/settings/llm/${fixtureId}`, cleanup.status());
      if (cleanup.ok() || cleanup.status() === 204) deletedIds.push(fixtureId);
    }
    if (originalActiveId && originalActiveId !== fixtureId) {
      const restore = await page.request.post(`${BASE}/api/v1/settings/llm/${originalActiveId}/activate`);
      record("POST", `/api/v1/settings/llm/${originalActiveId}/activate`, restore.status());
    }
    const evidence: ReplayEvidence = {
      fixture_prefix: fixturePrefix,
      request_summaries: requestSummaries,
      persisted_read_back: {
        created_id: attemptedIds[0] ?? null,
        label_visible: persistedLabelVisible,
        has_key: persistedHasKey,
        is_active: persistedIsActive,
        safe_projection: desktopSafeProjection,
      },
      activation: { status: activationStatus, active: activationActive },
      failed_validation: {
        status: failedValidationStatus,
        no_bearer_error: !/Bearer\s*['`]?\s*['`]?/i.test(failedValidationBody),
        no_fixture_created: failedValidationNoFixtureCreated,
      },
      cleanup: { attempted_ids: attemptedIds, deleted_ids: deletedIds, final_remaining_ids: finalRemainingIds },
      browser: { desktop_safe_projection: desktopSafeProjection, mobile_scroll_width: mobileScrollWidth, mobile_client_width: mobileClientWidth, screenshot },
    };
    fs.mkdirSync(path.dirname(EVIDENCE_PATH), { recursive: true });
    fs.writeFileSync(EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
  }
});

test("affected settings tabs keep unavailable, failed, and retired states truthful", async ({ page }) => {
  test.setTimeout(60_000);
  const responses: Array<{ method: string; path: string; status: number }> = [];
  const evidencePath = path.resolve(__dirname, "../../output/playwright/settings-security-state-evidence.json");
  const recordResponse = (response: Response) => {
    const url = new URL(response.url());
    if (url.pathname.startsWith("/api/v1/settings/") || url.pathname.startsWith("/api/v1/publish/")) {
      responses.push({ method: response.request().method(), path: url.pathname, status: response.status() });
    }
  };
  page.on("response", recordResponse);

  await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "发布配置" }).click();
  await page.waitForTimeout(1500);
  const publishingBody = await page.locator("body").innerText();
  const feishuResponse = responses.find((item) => item.path === "/api/v1/publish/feishu-config");
  const publishingSafe =
    !/sk-[a-z0-9]|api_key=|access_token=|app_secret_masked|bot_verification_token_masked|publishing-executors|ssh |pip install/i.test(
      publishingBody,
    );
  expect(publishingSafe).toBeTruthy();
  if (feishuResponse?.status === 404 || feishuResponse?.status === 400) {
    expect(publishingBody).toMatch(/未配置|暂不可用|尚未配置/);
  }

  // The retired "系统控制台日志" / "内核系统升级" panels no longer exist in the
  // product surface, so the remaining live sub-tabs are scanned for the same
  // unsafe markers instead of asserting against removed UI.
  await page.getByRole("button", { name: "MCP 接入" }).click();
  await page.waitForTimeout(800);
  const mcpBody = await page.locator("body").innerText();
  const unsafeLogMarker = mcpBody.match(/od_access_token|workspace_id=|user_id=|publishing-executors|ssh |pip install|debug_ref=/i)?.[0] ?? null;
  const mcpSafe = unsafeLogMarker === null;
  expect(mcpSafe, `unsafe log marker: ${unsafeLogMarker ?? "unknown"}`).toBeTruthy();

  await page.getByRole("button", { name: "本机界面语言" }).click();
  await page.waitForTimeout(500);
  const localeBody = await page.locator("body").innerText();
  const localeSafe = !/ssh |pip install|qianyan reload|publishing-executors/i.test(localeBody);
  expect(localeSafe).toBeTruthy();

  fs.mkdirSync(path.dirname(evidencePath), { recursive: true });
  fs.writeFileSync(
    evidencePath,
    `${JSON.stringify(
      {
        affected_ids: ["SET-01", "SET-06", "SET-07", "SET-10", "SHELL-01"],
        issue_ids: ["ISSUE-01", "ISSUE-02", "ISSUE-06", "ISSUE-07", "ISSUE-08"],
        feishu_status: feishuResponse?.status ?? null,
        responses,
        publishing_safe: publishingSafe,
        mcp_safe: mcpSafe,
        locale_safe: localeSafe,
      },
      null,
      2,
    )}\n`,
    "utf8",
  );
});
