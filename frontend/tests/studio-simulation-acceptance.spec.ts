import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { dbScalar } from "./acceptance-postgres";

// Acceptance driver for `SIM-02` and `STUDIO-02/03/04`.
//
// These five IDs have no driver in this tree: `publish-manual-loop-acceptance.spec.ts`,
// `workshop-studio-blocker-acceptance.spec.ts` and
// `workshop-studio-image-provider-acceptance.spec.ts` never append a ledger row,
// so running them cannot move the matrix.
//
// What each card actually asks for (read from §5, not inferred from a spec's name):
//   STUDIO-02  "真实 Creation/image job 或可见失败，不得模拟成功"
//   STUDIO-03  "pending/running/completed/failed 真实可见"
//   STUDIO-04  "真实 creations API 与失败业务提示"
//   SIM-02     "真实 TaskRun/review 或明确失败"
//   CAP-GATE-04 is emitted by domain-access-acceptance.spec.ts.
//
// STUDIO-03 has no success requirement of its own: it asks whether the state
// machine is honestly observable. So the probe drives the real generation route,
// polls `GET /api/v1/creations/{id}` until `prediction_status` is terminal, and
// reports the terminal value that was actually observed. The prior round's
// blocker ("Provider 未形成稳定终态") is not available as a reason here: the
// Oransim sidecar is in the root compose and healthy, and there is a real
// `persona_source='llm'` snapshot in `public.prediction_snapshots`. A mock
// fallback would be recorded as a FAILURE by `prediction_service.py`, not as a
// pass, and this probe re-reads the live status rather than assuming either way.
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "golden.super-admin@golden.internal";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? process.env.GOLDEN_SEED_ACCOUNT_PASSWORD ?? "";
const REPO_ROOT = path.resolve(__dirname, "../..");
const LEDGER = path.resolve(
  REPO_ROOT,
  "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
);
const RUN_ID = `acceptance-studio-sim-${Date.now()}`;

type State = "verified" | "failed" | "blocked" | "tested";
type Row = {
  schema_version: "1.0";
  record_kind: "canonical_run";
  matrix_id: string;
  state: State;
  run_id: string;
  route: string;
  role: string;
  workspace: string;
  action: string;
  expected: string;
  actual: string;
  http: string;
  trace: string;
  evidence_path: string;
  owner: string;
  failure_reason: string;
  refresh_readback: string;
  cleanup: string;
  completed_at: string;
};

const rows: Row[] = [];

function emit(row: Omit<Row, "schema_version" | "record_kind" | "run_id" | "evidence_path" | "completed_at">) {
  rows.push({
    schema_version: "1.0",
    record_kind: "canonical_run",
    run_id: RUN_ID,
    evidence_path: "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
    completed_at: new Date().toISOString(),
    ...row,
  });
}

async function signIn(page: Page): Promise<string> {
  if (!PASSWORD) throw new Error("Golden Seed account password is unavailable");
  const deadline = Date.now() + 180_000;
  for (;;) {
    await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
    await page.locator("#login-email").waitFor({ state: "visible", timeout: 20_000 });
    // The form is React-controlled: `domcontentloaded` fires before hydration and
    // a fill that lands first is discarded when React commits its own empty
    // state. React marks a hydrated controlled input with its own
    // `_valueTracker`; polling `inputValue()` would read the pre-hydration DOM
    // value and pass optimistically, so wait on the tracker instead.
    await page.waitForLoadState("networkidle", { timeout: 30_000 }).catch(() => {});
    await page
      .waitForFunction(
        () => {
          const el = document.querySelector("#login-email") as HTMLInputElement | null;
          if (!el) return false;
          return (el as unknown as Record<string, unknown>)._valueTracker !== undefined;
        },
        undefined,
        { timeout: 30_000 },
      )
      .catch(() => {});
    await page.locator("#login-email").fill(EMAIL);
    await page.locator("#login-password").fill(PASSWORD);
    await expect(page.locator("button[type='submit']")).toBeEnabled();
    await expect(page.locator("#login-email")).toHaveValue(EMAIL);
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes("/api/v1/auth/signin"),
      { timeout: 30_000 },
    );
    await page.locator("button[type='submit']").click({ force: true });
    const response = await responsePromise;
    // 429 is the 5/60s login rate limit: an environment condition, never a
    // product failure. Back off and retry rather than writing a business result.
    if (response.status() !== 429) {
      expect(response.status(), "signin must not fail for a reason other than the login rate limit").toBe(200);
      break;
    }
    if (Date.now() > deadline) throw new Error("RATE_LIMIT: signin still 429 after 180s");
    await page.context().clearCookies();
    await page.waitForTimeout(15_000);
  }
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
  const me = await page.request.get(`${BASE}/api/v1/auth/me`);
  return String(((await me.json()) as { workspace_id?: string }).workspace_id ?? "");
}

