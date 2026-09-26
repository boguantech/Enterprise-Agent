import { test, expect } from "@playwright/test";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.source-admin@golden.internal";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "";

/**
 * Real click-through of the media tagging surface: the AI tab must show the
 * persisted tag set plus the real AI tagging status, the picker must load the
 * live catalog, and saving must round-trip through the signed proxy.
 */
test("media detail tags are edited and AI tagging status comes from the backend", async ({ page }) => {
  test.skip(!PASSWORD, "ACCEPTANCE_PASSWORD required");
  test.setTimeout(120_000);

  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await page.locator("button[type='submit']").click();
  await page.waitForURL(/\/settings(?:\?|$)/, { timeout: 30_000 });

  await page.goto(`${BASE}/dam`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "素材中台" })).toBeVisible({ timeout: 20_000 });
  await page.getByTitle("平铺网格流").click();

  const infoButtons = page.getByTitle("查看属性与关联脚本");
  await expect(infoButtons.first()).toBeVisible({ timeout: 20_000 });
  await infoButtons.first().click();
  await expect(page.getByRole("button", { name: "AI 智能打标" })).toBeVisible({ timeout: 10_000 });
  await page.getByRole("button", { name: "AI 智能打标" }).click();

  // The panel must state the real write contract, not a read-only claim.
  await expect(page.getByText(/人工标签由你在此选择并保存/)).toBeVisible({ timeout: 15_000 });
  // AI tagging status is read from the backend and rendered with a real label.
  await expect(
    page.getByText(/未请求打标|等待打标|正在打标|打标完成|打标失败/)
  ).toBeVisible({ timeout: 20_000 });

  // The picker loads the live catalog and saving round-trips.
  await page.getByRole("button", { name: /添加标签/ }).click();
  const optionButton = page.getByRole("button", { name: /^acceptance-tag-option$/ }).first();
  await expect(optionButton).toBeVisible({ timeout: 15_000 });
  await optionButton.click();
  await page.getByRole("button", { name: "保存标签" }).click();
  await expect(page.getByText("素材标签已保存。")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText(/acceptance-tag-/).first()).toBeVisible({ timeout: 10_000 });
});
