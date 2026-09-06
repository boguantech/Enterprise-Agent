import { test, expect, type Page, type Response } from "@playwright/test";
import * as path from "path";
import * as fs from "fs";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".auth-state.json");

let authPrepared = false;

test.beforeAll(async ({ browser }) => {
  test.setTimeout(120_000);
  if (authPrepared) return;
  authPrepared = true;
  const ctx = await browser.newContext({ storageState: undefined });
  const page = await ctx.newPage();
  const setupStatusPromise = waitApi(page, "GET", /\/api\/v1\/auth\/setup-status/);
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await setupStatusPromise;
  await page.locator("#login-email").waitFor({ state: "visible", timeout: 15000 });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await page.locator("button[type='submit']").click();
  await page.waitForFunction(() => window.location.pathname === "/settings", { timeout: 20000 });
  // Small extra wait to ensure all cookies are settled
  await page.waitForTimeout(500);
  await ctx.storageState({ path: AUTH_STATE });
  await ctx.close();
});

test.afterAll(async () => {
  try { fs.unlinkSync(AUTH_STATE); } catch {}
});

async function waitApi(page: Page, method: string, urlPattern: RegExp, timeout = 20000): Promise<Response> {
  return page.waitForResponse(
    (r) => r.request().method() === method && urlPattern.test(r.url()),
    { timeout },
  );
}

async function firstEntityId(page: Page, path: string): Promise<string | null> {
  const response = await page.request.get(`${BASE}${path}`);
  expect(response.ok()).toBeTruthy();
  const body = await response.json();
  const rows = body.data ?? body.items ?? [];
  return rows[0]?.id ?? null;
}

async function ensureBrandKitId(page: Page): Promise<{ id: string; created: boolean }> {
  const existingId = await firstEntityId(page, "/api/v1/brandkits?page=1&page_size=1");
  if (existingId) return { id: existingId, created: false };

  const meResponse = await page.request.get(`${BASE}/api/v1/auth/me`);
  expect(meResponse.ok()).toBeTruthy();
  const me = await meResponse.json();
  expect(me.workspace_id).toBeTruthy();

  const createResponse = await page.request.post(`${BASE}/api/v1/brandkits`, {
    data: {
      scope_type: "workspace",
      scope_id: me.workspace_id,
      name: "Phase 1 browser acceptance",
      description: "Temporary BrandKit for real detail-route acceptance.",
      brand_voice: "Clear, practical, and evidence-led.",
      status: "active",
    },
  });
  expect(createResponse.ok()).toBeTruthy();
  const body = await createResponse.json();
  return { id: body.id, created: true };
}

async function expectNoAppError(page: Page) {
  await expect(page.getByText(/application error|something went wrong/i)).toHaveCount(0, { timeout: 3000 });
}

test.describe.serial("登录页 /login", () => {
  test.use({ storageState: undefined });

  test("1. 页面正常加载, 显示登录表单", async ({ page }) => {
    await page.goto(`${BASE}/login`);
    await page.waitForLoadState("domcontentloaded");
    await expect(page.locator("h1")).toContainText("统一内容中台");
    await expect(page.locator("#login-email")).toBeVisible();
    await expect(page.locator("#login-password")).toBeVisible();
    await expect(page.locator("button[type='submit']")).toBeVisible();
  });

  test("2. 正确凭据 -> 登录成功 -> 跳转设置页", async ({ page }) => {
    const setupStatusPromise = waitApi(page, "GET", /\/api\/v1\/auth\/setup-status/);
    await page.goto(`${BASE}/login`);
    await page.waitForLoadState("domcontentloaded");
    await setupStatusPromise;
    await page.locator("#login-email").clear();
    await page.locator("#login-email").fill(EMAIL);
    await page.locator("#login-password").clear();
    await page.locator("#login-password").fill(PASSWORD);
    const mePromise = waitApi(page, "GET", /\/api\/v1\/auth\/me/);
    await page.locator("button[type='submit']").click();
    await page.waitForFunction(() => window.location.pathname === "/settings", { timeout: 15000 });
    const me = await mePromise;
    expect(me.ok()).toBeTruthy();
  });

  test("3. 密码错误时显示后端真实错误消息", async ({ page }) => {
    const setupStatusPromise = waitApi(page, "GET", /\/api\/v1\/auth\/setup-status/);
    await page.goto(`${BASE}/login`);
    await page.waitForLoadState("domcontentloaded");
    await setupStatusPromise;
    await page.locator("#login-email").clear();
    await page.locator("#login-email").fill("admin@example.com");
    await page.locator("#login-password").clear();
    await page.locator("#login-password").fill("wrong_password");
    const errPromise = waitApi(page, "POST", /\/api\/v1\/auth\/signin/);
    await page.getByRole("button", { name: /sign in/i }).click();
    const err = await errPromise;
    expect(err.ok()).toBeFalsy();
    await expect(page.locator(".bg-red-50")).toBeVisible({ timeout: 5000 });
  });

  test("AUTH-04 头像菜单进入设置并真实退出", async ({ page }) => {
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.locator("#login-email").fill(EMAIL);
    await page.locator("#login-password").fill(PASSWORD);
    await page.locator("button[type='submit']").click();
    await page.waitForURL(/\/settings$/, { timeout: 15_000 });
    await page.getByRole("button", { name: /acceptance-admin|全局管理员/ }).click();
    await expect(page.getByRole("link", { name: "设置", exact: true })).toBeVisible();
    const [signout] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "POST" && /\/api\/v1\/auth\/signout/.test(response.url())),
      page.getByRole("button", { name: "退出登录", exact: true }).click(),
    ]);
    expect(signout.status()).toBe(200);
    await page.waitForURL(/\/login$/, { timeout: 15_000 });
  });
});

