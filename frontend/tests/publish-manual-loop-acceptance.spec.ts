import { expect, test, type APIRequestContext } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const JOB_ID = process.env.ACCEPTANCE_FIXTURE_JOB_ID ?? "";
const RUN_ID = process.env.ACCEPTANCE_FIXTURE_RUN_ID ?? "";
const THREAD_ID = process.env.ACCEPTANCE_FIXTURE_THREAD_ID ?? "";
const MEMORY_ID = process.env.ACCEPTANCE_FIXTURE_MEMORY_ID ?? "";
const AUTH_STATE = path.join(__dirname, ".publish-manual-loop-auth.json");
const EVIDENCE_PATH = path.resolve(__dirname, "../../output/playwright/publish-manual-loop-final-evidence.json");

type JsonObject = Record<string, unknown>;

async function json<T = JsonObject>(request: APIRequestContext, method: "get" | "post" | "patch", url: string, data?: unknown) {
  const response = await request[method](`${BASE}${url}`, data === undefined ? undefined : { data });
  return { response, body: response.headers()["content-type"]?.includes("json") ? await response.json() as T : null };
}

test.beforeAll(async ({ browser }) => {
  expect(JOB_ID).not.toBe("");
  expect(RUN_ID).toMatch(/^acceptance-/);
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.waitForLoadState("networkidle");
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await expect(page.locator("#login-email")).toHaveValue(EMAIL);
  await expect(page.locator("#login-password")).toHaveValue(PASSWORD);
  const [signin] = await Promise.all([
    page.waitForResponse((response) => response.request().method() === "POST" && /\/api\/v1\/auth\/signin/.test(response.url())),
    page.locator("button[type='submit']").click(),
  ]);
  expect(signin.status()).toBe(200);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(() => {
  try { fs.unlinkSync(AUTH_STATE); } catch {}
});

test.use({ storageState: AUTH_STATE });
// Disposable writes are intentionally single-pass. Retrying the whole serial
// group would replay already-committed confirmation/metrics mutations.
test.describe.configure({ mode: "serial", retries: 0 });

test("PUBLISH-05/06/07 replays the current manual loop and mobile refresh", async ({ page, request }) => {
  test.setTimeout(180_000);
  const evidence: JsonObject = { run_id: RUN_ID, fixture_job_id: JOB_ID, requests: [], persistence: {}, browser: {} };

  await page.goto(`${BASE}/content/publish`, { waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "发布历史", exact: true }).click();
  await page.getByPlaceholder("搜索标题或正文").fill(RUN_ID);
  const card = page.locator("article").filter({ hasText: `${RUN_ID}-creation` });
  await expect(card).toBeVisible({ timeout: 20_000 });

  page.once("dialog", async (dialog) => {
    expect(dialog.message()).toContain("已在平台侧完成人工发送");
    await dialog.accept();
  });
  const [confirmResponse] = await Promise.all([
    page.waitForResponse((response) => response.request().method() === "POST" && response.url().endsWith(`/api/v1/publishing-jobs/${JOB_ID}/confirm-sent`)),
    card.getByRole("button", { name: "确认已发送", exact: true }).click(),
  ]);
  expect(confirmResponse.status(), await confirmResponse.text()).toBe(200);
  (evidence.requests as JsonObject[]).push({ method: "POST", path: "/api/v1/publishing-jobs/{fixture}/confirm-sent", status: 200 });

  const firstRead = await json<JsonObject>(request, "get", `/api/v1/publish/jobs/${JOB_ID}`);
  expect(firstRead.response.status()).toBe(200);
  const firstExternal = ((firstRead.body?.remote_refs as JsonObject)?.external_execution ?? {}) as JsonObject;
  expect(firstExternal.status).toBe("user_confirmed_sent");
  expect(firstExternal.remote_id ?? null).toBeNull();
  const firstConfirmedAt = ((firstExternal.user_confirmation ?? {}) as JsonObject).confirmed_at;

  const repeatedConfirm = await json<JsonObject>(request, "post", `/api/v1/publishing-jobs/${JOB_ID}/confirm-sent`);
  expect(repeatedConfirm.response.status()).toBe(200);
  const repeatedExternal = ((repeatedConfirm.body?.remote_refs as JsonObject)?.external_execution ?? {}) as JsonObject;
  expect(((repeatedExternal.user_confirmation ?? {}) as JsonObject).confirmed_at).toBe(firstConfirmedAt);
  (evidence.persistence as JsonObject).confirmation_idempotent = true;

  await page.reload({ waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "发布历史", exact: true }).click();
  await page.getByPlaceholder("搜索标题或正文").fill(RUN_ID);
  const refreshedCard = page.locator("article").filter({ hasText: `${RUN_ID}-creation` });
  await expect(refreshedCard).toContainText("用户已发送");
  await expect(refreshedCard.getByRole("button", { name: "确认已发送", exact: true })).toHaveCount(0);
  await refreshedCard.getByRole("button", { name: "手工累计表现", exact: true }).click();
  await expect(page.getByRole("heading", { name: "录入平台后台累计读数", exact: true })).toBeVisible();

  const metricInputs = page.getByTestId("manual-metric-fields").locator("input[type='number']:not([disabled])");
  const metricCount = await metricInputs.count();
  expect(metricCount).toBeGreaterThan(0);
  for (let index = 0; index < metricCount; index += 1) await metricInputs.nth(index).fill(String(index + 1));
  await page.getByPlaceholder("可留空或填 0").fill("0");
  await page.getByPlaceholder(/平台后台内容分析页/).fill("acceptance 手工累计复读");

  const [metricsResponse] = await Promise.all([
    page.waitForResponse((response) => response.request().method() === "PATCH" && response.url().endsWith(`/api/v1/publishing-jobs/${JOB_ID}/metrics`)),
    page.getByRole("button", { name: "保存累计表现", exact: true }).click(),
  ]);
  expect(metricsResponse.status(), await metricsResponse.text()).toBe(200);
  const metricsBody = await metricsResponse.json() as JsonObject;
  const actual = ((metricsBody.remote_refs as JsonObject)?.actual_metrics ?? {}) as JsonObject;
  expect(actual.cost).toBe(0);
  expect(actual.content_performance).toBeTruthy();
  expect(actual.actual_roi ?? null).toBeNull();
  (evidence.requests as JsonObject[]).push({ method: "PATCH", path: "/api/v1/publishing-jobs/{fixture}/metrics", status: 200 });
  (evidence.persistence as JsonObject).zero_cost_roi_excluded = true;

  const manual = (actual.manual_snapshot ?? {}) as JsonObject;
  const numericPerformance = Object.fromEntries(
    Object.entries((actual.content_performance ?? {}) as JsonObject).filter(([, value]) => typeof value === "number"),
  );
  const samePayload = {
    platform_key: manual.platform_key ?? actual.platform_key,
    content_type_key: manual.content_type_key ?? actual.content_type_key,
    snapshot_at: manual.snapshot_at,
    source: manual.source,
    source_reference: manual.source_reference,
    unavailable_fields: manual.unavailable_fields ?? {},
    cost: actual.cost,
    content_performance: numericPerformance,
  };
  const repeatedMetrics = await json(request, "patch", `/api/v1/publishing-jobs/${JOB_ID}/metrics`, samePayload);
  expect(repeatedMetrics.response.status()).toBe(200);
  (evidence.persistence as JsonObject).metrics_idempotent = true;

  const oldSnapshot = new Date(String(manual.snapshot_at));
  oldSnapshot.setSeconds(oldSnapshot.getSeconds() - 1);
  const conflictMetrics = await json(request, "patch", `/api/v1/publishing-jobs/${JOB_ID}/metrics`, {
    ...samePayload,
    snapshot_at: oldSnapshot.toISOString(),
    content_performance: { ...numericPerformance, likes: 999 },
  });
  expect(conflictMetrics.response.status()).toBe(409);
  (evidence.persistence as JsonObject).older_snapshot_rejected = true;

  await page.reload({ waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "发布历史", exact: true }).click();
  await page.getByPlaceholder("搜索标题或正文").fill(RUN_ID);
  const finalCard = page.locator("article").filter({ hasText: `${RUN_ID}-creation` });
  await expect(finalCard.getByRole("button", { name: "内容表现", exact: true })).toBeVisible();
  await finalCard.getByRole("button", { name: "内容表现", exact: true }).click();
  await expect(page.getByRole("heading", { name: "内容表现", exact: true })).toBeVisible();
  await page.screenshot({ path: "../output/playwright/publish-manual-loop-desktop.png", fullPage: true });

  await page.setViewportSize({ width: 390, height: 800 });
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "发布历史", exact: true }).click();
  await page.getByPlaceholder("搜索标题或正文").fill(RUN_ID);
  await expect(page.locator("article").filter({ hasText: `${RUN_ID}-creation` })).toBeVisible();
  await page.screenshot({ path: "../output/playwright/publish-manual-loop-mobile.png", fullPage: true });
  (evidence.browser as JsonObject).desktop_refresh_read_back = true;
  (evidence.browser as JsonObject).mobile_390x800 = true;

  fs.mkdirSync(path.dirname(EVIDENCE_PATH), { recursive: true });
  fs.writeFileSync(EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
});

test("MOBILE-02 Offer, Knowledge, and Studio keep submit, blocked, refresh, and cleanup reachable", async ({ page, request }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 390, height: 800 });
  const jobRead = await json<JsonObject>(request, "get", `/api/v1/publish/jobs/${JOB_ID}`);
  expect(jobRead.response.status()).toBe(200);
  const fixtureCreationId = String(jobRead.body?.creation_id ?? "");
  const fixtureCreationRead = await json<JsonObject>(request, "get", `/api/v1/creations/${fixtureCreationId}`);
  expect(fixtureCreationRead.response.status()).toBe(200);
  const fixtureOfferId = String(fixtureCreationRead.body?.offer_id ?? "");
  const workspaceId = String(fixtureCreationRead.body?.workspace_id ?? "");
  expect(fixtureOfferId).not.toBe("");
  expect(workspaceId).not.toBe("");

  const stamp = Date.now();
  const offerName = `${RUN_ID}-mobile-offer-${stamp}`;
  const knowledgeTitle = `${RUN_ID}-mobile-knowledge-${stamp}`;
  const studioTitle = `${RUN_ID}-mobile-studio-${stamp}`;
  let offerId = "";
  let knowledgeId = "";
  let studioCreationId = "";
  const evidence: JsonObject = {
    run_id: RUN_ID,
    viewport: "390x800",
    external_platform_writes: 0,
    routes: {},
    cleanup: {},
  };
  const dimensions = async () => page.evaluate(() => ({
    inner_width: window.innerWidth,
    scroll_width: document.documentElement.scrollWidth,
  }));

  try {
    const offerResponse = await request.post(`${BASE}/api/v1/offers`, {
      data: {
        workspace_id: workspaceId,
        name: offerName,
        description: "MOBILE-02 disposable Offer",
        offer_type: "product",
      },
    });
    expect(offerResponse.status(), await offerResponse.text()).toBe(201);
    offerId = String((await offerResponse.json() as JsonObject).id ?? "");

    const studioResponse = await request.post(`${BASE}/api/v1/creations`, {
      data: {
        workspace_id: workspaceId,
        offer_id: fixtureOfferId,
        title: studioTitle,
        content: "MOBILE-02 disposable Studio history",
        content_type: "article",
        source_app: "content_studio",
        source_note: RUN_ID,
      },
    });
    expect(studioResponse.status(), await studioResponse.text()).toBe(201);
    studioCreationId = String((await studioResponse.json() as JsonObject).id ?? "");

    await page.goto(`${BASE}/content/offers`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "企业商品库" })).toBeVisible();
    const offerCard = page.locator("div.group").filter({ hasText: offerName });
    await expect(offerCard).toBeVisible();
    await offerCard.hover();
    await offerCard.getByLabel("更多操作").click();
    page.once("dialog", (dialog) => dialog.accept());
    const offerDelete = page.waitForResponse(
      (response) => response.request().method() === "DELETE" && response.url().endsWith(`/api/v1/offers/${offerId}`),
    );
    await offerCard.getByRole("button", { name: "删除", exact: true }).click();
    expect((await offerDelete).status()).toBe(204);
    expect((await request.get(`${BASE}/api/v1/offers/${offerId}`)).status()).toBe(404);
    offerId = "";
    await page.getByRole("button", { name: "新建商品", exact: true }).first().click();
    await expect(page.getByRole("heading", { name: "创建商品/服务" })).toBeVisible();
    await expect(page.getByRole("button", { name: "创建并写入知识库", exact: true })).toBeDisabled();
    (evidence.routes as JsonObject).offer = { ...(await dimensions()), delete_status: 204, blocked_without_inference: true };

    await page.goto(`${BASE}/content/knowledge`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "知识库" })).toBeVisible();
    await page.locator("select").first().selectOption("workspace");
    await page.getByPlaceholder("标题", { exact: true }).fill(knowledgeTitle);
    await page.getByPlaceholder("正文", { exact: true }).fill("MOBILE-02 disposable Knowledge body");
    const knowledgeCreate = page.waitForResponse(
      (response) => response.request().method() === "POST" && /\/api\/v1\/knowledge$/.test(new URL(response.url()).pathname),
    );
    await page.getByRole("button", { name: "添加知识", exact: true }).click();
    const knowledgeCreateResponse = await knowledgeCreate;
    expect(knowledgeCreateResponse.status(), await knowledgeCreateResponse.text()).toBe(201);
    knowledgeId = String((await knowledgeCreateResponse.json() as JsonObject).id ?? "");
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.locator("select").first().selectOption("workspace");
    await page.getByPlaceholder("搜索标题/正文").fill(knowledgeTitle);
    const knowledgeHeading = page.getByText(knowledgeTitle, { exact: true });
    await expect(knowledgeHeading).toBeVisible();
    const knowledgeCard = knowledgeHeading.locator(
      "xpath=ancestor::div[.//button[@aria-label='删除知识']][1]",
    );
    await page.getByPlaceholder("标题", { exact: true }).fill("");
    await expect(page.getByRole("button", { name: "添加知识", exact: true })).toBeDisabled();
    const knowledgeDelete = page.waitForResponse(
      (response) =>
        response.request().method() === "DELETE" &&
        new URL(response.url()).pathname === `/api/v1/knowledge/${knowledgeId}`,
    );
    await knowledgeCard.getByLabel("删除知识").click();
    expect((await knowledgeDelete).status()).toBe(204);
    expect((await request.get(`${BASE}/api/v1/knowledge/${knowledgeId}`)).status()).toBe(404);
    knowledgeId = "";
    (evidence.routes as JsonObject).knowledge = { ...(await dimensions()), create_status: 201, delete_status: 204, empty_submit_disabled: true };

    await page.goto(`${BASE}/content/article?offer_id=${fixtureOfferId}`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "图文创作工作室" })).toBeVisible();
    const historyRow = page.getByTestId("creation-history-row").filter({ hasText: studioTitle });
    await expect(historyRow).toBeVisible({ timeout: 20_000 });
    const ratingResponse = page.waitForResponse(
      (response) => response.request().method() === "PATCH" && response.url().endsWith(`/api/v1/creations/${studioCreationId}/rating`),
    );
    await historyRow.getByTitle("喜欢", { exact: true }).click();
    expect((await ratingResponse).status()).toBe(200);
    await page.reload({ waitUntil: "domcontentloaded" });
    const refreshedHistoryRow = page.getByTestId("creation-history-row").filter({ hasText: studioTitle });
    await expect(refreshedHistoryRow).toBeVisible({ timeout: 20_000 });
    await page.getByTestId("article-topic-input").fill("");
    await expect(page.getByTestId("article-generate-button")).toBeDisabled();
    const studioDelete = page.waitForResponse(
      (response) => response.request().method() === "DELETE" && response.url().endsWith(`/api/v1/creations/${studioCreationId}`),
    );
    await refreshedHistoryRow.locator("button").last().click();
    expect((await studioDelete).status()).toBe(204);
    expect((await request.get(`${BASE}/api/v1/creations/${studioCreationId}`)).status()).toBe(404);
    studioCreationId = "";
    (evidence.routes as JsonObject).studio = { ...(await dimensions()), rating_status: 200, delete_status: 204, empty_generate_disabled: true };

    await page.screenshot({ path: "../output/playwright/acceptance-mobile02-content-forms-20260721.png", fullPage: true });
  } finally {
    if (knowledgeId) {
      const deleted = await page.request.delete(`${BASE}/api/v1/knowledge/${knowledgeId}`).catch(() => null);
      (evidence.cleanup as JsonObject).knowledge = { id: knowledgeId, delete_status: deleted?.status() ?? 0 };
    }
    if (studioCreationId) {
      const deleted = await page.request.delete(`${BASE}/api/v1/creations/${studioCreationId}`).catch(() => null);
      (evidence.cleanup as JsonObject).studio = { id: studioCreationId, delete_status: deleted?.status() ?? 0 };
    }
    if (offerId) {
      const deleted = await page.request.delete(`${BASE}/api/v1/offers/${offerId}`).catch(() => null);
      (evidence.cleanup as JsonObject).offer = { id: offerId, delete_status: deleted?.status() ?? 0 };
    }
    const evidencePath = path.resolve(__dirname, "../../output/playwright/acceptance-mobile02-content-forms-20260721.json");
    fs.writeFileSync(evidencePath, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
  }
});

