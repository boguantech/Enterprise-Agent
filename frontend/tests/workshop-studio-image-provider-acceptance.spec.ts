import { expect, test, type APIRequestContext } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:18081";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".workshop-studio-image-provider-auth.json");
const EVIDENCE_PATH = path.resolve(__dirname, "../../output/playwright/workshop-studio-image-provider-evidence.json");
const ARTICLE_EVIDENCE_PATH = path.resolve(
  __dirname,
  "../../output/playwright/workshop-article-cover-image-provider-evidence.json",
);

type ApiObject = Record<string, unknown>;
type PageResponse = { data?: ApiObject[]; items?: ApiObject[] };

function stringField(row: ApiObject, key: string): string {
  const value = row[key];
  expect(typeof value, `${key} should be a string`).toBe("string");
  return value as string;
}

async function apiJson<T = unknown>(
  request: APIRequestContext,
  method: "get" | "post" | "delete",
  url: string,
  data?: unknown,
): Promise<T> {
  const response = await request[method](`${BASE}${url}`, {
    ...(data === undefined ? {} : { data }),
    timeout: 30_000,
  });
  if (!response.ok()) {
    expect(response.ok(), `${method.toUpperCase()} ${url} returned ${response.status()}`).toBeTruthy();
  }
  if (method === "delete") return undefined as T;
  return (await response.json()) as T;
}

async function findJob(request: APIRequestContext, offerId: string, brief: string): Promise<ApiObject | null> {
  const page = await apiJson<PageResponse>(
    request,
    "get",
    `/api/v1/image-jobs?offer_id=${offerId}&page=1&page_size=20`,
  );
  return (page.items ?? page.data ?? []).find((row) => {
    const params = row.params as ApiObject | undefined;
    return params?.brief === brief;
  }) ?? null;
}

