import { expect, test, type APIRequestContext } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".workshop-brand-knowledge-auth.json");
const FIXTURE_STATE_PATH = path.resolve(__dirname, "../../output/playwright/workshop-brand-knowledge-fixture.json");
const EVIDENCE_PATH = path.resolve(__dirname, "../../output/playwright/workshop-brand-knowledge-evidence.json");
const KNOWLEDGE_EVIDENCE_PATH = path.resolve(
  __dirname,
  "../../output/playwright/workshop-knowledge-qa-evidence.json",
);

type ApiObject = Record<string, unknown>;
type FixtureState = {
  run_id: string;
  offer_id: string;
  brandkit_id: string;
  knowledge_id: string;
  offer_name: string;
  knowledge_title: string;
  initial_voice: string;
};

function stringField(row: ApiObject, key: string): string {
  const value = row[key];
  expect(typeof value, `${key} should be a string`).toBe("string");
  return value as string;
}

async function apiJson<T = unknown>(
  request: APIRequestContext,
  method: "get" | "post" | "patch" | "delete",
  url: string,
  data?: unknown,
  timeout = 30_000,
): Promise<T> {
  const response = await request[method](`${BASE}${url}`, {
    ...(data === undefined ? {} : { data }),
    timeout,
  });
  if (!response.ok()) {
    expect(response.ok(), `${method.toUpperCase()} ${url} returned ${response.status()}`).toBeTruthy();
  }
  if (method === "delete") return undefined as T;
  return (await response.json()) as T;
}

async function pollVoiceJob(request: APIRequestContext, brandkitId: string, jobId: string): Promise<ApiObject> {
  for (let index = 0; index < 90; index += 1) {
    const job = await apiJson<ApiObject>(
      request,
      "get",
      `/api/v1/brandkits/${brandkitId}/voice-suggestion-jobs/${jobId}`,
    );
    if (["completed", "failed", "cancelled"].includes(String(job.status))) return job;
    await new Promise((resolve) => setTimeout(resolve, 2_000));
  }
  throw new Error("voice suggestion job did not reach a terminal state in 90 polls");
}

test.beforeAll(async ({ browser }) => {
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  const setupStatusPromise = page.waitForResponse(
    (response) => response.request().method() === "GET" && response.url().includes("/api/v1/auth/setup-status"),
  );
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await setupStatusPromise;
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await Promise.all([
    page.waitForResponse((response) => response.request().method() === "POST" && response.url().includes("/api/v1/auth/signin")),
    page.locator("button[type='submit']").click(),
  ]);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 20_000 });
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(() => {
  try {
    fs.unlinkSync(AUTH_STATE);
  } catch {}
});

test.use({ trace: "off" });

