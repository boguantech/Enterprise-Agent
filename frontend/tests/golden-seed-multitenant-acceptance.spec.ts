import { expect, test, type Page } from "@playwright/test";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
// Golden Seed credentials are loaded by scripts/golden-acceptance.ps1 from the
// private Docker secret volume. ACCEPTANCE_PASSWORD remains a compatibility
// override for existing CI runners, but is not required for local replay.
const PASSWORD = process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? process.env.ACCEPTANCE_PASSWORD;
test.use({ screenshot: "off", trace: "off" });

const ROLES = [
  {
    email: "golden.source-admin@golden.internal",
    role: "workspace_admin",
    workspace: "source",
    settingsAllowed: false,
  },
  {
    email: "golden.source-user@golden.internal",
    role: "content_user",
    workspace: "source",
    settingsAllowed: false,
  },
  {
    email: "golden.clone-admin@golden.internal",
    role: "workspace_admin",
    workspace: "clone",
    settingsAllowed: false,
  },
  {
    email: "golden.clone-user@golden.internal",
    role: "content_user",
    workspace: "clone",
    settingsAllowed: false,
  },
] as const;

async function signIn(page: Page, email: string) {
  if (!PASSWORD) throw new Error("Golden Seed account password is unavailable");
  const setupStatusPromise = page.waitForResponse(
    (response) => response.request().method() === "GET" && response.url().endsWith("/api/v1/auth/setup-status"),
  );
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  expect((await setupStatusPromise).status()).toBe(200);
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(PASSWORD);
  await expect(page.locator("button[type='submit']")).toBeEnabled();
  // The signin limiter is 5/60s per client IP and this spec signs in as seven
  // identities in a row, so the sixth hits it. A 429 is an environment
  // condition, never a product failure: back off and retry, the same contract
  // `domain-access-acceptance.spec.ts` already implements.
  const deadline = Date.now() + 180_000;
  for (;;) {
    // WebKit can keep the Tailwind transition in an unstable state after the
    // password fill. Force only the click dispatch; the real sign-in request,
    // HttpOnly cookie, and redirect assertions remain unchanged.
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes("/api/v1/auth/signin"),
      { timeout: 30_000 },
    );
    await page.locator("button[type='submit']").click({ force: true });
    const response = await responsePromise;
    if (response.status() !== 429) break;
    if (Date.now() > deadline) throw new Error("RATE_LIMIT: signin still 429 after 180s");
    await page.context().clearCookies();
    await page.waitForTimeout(15_000);
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(PASSWORD);
  }
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
  await expect(page.locator("body")).not.toContainText("上游连接未通过");
}

async function jsonResponse(page: Page, path: string) {
  const response = await page.request.get(`${BASE}${path}`);
  const body = response.headers()["content-type"]?.includes("json") ? await response.json() : null;
  return { response, body };
}

function rows(body: unknown): Array<Record<string, unknown>> {
  if (Array.isArray(body)) return body as Array<Record<string, unknown>>;
  if (body && typeof body === "object") {
    const value = body as { items?: unknown; data?: unknown };
    if (Array.isArray(value.items)) return value.items as Array<Record<string, unknown>>;
    if (Array.isArray(value.data)) return value.data as Array<Record<string, unknown>>;
  }
  return [];
}

function assertSafeProjection(body: unknown, options: { allowProviderIds?: boolean; allowEndpoint?: boolean } = {}) {
  const serialized = JSON.stringify(body);
  const forbidden = options.allowEndpoint
    ? /api_key|access_token|secret_value/i
    : options.allowProviderIds
      ? /api_key|access_token|secret_value|base_url/i
      : /api_key|access_token|secret_value|base_url|provider_config_id/i;
  expect(serialized).not.toMatch(forbidden);
}

test.describe.serial("Golden Seed 双 Workspace Cookie/RBAC 真实回放", () => {
  test.skip(!PASSWORD, "需要通过 scripts/golden-acceptance.ps1 从 Golden Seed 私有卷加载账号密码");

  for (const actor of ROLES) {
    test(`${actor.email} 只能读取所属 Workspace 并拒绝 Provider 控制面`, async ({ page }) => {
      await signIn(page, actor.email);
      const meResult = await jsonResponse(page, "/api/v1/auth/me");
      expect(meResult.response.status()).toBe(200);
      expect(meResult.body.content_role).toBe(actor.role);
      expect(meResult.body.workspace_id).toBeTruthy();
      const workspaceId = String(meResult.body.workspace_id);

      const offersResult = await jsonResponse(page, "/api/v1/offers?page=1&page_size=100");
      expect(offersResult.response.status()).toBe(200);
      const offerRows = rows(offersResult.body);
      expect(offerRows.length).toBeGreaterThan(0);
      expect(offerRows.every((row) => String(row.workspace_id) === workspaceId)).toBeTruthy();

      const capabilitiesResult = await jsonResponse(page, "/api/v1/capabilities");
      expect(capabilitiesResult.response.status()).toBe(200);
      assertSafeProjection(capabilitiesResult.body);
      expect(JSON.stringify(capabilitiesResult.body)).toContain("image_gen");

      const providerAuthResult = await jsonResponse(page, "/api/v1/admin/provider-authorizations");
      expect(providerAuthResult.response.status()).toBe(403);
      expect((await page.request.get(`${BASE}/api/v1/settings/llm`)).status()).toBe(403);

      await page.goto(`${BASE}/content/offers`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "企业商品库" })).toBeVisible({ timeout: 30_000 });
      await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
      await expect(page.getByText("当前账号不是全局管理员")).toBeVisible({
        timeout: 30_000,
      });
    });
  }

  test("super_admin 可读取两个 Workspace 的安全管理面", async ({ page }) => {
    await signIn(page, "golden.super-admin@golden.internal");
    const meResult = await jsonResponse(page, "/api/v1/auth/me");
    expect(meResult.response.status()).toBe(200);
    expect(meResult.body.content_role).toBe("super_admin");

    const workspacesResult = await jsonResponse(page, "/api/v1/workspaces?page=1&page_size=100");
    expect(workspacesResult.response.status()).toBe(200);
    // Golden Seed itself has two curated tenants. Local replay may also retain
    // an explicitly named acceptance-* disposable workspace; it must not make
    // the Golden login path unusable or force a destructive refresh.
    const workspaceRows = rows(workspacesResult.body);
    const goldenWorkspaceRows = workspaceRows.filter(
      (row) => !String(row.name ?? "").startsWith("acceptance-"),
    );
    expect(goldenWorkspaceRows.length).toBeGreaterThanOrEqual(2);

    const providerAuthResult = await jsonResponse(page, "/api/v1/admin/provider-authorizations");
    expect(providerAuthResult.response.status()).toBe(200);
    expect(rows(providerAuthResult.body)).toHaveLength(4);
    assertSafeProjection(providerAuthResult.body, { allowProviderIds: true });

    const llmResult = await jsonResponse(page, "/api/v1/settings/llm");
    expect(llmResult.response.status()).toBe(200);
    assertSafeProjection(llmResult.body, { allowEndpoint: true });
    await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
    await expect(page.getByText(/Golden Seed|Codex APIs|提供商/).first()).toBeVisible({ timeout: 30_000 });
  });
});
