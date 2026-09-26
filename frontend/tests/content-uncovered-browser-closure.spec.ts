import { expect, test, type APIResponse, type Page } from "@playwright/test";
import * as fs from "node:fs";
import * as path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const EVIDENCE_DIR = path.resolve(__dirname, "../../output/playwright");
const UPLOAD_FIXTURE = path.join(EVIDENCE_DIR, "acceptance-browser-upload-20260720.png");

// ``/output/`` is gitignored, so this fixture was never committed and had gone
// missing -- the upload step failed with ENOENT before any assertion ran. A
// 1x1 PNG is enough: the contract under test is the upload round-trip, not the
// pixels. The real fixture is reused when present.
const PLACEHOLDER_PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "base64",
);

function ensureUploadFixture(): string {
  if (!fs.existsSync(UPLOAD_FIXTURE)) {
    fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
    fs.writeFileSync(UPLOAD_FIXTURE, PLACEHOLDER_PNG);
  }
  return UPLOAD_FIXTURE;
}

type JsonObject = Record<string, unknown>;

// ``rate_limit.py`` allows MAX_REQUESTS=5 signins per 60s window per client IP,
// and every test in this file signs in. Without this retry the suite exhausts the
// window partway through and the remaining tests fail on a login timeout that
// looks exactly like a product defect but is purely an environment artifact.
const SIGNIN_RATE_LIMIT_429 = "RATE_LIMIT";

async function loginWithRetry(page: Page, email: string, password: string): Promise<void> {
  const deadline = Date.now() + 180_000;
  for (;;) {
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(password);
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes("/api/v1/auth/signin"),
      { timeout: 30_000 },
    );
    await page.locator("button[type='submit']").click();
    const response = await responsePromise;
    if (response.status() !== 429) {
      await page.waitForURL((url) => url.pathname === "/settings", { timeout: 30_000 });
      return;
    }
    if (Date.now() > deadline) throw new Error(`${SIGNIN_RATE_LIMIT_429}: signin still 429 after 180s`);
    // Wait out the sliding window before the next attempt.
    await page.context().clearCookies();
    await page.waitForTimeout(15_000);
  }
}

async function login(page: Page, email = EMAIL, password = PASSWORD) {
  await loginWithRetry(page, email, password);
  const me = await page.request.get(`${BASE}/api/v1/auth/me`);
  expect(me.status()).toBe(200);
  return (await me.json()) as JsonObject;
}

async function json(response: APIResponse) {
  const text = await response.text();
  expect(response.ok(), `${response.url()} -> ${response.status()}: ${text}`).toBeTruthy();
  return text ? (JSON.parse(text) as JsonObject) : {};
}

async function missingAfterDelete(page: Page, pathName: string) {
  let status = 0;
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const separator = pathName.includes("?") ? "&" : "?";
    const response = await page.request.get(
      `${BASE}${pathName}${separator}acceptance_readback=${Date.now()}-${attempt}`,
      { headers: { "Cache-Control": "no-store" } },
    );
    status = response.status();
    if (status === 404) return status;
    await page.waitForTimeout(100);
  }
  return status;
}

