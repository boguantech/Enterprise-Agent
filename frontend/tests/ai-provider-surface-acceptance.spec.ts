import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { execFileSync } from "child_process";
import * as fs from "fs";
import * as path from "path";
import { dbScalar } from "./acceptance-postgres";

type JsonObject = Record<string, unknown>;
type SceneModel = {
  model_type: string;
  config_id: string | null;
  config_label?: string | null;
  model_name: string | null;
};
type SceneSection = {
  scene_key: string;
  label: string;
  model_configs: SceneModel[];
};
type SceneResponse = { sections: SceneSection[] };
type LlmConfig = {
  id: string;
  label: string;
  provider: string;
  has_key: boolean;
  model_name: string;
  is_active: boolean;
};

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const EMAIL = process.env.ACCEPTANCE_EMAIL ?? "acceptance-admin@example.com";
const PASSWORD = process.env.ACCEPTANCE_PASSWORD ?? "Acceptance123!";
const AUTH_STATE = path.join(__dirname, ".ai-provider-surface-auth.json");
const REPO_ROOT = path.resolve(__dirname, "../..");
// The unified stack, not the legacy docker/content/ project: this spec used to
// read pi-runtime logs and exec into the uploads directory through
// docker/content/docker-compose.yml with the legacy service names (`api`,
// `pi-runtime`), so it inspected a stack the acceptance run never starts.
const COMPOSE_FILE = path.join(REPO_ROOT, "docker-compose.yml");
const EVIDENCE_PATH = path.join(REPO_ROOT, "output/playwright/ai-provider-surface-acceptance-evidence.json");
const ASSET_SCREENSHOT = path.join(REPO_ROOT, "output/playwright/asset-ai-01-current.png");
const ASSIST_SCREENSHOT = path.join(REPO_ROOT, "output/playwright/assist-05-current.png");

function stringField(row: JsonObject, key: string): string {
  const value = row[key];
  expect(typeof value, `${key} must be a string`).toBe("string");
  return value as string;
}

function safeError(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error);
  return message
    .replace(/https?:\/\/\S+/gi, "[redacted-url]")
    .replace(/[0-9a-f]{8}-[0-9a-f-]{27,}/gi, "[redacted-id]")
    .slice(0, 300);
}

function safeEventCode(value: unknown): string {
  const raw = typeof value === "string" ? value : JSON.stringify(value ?? "");
  const code = raw.match(/[A-Z][A-Z0-9_]{2,}/)?.[0];
  return code ? code.slice(0, 120) : "PROVIDER_ERROR";
}

function containsTemperatureFact(value: unknown): boolean {
  return /(?:37|三十七)\s*摄氏度/.test(String(value ?? ""));
}

async function api<T = JsonObject>(
  request: APIRequestContext,
  method: "get" | "post" | "put" | "patch" | "delete",
  url: string,
  data?: unknown,
): Promise<{ status: number; body: T | null }> {
  const response = await request[method](
    `${BASE}${url}`,
    data === undefined ? undefined : { data, timeout: 180_000 },
  );
  const body = response.headers()["content-type"]?.includes("json")
    ? (await response.json()) as T
    : null;
  return { status: response.status(), body };
}

function sceneModel(scenes: SceneResponse, sceneKey: string, modelType: string): SceneModel {
  const section = scenes.sections.find((item) => item.scene_key === sceneKey);
  const model = section?.model_configs.find((item) => item.model_type === modelType);
  if (!model) throw new Error(`scene ${sceneKey}/${modelType} is missing`);
  return model;
}

function sceneUpdates(scenes: SceneResponse, only: Array<[string, string]>): JsonObject[] {
  return only.map(([sceneKey, modelType]) => {
    const model = sceneModel(scenes, sceneKey, modelType);
    return {
      scene_key: sceneKey,
      model_type: modelType,
      config_id: model.config_id,
      model_name: model.model_name,
    };
  });
}

function piRuntimeLogsSince(sinceIso: string): string {
  return execFileSync(
    "docker",
    [
      "compose",
      "-f",
      COMPOSE_FILE,
      "logs",
      "--no-color",
      "--since",
      sinceIso,
      "pi-runtime",
    ],
    { cwd: REPO_ROOT, encoding: "utf8", timeout: 30_000, maxBuffer: 8 * 1024 * 1024 },
  );
}