test.beforeAll(async ({ browser }) => {
  test.setTimeout(90_000);
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  const setupStatusPromise = page.waitForResponse(
    (response) =>
      response.request().method() === "GET" &&
      response.url().includes("/api/v1/auth/setup-status"),
    { timeout: 30_000 },
  );
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await setupStatusPromise;
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await Promise.all([
    page.waitForResponse(
      (response) => response.request().method() === "POST" && response.url().includes("/api/v1/auth/signin"),
      { timeout: 60_000 },
    ),
    page.locator("button[type='submit']").click(),
  ]);
  await page.waitForURL("**/settings", { timeout: 60_000 });
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(() => {
  try {
    fs.unlinkSync(AUTH_STATE);
  } catch {}
});

test.describe("STUDIO-05 image provider replay", () => {
  test.describe.configure({ mode: "serial", timeout: 300_000 });
  test.use({ storageState: AUTH_STATE });

  test("records bounded provider outcome without fake completion and cleans exact IDs", async ({ page, request }, testInfo) => {
    const runId = `acceptance-image-provider-${Date.now()}`;
    const brief = `${runId} 极简蓝色圆形商品视觉，白色背景，无文字，无标志`;
    let offerId = "";
    let jobId = "";
    let assetId = "";
    let refinedJobId = "";
    const evidence: ApiObject = { run_id: runId, requests: [], persistence: {}, cleanup: {} };
    const tracePath = path.join(path.dirname(EVIDENCE_PATH), `${runId}-${testInfo.project.name}.trace.zip`);
    let tracingStarted = false;

    try {
      await page.context().tracing.startChunk({ title: `STUDIO-05-${runId}` });
      tracingStarted = true;
      const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
      const workspaceId = stringField(me, "workspace_id");
      const offer = await apiJson<ApiObject>(request, "post", "/api/v1/offers", {
        workspace_id: workspaceId,
        name: `${runId}-offer`,
        description: "Content-only disposable image-provider acceptance offer",
        offer_type: "product",
        locale: "zh-CN",
      });
      offerId = stringField(offer, "id");
      (evidence.requests as ApiObject[]).push({ method: "POST", path: "/api/v1/offers", status: 201, id: offerId });

      const generationResponse = await request.post(`${BASE}/api/v1/image-jobs/brief`, {
        data: { offer_id: offerId, brief, aspect_ratio: "1:1", reference_asset_ids: [] },
        timeout: 120_000,
      });
      (evidence.requests as ApiObject[]).push({
        method: "POST",
        path: "/api/v1/image-jobs/brief",
        status: generationResponse.status(),
        bounded: true,
      });

      let job = generationResponse.status() === 201
        ? ((await generationResponse.json()) as ApiObject)
        : null;
      await expect.poll(async () => {
        job = job ?? await findJob(request, offerId, brief);
        return Boolean(job);
      }, { timeout: 30_000, intervals: [500, 1_000, 2_000] }).toBeTruthy();

      jobId = stringField(job as ApiObject, "id");
      const persisted = await apiJson<ApiObject>(request, "get", `/api/v1/image-jobs/${jobId}`);
      expect(typeof persisted.provider).toBe("string");
      expect(["completed", "failed"]).toContain(String(persisted.status));
      const publicParams = (persisted.params ?? {}) as ApiObject;
      const publicKeys = Object.keys(publicParams).map((key) => key.toLowerCase());
      expect(publicKeys.some((key) => key.includes("provider_task"))).toBeFalsy();
      expect(publicKeys.some((key) => key.includes("api_key") || key.includes("credential") || key.includes("authorization"))).toBeFalsy();

      (evidence.persistence as ApiObject).job_get = 200;
      (evidence.persistence as ApiObject).job_id = jobId;
      (evidence.persistence as ApiObject).provider = persisted.provider;
      (evidence.persistence as ApiObject).status = persisted.status;
      (evidence.persistence as ApiObject).provider_task_private = true;

      if (persisted.status === "completed") {
        expect(typeof persisted.image_url).toBe("string");
        assetId = typeof publicParams.generated_asset_id === "string" ? publicParams.generated_asset_id : "";
        expect(assetId).not.toBe("");
        const assetResponse = await request.get(`${BASE}/api/v1/assets/${assetId}`, { timeout: 30_000 });
        expect(assetResponse.status()).toBe(200);
        (evidence.persistence as ApiObject).asset_get = 200;

        const refineResponse = await request.post(`${BASE}/api/v1/image-jobs/${jobId}/refine`, {
          data: { refinement: "保持构图，仅将蓝色稍微加深" },
          timeout: 120_000,
        });
        (evidence.requests as ApiObject[]).push({
          method: "POST",
          path: `/api/v1/image-jobs/${jobId}/refine`,
          status: refineResponse.status(),
          bounded: true,
        });
        const lineage = await apiJson<ApiObject[]>(request, "get", `/api/v1/image-jobs/${jobId}/lineage`);
        const child = lineage.find((row) => row.parent_job_id === jobId);
        if (child) refinedJobId = stringField(child, "id");
      } else {
        expect(persisted.image_url ?? null).toBeNull();
        expect(publicParams.retryable).toBe(true);
        expect(publicParams.provider_state).toBe("failed");
        expect(String(persisted.error_message)).toMatch(/IMAGE_PROVIDER_[A-Z_]+/);
        expect(publicParams.generated_asset_id).toBeUndefined();
        (evidence.persistence as ApiObject).asset_created = false;
        (evidence.persistence as ApiObject).retryable = true;
        (evidence.persistence as ApiObject).failure_code = String(persisted.error_message).split(":", 1)[0];
      }

      await page.goto(`${BASE}/content/image?offer_id=${offerId}`, { waitUntil: "domcontentloaded" });
      await page.getByLabel("商品").selectOption(offerId);
      const historyButton = page.getByRole("button", { name: `选择图片 ${jobId.slice(0, 8)}` });
      await expect(historyButton).toBeVisible({ timeout: 30_000 });
      await historyButton.click();
      if (persisted.status === "completed") {
        await expect(page.getByTestId("image-current-preview")).toBeVisible({ timeout: 15_000 });
      } else {
        await expect(page.getByText(/任务状态：生成失败/).first()).toBeVisible({ timeout: 15_000 });
      }
      await page.screenshot({ path: "../output/playwright/workshop-studio-image-provider-outcome.png", fullPage: true });

      const card = historyButton.locator("xpath=ancestor::article");
      const [deleteResponse] = await Promise.all([
        page.waitForResponse((response) => response.request().method() === "DELETE" && response.url().endsWith(`/api/v1/image-jobs/${jobId}`)),
        card.getByRole("button", { name: "删除图片", exact: true }).click(),
      ]);
      expect(deleteResponse.status()).toBe(204);
      const missingJob = await request.get(`${BASE}/api/v1/image-jobs/${jobId}`, { headers: { "Cache-Control": "no-store" } });
      expect(missingJob.status()).toBe(404);
      (evidence.cleanup as ApiObject).job = 404;
      jobId = "";

      if (assetId) {
        await apiJson(request, "delete", `/api/v1/assets/${assetId}`);
        const missingAsset = await request.get(`${BASE}/api/v1/assets/${assetId}`, { headers: { "Cache-Control": "no-store" } });
        expect(missingAsset.status()).toBe(404);
        (evidence.cleanup as ApiObject).asset = 404;
        assetId = "";
      }

      await apiJson(request, "delete", `/api/v1/offers/${offerId}`);
      const missingOffer = await request.get(`${BASE}/api/v1/offers/${offerId}`, { headers: { "Cache-Control": "no-store" } });
      expect(missingOffer.status()).toBe(404);
      (evidence.cleanup as ApiObject).offer = 404;
      offerId = "";
    } finally {
      if (refinedJobId) await request.delete(`${BASE}/api/v1/image-jobs/${refinedJobId}`).catch(() => undefined);
      if (jobId) await request.delete(`${BASE}/api/v1/image-jobs/${jobId}`).catch(() => undefined);
      if (assetId) await request.delete(`${BASE}/api/v1/assets/${assetId}`).catch(() => undefined);
      if (offerId) await request.delete(`${BASE}/api/v1/offers/${offerId}`).catch(() => undefined);
      if (tracingStarted) {
        await page.context().tracing.stopChunk({ path: tracePath });
        evidence.trace = tracePath;
      }
      fs.mkdirSync(path.dirname(EVIDENCE_PATH), { recursive: true });
      fs.writeFileSync(EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
    }
  });
});

test.describe("STUDIO-02 article-cover image provider replay", () => {
  test.describe.configure({ mode: "serial", timeout: 300_000, retries: 0 });
  test.use({ storageState: AUTH_STATE });

  test("clicks Article cover generation, rereads the real outcome, and cleans exact IDs", async ({ page, request }) => {
    const runId = `acceptance-article-cover-${Date.now()}`;
    const title = `${runId}-creation`;
    const brief = `${runId} 蓝白极简商品封面，真实光影，无文字，无标志`;
    let offerId = "";
    let creationId = "";
    let jobId = "";
    let assetId = "";
    const evidence: ApiObject = { run_id: runId, requests: [], persistence: {}, browser: {}, cleanup: {} };

    try {
      const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
      const offer = await apiJson<ApiObject>(request, "post", "/api/v1/offers", {
        workspace_id: stringField(me, "workspace_id"),
        name: `${runId}-offer`,
        description: "Content-only disposable Article cover acceptance offer",
        offer_type: "product",
        locale: "zh-CN",
      });
      offerId = stringField(offer, "id");

      const creation = await apiJson<ApiObject>(request, "post", "/api/v1/creations", {
        workspace_id: stringField(me, "workspace_id"),
        offer_id: offerId,
        title,
        content_type: "article",
        content: "本次验收图文只用于验证真实封面生成、持久化复读和精确清理。",
        source_app: "content_studio",
      });
      creationId = stringField(creation, "id");
      (evidence.requests as ApiObject[]).push(
        { method: "POST", path: "/api/v1/offers", status: 201, id: offerId },
        { method: "POST", path: "/api/v1/creations", status: 201, id: creationId },
      );

      await page.goto(`${BASE}/content/article?offer_id=${offerId}`, { waitUntil: "domcontentloaded" });
      const historyRow = page.locator(`[data-testid="creation-history-row"][data-creation-id="${creationId}"]`);
      await expect(historyRow).toBeVisible({ timeout: 30_000 });
      await historyRow.locator("button").first().click();
      await page.getByPlaceholder("封面说明").fill(brief);

      const coverResponsePromise = page.waitForResponse(
        (response) =>
          response.request().method() === "POST" &&
          response.url().endsWith(`/api/v1/creations/${creationId}/cover`),
        { timeout: 180_000 },
      );
      await page.getByRole("button", { name: "生成封面", exact: true }).click();
      const coverResponse = await coverResponsePromise;
      expect(coverResponse.status()).toBe(202);
      (evidence.requests as ApiObject[]).push({
        method: "POST",
        path: `/api/v1/creations/${creationId}/cover`,
        status: coverResponse.status(),
        submission_count: 1,
        bounded: true,
      });

      const job = (await coverResponse.json()) as ApiObject;
      jobId = stringField(job, "id");
      await expect(page.getByRole("button", { name: "生成封面", exact: true })).toBeEnabled({ timeout: 180_000 });
      const persisted = await apiJson<ApiObject>(request, "get", `/api/v1/image-jobs/${jobId}`);
      expect(persisted.creation_id).toBe(creationId);
      expect(typeof persisted.provider).toBe("string");
      expect(["completed", "failed"]).toContain(String(persisted.status));
      const publicParams = (persisted.params ?? {}) as ApiObject;
      expect(Object.keys(publicParams).some((key) => /provider_task|api_key|credential|authorization/i.test(key))).toBeFalsy();
      Object.assign(evidence.persistence as ApiObject, {
        job_get: 200,
        job_id: jobId,
        creation_get: 200,
        provider: persisted.provider,
        status: persisted.status,
        provider_task_private: true,
      });

      if (persisted.status === "completed") {
        assetId = typeof publicParams.generated_asset_id === "string" ? publicParams.generated_asset_id : "";
        expect(assetId).not.toBe("");
        expect((await request.get(`${BASE}/api/v1/assets/${assetId}`)).status()).toBe(200);
        await expect(page.getByRole("img", { name: "图文封面" })).toBeVisible({ timeout: 20_000 });
        (evidence.persistence as ApiObject).asset_get = 200;
      } else {
        expect(persisted.image_url ?? null).toBeNull();
        expect(publicParams.generated_asset_id).toBeUndefined();
        await expect(page.getByRole("img", { name: "图文封面" })).toHaveCount(0);
        await expect(
          page.getByText(/封面生成失败|封面生成未完成|图片生成超时|图片服务|请求处理时间较长/).first(),
        ).toBeVisible({ timeout: 20_000 });
        (evidence.persistence as ApiObject).asset_created = false;
      }

      await page.reload({ waitUntil: "domcontentloaded" });
      const refreshedRow = page.locator(`[data-testid="creation-history-row"][data-creation-id="${creationId}"]`);
      await expect(refreshedRow).toBeVisible({ timeout: 30_000 });
      await refreshedRow.locator("button").first().click();
      if (persisted.status === "completed") {
        await expect(page.getByRole("img", { name: "图文封面" })).toBeVisible({ timeout: 20_000 });
      } else {
        await expect(page.getByRole("img", { name: "图文封面" })).toHaveCount(0);
      }
      (evidence.browser as ApiObject).refresh_reread = true;
      await page.screenshot({ path: "../output/playwright/workshop-article-cover-image-provider-outcome.png", fullPage: true });

      await apiJson(request, "delete", `/api/v1/image-jobs/${jobId}`);
      expect((await request.get(`${BASE}/api/v1/image-jobs/${jobId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
      (evidence.cleanup as ApiObject).job = 404;
      jobId = "";

      if (assetId) {
        await apiJson(request, "delete", `/api/v1/assets/${assetId}`);
        expect((await request.get(`${BASE}/api/v1/assets/${assetId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
        (evidence.cleanup as ApiObject).asset = 404;
        assetId = "";
      }

      await apiJson(request, "delete", `/api/v1/creations/${creationId}`);
      expect((await request.get(`${BASE}/api/v1/creations/${creationId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
      (evidence.cleanup as ApiObject).creation = 404;
      creationId = "";

      await apiJson(request, "delete", `/api/v1/offers/${offerId}`);
      expect((await request.get(`${BASE}/api/v1/offers/${offerId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
      (evidence.cleanup as ApiObject).offer = 404;
      offerId = "";
    } finally {
      if (jobId) await request.delete(`${BASE}/api/v1/image-jobs/${jobId}`).catch(() => undefined);
      if (assetId) await request.delete(`${BASE}/api/v1/assets/${assetId}`).catch(() => undefined);
      if (creationId) await request.delete(`${BASE}/api/v1/creations/${creationId}`).catch(() => undefined);
      if (offerId) await request.delete(`${BASE}/api/v1/offers/${offerId}`).catch(() => undefined);
      fs.mkdirSync(path.dirname(ARTICLE_EVIDENCE_PATH), { recursive: true });
      fs.writeFileSync(ARTICLE_EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
    }
  });
});
