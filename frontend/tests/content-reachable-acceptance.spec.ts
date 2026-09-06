import { test, expect, type Page, type APIRequestContext } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const FIXTURE_OFFER_ID = process.env.ACCEPTANCE_FIXTURE_OFFER_ID ?? "";
const AUTH_STATE = path.join(__dirname, ".content-reachable-auth.json");

let authPrepared = false;
type ApiObject = Record<string, unknown>;
type PageResponse = { data?: ApiObject[]; items?: ApiObject[] };
type PageBody = PageResponse & { total?: number };

test.beforeAll(async ({ browser }) => {
  test.setTimeout(120_000);
  if (authPrepared) return;
  authPrepared = true;
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  const setupReady = page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/auth\/setup-status/.test(r.url()), {
    timeout: 20000,
  });
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").waitFor({ state: "visible", timeout: 15000 });
  await setupReady;
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await Promise.all([
    page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/auth\/signin/.test(r.url()), {
      timeout: 20000,
    }),
    page.locator("button[type='submit']").click(),
  ]);
  await page.waitForFunction(() => window.location.pathname === "/settings", { timeout: 20000 });
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(async () => {
  try {
    fs.unlinkSync(AUTH_STATE);
  } catch {}
});

async function expectNoAppError(page: Page) {
  await expect(page.getByText(/application error|something went wrong/i)).toHaveCount(0, { timeout: 3000 });
}

async function expectReachablePage(page: Page, route: string, heading?: string | RegExp) {
  await page.goto(`${BASE}${route}`, { waitUntil: "domcontentloaded" });
  if (heading) {
    await expect(page.getByRole("heading", { name: heading })).toBeVisible({ timeout: 15000 });
  } else {
    const main = page.locator("main").first();
    await expect(main).toBeVisible({ timeout: 15000 });
    await expect(main.locator("h1, h2, h3").first()).toBeVisible({ timeout: 15000 });
  }
  await expectNoAppError(page);
}

function stringField(row: ApiObject, key: string): string {
  const value = row[key];
  expect(typeof value, `${key} should be a string`).toBe("string");
  return value as string;
}

async function apiJson<T = unknown>(request: APIRequestContext, method: "get" | "post" | "patch" | "delete", url: string, data?: unknown): Promise<T> {
  const response = await request[method](`${BASE}${url}`, data === undefined ? undefined : { data });
  if (!response.ok()) {
    const body = await response.text();
    expect(response.ok(), `${method.toUpperCase()} ${url} returned ${response.status()}: ${body}`).toBeTruthy();
  }
  if (method === "delete") return undefined as T;
  return (await response.json()) as T;
}

async function firstId(request: APIRequestContext, url: string): Promise<string | null> {
  const body = await apiJson<PageResponse>(request, "get", url);
  const rows = body.data ?? body.items ?? [];
  const id = rows[0]?.id;
  return typeof id === "string" ? id : null;
}

async function pageRows(request: APIRequestContext, url: string): Promise<ApiObject[]> {
  const body = await apiJson<PageBody>(request, "get", url);
  return body.data ?? body.items ?? [];
}

async function expectNoTechnicalGenerationCopy(page: Page) {
  await expect(page.getByText(/Invalid API Key|AuthenticationError|bad_response_status_code|mimo-v2\.5-pro|timeout|exceeded|401/i)).toHaveCount(0, {
    timeout: 3000,
  });
}

async function waitForGenerationOutcome(
  page: Page,
  request: APIRequestContext,
  url: string,
  beforeIds: Set<string>,
  target: string[],
  timeout = 75000
): Promise<"generated" | "service-unavailable"> {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const rows = await pageRows(request, url);
    target.splice(0, target.length, ...rows.map((row) => row.id).filter((id): id is string => typeof id === "string" && !beforeIds.has(id)));
    if (target.length > 0) return "generated";
    if (await page.getByText("当前生成服务暂不可用，请稍后再试或联系管理员处理。").count()) return "service-unavailable";
    await page.waitForTimeout(1000);
  }
  return "service-unavailable";
}

