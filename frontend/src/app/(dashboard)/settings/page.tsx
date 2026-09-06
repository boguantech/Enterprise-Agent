"use client";

import { useEffect, useMemo, useState } from "react";
import useSWR from "swr";
import {
  Brain,
  Image as LucideImage,
  Send,
  Globe,
  Plus,
  Trash2,
  CheckCircle,
  AlertCircle,
  Eye,
  EyeOff,
  Sparkles,
  X,
  Settings,
  KeyRound,
  Loader2,
} from "lucide-react";
import { useGeneralStore } from "@/lib/store";
import { getApiErrorMessage } from "@/lib/api/http";
import { workspacesApi } from "@/lib/api/workspaces";
import { publishApi } from "@/lib/api/publish";
import type {
  FeishuApprovalDefinition,
  FeishuConfig,
  CreatePlatformAccountPlatform,
  PlatformAccount,
  PublishPlatform,
  PublishingExecutorCapabilities,
} from "@/lib/api/publish";
import { settingsApi } from "@/lib/api/settings";
import { NativeSelect } from "@/components/ui/native-select";
import { OverflowMarquee } from "@/components/ui/overflow-marquee";
import type {
  LLMConfig,
  LLMConfigPayload,
  LLMSceneConfigsResponse,
  PredictionSettingsResponse,
  McpTokenResponse,
  SceneSection as ApiSceneSection,
} from "@/lib/api/settings";

type ActiveTab = "credentials" | "scenes" | "mcp" | "prediction" | "publishing" | "language";

// ── 凭证数据结构 ──
interface APIProviderConfig {
  id: string;
  provider: string;
  label: string;
  api_key: string;
  has_key?: boolean;
  base_url: string;
  model_name: string;
  is_active: boolean;
  is_approved: boolean;
  service_type: "text" | "vision" | "image"; // 强类型服务分类隔离
  // 多媒体及特殊凭证专属
  app_id?: string;
  secret_key?: string;
  voice?: string;
  output_format?: string;
  defaults?: {
    avatar_id?: string;
    voice_id?: string;
    aspect_ratio?: string;
  };
}

// ── 单场景覆盖数据结构 ──
interface ModelConfigItem {
  model_type: string;
  config_id: string | null;
  model_name: string | null;
  model_type_label?: string;
  config_label?: string | null;
}

interface SceneSection {
  scene_key: string;
  scene_name?: string;
  label?: string;
  icon?: string;
  model_configs: ModelConfigItem[];
}

// ── 发布渠道数据结构 ──
interface PublishChannel {
  id: string;
  name: string;
  adapter_type: "feishu_approval" | "feishu_bot" | "wecom_bot" | "telegram_bot" | "discord_webhook";
  role: "review" | "dispatch";
  is_active: boolean;
  endpoint_configured?: boolean;
  auth_config?: {
    approval_configured?: boolean;
    bot_configured?: boolean;
  };
  routing_config?: {
    chat_configured?: boolean;
    approver_configured?: boolean;
  };
  message_preset?: {
    health?: {
      ok: boolean;
      message?: string;
      checked_at?: string;
    };
  };
}

interface PlatformAccountForm {
  platform: CreatePlatformAccountPlatform;
  account_name: string;
  can_read_metrics: boolean;
  is_active: boolean;
}

const platformOptions: Array<{ value: PublishPlatform; label: string }> = [
  { value: "xiaohongshu", label: "小红书" },
  { value: "wechat_official_account", label: "公众号" },
  { value: "wechat_channels", label: "视频号" },
];

const createablePlatformOptions: Array<{ value: PublishPlatform; label: string }> = [
  { value: "wechat_official_account", label: "公众号" },
  { value: "xiaohongshu", label: "小红书" },
];

const isBrowserAccountRuntimeReady = (capabilities?: PublishingExecutorCapabilities | null) =>
  Boolean(
    capabilities?.enabled &&
      capabilities?.account_login_tasks_enabled &&
      capabilities?.opencli_configured &&
      capabilities?.browser_handoff_enabled &&
      capabilities?.browser_runtime_configured &&
      capabilities?.browser_gateway_enabled &&
      capabilities?.browser_worker_ready &&
      capabilities?.novnc_assets_ready &&
      capabilities?.profile_root_configured,
  );

const getBrowserAccountRuntimeStatus = (
  capabilities?: PublishingExecutorCapabilities | null,
  error?: unknown,
) => {
  if (error) return "云端登录环境读取失败，请重新检查";
  if (!capabilities) return "正在读取云端登录环境";
  if (!capabilities.enabled || !capabilities.account_login_tasks_enabled) return "平台执行器未启用";
  if (!capabilities.opencli_configured) return "平台登录服务未就绪";
  if (!capabilities.browser_runtime_configured) return "云端浏览器未就绪";
  if (!capabilities.browser_gateway_enabled) return "安全登录网关未启用";
  if (!capabilities.browser_worker_ready) return "云端浏览器 worker 未就绪";
  if (!capabilities.novnc_assets_ready) return "云端登录界面资源未就绪";
  if (!capabilities.browser_handoff_enabled) return "签名登录入口未配置";
  if (!capabilities.profile_root_configured) return "持久登录态存储未就绪";
  return "可打开云端登录会话";
};

const getAccountErrorMessage = (account: PlatformAccount) => {
  return String(account.status_message || "").trim() ? "平台账号当前不可用，请重新验证。" : "";
};

const getPlatformTaskFailureMessage = (status?: string | null) =>
  status === "failed" ? "平台账号任务未完成，请稍后重试或联系管理员处理。" : "平台账号任务仍在处理中，请稍后查看状态。";

const isUuid = (value?: string | null) =>
  !!value && /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);

const inferServiceType = (config: Pick<LLMConfig, "provider" | "label" | "model_name">): APIProviderConfig["service_type"] => {
  const marker = `${config.provider} ${config.label} ${config.model_name}`.toLowerCase();
  if (marker.includes("vision") || marker.includes("视觉")) return "vision";
  if (marker.includes("image") || marker.includes("dall") || marker.includes("图像") || marker.includes("绘图")) return "image";
  return "text";
};

const toCredential = (config: LLMConfig): APIProviderConfig => ({
  id: config.id,
  provider: config.provider as APIProviderConfig["provider"],
  label: config.label,
  api_key: "",
  has_key: config.has_key,
  base_url: config.base_url,
  model_name: config.model_name,
  is_active: config.is_active,
  is_approved: config.is_approved,
  service_type: inferServiceType(config),
});

const toSceneConfigMap = (sections: ApiSceneSection[] | SceneSection[]) => {
  const configs: Record<string, string> = {};
  for (const section of sections) {
    for (const modelConfig of section.model_configs) {
      const key = `${section.scene_key}::${modelConfig.model_type}`;
      configs[key] = modelConfig.config_id ? `${modelConfig.config_id}::${modelConfig.model_name || ""}` : "";
    }
  }
  return configs;
};

const isNotFound = (error: unknown) =>
  (error as { response?: { status?: number } })?.response?.status === 404;

const isAccessDenied = (error: unknown) => {
  const status = (error as { response?: { status?: number } })?.response?.status;
  return status === 401 || status === 403;
};

const SETTINGS_ACCESS_DENIED_MESSAGE = "当前账号无权查看或修改此设置。请联系平台管理员处理。";

const isMappingWidgetType = (value: string): value is MappingRow["widgetType"] =>
  ["input", "textarea", "number", "select", "date"].includes(value);

// ── 可视化 Key-Value Mapping 项 ──
interface MappingRow {
  semanticKey: string;
  widgetId: string;
  widgetType: "input" | "textarea" | "number" | "select" | "date";
}

