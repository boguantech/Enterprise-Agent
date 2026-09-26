import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? process.env.GOLDEN_SEED_ADMIN_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? "Acceptance123!";
const DENIED_EMAIL = process.env.ACCEPTANCE_DENIED_EMAIL;
const DENIED_PASSWORD = process.env.ACCEPTANCE_DENIED_PASSWORD;
const EVIDENCE_DIR = path.resolve(__dirname, "../../output/playwright/settings-prediction");

type PredictionValues = {
  persona_ai_enabled: boolean;
  prediction_profile: "lightgbm_fast" | "lightgbm_persona_accuracy";
};
type PredictionResponse = PredictionValues & {
  effective: PredictionValues;
  source: "workspace_override" | "global_default";
  override?: Partial<PredictionValues> | null;
};
type Workspace = { id: string; name: string };

function unwrap<T>(body: unknown): T {
  if (body && typeof body === "object" && "data" in body) return (body as { data: T }).data;
  return body as T;
}

async function signIn(page: Page, email = EMAIL, password = PASSWORD) {
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  // Wait for hydration/setup-status before editing controlled inputs; filling
  // during hydration is overwritten by the initial React state.
  await page.waitForLoadState("networkidle");
  await expect(page.locator("button[type='submit']")).toHaveText("登录", { timeout: 30_000 });
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password);
  await expect(page.locator("#login-email")).toHaveValue(email);
  await expect(page.locator("#login-password")).toHaveValue(password);
  const [response] = await Promise.all([
    page.waitForResponse((candidate) => candidate.url().includes("/api/v1/auth/signin"), { timeout: 30_000 }),
    page.locator("button[type='submit']").click(),
  ]);
  expect(response.status()).toBe(200);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
  expect((await page.context().cookies(BASE)).length, "acceptance must use a server session cookie").toBeGreaterThan(0);
}

async function me(page: Page) {
  const response = await page.request.get(`${BASE}/api/v1/auth/me`);
  expect(response.status()).toBe(200);
  return unwrap<{ is_global_admin: boolean; workspace_id: string | null }>(await response.json());
}

async function listWorkspaces(page: Page): Promise<Workspace[]> {
  const response = await page.request.get(`${BASE}/api/v1/workspaces?page=1&page_size=100`);
  expect(response.status()).toBe(200);
  const body = unwrap<{ items?: Workspace[] } | Workspace[]>(await response.json());
  return Array.isArray(body) ? body : body.items ?? [];
}

async function readPrediction(page: Page, workspaceId: string) {
  const response = await page.request.get(`${BASE}/api/v1/workspaces/${workspaceId}/settings/prediction`, {
    headers: { "X-Workspace-ID": workspaceId },
  });
  const body = response.headers()["content-type"]?.includes("json") ? unwrap<PredictionResponse>(await response.json()) : null;
  return { response, body };
}

async function expectNoTechnicalCopy(page: Page) {
  const body = await page.locator("body").innerText();
  expect(body).not.toMatch(/oransim|legacy|hawkes|mock|population|lifecycle|token|container|opencli|process_memory|inflight_predictions|api_key|base_url/i);
}

async function openPrediction(page: Page) {
  await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "系统设置" })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "预测设置", exact: true }).click();
  await expect(page.getByText("当前生效值：", { exact: false })).toBeVisible({ timeout: 30_000 });
}

async function selectWorkspace(page: Page, workspace: Workspace) {
  const menu = page.locator('aside div.absolute.left-4.right-4.z-50');
  await expect(menu, "workspace menu should be the open sidebar menu").toHaveCount(1);
  const item = menu.locator(`button[data-workspace-id="${workspace.id}"]`);
  await expect(item, `workspace menu item should exist for ${workspace.name}`).toHaveCount(1);
  await item.click();
}

async function expectNoDocumentOverflow(page: Page) {
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBeTruthy();
}

