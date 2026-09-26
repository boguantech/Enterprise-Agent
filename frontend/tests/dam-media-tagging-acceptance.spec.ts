import { test, expect } from "@playwright/test";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
// Saving media tags is a WRITE, and the DAM permission rule is
// `owner || dam_role >= dam_admin` (`dependencies/permissions.py`). The
// previous default, `golden.source-admin@`, holds `dam_operator`, so the save
// answered 403 "No permission to modify this media file" and the leg could
// never pass against any correct build. Use the super-admin, whose Golden Seed
// projection is `dam_admin` in the same workspace as the seeded media.
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "";

/**
 * Real click-through of the media tagging surface: the AI tab must show the
 * persisted tag set plus the real AI tagging status, the picker must load the
 * live catalog, and saving must round-trip through the signed proxy.
 */
test("media detail tags are edited and AI tagging status comes from the backend", async ({ page }) => {
  test.skip(!PASSWORD, "ACCEPTANCE_PASSWORD required");
  test.setTimeout(120_000);

  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await page.locator("button[type='submit']").click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });

  // The DAM write routes are scoped by workspace, so the fixture below needs
  // the workspace the signed session is actually operating in. Read it from
  // inside the page: the session is an HttpOnly cookie, which Playwright's own
  // request context does not carry (it answered 401).
  const sessionWorkspaceId = await page.evaluate(async () => {
    const response = await fetch("/api/v1/auth/me", { credentials: "include" });
    if (!response.ok) return null;
    return ((await response.json()) as { workspace_id?: string }).workspace_id ?? null;
  });
  expect(sessionWorkspaceId, "session workspace id").toBeTruthy();
  // Narrow to a definite string so the header maps below stay Record<string,string>
  // (`Headers` rejects a `string | null` index value).
  const workspaceId: string = sessionWorkspaceId as string;

  // The picker's catalog assertion needs a pickable option, and the Golden Seed
  // ships none: the seeded dimensions hold real business values (夏季 / 主视觉 /
  // …), not fixtures. Create a disposable dimension + option through the same
  // signed proxy the page uses — and do it BEFORE opening /dam, because the
  // page reads the catalog once when the drawer mounts and a later write would
  // not appear. Mirrors the DAMTAG-02 CRUD leg in
  // `no-evidence-first-acceptance.spec.ts`.
  const stamp = Date.now();
  const dimName = `acceptance-dim-${stamp}`;
  const optValue = `acceptance-tag-option-${stamp}`;
  // Every DAM write needs a FRESH Idempotency-Key; reusing one replays the
  // first response instead of performing the next operation.
  let keySeq = 0;
  const writeHeaders = () => ({
    "X-Workspace-Id": workspaceId,
    "Idempotency-Key": `acceptance-tagopt-${stamp}-${++keySeq}`,
  });
  let createdDim: string | undefined;
  try {
    const dimRes = await page.request.post(`${BASE}/api/v1/dam-proxy/tag-dimensions`, {
      headers: writeHeaders(),
      data: { name: dimName },
    });
    expect(dimRes.ok(), `create tag dimension -> ${dimRes.status()} ${await dimRes.text()}`).toBeTruthy();
    createdDim = ((await dimRes.json()) as { data?: { id?: string } }).data?.id;
    expect(createdDim, "tag dimension id returned").toBeTruthy();
    const optRes = await page.request.post(
      `${BASE}/api/v1/dam-proxy/tag-dimensions/${createdDim}/options`,
      { headers: writeHeaders(), data: { value: optValue } },
    );
    expect(optRes.ok(), `create tag option -> ${optRes.status()}`).toBeTruthy();

    await page.goto(`${BASE}/dam`, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "素材中台" })).toBeVisible({ timeout: 20_000 });

    // `/dam` opens in folder mode, which per the DAM-01 card shows ONLY folder
    // rows and zero file cards. A media card (and therefore the properties
    // drawer) exists only inside a folder, so enter one first. Switch to the
    // tile view afterwards: that is where the per-file 查看属性与关联脚本
    // control lives (the folder rows carry only 打包下载文件夹).
    // The folder name is in the row's <h3> and the "N 个文件" count is a
    // sibling of it, both inside the clickable row (which carries the
    // onClick), so clicking the heading bubbles to the row handler.
    const firstFolderHeading = page.locator("div.cursor-pointer h3").first();
    await expect(firstFolderHeading).toBeVisible({ timeout: 20_000 });
    await firstFolderHeading.click();

    await page.getByTitle("平铺网格流").click();

    const infoButtons = page.getByTitle("查看属性与关联脚本");
    await expect(infoButtons.first()).toBeVisible({ timeout: 20_000 });
    await infoButtons.first().click();
    await expect(page.getByRole("button", { name: "AI 智能打标" })).toBeVisible({ timeout: 10_000 });
    await page.getByRole("button", { name: "AI 智能打标" }).click();

    // The panel must state the real write contract, not a read-only claim.
    await expect(page.getByText(/人工标签由你在此选择并保存/)).toBeVisible({ timeout: 15_000 });
    // AI tagging status is read from the backend and rendered with a real label.
    await expect(
      page.getByText(/未请求打标|等待打标|正在打标|打标完成|打标失败/)
    ).toBeVisible({ timeout: 20_000 });

    // The picker loads the live catalog and saving round-trips.
    await page.getByRole("button", { name: /添加标签/ }).click();
    const optionButton = page.getByRole("button", { name: new RegExp(`^${optValue}$`) }).first();
    await expect(optionButton).toBeVisible({ timeout: 15_000 });
    await optionButton.click();
    await page.getByRole("button", { name: "保存标签" }).click();
    await expect(page.getByText("素材标签已保存。")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(new RegExp(optValue)).first()).toBeVisible({ timeout: 10_000 });
  } finally {
    // Keep the acceptance stack free of the fixture we just made.
    if (createdDim) {
      await page.request
        .delete(`${BASE}/api/v1/dam-proxy/tag-dimensions/${createdDim}`, {
          headers: { "X-Workspace-Id": workspaceId, "Idempotency-Key": `acceptance-tagopt-cleanup-${stamp}` },
        })
        .catch(() => null);
    }
  }
});
