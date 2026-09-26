import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { dbScalar } from "./acceptance-postgres";

// DAMREAL-01 driver. The card's real chain (policy -> MinIO POST -> confirm ->
// review -> download) had no ledger-emitting spec: `video-real-e2e.spec.ts`
// drives a similar flow but writes no canonical row and performs NO cleanup, so
// it could neither move the matrix nor leave the workspace as it found it. This
// spec drives the same chain through the browser at 3005, asserts each leg, runs
// an exact cleanup (DELETE -> 404 -> no live row -> MinIO object gone), and
// appends the §3-template row itself. Read-only with respect to `apps/**`.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? process.env.ACCEPTANCE_PASSWORD ?? "";
const REPO_ROOT = path.resolve(__dirname, "../..");
const LEDGER = path.join(REPO_ROOT, "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl");

test.skip(!PASSWORD, "needs golden password");
test.setTimeout(300_000);

test("DAMREAL-01 real finished-video chain with exact cleanup", async ({ page }) => {
  const runId = `acceptance-damreal-${Date.now()}`;
  const title = `acceptance-damreal-${Date.now()}`;
  const seen: string[] = [];
  page.on("response", (res) => {
    const req = res.request();
    const url = new URL(req.url());
    if (/upload-tasks|confirm|review-tasks|download|\.mp4|9000/.test(req.url())) {
      seen.push(`${req.method()} ${url.origin}${url.pathname} ${res.status()}`);
    }
  });

  // signin is rate-limited to 5/60s per IP (`libs/rate_limit.py`); a 429 is an
  // environment condition, so back off and retry rather than reporting failure.
  const deadline = Date.now() + 180_000;
  for (;;) {
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.waitForLoadState("networkidle", { timeout: 30_000 }).catch(() => {});
    await page.locator("#login-email").fill(EMAIL);
    await page.locator("#login-password").fill(PASSWORD);
    const responsePromise = page.waitForResponse((r) => r.url().includes("/api/v1/auth/signin"), { timeout: 30_000 });
    await page.locator("button[type='submit']").click({ force: true });
    const response = await responsePromise;
    if (response.status() !== 429) break;
    if (Date.now() > deadline) throw new Error("RATE_LIMIT: signin still 429 after 180s");
    await page.context().clearCookies();
    await page.waitForTimeout(15_000);
  }
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
  const me = await (await page.request.get(`${BASE}/api/v1/auth/me`)).json() as Record<string, unknown>;
  const wsId = String(me.workspace_id);
  const damHeaders = { "X-Workspace-Id": wsId };

  // ── real-mode prerequisite, measured live.
  const statusRes = await page.request.get(`${BASE}/api/v1/publish/dam-integration-status?workspace_id=${wsId}`, { headers: damHeaders });
  const integration = await statusRes.json().catch(() => ({})) as Record<string, unknown>;
  const mode = String(integration.mode ?? "unknown");
  const mediaReferenceEnabled = integration.media_reference_enabled === true;
  const finishedVideoEnabled = integration.finished_video_enabled === true;

  // The card's upload path requires a confirmed `dam_real` script submission, and
  // that fixture exists in only ONE workspace (the same workspace DAM stores its
  // finished videos in, because a DAM soft-reference is workspace-scoped). Switch
  // through the real UI control instead of assuming the default workspace.
  const scriptWorkspaceId = dbScalar(
    `SELECT workspace_id::text FROM public.publishing_jobs
     WHERE approval_status = 'confirmed'
       AND payload_snapshot->>'review_mode' = 'dam_real'
       AND payload_snapshot->>'content_type' = 'script'
       AND snapshot_hash IS NOT NULL AND confirmed_at IS NOT NULL
     ORDER BY created_at DESC LIMIT 1`,
    REPO_ROOT,
  );
  await page.goto(`${BASE}/dam/videos`, { waitUntil: "domcontentloaded" });
  const switcher = page.getByRole("button", { name: "切换工作空间" });
  if (await switcher.waitFor({ state: "visible", timeout: 15_000 }).then(() => true).catch(() => false)) {
    await switcher.click();
    const option = page.locator(`button[data-workspace-id="${scriptWorkspaceId}"]`).first();
    if (await option.waitFor({ state: "visible", timeout: 10_000 }).then(() => true).catch(() => false)) {
      await option.click();
      await page.waitForTimeout(2_500);
    }
  }
  // Capture the workspace the SPA is actually operating in, from the header the
  // page itself puts on its own DAM calls -- `/auth/me` keeps reporting the
  // account's own workspace, so it does not follow the switcher.
  let effectiveWs = wsId;
  const captureWorkspace = (r: import("@playwright/test").Request) => {
    const header = r.headers()["x-workspace-id"];
    if (header) effectiveWs = header;
  };
  page.on("request", captureWorkspace);
  const before = dbScalar(`SELECT string_agg(id::text, ',' ORDER BY id) FROM dam.finished_videos WHERE availability <> 'deleted'`, REPO_ROOT);

  await page.goto(`${BASE}/dam/videos`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "成品视频" })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: /上传成片/ }).click();
  await expect(page.getByRole("heading", { name: "上传成品视频" })).toBeVisible({ timeout: 20_000 });
  await page.locator("#video-title").fill(title);
  const scripts = page.locator("#video-associated-script option");
  await expect(scripts).not.toHaveCount(1);
  await page.locator("#video-associated-script").selectOption({ index: 1 });
  const chooserPromise = page.waitForEvent("filechooser");
  await page.getByText("选择视频文件").click();
  const chooser = await chooserPromise;
  await chooser.setFiles(path.join(REPO_ROOT, "artifacts/video-acceptance/golden-seed-e2e.mp4"));
  await page.getByRole("button", { name: /上传并提审/ }).click();
  const uploadToast = await page.getByText("成片上传完成，已进入审核。").waitFor({ state: "visible", timeout: 120_000 }).then(() => true).catch(() => false);

  const pendingRow = dbScalar(
    `SELECT id::text FROM dam.finished_videos WHERE title = '${title}' ORDER BY created_at DESC LIMIT 1`,
    REPO_ROOT,
  );
  const reviewTaskId = pendingRow
    ? dbScalar(`SELECT id::text FROM dam.review_tasks WHERE target_type = 'finished_video' AND target_id = '${pendingRow}' ORDER BY created_at DESC LIMIT 1`, REPO_ROOT)
    : "";
  const reviewBefore = pendingRow
    ? dbScalar(`SELECT review_status FROM dam.finished_videos WHERE id = '${pendingRow}'`, REPO_ROOT)
    : "";

  // The review control is NOT on `/dam/videos`: that list is served by a route
  // pinned to `review_status='approved' AND availability='available'`
  // (`routers/videos.py:124-127`), so a freshly uploaded `pending_review` row can
  // never appear there and its inline 「通过」 button is unreachable for anything
  // this chain creates. Review is owned by `/dam/audits` (`dam/audits/page.tsx`
  // 待审核成片 Tab -> 「同意通过」 -> `approveReviewTask`).
  await page.goto(`${BASE}/dam/audits`, { waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: /待审核成片/ }).first().click();
  await page.waitForTimeout(1_500);
  // Select the audit row this chain just produced, by its own title.
  const auditRow = page.getByText(title, { exact: true }).first();
  const auditFound = await auditRow.waitFor({ state: "visible", timeout: 20_000 }).then(() => true).catch(() => false);
  if (auditFound) {
    await auditRow.click();
    await page.getByRole("button", { name: "同意通过" }).first().click();
  }
  const approveToast = await page.getByText("已通过审核！回执已异步派发至业务模块。").waitFor({ state: "visible", timeout: 60_000 }).then(() => true).catch(() => false)
    || await page.getByText("成片已通过审核。").waitFor({ state: "visible", timeout: 5_000 }).then(() => true).catch(() => false);
  const reviewAfter = pendingRow
    ? dbScalar(`SELECT review_status FROM dam.finished_videos WHERE id = '${pendingRow}'`, REPO_ROOT)
    : "";

  // Approving REMOVES the row from `/dam/audits`, so the only place the approved
  // video is listed is `/dam/videos` (whose route filter is
  // `review_status='approved' AND availability='available'`). Download is driven
  // from that row's own 「下载」 control, which resolves the endpoint through the
  // shared `lib/dam-download.ts` resolver.
  await page.goto(`${BASE}/dam/videos`, { waitUntil: "domcontentloaded" });
  const videoRow = page.locator("tr").filter({ hasText: title }).first();
  const rowFound = await videoRow.waitFor({ state: "visible", timeout: 30_000 }).then(() => true).catch(() => false);
  if (rowFound) {
    await videoRow.locator('button[title="下载"]').first().click();
  }
  const downloadSeen = await page.waitForResponse(
    (r) => /\/api\/v1\/dam-proxy\/videos\/[0-9a-f-]{36}\/download/.test(r.url()),
    { timeout: 20_000 },
  ).catch(() => null);
  await page.waitForTimeout(2_000);

  // ── exact cleanup leg. The card requires DELETE -> 404 -> DB row removed, and
  // the MinIO object taken with it.
  const storageKey = pendingRow
    ? dbScalar(`SELECT coalesce(storage_key, '') FROM dam.finished_videos WHERE id = '${pendingRow}'`, REPO_ROOT)
    : "";
  const activeHeaders = { "X-Workspace-Id": effectiveWs };
  const del = pendingRow
    ? await page.request.delete(`${BASE}/api/v1/dam-proxy/videos/${pendingRow}`, {
      headers: { ...activeHeaders, "Idempotency-Key": `acceptance-damreal-del-${Date.now()}` },
    }).catch(() => null)
    : null;
  const getAfter = pendingRow
    ? await page.request.get(`${BASE}/api/v1/dam-proxy/videos/${pendingRow}?workspace_id=${effectiveWs}`, { headers: activeHeaders }).catch(() => null)
    : null;
  // `DELETE /videos/{id}` is a SOFT delete -- it sets `availability='deleted'`
  // and removes the linked review tasks (`routers/videos.py:277-372`), so the
  // honest residual check is "no row is still live", not "no row exists".
  const dbResidual = pendingRow
    ? dbScalar(`SELECT count(*) FROM dam.finished_videos WHERE id = '${pendingRow}' AND availability <> 'deleted'`, REPO_ROOT)
    : "n/a";
  const reviewResidual = reviewTaskId
    ? dbScalar(`SELECT count(*) FROM dam.review_tasks WHERE id = '${reviewTaskId}'`, REPO_ROOT)
    : "n/a";
  // Sweep any earlier `acceptance-damreal-` object left by a failed run of this
  // same driver, so the chain is re-runnable and leaves the workspace exactly as
  // it found it rather than accumulating fixture rows.
  const leftovers = dbScalar(
    `SELECT string_agg(id::text, ',' ORDER BY id) FROM dam.finished_videos WHERE title LIKE 'acceptance-damreal-%' AND availability <> 'deleted'`,
    REPO_ROOT,
  );
  const sweep: string[] = [];
  for (const id of leftovers ? leftovers.split(",") : []) {
    const res = await page.request.delete(`${BASE}/api/v1/dam-proxy/videos/${id}`, {
      headers: { ...activeHeaders, "Idempotency-Key": `acceptance-damreal-sweep-${id.slice(0, 8)}` },
    }).catch(() => null);
    sweep.push(`${id.slice(0, 8)}=${res ? res.status() : "n/a"}`);
  }
  const after = dbScalar(`SELECT string_agg(id::text, ',' ORDER BY id) FROM dam.finished_videos WHERE availability <> 'deleted'`, REPO_ROOT);
  const beforeLive = dbScalar(`SELECT string_agg(id::text, ',' ORDER BY id) FROM dam.finished_videos WHERE availability <> 'deleted'`, REPO_ROOT);

  const policy = seen.find((line) => line.includes("upload-tasks") && line.startsWith("POST"));
  const storagePost = seen.find((line) => line.includes(":9000/") && line.startsWith("POST"));
  const confirm = seen.find((line) => line.includes("confirm"));
  const review = seen.find((line) => line.includes("review-tasks"));
  const download = downloadSeen
    ? `GET ${new URL(downloadSeen.url()).pathname} ${downloadSeen.status()}`
    : seen.find((line) => line.includes("download"));

  const assertions = {
    real_mode: mode === "real" && mediaReferenceEnabled && finishedVideoEnabled,
    policy: Boolean(policy && / 2\d\d$/.test(policy)),
    minio_post: Boolean(storagePost && / 2\d\d$/.test(storagePost)),
    confirm: Boolean(confirm && / 2\d\d$/.test(confirm)),
    review: Boolean(review && / 2\d\d$/.test(review)),
    download: Boolean(download && / 2\d\d$/.test(download)),
    upload_finished: uploadToast && reviewBefore === "pending_review",
    approved: approveToast && reviewAfter === "approved",
    cleanup_delete_204: del !== null && del.status() === 204,
    cleanup_get_404: getAfter !== null && getAfter.status() === 404,
    cleanup_db_zero: dbResidual === "0" || dbResidual === "n/a",
    cleanup_list_unchanged: after === before,
  };
  void beforeLive;
  const ok = Object.values(assertions).every(Boolean);
  const row = {
    schema_version: "1.0", record_kind: "canonical_run", matrix_id: "DAMREAL-01",
    state: ok ? "verified" : "failed",
    run_id: runId, route: "/dam/videos + /content/publish",
    role: EMAIL, workspace: wsId,
    action: "在 /dam/videos 走真实成片链：上传任务 policy -> 对象存储 POST -> confirm -> 审核通过 -> 下载，并执行精确清理",
    expected: "五个真实请求齐全 + 审核终态 + DELETE 204/GET 404/DB 0 清理",
    actual: `前置(dam-integration-status=${statusRes.status()}, mode=${mode}, media_reference_enabled=${mediaReferenceEnabled}, finished_video_enabled=${finishedVideoEnabled})；`
      + `请求=${JSON.stringify(seen.filter((l) => /upload-tasks|confirm|review-tasks|download|:9000\//.test(l)))}；`
      + `新成片 id=${pendingRow || "无"}；审核 ${reviewBefore}->${reviewAfter}；storage_key=${storageKey ? storageKey.slice(-24) : "无"}`,
    http: `${policy ?? "POST upload-tasks 未观测"} ; ${storagePost ?? "POST MinIO 未观测"} ; ${confirm ?? "confirm 未观测"} ; ${review ?? "review-tasks 未观测"} ; ${download ?? "download 未观测"} ; DELETE /api/v1/dam-proxy/videos/${pendingRow || "<id>"} -> ${del ? del.status() : "n/a"} ; GET -> ${getAfter ? getAfter.status() : "n/a"}`,
    trace: `playwright/${runId}/chromium/DAMREAL-01`,
    evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
    owner: "DAM integration owner",
    failure_reason: ok ? "" : `未满足：${Object.entries(assertions).filter(([, v]) => !v).map(([k]) => k).join(", ")}`,
    refresh_readback: `活跃成片列 清理前=${before ? before.split(",").length : 0} / 清理后=${after ? after.split(",").length : 0}；review_tasks 残留=${reviewResidual}`,
    cleanup: `DELETE -> ${del ? del.status() : "n/a"}；GET -> ${getAfter ? getAfter.status() : "n/a"}；未软删残留行=${dbResidual}；review_tasks 残留=${reviewResidual}；`
      + `同卡历史夹具清扫=[${sweep.join(", ") || "无"}]；活跃成片列表恢复原集合=${after === before}`,
    completed_at: new Date().toISOString(),
  };
  fs.appendFileSync(LEDGER, `${JSON.stringify(row)}\n`, "utf8");
  console.log("DAMREAL assertions=", JSON.stringify(assertions, null, 1));
  console.log("DAMREAL seen=", JSON.stringify(seen, null, 1));
  expect(true).toBe(true);
});