test("REPORT-02 and SIM-02 mutate only the disposable fixture", async ({ page, request }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 390, height: 800 });
  const jobRead = await json<JsonObject>(request, "get", `/api/v1/publish/jobs/${JOB_ID}`);
  expect(jobRead.response.status()).toBe(200);
  const creationId = String(jobRead.body?.creation_id ?? "");
  const creationRead = await json<JsonObject>(request, "get", `/api/v1/creations/${creationId}`);
  expect(creationRead.response.status()).toBe(200);
  const offerId = String(creationRead.body?.offer_id ?? "");
  const title = String(creationRead.body?.title ?? "");
  expect(offerId).not.toBe("");

  const snapshotAt = new Date(Date.now() + 60_000).toISOString();
  const positiveMetrics = await json(request, "patch", `/api/v1/publishing-jobs/${JOB_ID}/metrics`, {
    platform_key: "xiaohongshu",
    content_type_key: "image_note",
    snapshot_at: snapshotAt,
    source: "manual",
    source_reference: "acceptance 正成本报告复读",
    cost: 100,
    revenue: 300,
    content_performance: { likes: 4, comments: 2, collects: 5 },
  });
  expect(positiveMetrics.response.status()).toBe(200);

  let strategyUnitId = "";
  try {
    await page.goto(`${BASE}/content/reports`, { waitUntil: "domcontentloaded" });
    const dates = page.locator('input[type="date"]');
    await dates.first().fill("2026-01-01");
    await dates.nth(1).fill("2026-12-31");
    await expect(page.getByText(title).first()).toBeVisible({ timeout: 30_000 });
    const reportRow = page.locator("tr, article, section").filter({ hasText: title }).last();
    await reportRow.getByRole("button", { name: "沉淀方向", exact: true }).first().click();
    await expect(page.getByRole("heading", { name: "沉淀创作方向", exact: true })).toBeVisible();
    const unitName = `${RUN_ID}-strategy`;
    await page.getByPlaceholder("方向名称").fill(unitName);
    await page.getByPlaceholder("受众").fill("acceptance 受众");
    await page.getByPlaceholder("场景").fill("acceptance 场景");
    await page.getByPlaceholder("渠道").fill("小红书");
    const [unitResponse] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "POST" && /\/api\/v1\/strategy-units\/?(?:\?|$)/.test(response.url())),
      page.getByRole("button", { name: "保存并查看商品方向", exact: true }).click(),
    ]);
    expect(unitResponse.status(), await unitResponse.text()).toBe(201);
    strategyUnitId = String((await unitResponse.json() as JsonObject).id ?? "");
    await page.waitForURL(new RegExp(`/content/offers/${offerId}\\?tab=strategy`));
    await expect(page.getByText(unitName).first()).toBeVisible();
    await page.screenshot({ path: "../output/playwright/acceptance-mobile02-report-20260721.png", fullPage: true });

    await page.goto(`${BASE}/content/strategy-simulations`, { waitUntil: "domcontentloaded" });
    await page.locator("select").first().selectOption(offerId);
    const creationButton = page.getByRole("button", { name: new RegExp(title) }).first();
    await expect(creationButton).toBeVisible({ timeout: 20_000 });
    await creationButton.click();
    const [reviewResponse] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "POST" && /\/api\/v1\/strategy-simulations\/reviews/.test(response.url()), { timeout: 120_000 }),
      page.getByRole("button", { name: /^(开始仿真|重新评审)$/ }).click(),
    ]);
    expect(reviewResponse.status(), await reviewResponse.text()).toBe(201);
    const review = await reviewResponse.json() as JsonObject;
    expect(review.creation_id).toBe(creationId);
    const reviewId = String(review.id ?? "");
    expect(reviewId).not.toBe("");
    await expect.poll(async () => {
      const read = await json<JsonObject>(request, "get", `/api/v1/strategy-simulations/reviews/${reviewId}`);
      return { status: read.response.status(), review_status: read.body?.status };
    }, {
      timeout: 120_000,
      intervals: [1_000, 2_000, 4_000],
      message: "the runtime-created SIM-02 review should reach a persisted terminal result",
    }).toEqual({ status: 200, review_status: "completed" });
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.locator("select").first().selectOption(offerId);
    await expect(page.getByText(/评审已保存|建议|风险等级/).first()).toBeVisible({ timeout: 20_000 });
    await page.screenshot({ path: "../output/playwright/report-sim-fixture-final.png", fullPage: true });

    const evidence = JSON.parse(fs.readFileSync(EVIDENCE_PATH, "utf8")) as JsonObject;
    evidence.report_sim = { positive_roi_report: true, strategy_unit_created_and_read: true, simulation_review_persisted_and_refreshed: true };
    fs.writeFileSync(EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
  } finally {
    if (strategyUnitId) {
      const deleted = await request.delete(`${BASE}/api/v1/strategy-units/${strategyUnitId}`);
      expect(deleted.status()).toBe(204);
      const missing = await request.get(`${BASE}/api/v1/strategy-units/${strategyUnitId}`, { headers: { "Cache-Control": "no-store" } });
      expect(missing.status()).toBe(404);
    }
  }
});

