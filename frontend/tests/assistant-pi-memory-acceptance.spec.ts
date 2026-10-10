import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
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

test("Assistant Markdown real-cookie reply and historical rendering", async ({ page }) => {
  test.setTimeout(300000);
  const phase = process.env.ACCEPTANCE_MARKDOWN_PHASE ?? "after";
  const evidenceDir = path.resolve(process.cwd(), "..", "output/playwright");
  fs.mkdirSync(evidenceDir, { recursive: true });
  const recordPath = path.join(evidenceDir, "assistant-markdown-real.json");
  await page.setViewportSize({ width: 1440, height: 1000 });
  await signIn(page, ADMIN_EMAIL, ADMIN_PASSWORD);
  await page.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "智能问答", exact: true })).toBeVisible();
  let record: { thread_id: string; content: string };
  if (phase === "before") {
    const created = page.waitForResponse(response => response.request().method() === "POST" && /\/assistant\/threads$/.test(new URL(response.url()).pathname));
    await page.getByRole("button", { name: "新建会话", exact: true }).click();
    const thread = await (await created).json();
    const input = page.getByPlaceholder("输入问题，助手会读取当前工作空间知识与已确认记忆...");
    await input.fill("这是界面 Markdown 展示验收，请只输出以下结构的短示例：二级标题 Markdown 展示验收；一段包含粗体、斜体、行内代码的文字；两个无序列表项；一个两行两列的 Markdown 表格；一个三行代码围栏（纯文本，无语言标记）；一个 HTTPS 文档链接。保持 Markdown 源语法，不要调用工具，不要记录记忆。");
    await page.getByRole("button", { name: "发送", exact: true }).click();
    await expect(page.getByRole("button", { name: "停止生成", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "停止生成", exact: true })).toBeHidden({ timeout: 240000 });
    await expect.poll(async () => {
      const response = await page.request.get(`${BASE}/api/v1/assistant/threads/${thread.id}/messages`);
      const messages = await response.json();
      return messages.some((item: { role: string; content: string }) => item.role === "assistant" && item.content.includes("**"));
    }, { timeout: 20000 }).toBe(true);
    const response = await page.request.get(`${BASE}/api/v1/assistant/threads/${thread.id}/messages`);
    const messages = await response.json();
    record = { thread_id: thread.id, content: messages.find((item: { role: string }) => item.role === "assistant").content };
    fs.writeFileSync(recordPath, JSON.stringify(record, null, 2));
    await page.screenshot({ path: path.join(evidenceDir, "assistant-markdown-online-before.png"), fullPage: true });
  } else {
    record = JSON.parse(fs.readFileSync(recordPath, "utf8"));
    const response = await page.request.get(`${BASE}/api/v1/assistant/threads?status=active`);
    const threads = await response.json();
    const thread = threads.find((item: { id: string }) => item.id === record.thread_id);
    expect(thread).toBeTruthy();
    await page.getByTitle(thread.title, { exact: true }).first().click();
    const bubble = page.locator("main main div.rounded-2xl.bg-slate-100").last();
    await expect(bubble.locator("strong").first()).toBeVisible();
    await expect(bubble.locator("ul li").first()).toBeVisible();
    await expect(bubble.locator("table")).toBeVisible();
    await expect(bubble.locator("pre code")).toBeVisible();
    await expect(bubble.locator('a[href^="https://"]').first()).toBeVisible();
    const saved = await page.request.get(`${BASE}/api/v1/assistant/threads/${record.thread_id}/messages`);
    const messages = await saved.json();
    expect(messages.find((item: { role: string }) => item.role === "assistant").content).toBe(record.content);
    await page.screenshot({ path: path.join(evidenceDir, `assistant-markdown-${phase}.png`), fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: path.join(evidenceDir, `assistant-markdown-${phase}-mobile.png`), fullPage: true });
  }
});