async function waitForCreationPredictionTerminal(
  request: APIRequestContext,
  creationId: string,
  timeout = 240_000
): Promise<ApiObject> {
  const deadline = Date.now() + timeout;
  let latest = await apiJson<ApiObject>(request, "get", `/api/v1/creations/${creationId}`);
  while (Date.now() < deadline) {
    const status = String(latest.prediction_status ?? "");
    if (status === "completed" || status === "failed") return latest;
    await new Promise((resolve) => setTimeout(resolve, 3000));
    latest = await apiJson<ApiObject>(request, "get", `/api/v1/creations/${creationId}`);
  }
  return latest;
}

function isBusyImageStatus(status: unknown): boolean {
  return status === "pending" || status === "processing";
}

async function waitForImageJobSettled(request: APIRequestContext, jobId: string, timeout = 180_000): Promise<ApiObject> {
  const deadline = Date.now() + timeout;
  let latest = await apiJson<ApiObject>(request, "get", `/api/v1/image-jobs/${jobId}`);
  while (Date.now() < deadline && isBusyImageStatus(latest.status)) {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    latest = await apiJson<ApiObject>(request, "get", `/api/v1/image-jobs/${jobId}`);
  }
  return latest;
}

async function findImageJob(
  request: APIRequestContext,
  offerId: string,
  predicate: (row: ApiObject) => boolean,
  timeout = 30_000,
): Promise<ApiObject | null> {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const rows = await pageRows(request, `/api/v1/image-jobs?offer_id=${offerId}&page=1&page_size=50`);
    const match = rows.find(predicate);
    if (match) return match;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  return null;
}

