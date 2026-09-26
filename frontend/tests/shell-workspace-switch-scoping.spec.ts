import { expect, test, type Page } from "@playwright/test";

// SHELL-02 verification: switching Workspace in the sidebar must re-scope the
// Content pages' data, not only the request header and the sidebar label.
// Before the fix the offers page derived its scope from `me.workspace_id`, so
// the header carried the target Workspace while the query still asked for the
// identity's own Workspace.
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

test.describe.serial("SHELL-02 Workspace 切换后业务数据跟随新 Workspace", () => {
  test.skip(!PASSWORD, "需要通过 scripts/golden-acceptance.ps1 从 Golden Seed 私有卷加载账号密码");

  test("切换 Workspace 后 offers 查询跟随新 Workspace", async ({ page }) => {
    await signIn(page);

    // Discover the two Golden Workspaces through the API (same cookie).
    const listResponse = await page.request.get(`${BASE}/api/v1/workspaces?page=1&page_size=100`);
    expect(listResponse.status(), await listResponse.text()).toBe(200);
    const listBody = (await listResponse.json()) as { items?: Array<{ id: string; name: string }>; data?: Array<{ id: string; name: string }> };
    const workspaces = listBody.items ?? listBody.data ?? [];
    expect(workspaces.length).toBeGreaterThanOrEqual(2);

    const originalId = await page.evaluate(() => localStorage.getItem("current_workspace_id"));
    await page.goto(`${BASE}/content/offers`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "企业商品库" })).toBeVisible({ timeout: 20_000 });

    // Read the scope the page currently asks for.
    const [initialRequest] = await Promise.all([
      page.waitForRequest((r) => /\/api\/v1\/offers\?/.test(r.url()), { timeout: 20_000 }),
      page.reload({ waitUntil: "domcontentloaded" }),
    ]);
    const initialWorkspace = new URL(initialRequest.url()).searchParams.get("workspace_id");
    expect(initialWorkspace).toBeTruthy();

    // Pick a Workspace different from the one currently in scope.
    const target = workspaces.find((w) => w.id !== initialWorkspace);
    expect(target, "needs a second Workspace to switch to").toBeTruthy();

    try {
      await page.getByRole("button", { name: "切换工作空间" }).click();
      const option = page.locator(`[data-workspace-id="${target!.id}"]`);
      await expect(option).toBeVisible({ timeout: 15_000 });

      // The switch must re-issue the business query against the new Workspace.
      const [switchedRequest] = await Promise.all([
        page.waitForRequest((r) => /\/api\/v1\/offers\?/.test(r.url()), { timeout: 20_000 }),
        option.click(),
      ]);
      const switchedWorkspace = new URL(switchedRequest.url()).searchParams.get("workspace_id");
      const switchedHeader = switchedRequest.headers()["x-workspace-id"];
      expect(switchedWorkspace).toBe(target!.id);
      expect(switchedHeader).toBe(target!.id);

      // The scope must survive a reload: the page reads the persisted selection.
      const [afterReload] = await Promise.all([
        page.waitForRequest((r) => /\/api\/v1\/offers\?/.test(r.url()), { timeout: 20_000 }),
        page.reload({ waitUntil: "domcontentloaded" }),
      ]);
      expect(new URL(afterReload.url()).searchParams.get("workspace_id")).toBe(target!.id);
    } finally {
      // Restore the Workspace this run started from; no object was created.
      if (originalId) {
        await page.evaluate((id) => localStorage.setItem("current_workspace_id", id), originalId);
      }
    }
  });
});
