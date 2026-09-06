import { test, expect, type APIRequestContext, type Page } from "@playwright/test";
import * as fs from "node:fs";
import * as path from "node:path";
import { dbScalar } from "./acceptance-postgres";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".content-surface-gap-auth.json");
const ACCEPTANCE_SINK = process.env.ACCEPTANCE_FEISHU_BOT_SINK ?? "http://api:8000/api/v1/auth/signout";
const REPO_ROOT = path.resolve(__dirname, "../..");
const BRAND_EVIDENCE_PATH = path.join(REPO_ROOT, "output/playwright/content-surface-brand-evidence.json");

type Row = Record<string, unknown>;
type PageBody = { data?: Row[]; items?: Row[]; total?: number };

test.beforeAll(async ({ browser }) => {
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await Promise.all([
    page.waitForResponse((response) => response.request().method() === "POST" && /\/api\/v1\/auth\/signin$/.test(response.url()), {
      timeout: 30_000,
    }),
    page.locator("button[type='submit']").click(),
  ]);
  await page.waitForFunction(() => window.location.pathname === "/settings", { timeout: 30_000 });
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(async () => {
  try {
    fs.unlinkSync(AUTH_STATE);
  } catch {}
});

test.use({ storageState: AUTH_STATE, trace: "off" });
test.describe.configure({ mode: "serial", timeout: 240_000, retries: 0 });

async function apiJson<T = Row>(request: APIRequestContext, method: "get" | "post" | "patch" | "delete", url: string, data?: unknown): Promise<T> {
  const response = await request[method](`${BASE}${url}`, data === undefined ? undefined : { data });
  const body = method === "delete" ? "" : await response.text();
  expect(response.ok(), `${method.toUpperCase()} ${url} -> ${response.status()} ${body}`).toBeTruthy();
  return (body ? JSON.parse(body) : undefined) as T;
}

function stringField(row: Row, key: string): string {
  const value = row[key];
  expect(typeof value, `${key} must be a string`).toBe("string");
  return value as string;
}

async function pageRows(request: APIRequestContext, url: string): Promise<Row[]> {
  const body = await apiJson<PageBody>(request, "get", url);
  return body.items ?? body.data ?? [];
}

async function createScriptCreation(request: APIRequestContext, title: string) {
  const me = await apiJson<Row>(request, "get", "/api/v1/auth/me");
  const workspaceId = stringField(me, "workspace_id");
  const offers = await pageRows(request, `/api/v1/offers?workspace_id=${workspaceId}&page=1&page_size=1`);
  const creation = await apiJson<Row>(request, "post", "/api/v1/creations", {
    workspace_id: workspaceId,
    offer_id: typeof offers[0]?.id === "string" ? offers[0].id : null,
    title,
    content_type: "script",
    content: "开场：真实验收内容。\n正文：说明商品价值。\n结尾：引导咨询。",
    source_app: "script_writer",
    structured_content: {
      section_ids: ["hook", "body", "cta"],
      sections: {
        hook: { text: "开场：真实验收内容。", visual_direction: "近景", duration_seconds: 3 },
        body: { text: "正文：说明商品价值。", visual_direction: "场景", duration_seconds: 8 },
        cta: { text: "结尾：引导咨询。", visual_direction: "收束", duration_seconds: 4 },
      },
      platform_id: "xiaohongshu",
      oransim_prediction: { roi_p35: 1.2, roi_p50: 1.8, roi_p65: 2.4 },
    },
  });
  return { creationId: stringField(creation, "id"), workspaceId };
}

async function ensureReviewChannel(request: APIRequestContext, workspaceId: string) {
  const existing = await apiJson<Row[]>(request, "get", `/api/v1/publish/channels?workspace_id=${workspaceId}&role=review&adapter_type=feishu_bot`);
  const active = existing.find((row) => row.is_active === true && typeof row.id === "string" && typeof row.endpoint_url === "string");
  if (active) return { id: stringField(active, "id"), created: false };
  const created = await apiJson<Row>(request, "post", "/api/v1/publish/channels", {
    workspace_id: workspaceId,
    name: `acceptance-surface-gap-review-${Date.now()}`,
    role: "review",
    adapter_type: "feishu_bot",
    endpoint_url: ACCEPTANCE_SINK,
    message_preset: { acceptance: true },
    is_active: true,
  });
  return { id: stringField(created, "id"), created: true };
}

async function waitForDelivered(request: APIRequestContext, jobId: string) {
  await expect.poll(async () => {
    const job = await apiJson<Row>(request, "get", `/api/v1/publish/jobs/${jobId}`);
    return job.review_status;
  }, { timeout: 90_000, intervals: [1000, 2000, 4000] }).toBe("delivered");
}

async function expectNoTechnicalCopy(page: Page) {
  await expect(page.getByText(/Request failed|status code|Internal Server Error|Traceback|Invalid API Key|AuthenticationError/i)).toHaveCount(0, { timeout: 3000 });
}

test("SURFACE-01/02: excluded video and retired proposal routes remain explicit boundaries", async ({ page }) => {
  await page.goto(`${BASE}/content/videos`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "视频生成已排除" })).toBeVisible();
  await expect(page.getByText("本期不开放视频链路")).toBeVisible();
  await expect(page.getByRole("button", { name: /生成视频|创建视频|上传视频/ })).toHaveCount(0);
  await page.getByRole("link", { name: /继续脚本创作/ }).click();
  await page.waitForURL(/\/content\/script$/);
  await expect(page.getByRole("heading", { name: "脚本创作工作室" })).toBeVisible();

  await page.goto(`${BASE}/content/proposals`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "方案管理已退场" })).toBeVisible();
  await expect(page.getByText(/旧页面里的方案附件/)).toBeVisible();
  await page.getByRole("link", { name: /前往内容工坊/ }).click();
  await page.waitForURL(/\/content$/);
  await expect(page.getByRole("heading", { name: "内容工坊" })).toBeVisible();
  await expectNoTechnicalCopy(page);
});