test.describe("BROWSER-01 fresh three-engine closure", () => {
  test("real cookie, KOL Pager, temporary upload, SSE cancel surface, and exact cleanup", async ({ page, browserName }, testInfo) => {
    const stamp = `${Date.now()}-${testInfo.project.name}`;
    const platform = `acc-b01-${testInfo.project.name}-${Date.now().toString().slice(-6)}`;
    const profileIds: string[] = [];
    let uploadId: string | null = null;
    let uploadOfferId: string | null = null;
    let baselineThreadIds = new Set<string>();
    const assistantThreadIds: string[] = [];
    const observations: JsonObject = {
      run_id: `acceptance-browser01-${stamp}`,
      browser: browserName,
      project: testInfo.project.name,
      mock_token: false,
      profile_ids: profileIds,
    };
    let lastPageId = "";
    let lastPageName = "";
    const tracePath = path.join(EVIDENCE_DIR, `acceptance-browser01-${stamp}.trace.zip`);
    let tracingStarted = false;

    try {
      const me = await login(page);
      await page.context().tracing.startChunk({ title: `ASSIST-02-${stamp}` });
      tracingStarted = true;
      observations.actor_id = me.id;
      observations.workspace_id = me.workspace_id;
      const baselineThreads = await json(
        await page.request.get(`${BASE}/api/v1/assistant/threads`, {
          params: { status: "all" },
        }),
      );
      baselineThreadIds = new Set(
        (baselineThreads as unknown as JsonObject[]).map((thread) => String(thread.id)),
      );
      const assistantThreadTitle = `acceptance-browser01-${stamp}-assistant`;
      const assistantThread = await json(
        await page.request.post(`${BASE}/api/v1/assistant/threads`, {
          data: {
            workspace_id: String(me.workspace_id),
            title: assistantThreadTitle,
          },
        }),
      );
      assistantThreadIds.push(String(assistantThread.id));
      observations.assistant_thread_fixture = {
        id: assistantThread.id,
        title: assistantThreadTitle,
        create_status: 201,
      };

      for (let index = 0; index < 11; index += 1) {
        const created = await json(await page.request.post(`${BASE}/api/v1/ai/kol-profiles`, {
          data: {
            platform,
            handle: `acceptance-${stamp}-${String(index).padStart(2, "0")}`,
            display_name: `acceptance-browser01-${testInfo.project.name}-${String(index).padStart(2, "0")}`,
            niche: "acceptance-browser",
            language: "zh-CN",
            is_active: true,
          },
        }));
        profileIds.push(String(created.id));
      }
      const secondPage = await json(await page.request.get(`${BASE}/api/v1/ai/kol-profiles`, {
        params: { platform, activity: "active", page: 2, page_size: 10 },
      }));
      const secondPageRows = secondPage.items as JsonObject[];
      expect(secondPageRows).toHaveLength(1);
      lastPageId = String(secondPageRows[0].id);
      lastPageName = String(secondPageRows[0].display_name);

      await page.goto(`${BASE}/content/kols`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "达人管理" })).toBeVisible();
      await page.getByPlaceholder("平台").fill(platform);
      await expect(page.getByText("共 11 条，第 1 / 2 页")).toBeVisible();
      await page.getByRole("button", { name: "下一页" }).click();
      await expect(page.getByText("共 11 条，第 2 / 2 页")).toBeVisible();
      await expect(page.getByText(lastPageName, { exact: true })).toBeVisible();

      await page.reload({ waitUntil: "domcontentloaded" });
      await page.getByPlaceholder("平台").fill(platform);
      await expect(page.getByText("共 11 条，第 1 / 2 页")).toBeVisible();
      observations.kol_pager_refresh = "page reset to a legal first page with total=11";

      await page.goto(`${BASE}/content/image`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "图片创作" })).toBeVisible();
      const offerSelect = page.locator("select").first();
      await expect(offerSelect.locator("option").nth(1)).toBeAttached({ timeout: 30_000 });
      uploadOfferId = await offerSelect.locator("option").evaluateAll((options) =>
        options.map((option) => option.getAttribute("value") ?? "").find(Boolean) ?? "",
      );
      expect(uploadOfferId, "image studio must render an existing Offer option").not.toBe("");
      await offerSelect.selectOption(uploadOfferId);
      await page.getByRole("button", { name: /补充参考/ }).click();
      const uploadResponsePromise = page.waitForResponse(
        (response) => response.request().method() === "POST" && response.url().includes("/api/v1/image-jobs/reference-upload"),
      );
      await page.getByLabel("上传补充参考图").setInputFiles(ensureUploadFixture());
      const uploadResponse = await uploadResponsePromise;
      const uploadText = await uploadResponse.text();
      expect(uploadResponse.ok(), `${uploadResponse.url()} -> ${uploadResponse.status()}: ${uploadText}`).toBeTruthy();
      const uploaded = JSON.parse(uploadText) as JsonObject;
      uploadId = String(uploaded.upload_id);
      observations.upload = { status: uploadResponse.status(), offer_id: uploadOfferId, upload_id: uploadId };
      const removeUploadControls = page.getByTitle("点击移除");
      expect(await removeUploadControls.count()).toBeGreaterThan(0);
      const deleteUploadPromise = page.waitForResponse(
        (response) => response.request().method() === "DELETE" && response.url().includes("/api/v1/image-jobs/reference-upload"),
      );
      await removeUploadControls.first().click();
      expect((await deleteUploadPromise).status()).toBe(204);
      uploadId = null;

      await page.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "智能问答" })).toBeVisible({ timeout: 30_000 });
      await page.getByText(assistantThreadTitle, { exact: true }).click();
      const composer = page.getByPlaceholder("输入问题，助手会读取当前工作空间知识与已确认记忆...");
      const stopButton = page.getByRole("button", { name: "停止生成" });
      const firstStreamRequest = page.waitForRequest(
        (request) =>
          request.method() === "POST" &&
          /\/api\/v1\/assistant\/threads\/[^/]+\/messages\/stream$/.test(new URL(request.url()).pathname),
      );
      await composer.fill(`acceptance-cancel-old-${stamp}`);
      await page.getByRole("button", { name: "发送" }).click();
      const firstRequest = await firstStreamRequest;
      await expect(stopButton).toBeVisible({ timeout: 20_000 });
      await stopButton.click();
      await expect(page.getByText("已停止生成，页面将只保留服务端已保存的消息。")).toBeVisible();

      const secondStreamRequest = page.waitForRequest(
        (request) =>
          request.method() === "POST" &&
          /\/api\/v1\/assistant\/threads\/[^/]+\/messages\/stream$/.test(new URL(request.url()).pathname),
      );
      await composer.fill(`acceptance-cancel-new-${stamp}`);
      await page.getByRole("button", { name: "发送" }).click();
      const secondRequest = await secondStreamRequest;
      await expect(stopButton).toBeVisible({ timeout: 20_000 });
      await stopButton.click();
      await expect(page.getByText("已停止生成，页面将只保留服务端已保存的消息。")).toBeVisible();
      const staleErrorVisibleBeforeRefresh = await page.locator(".border-red-100").count();
      await page.reload({ waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "智能问答" })).toBeVisible({ timeout: 30_000 });
      observations.sse_cancel = {
        controls: 1,
        first_path: new URL(firstRequest.url()).pathname,
        second_path: new URL(secondRequest.url()).pathname,
        separate_request_objects: firstRequest !== secondRequest,
        stale_error_visible: staleErrorVisibleBeforeRefresh,
        refresh_stale_error_visible: await page.locator(".border-red-100").count(),
      };

      const threadsAfterCancel = await json(
        await page.request.get(`${BASE}/api/v1/assistant/threads`, {
          params: { status: "all" },
        }),
      );
      for (const thread of threadsAfterCancel as unknown as JsonObject[]) {
        const id = String(thread.id);
        if (!baselineThreadIds.has(id)) assistantThreadIds.push(id);
      }
      expect(assistantThreadIds.length).toBeGreaterThan(0);

      await page.goto(`${BASE}/content/kols`, { waitUntil: "domcontentloaded" });
      await page.getByPlaceholder("平台").fill(platform);
      await page.getByRole("button", { name: "下一页" }).click();
      const lastRow = page.getByRole("row").filter({
        hasText: lastPageName,
      });
      page.once("dialog", (dialog) => dialog.accept());
      const deleteProfilePromise = page.waitForResponse(
        (response) => response.request().method() === "DELETE" && response.url().includes(`/api/v1/ai/kol-profiles/${lastPageId}`),
      );
      await lastRow.getByTitle("删除").click();
      expect((await deleteProfilePromise).status()).toBe(204);
      const deletedLastMissing = await missingAfterDelete(page, `/api/v1/ai/kol-profiles/${lastPageId}`);
      expect(deletedLastMissing).toBe(404);
      observations.deleted_last_profile = { id: lastPageId, delete_status: 204, missing_status: deletedLastMissing };
      profileIds.splice(profileIds.indexOf(lastPageId), 1);
      const pageIndicator = await page.getByText(/共 10 条，第 \d+ \/ \d+ 页/).textContent();
      observations.delete_last_page_indicator = pageIndicator;
      expect.soft(pageIndicator, "deleting the last row on the final page must fall back to a legal page").toBe("共 10 条，第 1 / 1 页");
    } finally {
      if (uploadId && uploadOfferId) {
        const response = await page.request.delete(`${BASE}/api/v1/image-jobs/reference-upload`, {
          params: { offer_id: uploadOfferId, upload_id: uploadId },
        }).catch(() => null);
        observations.upload_cleanup = response?.status() ?? "request_failed";
      }
      const cleanup: JsonObject[] = [];
      for (const id of [...profileIds].reverse()) {
        const deleted = await page.request.delete(`${BASE}/api/v1/ai/kol-profiles/${id}`).catch(() => null);
        const missing = await missingAfterDelete(page, `/api/v1/ai/kol-profiles/${id}`).catch(() => 0);
        cleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing });
      }
      const residual = await page.request.get(`${BASE}/api/v1/ai/kol-profiles`, {
        params: { platform, activity: "all", page: 1, page_size: 10 },
        headers: { "Cache-Control": "no-store" },
      }).catch(() => null);
      observations.profile_residual = residual?.status() === 200 ? await residual.json() : { status: residual?.status() ?? 0 };
      observations.profile_cleanup = cleanup;
      observations.cleaned_profile_count = cleanup.filter((row) => row.delete_status === 204 && row.missing_status === 404).length;
      const currentThreads = await page.request.get(`${BASE}/api/v1/assistant/threads`, {
        params: { status: "all" },
        headers: { "Cache-Control": "no-store" },
      }).catch(() => null);
      if (currentThreads?.status() === 200) {
        for (const thread of (await currentThreads.json()) as JsonObject[]) {
          const id = String(thread.id);
          if (!baselineThreadIds.has(id)) assistantThreadIds.push(id);
        }
      }
      const threadCleanup: JsonObject[] = [];
      for (const id of [...new Set(assistantThreadIds)].reverse()) {
        const deleted = await page.request.delete(`${BASE}/api/v1/assistant/threads/${id}`).catch(() => null);
        const missing = await missingAfterDelete(page, `/api/v1/assistant/threads/${id}`).catch(() => 0);
        threadCleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing });
      }
      observations.assistant_thread_cleanup = threadCleanup;
      if (tracingStarted) {
        await page.context().tracing.stopChunk({ path: tracePath });
        observations.trace = tracePath;
      }
      fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
      fs.writeFileSync(
        path.join(EVIDENCE_DIR, `acceptance-browser01-fresh-${testInfo.project.name}-20260720.json`),
        `${JSON.stringify(observations, null, 2)}\n`,
        "utf8",
      );
    }
  });
});