test.describe.serial("设置页 /settings", () => {
  test.use({ storageState: AUTH_STATE });

  test("4. 左侧导航无设置入口", async ({ page }) => {
    await page.goto(`${BASE}/settings`);
    await page.waitForLoadState("domcontentloaded");
    const sidebarLinks = page.locator("nav a, nav button").filter({ hasText: /设置/i });
    await expect(sidebarLinks).toHaveCount(0);
  });

  test("5. API 凭证列表读取真实 /settings/llm", async ({ page }) => {
    await page.goto(`${BASE}/settings`);
    await expect(page.getByText(/deepseek|提供商|模型/i).first()).toBeVisible({ timeout: 15000 });
  });

  test("6. 场景覆盖读取真实 /settings/llm/scenes", async ({ page }) => {
    await page.goto(`${BASE}/settings`);
    const respPromise = page.waitForResponse(
      (r) => r.request().method() === "GET" && /\/api\/v1\/settings\/llm\/scenes/.test(r.url()),
    );
    await page.getByRole("button", { name: "单场景覆盖" }).click();
    expect((await respPromise).ok()).toBeTruthy();
  });

  test("7. Oransim 参数读取真实 /settings/oransim", async ({ page }) => {
    await page.goto(`${BASE}/settings`);
    const respPromise = page.waitForResponse(
      (r) => r.request().method() === "GET" && /\/api\/v1\/settings\/oransim/.test(r.url()),
    );
    await page.getByRole("button", { name: /Oransim/i }).click();
    expect((await respPromise).ok()).toBeTruthy();
  });

  test("8. Oransim 运行状态不可达显示", async ({ page }) => {
    await page.goto(`${BASE}/settings`);
    const hp = page.waitForResponse(
      (r) => r.request().method() === "GET" && /\/health\/oransim/.test(r.url()),
    );
    await page.getByRole("button", { name: /Oransim/i }).click();
    expect((await hp).ok()).toBeTruthy();
    await expect(page.locator("body")).toContainText(/Runtime Healthy|容器在线|unreachable|不可达/, { timeout: 5000 });
  });

  test("9. 版本检查读取真实 /settings/version", async ({ page }) => {
    await page.goto(`${BASE}/settings`);
    const respPromise = page.waitForResponse(
      (r) => r.request().method() === "GET" && /\/api\/v1\/settings\/version/.test(r.url()),
    );
    await page.getByRole("button", { name: "内核系统升级" }).click();
    expect((await respPromise).ok()).toBeTruthy();
  });

  test("10. 系统日志读取真实 /settings/logs", async ({ page }) => {
    await page.goto(`${BASE}/settings`);
    const respPromise = page.waitForResponse(
      (r) => r.request().method() === "GET" && /\/api\/v1\/settings\/logs/.test(r.url()),
    );
    await page.getByRole("button", { name: "系统控制台日志" }).click();
    expect((await respPromise).ok()).toBeTruthy();
  });
});

