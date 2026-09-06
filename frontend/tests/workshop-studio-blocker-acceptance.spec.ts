import { expect, test, type APIRequestContext } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:18081";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".workshop-studio-blocker-auth.json");
const EVIDENCE_PATH = path.resolve(__dirname, "../../output/playwright/workshop-studio-blocker-evidence.json");

type ApiObject = Record<string, unknown>;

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
  timeoutMs = 20_000,
): Promise<T> {
  const response = await request[method](`${BASE}${url}`, {
    ...(data === undefined ? {} : { data }),
    timeout: timeoutMs,
  });
  if (!response.ok()) {
    expect(response.ok(), `${method.toUpperCase()} ${url} returned ${response.status()}: ${await response.text()}`).toBeTruthy();
  }
  if (method === "delete") return undefined as T;
  return (await response.json()) as T;
}

test.beforeAll(async ({ browser }) => {
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await Promise.all([
    page.waitForResponse((response) => response.request().method() === "POST" && response.url().includes("/api/v1/auth/signin")),
    page.locator("button[type='submit']").click(),
  ]);
  await page.waitForURL("**/settings", { timeout: 20_000 });
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(() => {
  try {
    fs.unlinkSync(AUTH_STATE);
  } catch {}
});

test.describe("workshop Studio blocker replay", () => {
  test.describe.configure({ mode: "serial", timeout: 360_000 });
  test.use({ storageState: AUTH_STATE });

  test("STUDIO-03/04 persist unsupported failure and clean a disposable advanced script", async ({ page, request }) => {
    const runId = `acceptance-workshop-script-${Date.now()}`;
    let offerId = "";
    let creationId = "";
    const evidence: ApiObject = { run_id: runId, requests: [], cleanup: {} };

    try {
      const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
      const workspaceId = stringField(me, "workspace_id");
      const offer = await apiJson<ApiObject>(request, "post", "/api/v1/offers", {
        workspace_id: workspaceId,
        name: `${runId}-offer`,
        description: "Content-only disposable Studio acceptance offer",
        offer_type: "product",
        locale: "zh-CN",
      });
      offerId = stringField(offer, "id");
      (evidence.requests as ApiObject[]).push({ method: "POST", path: "/api/v1/offers", status: 201, id: offerId });

      const batch = await apiJson<ApiObject>(request, "post", "/api/v1/apps/script-writer/generate", {
        offer_id: offerId,
        topic: `${runId} unsupported platform audit`,
        goal: "seeding",
        word_count: 120,
        language: "zh-CN",
        platform_id: `${runId}-unsupported-platform`,
        structure_id: "hook_body_cta",
        save_creation: true,
        source_app: "script_writer",
        version_count: 1,
      }, 180_000);
      const creations = batch.creations as ApiObject[];
      expect(creations).toHaveLength(1);
      creationId = stringField(creations[0], "creation_id");
      (evidence.requests as ApiObject[]).push({
        method: "POST",
        path: "/api/v1/apps/script-writer/generate",
        status: 201,
        creation_id: creationId,
        prediction_task_id: stringField(creations[0], "prediction_task_id"),
      });

      let persisted: ApiObject = {};
      await expect.poll(async () => {
        persisted = await apiJson<ApiObject>(request, "get", `/api/v1/creations/${creationId}`);
        return persisted.prediction_status;
      }, { timeout: 120_000, intervals: [500, 1_000, 2_000] }).toBe("failed");
      expect(String(persisted.prediction_error)).toContain("Unsupported Oransim platform");
      (evidence.requests as ApiObject[]).push({
        method: "GET",
        path: `/api/v1/creations/${creationId}`,
        status: 200,
        prediction_status: "failed",
        persisted_task_failure: true,
      });

      await page.goto(`${BASE}/content/script?offer_id=${offerId}`, { waitUntil: "domcontentloaded" });
      await page.getByLabel("商品").selectOption(offerId);
      const historyRow = page.locator(`[data-testid="creation-history-row"][data-creation-id="${creationId}"]`);
      await expect(historyRow).toBeVisible({ timeout: 30_000 });
      await expect(historyRow.getByTestId("script-history-prediction-error")).toContainText("当前渠道暂不支持效果预测");
      await expect(historyRow).not.toContainText("Unsupported Oransim platform");
      await page.screenshot({ path: "../output/playwright/workshop-studio-oransim-localized.png", fullPage: true });

      await historyRow.locator("button").first().click();
      const editor = page.locator("section").filter({ hasText: "结构化脚本编辑" });
      await expect(editor).toBeVisible({ timeout: 20_000 });
      const firstSection = editor.locator("textarea").first();
      const revisedText = `${runId} 开场钩子已通过真实浏览器保存。`;
      await firstSection.fill(revisedText);
      const [sectionResponse] = await Promise.all([
        page.waitForResponse((response) => response.request().method() === "PATCH" && response.url().includes(`/api/v1/creations/${creationId}/sections/`)),
        editor.getByRole("button", { name: "保存段落" }).first().click(),
      ]);
      expect(sectionResponse.status()).toBe(200);
      const afterSection = await apiJson<ApiObject>(request, "get", `/api/v1/creations/${creationId}`);
      expect(JSON.stringify(afterSection.structured_content)).toContain(revisedText);

      const [suggestionResponse] = await Promise.all([
        page.waitForResponse((response) => response.request().method() === "POST" && response.url().includes(`/api/v1/creations/${creationId}/broll-suggestions`)),
        page.getByRole("button", { name: "匹配素材" }).click(),
      ]);
      expect(suggestionResponse.status()).toBe(200);

      const ratingButton = historyRow.getByRole("button", { name: "喜欢", exact: true });
      const [ratingResponse] = await Promise.all([
        page.waitForResponse((response) => response.request().method() === "PATCH" && response.url().includes(`/api/v1/creations/${creationId}/rating`)),
        ratingButton.click(),
      ]);
      expect(ratingResponse.status()).toBe(200);
      await page.screenshot({ path: "../output/playwright/workshop-studio-advanced-script.png", fullPage: true });

      const deleteButton = historyRow.locator("button").last();
      const [deleteResponse] = await Promise.all([
        page.waitForResponse((response) => response.request().method() === "DELETE" && response.url().endsWith(`/api/v1/creations/${creationId}`)),
        deleteButton.click(),
      ]);
      expect(deleteResponse.status()).toBe(204);
      await expect(historyRow).toHaveCount(0);
      const missingCreation = await request.get(`${BASE}/api/v1/creations/${creationId}`, { headers: { "Cache-Control": "no-store" } });
      expect(missingCreation.status()).toBe(404);
      creationId = "";

      await apiJson(request, "delete", `/api/v1/offers/${offerId}`);
      const missingOffer = await request.get(`${BASE}/api/v1/offers/${offerId}`, { headers: { "Cache-Control": "no-store" } });
      expect(missingOffer.status()).toBe(404);
      (evidence.cleanup as ApiObject).creation = "404";
      (evidence.cleanup as ApiObject).offer = "404";
      offerId = "";
    } finally {
      if (!creationId && offerId) {
        const page = await apiJson<{ data?: ApiObject[]; items?: ApiObject[] }>(
          request,
          "get",
          `/api/v1/creations?offer_id=${offerId}&source_app=script_writer&page=1&page_size=20`,
        ).catch((): { data?: ApiObject[]; items?: ApiObject[] } => ({ items: [] }));
        const rows = page.data ?? page.items ?? [];
        for (const row of rows) {
          const id = typeof row.id === "string" ? row.id : "";
          if (id && String(row.title || "").includes(runId)) {
            await request.delete(`${BASE}/api/v1/creations/${id}`).catch(() => undefined);
          }
        }
      }
      if (creationId) await request.delete(`${BASE}/api/v1/creations/${creationId}`).catch(() => undefined);
      if (offerId) await request.delete(`${BASE}/api/v1/offers/${offerId}`).catch(() => undefined);
      fs.mkdirSync(path.dirname(EVIDENCE_PATH), { recursive: true });
      fs.writeFileSync(EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
    }
  });
});
