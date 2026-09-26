import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const COMMENT_OFFER_ID = "6aa48102-3bfa-4a69-863e-7c0fecf9c9f6";
const EVIDENCE_DIR = path.resolve(__dirname, "../../output/playwright/content-surface-clarity");

type ApiRow = Record<string, unknown>;
type PageRows = { items?: ApiRow[]; data?: ApiRow[] };

async function signIn(page: Page) {
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  const [response] = await Promise.all([
    page.waitForResponse((candidate) => candidate.request().method() === "POST" && candidate.url().endsWith("/api/v1/auth/signin")),
    page.locator("button[type='submit']").click(),
  ]);
  expect(response.status()).toBe(200);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
}

async function resolveOfferId(page: Page) {
  const commented = await page.request.get(`${BASE}/api/v1/offers/${COMMENT_OFFER_ID}`);
  if (commented.ok()) return COMMENT_OFFER_ID;
  const response = await page.request.get(`${BASE}/api/v1/offers?page=1&page_size=1`);
  expect(response.ok()).toBeTruthy();
  const body = (await response.json()) as PageRows;
  const id = (body.items ?? body.data ?? [])[0]?.id;
  expect(typeof id).toBe("string");
  return id as string;
}

async function expectNoDocumentOverflow(page: Page) {
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth);
}

test("Content clarity comments stay true across desktop and narrow pages", async ({ page }) => {
  test.setTimeout(180_000);
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  await signIn(page);
  const offerId = await resolveOfferId(page);

  for (const viewport of [
    { name: "desktop", width: 1440, height: 900 },
    { name: "narrow", width: 390, height: 800 },
  ] as const) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });

    await page.goto(`${BASE}/content`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "内容工坊" })).toBeVisible();
    await expect(page.getByTestId("creation-filters")).toBeVisible();
    await expect(page.getByTestId("review-batch-picker")).toHaveCount(0);
    await expect(page.getByText("当前使用兼容审核流程，确认后可前往发布中心继续处理。", { exact: true })).toHaveCount(0);
    await page.getByRole("button", { name: "发布前确认", exact: true }).click();
    await expect(page.getByTestId("creation-filters")).toHaveCount(0);
    await expect(page.getByTestId("review-batch-picker")).toBeVisible();
    const strategyLinks = page.getByRole("link", { name: /打开策略仿真/ });
    if (await strategyLinks.count()) {
      await expect(strategyLinks).toBeVisible();
      await expect(page.getByText(/内容级预估回报/)).toBeVisible();
    }
    await page.getByRole("button", { name: "审核队列", exact: true }).click();
    await expect(page.getByTestId("creation-filters")).toHaveCount(0);
    await expect(page.getByTestId("review-batch-picker")).toHaveCount(0);
    await expect(page.getByText("最近审核", { exact: true })).toHaveCount(0);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, `content-workbench-${viewport.name}.png`), fullPage: true });

    await page.goto(`${BASE}/content/offers/${offerId}?tab=strategy`, { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "策略", exact: true }).click();
    await expect(page.getByText("创作准备", { exact: true })).toBeVisible();
    await expect(page.getByText("已选知识", { exact: true })).toBeVisible();
    await expect(page.getByText("已选素材", { exact: true })).toBeVisible();
    await expect(page.getByText("已有选题", { exact: true })).toBeVisible();
    for (const groupName of ["已绑定知识", "已绑定素材", "推荐绑定知识", "推荐绑定素材"]) {
      const group = page.getByRole("region", { name: groupName, exact: true });
      await expect(group).toBeVisible();
      await expect(group).not.toHaveClass(/rounded-lg/);
    }
    await expect(page.getByText(/知识覆盖|素材覆盖|生成就绪/)).toHaveCount(0);
    await expectNoDocumentOverflow(page);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, `offer-strategy-${viewport.name}.png`), fullPage: true });

    const assetsResponse = await page.request.get(
      `${BASE}/api/v1/assets/search?scope_type=offer&scope_id=${offerId}&page=1&page_size=12`,
    );
    expect(assetsResponse.ok()).toBeTruthy();
    const assets = (await assetsResponse.json()) as PageRows;
    const videoCount = (assets.items ?? assets.data ?? []).filter((item) => item.asset_type === "video").length;
    await page.getByRole("button", { name: "素材", exact: true }).click();
    await expect(page.getByRole("heading", { name: "商品素材" })).toBeVisible();
    await expect(page.getByRole("button", { name: "查看视频分段" })).toHaveCount(videoCount);
    await expect(page.getByRole("button", { name: "查看片段" })).toHaveCount(0);

    await page.goto(`${BASE}/content/reports`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "成效分析" })).toBeVisible();
    const dateRange = page.getByRole("group", { name: "日期区间" });
    await expect(dateRange).toBeVisible();
    await expect(dateRange.locator('input[type="date"]')).toHaveCount(2);
    await expect(page.getByText("数据范围：当前企业", { exact: true })).toHaveCount(0);
    await expect(page.getByText(/reading_count|reading_users/)).toHaveCount(0);
    await expectNoDocumentOverflow(page);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, `reports-${viewport.name}.png`), fullPage: true });

    await page.goto(`${BASE}/content/strategy-simulations`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "策略仿真" })).toBeVisible();
    const contentTypes = page.getByTestId("creation-type-label");
    if ((await contentTypes.count()) > 0) {
      await expect(contentTypes.first()).toHaveText(/^(图文|社媒图文|纯文案|系列短帖|脚本|图文脚本|社媒文案|视频脚本|选题|图片|视频|通用内容|创作内容|其他内容)$/);
    }
    await expectNoDocumentOverflow(page);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, `strategy-simulations-${viewport.name}.png`), fullPage: true });

    await page.goto(`${BASE}/content/image`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "图片创作工作室" })).toBeVisible();
    await expect(page.getByText("高级设置", { exact: true })).toHaveCount(0);
    await expect(page.getByText(/底层生成配置由平台统一管理|生成质量|参考约束/)).toHaveCount(0);
    await expectNoDocumentOverflow(page);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, `image-studio-${viewport.name}.png`), fullPage: true });
  }
});