const PROVIDER_PRESETS: Record<string, { label: string; base_url: string; models: string[] }> = {
  openai: { label: "OpenAI 官方", base_url: "https://api.openai.com/v1", models: ["gpt-4o", "gpt-4o-mini", "o1-mini", "o1-preview"] },
  anthropic: { label: "Anthropic Claude", base_url: "https://api.anthropic.com/v1", models: ["claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022"] },
  gemini: { label: "Google Gemini", base_url: "https://generativelanguage.googleapis.com/v1beta", models: ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.0-flash-exp"] },
  qwen: { label: "阿里云通义千问", base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1", models: ["qwen-max", "qwen-plus", "qwen-turbo"] },
  deepseek: { label: "DeepSeek 深度求索", base_url: "https://api.deepseek.com", models: ["deepseek-chat", "deepseek-coder"] },
  ollama: { label: "Ollama 本地服务", base_url: "http://localhost:11434/v1", models: ["llama3.2:latest", "qwen2.5:latest", "mistral:latest"] },
  minimax: { label: "MiniMax 大模型", base_url: "https://api.minimax.chat/v1", models: ["abab6.5g-chat", "abab6.5t-chat"] },
  kimi: { label: "月之暗面 Kimi", base_url: "https://api.moonshot.cn/v1", models: ["moonshot-v1-8k", "moonshot-v1-32k"] },
  grok: { label: "xAI Grok", base_url: "https://api.x.ai/v1", models: ["grok-2", "grok-2-mini"] },
  openai_image: { label: "OpenAI 图像设计商", base_url: "https://api.openai.com/v1", models: ["dall-e-3", "dall-e-2"] },
  custom_tts: { label: "自定义语音合成 (TTS)", base_url: "https://api.openai.com/v1", models: ["tts-1", "tts-1-hd"] },
  chanjing: { label: "禅镜数字人生成商", base_url: "https://api.chanjing.ai/v1", models: ["chanjing-avatar-v2"] },
  jogg: { label: "Jogg.ai 智能生视频", base_url: "https://api.jogg.ai/v1", models: ["jogg-video-pro"] },
  custom: { label: "自定义 API 代理", base_url: "", models: [] }
};

const SCENE_ICONS: Record<string, string> = {
  knowledge_base: "📚",
  brand_voice_extraction: "🎨",
  ai_assistant: "💬",
  article_generation: "📝",
  script_generation: "🎬",
  topic_creation: "💡",
  image_comprehension: "👁️"
};

// ── 服务类型图标与 Badge 映射 ──
const getServiceIcon = (type: "text" | "vision" | "image") => {
  if (type === "vision") return <Eye className="w-4.5 h-4.5 text-purple-600" />;
  if (type === "image") return <LucideImage className="w-4.5 h-4.5 text-emerald-600 animate-pulse" />;
  return <Sparkles className="w-4.5 h-4.5 text-blue-600 animate-pulse" />;
};

const getServiceBadge = (type: "text" | "vision" | "image") => {
  if (type === "vision") return <span className="bg-purple-50 text-purple-700 font-bold px-1.5 py-0.5 rounded text-[8px] uppercase">👁️ 视觉理解</span>;
  if (type === "image") return <span className="bg-emerald-50 text-emerald-700 font-bold px-1.5 py-0.5 rounded text-[8px] uppercase">🎨 创意绘图</span>;
  return <span className="bg-blue-50 text-blue-700 font-bold px-1.5 py-0.5 rounded text-[8px] uppercase">📚 文本生成</span>;
};

export default function SettingsPage() {
  const { currentWorkspace } = useGeneralStore();
  const [activeTab, setActiveTab] = useState<ActiveTab>("credentials");
  const [saveStatus, setSaveStatus] = useState<{ type: "success" | "error"; message: string } | null>(null);

  // ── 1. API 凭证 Tab States ──
  const [credentials, setCredentials] = useState<APIProviderConfig[]>([]);
  const [credLoading, setCredLoading] = useState(false);
  const [showCredModal, setShowCredModal] = useState(false);
  const [editingCredId, setEditingCredId] = useState<string | null>(null);
  const [credForm, setCredForm] = useState<Omit<APIProviderConfig, "id">>({
    provider: "openai",
    label: "",
    api_key: "",
    base_url: "https://api.openai.com/v1",
    model_name: "gpt-4o",
    is_active: false,
    is_approved: false,
    service_type: "text"
  });
  const [showApiKey, setShowApiKey] = useState(false);
  const [validateState, setValidateState] = useState<"idle" | "checking" | "ok" | "error">("idle");
  const [validateError, setValidateError] = useState("");
  const [modelList, setModelList] = useState<string[]>([]);
  const [modelsFetching, setModelsFetching] = useState(false);
  const [savedModelOptions, setSavedModelOptions] = useState<Record<string, string[]>>({});
  const [savedModelLoading, setSavedModelLoading] = useState<Record<string, boolean>>({});

  // ── 2. 单场景覆盖 Tab States ──
  const [sceneSections, setSceneSections] = useState<SceneSection[]>([]);
  const [sceneConfigs, setSceneConfigs] = useState<Record<string, string>>({}); // key: "scene_key::model_type" -> "config_id::model_name"

  // ── 3. 预测业务设置 Tab States ──
  const [predictionSaving, setPredictionSaving] = useState(false);
  const [predictionSettings, setPredictionSettings] = useState<PredictionSettingsResponse | null>(null);
  const [predictionDraft, setPredictionDraft] = useState<PredictionSettingsResponse["effective"] | null>(null);
  const [predictionAccessDenied, setPredictionAccessDenied] = useState(false);
  const [, setWorkspaces] = useState<{ id: string; name: string }[]>([]);
  const [mcpLabel, setMcpLabel] = useState("");
  const [mcpProfiles, setMcpProfiles] = useState<string[]>(["read"]);
  const [mcpRawToken, setMcpRawToken] = useState<string | null>(null);

  // ── 4. 自动化发布 Tab States ──
  const [pubLoading, setPubLoading] = useState(false);
  const [pubSaving, setPubSaving] = useState(false);
  const [pubError, setPubError] = useState("");
  const [feishuConn, setFeishuConn] = useState({
    app_id: "",
    app_secret: "",
    bot_verification_token: "",
    is_active: true,
    configured: false,
    has_app_secret: false,
    has_bot_verification_token: false,
  });
  const [feishuLoading, setFeishuLoading] = useState(false);
  const [channels, setChannels] = useState<PublishChannel[]>([]);
  const [platformAccounts, setPlatformAccounts] = useState<PlatformAccount[]>([]);
  const [editingChannelId, setEditingChannelId] = useState<string | null>(null);
  const [editingPlatformAccountId, setEditingPlatformAccountId] = useState<string | null>(null);
  const [platformAccountTasks, setPlatformAccountTasks] = useState<Record<string, string>>({});
  const [platformAccountHandoffs, setPlatformAccountHandoffs] = useState<Record<string, string>>({});
  const [channelForm, setChannelForm] = useState({
    name: "",
    adapter_type: "feishu_approval" as "feishu_approval" | "feishu_bot" | "wecom_bot" | "telegram_bot" | "discord_webhook",
    role: "review" as "review" | "dispatch",
    is_active: true,
    endpoint_url: "",
    bot_token: "",
    chat_id: "",
    approval_code: "",
    title_display_method: 1,
    requires_node_approver: false,
  });
  const [platformAccountForm, setPlatformAccountForm] = useState<PlatformAccountForm>({
    platform: "wechat_official_account",
    account_name: "",
    can_read_metrics: true,
    is_active: true,
  });
  const [feishuApprovals, setFeishuApprovals] = useState<FeishuApprovalDefinition[]>([]);
  const [feishuDiscoveryLoading, setFeishuDiscoveryLoading] = useState(false);
  const [feishuDiscoveryState, setFeishuDiscoveryState] = useState<"idle" | "ready" | "unavailable">("idle");
  const [formMappingRows, setFormMappingRows] = useState<MappingRow[]>([
    { semanticKey: "title", widgetId: "widget_title", widgetType: "input" },
    { semanticKey: "content", widgetId: "widget_body", widgetType: "textarea" },
    { semanticKey: "bitable_url", widgetId: "widget_link", widgetType: "input" }
  ]);

  // ── 5. 语言选择 Tab States ──
  const [systemLang, setSystemLang] = useState<"zh" | "en">(() =>
    typeof window === "undefined" ? "zh" : (localStorage.getItem("od_lang") as "zh" | "en") || "zh"
  );

  const triggerToast = (type: "success" | "error", message: string) => {
    setSaveStatus({ type, message });
    setTimeout(() => setSaveStatus(null), 5000);
  };

  const currentWorkspaceId = currentWorkspace?.id || null;
  // Clear the previous Workspace projection before the next SWR response can
  // render. This synchronous redaction is intentional: retaining the prior
  // Workspace's settings for even one render would violate no-disclosure.
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    setPredictionAccessDenied(false);
    setPredictionSettings(null);
    setPredictionDraft(null);
  }, [currentWorkspaceId]);
  /* eslint-enable react-hooks/set-state-in-effect */
  const llmSWR = useSWR(
    ["credentials", "scenes", "prediction"].includes(activeTab) ? "settings:llm" : null,
    () => settingsApi.listLLM().then((items) => items.map(toCredential)),
    { revalidateOnFocus: false, onSuccess: setCredentials }
  );
  const scenesSWR = useSWR(
    activeTab === "scenes" ? "settings:llm-scenes" : null,
    () => settingsApi.getScenes(),
    {
      revalidateOnFocus: false,
      onSuccess: (data: LLMSceneConfigsResponse) => {
        setSceneSections(data.sections.map((section) => ({
          ...section,
          scene_name: section.label,
        })));
        setSceneConfigs(toSceneConfigMap(data.sections));
      },
    }
  );
  const predictionSWR = useSWR(
    activeTab === "prediction" && currentWorkspaceId ? ["settings:prediction", currentWorkspaceId] : null,
    () => settingsApi.getWorkspacePrediction(currentWorkspaceId as string),
    {
      revalidateOnFocus: false,
      onSuccess: (data) => {
        setPredictionAccessDenied(false);
        setPredictionSettings(data);
        setPredictionDraft(data.effective);
      },
      onError: (error) => {
        if (!isAccessDenied(error)) return;
        setPredictionAccessDenied(true);
        setPredictionSettings(null);
        setPredictionDraft(null);
      },
    }
  );
  const workspacesSWR = useSWR(
    ["mcp", "prediction", "publishing"].includes(activeTab) ? "settings:workspaces" : null,
    () => workspacesApi.list({ page: 1, page_size: 100 }),
    {
      revalidateOnFocus: false,
      onSuccess: (page) => setWorkspaces(page.items.map((workspace) => ({ id: workspace.id, name: workspace.name }))),
    }
  );
  const mcpTokensSWR = useSWR<McpTokenResponse[]>(
    activeTab === "mcp" ? "settings:mcp-tokens" : null,
    () => settingsApi.listMcpTokens(),
    { revalidateOnFocus: false },
  );
  const publishWorkspaceId = useMemo(() => {
    if (isUuid(currentWorkspaceId)) return currentWorkspaceId;
    return workspacesSWR.data?.items[0]?.id || null;
  }, [currentWorkspaceId, workspacesSWR.data]);
  const feishuConfigSWR = useSWR<FeishuConfig | null>(
    activeTab === "publishing" && publishWorkspaceId ? ["publish:feishu-config", publishWorkspaceId] : null,
    () =>
      publishApi.getFeishuConfig(publishWorkspaceId as string).catch((error: unknown) => {
        if (isNotFound(error)) return null;
        throw error;
      }),
    {
      revalidateOnFocus: false,
      onSuccess: (data) => {
        setFeishuConn({
          app_id: data?.app_id || "",
          app_secret: "",
          bot_verification_token: "",
          is_active: data?.is_active ?? true,
          configured: !!data,
          has_app_secret: !!data?.has_app_secret,
          has_bot_verification_token: !!data?.has_bot_verification_token,
        });
        setFeishuDiscoveryState(data ? "idle" : "unavailable");
      },
      onError: (error) => {
        setFeishuConn((current) => ({ ...current, configured: false, has_app_secret: false, has_bot_verification_token: false }));
        setFeishuApprovals([]);
        setFeishuDiscoveryState("unavailable");
        triggerToast("error", getApiErrorMessage(error, "飞书连接读取失败"));
      },
    }
  );
  const channelsSWR = useSWR(
    activeTab === "publishing" && publishWorkspaceId ? ["publish:channels", publishWorkspaceId] : null,
    () => publishApi.listChannels(publishWorkspaceId as string),
    {
      revalidateOnFocus: false,
      onSuccess: (data) => setChannels(data as PublishChannel[]),
      onError: (error) => {
        setChannels([]);
        triggerToast("error", getApiErrorMessage(error, "审批/通知渠道读取失败"));
      },
    }
  );
  const platformAccountsSWR = useSWR(
    activeTab === "publishing" && publishWorkspaceId ? ["publish:platform-accounts", publishWorkspaceId] : null,
    () => publishApi.listPlatformAccounts({ workspace_id: publishWorkspaceId as string }),
    {
      revalidateOnFocus: false,
      onSuccess: setPlatformAccounts,
      onError: (error) => {
        setPlatformAccounts([]);
        triggerToast("error", getApiErrorMessage(error, "平台账号读取失败"));
      },
    }
  );
  const executorCapabilitiesSWR = useSWR<PublishingExecutorCapabilities | null>(
    activeTab === "publishing" ? "publish:executor-capabilities" : null,
    () => publishApi.getExecutorCapabilities(),
    {
      revalidateOnFocus: false,
      onError: (error) => triggerToast("error", getApiErrorMessage(error, "执行器能力读取失败")),
    }
  );
  const browserGatewaySWR = useSWR(
    activeTab === "publishing" ? "publish:browser-gateway" : null,
    () => publishApi.probeBrowserGateway(),
    { revalidateOnFocus: false },
  );
  const browserRuntimeReady = Boolean(
    !executorCapabilitiesSWR.error && isBrowserAccountRuntimeReady(executorCapabilitiesSWR.data),
  );
  const browserAccountRuntimeReady = Boolean(
    !executorCapabilitiesSWR.error &&
      !browserGatewaySWR.error &&
      browserRuntimeReady &&
      browserGatewaySWR.data?.ready === true &&
      executorCapabilitiesSWR.data?.profile_root_writable !== false &&
      executorCapabilitiesSWR.data?.chromium_configured !== false,
  );
  const platformCreateOptions = createablePlatformOptions;
  const browserRuntimeStatus = getBrowserAccountRuntimeStatus(
    executorCapabilitiesSWR.data,
    executorCapabilitiesSWR.error,
  );
  const feishuDiscoveryUnavailable = Boolean(
    feishuConfigSWR.error ||
      !feishuConfigSWR.data ||
      feishuDiscoveryState === "unavailable" ||
      feishuApprovals.length === 0,
  );
  const feishuConnectionUnavailable = Boolean(
    !feishuConfigSWR.isLoading &&
      publishWorkspaceId &&
      !feishuConfigSWR.data,
  );
  // ── 1. API 凭证请求 ──
  const fetchAPIConfigs = async () => {
    setCredLoading(true);
    try {
      await llmSWR.mutate();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "API 凭证加载失败"));
    } finally {
      setCredLoading(false);
    }
  };

  const handleCredSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!credForm.label.trim()) {
      triggerToast("error", "请填写凭证别名/标签");
      return;
    }
    setCredLoading(true);
    const payload: Partial<LLMConfigPayload> = {
      label: credForm.label,
      provider: credForm.provider,
      base_url: credForm.base_url,
      model_name: credForm.model_name,
      is_approved: credForm.is_approved,
    };
    if (credForm.api_key.trim() || !editingCredId) {
      payload.api_key = credForm.api_key.trim();
    }
    try {
      if (editingCredId) {
        await settingsApi.updateLLM(editingCredId, payload);
      } else {
        await settingsApi.createLLM(payload as LLMConfigPayload);
      }
      triggerToast("success", "API 凭证已成功保存");
      setShowCredModal(false);
      await fetchAPIConfigs();
    } catch (err) {
      triggerToast("error", getApiErrorMessage(err, "API 凭证保存失败"));
    } finally {
      setCredLoading(false);
    }
  };

  const deleteCredential = async (id: string) => {
    if (!confirm("确定要废弃该凭证授权吗？该操作不可逆。")) return;
    try {
      await settingsApi.deleteLLM(id);
      triggerToast("success", "已成功废弃该凭证授权");
      await fetchAPIConfigs();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "凭证删除失败"));
    }
  };

  const activateCredential = async (id: string) => {
    try {
      await settingsApi.activateLLM(id);
      triggerToast("success", "已成功设为全局默认凭证");
      await fetchAPIConfigs();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "默认凭证切换失败"));
    }
  };

  const mergeModelOptions = (configId: string, models: string[], fallbackModel?: string | null) => {
    const savedModel = credentials.find((credential) => credential.id === configId)?.model_name;
    return Array.from(new Set([...models, fallbackModel, savedModel].filter((item): item is string => !!item)));
  };

  const loadSavedModels = async (configId: string, fallbackModel?: string | null, options?: { silent?: boolean }) => {
    const cached = savedModelOptions[configId];
    if (cached?.length) {
      const withFallback = mergeModelOptions(configId, cached, fallbackModel);
      if (withFallback.length !== cached.length) {
        setSavedModelOptions((previous) => ({ ...previous, [configId]: withFallback }));
      }
      return withFallback;
    }

    setSavedModelLoading((previous) => ({ ...previous, [configId]: true }));
    try {
      const data = await settingsApi.getLLMModels(configId);
      const modelOptions = mergeModelOptions(configId, data.models || [], fallbackModel);
      setSavedModelOptions((previous) => ({ ...previous, [configId]: modelOptions }));
      return modelOptions;
    } catch (error) {
      const fallbackOptions = mergeModelOptions(configId, [], fallbackModel);
      if (fallbackOptions.length) {
        setSavedModelOptions((previous) => ({ ...previous, [configId]: fallbackOptions }));
      }
      if (!options?.silent) {
        triggerToast("error", getApiErrorMessage(error, "保存配置模型列表读取失败"));
      }
      return fallbackOptions;
    } finally {
      setSavedModelLoading((previous) => ({ ...previous, [configId]: false }));
    }
  };

  const getSceneModelOptions = (configId: string, currentModel?: string | null) =>
    mergeModelOptions(configId, savedModelOptions[configId] || [], currentModel);

  const openCredentialEditor = (credential: APIProviderConfig) => {
    setEditingCredId(credential.id);
    setCredForm({ ...credential });
    setValidateState("idle");
    setModelList(mergeModelOptions(credential.id, savedModelOptions[credential.id] || [], credential.model_name));
    setShowCredModal(true);
    void loadSavedModels(credential.id, credential.model_name, { silent: true }).then((models) => {
      if (models.length) setModelList(models);
    });
  };

  // ── 获取可用模型 ──
  const fetchModels = async () => {
    if (editingCredId && !credForm.api_key.trim()) {
      setModelsFetching(true);
      try {
        const models = await loadSavedModels(editingCredId, credForm.model_name);
        setModelList(models);
        triggerToast("success", `已读取保存配置 ${models.length} 个模型`);
      } finally {
        setModelsFetching(false);
      }
      return;
    }

    if (!credForm.api_key && credForm.provider !== "ollama") {
      triggerToast("error", "请先填入 API 授权密钥");
      return;
    }
    setModelsFetching(true);
    try {
      const data = await settingsApi.fetchModels({
        api_key: credForm.api_key,
        base_url: credForm.base_url,
        provider: credForm.provider,
      });
      setModelList(data.models || []);
      if (data.recommended) {
        setCredForm(prev => ({ ...prev, model_name: data.recommended, label: `${PROVIDER_PRESETS[credForm.provider]?.label || credForm.provider} / ${data.recommended}` }));
      }
      triggerToast("success", `已成功拉取上游 ${data.models?.length || 0} 个模型`);
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "模型列表拉取失败"));
    } finally {
      setModelsFetching(false);
    }
  };

  // ── 连通性测试 ──
  const validateConnection = async () => {
    if (!credForm.base_url || !credForm.model_name) {
      setValidateState("error");
      setValidateError("API Endpoint 与模型代号不能为空");
      return;
    }
    setValidateState("checking");
    setValidateError("");
    try {
      const validation = await settingsApi.validateLLM({
        api_key: credForm.api_key,
        base_url: credForm.base_url,
        model_name: credForm.model_name,
        provider: credForm.provider,
      });
      if (validation.ok !== true) {
        throw new Error("连接检查未通过");
      }
      setValidateState("ok");
      triggerToast("success", "测试通信成功，握手包正常应答");
    } catch (error) {
      setValidateState("error");
      setValidateError(getApiErrorMessage(error, "接口返回连通失败"));
    }
  };

  const persistSceneConfigs = async (updated: Record<string, string>, previous: Record<string, string>) => {
    setSceneConfigs(updated);

    // 解析出 config_id 和 model_name
    const updates = [];
    for (const [k, v] of Object.entries(updated)) {
      const [sKey, mType] = k.split("::", 2);
      const [cfgId, mName] = v ? v.split("::", 2) : ["", ""];
      updates.push({
        scene_key: sKey,
        model_type: mType,
        config_id: cfgId || null,
        model_name: mName || null
      });
    }

    try {
      await settingsApi.updateScenes(updates);
      triggerToast("success", "场景覆盖规则已保存");
      await scenesSWR.mutate();
    } catch (error) {
      setSceneConfigs(previous);
      triggerToast("error", getApiErrorMessage(error, "场景覆盖规则保存失败"));
    }
  };

  const handleSceneSelectionChange = async (key: string, selection: string) => {
    const previous = sceneConfigs;
    await persistSceneConfigs({ ...sceneConfigs, [key]: selection }, previous);
  };

  const handlePredictionSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentWorkspaceId || !predictionSettings || !predictionDraft) return;
    setPredictionSaving(true);
    try {
      const result = await settingsApi.updateWorkspacePrediction(currentWorkspaceId, {
        persona_ai_enabled: predictionDraft?.persona_ai_enabled,
        prediction_profile: predictionDraft?.prediction_profile,
      });
      setPredictionSettings(result);
      setPredictionDraft(result.effective);
      triggerToast("success", "预测业务设置已保存");
      await predictionSWR.mutate(result, false);
    } catch (err) {
      if (isAccessDenied(err)) {
        setPredictionAccessDenied(true);
        setPredictionSettings(null);
        setPredictionDraft(null);
        triggerToast("error", SETTINGS_ACCESS_DENIED_MESSAGE);
      } else {
        triggerToast("error", getApiErrorMessage(err, "预测设置保存失败"));
      }
    } finally {
      setPredictionSaving(false);
    }
  };

  // ── 4. 自动化发布 (publishing) ──
  const fetchPublishingSection = async () => {
    setPubLoading(true);
    setPubError("");
    if (!publishWorkspaceId) {
      setPubError("未找到可用 Workspace，请先完成后端 Workspace 数据初始化。");
      setPubLoading(false);
      return;
    }
    try {
      await Promise.all([feishuConfigSWR.mutate(), channelsSWR.mutate(), platformAccountsSWR.mutate(), executorCapabilitiesSWR.mutate()]);
    } catch (error) {
      const message = getApiErrorMessage(error, "发布配置加载失败");
      triggerToast("error", message);
    } finally {
      setPubLoading(false);
    }
  };

  const handleFeishuSave = async () => {
    setFeishuLoading(true);
    if (!publishWorkspaceId) {
      triggerToast("error", "未找到可用 Workspace，无法保存飞书连接");
      setFeishuLoading(false);
      return;
    }
    try {
      const payload = {
        workspace_id: publishWorkspaceId,
        app_id: feishuConn.app_id.trim(),
        app_secret: feishuConn.app_secret.trim() || null,
        bot_verification_token: feishuConn.bot_verification_token.trim() || null,
        is_active: !!feishuConn.is_active
      };
      await publishApi.saveFeishuConfig(payload);
      triggerToast("success", "飞书企业授权已保存");
      await fetchPublishingSection();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "飞书企业连接保存失败"));
    } finally {
      setFeishuLoading(false);
    }
  };

  const loadFeishuDiscovery = async () => {
    setFeishuDiscoveryLoading(true);
    if (!publishWorkspaceId) {
      setFeishuDiscoveryState("unavailable");
      triggerToast("error", "未找到可用 Workspace，无法加载飞书选项");
      setFeishuDiscoveryLoading(false);
      return;
    }
    if (!feishuConfigSWR.data?.has_app_secret || !feishuConfigSWR.data.is_active) {
      setFeishuApprovals([]);
      setFeishuDiscoveryState("unavailable");
      triggerToast("error", "飞书连接尚未配置，暂不能加载审批选项");
      setFeishuDiscoveryLoading(false);
      return;
    }
    try {
      const approvals = await publishApi.listApprovals(publishWorkspaceId);
      setFeishuApprovals(approvals);
      if (approvals.length === 0) {
        setFeishuDiscoveryState("unavailable");
        triggerToast("error", "当前没有可用的飞书审批定义，暂不提供审批通道表单");
      } else {
        setFeishuDiscoveryState("ready");
        triggerToast("success", "已成功加载飞书审批流定义及用户");
      }
    } catch (error) {
      setFeishuApprovals([]);
      setFeishuDiscoveryState("unavailable");
      triggerToast("error", getApiErrorMessage(error, "飞书选项加载失败"));
    } finally {
      setFeishuDiscoveryLoading(false);
    }
  };

  const handleChannelSave = async () => {
    setPubSaving(true);
    if (!publishWorkspaceId) {
      triggerToast("error", "未找到可用 Workspace，无法保存发布通道");
      setPubSaving(false);
      return;
    }
    if (channelForm.adapter_type === "feishu_approval" &&
      (!feishuConfigSWR.data?.has_app_secret || !feishuConfigSWR.data.is_active || feishuDiscoveryState !== "ready" || feishuApprovals.length === 0)) {
      triggerToast("error", "飞书审批能力尚未就绪，请先保存连接并检查可用审批定义");
      setPubSaving(false);
      return;
    }
    const authConfig: Record<string, unknown> = {};
    const routingConfig: Record<string, unknown> = {};
    const messagePreset: Record<string, unknown> = {};

    if (channelForm.adapter_type === "feishu_approval") {
      authConfig.approval_code = channelForm.approval_code;
      messagePreset.title_display_method = Number(channelForm.title_display_method);
      messagePreset.requires_node_approver = !!channelForm.requires_node_approver;

      // 可视化表格转成 JSON Mapping
      const mappingObj: Record<string, { id: string; type: string }> = {};
      for (const row of formMappingRows) {
        if (row.widgetId) {
          mappingObj[row.semanticKey] = { id: row.widgetId, type: row.widgetType };
        }
      }
      messagePreset.form_mapping = mappingObj;
    } else if (channelForm.adapter_type === "telegram_bot") {
      authConfig.bot_token = channelForm.bot_token;
      routingConfig.chat_id = channelForm.chat_id;
    }

    const channelEndpoint = channelForm.endpoint_url.trim();
    const payload = editingChannelId ? {
      name: channelForm.name,
      role: channelForm.role,
      ...(channelEndpoint && channelForm.adapter_type !== "telegram_bot" && channelForm.adapter_type !== "feishu_approval"
        ? { endpoint_url: channelEndpoint }
        : {}),
      auth_config: authConfig,
      routing_config: routingConfig,
      message_preset: messagePreset,
      is_active: channelForm.is_active
    } : {
      workspace_id: publishWorkspaceId,
      name: channelForm.name,
      role: channelForm.role,
      adapter_type: channelForm.adapter_type,
      endpoint_url: (channelForm.adapter_type === "telegram_bot" || channelForm.adapter_type === "feishu_approval") ? null : channelEndpoint,
      auth_config: authConfig,
      routing_config: routingConfig,
      message_preset: messagePreset,
      is_active: channelForm.is_active
    };

    try {
      if (editingChannelId) {
        await publishApi.updateChannel(editingChannelId, payload);
      } else {
        await publishApi.createChannel(payload);
      }
      triggerToast("success", "发布通道配置已保存成功");
      await fetchPublishingSection();
      resetChannelForm();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "发布通道保存失败"));
    } finally {
      setPubSaving(false);
    }
  };

  const resetChannelForm = () => {
    setEditingChannelId(null);
    setChannelForm({
      name: "",
      adapter_type: "feishu_approval",
      role: "review",
      is_active: true,
      endpoint_url: "",
      bot_token: "",
      chat_id: "",
      approval_code: "",
      title_display_method: 1,
      requires_node_approver: false,
    });
    setFormMappingRows([
      { semanticKey: "title", widgetId: "widget_title", widgetType: "input" },
      { semanticKey: "content", widgetId: "widget_body", widgetType: "textarea" },
      { semanticKey: "bitable_url", widgetId: "widget_link", widgetType: "input" }
    ]);
  };

  const editChannel = (ch: PublishChannel) => {
    setEditingChannelId(ch.id);

    setChannelForm({
      name: ch.name || "",
      adapter_type: ch.adapter_type || "feishu_approval",
      role: ch.role || "review",
      is_active: !!ch.is_active,
      endpoint_url: "",
      bot_token: "",
      chat_id: "",
      approval_code: "",
      title_display_method: 1,
      requires_node_approver: false,
    });

    setFormMappingRows([
      { semanticKey: "title", widgetId: "widget_title", widgetType: "input" },
      { semanticKey: "content", widgetId: "widget_body", widgetType: "textarea" },
      { semanticKey: "bitable_url", widgetId: "widget_link", widgetType: "input" }
    ]);
  };

  const deleteChannel = async (id: string) => {
    if (!confirm("确定要废弃此发布通道吗？")) return;
    try {
      await publishApi.deleteChannel(id);
      triggerToast("success", "通道废弃成功");
      await fetchPublishingSection();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "发布通道删除失败"));
    }
  };

  const checkChannel = async (id: string) => {
    try {
      const health = await publishApi.checkChannel(id);
      if (health.ok) {
        triggerToast("success", health.message || "通道在线，连接活跃正常");
      } else {
        triggerToast("error", health.message || "通道检查未通过");
      }
      await channelsSWR.mutate();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "发布通道检查失败"));
    }
  };

  const resetPlatformAccountForm = () => {
    setEditingPlatformAccountId(null);
    setPlatformAccountForm({
      platform: "wechat_official_account",
      account_name: "",
      can_read_metrics: true,
      is_active: true,
    });
  };

  const editPlatformAccount = (account: PlatformAccount) => {
    if (account.legacy_read_only || account.platform === "wechat_channels") {
      triggerToast("error", "该历史账号仅保留展示，不支持自助编辑");
      return;
    }
    if (account.platform !== "xiaohongshu" && account.platform !== "wechat_official_account") return;
    setEditingPlatformAccountId(account.id);
    setPlatformAccountForm({
      platform: account.platform,
      account_name: account.account_name,
      can_read_metrics: false,
      is_active: account.is_active,
    });
  };

  const handlePlatformAccountSave = async () => {
    if (!publishWorkspaceId) {
      triggerToast("error", "未找到可用 Workspace，无法保存平台账号");
      return;
    }
    if (!platformAccountForm.account_name.trim()) {
      triggerToast("error", "请填写平台账号名称");
      return;
    }
    const accountName = platformAccountForm.account_name.trim();
    const duplicateAccount = platformAccounts.find(
      (account) =>
        account.platform === platformAccountForm.platform &&
        account.account_name.trim() === accountName &&
        account.id !== editingPlatformAccountId,
    );
    if (duplicateAccount) {
      triggerToast("error", "同一平台已存在同名账号");
      return;
    }
    if (!browserAccountRuntimeReady) {
      triggerToast("error", "云端登录环境尚未就绪");
      return;
    }
    const payload = {
      platform: platformAccountForm.platform,
      account_name: accountName,
    };
    setPubSaving(true);
    try {
      if (editingPlatformAccountId) {
        await publishApi.updatePlatformAccount(editingPlatformAccountId, { account_name: accountName });
      } else {
        await publishApi.createPlatformAccount(payload);
      }
      triggerToast("success", "平台账号已保存");
      resetPlatformAccountForm();
      await platformAccountsSWR.mutate();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "平台账号保存失败"));
    } finally {
      setPubSaving(false);
    }
  };

  const deletePlatformAccount = async (id: string) => {
    if (!confirm("确定要删除此平台账号吗？")) return;
    try {
      await publishApi.deletePlatformAccount(id);
      triggerToast("success", "账号已停用，登录数据正在安全清理");
      await platformAccountsSWR.mutate();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "平台账号删除失败"));
    }
  };

  const togglePlatformAccount = async (account: PlatformAccount) => {
    try {
      if (account.is_active) {
        await publishApi.disablePlatformAccount(account.id);
        triggerToast("success", "平台账号已停用");
      } else {
        await publishApi.enablePlatformAccount(account.id);
        triggerToast("success", "平台账号已启用，请重新登录并验证");
      }
      await platformAccountsSWR.mutate();
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, "平台账号状态更新失败"));
    }
  };

  const runPlatformAccountTask = async (account: PlatformAccount, action: "login" | "verify") => {
    setPlatformAccountTasks((current) => ({ ...current, [account.id]: action === "login" ? "登录任务创建中" : "验证任务创建中" }));
    if (action === "login") {
      setPlatformAccountHandoffs((current) => {
        const next = { ...current };
        delete next[account.id];
        return next;
      });
    }
    try {
      const created = action === "login"
        ? await publishApi.loginPlatformAccount(account.id)
        : await publishApi.verifyPlatformAccount(account.id);
      triggerToast("success", action === "login" ? "登录任务已创建" : "验证任务已创建");
      setPlatformAccountTasks((current) => ({ ...current, [account.id]: created.task_status }));
      for (let attempt = 0; attempt < 150; attempt += 1) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        const latest = await publishApi.getPlatformAccountTask(created.task_run_id);
        setPlatformAccountTasks((current) => ({ ...current, [account.id]: latest.task_status }));
        if (latest.task_status === "completed") {
          if (action === "login" && latest.handoff_url) {
            setPlatformAccountHandoffs((current) => ({ ...current, [account.id]: latest.handoff_url as string }));
          }
          triggerToast("success", action === "login" ? "登录入口已准备，请打开会话完成登录后再验证" : "验证任务已完成");
          await platformAccountsSWR.mutate();
          return;
        }
        if (latest.task_status === "failed") {
          triggerToast("error", getPlatformTaskFailureMessage(latest.task_status));
          await platformAccountsSWR.mutate();
          return;
        }
      }
      triggerToast("error", "任务仍在执行，可稍后刷新");
    } catch (error) {
      triggerToast("error", getApiErrorMessage(error, action === "login" ? "登录任务创建失败" : "验证任务创建失败"));
    } finally {
      setPlatformAccountTasks((current) => {
        const next = { ...current };
        delete next[account.id];
        return next;
      });
    }
  };

  // ── 5. 语言选择 ──
  const saveLanguage = (lang: "zh" | "en") => {
    setSystemLang(lang);
    localStorage.setItem("od_lang", lang);
    triggerToast("success", `界面已切换为 ${lang === "zh" ? "简体中文" : "English"}，正为您重载系统...`);
    setTimeout(() => location.reload(), 1000);
  };

  const tabs = [
    { id: "credentials" as ActiveTab, name: "API 凭证", icon: Settings },
    { id: "scenes" as ActiveTab, name: "单场景覆盖", icon: Brain },
    { id: "mcp" as ActiveTab, name: "MCP 接入", icon: KeyRound },
    { id: "prediction" as ActiveTab, name: "预测设置", icon: Brain },
    { id: "publishing" as ActiveTab, name: "发布配置", icon: Send },
    { id: "language" as ActiveTab, name: "语言与区域", icon: Globe }
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-200 pb-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">系统设置</h1>
          <p className="text-xs text-slate-400 mt-1">
             统一维护当前工作空间 <strong>[{currentWorkspace?.name || "研发内容中心"}]</strong> 的 API 凭证与业务预测设置。
          </p>
        </div>
      </div>

      {/* Toast Notification */}
      {saveStatus && (
        <div
          className={`fixed top-6 right-6 z-[100] flex items-center gap-2.5 px-4 py-3 rounded-xl border text-xs font-semibold shadow-lg transition-all animate-in fade-in duration-300 ${
            saveStatus.type === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
              : "bg-red-50 border-red-200 text-red-800"
          }`}
        >
          {saveStatus.type === "success" ? (
            <CheckCircle className="w-4 h-4 text-emerald-600 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
          )}
          <span>{saveStatus.message}</span>
        </div>
      )}

      {/* Main Grid */}
      <div className="flex min-w-0 flex-col items-start gap-5 lg:flex-row lg:gap-8">
        {/* Sidebar Nav */}
        <aside className="w-full min-w-0 shrink-0 lg:w-60">
          <nav className="flex max-w-full min-w-0 flex-nowrap gap-1 overflow-x-auto border-b border-slate-200 pb-3 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden lg:flex-col lg:overflow-visible lg:border-b-0 lg:pb-0">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex h-10 w-auto min-w-0 max-w-[11rem] flex-none items-center gap-2.5 rounded-lg px-3 py-2.5 text-left text-xs font-medium whitespace-nowrap transition-all duration-200 cursor-pointer lg:w-full lg:max-w-full ${
                    isActive
                      ? "bg-white border border-slate-200 shadow-sm text-blue-600 font-semibold"
                      : "text-slate-500 hover:text-slate-800 hover:bg-white/50"
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <OverflowMarquee className="min-w-0 flex-1 truncate">{tab.name}</OverflowMarquee>
                </button>
              );
            })}
          </nav>
        </aside>

        {/* Content Panel */}
        <div className="min-h-[450px] w-full min-w-0 flex-1 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6 md:p-8">

          {/* ── 1. API 凭证管理 ── */}
          {activeTab === "credentials" && (
            <div className="space-y-6">
              <div className="flex justify-between items-start">
                <div>
                  <h2 className="text-sm font-bold text-slate-800 flex items-center gap-1.5">
                    <span>🗝️</span>
                    <span>API 凭证管理 (API Credentials)</span>
                  </h2>
                  <p className="text-[11px] text-slate-400 mt-1">
                    挂载各大模型与图像多媒体服务商的 Endpoint 及秘钥凭证。
                  </p>
                </div>
                <button
                  onClick={() => {
                    setEditingCredId(null);
                    setCredForm({ provider: "openai", label: "", api_key: "", base_url: "https://api.openai.com/v1", model_name: "gpt-4o", is_active: false, is_approved: false, service_type: "text" });
                    setValidateState("idle");
                    setModelList([]);
                    setShowCredModal(true);
                  }}
                  className="bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold px-3 py-1.5 rounded-lg shadow-sm transition flex items-center gap-1 cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>添加 Provider</span>
                </button>
              </div>

              {llmSWR.error && isAccessDenied(llmSWR.error) ? (
                <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-8 text-center text-xs font-semibold text-amber-700">
                  {SETTINGS_ACCESS_DENIED_MESSAGE}
                </div>
              ) : credLoading || llmSWR.isLoading ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {credentials.length === 0 && (
                    <div className="col-span-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-8 text-center text-xs font-semibold text-slate-500">
                      暂无后端 API 凭证，请添加 Provider。
                    </div>
                  )}
                  {credentials.map(c => (
                    <div
                      key={c.id}
                      className={`border rounded-xl p-4 flex items-center justify-between shadow-sm hover:shadow-md transition-all ${
                        c.is_active ? "border-blue-500 bg-blue-50/10" : "border-slate-200 bg-white"
                      }`}
                    >
                      <div className="flex items-center gap-3.5">
                        <div className="w-9 h-9 rounded-lg bg-slate-100 flex items-center justify-center text-slate-500 shrink-0 shadow-inner">
                          {getServiceIcon(c.service_type)}
                        </div>
                        <div>
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <span className="text-xs font-bold text-slate-800">{c.label}</span>
                            {getServiceBadge(c.service_type)}
                            {c.is_active && (
                              <span className="bg-blue-100 text-blue-700 font-bold px-1.5 py-0.5 rounded text-[8px] uppercase">默认</span>
                            )}
                            <span className={`font-bold px-1.5 py-0.5 rounded text-[8px] ${c.is_approved ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"}`}>
                              {c.is_approved ? "已批准" : "未批准"}
                            </span>
                          </div>
                          <p className="text-[10px] font-mono text-slate-400 mt-1 max-w-[200px] truncate">
                            API: {c.base_url}
                          </p>
                          <p className="text-[10px] font-mono text-slate-400 mt-0.5">
                            Key: {c.has_key ? "已配置" : "未配置"}
                          </p>
                        </div>
                      </div>

                      {/* Controls dropdown/dots */}
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => openCredentialEditor(c)}
                          className="text-[10px] text-blue-600 hover:underline font-semibold cursor-pointer"
                        >
                          编辑
                        </button>
                        <button
                          onClick={() => deleteCredential(c.id)}
                          className="text-[10px] text-red-500 hover:underline font-semibold cursor-pointer"
                        >
                          删除
                        </button>
                        {!c.is_active && (
                          <button
                            onClick={() => activateCredential(c.id)}
                            className="border border-slate-200 hover:bg-slate-50 text-slate-500 hover:text-slate-800 font-bold text-[9px] px-2 py-0.5 rounded cursor-pointer"
                          >
                            激活
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* ── 2. 单场景覆盖 (scenes) ── */}
          {activeTab === "scenes" && (
            <div className="space-y-6">
              <div>
                <h2 className="text-sm font-bold text-slate-800 flex items-center gap-1.5">
                  <span>🧠</span>
                  <span>单场景模型覆盖规则</span>
                </h2>
                <p className="text-[11px] text-slate-400 mt-1">
                  为具体服务指定 API 凭证与模型，未覆盖时自动跟随全局默认
                </p>
              </div>

              {scenesSWR.error && isAccessDenied(scenesSWR.error) ? (
                <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-8 text-center text-xs font-semibold text-amber-700">
                  {SETTINGS_ACCESS_DENIED_MESSAGE}
                </div>
              ) : scenesSWR.isLoading ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
                  {sceneSections.map((s) => (
                    <div key={s.scene_key} className="flex min-w-0 flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50/55 p-3.5 transition-colors hover:border-blue-200 hover:bg-blue-50/30 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex min-w-0 items-center gap-3">
                        <span className="text-xl select-none">{SCENE_ICONS[s.scene_key] || "⚙️"}</span>
                        <div className="min-w-0">
                          <OverflowMarquee className="text-xs font-bold text-slate-800">
                            {s.scene_name || s.label}
                          </OverflowMarquee>
                          {s.scene_key === "assistant" && (
                            <p className="mt-1 text-[10px] text-slate-500">仅支持原生 tool-call；未配置时不会回退为 Stub 或提示词 JSON。</p>
                          )}
                        </div>
                      </div>

                      <div className="w-full min-w-0 sm:w-[19rem] sm:max-w-[58%] sm:shrink-0">
                        {s.model_configs.map(mc => {
                          const confKey = `${s.scene_key}::${mc.model_type}`;
                          // 智能过滤特定服务类型的凭证
                          const expectedServiceType = (mc.model_type as string) === "vision_llm" ? "vision" : (mc.model_type as string) === "image_llm" ? "image" : "text";
                          const filteredCreds = expectedServiceType === "image" ? credentials.filter(c => c.service_type === "image") : credentials;
                          const hasCreds = filteredCreds.length > 0;
                          const [selectedConfigId, selectedModelName] = sceneConfigs[confKey]
                            ? sceneConfigs[confKey].split("::", 2)
                            : ["", ""];
                          const selectionOptions = filteredCreds.flatMap((credential) =>
                            getSceneModelOptions(
                              credential.id,
                              credential.id === selectedConfigId ? selectedModelName || mc.model_name : credential.model_name,
                            ).map((model) => ({
                              value: `${credential.id}::${model}`,
                              label: `${credential.label} / ${model}`,
                            })),
                          );
                          const anyModelLoading = filteredCreds.some((credential) => savedModelLoading[credential.id]);

                          return (
                            <div key={mc.model_type} className="min-w-0">
                              <NativeSelect
                                size="sm"
                                aria-label={`${s.scene_name || s.label} 模型配置`}
                                value={sceneConfigs[confKey] || ""}
                                onFocus={() => {
                                  for (const credential of filteredCreds) {
                                    void loadSavedModels(credential.id, credential.model_name, { silent: true });
                                  }
                                }}
                                onChange={(e) => handleSceneSelectionChange(confKey, e.target.value)}
                                disabled={!hasCreds}
                                className="truncate text-xs font-normal text-slate-700"
                              >
                                <option value="">跟随全局默认</option>
                                {anyModelLoading && selectionOptions.length === 0 && (
                                  <option disabled>正在读取可用模型</option>
                                )}
                                {selectionOptions.map((option) => (
                                  <option key={option.value} value={option.value}>
                                    {option.label}
                                  </option>
                                ))}
                              </NativeSelect>
                              {!hasCreds && (
                                <p className="mt-1 text-[10px] font-semibold text-amber-600">
                                  ⚠️ 暂无 {expectedServiceType === "vision" ? "视觉理解" : expectedServiceType === "image" ? "画图" : "文本"} 凭证，请先添加
                                </p>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === "mcp" && (
            <div className="space-y-6">
              <div>
                <h2 className="flex items-center gap-1.5 text-sm font-bold text-slate-800">
                  <KeyRound className="h-4 w-4 text-blue-600" />
                  MCP 作用域令牌
                </h2>
                <p className="mt-1 text-[11px] text-slate-400">
                  外部 Agent 令牌必须绑定 Workspace 与服务端工具组；旧无作用域令牌不可继续使用。
                </p>
              </div>

              <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <input
                    value={mcpLabel}
                    onChange={(event) => setMcpLabel(event.target.value)}
                    placeholder="令牌名称"
                    className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs outline-none focus:border-blue-500"
                  />
                  <NativeSelect value={currentWorkspaceId || ""} disabled aria-label="MCP Workspace">
                    <option value={currentWorkspaceId || ""}>{currentWorkspace?.name || "当前 Workspace"}</option>
                  </NativeSelect>
                </div>
                <div className="flex flex-wrap gap-3">
                  {["read", "content_create", "memory"].map((profile) => (
                    <label key={profile} className="flex items-center gap-2 text-xs font-semibold text-slate-600">
                      <input
                        type="checkbox"
                        checked={mcpProfiles.includes(profile)}
                        onChange={(event) => setMcpProfiles((current) => event.target.checked ? [...new Set([...current, profile])] : current.filter((item) => item !== profile))}
                      />
                      {profile}
                    </label>
                  ))}
                </div>
                <button
                  type="button"
                  disabled={!mcpLabel.trim() || !currentWorkspaceId || mcpProfiles.length === 0}
                  onClick={async () => {
                    if (!currentWorkspaceId) return;
                    try {
                      const created = await settingsApi.createMcpToken({ label: mcpLabel.trim(), workspace_id: currentWorkspaceId, tool_profiles: mcpProfiles });
                      setMcpRawToken(created.raw_token);
                      setMcpLabel("");
                      await mcpTokensSWR.mutate();
                    } catch (error) {
                      triggerToast("error", getApiErrorMessage(error, "MCP 令牌创建失败"));
                    }
                  }}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-40"
                >
                  创建作用域令牌
                </button>
                {mcpRawToken && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    <p className="font-semibold">原始令牌仅显示一次，请立即安全保存。</p>
                    <code className="mt-2 block break-all rounded bg-white p-2">{mcpRawToken}</code>
                  </div>
                )}
              </div>

              <div className="space-y-2">
                {(mcpTokensSWR.data || []).map((token) => (
                  <div key={token.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-xs">
                    <div>
                      <p className="font-bold text-slate-800">{token.label}</p>
                      <p className="mt-1 text-slate-400">{token.token_preview} · {token.tool_profiles.join(" / ")} · {token.workspace_id}</p>
                    </div>
                    <button
                      type="button"
                      onClick={async () => { await settingsApi.deleteMcpToken(token.id); await mcpTokensSWR.mutate(); }}
                      className="text-red-600 hover:underline"
                    >
                      撤销
                    </button>
                  </div>
                ))}
                {!mcpTokensSWR.isLoading && !(mcpTokensSWR.data || []).length && <p className="text-xs text-slate-400">暂无作用域令牌。</p>}
              </div>
            </div>
          )}

          {/* ── 3. 预测业务设置 ── */}
          {activeTab === "prediction" && (
            <form onSubmit={handlePredictionSave} className="space-y-6">
              <div>
                <h2 className="text-sm font-bold text-slate-800">预测设置</h2>
                <p className="text-[11px] text-slate-400 mt-1">
                  仅管理业务开关与平台批准的预测档案。
                </p>
              </div>

              {predictionSWR.isLoading && !predictionAccessDenied && (
                <div className="flex items-center gap-2 rounded-lg border border-blue-100 bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-700">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>正在加载当前 Workspace 的预测设置...</span>
                </div>
              )}
              {predictionAccessDenied || (predictionSWR.error && isAccessDenied(predictionSWR.error)) ? (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">
                  {SETTINGS_ACCESS_DENIED_MESSAGE}
                </div>
              ) : predictionSWR.error ? (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">
                  {getApiErrorMessage(predictionSWR.error, "预测设置加载失败")}
                </div>
              ) : null}

              {predictionSettings && predictionDraft && !predictionSWR.error && !predictionAccessDenied && (
                <>
                  <div className="space-y-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
                    <p>当前生效值：{predictionSettings.effective.prediction_profile === "lightgbm_persona_accuracy" ? "人格仿真" : "快速仿真"} · {predictionSettings.effective.persona_ai_enabled ? "已启用人格增强" : "未启用人格增强"}</p>
                    <p>当前来源：{predictionSettings.source === "workspace_override" ? "当前工作空间覆盖" : "全局默认"}</p>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-[11px] font-semibold text-slate-500 mb-1">预测档案</label>
                      <NativeSelect
                        value={predictionDraft.prediction_profile}
                        onChange={(event) => setPredictionDraft({
                          ...predictionDraft,
                          prediction_profile: event.target.value as PredictionSettingsResponse["prediction_profile"],
                        })}
                        className="text-xs"
                      >
                        <option value="lightgbm_fast">快速仿真</option>
                        <option value="lightgbm_persona_accuracy">人格仿真</option>
                      </NativeSelect>
                    </div>
                    <label className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs font-semibold text-slate-700">
                      <input
                        type="checkbox"
                        checked={predictionDraft.persona_ai_enabled}
                        onChange={(event) => setPredictionDraft({
                          ...predictionDraft,
                          persona_ai_enabled: event.target.checked,
                        })}
                        className="h-4 w-4 rounded border-slate-300 text-blue-600"
                      />
                      启用人格增强
                    </label>
                  </div>
                  <div className="flex justify-between gap-3 pt-4 border-t border-slate-100">
                    <button
                      type="button"
                      onClick={async () => {
                        if (!currentWorkspaceId) return;
                        try {
                          const result = await settingsApi.clearWorkspacePrediction(currentWorkspaceId);
                          setPredictionSettings(result);
                          setPredictionDraft(result.effective);
                          await predictionSWR.mutate(result, false);
                          triggerToast("success", "已恢复继承全局默认");
                        } catch (error) {
                          if (isAccessDenied(error)) {
                            setPredictionAccessDenied(true);
                            setPredictionSettings(null);
                            setPredictionDraft(null);
                            triggerToast("error", SETTINGS_ACCESS_DENIED_MESSAGE);
                          } else {
                            triggerToast("error", getApiErrorMessage(error, "恢复继承失败"));
                          }
                        }
                      }}
                      className="text-xs font-semibold text-slate-600 hover:text-slate-900"
                    >
                      恢复继承
                    </button>
                    <button
                      type="submit"
                      disabled={predictionSaving}
                      className="bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold px-5 py-2 rounded-lg shadow transition flex items-center gap-1.5 disabled:opacity-50"
                    >
                      {predictionSaving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                      保存预测设置
                    </button>
                  </div>
                </>
              )}
            </form>
          )}


          {/* ── 4. 发布配置 (publishing) ── */}
          {activeTab === "publishing" && (
            <div className="space-y-5">
              <div>
                <h2 className="text-sm font-bold text-slate-800 flex items-center gap-1.5">
                  <span>📨</span>
                  <span>平台账号与审批/通知渠道</span>
                </h2>
                <p className="text-[11px] text-slate-400 mt-1">
                  平台账号、审批流和通知通道统一在设置页维护，发布中心只读消费这些配置。
                </p>
              </div>

              {(pubLoading || feishuConfigSWR.isLoading || channelsSWR.isLoading || platformAccountsSWR.isLoading || executorCapabilitiesSWR.isLoading) && (
                <div className="flex items-center gap-2 rounded-lg border border-blue-100 bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-700">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>正在从后端加载发布配置...</span>
                </div>
              )}

              {(pubError || !publishWorkspaceId) && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">
                  {pubError || "未找到可用 Workspace，请先完成后端 Workspace 数据初始化。"}
                </div>
              )}

              {/* Step 1: Feishu conn */}
              <section className="space-y-4 border-t border-slate-100 pt-5">
                <div className="flex justify-between items-center border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 bg-blue-100 text-blue-600 rounded-full flex items-center justify-center text-xs font-bold shrink-0">1</span>
                    <h3 className="text-xs font-bold text-slate-800">飞书大企业集成平台连接</h3>
                  </div>
                  {feishuConn.configured && (
                    <span className="bg-emerald-50 text-emerald-700 text-[8px] font-bold px-2 py-0.5 border border-emerald-200 rounded-full">已启用</span>
                  )}
                </div>

                {feishuConnectionUnavailable ? (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-3 text-[10px] font-semibold leading-5 text-amber-800">
                    当前 Workspace 尚未配置可用的飞书企业连接，审批能力暂不可用。未完成受控接入前不提供可提交的凭证或审批表单。
                    <button
                      type="button"
                      onClick={() => void feishuConfigSWR.mutate()}
                      disabled={feishuConfigSWR.isValidating}
                      className="mt-2 border border-amber-300 bg-white px-3 py-1.5 rounded-lg text-amber-800 shadow-sm disabled:opacity-50"
                    >
                      {feishuConfigSWR.isValidating ? "检查中..." : "重新检查飞书连接"}
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <label className="block text-[11px] font-semibold text-slate-500 mb-1">应用 App ID</label>
                        <input
                          type="text"
                          placeholder="请输入飞书应用 ID"
                          value={feishuConn.app_id}
                          onChange={(e) => setFeishuConn({ ...feishuConn, app_id: e.target.value })}
                          className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs outline-none font-mono"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] font-semibold text-slate-500 mb-1">应用 App Secret</label>
                        <input
                          type="password"
                          placeholder={feishuConn.has_app_secret ? "已配置；留空则保持现有凭证" : "输入 Secret 进行保存"}
                          value={feishuConn.app_secret}
                          onChange={(e) => setFeishuConn({ ...feishuConn, app_secret: e.target.value })}
                          className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs outline-none"
                        />
                      </div>
                    </div>

                    <div className="flex justify-end">
                      <button
                        type="button"
                        onClick={handleFeishuSave}
                        disabled={feishuLoading}
                        className="bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold px-4 py-2 rounded-lg shadow-sm transition disabled:opacity-50 cursor-pointer"
                      >
                        {feishuLoading ? "保存中..." : "保存飞书连接"}
                      </button>
                    </div>
                  </>
                )}
              </section>

              {/* Step 2: Platform accounts */}
              <section className="space-y-4 border-t border-slate-100 pt-5">
                <div className="flex items-center justify-between gap-3 border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 bg-blue-100 text-blue-600 rounded-full flex items-center justify-center text-xs font-bold shrink-0">2</span>
                    <h3 className="text-xs font-bold text-slate-800">平台账号</h3>
                  </div>
                  {executorCapabilitiesSWR.data && (
                    <OverflowMarquee className="max-w-[60%] rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[9px] font-bold text-slate-500 sm:max-w-[22rem]">
                      {browserAccountRuntimeReady ? "平台登录可用" : "平台登录暂不可用"}
                    </OverflowMarquee>
                  )}
                </div>

                <div className="space-y-3">
                  {platformAccounts.length === 0 ? (
                    <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-400">
                      暂无平台账号。发布中心会在这里读取可用账号。
                    </div>
                  ) : (
                    platformAccounts.map((account) => {
                      const taskStatus = platformAccountTasks[account.id];
                      const handoffUrl = platformAccountHandoffs[account.id] || "";
                      const capabilities = executorCapabilitiesSWR.data;
                      const legacyAccount = account.legacy_read_only === true;
                      const canPrepareLogin =
                        !legacyAccount &&
                        capabilities?.account_login_tasks_enabled !== false &&
                        browserAccountRuntimeReady;
                      const canVerify =
                        !legacyAccount &&
                        browserAccountRuntimeReady;
                      return (
                        <div key={account.id} className="flex flex-col gap-3 rounded-xl border border-slate-100 bg-slate-50/40 p-3.5 lg:flex-row lg:items-center lg:justify-between">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-xs font-bold text-slate-800">{account.account_name}</span>
                              <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[8px] font-bold text-blue-700">
                                {platformOptions.find((item) => item.value === account.platform)?.label || account.platform}
                              </span>
                              <span className={`rounded-full px-2 py-0.5 text-[8px] font-bold ${account.is_active ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-400"}`}>
                                {account.is_active ? "启用" : "停用"}
                              </span>
                            </div>
                            <p className="mt-1 truncate text-[10px] text-slate-400">
                              当前能力：草稿 · 最近验证 {account.last_verified_at ? new Date(account.last_verified_at).toLocaleString("zh-CN") : "未验证"}
                              {taskStatus ? ` · 任务 ${taskStatus}` : ""}
                            </p>
                            {getAccountErrorMessage(account) && <p className="mt-1 text-[10px] text-red-500">{getAccountErrorMessage(account)}</p>}
                            {legacyAccount && (
                              <p className="mt-1 text-[10px] text-amber-600">历史兼容账号，仅保留展示，不支持自助维护。</p>
                            )}
                            {!legacyAccount && capabilities && !isBrowserAccountRuntimeReady(capabilities) && (
                              <p className="mt-1 text-[10px] text-amber-600">云端登录运行环境未就绪。</p>
                            )}
                          </div>
                          <div className="flex flex-wrap items-center gap-2 shrink-0">
                            {!legacyAccount && (
                              <button
                                type="button"
                                onClick={() => runPlatformAccountTask(account, "login")}
                                disabled={Boolean(taskStatus) || !canPrepareLogin || !account.is_active}
                                className="text-[10px] font-semibold text-blue-600 hover:underline disabled:text-slate-300 disabled:no-underline"
                              >
                                准备登录入口
                              </button>
                            )}
                            {handoffUrl && (
                              <a
                                href={handoffUrl}
                                target="_blank"
                                rel="noreferrer"
                                onClick={() => setPlatformAccountHandoffs((current) => {
                                  const next = { ...current };
                                  delete next[account.id];
                                  return next;
                                })}
                                className="text-[10px] font-semibold text-blue-600 hover:underline"
                              >
                                打开登录会话
                              </a>
                            )}
                            <button
                              type="button"
                              onClick={() => runPlatformAccountTask(account, "verify")}
                              disabled={Boolean(taskStatus) || !account.is_active || !canVerify}
                              className="text-[10px] font-semibold text-slate-600 hover:underline disabled:text-slate-300 disabled:no-underline"
                            >
                              验证登录状态
                            </button>
                            {!legacyAccount && (
                              <button type="button" onClick={() => editPlatformAccount(account)} className="text-[10px] font-semibold text-blue-600 hover:underline">编辑</button>
                            )}
                            <button type="button" onClick={() => togglePlatformAccount(account)} className="text-[10px] font-semibold text-slate-600 hover:underline">
                              {account.is_active ? "停用" : "启用"}
                            </button>
                            <button type="button" onClick={() => deletePlatformAccount(account.id)} className="text-[10px] font-semibold text-red-500 hover:underline">删除</button>
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>

                <div className="grid gap-4 border-t border-slate-100 pt-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">平台</label>
                    <select
                      value={platformAccountForm.platform}
                      onChange={(e) => {
                        const nextPlatform = e.target.value as CreatePlatformAccountPlatform;
                        setPlatformAccountForm((current) => ({
                          ...current,
                          platform: nextPlatform,
                        }));
                      }}
                      className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white outline-none"
                    >
                      {platformCreateOptions.map((platform) => (
                        <option key={platform.value} value={platform.value}>{platform.label}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">账号名称</label>
                    <input
                      value={platformAccountForm.account_name}
                      onChange={(e) => setPlatformAccountForm({ ...platformAccountForm, account_name: e.target.value })}
                      className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs outline-none"
                      placeholder="如：品牌小红书主账号"
                    />
                  </div>
                  {(platformAccountForm.platform === "xiaohongshu" || platformAccountForm.platform === "wechat_official_account") && (
                    <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 lg:col-span-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
                          <AlertCircle className="h-3.5 w-3.5 text-blue-600" />
                          <span>{platformAccountForm.platform === "xiaohongshu" ? "小红书" : "公众号"}云端登录</span>
                        </div>
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${browserRuntimeReady ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                          {browserRuntimeReady ? "可用" : "暂不可用"}
                        </span>
                      </div>
                      <p className="mt-1 text-[10px] leading-5 text-slate-500">
                        {browserRuntimeStatus}。账号保存后可通过“准备登录入口”打开云端浏览器，再验证登录状态。
                      </p>
                      {!browserRuntimeReady && (
                        <button
                          type="button"
                          onClick={() => executorCapabilitiesSWR.mutate()}
                          disabled={executorCapabilitiesSWR.isValidating}
                          className="mt-1 text-[10px] font-semibold text-blue-600 hover:underline disabled:text-slate-300"
                        >
                          {executorCapabilitiesSWR.isValidating ? "检查中..." : "重新检查登录环境"}
                        </button>
                      )}
                    </div>
                  )}
                </div>
                {!browserAccountRuntimeReady && (
                  <div className="rounded-lg border border-amber-100 bg-amber-50 px-3 py-2 text-[10px] font-semibold leading-5 text-amber-700">
                    公众号和小红书都需要云端浏览器、平台登录服务、签名入口和持久登录态就绪后才能新增账号。
                  </div>
                )}
                <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
                  {editingPlatformAccountId && (
                    <button
                      type="button"
                      onClick={resetPlatformAccountForm}
                      className="px-4 py-2 border border-slate-200 text-slate-500 hover:bg-slate-50 text-xs font-semibold rounded-lg transition"
                    >
                      取消
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={handlePlatformAccountSave}
                    disabled={pubSaving || !browserAccountRuntimeReady}
                    className="bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold px-5 py-2 rounded-lg shadow transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                  >
                    {pubSaving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    <span>{editingPlatformAccountId ? "保存账号" : "新增平台账号"}</span>
                  </button>
                </div>
              </section>

              {/* Step 3: Existing Channels */}
              <section className="space-y-4 border-t border-slate-100 pt-5">
                <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
                  <span className="w-5 h-5 bg-blue-100 text-blue-600 rounded-full flex items-center justify-center text-xs font-bold shrink-0">3</span>
                  <h3 className="text-xs font-bold text-slate-800">已部署的审批/通知渠道</h3>
                </div>

                <div className="space-y-3">
                  {channels.map((ch) => (
                    <div key={ch.id} className="border border-slate-100 bg-slate-50/40 rounded-xl p-3.5 flex items-center justify-between gap-4">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-xs font-bold text-slate-800">{ch.name}</span>
                          <span className="bg-slate-100 border border-slate-200 text-slate-500 text-[8px] font-bold px-2 py-0.5 rounded-full">{ch.adapter_type.replace("_", " ")}</span>
                      <span className={`text-[8px] font-bold px-2 py-0.5 rounded-full ${
                        !ch.is_active
                          ? "bg-slate-100 text-slate-400"
                          : ch.message_preset?.health?.ok === true
                            ? "bg-emerald-50 text-emerald-700"
                            : ch.message_preset?.health
                              ? "bg-rose-50 text-rose-700"
                              : "bg-amber-50 text-amber-700"
                      }`}>
                        {!ch.is_active ? "非活动" : ch.message_preset?.health?.ok === true ? "正常启用" : ch.message_preset?.health ? "检查未通过" : "未检查"}
                      </span>
                        </div>
                        <p className="text-[10px] text-slate-400 mt-1 max-w-[350px] truncate">
                        {ch.adapter_type === "feishu_approval"
                          ? `飞书审批配置${ch.auth_config?.approval_configured ? "已保存" : "未配置"} · 角色 ${ch.role}`
                          : `${ch.endpoint_configured ? "连接地址已配置" : "连接地址未配置"} · 角色 ${ch.role}`}
                        </p>
                      </div>

                      <div className="flex items-center gap-2 shrink-0">
                        <button onClick={() => editChannel(ch)} className="text-[10px] text-blue-600 font-semibold hover:underline cursor-pointer">编辑</button>
                        <button onClick={() => checkChannel(ch.id)} className="text-[10px] text-slate-500 font-semibold hover:underline cursor-pointer">检查</button>
                        <button onClick={() => deleteChannel(ch.id)} className="text-[10px] text-red-500 font-semibold hover:underline cursor-pointer">删除</button>
                      </div>
                    </div>
                  ))}
                  {channels.length === 0 && (
                    <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-4 text-[10px] font-semibold text-slate-500">
                      当前 Workspace 尚未配置可用的审批或通知渠道。
                    </div>
                  )}
                </div>
              </section>

              {/* Step 4: Add/Edit Channel form */}
              <section className="space-y-4 border-t border-slate-100 pt-5">
                <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
                  <span className="w-5 h-5 bg-blue-100 text-blue-600 rounded-full flex items-center justify-center text-xs font-bold shrink-0">4</span>
                  <h3 className="text-xs font-bold text-slate-800">{editingChannelId ? "修改审批/通知渠道参数" : "部署挂载新审批/通知渠道"}</h3>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {!(channelForm.adapter_type === "feishu_approval" && feishuDiscoveryUnavailable) && <div>
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">通道名称</label>
                    <input
                      type="text"
                      placeholder="如: 抖音宣发审批流"
                      value={channelForm.name}
                      onChange={(e) => setChannelForm({ ...channelForm, name: e.target.value })}
                      className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs outline-none"
                    />
                  </div>}
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">通道适配器类型</label>
                    <select
                      value={channelForm.adapter_type}
                      onChange={(e) => setChannelForm({ ...channelForm, adapter_type: e.target.value as PublishChannel["adapter_type"] })}
                      className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white outline-none"
                    >
                      <option value="feishu_approval">飞书流程审批流 (Feishu Approval)</option>
                      <option value="feishu_bot">飞书聊天群机器人</option>
                      <option value="wecom_bot">企业微信机器人 Webhook</option>
                      <option value="telegram_bot">Telegram 播报 Bot</option>
                      <option value="discord_webhook">Discord Webhook</option>
                    </select>
                  </div>
                </div>

                {channelForm.adapter_type === "feishu_approval" ? (
                  <div className="space-y-4 border-t border-slate-100 pt-4">
                    {feishuDiscoveryUnavailable ? (
                      <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-3 text-[10px] font-semibold leading-5 text-amber-800">
                        飞书审批能力未配置或暂不可用。先保存有效连接并重新检查审批定义；在此之前不提供可提交的审批通道表单。
                        <button
                          type="button"
                          onClick={loadFeishuDiscovery}
                          disabled={feishuDiscoveryLoading}
                          className="mt-2 border border-amber-300 bg-white px-3 py-1.5 rounded-lg text-amber-800 shadow-sm disabled:opacity-50"
                        >
                          {feishuDiscoveryLoading ? "检查中..." : "重新检查飞书选项"}
                        </button>
                      </div>
                    ) : feishuDiscoveryState === "ready" && feishuApprovals.length > 0 ? <>
                    <div className="grid grid-cols-1 gap-4">
                      <div>
                        <label className="block text-[11px] font-semibold text-slate-500 mb-1">选择审批定义</label>
                        <select
                          value={channelForm.approval_code}
                          onChange={(e) => setChannelForm({ ...channelForm, approval_code: e.target.value })}
                          className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white outline-none"
                        >
                          <option value="" disabled hidden>选择审批定义流程</option>
                          {feishuApprovals.map(a => (
                            <option key={a.approval_code} value={a.approval_code}>{a.approval_name || a.approval_code}</option>
                          ))}
                        </select>
                      </div>
                    </div>

                    {/* 可视化 Form Mapping 表格 */}
                    <div className="border border-slate-150 rounded-xl p-4 bg-white space-y-3">
                      <div>
                        <h4 className="text-xs font-bold text-slate-800">可视化表单字段映射 (Form Mapping Table)</h4>
                        <p className="text-[9px] text-slate-400 mt-0.5">将生成的 AI 选题/正文内容自动对齐映射到飞书流程定义的具体输入控件 ID 上。</p>
                      </div>
                      <div className="border border-slate-200 rounded-xl overflow-hidden shadow-inner">
                        <table className="w-full text-left text-xs border-collapse">
                          <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
                            <tr>
                              <th className="p-3">系统预设字段 (Semantic Key)</th>
                              <th className="p-3">绑定飞书控件 ID (Widget ID)</th>
                              <th className="p-3">控件数据类型 (Type)</th>
                              <th className="p-3 text-right">操作</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 text-slate-700">
                            {formMappingRows.map((row, index) => (
                              <tr key={row.semanticKey}>
                                <td className="p-3 font-semibold font-mono text-blue-600">{row.semanticKey}</td>
                                <td className="p-3">
                                  <input
                                    type="text"
                                    placeholder="widget_xxx"
                                    value={row.widgetId}
                                    onChange={(e) => {
                                      const newRows = [...formMappingRows];
                                      newRows[index].widgetId = e.target.value;
                                      setFormMappingRows(newRows);
                                    }}
                                    className="w-full px-2.5 py-1 border border-slate-200 rounded text-xs outline-none font-mono"
                                  />
                                </td>
                                <td className="p-3">
                                  <select
                                    value={row.widgetType}
                                    onChange={(e) => {
                                      const newRows = [...formMappingRows];
                                      newRows[index].widgetType = isMappingWidgetType(e.target.value) ? e.target.value : "input";
                                      setFormMappingRows(newRows);
                                    }}
                                    className="px-2 py-1 border border-slate-200 rounded text-[11px] bg-white outline-none"
                                  >
                                    <option value="input">单行文本 (Input)</option>
                                    <option value="textarea">多行文本 (Textarea)</option>
                                    <option value="number">数字输入 (Number)</option>
                                    <option value="select">下拉选项 (Select)</option>
                                    <option value="date">日期选择 (Date)</option>
                                  </select>
                                </td>
                                <td className="p-3 text-right">
                                  <button
                                    type="button"
                                    onClick={() => setFormMappingRows(formMappingRows.filter((_, idx) => idx !== index))}
                                    className="text-slate-400 hover:text-red-500"
                                  >
                                    <Trash2 className="w-3.5 h-3.5 inline-block" />
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          const newKey = prompt("请输入系统级自定义字段名:");
                          if (newKey) {
                            setFormMappingRows([...formMappingRows, { semanticKey: newKey.trim(), widgetId: "", widgetType: "input" }]);
                          }
                        }}
                        className="text-[10px] text-blue-600 hover:text-blue-800 font-bold flex items-center gap-0.5 cursor-pointer"
                      >
                        <Plus className="w-3.5 h-3.5" />
                        <span>追加自定义表单映射行</span>
                      </button>
                    </div>
                    </> : null}
                  </div>
                ) : (
                  <div className="border-t border-slate-100 pt-4">
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">适配器 Webhook 调用地址 (Endpoint URL)</label>
                    <input
                      type="url"
                      placeholder="https://qyapi.weixin.qq.com/cgi-bin/webhook/send"
                      value={channelForm.endpoint_url}
                      onChange={(e) => setChannelForm({ ...channelForm, endpoint_url: e.target.value })}
                      className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs outline-none font-mono"
                    />
                  </div>
                )}

                <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
                  {editingChannelId && (
                    <button
                      type="button"
                      onClick={resetChannelForm}
                      className="px-4 py-2 border border-slate-200 text-slate-500 hover:bg-slate-50 text-xs font-semibold rounded-lg transition"
                    >
                      取消
                    </button>
                  )}
                  {!(channelForm.adapter_type === "feishu_approval" && feishuDiscoveryUnavailable) && (
                    <button
                      type="button"
                      onClick={handleChannelSave}
                      disabled={pubSaving || (channelForm.adapter_type === "feishu_approval" && (feishuDiscoveryState !== "ready" || feishuApprovals.length === 0))}
                      className="bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold px-5 py-2 rounded-lg shadow transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                    >
                      {pubSaving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                      <span>{editingChannelId ? "保存更新" : "新建保存"}</span>
                    </button>
                  )}
                </div>
              </section>
            </div>
          )}


          {/* ── 5. 语言与区域 ── */}
          {activeTab === "language" && (
            <div className="space-y-6">
              <div>
                <h2 className="text-sm font-bold text-slate-800 flex items-center gap-1.5">
                  <span>🇨🇳 / 🇺🇸</span>
                  <span>语言与区域 (Language & Region)</span>
                </h2>
                <p className="text-[11px] text-slate-400 mt-1">
                  选择并设定中台大盘大盘的本地化语言语种。
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div
                  onClick={() => saveLanguage("zh")}
                  className={`border rounded-2xl p-5 flex items-center gap-4 cursor-pointer hover:shadow-md transition-all ${
                    systemLang === "zh" ? "border-blue-500 bg-blue-50/10 shadow-sm font-semibold text-blue-800" : "border-slate-200 bg-white text-slate-600"
                  }`}
                >
                  <span className="text-3xl select-none">🇨🇳</span>
                  <div>
                    <h4 className="text-xs font-bold">简体中文</h4>
                    <p className="text-[9px] text-slate-400 mt-0.5">中文系统界面</p>
                  </div>
                </div>

                <div
                  onClick={() => saveLanguage("en")}
                  className={`border rounded-2xl p-5 flex items-center gap-4 cursor-pointer hover:shadow-md transition-all ${
                    systemLang === "en" ? "border-blue-500 bg-blue-50/10 shadow-sm font-semibold text-blue-800" : "border-slate-200 bg-white text-slate-600"
                  }`}
                >
                  <span className="text-3xl select-none">🇺🇸</span>
                  <div>
                    <h4 className="text-xs font-bold">English</h4>
                    <p className="text-[9px] text-slate-400 mt-0.5">English System UI</p>
                  </div>
                </div>
              </div>
            </div>
          )}

        </div>
      </div>

      {/* ── 模态对话框: 添加/编辑 Provider (Modal Dialog) ── */}
      {showCredModal && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4">
          <div
            onClick={(e) => e.stopPropagation()}
            className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden flex flex-col max-h-[90vh] animate-in zoom-in-95 duration-200"
          >
            {/* Header */}
            <div className="px-5 py-4 border-b flex items-center justify-between shrink-0 bg-slate-50">
              <h3 className="font-bold text-slate-800 text-sm">
                {editingCredId ? "修改 API 凭证服务商" : "创建挂载 API 凭证服务商"}
              </h3>
              <button
                onClick={() => setShowCredModal(false)}
                className="text-slate-400 hover:text-slate-600 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Form Content */}
            <form onSubmit={handleCredSubmit} className="flex-1 overflow-y-auto p-6 space-y-4">
              {/* Preset Select */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1.5">Provider 类型</label>
                <div className="grid grid-cols-3 gap-2">
                  {(Object.keys(PROVIDER_PRESETS) as Array<keyof typeof PROVIDER_PRESETS>).map((key) => {
                    const active = credForm.provider === key;
                    return (
                      <button
                        key={key}
                        type="button"
                        onClick={() => {
                          const preset = PROVIDER_PRESETS[key];
                          const sType: "text" | "vision" | "image" = (key === "openai_image" || key === "custom_tts" || key === "chanjing" || key === "jogg") ? "image" : "text";
                          setCredForm(prev => ({
                            ...prev,
                            provider: key as APIProviderConfig["provider"],
                            base_url: preset.base_url,
                            model_name: preset.models[0] || "",
                            label: `${preset.label} / ${preset.models[0] || ""}`,
                            service_type: sType
                          }));
                          setModelList(preset.models || []);
                        }}
                        className={`px-3 py-2 border rounded-lg text-[10px] font-semibold text-center truncate transition cursor-pointer ${
                          active
                              ? "border-blue-600 bg-blue-50/20 text-blue-700 font-bold shadow-sm"
                              : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                        }`}
                      >
                        {PROVIDER_PRESETS[key].label}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Service Type Selection */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1.5">适用服务类型</label>
                <div className="flex gap-4">
                  {(["text", "vision", "image"] as const).map((type) => {
                    const active = credForm.service_type === type;
                    const labelMap = { text: "📚 文本大模型", vision: "👁️ 视觉理解", image: "🎨 创意绘图" };
                    return (
                      <label key={type} className="inline-flex items-center gap-1.5 text-xs text-slate-700 cursor-pointer">
                        <input
                          type="radio"
                          name="service_type"
                          checked={active}
                          onChange={() => setCredForm(prev => ({ ...prev, service_type: type }))}
                          className="w-3.5 h-3.5 text-blue-600 border-slate-350"
                        />
                        <span>{labelMap[type]}</span>
                      </label>
                    );
                  })}
                </div>
              </div>

              {/* Label */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">凭证别名 / 标签</label>
                <input
                  type="text"
                  placeholder="如: 高清生图主节点"
                  value={credForm.label}
                  onChange={(e) => setCredForm(prev => ({ ...prev, label: e.target.value }))}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs outline-none"
                  required
                />
              </div>

              {/* API Key */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">授权密钥 (Secret API Key)</label>
                <div className="relative">
                  <input
                    type={showApiKey ? "text" : "password"}
                    placeholder={credForm.provider === "ollama" ? "本地无需输入密钥" : "输入 sk-... 凭证密钥"}
                    value={credForm.api_key}
                    onChange={(e) => setCredForm(prev => ({ ...prev, api_key: e.target.value }))}
                    className="w-full pl-3 pr-10 py-2 border border-slate-200 rounded-lg text-xs outline-none font-mono"
                  />
                  <button
                    type="button"
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  >
                    {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {/* Base URL */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1 font-mono">API Base URL (Endpoint)</label>
                <input
                  type="text"
                  value={credForm.base_url}
                  onChange={(e) => setCredForm(prev => ({ ...prev, base_url: e.target.value }))}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs outline-none font-mono"
                />
              </div>

              {/* Model Name & Get models */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">模型代号 / 参数 (Model Name)</label>
                <div className="flex gap-2">
                  {modelList.length > 0 ? (
                    <select
                      value={credForm.model_name}
                      onChange={(e) => setCredForm(prev => ({ ...prev, model_name: e.target.value, label: `${PROVIDER_PRESETS[credForm.provider]?.label || credForm.provider} / ${e.target.value}` }))}
                      className="flex-1 px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white outline-none font-mono"
                    >
                      {modelList.map(m => (
                        <option key={m} value={m}>{m}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type="text"
                      placeholder="输入模型名称"
                      value={credForm.model_name}
                      onChange={(e) => setCredForm(prev => ({ ...prev, model_name: e.target.value, label: `${PROVIDER_PRESETS[credForm.provider]?.label || credForm.provider} / ${e.target.value}` }))}
                      className="flex-1 px-3 py-2 border border-slate-200 rounded-lg text-xs outline-none font-mono"
                    />
                  )}
                  <button
                    type="button"
                    onClick={fetchModels}
                    disabled={modelsFetching}
                    className="border border-slate-200 hover:bg-slate-50 text-slate-600 text-xs font-semibold px-4 py-2 rounded-lg shadow-sm transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                  >
                    {modelsFetching && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    <span>获取模型</span>
                  </button>
                </div>
              </div>

              <label className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={credForm.is_approved}
                  onChange={(event) => setCredForm((previous) => ({ ...previous, is_approved: event.target.checked }))}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-600"
                />
                <span>
                  <span className="block font-semibold">批准用于受控业务场景</span>
                  <span className="mt-0.5 block text-[10px] text-slate-500">只有同时已批准且已激活的服务可被 Workspace 人格仿真引用。</span>
                </span>
              </label>

              {/* Validation panel */}
              <div className="border-t border-slate-100 pt-4 flex items-center justify-between gap-3">
                <button
                  type="button"
                  onClick={validateConnection}
                  disabled={validateState === "checking"}
                  className="border border-slate-200 hover:bg-slate-50 text-slate-600 text-xs font-semibold px-4 py-2 rounded-lg shadow-sm transition disabled:opacity-50 cursor-pointer"
                >
                  {validateState === "checking" ? "通信握手测试中..." : "验证连接连通性"}
                </button>

                {validateState !== "idle" && (
                  <span
                    className={`text-[11px] font-semibold flex items-center gap-1 ${
                      validateState === "ok"
                        ? "text-emerald-600"
                        : validateState === "error"
                        ? "text-red-500"
                        : "text-slate-400 animate-pulse"
                    }`}
                  >
                    {validateState === "checking" && "正在向上游发送请求..."}
                    {validateState === "ok" && "✓ 测试通过，握手应答成功"}
                    {validateState === "error" && `✗ 连通失败: ${validateError}`}
                  </span>
                )}
              </div>
            </form>

            {/* Footer */}
            <div className="px-5 py-3 border-t bg-slate-50 flex items-center justify-end gap-2 shrink-0">
              <button
                type="button"
                onClick={() => setShowCredModal(false)}
                className="px-4 py-1.5 text-xs text-slate-500 hover:bg-slate-100 rounded-lg transition"
              >
                取消
              </button>
              <button
                type="button"
                onClick={handleCredSubmit}
                className="bg-blue-600 hover:bg-blue-700 text-white px-5 py-1.5 rounded-lg text-xs font-semibold shadow transition cursor-pointer"
              >
                保存凭证
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
