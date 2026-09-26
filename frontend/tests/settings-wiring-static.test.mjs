import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("settings API exposes saved LLM models through contentApi", () => {
  const source = read("frontend/src/lib/api/settings.ts");

  assert.match(source, /export interface EndpointModelsResponse/, "settings API should type saved model list responses");
  assert.match(source, /getLLMModels:\s*\(configId: string\)/, "settings API should expose getLLMModels(configId)");
  assert.match(source, /\/api\/v1\/settings\/llm\/\$\{configId\}\/models/, "getLLMModels should call saved config models endpoint");
  assert.doesNotMatch(source, /getOransimEnv|export interface OransimEnv/, "settings API should not expose the obsolete UI projection helper");
  assert.doesNotMatch(source, /\bfetch\s*\(/, "settings API must not introduce raw fetch");
});

test("settings product navigation omits retired operational and Guest surfaces", () => {
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");
  const tabs = page.match(/const tabs = \[([\s\S]*?)\n  \];/)?.[1] || "";

  assert.doesNotMatch(tabs, /oransim|service|update|sharing|guest|日志|升级|版本|容器/i);
  assert.doesNotMatch(page, />[^<]*OpenCLI[^<]*</, "Settings must not expose CLI implementation names to users");
});

test("settings page uses saved model endpoint for editing credentials and scene coverage", () => {
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");

  assert.match(page, /savedModelOptions/, "settings page should cache saved config model options by config id");
  assert.match(page, /loadSavedModels/, "settings page should centralize saved config model loading");
  assert.match(page, /settingsApi\.getLLMModels/, "settings page should call saved config model endpoint");
  assert.match(page, /openCredentialEditor/, "editing credentials should load saved config models");
  assert.match(page, /handleSceneSelectionChange/, "scene coverage should save one combined credential/model selection");
  assert.match(page, /<NativeSelect/, "scene coverage should reuse the native select component");
  assert.doesNotMatch(page, /handleSceneConfigChange|handleSceneModelChange/, "scene coverage should not retain two independent selectors");
  assert.match(page, /getSceneModelOptions/, "scene coverage should populate model select from cached saved models");
  assert.match(page, /settingsApi\.fetchModels/, "new or unsaved credential flow should keep fetch-models support");
});

test("prediction settings expose only the two frozen business fields with explicit Workspace scope", () => {
  const api = read("frontend/src/lib/api/settings.ts");
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");
  const predictionValues = api.match(/export interface PredictionSettingsValues \{([\s\S]*?)\n\}/)?.[1] || "";

  assert.match(api, /"lightgbm_fast" \| "lightgbm_persona_accuracy"/, "only approved prediction profiles should be typed");
  assert.match(api, /headers: \{ "X-Workspace-ID": workspaceId \}/, "Workspace prediction calls must carry explicit scope");
  assert.deepEqual(
    [...predictionValues.matchAll(/^\s*(\w+):/gm)].map((match) => match[1]).sort(),
    ["persona_ai_enabled", "prediction_profile"],
  );
  assert.doesNotMatch(api, /PredictionProviderMetadata|effective_provider/, "public prediction settings must not project Provider metadata");
  assert.match(page, /<option value="lightgbm_fast">快速仿真<\/option>/);
  assert.match(page, /<option value="lightgbm_persona_accuracy">人格仿真<\/option>/);
  assert.match(page, /settingsApi\.clearWorkspacePrediction/, "restore inheritance must use DELETE");
  assert.match(page, /predictionAccessDenied/, "read and write authorization failures must share a stable denied state");
  assert.match(page, /setPredictionSettings\(null\)[\s\S]*setPredictionDraft\(null\)/, "denied writes must clear stale settings state");
  const predictionPanel = page.match(/预测业务设置 ── \*\/[\s\S]*?Deprecated Oransim/)?.[0] || "";
  assert.doesNotMatch(predictionPanel, /provider|api_key|base_url|人口|生命周期/i);
});

test("settings page keeps private projections, failure states, and narrow navigation safe", () => {
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");

  assert.doesNotMatch(page, /key_preview|app_secret_masked|bot_verification_token_masked/, "settings DOM must not consume secret suffix projections");
  assert.doesNotMatch(page, /share\/workspace\/|复制链接|cuishan-ws-sharing-token/, "unavailable sharing must not render token-like URLs or copy actions");
  assert.doesNotMatch(page, /pip install|qianyan reload|SSH 执行/, "ordinary users must not receive host upgrade commands");
  assert.match(page, /flex-nowrap/, "settings tabs must stay on one line at narrow viewports");
  assert.match(page, /overflow-x-auto/, "settings tabs must remain horizontally reachable without overflowing the document");
  assert.match(page, /whitespace-nowrap/, "settings tab labels must remain single-line");
  assert.match(page, /OverflowMarquee/, "overflowing labels must use the shared in-place marquee");
  assert.match(page, /检查未通过|未检查/, "channel cards must not infer readiness from is_active alone");
  assert.match(page, /feishuDiscoveryState !== "ready"/, "unavailable Feishu checks must disable the channel save action");
  assert.match(page, /feishuDiscoveryUnavailable/, "Feishu 400/404/empty states must hide the approval form");
  assert.match(page, /重新检查飞书选项/, "unavailable Feishu state must expose a truthful retry action");
  assert.match(page, /feishuConnectionUnavailable/, "Feishu config 404 must render an empty state instead of a credential form");
  assert.match(page, /重新检查飞书连接/, "unavailable Feishu config must expose a truthful connection retry action");
  assert.match(page, /channels\.length === 0/, "empty channel state must be explicit");
  assert.match(page, /validation\.ok !== true/, "body-level validation failure must remain a failure");
  assert.match(page, /!executorCapabilitiesSWR\.error/, "capability read failure must not preserve ready state");
  assert.doesNotMatch(page, /https?:\/\/[^\s"']+[?&](?:key|token|api_key)=/i, "settings DOM must not contain token-like URL placeholders");
  assert.match(page, /恢复继承/, "Workspace prediction settings must support restoring global inheritance");
});

test("settings page wires real platform credentials and browser login handoff", () => {
  const page = read("frontend/src/app/(dashboard)/settings/page.tsx");

  assert.match(page, /createablePlatformOptions/, "settings should expose the supported account creation platforms");
  // Option values come from the executor capability probe; only the display
  // labels remain client copy for the closed publish-platform enum.
  assert.match(page, /supported_platforms/, "creation options must come from the capability probe");
  assert.match(page, /PLATFORM_LABELS/, "labels stay a closed-enum display map");
  assert.doesNotMatch(page, /const platformOptions/, "no duplicated literal platform list");
  assert.match(page, /账号名称/, "platform account creation should require a user-facing account name");
  assert.match(page, /const payload = \{[\s\S]*platform:[\s\S]*account_name:/, "new accounts should submit only platform and account name");
  assert.doesNotMatch(page, /permissions_json|derivePlatformAuthType|auth_type/, "frontend must not submit internal account controls");
  assert.match(page, /probeBrowserGateway/, "settings should require the same-origin gateway probe");
  assert.match(page, /云端登录运行环境未就绪/, "supported platforms should be gated on cloud browser runtime readiness");
  assert.match(page, /公众号.*云端登录|小红书.*云端登录/, "both supported platforms should expose the shared login path");
  assert.match(page, /novnc_assets_ready/, "account creation should require the internal noVNC asset service");
  assert.match(page, /account\.legacy_read_only === true/, "legacy account behavior should come from the server read-only marker");
  assert.match(page, /重新检查登录环境/, "Xiaohongshu setup should expose a runtime readiness retry action");
  assert.match(page, /云端登录环境读取失败，请重新检查/, "capability errors should be visible as a truthful retry state");
  assert.match(page, /setTimeout\(\(\) => setSaveStatus\(null\), 5000\)/, "read failures should use a short-lived toast");
  assert.match(page, /平台账号读取失败/, "platform account read failures should use the toast path");
  assert.match(page, /执行器能力读取失败/, "executor capability read failures should use the toast path");
  assert.doesNotMatch(page, /feishuConfigSWR\.error \|\| channelsSWR\.error \|\| platformAccountsSWR\.error/, "transient publishing read failures must not become permanent error banners");
  assert.match(page, /!browserAccountRuntimeReady/, "platform account save should remain blocked until shared runtime readiness");
  assert.doesNotMatch(page, /option\.value !== "xiaohongshu"/, "Xiaohongshu must not be silently filtered out of account setup");
  assert.doesNotMatch(page, /authTypeOptions/, "settings page must not expose auth type options for new accounts");
  assert.doesNotMatch(page, />认证类型</, "settings page must not render an auth type field");
  assert.doesNotMatch(page, />远端账号 ID</, "settings page must not render remote account id");
  assert.doesNotMatch(page, />Profile 标签</, "settings page must not render browser profile labels");
  assert.doesNotMatch(page, />Cookie/, "settings page must not render cookie as a create option");
  assert.doesNotMatch(page, />人工维护/, "settings page must not render manual maintenance as a create option");
  assert.doesNotMatch(page, /wechat_appid|wechat_appsecret|allow_direct/, "ordinary users must not configure platform credentials or direct permission");
  assert.doesNotMatch(page, /允许读取表现|<span>启用<\/span>/, "ordinary users must not configure runtime permission fields");
  assert.match(page, /登录入口已准备，请打开会话完成登录后再验证/, "login completion copy should not imply verified platform login");
  assert.match(page, /打开登录会话/, "browser handoff URL should be exposed from existing account card");
  assert.match(page, /onClick=\{\(\) => setPlatformAccountHandoffs/, "consumed handoff links should be removed from the account card on click");
  assert.doesNotMatch(page, /登录任务已完成/, "settings page must not claim login task means platform login completed");
  assert.doesNotMatch(page, /\bfetch\s*\(/, "settings page must not use raw fetch for platform accounts");
});

test("documentation records settings wiring contract and acceptance checks", () => {
  const handover = read("docs/Content/00-AGENT-HANDOVER.md");
  const apiDoc = read("docs/Content/07-API契约.md");
  const playbook = read("docs/playbook/browser-click-acceptance.md");

  assert.match(handover, /设置页移除已确认无实际布局效果的“精简版面”、环境变量投影/);
  assert.match(apiDoc, /`POST \/settings\/llm\/fetch-models`.*未保存/, "API contract should state fetch-models is for unsaved credentials");
  assert.match(apiDoc, /`GET \/settings\/llm\/\{config_id\}\/models`.*已保存/, "API contract should state saved model endpoint usage");
  assert.match(apiDoc, /`GET \/settings\/oransim\/env`.*不再由设置页展示/, "API contract should retire Oransim env visibility");
  assert.match(playbook, /Oransim 真实运行指标读取与展示/);
  assert.match(playbook, /保存 LLM 配置模型列表/);
});

test("the real frontend capability probe uses the active Content API rewrite", () => {
  const nextConfig = read("frontend/next.config.ts");
  const compose = read("docker-compose.yml");

  assert.match(nextConfig, /CONTENT_API_INTERNAL_URL/, "Next should support an internal Content API target");
  assert.match(nextConfig, /source: \"\/api\/:path\*\",/, "Content requests should keep the same-origin API rewrite");
  assert.match(compose, /CONTENT_API_INTERNAL_URL: http:\/\/content-api:8001/, "Compose frontend should reach the API service by name");
  // `CONTENT_EXECUTOR_ENABLED` is a BACKEND setting (apps/api/content/app/config.py,
  // default False). The legacy file placed it on the frontend service block, where
  // the Next container never read it — so this assertion was green about a flag in
  // the wrong process, and asserted `:-true` against the code's own `False`.
  // Configure it where it is read, through the shared env_file.
  assert.match(compose, /content-api:[\s\S]*?env_file: \[\.env\]/);
  assert.match(compose, /content-worker:[\s\S]*?env_file: \[\.env\]/);
  assert.doesNotMatch(
    compose,
    /frontend:[\s\S]{0,500}?CONTENT_EXECUTOR_ENABLED/,
    "the executor flag belongs to the backend services, not the Next container",
  );
});

test("the streaming entry point is not gzipped", () => {
  const nextConfig = read("frontend/next.config.ts");
  const studioPages = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  // `next start` gzips by default, and gzip must buffer the whole body first, so
  // every SSE surface behind this origin degrades to one late chunk. Measured:
  // the topic stream answered `Content-Encoding: gzip` with 6 chunks starting at
  // 13.5s through the proxy, versus 746 chunks starting at 32ms when the same
  // request went straight to content-api.
  assert.match(
    studioPages,
    /streamTopicStudio|streamScriptWriter/,
    "the studio still streams, so the proxy must stay uncompressed",
  );
  assert.match(
    nextConfig,
    /compress:\s*false/,
    "the frontend must disable compression so server-sent events arrive incrementally",
  );
});