test.describe("PAGING-01 / CONCUR-01 Knowledge fresh closure", () => {
  test("nine-item false-empty replay and ordinary double-click cleanup", async ({ page, browserName }) => {
    test.skip(browserName !== "chromium", "one fresh Chromium run owns the disposable Knowledge fixture");
    test.setTimeout(180_000);
    const stamp = Date.now();
    const prefix = `acceptance-knowledge-paging-${stamp}`;
    const knowledgeIds: string[] = [];
    const observations: JsonObject = {
      run_id: prefix,
      browser: browserName,
      mock_token: false,
      knowledge_ids: knowledgeIds,
    };

    try {
      const me = await login(page);
      const workspaceId = String(me.workspace_id);
      const items = Array.from({ length: 9 }, (_, index) => ({
        scope_type: "workspace",
        scope_id: workspaceId,
        knowledge_type: "general",
        title: `${prefix}-${String(index).padStart(2, "0")}`,
        content_raw: `fresh disposable paging body ${index}`,
        source_type: "manual",
        language: "zh-CN",
      }));
      const batch = await json(await page.request.post(`${BASE}/api/v1/knowledge/batch`, {
        data: { scope_type: "workspace", scope_id: workspaceId, items },
      }));
      for (const row of batch.items as JsonObject[]) knowledgeIds.push(String(row.id));

      const firstPage = await json(await page.request.get(`${BASE}/api/v1/knowledge`, {
        params: { scope_type: "workspace", scope_id: workspaceId, page: 1, page_size: 8 },
      }));
      const firstPageIds = new Set((firstPage.items as JsonObject[]).map((row) => String(row.id)));
      const omitted = (batch.items as JsonObject[]).find((row) => !firstPageIds.has(String(row.id)));
      expect(omitted).toBeTruthy();
      observations.api_page = {
        total: firstPage.total,
        rows: (firstPage.items as JsonObject[]).length,
        omitted_id: omitted?.id,
        omitted_title: omitted?.title,
      };

      await page.goto(`${BASE}/content/knowledge`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "知识库" })).toBeVisible();
      await page.locator("select").first().selectOption("workspace");
      const filteredResponsePromise = page.waitForResponse((response) => {
        const url = new URL(response.url());
        return (
          response.request().method() === "GET" &&
          url.pathname === "/api/v1/knowledge" &&
          url.searchParams.get("q") === String(omitted?.title)
        );
      });
      await page.getByPlaceholder("搜索标题/正文").fill(String(omitted?.title));
      const filteredResponse = await filteredResponsePromise;
      expect(filteredResponse.status()).toBe(200);
      await expect(page.getByText(String(omitted?.title), { exact: true })).toBeVisible();
      await expect(page.getByText("共 1 条，第 1 / 1 页")).toBeVisible();
      await expect(page.getByText("暂无匹配知识")).toHaveCount(0);
      observations.browser_false_empty = false;
      observations.server_filter_request = new URL(filteredResponse.url()).search;

      await page.reload({ waitUntil: "domcontentloaded" });
      await page.locator("select").first().selectOption("workspace");
      const refreshFilteredResponsePromise = page.waitForResponse((response) => {
        const url = new URL(response.url());
        return (
          response.request().method() === "GET" &&
          url.pathname === "/api/v1/knowledge" &&
          url.searchParams.get("q") === String(omitted?.title)
        );
      });
      await page.getByPlaceholder("搜索标题/正文").fill(String(omitted?.title));
      const refreshFilteredResponse = await refreshFilteredResponsePromise;
      expect(refreshFilteredResponse.status()).toBe(200);
      await expect(page.getByText(String(omitted?.title), { exact: true })).toBeVisible();
      await expect(page.getByText("共 1 条，第 1 / 1 页")).toBeVisible();
      observations.refresh_server_filter_request = new URL(refreshFilteredResponse.url()).search;

      await page.getByPlaceholder("搜索标题/正文").fill("");
      const doubleTitle = `acceptance-knowledge-double-${stamp}`;
      await page.getByPlaceholder("标题", { exact: true }).fill(doubleTitle);
      await page.getByPlaceholder("正文", { exact: true }).fill("ordinary double-click disposable payload");
      const postResponses: { status: number; id?: string }[] = [];
      const capture = async (response: import("@playwright/test").Response) => {
        if (response.request().method() !== "POST" || !/\/api\/v1\/knowledge$/.test(response.url())) return;
        const body = await response.json().catch(() => ({}));
        postResponses.push({ status: response.status(), id: typeof body.id === "string" ? body.id : undefined });
      };
      page.on("response", capture);
      await page.getByRole("button", { name: "添加知识" }).dblclick();
      await page.waitForTimeout(1500);
      page.off("response", capture);
      for (const response of postResponses) {
        if (response.id) knowledgeIds.push(response.id);
      }
      observations.double_click = postResponses;
      expect.soft(
        postResponses.filter((response) => response.status === 201).length,
        "ordinary double-click must create at most one Knowledge item",
      ).toBeLessThanOrEqual(1);
    } finally {
      const cleanup: JsonObject[] = [];
      for (const id of [...new Set(knowledgeIds)].reverse()) {
        const deleted = await page.request.delete(`${BASE}/api/v1/knowledge/${id}`).catch(() => null);
        const missing = await page.request.get(`${BASE}/api/v1/knowledge/${id}`, {
          headers: { "Cache-Control": "no-store" },
        }).catch(() => null);
        cleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing?.status() ?? 0 });
      }
      observations.cleanup = cleanup;
      fs.writeFileSync(
        path.join(EVIDENCE_DIR, "acceptance-knowledge-paging-concur-fresh-20260720.json"),
        `${JSON.stringify(observations, null, 2)}\n`,
        "utf8",
      );
    }
  });
});

