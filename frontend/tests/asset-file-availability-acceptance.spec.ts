import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const OFFER_ID = "003bf9dc-3114-44fc-b01d-fec1e9153399";
const HISTORICAL_ASSET_IDS = [
  "671f870f-d996-4f5d-be0b-692d059824e1",
  "f6774e31-1c78-4415-a5c0-112e2864da47",
] as const;
const SOURCE_IMAGE = path.resolve(__dirname, "../../docs/playbook/assets/settings-oransim-unreachable.png");
const EVIDENCE_DIR = path.resolve(__dirname, "../../output/playwright");

type AssetDetail = {
  id: string;
  file_name: string;
  availability: "available" | "unavailable" | "deleted";
  preview_availability: "available" | "fallback" | "unavailable";
  parse_status: string;
  storage_uri?: string | null;
  preview_uri?: string | null;
};

async function signIn(page: import("@playwright/test").Page) {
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

async function assertUnavailableCards(page: import("@playwright/test").Page) {
  const projections: Array<{
    id: string;
    detail_status: number;
    availability: AssetDetail["availability"];
    preview_availability: AssetDetail["preview_availability"];
  }> = [];
  for (const assetId of HISTORICAL_ASSET_IDS) {
    const detail = await page.context().request.get(`${BASE}/api/v1/assets/${assetId}`, {
      headers: { "Cache-Control": "no-cache" },
    });
    expect(detail.status()).toBe(200);
    const body = (await detail.json()) as AssetDetail;
    expect(body.availability).toBe("unavailable");
    expect(body.preview_availability).toBe("unavailable");
    projections.push({
      id: assetId,
      detail_status: detail.status(),
      availability: body.availability,
      preview_availability: body.preview_availability,
    });
  }
  const unavailableCards = page.getByRole("button", { name: /^历史文件不可用 / });
  const unavailableCardCount = await unavailableCards.count();
  expect(unavailableCardCount).toBeGreaterThanOrEqual(2);
  for (let index = 0; index < unavailableCardCount; index += 1) {
    await expect(unavailableCards.nth(index)).toBeDisabled();
  }
  return { projections, unavailable_card_count: unavailableCardCount };
}

test("ISSUE-65 projects missing Asset files without broken image retries", async ({ page, browserName }) => {
  test.setTimeout(120_000);
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  await signIn(page);

  const fixtureName = `acceptance-issue65-${browserName}-${Date.now()}.png`;
  const upload = await page.context().request.post(`${BASE}/api/v1/assets/upload`, {
    multipart: {
      file: {
        name: fixtureName,
        mimeType: "image/png",
        buffer: fs.readFileSync(SOURCE_IMAGE),
      },
      scope_type: "offer",
      scope_id: OFFER_ID,
      asset_type: "image",
      language: "zh-CN",
    },
  });
  expect(upload.status()).toBe(201);
  const created = (await upload.json()) as AssetDetail;
  const fixtureId = created.id;
  const historicalResourceRequests: Array<{ url: string; status: number }> = [];
  const exactHistoricalPattern = new RegExp(`assets/(?:${HISTORICAL_ASSET_IDS.join("|")})/(?:file|thumbnail)`);
  page.on("response", (response) => {
    if (exactHistoricalPattern.test(response.url())) {
      historicalResourceRequests.push({ url: response.url(), status: response.status() });
    }
  });

  let deleteStatus = 0;
  let getAfterDelete = 0;
  let uiAbsentAfterDelete = false;
  let normalProjection: Pick<AssetDetail, "availability" | "preview_availability" | "parse_status"> | null = null;
  let historicalProjection: Awaited<ReturnType<typeof assertUnavailableCards>> | null = null;
  try {
    const detailResponse = await page.context().request.get(`${BASE}/api/v1/assets/${fixtureId}`, {
      headers: { "Cache-Control": "no-cache" },
    });
    expect(detailResponse.status()).toBe(200);
    const detail = (await detailResponse.json()) as AssetDetail;
    expect(detail.availability).toBe("available");
    expect(["available", "fallback"]).toContain(detail.preview_availability);
    normalProjection = {
      availability: detail.availability,
      preview_availability: detail.preview_availability,
      parse_status: detail.parse_status,
    };

    await page.goto(`${BASE}/content/image?offer_id=${OFFER_ID}`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "图片创作工作室" })).toBeVisible();
    const fixtureCard = page.getByRole("button", { name: `选择参考图 ${fixtureName}` });
    await expect(fixtureCard).toBeVisible();
    await expect(fixtureCard).toBeEnabled();
    historicalProjection = await assertUnavailableCards(page);
    expect(historicalResourceRequests).toEqual([]);

    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(page.getByRole("button", { name: `选择参考图 ${fixtureName}` })).toBeEnabled();
    await assertUnavailableCards(page);
    expect(historicalResourceRequests).toEqual([]);

    await page.screenshot({
      path: path.join(EVIDENCE_DIR, `issue65-${browserName}-fresh.png`),
      fullPage: true,
    });
  } finally {
    const deleted = await page.context().request.delete(`${BASE}/api/v1/assets/${fixtureId}`);
    deleteStatus = deleted.status();
    expect(deleteStatus).toBe(204);
    const missing = await page.context().request.get(`${BASE}/api/v1/assets/${fixtureId}`, {
      headers: { "Cache-Control": "no-cache" },
    });
    getAfterDelete = missing.status();
    expect(getAfterDelete).toBe(404);
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(page.getByText(fixtureName, { exact: true })).toHaveCount(0);
    uiAbsentAfterDelete = true;
  }

  fs.writeFileSync(
    path.join(EVIDENCE_DIR, `issue65-${browserName}-fresh.json`),
    `${JSON.stringify(
      {
        browser: browserName,
        fixture: {
          id: fixtureId,
          file_name: fixtureName,
          upload_status: upload.status(),
          delete_status: deleteStatus,
          get_after_delete: getAfterDelete,
          db_checked_separately: true,
        },
        normal_projection: normalProjection,
        historical_projection: historicalProjection,
        historical_assets: HISTORICAL_ASSET_IDS,
        historical_resource_requests: historicalResourceRequests,
        refresh_replay: true,
        ui_absent_after_delete: uiAbsentAfterDelete,
      },
      null,
      2
    )}\n`,
    "utf8"
  );
});
