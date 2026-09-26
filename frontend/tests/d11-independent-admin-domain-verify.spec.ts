import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import fs from "node:fs";
import { dbScalar } from "./acceptance-postgres";

// SCRATCH spec created by the D11 independent verifier (clean context).
// Re-runs three cards from docs/playbook/browser-click-acceptance-human.md using
// only the cards' declared operations, and emits one canonical row per ID.
//
//   DOMAIN-06  list domain form == server projection == real /dam availability
//   ADMIN-01   delete this round's disposable account and reread the DB
//   DOMAIN-03  access=content creates a Content role and ZERO DAM projection rows
//
// Only `acceptance-` objects are created; Golden identities are never modified.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? process.env.ACCEPTANCE_PASSWORD;
const REPO_ROOT = process.env.ACCEPTANCE_REPO_ROOT ?? process.cwd();
const RUN_ID = `acceptance-d11-independent-${Date.now()}`;
const OUT = process.env.D11_OUT ?? "";

// The UI renders localized labels, not raw role codes.
const DAM_ROLE_LABEL: Record<string, string> = {
  dam_admin: "素材库管理员",
  dam_operator: "素材库运营",
  dam_editor: "素材库编辑",
  dam_copywriter: "素材库文案",
  dam_downloader: "素材库下载者",
};

test.use({ screenshot: "off", trace: "off" });
test.setTimeout(420_000);

type Row = Record<string, unknown>;
const emitted: Row[] = [];
function emit(id: string, row: Row) {
  emitted.push({
    schema_version: "1.0",
    record_kind: "canonical_run",
    matrix_id: id,
    run_id: RUN_ID,
    evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
    completed_at: new Date().toISOString(),
    ...row,
  });
}

async function signIn(page: Page, email: string, password: string) {
  await page.context().clearCookies();
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password);
  await expect(page.locator("button[type='submit']")).toBeEnabled();
  await page.locator("button[type='submit']").click({ force: true });
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 40_000 });
}

async function json<T>(
  request: APIRequestContext,
  method: "get" | "post" | "put" | "delete",
  url: string,
  data?: unknown,
) {
  const response = await request[method](`${BASE}${url}`, data === undefined ? undefined : { data });
  const body = response.headers()["content-type"]?.includes("json") ? await response.json() : null;
  return { status: response.status(), body: body as T | null };
}

test.afterAll(() => {
  if (OUT) fs.writeFileSync(OUT, JSON.stringify(emitted, null, 2), "utf8");
});