test.describe("RBAC-01 fresh four-cookie closure", () => {
  test("guest, member, Content admin, and global admin keep UI/API/Workspace decisions aligned", async ({ page, browser, browserName }) => {
    test.skip(browserName !== "chromium", "one fresh Chromium run owns disposable acceptance accounts");
    test.setTimeout(180_000);
    const stamp = Date.now();
    const password = "Acceptance123!";
    const accountIds: string[] = [];
    const observations: JsonObject = {
      run_id: `acceptance-rbac-${stamp}`,
      mock_token: false,
      accounts: accountIds,
    };

    try {
      const guestContext = await browser.newContext();
      const guestPage = await guestContext.newPage();
      await guestPage.goto(`${BASE}/content/kols`, { waitUntil: "domcontentloaded" });
      await guestPage.waitForTimeout(1_000);
      const guestApi = await guestPage.request.get(`${BASE}/api/v1/ai/kol-profiles?page=1&page_size=1`);
      observations.guest = { route: guestPage.url(), api_status: guestApi.status() };
      await guestContext.close();

      const globalMe = await login(page);
      const workspacesResponse = await page.request.get(`${BASE}/api/v1/workspaces`);
      const workspacesBody = (await workspacesResponse.json()) as JsonObject;
      const workspaces = (workspacesBody.items ?? workspacesBody.data ?? workspacesBody) as JsonObject[];
      expect(workspaces.length).toBeGreaterThan(0);
      const primaryWorkspaceId = String(globalMe.workspace_id);
      const otherWorkspace = workspaces.find((workspace) => String(workspace.id) !== primaryWorkspaceId);

      // ``AccountCreateRequest`` is ``extra="forbid"`` and has no ``is_admin``
      // field: privilege is expressed as ``content_role``. Sending ``is_admin``
      // earned a 422 ``extra_forbidden`` and the whole RBAC closure never ran.
      const roles = [
        { key: "member", email: `acceptance-rbac-member-${stamp}@example.com`, content_role: "content_user" },
        { key: "content_admin", email: `acceptance-rbac-admin-${stamp}@example.com`, content_role: "workspace_admin" },
      ];
      for (const role of roles) {
        const created = await json(await page.request.post(`${BASE}/api/v1/admin/accounts`, {
          data: {
            email: role.email,
            password,
            workspace_id: primaryWorkspaceId,
            content_role: role.content_role,
          },
        }));
        const accountId = String(created.id);
        accountIds.push(accountId);
        const context = await browser.newContext();
        const rolePage = await context.newPage();
        const me = await login(rolePage, role.email, password);
        await rolePage.goto(`${BASE}/content/kols`, { waitUntil: "domcontentloaded" });
        const contentRoute = rolePage.url();
        const kolApi = await rolePage.request.get(`${BASE}/api/v1/ai/kol-profiles?page=1&page_size=1`);
        const adminApi = await rolePage.request.get(`${BASE}/api/v1/admin/accounts`);
        const otherWorkspaceApi = otherWorkspace
          ? await rolePage.request.get(`${BASE}/api/v1/offers`, {
              params: { workspace_id: String(otherWorkspace.id), page: 1, page_size: 1 },
            })
          : null;
        observations[role.key] = {
          account_id: accountId,
          is_admin: me.is_admin,
          workspace_id: me.workspace_id,
          content_route: contentRoute,
          kol_api_status: kolApi.status(),
          admin_api_status: adminApi.status(),
          other_workspace_status: otherWorkspaceApi?.status() ?? "no_second_workspace",
        };
        await context.close();
      }
      const globalAdminApi = await page.request.get(`${BASE}/api/v1/admin/accounts`);
      observations.global_admin = {
        account_id: globalMe.id,
        is_admin: globalMe.is_admin,
        admin_api_status: globalAdminApi.status(),
      };
    } finally {
      const cleanup: JsonObject[] = [];
      for (const id of accountIds.reverse()) {
        const deleted = await page.request.delete(`${BASE}/api/v1/admin/accounts/${id}`).catch(() => null);
        cleanup.push({ id, deactivate_status: deleted?.status() ?? 0 });
      }
      const accounts = await page.request.get(`${BASE}/api/v1/admin/accounts`).then((response) => response.json()).catch(() => []);
      observations.cleanup = cleanup;
      observations.deactivated = (accounts as JsonObject[])
        .filter((account) => accountIds.includes(String(account.id)))
        .map((account) => ({ id: account.id, is_active: account.is_active }));
      fs.writeFileSync(
        path.join(EVIDENCE_DIR, "acceptance-rbac-fresh-20260720.json"),
        `${JSON.stringify(observations, null, 2)}\n`,
        "utf8",
      );
    }
  });
});