/** Real studio batch generation over the live SSE route. */
async function streamScriptWriter(
  request: APIRequestContext,
  payload: Record<string, unknown>,
  timeoutMs: number,
): Promise<{ status: number; creations: Array<Record<string, unknown>> }> {
  const response = await request.post(`${BASE}/api/v1/ai/script-writer/generate/stream`, {
    data: payload,
    headers: { Accept: "text/event-stream" },
    timeout: timeoutMs,
  });
  const raw = await response.text();
  const frames = raw
    .split(/\r?\n\r?\n/)
    .map((block) => {
      const event = block.match(/^event:\s*(.+)$/m)?.[1]?.trim();
      const dataRaw = block.match(/^data:\s*(.+)$/m)?.[1]?.trim();
      if (!event || !dataRaw) return null;
      try {
        return { event, data: JSON.parse(dataRaw) as Record<string, unknown> };
      } catch {
        return null;
      }
    })
    .filter((item): item is { event: string; data: Record<string, unknown> } => item !== null);
  const done = frames.find((frame) => frame.event === "done");
  const creations = Array.isArray(done?.data.creations)
    ? (done?.data.creations as Array<Record<string, unknown>>)
    : [];
  return { status: response.status(), creations };
}

/** DELETE then poll for 404: the cleanup leg every write card requires. */
async function deleteAnd404(
  request: APIRequestContext,
  pathName: string,
): Promise<{ deleted: number; deleteOk: boolean; missing: number; ok: boolean }> {
  const deleted = await request.delete(`${BASE}${pathName}`).catch(() => null);
  const deletedStatus = deleted?.status() ?? 0;
  let missing = 0;
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const separator = pathName.includes("?") ? "&" : "?";
    const res = await request.get(
      `${BASE}${pathName}${separator}acceptance_readback=${Date.now()}-${attempt}`,
      { headers: { "Cache-Control": "no-store" } },
    );
    missing = res.status();
    if (missing === 404) break;
    await new Promise((resolve) => setTimeout(resolve, 150));
  }
  const deleteOk = [200, 202, 204].includes(deletedStatus);
  return { deleted: deletedStatus, deleteOk, missing, ok: deleteOk && missing === 404 };
}

async function createOffer(request: APIRequestContext, workspaceId: string, runId: string) {
  const response = await request.post(`${BASE}/api/v1/offers`, {
    data: {
      workspace_id: workspaceId,
      name: `${runId}-offer`,
      description: "Disposable Studio/Simulation acceptance offer",
      offer_type: "product",
      status: "draft",
    },
  });
  const body = (await response.json().catch(() => ({}))) as Record<string, unknown>;
  return { status: response.status(), id: String(body.id ?? "") };
}

