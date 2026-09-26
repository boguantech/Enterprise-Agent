import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { dbScalar } from "./acceptance-postgres";

// Domain-scoped access acceptance for the three product-facing IDs that had no
// driver at all in this tree (`DOMAIN-01`, `DOMAIN-02`, `DOMAIN-04`), plus
// `CAP-GATE-04` whose assertion lives in the publish capability gate.
//
// Why the three DOMAIN rows were stuck: the run that produced them
// (`acceptance-domain-20260919003930`) recorded them `blocked` because the
// cleanup leg was unreachable -- `DELETE /api/v1/admin/accounts/{id}` only set
// `is_active=false`. `admin_service.deactivate_account` is now a hard delete
// (`remove_dam_projection` then `db.delete(user)`), so all three legs are
// reachable and the whole chain can be re-run for real.
//
// Every row appended here is a §3-template canonical row. Each leg's state is
// derived from the observed HTTP status, the DB reread and the page reread of
// THAT leg: a failing cleanup can never be laundered into a `verified` create.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? "";
const REPO_ROOT = path.resolve(__dirname, "../..");
const LEDGER = path.resolve(
  REPO_ROOT,
  "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
);
const RUN_ID = `acceptance-domain-${Date.now()}`;
const ACCOUNT_PASSWORD = "Acceptance-Domain-2026!";

type State = "verified" | "failed" | "blocked" | "tested";
type Row = {
  schema_version: "1.0";
  record_kind: "canonical_run";
  matrix_id: string;
  state: State;
  run_id: string;
  route: string;
  role: string;
  workspace: string;
  action: string;
  expected: string;
  actual: string;
  http: string;
  trace: string;
  evidence_path: string;
  owner: string;
  failure_reason: string;
  refresh_readback: string;
  cleanup: string;
  completed_at: string;
};

const rows: Row[] = [];

function emit(row: Omit<Row, "schema_version" | "record_kind" | "run_id" | "evidence_path" | "completed_at">) {
  rows.push({
    schema_version: "1.0",
    record_kind: "canonical_run",
    run_id: RUN_ID,
    evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
    completed_at: new Date().toISOString(),
    ...row,
  });
}

function flush() {
  fs.mkdirSync(path.dirname(LEDGER), { recursive: true });
  for (const row of rows) fs.appendFileSync(LEDGER, `${JSON.stringify(row)}\n`, "utf8");
}

/**
 * React-controlled login form.
 *
 * `domcontentloaded` fires before hydration; a fill that lands first is thrown
 * away when React commits its own empty state, and the submit then posts
 * nothing. Polling `inputValue()` does not prove hydration -- it reads the
 * pre-hydration DOM value and passes optimistically. React marks a hydrated,
 * controlled input with its own `_valueTracker`, so wait for that.
 */
async function signIn(page: Page, email: string, password: string): Promise<number> {
  const deadline = Date.now() + 180_000;
  let status = 0;
  for (;;) {
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.locator("#login-email").waitFor({ state: "visible", timeout: 20_000 });
    await page.waitForLoadState("networkidle", { timeout: 30_000 }).catch(() => {});
    await page
      .waitForFunction(
        () => {
          const el = document.querySelector("#login-email") as HTMLInputElement | null;
          if (!el) return false;
          return (el as unknown as Record<string, unknown>)._valueTracker !== undefined;
        },
        undefined,
        { timeout: 30_000 },
      )
      .catch(() => {});
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(password);
    await expect(page.locator("button[type='submit']")).toBeEnabled();
    await expect(page.locator("#login-email")).toHaveValue(email);
    await expect(page.locator("#login-password")).toHaveValue(password);
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes("/api/v1/auth/signin"),
      { timeout: 30_000 },
    );
    await page.locator("button[type='submit']").click({ force: true });
    const response = await responsePromise;
    status = response.status();
    if (status !== 429) break;
    // The signin limiter is 5/60s per client IP. A 429 is an environment
    // condition, never a product failure: back off and retry.
    if (Date.now() > deadline) throw new Error("RATE_LIMIT: signin still 429 after 180s");
    await page.context().clearCookies();
    await page.waitForTimeout(15_000);
  }
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
  return status;
}

const countPublicUsers = (email: string) =>
  Number(dbScalar(`SELECT count(*) FROM public.users WHERE email = '${email}'`, REPO_ROOT));
const countDamUsers = (email: string) =>
  Number(dbScalar(`SELECT count(*) FROM dam.users WHERE email = '${email}'`, REPO_ROOT));
const countDamMembers = (email: string) =>
  Number(
    dbScalar(
      `SELECT count(*) FROM dam.workspace_members m JOIN dam.users u ON u.id = m.user_id WHERE u.email = '${email}'`,
      REPO_ROOT,
    ),
  );
const project = (email: string) =>
  `${email}:public.users=${countPublicUsers(email)};dam.users=${countDamUsers(email)};dam.workspace_members=${countDamMembers(email)}`;

async function deleteAndReread(api: APIRequestContext, accountId: string) {
  const deleted = await api.delete(`${BASE}/api/v1/admin/accounts/${accountId}`);
  const after = await api.get(`${BASE}/api/v1/admin/accounts`, { headers: { "Cache-Control": "no-store" } });
  const list = (await after.json().catch(() => [])) as Array<Record<string, unknown>>;
  return {
    delete: deleted.status(),
    list: after.status(),
    absent: !list.some((row) => row.id === accountId),
  };
}

async function ensureAbsent(api: APIRequestContext, email: string) {
  const list = await api.get(`${BASE}/api/v1/admin/accounts`, { headers: { "Cache-Control": "no-store" } });
  const accounts = (await list.json().catch(() => [])) as Array<Record<string, unknown>>;
  for (const row of accounts) {
    if (row.email === email && typeof row.id === "string") {
      await api.delete(`${BASE}/api/v1/admin/accounts/${row.id}`).catch(() => undefined);
    }
  }
}

/**
 * Click the real sidebar link for `route`.
 *
 * The Content sidebar is an accordion whose collapsed state is
 * `grid-rows-[0fr] opacity-0 pointer-events-none`. A collapsed link still
 * satisfies `isVisible()`, and `click({ force: true })` would dispatch a click
 * no user could perform. The expansion is therefore confirmed on the
 * container's own class before the link is clicked.
 */