async function waitForAssetTerminal(request: APIRequestContext, assetId: string, timeoutMs = 210_000) {
  const deadline = Date.now() + timeoutMs;
  let last: JsonObject | null = null;
  while (Date.now() < deadline) {
    const response = await api<JsonObject>(request, "get", `/api/v1/assets/${assetId}`);
    if (response.status === 200 && response.body) {
      last = response.body;
      if (["done", "failed"].includes(String(last.parse_status))) return last;
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
  throw new Error(`asset did not reach terminal state; last=${String(last?.parse_status ?? "missing")}`);
}

function parseSse(raw: string): Array<{ event: string; data: unknown }> {
  return raw
    .split(/\r?\n\r?\n/)
    .map((block) => {
      const event = block.match(/^event:\s*(.+)$/m)?.[1]?.trim();
      const dataRaw = block.match(/^data:\s*(.+)$/m)?.[1]?.trim();
      if (!event) return null;
      let data: unknown = dataRaw ?? "";
      if (dataRaw) {
        try {
          data = JSON.parse(dataRaw);
        } catch {
          data = dataRaw;
        }
      }
      return { event, data };
    })
    .filter((item): item is { event: string; data: unknown } => Boolean(item));
}

async function selectSceneCredential(
  page: Page,
  sceneKey: string,
  configId: string,
): Promise<number[]> {
  const sceneLabels: Record<string, string> = {
    assistant: "AI 助手",
    asset_tagging: "素材打标",
  };
  await page.goto(`${BASE}/settings`, { waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "单场景覆盖" }).click();
  const sceneLabel = sceneLabels[sceneKey] ?? sceneKey;
  const configSelect = page.getByRole("combobox", { name: `${sceneLabel} 模型配置` });
  await expect(configSelect).toBeVisible({ timeout: 30_000 });
  await expect(configSelect).toBeEnabled({ timeout: 20_000 });
  const statuses: number[] = [];
  if ((await configSelect.inputValue()).startsWith(`${configId}::`)) {
    const clearResponse = page.waitForResponse(
      (response) =>
        response.request().method() === "PUT" &&
        response.url().endsWith("/api/v1/settings/llm/scenes"),
      { timeout: 60_000 },
    );
    await configSelect.selectOption("");
    statuses.push((await clearResponse).status());
  }
  const saveResponse = page.waitForResponse(
    (response) =>
      response.request().method() === "PUT" &&
      response.url().endsWith("/api/v1/settings/llm/scenes"),
    { timeout: 60_000 },
  );
  const optionValue = await configSelect.locator("option").evaluateAll(
    (options, id) => options.map((option) => option.getAttribute("value") ?? "").find((value) => value.startsWith(`${id}::`)) ?? "",
    configId,
  );
  expect(optionValue).not.toBe("");
  await configSelect.selectOption(optionValue);
  statuses.push((await saveResponse).status());
  await expect(page.getByText("场景覆盖规则已保存").last()).toBeVisible({ timeout: 30_000 });
  return statuses;
}

function threadButton(page: Page, title: string) {
  return page
    .getByRole("button")
    .filter({ has: page.getByText(title, { exact: true }) })
    .first();
}

test.beforeAll(async ({ browser }) => {
  test.setTimeout(120_000);
  const context = await browser.newContext({ storageState: undefined });
  const page = await context.newPage();
  const setupStatus = page.waitForResponse(
    (response) =>
      response.request().method() === "GET" &&
      response.url().endsWith("/api/v1/auth/setup-status"),
    { timeout: 30_000 },
  );
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  expect((await setupStatus).status()).toBe(200);
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  const signin = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().endsWith("/api/v1/auth/signin"),
    { timeout: 30_000 },
  );
  await page.locator("button[type='submit']").click();
  expect((await signin).status()).toBe(200);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 30_000 });
  await context.storageState({ path: AUTH_STATE });
  await context.close();
});

test.afterAll(() => {
  try {
    fs.unlinkSync(AUTH_STATE);
  } catch {}
});

test.use({ storageState: AUTH_STATE, trace: "off", screenshot: "off" });
test.describe.configure({ retries: 0 });

