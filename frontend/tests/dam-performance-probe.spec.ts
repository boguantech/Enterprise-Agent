import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

// Temporary probe for T-20261027-04. Remove this file and its output after
// 2026-10-30 once the three-day production observation is complete.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "";

test("temporary DAM first-load performance probe", async ({ page }) => {
  test.skip(!PASSWORD, "需要真实 Cookie 登录凭据后运行三天观测探针");
  const requests: Array<{ path: string; startedAt: number }> = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/dam-proxy/")) {
      requests.push({ path: new URL(request.url()).pathname, startedAt: Date.now() });
    }
  });

  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await page.locator("button[type='submit']").click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });

  const startedAt = Date.now();
  await page.goto(`${BASE}/dam`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "素材中台" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/文件素材|该目录暂空|暂无匹配的素材文件/).first()).toBeVisible({ timeout: 30_000 });
  const finishedAt = Date.now();
  const navigation = await page.evaluate(() => {
    const entry = performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming | undefined;
    return entry ? { domContentLoaded: entry.domContentLoadedEventEnd, loadEvent: entry.loadEventEnd } : null;
  });
  const result = {
    capturedAt: new Date().toISOString(),
    firstContentMs: finishedAt - startedAt,
    navigation,
    damRequests: requests,
  };
  const outputDir = process.env.ISSUE_PERF_OUTPUT ?? path.resolve(process.cwd(), "../temp/data/issues/2026-10-27/perf");
  fs.mkdirSync(outputDir, { recursive: true });
  fs.writeFileSync(path.join(outputDir, `dam-first-load-${Date.now()}.json`), JSON.stringify(result, null, 2));
  expect(result.firstContentMs).toBeGreaterThanOrEqual(0);
});