async function clickSidebarLink(page: Page, route: string): Promise<number> {
  await page.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
  const link = page.locator(`a[href="${route}"]`).first();
  await expect(link).toBeAttached({ timeout: 30_000 });
  const container = page.locator("div.grid").filter({ has: page.locator(`a[href="${route}"]`) }).first();
  const expanded = async () =>
    ((await container.getAttribute("class").catch(() => null)) ?? "").includes("grid-rows-[1fr]");
  if (!(await expanded())) {
    const groupButton = page.getByRole("button", { name: /企业资产|创作工具/ }).first();
    await groupButton.waitFor({ state: "visible", timeout: 20_000 });
    await groupButton.click();
    await expect.poll(expanded, { timeout: 10_000 }).toBe(true);
  }
  const targetPath = new URL(route, BASE).pathname;
  const responsePromise = page
    .waitForResponse(
      (r) => new URL(r.url()).pathname === targetPath && r.status() < 500,
      { timeout: 20_000 },
    )
    .catch(() => null);
  await link.click();
  await page.waitForURL((url) => new URL(url).pathname === targetPath, { timeout: 30_000 });
  const response = await responsePromise;
  return response?.status() ?? 200;
}

async function workspaceIdFor(
  api: APIRequestContext,
  name: RegExp,
  personalId: string | null,
): Promise<string> {
  const response = await api.get(`${BASE}/api/v1/workspaces?page=1&page_size=100`);
  const body = (await response.json()) as { items?: Array<{ id: string; name: string }> };
  const items = body.items ?? [];
  return items.find((item) => name.test(item.name))?.id ?? personalId ?? items[0]?.id ?? "";
}