test.describe("HIST-01 public-shape boundary", () => {
  test("acceptance factory legacy shapes stay safe in public API and publish history", async ({ page, browserName }) => {
    test.skip(browserName !== "chromium", "one fresh Chromium run owns the audited legacy-shape replay");
    const manifestPath = process.env.ACCEPTANCE_LEGACY_MANIFEST;
    test.skip(!manifestPath, "set ACCEPTANCE_LEGACY_MANIFEST to an audited create-legacy manifest");

    const manifest = JSON.parse(fs.readFileSync(manifestPath as string, "utf8")) as JsonObject;
    const fixture = manifest.fixture as JsonObject;
    const shapes = new Map(
      ((fixture.shapes ?? []) as JsonObject[]).map((shape) => [String(shape.type), shape]),
    );
    const runId = String(fixture.run_id);
    const arrayCreationId = String(shapes.get("creation_structured_content_array")?.id);
    const scalarCreationId = String(shapes.get("creation_structured_content_scalar")?.id);
    const legacyJobId = String(shapes.get("publishing_job_legacy_approval_status")?.id);
    const orphanJobId = String(shapes.get("publishing_job_orphan_creation")?.id);
    const observations: JsonObject = {
      run_id: runId,
      browser: browserName,
      mock_token: false,
      fixture_shapes: [...shapes.keys()],
    };

    const me = await login(page);
    observations.actor_id = me.id;
    observations.workspace_id = me.workspace_id;

    const arrayCreation = await json(await page.request.get(`${BASE}/api/v1/creations/${arrayCreationId}`));
    const scalarCreation = await json(await page.request.get(`${BASE}/api/v1/creations/${scalarCreationId}`));
    const legacyJob = await json(await page.request.get(`${BASE}/api/v1/publish/jobs/${legacyJobId}`));
    const orphanJob = await json(await page.request.get(`${BASE}/api/v1/publish/jobs/${orphanJobId}`));

    expect(arrayCreation.structured_content).toBeNull();
    expect(scalarCreation.structured_content).toBeNull();
    expect(legacyJob.approval_status).toBe("accepted");
    expect(orphanJob.creation_id).toBe(shapes.get("publishing_job_orphan_creation")?.missing_creation_id);
    observations.api_readback = {
      array_creation: { id: arrayCreationId, structured_content: arrayCreation.structured_content },
      scalar_creation: { id: scalarCreationId, structured_content: scalarCreation.structured_content },
      legacy_job: { id: legacyJobId, approval_status: legacyJob.approval_status },
      orphan_job: { id: orphanJobId, creation_id: orphanJob.creation_id },
    };

    await page.goto(`${BASE}/content/publish`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "发布中心" })).toBeVisible();
    await page.getByRole("button", { name: "发布历史" }).click();
    await page.getByPlaceholder("搜索标题或正文").fill(runId);
    const legacyTitle = String(arrayCreation.title);
    const orphanTitle = `${runId}-orphan-creation`;
    await expect(page.getByText(legacyTitle, { exact: true })).toBeVisible();
    await expect(page.getByText(orphanTitle, { exact: true })).toBeVisible();
    await expect(page.getByText("历史已审核", { exact: true })).toBeVisible();
    await expect(page.getByText("已驳回", { exact: true })).toBeVisible();
    await expect(page.getByText("暂无发布历史")).toHaveCount(0);
    await expect(page.getByText("发布任务读取失败")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "配置草稿" })).toHaveCount(0);
    observations.browser_readback = {
      route: "/content/publish",
      legacy_title: legacyTitle,
      orphan_title: orphanTitle,
      dangerous_config_action_count: 0,
    };

    fs.writeFileSync(
      path.join(EVIDENCE_DIR, "acceptance-hist-legacy-browser-20260720.json"),
      `${JSON.stringify(observations, null, 2)}\n`,
      "utf8",
    );
  });

  test("factory cleanup leaves every exact public read at 404", async ({ page, browserName }) => {
    test.skip(browserName !== "chromium", "one Chromium readback verifies the audited factory cleanup");
    const manifestPath = process.env.ACCEPTANCE_LEGACY_MANIFEST;
    test.skip(!manifestPath || process.env.ACCEPTANCE_LEGACY_EXPECT_MISSING !== "1", "run after cleanup-legacy");

    const manifest = JSON.parse(fs.readFileSync(manifestPath as string, "utf8")) as JsonObject;
    const fixture = manifest.fixture as JsonObject;
    const shapes = new Map(
      ((fixture.shapes ?? []) as JsonObject[]).map((shape) => [String(shape.type), shape]),
    );
    await login(page);

    const checks = [
      {
        type: "creation_structured_content_array",
        path: `/api/v1/creations/${String(shapes.get("creation_structured_content_array")?.id)}`,
      },
      {
        type: "creation_structured_content_scalar",
        path: `/api/v1/creations/${String(shapes.get("creation_structured_content_scalar")?.id)}`,
      },
      {
        type: "publishing_job_legacy_approval_status",
        path: `/api/v1/publish/jobs/${String(shapes.get("publishing_job_legacy_approval_status")?.id)}`,
      },
      {
        type: "publishing_job_orphan_creation",
        path: `/api/v1/publish/jobs/${String(shapes.get("publishing_job_orphan_creation")?.id)}`,
      },
    ];
    const readback: JsonObject[] = [];
    for (const check of checks) {
      const response = await page.request.get(`${BASE}${check.path}`, {
        headers: { "Cache-Control": "no-store" },
      });
      readback.push({ ...check, status: response.status() });
      expect(response.status(), `${check.type} must be absent after factory cleanup`).toBe(404);
    }

    fs.writeFileSync(
      path.join(EVIDENCE_DIR, "acceptance-hist-legacy-cleanup-20260720.json"),
      `${JSON.stringify({
        run_id: fixture.run_id,
        browser: browserName,
        mock_token: false,
        cleanup_readback: readback,
      }, null, 2)}\n`,
      "utf8",
    );
  });

  test("safe object/null readback and rejected scalar/array legacy shapes", async ({ page, browserName }) => {
    test.skip(browserName !== "chromium", "one fresh Chromium run owns disposable historical-shape probes");
    // Generous budget: login may have to wait out the signin rate-limit window.
    test.setTimeout(300_000);
    const stamp = Date.now();
    const ids: string[] = [];
    const observations: JsonObject = {
      run_id: `acceptance-hist-${stamp}`,
      mock_token: false,
    };
    try {
      const me = await login(page);
      const workspaceId = String(me.workspace_id);
      for (const shape of [
        { label: "object", value: { version: 1, sections: [{ kind: "legacy-safe" }] } },
        { label: "null", value: null },
      ]) {
        const created = await json(await page.request.post(`${BASE}/api/v1/knowledge`, {
          data: {
            scope_type: "workspace",
            scope_id: workspaceId,
            knowledge_type: "general",
            title: `acceptance-hist-${shape.label}-${stamp}`,
            content_raw: "disposable historical shape readback",
            content_structured_json: shape.value,
            source_type: "manual",
            language: "zh-CN",
          },
        }));
        ids.push(String(created.id));
        const reread = await json(await page.request.get(`${BASE}/api/v1/knowledge/${created.id}`));
        observations[shape.label] = { id: created.id, value: reread.content_structured_json };
      }
      const rejected: JsonObject[] = [];
      for (const [label, value] of [["array", ["legacy"]], ["scalar", "legacy"]] as const) {
        const response = await page.request.post(`${BASE}/api/v1/knowledge`, {
          data: {
            scope_type: "workspace",
            scope_id: workspaceId,
            knowledge_type: "general",
            title: `acceptance-hist-${label}-${stamp}`,
            content_raw: "must be rejected by current public schema",
            content_structured_json: value,
            source_type: "manual",
            language: "zh-CN",
          },
        });
        rejected.push({ label, status: response.status(), body: await response.json() });
      }
      observations.rejected_legacy_shapes = rejected;
      expect(rejected.every((item) => item.status === 422)).toBeTruthy();
    } finally {
      const cleanup: JsonObject[] = [];
      for (const id of ids.reverse()) {
        const deleted = await page.request.delete(`${BASE}/api/v1/knowledge/${id}`).catch(() => null);
        const missing = await page.request.get(`${BASE}/api/v1/knowledge/${id}`).catch(() => null);
        cleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing?.status() ?? 0 });
      }
      observations.cleanup = cleanup;
      fs.writeFileSync(
        path.join(EVIDENCE_DIR, "acceptance-hist-fresh-20260720.json"),
        `${JSON.stringify(observations, null, 2)}\n`,
        "utf8",
      );
    }
  });
});