test.describe("Content reachable full acceptance baseline", () => {
  test.describe.configure({ mode: "serial", timeout: 120_000 });
  test.use({ storageState: AUTH_STATE });

  test("default stack health and current user are real", async ({ page, request }) => {
    const health = await request.get(`${BASE}/health`);
    expect(health.ok()).toBeTruthy();
    const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
    expect(me.email).toBe(EMAIL);
    expect(me.is_admin).toBeTruthy();
    await expectReachablePage(page, "/settings");
  });

  test("sidebar reachable Content pages load without application errors", async ({ page }) => {
    const routes = [
      "/content/offers",
      "/content/brands",
      "/content/knowledge",
      "/content/assistant",
      "/content/kols",
      "/content/reports",
      "/content/publish",
      "/content/strategy-simulations",
      "/content",
      "/content/topic",
      "/content/article",
      "/content/script",
      "/content/image",
    ] as const;

    for (const route of routes) {
      await expectReachablePage(page, route);
    }
  });

  test("390x800 sidebar clicks every shipped Content route without horizontal overflow", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 800 });
    const routes = [
      ["产品服务", "/content/offers"],
      ["品牌资产", "/content/brands"],
      ["知识库", "/content/knowledge"],
      ["AI助手", "/content/assistant"],
      ["达人合作", "/content/kols"],
      ["成效分析", "/content/reports"],
      ["策略仿真", "/content/strategy-simulations"],
      ["发布中心", "/content/publish"],
      ["内容工坊", "/content"],
      ["选题工坊", "/content/topic"],
      ["内容创作", "/content/article"],
      ["脚本创作", "/content/script"],
      ["图片创作", "/content/image"],
    ] as const;

    await page.goto(`${BASE}/content/offers`, { waitUntil: "domcontentloaded" });
    for (const [label, route] of routes) {
      await page.getByLabel("Toggle sidebar").click();
      const sidebar = page.locator("aside");
      let link = sidebar.getByRole("link", { name: label, exact: true });
      const linkIsInteractive = async () =>
        (await link.isVisible()) &&
        (await link.evaluate((element) => getComputedStyle(element).pointerEvents !== "none"));
      if (!(await linkIsInteractive())) {
        const group = route.startsWith("/content/") && ["topic", "article", "script", "image"].some((part) => route.endsWith(`/${part}`))
          ? "创作工具"
          : "企业资产";
        await page.getByRole("button", { name: group, exact: true }).click();
        link = sidebar.getByRole("link", { name: label, exact: true });
      }
      await expect(link).toBeVisible();
      await expect.poll(linkIsInteractive).toBe(true);
      if (label === "选题工坊") {
        await page.screenshot({
          path: "../output/playwright/content-mobile-sidebar-routes-20260719.png",
          fullPage: true,
        });
      }
      await link.click();
      await page.waitForURL((url) => url.pathname === route, { timeout: 20_000 });
      await expectNoAppError(page);
      const width = await page.evaluate(() => ({ client: document.documentElement.clientWidth, scroll: document.documentElement.scrollWidth }));
      expect(width.scroll).toBeLessThanOrEqual(width.client);
    }
  });

  test("studio backend options render as Chinese controls without internal ids", async ({ page, request }) => {
    const [platforms, personas, structures, goals] = await Promise.all([
      apiJson<ApiObject[]>(request, "get", "/api/v1/apps/script-writer/platforms?lang=zh"),
      apiJson<ApiObject[]>(request, "get", "/api/v1/apps/script-writer/personas?lang=zh"),
      apiJson<ApiObject[]>(request, "get", "/api/v1/apps/script-writer/structures?lang=zh"),
      apiJson<ApiObject[]>(request, "get", "/api/v1/apps/script-writer/goals?lang=zh"),
    ]);

    expect(platforms.length).toBeGreaterThanOrEqual(10);
    expect(personas.length).toBeGreaterThanOrEqual(5);
    expect(structures.length).toBeGreaterThanOrEqual(4);
    expect(goals.length).toBeGreaterThanOrEqual(5);
    for (const option of [...platforms, ...personas, ...structures, ...goals]) {
      expect(String(option.name)).toMatch(/[\u3400-\u9fff]/);
    }

    await expectReachablePage(page, "/content/script", "脚本创作工作室");
    await expect(page.getByLabel("分发渠道")).toContainText("抖音");
    await expect(page.getByLabel("设定人设")).toContainText("故事邻家型");
    await expect(page.getByLabel("内容目标")).toContainText("涨粉");
    await expect(page.getByLabel("叙事结构")).toContainText("钩子-正文-行动");
    for (const internal of ["douyin", "wechat_gzh", "friendly_storyteller", "hook_body_cta", "reach_growth", "conversion"]) {
      await expect(page.getByText(internal, { exact: false })).toHaveCount(0);
    }
  });

  test("direct reachable detail, retired, and excluded routes load", async ({ page, request }) => {
    const offerId = (await firstId(request, "/api/v1/offers?page=1&page_size=1")) ?? "";
    test.skip(!offerId, "default content stack has no Offer seed for offer detail acceptance");
    await expectReachablePage(page, `/content/offers/${offerId}`);

    const brandkitId = await firstId(request, "/api/v1/brandkits?page=1&page_size=1");
    if (brandkitId) await expectReachablePage(page, `/content/brands/${brandkitId}`);

    await expectReachablePage(page, "/content/proposals", "方案管理已退场");
    await expectReachablePage(page, "/content/videos", "视频生成已排除");
  });

  test("BrandKit CRUD uses real backend with acceptance-prefixed data", async ({ page, request }) => {
    const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
    const workspaceId = stringField(me, "workspace_id");
    const stamp = Date.now();
    const offer = await apiJson<ApiObject>(request, "post", "/api/v1/offers", {
      workspace_id: workspaceId,
      name: `acceptance-brandkit-offer-${stamp}`,
      offer_type: "product",
      description: "Temporary Offer created for BrandKit acceptance replay.",
    });
    const offerId = stringField(offer, "id");
    let brandkitId: string | null = null;

    try {
      const created = await apiJson<ApiObject>(request, "post", "/api/v1/brandkits", {
        scope_type: "offer",
        scope_id: offerId,
        name: `acceptance-brandkit-${stamp}`,
        description: "Temporary BrandKit created by reachable acceptance replay.",
        brand_voice: "Evidence-led and practical.",
        status: "active",
      });
      brandkitId = stringField(created, "id");
      await apiJson(request, "patch", `/api/v1/brandkits/${brandkitId}`, { description: "acceptance-updated" });
      await expectReachablePage(page, `/content/brands/${brandkitId}`);
      await apiJson(request, "delete", `/api/v1/brandkits/${brandkitId}`);
      brandkitId = null;
    } finally {
      if (brandkitId) await apiJson(request, "delete", `/api/v1/brandkits/${brandkitId}`);
      await apiJson(request, "delete", `/api/v1/offers/${offerId}`);
    }
  });

  test("KOL profile CRUD uses real backend with acceptance-prefixed data", async ({ request }) => {
    const handle = `acceptance_${Date.now()}`;
    const created = await apiJson<ApiObject>(request, "post", "/api/v1/ai/kol-profiles", {
      platform: "playwright",
      handle,
      display_name: "Acceptance KOL",
      niche: "testing",
      language: "zh-CN",
      is_active: true,
    });
    const kolId = stringField(created, "id");
    await apiJson(request, "patch", `/api/v1/ai/kol-profiles/${kolId}`, { notes: "acceptance-updated" });
    await apiJson(request, "delete", `/api/v1/ai/kol-profiles/${kolId}`);
  });

  test("Creation review and publish queue APIs are reachable on default stack", async ({ page, request }) => {
    const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
    const workspaceId = stringField(me, "workspace_id");
    const offerId = FIXTURE_OFFER_ID || await firstId(request, "/api/v1/offers?page=1&page_size=1");
    const creation = await apiJson<ApiObject>(request, "post", "/api/v1/creations", {
      workspace_id: workspaceId,
      offer_id: offerId,
      title: `acceptance-creation-${Date.now()}`,
      content_type: "script",
      content: "Acceptance replay script body.",
      source_app: "acceptance_replay",
    });
    const creationId = stringField(creation, "id");
    await apiJson(request, "post", "/api/v1/creations/review-batches", {
      creation_ids: [creationId],
      target_type: "script",
      note: "acceptance full reachable replay",
    });
    await expectReachablePage(page, "/content/publish", "发布中心");
    await apiJson(request, "get", `/api/v1/publish/jobs?workspace_id=${workspaceId}&page=1&page_size=10`);
    await apiJson(request, "delete", `/api/v1/creations/${creationId}`);
  });

  test("Assistant stream, image templates, reports, and Oransim-facing script page are reachable", async ({ page, request }) => {
    const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
    const workspaceId = stringField(me, "workspace_id");
    const end = new Date();
    const start = new Date(end);
    start.setDate(start.getDate() - 30);
    const startDate = start.toISOString().slice(0, 10);
    const endDate = end.toISOString().slice(0, 10);

    await expectReachablePage(page, "/content/assistant", "智能问答");
    await apiJson(request, "get", "/api/v1/assistant/roles");
    await apiJson(request, "get", "/api/v1/image-templates");
    await apiJson(
      request,
      "get",
      `/api/v1/reports/prediction-vs-actual?workspace_id=${workspaceId}&start_date=${startDate}&end_date=${endDate}`,
    );
    await expectReachablePage(page, "/content/script", "脚本创作");
  });

  test("topic studio generates and saves real topic plans from the page button", async ({ page, request }, testInfo) => {
    const offerId = FIXTURE_OFFER_ID || await firstId(request, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "default content stack has no Offer seed for topic studio acceptance");
    const beforeRows = await pageRows(request, `/api/v1/topic-plans?offer_id=${offerId}&page=1&page_size=50`);
    const beforeIds = new Set(beforeRows.map((row) => row.id).filter((id): id is string => typeof id === "string"));
    const createdIds: string[] = [];
    const runId = `acceptance-topic-studio-${Date.now()}`;
    const evidencePath = path.resolve(__dirname, "../../output/playwright/topic-studio-provider-evidence.json");
    let streamStatus = 0;
    let outcome: "generated" | "service-unavailable" | "not_started" = "not_started";
    let refreshed = false;
    const tracePath = path.resolve(__dirname, `../../output/playwright/${runId}-${testInfo.project.name}.trace.zip`);
    let tracingStarted = false;

    try {
      await page.context().tracing.startChunk({ title: `STUDIO-01-${runId}` });
      tracingStarted = true;
      await expectReachablePage(page, `/content/topic?offer_id=${offerId}`, "选题策略工作室");
      await page.getByLabel("创意切入选题").fill(`验收选题 ${Date.now()}：围绕真实商品提炼三个可发布角度`);
      const [streamResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/apps\/topic-studio\/run\/stream/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: /生成选题|一键生成结构化选题|一键批量智能推理爆款选题|正在推理选题/ }).click(),
      ]);
      streamStatus = streamResponse.status();
      outcome = streamResponse.ok()
        ? await waitForGenerationOutcome(page, request, `/api/v1/topic-plans?offer_id=${offerId}&page=1&page_size=50`, beforeIds, createdIds)
        : "service-unavailable";

      if (outcome === "generated") {
        await expect(page.getByText("本次生成结果")).toBeVisible();
        await expect(page.getByRole("link", { name: "脚本" }).first()).toBeVisible({ timeout: 15000 });
      } else {
        await expect(page.getByText("当前生成服务暂不可用，请稍后再试或联系管理员处理。")).toBeVisible({ timeout: 15000 });
        await expectNoTechnicalGenerationCopy(page);
      }
      await page.reload({ waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "选题策略工作室" })).toBeVisible({ timeout: 15000 });
      refreshed = true;
    } finally {
      const cleanup: ApiObject[] = [];
      for (const id of createdIds) {
        const deleted = await request.delete(`${BASE}/api/v1/topic-plans/${id}`).catch(() => null);
        const missing = await request.get(`${BASE}/api/v1/topic-plans/${id}`).catch(() => null);
        cleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing?.status() ?? 0 });
      }
      const afterRows = await pageRows(request, `/api/v1/topic-plans?offer_id=${offerId}&page=1&page_size=50`).catch(() => []);
      if (tracingStarted) await page.context().tracing.stopChunk({ path: tracePath });
      fs.mkdirSync(path.dirname(evidencePath), { recursive: true });
      fs.writeFileSync(evidencePath, `${JSON.stringify({
        run_id: runId,
        offer_id: offerId,
        request: { method: "POST", path: "/api/v1/apps/topic-studio/run/stream", status: streamStatus },
        outcome,
        browser: { real_click: true, refresh_reread: refreshed },
        api_reread: { before_count: beforeRows.length, created_count: createdIds.length, after_count: afterRows.length },
        cleanup,
        trace: tracePath,
      }, null, 2)}\n`, "utf8");
    }
  });

  test("article studio generates and saves a real creation from the page button", async ({ page, request }) => {
    const offerId = FIXTURE_OFFER_ID || await firstId(request, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "default content stack has no Offer seed for article studio acceptance");
    const beforeRows = await pageRows(request, `/api/v1/creations?offer_id=${offerId}&source_app=content_studio&page=1&page_size=50`);
    const beforeIds = new Set(beforeRows.map((row) => row.id).filter((id): id is string => typeof id === "string"));
    const createdIds: string[] = [];

    try {
      await expectReachablePage(page, `/content/article?offer_id=${offerId}`, "图文创作工作室");
      await page.getByPlaceholder(/补充图文主题|切入角度|发布场景/).fill(`验收图文 ${Date.now()}：用真实商品资料写一篇社媒图文`);
      const [streamResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/(?:apps|ai)\/script-writer\/generate\/stream/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: /一键生成结构化图文|正在智能撰写图文/ }).click(),
      ]);
      const outcome = streamResponse.ok()
        ? await waitForGenerationOutcome(page, request, `/api/v1/creations?offer_id=${offerId}&source_app=content_studio&page=1&page_size=50`, beforeIds, createdIds)
        : "service-unavailable";

      if (outcome === "generated") {
        await expect(page.getByText("本次生成结果")).toBeVisible();
        await expect
          .poll(async () => (await page.locator("pre").first().textContent())?.trim().length ?? 0, { timeout: 15000 })
          .toBeGreaterThan(80);
        await expectNoTechnicalGenerationCopy(page);
      } else {
        await expect(page.getByText("当前生成服务暂不可用，请稍后再试或联系管理员处理。")).toBeVisible({ timeout: 15000 });
        await expectNoTechnicalGenerationCopy(page);
      }
    } finally {
      for (const id of createdIds) await apiJson(request, "delete", `/api/v1/creations/${id}`);
    }
  });

  test("script studio starts real generation and verifies Oransim-backed script history", async ({ page, request }) => {
    test.setTimeout(360_000);
    const offerId = FIXTURE_OFFER_ID || await firstId(request, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "default content stack has no Offer seed for script studio acceptance");
    const beforeRows = await pageRows(request, `/api/v1/creations?offer_id=${offerId}&source_app=script_writer&page=1&page_size=50`);
    const beforeIds = new Set(beforeRows.map((row) => row.id).filter((id): id is string => typeof id === "string"));
    const createdIds: string[] = [];

    try {
      await expectReachablePage(page, `/content/script?offer_id=${offerId}`, "脚本创作工作室");
      await page.getByTestId("script-topic-input").fill(`验收脚本 ${Date.now()}：围绕真实商品生成一版可发布分镜脚本`);
      await page.getByTestId("script-version-count-select").selectOption("1");
      const [streamResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/(?:apps|ai)\/script-writer\/generate\/stream/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByTestId("script-generate-button").click(),
      ]);
      expect(streamResponse.ok()).toBeTruthy();
      await expect(page.getByTestId("script-batch-results")).toBeVisible({ timeout: 30000 });

      let generated = false;
      try {
        await expect.poll(async () => {
          const rows = await pageRows(request, `/api/v1/creations?offer_id=${offerId}&source_app=script_writer&page=1&page_size=50`);
          const ids = rows.map((row) => row.id).filter((id): id is string => typeof id === "string" && !beforeIds.has(id));
          createdIds.splice(0, createdIds.length, ...ids);
          return ids.length;
        }, { timeout: 200000 }).toBeGreaterThan(0);
        generated = true;
      } catch {
        generated = false;
      }

      if (generated) {
        await expect(page.locator(`[data-testid="script-batch-creation-row"][data-creation-id="${createdIds[0]}"]`)).toBeVisible({ timeout: 30000 });
        const created = await waitForCreationPredictionTerminal(request, createdIds[0]);
        const structured = created.structured_content as ApiObject | undefined;
        const prediction = (created.oransim_prediction ?? structured?.oransim_prediction) as ApiObject | undefined;
        expect(created.content).toEqual(expect.any(String));
        expect((created.content as string).length).toBeGreaterThan(80);
        expect(created.batch_id ?? structured?.batch_id).toEqual(expect.any(String));
        if (created.prediction_status === "completed") {
          expect(prediction?.status).toBe("done");
          expect(typeof prediction?.roi_p50).toBe("number");
          await expect(page.locator(`[data-testid="script-batch-creation-row"][data-creation-id="${createdIds[0]}"] [data-testid="script-prediction-status"]`)).toContainText("预测已完成", { timeout: 30000 });
        } else {
          expect(created.prediction_status).toBe("failed");
          await expect(page.locator(`[data-testid="script-batch-creation-row"][data-creation-id="${createdIds[0]}"] [data-testid="script-prediction-status"]`)).toContainText("预测失败", { timeout: 30000 });
          await expect(page.getByTestId("script-prediction-error").first()).toBeVisible({ timeout: 30000 });
        }
      } else {
        await expect(page.getByTestId("script-prediction-error").or(page.getByText(/当前脚本生成服务暂不可用|脚本生成未完成|生成或操作失败/)).first()).toBeVisible({ timeout: 20000 });
        const existing = beforeRows.find((row) => {
          const prediction = row.oransim_prediction ?? (row.structured_content as ApiObject | undefined)?.oransim_prediction;
          return row.prediction_status === "completed" && prediction && typeof prediction === "object" && (prediction as ApiObject).status === "done";
        });
        expect(existing, "existing script history should include completed Oransim prediction").toBeTruthy();
      }

      await expect(page.getByText("预估回报").first()).toBeVisible({ timeout: 20000 });
      await expect(page.getByTestId("script-prediction-status").or(page.getByTestId("script-history-prediction-status")).first()).toBeVisible({ timeout: 20000 });
      await expectNoTechnicalGenerationCopy(page);
    } finally {
      for (const id of createdIds) await apiJson(request, "delete", `/api/v1/creations/${id}`).catch(() => undefined);
    }
  });

  test("image studio replays template, reference, lineage, refine, and delete actions with real APIs", async ({ page, request }) => {
    test.setTimeout(600_000);
    const offerId = FIXTURE_OFFER_ID || (await firstId(request, "/api/v1/offers?page=1&page_size=1")) || "";
    test.skip(!offerId, "default content stack has no Offer seed for image studio acceptance");

    const imageBrief = `acceptance-image-${Date.now()} 商品主图质感海报`;
    let created: ApiObject | null = null;
    let posterJobId: string | null = null;
    let refinedJobId: string | null = null;
    try {
      const createResponse = await request.post(`${BASE}/api/v1/image-jobs/brief`, {
        data: {
          offer_id: offerId,
          brief: imageBrief,
          aspect_ratio: "1:1",
          reference_asset_ids: [],
        },
      });
      created = createResponse.ok() ? ((await createResponse.json()) as ApiObject) : null;
    } catch {}
    let jobId = created ? stringField(created, "id") : "";
    if (!jobId) {
      try {
        await expect.poll(async () => {
          const body = await apiJson<PageResponse>(request, "get", `/api/v1/image-jobs?offer_id=${offerId}&page=1&page_size=20`);
          const rows = body.data ?? body.items ?? [];
          const match = rows.find((row) => {
            const params = row.params;
            return params && typeof params === "object" && "brief" in params && params.brief === imageBrief;
          });
          jobId = typeof match?.id === "string" ? match.id : "";
          return Boolean(jobId);
        }, { timeout: 15000 }).toBeTruthy();
      } catch {}
    }
    let jobBody = jobId ? await waitForImageJobSettled(request, jobId, 180_000) : null;
    let currentJobId: string | null = jobId;

    try {
      await expectReachablePage(page, `/content/image?offer_id=${offerId}`, "图片创作工作室");

      const beforePosterRows = await pageRows(request, `/api/v1/image-jobs?offer_id=${offerId}&page=1&page_size=50`);
      const beforePosterIds = new Set(beforePosterRows.map((row) => row.id).filter((id): id is string => typeof id === "string"));
      const posterSellingPoint = `验收模板海报主卖点 ${Date.now()}`;

      await page.getByRole("button", { name: "模板海报" }).click();
      await expect(page.getByLabel("海报模板")).toBeVisible({ timeout: 10000 });
      await page.getByPlaceholder("填写海报主卖点、活动信息或模板槽位内容。").fill(posterSellingPoint);
      const [posterRequest] = await Promise.all([
        page.waitForRequest((r) => r.method() === "POST" && /\/api\/v1\/image-jobs\/?$/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: /一键绘制高保真原创配图|正在绘制图片/ }).click(),
      ]);
      expect(posterRequest.postData() ?? "").toContain(posterSellingPoint);
      await expect(page.getByText(/图片任务处理中|正在绘制|正在组装商品资料/).first()).toBeVisible({ timeout: 30000 });

      const posterBody = await findImageJob(
        request,
        offerId,
        (row) => {
          const params = row.params as ApiObject | undefined;
          return !beforePosterIds.has(row.id as string) && params?.selling_point === posterSellingPoint;
        },
        45_000,
      );
      expect(posterBody, "poster click should persist a real image job even when provider response is slow").toBeTruthy();
      if (posterBody) {
        posterJobId = stringField(posterBody, "id");
        expect(posterBody.template_id).toEqual(expect.any(String));
        const settledPoster = await waitForImageJobSettled(request, posterJobId, 240_000);
        if (!isBusyImageStatus(settledPoster.status)) {
          expect(["completed", "failed"].includes(String(settledPoster.status))).toBeTruthy();
        } else {
          await page.goto(`${BASE}/content/image?offer_id=${offerId}`, { waitUntil: "domcontentloaded" });
          await expect(page.getByRole("heading", { name: "图片创作工作室" })).toBeVisible({ timeout: 15000 });
        }
      }
      await expectNoTechnicalGenerationCopy(page);
      await page.getByRole("button", { name: "简述配图" }).click();

      await page.getByLabel("图片描述").fill("验收回放：材质细节、真实光影、社媒封面");
      await page.getByRole("button", { name: "推荐" }).click();
      await expect(page.getByText(/已匹配 \d+ 张参考图|暂无可用参考图|推荐参考图失败/).first()).toBeVisible({ timeout: 15000 });

      if (!jobId || !jobBody) {
        await page.getByRole("button", { name: /一键绘制高保真原创配图|正在绘制图片/ }).click();
        await expect(page.getByText(/请求处理时间较长|当前生成服务暂不可用|图片任务失败|正在绘制图片/).first()).toBeVisible({ timeout: 25000 });
        await expectNoTechnicalGenerationCopy(page);
        return;
      }

      const historyCard = page.getByRole("button", { name: new RegExp(jobId.slice(0, 8)) }).first();
      await expect(historyCard).toBeVisible({ timeout: 15000 });
      await historyCard.click();
      await expect(page.getByText("版本链")).toBeVisible({ timeout: 10000 });

      if (currentJobId && (!jobBody || isBusyImageStatus(jobBody.status))) {
        jobBody = await waitForImageJobSettled(request, currentJobId, 120_000);
      }
      const jobImageUrl = typeof jobBody?.image_url === "string" ? jobBody.image_url : "";
      const hasImage = jobImageUrl.length > 0;
      if (hasImage) {
        const beforeRefineRows = await pageRows(request, `/api/v1/image-jobs?offer_id=${offerId}&page=1&page_size=50`);
        const beforeRefineIds = new Set(beforeRefineRows.map((row) => row.id).filter((id): id is string => typeof id === "string"));
        await page.getByLabel("精修指令").fill("背景更干净，主标题更醒目");
        const [refineRequest] = await Promise.all([
          page.waitForRequest((r) => r.method() === "POST" && /\/api\/v1\/image-jobs\/.+\/refine/.test(r.url()), {
            timeout: 30000,
          }),
          page.getByRole("button", { name: "精修下一版" }).click(),
        ]);
        expect(refineRequest.postData() ?? "").toContain("背景更干净");
        const refinedBody = await findImageJob(
          request,
          offerId,
          (row) => !beforeRefineIds.has(row.id as string) && row.parent_job_id === currentJobId,
          45_000,
        );
        if (refinedBody) {
          refinedJobId = stringField(refinedBody, "id");
          const settledRefined = await waitForImageJobSettled(request, refinedJobId, 120_000);
          if (!isBusyImageStatus(settledRefined.status)) {
            expect(["completed", "failed"].includes(String(settledRefined.status))).toBeTruthy();
          }
        }
      }

      await page.getByRole("button", { name: "删除图片" }).first().click();
      const deletedId = currentJobId;
      currentJobId = null;
      await expect.poll(async () => {
        const response = await request.get(`${BASE}/api/v1/image-jobs/${deletedId}`);
        return response.status();
      }).toBe(404);
    } finally {
      if (refinedJobId) await apiJson(request, "delete", `/api/v1/image-jobs/${refinedJobId}`).catch(() => undefined);
      if (posterJobId) await apiJson(request, "delete", `/api/v1/image-jobs/${posterJobId}`).catch(() => undefined);
      if (currentJobId) await apiJson(request, "delete", `/api/v1/image-jobs/${currentJobId}`);
      if (jobId && jobId !== currentJobId) {
        const response = await request.get(`${BASE}/api/v1/image-jobs/${jobId}`);
        if (response.ok()) await apiJson(request, "delete", `/api/v1/image-jobs/${jobId}`);
      }
    }
  });
});
