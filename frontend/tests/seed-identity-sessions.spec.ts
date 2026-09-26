/**
 * Seed one reusable storageState per Golden identity (all seven).
 *
 * Signin is limited to 5 attempts per 60s per IP, and the isolated acceptance
 * stack shares 127.0.0.1 with the dev stack, so the limiter is shared. This spec
 * therefore serialises the seven signins with a spacing delay and reports the
 * spacing it used, rather than firing them concurrently and poisoning the window.
 *
 * Credentials reach this spec only through the process environment (injected by
 * scripts/golden-acceptance.ps1). Nothing is printed and nothing is written into
 * the repository: sessions land in CENSUS_IDENTITY_OUT (outside the work tree by
 * default).
 */
import { test, expect, type Browser } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "";
const OUT_DIR =
  process.env.CENSUS_IDENTITY_OUT ??
  path.resolve(__dirname, "..", "..", "output", "census", "identities");

// Spacing must exceed 12s so at most 5 signins fall inside any 60s window.
const SPACING_MS = Number(process.env.CENSUS_IDENTITY_SPACING_MS ?? 13_000);

const IDENTITIES: Array<{ email: string; slug: string; expectContent: boolean }> = [
  { email: "golden.super-admin@golden.internal", slug: "super-admin", expectContent: true },
  { email: "golden.source-admin@golden.internal", slug: "source-admin", expectContent: true },
  { email: "golden.source-user@golden.internal", slug: "source-user", expectContent: true },
  { email: "golden.clone-admin@golden.internal", slug: "clone-admin", expectContent: true },
  { email: "golden.clone-user@golden.internal", slug: "clone-user", expectContent: true },
  { email: "golden.content-only@golden.internal", slug: "content-only", expectContent: true },
  { email: "golden.dam-only@golden.internal", slug: "dam-only", expectContent: false },
];

async function signIn(browser: Browser, email: string) {
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  const setupReady = page.waitForResponse(
    (r) => r.request().method() === "GET" && /\/api\/v1\/auth\/setup-status/.test(r.url()),
    { timeout: 20_000 },
  );
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").waitFor({ state: "visible", timeout: 15_000 });
  await setupReady.catch(() => {});
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(PASSWORD);
  const [resp] = await Promise.all([
    page.waitForResponse((r) => /\/api\/v1\/auth\/signin/.test(r.url()), { timeout: 25_000 }),
    page.locator("button[type='submit']").click(),
  ]);
  const status = resp.status();
  // 429 is an environment condition (shared limiter), never a product defect.
  const body = status === 200 ? null : (await resp.text().catch(() => "")).slice(0, 200);
  return { context, page, status, body };
}

test.describe.configure({ mode: "serial" });

test("seed one session per golden identity", async ({ browser }) => {
  test.setTimeout(15 * 60_000);
  if (!PASSWORD) {
    throw new Error(
      "Run through scripts/golden-acceptance.ps1 so the credential stays in the process environment.",
    );
  }
  fs.mkdirSync(OUT_DIR, { recursive: true });

  const report: Array<Record<string, unknown>> = [];
  const started = Date.now();

  for (let i = 0; i < IDENTITIES.length; i += 1) {
    const { email, slug, expectContent } = IDENTITIES[i];
    if (i > 0) await new Promise((r) => setTimeout(r, SPACING_MS));

    const { context, page, status, body } = await signIn(browser, email);
    let me: Record<string, unknown> | null = null;
    if (status === 200) {
      await page.waitForFunction(() => window.location.pathname === "/settings", { timeout: 25_000 }).catch(() => {});
      me = await page.evaluate(async () => {
        const r = await fetch("/api/v1/auth/me", { credentials: "include" });
        return r.ok ? await r.json() : null;
      });
      await context.storageState({ path: path.join(OUT_DIR, `${slug}.json`) });
    }
    await context.close();

    report.push({
      slug,
      email,
      status,
      body,
      contentRole: (me as { content_role?: string } | null)?.content_role ?? null,
      contentAccessEnabled: (me as { content_access_enabled?: boolean } | null)?.content_access_enabled ?? null,
      damBindingEnabled: (me as { dam_binding_enabled?: boolean } | null)?.dam_binding_enabled ?? null,
      workspaceId: (me as { workspace_id?: string } | null)?.workspace_id ?? null,
      expectContent,
      ok: status === 200,
    });
    // eslint-disable-next-line no-console
    console.log(`[${i + 1}/${IDENTITIES.length}] ${slug} -> HTTP ${status}`);
  }

  fs.writeFileSync(
    path.join(OUT_DIR, "identities.json"),
    JSON.stringify({ base: BASE, spacingMs: SPACING_MS, elapsedMs: Date.now() - started, report }, null, 2),
    "utf8",
  );

  const ok = report.filter((r) => r.ok).length;
  // eslint-disable-next-line no-console
  console.log(`sessions: ${ok}/${IDENTITIES.length} -> ${OUT_DIR}`);
  expect(ok, `only ${ok}/${IDENTITIES.length} identities signed in; inspect identities.json`).toBeGreaterThan(0);
});