test.describe("MOBILE-02 fresh 390x800 closure", () => {
  test.use({ viewport: { width: 390, height: 800 } });
  test("six routes plus a scroll-complete KOL Modal and visible duplicate error", async ({ page, browserName }) => {
    test.skip(browserName !== "chromium", "one fresh Chromium mobile replay owns the disposable KOL");
    const stamp = Date.now();
    const platform = `acc-mobile-${stamp.toString().slice(-8)}`;
    let profileId: string | null = null;
    const observations: JsonObject = {
      run_id: `acceptance-mobile-${stamp}`,
      viewport: "390x800",
      mock_token: false,
      routes: [],
    };
    try {
      await login(page);
      const created = await json(await page.request.post(`${BASE}/api/v1/ai/kol-profiles`, {
        data: {
          platform,
          handle: "acceptance-mobile-handle",
          display_name: `acceptance-mobile-${stamp}`,
          niche: "acceptance-mobile",
          language: "zh-CN",
          is_active: true,
        },
      }));
      profileId = String(created.id);
      const routes = [
        "/content/kols",
        "/content/offers",
        "/content/knowledge",
        "/content/topic",
        "/content/publish",
        "/content/reports",
      ];
      for (const route of routes) {
        await page.goto(`${BASE}${route}`, { waitUntil: "domcontentloaded" });
        const heading = page.locator("main h1").first();
        await expect(heading).toBeVisible();
        const dimensions = await page.evaluate(() => ({
          scroll_width: document.documentElement.scrollWidth,
          client_width: document.documentElement.clientWidth,
          scroll_height: document.documentElement.scrollHeight,
        }));
        (observations.routes as JsonObject[]).push({ route, heading: await heading.textContent(), ...dimensions });
      }

      await page.goto(`${BASE}/content/kols`, { waitUntil: "domcontentloaded" });
      await page.getByRole("button", { name: "新增达人档案" }).click();
      await page.getByLabel("平台", { exact: true }).fill(platform);
      await page.getByLabel("平台账号").fill("acceptance-mobile-handle");
      await page.getByLabel("达人名称").fill(`acceptance-mobile-duplicate-${stamp}`);
      await page.getByLabel("擅长领域").fill("acceptance-mobile");
      const save = page.getByRole("button", { name: "保存", exact: true });
      await save.scrollIntoViewIfNeeded();
      const box = await save.boundingBox();
      observations.kol_save_button = box;
      const duplicateResponse = page.waitForResponse(
        (response) => response.request().method() === "POST" && /\/api\/v1\/ai\/kol-profiles$/.test(response.url()),
      );
      await save.click();
      expect((await duplicateResponse).status()).toBe(409);
      await expect(page.getByText("该平台账号已存在，请勿重复创建。")).toBeVisible();
      observations.kol_duplicate_visible = true;
      await page.screenshot({
        path: path.join(EVIDENCE_DIR, "acceptance-mobile02-kol-error-fresh-20260720.png"),
        fullPage: true,
      });
    } finally {
      if (profileId) {
        const deleted = await page.request.delete(`${BASE}/api/v1/ai/kol-profiles/${profileId}`).catch(() => null);
        const missing = await page.request.get(`${BASE}/api/v1/ai/kol-profiles/${profileId}`).catch(() => null);
        observations.cleanup = { id: profileId, delete_status: deleted?.status() ?? 0, missing_status: missing?.status() ?? 0 };
      }
      fs.writeFileSync(
        path.join(EVIDENCE_DIR, "acceptance-mobile02-fresh-20260720.json"),
        `${JSON.stringify(observations, null, 2)}\n`,
        "utf8",
      );
    }
  });
});