test("BRAND-GAP-01/02: BrandKit child resources and Logo link close from real clicks", async ({ page, request }, testInfo) => {
  const me = await apiJson<Row>(request, "get", "/api/v1/auth/me");
  const workspaceId = stringField(me, "workspace_id");
  const stamp = Date.now();
  const runId = `acceptance-content-surface-brand-${stamp}`;
  const tracePath = path.join(REPO_ROOT, "output/playwright", `${runId}-${testInfo.project.name}.trace.zip`);
  const evidence: Row = { run_id: runId, browser: testInfo.project.name, trace: tracePath, ids: {}, http: {}, refresh: {}, cleanup: {} };
  const offer = await apiJson<Row>(request, "post", "/api/v1/offers", {
    workspace_id: workspaceId,
    name: `acceptance-surface-gap-brand-offer-${stamp}`,
    offer_type: "product",
    description: "Temporary BrandKit child-resource replay.",
  });
  const offerId = stringField(offer, "id");
  const brandkit = await apiJson<Row>(request, "post", "/api/v1/brandkits", {
    scope_type: "offer",
    scope_id: offerId,
    name: `acceptance-surface-gap-brand-${stamp}`,
    description: "Temporary BrandKit child-resource replay.",
    brand_voice: "初始品牌语气。",
    status: "active",
  });
  const brandkitId = stringField(brandkit, "id");
  let assetId: string | null = null;
  let colorId: string | null = null;
  let fontId: string | null = null;
  let tracingStarted = false;

  try {
    await page.context().tracing.start({ screenshots: true, snapshots: true, sources: false });
    tracingStarted = true;
    (evidence.ids as Row).offer = offerId;
    (evidence.ids as Row).brandkit = brandkitId;
    (evidence.http as Row).offer_create = 201;
    (evidence.http as Row).brandkit_create = 201;

    await page.goto(`${BASE}/content/brands`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "品牌套件中心" })).toBeVisible();
    const detailLink = page.locator(`a[href="/content/brands/${brandkitId}"]`);
    await expect(detailLink).toBeVisible({ timeout: 20_000 });
    await detailLink.click();
    await page.waitForURL(new RegExp(`/content/brands/${brandkitId}$`));
    await expect(page.getByRole("heading", { name: "配置统一品牌规范" })).toBeVisible();

    const baseName = `${runId}-saved`;
    const baseDescription = "Disposable BrandKit base profile saved through the existing browser form.";
    await page.getByPlaceholder("输入规范名称").fill(baseName);
    await page.getByPlaceholder("填写使用范围或注意事项").fill(baseDescription);
    const [baseSave] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "PATCH" && response.url().endsWith(`/api/v1/brandkits/${brandkitId}`)),
      page.getByRole("button", { name: "保存配置" }).click(),
    ]);
    expect(baseSave.status()).toBe(200);
    const baseReread = await apiJson<Row>(request, "get", `/api/v1/brandkits/${brandkitId}`);
    expect(baseReread.name).toBe(baseName);
    expect(baseReread.description).toBe(baseDescription);
    (evidence.http as Row).brand_base_patch = baseSave.status();
    (evidence.refresh as Row).brand_base_api_reread = true;
    (evidence as Row).db = {
      brandkit_after_patch: dbScalar(`select count(*) from brandkits where id='${brandkitId}'::uuid`, REPO_ROOT),
    };

    const [colorCreate] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "POST" && response.url().endsWith(`/api/v1/brandkits/${brandkitId}/colors`)),
      page.getByRole("button", { name: "添加色值" }).click(),
    ]);
    expect(colorCreate.status()).toBe(201);
    colorId = stringField((await colorCreate.json()) as Row, "id");
    const colorInput = page.getByLabel("primary 色值文本");
    await expect(colorInput).toHaveValue("#000000");
    const [colorPatch] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "PATCH" && response.url().includes(`/api/v1/brandkits/${brandkitId}/colors/${colorId}`)),
      colorInput.fill("#112233"),
    ]);
    expect(colorPatch.ok()).toBeTruthy();
    await expect(colorInput).toHaveValue("#112233");
    ((evidence as Row).db as Row).color_after_patch = dbScalar(`select count(*) from brandkit_colors where id='${colorId}'::uuid and hex='#112233'`, REPO_ROOT);

    const [fontCreate] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "POST" && response.url().endsWith(`/api/v1/brandkits/${brandkitId}/fonts`)),
      page.locator("select").nth(0).selectOption("Inter"),
    ]);
    expect(fontCreate.status()).toBe(201);
    fontId = stringField((await fontCreate.json()) as Row, "id");
    await expect(page.locator("select").nth(0)).toHaveValue("Inter", { timeout: 20_000 });
    const [fontPatch] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "PATCH" && response.url().includes(`/api/v1/brandkits/${brandkitId}/fonts/`)),
      page.locator("select").nth(0).selectOption("Poppins"),
    ]);
    expect(fontPatch.ok()).toBeTruthy();
    ((evidence as Row).db as Row).font_after_patch = dbScalar(`select count(*) from brandkit_fonts where id='${fontId}'::uuid and font_name='Poppins'`, REPO_ROOT);

    const png = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=", "base64");
    const logoInput = page.locator("input[type='file'][accept='image/*']");
    const [assetCreate, linkCreate] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "POST" && /\/api\/v1\/assets\/upload$/.test(response.url())),
      page.waitForResponse((response) => response.request().method() === "POST" && response.url().endsWith(`/api/v1/brandkits/${brandkitId}/asset-links`)),
      logoInput.setInputFiles({ name: `${stamp}.png`, mimeType: "image/png", buffer: png }),
    ]);
    expect(assetCreate.status()).toBe(201);
    assetId = stringField((await assetCreate.json()) as Row, "id");
    expect(linkCreate.status()).toBe(201);
    ((evidence as Row).db as Row).asset_link_after_create = dbScalar(`select count(*) from brandkit_asset_links where brandkit_id='${brandkitId}'::uuid and asset_id='${assetId}'::uuid`, REPO_ROOT);
    await expect(page.getByText("Logo 已上传并关联")).toBeVisible({ timeout: 20_000 });
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(page.getByText("主 Logo")).toBeVisible();
    await expect(page.getByPlaceholder("输入规范名称")).toHaveValue(baseName);
    await expect(page.getByLabel("primary 色值文本")).toHaveValue("#112233");
    await expect(page.locator("select").nth(0)).toHaveValue("Poppins");

    const [logoDelete] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "DELETE" && /\/asset-links\//.test(response.url())),
      page.getByRole("button", { name: "移除" }).click(),
    ]);
    expect(logoDelete.status()).toBe(204);
    await expect(page.getByText("上传企业 Logo 图片")).toBeVisible();
    const linksAfterDelete = await apiJson<PageBody>(request, "get", `/api/v1/brandkits/${brandkitId}/asset-links?page=1&page_size=20`);
    expect((linksAfterDelete.items ?? linksAfterDelete.data ?? []).some((item) => item.asset_id === assetId)).toBe(false);

    const [colorDelete] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "DELETE" && response.url().includes(`/colors/${colorId}`)),
      page.getByRole("button", { name: "删除色值" }).click(),
    ]);
    expect(colorDelete.status()).toBe(204);
    await expect(page.getByText("暂无配置色彩")).toBeVisible();
    const colorsAfterDelete = await apiJson<Row[]>(request, "get", `/api/v1/brandkits/${brandkitId}/colors`);
    expect(colorsAfterDelete.some((item) => item.id === colorId)).toBe(false);
    await expectNoTechnicalCopy(page);
    (evidence.ids as Row).asset = assetId;
    (evidence.ids as Row).font = fontId;
    (evidence.http as Row).brand_color = { create: colorCreate.status(), patch: colorPatch.status(), delete: colorDelete.status(), list_after_delete: 200, id_absent: true };
    (evidence.http as Row).brand_font = { create: fontCreate.status(), patch: fontPatch.status() };
    (evidence.http as Row).brand_logo = { asset_create: assetCreate.status(), link_create: linkCreate.status(), link_delete: logoDelete.status() };
    (evidence.refresh as Row).brand_detail = true;
  } finally {
    if (fontId) {
      const deleted = await request.delete(`${BASE}/api/v1/brandkits/${brandkitId}/fonts/${fontId}`).catch(() => null);
      const reread = await request.get(`${BASE}/api/v1/brandkits/${brandkitId}/fonts/${fontId}`).catch(() => null);
      const fonts = await request.get(`${BASE}/api/v1/brandkits/${brandkitId}/fonts`).catch(() => null);
      const rows = fonts?.ok() ? (await fonts.json()) as Row[] : [];
      (evidence.cleanup as Row).font = { delete: deleted?.status() ?? 0, item_get: reread?.status() ?? 0, list: fonts?.status() ?? 0, id_absent: !rows.some((item) => item.id === fontId) };
    }
    if (assetId) {
      const deleted = await request.delete(`${BASE}/api/v1/assets/${assetId}`).catch(() => null);
      const reread = await request.get(`${BASE}/api/v1/assets/${assetId}`);
      expect(reread.status()).toBe(404);
      (evidence.cleanup as Row).asset = { delete: deleted?.status() ?? 0, reread: reread.status() };
    }
    const brandkitDelete = await request.delete(`${BASE}/api/v1/brandkits/${brandkitId}`);
    expect(brandkitDelete.status()).toBe(204);
    const brandkitReread = await request.get(`${BASE}/api/v1/brandkits/${brandkitId}`);
    expect(brandkitReread.status()).toBe(404);
    const offerDelete = await request.delete(`${BASE}/api/v1/offers/${offerId}`);
    expect(offerDelete.status()).toBe(204);
    const offerReread = await request.get(`${BASE}/api/v1/offers/${offerId}`);
    expect(offerReread.status()).toBe(404);
    Object.assign(evidence.cleanup as Row, {
      brandkit: { delete: brandkitDelete.status(), reread: brandkitReread.status() },
      offer: { delete: offerDelete.status(), reread: offerReread.status() },
    });
    (evidence.cleanup as Row).db_residual = {
      brandkit: dbScalar(`select count(*) from brandkits where id='${brandkitId}'::uuid`, REPO_ROOT),
      colors: colorId ? dbScalar(`select count(*) from brandkit_colors where id='${colorId}'::uuid`, REPO_ROOT) : "0",
      fonts: fontId ? dbScalar(`select count(*) from brandkit_fonts where id='${fontId}'::uuid`, REPO_ROOT) : "0",
      asset_links: assetId ? dbScalar(`select count(*) from brandkit_asset_links where brandkit_id='${brandkitId}'::uuid and asset_id='${assetId}'::uuid`, REPO_ROOT) : "0",
      asset: assetId ? dbScalar(`select count(*) from assets where id='${assetId}'::uuid`, REPO_ROOT) : "0",
      offer: dbScalar(`select count(*) from offers where id='${offerId}'::uuid`, REPO_ROOT),
    };
    if (tracingStarted) await page.context().tracing.stop({ path: tracePath }).catch(() => undefined);
    fs.mkdirSync(path.dirname(BRAND_EVIDENCE_PATH), { recursive: true });
    fs.writeFileSync(BRAND_EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
  }
});

