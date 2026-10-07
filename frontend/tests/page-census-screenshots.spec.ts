/**
 * Page census sweep: screenshot every reachable route and record its visible
 * shape. Read-only by construction -- this spec navigates and reads the DOM, it
 * never submits a mutating form.
 *
 * Evidence written to output/screenshots/<date>/ (gitignored), with a JSON
 * sidecar per run so the Markdown report can be rebuilt from facts rather than
 * from memory.
 *
 * Credentials come only from the process environment, injected by
 * scripts/golden-acceptance.ps1. Nothing is printed or persisted.
 */
import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "";
const STAMP = process.env.CENSUS_STAMP ?? "2026-09-20";
const OUT_DIR = path.resolve(__dirname, "..", "..", "output", "screenshots", STAMP);
const AUTH_STATE = path.join(__dirname, ".page-census-auth.json");

// Desktop first; the narrow pass is driven separately by CENSUS_VIEWPORT so the
// same route list is reused rather than duplicated.
const VIEWPORT =
  process.env.CENSUS_VIEWPORT === "narrow"
    ? { width: 390, height: 844, tag: "narrow" }
    : { width: 1440, height: 900, tag: "desktop" };

type Census = {
  route: string;
  url: string;
  docTitle: string;
  h1: string;
  h2: string[];
  tabLabels: string[];
  buttons: string[];
  inputs: number;
  emptyTextHits: string[];
  errorTextHits: string[];
  scrollWidth: number;
  clientWidth: number;
  horizontalOverflow: boolean;
  shot: string;
  consoleErrors: string[];
  failedRequests: string[];
  status?: number;
};

const results: Census[] = [];

const ROUTES: Array<{ route: string; name: string }> = [
  { route: "/", name: "01-root-landing" },
  { route: "/login", name: "02-login" },
  { route: "/settings", name: "03-settings" },
  { route: "/content", name: "10-content-workshop" },
  { route: "/content/offers", name: "11-offers" },
  { route: "/content/brands", name: "12-brands" },
  { route: "/content/knowledge", name: "13-knowledge" },
  { route: "/content/assistant", name: "14-assistant" },
  { route: "/content/kols", name: "15-kols" },
  { route: "/content/reports", name: "16-reports" },
  { route: "/content/strategy-simulations", name: "17-strategy-simulations" },
  { route: "/content/publish", name: "18-publish" },
  { route: "/content/topic", name: "19-topic" },
  { route: "/content/article", name: "20-article" },
  { route: "/content/script", name: "21-script" },
  { route: "/content/image", name: "22-image" },
  { route: "/content/proposals", name: "23-proposals" },
  { route: "/content/videos", name: "24-videos" },
  { route: "/dam", name: "30-dam-media" },
  { route: "/dam/scripts", name: "31-dam-scripts" },
  { route: "/dam/videos", name: "32-dam-videos" },
  { route: "/dam/audits", name: "33-dam-audits" },
  { route: "/admin/users", name: "40-admin-users" },
];

const EMPTY_RE =
  /暂无|还没有|没有找到|无数据|暂无数据|未找到|空空如也|no data|nothing here/i;
const ERROR_RE =
  /失败|错误|出错了|异常|不可用|加载失败|请求失败|error|failed/i;

