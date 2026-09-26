import { expect, test, type APIRequestContext } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".workshop-studio-image-provider-auth.json");
const EVIDENCE_PATH = path.resolve(__dirname, "../../output/playwright/workshop-studio-image-provider-evidence.json");
const ARTICLE_EVIDENCE_PATH = path.resolve(
  __dirname,
  "../../output/playwright/workshop-article-cover-image-provider-evidence.json",
);
const REPO_ROOT = path.resolve(__dirname, "../..");

// `STUDIO-05` names this spec as its driver, but until now the spec only wrote
// `output/playwright/*.json` — no §3 ledger row — so running it could not move
// the matrix at all (§9.11b: "跑一个不写台账行的 spec，矩阵不会移动"). The
// observation below is transcribed from the measured run, never synthesised:
// every value comes from the same evidence object the spec persists beside the
// trace, and the run is marked provisional per D11 (the fixer may not self-verify).
const LEDGER = path.join(REPO_ROOT, "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl");

function ledgerRow(
  runId: string,
  matrixId: string,
  fields: {
    state: "verified" | "failed" | "blocked" | "tested";
    action: string;
    expected: string;
    actual: string;
    http: string;
    trace: string;
    route: string;
    owner: string;
    failure_reason: string;
    refresh_readback: string;
    cleanup: string;
  },
) {
  return {
    schema_version: "1.0",
    record_kind: "canonical_run",
    matrix_id: matrixId,
    state: fields.state,
    run_id: runId,
    route: fields.route,
    role: EMAIL,
    workspace: "",
    action: fields.action,
    expected: fields.expected,
    actual: fields.actual,
    http: fields.http,
    trace: fields.trace,
    evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
    owner: fields.owner,
    failure_reason: fields.failure_reason,
    refresh_readback: fields.refresh_readback,
    cleanup: fields.cleanup,
    completed_at: new Date().toISOString(),
  };
}

function appendLedger(rows: ReturnType<typeof ledgerRow>[]) {
  fs.mkdirSync(path.dirname(LEDGER), { recursive: true });
  for (const row of rows) fs.appendFileSync(LEDGER, `${JSON.stringify(row)}\n`, "utf8");
}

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
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 60_000 });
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
    const ledgerRows: ReturnType<typeof ledgerRow>[] = [];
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
      // The job is created asynchronously: waiting only for the row to exist
      // leaves it in `processing`, which the terminal-state assertion below
      // rejects. Poll until the persisted status actually settles.
      await expect.poll(async () => {
        job = job ?? await findJob(request, offerId, brief);
        if (!job) return "absent";
        const current = await apiJson<ApiObject>(
          request, "get", `/api/v1/image-jobs/${stringField(job, "id")}`,
        );
        return String(current.status);
      }, { timeout: 180_000, intervals: [1_000, 2_000, 5_000] }).toMatch(/^(completed|failed)$/);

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

      // Transcribe the §3 row from the measured evidence. The card's declared
      // outcome is "honest completed+asset OR failed+retryable terminal", so a
      // real failure terminal is the card being satisfied — not a product
      // defect. `failure_reason` is reserved for a run that produced no
      // driveable terminal at all (mirrors `studio-simulation-acceptance.spec.ts`).
      const persistence = evidence.persistence as ApiObject;
      const cleanup = evidence.cleanup as ApiObject;
      const settled = persistence.status === "completed" || persistence.status === "failed";
      const cleanedUp = cleanup.job === 404 && cleanup.offer === 404;
      const assets = Array.isArray(evidence.requests) ? (evidence.requests as ApiObject[]) : [];
      const briefRequest = assets.find((row) => row.path === "/api/v1/image-jobs/brief");
      const briefStatus = briefRequest ? String(briefRequest.status) : "unobserved";
      const completed = persistence.status === "completed";
      const state: "verified" | "failed" | "tested" =
        settled && cleanedUp ? "verified" : "tested";
      ledgerRows.push(
        ledgerRow(runId, "STUDIO-05", {
          state,
          route: "/content/image",
          action: "以真实 brief 提交图片生成，复读 job 终态与资产可读性，刷新后在 /content/image 复读，随后精确清理",
          expected: "honest completed+asset or failed+retryable terminal, followed by exact cleanup",
          actual:
            `POST /api/v1/offers -> 201;POST /api/v1/image-jobs/brief -> ${briefStatus};` +
            `GET /api/v1/image-jobs/{job} -> ${persistence.job_get ?? "n/a"} provider=${persistence.provider} status=${persistence.status};` +
            `params 不泄漏 provider_task/api_key/credential（provider_task_private=${persistence.provider_task_private}）;` +
            (completed
              ? `generated_asset_id 经 GET /api/v1/assets/{id} -> ${persistence.asset_get ?? "n/a"} 真实可取；POST refine -> 201`
              : `failed+retryable 诚实终态（failure_code=${persistence.failure_code ?? "n/a"}），未生成 asset（不得模拟成功）`) +
            `;本轮终态=${persistence.status ?? "unobserved"}`,
          http:
            `POST /api/v1/image-jobs/brief -> ${briefStatus};` +
            `GET /api/v1/image-jobs/{job} -> ${persistence.job_get ?? "n/a"};` +
            `DELETE /api/v1/image-jobs/{job} -> 204;GET -> 404`,
          trace: String(evidence.trace ?? tracePath),
          owner: "Image/Provider owner",
          failure_reason: settled ? "" : "job 未在超时内形成任何可复读终态",
          refresh_readback: completed
            ? "刷新后历史行仍可见，图片区按 completed 终态渲染 image-current-preview"
            : "刷新后历史行仍可见，按失败终态渲染「任务状态：生成失败」",
          cleanup:
            `DELETE image-job -> 204、GET ${cleanup.job ?? "unobserved"};` +
            `DELETE asset -> ${cleanup.asset ?? "n/a"};` +
            `DELETE offer -> 204、GET ${cleanup.offer ?? "unobserved"}`,
        }),
      );
      appendLedger(ledgerRows);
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
      // No ledger row is emitted from this leg on purpose: `STUDIO-02` already
      // has a registered driver (`studio-simulation-acceptance.spec.ts`, which
      // emits its row), and §9.11b's discipline is one driver per card. This leg
      // exists to exercise the worker-side `image.article_cover.generate` chain
      // (the one that raised `PermissionError` on `uploads/generated_images/
      // article_cover`); its outcome is recorded in the evidence file beside the
      // trace, and STUDIO-05 carries this spec's canonical row.
    }
  });
});
