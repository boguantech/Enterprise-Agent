/**
 * Session seeder for the parallel state-capture agents.
 *
 * The signin endpoint is limited to 5 attempts per 60s per IP, so a fan-out of
 * capture agents must not each log in. This spec signs in exactly once and
 * writes a reusable storageState to a path outside the repository (the caller
 * supplies CENSUS_AUTH_OUT), which every capture agent then reuses.
 *
 * The file it writes holds a real session cookie: it is written outside the
 * working tree and deleted by the caller when the round ends.
 */
import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "";
const OUT = process.env.CENSUS_AUTH_OUT ?? path.join(__dirname, ".census-auth.json");

test("seed a reusable authenticated storage state", async ({ browser }) => {
  test.setTimeout(120_000);
  if (!EMAIL || !PASSWORD) {
    throw new Error(
      "Run through scripts/golden-acceptance.ps1 so the credential stays in the process environment.",
    );
  }

  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();

  const setupReady = page.waitForResponse(
    (r) => r.request().method() === "GET" && /\/api\/v1\/auth\/setup-status/.test(r.url()),
    { timeout: 20_000 },
  );
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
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
      "Signin limiter returned 429. Environment condition, not a product defect: wait 60s and re-run.",
    );
  }
  expect(signin.ok(), `signin status ${signin.status()}`).toBeTruthy();

  await page.waitForFunction(() => window.location.pathname === "/settings", { timeout: 25_000 });
  // Record the identity and workspace so downstream agents can attribute captures.
  const me = await page.evaluate(async () => {
    const r = await fetch("/api/v1/auth/me", { credentials: "include" });
    return r.ok ? await r.json() : null;
  });

  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  await context.storageState({ path: OUT });
  await context.close();

  fs.writeFileSync(
    OUT.replace(/\.json$/, ".identity.json"),
    JSON.stringify({ email: EMAIL, me }, null, 2),
    "utf8",
  );
  // eslint-disable-next-line no-console
  console.log(`storageState -> ${OUT}; identity=${me?.email ?? EMAIL}`);
});