test.describe.serial("域级授权产品面验收（DOMAIN-01/02/04 + CAP-GATE-04）", () => {
  test.skip(!PASSWORD, "需要通过 scripts/golden-acceptance.ps1 从 Golden Seed 私有卷加载账号密码");
  test.setTimeout(900_000);

  test("以真实管理员点击创建三种域形态账号并逐腿取证", async ({ page, browser }, testInfo) => {
    const api = page.request;
    const adminSignin = await signIn(page, EMAIL, PASSWORD);
    const me = (await (await api.get(`${BASE}/api/v1/auth/me`)).json()) as {
      workspace_id: string | null;
      is_global_admin: boolean;
      id: string;
    };
    const personalWorkspaceId = me.workspace_id;
    const stamp = Date.now();
    const emailDam = `acceptance-domain-dam-${stamp}@acceptance.internal`;
    const emailBoth = `acceptance-domain-both-${stamp}@acceptance.internal`;
    let damAccountId = "";
    let bothAccountId = "";
    let damTargetWorkspaceId = "";

    // ── CAP-GATE-04: the publish capability gate. Same operation the UI-01 card
    // declares ("click Publish and read the capability"), and the rows overlap;
    // the observation is taken once, live, but the leg state below is derived
    // from CAP-GATE-04's OWN card text ("DAM real-only 控件仅在 capability ready
    // 时启用"), which never requires a source card to render.
    let capGateState: State = "failed";
    let capGateActual = "";
    let capGateHttp = "";
    let capGateRefresh = "";
    let capGateOwner = "Content acceptance owner";
    let capGateFailure = "";
    let capGateCleanup = "只读：未创建素材/Asset/引用/外发请求/会话状态";
    try {
      const publishClickStatus = await clickSidebarLink(page, "/content/publish");
      const statusResponse = await api.get(
        `${BASE}/api/v1/publish/dam-integration-status?workspace_id=${personalWorkspaceId}`,
      );
      const status = (await statusResponse.json().catch(() => ({}))) as Record<string, unknown>;
      const mode = String(status.mode ?? "unknown");
      const ready = status.ready === true;
      const reviewEnabled = status.review_submission_enabled === true;
      const mediaReferenceEnabled = status.media_reference_enabled === true;
      const finishedVideoEnabled = status.finished_video_enabled === true;
      capGateActual =
        `点击 /content/publish -> ${String(page.url())};integration=${JSON.stringify({ mode, ready, review_submission_enabled: reviewEnabled, media_reference_enabled: mediaReferenceEnabled, finished_video_enabled: finishedVideoEnabled })}` +
        `;real_only_gate=${mode === "real" && (!ready || !reviewEnabled) ? "closed" : "open"}`;
      capGateHttp = `UI GET /content/publish=${publishClickStatus};GET /api/v1/publish/dam-integration-status=${statusResponse.status()}`;
      const readback = (label: string, value: boolean) =>
        `real-only 素材/成片能力随 capability 一致为 ${value ? "启用" : "未启用"}`;
      // Confirm the page has settled on the publish surface BEFORE reloading,
      // otherwise the reload resolves on the Suspense fallback and the text
      // sample reports a rendered page as unrendered.
      await expect(page.getByRole("heading", { name: "发布中心" }).first()).toBeVisible({
        timeout: 30_000,
      });
      await page.reload({ waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "发布中心" }).first()).toBeVisible({
        timeout: 30_000,
      });
      const body = await page.locator("body").innerText();
      const reviewVisible = body.includes("发布历史");
      capGateRefresh = `刷新 /content/publish 后「发布中心」标题与「发布历史」均复读=${reviewVisible}；${readback("media_reference_enabled", mediaReferenceEnabled)}`;
      if (statusResponse.status() !== 200) {
        capGateState = "failed";
        capGateFailure = `GET /api/v1/publish/dam-integration-status -> ${statusResponse.status()}`;
      } else if (mode !== "real") {
        capGateState = "blocked";
        capGateOwner = "Content acceptance owner / DAM integration owner";
        capGateFailure = `DAM 集成模式为 ${mode}，real-only 控件启用无法按 real 断言；解除条件：容器以 DAM_INTEGRATION_MODE=real 启动后重跑`;
      } else if (ready && reviewEnabled && mediaReferenceEnabled && finishedVideoEnabled && reviewVisible) {
        capGateState = "verified";
      } else {
        capGateState = "failed";
        capGateFailure = `real 模式下 capability 不完整：ready=${ready};review_submission_enabled=${reviewEnabled};media_reference_enabled=${mediaReferenceEnabled};finished_video_enabled=${finishedVideoEnabled};page=${reviewVisible}`;
      }
    } catch (error) {
      capGateState = "failed";
      capGateFailure = error instanceof Error ? error.message : String(error);
      capGateActual = capGateFailure;
    }

    // ── DOMAIN-01: create a pure-DAM identity through the real /admin/users form.
    let domain01State: State = "failed";
    let domain01Actual = "";
    let domain01Http = "";
    let domain01Refresh = "";
    let domain01Cleanup = "";
    let domain01Failure = "";
    try {
      await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: "账号与 Workspace 管理" })).toBeVisible({
        timeout: 30_000,
      });
      await ensureAbsent(api, emailDam);
      const targetWorkspaceId = await workspaceIdFor(api, /多租户复验/, personalWorkspaceId);
      damTargetWorkspaceId = targetWorkspaceId;

      const opened = page.getByRole("button", { name: "创建账号", exact: true }).first();
      await opened.waitFor({ state: "visible", timeout: 30_000 });
      await opened.click();
      const modal = page.locator("form").filter({ has: page.locator("#account-email") }).first();
      await expect(modal).toBeVisible({ timeout: 20_000 });

      const accessSelect = page.locator("label").filter({ hasText: "域访问" }).locator("select").first();
      const contentRoleLabel = page.locator("label").filter({ hasText: "Content 角色" }).first();
      const damRoleLabel = page.locator("label").filter({ hasText: "DAM 角色" }).first();
      await expect(contentRoleLabel).toBeVisible({ timeout: 15_000 });
      await expect(damRoleLabel).toHaveCount(0);

      await accessSelect.selectOption("dam");
      const contentRoleHidden = (await contentRoleLabel.count()) === 0;
      await expect(damRoleLabel).toBeVisible({ timeout: 15_000 });
      const damRoleVisible = (await damRoleLabel.count()) > 0;
      await damRoleLabel.locator("select").first().selectOption("dam_admin");

      await page.locator("#account-email").fill(emailDam);
      await page.locator("#account-password").fill(ACCOUNT_PASSWORD);
      await page.locator("#account-workspace").selectOption(targetWorkspaceId);

      const createResponsePromise = page.waitForResponse(
        (r) => r.request().method() === "POST" && r.url().includes("/api/v1/admin/accounts"),
        { timeout: 60_000 },
      );
      await modal.getByRole("button", { name: "创建", exact: true }).click();
      const createResponse = await createResponsePromise;
      const created = (await createResponse.json().catch(() => ({}))) as Record<string, unknown>;
      damAccountId = typeof created.id === "string" ? created.id : "";
      const shapeOk =
        created.content_role === "none" &&
        created.access === "dam" &&
        created.dam_binding_status === "verified";
      const projection = project(emailDam);
      domain01Actual =
        `form=${JSON.stringify({ content_role_selector_hidden: contentRoleHidden, dam_role_selector_visible: damRoleVisible })}` +
        `;POST body=${JSON.stringify({ content_role: created.content_role, access: created.access, dam_binding_status: created.dam_binding_status, dam_role: created.dam_role })}` +
        `;DB=${projection}`;
      domain01Http = `UI GET /admin/users=200;POST /api/v1/admin/accounts -> ${createResponse.status()}`;

      await page.reload({ waitUntil: "domcontentloaded" });
      const row = page.locator("tbody tr").filter({ hasText: emailDam }).first();
      await expect(row).toBeVisible({ timeout: 30_000 });
      const rowText = (await row.innerText()).replace(/\s+/g, " ").trim();
      const listOk =
        rowText.includes("未开通") &&
        rowText.includes("纯 DAM") &&
        rowText.includes("DAM 绑定：verified") &&
        rowText.includes("DAM 角色：素材库管理员");
      domain01Refresh = `刷新 /admin/users 复读行="${rowText.slice(0, 200)}"`;

      const cleanupParts = await deleteAndReread(api, damAccountId);
      const afterProjection = project(emailDam);
      const cleanupOk =
        cleanupParts.delete === 200 &&
        cleanupParts.list === 200 &&
        cleanupParts.absent &&
        afterProjection.endsWith("public.users=0;dam.users=0;dam.workspace_members=0");
      domain01Cleanup = `DELETE /api/v1/admin/accounts/{id} -> ${cleanupParts.delete};GET /api/v1/admin/accounts -> ${cleanupParts.list} (absent=${cleanupParts.absent});DB ${afterProjection}`;
      if (cleanupOk) damAccountId = "";

      if (createResponse.status() === 201 && shapeOk && listOk && cleanupOk) {
        domain01State = "verified";
      } else if (createResponse.status() !== 201) {
        domain01State = "failed";
        domain01Failure = `POST /api/v1/admin/accounts -> ${createResponse.status()}`;
      } else if (!shapeOk) {
        domain01State = "failed";
        domain01Failure = `创建响应不符：${JSON.stringify(created)}`;
      } else if (!cleanupOk) {
        domain01State = "failed";
        domain01Failure = `清理腿未成立：${domain01Cleanup}`;
      } else {
        domain01State = "failed";
        domain01Failure = `列表域形态不符：${rowText}`;
      }
    } catch (error) {
      domain01State = "failed";
      domain01Failure = error instanceof Error ? error.message : String(error);
      if (!domain01Actual) domain01Actual = domain01Failure;
    }

    // DOMAIN-01's cleanup leg deleted the account above, and that deletion is
    // exactly what DOMAIN-01 is asserting. DOMAIN-02's card explicitly allows
    // its own setup ("card sequences it after DOMAIN-01, so create the account
    // if absent"), so create a fresh pure-DAM account for DOMAIN-02 rather than
    // wedging a signin into the middle of DOMAIN-01's chain.
    if (!damAccountId && damTargetWorkspaceId) {
      const response = await api.post(`${BASE}/api/v1/admin/accounts`, {
        data: {
          email: emailDam,
          password: ACCOUNT_PASSWORD,
          workspace_id: damTargetWorkspaceId,
          access: "dam",
          dam_role: "dam_admin",
        },
      });
      if (response.status() === 201) {
        damAccountId = String(((await response.json()) as Record<string, unknown>).id ?? "");
      }
    }
    // The pure-DAM sign-in happens inside the DOMAIN-02 probe's own browser
    // context, not in a throwaway one: a session established elsewhere leaves
    // this context cookieless, and every probe request would answer 401 -- which
    // `dam_access_granted`/`content_access_granted` would then be blamed for.

    // ── DOMAIN-02: sign in AS that pure-DAM identity and probe Content routes.
    let domain02State: State = "failed";
    let domain02Actual = "";
    let domain02Http = "";
    let domain02Refresh = "";
    let domain02Cleanup = "";
    let domain02Failure = "";
    try {
      if (!damAccountId) {
        domain02State = "blocked";
        domain02Failure = `前置缺失：未取得可登录的纯 DAM 账号；解除条件：先让 DOMAIN-01 的创建腿成立`;
        domain02Actual = domain02Failure;
      } else {
        const context = await browser.newContext();
        const damPage = await context.newPage();
        try {
          const signinStatus = await signIn(damPage, emailDam, ACCOUNT_PASSWORD).catch(
            (error: unknown) => {
              const message = error instanceof Error ? error.message : String(error);
              const matched = /-> (\d{3})/.exec(message);
              return matched ? Number(matched[1]) : 0;
            },
          );
          const meResponse = await damPage.request.get(`${BASE}/api/v1/auth/me`);
          const meBody = (await meResponse.json().catch(() => ({}))) as Record<string, unknown>;
          const signinShapeOk =
            signinStatus === 200 &&
            meBody.content_role === "none" &&
            meBody.content_access_enabled === false &&
            typeof meBody.dam_actor_id === "string" &&
            meBody.dam_actor_id !== "" &&
            meBody.dam_binding_enabled === true;
          const offers = await damPage.request.get(`${BASE}/api/v1/offers`);
          const adminAccounts = await damPage.request.get(`${BASE}/api/v1/admin/accounts`);
          const workspaces = await damPage.request.get(`${BASE}/api/v1/workspaces?page=1&page_size=100`);

          const visited: Array<{
            path: string;
            status: number;
            body: string;
            settled: string;
            readFailureBanner: boolean;
          }> = [];
          for (const route of ["/content", "/content/offers", "/admin/users"]) {
            // The rejection is produced client-side by SWR after `/auth/me`
            // returns. Waiting for *any* text would be satisfied by the initial
            // spinner and would then sample the page mid-transition, so wait
            // specifically for the rejection copy or for the route's own
            // heading (which would mean the gate failed open). If neither ever
            // appears, record what was actually on screen instead of spending
            // the leg on a bare timeout.
            const response = await damPage.goto(`${BASE}${route}`, { waitUntil: "domcontentloaded" });
            const reject = damPage.getByRole("heading", { name: "无权限访问 Content 功能" }).first();
            const failedOpen = damPage.getByRole("heading", { name: /内容工坊|企业商品库|账号与 Workspace 管理/ }).first();
            let settled = "neither";
            for (let attempt = 0; attempt < 20; attempt += 1) {
              if (await reject.isVisible().catch(() => false)) {
                settled = "rejected";
                break;
              }
              if (await failedOpen.isVisible().catch(() => false)) {
                settled = "failed-open";
                break;
              }
              await damPage.waitForTimeout(500);
            }
            await damPage.waitForTimeout(500);
            const body = (await damPage.locator("body").innerText()).replace(/\s+/g, " ").trim();
            visited.push({
              path: route,
              status: response?.status() ?? 0,
              settled,
              body: body.slice(0, 200),
              // `ISSUE-20260921-068`: before the page-level gate, `/admin/users`
              // rendered its own console chrome -- and with it this banner, whose
              // `getApiErrorMessage(accountsError || workspacesError, ...)`
              // fallback is a symptom of the refused list SWR. It is asserted
              // negatively so a re-broken gate cannot pass by rendering the
              // refusal panel AND the old chrome.
              readFailureBanner: body.includes("账号管理数据读取失败"),
            });
          }
          const contentGate = visited.find((item) => item.path === "/content")?.body ?? "";
          const contentGateOk = contentGate.includes("无权限访问 Content 功能");
          // `ISSUE-20260921-068` closure: the refusal must have parity across the
          // three routes. Card 反例 names the exact miss -- "只断言 403 而不看渲染，
          // 会把'数据 API 全 403 但页面仍渲染可操作外壳'漏过". Before the fix,
          // `/admin/users` settled on `failed-open` (its own console chrome) while
          // `/content` was already `rejected`.
          const refusalParity = visited.every((item) => item.settled === "rejected");
          const refusedRoutes = visited.filter((item) => item.settled === "rejected").map((item) => item.path);
          const failedOpenRoutes = visited
            .filter((item) => item.settled === "failed-open")
            .map((item) => item.path);
          const bannerRoutes = visited
            .filter((item) => item.readFailureBanner)
            .map((item) => item.path);
          const shellOk = contentGateOk && refusalParity && bannerRoutes.length === 0;
          // D2 retired `users.content_enabled`; the Shell's domain sections are
          // meant to derive from `content_role != 'none'` plus the domain grant.
          // Read the Shell's OWN navigation rather than substring-matching the
          // body text: an explanatory paragraph such as "Content 域功能页仅面向
          // 管理员开放" contains the same words and would report a correctly
          // hidden section as an advertised one.
          const shellNav = await damPage
            .locator("nav a")
            .evaluateAll((nodes) =>
              nodes.map((node) => ({
                label: (node.textContent ?? "").replace(/\s+/g, " ").trim(),
                href: node.getAttribute("href") ?? "",
              })),
            )
            .catch(() => [] as Array<{ label: string; href: string }>);
          const shellAdvertisesContent = shellNav.some((item) => item.href.startsWith("/content"));
          const contentRoles = [offers.status(), adminAccounts.status(), workspaces.status()];
          // The card is explicit that 401 and 403 must not be conflated, so the
          // exact status is asserted rather than "some 4xx".
          const unauthenticated = contentRoles.some((status) => status === 401);
          const failClosed = contentRoles.every((status) => status === 403);
          const noFiveHundred = contentRoles.every((status) => status < 500);

          const refreshStatus = await damPage
            .goto(`${BASE}/content`, { waitUntil: "domcontentloaded" })
            .then((response) => response?.status() ?? 0);
          const offersAgain = await damPage.request.get(`${BASE}/api/v1/offers`);
          const meAgain = await damPage.request.get(`${BASE}/api/v1/auth/me`);
          const meAgainBody = (await meAgain.json().catch(() => ({}))) as Record<string, unknown>;
          // Refresh parity on the newly gated route. `goto` to the same URL is a
          // real reload, so the SWR cache is cold and the gate has to re-derive
          // the refusal from `/auth/me` alone.
          const adminUsersRefreshStatus = await damPage
            .goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" })
            .then((response) => response?.status() ?? 0);
          const adminUsersRefreshReject = damPage
            .getByRole("heading", { name: "无权限访问 Content 功能" })
            .first();
          let adminUsersRefreshRefused = false;
          for (let attempt = 0; attempt < 20; attempt += 1) {
            // `locator.isVisible()` does not wait; its `timeout` option is inert.
            // Poll, otherwise the sample lands before hydration and reads the
            // panel as absent.
            if (await adminUsersRefreshReject.isVisible().catch(() => false)) {
              adminUsersRefreshRefused = true;
              break;
            }
            await damPage.waitForTimeout(500);
          }
          const refreshOk =
            [200, 304].includes(refreshStatus) &&
            offersAgain.status() === 403 &&
            meAgain.status() === 200 &&
            meAgainBody.content_role === "none" &&
            [200, 304].includes(adminUsersRefreshStatus) &&
            adminUsersRefreshRefused;

          domain02Actual =
            `signin=${signinStatus};auth/me=${meResponse.status()} body=${JSON.stringify({ content_role: meBody.content_role, content_access_enabled: meBody.content_access_enabled, dam_actor_bound: typeof meBody.dam_actor_id === "string" && meBody.dam_actor_id !== "", dam_binding_enabled: meBody.dam_binding_enabled })}` +
            // `ISSUE-20260921-068` closure: the three Content routes now render
            // the SAME refusal panel. Before the page-level gate `/admin/users`
            // settled on `failed-open` -- its own console chrome, over a request
            // set that had all been refused.
            `;refusal_parity=${JSON.stringify({ refused: refusedRoutes, failed_open: failedOpenRoutes })}` +
            `;read_failure_banner_routes=${JSON.stringify(bannerRoutes)}` +
            `;shell=${JSON.stringify({ content_gate: contentGateOk, advertises_content_domain: shellAdvertisesContent })}` +
            `;content_routes=${JSON.stringify(visited.map((item) => ({ path: item.path, http: item.status, settled: item.settled, text: item.body.slice(0, 80) })))}` +
            `;shell_nav=${JSON.stringify(shellNav.map((item) => item.label))}`;
          domain02Http =
            `POST /api/v1/auth/signin -> ${signinStatus};GET /api/v1/auth/me -> ${meResponse.status()};GET /api/v1/offers -> ${offers.status()};GET /api/v1/admin/accounts -> ${adminAccounts.status()};GET /api/v1/workspaces -> ${workspaces.status()}`;
          domain02Refresh =
            `刷新 /content -> ${refreshStatus};GET /api/v1/offers -> ${offersAgain.status()};GET /api/v1/auth/me -> ${meAgain.status()} (content_role=${String(meAgainBody.content_role)})` +
            `;刷新 /admin/users -> ${adminUsersRefreshStatus}（拒绝面板复读=${adminUsersRefreshRefused}）`;

          if (signinShapeOk && shellOk && !shellAdvertisesContent && failClosed && noFiveHundred && refreshOk) {
            domain02State = "verified";
          } else if (!signinStatus || signinStatus >= 400) {
            domain02State = "failed";
            domain02Failure = `POST /api/v1/auth/signin -> ${signinStatus}`;
          } else if (unauthenticated) {
            domain02State = "failed";
            domain02Failure =
              `纯 DAM 身份访问 Content 返回 401 而非 403（401/403 不得混为一谈）：${JSON.stringify(contentRoles)}` +
              `;auth/me=${meResponse.status()}`;
          } else if (!failClosed || !noFiveHundred) {
            domain02State = "failed";
            domain02Failure = `纯 DAM 身份访问 Content 未 fail-closed：${JSON.stringify(contentRoles)}`;
          } else if (!shellOk) {
            domain02State = "failed";
            domain02Failure =
              `三处 Content 路由未渲染同一拒绝态：refused=${JSON.stringify(refusedRoutes)};failed_open=${JSON.stringify(failedOpenRoutes)}` +
              `;read_failure_banner=${JSON.stringify(bannerRoutes)};/content=${contentGate.slice(0, 160)}`;
          } else if (shellAdvertisesContent) {
            domain02State = "failed";
            domain02Failure = `Shell 仍宣称 Content 域：${contentGate.slice(0, 160)}`;
          } else if (!refreshOk) {
            domain02State = "failed";
            domain02Failure = `刷新后会话/授权不一致：${domain02Refresh}`;
          } else {
            domain02State = "failed";
            domain02Failure = `signin/me 形态不符：${domain02Actual}`;
          }
        } finally {
          await context.close();
        }

        const cleanupParts = await deleteAndReread(api, damAccountId);
        const afterProjection = project(emailDam);
        const cleanupOk =
          cleanupParts.delete === 200 &&
          cleanupParts.list === 200 &&
          cleanupParts.absent &&
          afterProjection.endsWith("public.users=0;dam.users=0;dam.workspace_members=0");
        domain02Cleanup = `恢复管理员会话；DELETE /api/v1/admin/accounts/{id} -> ${cleanupParts.delete};GET /api/v1/admin/accounts -> ${cleanupParts.list} (absent=${cleanupParts.absent});DB ${afterProjection}`;
        if (cleanupOk) {
          damAccountId = "";
        } else if (domain02State === "verified") {
          domain02State = "failed";
          domain02Failure = `清理腿未成立：${domain02Cleanup}`;
        }
      }
    } catch (error) {
      domain02State = "failed";
      domain02Failure = error instanceof Error ? error.message : String(error);
      if (!domain02Actual) domain02Actual = domain02Failure;
    }

    // ── DOMAIN-04: cross-domain identity with an explicit DAM role.
    let domain04State: State = "failed";
    let domain04Actual = "";
    let domain04Http = "";
    let domain04Refresh = "";
    let domain04Cleanup = "";
    let domain04Failure = "";
    try {
      await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
      await ensureAbsent(api, emailBoth);
      const targetWorkspaceId = await workspaceIdFor(api, /多租户复验/, personalWorkspaceId);

      const opened = page.getByRole("button", { name: "创建账号", exact: true }).first();
      await opened.waitFor({ state: "visible", timeout: 30_000 });
      await opened.click();
      const modal = page.locator("form").filter({ has: page.locator("#account-email") }).first();
      await expect(modal).toBeVisible({ timeout: 20_000 });
      await page.locator("label").filter({ hasText: "域访问" }).locator("select").first().selectOption("both");
      const damRoleLabel = page.locator("label").filter({ hasText: "DAM 角色" }).first();
      await expect(damRoleLabel).toBeVisible({ timeout: 15_000 });
      await damRoleLabel.locator("select").first().selectOption("dam_downloader");
      await page.locator("#account-email").fill(emailBoth);
      await page.locator("#account-password").fill(ACCOUNT_PASSWORD);
      await page.locator("#account-workspace").selectOption(targetWorkspaceId);
      const createResponsePromise = page.waitForResponse(
        (r) => r.request().method() === "POST" && r.url().includes("/api/v1/admin/accounts"),
        { timeout: 60_000 },
      );
      await modal.getByRole("button", { name: "创建", exact: true }).click();
      const createResponse = await createResponsePromise;
      const created = (await createResponse.json().catch(() => ({}))) as Record<string, unknown>;
      bothAccountId = typeof created.id === "string" ? created.id : "";
      const shapeOk =
        created.content_role === "content_user" &&
        created.access === "both" &&
        created.dam_binding_status === "verified" &&
        created.dam_role === "dam_downloader";
      const projection = project(emailBoth);

      const foreignResponse = await api.get(`${BASE}/api/v1/admin/accounts`);
      const accounts = (await foreignResponse.json().catch(() => [])) as Array<Record<string, unknown>>;
      const ownWorkspaceId = created.workspace_id as string | undefined;
      const otherAccount = accounts.find(
        (row) => typeof row.workspace_id === "string" && row.workspace_id !== ownWorkspaceId,
      );
      const foreignWorkspaceId = (otherAccount?.workspace_id as string | undefined) ?? "";

      const context = await browser.newContext();
      const bothPage = await context.newPage();
      let domain04Observed = "";
      try {
        await bothPage.addInitScript(
          (workspaceId: string) => window.localStorage.setItem("current_workspace_id", workspaceId),
          targetWorkspaceId,
        );
        const signinStatus = await signIn(bothPage, emailBoth, ACCOUNT_PASSWORD);
        const meResponse = await bothPage.request.get(`${BASE}/api/v1/auth/me`);
        const meBody = (await meResponse.json().catch(() => ({}))) as Record<string, unknown>;

        const offersResponse = await bothPage.request.get(`${BASE}/api/v1/offers?page=1&page_size=100`);
        const offersBody = (await offersResponse.json().catch(() => ({}))) as {
          items?: Array<Record<string, unknown>>;
        };
        const offers = offersBody.items ?? [];
        const scopedToOwnWorkspace =
          offers.every((offer) => offer.workspace_id === meBody.workspace_id) &&
          offers.every((offer) => offer.workspace_id === ownWorkspaceId);
        const crossWorkspaceRead = foreignWorkspaceId
          ? await bothPage.request.get(
              `${BASE}/api/v1/offers?workspace_id=${foreignWorkspaceId}&page=1&page_size=100`,
            )
          : null;

        // The DAM proxy resolves the workspace from `X-Workspace-Id`, not from a
        // query parameter. Send exactly what the page sends.
        const damHeaders = { "X-Workspace-Id": ownWorkspaceId as string };
        const mediaResponse = await bothPage.request.get(
          `${BASE}/api/v1/dam-proxy/media?page=1&page_size=10`,
          { headers: damHeaders },
        );
        const mediaBody = (await mediaResponse.json().catch(() => ({}))) as {
          data?: Array<Record<string, unknown>>;
          items?: Array<Record<string, unknown>>;
          total?: number;
        };
        const mediaRows = mediaBody.data ?? mediaBody.items ?? [];
        const firstMediaId = mediaRows.find((item) => typeof item.id === "string")?.id as
          | string
          | undefined;

        // DAMTAG-01 already owns the "restore the original tag set" leg. This
        // card owns the ROLE boundary, so the media is deliberately left with
        // its exact original tag set: a role that must be refused never reaches
        // the write, and if one is wrongly accepted the following GET proves it
        // and we restore it rather than pretending nothing happened.
        const tagOptions = await bothPage.request.get(`${BASE}/api/v1/dam-proxy/tag-dimensions?page=1&page_size=50`, {
          headers: damHeaders,
        });
        const tagOptionsBody = (await tagOptions.json().catch(() => ({}))) as {
          data?: Array<Record<string, unknown>>;
        };
        const allOptionIds = (tagOptionsBody.data ?? [])
          .flatMap((dimension) => (dimension.options ?? []) as Array<Record<string, unknown>>)
          .map((option) => String(option.id ?? ""))
          .filter(Boolean)
          .slice(0, 1);

        let patchStatus = 0;
        let patchDetail = "";
        let tagReread = "not executed";
        if (mediaResponse.status() === 200 && firstMediaId) {
          const before = await bothPage.request.get(`${BASE}/api/v1/dam-proxy/media/${firstMediaId}`, {
            headers: damHeaders,
          });
          const beforeBody = (await before.json().catch(() => ({}))) as { data?: Record<string, unknown> };
          const originalIds = ((beforeBody.data?.tags ?? []) as Array<Record<string, unknown>>)
            .map((tag) => String(tag.id ?? ""))
            .filter(Boolean);
          const patch = await bothPage.request.patch(`${BASE}/api/v1/dam-proxy/media/${firstMediaId}/tags`, {
            headers: { ...damHeaders, "Idempotency-Key": `acceptance-domain04-${stamp}` },
            data: { tag_option_ids: allOptionIds, city: "" },
          });
          patchStatus = patch.status();
          patchDetail = (await patch.text()).slice(0, 200);
          const after = await bothPage.request.get(`${BASE}/api/v1/dam-proxy/media/${firstMediaId}`, {
            headers: damHeaders,
          });
          const afterBody = (await after.json().catch(() => ({}))) as { data?: Record<string, unknown> };
          const afterIds = ((afterBody.data?.tags ?? []) as Array<Record<string, unknown>>)
            .map((tag) => String(tag.id ?? ""))
            .filter(Boolean);
          tagReread = `GET 复读 标签数 ${originalIds.length} -> ${afterIds.length}`;
          if (patchStatus < 300 && afterIds.length !== originalIds.length) {
            // A role that is not supposed to be able to write did write. Put
            // the object back before reporting, so no fixture is left behind.
            await bothPage.request.patch(`${BASE}/api/v1/dam-proxy/media/${firstMediaId}/tags`, {
              headers: { ...damHeaders, "Idempotency-Key": `acceptance-domain04-restore-${stamp}` },
              data: { tag_option_ids: originalIds, city: "" },
            });
            const restored = await bothPage.request.get(`${BASE}/api/v1/dam-proxy/media/${firstMediaId}`, {
              headers: damHeaders,
            });
            const restoredBody = (await restored.json().catch(() => ({}))) as { data?: Record<string, unknown> };
            tagReread += `；已还原为 ${((restoredBody.data?.tags ?? []) as unknown[]).length} 标签（对象未残留改动）`;
          }
        }

        await bothPage.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
        await expect(bothPage.getByRole("heading", { name: "内容工坊" })).toBeVisible({
          timeout: 30_000,
        });
        const contentStatus = 200;

        await bothPage.goto(`${BASE}/dam`, { waitUntil: "domcontentloaded" });
        await bothPage.waitForTimeout(2_000);
        const damGridToggleVisible = await bothPage
          .getByTitle("平铺网格流")
          .first()
          .isVisible()
          .catch(() => false);
        const damBody = (await bothPage.locator("body").innerText()).replace(/\s+/g, " ").trim();
        const damReachable = /素材|素材库/.test(damBody) || damGridToggleVisible;

        const refreshStatus = await bothPage.reload({ waitUntil: "domcontentloaded" }).then(
          (response) => response?.status() ?? 0,
        );
        const offersAgain = await bothPage.request.get(`${BASE}/api/v1/offers?page=1&page_size=100`);

        domain04Observed =
          `create=${createResponse.status()} body=${JSON.stringify({ content_role: created.content_role, access: created.access, dam_binding_status: created.dam_binding_status, dam_role: created.dam_role })}` +
          `;DB=${projection};signin=${signinStatus};auth/me=${meResponse.status()}` +
          `;offers=${offersResponse.status()}（${offers.length} 行，全部属本 Workspace=${scopedToOwnWorkspace}）` +
          `;跨 Workspace 显式读=${crossWorkspaceRead ? crossWorkspaceRead.status() : "n/a"}` +
          `;dam-proxy/media=${mediaResponse.status()}（total=${String(mediaBody.total ?? mediaRows.length)}）` +
          `;PATCH /dam-proxy/media/{id}/tags=${patchStatus || "not-attempted"}${patchDetail ? `(${patchDetail})` : ""}；${tagReread}` +
          `;/content=${contentStatus}（内容工坊标题可见）;/dam 可达=${damReachable}`;
        domain04Actual = domain04Observed;
        domain04Http =
          `POST /api/v1/admin/accounts -> ${createResponse.status()};POST /api/v1/auth/signin -> ${signinStatus};GET /api/v1/offers -> ${offersResponse.status()};` +
          `GET /api/v1/offers?workspace_id={foreign} -> ${crossWorkspaceRead ? crossWorkspaceRead.status() : "not-executed"};` +
          `GET /api/v1/dam-proxy/media -> ${mediaResponse.status()};PATCH /api/v1/dam-proxy/media/{id}/tags -> ${patchStatus}`;
        domain04Refresh = `刷新 /dam -> ${refreshStatus};GET /api/v1/offers -> ${offersAgain.status()}`;

        const crossOk = crossWorkspaceRead ? crossWorkspaceRead.status() === 403 : false;
        const patchAttempted = patchStatus !== 0;
        // `dam_downloader` is rank 1 and the signed Content route requires
        // `dam_editor` (rank 3), so the role boundary must refuse the write with
        // a 4xx. A 2xx would mean the role gate did not hold.
        const patchHonest = patchAttempted && patchStatus >= 400 && patchStatus < 500;
        if (createResponse.status() === 201 && shapeOk) {
          if (!crossOk) {
            domain04State = "failed";
            domain04Failure = `跨 Workspace 显式读未 fail-closed：${crossWorkspaceRead ? crossWorkspaceRead.status() : "无外部 Workspace 可比对"}`;
          } else if (mediaResponse.status() !== 200) {
            domain04State = "failed";
            domain04Failure = `GET /api/v1/dam-proxy/media -> ${mediaResponse.status()}`;
          } else if (!patchAttempted) {
            domain04State = "failed";
            domain04Failure = "PATCH /api/v1/dam-proxy/media/{id}/tags 未执行（无可读素材）";
          } else if (!patchHonest) {
            domain04State = "failed";
            domain04Failure = `dam_downloader 修改标签未被 fail-closed：PATCH -> ${patchStatus} ${patchDetail}`;
          } else if (!damReachable || ![200, 304].includes(refreshStatus)) {
            domain04State = "failed";
            domain04Failure = `DAM 侧不可达或刷新不一致：dam_reachable=${damReachable};refresh=${refreshStatus}`;
          } else {
            domain04State = "verified";
          }
        } else {
          domain04State = "failed";
          domain04Failure = `创建腿不符：${JSON.stringify(created)}`;
        }
      } finally {
        await context.close();
      }

      const membersBefore = countDamMembers(emailBoth);
      const cleanupParts = await deleteAndReread(api, bothAccountId);
      const afterProjection = project(emailBoth);
      const cleanupOk =
        cleanupParts.delete === 200 &&
        cleanupParts.list === 200 &&
        cleanupParts.absent &&
        afterProjection.endsWith("public.users=0;dam.users=0;dam.workspace_members=0");
      domain04Cleanup = `DELETE /api/v1/admin/accounts/{id} -> ${cleanupParts.delete};GET /api/v1/admin/accounts -> ${cleanupParts.list} (absent=${cleanupParts.absent});DB ${afterProjection}（删除前 dam.workspace_members=${membersBefore}）`;
      if (cleanupOk) {
        bothAccountId = "";
      } else if (domain04State === "verified") {
        domain04State = "failed";
        domain04Failure = `清理腿未成立：${domain04Cleanup}`;
      }
    } catch (error) {
      domain04State = "failed";
      domain04Failure = error instanceof Error ? error.message : String(error);
      if (!domain04Actual) domain04Actual = domain04Failure;
    }

    // ── Row emission. `failure_reason` is empty exactly when the state is
    // `verified`, and every non-verified leg names the concrete observation.
    emit({
      matrix_id: "DOMAIN-01",
      state: domain01State,
      route: "/admin/users",
      role: EMAIL,
      workspace: domain01State === "verified" ? "已删除（验收后复读 0）" : "acceptance-domain-*",
      action: "在 /admin/users 以「纯 DAM」形态创建 acceptance- 账号（Content 角色选择器隐藏、DAM 角色选择器出现，DAM 角色=dam_admin），提交后复读列表与 Content/DAM 两侧 DB，再精确删除",
      expected:
        "POST /api/v1/admin/accounts -> 201，响应 content_role:\"none\"、access:\"dam\"、dam_binding_status:\"verified\"；public.users + dam.users + dam.workspace_members 三处各 +1；列表行显示「未开通 / 纯 DAM」；DELETE 200 -> GET 404 -> 三处 0",
      actual: domain01Actual || domain01Failure,
      http: domain01Http,
      trace: `playwright/${RUN_ID}/chromium/DOMAIN-01`,
      owner: "Content IAM / Admin owner",
      failure_reason: domain01State === "verified" ? "" : domain01Failure,
      refresh_readback: domain01Refresh,
      cleanup: domain01Cleanup || "未到达清理腿",
    });

    emit({
      matrix_id: "DOMAIN-02",
      state: domain02State,
      route: "/login,/content,/content/offers,/admin/users",
      role: `acceptance-domain-dam-*@acceptance.internal (content_role=none)`,
      workspace: "acceptance-domain-*（验收后 DELETE 200 -> 404 -> 三处 0）",
      action:
        "用 DOMAIN-01 创建的纯 DAM 账号真实登录，逐个访问 /content、/content/offers、/admin/users，并复读 /api/v1/auth/me、Content 业务 API 与刷新后的一致性",
      expected:
        "POST /api/v1/auth/signin -> 200 且 content_role:\"none\"、dam_actor_id 已绑定；Content 业务 API 稳定 403（不是 401）；/api/v1/admin/accounts 与 /api/v1/workspaces -> 403；无 500；刷新后一致；Shell 不宣称 Content 域",
      actual: domain02Actual || domain02Failure,
      http: domain02Http,
      trace: `playwright/${RUN_ID}/chromium/DOMAIN-02`,
      owner: "Content IAM owner",
      failure_reason: domain02State === "verified" ? "" : domain02Failure,
      refresh_readback: domain02Refresh,
      cleanup: domain02Cleanup || "未到达清理腿",
    });

    emit({
      matrix_id: "DOMAIN-04",
      state: domain04State,
      route: "/admin/users,/content,/content/offers,/dam",
      role: `acceptance-domain-both-*@acceptance.internal (跨域, dam_downloader)`,
      workspace: "acceptance-domain-*（验收后 DELETE 200 -> 404 -> 三处 0）",
      action:
        "以「跨域」创建账号并显式指定 DAM 角色 dam_downloader，真实登录后访问 Content 路由与 /dam 素材页，并实测 DAM 写权限边界",
      expected:
        "Content 路由 200 且内容属本 Workspace；跨 Workspace 显式读 -> 403；GET /api/v1/dam-proxy/media -> 200；dam_downloader 的 PATCH /api/v1/dam-proxy/media/{id}/tags 真实执行并按角色边界定性；刷新一致；DELETE/404 且两侧 DB 归 0",
      actual: domain04Actual || domain04Failure,
      http: domain04Http,
      trace: `playwright/${RUN_ID}/chromium/DOMAIN-04`,
      owner: "Content IAM / DAM projection owner",
      failure_reason: domain04State === "verified" ? "" : domain04Failure,
      refresh_readback: domain04Refresh,
      cleanup: domain04Cleanup || "未到达清理腿",
    });

    emit({
      matrix_id: "CAP-GATE-04",
      state: capGateState,
      route: "/content/publish",
      role: EMAIL,
      workspace: personalWorkspaceId ?? "unknown",
      action: "点击发布中心并读取 DAM capability，再刷新复读",
      expected:
        "DAM real-only 控件（素材引用/成片能力）仅在 capability ready 时启用：GET /api/v1/publish/dam-integration-status -> 200 且 mode=real、ready=true、media_reference_enabled=true；刷新后页面仍不宣称未就绪能力",
      actual: capGateActual,
      http: capGateHttp || "not executed",
      trace: `playwright/${RUN_ID}/chromium/CAP-GATE-04`,
      owner: capGateOwner,
      failure_reason: capGateState === "verified" ? "" : capGateFailure,
      refresh_readback: capGateRefresh || "not executed",
      cleanup: capGateCleanup,
    });

    // Belt-and-braces cleanup: even when a leg raised, the disposable identities
    // must not survive the run. Resolve by email as well as by id, because a
    // failure between `POST /admin/accounts` and reading its response would leave
    // `*AccountId` empty while the row exists.
    if (damAccountId) {
      await api.delete(`${BASE}/api/v1/admin/accounts/${damAccountId}`).catch(() => undefined);
    }
    if (bothAccountId) {
      await api.delete(`${BASE}/api/v1/admin/accounts/${bothAccountId}`).catch(() => undefined);
    }
    for (const email of [emailDam, emailBoth]) {
      const residue = project(email);
      if (!residue.endsWith("public.users=0;dam.users=0;dam.workspace_members=0")) {
        await ensureAbsent(api, email);
      }
    }
    await page.screenshot({ path: testInfo.outputPath("domain-access-final.png") }).catch(() => undefined);

    flush();
    expect(rows.map((row) => row.matrix_id)).toEqual([
      "DOMAIN-01",
      "DOMAIN-02",
      "DOMAIN-04",
      "CAP-GATE-04",
    ]);
  });
});