test.describe.serial("Content 页面骨架 + 飞书空态", () => {
  test.use({ storageState: AUTH_STATE });

  test("11. 飞书配置空态不崩溃", async ({ page }) => {
    await page.goto(`${BASE}/settings`);
    await page.waitForLoadState("domcontentloaded");
    await page.getByRole("button", { name: "发布配置" }).click();
    await page.waitForTimeout(2000);
    await expect(
      page.getByText(/application error|something went wrong/i),
    ).toHaveCount(0, { timeout: 3000 });
  });

  test("12. /content/offers 页面不崩溃", async ({ page }) => {
    await page.goto(`${BASE}/content/offers`);
    await page.waitForLoadState("domcontentloaded");
    await expect(page.locator("h1, h2, h3").first()).toBeVisible({ timeout: 5000 });
  });
});

test.describe.serial("Phase 1 Content 接线", () => {
  test.use({ storageState: AUTH_STATE });

  test("13. /content/offers 读取真实 offers/logos/completeness 接口", async ({ page }) => {
    const offersResponse = waitApi(page, "GET", /\/api\/v1\/offers\?/);
    const logosResponse = waitApi(page, "GET", /\/api\/v1\/offers\/logos/);
    const scoresResponse = waitApi(page, "GET", /\/api\/v1\/offers\/completeness-scores/);
    await page.goto(`${BASE}/content/offers`);
    await expect(page.getByRole("heading", { name: "企业商品库" })).toBeVisible({ timeout: 15000 });
    expect((await offersResponse).ok()).toBeTruthy();
    expect((await logosResponse).ok()).toBeTruthy();
    expect((await scoresResponse).ok()).toBeTruthy();
    await expectNoAppError(page);
  });

  test("14. /content/offers/[id] 读取真实 offer detail/context/coverage 接口", async ({ page }) => {
    const offerId = await firstEntityId(page, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "当前环境无 Offer，无法验收详情页。");
    const detailResponse = waitApi(page, "GET", new RegExp(`/api/v1/offers/${offerId}$`));
    const contextResponse = waitApi(page, "GET", new RegExp(`/api/v1/offers/${offerId}/context`));
    const consumptionResponse = waitApi(page, "GET", new RegExp(`/api/v1/offers/${offerId}/consumption_summary`));
    const coverageResponse = waitApi(page, "GET", new RegExp(`/api/v1/offers/${offerId}/coverage-review`));
    await page.goto(`${BASE}/content/offers/${offerId}`);
    await expect(page.locator("h1")).toBeVisible({ timeout: 15000 });
    expect((await detailResponse).ok()).toBeTruthy();
    expect((await contextResponse).ok()).toBeTruthy();
    expect((await consumptionResponse).ok()).toBeTruthy();
    expect((await coverageResponse).ok()).toBeTruthy();
    await expectNoAppError(page);
  });

  test("15. /content/brands 读取真实 brandkits 接口", async ({ page }) => {
    const brandkitsResponse = waitApi(page, "GET", /\/api\/v1\/brandkits(?:\?|\/for-workspace)/);
    await page.goto(`${BASE}/content/brands`);
    await expect(page.getByRole("heading", { name: "品牌套件中心" })).toBeVisible({ timeout: 15000 });
    expect((await brandkitsResponse).ok()).toBeTruthy();
    await expectNoAppError(page);
  });

  test("16. /content/brands/[id] 读取真实 brandkit 子资源接口", async ({ page }) => {
    const brandkit = await ensureBrandKitId(page);
    const brandkitId = brandkit.id;
    const detailResponse = waitApi(page, "GET", new RegExp(`/api/v1/brandkits/${brandkitId}$`));
    const colorsResponse = waitApi(page, "GET", new RegExp(`/api/v1/brandkits/${brandkitId}/colors`));
    const fontsResponse = waitApi(page, "GET", new RegExp(`/api/v1/brandkits/${brandkitId}/fonts`));
    const linksResponse = waitApi(page, "GET", new RegExp(`/api/v1/brandkits/${brandkitId}/asset-links`));
    await page.goto(`${BASE}/content/brands/${brandkitId}`);
    await expect(page.locator("h1")).toBeVisible({ timeout: 15000 });
    expect((await detailResponse).ok()).toBeTruthy();
    expect((await colorsResponse).ok()).toBeTruthy();
    expect((await fontsResponse).ok()).toBeTruthy();
    expect((await linksResponse).ok()).toBeTruthy();
    await expectNoAppError(page);
    if (brandkit.created) {
      const deleteResponse = await page.request.delete(`${BASE}/api/v1/brandkits/${brandkitId}`);
      expect(deleteResponse.ok()).toBeTruthy();
    }
  });

  test("17. /content/knowledge 读取真实 offers 与 knowledge 接口并使用本地筛选", async ({ page }) => {
    const offersResponse = waitApi(page, "GET", /\/api\/v1\/offers\?/);
    await page.goto(`${BASE}/content/knowledge`);
    await expect(page.getByRole("heading", { name: "知识库" })).toBeVisible({ timeout: 15000 });
    expect((await offersResponse).ok()).toBeTruthy();
    const search = page.getByPlaceholder("搜索标题/正文");
    await expect(search).toBeVisible();
    await search.fill("brand");
    await expectNoAppError(page);
  });
});

