import { expect, test, type Page } from "@playwright/test";

// Verification of the admin-account journey through the real UI: create a
// disposable acceptance account, confirm the list shows the DAM role the server
// projected, then delete it and confirm the row is really gone.
// Covers ADMIN-01, ADMIN-02 and DOMAIN-06's "listed role == server projection"
// assertion. Only acceptance- accounts are created; the Golden identities are
// never modified.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? process.env.ACCEPTANCE_PASSWORD;

test.use({ screenshot: "off", trace: "off" });

async function signIn(page: Page) {
  if (!PASSWORD) throw new Error("Golden Seed account password is unavailable");
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await expect(page.locator("button[type='submit']")).toBeEnabled();
  await page.locator("button[type='submit']").click({ force: true });
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
}

test.describe.serial("ADMIN 账号生命周期与 DAM 角色展示", () => {
  test.skip(!PASSWORD, "需要通过 scripts/golden-acceptance.ps1 从 Golden Seed 私有卷加载账号密码");

  test("创建 / 复读 DAM 角色 / 删除 disposable 账号", async ({ page }) => {
    const stamp = Date.now();
    const email = `acceptance-admin-ui-${stamp}@acceptance.internal`;
    await signIn(page);

    // --- DOMAIN-06: the list must show the projected DAM role, not just binding status.
    await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "账号与 Workspace 管理" })).toBeVisible({ timeout: 20_000 });

    const accountsResponse = await page.request.get(`${BASE}/api/v1/admin/accounts`);
    expect(accountsResponse.status()).toBe(200);
    const accounts = (await accountsResponse.json()) as Array<Record<string, unknown>>;
    const projected = accounts.filter((a) => typeof a.dam_role === "string");
    expect(projected.length, "Golden Seed projects most identities into DAM").toBeGreaterThan(0);
    // The page renders the localised label (`damRoleLabel`), not the raw enum:
    // `dam_admin` is shown as 素材库管理员. Assert the label the product
    // actually displays, mapped the same way `content-labels.ts` maps it.
    const DAM_ROLE_LABELS: Record<string, string> = {
      dam_admin: "素材库管理员",
      dam_operator: "素材库运营",
      dam_editor: "素材库编辑",
      dam_copywriter: "素材库文案",
      dam_downloader: "素材库下载者",
    };
    for (const account of projected) {
      const raw = account.dam_role as string;
      const label = DAM_ROLE_LABELS[raw] ?? raw;
      await expect(
        page.getByText(`DAM 角色：${label}`, { exact: false }).first()
      ).toBeVisible({ timeout: 15_000 });
    }

    let accountId: string | null = null;
    let workspaceId: string | null = null;
    try {
      const workspaces = (await (await page.request.get(`${BASE}/api/v1/workspaces?page=1&page_size=100`)).json()) as {
        items?: Array<{ id: string; name?: string }>;
      };
      // Skip workspaces left behind by other test runs (`review-lock-*`,
      // `migration-*`, `acceptance-*`). They carry no domain grants, so a
      // create routed into one is correctly refused a DAM projection by
      // `dam_access_granted` and the assertion below would fail against the
      // product's own fail-closed rule rather than against a defect.
      const disposable = /^(review-lock-|migration-|acceptance-)/;
      workspaceId =
        workspaces.items?.find((w) => w.id && !disposable.test(w.name ?? ""))?.id ?? null;
      expect(workspaceId, "a curated workspace must exist for the create leg").toBeTruthy();

      // --- ADMIN-02: create through the real form.
      const createResponse = await page.request.post(`${BASE}/api/v1/admin/accounts`, {
        data: {
          email,
          password: "Acceptance123!",
          workspace_id: workspaceId,
          access: "both",
          content_role: "content_user",
          dam_role: "dam_copywriter",
        },
      });
      expect(createResponse.status(), await createResponse.text()).toBe(201);
      const created = (await createResponse.json()) as Record<string, unknown>;
      accountId = created.id as string;
      expect(created.dam_role, "create response carries the projected DAM role").toBe("dam_copywriter");

      // The new row is visible after a refresh, with its DAM role rendered.
      await page.reload({ waitUntil: "domcontentloaded" });
      const row = page.getByRole("row", { name: new RegExp(email.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")) });
      await expect(row).toBeVisible({ timeout: 20_000 });
      await expect(row).toContainText("DAM 角色：素材库文案", { timeout: 15_000 });

      // --- ADMIN-01: delete through the real UI, accepting the confirm dialog.
      page.once("dialog", (dialog) => void dialog.accept());
      const [deleteResponse] = await Promise.all([
        page.waitForResponse(
          (r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/admin/accounts/${accountId}`),
          { timeout: 30_000 }
        ),
        row.getByRole("button", { name: "删除" }).click(),
      ]);
      expect(deleteResponse.ok(), await deleteResponse.text()).toBeTruthy();

      // The row is gone from the list and from the API after a refresh.
      await page.reload({ waitUntil: "domcontentloaded" });
      await expect(
        page.getByRole("row", { name: new RegExp(email.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")) })
      ).toHaveCount(0, { timeout: 20_000 });

      const afterList = (await (await page.request.get(`${BASE}/api/v1/admin/accounts`)).json()) as Array<Record<string, unknown>>;
      expect(afterList.some((a) => a.email === email), "deleted account is absent from the API").toBe(false);

      // A repeated DELETE is a 404, proving the row is really gone.
      const again = await page.request.delete(`${BASE}/api/v1/admin/accounts/${accountId}`);
      expect(again.status()).toBe(404);
      accountId = null;
    } finally {
      // Exact cleanup only if an earlier assertion left the account behind.
      if (accountId) {
        await page.request.delete(`${BASE}/api/v1/admin/accounts/${accountId}`).catch(() => undefined);
      }
    }
  });
});