test.describe("BRAND-05 / KNOW-04 disposable browser replay", () => {
  test.describe.configure({ mode: "serial", timeout: 360_000, retries: 0 });
test.use({ storageState: AUTH_STATE });

  test("phase 1 seeds exact disposable Offer BrandKit and Knowledge facts", async ({ request }) => {
    const stamp = Date.now();
    const runId = `acceptance-brand-knowledge-${stamp}`;
    const offerName = `${runId}-offer`;
    const knowledgeTitle = `${runId}-thermal-fact`;
    const initialVoice = `${runId} initial voice`;
    let offerId = "";
    let brandkitId = "";
    let knowledgeId = "";
    let stateWritten = false;

    try {
      const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
      const offer = await apiJson<ApiObject>(request, "post", "/api/v1/offers", {
        workspace_id: stringField(me, "workspace_id"),
        name: offerName,
        description: "Disposable BRAND-05 and KNOW-04 acceptance fixture",
        offer_type: "product",
        locale: "zh-CN",
      });
      offerId = stringField(offer, "id");

      const brandkit = await apiJson<ApiObject>(request, "post", "/api/v1/brandkits", {
        scope_type: "offer",
        scope_id: offerId,
        name: `${runId}-brandkit`,
        description: "Disposable browser replay BrandKit",
        brand_voice: initialVoice,
        status: "active",
      });
      brandkitId = stringField(brandkit, "id");

      const knowledge = await apiJson<ApiObject>(request, "post", "/api/v1/knowledge", {
        scope_type: "offer",
        scope_id: offerId,
        knowledge_type: "faq",
        title: knowledgeTitle,
        content_raw: "验收事实：该测试材料在标准室内环境下的建议工作温度为二十摄氏度，只用于本次 disposable QA。",
        source_type: "manual",
        language: "zh-CN",
      });
      knowledgeId = stringField(knowledge, "id");

      const state: FixtureState = {
        run_id: runId,
        offer_id: offerId,
        brandkit_id: brandkitId,
        knowledge_id: knowledgeId,
        offer_name: offerName,
        knowledge_title: knowledgeTitle,
        initial_voice: initialVoice,
      };
      fs.mkdirSync(path.dirname(FIXTURE_STATE_PATH), { recursive: true });
      fs.writeFileSync(FIXTURE_STATE_PATH, `${JSON.stringify(state, null, 2)}\n`, "utf8");
      stateWritten = true;
    } finally {
      if (!stateWritten) {
        if (knowledgeId) await request.delete(`${BASE}/api/v1/knowledge/${knowledgeId}`).catch(() => undefined);
        if (brandkitId) await request.delete(`${BASE}/api/v1/brandkits/${brandkitId}`).catch(() => undefined);
        if (offerId) await request.delete(`${BASE}/api/v1/offers/${offerId}`).catch(() => undefined);
      }
    }
  });

  test("phase 2 replays file suggestion and QA then cleans exact IDs", async ({ page, request }, testInfo) => {
    const fixture = JSON.parse(fs.readFileSync(FIXTURE_STATE_PATH, "utf8")) as FixtureState;
    const evidence: ApiObject = {
      run_id: fixture.run_id,
      fixture_ids: {
        offer: fixture.offer_id,
        brandkit: fixture.brandkit_id,
        knowledge: fixture.knowledge_id,
      },
      requests: [],
      browser: {},
      cleanup: {},
    };
    let offerId = fixture.offer_id;
    let brandkitId = fixture.brandkit_id;
    let knowledgeId = fixture.knowledge_id;
    let voiceJobId = "";
    let brandValidSucceeded = false;
    const tracePath = path.join(path.dirname(EVIDENCE_PATH), `${fixture.run_id}-${testInfo.project.name}.trace.zip`);
    let tracingStarted = false;

    try {
      await page.context().tracing.start({ screenshots: true, snapshots: true, sources: false });
      tracingStarted = true;
      const [offerRead, brandkitRead, knowledgeRead] = await Promise.all([
        apiJson<ApiObject>(request, "get", `/api/v1/offers/${offerId}`),
        apiJson<ApiObject>(request, "get", `/api/v1/brandkits/${brandkitId}`),
        apiJson<ApiObject>(request, "get", `/api/v1/knowledge/${knowledgeId}`),
      ]);
      expect(offerRead.id).toBe(offerId);
      expect(brandkitRead.brand_voice).toBe(fixture.initial_voice);
      expect(knowledgeRead.title).toBe(fixture.knowledge_title);

      await page.goto(`${BASE}/content/brands/${brandkitId}`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "配置统一品牌规范" })).toBeVisible({ timeout: 20_000 });
      const voiceSection = page.locator("section").filter({ has: page.getByRole("heading", { name: "品牌语气" }) });
      const voiceInput = voiceSection.locator("input[type='file']");
      const voiceTextarea = voiceSection.locator("textarea");

      const invalidResponsePromise = page.waitForResponse(
        (response) =>
          response.request().method() === "POST" &&
          response.url().endsWith(`/api/v1/brandkits/${brandkitId}/voice-suggestion-jobs`),
        { timeout: 30_000 },
      );
      await voiceInput.setInputFiles({
        name: `${fixture.run_id}-unsupported.bin`,
        mimeType: "application/octet-stream",
        buffer: Buffer.from([0, 1, 2, 3]),
      });
      const invalidResponse = await invalidResponsePromise;
      expect([400, 415, 422]).toContain(invalidResponse.status());
      const afterInvalid = await apiJson<ApiObject>(request, "get", `/api/v1/brandkits/${brandkitId}`);
      expect(afterInvalid.brand_voice).toBe(fixture.initial_voice);
      (evidence.requests as ApiObject[]).push({ branch: "invalid_file", status: invalidResponse.status(), mutated: false });

      const validResponsePromise = page.waitForResponse(
        (response) =>
          response.request().method() === "POST" &&
          response.url().endsWith(`/api/v1/brandkits/${brandkitId}/voice-suggestion-jobs`),
        { timeout: 30_000 },
      );
      await voiceInput.setInputFiles({
        name: `${fixture.run_id}-brand.txt`,
        mimeType: "text/plain",
        buffer: Buffer.from("品牌表达要求：清晰、克制、以可验证事实为先。避免夸张承诺，用简洁中文说明材料能力和适用边界。", "utf8"),
      });
      const validResponse = await validResponsePromise;
      expect(validResponse.status()).toBe(202);
      const submittedJob = (await validResponse.json()) as ApiObject;
      voiceJobId = stringField(submittedJob, "id");
      const terminalJob = await pollVoiceJob(request, brandkitId, voiceJobId);
      if (terminalJob.status === "completed") {
        await expect(voiceTextarea).not.toHaveValue(fixture.initial_voice, { timeout: 10_000 });
        const suggestedVoice = await voiceTextarea.inputValue();
        expect(suggestedVoice.trim().length).toBeGreaterThan(10);

        const saveResponsePromise = page.waitForResponse(
          (response) => response.request().method() === "PATCH" && response.url().endsWith(`/api/v1/brandkits/${brandkitId}`),
        );
        await page.getByRole("button", { name: "保存配置" }).click();
        expect((await saveResponsePromise).status()).toBe(200);
        const afterSave = await apiJson<ApiObject>(request, "get", `/api/v1/brandkits/${brandkitId}`);
        expect(afterSave.brand_voice).toBe(suggestedVoice);
        await page.reload({ waitUntil: "domcontentloaded" });
        await expect(voiceSection.locator("textarea")).toHaveValue(suggestedVoice, { timeout: 20_000 });
        (evidence.requests as ApiObject[]).push({
          branch: "valid_file",
          submit_status: 202,
          terminal_status: "completed",
          job_id: voiceJobId,
          saved: true,
          api_reread: 200,
        });
        brandValidSucceeded = true;
      } else {
        expect(["failed", "cancelled"]).toContain(terminalJob.status);
        const afterFailure = await apiJson<ApiObject>(request, "get", `/api/v1/brandkits/${brandkitId}`);
        expect(afterFailure.brand_voice).toBe(fixture.initial_voice);
        await expect(page.getByText(/品牌语气建议生成超时|品牌语气建议生成失败|品牌语气建议已取消/).first()).toBeVisible({
          timeout: 20_000,
        });
        (evidence.requests as ApiObject[]).push({
          branch: "valid_file",
          submit_status: 202,
          terminal_status: terminalJob.status,
          job_id: voiceJobId,
          saved: false,
          mutated: false,
        });
      }

      const nonStreaming = await apiJson<ApiObject>(request, "post", "/api/v1/apps/kb-qa/ask", {
        offer_id: offerId,
        question: "本次验收材料在标准室内环境下的建议工作温度是多少？",
        style_id: "professional",
        language: "zh-CN",
      }, 180_000);
      expect(String(nonStreaming.answer || "").trim().length).toBeGreaterThan(0);
      expect(Number(nonStreaming.knowledge_count)).toBeGreaterThanOrEqual(1);
      const nonStreamingRefs = (nonStreaming.referenced_knowledge ?? []) as ApiObject[];
      expect(nonStreamingRefs.some((row) => row.knowledge_id === knowledgeId || row.title === fixture.knowledge_title)).toBeTruthy();
      (evidence.requests as ApiObject[]).push({
        branch: "knowledge_non_stream",
        status: 200,
        knowledge_count: nonStreaming.knowledge_count,
        exact_reference: true,
      });

      await page.goto(`${BASE}/content/knowledge`, { waitUntil: "domcontentloaded" });
      const offerSelect = page.locator("select").filter({ has: page.locator("option", { hasText: "选择商品" }) });
      await offerSelect.selectOption(offerId);
      await expect(page.getByText(fixture.knowledge_title, { exact: true }).first()).toBeVisible({ timeout: 20_000 });
      await page.getByPlaceholder("例如：这款材料适合用在商场外立面吗？").fill("标准室内环境下建议工作温度是多少？");
      const streamResponsePromise = page.waitForResponse(
        (response) => response.request().method() === "POST" && response.url().endsWith("/api/v1/apps/kb-qa/ask/stream"),
        { timeout: 180_000 },
      );
      await page.getByRole("button", { name: "提问", exact: true }).click();
      expect((await streamResponsePromise).status()).toBe(200);
      await expect(page.getByText(/引用知识 [1-9]/).first()).toBeVisible({ timeout: 180_000 });
      await expect(page.getByText(fixture.knowledge_title, { exact: true }).last()).toBeVisible({ timeout: 20_000 });
      await page.screenshot({ path: "../output/playwright/workshop-brand-knowledge-current.png", fullPage: true });
      await page.reload({ waitUntil: "domcontentloaded" });
      await offerSelect.selectOption(offerId);
      await expect(page.getByText(fixture.knowledge_title, { exact: true }).first()).toBeVisible({ timeout: 20_000 });
      (evidence.browser as ApiObject).brand_refresh = true;
      (evidence.browser as ApiObject).knowledge_sse = true;
      (evidence.browser as ApiObject).knowledge_refresh = true;

      if (voiceJobId) {
        await apiJson(request, "delete", `/api/v1/brandkits/${brandkitId}/voice-suggestion-jobs/${voiceJobId}`);
        expect(
          (
            await request.get(`${BASE}/api/v1/brandkits/${brandkitId}/voice-suggestion-jobs/${voiceJobId}`, {
              headers: { "Cache-Control": "no-store" },
            })
          ).status(),
        ).toBe(404);
        (evidence.cleanup as ApiObject).voice_job = 404;
        voiceJobId = "";
      }

      await apiJson(request, "delete", `/api/v1/knowledge/${knowledgeId}`);
      expect((await request.get(`${BASE}/api/v1/knowledge/${knowledgeId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
      (evidence.cleanup as ApiObject).knowledge = 404;
      knowledgeId = "";

      await apiJson(request, "delete", `/api/v1/brandkits/${brandkitId}`);
      expect((await request.get(`${BASE}/api/v1/brandkits/${brandkitId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
      (evidence.cleanup as ApiObject).brandkit = 404;
      brandkitId = "";

      await apiJson(request, "delete", `/api/v1/offers/${offerId}`);
      expect((await request.get(`${BASE}/api/v1/offers/${offerId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
      (evidence.cleanup as ApiObject).offer = 404;
      offerId = "";
      expect(brandValidSucceeded, "BRAND-05 valid file branch must produce a reviewable saved suggestion").toBeTruthy();
    } finally {
      if (voiceJobId && brandkitId) {
        await request.post(`${BASE}/api/v1/brandkits/${brandkitId}/voice-suggestion-jobs/${voiceJobId}/cancel`).catch(() => undefined);
        await request.delete(`${BASE}/api/v1/brandkits/${brandkitId}/voice-suggestion-jobs/${voiceJobId}`).catch(() => undefined);
      }
      if (knowledgeId) await request.delete(`${BASE}/api/v1/knowledge/${knowledgeId}`).catch(() => undefined);
      if (brandkitId) await request.delete(`${BASE}/api/v1/brandkits/${brandkitId}`).catch(() => undefined);
      if (offerId) await request.delete(`${BASE}/api/v1/offers/${offerId}`).catch(() => undefined);
      if (tracingStarted) {
        await page.context().tracing.stop({ path: tracePath });
        evidence.trace = tracePath;
      }
      fs.mkdirSync(path.dirname(EVIDENCE_PATH), { recursive: true });
      fs.writeFileSync(EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
      try {
        fs.unlinkSync(FIXTURE_STATE_PATH);
      } catch {}
    }
  });
});

test.describe("KNOW-04 independent disposable browser replay", () => {
  test.describe.configure({ mode: "serial", timeout: 360_000, retries: 0 });
  test.use({ storageState: AUTH_STATE });

  test("uses the exact Knowledge fact in JSON and SSE, refreshes, and cleans exact IDs", async ({ page, request }, testInfo) => {
    const runId = `acceptance-knowledge-qa-${Date.now()}`;
    const knowledgeTitle = `${runId}-thermal-fact`;
    let offerId = "";
    let knowledgeId = "";
    const evidence: ApiObject = { run_id: runId, requests: [], browser: {}, cleanup: {} };
    const tracePath = path.join(path.dirname(KNOWLEDGE_EVIDENCE_PATH), `${runId}-${testInfo.project.name}.trace.zip`);
    let tracingStarted = false;

    try {
      await page.context().tracing.start({ screenshots: true, snapshots: true, sources: false });
      tracingStarted = true;
      const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
      const offer = await apiJson<ApiObject>(request, "post", "/api/v1/offers", {
        workspace_id: stringField(me, "workspace_id"),
        name: `${runId}-offer`,
        description: "Disposable KNOW-04 acceptance fixture",
        offer_type: "product",
        locale: "zh-CN",
      });
      offerId = stringField(offer, "id");
      const knowledge = await apiJson<ApiObject>(request, "post", "/api/v1/knowledge", {
        scope_type: "offer",
        scope_id: offerId,
        knowledge_type: "faq",
        title: knowledgeTitle,
        content_raw: "验收事实：该测试材料在标准室内环境下的建议工作温度为二十摄氏度，只用于本次 disposable QA。",
        source_type: "manual",
        language: "zh-CN",
      });
      knowledgeId = stringField(knowledge, "id");
      (evidence.requests as ApiObject[]).push(
        { method: "POST", path: "/api/v1/offers", status: 201, id: offerId },
        { method: "POST", path: "/api/v1/knowledge", status: 201, id: knowledgeId },
      );

      const persisted = await apiJson<ApiObject>(request, "get", `/api/v1/knowledge/${knowledgeId}`);
      expect(persisted.title).toBe(knowledgeTitle);
      const nonStreaming = await apiJson<ApiObject>(request, "post", "/api/v1/apps/kb-qa/ask", {
        offer_id: offerId,
        question: "本次验收材料在标准室内环境下的建议工作温度是多少？",
        style_id: "professional",
        language: "zh-CN",
      }, 180_000);
      expect(String(nonStreaming.answer || "").trim().length).toBeGreaterThan(0);
      expect(Number(nonStreaming.knowledge_count)).toBeGreaterThanOrEqual(1);
      const references = (nonStreaming.referenced_knowledge ?? []) as ApiObject[];
      expect(references.some((row) => row.knowledge_id === knowledgeId || row.title === knowledgeTitle)).toBeTruthy();
      (evidence.requests as ApiObject[]).push({
        method: "POST",
        path: "/api/v1/apps/kb-qa/ask",
        status: 200,
        exact_reference: true,
      });

      await page.goto(`${BASE}/content/knowledge`, { waitUntil: "domcontentloaded" });
      const offerSelect = page.locator("select").filter({ has: page.locator("option", { hasText: "选择商品" }) });
      await offerSelect.selectOption(offerId);
      await expect(page.getByText(knowledgeTitle, { exact: true }).first()).toBeVisible({ timeout: 20_000 });
      await page.getByPlaceholder("例如：这款材料适合用在商场外立面吗？").fill("标准室内环境下建议工作温度是多少？");
      const streamResponsePromise = page.waitForResponse(
        (response) => response.request().method() === "POST" && response.url().endsWith("/api/v1/apps/kb-qa/ask/stream"),
        { timeout: 180_000 },
      );
      await page.getByRole("button", { name: "提问", exact: true }).click();
      expect((await streamResponsePromise).status()).toBe(200);
      await expect(page.getByText(/引用知识 [1-9]/).first()).toBeVisible({ timeout: 180_000 });
      await expect(page.getByText(knowledgeTitle, { exact: true }).last()).toBeVisible({ timeout: 20_000 });
      await page.screenshot({ path: "../output/playwright/workshop-knowledge-qa-current.png", fullPage: true });
      await page.reload({ waitUntil: "domcontentloaded" });
      await offerSelect.selectOption(offerId);
      await expect(page.getByText(knowledgeTitle, { exact: true }).first()).toBeVisible({ timeout: 20_000 });
      Object.assign(evidence.browser as ApiObject, { sse: true, exact_reference: true, refresh_reread: true });

      await apiJson(request, "delete", `/api/v1/knowledge/${knowledgeId}`);
      expect((await request.get(`${BASE}/api/v1/knowledge/${knowledgeId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
      (evidence.cleanup as ApiObject).knowledge = 404;
      knowledgeId = "";
      await apiJson(request, "delete", `/api/v1/offers/${offerId}`);
      expect((await request.get(`${BASE}/api/v1/offers/${offerId}`, { headers: { "Cache-Control": "no-store" } })).status()).toBe(404);
      (evidence.cleanup as ApiObject).offer = 404;
      offerId = "";
    } finally {
      if (knowledgeId) await request.delete(`${BASE}/api/v1/knowledge/${knowledgeId}`).catch(() => undefined);
      if (offerId) await request.delete(`${BASE}/api/v1/offers/${offerId}`).catch(() => undefined);
      if (tracingStarted) {
        await page.context().tracing.stop({ path: tracePath });
        evidence.trace = tracePath;
      }
      fs.mkdirSync(path.dirname(KNOWLEDGE_EVIDENCE_PATH), { recursive: true });
      fs.writeFileSync(KNOWLEDGE_EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
    }
  });
});