test("ASSET-AI-01 / AI-SCENE-01 / ASSIST-05 current real-cookie replay", async ({ page, request }) => {
  test.setTimeout(900_000);
  const runId = `acceptance-ai-surfaces-${Date.now()}`;
  const fixture: { offerIds: string[]; knowledgeId: string; assetId: string; threadIds: string[] } = {
    offerIds: [],
    knowledgeId: "",
    assetId: "",
    threadIds: [],
  };
  const evidence: JsonObject = {
    run_id: runId,
    authentication: { real_signin_cookie: true, local_storage_token: false },
    environment: {
      base_port: 18081,
      database: "postgresql+asyncpg",
      browser: "chromium",
    },
    "ASSET-AI-01": { result: "阻塞", requests: [], db: {}, browser: {}, cleanup: {} },
    "AI-SCENE-01": { result: "阻塞", requests: [], persistence: {}, cleanup: {} },
    "ASSIST-05": { result: "阻塞", requests: [], db: {}, browser: {}, cleanup: {} },
  };
  let originalScenes: SceneResponse | null = null;
  let sceneRestoreOk = false;
  let assetStorageUri = "";
  const assetOfferIds = new Set<string>();
  let replayError: string | null = null;
  const tracePath = path.join(REPO_ROOT, "output/playwright", `${runId}.trace.zip`);
  let tracingStarted = false;

  try {
    await page.context().tracing.start({ screenshots: true, snapshots: true, sources: false });
    tracingStarted = true;
    const me = await api<JsonObject>(request, "get", "/api/v1/auth/me");
    expect(me.status).toBe(200);
    const workspaceId = stringField(me.body as JsonObject, "workspace_id");
    const llm = await api<LlmConfig[]>(request, "get", "/api/v1/settings/llm");
    const scenes = await api<SceneResponse>(request, "get", "/api/v1/settings/llm/scenes");
    expect(llm.status).toBe(200);
    expect(scenes.status).toBe(200);
    let baselineScenes = scenes.body as SceneResponse;
    const keyedConfigs = (llm.body ?? []).filter((item) => item.has_key);
    let selectedConfig =
      keyedConfigs.find((item) => item.is_active && !/image|绘图|画图/i.test(`${item.provider} ${item.label}`)) ??
      keyedConfigs.find((item) => !/image|绘图|画图/i.test(`${item.provider} ${item.label}`)) ??
      keyedConfigs[0];
    const pollutedModel = (value: string | null | undefined) =>
      /^acceptance-ai-surfaces-.*-invalid-model$/.test(String(value ?? ""));
    const scenePolluted =
      pollutedModel(sceneModel(baselineScenes, "assistant", "text_llm").model_name) ||
      pollutedModel(sceneModel(baselineScenes, "asset_tagging", "vision_llm").model_name);
    if (selectedConfig && (pollutedModel(selectedConfig.model_name) || scenePolluted)) {
      const availableModels = await api<{ models: string[] }>(
        request,
        "get",
        `/api/v1/settings/llm/${selectedConfig.id}/models`,
      );
      expect(availableModels.status).toBe(200);
      const recoveryModel = availableModels.body?.models.includes("codex-auto-review")
        ? "codex-auto-review"
        : null;
      if (recoveryModel) {
        const recoveredConfig = await api<JsonObject>(
          request,
          "put",
          `/api/v1/settings/llm/${selectedConfig.id}`,
          { model_name: recoveryModel },
        );
        expect(recoveredConfig.status).toBe(200);
        const recoveredScenes = await api<SceneResponse>(
          request,
          "put",
          "/api/v1/settings/llm/scenes",
          {
            updates: [
              {
                scene_key: "assistant",
                model_type: "text_llm",
                config_id: selectedConfig.id,
                model_name: recoveryModel,
              },
              {
                scene_key: "asset_tagging",
                model_type: "vision_llm",
                config_id: selectedConfig.id,
                model_name: recoveryModel,
              },
            ],
          },
        );
        expect(recoveredScenes.status).toBe(200);
        baselineScenes = recoveredScenes.body as SceneResponse;
        selectedConfig = { ...selectedConfig, model_name: recoveryModel };
        evidence.preflight_recovery = {
          accidental_global_scene_model_pollution_removed: true,
          public_api_statuses: [200, 200],
        };
      }
    }
    originalScenes = baselineScenes;
    const providerFact = selectedConfig
      ? {
          configured: true,
          label: selectedConfig.label,
          provider: selectedConfig.provider,
          model: selectedConfig.model_name,
        }
      : { configured: false };
    Object.assign(evidence["AI-SCENE-01"] as JsonObject, { provider: providerFact });
    Object.assign(evidence["ASSET-AI-01"] as JsonObject, { provider: providerFact });
    Object.assign(evidence["ASSIST-05"] as JsonObject, { provider: providerFact });

    if (!selectedConfig) {
      (evidence["ASSET-AI-01"] as JsonObject).blocker = "No keyed LLM configuration is available for vision tagging.";
      (evidence["AI-SCENE-01"] as JsonObject).blocker = "No keyed LLM configuration can be selected for a scene.";
      (evidence["ASSIST-05"] as JsonObject).blocker = "No keyed text LLM configuration is available for Assistant.";
      return;
    }

    const aiSceneEvidence = evidence["AI-SCENE-01"] as JsonObject;
    const assistEvidence = evidence["ASSIST-05"] as JsonObject;
    const assetEvidence = evidence["ASSET-AI-01"] as JsonObject;

    const assistantSaveStatuses = await selectSceneCredential(page, "assistant", selectedConfig.id);
    (aiSceneEvidence.requests as JsonObject[]).push({
      method: "PUT",
      path: "/api/v1/settings/llm/scenes",
      statuses: assistantSaveStatuses,
      scene: "assistant",
    });
    let selectedScenes = (await api<SceneResponse>(request, "get", "/api/v1/settings/llm/scenes")).body as SceneResponse;
    const selectedAssistantScene = sceneModel(selectedScenes, "assistant", "text_llm");
    expect(selectedAssistantScene.config_id).toBe(selectedConfig.id);
    aiSceneEvidence.persistence = {
      scene: "assistant",
      selected_provider: selectedConfig.provider,
      selected_model: selectedAssistantScene.model_name,
      api_reread: true,
    };

    const skipAssetReplay = process.env.SKIP_ASSET_AI === "1";
    let assetSaveStatuses: number[] = [];
    if (skipAssetReplay) {
      assetEvidence.blocker =
        "A prior current replay proved public Asset DELETE leaves the exact asset.parse TaskRun; further Asset writes are stopped until cleanup is fixed.";
    } else {
    const assetOffer = await api<JsonObject>(request, "post", "/api/v1/offers", {
      workspace_id: workspaceId,
      name: `${runId}-asset-offer`,
      description: "Disposable visual tagging acceptance fixture with a blue circle and orange card.",
      offer_type: "product",
      locale: "zh-CN",
    });
    expect(assetOffer.status).toBe(201);
    const assetOfferId = stringField(assetOffer.body as JsonObject, "id");
    fixture.offerIds.push(assetOfferId);
    assetOfferIds.add(assetOfferId);
    (assetEvidence.requests as JsonObject[]).push({
      method: "POST",
      path: "/api/v1/offers",
      status: 201,
      id: assetOfferId,
    });

    assetSaveStatuses = await selectSceneCredential(page, "asset_tagging", selectedConfig.id);
    (aiSceneEvidence.requests as JsonObject[]).push({
      method: "PUT",
      path: "/api/v1/settings/llm/scenes",
      statuses: assetSaveStatuses,
      scene: "asset_tagging",
    });
    selectedScenes = (await api<SceneResponse>(request, "get", "/api/v1/settings/llm/scenes")).body as SceneResponse;
    const selectedAssetScene = sceneModel(selectedScenes, "asset_tagging", "vision_llm");
    expect(selectedAssetScene.config_id).toBe(selectedConfig.id);

    await page.goto(`${BASE}/content/offers/${assetOfferId}`, { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "素材", exact: true }).click();
    const imagePage = await page.context().newPage();
    await imagePage.setViewportSize({ width: 320, height: 220 });
    await imagePage.setContent(`
      <main style="width:320px;height:220px;background:#f8fafc;display:grid;place-items:center;font-family:Arial">
        <section style="width:250px;height:150px;border:8px solid #1e40af;border-radius:24px;background:#fff;position:relative">
          <div style="width:72px;height:72px;border-radius:50%;background:#2563eb;position:absolute;left:24px;top:34px"></div>
          <div style="width:100px;height:68px;border-radius:12px;background:#f97316;position:absolute;right:18px;top:36px"></div>
          <strong style="position:absolute;bottom:8px;left:24px;color:#0f172a">ACCEPTANCE VISUAL</strong>
        </section>
      </main>
    `);
    const png = await imagePage.screenshot({ type: "png" });
    await imagePage.close();
    const fileName = `${runId}-blue-orange-visual.png`;
    const uploadResponsePromise = page.waitForResponse(
      (response) =>
        response.request().method() === "POST" &&
        response.url().endsWith("/api/v1/assets/upload"),
      { timeout: 60_000 },
    );
    await page.getByLabel("上传素材").locator("input[type='file']").setInputFiles({
      name: fileName,
      mimeType: "image/png",
      buffer: png,
    });
    const uploadResponse = await uploadResponsePromise;
    expect(uploadResponse.status()).toBe(201);
    const uploaded = (await uploadResponse.json()) as JsonObject;
    fixture.assetId = stringField(uploaded, "id");
    assetStorageUri = String(uploaded.storage_uri ?? "");
    (assetEvidence.requests as JsonObject[]).push({
      method: "POST",
      path: "/api/v1/assets/upload",
      status: 201,
      id: fixture.assetId,
      file_name: fileName,
    });

    let initialAsset: JsonObject | null = null;
    try {
      initialAsset = await waitForAssetTerminal(request, fixture.assetId);
    } catch (error) {
      assetEvidence.initial_error = safeError(error);
    }
    const initialJobs = await api<JsonObject[]>(request, "get", `/api/v1/assets/${fixture.assetId}/processing-jobs`);
    const taskRunFact = dbScalar(
      `select concat(status,'|',attempts) from task_runs where entity_type='asset' and entity_id='${fixture.assetId}'::uuid order by created_at desc limit 1`,
      REPO_ROOT,
    );
    const assetDbFact = dbScalar(
      `select concat(parse_status,'|',coalesce(confidence::text,'null'),'|',case when tags_json is null then 'null' when tags_json='{}'::jsonb then 'empty' else 'nonempty' end) from assets where id='${fixture.assetId}'::uuid`,
      REPO_ROOT,
    );
    assetEvidence.db = {
      asset_row: assetDbFact,
      task_run: taskRunFact,
      processing_job_count: initialJobs.body?.length ?? 0,
    };
    assetEvidence.initial_terminal = initialAsset
      ? {
          parse_status: initialAsset.parse_status,
          confidence_present: typeof initialAsset.confidence === "number",
          tags_nonempty:
            Boolean(initialAsset.tags_json) &&
            JSON.stringify(initialAsset.tags_json) !== "{}" &&
            JSON.stringify(initialAsset.tags_json) !== "[]",
        }
      : null;

    await page.reload({ waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "素材", exact: true }).click();
    await expect(page.getByText(fileName, { exact: true })).toBeVisible({ timeout: 30_000 });
    await page.screenshot({ path: ASSET_SCREENSHOT, fullPage: true });
    assetEvidence.browser = {
      upload_clicked: true,
      refresh_reread: true,
      terminal_copy: initialAsset?.parse_status ?? "not-terminal",
      screenshot: "output/playwright/asset-ai-01-current.png",
    };

    if (initialAsset) {
      const staleTags = { manual: [`${runId}-stale-tag-must-clear`] };
      const patch = await api<JsonObject>(request, "patch", `/api/v1/assets/${fixture.assetId}`, {
        title: fileName,
        tags_json: staleTags,
      });
      expect(patch.status).toBe(200);
      const invalidModel = `${runId}-invalid-model`;
      const invalidScene = await api<SceneResponse>(request, "put", "/api/v1/settings/llm/scenes", {
        updates: [
          {
            scene_key: "asset_tagging",
            model_type: "vision_llm",
            config_id: selectedConfig.id,
            model_name: invalidModel,
          },
        ],
      });
      expect(invalidScene.status).toBe(200);
      const reparseResponsePromise = page.waitForResponse(
        (response) =>
          response.request().method() === "POST" &&
          response.url().endsWith(`/api/v1/assets/${fixture.assetId}/parse`),
        { timeout: 60_000 },
      );
      const assetRow = page.locator("div").filter({ hasText: fileName }).filter({ has: page.getByRole("button", { name: "重新识别" }) }).last();
      await assetRow.getByRole("button", { name: "重新识别" }).click();
      expect((await reparseResponsePromise).status()).toBe(200);
      let failedBranchAsset: JsonObject | null = null;
      try {
        failedBranchAsset = await waitForAssetTerminal(request, fixture.assetId);
      } catch (error) {
        assetEvidence.failure_branch_error = safeError(error);
      }
      assetEvidence.failure_branch = failedBranchAsset
        ? {
            injected_invalid_model: true,
            parse_status: failedBranchAsset.parse_status,
            stale_tag_cleared: !JSON.stringify(failedBranchAsset.tags_json ?? {}).includes(`${runId}-stale-tag-must-clear`),
            empty_tags: ["{}", "[]"].includes(JSON.stringify(failedBranchAsset.tags_json ?? {})),
            confidence_cleared: failedBranchAsset.confidence == null,
          }
        : { injected_invalid_model: true, terminal: false };
      await api<SceneResponse>(request, "put", "/api/v1/settings/llm/scenes", {
        updates: [
          {
            scene_key: "asset_tagging",
            model_type: "vision_llm",
            config_id: selectedAssetScene.config_id,
            model_name: selectedAssetScene.model_name,
          },
        ],
      });
    }
    }

    const assistantOffer = await api<JsonObject>(request, "post", "/api/v1/offers", {
      workspace_id: workspaceId,
      name: `${runId}-assistant-offer`,
      description: "Disposable Assistant tool-call acceptance fixture.",
      offer_type: "product",
      locale: "zh-CN",
    });
    expect(assistantOffer.status).toBe(201);
    const assistantOfferId = stringField(assistantOffer.body as JsonObject, "id");
    fixture.offerIds.push(assistantOfferId);
    const uniqueFact = `${runId}-fact: 本次验收专属维护温度是三十七摄氏度`;
    const knowledge = await api<JsonObject>(request, "post", "/api/v1/knowledge", {
      scope_type: "offer",
      scope_id: assistantOfferId,
      knowledge_type: "faq",
      title: `${runId}-assistant-knowledge`,
      content_raw: uniqueFact,
      source_type: "manual",
      language: "zh-CN",
    });
    expect(knowledge.status).toBe(201);
    fixture.knowledgeId = stringField(knowledge.body as JsonObject, "id");
    const thread = await api<JsonObject>(request, "post", "/api/v1/assistant/threads", {
      workspace_id: workspaceId,
      focus_offer_id: assistantOfferId,
      title: `${runId}-tool-thread`,
    });
    expect(thread.status).toBe(201);
    const threadId = stringField(thread.body as JsonObject, "id");
    fixture.threadIds.push(threadId);
    (assistEvidence.requests as JsonObject[]).push(
      { method: "POST", path: "/api/v1/offers", status: 201, id: assistantOfferId },
      { method: "POST", path: "/api/v1/knowledge", status: 201, id: fixture.knowledgeId },
      { method: "POST", path: "/api/v1/assistant/threads", status: 201, id: threadId },
    );

    const assistantCallStarted = new Date(Date.now() - 1000).toISOString();
    await page.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
    await threadButton(page, `${runId}-tool-thread`).click();
    const question = `请只根据工具读取当前商品知识，回答本次验收专属维护温度，并说明你使用了哪些当前工作空间资料。商品 ID ${assistantOfferId}，验收标识 ${runId}`;
    await page.getByPlaceholder("输入问题，助手会读取当前工作空间知识与已确认记忆...").fill(question);
    const streamResponsePromise = page.waitForResponse(
      (response) =>
        response.request().method() === "POST" &&
        response.url().endsWith(`/api/v1/assistant/threads/${threadId}/messages/stream`),
      { timeout: 180_000 },
    );
    await page.getByRole("button", { name: "发送", exact: true }).click();
    const streamResponse = await streamResponsePromise;
    expect(streamResponse.status()).toBe(200);
    const streamRaw = await streamResponse.text();
    const events = parseSse(streamRaw);
    const eventNames = events.map((item) => item.event);
    const toolStarts = events
      .filter((item) => item.event === "tool_start" && typeof item.data === "object" && item.data)
      .map((item) => String((item.data as JsonObject).name ?? ""));
    const toolEnds = events
      .filter((item) => item.event === "tool_end" && typeof item.data === "object" && item.data)
      .map((item) => ({
        name: String((item.data as JsonObject).name ?? ""),
        ok: !("error" in (item.data as JsonObject)),
      }));
    const errorCodes = events
      .filter((item) => item.event === "error")
      .map((item) => safeEventCode(typeof item.data === "object" && item.data ? (item.data as JsonObject).message : item.data));
    const messages = await api<JsonObject[]>(request, "get", `/api/v1/assistant/threads/${threadId}/messages`);
    expect(messages.status).toBe(200);
    const persistedMessages = messages.body ?? [];
    const assistantMessage = [...persistedMessages].reverse().find((item) => item.role === "assistant");
    const toolMessages = persistedMessages.filter((item) => item.role === "tool");
    const logs = piRuntimeLogsSince(assistantCallStarted);
    const selectedModel = selectedAssistantScene.model_name || selectedConfig.model_name;
    const runtimeLogMatch =
      logs.includes('"span":"model.selection"') &&
      logs.includes('"operation":"assistant.scene"') &&
      logs.includes(`"model":"${selectedModel}"`);
    assistEvidence.sse = {
      status: 200,
      event_names: [...new Set(eventNames)],
      error_codes: [...new Set(errorCodes)],
      tool_start: toolStarts,
      tool_end: toolEnds,
      answer_done: eventNames.includes("answer_done"),
    };
    assistEvidence.db = {
      role_counts: dbScalar(
        `select string_agg(role||'='||count::text,',' order by role) from (select role,count(*) from assistant_messages where thread_id='${threadId}'::uuid group by role) q`,
        REPO_ROOT,
      ),
      exact_tool_rows: dbScalar(
        `select count(*) from assistant_messages where thread_id='${threadId}'::uuid and role='tool' and metadata_json ? 'tool_name'`,
        REPO_ROOT,
      ),
      thread_exists: dbScalar(`select count(*) from assistant_threads where id='${threadId}'::uuid`, REPO_ROOT) === "1",
    };
    assistEvidence.persistence = {
      api_message_count: persistedMessages.length,
      tool_message_count: toolMessages.length,
      final_answer_persisted: Boolean(assistantMessage),
      answer_grounded_in_unique_fact: containsTemperatureFact(assistantMessage?.content),
      runtime_scene_model_log_match: runtimeLogMatch,
    };
    aiSceneEvidence.runtime_call = {
      scene: "assistant",
      provider: selectedConfig.provider,
      model: selectedModel,
      log_match: runtimeLogMatch,
    };

    if (assistantMessage) {
      await expect(page.locator("main").last()).toContainText(/(?:37|三十七)\s*摄氏度/, { timeout: 30_000 });
    }
    await page.screenshot({ path: ASSIST_SCREENSHOT, fullPage: true });
    await page.reload({ waitUntil: "domcontentloaded" });
    await threadButton(page, `${runId}-tool-thread`).click();
    if (assistantMessage) {
      await expect(page.locator("main").last()).toContainText(/(?:37|三十七)\s*摄氏度/, { timeout: 30_000 });
    }
    assistEvidence.browser = {
      real_click: true,
      tool_labels_visible_during_stream: toolEnds.filter((item) => item.ok).length > 0,
      refresh_reread: Boolean(assistantMessage),
      screenshot: "output/playwright/assist-05-current.png",
    };

    const failureThread = await api<JsonObject>(request, "post", "/api/v1/assistant/threads", {
      workspace_id: workspaceId,
      focus_offer_id: assistantOfferId,
      title: `${runId}-failure-thread`,
    });
    expect(failureThread.status).toBe(201);
    const failureThreadId = stringField(failureThread.body as JsonObject, "id");
    fixture.threadIds.push(failureThreadId);
    await api<SceneResponse>(request, "put", "/api/v1/settings/llm/scenes", {
      updates: [
        {
          scene_key: "assistant",
          model_type: "text_llm",
          config_id: selectedConfig.id,
          model_name: `${runId}-invalid-model`,
        },
      ],
    });
    await page.goto(`${BASE}/content/assistant`, { waitUntil: "domcontentloaded" });
    await threadButton(page, `${runId}-failure-thread`).click();
    await page.getByPlaceholder("输入问题，助手会读取当前工作空间知识与已确认记忆...").fill(`失败分支 ${runId}`);
    const failedStreamPromise = page.waitForResponse(
      (response) =>
        response.request().method() === "POST" &&
        response.url().endsWith(`/api/v1/assistant/threads/${failureThreadId}/messages/stream`),
      { timeout: 180_000 },
    );
    await page.getByRole("button", { name: "发送", exact: true }).click();
    const failedStream = await failedStreamPromise;
    const failedEvents = parseSse(await failedStream.text());
    const failedMessages = (await api<JsonObject[]>(
      request,
      "get",
      `/api/v1/assistant/threads/${failureThreadId}/messages`,
    )).body ?? [];
    assistEvidence.failure_branch = {
      invalid_model_injected: true,
      sse_error: failedEvents.some((item) => item.event === "error"),
      answer_done: failedEvents.some((item) => item.event === "answer_done"),
      fake_assistant_message_persisted: failedMessages.some((item) => item.role === "assistant"),
      tool_rows_persisted: failedMessages.filter((item) => item.role === "tool").length,
    };
    await api<SceneResponse>(request, "put", "/api/v1/settings/llm/scenes", {
      updates: [
        {
          scene_key: "assistant",
          model_type: "text_llm",
          config_id: selectedAssistantScene.config_id,
          model_name: selectedAssistantScene.model_name,
        },
      ],
    });

    const initialTerminal = assetEvidence.initial_terminal as JsonObject | null;
    const failureBranch = assetEvidence.failure_branch as JsonObject | null;
    if (!skipAssetReplay) {
      assetEvidence.result =
        initialTerminal?.parse_status === "done" &&
        initialTerminal?.tags_nonempty === true &&
        initialTerminal?.confidence_present === true &&
        String((assetEvidence.db as JsonObject).task_run).startsWith("completed|") &&
        failureBranch?.stale_tag_cleared === true &&
        failureBranch?.confidence_cleared === true &&
        failureBranch?.parse_status === "failed"
          ? "通过"
          : "失败";
    }
    aiSceneEvidence.result =
      assistantSaveStatuses.every((status) => status === 200) &&
      assetSaveStatuses.every((status) => status === 200) &&
      (aiSceneEvidence.persistence as JsonObject).api_reread === true
        ? "通过"
        : "失败";
    const failedBranch = assistEvidence.failure_branch as JsonObject;
    const knowledgeReadTools = new Set(["ask_kb", "search_knowledge", "list_knowledge"]);
    assistEvidence.result =
      toolStarts.includes("get_offer_context_summary") &&
      toolStarts.some((name) => knowledgeReadTools.has(name)) &&
      toolEnds.every((item) => item.ok) &&
      Boolean(assistantMessage) &&
      containsTemperatureFact(assistantMessage?.content) &&
      failedBranch.sse_error === true &&
      failedBranch.fake_assistant_message_persisted === false
        ? "通过"
        : "失败";
  } catch (error) {
    replayError = safeError(error);
    throw error;
  } finally {
    if (originalScenes) {
      const restore = await api<SceneResponse>(request, "put", "/api/v1/settings/llm/scenes", {
        updates: sceneUpdates(originalScenes, [
          ["assistant", "text_llm"],
          ["asset_tagging", "vision_llm"],
        ]),
      }).catch(() => ({ status: 0, body: null }));
      if (restore.status === 200) {
        const reread = await api<SceneResponse>(request, "get", "/api/v1/settings/llm/scenes");
        if (reread.status === 200 && reread.body) {
          const expectedAssistant = sceneModel(originalScenes, "assistant", "text_llm");
          const actualAssistant = sceneModel(reread.body, "assistant", "text_llm");
          const expectedAsset = sceneModel(originalScenes, "asset_tagging", "vision_llm");
          const actualAsset = sceneModel(reread.body, "asset_tagging", "vision_llm");
          sceneRestoreOk =
            expectedAssistant.config_id === actualAssistant.config_id &&
            expectedAssistant.model_name === actualAssistant.model_name &&
            expectedAsset.config_id === actualAsset.config_id &&
            expectedAsset.model_name === actualAsset.model_name;
        }
      }
    }

    for (const threadId of [...fixture.threadIds].reverse()) {
      await api(request, "delete", `/api/v1/assistant/threads/${threadId}`).catch(() => undefined);
      const missing = await api(request, "get", `/api/v1/assistant/threads/${threadId}`).catch(() => ({ status: 0, body: null }));
      ((evidence["ASSIST-05"] as JsonObject).cleanup as JsonObject)[`thread_${fixture.threadIds.indexOf(threadId) + 1}`] = {
        api_missing_status: missing.status,
        db_thread_count: dbScalar(`select count(*) from assistant_threads where id='${threadId}'::uuid`, REPO_ROOT),
        db_message_count: dbScalar(`select count(*) from assistant_messages where thread_id='${threadId}'::uuid`, REPO_ROOT),
      };
    }
    fixture.threadIds = [];

    if (fixture.knowledgeId) {
      await api(request, "delete", `/api/v1/knowledge/${fixture.knowledgeId}`).catch(() => undefined);
      const missing = await api(request, "get", `/api/v1/knowledge/${fixture.knowledgeId}`).catch(() => ({ status: 0, body: null }));
      ((evidence["ASSIST-05"] as JsonObject).cleanup as JsonObject).knowledge = {
        api_missing_status: missing.status,
        db_count: dbScalar(`select count(*) from knowledge_items where id='${fixture.knowledgeId}'::uuid`, REPO_ROOT),
      };
      fixture.knowledgeId = "";
    }

    if (fixture.assetId) {
      const assetId = fixture.assetId;
      await api(request, "delete", `/api/v1/assets/${assetId}`).catch(() => undefined);
      const missing = await api(request, "get", `/api/v1/assets/${assetId}`).catch(() => ({ status: 0, body: null }));
      let fileMissing = true;
      if (assetStorageUri) {
        const safeUri = assetStorageUri.replace(/'/g, "");
        const output = execFileSync(
          "docker",
          [
            "compose",
            "-f",
            COMPOSE_FILE,
            "exec",
            "-T",
            "api",
            "sh",
            "-lc",
            `if [ -e "/app/uploads/${safeUri}" ]; then echo present; else echo missing; fi`,
          ],
          { cwd: REPO_ROOT, encoding: "utf8", timeout: 30_000 },
        ).trim();
        fileMissing = output === "missing";
      }
      (evidence["ASSET-AI-01"] as JsonObject).cleanup = {
        asset_id: assetId,
        api_missing_status: missing.status,
        db_asset_count: dbScalar(`select count(*) from assets where id='${assetId}'::uuid`, REPO_ROOT),
        db_task_run_count: dbScalar(
          `select count(*) from task_runs where entity_type='asset' and entity_id='${assetId}'::uuid`,
          REPO_ROOT,
        ),
        file_missing: fileMissing,
      };
      if (
        missing.status !== 404 ||
        dbScalar(`select count(*) from assets where id='${assetId}'::uuid`, REPO_ROOT) !== "0" ||
        dbScalar(
          `select count(*) from task_runs where entity_type='asset' and entity_id='${assetId}'::uuid`,
          REPO_ROOT,
        ) !== "0" ||
        !fileMissing
      ) {
        (evidence["ASSET-AI-01"] as JsonObject).result = "失败";
      }
      fixture.assetId = "";
    }

    for (const offerId of [...fixture.offerIds].reverse()) {
      await api(request, "delete", `/api/v1/offers/${offerId}`).catch(() => undefined);
      const missing = await api(request, "get", `/api/v1/offers/${offerId}`).catch(() => ({ status: 0, body: null }));
      const target =
        assetOfferIds.has(offerId)
          ? (evidence["ASSET-AI-01"] as JsonObject)
          : (evidence["ASSIST-05"] as JsonObject);
      (target.cleanup as JsonObject).offer = {
        id: offerId,
        api_missing_status: missing.status,
        db_count: dbScalar(`select count(*) from offers where id='${offerId}'::uuid`, REPO_ROOT),
      };
    }
    fixture.offerIds = [];
    (evidence["AI-SCENE-01"] as JsonObject).cleanup = {
      original_scene_restored: sceneRestoreOk,
    };
    if (!sceneRestoreOk && originalScenes) {
      (evidence["AI-SCENE-01"] as JsonObject).result = "失败";
    }
    if (tracingStarted) {
      await page.context().tracing.stop({ path: tracePath });
      evidence.trace = tracePath;
    }
    fs.mkdirSync(path.dirname(EVIDENCE_PATH), { recursive: true });
    fs.writeFileSync(EVIDENCE_PATH, `${JSON.stringify(evidence, null, 2)}\n`, "utf8");
    if (!replayError) {
      expect((evidence["ASSET-AI-01"] as JsonObject).result).toBe("通过");
      expect((evidence["AI-SCENE-01"] as JsonObject).result).toBe("通过");
      expect((evidence["ASSIST-05"] as JsonObject).result).toBe("通过");
    }
  }
});
