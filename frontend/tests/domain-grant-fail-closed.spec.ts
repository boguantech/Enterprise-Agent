import { expect, test, type Page } from "@playwright/test";

// DOMAIN-05 verification: when a Workspace does not sell a domain, EVERY account
// in that Workspace must fail closed for it -- including its administrator --
// and the other domain plus local CRUD must keep working. The switch is driven
// through the real /admin/users UI, and the Workspace is restored in `finally`.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const PASSWORD = process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? process.env.ACCEPTANCE_PASSWORD;

const SUPER = "golden.super-admin@golden.internal";
const SOURCE_ADMIN = "golden.source-admin@golden.internal";
const SOURCE_USER = "golden.source-user@golden.internal";

test.use({ screenshot: "off", trace: "off" });
// Three real sign-ins plus the fail-closed probes exceed the 30s default.
test.setTimeout(180_000);

async function signIn(page: Page, email: string, previousSignInAt = 0) {
  if (!PASSWORD) throw new Error("Golden Seed account password is unavailable");
  // §9.2: signin is rate limited to 5 per 60s per client IP, so pace real logins.
  const waitMs = 13_000 - (Date.now() - previousSignInAt);
  if (previousSignInAt && waitMs > 0) await page.waitForTimeout(waitMs);
  await page.context().clearCookies();
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(PASSWORD);
  await expect(page.locator("button[type='submit']")).toBeEnabled();
  await page.locator("button[type='submit']").click({ force: true });
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
  return Date.now();
}

test.describe.serial("DOMAIN-05 未售出的域对该 Workspace 全员 fail-closed", () => {
  test.skip(!PASSWORD, "需要通过 scripts/golden-acceptance.ps1 从 Golden Seed 私有卷加载账号密码");

  test("撤回 DAM 域后全角色 403，且 Content 域不受影响，恢复后复读", async ({ page, browser }) => {
    await signIn(page, SUPER);
    let lastSignIn = Date.now();

    // The source Workspace is the one the source-admin/source-user identities live in.
    const me = (await (await page.request.get(`${BASE}/api/v1/auth/me`)).json()) as { workspace_id: string };
    const workspaces = (await (await page.request.get(`${BASE}/api/v1/workspaces?page=1&page_size=100`)).json()) as {
      items: Array<{ id: string; name: string }>;
    };
    const source = workspaces.items.find((w) => w.id === me.workspace_id);
    expect(source, "the super-admin's own Workspace must be resolvable").toBeTruthy();
    const workspaceId = source!.id;

    const grantsBefore = (await (
      await page.request.get(`${BASE}/api/v1/admin/workspaces/${workspaceId}/domain-grants`)
    ).json()) as Array<{ domain: string; enabled: boolean }>;
    const damBefore = grantsBefore.find((g) => g.domain === "dam")?.enabled ?? false;
    const contentBefore = grantsBefore.find((g) => g.domain === "content")?.enabled ?? false;
    expect(damBefore, "precondition: the Workspace must currently sell DAM").toBe(true);
    expect(contentBefore, "precondition: the Workspace must currently sell Content").toBe(true);

    // The switch is reachable from the product surface.
    await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
    const damToggle = page.getByRole("button", { name: `${source!.name} 素材资产域` });
    await expect(damToggle).toBeVisible({ timeout: 20_000 });
    await expect(damToggle).toHaveAttribute("aria-pressed", "true");

    try {
      const [putResponse] = await Promise.all([
        page.waitForResponse(
          (r) => r.request().method() === "PUT" && r.url().includes(`/domain-grants/dam`),
          { timeout: 30_000 }
        ),
        damToggle.click(),
      ]);
      expect(putResponse.ok(), await putResponse.text()).toBeTruthy();
      await expect(damToggle).toHaveAttribute("aria-pressed", "false", { timeout: 15_000 });

      const afterWithdraw = (await (
        await page.request.get(`${BASE}/api/v1/admin/workspaces/${workspaceId}/domain-grants`)
      ).json()) as Array<{ domain: string; enabled: boolean }>;
      expect(afterWithdraw.find((g) => g.domain === "dam")?.enabled).toBe(false);

      // Every role in the Workspace -- including its administrator -- is refused,
      // and the domain that is still sold keeps working.
      for (const email of [SOURCE_ADMIN, SOURCE_USER]) {
        const context = await browser.newContext();
        const actorPage = await context.newPage();
        try {
          lastSignIn = await signIn(actorPage, email, lastSignIn);
          const dam = await actorPage.request.get(`${BASE}/api/v1/dam-proxy/media`);
          expect(dam.status(), `${email} must be refused for the withdrawn DAM domain`).toBe(403);
          const content = await actorPage.request.get(`${BASE}/api/v1/offers?page=1&page_size=5`);
          expect(content.status(), `${email} must keep working for the still-sold Content domain`).toBe(200);
        } finally {
          await context.close();
        }
      }
    } finally {
      // Restore the domain this run withdrew.
      const restore = await page.request.put(
        `${BASE}/api/v1/admin/workspaces/${workspaceId}/domain-grants/dam`,
        { data: { enabled: true } }
      );
      expect(restore.ok(), "the withdrawn domain must be restorable").toBeTruthy();
      const restored = (await (
        await page.request.get(`${BASE}/api/v1/admin/workspaces/${workspaceId}/domain-grants`)
      ).json()) as Array<{ domain: string; enabled: boolean }>;
      expect(restored.find((g) => g.domain === "dam")?.enabled).toBe(true);
    }
  });
});