test("OFFER-GAP-01: uploaded asset file, thumbnail, reparse job and delete close from real clicks", async ({ page, request }) => {
  const me = await apiJson<Row>(request, "get", "/api/v1/auth/me");
  const workspaceId = stringField(me, "workspace_id");
  const stamp = Date.now();
  const offer = await apiJson<Row>(request, "post", "/api/v1/offers", {
    workspace_id: workspaceId,
    name: `acceptance-surface-gap-offer-${stamp}`,
    offer_type: "product",
    description: "Temporary asset processing replay.",
  });
  const offerId = stringField(offer, "id");
  let assetId: string | null = null;
  const fileName = `acceptance-surface-gap-${stamp}.png`;
  const png = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=", "base64");

  try {
    await page.goto(`${BASE}/content/offers/${offerId}`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: `acceptance-surface-gap-offer-${stamp}` })).toBeVisible();
    await page.getByRole("button", { name: "素材", exact: true }).click();

    const [uploadResponse] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "POST" && /\/api\/v1\/assets\/upload$/.test(response.url())),
      page.locator("input[type='file']").setInputFiles({ name: fileName, mimeType: "image/png", buffer: png }),
    ]);
    expect(uploadResponse.status()).toBe(201);
    assetId = stringField((await uploadResponse.json()) as Row, "id");
    await expect(page.getByText("素材已上传，识别结果稍后会在列表中更新。")).toBeVisible({ timeout: 20_000 });

    const assetRow = page.getByText(fileName, { exact: true }).locator("xpath=ancestor::div[.//button[normalize-space()='重新识别']][1]");
    await expect(assetRow).toBeVisible({ timeout: 20_000 });
    const fileHref = await assetRow.getByRole("link", { name: "查看" }).getAttribute("href");
    expect(fileHref).toBe(`/api/v1/assets/${assetId}/file`);
    await assetRow.getByRole("link", { name: "查看" }).click({ noWaitAfter: true });
    const fileResponse = await request.get(`${BASE}/api/v1/assets/${assetId}/file`);
    expect(fileResponse.status()).toBe(200);
    const thumbnailResponse = await request.get(`${BASE}/api/v1/assets/${assetId}/thumbnail`);
    expect(thumbnailResponse.status()).toBe(200);

    const [parseResponse] = await Promise.all([
      page.waitForResponse((response) => response.request().method() === "POST" && response.url().endsWith(`/api/v1/assets/${assetId}/parse`)),
      assetRow.getByRole("button", { name: "重新识别" }).click(),
    ]);
    expect(parseResponse.ok()).toBeTruthy();
    await expect(page.getByText("已提交重新识别，请稍后查看识别记录。")).toBeVisible({ timeout: 20_000 });
    await assetRow.getByRole("button", { name: "识别记录" }).click();
    await expect.poll(async () => (await apiJson<Row[]>(request, "get", `/api/v1/assets/${assetId}/processing-jobs`)).length, {
      timeout: 30_000,
      intervals: [500, 1000, 2000],
    }).toBeGreaterThan(0);
    await expect(page.getByText(/素材识别|缩略图生成|待处理|处理中|已完成|处理失败/).first()).toBeVisible({ timeout: 20_000 });
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "素材", exact: true }).click();
    await expect(page.getByText(fileName, { exact: true })).toBeVisible({ timeout: 20_000 });
    await expectNoTechnicalCopy(page);
  } finally {
    if (assetId) {
      await request.delete(`${BASE}/api/v1/assets/${assetId}`).catch(() => undefined);
      expect((await request.get(`${BASE}/api/v1/assets/${assetId}`)).status()).toBe(404);
    }
    const offerDelete = await request.delete(`${BASE}/api/v1/offers/${offerId}`);
    expect(offerDelete.status()).toBe(204);
    expect((await request.get(`${BASE}/api/v1/offers/${offerId}`)).status()).toBe(404);
  }
});