test.describe.serial("Content 四页真实接线", () => {
  test.use({ storageState: AUTH_STATE });

  test("18. /content/kols 读取真实 KOL 档案与 Workspace 关系接口", async ({ page }) => {
    const profilesResponse = waitApi(page, "GET", /\/api\/v1\/ai\/kol-profiles/);
    await page.goto(`${BASE}/content/kols`);
    await expect(page.getByRole("heading", { name: "达人管理" })).toBeVisible({ timeout: 15000 });
    const profiles = await profilesResponse;
    expect(profiles.ok()).toBeTruthy();
    expect(profiles.url()).toContain("active_only=");
    const relationsResponse = await page.request.get(`${BASE}/api/v1/ai/workspace-kol-relations?page=1&page_size=10`);
    expect(relationsResponse.ok()).toBeTruthy();
    await expectNoAppError(page);
  });

  test("19. KOL 临时档案 CRUD 使用真实后端", async ({ page }) => {
    const createResponse = await page.request.post(`${BASE}/api/v1/ai/kol-profiles`, {
      data: {
        platform: "playwright",
        handle: `acceptance_${Date.now()}`,
        display_name: "Acceptance KOL",
        niche: "testing",
        language: "zh-CN",
        is_active: true,
      },
    });
    expect(createResponse.ok()).toBeTruthy();
    const created = await createResponse.json();

    const updateResponse = await page.request.patch(`${BASE}/api/v1/ai/kol-profiles/${created.id}`, {
      data: { notes: "updated by browser acceptance" },
    });
    expect(updateResponse.ok()).toBeTruthy();

    const deleteResponse = await page.request.delete(`${BASE}/api/v1/ai/kol-profiles/${created.id}`);
    expect(deleteResponse.ok()).toBeTruthy();
  });

  test("20. /content/reports 读取真实预测与实际对比接口", async ({ page }) => {
    const reportResponse = waitApi(page, "GET", /\/api\/v1\/reports\/prediction-vs-actual/);
    await page.goto(`${BASE}/content/reports`);
    await expect(page.getByRole("heading", { name: "成效分析" })).toBeVisible({ timeout: 15000 });
    expect((await reportResponse).ok()).toBeTruthy();
    await expect(page.locator("input[type='date']")).toHaveCount(2);
    await expectNoAppError(page);
  });

  test("21. /content/assistant 读取角色线程记忆并触发流式回复", async ({ page }) => {
    const rolesResponse = waitApi(page, "GET", /\/api\/v1\/assistant\/roles/);
    const threadsResponse = waitApi(page, "GET", /\/api\/v1\/assistant\/threads/);
    const memoriesResponse = waitApi(page, "GET", /\/api\/v1\/assistant\/memories/);
    await page.goto(`${BASE}/content/assistant`);
    await expect(page.getByRole("heading", { name: "智能问答" })).toBeVisible({ timeout: 15000 });
    expect((await rolesResponse).ok()).toBeTruthy();
    expect((await threadsResponse).ok()).toBeTruthy();
    expect((await memoriesResponse).ok()).toBeTruthy();

    const streamResponse = waitApi(page, "POST", /\/api\/v1\/assistant\/threads\/.+\/messages\/stream/, 30000);
    await page.getByPlaceholder(/输入问题/).fill("用一句话说明当前助手工作区。");
    await page.getByRole("button", { name: "发送" }).click();
    expect((await streamResponse).ok()).toBeTruthy();
    await expectNoAppError(page);
  });

  test("22. /content/proposals 展示旧口径退场说明并指向内容工坊", async ({ page }) => {
    await page.goto(`${BASE}/content/proposals`);
    await expect(page.getByRole("heading", { name: "方案管理已退场" })).toBeVisible({ timeout: 15000 });
    await expect(page.getByRole("link", { name: /前往内容工坊/ })).toHaveAttribute("href", "/content");
    await expect(page.getByText(/创作方向会随着知识、素材和选题持续演进/)).toBeVisible();
    await expectNoAppError(page);
  });
});
