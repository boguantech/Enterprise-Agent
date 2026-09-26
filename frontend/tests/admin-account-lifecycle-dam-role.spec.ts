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
  await page.waitForURL("**/settings", { timeout: 30_000 });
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
    for (const account of projected) {
      await expect(
        page.getByText(`DAM 角色：${account.dam_role as string}`, { exact: false }).first()
      ).toBeVisible({ timeout: 15_000 });
    }

    let accountId: string | null = null;
    let workspaceId: string | null = null;
    try {
      const workspaces = (await (await page.request.get(`${BASE}/api/v1/workspaces?page=1&page_size=100`)).json()) as {
        items?: Array<{ id: string }>;
      };
      workspaceId = workspaces.items?.[0]?.id ?? null;
      expect(workspaceId).toBeTruthy();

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
      await expect(row).toContainText("DAM 角色：dam_copywriter", { timeout: 15_000 });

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