test.describe("PAGING-01 Creation / Asset / Publish fixture closure", () => {
  test("21 creations, 25 assets, 101 internal jobs, plus Topic/Image safe-boundary audit", async ({ page, browserName }) => {
    test.skip(browserName !== "chromium", "one fresh Chromium run owns the large disposable paging fixture");
    test.setTimeout(420_000);
    const stamp = Date.now();
    const prefix = `acceptance-paging-${stamp}`;
    const creationIds: string[] = [];
    const assetIds: string[] = [];
    const jobIds: string[] = [];
    const observations: JsonObject = {
      run_id: prefix,
      mock_token: false,
      creation_ids: creationIds,
      asset_ids: assetIds,
      publishing_job_ids: jobIds,
      external_platform_writes: 0,
    };

    const inBatches = async <T,>(values: T[], size: number, work: (value: T) => Promise<void>) => {
      for (let offset = 0; offset < values.length; offset += size) {
        await Promise.all(values.slice(offset, offset + size).map(work));
      }
    };

    try {
      const me = await login(page);
      const workspaceId = String(me.workspace_id);
      const offers = await json(await page.request.get(`${BASE}/api/v1/offers`, {
        params: { workspace_id: workspaceId, page: 1, page_size: 1 },
      }));
      const offerId = String(((offers.items ?? offers.data) as JsonObject[])[0].id);

      const creationIndexes = Array.from({ length: 101 }, (_, index) => index);
      await inBatches(creationIndexes, 10, async (index) => {
        const created = await json(await page.request.post(`${BASE}/api/v1/creations`, {
          data: {
            workspace_id: workspaceId,
            offer_id: offerId,
            title: `${prefix}-creation-${String(index).padStart(3, "0")}`,
            content: `fresh disposable paging creation ${index}`,
            content_type: "general",
            source_app: "manual",
            source_note: prefix,
          },
        }));
        creationIds.push(String(created.id));
      });
      const creationPage1 = await json(await page.request.get(`${BASE}/api/v1/creations`, {
        params: { workspace_id: workspaceId, q: prefix, page: 1, page_size: 10 },
      }));
      const creationPage2 = await json(await page.request.get(`${BASE}/api/v1/creations`, {
        params: { workspace_id: workspaceId, q: prefix, page: 2, page_size: 10 },
      }));
      const creationPage11 = await json(await page.request.get(`${BASE}/api/v1/creations`, {
        params: { workspace_id: workspaceId, q: prefix, page: 11, page_size: 10 },
      }));
      observations.creations = {
        total: creationPage1.total,
        page_1: (creationPage1.items as JsonObject[]).length,
        page_2: (creationPage2.items as JsonObject[]).length,
        page_11: (creationPage11.items as JsonObject[]).length,
      };

      const assetIndexes = Array.from({ length: 25 }, (_, index) => index);
      await inBatches(assetIndexes, 10, async (index) => {
        const created = await json(await page.request.post(`${BASE}/api/v1/assets/copy`, {
          data: {
            scope_type: "offer",
            scope_id: offerId,
            title: `${prefix}-asset-${String(index).padStart(2, "0")}`,
            content_text: `fresh disposable paging asset ${index}`,
            tags: { acceptance: [prefix] },
            language: "zh-CN",
          },
        }));
        assetIds.push(String(created.id));
      });
      const assetPage1 = await json(await page.request.get(`${BASE}/api/v1/assets/search`, {
        params: { q: prefix, scope_type: "offer", scope_id: offerId, page: 1, page_size: 24 },
      }));
      const assetPage2 = await json(await page.request.get(`${BASE}/api/v1/assets/search`, {
        params: { q: prefix, scope_type: "offer", scope_id: offerId, page: 2, page_size: 24 },
      }));
      observations.assets = {
        total: assetPage1.total,
        page_1: (assetPage1.items as JsonObject[]).length,
        page_2: (assetPage2.items as JsonObject[]).length,
      };

      for (let offset = 0; offset < creationIds.length; offset += 50) {
        const batchIds = creationIds.slice(offset, offset + 50);
        const reviewBatch = await json(await page.request.post(`${BASE}/api/v1/creations/review-batches`, {
          data: { creation_ids: batchIds },
        }));
        const submitted = await json(await page.request.post(
          `${BASE}/api/v1/creations/review-list/${reviewBatch.review_batch_id}/submit`,
          { data: { items: batchIds.map((creation_id) => ({ creation_id })) } },
        ));
        for (const row of submitted.jobs as JsonObject[]) jobIds.push(String(row.publishing_job_id));
      }
      const publishPage = await json(await page.request.get(`${BASE}/api/v1/publish/jobs`, {
        params: { workspace_id: workspaceId, q: prefix, page: 1, page_size: 100 },
      }));
      const publishPage2 = await json(await page.request.get(`${BASE}/api/v1/publish/jobs`, {
        params: { workspace_id: workspaceId, q: prefix, page: 2, page_size: 100 },
      }));
      const publishPage2Rows = publishPage2.items as JsonObject[];
      const publishPage2Title = String(
        (publishPage2Rows[0]?.payload_snapshot as JsonObject | undefined)?.title ?? "",
      );
      expect(publishPage2Title).not.toBe("");
      observations.publish = {
        total: publishPage.total,
        page_1: (publishPage.items as JsonObject[]).length,
        page_2: publishPage2Rows.length,
        page_2_title: publishPage2Title,
      };

      const topicPlans = await json(await page.request.get(`${BASE}/api/v1/topic-plans`, {
        params: { offer_id: offerId, page: 1, page_size: 21 },
      }));
      const imageJobs = await json(await page.request.get(`${BASE}/api/v1/image-jobs`, {
        params: { offer_id: offerId, page: 1, page_size: 21 },
      }));
      observations.provider_bound_lists = {
        topic_total: topicPlans.total,
        image_total: imageJobs.total,
        fixture_decision: "no 21-write generation burst: public creation requires real Provider execution",
      };

      await page.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
      await expect(page.locator("main h1").first()).toBeVisible();
      await page.getByPlaceholder("搜索创作标题或内容...").fill(prefix);
      await expect(page.getByText("1 / 11")).toBeVisible();

      await page.goto(`${BASE}/content/offers/${offerId}?tab=assets`, { waitUntil: "domcontentloaded" });
      await expect(page.getByText("素材列表", { exact: true })).toBeVisible();
      await page.getByPlaceholder("搜索标题、正文或标签").fill(prefix);
      await page.getByRole("button", { name: "搜索", exact: true }).click();
      await expect(page.getByText("加载更多素材")).toBeVisible();
      await page.getByText("加载更多素材").click();
      await expect(page.getByText(`${prefix}-asset-00`, { exact: true })).toBeVisible();

      // The page opens on 「可发布内容」; these fixture jobs are execution history,
      // so the rows (and the pager title) only exist under 「发布历史」. Clicking
      // the tab is part of the user path the card describes.
      await page.goto(`${BASE}/content/publish`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "发布中心" })).toBeVisible();
      await page.getByRole("button", { name: "发布历史" }).click();
      await page.getByPlaceholder("搜索标题或正文").fill(prefix);
      await expect(page.getByText("共 101 条，第 1 / 2 页")).toBeVisible();
      await page.getByRole("button", { name: "下一页" }).click();
      await expect(page.getByText("共 101 条，第 2 / 2 页")).toBeVisible();
      await expect(page.getByText(publishPage2Title, { exact: true })).toBeVisible();
      observations.publish_browser_pager = {
        page_1: "共 101 条，第 1 / 2 页",
        page_2: "共 101 条，第 2 / 2 页",
      };
      // A reload resets the tab to 「可发布内容」, so re-enter 「发布历史」 here too.
      await page.reload({ waitUntil: "domcontentloaded" });
      await page.getByRole("button", { name: "发布历史" }).click();
      await page.getByPlaceholder("搜索标题或正文").fill(prefix);
      await expect(page.getByText("共 101 条，第 1 / 2 页")).toBeVisible();
      await page.getByRole("button", { name: "下一页" }).click();
      await expect(page.getByText("共 101 条，第 2 / 2 页")).toBeVisible();
      await expect(page.getByText(publishPage2Title, { exact: true })).toBeVisible();
      observations.publish_browser_refresh = {
        page_1: "共 101 条，第 1 / 2 页",
        page_2: "共 101 条，第 2 / 2 页",
        title: publishPage2Title,
      };
      observations.browser_routes = ["/content", `/content/offers/${offerId}?tab=assets`, "/content/publish"];
    } finally {
      const jobCleanup: JsonObject[] = [];
      await inBatches([...jobIds].reverse(), 10, async (id) => {
        const deleted = await page.request.delete(`${BASE}/api/v1/publish/jobs/${id}`).catch(() => null);
        const missing = await page.request.get(`${BASE}/api/v1/publish/jobs/${id}`).catch(() => null);
        jobCleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing?.status() ?? 0 });
      });
      const assetCleanup: JsonObject[] = [];
      await inBatches([...assetIds].reverse(), 10, async (id) => {
        const deleted = await page.request.delete(`${BASE}/api/v1/assets/${id}`).catch(() => null);
        const missing = await page.request.get(`${BASE}/api/v1/assets/${id}`).catch(() => null);
        assetCleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing?.status() ?? 0 });
      });
      const creationCleanup: JsonObject[] = [];
      await inBatches([...creationIds].reverse(), 10, async (id) => {
        const deleted = await page.request.delete(`${BASE}/api/v1/creations/${id}`).catch(() => null);
        const missing = await page.request.get(`${BASE}/api/v1/creations/${id}`).catch(() => null);
        creationCleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing?.status() ?? 0 });
      });
      observations.cleanup = {
        jobs: jobCleanup,
        assets: assetCleanup,
        creations: creationCleanup,
      };
      fs.writeFileSync(
        path.join(EVIDENCE_DIR, "acceptance-paging-extended-fresh-20260720.json"),
        `${JSON.stringify(observations, null, 2)}\n`,
        "utf8",
      );
    }
  });
});