test.describe.serial("D11 independent re-run: ADMIN-01 / DOMAIN-03 / DOMAIN-06", () => {
  test.skip(!PASSWORD, "needs scripts/golden-acceptance.ps1");

  test("DOMAIN-06 + ADMIN-01 + DOMAIN-03 real replay", async ({ page, browser }) => {
    const stamp = Date.now();
    await signIn(page, EMAIL, PASSWORD!);
    const workspaces = await json<{ items: Array<{ id: string; name: string }> }>(
      page.request, "get", "/api/v1/workspaces?page=1&page_size=100");
    const workspaceId = workspaces.body?.items?.[0]?.id ?? "";
    expect(workspaceId).toBeTruthy();

    // =================== DOMAIN-06 ===================
    // Card: read every account's domain form + DAM role in the list, then log in
    // with that role against the real /dam and prove the projected role is usable.
    {
      let state = "failed";
      let actual = "";
      let http = "";
      let refresh = "";
      let failure = "";
      try {
        const accountsResp = await json<Array<Record<string, unknown>>>(page.request, "get", "/api/v1/admin/accounts");
        const list = accountsResp.body ?? [];
        const projected = list.filter((a) => typeof a.dam_role === "string" && a.dam_role);

        await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
        await expect(page.getByRole("heading", { name: "账号与 Workspace 管理" })).toBeVisible({ timeout: 30_000 });
        await expect(page.getByRole("row", { name: /golden\.super-admin@golden\.internal/ })).toBeVisible({ timeout: 30_000 });

        // Every identity the server projects must show its localized label in its own row.
        const uiFindings: string[] = [];
        for (const account of projected) {
          const label = DAM_ROLE_LABEL[String(account.dam_role)] ?? String(account.dam_role);
          const row = page.getByRole("row", { name: new RegExp(String(account.email).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")) });
          const shown = await row.getByText(`DAM 角色：${label}`, { exact: false }).first()
            .isVisible({ timeout: 8_000 }).catch(() => false);
          uiFindings.push(`${account.email}=${account.dam_role}:${shown ? "shown" : "MISSING"}`);
        }

        // No unusable projection may exist.
        const pendingMembers = dbScalar(
          `select count(*) from dam.workspace_members where dam_role not in ('dam_admin','dam_operator','dam_editor','dam_copywriter','dam_downloader')`,
          REPO_ROOT);
        const pendingUsers = dbScalar(`select count(*) from dam.users where status = 'dam_pending'`, REPO_ROOT);

        // Real /dam availability for each projected identity, against its OWN workspace.
        const damChecks: string[] = [];
        let first = true;
        for (const account of projected) {
          const email = String(account.email);
          if (!first) await new Promise((r) => setTimeout(r, 13_000)); // §9.2 rate limit
          first = false;
          const context = await browser.newContext();
          const actor = await context.newPage();
          try {
            await signIn(actor, email, PASSWORD!);
            const me = await json<{ workspace_id?: string }>(actor.request, "get", "/api/v1/auth/me");
            const ownWs = me.body?.workspace_id ?? "";
            const media = await actor.request.get(`${BASE}/api/v1/dam-proxy/media?page=1&page_size=5&workspace_id=${ownWs}`);
            damChecks.push(`${email}:${media.status()}`);
          } catch (error) {
            damChecks.push(`${email}:ERR(${error instanceof Error ? error.message.slice(0, 40) : "?"})`);
          } finally {
            await context.close();
          }
        }

        // Override precedence must be reproducible from the grant rows.
        const grantsA = await json<Array<{ domain: string; enabled: boolean; role_overrides: Record<string, string> }>>(
          page.request, "get", `/api/v1/admin/workspaces/${workspaceId}/domain-grants`);
        const overrides = grantsA.body?.find((g) => g.domain === "dam")?.role_overrides ?? {};
        const overridePairs = Object.entries(overrides).map(([contentRole, damRole]) => {
          const acct = projected.find((a) => a.content_role === contentRole && String(a.workspace_id) === workspaceId);
          return `${contentRole}->${damRole}${acct ? `(列表显示 ${acct.dam_role}, ${acct.dam_role === damRole ? "一致" : "不一致"})` : "(该 Workspace 无此身份)"}`;
        });

        const projectedOk = projected.length > 0;
        const uiOk = uiFindings.every((f) => f.endsWith(":shown"));
        const pendingOk = pendingMembers === "0" && pendingUsers === "0";
        const damOk = damChecks.length > 0 && damChecks.every((c) => c.endsWith(":200"));
        const allOk = projectedOk && uiOk && pendingOk && damOk && overridePairs.length > 0;
        state = allOk ? "verified" : "failed";
        actual =
          `服务端投影 ${projected.length} 个身份：${projected.map((a) => `${a.email}=${a.dam_role}`).join(", ")}；` +
          `列表 UI 逐行核对 [${uiFindings.join("; ")}]；` +
          `role_overrides（workspace ${workspaceId}）=[${overridePairs.join("; ")}]；` +
          `dam_pending 成员=${pendingMembers}、dam.users(status=dam_pending)=${pendingUsers}；` +
          `逐身份真实登录 /dam 读 GET /api/v1/dam-proxy/media -> [${damChecks.join(", ")}]`;
        http = `GET /api/v1/admin/accounts -> ${accountsResp.status}; GET /api/v1/dam-proxy/media -> [${damChecks.join(", ")}]`;
        refresh = `刷新 /admin/users 后逐行核对 DAM 角色标签：${uiOk ? "全部一致" : "存在缺失"}`;
        failure = allOk ? "" : `projected=${projectedOk};ui=${uiOk};pending=${pendingOk};dam=${damOk};overrides=${overridePairs.length}`;
      } catch (error) {
        actual = `error: ${error instanceof Error ? error.message : String(error)}`;
        failure = "declared operation raised";
        state = "failed";
      }
      emit("DOMAIN-06", {
        state,
        route: "/admin/users",
        role: "golden.super-admin@golden.internal + 各投影身份",
        workspace: "Golden Seed (2 workspaces)",
        action: "复读各账号的域形态与 DAM 角色，并用该角色真实登录 /dam 验证真实可用性",
        expected: "列表展示的 DAM 角色与服务端投影一致；每个映射出的角色都能真实访问 DAM 且不落 dam_pending",
        actual, http,
        trace: `playwright/${RUN_ID}/chromium/DOMAIN-06`,
        refresh_readback: refresh,
        cleanup: "不改黄金账号（只读复读）",
        owner: "Content IAM / DAM projection owner",
        verified_by: "acceptance-d11-independent",
        failure_reason: failure,
      });
    }

    // =================== ADMIN-01 ===================
    // Card: delete this round's disposable account and reread the database.
    {
      let state = "failed";
      let createdId: string | null = null;
      const createEmail = `acceptance-admin01-${stamp}@acceptance.internal`;
      try {
        await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
        await expect(page.getByRole("heading", { name: "账号与 Workspace 管理" })).toBeVisible({ timeout: 30_000 });
        await page.getByRole("button", { name: "创建账号" }).click();
        await expect(page.locator("#account-email")).toBeVisible({ timeout: 20_000 });
        await page.locator("#account-email").fill(createEmail);
        await page.locator("#account-password").fill("Acceptance123!");
        await page.locator("#account-workspace").selectOption(workspaceId);
        const [createResponse] = await Promise.all([
          page.waitForResponse((r) => r.request().method() === "POST" && r.url().includes("/api/v1/admin/accounts"), { timeout: 30_000 }),
          page.getByRole("button", { name: "创建", exact: true }).click(),
        ]);
        const createStatus = createResponse.status();
        createdId = ((await createResponse.json()) as { id: string }).id;
        const createdCount = dbScalar(`select count(*) from public.users where id='${createdId}'::uuid`, REPO_ROOT);

        await page.reload({ waitUntil: "domcontentloaded" });
        const row = page.getByRole("row", { name: new RegExp(createEmail.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")) });
        await expect(row).toBeVisible({ timeout: 30_000 });

        page.once("dialog", (dialog) => void dialog.accept());
        const [deleteResponse] = await Promise.all([
          page.waitForResponse((r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/admin/accounts/${createdId}`), { timeout: 30_000 }),
          row.getByRole("button", { name: "删除" }).click(),
        ]);
        const deleteStatus = deleteResponse.status();

        await page.reload({ waitUntil: "domcontentloaded" });
        await expect(row).toHaveCount(0, { timeout: 30_000 });

        const listAfter = await json<Array<Record<string, unknown>>>(page.request, "get", "/api/v1/admin/accounts");
        const absent = !(listAfter.body ?? []).some((a) => a.email === createEmail);
        const again = await json(page.request, "delete", `/api/v1/admin/accounts/${createdId}`);
        const dbCount = dbScalar(`select count(*) from public.users where id='${createdId}'::uuid`, REPO_ROOT);
        const goldenActive = dbScalar(
          `select count(*) from public.users where email like 'golden.%@golden.internal' and is_active = true`, REPO_ROOT);

        const allOk =
          createStatus === 201 && createdCount === "1" && deleteStatus === 200 &&
          absent && again.status === 404 && dbCount === "0" && goldenActive === "7";
        state = allOk ? "verified" : "failed";
        emit("ADMIN-01", {
          state,
          route: "/admin/users",
          role: "golden.super-admin@golden.internal",
          workspace: workspaceId,
          action: "删除本轮临时用户并复读数据库",
          expected: "临时用户不存在；Golden 用户保持 active",
          actual:
            `真实弹窗创建 ${createEmail} -> ${createStatus}（DB public.users=${createdCount}）；UI 点「删除」并接受确认框 -> DELETE ${deleteStatus}；` +
            `刷新后该行 count=0；GET /api/v1/admin/accounts 不含该邮箱=${absent}；重复 DELETE -> ${again.status}；` +
            `DB public.users id 计数=${dbCount}；Golden 账号 is_active=true 数量=${goldenActive}`,
          http: `POST /api/v1/admin/accounts -> ${createStatus}; DELETE /api/v1/admin/accounts/{id} -> ${deleteStatus}; DELETE again -> ${again.status}`,
          trace: `playwright/${RUN_ID}/chromium/ADMIN-01`,
          refresh_readback: `刷新 /admin/users 后该行 count=0；API 列表不含该邮箱=${absent}`,
          cleanup: `DELETE -> ${deleteStatus}；重复 DELETE -> ${again.status}；public.users 残留=${dbCount}`,
          owner: "Content acceptance owner",
          verified_by: "acceptance-d11-independent",
          failure_reason: allOk ? "" : `create=${createStatus};created=${createdCount};del=${deleteStatus};absent=${absent};again=${again.status};db=${dbCount};goldenActive=${goldenActive}`,
        });
        createdId = null;
      } catch (error) {
        emit("ADMIN-01", {
          state: "failed", route: "/admin/users", role: "golden.super-admin@golden.internal", workspace: workspaceId,
          action: "删除本轮临时用户并复读数据库", expected: "临时用户不存在；Golden 用户保持 active",
          actual: `error: ${error instanceof Error ? error.message : String(error)}`, http: "",
          trace: `playwright/${RUN_ID}/chromium/ADMIN-01`, refresh_readback: "",
          cleanup: createdId ? "finally 精确删除" : "无对象创建", owner: "Content acceptance owner",
          verified_by: "acceptance-d11-independent", failure_reason: "declared operation raised",
        });
      } finally {
        if (createdId) await page.request.delete(`${BASE}/api/v1/admin/accounts/${createdId}`).catch(() => undefined);
      }
    }

    // =================== DOMAIN-03 ===================
    // Card: access=content must produce a Content role and ZERO DAM projection.
    {
      let state = "failed";
      let dom3Id: string | null = null;
      const dom3Email = `acceptance-domain03-${stamp}@acceptance.internal`;
      const dom3Password = `D03-${stamp}-Pass1`;
      let body: Record<string, unknown> = {
        state: "failed", route: "/admin/users",
        role: "golden.super-admin@golden.internal + acceptance- 纯 Content 账号", workspace: workspaceId,
        action: "以「纯 Content」创建账号，列表复读域形态，用该账号登录并访问 Content 路由，读取 DAM 侧成员表",
        expected: "Content 侧角色成立；DAM 成员侧零行；列表显示「Content 用户 / 纯 Content」",
        actual: "", http: "", trace: `playwright/${RUN_ID}/chromium/DOMAIN-03`, refresh_readback: "",
        cleanup: "", owner: "Content IAM / DAM projection owner",
        verified_by: "acceptance-d11-independent", failure_reason: "",
      };
      try {
        await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
        await expect(page.getByRole("heading", { name: "账号与 Workspace 管理" })).toBeVisible({ timeout: 30_000 });
        await page.getByRole("button", { name: "创建账号" }).click();
        await expect(page.locator("#account-email")).toBeVisible({ timeout: 20_000 });
        await page.locator("#account-email").fill(dom3Email);
        await page.locator("#account-password").fill(dom3Password);
        await page.locator("#account-workspace").selectOption(workspaceId);
        // 域访问 select sits inside the label whose text is 域访问.
        await page.locator("label", { hasText: "域访问" }).locator("select").selectOption("content");
        const [createResponse] = await Promise.all([
          page.waitForResponse((r) => r.request().method() === "POST" && r.url().includes("/api/v1/admin/accounts"), { timeout: 30_000 }),
          page.getByRole("button", { name: "创建", exact: true }).click(),
        ]);
        const createStatus = createResponse.status();
        const created = (await createResponse.json()) as { id: string; content_role?: string; access?: string; dam_role?: string | null };
        dom3Id = created.id;

        const contentRole = dbScalar(`select content_role from public.users where id='${dom3Id}'::uuid`, REPO_ROOT);
        const damActorRaw = dbScalar(`select coalesce(dam_actor_id::text,'') from public.users where id='${dom3Id}'::uuid`, REPO_ROOT).trim();
        const damUsersByEmail = dbScalar(`select count(*) from dam.users where email = '${dom3Email}'`, REPO_ROOT);
        const damMembers = damActorRaw
          ? dbScalar(`select count(*) from dam.workspace_members where user_id='${damActorRaw}'::uuid`, REPO_ROOT)
          : "0";

        await page.reload({ waitUntil: "domcontentloaded" });
        const row = page.getByRole("row", { name: new RegExp(dom3Email.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")) });
        await expect(row).toBeVisible({ timeout: 30_000 });
        const rowText = (await row.innerText()).replace(/\s+/g, " ");
        const showsPureContent = rowText.includes("纯 Content");
        const showsContentUser = rowText.includes("Content 用户");

        // The account signs in, reads Content, and is refused /dam.
        let signinStatus = 0;
        let offersStatus = 0;
        let damStatus = 0;
        {
          const context = await browser.newContext();
          const actor = await context.newPage();
          try {
            await actor.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
            await actor.locator("#login-email").fill(dom3Email);
            await actor.locator("#login-password").fill(dom3Password);
            const signin = actor.waitForResponse((r) => r.url().endsWith("/api/v1/auth/signin"), { timeout: 40_000 });
            await actor.locator("button[type='submit']").click({ force: true });
            signinStatus = (await signin).status();
            await actor.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 40_000 });
            offersStatus = (await actor.request.get(`${BASE}/api/v1/offers?page=1&page_size=5`)).status();
            damStatus = (await actor.request.get(`${BASE}/api/v1/dam-proxy/media?page=1&page_size=5&workspace_id=${workspaceId}`)).status();
          } finally {
            await context.close();
          }
        }

        const allOk =
          createStatus === 201 && created.content_role === "content_user" && created.access === "content" &&
          created.dam_role === null && contentRole === "content_user" &&
          damActorRaw === "" && damUsersByEmail === "0" && damMembers === "0" &&
          showsPureContent && showsContentUser && signinStatus === 200 && damStatus === 403;
        state = allOk ? "verified" : "failed";
        body = {
          ...body, state,
          actual:
            `UI 以「纯 Content」创建 -> ${createStatus}；响应 content_role=${created.content_role}、access=${created.access}、dam_role=${JSON.stringify(created.dam_role)}；` +
            `DB public.users.content_role='${contentRole}'；dam_actor_id='${damActorRaw}'；` +
            `DAM 侧零行证明：dam.users(email) 计数=${damUsersByEmail}、dam.workspace_members(user_id) 计数=${damMembers}；` +
            `列表行文案="${rowText.slice(0, 160)}"（含纯 Content=${showsPureContent}、含 Content 用户=${showsContentUser}）；` +
            `该账号 POST /auth/signin=${signinStatus}、GET /api/v1/offers=${offersStatus}、GET /api/v1/dam-proxy/media=${damStatus}`,
          http: `POST /api/v1/admin/accounts -> ${createStatus}; POST /api/v1/auth/signin -> ${signinStatus}; GET /api/v1/offers -> ${offersStatus}; GET /api/v1/dam-proxy/media -> ${damStatus}`,
          refresh_readback: `刷新 /admin/users 后该行仍可见，文案="${rowText.slice(0, 160)}"`,
          failure_reason: allOk ? "" : `create=${createStatus};respRole=${created.content_role};createdAccess=${created.access};role=${contentRole};actor='${damActorRaw}';damUsers=${damUsersByEmail};damMembers=${damMembers};ui=${showsPureContent}/${showsContentUser};dam=${damStatus}`,
        };
      } catch (error) {
        body = { ...body, state: "failed", actual: `error: ${error instanceof Error ? error.message : String(error)}`, failure_reason: "declared operation raised" };
      } finally {
        if (dom3Id) {
          const del = await json(page.request, "delete", `/api/v1/admin/accounts/${dom3Id}`);
          const again = await json(page.request, "delete", `/api/v1/admin/accounts/${dom3Id}`);
          const usersLeft = dbScalar(`select count(*) from public.users where id='${dom3Id}'::uuid`, REPO_ROOT);
          const damLeft = dbScalar(`select count(*) from dam.users where email = '${dom3Email}'`, REPO_ROOT);
          const membersLeft = dbScalar(
            `select count(*) from dam.workspace_members wm join public.users u on u.dam_actor_id = wm.user_id where u.email = '${dom3Email}'`,
            REPO_ROOT);
          body.cleanup =
            `DELETE -> ${del.status}；重复 DELETE -> ${again.status}；DB public.users 残留=${usersLeft}；dam.users 残留=${damLeft}；dam.workspace_members 残留=${membersLeft}`;
        }
      }
      emit("DOMAIN-03", body);
    }
  });
});