test("global-admin Cookie 回放预测设置的业务语义、继承和双 Workspace 刷新", async ({ page }) => {
  test.setTimeout(180_000);
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  await signIn(page);
  expect((await me(page)).is_global_admin).toBeTruthy();
  const selected = (await listWorkspaces(page)).slice(0, 2);
  expect(selected.length).toBe(2);
  const originals = new Map<string, PredictionResponse>();
  const evidence: Record<string, unknown> = { workspaces: selected, viewports: [] };

  try {
    for (const workspace of selected) {
      const initial = await readPrediction(page, workspace.id);
      expect(initial.response.status()).toBe(200);
      expect(initial.body?.effective).toEqual(expect.objectContaining({ prediction_profile: expect.any(String), persona_ai_enabled: expect.any(Boolean) }));
      expect(["workspace_override", "global_default"]).toContain(initial.body?.source);
      originals.set(workspace.id, initial.body as PredictionResponse);
    }

    for (const viewport of [{ name: "desktop", width: 1440, height: 900 }, { name: "narrow", width: 390, height: 800 }] as const) {
      await page.setViewportSize({ width: viewport.width, height: viewport.height });
      await openPrediction(page);
      const profileSelect = page.locator('select[data-slot="native-select"]').first();
      await expect(profileSelect.locator('option[value="lightgbm_fast"]')).toHaveText("快速仿真");
      await expect(profileSelect.locator('option[value="lightgbm_persona_accuracy"]')).toHaveText("人格仿真");
      await expect(profileSelect).toHaveValue(/lightgbm_(fast|persona_accuracy)/);
      await expect(page.getByText("启用人格增强", { exact: true })).toBeVisible();
      await expect(page.getByText("当前来源：", { exact: false })).toBeVisible();
      await expect(page.getByRole("button", { name: "恢复继承", exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "保存预测设置", exact: true })).toBeVisible();
      await expectNoTechnicalCopy(page);
      await expectNoDocumentOverflow(page);
      await page.screenshot({ path: path.join(EVIDENCE_DIR, `settings-prediction-${viewport.name}.png`), fullPage: true });
      (evidence.viewports as unknown[]).push({ name: viewport.name, safe: true });
    }

    // The second tenant is read through the real sidebar selection and a full refresh.
    await page.setViewportSize({ width: 1440, height: 900 });
    const workspaceSwitcher = page.getByRole("button", { name: "切换工作空间", exact: true });
    if (!(await workspaceSwitcher.count())) {
      await page.getByRole("button", { name: "Toggle sidebar", exact: true }).click();
    }
    await workspaceSwitcher.click();
    await selectWorkspace(page, selected[1]);
    await openPrediction(page);
    await expect(page.getByText("当前来源：", { exact: false })).toBeVisible();
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "预测设置", exact: true }).click();
    await expect(page.getByText("当前生效值：", { exact: false })).toBeVisible({ timeout: 20_000 });
    await expectNoTechnicalCopy(page);

    const target = selected[0];
    const original = originals.get(target.id) as PredictionResponse;
    await page.setViewportSize({ width: 1440, height: 900 });
    const targetSwitcher = page.getByRole("button", { name: "切换工作空间", exact: true });
    if (!(await targetSwitcher.count())) await page.getByRole("button", { name: "Toggle sidebar", exact: true }).click();
    await targetSwitcher.click();
    await selectWorkspace(page, target);
    await openPrediction(page);
    const nextProfile = original.effective.prediction_profile === "lightgbm_fast" ? "lightgbm_persona_accuracy" : "lightgbm_fast";
    const nextPersona = !original.effective.persona_ai_enabled;
    await page.locator('select[data-slot="native-select"]').first().selectOption(nextProfile);
    const personaToggle = page.getByRole("checkbox").first();
    if ((await personaToggle.isChecked()) !== nextPersona) await personaToggle.check();
    await page.getByRole("button", { name: "保存预测设置", exact: true }).click();
    await expect(page.getByText("预测业务设置已保存", { exact: true })).toBeVisible({ timeout: 20_000 });
    const saved = await readPrediction(page, target.id);
    expect(saved.response.status()).toBe(200);
    expect(saved.body?.effective.prediction_profile).toBe(nextProfile);
    expect(saved.body?.effective.persona_ai_enabled).toBe(nextPersona);

    await page.reload({ waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "预测设置", exact: true }).click();
    await expect(page.locator(`select[data-slot="native-select"] option[value="${nextProfile}"]`)).toHaveText(
      nextProfile === "lightgbm_fast" ? "快速仿真" : "人格仿真",
      { timeout: 20_000 },
    );
    await page.getByRole("button", { name: "恢复继承", exact: true }).click();
    await expect(page.getByText("已恢复继承全局默认", { exact: true })).toBeVisible({ timeout: 20_000 });
    const inherited = await readPrediction(page, target.id);
    expect(inherited.response.status()).toBe(200);
    expect(inherited.body?.source).toBe("global_default");
  } finally {
    for (const workspace of selected) {
      const original = originals.get(workspace.id);
      if (!original) continue;
      if (original.source === "global_default") {
        await page.request.delete(`${BASE}/api/v1/workspaces/${workspace.id}/settings/prediction`, { headers: { "X-Workspace-ID": workspace.id } });
      } else {
        await page.request.patch(`${BASE}/api/v1/workspaces/${workspace.id}/settings/prediction`, {
          headers: { "X-Workspace-ID": workspace.id },
          data: original.override ?? original.effective,
        });
      }
    }
    fs.writeFileSync(path.join(EVIDENCE_DIR, "settings-prediction-evidence.json"), `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
  }
});

test("无权限账号看到稳定中文拒绝态且不显示写控件", async ({ page }) => {
  test.skip(!DENIED_EMAIL || !DENIED_PASSWORD, "设置 ACCEPTANCE_DENIED_EMAIL/ACCEPTANCE_DENIED_PASSWORD 后执行 403 回放");
  await signIn(page, DENIED_EMAIL as string, DENIED_PASSWORD as string);
  await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "预测设置", exact: true }).click();
  await expect(page.getByText("当前账号不是全局管理员", { exact: true })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "保存预测设置", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "恢复继承", exact: true })).toHaveCount(0);
  await expectNoTechnicalCopy(page);
});