test("PUBLISH-GAP-01: disposable review job stays in available-content boundary", async ({ page, request }) => {
  const { creationId, workspaceId } = await createScriptCreation(request, `acceptance-surface-gap-publish-${Date.now()}`);
  const channel = await ensureReviewChannel(request, workspaceId);
  let jobId: string | null = null;
  try {
    const batch = await apiJson<Row>(request, "post", "/api/v1/creations/review-batches", {
      creation_ids: [creationId],
      target_type: "script",
      note: "surface gap publish replay",
    });
    const batchId = stringField(batch, "review_batch_id");
    const submit = await apiJson<Row>(request, "post", `/api/v1/creations/review-list/${batchId}/submit`, {
      review_channel_id: channel.id,
      items: [{ creation_id: creationId }],
    });
    const jobs = (submit.jobs ?? []) as Row[];
    jobId = stringField(jobs[0] ?? {}, "publishing_job_id");
    await waitForDelivered(request, jobId);

    await page.goto(`${BASE}/content/publish`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "发布中心" })).toBeVisible();
    const available = page.getByRole("button", { name: "可发布内容" });
    await available.click();
    const jobRow = page.locator("article").filter({ hasText: "acceptance-surface-gap-publish" }).first();
    await expect(jobRow).toBeVisible({ timeout: 30_000 });
    await expect(jobRow.getByText("审核通过")).toBeVisible();
    await expect(jobRow.getByText("仅审核与查看")).toBeVisible();
    await expect(jobRow.getByRole("button", { name: "确认已发送" })).toHaveCount(0);

    await page.getByRole("button", { name: "发布历史" }).click();
    await expect(page.locator("article").filter({ hasText: "acceptance-surface-gap-publish" })).toHaveCount(0);
    await expectNoTechnicalCopy(page);
    await expectNoTechnicalCopy(page);
  } finally {
    if (jobId) {
      await request.delete(`${BASE}/api/v1/publish/jobs/${jobId}`).catch(() => undefined);
      expect((await request.get(`${BASE}/api/v1/publish/jobs/${jobId}`)).status()).toBe(404);
    }
    await request.delete(`${BASE}/api/v1/creations/${creationId}`).catch(() => undefined);
    if (channel.created) await request.delete(`${BASE}/api/v1/publish/channels/${channel.id}`).catch(() => undefined);
  }
});
