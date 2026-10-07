/**
 * One-off visual check of the 2026-09-29 design fixes against the isolated
 * ru-accept stack. Reuses a seeded session; never signs in.
 */
import { test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = "http://127.0.0.1:3105";
const OUT = path.resolve(__dirname, "..", "..", "output", "screenshots", "2026-09-29-verify");
const AUTH = path.join(__dirname, ".verify-design-auth.json");

const ROUTES = [
  "/login",
  "/dam",
  "/dam/videos",
  "/dam/audits",
  "/content",
  "/content/topic",
  "/content/article",
  "/content/script",
  "/content/image",
  "/content/brands",
  "/content/offers",
  "/content/proposals",
  "/content/strategy-simulations",
  "/content/kols",
  "/content/reports",
  "/settings",
  "/content/assistant",
];

test.use({
  storageState: AUTH,
  viewport: { width: 1440, height: 900 },
  baseURL: BASE,
});

test("capture design-fix routes", async ({ page }) => {
  test.setTimeout(240_000);
  fs.mkdirSync(OUT, { recursive: true });
  const notes: string[] = [];
  for (const route of ROUTES) {
    const slug = route === "/" ? "root" : route.replace(/\//g, "_").replace(/^_/, "");
    try {
      await page.goto(`${BASE}${route}`, { waitUntil: "domcontentloaded", timeout: 30_000 });
      await page.waitForLoadState("networkidle", { timeout: 15_000 }).catch(() => {});
      await page.waitForTimeout(900);
      await page.screenshot({ path: path.join(OUT, `${slug}.png`), fullPage: false });
      const h1 = await page.locator("h1").first().textContent().catch(() => "");
      notes.push(`${route} -> ${(h1 ?? "").trim().slice(0, 60)} | ${page.url()}`);
    } catch (err) {
      notes.push(`${route} FAILED ${String(err).slice(0, 200)}`);
    }
  }
  await captureOffersModal(page, notes);
  fs.writeFileSync(path.join(OUT, "notes.txt"), notes.join("\n"), "utf8");
});

async function captureOffersModal(page: Page, notes: string[]) {
  try {
    await page.goto(`${BASE}/content/offers`, { waitUntil: "domcontentloaded", timeout: 30_000 });
    await page.waitForLoadState("networkidle", { timeout: 15_000 }).catch(() => {});
    const trigger = page.getByRole("button", { name: /推断|识别|解析/ }).first();
    if ((await trigger.count()) === 0) {
      notes.push("offers modal: no infer trigger");
      return;
    }
    await trigger.click();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(OUT, "offers-infer.png"), fullPage: false });
    notes.push("offers modal: captured");
  } catch (err) {
    notes.push(`offers modal FAILED ${String(err).slice(0, 200)}`);
  }
}
