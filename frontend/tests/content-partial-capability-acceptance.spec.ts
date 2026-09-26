import { test, expect, type APIRequestContext, type Page } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".content-partial-auth.json");
const ACCEPTANCE_FEISHU_BOT_SINK =
  process.env.ACCEPTANCE_FEISHU_BOT_SINK ?? "http://api:8000/api/v1/auth/signout";

type ApiObject = Record<string, unknown>;
type PageResponse = { data?: ApiObject[]; items?: ApiObject[] };
type StructuredSection = { id: string; text: string };
type PublishJobResponse = ApiObject & {
  id: string;
  review_status?: string;
  approval_status?: string;
  dispatch_status?: string;
  remote_refs?: ApiObject | null;
};

test.beforeAll(async ({ browser }) => {
  test.setTimeout(120_000);
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  const setupStatusPromise = page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/auth\/setup-status/.test(r.url()), {
    timeout: 20000,
  }).catch(() => null);
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").waitFor({ state: "visible", timeout: 15000 });
  await setupStatusPromise;
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await expect(page.locator("button[type='submit']")).toBeEnabled({ timeout: 10000 });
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

async function apiJson<T = unknown>(request: APIRequestContext, method: "get" | "post" | "put" | "patch" | "delete", url: string, data?: unknown): Promise<T> {
  const response = await request[method](`${BASE}${url}`, data === undefined ? undefined : { data });
  if (!response.ok()) {
    const body = await response.text();
    expect(response.ok(), `${method.toUpperCase()} ${url} returned ${response.status()}: ${body}`).toBeTruthy();
  }
  if (method === "delete") return undefined as T;
  return (await response.json()) as T;
}

async function activeWorkspaceOptions(request: APIRequestContext): Promise<{ id: string; name: string }[]> {
  const page = await apiJson<PageResponse>(request, "get", "/api/v1/workspaces?page=1&page_size=100");
  return (page.items ?? page.data ?? [])
    .filter((workspace) => workspace.is_active === true && typeof workspace.id === "string" && typeof workspace.name === "string")
    .map((workspace) => ({ id: workspace.id as string, name: workspace.name as string }));
}

async function firstId(request: APIRequestContext, url: string): Promise<string | null> {
  const body = await apiJson<PageResponse>(request, "get", url);
  const rows = body.data ?? body.items ?? [];
  const id = rows[0]?.id;
  return typeof id === "string" ? id : null;
}

function stringField(row: ApiObject, key: string): string {
  const value = row[key];
  expect(typeof value, `${key} should be a string`).toBe("string");
  return value as string;
}

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

async function expectNoTechnicalCopy(page: Page) {
  await expect(page.getByText(/Request failed|status code|Internal Server Error|Traceback|Invalid API Key|AuthenticationError|bad_response_status_code/i)).toHaveCount(0, {
    timeout: 3000,
  });
}

async function createScriptCreation(request: APIRequestContext, title: string) {
  const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
  const workspaceId = stringField(me, "workspace_id");
  const offerId = await firstId(request, `/api/v1/offers?workspace_id=${workspaceId}&page=1&page_size=1`);
  const creation = await apiJson<ApiObject>(request, "post", "/api/v1/creations", {
    workspace_id: workspaceId,
    offer_id: offerId ?? null,
    title,
    content_type: "script",
    content: "开场钩子：真实验收脚本。\n正文：说明商品价值。\n行动引导：引导咨询。",
    source_app: "script_writer",
    structured_content: {
      section_ids: ["hook", "body", "cta"],
      sections: {
        hook: { text: "开场钩子：真实验收脚本。", visual_direction: "近景展示材料质感", duration_seconds: 3 },
        body: { text: "正文：说明商品价值。", visual_direction: "项目空间对比", duration_seconds: 8 },
        cta: { text: "行动引导：引导咨询。", visual_direction: "收束到咨询动作", duration_seconds: 4 },
      },
      broll_plan: [
        { type: "illustrative", prompt: "展示材料表面纹理和公共空间应用", duration_seconds: 3 },
      ],
      platform_id: "xiaohongshu",
      oransim_prediction: {
        roi_p35: 1.8,
        roi_p50: 2.4,
        roi_p65: 3.1,
      },
    },
  });
  return { creation, creationId: stringField(creation, "id"), offerId };
}

async function ensureReviewBotChannel(request: APIRequestContext): Promise<{ channelId: string; created: boolean }> {
  const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
  const workspaceId = stringField(me, "workspace_id");
  const existing = await apiJson<ApiObject[]>(request, "get", `/api/v1/publish/channels?workspace_id=${workspaceId}&role=review&adapter_type=feishu_bot`);
  const activeExisting = existing.find(
    (channel) =>
      channel.is_active === true &&
      typeof channel.id === "string" &&
      typeof channel.endpoint_url === "string" &&
      channel.endpoint_url.trim().length > 0,
  );
  if (activeExisting) return { channelId: activeExisting.id as string, created: false };

  const dispatchChannels = await apiJson<ApiObject[]>(request, "get", `/api/v1/publish/channels?workspace_id=${workspaceId}&role=dispatch&adapter_type=feishu_bot`);
  const dispatch = dispatchChannels.find((channel) => channel.is_active === true && typeof channel.endpoint_url === "string");
  const channel = await apiJson<ApiObject>(request, "post", "/api/v1/publish/channels", {
    workspace_id: workspaceId,
    name: `acceptance review bot ${Date.now()}`,
    role: "review",
    adapter_type: "feishu_bot",
    endpoint_url: (dispatch?.endpoint_url as string | undefined) || ACCEPTANCE_FEISHU_BOT_SINK,
    message_preset: { acceptance: true },
    is_active: true,
  });
  return { channelId: stringField(channel, "id"), created: true };
}

async function firstActiveChannelId(request: APIRequestContext, workspaceId: string, adapterType: string): Promise<string | null> {
  const channels = await apiJson<ApiObject[]>(request, "get", `/api/v1/publish/channels?workspace_id=${workspaceId}&role=review&adapter_type=${adapterType}`);
  const active = channels.find((channel) => channel.is_active === true && typeof channel.id === "string");
  return typeof active?.id === "string" ? active.id : null;
}

async function waitForPublishJob(
  request: APIRequestContext,
  jobId: string,
  predicate: (job: PublishJobResponse) => boolean,
  label: string,
  timeoutMs = 60_000
): Promise<PublishJobResponse> {
  const deadline = Date.now() + timeoutMs;
  let lastJob: PublishJobResponse | null = null;
  while (Date.now() < deadline) {
    lastJob = await apiJson<PublishJobResponse>(request, "get", `/api/v1/publish/jobs/${jobId}`);
    if (predicate(lastJob)) return lastJob;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  expect(predicate(lastJob as PublishJobResponse), `${label} did not reach expected state: ${JSON.stringify(lastJob)}`).toBeTruthy();
  return lastJob as PublishJobResponse;
}

async function createDeliveredReviewJob(request: APIRequestContext, title: string) {
  const { creationId, offerId } = await createScriptCreation(request, title);
  const reviewBotChannel = await ensureReviewBotChannel(request);
  const batch = await apiJson<ApiObject>(request, "post", "/api/v1/creations/review-batches", {
    creation_ids: [creationId],
    target_type: "script",
    note: "acceptance publish action replay",
  });
  const reviewBatchId = stringField(batch, "review_batch_id");
  const submit = await apiJson<{ jobs?: { publishing_job_id?: string }[] }>(request, "post", `/api/v1/creations/review-list/${reviewBatchId}/submit`, {
    review_channel_id: reviewBotChannel.channelId,
    items: [{ creation_id: creationId }],
  });
  const jobId = submit.jobs?.[0]?.publishing_job_id;
  expect(typeof jobId, "review-list submit should create a publishing job").toBe("string");
  await waitForPublishJob(request, jobId as string, (job) => job.review_status === "delivered", "review delivery");
  return { creationId, offerId, jobId: jobId as string, reviewBotChannel };
}

async function findPredictedScriptCreation(request: APIRequestContext): Promise<{ creationId: string; offerId: string; title: string } | null> {
  const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
  const workspaceId = stringField(me, "workspace_id");
  const page = await apiJson<PageResponse>(request, "get", `/api/v1/creations?workspace_id=${workspaceId}&source_app=script_writer&page=1&page_size=80`);
  for (const row of page.items ?? page.data ?? []) {
    const structured = row.structured_content;
    const prediction = structured && typeof structured === "object" ? (structured as ApiObject).oransim_prediction : null;
    if (!prediction || typeof prediction !== "object") continue;
    const roi = (prediction as ApiObject).roi_p50;
    if (roi === null || roi === undefined || roi === 0) continue;
    if (typeof row.id === "string" && typeof row.offer_id === "string" && typeof row.title === "string") {
      return { creationId: row.id, offerId: row.offer_id, title: row.title };
    }
  }
  return null;
}

async function createDeliveredPublishJobForCreation(request: APIRequestContext, creationId: string) {
  const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
  const workspaceId = stringField(me, "workspace_id");
  const reviewBotChannel = await ensureReviewBotChannel(request);
  const job = await apiJson<PublishJobResponse>(request, "post", "/api/v1/publish/jobs", {
    workspace_id: workspaceId,
    creation_id: creationId,
    review_channel_id: reviewBotChannel.channelId,
    dispatch_channel_id: null,
  });
  await waitForPublishJob(request, job.id, (current) => current.review_status === "delivered", "publish job delivery");
  return { jobId: job.id, reviewBotChannel };
}

function firstPublishJobRow(page: Page) {
  return page.locator("section").filter({ hasText: "最近发布任务" }).locator("div.border-b.border-slate-100").first();
}

async function deleteFirstPublishJobFromPage(page: Page, jobId: string) {
  let lastStatus = 0;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const row = firstPublishJobRow(page);
    await expect(row).toBeVisible({ timeout: 15000 });
    page.once("dialog", async (dialog) => {
      expect(dialog.message()).toContain("确认删除这个发布任务");
      await dialog.accept();
    });
    const [response] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/publish/jobs/${jobId}`), {
        timeout: 30000,
      }),
      row.getByTitle("删除任务").click(),
    ]);
    lastStatus = response.status();
    if (lastStatus === 204) return response;
    await page.waitForTimeout(1200);
  }
  expect(lastStatus).toBe(204);
  throw new Error("unreachable");
}

function getStructuredSections(creation: ApiObject): StructuredSection[] {
  const structured = creation.structured_content;
  if (!structured || typeof structured !== "object") return [];
  const record = structured as ApiObject;
  const rawSections = record.sections;
  if (!rawSections || typeof rawSections !== "object") return [];
  const sectionMap = rawSections as Record<string, ApiObject>;
  const order = Array.isArray(record.section_ids) ? record.section_ids.map(String) : Object.keys(sectionMap);
  return order
    .map((id) => {
      const section = sectionMap[id];
      const text = section && typeof section.text === "string" ? section.text : "";
      return { id, text };
    })
    .filter((section) => section.text);
}

function getBrollPlanCount(creation: ApiObject): number {
  const structured = creation.structured_content;
  if (!structured || typeof structured !== "object") return 0;
  const plan = (structured as ApiObject).broll_plan;
  return Array.isArray(plan) ? plan.length : 0;
}

async function findStructuredScriptCreation(request: APIRequestContext): Promise<{ creation: ApiObject; sections: StructuredSection[] }> {
  const preferredId = process.env.ACCEPTANCE_SCRIPT_CREATION_ID ?? "575bc2e2-b1e6-4d04-9826-69aed02240d3";
  const candidates: string[] = [];

  try {
    const preferred = await apiJson<ApiObject>(request, "get", `/api/v1/creations/${preferredId}`);
    if (getStructuredSections(preferred).length > 0 && getBrollPlanCount(preferred) > 0) {
      return { creation: preferred, sections: getStructuredSections(preferred) };
    }
  } catch {
    // Fall through to the current real script history below.
  }

  const page = await apiJson<PageResponse>(request, "get", "/api/v1/creations?source_app=script_writer&page=1&page_size=20");
  const rows = page.data ?? page.items ?? [];
  for (const row of rows) {
    const id = row.id;
    if (typeof id === "string") candidates.push(id);
  }
  for (const id of candidates) {
    const creation = await apiJson<ApiObject>(request, "get", `/api/v1/creations/${id}`);
    const sections = getStructuredSections(creation);
    if (sections.length > 0 && getBrollPlanCount(creation) > 0) return { creation, sections };
  }
  test.skip(true, "default content stack has no structured script Creation with b-roll plan for advanced editing acceptance");
  throw new Error("unreachable");
}

async function restoreSections(request: APIRequestContext, creationId: string, sections: StructuredSection[]) {
  for (const section of sections) {
    await apiJson(request, "patch", `/api/v1/creations/${creationId}/sections/${section.id}`, { new_text: section.text });
  }
}

async function firstPageRow(request: APIRequestContext, url: string): Promise<ApiObject | null> {
  const body = await apiJson<PageResponse>(request, "get", url);
  const rows = body.data ?? body.items ?? [];
  return rows[0] ?? null;
}

test.describe("Partially accepted Content capabilities browser replay", () => {
  test.describe.configure({ mode: "serial", timeout: 240_000 });
  test.use({ storageState: AUTH_STATE });

  test("KB-QA asks from the Knowledge page and records real backend outcome", async ({ page, request }) => {
    const offerId = await firstId(request, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "default content stack has no Offer seed for KB-QA acceptance");

    await page.goto(`${BASE}/content/knowledge`, { waitUntil: "domcontentloaded" });
    await expect(page.getByText("知识问答")).toBeVisible({ timeout: 15000 });
    await page.getByPlaceholder("例如：这款材料适合用在商场外立面吗？").fill("这款材料适合用在商场外立面吗？请基于现有资料回答。");
    const [askResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/apps\/kb-qa\/ask/.test(r.url()), {
        timeout: 30000,
      }),
      page.getByRole("button", { name: "提问" }).click(),
    ]);

    if (askResponse.ok()) {
      await expect(page.locator("main")).toContainText(/回答|引用|资料|适合/, { timeout: 15000 });
    } else {
      await expect(page.getByText("请求暂未完成，请稍后重试或联系管理员处理。")).toBeVisible({ timeout: 15000 });
    }
    await expectNoTechnicalCopy(page);
  });

  test("KB-QA streams from the Knowledge page and records real backend outcome", async ({ page, request }) => {
    const offerId = await firstId(request, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "default content stack has no Offer seed for KB-QA stream acceptance");

    await page.goto(`${BASE}/content/knowledge`, { waitUntil: "domcontentloaded" });
    await expect(page.getByText("知识问答")).toBeVisible({ timeout: 15000 });
    await expect(page.getByLabel("流式回答")).toHaveCount(0);
    await page.getByPlaceholder("例如：这款材料适合用在商场外立面吗？").fill("请说明这款材料适合的使用场景。");
    const [streamResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/apps\/kb-qa\/ask\/stream/.test(r.url()), {
        timeout: 60000,
      }),
      page.getByRole("button", { name: "提问" }).click(),
    ]);

    expect(streamResponse.ok()).toBeTruthy();
    await expect(page.locator("main")).toContainText(/回答|引用|资料|适合|场景|当前问答服务暂不可用/, { timeout: 30000 });
    await expectNoTechnicalCopy(page);
  });

  test("assistant memory candidates can be edited, accepted, and rejected from the browser", async ({ page }) => {
    const memoryText = `请记住：验收记忆 ${Date.now()} 后续回答保持克制。`;
    const editedText = `${memoryText} 已编辑`;

    await page.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "智能问答" })).toBeVisible({ timeout: 15000 });
    await page.getByRole("button", { name: "记忆整理" }).click();
    const memoryPanel = page.locator("aside").last();
    const editButtons = memoryPanel.getByLabel("编辑记忆");
    if ((await editButtons.count()) === 0) {
      test.skip(true, "current Assistant SSE contract does not synthesize a memory candidate; use an audited disposable candidate fixture");
    }

    page.once("dialog", async (dialog) => {
      expect(dialog.message()).toContain("编辑记忆内容");
      await dialog.accept(editedText);
    });
    const [updateResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "PATCH" && /\/api\/v1\/assistant\/memories\/.+/.test(r.url()), {
        timeout: 30000,
      }),
      editButtons.first().click(),
    ]);
    expect(updateResponse.ok()).toBeTruthy();
    await expect(memoryPanel.getByText(editedText)).toBeVisible({ timeout: 15000 });

    const [acceptResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/assistant\/memories\/.+\/accept/.test(r.url()), {
        timeout: 30000,
      }),
      memoryPanel.locator("div").filter({ hasText: editedText }).last().getByLabel("接受记忆").click(),
    ]);
    expect(acceptResponse.ok()).toBeTruthy();

    await memoryPanel.locator("select").selectOption("accepted");
    await expect(memoryPanel.getByText(editedText)).toBeVisible({ timeout: 15000 });
    const [rejectResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/assistant\/memories\/.+\/reject/.test(r.url()), {
        timeout: 30000,
      }),
      memoryPanel.locator("div").filter({ hasText: editedText }).last().getByLabel("拒绝记忆").click(),
    ]);
    expect(rejectResponse.ok()).toBeTruthy();

    await memoryPanel.locator("select").selectOption("rejected");
    await expect(memoryPanel.locator("div").filter({ hasText: editedText }).last().getByText("已拒绝")).toBeVisible({ timeout: 15000 });
    await expectNoTechnicalCopy(page);
  });

  test("feedback entry opens, reads enabled status, and sends through local mail sink", async ({ page }) => {
    await page.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
    const [statusResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/feedback\/status/.test(r.url()), {
        timeout: 20000,
      }),
      page.getByLabel("意见反馈").click(),
    ]);
    expect(statusResponse.ok()).toBeTruthy();
    const status = (await statusResponse.json()) as { enabled?: boolean };
    if (!status.enabled) {
      test.skip(true, "feedback sink is not configured in the current acceptance runtime");
    }
    await expect(page.getByRole("heading", { name: "意见反馈" })).toBeVisible({ timeout: 10000 });

    await page.getByLabel("反馈内容").fill(`acceptance feedback ${Date.now()}`);
    const [submitResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/feedback$/.test(r.url()), {
        timeout: 20000,
      }),
      page.getByRole("button", { name: "发送反馈" }).click(),
    ]);
    expect(submitResponse.ok()).toBeTruthy();
    await expect(page.getByText("反馈已发送，感谢你的帮助。")).toBeVisible({ timeout: 10000 });
    await expectNoTechnicalCopy(page);
  });

  test("settings page clicks current business configuration without retired fallback", async ({ page }) => {
    await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
    await expect(page.getByText(/deepseek|提供商|模型/i).first()).toBeVisible({ timeout: 15000 });

    const [scenesResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/settings\/llm\/scenes/.test(r.url()), {
        timeout: 20000,
      }),
      page.getByRole("button", { name: "单场景覆盖" }).click(),
    ]);
    expect(scenesResponse.ok(), await scenesResponse.text()).toBeTruthy();

    const [predictionResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/settings\/prediction-defaults/.test(r.url()), {
        timeout: 20000,
      }),
      page.getByRole("button", { name: "预测设置" }).click(),
    ]);
    expect(predictionResponse.ok(), await predictionResponse.text()).toBeTruthy();
    await expect(page.getByRole("heading", { name: "预测设置" })).toBeVisible();
    await expect(page.getByText(/Oransim 引擎|内核系统升级|系统控制台日志/)).toHaveCount(0);
    await expect(page.getByText(/模拟成功|离线调试|mock fallback/i)).toHaveCount(0, { timeout: 3000 });
  });

  test("admin users page completes account and Workspace lifecycle from real clicks", async ({ page, request }) => {
    const workspaces = await activeWorkspaceOptions(request);
    test.skip(workspaces.length < 2, "admin account lifecycle acceptance needs at least two active Workspaces");
    const [primaryWorkspace, secondaryWorkspace] = workspaces;
    const stamp = Date.now();
    const email = `acceptance-admin-ui-${stamp}@example.com`;
    const initialPassword = "Acceptance123!";
    const nextPassword = "Acceptance456!";
    let accountId: string | null = null;

    try {
      await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "账号与 Workspace 管理" })).toBeVisible({ timeout: 15000 });
      await expect(page.getByText("可绑定 Workspace")).toBeVisible({ timeout: 15000 });

      await page.getByRole("button", { name: "创建账号" }).click();
      await expect(page.getByRole("heading", { name: "创建 Content 账号" })).toBeVisible({ timeout: 10000 });
      await page.locator("#account-email").fill(email);
      await page.locator("#account-password").fill(initialPassword);
      await page.locator("#account-workspace").selectOption(primaryWorkspace.id);
      await page.locator("label").filter({ hasText: "Content 角色" }).locator("select").selectOption("content_user");

      const [createResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/admin\/accounts$/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "创建", exact: true }).click(),
      ]);
      expect(createResponse.ok(), await createResponse.text()).toBeTruthy();
      accountId = stringField((await createResponse.json()) as ApiObject, "id");
      await expect(page.getByText("账号已创建并绑定 Workspace")).toBeVisible({ timeout: 15000 });

      await page.getByPlaceholder("搜索邮箱、账号 ID 或 Workspace").fill(email);
      const row = page.getByRole("row", { name: new RegExp(escapeRegex(email)) });
      await expect(row).toBeVisible({ timeout: 15000 });
      await expect(row.locator("td").nth(1)).toHaveText(new RegExp(`^${escapeRegex(primaryWorkspace.name)}$`));
      const roleSelect = row.getByLabel(`${email} Content 角色`);
      await expect(roleSelect).toBeVisible();
      await expect(roleSelect).toHaveValue("content_user");

      const [grantResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/admin/accounts/${accountId}`), {
          timeout: 30000,
        }),
        roleSelect.selectOption("workspace_admin"),
      ]);
      expect(grantResponse.ok(), await grantResponse.text()).toBeTruthy();
      await expect(roleSelect).toHaveValue("workspace_admin", { timeout: 15000 });

      const [revokeResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/admin/accounts/${accountId}`), {
          timeout: 30000,
        }),
        roleSelect.selectOption("content_user"),
      ]);
      expect(revokeResponse.ok(), await revokeResponse.text()).toBeTruthy();
      await expect(roleSelect).toHaveValue("content_user", { timeout: 15000 });

      const statusCell = row.locator("td").nth(3);
      const [disableResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/admin/accounts/${accountId}`), {
          timeout: 30000,
        }),
        statusCell.getByRole("button", { name: "启用中" }).click(),
      ]);
      expect(disableResponse.ok(), await disableResponse.text()).toBeTruthy();
      await expect(statusCell.getByRole("button", { name: "已停用" })).toBeVisible({ timeout: 15000 });

      const [enableResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/admin/accounts/${accountId}`), {
          timeout: 30000,
        }),
        statusCell.getByRole("button", { name: "已停用" }).click(),
      ]);
      expect(enableResponse.ok(), await enableResponse.text()).toBeTruthy();
      await expect(statusCell.getByRole("button", { name: "启用中" })).toBeVisible({ timeout: 15000 });

      const workspaceSelect = row.locator("td").nth(4).locator("select");
      const [rebindResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/admin/accounts/${accountId}`), {
          timeout: 30000,
        }),
        workspaceSelect.selectOption(secondaryWorkspace.id),
      ]);
      expect(rebindResponse.ok(), await rebindResponse.text()).toBeTruthy();
      await expect(row.locator("td").nth(1)).toHaveText(new RegExp(`^${escapeRegex(secondaryWorkspace.name)}$`), { timeout: 15000 });

      const [restoreWorkspaceResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/admin/accounts/${accountId}`), {
          timeout: 30000,
        }),
        workspaceSelect.selectOption(primaryWorkspace.id),
      ]);
      expect(restoreWorkspaceResponse.ok(), await restoreWorkspaceResponse.text()).toBeTruthy();
      await expect(row.locator("td").nth(1)).toHaveText(new RegExp(`^${escapeRegex(primaryWorkspace.name)}$`), { timeout: 15000 });

      page.once("dialog", async (dialog) => {
        expect(dialog.message()).toContain(email);
        await dialog.accept(nextPassword);
      });
      const [resetResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && r.url().includes(`/api/v1/admin/accounts/${accountId}/reset-password`), {
          timeout: 30000,
        }),
        row.getByRole("button", { name: "重置密码" }).click(),
      ]);
      expect(resetResponse.ok(), await resetResponse.text()).toBeTruthy();
      await expect(page.getByText("密码已重置")).toBeVisible({ timeout: 15000 });

      const [deleteResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/admin/accounts/${accountId}`), {
          timeout: 30000,
        }),
        row.getByRole("button", { name: "停用", exact: true }).click(),
      ]);
      expect(deleteResponse.ok(), await deleteResponse.text()).toBeTruthy();
      await expect(statusCell.getByRole("button", { name: "已停用" })).toBeVisible({ timeout: 15000 });
      await expectNoTechnicalCopy(page);
      accountId = null;
    } finally {
      if (accountId) await apiJson(request, "delete", `/api/v1/admin/accounts/${accountId}`).catch(() => undefined);
    }
  });

  test("brandkit detail saves real edits from the page", async ({ page, request }) => {
    const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
    const workspaceId = stringField(me, "workspace_id");
    const stamp = Date.now();
    const offer = await apiJson<ApiObject>(request, "post", "/api/v1/offers", {
      workspace_id: workspaceId,
      name: `acceptance-brandkit-click-offer-${stamp}`,
      offer_type: "product",
      description: "Temporary Offer created for BrandKit detail browser acceptance.",
    });
    const offerId = stringField(offer, "id");
    let brandkitId: string | null = null;

    try {
      const brandkit = await apiJson<ApiObject>(request, "post", "/api/v1/brandkits", {
        scope_type: "offer",
        scope_id: offerId,
        name: `acceptance-brandkit-click-${stamp}`,
        description: "Temporary BrandKit before browser edit.",
        brand_voice: "Temporary brand voice before browser edit.",
        status: "active",
      });
      brandkitId = stringField(brandkit, "id");

      await page.goto(`${BASE}/content/brands/${brandkitId}`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "配置统一品牌规范" })).toBeVisible({ timeout: 15000 });
      const nextName = `acceptance-brandkit-saved-${stamp}`;
      const nextDescription = "Browser click saved this BrandKit description.";
      await page.getByPlaceholder("输入规范名称").fill(nextName);
      await page.getByPlaceholder("填写使用范围或注意事项").fill(nextDescription);
      await page.getByPlaceholder("填写品牌语气要求").fill("真实点击保存后的品牌语气。");

      const [saveResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/brandkits/${brandkitId}`), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存配置" }).click(),
      ]);
      expect(saveResponse.ok(), await saveResponse.text()).toBeTruthy();
      await expect(page.getByText("品牌资料已保存")).toBeVisible({ timeout: 10000 });

      const saved = await apiJson<ApiObject>(request, "get", `/api/v1/brandkits/${brandkitId}`);
      expect(saved.name).toBe(nextName);
      expect(saved.description).toBe(nextDescription);
      await expectNoTechnicalCopy(page);
    } finally {
      if (brandkitId) await apiJson(request, "delete", `/api/v1/brandkits/${brandkitId}`).catch(() => undefined);
      await apiJson(request, "delete", `/api/v1/offers/${offerId}`).catch(() => undefined);
    }
  });

  test("offer asset tab creates, searches, hides video segments for copy, and deletes it from real clicks", async ({ page, request }) => {
    const offerId = await firstId(request, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "default content stack has no Offer seed for asset tab acceptance");
    const stamp = Date.now();
    const title = `acceptance-asset-copy-${stamp}`;
    let assetId: string | null = null;

    try {
      await page.goto(`${BASE}/content/offers/${offerId}?tab=assets`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "商品素材" })).toBeVisible({ timeout: 15000 });
      await page.getByPlaceholder("文案素材标题").fill(title);
      await page.getByPlaceholder("粘贴可复用的卖点、证言或场景文案").fill("这是一条真实浏览器点击创建的临时文案素材，用于验证搜索、条件操作和删除。");
      await page.getByPlaceholder("标签：场景：外墙，卖点：防火").fill("场景：验收，卖点：真实点击");

      const [copyResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/assets\/copy$/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "新建文案素材" }).click(),
      ]);
      expect(copyResponse.ok(), await copyResponse.text()).toBeTruthy();
      assetId = stringField((await copyResponse.json()) as ApiObject, "id");
      await expect(page.getByText("文案素材已保存。")).toBeVisible({ timeout: 10000 });

      const [searchResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/assets\/search/.test(r.url()) && r.url().includes(encodeURIComponent(title)), {
          timeout: 30000,
        }),
        page.getByPlaceholder("搜索标题、正文或标签").fill(title).then(() => page.getByRole("button", { name: "搜索", exact: true }).click()),
      ]);
      expect(searchResponse.ok(), await searchResponse.text()).toBeTruthy();
      await expect(page.getByText(title)).toBeVisible({ timeout: 15000 });

      const assetRow = page.locator("div").filter({ hasText: title }).filter({ has: page.getByRole("button", { name: "删除" }) }).first();
      await expect(assetRow.getByRole("button", { name: "查看视频分段" })).toHaveCount(0);

      page.once("dialog", async (dialog) => {
        expect(dialog.message()).toContain("确认删除这个素材");
        await dialog.accept();
      });
      const [deleteResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/assets/${assetId}`), {
          timeout: 30000,
        }),
        assetRow.getByRole("button", { name: "删除" }).click(),
      ]);
      expect(deleteResponse.status()).toBe(204);
      assetId = null;
      await expect(page.getByText("素材已删除。")).toBeVisible({ timeout: 10000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (assetId) await apiJson(request, "delete", `/api/v1/assets/${assetId}`).catch(() => undefined);
    }
  });

  test("KOL page creates a profile and workspace relation from real clicks", async ({ page, request }) => {
    const stamp = Date.now();
    const displayName = `acceptancekolui-${stamp}`;
    let profileId: string | null = null;
    let relationId: string | null = null;

    try {
      await page.goto(`${BASE}/content/kols`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "达人管理" })).toBeVisible({ timeout: 15000 });
      await page.getByRole("button", { name: "新增达人档案" }).click();
      await expect(page.getByRole("heading", { name: "新增达人档案" })).toBeVisible({ timeout: 10000 });
      await page.getByLabel("平台", { exact: true }).fill("playwright");
      await page.getByLabel("平台账号", { exact: true }).fill(`acceptance_${stamp}`);
      await page.getByLabel("达人名称", { exact: true }).fill(displayName);
      await page.getByLabel("擅长领域", { exact: true }).fill("验收");
      await page.getByLabel("粉丝数", { exact: true }).fill("12000");
      await page.getByLabel("平均播放", { exact: true }).fill("3000");
      await page.getByLabel("互动率", { exact: true }).fill("0.12");

      const [profileResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/ai\/kol-profiles$/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存" }).click(),
      ]);
      expect(profileResponse.ok(), await profileResponse.text()).toBeTruthy();
      profileId = stringField((await profileResponse.json()) as ApiObject, "id");
      await expect(page.getByText(displayName)).toBeVisible({ timeout: 15000 });

      await page.getByRole("button", { name: "合作名单" }).click();
      await page.getByRole("button", { name: "新增合作关系" }).click();
      await expect(page.getByRole("heading", { name: "新增合作关系" })).toBeVisible({ timeout: 10000 });
      await page.locator('select[name="kol_profile_id"]').selectOption(profileId);
      await page.locator('select[name="status"]').selectOption("active");
      await page.getByLabel("匹配度").fill("0.82");
      await page.getByLabel("预估回报").fill("2.4");
      await page.locator('textarea[name="notes"]').fill("真实浏览器验收创建的临时合作关系。");

      const [relationResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/ai\/workspace-kol-relations$/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存" }).click(),
      ]);
      expect(relationResponse.ok(), await relationResponse.text()).toBeTruthy();
      relationId = stringField((await relationResponse.json()) as ApiObject, "id");
      await expect(page.getByText(displayName)).toBeVisible({ timeout: 15000 });
      await expect(page.getByRole("cell", { name: "合作中" })).toBeVisible({ timeout: 15000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (relationId) await apiJson(request, "delete", `/api/v1/ai/workspace-kol-relations/${relationId}`).catch(() => undefined);
      if (profileId) await apiJson(request, "delete", `/api/v1/ai/kol-profiles/${profileId}`).catch(() => undefined);
    }
  });

  test("proposal retirement page links users back to content workshop", async ({ page }) => {
    await page.goto(`${BASE}/content/proposals`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "方案管理已退场" })).toBeVisible({ timeout: 15000 });
    await expect(page.getByText("旧页面里的方案附件、提交人和流转状态并不来自当前内容系统")).toBeVisible();
    await page.getByRole("link", { name: /前往内容工坊/ }).click();
    await page.waitForURL(/\/content$/, { timeout: 15000 });
    await expect(page.getByRole("heading", { name: "内容工坊" })).toBeVisible({ timeout: 15000 });
    await expectNoTechnicalCopy(page);
  });

  test("video exclusion page exposes only in-scope text and image paths", async ({ page }) => {
    await page.goto(`${BASE}/content/videos`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "视频生成已排除" })).toBeVisible({ timeout: 15000 });
    await expect(page.getByText("本期不开放视频链路")).toBeVisible();
    await expect(page.getByRole("link", { name: /继续脚本创作/ })).toBeVisible();
    await page.getByRole("link", { name: /继续图片创作/ }).click();
    await page.waitForURL(/\/content\/image/, { timeout: 15000 });
    await expect(page.getByRole("heading", { name: "图片创作工作室" })).toBeVisible({ timeout: 15000 });
    await expectNoTechnicalCopy(page);
  });

  test("offer creation wizard infers knowledge, creates an Offer, and writes Knowledge", async ({ page, request }) => {
    const stamp = Date.now();
    const offerName = `acceptance-offer-click-${stamp}`;
    let createdOfferId: string | null = null;
    let createdKnowledgeIds: string[] = [];
    try {
      await page.goto(`${BASE}/content/offers`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "企业商品库" })).toBeVisible({ timeout: 15000 });
      await page.getByRole("button", { name: "新建商品" }).click();
      await expect(page.getByRole("heading", { name: "创建商品/服务" })).toBeVisible({ timeout: 10000 });

      await page.getByPlaceholder("填写商品或服务名称").fill(offerName);
      await page.getByPlaceholder("粘贴商品页面内容或功能描述").fill(
        "这是一款用于真实浏览器验收的企业内容运营服务，帮助团队沉淀商品知识、生成发布内容并追踪发布效果。"
      );

      let inferResponse = null;
      for (let attempt = 0; attempt < 3; attempt += 1) {
        const [response] = await Promise.all([
          page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/ai\/infer-offer-knowledge-stream/.test(r.url()), {
            timeout: 200000,
          }),
          page.getByRole("button", { name: "智能生成知识建议" }).click(),
        ]);
        if (response.ok()) {
          inferResponse = response;
          break;
        }
        const body = await response.text();
        if (response.status() < 500 || attempt === 2) {
          expect(response.ok(), body).toBeTruthy();
        }
        await expect(page.getByText("请求暂未完成，请稍后重试或联系管理员处理。")).toBeVisible({ timeout: 15000 });
        await expectNoTechnicalCopy(page);
      }
      expect(inferResponse, "infer-offer-knowledge should eventually return a successful real response").not.toBeNull();
      const nextButton = page.getByRole("button", { name: "下一步" });
      await expect(nextButton).toBeEnabled({ timeout: 200000 });
      await nextButton.click();
      const createButton = page.getByRole("button", { name: "确认创建" });
      await expect(createButton).toBeEnabled({ timeout: 20000 });

      const [createResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/offers\/with-knowledge$/.test(r.url()), {
          timeout: 30000,
        }),
        createButton.click(),
      ]);
      expect(createResponse.status(), await createResponse.text()).toBe(201);
      const createBody = (await createResponse.json()) as {
        offer?: ApiObject;
        knowledge_items?: ApiObject[];
        duplicate?: boolean;
      };
      createdOfferId = stringField(createBody.offer ?? {}, "id");
      expect(createBody.duplicate).toBe(false);
      createdKnowledgeIds = (createBody.knowledge_items ?? [])
        .map((item) => item.id)
        .filter((id): id is string => typeof id === "string");
      expect(createdKnowledgeIds.length).toBeGreaterThan(0);

      await expect(page.getByRole("heading", { name: offerName, exact: true })).toBeVisible({ timeout: 20000 });
      await expectNoTechnicalCopy(page);
    } finally {
      for (const knowledgeId of createdKnowledgeIds) {
        await apiJson(request, "delete", `/api/v1/knowledge/${knowledgeId}`).catch(() => undefined);
      }
      if (createdOfferId) {
        const brandkits = await apiJson<PageResponse>(request, "get", `/api/v1/brandkits?scope_type=offer&scope_id=${createdOfferId}&page=1&page_size=20`).catch(
          () => ({ items: [] } as PageResponse)
        );
        const brandkitRows = brandkits.items ?? brandkits.data ?? [];
        for (const brandkit of brandkitRows) {
          if (typeof brandkit.id === "string") {
            await apiJson(request, "delete", `/api/v1/brandkits/${brandkit.id}`).catch(() => undefined);
          }
        }
        await apiJson(request, "delete", `/api/v1/offers/${createdOfferId}`).catch(() => undefined);
      }
    }
  });

  test("review-list detail opens from a real batch and submits confirmation jobs", async ({ page, request }) => {
    const { creationId } = await createScriptCreation(request, `acceptance-review-click-${Date.now()}`);
    const createdJobIds: string[] = [];
    try {
      const batch = await apiJson<ApiObject>(request, "post", "/api/v1/creations/review-batches", {
        creation_ids: [creationId],
        target_type: "script",
        note: "acceptance review-list click replay",
      });
      const reviewBatchId = stringField(batch, "review_batch_id");
      await page.goto(`${BASE}/content?review_batch_id=${reviewBatchId}`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "发布前确认" })).toBeVisible({ timeout: 15000 });

      const submitButton = page.getByRole("button", { name: "提交审核" });
      await expect(submitButton).toBeEnabled({ timeout: 15000 });
      const [submitResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/creations\/review-list\/.+\/submit/.test(r.url()), {
          timeout: 30000,
        }),
        submitButton.click(),
      ]);
      expect(submitResponse.ok(), await submitResponse.text()).toBeTruthy();
      const submitBody = (await submitResponse.json()) as { jobs?: { publishing_job_id?: string }[] };
      createdJobIds.push(...(submitBody.jobs ?? []).map((job) => job.publishing_job_id).filter((id): id is string => typeof id === "string"));
      await expect(page.getByText(/已审核待发送/)).toBeVisible({ timeout: 15000 });
      await expectNoTechnicalCopy(page);
    } finally {
      for (const jobId of createdJobIds) {
        await apiJson(request, "delete", `/api/v1/publish/jobs/${jobId}`).catch(() => undefined);
      }
      await apiJson(request, "delete", `/api/v1/creations/${creationId}`);
    }
  });

  test("publish page creates a failed feishu approval job without surfacing a 500", async ({ page, request }) => {
    const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
    const workspaceId = stringField(me, "workspace_id");
    const reviewChannelId = await firstActiveChannelId(request, workspaceId, "feishu_approval");
    test.skip(!reviewChannelId, "default content stack has no active feishu_approval review channel for publish acceptance");

    const title = `acceptance-publish-click-${Date.now()}`;
    const { creationId } = await createScriptCreation(request, title);
    let jobId: string | null = null;
    try {
      await page.goto(`${BASE}/content/publish`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "发布中心" })).toBeVisible({ timeout: 15000 });
      await page.getByLabel("创作内容").selectOption(creationId);
      await page.getByLabel("确认渠道").selectOption(reviewChannelId);
      await page.getByLabel("通知/分发渠道").selectOption("");

      const [jobResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/publish\/jobs$/.test(r.url()), {
          timeout: 120000,
        }),
        page.getByRole("button", { name: "创建发布任务" }).click(),
      ]);
      expect(jobResponse.status(), await jobResponse.text()).toBe(201);
      const body = (await jobResponse.json()) as ApiObject;
      jobId = stringField(body, "id");
      expect(body.review_status).toBe("failed");
      expect((body.last_error as ApiObject | null | undefined)?.stage).toBe("review");

      await expect(page.getByText("发布任务已创建，队列已刷新。")).toBeVisible({ timeout: 15000 });
      const recentJobs = page.locator("section").filter({ hasText: "最近发布任务" });
      await expect(recentJobs.getByText(title.slice(0, 30), { exact: false })).toBeVisible({ timeout: 20000 });
      await expect(recentJobs).toContainText("确认 失败", { timeout: 20000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (jobId) await apiJson(request, "delete", `/api/v1/publish/jobs/${jobId}`).catch(() => undefined);
      await apiJson(request, "delete", `/api/v1/creations/${creationId}`);
    }
  });

  test("offer strategy tab binds and removes recommended knowledge and asset from real clicks", async ({ page, request }) => {
    const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
    const workspaceId = stringField(me, "workspace_id");
    const unit = await firstPageRow(request, `/api/v1/strategy-units?workspace_id=${workspaceId}&page=1&page_size=1`);
    test.skip(!unit, "default content stack has no Strategy Unit for strategy link acceptance");
    const unitId = stringField(unit!, "id");
    const offerId = stringField(unit!, "offer_id");

    const recommendedKnowledge = await apiJson<{ items?: ApiObject[]; total?: number }>(request, "get", `/api/v1/strategy-units/${unitId}/recommended-knowledge`);
    const knowledgeItem = (recommendedKnowledge.items ?? [])[0];
    test.skip(!knowledgeItem, "default content stack has no unlinked offer knowledge for strategy link acceptance");
    const knowledgeTitle = stringField(knowledgeItem, "title");

    let knowledgeLinkId: string | null = null;
    let assetLinkId: string | null = null;
    let tempAssetId: string | null = null;

    try {
      const asset = await apiJson<ApiObject>(request, "post", "/api/v1/assets/copy", {
        scope_type: "offer",
        scope_id: offerId,
        title: `acceptance-strategy-asset-${Date.now()}`,
        content_text: "策略绑定验收临时素材，供推荐素材列表真实点击使用。",
        tags: { acceptance: ["strategy-link"] },
        language: "zh-CN",
      });
      tempAssetId = stringField(asset, "id");
      const assetTitle = stringField(asset, "title");

      await page.goto(`${BASE}/content/offers/${offerId}`, { waitUntil: "domcontentloaded" });
      await page.getByRole("button", { name: "策略", exact: true }).click();
      await expect(page.getByText("策略素材与选题")).toBeVisible({ timeout: 20000 });
      await expect(page.getByRole("button", { name: `绑定 ${knowledgeTitle}`, exact: true })).toBeVisible({ timeout: 20000 });
      await expect(page.getByRole("button", { name: `绑定 ${assetTitle}`, exact: true })).toBeVisible({ timeout: 20000 });

      const [knowledgeResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/strategy-units\/.+\/knowledge-links/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: `绑定 ${knowledgeTitle}`, exact: true }).click(),
      ]);
      expect(knowledgeResponse.status(), await knowledgeResponse.text()).toBe(201);
      knowledgeLinkId = stringField((await knowledgeResponse.json()) as ApiObject, "id");
      await expect(page.getByRole("button", { name: `移除 ${knowledgeTitle}`, exact: true })).toBeVisible({ timeout: 20000 });

      const [knowledgeDeleteResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/knowledge-links/${knowledgeLinkId}`), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: `移除 ${knowledgeTitle}`, exact: true }).click(),
      ]);
      expect(knowledgeDeleteResponse.status()).toBe(204);
      knowledgeLinkId = null;
      await expect(page.getByRole("button", { name: `绑定 ${knowledgeTitle}`, exact: true })).toBeVisible({ timeout: 20000 });

      const [assetResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/strategy-units\/.+\/asset-links/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: `绑定 ${assetTitle}`, exact: true }).click(),
      ]);
      expect(assetResponse.status(), await assetResponse.text()).toBe(201);
      assetLinkId = stringField((await assetResponse.json()) as ApiObject, "id");
      await expect(page.getByRole("button", { name: `移除 ${assetTitle}`, exact: true })).toBeVisible({ timeout: 20000 });

      const [assetDeleteResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/asset-links/${assetLinkId}`), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: `移除 ${assetTitle}`, exact: true }).click(),
      ]);
      expect(assetDeleteResponse.status()).toBe(204);
      assetLinkId = null;
      await expect(page.getByRole("button", { name: `绑定 ${assetTitle}`, exact: true })).toBeVisible({ timeout: 20000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (knowledgeLinkId) await apiJson(request, "delete", `/api/v1/strategy-units/${unitId}/knowledge-links/${knowledgeLinkId}`).catch(() => undefined);
      if (assetLinkId) await apiJson(request, "delete", `/api/v1/strategy-units/${unitId}/asset-links/${assetLinkId}`).catch(() => undefined);
      if (tempAssetId) await apiJson(request, "delete", `/api/v1/assets/${tempAssetId}`).catch(() => undefined);
    }
  });

  test("script Creation advanced editing clicks section save, refine, b-roll suggestion, and b-roll regenerate", async ({ page, request }) => {
    const title = `acceptance-script-advanced-${Date.now()}`;
    const seeded = await createScriptCreation(request, title);
    const creationId = seeded.creationId;
    const creation = await apiJson<ApiObject>(request, "get", `/api/v1/creations/${creationId}`);
    const sections = getStructuredSections(creation);
    expect(sections.length).toBeGreaterThan(0);
    expect(getBrollPlanCount(creation)).toBeGreaterThan(0);
    try {
      await page.goto(`${BASE}/content/script`, { waitUntil: "domcontentloaded" });
      const creationCard = page.locator("button").filter({ hasText: title }).first();
      await expect(creationCard).toBeVisible({ timeout: 15000 });
      await creationCard.click();
      await expect(page.getByText("结构化脚本编辑")).toBeVisible({ timeout: 15000 });

      const sectionPanel = page.locator("section").filter({ hasText: "结构化脚本编辑" });
      const sectionTextareas = sectionPanel.locator("textarea");
      await expect(sectionTextareas.first()).toBeVisible({ timeout: 10000 });
      await sectionTextareas.first().fill("开场钩子：真实浏览器点击后保存。");
      const [sectionResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/sections/${sections[0].id}`), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存段落" }).first().click(),
      ]);
      expect(sectionResponse.ok()).toBeTruthy();

      await page.getByPlaceholder("填写段落改写要求").fill("保持业务表达更直接。");
      const [refineResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/creations\/.+\/refine-sections/.test(r.url()), {
          timeout: 60000,
        }),
        page.getByRole("button", { name: "按要求改写" }).first().click(),
      ]);
      if (!refineResponse.ok()) {
        await expect(page.getByText(/请求暂未完成|暂不可用|失败/).first()).toBeVisible({ timeout: 15000 });
      }

      const [suggestResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/creations\/.+\/broll-suggestions/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "匹配素材" }).click(),
      ]);
      expect([200, 201, 204]).toContain(suggestResponse.status());

      await page.getByPlaceholder("填写分镜调整要求").fill("补充一个空间远景。");
      const [regenerateResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/creations\/.+\/regenerate-broll-plan/.test(r.url()), {
          timeout: 180000,
        }),
        page.getByRole("button", { name: "重新规划分镜" }).click(),
      ]);
      if (regenerateResponse.ok()) {
        await expect(page.getByText(/分镜重新规划失败|请求暂未完成|稍后重试/)).toHaveCount(0, { timeout: 5000 });
        await expect(page.getByText("B-roll 分镜")).toBeVisible({ timeout: 15000 });
      } else {
        expect(regenerateResponse.status()).toBe(503);
        await expect(page.getByText(/分镜重新规划失败|请求暂未完成|稍后重试|暂不可用/).first()).toBeVisible({ timeout: 15000 });
      }
      await expectNoTechnicalCopy(page);
    } finally {
      await apiJson(request, "delete", `/api/v1/creations/${creationId}`).catch(() => undefined);
    }
  });

  test("sidebar entries replay Content admin navigation and keep video out of scope", async ({ page }) => {
    await page.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "内容工坊" })).toBeVisible({ timeout: 15000 });
    await expect(page.getByText("Content 内容生产域")).toBeVisible({ timeout: 15000 });
    const sidebar = page.locator("aside").first();

    const groups = [
      {
        button: /企业资产/,
        entries: [
          { name: "产品服务", url: /\/content\/offers$/, heading: "企业商品库" },
          { name: "品牌资产", url: /\/content\/brands$/, heading: "品牌套件中心" },
          { name: "知识库", url: /\/content\/knowledge$/, heading: "知识库" },
          { name: "AI助手", url: /\/content\/assistant$/, heading: "智能问答" },
          { name: "达人合作", url: /\/content\/kols$/, heading: "达人管理" },
          { name: "成效分析", url: /\/content\/reports$/, heading: "成效分析" },
          { name: "策略仿真", url: /\/content\/strategy-simulations$/, heading: "策略仿真" },
          { name: "发布中心", url: /\/content\/publish$/, heading: "发布中心" },
          { name: "内容工坊", url: /\/content$/, heading: "内容工坊" },
        ],
      },
      {
        button: /创作工具/,
        forceOpen: true,
        entries: [
          { name: "选题工坊", url: /\/content\/topic$/, heading: "选题策略工作室" },
          { name: "内容创作", url: /\/content\/article$/, heading: "图文创作工作室" },
          { name: "脚本创作", url: /\/content\/script$/, heading: "脚本创作工作室" },
          { name: "图片创作", url: /\/content\/image$/, heading: "图片创作工作室" },
        ],
      },
    ];

    for (const group of groups) {
      const firstLink = sidebar.getByRole("link", { name: group.entries[0].name, exact: true });
      if (group.forceOpen || !(await firstLink.isVisible())) {
        await sidebar.getByRole("button", { name: group.button }).click();
        await expect(firstLink).toBeVisible({ timeout: 5000 });
        await page.waitForTimeout(350);
      }
      for (const entry of group.entries) {
        const link = sidebar.getByRole("link", { name: entry.name, exact: true });
        await expect(link).toBeVisible({ timeout: 5000 });
        await link.click();
        await page.waitForURL(entry.url, { timeout: 15000 });
        await expect(page.getByRole("heading", { name: entry.heading })).toBeVisible({ timeout: 15000 });
        await expectNoTechnicalCopy(page);
      }
    }

    await expect(sidebar.getByRole("link", { name: /视频/ })).toHaveCount(0);
    await expect(sidebar.getByRole("link", { name: /设置/ })).toHaveCount(0);
  });

  test("creation center deletes a temporary Creation from real browser clicks", async ({ page, request }) => {
    const title = `acceptance-content-delete-${Date.now()}`;
    const { creationId } = await createScriptCreation(request, title);
    let deleted = false;

    try {
      await page.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "内容工坊" })).toBeVisible({ timeout: 15000 });
      await page.getByPlaceholder("搜索创作标题或内容...").fill(title);
      const creationCard = page.locator(`[data-creation-id="${creationId}"]`);
      await expect(creationCard.getByRole("heading", { name: title })).toBeVisible({ timeout: 20000 });

      page.once("dialog", async (dialog) => {
        expect(dialog.message()).toContain("确定要删除这条创作内容吗");
        await dialog.accept();
      });
      const [deleteResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/creations/${creationId}`), {
          timeout: 30000,
        }),
        creationCard.getByLabel("删除").click(),
      ]);
      expect(deleteResponse.status()).toBe(204);
      deleted = true;
      await expect(page.getByText("创作内容已删除，列表已刷新。")).toBeVisible({ timeout: 15000 });
      await expect(creationCard).toHaveCount(0, { timeout: 20000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (!deleted) await apiJson(request, "delete", `/api/v1/creations/${creationId}`).catch(() => undefined);
    }
  });

  test("offer memory tab manages manual memories through create, edit, pause, restore, and delete", async ({ page, request }) => {
    const offerId = await firstId(request, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "default content stack has no Offer seed for Offer memory acceptance");
    const stamp = Date.now();
    const initialText = `acceptance-memory-${stamp} 保持商品表达克制。`;
    const editedText = `acceptance-memory-${stamp} 已编辑为脚本场景专用。`;
    let memoryId: string | null = null;

    try {
      await page.goto(`${BASE}/content/offers/${offerId}?tab=memory`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "商品记忆" })).toBeVisible({ timeout: 15000 });
      await page.getByPlaceholder("填写对外表达边界、承诺口径和引用限制").fill(initialText);
      const [createResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/memories$/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存记忆" }).click(),
      ]);
      expect(createResponse.status(), await createResponse.text()).toBe(201);
      memoryId = stringField((await createResponse.json()) as ApiObject, "id");
      await expect(page.getByText("记忆已保存，后续创作会按范围引用。")).toBeVisible({ timeout: 15000 });
      const memoryManager = page.locator("section").filter({ hasText: "记忆管理" });
      const memoryCard = memoryManager.getByText(initialText).locator("xpath=ancestor::*[.//button[normalize-space()='编辑']][1]");
      await expect(memoryCard).toBeVisible({ timeout: 15000 });

      await memoryCard.getByRole("button", { name: "编辑" }).click();
      await memoryManager.locator("textarea").fill(editedText);
      await memoryManager.locator("select").selectOption("script");
      const [editResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/memories/${memoryId}`), {
          timeout: 30000,
        }),
        memoryManager.getByRole("button", { name: "保存", exact: true }).click(),
      ]);
      expect(editResponse.ok(), await editResponse.text()).toBeTruthy();
      await expect(page.getByText("记忆已更新。")).toBeVisible({ timeout: 15000 });
      const editedCard = memoryManager.getByText(editedText).locator("xpath=ancestor::*[.//button[normalize-space()='暂停使用'] or .//button[normalize-space()='恢复使用']][1]");
      await expect(editedCard).toBeVisible({ timeout: 15000 });

      const [pauseResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/memories/${memoryId}`), {
          timeout: 30000,
        }),
        editedCard.getByRole("button", { name: "暂停使用" }).click(),
      ]);
      expect(pauseResponse.ok(), await pauseResponse.text()).toBeTruthy();
      await expect(page.getByText("记忆已暂停使用。")).toBeVisible({ timeout: 15000 });
      await expect(editedCard.getByText("已暂停")).toBeVisible({ timeout: 15000 });

      const [restoreResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/memories/${memoryId}`), {
          timeout: 30000,
        }),
        editedCard.getByRole("button", { name: "恢复使用" }).click(),
      ]);
      expect(restoreResponse.ok(), await restoreResponse.text()).toBeTruthy();
      await expect(page.getByText("记忆已恢复使用。")).toBeVisible({ timeout: 15000 });
      await expect(editedCard.getByText("使用中")).toBeVisible({ timeout: 15000 });

      const [deleteResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/memories/${memoryId}`), {
          timeout: 30000,
        }),
        editedCard.getByRole("button", { name: "移除" }).click(),
      ]);
      expect(deleteResponse.status()).toBe(204);
      memoryId = null;
      await expect(page.getByText("记忆已移除。")).toBeVisible({ timeout: 15000 });
      await expect(page.getByText(editedText)).toHaveCount(0, { timeout: 15000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (memoryId) await apiJson(request, "delete", `/api/v1/memories/${memoryId}`).catch(() => undefined);
    }
  });

  test("offer strategy tab creates, edits, and deletes a Strategy Unit from real clicks", async ({ page, request }) => {
    const offerId = await firstId(request, "/api/v1/offers?page=1&page_size=1");
    test.skip(!offerId, "default content stack has no Offer seed for strategy CRUD acceptance");
    const stamp = Date.now();
    const initialName = `acceptance-strategy-crud-${stamp}`;
    const editedName = `${initialName}-edited`;
    let unitId: string | null = null;

    try {
      const existingUnits = await apiJson<PageResponse>(request, "get", `/api/v1/strategy-units?offer_id=${offerId}&page=1&page_size=100`).catch(
        () => ({ items: [] } as PageResponse)
      );
      for (const unit of existingUnits.items ?? existingUnits.data ?? []) {
        if (typeof unit.id === "string" && typeof unit.name === "string" && unit.name.startsWith("acceptance-strategy-crud-")) {
          await apiJson(request, "delete", `/api/v1/strategy-units/${unit.id}`).catch(() => undefined);
        }
      }

      await page.goto(`${BASE}/content/offers/${offerId}?tab=strategy`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "创作方向", exact: true })).toBeVisible({ timeout: 15000 });
      await page.getByRole("button", { name: "新建", exact: true }).click();
      await expect(page.getByRole("heading", { name: "新建创作方向", exact: true })).toBeVisible({ timeout: 15000 });
      await expect(page.getByPlaceholder("策略名称，可留空由后端生成")).toHaveValue("", { timeout: 15000 });
      await page.getByPlaceholder("策略名称，可留空由后端生成").fill(initialName);
      await page.getByPlaceholder("渠道，例如小红书、抖音").fill("小红书");
      await page.getByPlaceholder("目标受众").fill("真实验收受众");
      await page.getByPlaceholder("使用场景").fill("真实验收场景");
      await page.getByPlaceholder("策略备注，会作为后续报告回流与调整记录").fill("真实浏览器验收创建的临时创作方向。");

      const [createResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/strategy-units\/?(\?|$)/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存策略" }).click(),
      ]);
      expect(createResponse.status(), await createResponse.text()).toBe(201);
      unitId = stringField((await createResponse.json()) as ApiObject, "id");
      await expect(page.getByText("创作方向已保存")).toBeVisible({ timeout: 15000 });
      await expect(page.getByRole("button", { name: new RegExp(initialName) })).toBeVisible({ timeout: 15000 });

      await page.getByPlaceholder("策略名称，可留空由后端生成").fill(editedName);
      const [editResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/strategy-units/${unitId}`), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存策略" }).click(),
      ]);
      expect(editResponse.ok(), await editResponse.text()).toBeTruthy();
      await expect(page.getByRole("button", { name: new RegExp(editedName) })).toBeVisible({ timeout: 15000 });

      page.once("dialog", async (dialog) => {
        expect(dialog.message()).toContain("确认删除这个创作方向");
        await dialog.accept();
      });
      const [deleteResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/strategy-units/${unitId}`), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "删除" }).click(),
      ]);
      expect(deleteResponse.status()).toBe(204);
      unitId = null;
      await expect(page.getByRole("button", { name: new RegExp(editedName) })).toHaveCount(0, { timeout: 15000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (unitId) await apiJson(request, "delete", `/api/v1/strategy-units/${unitId}`).catch(() => undefined);
    }
  });

  test("settings page creates and deletes a temporary channel from real clicks", async ({ page, request }) => {
    const me = await apiJson<ApiObject>(request, "get", "/api/v1/auth/me");
    const workspaceId = stringField(me, "workspace_id");
    const channelName = `acceptance-publish-channel-${Date.now()}`;
    let channelId: string | null = null;

    try {
      await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
      await page.getByRole("button", { name: "发布配置" }).click();
      await page.locator('select:has(option[value="wecom_bot"])').selectOption("wecom_bot");
      await page.getByPlaceholder("如: 抖音宣发审批流").fill(channelName);
      await page.getByPlaceholder("https://qyapi.weixin.qq.com/cgi-bin/webhook/send").fill("https://example.invalid/acceptance-webhook");

      const [createResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/publish\/channels$/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "新建保存" }).click(),
      ]);
      expect(createResponse.status(), await createResponse.text()).toBe(201);
      const body = (await createResponse.json()) as ApiObject;
      channelId = stringField(body, "id");
      expect(body.workspace_id).toBe(workspaceId);
      await expect(page.getByText("发布通道配置已保存成功")).toBeVisible({ timeout: 15000 });

      const channelCard = page.getByText(channelName, { exact: true }).locator("xpath=ancestor::div[.//button[normalize-space()='删除']][1]");
      await expect(channelCard).toBeVisible({ timeout: 15000 });
      page.once("dialog", async (dialog) => {
        expect(dialog.message()).toContain("确定要废弃此发布通道");
        await dialog.accept();
      });
      const [deleteResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/publish/channels/${channelId}`), {
          timeout: 30000,
        }),
        channelCard.getByRole("button", { name: "删除", exact: true }).click(),
      ]);
      expect(deleteResponse.status()).toBe(204);
      channelId = null;
      await expect(page.getByText(channelName)).toHaveCount(0, { timeout: 15000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (channelId) await apiJson(request, "delete", `/api/v1/publish/channels/${channelId}`).catch(() => undefined);
    }
  });

  test.skip("publish page confirms a delivered review job, records metrics, and deletes it from real clicks", async ({ page, request }) => {
    const title = `acceptance-pub-confirm-${Date.now()}`;
    const setup = await createDeliveredReviewJob(request, title);
    let jobId: string | null = setup.jobId;

    try {
      await page.goto(`${BASE}/content/publish`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "发布中心" })).toBeVisible({ timeout: 15000 });
      const jobRow = firstPublishJobRow(page);
      await expect(jobRow).toBeVisible({ timeout: 20000 });

      const [confirmResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && r.url().includes(`/api/v1/publish/jobs/${jobId}/confirm`), {
          timeout: 30000,
        }),
        jobRow.getByRole("button", { name: "确认", exact: true }).click(),
      ]);
      expect(confirmResponse.ok(), await confirmResponse.text()).toBeTruthy();
      const confirmed = (await confirmResponse.json()) as PublishJobResponse;
      expect(confirmed.approval_status).toBe("confirmed");
      await expect(page.getByText("发布任务已确认，队列已刷新。")).toBeVisible({ timeout: 15000 });

      const refreshedRow = firstPublishJobRow(page);
      await refreshedRow.getByRole("button", { name: "回传", exact: true }).click();
      await expect(page.getByRole("heading", { name: "手工回传 ROI 指标" })).toBeVisible({ timeout: 10000 });
      await page.getByLabel("曝光量").fill("12345");
      await page.getByLabel("互动量").fill("678");
      await page.getByLabel("投放成本").fill("500");
      await page.getByLabel("成交金额").fill("1200");
      await page.getByLabel("发布时间").fill("2026-06-07T12:30");

      const [metricsResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes(`/api/v1/publishing-jobs/${jobId}/metrics`), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存回流数据" }).click(),
      ]);
      expect(metricsResponse.ok(), await metricsResponse.text()).toBeTruthy();
      const metricsJob = (await metricsResponse.json()) as PublishJobResponse;
      expect((metricsJob.remote_refs?.actual_metrics as ApiObject | undefined)?.impressions).toBe(12345);
      expect((metricsJob.remote_refs?.actual_metrics as ApiObject | undefined)?.interactions).toBe(678);
      expect((metricsJob.remote_refs?.actual_metrics as ApiObject | undefined)?.cost).toBe(500);
      expect((metricsJob.remote_refs?.actual_metrics as ApiObject | undefined)?.revenue).toBe(1200);
      await expect(page.getByText("手工 ROI 回流数据已保存，将用于 ROI 学习与成效分析。")).toBeVisible({ timeout: 15000 });
      await expect(page.getByText("已回传 成本 500 / 成交 1200，曝光/互动 12345/678")).toBeVisible({ timeout: 15000 });

      const deleteResponse = await deleteFirstPublishJobFromPage(page, jobId);
      expect(deleteResponse.status()).toBe(204);
      jobId = null;
      await expect(page.getByText("发布任务已删除，队列已刷新。")).toBeVisible({ timeout: 15000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (jobId) await apiJson(request, "delete", `/api/v1/publish/jobs/${jobId}`).catch(() => undefined);
      await apiJson(request, "delete", `/api/v1/creations/${setup.creationId}`).catch(() => undefined);
      if (setup.reviewBotChannel.created) {
        await apiJson(request, "delete", `/api/v1/publish/channels/${setup.reviewBotChannel.channelId}`).catch(() => undefined);
      }
    }
  });

  test.skip("publish page rejects a delivered review job and deletes it from real clicks", async ({ page, request }) => {
    const title = `acceptance-pub-reject-${Date.now()}`;
    const setup = await createDeliveredReviewJob(request, title);
    let jobId: string | null = setup.jobId;

    try {
      await page.goto(`${BASE}/content/publish`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "发布中心" })).toBeVisible({ timeout: 15000 });
      const jobRow = firstPublishJobRow(page);
      await expect(jobRow).toBeVisible({ timeout: 20000 });

      page.once("dialog", async (dialog) => {
        expect(dialog.message()).toContain("确认驳回这个发布任务");
        await dialog.accept();
      });
      const [rejectResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && r.url().includes(`/api/v1/publish/jobs/${jobId}/reject`), {
          timeout: 30000,
        }),
        jobRow.getByRole("button", { name: "驳回", exact: true }).click(),
      ]);
      expect(rejectResponse.ok(), await rejectResponse.text()).toBeTruthy();
      const rejected = (await rejectResponse.json()) as PublishJobResponse;
      expect(rejected.approval_status).toBe("rejected");
      await expect(page.getByText("发布任务已驳回，队列已刷新。")).toBeVisible({ timeout: 15000 });

      const deleteResponse = await deleteFirstPublishJobFromPage(page, jobId);
      expect(deleteResponse.status()).toBe(204);
      jobId = null;
      await expect(page.getByText("发布任务已删除，队列已刷新。")).toBeVisible({ timeout: 15000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (jobId) await apiJson(request, "delete", `/api/v1/publish/jobs/${jobId}`).catch(() => undefined);
      await apiJson(request, "delete", `/api/v1/creations/${setup.creationId}`).catch(() => undefined);
      if (setup.reviewBotChannel.created) {
        await apiJson(request, "delete", `/api/v1/publish/channels/${setup.reviewBotChannel.channelId}`).catch(() => undefined);
      }
    }
  });

  test("reports page re-queries prediction-vs-actual data with real date and platform filters", async ({ page }) => {
    await page.goto(`${BASE}/content/reports`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "成效分析" })).toBeVisible({ timeout: 15000 });
    await expect(page.getByRole("heading", { name: "筛选与动作" })).toBeVisible({ timeout: 15000 });

    const dateInputs = page.locator('input[type="date"]');
    const [startResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/reports\/prediction-vs-actual/.test(r.url()), {
        timeout: 30000,
      }),
      dateInputs.first().fill("2026-01-01"),
    ]);
    expect(startResponse.ok(), await startResponse.text()).toBeTruthy();

    const [endResponse] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/reports\/prediction-vs-actual/.test(r.url()), {
        timeout: 30000,
      }),
      dateInputs.nth(1).fill("2026-12-31"),
    ]);
    expect(endResponse.ok(), await endResponse.text()).toBeTruthy();

    await expect(page.getByRole("heading", { name: "发布回流" })).toBeVisible({ timeout: 15000 });
    await expect(page.getByText("发布记录", { exact: true })).toBeVisible({ timeout: 15000 });

    const platformSelect = page.getByLabel("渠道");
    const options = await platformSelect.locator("option").evaluateAll((nodes) =>
      nodes.map((node) => (node as HTMLOptionElement).value).filter(Boolean)
    );
    if (options.length > 0) {
      const [platformResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "GET" && /\/api\/v1\/reports\/prediction-vs-actual/.test(r.url()) && r.url().includes("platform="), {
          timeout: 30000,
        }),
        platformSelect.selectOption(options[0]),
      ]);
      expect(platformResponse.ok(), await platformResponse.text()).toBeTruthy();
    }
    await expectNoTechnicalCopy(page);
  });

  test("reports page saves a new Strategy Unit from the direction drawer", async ({ page, request }) => {
    const predictedCreation = await findPredictedScriptCreation(request);
    test.skip(!predictedCreation, "default content stack has no Oransim-predicted script Creation for report direction acceptance");
    const setup = await createDeliveredPublishJobForCreation(request, predictedCreation!.creationId);
    let unitId: string | null = null;
    let jobId: string | null = setup.jobId;

    try {
      await apiJson<PublishJobResponse>(request, "post", `/api/v1/publish/jobs/${jobId}/confirm`);
      await apiJson<PublishJobResponse>(request, "patch", `/api/v1/publishing-jobs/${jobId}/metrics`, {
        impressions: 4321,
        published_at: "2026-06-07T11:00:00.000Z",
        source: "acceptance",
        cost: 500,
        revenue: 1200,
      });

      await page.goto(`${BASE}/content/reports`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "成效分析" })).toBeVisible({ timeout: 15000 });
      await expect(page.getByText(predictedCreation!.title).first()).toBeVisible({ timeout: 30000 });
      await page.getByRole("button", { name: "沉淀方向" }).first().click();
      await expect(page.getByRole("heading", { name: "沉淀创作方向" })).toBeVisible({ timeout: 15000 });
      const unitName = `acceptance-report-direction-${Date.now()}`;
      await page.getByPlaceholder("方向名称").fill(unitName);
      await page.getByPlaceholder("受众").fill("真实回流受众");
      await page.getByPlaceholder("场景").fill("真实回流场景");
      await page.getByPlaceholder("渠道").fill("小红书");

      const [createResponse] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/v1\/strategy-units\/?(\?|$)/.test(r.url()), {
          timeout: 30000,
        }),
        page.getByRole("button", { name: "保存并查看商品方向" }).click(),
      ]);
      expect(createResponse.status(), await createResponse.text()).toBe(201);
      unitId = stringField((await createResponse.json()) as ApiObject, "id");
      await page.waitForURL(new RegExp(`/content/offers/${predictedCreation!.offerId}\\?tab=strategy`), { timeout: 15000 });
      await expect(page.getByText(unitName)).toBeVisible({ timeout: 15000 });
      await expectNoTechnicalCopy(page);
    } finally {
      if (unitId) await apiJson(request, "delete", `/api/v1/strategy-units/${unitId}`).catch(() => undefined);
      if (jobId) {
        await apiJson(request, "delete", `/api/v1/publish/jobs/${jobId}`).catch(() => undefined);
        jobId = null;
      }
      if (setup.reviewBotChannel.created) {
        await apiJson(request, "delete", `/api/v1/publish/channels/${setup.reviewBotChannel.channelId}`).catch(() => undefined);
      }
    }
  });
});