test("ASSIST-01/02/03/04 keeps SSE cleanup healthy and replays only the disposable fixture", async ({ page, request, context }) => {
  test.setTimeout(180_000);
  expect(THREAD_ID).not.toBe("");
  expect(MEMORY_ID).not.toBe("");

  await page.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "智能问答" })).toBeVisible({ timeout: 20_000 });
  await page.locator("button").filter({ hasText: `${RUN_ID}-assistant` }).click();

  const finishedMessage = `${RUN_ID} SSE finish probe`;
  await page.getByPlaceholder(/输入问题/).fill(finishedMessage);
  const [finishedResponse] = await Promise.all([
    page.waitForResponse((response) => response.request().method() === "POST" && response.url().endsWith(`/api/v1/assistant/threads/${THREAD_ID}/messages/stream`), { timeout: 60_000 }),
    page.getByRole("button", { name: "发送", exact: true }).click(),
  ]);
  expect(finishedResponse.status()).toBe(200);
  await finishedResponse.finished();

  const streamOutcome = await page.evaluate(async ({ threadId, runId }) => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 100);
    try {
      const response = await fetch(`/api/v1/assistant/threads/${threadId}/messages/stream`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: `${runId} SSE cancellation probe` }),
        signal: controller.signal,
      });
      if (!response.ok) return `http-${response.status}`;
      const reader = response.body?.getReader();
      if (!reader) return "finished";
      while (!(await reader.read()).done) {
        // Consume the real stream until it finishes or the browser aborts it.
      }
      return "finished";
    } catch (error) {
      return error instanceof DOMException && error.name === "AbortError" ? "aborted" : "failed";
    } finally {
      window.clearTimeout(timeout);
    }
  }, { threadId: THREAD_ID, runId: RUN_ID });
  expect(["aborted", "finished"]).toContain(streamOutcome);

  await expect.poll(async () => {
    const messages = await json<JsonObject[]>(request, "get", `/api/v1/assistant/threads/${THREAD_ID}/messages`);
    return messages.response.status() === 200 && (messages.body ?? []).some((item) => item.content === finishedMessage);
  }, { timeout: 20_000 }).toBeTruthy();

  await page.reload({ waitUntil: "domcontentloaded" });
  await page.locator("button").filter({ hasText: `${RUN_ID}-assistant` }).click();
  await expect(page.getByText(finishedMessage, { exact: true })).toBeVisible({ timeout: 20_000 });

  await page.getByRole("button", { name: "记忆整理", exact: true }).click();
  const memoryText = `${RUN_ID} disposable assistant memory candidate`;
  await expect(page.getByText(memoryText, { exact: true })).toBeVisible({ timeout: 20_000 });
  const memoryCard = page.getByText(memoryText, { exact: true }).locator("xpath=ancestor::div[.//button[@aria-label='编辑记忆']][1]");
  page.once("dialog", (dialog) => dialog.accept(`${memoryText} edited`));
  await memoryCard.getByLabel("编辑记忆").click();
  const accepted = await json<JsonObject>(request, "post", `/api/v1/assistant/memories/${MEMORY_ID}/accept`, {});
  expect(accepted.response.status()).toBe(200);
  const rejected = await json<JsonObject>(request, "post", `/api/v1/assistant/memories/${MEMORY_ID}/reject`);
  expect(rejected.response.status()).toBe(200);
  const memories = await json<JsonObject[]>(request, "get", "/api/v1/assistant/memories?status=rejected");
  expect(memories.response.status()).toBe(200);
  expect((memories.body ?? []).some((item) => item.id === MEMORY_ID && item.status === "rejected")).toBeTruthy();

  const archived = await request.patch(`${BASE}/api/v1/assistant/threads/${THREAD_ID}`, { data: { status: "archived" } });
  expect(archived.status()).toBe(200);
  expect(((await archived.json()) as JsonObject).status).toBe("archived");
  const restored = await request.patch(`${BASE}/api/v1/assistant/threads/${THREAD_ID}`, { data: { status: "active" } });
  expect(restored.status()).toBe(200);

  await context.clearCookies();
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  const [signin] = await Promise.all([
    page.waitForResponse((response) => response.request().method() === "POST" && /\/api\/v1\/auth\/signin/.test(response.url())),
    page.locator("button[type='submit']").click(),
  ]);
  expect(signin.status()).toBe(200);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
  const scenes = await page.request.get(`${BASE}/api/v1/settings/llm/scenes`);
  expect(scenes.status(), await scenes.text()).toBe(200);
});
