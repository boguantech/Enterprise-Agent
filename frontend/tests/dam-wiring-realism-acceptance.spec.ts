import { test, expect } from "@playwright/test";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "";

/**
 * Smoke for the W4–W16 realism pass: the reworked DAM pages must still render
 * with the fabricated fields removed (no undefined reads, no application
 * error), and the removed claims must not reappear.
 */
test("reworked DAM pages render without fabricated content or runtime errors", async ({ page }) => {
  test.skip(!PASSWORD, "ACCEPTANCE_PASSWORD required");
  test.setTimeout(180_000);

  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(`pageerror: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console: ${message.text()}`);
  });

  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await page.locator("button[type='submit']").click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });

  for (const [path, heading] of [
    ["/dam", "素材中台"],
    ["/dam/scripts", "拍摄脚本"],
    ["/dam/audits", "审核中心"],
  ] as const) {
    await page.goto(`${BASE}${path}`, { waitUntil: "domcontentloaded" });
    await expect(
      page.getByRole("heading", { name: new RegExp(heading) }).first(),
      `${path} must render its heading`,
    ).toBeVisible({ timeout: 30_000 });
    const body = await page.locator("body").innerText();
    expect(body, `${path} must not render an application error`).not.toMatch(
      /Application error|Internal Server Error/i,
    );
    expect(body, `${path} must not claim a cover image it cannot show`).not.toMatch(/仅展示封面图/);
    expect(body, `${path} must not claim a ready download channel`).not.toMatch(/成片下载通道已就绪/);
  }

  expect(problems, `browser errors: ${problems.join(" | ")}`).toEqual([]);
});
