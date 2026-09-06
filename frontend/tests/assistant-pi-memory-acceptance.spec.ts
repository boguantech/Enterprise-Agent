import { expect, test } from "@playwright/test";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:18081";
const ADMIN_EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const ADMIN_PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const DENIED_EMAIL = process.env.ACCEPTANCE_DENIED_EMAIL ?? "assistant-denied-20260812@example.com";
const DENIED_PASSWORD = process.env.ACCEPTANCE_DENIED_PASSWORD ?? "AcceptanceDenied123!";

async function signIn(page: import("@playwright/test").Page, email: string, password: string) {
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password);
  const [response] = await Promise.all([
    page.waitForResponse((item) => item.request().method() === "POST" && item.url().includes("/api/v1/auth/signin")),
    page.locator("button[type='submit']").click(),
  ]);
  expect(response.status()).toBe(200);
}

test("ASSIST-PI/MEM/AUTH real-cookie surfaces remain wired", async ({ browser }) => {
  const adminContext = await browser.newContext();
  const admin = await adminContext.newPage();
  await signIn(admin, ADMIN_EMAIL, ADMIN_PASSWORD);
  await admin.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
  await expect(admin.getByRole("heading", { name: "智能问答" })).toBeVisible();
  await expect(admin.getByText("记忆整理", { exact: true })).toBeVisible();
  await admin.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
  await expect(admin.getByText("MCP 接入", { exact: true })).toBeVisible();
  await adminContext.close();

  const deniedContext = await browser.newContext();
  const denied = await deniedContext.newPage();
  await signIn(denied, DENIED_EMAIL, DENIED_PASSWORD);
  await denied.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
  await expect(denied.getByText("Assistant is restricted to Content administrators").first()).toBeVisible();
  await expect(denied.getByRole("button", { name: "发送", exact: true })).toBeDisabled();
  await deniedContext.close();
});