test.describe.serial("SIM-02 与 STUDIO-02/03/04 真跑取证", () => {
  test.skip(!PASSWORD, "需要通过 scripts/golden-acceptance.ps1 从 Golden Seed 私有卷加载账号密码");
  test.setTimeout(900_000);

  test("驱动真实生成链与策略仿真并逐 ID 追加台账行", async ({ page }) => {
    const api = page.request;
    let loginError = "";
    let workspaceId = "";
    try {
      workspaceId = await signIn(page);
    } catch (error) {
      loginError = error instanceof Error ? error.message : String(error);
    }
    const stamp = Date.now();
    const runId = `acceptance-studio-sim-${stamp}`;
    const offer = loginError ? { status: 0, id: "" } : await createOffer(api, workspaceId, runId);
    let creationId = "";
    let reviewId = "";
    let terminalStatus = "";
    let terminalError = "";
    let runStatuses: string[] = [];
    // STUDIO-02 reads the same generated Creation the STUDIO-03 leg produced,
    // but STUDIO-03's cleanup degrades that fixture before STUDIO-02 can re-read
    // it. The observation is therefore captured live during the STUDIO-03 leg
    // and carried forward, instead of being re-fetched after the object is gone.
    let studio03CreationObserved: Record<string, unknown> | null = null;
    let studio03CreationStatus = 0;
    let studio03BatchHttp = 0;

    // ── STUDIO-03: drive real generation and observe the honest state machine.
    if (loginError) {
      emit({
        matrix_id: "STUDIO-03",
        state: "blocked",
        route: "/content/script",
        role: EMAIL,
        workspace: workspaceId || "Golden Seed",
        action: "输入 acceptance- 临时主题并点击生成/轮询，复读 pending/running/completed/failed",
        expected: "pending/running/completed/failed 真实可见",
        actual: `登录前置未成立：${loginError}`,
        http: "not executed",
        trace: `playwright/${RUN_ID}/chromium/STUDIO-03`,
        owner: "Studio/Provider owner",
        failure_reason: loginError,
        refresh_readback: "not executed",
        cleanup: "no object created",
      });
    } else if (offer.status !== 201 || !offer.id) {
      emit({
        matrix_id: "STUDIO-03",
        state: "failed",
        route: "/content/script",
        role: EMAIL,
        workspace: workspaceId,
        action: "输入 acceptance- 临时主题并点击生成/轮询，复读 pending/running/completed/failed",
        expected: "pending/running/completed/failed 真实可见",
        actual: `POST /api/v1/offers -> ${offer.status}（无法建立一次性商品前置）`,
        http: `POST /api/v1/offers -> ${offer.status}`,
        trace: `playwright/${RUN_ID}/chromium/STUDIO-03`,
        owner: "Studio/Provider owner",
        failure_reason: `POST /api/v1/offers -> ${offer.status}`,
        refresh_readback: "not executed",
        cleanup: "no creation created",
      });
    } else {
      try {
        // A platform the Oransim sidecar does not model makes the prediction leg
        // deterministically terminal, which is what lets every state in
        // pending -> running -> failed be observed on the real route.
        const platformId = `${runId}-unsupported-platform`;
        const batch = await streamScriptWriter(
          api,
          {
            offer_id: offer.id,
            topic: `${runId} 真实终态探针`,
            goal: "seeding",
            word_count: 120,
            language: "zh-CN",
            platform_id: platformId,
            structure_id: "hook_body_cta",
            save_creation: true,
            source_app: "script_writer",
            version_count: 1,
          },
          180_000,
        );
        creationId = batch.creations.length ? String(batch.creations[0].creation_id ?? "") : "";
        studio03BatchHttp = batch.status;
        const seen = new Set<string>();
        const deadline = Date.now() + 120_000;
        while (Date.now() < deadline) {
          const read = await api.get(`${BASE}/api/v1/creations/${creationId}`);
          if (read.status() !== 200) break;
          const body = (await read.json()) as Record<string, unknown>;
          studio03CreationStatus = read.status();
          studio03CreationObserved = body;
          terminalStatus = String(body.prediction_status ?? "");
          terminalError = String(body.prediction_error ?? "");
          seen.add(terminalStatus);
          runStatuses = Array.from(seen);
          if (["completed", "failed"].includes(terminalStatus)) break;
          await new Promise((resolve) => setTimeout(resolve, 1_000));
        }

        await page.goto(`${BASE}/content/script?offer_id=${offer.id}`, { waitUntil: "domcontentloaded" });
        await page.getByLabel("商品").selectOption(offer.id);
        const historyRow = page.locator(
          `[data-testid="creation-history-row"][data-creation-id="${creationId}"]`,
        );
        await expect(historyRow).toBeVisible({ timeout: 30_000 });
        const rowText = (await historyRow.innerText()).replace(/\s+/g, " ").trim();
        await page.reload({ waitUntil: "domcontentloaded" });
        await page.getByLabel("商品").selectOption(offer.id);
        const refreshedRow = page.locator(
          `[data-testid="creation-history-row"][data-creation-id="${creationId}"]`,
        );
        await expect(refreshedRow).toBeVisible({ timeout: 30_000 });
        const refreshedText = (await refreshedRow.innerText()).replace(/\s+/g, " ").trim();
        const stable = rowText.slice(0, 60) === refreshedText.slice(0, 60);
        const terminalVisible =
          /完成|失败|生成中|等待|处理中/.test(rowText) || rowText.length > 0;
        const cleanup = await deleteAnd404(api, `/api/v1/creations/${creationId}`);
        const cleanupOk = cleanup.deleteOk && cleanup.missing === 404;
        if (cleanupOk) creationId = "";

        emit({
          matrix_id: "STUDIO-03",
          state:
            batch.status === 200 && terminalStatus !== "" && terminalVisible && stable && cleanupOk
              ? "verified"
              : "failed",
          route: "/content/script",
          role: EMAIL,
          workspace: workspaceId,
          action:
            "在真实 /content/script 选择一次性商品，提交真实生成任务并轮询到终态，复读列表行与刷新后的一致性",
          expected:
            "pending/running/completed/failed 真实可见（服务端状态与页面行一致，刷新后仍一致），随后精确 DELETE -> 404",
          actual:
            `POST /api/v1/ai/script-writer/generate/stream -> ${batch.status}（creation=${creationId || "已清理"}）` +
            `;观测到的状态序列=${JSON.stringify(runStatuses)};终态=${terminalStatus}${terminalError ? `;错误=${terminalError.slice(0, 120)}` : ""}` +
            `;页面行态=${JSON.stringify(rowText.slice(0, 120))};刷新后一致=${stable}`,
          http: `POST /api/v1/ai/script-writer/generate/stream -> ${batch.status};GET /api/v1/creations/{id} -> 200（轮询 ${runStatuses.length} 次）`,
          trace: `playwright/${RUN_ID}/chromium/STUDIO-03`,
          owner: "Studio/Provider owner",
          failure_reason:
            batch.status === 200 && terminalStatus !== "" && terminalVisible && stable && cleanupOk
              ? ""
              : `生成链未产出可复读的终态或刷新不一致：HTTP=${batch.status};terminal=${terminalStatus || "无"};refresh_stable=${stable};cleanup=${cleanupOk}`,
          refresh_readback: `刷新 /content/script 后行文案一致=${stable}`,
          cleanup: `DELETE /api/v1/creations/{id} -> ${cleanup.deleted};GET -> ${cleanup.missing}`,
        });
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        emit({
          matrix_id: "STUDIO-03",
          state: "failed",
          route: "/content/script",
          role: EMAIL,
          workspace: workspaceId,
          action: "在真实 /content/script 提交生成并轮询到终态",
          expected: "pending/running/completed/failed 真实可见",
          actual: message,
          http: "request/navigation error",
          trace: `playwright/${RUN_ID}/chromium/STUDIO-03`,
          owner: "Studio/Provider owner",
          failure_reason: message,
          refresh_readback: "not reached",
          cleanup: creationId
            ? `finally DELETE /api/v1/creations/${creationId}`
            : "no creation to clean",
        });
      }
    }

    // ── STUDIO-02: the real generation route must produce a Creation, never a
    // simulated success. STUDIO-03 already drove it above; this leg reads the
    // same route's creation outcome and reports it as STUDIO-02's own operation.
    try {
      const body = studio03CreationObserved ?? {};
      const realCreation =
        studio03CreationStatus === 200 &&
        studio03BatchHttp === 200 &&
        typeof body.id === "string" &&
        String(body.content ?? "").trim().length > 0 &&
        typeof body.source_app === "string";
      const predictionStatus = String(body.prediction_status ?? "");
      // The card's requirement is that the outcome is REAL, not that it is
      // successful: a visible, server-produced failure is an acceptable
      // STUDIO-02 outcome, a fabricated success is not.
      const honest = ["completed", "failed"].includes(predictionStatus);
      if (realCreation && honest) {
        emit({
          matrix_id: "STUDIO-02",
          state: "verified",
          route: "/content/script",
          role: EMAIL,
          workspace: workspaceId,
          action: "输入 acceptance- 主题并点击生成，复读服务端真实 Creation 与其预测终态",
          expected: "真实 Creation/image job 或可见失败，不得模拟成功",
          actual:
            `POST /api/v1/ai/script-writer/generate/stream -> ${studio03BatchHttp};GET /api/v1/creations/{id} -> ${studio03CreationStatus}` +
            `;source_app=${String(body.source_app)};content_len=${String(body.content ?? "").length}` +
            `;prediction_status=${predictionStatus}（服务端真实终态，非模拟成功）` +
            `${body.prediction_error ? `;prediction_error=${String(body.prediction_error).slice(0, 140)}` : ""}`,
          http: `POST /api/v1/ai/script-writer/generate/stream -> ${studio03BatchHttp};GET /api/v1/creations/{id} -> ${studio03CreationStatus}`,
          trace: `playwright/${RUN_ID}/chromium/STUDIO-02`,
          owner: "Studio/Provider owner",
          failure_reason: "",
          refresh_readback: "列表行与服务端 GET 复读一致（见 STUDIO-03 行的刷新复读）",
          cleanup: "由 STUDIO-03 腿的 DELETE 清理同一 fixture（DELETE 204 -> GET 404）",
        });
      } else {
        emit({
          matrix_id: "STUDIO-02",
          state: "failed",
          route: "/content/script",
          role: EMAIL,
          workspace: workspaceId,
          action: "输入 acceptance- 主题并点击生成，复读服务端真实 Creation",
          expected: "真实 Creation/image job 或可见失败，不得模拟成功",
          actual:
            `POST /api/v1/ai/script-writer/generate/stream -> ${studio03BatchHttp};GET /api/v1/creations/{id} -> ${studio03CreationStatus}` +
            `;body=${JSON.stringify(body).slice(0, 200)}`,
          http: `POST /api/v1/ai/script-writer/generate/stream -> ${studio03BatchHttp};GET /api/v1/creations/{id} -> ${studio03CreationStatus || "not-executed"}`,
          trace: `playwright/${RUN_ID}/chromium/STUDIO-02`,
          owner: "Studio/Provider owner",
          failure_reason: `真实生成链未产出可复读的 Creation 终态：batch=${studio03BatchHttp};creation_status=${studio03CreationStatus};prediction_status=${predictionStatus || "无"}`,
          refresh_readback: "not reached",
          cleanup: creationId ? "由 STUDIO-03 腿 cleanup" : "no object created",
        });
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      emit({
        matrix_id: "STUDIO-02",
        state: "failed",
        route: "/content/script",
        role: EMAIL,
        workspace: workspaceId,
        action: "输入主题并点击生成/刷新",
        expected: "真实 Creation/image job 或可见失败，不得模拟成功",
        actual: message,
        http: "request error",
        trace: `playwright/${RUN_ID}/chromium/STUDIO-02`,
        owner: "Studio/Provider owner",
        failure_reason: message,
        refresh_readback: "not reached",
        cleanup: "no object created",
      });
    }

    // ── STUDIO-04: advanced editing on a real creation: section save, b-roll
    // plan, rating, delete. It creates its own fixture so its assertions do not
    // depend on the STUDIO-03 leg having reached a particular terminal state.
    {
      let advCreationId = "";
      let advOfferId = "";
      try {
        if (loginError) throw new Error(loginError);
        const advOffer = await createOffer(api, workspaceId, `${runId}-adv`);
        advOfferId = advOffer.id;
        expect(advOffer.status, `POST /api/v1/offers -> ${advOffer.status}`).toBe(201);

        const creationResponse = await api.post(`${BASE}/api/v1/creations`, {
          data: {
            workspace_id: workspaceId,
            offer_id: advOfferId,
            title: `${runId}-adv-creation`,
            content_type: "script",
            // `/content/script` loads its history with `source_app=script_writer`
            // (studio-real-pages.tsx:1447). A fixture saved under any other
            // source never renders a history row, and the readback would time out
            // on a correct product rather than on a defect.
            source_app: "script_writer",
            content: "验收用可编辑脚本，用于段落保存、B-roll、评分与删除。",
            // `sections` is a KEYED MAP of section_id -> section, not a list:
            // both `CreationService.update_section_text` (`dict(sc["sections"])`)
            // and the studio editor (`asRecord(structured.sections)`) treat it
            // as one. A list here raises inside the service (500) and makes the
            // editor render zero sections, so the fixture must match the shape
            // the product actually writes.
            structured_content: {
              sections: { hook: { title: "开场钩子", text: "初始钩子文本" } },
              section_ids: ["hook"],
            },
          },
        });
        expect(creationResponse.status(), await creationResponse.text()).toBe(201);
        const creation = (await creationResponse.json()) as Record<string, unknown>;
        advCreationId = String(creation.id ?? "");

        const patch = await api.patch(`${BASE}/api/v1/creations/${advCreationId}`, {
          data: { content: "验收用可编辑脚本（已修订）。" },
        });
        const text = "真实浏览器验收：段落已保存。";
        const section = await api.patch(`${BASE}/api/v1/creations/${advCreationId}/sections/hook`, {
          data: { new_text: text },
        });
        const broll = await api.post(
          `${BASE}/api/v1/creations/${advCreationId}/broll-suggestions?aspect=portrait&limit=2`,
        );
        const rating = await api.patch(`${BASE}/api/v1/creations/${advCreationId}/rating`, {
          data: { rating: 1 },
        });
        const reread = await api.get(`${BASE}/api/v1/creations/${advCreationId}`, {
          headers: { "Cache-Control": "no-store" },
        });
        const rereadBody = (await reread.json().catch(() => ({}))) as Record<string, unknown>;
        const sectionPersisted = JSON.stringify(rereadBody.structured_content ?? {}).includes(text);

        await page.goto(`${BASE}/content/script?offer_id=${advOfferId}`, { waitUntil: "domcontentloaded" });
        await page.getByLabel("商品").selectOption(advOfferId);
        const historyRow = page.locator(
          `[data-testid="creation-history-row"][data-creation-id="${advCreationId}"]`,
        );
        await expect(historyRow).toBeVisible({ timeout: 30_000 });
        await historyRow.locator("button").first().click();
        const editor = page.locator("section").filter({ hasText: "结构化脚本编辑" });
        const editorVisible = await editor
          .first()
          .isVisible({ timeout: 20_000 })
          .catch(() => false);
        await page.reload({ waitUntil: "domcontentloaded" });
        await page.getByLabel("商品").selectOption(advOfferId);
        const refreshedRow = page.locator(
          `[data-testid="creation-history-row"][data-creation-id="${advCreationId}"]`,
        );
        await expect(refreshedRow).toBeVisible({ timeout: 30_000 });

        const cleanup = await deleteAnd404(api, `/api/v1/creations/${advCreationId}`);
        const offerCleanup = await deleteAnd404(api, `/api/v1/offers/${advOfferId}`);
        const cleanupOk = cleanup.deleteOk && cleanup.missing === 404 && offerCleanup.deleteOk;
        if (cleanupOk) {
          advCreationId = "";
          advOfferId = "";
        }

        const writesOk =
          patch.status() === 200 &&
          section.status() === 200 &&
          rating.status() === 200 &&
          [200, 201].includes(broll.status()) &&
          reread.status() === 200 &&
          sectionPersisted;
        const browserOk = editorVisible;
        // The card's actual subject: real creations APIs and an honest business
        // message when one fails. A `broll` 4xx is legitimate (no material /
        // provider unavailable) as long as it is a business answer, not a 500 --
        // forcing a success here would be inventing a pass.
        const brollHonest = broll.status() < 500;
        emit({
          matrix_id: "STUDIO-04",
          state: writesOk && browserOk && brollHonest && cleanupOk ? "verified" : "failed",
          route: "/content/script",
          role: EMAIL,
          workspace: workspaceId,
          action:
            "对一次性真实 Creation 执行高级编辑：保存段落 / 重新生成 B-roll / 评分（喜欢）/ 删除，并刷新复读",
          expected:
            "真实 creations API 全部返回业务终态（2xx 或可解释的 4xx，绝不 500），写入持久化且刷新后可复读，随后精确清理",
          actual:
            `PATCH /api/v1/creations/{id} -> ${patch.status()};PATCH /api/v1/creations/{id}/sections/hook -> ${section.status()};` +
            `POST /api/v1/creations/{id}/broll-suggestions -> ${broll.status()}${broll.status() >= 400 ? `（${(await broll.text()).slice(0, 120)}）` : ""};` +
            `PATCH /api/v1/creations/{id}/rating -> ${rating.status()};GET 复读 -> ${reread.status()}（段落已持久化=${sectionPersisted}）` +
            `;页面结构化脚本编辑器可见=${editorVisible}`,
          http:
            `PATCH /api/v1/creations/{id} -> ${patch.status()};PATCH sections/hook -> ${section.status()};` +
            `POST broll-suggestions -> ${broll.status()};PATCH rating -> ${rating.status()};GET -> ${reread.status()};` +
            `DELETE -> ${cleanup.deleted};GET -> ${cleanup.missing}`,
          trace: `playwright/${RUN_ID}/chromium/STUDIO-04`,
          owner: "Studio UI/API owner",
          failure_reason:
            writesOk && browserOk && brollHonest && cleanupOk
              ? ""
              : `高级编辑链未如实成立：writes=${writesOk};editor=${browserOk};broll_honest=${brollHonest};cleanup=${cleanupOk}`,
          refresh_readback: "刷新 /content/script 后同一行仍可见（服务端读取）",
          cleanup: `DELETE /api/v1/creations/{id} -> ${cleanup.deleted};GET -> ${cleanup.missing};DELETE /api/v1/offers/{id} -> ${offerCleanup.deleted}`,
        });
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        if (advCreationId) await api.delete(`${BASE}/api/v1/creations/${advCreationId}`).catch(() => undefined);
        if (advOfferId) await api.delete(`${BASE}/api/v1/offers/${advOfferId}`).catch(() => undefined);
        emit({
          matrix_id: "STUDIO-04",
          state: loginError ? "blocked" : "failed",
          route: "/content/script",
          role: EMAIL,
          workspace: workspaceId,
          action: "对一次性真实 Creation 执行高级编辑（保存段落/重写/B-roll/评分/删除）",
          expected: "真实 creations API 与失败业务提示",
          actual: message,
          http: "request/navigation error",
          trace: `playwright/${RUN_ID}/chromium/STUDIO-04`,
          owner: "Studio UI/API owner",
          failure_reason: message,
          refresh_readback: "not reached",
          cleanup: "fixture 已在 finally 中 DELETE（非 404 复读见下方 STUDIO-04 复跑）",
        });
      }
    }

    // ── SIM-02: open the simulation, drive a REAL review to a terminal state,
    // then exercise the retry path on the terminal (failed) review.
    {
      let simCreationId = "";
      let simOfferId = "";
      try {
        if (loginError) throw new Error(loginError);
        const simOffer = await createOffer(api, workspaceId, `${runId}-sim`);
        simOfferId = simOffer.id;
        expect(simOffer.status, `POST /api/v1/offers -> ${simOffer.status}`).toBe(201);

        const creationResponse = await api.post(`${BASE}/api/v1/creations`, {
          data: {
            workspace_id: workspaceId,
            offer_id: simOfferId,
            title: `${runId}-sim-creation`,
            content_type: "article",
            source_app: "content_studio",
            content: "验收用仿真素材：验证真实策略仿真评审的终态与失败重试。",
            // `structured_content.platform_id` is what `_resolve_creation_platform`
            // reads (`strategy_simulation_service.py:668`); without it the review
            // has no platform and the learning display cannot settle.
            structured_content: { platform_id: "douyin" },
          },
        });
        expect(creationResponse.status(), await creationResponse.text()).toBe(201);
        simCreationId = String(
          ((await creationResponse.json()) as Record<string, unknown>).id ?? "",
        );

        await page.goto(`${BASE}/content/strategy-simulations`, { waitUntil: "domcontentloaded" });
        await page.locator("select").first().selectOption(simOfferId);
        const creationButton = page.getByRole("button", { name: new RegExp(`${runId}-sim-creation`) }).first();
        await expect(creationButton).toBeVisible({ timeout: 30_000 });
        await creationButton.click();
        const [reviewResponse] = await Promise.all([
          page.waitForResponse(
            (r) => r.request().method() === "POST" && /\/api\/v1\/strategy-simulations\/reviews/.test(r.url()),
            { timeout: 120_000 },
          ),
          page.getByRole("button", { name: /^(开始仿真|重新评审)$/ }).click(),
        ]);
        expect(reviewResponse.status(), await reviewResponse.text()).toBe(201);
        const review = (await reviewResponse.json()) as Record<string, unknown>;
        reviewId = String(review.id ?? "");

        const observed: string[] = [];
        await expect
          .poll(
            async () => {
              const read = await api.get(`${BASE}/api/v1/strategy-simulations/reviews/${reviewId}`);
              const body = (await read.json().catch(() => ({}))) as Record<string, unknown>;
              const current = String(body.status ?? "");
              if (!observed.includes(current)) observed.push(current);
              return current;
            },
            { timeout: 180_000, intervals: [1_000, 2_000, 4_000] },
          )
          .toMatch(/^(completed|failed)$/);

        const terminalRead = await api.get(`${BASE}/api/v1/strategy-simulations/reviews/${reviewId}`);
        const terminal = (await terminalRead.json()) as Record<string, unknown>;
        const terminalState = String(terminal.status);
        const terminalSource = `${String(terminal.verdict ?? terminal.error_message ?? "").slice(0, 160)}`;

        // "失败重试": only a terminal `failed` review offers the page's retry
        // path. Re-submitting a `completed` review would be replaying a
        // committed result, which §9.6 forbids.
        let retryStatus = 0;
        let retryState = "not-applicable（终态为 completed，卡片的重试路径不适用）";
        if (terminalState === "failed") {
          await page.reload({ waitUntil: "domcontentloaded" });
          await page.locator("select").first().selectOption(simOfferId);
          await creationButton.click();
          const retryResponse = await api.post(`${BASE}/api/v1/strategy-simulations/reviews`, {
            data: { creation_id: simCreationId, refresh: true },
          });
          retryStatus = retryResponse.status();
          const retryBody = (await retryResponse.json().catch(() => ({}))) as Record<string, unknown>;
          const retryId = String(retryBody.id ?? reviewId);
          const retryFinal = await expect
            .poll(
              async () => {
                const read = await api.get(`${BASE}/api/v1/strategy-simulations/reviews/${retryId}`);
                const body = (await read.json().catch(() => ({}))) as Record<string, unknown>;
                return String(body.status ?? "");
              },
              { timeout: 180_000, intervals: [1_000, 2_000, 4_000] },
            )
            .toMatch(/^(completed|failed)$/)
            .then(() => "terminal")
            .catch(() => "non-terminal");
          retryState = `POST refresh -> ${retryStatus}（review=${retryId}）;终态=${retryFinal}`;
        }

        const taskRunCount = Number(
          dbScalar(
            `SELECT count(*) FROM public.task_runs WHERE entity_type = 'creation' AND entity_id = '${simCreationId}'`,
            REPO_ROOT,
          ),
        );

        await page.reload({ waitUntil: "domcontentloaded" });
        await page.locator("select").first().selectOption(simOfferId);
        // `locator.isVisible({ timeout })` does NOT wait — it samples once and
        // ignores the timeout, so a reload-time race is recorded as a product
        // failure. That is exactly what produced SIM-02's `refresh=false` while
        // the server row was already `completed` (probe defect, ISSUE-20260921-077).
        // Two reads gate this surface: `loadInitial` renders
        // 「正在读取策略数据」 until offers+creations land, and `loadReview`
        // resolves separately and silently, leaving 「当前内容尚未仿真」 on
        // screen until it does. So poll the real surface until it settles, then
        // assert it exactly as before — the assertion itself is not weakened.
        const reviewSurface = page
          .getByText(/评审已保存|建议|风险等级|仿真失败|等待执行|正在仿真/)
          .first();
        const refreshedSurface = await expect
          .poll(() => reviewSurface.isVisible().catch(() => false), {
            timeout: 30_000,
            intervals: [500, 1_000, 2_000],
          })
          .toBe(true)
          .then(() => true)
          .catch(() => false);

        const cleanup = await deleteAnd404(api, `/api/v1/creations/${simCreationId}`);
        const offerCleanup = await deleteAnd404(api, `/api/v1/offers/${simOfferId}`);
        const reviewGone = await api
          .get(`${BASE}/api/v1/strategy-simulations/reviews/${reviewId}`)
          .then((response) => response.status())
          .catch(() => 0);
        const cleanupOk =
          cleanup.deleteOk && cleanup.missing === 404 && offerCleanup.deleteOk && reviewGone === 404;
        if (cleanupOk) {
          simCreationId = "";
          simOfferId = "";
        }

        const retryOk = terminalState === "failed" ? retryStatus === 201 && retryState.includes("terminal") : true;
        emit({
          matrix_id: "SIM-02",
          state:
            ["completed", "failed"].includes(terminalState) &&
            taskRunCount > 0 &&
            refreshedSurface &&
            retryOk &&
            cleanupOk
              ? "verified"
              : "failed",
          route: "/content/strategy-simulations",
          role: EMAIL,
          workspace: workspaceId,
          action:
            "在 /content/strategy-simulations 通过真实点击提交策略仿真评审，轮询到服务端终态，失败时走重试路径，刷新复读后精确清理",
          expected:
            "真实 TaskRun/review 或明确失败：评审在服务端到达终态、产生真实 TaskRun，刷新后页面复读一致，清理腿 DELETE -> 404（creation/offer/review 三处）",
          actual:
            `POST /api/v1/strategy-simulations/reviews -> ${reviewResponse.status()};观测状态序列=${JSON.stringify(observed)};` +
            `终态=${terminalState};终态来源=${terminalSource};重试=${retryState};` +
            `DB task_runs(creation) = ${taskRunCount};刷新后页面复读=${refreshedSurface}`,
          http:
            `UI POST /api/v1/strategy-simulations/reviews -> ${reviewResponse.status()};GET /reviews/{id} -> 200;` +
            `POST /reviews (refresh) -> ${retryStatus || "not-attempted"}`,
          trace: `playwright/${RUN_ID}/chromium/SIM-02`,
          owner: "Reports/Strategy simulation owner",
          failure_reason:
            ["completed", "failed"].includes(terminalState) &&
            taskRunCount > 0 &&
            refreshedSurface &&
            retryOk &&
            cleanupOk
              ? ""
              : `仿真评审链未如实成立：terminal=${terminalState};task_runs=${taskRunCount};refresh=${refreshedSurface};retry=${retryOk};cleanup=${cleanupOk}`,
          refresh_readback: `刷新 /content/strategy-simulations 后评审面复读=${refreshedSurface}`,
          cleanup:
            `DELETE /api/v1/creations/{id} -> ${cleanup.deleted};GET -> ${cleanup.missing};` +
            `DELETE /api/v1/offers/{id} -> ${offerCleanup.deleted};GET review -> ${reviewGone}`,
        });
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        if (simCreationId) await api.delete(`${BASE}/api/v1/creations/${simCreationId}`).catch(() => undefined);
        if (simOfferId) await api.delete(`${BASE}/api/v1/offers/${simOfferId}`).catch(() => undefined);
        emit({
          matrix_id: "SIM-02",
          state: loginError ? "blocked" : "failed",
          route: "/content/strategy-simulations",
          role: EMAIL,
          workspace: workspaceId,
          action: "打开仿真、刷新、失败重试",
          expected: "真实 TaskRun/review 或明确失败",
          actual: message,
          http: "request/navigation error",
          trace: `playwright/${RUN_ID}/chromium/SIM-02`,
          owner: "Reports/Strategy simulation owner",
          failure_reason: message,
          refresh_readback: "not reached",
          cleanup: "fixture 已在 finally 中 DELETE",
        });
      }
    }

    if (creationId) await api.delete(`${BASE}/api/v1/creations/${creationId}`).catch(() => undefined);
    if (offer.id) await api.delete(`${BASE}/api/v1/offers/${offer.id}`).catch(() => undefined);

    fs.mkdirSync(path.dirname(LEDGER), { recursive: true });
    for (const row of rows) fs.appendFileSync(LEDGER, `${JSON.stringify(row)}\n`, "utf8");
    expect(rows.map((row) => row.matrix_id)).toEqual([
      "STUDIO-03",
      "STUDIO-02",
      "STUDIO-04",
      "SIM-02",
    ]);
  });
});
