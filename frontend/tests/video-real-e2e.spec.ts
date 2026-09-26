import { test, expect } from "@playwright/test";

test("real finished video upload confirm review download", async ({ page }) => {
  const password = process.env.ACCEPTANCE_PASSWORD;
  if (!password) test.skip(true, "ACCEPTANCE_PASSWORD required");
  const email = "golden.super-admin@golden.internal";
  await page.goto("/login");
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password!);
  await page.locator("button[type=submit]").click({ force: true });
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
  const me = await page.request.get("/api/v1/auth/me");
  expect(me.status()).toBe(200);
  await page.goto("/dam/videos");
  await expect(page.getByRole("heading", { name: "成品视频" })).toBeVisible();
  await page.getByRole("button", { name: /上传成片/ }).click();
  await expect(page.getByRole("heading", { name: "上传成品视频" })).toBeVisible();
  await page.locator("#video-title").fill(`golden-e2e-${Date.now()}`);
  const scripts = page.locator("#video-associated-script option");
  await expect(scripts).not.toHaveCount(1);
  await page.locator("#video-associated-script").selectOption({ index: 1 });
  const file = "../artifacts/video-acceptance/golden-seed-e2e.mp4";
  const chooserPromise = page.waitForEvent("filechooser");
  await page.getByText("选择视频文件").click();
  const chooser = await chooserPromise;
  await chooser.setFiles(file);
  const seen: string[] = [];
  page.on("response", res => {
    const req = res.request();
    if (/upload-tasks|confirm|review-tasks|download|9000/.test(req.url())) {
      const url = new URL(req.url());
      seen.push(`${req.method()} ${url.origin}${url.pathname} ${res.status()}`);
    }
  });
  await page.getByRole("button", { name: /上传并提审/ }).click();
  await expect(page.getByText("成片上传完成，已进入审核。")).toBeVisible({ timeout: 60000 });
  // The pending row exposes its inline approve control as "通过".
  await page.getByRole("button", { name: "通过", exact: true }).first().click();
  await expect(page.getByText("成片已通过审核。")).toBeVisible({ timeout: 30000 });
  const card = page.locator("text=golden-e2e-").first();
  await expect(card).toBeVisible();
  // The row download control is an icon button whose accessible name is "下载".
  await page.locator('button[title="下载"]').first().click();
  expect(seen.some(x => x.startsWith("POST") && x.includes("upload-tasks"))).toBeTruthy();
  expect(seen.some(x => x.startsWith("POST") && x.includes("confirm"))).toBeTruthy();
  expect(seen.some(x => x.includes("review-tasks"))).toBeTruthy();
  expect(seen.some(x => x.includes("download"))).toBeTruthy();
});