async function probe(page: Page, route: string, name: string): Promise<Census> {
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];
  const onConsole = (m: { type: () => string; text: () => string }) => {
    if (m.type() === "error") consoleErrors.push(m.text().slice(0, 300));
  };
  const onFailed = (r: { url: () => string; failure: () => { errorText?: string } | null }) =>
    failedRequests.push(`${r.url().slice(0, 200)} :: ${r.failure()?.errorText ?? ""}`);
  page.on("console", onConsole);
  page.on("requestfailed", onFailed);
  try {
    const resp = await page.goto(`${BASE}${route}`, {
      waitUntil: "domcontentloaded",
      timeout: 30_000,
    });
    // Let SWR/data settle so the screenshot is a steady state, not a skeleton.
    await page.waitForLoadState("networkidle", { timeout: 20_000 }).catch(() => {});
    await page.waitForTimeout(1_200);

    const shot = path.join(OUT_DIR, `${VIEWPORT.tag}-${name}.png`);
    await page.screenshot({ path: shot, fullPage: true });

    const shape = await page.evaluate(() => {
      const txt = (el: Element | null) => (el?.textContent ?? "").trim().replace(/\s+/g, " ");
      const all = Array.from(document.querySelectorAll("body *"));
      const visible = all.filter((el) => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
      });
      const flagHits = (re: RegExp) =>
        visible
          .filter((el) => el.children.length === 0 && re.test(txt(el)))
          .map((el) => txt(el).slice(0, 80))
          .filter((v, i, a) => a.indexOf(v) === i)
          .slice(0, 8);
      return {
        docTitle: document.title,
        h1: txt(document.querySelector("main h1") ?? document.querySelector("h1")),
        h2: Array.from(document.querySelectorAll("main h2, h2"))
          .map(txt)
          .filter(Boolean)
          .slice(0, 12),
        tabLabels: Array.from(
          document.querySelectorAll('[role="tab"], [role="tablist"] button'),
        )
          .map(txt)
          .filter(Boolean)
          .slice(0, 20),
        buttons: Array.from(document.querySelectorAll("main button, button"))
          .filter((b) => {
            const r = b.getBoundingClientRect();
            return r.width > 0 && r.height > 0;
          })
          .map((b) => (b.getAttribute("aria-label") || txt(b) || b.getAttribute("title") || "").trim())
          .filter(Boolean)
          .slice(0, 40),
        inputs: document.querySelectorAll("main input, main select, main textarea").length,
        emptyTextHits: flagHits(/暂无|还没有|没有找到|无数据|未找到|空空如也|no data/i),
        errorTextHits: flagHits(/失败|错误|出错了|异常|不可用|加载失败|请求失败|error|failed/i),
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
      };
    });

    const row: Census = {
      route,
      url: page.url(),
      ...shape,
      horizontalOverflow: shape.scrollWidth > shape.clientWidth + 1,
      shot: path.relative(path.resolve(__dirname, "..", ".."), shot).replace(/\\/g, "/"),
      consoleErrors,
      failedRequests,
      status: resp?.status(),
    };
    return row;
  } catch (err) {
    return {
      route,
      url: page.url(),
      docTitle: "",
      h1: "",
      h2: [],
      tabLabels: [],
      buttons: [],
      inputs: 0,
      emptyTextHits: [],
      errorTextHits: [],
      scrollWidth: 0,
      clientWidth: 0,
      horizontalOverflow: false,
      shot: "",
      consoleErrors: [String(err).slice(0, 300)],
      failedRequests,
    };
  } finally {
    page.off("console", onConsole);
    page.off("requestfailed", onFailed);
  }
}

test.describe.configure({ mode: "serial" });

test.beforeAll(async ({ browser }) => {
  test.setTimeout(120_000);
  fs.mkdirSync(OUT_DIR, { recursive: true });
  if (!EMAIL || !PASSWORD) {
    throw new Error(
      "Page census must run through scripts/golden-acceptance.ps1 so credentials stay in the process environment.",
    );
  }
  if (fs.existsSync(AUTH_STATE) && process.env.CENSUS_SKIP_SIGNIN === "1") return;

  // One signin for the whole sweep: the signin limiter allows 5 per 60s per IP
  // and a per-route login would poison every later route with 429.
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  const setupReady = page.waitForResponse(
    (r) => r.request().method() === "GET" && /\/api\/v1\/auth\/setup-status/.test(r.url()),
    { timeout: 20_000 },
  );
  await page.locator("#login-email").waitFor({ state: "visible", timeout: 15_000 });
  await setupReady.catch(() => {});
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  const [signin] = await Promise.all([
    page.waitForResponse((r) => /\/api\/v1\/auth\/signin/.test(r.url()), { timeout: 25_000 }),
    page.locator("button[type='submit']").click(),
  ]);
  if (signin.status() === 429) {
    throw new Error(
      "Signin limiter returned 429. This is an environment condition, not a product defect; wait 60s and re-run.",
    );
  }
  expect(signin.ok(), `signin status ${signin.status()}`).toBeTruthy();
  await page.waitForFunction(() => window.location.pathname === "/settings", { timeout: 25_000 });
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(async () => {
  const sidecar = path.join(OUT_DIR, `census-${VIEWPORT.tag}.json`);
  fs.writeFileSync(sidecar, JSON.stringify(results, null, 2), "utf8");
  // The storageState holds a real session cookie. Leaving it on disk would put a
  // credential in the repository tree, so it is removed even when the run fails.
  fs.rmSync(AUTH_STATE, { force: true });
  // eslint-disable-next-line no-console
  console.log(`census rows: ${results.length} -> ${sidecar}`);
});

test.use({
  storageState: AUTH_STATE,
  viewport: { width: VIEWPORT.width, height: VIEWPORT.height },
});

for (const { route, name } of ROUTES) {
  test(`census ${VIEWPORT.tag} ${route}`, async ({ page }) => {
    // /login and / are public; the rest must render the authenticated shell.
    const row = await probe(page, route, name);
    results.push(row);
    expect(row.shot, `screenshot for ${route}`).not.toBe("");
  });
}

void EMPTY_RE;
void ERROR_RE;