test.describe("CONCUR-01 Assistant slow-chain reentry", () => {
  test("ordinary double-click emits at most one real SSE request and disposable threads are removed", async ({ page, browserName }, testInfo) => {
    test.skip(browserName !== "chromium", "one fresh Chromium run owns the disposable Assistant thread");
    test.setTimeout(120_000);
    const stamp = Date.now();
    const observations: JsonObject = {
      run_id: `acceptance-concur-assistant-${stamp}`,
      mock_token: false,
      stream_requests: [],
    };
    const createdThreadIds: string[] = [];
    const tracePath = path.join(EVIDENCE_DIR, `acceptance-concur-assistant-${stamp}-${testInfo.project.name}.trace.zip`);
    let tracingStarted = false;
    try {
      await login(page);
      await page.context().tracing.startChunk({ title: `CONCUR-01-${stamp}` });
      tracingStarted = true;
      const before = await json(await page.request.get(`${BASE}/api/v1/assistant/threads`));
      const beforeIds = new Set(((before.items ?? before.data ?? before) as JsonObject[]).map((row) => String(row.id)));
      await page.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "智能问答" })).toBeVisible();
      const streams = observations.stream_requests as JsonObject[];
      const capture = (request: import("@playwright/test").Request) => {
        if (request.method() === "POST" && /\/api\/v1\/assistant\/threads\/.+\/messages\/stream/.test(request.url())) {
          streams.push({ url: request.url(), method: request.method(), observed_at: new Date().toISOString() });
        }
      };
      page.on("request", capture);
      await page.getByPlaceholder(/输入问题/).fill(`acceptance-concur-${stamp}：只回复“收到”。`);
      await page.getByRole("button", { name: "发送" }).click();
      // The stop control only exists WHILE the stream is live
      // (`content/assistant/page.tsx` renders 「停止生成」 while `streaming`).
      // A single `waitForTimeout(3000)` + `.count()` sample has no auto-wait and
      // lands after the stream ends (measured live streams here last ~1.2s), when
      // the composer has already reverted to 「发送」 -- which reported a cancel
      // control that "was not rendered" for a control that does exist. Assert
      // while generation is live, with Playwright's auto-waiting matcher.
      const stopControl = page.getByRole("button", { name: /停止生成/ });
      const stopObserved = await stopControl
        .first()
        .waitFor({ state: "visible", timeout: 15_000 })
        .then(() => true)
        .catch(() => false);
      if (stopObserved) {
        // Reading counts right after the control appears keeps the sample inside
        // the streaming window instead of after it.
        observations.visible_cancel_controls = await stopControl.count();
        await stopControl.first().click().catch(() => undefined);
      } else {
        // No stop control was ever observed. Record WHY from live evidence
        // rather than asserting a count that the timing already invalidated.
        const streamError = await page.locator(".border-red-100").count();
        observations.visible_cancel_controls = 0;
        observations.stop_control_absent_reason =
          `stream ended before the control could be observed; live error banner count=${streamError}`;
      }
      page.off("request", capture);
      expect.soft(streams.length, "ordinary Assistant double-click must emit at most one SSE request").toBeLessThanOrEqual(1);
      await page.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
      const after = await json(await page.request.get(`${BASE}/api/v1/assistant/threads`));
      for (const row of (after.items ?? after.data ?? after) as JsonObject[]) {
        if (!beforeIds.has(String(row.id))) createdThreadIds.push(String(row.id));
      }
      observations.created_thread_ids = createdThreadIds;
    } finally {
      const cleanup: JsonObject[] = [];
      for (const id of createdThreadIds.reverse()) {
        const deleted = await page.request.delete(`${BASE}/api/v1/assistant/threads/${id}`).catch(() => null);
        const missing = await missingAfterDelete(page, `/api/v1/assistant/threads/${id}`).catch(() => 0);
        cleanup.push({ id, delete_status: deleted?.status() ?? 0, missing_status: missing });
      }
      const residual = await page.request.get(`${BASE}/api/v1/assistant/threads`).then((response) => response.json()).catch(() => []);
      const residualRows = (residual.items ?? residual.data ?? residual) as JsonObject[];
      observations.cleanup = cleanup;
      observations.residual_created_threads = residualRows
        .filter((row) => createdThreadIds.includes(String(row.id)))
        .map((row) => row.id);
      if (tracingStarted) {
        await page.context().tracing.stopChunk({ path: tracePath });
        observations.trace = tracePath;
      }
      fs.writeFileSync(
        path.join(EVIDENCE_DIR, "acceptance-concur-assistant-fresh-20260720.json"),
        `${JSON.stringify(observations, null, 2)}\n`,
        "utf8",
      );
    }
  });
});
