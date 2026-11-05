"use client";

/* eslint-disable react-hooks/set-state-in-effect */

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Children, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import useSWR from "swr";
import {
  ArrowLeft,
  BookOpen,
  ChevronDown,
  FileText,
  FolderOpen,
  Image as ImageIcon,
  Loader2,
  RefreshCw,
  Send,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  X,
  Copy,
  Check,
} from "lucide-react";

import { MarkdownMessage } from "@/components/markdown-message";
import { assetHasUsableFile, assetHasUsablePreview, assetThumbnailUrl, assetsApi, type AssetResponse, type AssetSliceResponse, type SourceMediaCandidate } from "@/lib/api/assets";
import { appsApi, type ScriptWriterBatchCreation, type ScriptWriterOption, type TopicStudioContextPreview } from "@/lib/api/apps";
import { creationsApi, type BrollPlanItem, type BrollSuggestionMatch, type CreationResponse } from "@/lib/api/creations";
import { getApiErrorMessage, toUserFacingErrorMessage } from "@/lib/api/http";
import {
  imageGenerationApi,
  pollImageJob,
  type ImageJobResponse,
  type ReferenceUploadInput,
  type TemplateOptionsResponse,
} from "@/lib/api/image-generation";
import { knowledgeApi } from "@/lib/api/knowledge";
import { damService, type DamMedia } from "@/lib/api/dam";
import { offersApi, type OfferResponse } from "@/lib/api/offers";
import { strategyUnitsApi, type StrategyUnitResponse } from "@/lib/api/strategy-units";
import { topicPlansApi, type TopicPlanResponse } from "@/lib/api/topic-plans";
import { contentTypeLabel, isScriptContentType } from "@/lib/content-labels";
import { useGeneralStore } from "@/lib/store";
import { NativeSelect } from "@/components/ui/native-select";
import { appendThinkingText, StreamThinkingPanel } from "./stream-thinking-panel";

type StudioMode = "script" | "article";
type ImageMode = "brief" | "poster";
type ImageAspectRatio = "9:16" | "1:1" | "16:9" | "4:3" | "3:4" | "4:5";
type PosterAspectRatio = "9:16" | "1:1" | "3:4" | "4:5";
type SuggestedReference = { asset: AssetResponse; reason: string; score: number };
type ImageInspirationChip = { label: string; text: string; icon: string };
type ImageReferenceChoice = { asset: AssetResponse; reason?: string; source: "selected" | "suggested" | "library" };

const PAGE_SIZE = 10;
const SCRIPT_BATCH_EMPTY_RESULT_MESSAGE = "当前脚本生成服务暂不可用，请稍后重试。";
const SCRIPT_BATCH_RESULT_TIMEOUT_MS = 180000;

const STUDIO_OPTION_I18N_ZH: Record<string, string> = {
  "zh-CN": "中文",
  zh: "中文",
  en: "英文",
  general: "背景资料",

  douyin: "抖音",
  xiaohongshu: "小红书",
  wechat_gzh: "公众号",
  wechat_video: "视频号",
  blog: "博客长文",
  tiktok: "TikTok短视频",
  youtube_shorts: "YouTube短视频",
  linkedin: "LinkedIn职场帖",
  substack: "Substack订阅长文",
  instagram_carousel: "Instagram图集",
  x_twitter: "X 短帖",
  reddit: "Reddit社区帖",
  discord: "Discord社群",
  video: "短视频",
  article: "长图文",
  text_post: "图文",
  product_demo: "产品展示",
  image_with_text: "图文海报",
  scenario_showcase: "场景展示",
  brand_poster: "品牌海报",
  material_texture: "材质纹理",
  case_showcase: "案例展示",

  friendly_storyteller: "故事邻家型",
  authority_expert: "权威专家型",
  business_educator: "商业讲师型",
  casual_friend: "亲切朋友型",
  direct_seller: "直接转化型",
  tech_founder: "科技创始人型",

  hook_body_cta: "钩子-正文-行动",
  pas: "痛点-放大-解决",
  before_after_bridge: "前后对比桥段",
  story_lesson_cta: "故事-启发-行动",

  seeding: "种草",
  reach_growth: "涨粉",
  conversion: "引导成交",
  knowledge_sharing: "知识分享",
  brand_awareness: "品牌传播",
  lead_generation: "获取线索",
  education: "教育科普",
  traffic_redirect: "引导访问",
  other: "其他目标",

  draft: "草稿",
  in_review: "待确认",
  published: "已发布",
  archived: "已归档",
  pending: "等待生成",
  queued: "排队中",
  running: "生成中",
  processing: "生成中",
  completed: "已完成",
  succeeded: "已完成",
  success: "已完成",
  done: "已完成",
  failed: "生成失败",
  error: "生成失败",
};

const LANGUAGE_OPTIONS = [
  { value: "zh-CN", label: "中文" },
  { value: "en", label: "英文" },
];

function hasChinese(value?: string | null) {
  return /[\u3400-\u9fff]/.test(value || "");
}

function getOptionLabel(option: ScriptWriterOption | string | null | undefined, fallback = "未命名选项") {
  const id = typeof option === "string" ? option : option?.id;
  const name = typeof option === "string" ? "" : option?.name || "";
  const mapped = id ? STUDIO_OPTION_I18N_ZH[id] : "";
  return mapped || (hasChinese(name) ? name.replace(/^[^\p{L}\p{N}\u3400-\u9fff]+/u, "").trim() : "") || fallback;
}

function getLanguageLabel(value: string) {
  return STUDIO_OPTION_I18N_ZH[value] || "中文";
}

function getCreationTypeLabel(value?: string | null) {
  if (isScriptContentType(value)) return "脚本";
  return contentTypeLabel(value) || STUDIO_OPTION_I18N_ZH[value || ""] || "内容";
}

function getTaskStatusLabel(value?: string | null) {
  return STUDIO_OPTION_I18N_ZH[value || ""] || "处理中";
}

function getPredictionStatusLabel(value?: string | null) {
  const status = String(value || "").toLowerCase();
  if (status === "completed" || status === "done" || status === "success" || status === "succeeded") return "预测已完成";
  if (status === "running" || status === "processing") return "预测运行中";
  if (status === "failed" || status === "error") return "预测失败";
  if (status === "not_started") return "预测未启动";
  return "预测排队中";
}

function getPredictionStatusTone(value?: string | null) {
  const status = String(value || "").toLowerCase();
  if (status === "completed" || status === "done" || status === "success" || status === "succeeded") return "text-emerald-700";
  if (status === "failed" || status === "error") return "text-red-600";
  if (status === "running" || status === "processing") return "text-blue-700";
  if (status === "not_started") return "text-slate-500";
  return "text-amber-700";
}

function localizeMixedLabel(value?: string | null) {
  if (!value) return "";
  const localized = Object.entries(STUDIO_OPTION_I18N_ZH).reduce(
    (text, [key, label]) => text.replace(new RegExp(`(^|[\\s·:：/|,，()（）-])${key}($|[\\s·:：/|,，()（）-])`, "g"), `$1${label}$2`),
    value
  );
  return localized.replace(/\bAI\b/g, "智能");
}

function cleanDisplayText(value: string, fallback = "视觉标签") {
  const localized = localizeMixedLabel(value).trim();
  if (!localized) return "";
  if (/[_A-Z]/.test(localized)) return fallback;
  return localized;
}

async function fileSha256Hex(file: File) {
  const buffer = await file.arrayBuffer();
  const digest = await crypto.subtle.digest("SHA-256", buffer);
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

function formatDate(value?: string) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

function getKeyPoints(plan: TopicPlanResponse) {
  const raw = plan.key_points_json;
  if (Array.isArray(raw)) return raw.map(String);
  if (raw && typeof raw === "object") return Object.values(raw).flat().map(String).slice(0, 6);
  return [];
}

function getCreationText(creation?: CreationResponse | null) {
  if (!creation) return "";
  // Section refine writes structured_content.sections, not content/script/body.
  // Prefer the joined section text so the canvas follows a refine instead of
  // staying on the pre-refine body.
  const sections = getCreationSections(creation);
  const sectionText = sections.map((section) => section.text).filter(Boolean).join("\n\n");
  if (sectionText) return sectionText;
  return creation.content || creation.script || creation.body || "";
}

function asRecord(payload: unknown): Record<string, unknown> | null {
  return payload && typeof payload === "object" ? (payload as Record<string, unknown>) : null;
}

function getPredictionRecord(creation: CreationResponse) {
  const direct = asRecord(creation.oransim_prediction);
  if (direct) return direct;
  const structured = asRecord(creation.structured_content);
  return asRecord(structured?.oransim_prediction);
}

function getStructuredContent(creation?: CreationResponse | null) {
  return asRecord(creation?.structured_content);
}

function getCreationSections(creation?: CreationResponse | null) {
  const structured = getStructuredContent(creation);
  const sections = asRecord(structured?.sections) || {};
  const order = Array.isArray(structured?.section_ids) ? structured.section_ids.map(String) : Object.keys(sections);
  return order
    .map((id) => {
      const section = asRecord(sections[id]) || {};
      return {
        id,
        text: typeof section.text === "string" ? section.text : "",
        visual_direction: typeof section.visual_direction === "string" ? section.visual_direction : "",
        image_hint: typeof section.image_hint === "string" ? section.image_hint : "",
        duration_seconds: typeof section.duration_seconds === "number" ? section.duration_seconds : null,
      };
    })
    .filter((section) => section.text || section.visual_direction || section.image_hint);
}

function getCreationBrollPlan(creation?: CreationResponse | null): BrollPlanItem[] {
  const plan = getStructuredContent(creation)?.broll_plan;
  return Array.isArray(plan) ? (plan as BrollPlanItem[]) : [];
}

function getSectionLabel(sectionId: string) {
  const labels: Record<string, string> = {
    hook: "开场钩子",
    body: "正文",
    cta: "行动引导",
    problem: "痛点",
    agitate: "放大痛点",
    solve: "解决方案",
    before: "转变前",
    after: "转变后",
    bridge: "桥接",
    story: "故事",
    lesson: "结论",
    broll_plan: "B-roll 分镜",
  };
  return labels[sectionId] || localizeMixedLabel(sectionId).replace(/_/g, " ");
}

function getBrollTypeLabel(value?: string | null) {
  if (value === "retention") return "留存镜头";
  if (value === "illustrative") return "说明镜头";
  return "辅助镜头";
}

function getBrollMatchedAssetName(match?: BrollSuggestionMatch) {
  const asset = asRecord(match?.matched_asset);
  return String(asset?.file_name || asset?.title || "");
}

function formatMetric(value: unknown) {
  if (typeof value !== "number") return "-";
  return Number.isInteger(value) ? String(value) : value.toFixed(4);
}

function getTags(value: unknown) {
  if (Array.isArray(value)) return value.map(String).filter(Boolean);
  const record = asRecord(value);
  if (!record) return [];
  return Object.values(record).flat().map(String).filter(Boolean);
}

function getStructuredStrings(value: unknown, limit = 4) {
  if (!value) return [];
  const items = Array.isArray(value) ? value : Object.values(asRecord(value) || {});
  return items
    .flat()
    .map((item) => {
      if (typeof item === "string") return item;
      const record = asRecord(item);
      if (!record) return "";
      return String(record.label || record.name || record.title || record.text || record.value || "");
    })
    .map((item) => localizeMixedLabel(item).replace(/\s+/g, " ").trim())
    .filter((item) => item && !/[_A-Z]/.test(item))
    .slice(0, limit);
}

function clipText(value: string, max = 34) {
  const normalized = value.replace(/\s+/g, " ").trim();
  return normalized.length > max ? `${normalized.slice(0, max)}...` : normalized;
}

function summarizeForContext(value?: string | null, fallback = "资料待补充", max = 20) {
  const normalized = localizeMixedLabel(value || "").replace(/\s+/g, "").trim();
  if (!normalized) return fallback;
  return normalized.length > max ? normalized.slice(0, max) : normalized;
}

function getOfferContextSummary(offer: OfferResponse | null) {
  if (!offer) return "未选择商品";
  return summarizeForContext(offer.positioning || offer.description || offer.name, "商品资料待补充");
}

function getStrategyContextSummary(strategy: StrategyUnitResponse | null) {
  if (!strategy) return "未选择创作方向";
  return summarizeForContext(
    [strategy.name, strategy.audience_segment, strategy.scenario].filter(Boolean).join(" "),
    "方向资料待补充"
  );
}

function getImageInspirationChips(
  offer: OfferResponse | null,
  strategy: StrategyUnitResponse | null,
  assets: AssetResponse[]
): ImageInspirationChip[] {
  const chips: ImageInspirationChip[] = [];
  const seen = new Set<string>();
  const add = (icon: string, label: string, text?: string | null) => {
    const normalized = localizeMixedLabel(text || "").replace(/\s+/g, " ").trim();
    if (!normalized || /[_A-Z]/.test(normalized)) return;
    const chipLabel = summarizeForContext(normalized, label, 12);
    const key = `${label}:${chipLabel}`;
    if (seen.has(key)) return;
    seen.add(key);
    chips.push({ icon, label: chipLabel, text: normalized });
  };

  add("商品", "商品", offer?.positioning || offer?.description || offer?.name);
  getStructuredStrings(offer?.core_selling_points_json, 2).forEach((item) => add("卖点", "卖点", item));
  getStructuredStrings(offer?.target_scenarios_json, 2).forEach((item) => add("场景", "场景", item));
  getStructuredStrings(offer?.proofs_json, 1).forEach((item) => add("背书", "背书", item));

  if (strategy) {
    add("方向", "方向", [strategy.name, strategy.audience_segment, strategy.scenario].filter(Boolean).join(" "));
    add("目标", "目标", strategy.marketing_objective);
    add("备注", "备注", strategy.notes);
  }

  assets
    .flatMap((asset) => getTags(asset.tags_json))
    .slice(0, 4)
    .forEach((tag) => add("标签", "标签", tag));

  return chips.slice(0, 4);
}

function getImageJobBrief(job: ImageJobResponse) {
  const params = asRecord(job.params);
  return String(job.brief || params?.brief || params?.selling_point || "生成配图");
}

function hasImageOutput(job: ImageJobResponse) {
  const status = String(job.status || "").toLowerCase();
  return Boolean(job.image_url && ["completed", "succeeded", "success", "done"].includes(status));
}

function isLongRunningRequestMessage(message: string) {
  return /处理时间较长|稍后刷新|排队|生成中/.test(message);
}

function toPosterAspectRatio(value: ImageAspectRatio): PosterAspectRatio {
  return value === "16:9" || value === "4:3" ? "9:16" : value;
}

function StateBox({
  title,
  detail,
  tone = "neutral",
}: {
  title: string;
  detail?: string;
  tone?: "neutral" | "error";
}) {
  return (
    <div
      className={`rounded-xl border border-dashed p-6 text-center text-sm ${
        tone === "error" ? "border-red-200 bg-red-50 text-red-700" : "border-slate-200 bg-white text-slate-500"
      }`}
    >
      <div className="font-semibold">{title}</div>
      {detail && <div className="mt-1 text-xs opacity-80">{detail}</div>}
    </div>
  );
}

function RatingButtons({
  value,
  onRate,
  disabled,
}: {
  value?: number | null;
  onRate: (rating: 1 | -1 | null) => void;
  disabled?: boolean;
}) {
  return (
    <div className="flex items-center gap-1">
      <button
        type="button"
        disabled={disabled}
        onClick={() => onRate(value === 1 ? null : 1)}
        className={`rounded-md p-1.5 transition-colors disabled:opacity-50 ${
          value === 1 ? "bg-emerald-50 text-emerald-600" : "text-slate-400 hover:bg-emerald-50 hover:text-emerald-600"
        }`}
        title="喜欢"
      >
        <ThumbsUp className="h-4 w-4" />
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={() => onRate(value === -1 ? null : -1)}
        className={`rounded-md p-1.5 transition-colors disabled:opacity-50 ${
          value === -1 ? "bg-red-50 text-red-500" : "text-slate-400 hover:bg-red-50 hover:text-red-500"
        }`}
        title="不喜欢"
      >
        <ThumbsDown className="h-4 w-4" />
      </button>
    </div>
  );
}

function StudioShell({
  title,
  description,
  icon,
  selectedOfferId,
  onOfferChange,
  offers,
  offersLoading,
  offersError,
  strategies,
  strategiesLoading,
  strategyUnitId,
  onStrategyChange,
  embedded = false,
  children,
}: {
  title: string;
  description: string;
  icon: ReactNode;
  selectedOfferId: string;
  onOfferChange: (id: string) => void;
  offers: OfferResponse[];
  offersLoading: boolean;
  offersError?: string;
  strategies: StrategyUnitResponse[];
  strategiesLoading: boolean;
  strategyUnitId: string;
  onStrategyChange: (id: string) => void;
  /** 由创作台等外层容器管理商品/方向选择时，只渲染内容区，跳过外壳与商品门禁。 */
  embedded?: boolean;
  children: ReactNode;
}) {
  if (embedded) {
    return <div className="space-y-4">{children}</div>;
  }
  return (
    <div className="mx-auto max-w-[1680px] space-y-4 px-0">
      <div className="rounded-[22px] border border-slate-200 bg-white px-5 py-3 shadow-sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <div className="mb-1 flex items-center gap-3">
            <Link href="/content" className="text-slate-400 transition-colors hover:text-slate-600">
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <h1 className="flex items-center gap-2 truncate text-2xl font-bold tracking-tight text-slate-900">
              {icon}
              <span>{title}</span>
            </h1>
          </div>
          <p className="ml-7 hidden text-sm leading-6 text-slate-500 xl:block">{description}</p>
        </div>
            <div className="grid min-w-0 grid-cols-1 gap-3 md:grid-cols-[auto_minmax(13rem,1fr)_auto_minmax(12rem,1fr)] md:items-center lg:w-[58%] xl:w-[620px]">
              <label className="grid min-w-0 grid-cols-[3rem_1fr] items-center gap-2 md:contents">
                <span className="shrink-0 whitespace-nowrap text-sm font-semibold text-slate-500">商品</span>
                <NativeSelect
                  value={selectedOfferId}
                  disabled={offersLoading || offers.length === 0}
                  onChange={(event) => onOfferChange(event.target.value)}
                  className="min-w-0 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50"
                >
                  <option value="" disabled hidden>选择商品</option>
                  {offers.map((offer) => (
                <option key={offer.id} value={offer.id}>
                  {localizeMixedLabel(offer.name)}
                </option>
                  ))}
                </NativeSelect>
              </label>
              <label className="grid min-w-0 grid-cols-[3rem_1fr] items-center gap-2 md:contents">
                <span className="shrink-0 whitespace-nowrap text-sm font-semibold text-slate-500">方向</span>
                <NativeSelect
                  value={strategyUnitId}
                  disabled={strategiesLoading || !selectedOfferId}
                  onChange={(event) => onStrategyChange(event.target.value)}
                  className="min-w-0 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50"
                >
              <option value="">不绑定创作方向</option>
              {strategies.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {localizeMixedLabel(unit.name)}
                </option>
              ))}
            </NativeSelect>
          </label>
        </div>
        </div>
      </div>

      {offersError ? (
        <StateBox title="商品列表读取失败" detail={offersError} tone="error" />
      ) : offersLoading ? (
        <StateBox title="正在加载当前工作空间商品" />
      ) : offers.length === 0 ? (
        <StateBox title="暂无可用商品" detail="请先在商品页面创建商品，工作室会围绕真实商品生成内容" />
      ) : (
        children
      )}
    </div>
  );
}

export function useStudioBase() {
  const searchParams = useSearchParams();
  const urlOfferId = searchParams.get("offer_id") || "";
  const urlStrategyUnitId = searchParams.get("strategy_unit_id") || "";
  const [selectedOfferId, setSelectedOfferId] = useState(urlOfferId);
  const [strategyUnitId, setStrategyUnitId] = useState(urlStrategyUnitId);

  const offersState = useSWR("studio-offers", () => offersApi.list({ page: 1, page_size: 100 }), { revalidateOnFocus: false, keepPreviousData: true });
  const offers = useMemo(() => offersState.data?.items ?? [], [offersState.data?.items]);

  useEffect(() => {
    if (!selectedOfferId && offers.length > 0) {
      const fromUrl = offers.find((offer) => offer.id === urlOfferId)?.id;
      setSelectedOfferId(fromUrl || offers[0].id);
    }
  }, [offers, selectedOfferId, urlOfferId]);

  const strategiesState = useSWR(
    selectedOfferId ? ["studio-strategy-units", selectedOfferId] : null,
    ([, offerId]) => strategyUnitsApi.list({ offer_id: offerId, page: 1, page_size: 100 }),
    { revalidateOnFocus: false, keepPreviousData: true }
  );
  const strategies = useMemo(() => strategiesState.data?.items ?? [], [strategiesState.data?.items]);

  useEffect(() => {
    if (!urlStrategyUnitId || strategyUnitId) return;
    if (strategies.some((unit) => unit.id === urlStrategyUnitId)) {
      setStrategyUnitId(urlStrategyUnitId);
    }
  }, [strategies, strategyUnitId, urlStrategyUnitId]);

  useEffect(() => {
    if (strategyUnitId && strategies.length > 0 && !strategies.some((unit) => unit.id === strategyUnitId)) {
      setStrategyUnitId("");
    }
  }, [strategies, strategyUnitId]);

  const selectedOffer = useMemo(
    () => offers.find((offer) => offer.id === selectedOfferId) || null,
    [offers, selectedOfferId]
  );
  const selectedStrategy = useMemo(
    () => strategies.find((unit) => unit.id === strategyUnitId) || null,
    [strategies, strategyUnitId]
  );

  const changeOffer = (id: string) => {
    setSelectedOfferId(id);
    setStrategyUnitId("");
  };

  return {
    offers,
    offersLoading: offersState.isLoading,
    offersError: offersState.error ? getApiErrorMessage(offersState.error) : undefined,
    selectedOffer,
    selectedOfferId,
    changeOffer,
    strategies,
    strategiesLoading: strategiesState.isLoading,
    selectedStrategy,
    strategyUnitId,
    setStrategyUnitId,
  };
}

export type StudioBase = ReturnType<typeof useStudioBase>;

function countStructuredItems(value: unknown) {
  if (Array.isArray(value)) return value.length;
  const record = asRecord(value);
  if (!record) return 0;
  return Object.values(record).flat().filter(Boolean).length;
}

export function getOfferCompleteness(offer: OfferResponse | null) {
  if (!offer) return 0;
  const checks = [
    offer.name,
    offer.description,
    offer.positioning,
    countStructuredItems(offer.target_audience_json),
    countStructuredItems(offer.target_scenarios_json),
    countStructuredItems(offer.core_selling_points_json),
    countStructuredItems(offer.objections_json),
    countStructuredItems(offer.proofs_json),
    offer.primary_objective,
  ];
  const filled = checks.filter(Boolean).length;
  return Math.round((filled / checks.length) * 100);
}

function StudioCard({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-[22px] border border-slate-200 bg-white p-5 shadow-sm transition-all duration-200 ${className}`}>
      {children}
    </section>
  );
}

function markdownToInlineHtml(markdown: string): string {
  const escaped = markdown
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
  const inline = (text: string) =>
    text
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*([^*\n]+)\*(?![*])/g, "$1<em>$2</em>")
      .replace(/`([^`]+)`/g, '<code style="background:#f1f5f9;padding:0 4px;border-radius:3px">$1</code>');
  const blocks: string[] = [];
  let list: string[] = [];
  let listKind: "ul" | "ol" | null = null;
  const flushList = () => {
    if (listKind && list.length) {
      blocks.push(`<${listKind} style="padding-left:20px;margin:8px 0">${list.join("")}</${listKind}>`);
    }
    list = [];
    listKind = null;
  };
  for (const raw of escaped.split("\n")) {
    const line = raw.trim();
    const unordered = line.match(/^[-*]\s+(.*)$/);
    const ordered = line.match(/^\d+\.\s+(.*)$/);
    if (unordered || ordered) {
      const kind = unordered ? "ul" : "ol";
      if (listKind && listKind !== kind) flushList();
      listKind = kind;
      list.push(`<li>${inline((unordered ?? ordered)![1])}</li>`);
      continue;
    }
    flushList();
    if (!line) continue;
    const heading = line.match(/^(#{1,3})\s+(.*)$/);
    if (heading) {
      const size = heading[1].length === 1 ? "20px" : heading[1].length === 2 ? "17px" : "15px";
      blocks.push(`<h${heading[1].length} style="font-size:${size};font-weight:700;margin:14px 0 6px">${inline(heading[2])}</h${heading[1].length}>`);
      continue;
    }
    blocks.push(`<p style="margin:8px 0;line-height:1.7">${inline(line)}</p>`);
  }
  flushList();
  return `<div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#1e293b;font-size:15px">${blocks.join("")}</div>`;
}

async function copyRichText(markdown: string): Promise<boolean> {
  const html = markdownToInlineHtml(markdown);
  if (typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
    await navigator.clipboard.write([
      new ClipboardItem({
        "text/html": new Blob([html], { type: "text/html" }),
        "text/plain": new Blob([markdown], { type: "text/plain" }),
      }),
    ]);
    return true;
  }
  await navigator.clipboard.writeText(markdown);
  return false;
}

function CopyResultButtons({ text }: { text: string }) {
  const [copied, setCopied] = useState<"" | "rich" | "markdown">("");
  const copy = async (mode: "rich" | "markdown") => {
    if (mode === "rich") {
      await copyRichText(text);
    } else {
      await navigator.clipboard.writeText(text);
    }
    setCopied(mode);
    window.setTimeout(() => setCopied(""), 1500);
  };
  return (
    <>
      <button
        type="button"
        onClick={() => void copy("rich")}
        className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition-colors hover:bg-slate-50"
      >
        {copied === "rich" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
        {copied === "rich" ? "已复制富文本" : "复制富文本"}
      </button>
      <button
        type="button"
        onClick={() => void copy("markdown")}
        className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition-colors hover:bg-slate-50"
      >
        {copied === "markdown" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
        {copied === "markdown" ? "已复制 Markdown" : "复制 Markdown"}
      </button>
    </>
  );
}

function StudioWorkspaceGrid({ children, single = false }: { children: ReactNode; single?: boolean }) {
  if (single) {
    return <div className="space-y-5">{children}</div>;
  }
  return <div className="grid grid-cols-1 gap-6 lg:grid-cols-[300px_minmax(0,1fr)] 2xl:grid-cols-[340px_minmax(0,1fr)]">{children}</div>;
}

function StudioLeftRail({ children }: { children: ReactNode }) {
  return <div className="order-2 space-y-4 lg:order-1">{children}</div>;
}

function StudioMainColumn({ children }: { children: ReactNode }) {
  return <div className="order-1 min-w-0 space-y-5 lg:order-2">{children}</div>;
}

function HotspotStrip({
  label,
  hint,
  value,
  onChange,
  url,
  onUrlChange,
  onExtract,
  extracting = false,
  alwaysOpen = false,
  importActions,
  onExtractDetected,
}: {
  label: string;
  hint: string;
  value: string;
  onChange: (value: string) => void;
  url: string;
  onUrlChange: (value: string) => void;
  onExtract: () => void;
  extracting?: boolean;
  /** 常驻展开：选题等需要频繁补充背景的场景不再折叠。 */
  alwaysOpen?: boolean;
  /** 额外的导入入口（知识库 / 素材中台），由调用方提供以避免此处耦合数据源。 */
  importActions?: ReactNode;
  /** 从正文里检测到的链接中解析出文本并追加到正文。 */
  onExtractDetected?: (urls: string[]) => Promise<void> | void;
}) {
  const [openState, setOpen] = useState(Boolean(value || url));
  const open = alwaysOpen || openState;
  const [detecting, setDetecting] = useState(false);
  const detectedUrls = Array.from(new Set((value.match(/https?:\/\/[^\s)\]<>"']+/g) ?? []).map((item) => item.replace(/[.,;]+$/, "")))).slice(0, 3);
  return (
    <div className="rounded-[22px] border border-slate-200 bg-slate-50/70">
      {alwaysOpen ? (
        <div className="flex w-full items-center justify-between gap-3 px-4 py-4 text-left">
          <span className="flex min-w-0 flex-wrap items-center gap-2 text-sm font-bold text-slate-800">
            <Sparkles className="h-4 w-4 shrink-0 text-blue-600" />
            <span>{label}</span>
            <span className="text-xs font-semibold text-slate-400">{hint}</span>
          </span>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setOpen((current) => !current)}
          className="flex w-full items-center justify-between gap-3 px-4 py-4 text-left"
        >
          <span className="flex min-w-0 flex-wrap items-center gap-2 text-sm font-bold text-slate-800">
            <Sparkles className="h-4 w-4 shrink-0 text-blue-600" />
            <span>{label}</span>
            <span className="text-xs font-semibold text-slate-400">{hint}</span>
          </span>
          <ChevronDown className={`h-5 w-5 shrink-0 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`} />
        </button>
      )}
      {open && (
        <div className="space-y-3 border-t border-slate-200 px-4 pb-4 pt-3">
          <textarea
            rows={value ? 4 : 2}
            value={value}
            onChange={(event) => onChange(event.target.value)}
            placeholder="可粘贴热点、竞品内容、行业背景；留空时系统直接使用商品与策略资料。"
            className="min-h-[72px] w-full resize-none rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm leading-relaxed text-slate-700 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
          />
          <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-2">
            <input
              value={url}
              onChange={(event) => onUrlChange(event.target.value)}
              placeholder="粘贴热点或参考链接，点击解析后自动填入上方内容"
              className="min-w-0 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
            />
            <button
              type="button"
              disabled={!url.trim() || extracting}
              onClick={onExtract}
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50"
            >
              {extracting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
              解析内容
            </button>
          </div>
          {onExtractDetected && detectedUrls.length > 0 ? (
            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-xs text-blue-700">
              <span>检测到 {detectedUrls.length} 个链接</span>
              <button
                type="button"
                disabled={detecting}
                onClick={() => {
                  setDetecting(true);
                  Promise.resolve(onExtractDetected(detectedUrls)).finally(() => setDetecting(false));
                }}
                className="inline-flex items-center gap-1 rounded-lg bg-white px-2 py-1 font-semibold text-blue-700 hover:bg-blue-100 disabled:opacity-50"
              >
                {detecting ? <Loader2 className="h-3 w-3 animate-spin" /> : null}
                解析并加入上下文
              </button>
            </div>
          ) : null}
          {importActions ? <div className="flex flex-wrap items-center gap-2">{importActions}</div> : null}
        </div>
      )}
    </div>
  );
}


function LayoutImagePicker({
  offerId,
  workspaceId,
  selected,
  onChange,
}: {
  offerId: string;
  workspaceId: string;
  selected: Array<{ id: string; title: string }>;
  onChange: (images: Array<{ id: string; title: string }>) => void;
}) {
  const [open, setOpen] = useState(false);
  const offerImages = useSWR(
    open && offerId ? ["layout-offer-images", offerId] : null,
    () => assetsApi.search({ scope_type: "offer", scope_id: offerId, asset_type: "image", page: 1, page_size: 24 }),
  );
  const add = (id: string, title: string) => {
    onChange(selected.some((item) => item.id === id) ? selected : [...selected, { id, title }].slice(0, 6));
    setOpen(false);
  };
  return (
    <section className="space-y-2">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-bold text-slate-800">配图</h2>
        <div className="flex items-center gap-2">
          <button type="button" onClick={() => setOpen(true)} disabled={!offerId} className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-600 hover:border-blue-300 disabled:opacity-50">
            <ImageIcon className="h-3.5 w-3.5" />
            从商品素材选
          </button>
          <DamLibraryBrowser
            workspaceId={workspaceId}
            onPick={async (media) => {
              const referenced = await assetsApi.referenceMedia(media.id);
              add(referenced.id, media.title || media.original_filename);
            }}
          />
        </div>
      </div>
      {selected.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          {selected.map((image, index) => (
            <span key={image.id} className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-600">
              图{index + 1} {image.title}
              <button type="button" aria-label={`移除配图 ${image.title}`} onClick={() => onChange(selected.filter((item) => item.id !== image.id))} className="text-slate-400 hover:text-red-500">
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      ) : (
        <p className="text-xs text-slate-400">选中的图片会随正文生成，并按内容安排位置。</p>
      )}
      {open ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="flex max-h-[70vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <h3 className="text-base font-bold text-slate-900">商品图片素材</h3>
              <button type="button" aria-label="关闭商品图片" onClick={() => setOpen(false)} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"><X className="h-4 w-4" /></button>
            </div>
            <div className="min-h-0 flex-1 space-y-2 overflow-auto px-5 py-4">
              {offerImages.isLoading ? <StateBox title="正在读取商品图片" /> : null}
              {(offerImages.data?.items ?? []).length === 0 && !offerImages.isLoading ? <StateBox title="当前商品暂无图片素材" /> : null}
              {(offerImages.data?.items ?? []).map((asset) => (
                <button key={asset.id} type="button" onClick={() => add(asset.id, asset.title || asset.file_name || "未命名图片")} className="flex w-full items-center justify-between rounded-xl border border-slate-200 px-3 py-2 text-left text-sm hover:bg-slate-50">
                  <span className="truncate">{asset.title || asset.file_name || "未命名图片"}</span>
                  <span className="text-xs text-blue-600">加入</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}

function StudioResultCanvas({
  title,
  emptyTitle,
  emptyDetail,
  children,
  actions,
  className = "",
}: {
  title: string;
  emptyTitle: string;
  emptyDetail: string;
  children?: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  const hasContent = Children.toArray(children).length > 0;
  return (
    <section className={`flex min-h-[280px] flex-col rounded-[22px] border border-dashed border-slate-300 bg-white p-5 shadow-sm ${className}`}>
      <div className="mb-4 flex items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <h2 className="text-sm font-bold text-slate-800">{title}</h2>
        {actions}
      </div>
      {hasContent ? (
        children
      ) : (
        <div className="flex min-h-[190px] flex-1 flex-col items-center justify-center text-center">
          <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full border border-slate-100 bg-slate-50 text-slate-300 shadow-sm">
            <FileText className="h-6 w-6" />
          </div>
          <h3 className="text-base font-bold text-slate-900">{emptyTitle}</h3>
          <p className="mt-2 max-w-xl text-sm font-medium leading-relaxed text-slate-400">{emptyDetail}</p>
        </div>
      )}
    </section>
  );
}

export function StrategyContextCard({
  offer,
  strategy,
  preview,
  compact = false,
}: {
  offer: OfferResponse | null;
  strategy: StrategyUnitResponse | null;
  preview?: TopicStudioContextPreview;
  compact?: boolean;
}) {
  const completeness = getOfferCompleteness(offer);
  const knowledgeCount = preview ? `${preview.knowledge_count} 条` : "读取中";
  const assetCount = preview ? `${preview.asset_count} 个` : "读取中";
  const offerSummary = getOfferContextSummary(offer);
  const strategySummary = getStrategyContextSummary(strategy);
  if (compact) {
    return (
      <StudioCard className="space-y-2.5 p-3">
        <div className="flex items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2">
            <Sparkles className="h-4 w-4 shrink-0 text-blue-600" />
            <div className="min-w-0">
              <h2 className="text-sm font-bold text-slate-800">创作上下文</h2>
              <p className="truncate text-[11px] font-semibold text-slate-500" title={localizeMixedLabel(offer?.name) || undefined}>{localizeMixedLabel(offer?.name) || "未知商品"}</p>
            </div>
          </div>
          <div className="shrink-0 rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-bold text-blue-700">{completeness}%</div>
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
          <div className="h-full rounded-full bg-blue-600" style={{ width: `${completeness}%` }} />
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
            <div className="text-[10px] font-semibold text-slate-400">知识沉淀</div>
            <div className="mt-0.5 font-bold text-slate-800">{knowledgeCount}</div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
            <div className="text-[10px] font-semibold text-slate-400">绑定素材</div>
            <div className="mt-0.5 font-bold text-slate-800">{assetCount}</div>
          </div>
        </div>
        <div className="flex items-center justify-between gap-3 rounded-lg border border-dashed border-slate-200 bg-slate-50/80 px-3 py-2">
          <span className="shrink-0 text-[11px] font-semibold text-slate-400">商品摘要</span>
          <span className="truncate text-xs font-bold text-slate-700" title={offerSummary}>{offerSummary}</span>
        </div>
        <div className="flex items-center justify-between gap-3 rounded-lg border border-dashed border-slate-200 bg-slate-50/80 px-3 py-2">
          <span className="shrink-0 text-[11px] font-semibold text-slate-400">方向摘要</span>
          <span className="truncate text-xs font-bold text-slate-700" title={strategySummary}>{strategySummary}</span>
        </div>
      </StudioCard>
    );
  }

  return (
    <StudioCard className="sticky top-4 space-y-4 p-5">
      <div className="flex items-center gap-2 border-b border-slate-100 pb-4">
        <Sparkles className="h-4 w-4 text-blue-600" />
        <h2 className="text-base font-bold text-slate-800">创作上下文</h2>
      </div>
      <div>
        <div className="text-sm font-semibold text-slate-400">目标商品：</div>
        <div className="mt-1 line-clamp-2 text-base font-bold text-slate-900" title={localizeMixedLabel(offer?.name) || undefined}>{localizeMixedLabel(offer?.name) || "未知商品"}</div>
        <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
          <div className="text-[11px] font-semibold text-slate-400">商品摘要</div>
          <div className="mt-1 text-sm font-bold text-slate-700">{offerSummary}</div>
        </div>
      </div>
      <div className="space-y-2">
        <div className="flex items-center justify-between text-sm">
          <span className="font-semibold text-slate-400">商品完整度：</span>
          <span className="font-bold text-slate-700">{completeness}%</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-slate-100">
          <div className="h-full rounded-full bg-blue-600" style={{ width: `${completeness}%` }} />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 border-y border-slate-100 py-4">
        <div>
          <div className="text-sm font-semibold text-slate-400">知识沉淀</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{knowledgeCount}</div>
        </div>
        <div>
          <div className="text-sm font-semibold text-slate-400">绑定素材</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{assetCount}</div>
        </div>
      </div>

      <div className="rounded-xl border border-blue-100 bg-blue-50/50 p-4">
        {strategy ? (
          <>
            <div className="text-xs font-bold text-blue-600">已选创作方向</div>
            <div className="mt-2 line-clamp-2 text-sm font-bold text-slate-800" title={localizeMixedLabel(strategy.name)}>{localizeMixedLabel(strategy.name)}</div>
            <p className="mt-2 text-xs font-semibold text-slate-600">方向摘要：{strategySummary}</p>
            {strategy.audience_segment && <p className="mt-2 line-clamp-2 text-xs font-semibold text-slate-500" title={strategy.audience_segment}>受众：{strategy.audience_segment}</p>}
            {strategy.scenario && <p className="mt-1 line-clamp-2 text-xs font-semibold text-slate-500" title={strategy.scenario}>场景：{strategy.scenario}</p>}
          </>
        ) : (
          <>
            <div className="text-xs font-bold text-blue-600">方向摘要</div>
            <div className="mt-2 text-sm font-bold text-slate-700">{strategySummary}</div>
          </>
        )}
      </div>
      <div className="flex items-center gap-2 border-t border-slate-100 pt-4 text-sm font-bold text-emerald-600">
        <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
        {preview?.is_ready === false ? "建议补充背景资料后再生成" : "背景资料已对齐"}
      </div>
    </StudioCard>
  );
}

function StudioParameterBar({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 md:grid-cols-2 xl:grid-cols-4 ${className}`}>
      {children}
    </div>
  );
}

function ParameterField({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block min-w-0 space-y-1.5">
      <span className="block text-[11px] font-bold text-slate-500">{label}</span>
      {children}
    </label>
  );
}

const parameterControlClass =
  "w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 outline-none transition-colors focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50";

export function TopicContextPreviewCard({
  preview,
  loading,
  error,
}: {
  preview?: TopicStudioContextPreview;
  loading?: boolean;
  error?: unknown;
}) {
  if (error) return <StateBox title="上下文预览读取失败" detail={getApiErrorMessage(error)} tone="error" />;
  if (loading) return <StateBox title="正在读取工作室上下文" />;
  if (!preview) return null;
  const items = [
    ["知识", preview.knowledge_count],
    ["绑定素材", preview.asset_count],
    ["方向知识", preview.linked_knowledge_count],
    ["方向素材", preview.linked_asset_count],
  ] as const;
  const layerStatus = {
    injected: "已注入",
    resolved: "已解析",
    available: "可用",
    absent: "未配置",
    not_applicable: "当前环节不适用",
  } as const;
  return (
    <StudioCard className="space-y-2.5 p-3">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-xs font-bold text-slate-700">知识沉淀</h2>
        <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${preview.is_ready ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
          {preview.is_ready ? "可生成" : "建议补上下文"}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
        {items.map(([label, value]) => (
          <div key={label} className="flex items-center justify-between gap-2 border-b border-slate-100 py-1 last:border-b-0">
            <span className="text-slate-400">{label}</span>
            <span className="font-bold text-slate-800">{value}</span>
          </div>
        ))}
      </div>
      <div className="space-y-1 border-t border-slate-100 pt-2 text-xs">
        {[
          ["品牌语气", preview.brandkit],
          ["偏好记忆", preview.memory],
        ].map(([label, layer]) => (
          <div key={String(label)} className="flex items-center justify-between gap-3">
            <span className="text-slate-400">{String(label)}</span>
            <span className="font-semibold text-slate-700">
              {layerStatus[(layer as typeof preview.brandkit).status]} · {(layer as typeof preview.brandkit).count}
            </span>
          </div>
        ))}
      </div>
      {preview.unit_name && <p className="truncate text-xs text-slate-500" title={localizeMixedLabel(preview.unit_name)}>当前方向：{localizeMixedLabel(preview.unit_name)}</p>}
    </StudioCard>
  );
}

export function TopicStudioRealPage({
  embedded = false,
  providedBase,
  onUseTopic,
  hideContextRail = false,
}: {
  embedded?: boolean;
  providedBase?: StudioBase;
  onUseTopic?: (plan: TopicPlanResponse, target: "article" | "script") => void;
  /** 上下文摘要已由外层（创作台步骤条）展示时，隐藏左侧上下文栏，把宽度让给主工作区。 */
  hideContextRail?: boolean;
} = {}) {
  const fallbackBase = useStudioBase();
  const base = providedBase ?? fallbackBase;
  const [instruction, setInstruction] = useState("");
  const [externalText, setExternalText] = useState("");
  const [externalUrl, setExternalUrl] = useState("");
  const [channel, setChannel] = useState("");
  const [language, setLanguage] = useState("zh-CN");
  const [count, setCount] = useState(5);
  const [generated, setGenerated] = useState<TopicPlanResponse[]>([]);
  const [thinking, setThinking] = useState("");
  const [thinkingOpen, setThinkingOpen] = useState(false);
  const [thinkingDone, setThinkingDone] = useState(false);
  const [hotspot, setHotspot] = useState<TopicPlanResponse["hotspot"] | null>(null);
  const [generateError, setGenerateError] = useState("");
  const [generating, setGenerating] = useState(false);
  const [historyPage, setHistoryPage] = useState(1);
  const [busyId, setBusyId] = useState("");
  // 背景输入支持从知识库 / 素材中台导入：只把选中项的文本拼进 extra_context，
  // 不新增后端字段，也不改变生成接口契约。
  const [importTarget, setImportTarget] = useState<"" | "knowledge" | "dam">("");
  const [importQuery, setImportQuery] = useState("");
  const [importPicked, setImportPicked] = useState<string[]>([]);
  const knowledgeOptions = useSWR(
    base.selectedOfferId && importTarget === "knowledge"
      ? ["topic-import-knowledge", base.selectedOfferId, importQuery]
      : null,
    ([, offerId]) =>
      knowledgeApi.list({ scope_type: "offer", scope_id: offerId as string, q: importQuery.trim() || null, page: 1, page_size: 50 }),
  );
  const damOptions = useSWR(
    importTarget === "dam" ? ["topic-import-dam"] : null,
    () => assetsApi.listSourceMedia({ page: 1, page_size: 50 }),
  );
  const toggleImportPick = (id: string) =>
    setImportPicked((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  const applyImport = () => {
    let appended = "";
    if (importTarget === "knowledge") {
      appended = (knowledgeOptions.data?.items ?? [])
        .filter((item) => importPicked.includes(item.id))
        .map((item) => `【知识库】${item.title}\n${(item.content_raw || "").trim()}`)
        .join("\n\n");
    } else if (importTarget === "dam") {
      appended = (damOptions.data?.data ?? [])
        .filter((item) => importPicked.includes(item.id))
        .map((item) => {
          const tags = [...(item.tags?.map((tag) => tag.value) ?? []), ...(item.custom_tags ?? [])].join("、");
          return `【素材】${item.title || item.original_filename}（${item.file_type}）${tags ? `\n标签：${tags}` : ""}`;
        })
        .join("\n\n");
    }
    if (appended) setExternalText((prev) => [prev.trim(), appended].filter(Boolean).join("\n\n"));
    setImportPicked([]);
    setImportTarget("");
  };
  const contextPreview = useSWR(
    base.selectedOfferId ? ["topic-context-preview", base.selectedOfferId, base.strategyUnitId] : null,
    ([, offerId, strategyUnitId]) =>
      appsApi.topicContextPreview({
        offer_id: offerId,
        strategy_unit_id: strategyUnitId || null,
        surface: "topic",
      })
  );
  const topicPlatformOptions = useSWR(["topic-platform-options", language], () =>
    appsApi.listScriptPlatforms(language.startsWith("en") ? "en" : "zh")
  );
  const topicPlatforms = useMemo(() => topicPlatformOptions.data ?? [], [topicPlatformOptions.data]);
  const topicPlatformsUnavailable = Boolean(
    topicPlatformOptions.error || (topicPlatformOptions.data && !topicPlatformOptions.data.length)
  );
  const channelLabel = useMemo(() => {
    if (!channel) return "不限渠道";
    const platform = topicPlatforms.find((item) => item.id === channel);
    return getOptionLabel(platform ?? channel, "指定渠道");
  }, [channel, topicPlatforms]);
  const topicInstructionPlaceholder = useMemo(() => {
    const context = base.selectedOffer?.name?.trim() || "";
    const parts = [
      context ? `围绕“${context}”` : "结合当前商品资料",
      `面向${channelLabel}`,
      `输出${getLanguageLabel(language)}选题`,
      externalText.trim() || externalUrl.trim() ? "并纳入已补充的近期背景" : "可补充切入角度、受众场景或近期背景",
    ];
    return parts.join("，");
  }, [base.selectedOffer, channelLabel, externalText, externalUrl, language]);

  const history = useSWR(
    base.selectedOfferId ? ["topic-history", base.selectedOfferId, base.strategyUnitId, historyPage] : null,
    ([, offerId, strategyId, page]) =>
      topicPlansApi.list({
        offer_id: offerId,
        strategy_unit_id: strategyId || undefined,
        page,
        page_size: PAGE_SIZE,
      })
  );
  const generatedIds = new Set(generated.map((plan) => plan.id));
  const canonicalHistoryItems = (history.data?.items ?? []).filter((plan) => !generatedIds.has(plan.id));

  useEffect(() => {
    setGenerated([]);
    setThinking("");
    setThinkingOpen(false);
    setThinkingDone(false);
    setHotspot(null);
    setGenerateError("");
    setHistoryPage(1);
  }, [base.selectedOfferId, base.strategyUnitId]);



  const extractHotspotUrl = async () => {
    if (!externalUrl.trim()) return;
    setBusyId("extract-hotspot");
    setGenerateError("");
    try {
      const result = await offersApi.extractText({ url: externalUrl.trim() });
      setExternalText(result.text.slice(0, 8000));
    } catch (error) {
      setGenerateError(getApiErrorMessage(error, "热点 URL 提取失败"));
    } finally {
      setBusyId("");
    }
  };

  const extractDetectedHotspotUrls = async (urls: string[]) => {
    setBusyId("extract-hotspot");
    setGenerateError("");
    const parts: string[] = [];
    const failures: string[] = [];
    for (const target of urls) {
      try {
        const result = await offersApi.extractText({ url: target });
        if (result.text.trim()) parts.push(`【链接】${target}\n${result.text.trim()}`);
      } catch {
        failures.push(target);
      }
    }
    if (parts.length) setExternalText((prev) => [prev.trim(), ...parts].filter(Boolean).join("\n\n").slice(0, 8000));
    if (failures.length) setGenerateError(`以下链接解析失败：${failures.join("、")}。飞书等需要登录的文档请改为粘贴正文`);
    setBusyId("");
  };

  const suggestInstruction = async () => {
    if (!base.selectedOfferId) return;
    setBusyId("suggest-topic");
    setGenerateError("");
    try {
      const result = await appsApi.suggestScriptTopic({
        offer_id: base.selectedOfferId,
        strategy_unit_id: base.strategyUnitId || null,
        goal: "reach_growth",
        language,
        channel: channel || null,
        external_context_text: externalText.trim() || null,
        external_context_url: externalUrl.trim() || null,
      });
      setInstruction(result.topic);
    } catch (error) {
      setGenerateError(getApiErrorMessage(error, "推荐选题失败"));
    } finally {
      setBusyId("");
    }
  };

  const generate = async () => {
    if (!base.selectedOfferId) return;
    setGenerating(true);
    setGenerateError("");
    setGenerated([]);
    setThinking("");
    setThinkingOpen(true);
    setThinkingDone(false);
    const controller = new AbortController();

    try {
      await appsApi.streamTopicStudio(
        {
          offer_id: base.selectedOfferId,
          strategy_unit_id: base.strategyUnitId || null,
          count,
          channel: channel || null,
          language,
          instruction: instruction || null,
          external_context_text: externalText || null,
          external_context_url: externalUrl || null,
        },
        (event, payload) => {
          if (event === "thinking" && typeof payload === "string") {
            setThinking((prev) => appendThinkingText(prev, payload));
            setThinkingOpen(true);
          }
          const record = asRecord(payload);
          if (event === "hotspot" && record) setHotspot(record as TopicPlanResponse["hotspot"]);
          if (event === "plan") {
            setGenerated((prev) => [payload as TopicPlanResponse, ...prev]);
            setThinking("");
            setThinkingDone(true);
            setThinkingOpen(false);
          }
          if (event === "done") {
            setThinking("");
            setThinkingDone(true);
            setThinkingOpen(false);
          }
          if (event === "error") {
            setGenerateError(toUserFacingErrorMessage(record?.message, "选题生成失败"));
            setThinking("");
            setThinkingDone(true);
            setThinkingOpen(false);
          }
        },
        controller.signal
      );
      await history.mutate();
    } catch (error) {
      setGenerateError(getApiErrorMessage(error));
      setThinking("");
      setThinkingDone(true);
      setThinkingOpen(false);
    } finally {
      setGenerating(false);
    }
  };

  const rate = async (id: string, rating: 1 | -1 | null) => {
    setBusyId(id);
    try {
      const updated = await topicPlansApi.rate(id, { rating: rating ?? 0 });
      setGenerated((prev) => prev.map((plan) => (plan.id === id ? updated : plan)));
      await history.mutate();
    } catch (error) {
      setGenerateError(getApiErrorMessage(error));
    } finally {
      setBusyId("");
    }
  };

  const remove = async (id: string) => {
    setBusyId(id);
    setGenerateError("");
    try {
      await topicPlansApi.delete(id);
      setGenerated((prev) => prev.filter((plan) => plan.id !== id));
      await history.mutate();
    } catch (error) {
      setGenerateError(getApiErrorMessage(error, "删除选题失败"));
    } finally {
      setBusyId("");
    }
  };

  return (
    <StudioShell
      title="选题策略工作室"
      description="基于商品资料和热点信息，生成面向多个渠道的内容选题"
      icon={<Sparkles className="h-6 w-6 text-blue-600" />}
      selectedOfferId={base.selectedOfferId}
      onOfferChange={base.changeOffer}
      offers={base.offers}
      offersLoading={base.offersLoading}
      offersError={base.offersError}
      strategies={base.strategies}
      strategiesLoading={base.strategiesLoading}
      strategyUnitId={base.strategyUnitId}
      onStrategyChange={base.setStrategyUnitId}
      embedded={embedded}
    >
      <StudioWorkspaceGrid single={hideContextRail}>
        {hideContextRail ? null : (
          <StudioLeftRail>
            <StrategyContextCard offer={base.selectedOffer} strategy={base.selectedStrategy} preview={contextPreview.data} compact />
            <TopicContextPreviewCard preview={contextPreview.data} loading={contextPreview.isLoading} error={contextPreview.error} />
          </StudioLeftRail>
        )}
        <StudioMainColumn>
          <div className="space-y-4">
            <div className="space-y-4">
              <StudioCard className="space-y-3 p-4 md:space-y-4 md:p-5">
                <HotspotStrip
                  label="行业实时热点/背景输入"
                  hint="可选，用于补充近期背景"
                  value={externalText}
                  onChange={setExternalText}
                  url={externalUrl}
                  onUrlChange={setExternalUrl}
                  onExtract={extractHotspotUrl}
                  onExtractDetected={extractDetectedHotspotUrls}
                  extracting={busyId === "extract-hotspot"}
                  alwaysOpen
                  importActions={
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          setImportPicked([]);
                          setImportQuery("");
                          setImportTarget("knowledge");
                        }}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                      >
                        <BookOpen className="h-3.5 w-3.5" />
                        从知识库导入
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setImportPicked([]);
                          setImportQuery("");
                          setImportQuery("");
                          setImportTarget("dam");
                        }}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                      >
                        <FolderOpen className="h-3.5 w-3.5" />
                        从素材中台导入
                      </button>
                    </>
                  }
                />

                <section className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-base font-bold text-slate-800">
                      创意切入选题 <span className="text-blue-600">*</span>
                    </h2>
                    <button
                      type="button"
                      disabled={!base.selectedOfferId || busyId === "suggest-topic"}
                      onClick={suggestInstruction}
                      className="inline-flex items-center gap-2 text-sm font-bold text-blue-600 disabled:opacity-50 hover:text-blue-700"
                    >
                      {busyId === "suggest-topic" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                      自动推荐选题
                    </button>
                  </div>
                  <textarea
                    rows={3}
                    aria-label="创意切入选题"
                    value={instruction}
                    onChange={(event) => setInstruction(event.target.value)}
                    placeholder={topicInstructionPlaceholder}
                    className="min-h-[88px] w-full resize-none rounded-[18px] border border-slate-200 bg-white px-4 py-3 text-sm leading-relaxed outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 md:min-h-[104px]"
                  />
                </section>

                <StudioParameterBar className="xl:grid-cols-3">
                  <ParameterField label="语言版本">
                    <NativeSelect value={language} onChange={(event) => setLanguage(event.target.value)} className={parameterControlClass}>
                      {LANGUAGE_OPTIONS.map((item) => (
                        <option key={item.value} value={item.value}>
                          {getLanguageLabel(item.value)}
                        </option>
                      ))}
                    </NativeSelect>
                  </ParameterField>
                  <ParameterField label="分发渠道">
                    <NativeSelect value={channel} onChange={(event) => setChannel(event.target.value)} className={parameterControlClass}>
                      <option value="">不限渠道</option>
                      {topicPlatforms.map((platform) => (
                        <option key={platform.id} value={platform.id}>
                          {getOptionLabel(platform, "渠道未命名")}
                        </option>
                      ))}
                    </NativeSelect>
                    {topicPlatformsUnavailable ? (
                      <span className="mt-1 block text-[11px] text-amber-600">
                        渠道选项读取失败，请刷新后重试。
                      </span>
                    ) : null}
                  </ParameterField>
                  <ParameterField label="选题数量">
                    <NativeSelect value={count} onChange={(event) => setCount(Number(event.target.value))} className={parameterControlClass}>
                      {[1, 3, 5, 10].map((num) => (
                        <option key={num} value={num}>{num} 版</option>
                      ))}
                    </NativeSelect>
                  </ParameterField>
                </StudioParameterBar>

                <div className="flex flex-col gap-3 border-t border-slate-100 pt-4">
                    <p className="text-sm font-semibold text-slate-400">系统会结合商品卖点、使用场景和常见问题生成选题</p>
                  <button
                    type="button"
                    disabled={generating || !base.selectedOfferId}
                    onClick={generate}
                    className="inline-flex w-full items-center justify-center gap-2 whitespace-nowrap rounded-[18px] bg-blue-600 px-7 py-3 text-sm font-bold text-white shadow-lg shadow-blue-600/15 transition-all duration-200 hover:bg-blue-700 disabled:opacity-50"
                  >
                    {generating ? <Loader2 className="h-5 w-5 animate-spin" /> : <Sparkles className="h-5 w-5" />}
                    {generating ? "正在推理选题" : "生成选题"}
                  </button>
                </div>
                {generateError && <StateBox title="生成或操作失败" detail={generateError} tone="error" />}
              </StudioCard>
              {hotspot && (
                <section className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800">
                  <div className="mb-2 font-semibold">热点摘要</div>
                  {"event" in hotspot && hotspot.event ? <div>事件：{hotspot.event}</div> : null}
                  {"keywords" in hotspot && Array.isArray(hotspot.keywords) ? <div>关键词：{hotspot.keywords.join("、")}</div> : null}
                  {"public_attention" in hotspot && hotspot.public_attention ? <div>热度：{hotspot.public_attention}</div> : null}
                  {"risk_zones" in hotspot && Array.isArray(hotspot.risk_zones) ? <div>风险：{hotspot.risk_zones.join("、")}</div> : null}
                </section>
              )}
              <StreamThinkingPanel
                text={thinking}
                open={thinkingOpen && generating && !thinkingDone}
                onOpenChange={setThinkingOpen}
                active={thinkingOpen && generating && !thinkingDone}
              />
            </div>
            <TopicList
              title="本次生成结果"
              items={generated}
              busyId={busyId}
              onRate={rate}
              onRemove={remove}
              offerId={base.selectedOfferId}
              strategyUnitId={base.strategyUnitId}
                  empty="生成结果会实时出现在这里"
              canvas
              onUseTopic={onUseTopic}
            />
          </div>
          <TopicList
            title={(history.data?.total ?? 0) > 0 ? `选题历史（第 ${historyPage} 页）` : "选题历史"}
            items={canonicalHistoryItems}
            busyId={busyId}
            onRate={rate}
            onRemove={remove}
            offerId={base.selectedOfferId}
            strategyUnitId={base.strategyUnitId}
            loading={history.isLoading}
            error={history.error ? getApiErrorMessage(history.error) : ""}
                  empty="暂无已保存选题"
            onUseTopic={onUseTopic}
          />
          {(history.data?.total ?? 0) > 0 ? (
            <Pager page={historyPage} total={history.data?.total ?? 0} onPage={setHistoryPage} />
          ) : null}
        </StudioMainColumn>
      </StudioWorkspaceGrid>

      {importTarget ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="flex max-h-[80vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <h3 className="text-base font-bold text-slate-900">
                {importTarget === "knowledge" ? "从知识库导入" : "从素材中台导入"}
              </h3>
              <button
                type="button"
                onClick={() => {
                  setImportTarget("");
                  setImportPicked([]);
                }}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label="关闭导入弹窗"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="min-h-0 flex-1 space-y-2 overflow-auto px-5 py-4">
              <input
                value={importQuery}
                onChange={(event) => setImportQuery(event.target.value)}
                placeholder="搜索标题或正文"
                aria-label="搜索导入内容"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-blue-500"
              />
              {importTarget === "knowledge" ? (
                knowledgeOptions.isLoading ? (
                  <StateBox title="正在读取知识库" />
                ) : (knowledgeOptions.data?.items ?? []).length === 0 ? (
                  <StateBox title="当前商品还没有知识条目" detail="可先到「知识库」补充，再回来导入" />
                ) : (
                  (knowledgeOptions.data?.items ?? []).map((item) => (
                    <label key={item.id} className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 px-3 py-2.5 hover:bg-slate-50">
                      <input
                        type="checkbox"
                        checked={importPicked.includes(item.id)}
                        onChange={() => toggleImportPick(item.id)}
                        className="mt-1"
                      />
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-semibold text-slate-800">{item.title}</span>
                        <span className="mt-0.5 line-clamp-2 block text-xs text-slate-500">{item.content_raw || "无正文"}</span>
                      </span>
                    </label>
                  ))
                )
              ) : damOptions.isLoading ? (
                <StateBox title="正在读取素材中台" />
              ) : (damOptions.data?.data ?? []).filter((item) => !importQuery.trim() || `${item.title ?? ""} ${item.original_filename ?? ""}`.toLowerCase().includes(importQuery.trim().toLowerCase())).length === 0 ? (
                <StateBox title="素材中台还没有可用素材" detail="可先在「素材资产域 → 素材中台」上传" />
              ) : (
                (damOptions.data?.data ?? []).filter((item) => !importQuery.trim() || `${item.title ?? ""} ${item.original_filename ?? ""}`.toLowerCase().includes(importQuery.trim().toLowerCase())).map((item) => (
                  <label key={item.id} className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 px-3 py-2.5 hover:bg-slate-50">
                    <input
                      type="checkbox"
                      checked={importPicked.includes(item.id)}
                      onChange={() => toggleImportPick(item.id)}
                      className="mt-1"
                    />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-semibold text-slate-800">{item.title || item.original_filename}</span>
                      <span className="mt-0.5 block text-xs text-slate-500">
                        {item.file_type} · {item.original_filename}
                        {item.tags?.length ? ` · ${item.tags.map((tag) => tag.value).join("、")}` : ""}
                      </span>
                    </span>
                  </label>
                ))
              )}
            </div>
            <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3">
              <span className="text-xs text-slate-500">已选 {importPicked.length} 项</span>
              <button
                type="button"
                onClick={applyImport}
                disabled={importPicked.length === 0}
                className="rounded-lg bg-blue-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
              >
                导入到背景输入
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </StudioShell>
  );
}

function TopicList({
  title,
  items,
  busyId,
  onRate,
  onRemove,
  offerId,
  strategyUnitId,
  loading,
  error,
  empty,
  canvas = false,
  onUseTopic,
}: {
  title: string;
  items: TopicPlanResponse[];
  busyId: string;
  onRate: (id: string, rating: 1 | -1 | null) => void;
  onRemove: (id: string) => void;
  offerId: string;
  strategyUnitId: string;
  loading?: boolean;
  error?: string;
  empty: string;
  canvas?: boolean;
  /** 由创作台传入时，用页内切换步骤取代跳转到独立创作页。 */
  onUseTopic?: (plan: TopicPlanResponse, target: "article" | "script") => void;
}) {
  const topicToUrl = (path: string, plan: TopicPlanResponse) => {
    const params = new URLSearchParams();
    if (offerId) params.set("offer_id", offerId);
    if (strategyUnitId) params.set("strategy_unit_id", strategyUnitId);
    if (plan.id) params.set("topic_plan_id", plan.id);
    const text = [plan.title, plan.hook].filter(Boolean).join("\n\n");
    if (text) params.set("topic", text);
    return `${path}?${params.toString()}`;
  };
  const content = (
    <>
      {error ? <StateBox title="选题历史读取失败" detail={error} tone="error" /> : null}
      {loading ? <StateBox title="正在读取选题历史" /> : null}
      {items.map((plan) => (
        <article key={plan.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <div className="mb-2 flex flex-wrap items-center gap-2 text-[10px] text-slate-400">
                {plan.channel && <span className="rounded-full bg-blue-50 px-2 py-0.5 font-semibold text-blue-600">{getOptionLabel(plan.channel, "渠道未命名")}</span>}
                {plan.angle && <span>{plan.angle}</span>}
                {plan.created_at && <span>{formatDate(plan.created_at)}</span>}
              </div>
              <h3 className="text-sm font-bold leading-snug text-slate-800">{plan.title}</h3>
              {plan.hook && <p className="mt-2 rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-500">{plan.hook}</p>}
              <div className="mt-3 flex flex-wrap gap-1.5">
                {getKeyPoints(plan).map((point) => (
                  <span key={point} className="rounded border border-blue-100 bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-600">
                    {point}
                  </span>
                ))}
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              {onUseTopic ? (
                <>
                  <button
                    type="button"
                    onClick={() => onUseTopic(plan, "script")}
                    className="rounded-md border border-slate-200 px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-blue-50 hover:text-blue-700"
                  >
                    写脚本
                  </button>
                  <button
                    type="button"
                    onClick={() => onUseTopic(plan, "article")}
                    className="rounded-md border border-slate-200 px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-blue-50 hover:text-blue-700"
                  >
                    写内容
                  </button>
                </>
              ) : (
                <>
                  <Link href={topicToUrl("/content/studio?step=3", plan)} className="rounded-md border border-slate-200 px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-blue-50 hover:text-blue-700">
                    脚本
                  </Link>
                  <Link href={topicToUrl("/content/studio?step=2", plan)} className="rounded-md border border-slate-200 px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-blue-50 hover:text-blue-700">
                    内容
                  </Link>
                </>
              )}
              <RatingButtons value={plan.user_rating} disabled={busyId === plan.id} onRate={(rating) => onRate(plan.id, rating)} />
              <button
                type="button"
                aria-label="删除选题"
                title="删除选题"
                disabled={busyId === plan.id}
                onClick={() => onRemove(plan.id)}
                className="rounded-md p-1.5 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-500 disabled:opacity-50"
              >
                {busyId === plan.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
              </button>
            </div>
          </div>
        </article>
      ))}
    </>
  );
  if (canvas) {
    return (
      <StudioResultCanvas title={title} emptyTitle="开始您的内容选题创作" emptyDetail={empty}>
        {!loading && items.length === 0 && !error ? undefined : <div className="space-y-3">{content}</div>}
      </StudioResultCanvas>
    );
  }
  return (
    <section className="space-y-3">
      <h2 className="text-xs font-bold uppercase tracking-wide text-slate-400">{title}</h2>
      {!loading && items.length === 0 ? <StateBox title={empty} /> : null}
      {content}
    </section>
  );
}

export function ScriptStudioRealPage() {
  return <TextStudioRealPage mode="script" />;
}

export function ArticleStudioRealPage() {
  return <TextStudioRealPage mode="article" />;
}

export function TextStudioRealPage({
  mode,
  embedded = false,
  providedBase,
  initialTopic,
  initialTopicPlanId,
  hideContextRail = false,
  showPublishAction = false,
}: {
  mode: StudioMode;
  embedded?: boolean;
  providedBase?: StudioBase;
  initialTopic?: string;
  initialTopicPlanId?: string;
  /** 上下文摘要已由外层（创作台步骤条）展示时，隐藏左侧上下文栏。 */
  hideContextRail?: boolean;
  /** 创作台内展示“送到发布中心”：建审核批次 → 提交 → 跳发布中心。 */
  showPublishAction?: boolean;
}) {
  const router = useRouter();
  const fallbackBase = useStudioBase();
  const base = providedBase ?? fallbackBase;
  const workspaceId = useGeneralStore((state) => state.currentWorkspace?.id || "");
  const searchParams = useSearchParams();
  const [topic, setTopic] = useState(initialTopic ?? (searchParams.get("topic") || ""));
  const topicPlanId = initialTopicPlanId ?? (searchParams.get("topic_plan_id") || "");
  const [reference, setReference] = useState("");
  const [layoutImages, setLayoutImages] = useState<Array<{ id: string; title: string }>>([]);
  const [externalUrl, setExternalUrl] = useState("");
  const [language, setLanguage] = useState("zh-CN");
  const [wordCount, setWordCount] = useState(mode === "article" ? 900 : 180);
  const [platformId, setPlatformId] = useState(mode === "article" ? "wechat_gzh" : "douyin");
  const [personaId, setPersonaId] = useState("business_educator");
  const [structureId, setStructureId] = useState(mode === "article" ? "" : "hook_body_cta");
  const [goalId, setGoalId] = useState(mode === "article" ? "seeding" : "reach_growth");
  const [useBatchSimulation, setUseBatchSimulation] = useState(mode === "script");
  const [versionCount, setVersionCount] = useState(3);
  const [totalBudget, setTotalBudget] = useState(50000);
  const [batchId, setBatchId] = useState("");
  const [batchSeed, setBatchSeed] = useState<ScriptWriterBatchCreation[]>([]);
  const [batchTerminalError, setBatchTerminalError] = useState("");
  const [generated, setGenerated] = useState("");
  const [currentCreation, setCurrentCreation] = useState<CreationResponse | null>(null);
  const [thinking, setThinking] = useState("");
  const [thinkingOpen, setThinkingOpen] = useState(false);
  const [thinkingDone, setThinkingDone] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [historyPage, setHistoryPage] = useState(1);
  const [busyId, setBusyId] = useState("");
  const [sectionDrafts, setSectionDrafts] = useState<Record<string, string>>({});
  const [refineInstruction, setRefineInstruction] = useState("");
  const [brollConstraint, setBrollConstraint] = useState("");
  const [brollAspect, setBrollAspect] = useState("portrait");
  const [brollMatches, setBrollMatches] = useState<BrollSuggestionMatch[]>([]);
  const [coverJob, setCoverJob] = useState<ImageJobResponse | null>(null);
  const [coverBrief, setCoverBrief] = useState("");
  const [coverReferences, setCoverReferences] = useState<string[]>([]);
  const [coverUploads, setCoverUploads] = useState<ReferenceUploadInput[]>([]);
  const [coverSuggestionEmpty, setCoverSuggestionEmpty] = useState(false);
  const coverSuggestionPendingRef = useRef(false);
  const resumedCoverPollsRef = useRef(new Set<string>());

  const [sendingPublish, setSendingPublish] = useState(false);
  const [sendingStoryboard, setSendingStoryboard] = useState(false);
  const [storyboardSentId, setStoryboardSentId] = useState("");

  /**
   * 创作台专用：把刚生成的作品直接送进发布中心。
   * 复用既有契约——先建审核批次，再提交（未指定达人时传 null），
   * 提交成功后发布中心才会出现对应发布任务，因此带着 creation_id 跳转。
   */
  const sendToPublish = async (creation: CreationResponse) => {
    setSendingPublish(true);
    setError("");
    try {
      const batch = await creationsApi.createReviewBatch({
        creation_ids: [creation.id],
        target_type: "creation",
        note: "创作台直接送发布中心",
      });
      await creationsApi.submitReviewList(batch.review_batch_id, {
        items: [{ creation_id: creation.id, kol_profile_id: null }],
      });
      router.push(`/content/publish?content_id=${creation.id}`);
    } catch (err) {
      setError(getApiErrorMessage(err, "送到发布中心失败"));
    } finally {
      setSendingPublish(false);
    }
  };

  /**
   * 脚本专用：把当前脚本直接写入素材资产域的「分镜脚本」。
   * 分镜脚本不走审核，写入后即可在 DAM 侧用于拍摄与成品视频关联。
   */
  const sendToStoryboard = async (creation: CreationResponse) => {
    if (!workspaceId) {
      setError("请先选择工作区");
      return;
    }
    const content = getCreationText(creation).trim();
    if (!content) {
      setError("当前脚本正文为空，无法发送");
      return;
    }
    setSendingStoryboard(true);
    setError("");
    try {
      await damService.createLocalScript(workspaceId, {
        title: (creation.title || "未命名脚本").slice(0, 255),
        content,
      });
      setStoryboardSentId(creation.id);
    } catch (err) {
      setError(getApiErrorMessage(err, "发送到分镜脚本失败"));
    } finally {
      setSendingStoryboard(false);
    }
  };

  const sourceApp = mode === "article" ? "content_studio" : "script_writer";
  const title = mode === "article" ? "图文创作工作室" : "脚本创作工作室";
  const description =
    mode === "article" ? "根据商品资料和创作方向，生成适合不同平台发布的图文" : "为短视频平台生成分镜脚本，支持多个版本和效果预估";
  const textTopicPlaceholder = useMemo(() => {
    const context = base.selectedOffer?.name?.trim() || "";
    const subject = mode === "article" ? "图文主题" : "脚本主题";
    if (context) {
      return `围绕“${context}”补充${subject}、切入角度和发布场景`;
    }
    return `补充${subject}、切入角度和发布场景`;
  }, [base.selectedOffer, mode]);

  const history = useSWR(
    base.selectedOfferId ? ["creation-history", sourceApp, base.selectedOfferId, historyPage] : null,
    ([, app, offerId, page]) =>
      creationsApi.list({
        offer_id: offerId,
        source_app: app,
        page,
        page_size: PAGE_SIZE,
      })
  );
  const articleCoverHistory = useSWR(
    mode === "article" && currentCreation?.id
      ? ["article-cover-history", currentCreation.id]
      : null,
    ([, creationId]) =>
      imageGenerationApi.list({
        creation_id: creationId,
        page: 1,
        page_size: 10,
      }),
    { revalidateOnFocus: false }
  );
  const batchHistory = useSWR(
    mode === "script" && batchId ? ["script-batch-predictions", batchId] : null,
    ([, id]) => creationsApi.list({ batch_id: id, page: 1, page_size: 20 }),
    { refreshInterval: mode === "script" && batchId && !batchTerminalError ? 3000 : 0, revalidateOnFocus: false }
  );
  const contextPreview = useSWR(
    base.selectedOfferId ? ["text-studio-context-preview", mode, base.selectedOfferId, base.strategyUnitId] : null,
    ([, , offerId, strategyUnit]) =>
      appsApi.topicContextPreview({
        offer_id: offerId,
        strategy_unit_id: strategyUnit || null,
        surface: "script",
      }),
    { revalidateOnFocus: false, keepPreviousData: true }
  );
  const batchItems = batchHistory.data?.items ?? [];
  const scriptOptions = useSWR(["script-options", mode, language], async () => {
    const lang = language.startsWith("en") ? "en" : "zh";
    const [platforms, personas, structures, goals] = await Promise.all([
      appsApi.listScriptPlatforms(lang),
      appsApi.listScriptPersonas(lang),
      appsApi.listScriptStructures(lang),
      appsApi.listScriptGoals(lang),
    ]);
    return {
      platforms: mode === "article" ? platforms.filter((item: ScriptWriterOption) => item.content_type !== "video") : platforms.filter((item: ScriptWriterOption) => item.content_type === "video"),
      personas,
      structures,
      goals,
    };
  });
  const scriptOptionData = scriptOptions.data;
  const platforms = useMemo(() => scriptOptionData?.platforms ?? [], [scriptOptionData]);
  const resolvedPlatforms = useMemo(() => platforms, [platforms]);
  const personas = useMemo(() => scriptOptionData?.personas ?? [], [scriptOptionData]);
  const structures = useMemo(() => scriptOptionData?.structures ?? [], [scriptOptionData]);
  const goals = useMemo(() => scriptOptionData?.goals ?? [], [scriptOptionData]);
  const scriptOptionsUnavailable = Boolean(scriptOptions.error);
  const textStudioParameterControls = (
    <StudioParameterBar className={mode === "article" ? "xl:grid-cols-3 2xl:grid-cols-6" : "xl:grid-cols-4 2xl:grid-cols-7"}>
      <ParameterField label="语言版本">
        <NativeSelect value={language} onChange={(event) => setLanguage(event.target.value)} className={parameterControlClass}>
          {LANGUAGE_OPTIONS.map((item) => (
            <option key={item.value} value={item.value}>
              {getLanguageLabel(item.value)}
            </option>
          ))}
        </NativeSelect>
      </ParameterField>
      <ParameterField label="分发渠道">
        <NativeSelect value={platformId} onChange={(event) => setPlatformId(event.target.value)} className={parameterControlClass}>
          {resolvedPlatforms.length === 0 ? <option value={platformId}>{getOptionLabel(platformId, "渠道未命名")}</option> : null}
          {resolvedPlatforms.map((platform: ScriptWriterOption) => (
            <option key={platform.id} value={platform.id}>
              {getOptionLabel(platform, "渠道未命名")}
            </option>
          ))}
        </NativeSelect>
        {scriptOptionsUnavailable ? (
          <span className="mt-1 block text-[11px] text-amber-600">
            创作选项读取失败，请刷新后重试。
          </span>
        ) : null}
      </ParameterField>
      <ParameterField label="设定人设">
        <NativeSelect value={personaId} onChange={(event) => setPersonaId(event.target.value)} className={parameterControlClass}>
          {personas.length === 0 ? <option value="" disabled>暂无人设选项</option> : null}
          {personas.map((persona: ScriptWriterOption) => (
            <option key={persona.id} value={persona.id}>
              {getOptionLabel(persona, "人设未命名")}
            </option>
          ))}
        </NativeSelect>
      </ParameterField>
      <ParameterField label="内容目标">
        <NativeSelect value={goalId} onChange={(event) => setGoalId(event.target.value)} className={parameterControlClass}>
          {goals.length === 0 ? <option value={goalId} disabled>{getOptionLabel(goalId, "暂无目标选项")}</option> : null}
          {goals.map((goal: ScriptWriterOption) => (
            <option key={goal.id} value={goal.id}>
              {getOptionLabel(goal, "目标未命名")}
            </option>
          ))}
        </NativeSelect>
      </ParameterField>
      <ParameterField label="叙事结构">
        <NativeSelect value={structureId} onChange={(event) => setStructureId(event.target.value)} className={parameterControlClass}>
          <option value="">按主题自动选择结构</option>
          {structures.map((structure: ScriptWriterOption) => (
            <option key={structure.id} value={structure.id}>
              {getOptionLabel(structure, "结构未命名")}
            </option>
          ))}
        </NativeSelect>
      </ParameterField>
      <ParameterField label="目标字数">
        <input
          type="number"
          min={50}
          max={5000}
          value={wordCount}
          onChange={(event) => setWordCount(Number(event.target.value))}
          className={parameterControlClass}
          aria-label="目标字数"
        />
      </ParameterField>
      {mode === "script" ? (
        <ParameterField label="脚本版本">
          <NativeSelect
            value={versionCount}
            onChange={(event) => setVersionCount(Number(event.target.value))}
            className={parameterControlClass}
            aria-label="脚本版本数"
            data-testid="script-version-count-select"
          >
            {[1, 3, 5, 10].map((num) => (
              <option key={num} value={num}>{num} 版</option>
            ))}
          </NativeSelect>
        </ParameterField>
      ) : null}
      {mode === "script" && (
        <ParameterField label="预估预算">
          <input
            type="number"
            min={1}
            value={totalBudget}
            disabled={!useBatchSimulation}
            onChange={(event) => setTotalBudget(Number(event.target.value))}
            className={parameterControlClass}
          />
        </ParameterField>
      )}
    </StudioParameterBar>
  );

  useEffect(() => {
    setGenerated("");
    setCurrentCreation(null);
    setBatchId("");
    setBatchSeed([]);
    setBatchTerminalError("");
    setThinking("");
    setThinkingOpen(false);
    setThinkingDone(false);
    setError("");
    setHistoryPage(1);
  }, [base.selectedOfferId, base.strategyUnitId, sourceApp]);

  useEffect(() => {
    setSectionDrafts({});
    setRefineInstruction("");
    setBrollConstraint("");
    setBrollMatches([]);
    setCoverBrief("");
    setCoverReferences([]);
    setCoverSuggestionEmpty(false);
    setCoverJob(null);
  }, [currentCreation?.id]);

  useEffect(() => {
    const latestCoverJob = articleCoverHistory.data?.items.find(
      (job) => job.mode === "article_cover"
    );
    if (!latestCoverJob) return;
    setCoverJob(latestCoverJob);
    if (
      latestCoverJob.status === "completed" ||
      latestCoverJob.status === "failed" ||
      resumedCoverPollsRef.current.has(latestCoverJob.id)
    ) {
      return;
    }
    resumedCoverPollsRef.current.add(latestCoverJob.id);
    void pollImageJob(latestCoverJob.id, { onUpdate: setCoverJob })
      .then(async (terminalJob) => {
        if (terminalJob.status === "completed" && currentCreation?.id) {
          setCurrentCreation(await creationsApi.get(currentCreation.id));
        }
      })
      .catch((pollError) => {
        setError(getApiErrorMessage(pollError, "封面任务状态读取失败"));
      })
      .finally(() => {
        resumedCoverPollsRef.current.delete(latestCoverJob.id);
      });
  }, [articleCoverHistory.data, currentCreation?.id]);



  useEffect(() => {
    if (resolvedPlatforms.length > 0 && !resolvedPlatforms.some((platform: ScriptWriterOption) => platform.id === platformId)) {
      setPlatformId(resolvedPlatforms[0].id);
    }
    if (personas.length > 0 && !personaId) setPersonaId(personas[0].id);
    if (structures.length > 0 && !structureId && mode === "script") setStructureId(structures[0].id);
    if (goals.length > 0 && !goals.some((goal: ScriptWriterOption) => goal.id === goalId)) setGoalId(goals[0].id);
  }, [goalId, goals, mode, personaId, personas, platformId, resolvedPlatforms, structureId, structures]);

  const suggestTopic = async () => {
    if (!base.selectedOfferId) return;
    setBusyId("suggest-topic");
    setError("");
    try {
      const result = await appsApi.suggestScriptTopic({
        offer_id: base.selectedOfferId,
        strategy_unit_id: base.strategyUnitId || null,
        goal: goalId,
        language,
      });
      setTopic(result.topic);
    } catch (suggestError) {
      setError(getApiErrorMessage(suggestError));
    } finally {
      setBusyId("");
    }
  };

  const extractReferenceUrl = async () => {
    if (!externalUrl.trim()) return;
    setBusyId("extract-reference-url");
    setError("");
    try {
      const result = await offersApi.extractText({ url: externalUrl.trim() });
      setReference(result.text.slice(0, 8000));
    } catch (extractError) {
      setError(getApiErrorMessage(extractError, "热点 URL 解析失败"));
    } finally {
      setBusyId("");
    }
  };

  const extractDetectedReferenceUrls = async (urls: string[]) => {
    setBusyId("extract-reference-url");
    setError("");
    const parts: string[] = [];
    const failures: string[] = [];
    for (const target of urls) {
      try {
        const result = await offersApi.extractText({ url: target });
        if (result.text.trim()) parts.push(`【链接】${target}\n${result.text.trim()}`);
      } catch {
        failures.push(target);
      }
    }
    if (parts.length) setReference((prev) => [prev.trim(), ...parts].filter(Boolean).join("\n\n").slice(0, 8000));
    if (failures.length) setError(`以下链接解析失败：${failures.join("、")}。飞书等需要登录的文档请改为粘贴正文`);
    setBusyId("");
  };

  const generateBatch = async () => {
    if (!base.selectedOfferId || !topic.trim()) return;
    setGenerating(true);
    setError("");
    setGenerated("");
    setCurrentCreation(null);
    setBatchId("");
    setBatchSeed([]);
    setBatchTerminalError("");
    setThinking("");
    setThinkingOpen(false);
    setThinkingDone(true);

    const offerRecord = asRecord(base.selectedOffer);
    const category = typeof offerRecord?.category === "string" ? offerRecord.category : null;
    let completedBatchId = "";
    let batchHadStarted = false;
    let receivedBatchResult = false;
    let timedOutWaitingForResult = false;
    const abortController = new AbortController();
    let resultTimeoutId: number | null = null;
    const clearBatchResultTimeout = () => {
      if (resultTimeoutId === null) return;
      window.clearTimeout(resultTimeoutId);
      resultTimeoutId = null;
    };
    const markBatchTerminalFailure = () => {
      if (receivedBatchResult) return;
      timedOutWaitingForResult = true;
      setBatchTerminalError(SCRIPT_BATCH_EMPTY_RESULT_MESSAGE);
      setError(SCRIPT_BATCH_EMPTY_RESULT_MESSAGE);
      abortController.abort();
    };
    const armBatchResultTimeout = () => {
      if (receivedBatchResult || resultTimeoutId !== null) return;
      resultTimeoutId = window.setTimeout(markBatchTerminalFailure, SCRIPT_BATCH_RESULT_TIMEOUT_MS);
    };

    try {
      armBatchResultTimeout();
      await appsApi.streamScriptWriterBatch(
        {
          offer_id: base.selectedOfferId,
          strategy_unit_id: base.strategyUnitId || null,
          topic,
          reference: reference || null,
          word_count: wordCount,
          platform_id: platformId,
          persona_id: personaId || null,
          goal: goalId,
          goal_id: goalId,
          structure_id: structureId || null,
          language,
          external_context_text: reference || null,
          external_context_url: externalUrl || null,
          save_creation: true,
          source_app: sourceApp,
          topic_plan_id: topicPlanId || null,
          layout_image_ids: layoutImages.map((image) => image.id),
          version_count: versionCount,
          total_budget: totalBudget,
          category,
          kol_niche: category,
          target_niches: category ? [category] : null,
          platform_alloc: { [platformId]: 1 },
        },
        (event, payload) => {
          const record = asRecord(payload);
          if (event === "batch" && record?.batch_id) {
            completedBatchId = String(record.batch_id);
            batchHadStarted = true;
            armBatchResultTimeout();
            setBatchId(completedBatchId);
          }
          if (event === "version_start" && record) {
            batchHadStarted = true;
            armBatchResultTimeout();
          }
          if (event === "version_done" && record) {
            const version = record as unknown as ScriptWriterBatchCreation;
            receivedBatchResult = true;
            clearBatchResultTimeout();
            setBatchSeed((prev) => [...prev, version]);
            setGenerated((prev) => [prev, `#${version.version_index} ${version.title}\n${version.script}`].filter(Boolean).join("\n\n---\n\n"));
          }
          if (event === "done" && record) {
            completedBatchId = String(record.batch_id || completedBatchId);
            const creations = Array.isArray(record.creations) ? record.creations : [];
            if (creations.length > 0) {
              receivedBatchResult = true;
              clearBatchResultTimeout();
            }
            setBatchId(completedBatchId);
          }
          if (event === "error" && record) {
            clearBatchResultTimeout();
            const message = toUserFacingErrorMessage(record.message, SCRIPT_BATCH_EMPTY_RESULT_MESSAGE);
            setBatchTerminalError(message);
            setError(message);
          }
        },
        abortController.signal
      );
      if (completedBatchId) {
        setBatchId(completedBatchId);
        await creationsApi.list({ batch_id: completedBatchId, page: 1, page_size: 20 }).then((page) => {
          const first = page.items[0];
          if (first) {
            receivedBatchResult = true;
            clearBatchResultTimeout();
            setCurrentCreation(first);
          }
          if (page.items.length === 0 && !receivedBatchResult) {
            clearBatchResultTimeout();
            setBatchTerminalError(SCRIPT_BATCH_EMPTY_RESULT_MESSAGE);
            setError(SCRIPT_BATCH_EMPTY_RESULT_MESSAGE);
          }
        });
        await batchHistory.mutate();
      } else if (batchHadStarted && !receivedBatchResult) {
        clearBatchResultTimeout();
        setBatchTerminalError(SCRIPT_BATCH_EMPTY_RESULT_MESSAGE);
        setError(SCRIPT_BATCH_EMPTY_RESULT_MESSAGE);
      }
      await history.mutate();
    } catch (generateError) {
      clearBatchResultTimeout();
      const message =
        (timedOutWaitingForResult || (batchHadStarted && !receivedBatchResult))
          ? SCRIPT_BATCH_EMPTY_RESULT_MESSAGE
          : getApiErrorMessage(generateError);
      if (timedOutWaitingForResult || (batchHadStarted && !receivedBatchResult)) setBatchTerminalError(message);
      setError(message);
      if (isLongRunningRequestMessage(message)) {
        void history.mutate();
      }
    } finally {
      clearBatchResultTimeout();
      setGenerating(false);
    }
  };

  const generate = async () => {
    if (!base.selectedOfferId || !topic.trim()) return;
    if (mode === "script" && useBatchSimulation) {
      await generateBatch();
      return;
    }
    setGenerating(true);
    setError("");
    setGenerated("");
    setCurrentCreation(null);
    setThinking("");
    setThinkingOpen(true);
    setThinkingDone(false);

    try {
      await appsApi.streamScriptWriter(
        {
          offer_id: base.selectedOfferId,
          strategy_unit_id: base.strategyUnitId || null,
          topic,
          reference: reference || null,
          word_count: wordCount,
          platform_id: platformId,
          persona_id: personaId || null,
          goal: goalId,
          goal_id: goalId,
          structure_id: structureId || null,
          language,
          external_context_text: reference || null,
          external_context_url: externalUrl || null,
          save_creation: true,
          source_app: sourceApp,
          topic_plan_id: topicPlanId || null,
          layout_image_ids: layoutImages.map((image) => image.id),
        },
        async (event, payload) => {
          const record = asRecord(payload);
          if (event === "thinking" && typeof payload === "string") {
            setThinking((prev) => appendThinkingText(prev, payload));
            setThinkingOpen(true);
          }
          if (event === "thinking_done") {
            setThinkingDone(true);
            setThinkingOpen(false);
          }
          if (event === "token" && typeof payload === "string") setGenerated((prev) => prev + payload);
          if (event === "error" && record) {
            setError(toUserFacingErrorMessage(record.message, "生成失败"));
            setThinking("");
            setThinkingDone(true);
            setThinkingOpen(false);
          }
          if (event === "done" && record) {
            setThinking("");
            setThinkingDone(true);
            setThinkingOpen(false);
            const script = String(record.script || "");
            setGenerated(script);
            const creationId = record.creation_id ? String(record.creation_id) : "";
            if (creationId) {
              const creation = await creationsApi.get(creationId);
              setCurrentCreation(creation);
            }
          }
        }
      );
      await history.mutate();
    } catch (generateError) {
      setError(getApiErrorMessage(generateError));
      setThinking("");
      setThinkingDone(true);
      setThinkingOpen(false);
    } finally {
      setGenerating(false);
    }
  };

  const sections = getCreationSections(currentCreation);
  const brollPlan = getCreationBrollPlan(currentCreation);
  const brollMatchByShot = useMemo(() => new Map(brollMatches.map((match) => [match.shot_index, match])), [brollMatches]);

  const updateSection = async (sectionId: string) => {
    if (!currentCreation) return;
    setBusyId(`section-${sectionId}`);
    setError("");
    try {
      const currentSection = sections.find((section) => section.id === sectionId);
      const updated = await creationsApi.updateSection(currentCreation.id, sectionId, {
        new_text: sectionDrafts[sectionId] ?? currentSection?.text ?? "",
      });
      setCurrentCreation(updated);
      setGenerated(getCreationText(updated));
      await history.mutate();
    } catch (updateError) {
      setError(getApiErrorMessage(updateError, "段落保存失败"));
    } finally {
      setBusyId("");
    }
  };

  const refineSections = async (sectionIds?: string[]) => {
    if (!currentCreation || !refineInstruction.trim()) return;
    const targetIds = sectionIds?.length ? sectionIds : sections.map((section) => section.id);
    if (targetIds.length === 0) return;
    setBusyId("refine-sections");
    setError("");
    try {
      const updated = await creationsApi.refineSections(currentCreation.id, {
        constraint: refineInstruction,
        section_ids: targetIds,
        language,
      });
      setCurrentCreation(updated);
      setGenerated(getCreationText(updated));
      setSectionDrafts((current) => {
        const next = { ...current };
        targetIds.forEach((id) => {
          delete next[id];
        });
        return next;
      });
      setRefineInstruction("");
      await history.mutate();
    } catch (refineError) {
      setError(getApiErrorMessage(refineError, "段落重写失败"));
    } finally {
      setBusyId("");
    }
  };

  const regenerateBrollPlan = async () => {
    if (!currentCreation) return;
    const constraint = (brollConstraint || refineInstruction || "").trim();
    setBusyId("regenerate-broll");
    setError("");
    try {
      await creationsApi.regenerateBrollPlan(currentCreation.id, { constraint: constraint });
      const updated = await creationsApi.get(currentCreation.id);
      setCurrentCreation(updated);
      setGenerated(getCreationText(updated));
      setBrollConstraint("");
      setBrollMatches([]);
      await history.mutate();
    } catch (brollError) {
      setError(getApiErrorMessage(brollError, "分镜重新规划失败"));
    } finally {
      setBusyId("");
    }
  };

  const loadBrollSuggestions = async () => {
    if (!currentCreation) return;
    setBusyId("broll-suggestions");
    setError("");
    try {
      const result = await creationsApi.brollSuggestions(currentCreation.id, { aspect: brollAspect });
      setBrollMatches(Array.isArray(result.matches) ? result.matches : []);
    } catch (suggestError) {
      setError(getApiErrorMessage(suggestError, "分镜素材建议失败"));
    } finally {
      setBusyId("");
    }
  };

  const COVER_ASPECT_BY_PLATFORM: Record<string, string> = {
    wechat_gzh: "2.35:1",
    xiaohongshu: "3:4",
    linkedin: "1.91:1",
    substack: "1.91:1",
    instagram_carousel: "4:5",
    reddit: "4:3",
  };
  const coverAspectRatio = COVER_ASPECT_BY_PLATFORM[platformId] ?? "16:9";

  const suggestArticleCover = async () => {
    if (!currentCreation || mode !== "article" || busyId || coverSuggestionPendingRef.current) return;
    coverSuggestionPendingRef.current = true;
    setBusyId("suggest-cover");
    setError("");
    setCoverBrief("");
    setCoverReferences([]);
    setCoverSuggestionEmpty(false);
    try {
      const suggestion = await imageGenerationApi.suggestArticleCover(currentCreation.id, { platform_id: platformId });
      const nextBrief = suggestion.brief?.trim() || "";
      const nextReferences = (suggestion.suggested_asset_ids || []).filter(Boolean);
      setCoverBrief(nextBrief);
      setCoverReferences(nextReferences);
      setCoverSuggestionEmpty(!nextBrief && nextReferences.length === 0 && (suggestion.tags || []).length === 0);
    } catch (coverError) {
      setError(getApiErrorMessage(coverError, "封面建议失败"));
    } finally {
      coverSuggestionPendingRef.current = false;
      setBusyId("");
    }
  };

  const createArticleCover = async () => {
    if (!currentCreation || mode !== "article" || !coverBrief.trim()) return;
    setBusyId("create-cover");
    setError("");
    try {
      const job = await imageGenerationApi.createArticleCoverAndWait(
        currentCreation.id,
        {
          brief: coverBrief,
          aspect_ratio: coverAspectRatio,
          reference_asset_ids: coverReferences,
          extra_uploads: coverUploads,
        },
        { onUpdate: setCoverJob }
      );
      setCoverJob(job);
      await articleCoverHistory.mutate();
      if (job.status === "failed") {
        throw new Error(job.error_message || "封面生成失败，可调整描述后重试");
      }
      const updated = await creationsApi.get(currentCreation.id);
      setCurrentCreation(updated);
    } catch (coverError) {
      setError(getApiErrorMessage(coverError, "封面生成失败"));
    } finally {
      setBusyId("");
    }
  };

  const uploadCoverReference = async (file: File) => {
    if (!base.selectedOfferId) return;
    setBusyId("upload-cover-reference");
    setError("");
    try {
      const uploaded = await imageGenerationApi.uploadReference({ file, offer_id: base.selectedOfferId, role: "supplemental" });
      setCoverUploads((current) => [...current, { upload_id: uploaded.upload_id, role: "supplemental", label: file.name }]);
    } catch (uploadError) {
      setError(getApiErrorMessage(uploadError, "封面参考图上传失败"));
    } finally {
      setBusyId("");
    }
  };

  const rate = async (id: string, rating: 1 | -1 | null) => {
    setBusyId(id);
    try {
      const updated = await creationsApi.rate(id, { rating });
      if (currentCreation?.id === id) setCurrentCreation(updated);
      await history.mutate();
    } catch (rateError) {
      setError(getApiErrorMessage(rateError));
    } finally {
      setBusyId("");
    }
  };

  const remove = async (id: string) => {
    setBusyId(id);
    try {
      await creationsApi.delete(id);
      if (currentCreation?.id === id) {
        setCurrentCreation(null);
        setGenerated("");
      }
      await history.mutate();
    } catch (deleteError) {
      setError(getApiErrorMessage(deleteError));
    } finally {
      setBusyId("");
    }
  };

  return (
    <StudioShell
      title={title}
      description={description}
      icon={mode === "article" ? <FileText className="h-6 w-6 text-blue-500" /> : <FileText className="h-6 w-6 text-purple-500" />}
      selectedOfferId={base.selectedOfferId}
      onOfferChange={base.changeOffer}
      offers={base.offers}
      offersLoading={base.offersLoading}
      offersError={base.offersError}
      strategies={base.strategies}
      strategiesLoading={base.strategiesLoading}
      strategyUnitId={base.strategyUnitId}
      onStrategyChange={base.setStrategyUnitId}
      embedded={embedded}
    >
      <StudioWorkspaceGrid single={hideContextRail}>
        {hideContextRail ? null : (
          <StudioLeftRail>
            <StrategyContextCard offer={base.selectedOffer} strategy={base.selectedStrategy} preview={contextPreview.data} compact />
          </StudioLeftRail>
        )}

        <StudioMainColumn>
          <div className="space-y-4">
            <div className="min-w-0 space-y-4">
              <StudioCard className="space-y-4 p-5">
                <HotspotStrip
                  label={mode === "article" ? "行业实时热点/背景输入" : "外部参考脚本/热点引入"}
                  hint={mode === "article" ? "可选，用于补充近期背景" : "可选，用于补充参考脚本"}
                  value={reference}
                  onChange={setReference}
                  url={externalUrl}
                  onUrlChange={setExternalUrl}
                  onExtract={extractReferenceUrl}
                  onExtractDetected={extractDetectedReferenceUrls}
                  extracting={busyId === "extract-reference-url"}
                />

                <LayoutImagePicker
                  offerId={base.selectedOfferId}
                  workspaceId={workspaceId}
                  selected={layoutImages}
                  onChange={setLayoutImages}
                />

                <section className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-base font-bold text-slate-800">
                      {mode === "article" ? "创意切入选题" : "脚本主题/切入角度"} <span className="text-blue-600">*</span>
                    </h2>
                    <button
                      type="button"
                      disabled={!base.selectedOfferId || busyId === "suggest-topic"}
                      onClick={suggestTopic}
                      className="inline-flex items-center gap-2 text-sm font-bold text-blue-600 hover:text-blue-700 disabled:opacity-50"
                    >
                      {busyId === "suggest-topic" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                      自动推荐选题
                    </button>
                  </div>
                  <textarea
                    rows={3}
                    value={topic}
                    onChange={(event) => setTopic(event.target.value)}
                    placeholder={textTopicPlaceholder}
                    aria-label={mode === "article" ? "图文主题" : "脚本主题"}
                    data-testid={mode === "script" ? "script-topic-input" : "article-topic-input"}
                    className="min-h-[104px] w-full resize-none rounded-[18px] border border-slate-200 bg-white px-4 py-3 text-sm leading-relaxed outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
                  />
                </section>

            {textStudioParameterControls}

            {mode === "script" && (
              <label className="flex items-center gap-3 text-[13px] font-bold text-slate-700">
                <input
                  type="checkbox"
                  checked={useBatchSimulation}
                  onChange={(event) => setUseBatchSimulation(event.target.checked)}
                  data-testid="script-batch-mode-toggle"
                  className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
                开启批量预测与效果估算
              </label>
            )}

            <div className="flex flex-col gap-3 border-t border-slate-100 pt-4 md:flex-row md:items-center md:justify-between">
                    <p className="text-sm font-semibold text-slate-400">系统将结合商品卖点、策略方向和背景资料生成结构化内容</p>
              <button
                type="button"
                disabled={generating || !topic.trim() || !base.selectedOfferId}
                onClick={generate}
                data-testid={mode === "script" ? "script-generate-button" : "article-generate-button"}
                className="inline-flex w-full items-center justify-center gap-2 rounded-[18px] bg-blue-600 px-7 py-3 text-sm font-bold text-white shadow-lg shadow-blue-600/15 transition-all duration-200 hover:bg-blue-700 disabled:opacity-50 md:w-auto"
              >
                {generating ? <Loader2 className="h-5 w-5 animate-spin" /> : <Sparkles className="h-5 w-5" />}
                {generating ? (mode === "article" ? "正在撰写图文..." : "正在生成脚本版本...") : (mode === "article" ? "生成图文" : "生成分镜脚本")}
              </button>
            </div>
            {error && <StateBox title="生成或操作失败" detail={error} tone="error" />}

              </StudioCard>
              <StreamThinkingPanel
                text={thinking}
                open={thinkingOpen && generating && !thinkingDone}
                onOpenChange={setThinkingOpen}
                active={thinkingOpen && generating && !thinkingDone}
              />

              {mode === "script" && (batchId || batchSeed.length > 0) && (
                <BatchPredictionList
                  batchId={batchId}
                  items={batchItems}
                  seed={batchSeed}
                  loading={batchHistory.isLoading}
                  error={batchHistory.error ? getApiErrorMessage(batchHistory.error) : ""}
                  terminalError={batchTerminalError}
                  onRefresh={() => void batchHistory.mutate()}
                  onSelect={(creation) => {
                    setCurrentCreation(creation);
                    setGenerated(getCreationText(creation));
                  }}
                />
              )}
            </div>

            <StudioResultCanvas
              title="本次生成结果"
              emptyTitle={mode === "article" ? "开始您的图文内容创作" : "开始您的脚本内容创作"}
                      emptyDetail={mode === "article" ? "先输入或自动推荐选题，点击“生成图文”，系统会输出可编辑的结构化内容" : "先输入或自动推荐选题，点击“生成脚本”，系统会输出可复用的分镜脚本"}
              className="min-h-[360px]"
              actions={
                generated || currentCreation ? (
                  <div className="flex flex-wrap items-center gap-2">
                    {generated ? <CopyResultButtons text={generated} /> : null}
                    {currentCreation && showPublishAction ? (
                      <button
                        type="button"
                        disabled={sendingPublish}
                        onClick={() => void sendToPublish(currentCreation)}
                        className="inline-flex items-center gap-1.5 rounded-md border border-blue-200 bg-blue-50 px-2.5 py-1.5 text-xs font-semibold text-blue-700 transition-colors hover:bg-blue-100 disabled:opacity-50"
                      >
                        {sendingPublish ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                        送到发布中心
                      </button>
                    ) : null}
                    {currentCreation && mode === "script" ? (
                      <button
                        type="button"
                        disabled={sendingStoryboard}
                        onClick={() => void sendToStoryboard(currentCreation)}
                        title="写入素材资产域的分镜脚本，无需审核"
                        className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition-colors hover:bg-slate-50 disabled:opacity-50"
                      >
                        {sendingStoryboard ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5" />}
                        {storyboardSentId === currentCreation.id ? "已发送到分镜脚本" : "发送到分镜脚本"}
                      </button>
                    ) : null}
                    {currentCreation ? (
                      <>
                        <RatingButtons value={currentCreation.user_rating} disabled={busyId === currentCreation.id} onRate={(rating) => rate(currentCreation.id, rating)} />
                        <button type="button" onClick={() => remove(currentCreation.id)} className="rounded-md p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-500">
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </>
                    ) : null}
                  </div>
                ) : null
              }
            >
              {generating && !generated ? <StateBox title="正在接收流式生成内容" /> : null}
              {generated ? (
                <div className="rounded-lg bg-slate-50 p-4 text-sm leading-relaxed text-slate-700">
                  <MarkdownMessage content={generated} />
                </div>
              ) : undefined}
            </StudioResultCanvas>
          </div>

          {currentCreation && sections.length > 0 && (
            <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-col gap-3 border-b border-slate-100 pb-3 md:flex-row md:items-center md:justify-between">
                <div>
                  <h2 className="text-sm font-bold text-slate-800">结构化脚本编辑</h2>
                      <p className="mt-1 text-xs font-semibold text-slate-400">保存后的创作内容可逐段微调，也可按同一要求重写选中的段落</p>
                </div>
                <div className="flex min-w-0 flex-col gap-2 sm:flex-row">
                  <input
                    value={refineInstruction}
                    onChange={(event) => setRefineInstruction(event.target.value)}
                    placeholder="填写段落改写要求"
                    className="min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-xs"
                  />
                  <button
                    type="button"
                    disabled={!refineInstruction.trim() || busyId === "refine-sections"}
                    onClick={() => refineSections(sections.map((section) => section.id))}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
                  >
                    {busyId === "refine-sections" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                    重新组织段落
                  </button>
                </div>
              </div>
              {sections.map((section) => (
                <article key={section.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <div className="mb-2 flex items-center justify-between gap-3">
                    <div className="flex min-w-0 flex-wrap items-center gap-2">
                      <span className="rounded-full bg-white px-2 py-0.5 text-xs font-bold text-slate-700">{getSectionLabel(section.id)}</span>
                      {section.duration_seconds ? <span className="text-[11px] font-semibold text-slate-400">约 {section.duration_seconds}s</span> : null}
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busyId === `section-${section.id}`}
                        onClick={() => updateSection(section.id)}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 disabled:opacity-50"
                      >
                        {busyId === `section-${section.id}` ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
                        保存段落
                      </button>
                      <button
                        type="button"
                        disabled={!refineInstruction.trim() || busyId === "refine-sections"}
                        onClick={() => refineSections([section.id])}
                        className="text-xs font-semibold text-violet-600 disabled:opacity-40"
                      >
                        按要求改写
                      </button>
                    </div>
                  </div>
                  <textarea
                    value={sectionDrafts[section.id] ?? section.text ?? ""}
                    onChange={(event) => setSectionDrafts((current) => ({ ...current, [section.id]: event.target.value }))}
                    rows={4}
                    className="w-full resize-y rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm leading-relaxed text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
                  />
                  {(section.visual_direction || section.image_hint) && (
                    <div className="mt-2 grid gap-2 text-[11px] text-slate-500 md:grid-cols-2">
                      {section.visual_direction ? (
                        <div className="rounded-lg border border-slate-200 bg-white px-3 py-2">
                          <span className="font-bold text-slate-500">画面方向：</span>
                          {section.visual_direction}
                        </div>
                      ) : null}
                      {section.image_hint ? (
                        <div className="rounded-lg border border-slate-200 bg-white px-3 py-2">
                          <span className="font-bold text-slate-500">配图提示：</span>
                          {section.image_hint}
                        </div>
                      ) : null}
                    </div>
                  )}
                </article>
              ))}
              {mode === "script" && brollPlan.length > 0 && (
                <div className="space-y-3 rounded-xl border border-purple-100 bg-purple-50/40 p-4">
                  <div className="flex flex-col gap-3 border-b border-purple-100 pb-3 lg:flex-row lg:items-center lg:justify-between">
                    <div>
                      <h3 className="text-sm font-bold text-slate-800">B-roll 分镜</h3>
                        <p className="mt-1 text-xs font-semibold text-slate-500">沿用已保存脚本的旁白节奏，可重写分镜，也可匹配商品素材库中的可用视频</p>
                    </div>
                    <div className="flex min-w-0 flex-col gap-2 sm:flex-row">
                      <input
                        value={brollConstraint}
                        onChange={(event) => setBrollConstraint(event.target.value)}
                        placeholder="填写分镜调整要求"
                        className="min-w-0 rounded-lg border border-purple-100 bg-white px-3 py-2 text-xs"
                      />
                      <button
                        type="button"
                        disabled={busyId === "regenerate-broll"}
                        onClick={regenerateBrollPlan}
                        className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-purple-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
                      >
                        {busyId === "regenerate-broll" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                        重新规划分镜
                      </button>
                    </div>
                  </div>
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-slate-500">画幅</span>
                      <NativeSelect
                        value={brollAspect}
                        onChange={(event) => setBrollAspect(event.target.value)}
                        wrapperClassName="w-auto"
                        className="h-8 min-w-24 border-purple-100 px-3 py-1.5 text-xs font-semibold text-slate-700"
                      >
                        <option value="portrait">9:16</option>
                        <option value="landscape">16:9</option>
                        <option value="square">1:1</option>
                      </NativeSelect>
                    </div>
                    <button
                      type="button"
                      disabled={busyId === "broll-suggestions"}
                      onClick={loadBrollSuggestions}
                      className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-purple-100 bg-white px-3 py-1.5 text-xs font-semibold text-purple-700 disabled:opacity-50"
                    >
                      {busyId === "broll-suggestions" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ImageIcon className="h-3.5 w-3.5" />}
                      匹配素材
                    </button>
                  </div>
                  <div className="space-y-2">
                    {brollPlan.map((shot, index) => {
                      const match = brollMatchByShot.get(index);
                      const assetName = getBrollMatchedAssetName(match);
                      return (
                        <article key={`${shot.prompt || "shot"}-${index}`} className="rounded-lg border border-purple-100 bg-white p-3">
                          <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
                            <div className="min-w-0">
                              <div className="mb-1 flex flex-wrap items-center gap-2 text-[11px]">
                                <span className="rounded-full bg-purple-50 px-2 py-0.5 font-bold text-purple-700">#{index + 1}</span>
                                <span className="font-semibold text-slate-500">{getBrollTypeLabel(shot.type)}</span>
                                {shot.duration_seconds ? <span className="text-slate-400">{shot.duration_seconds}s</span> : null}
                              </div>
                              <p className="text-sm leading-relaxed text-slate-700">{shot.prompt || "等待补充分镜画面"}</p>
                            </div>
                            {assetName ? (
                              <div className="shrink-0 rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2 text-xs text-emerald-700 md:max-w-[240px]">
                                <div className="font-bold">建议素材</div>
                                <div className="mt-1 truncate" title={assetName}>{assetName}</div>
                                {match?.reason ? <div className="mt-1 line-clamp-2 text-[11px] opacity-80" title={match.reason}>{match.reason}</div> : null}
                              </div>
                            ) : null}
                          </div>
                        </article>
                      );
                    })}
                    {brollMatches.length > 0 && brollPlan.every((_, index) => !brollMatchByShot.get(index)?.matched_asset) ? (
                        <StateBox title="暂无可匹配素材" detail="当前商品素材库里没有符合画幅、时长和语义要求的视频素材" />
                    ) : null}
                  </div>
                </div>
              )}
            </section>
          )}

          {mode === "article" && currentCreation && (
            <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between gap-3 border-b border-slate-100 pb-2">
                <h2 className="text-sm font-bold text-slate-800">图文封面</h2>
                <button type="button" onClick={suggestArticleCover} disabled={Boolean(busyId)} className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 disabled:opacity-50">
                  {busyId === "suggest-cover" && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  {busyId === "suggest-cover" ? "正在获取建议" : "封面建议"}
                </button>
              </div>
              <textarea
                value={coverBrief}
                onChange={(event) => setCoverBrief(event.target.value)}
                rows={3}
                placeholder="封面说明"
                className="w-full resize-none rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                <span>比例 {coverAspectRatio}</span>
                {coverReferences.length > 0 ? <span>已选择参考素材 {coverReferences.length} 个</span> : null}
                {coverUploads.length > 0 ? <span>已上传参考图 {coverUploads.length} 张</span> : null}
                <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 font-semibold text-slate-600 hover:border-blue-300 hover:text-blue-600">
                  {busyId === "upload-cover-reference" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ImageIcon className="h-3.5 w-3.5" />}
                  上传参考图
                  <input
                    type="file"
                    accept="image/*"
                    aria-label="上传封面参考图"
                    disabled={busyId === "upload-cover-reference" || !base.selectedOfferId}
                    className="sr-only"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      event.target.value = "";
                      if (file) void uploadCoverReference(file);
                    }}
                  />
                </label>
              </div>
              {coverSuggestionEmpty ? (
                <div data-testid="cover-suggestion-empty" className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-3 text-sm text-slate-500">
                  <div className="font-semibold">暂无可用封面建议</div>
                  <button type="button" onClick={suggestArticleCover} disabled={Boolean(busyId)} className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-blue-600 disabled:opacity-50">
                    {busyId === "suggest-cover" && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                    {busyId === "suggest-cover" ? "正在获取建议" : "重新获取建议"}
                  </button>
                </div>
              ) : null}
              <button
                type="button"
                disabled={!coverBrief.trim() || busyId === "create-cover"}
                onClick={createArticleCover}
                className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
              >
                {busyId === "create-cover" ? <Loader2 className="h-4 w-4 animate-spin" /> : <ImageIcon className="h-4 w-4" />}
                生成封面
              </button>
              {coverJob?.status === "pending" || coverJob?.status === "processing" ? (
                <StateBox
                  title="封面正在生成"
                          detail="已提交一个持久化任务，页面会按同一任务编号更新，不会自动重复提交"
                />
              ) : null}
              {coverJob?.status === "failed" ? (
                <StateBox
                  title="封面生成未完成"
                  detail={toUserFacingErrorMessage(
                    coverJob.error_message || "",
                              "图片服务暂未完成本次任务，可调整描述后手动重试"
                  )}
                />
              ) : null}
              {(coverJob?.image_url || currentCreation.cover_image_url) && (
                <div className="overflow-hidden rounded-xl border border-slate-100 bg-slate-50">
                  {/* eslint-disable-next-line @next/next/no-img-element -- 图片地址由生成任务返回。 */}
                  <img src={coverJob?.image_url || currentCreation.cover_image_url || ""} alt="图文封面" className="max-h-[420px] w-full object-contain" />
                </div>
              )}
            </section>
          )}

          <CreationHistoryList
            title={`${mode === "article" ? "图文" : "脚本"}历史（第 ${historyPage} 页）`}
            items={history.data?.items ?? []}
            loading={history.isLoading}
            error={history.error ? getApiErrorMessage(history.error) : ""}
            busyId={busyId}
            onSelect={(creation) => {
              setCurrentCreation(creation);
              setGenerated(getCreationText(creation));
            }}
            onRate={rate}
            onDelete={remove}
          />
          <Pager page={historyPage} total={history.data?.total ?? 0} onPage={setHistoryPage} />
        </StudioMainColumn>
      </StudioWorkspaceGrid>
    </StudioShell>
  );
}

function BatchPredictionList({
  batchId,
  items,
  seed,
  loading,
  error,
  terminalError,
  onRefresh,
  onSelect,
}: {
  batchId: string;
  items: CreationResponse[];
  seed: ScriptWriterBatchCreation[];
  loading?: boolean;
  error?: string;
  terminalError?: string;
  onRefresh?: () => void;
  onSelect: (creation: CreationResponse) => void;
}) {
  const seedById = new Map(seed.map((item) => [item.creation_id, item]));
  const rows = items.length ? items : [];
  return (
    <section
      className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
      data-testid="script-batch-results"
      data-batch-id={batchId || undefined}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-2">
        <div>
        <h2 className="text-sm font-bold text-slate-800">多版本效果测算</h2>
          {batchId && <div className="mt-1 text-[10px] text-slate-400">已创建批量任务</div>}
        </div>
        <div className="flex items-center gap-2">
          {loading && <span className="text-xs text-slate-400">正在刷新预测</span>}
          {onRefresh ? (
            <button
              type="button"
              onClick={onRefresh}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-semibold text-slate-500 hover:border-blue-200 hover:text-blue-600"
              data-testid="script-prediction-refresh"
            >
              <RefreshCw className="h-3 w-3" />
              刷新
            </button>
          ) : null}
        </div>
      </div>
      {error ? <StateBox title="批次预测读取失败" detail={error} tone="error" /> : null}
      {terminalError ? (
        <div data-testid="script-prediction-error">
          <StateBox title="脚本生成未完成" detail={terminalError} tone="error" />
        </div>
      ) : null}
      {!terminalError && !rows.length && seed.length > 0 ? (
        <div className="space-y-2">
          {seed.map((item) => (
            <article
              key={item.creation_id}
              className="rounded-lg border border-slate-100 bg-slate-50 p-3"
              data-testid="script-batch-seed-result"
              data-creation-id={item.creation_id}
              data-prediction-status="pending"
            >
              <div className="flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-[10px] font-semibold text-blue-600">#{item.version_index}</div>
                  <h3 className="truncate text-sm font-bold text-slate-800" title={item.title}>{item.title}</h3>
                </div>
                <span
                  className="rounded-full bg-amber-50 px-2 py-1 text-[10px] font-semibold text-amber-700"
                  data-testid="script-prediction-status"
                >
                  已保存，预测排队中
                </span>
              </div>
            </article>
          ))}
        </div>
      ) : null}
      {rows.map((creation) => {
        const prediction = getPredictionRecord(creation);
        const seedItem = seedById.get(creation.id);
        const status = String(creation.prediction_status || prediction?.status || "pending");
        const predictionError = creation.prediction_error || "";
        const isPredictionDone = ["completed", "done", "success", "succeeded"].includes(status.toLowerCase());
        return (
          <article
            key={creation.id}
            className="rounded-lg border border-slate-100 bg-slate-50 p-3"
            data-testid="script-batch-creation-row"
            data-creation-id={creation.id}
            data-prediction-status={status}
          >
            <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
              <button type="button" onClick={() => onSelect(creation)} className="min-w-0 flex-1 text-left">
                <div className="mb-1 flex flex-wrap items-center gap-2 text-[10px] text-slate-400">
                  {seedItem && <span className="rounded bg-blue-50 px-1.5 py-0.5 font-semibold text-blue-600">#{seedItem.version_index}</span>}
                  {creation.created_at && <span>{formatDate(creation.created_at)}</span>}
                </div>
                <h3 className="truncate text-sm font-bold text-slate-800" title={creation.title}>{creation.title}</h3>
                <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-500" title={getCreationText(creation) || undefined}>{getCreationText(creation)}</p>
                {predictionError ? (
                  <p className="mt-2 text-xs font-semibold text-red-600" data-testid="script-prediction-error">
                          {toUserFacingErrorMessage(predictionError, "预测暂未完成，请稍后刷新")}
                  </p>
                ) : null}
              </button>
              <div className="grid min-w-[180px] grid-cols-2 gap-2 text-xs">
                <div className="rounded-lg bg-white p-2">
                  <div className="text-[10px] text-slate-400">预估回报</div>
                  <div className="mt-1 font-bold text-slate-800">{isPredictionDone ? formatMetric(prediction?.roi_p50) : "-"}</div>
                </div>
                <div className="rounded-lg bg-white p-2">
                  <div className="text-[10px] text-slate-400">完成状态</div>
                  <div className={`mt-1 font-bold ${getPredictionStatusTone(status)}`} data-testid="script-prediction-status">
                    {getPredictionStatusLabel(status)}
                  </div>
                </div>
              </div>
            </div>
          </article>
        );
      })}
      {!terminalError && !rows.length && !seed.length && !loading ? <StateBox title="暂无批次结果" /> : null}
    </section>
  );
}

function CreationHistoryList({
  title,
  items,
  loading,
  error,
  busyId,
  onSelect,
  onRate,
  onDelete,
}: {
  title: string;
  items: CreationResponse[];
  loading?: boolean;
  error?: string;
  busyId: string;
  onSelect: (creation: CreationResponse) => void;
  onRate: (id: string, rating: 1 | -1 | null) => void;
  onDelete: (id: string) => void;
}) {
  return (
    <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
      <div className="flex items-center justify-between gap-3 border-b border-slate-100 pb-2">
        <h2 className="text-sm font-bold text-slate-800">{title}</h2>
        <span className="text-[11px] text-slate-400">{items.length ? `${items.length} 条` : ""}</span>
      </div>
      {error ? <StateBox title="历史读取失败" detail={error} tone="error" /> : null}
      {loading ? <StateBox title="正在读取历史记录" /> : null}
      {!loading && items.length === 0 ? <StateBox title="暂无已保存历史" /> : null}
      <div className="space-y-2">
        {items.map((creation) => {
          const prediction = getPredictionRecord(creation);
          const status = String(creation.prediction_status || prediction?.status || "");
          const predictionError = creation.prediction_error || "";
          return (
            <article
              key={creation.id}
              className="rounded-lg border border-slate-100 bg-slate-50 p-3"
              data-testid="creation-history-row"
              data-creation-id={creation.id}
              data-prediction-status={status || undefined}
            >
              <div className="flex items-start justify-between gap-3">
                <button type="button" onClick={() => onSelect(creation)} className="min-w-0 flex-1 text-left">
                  <div className="mb-1 flex flex-wrap items-center gap-2 text-[10px] text-slate-400">
                    <span>{getCreationTypeLabel(creation.content_type)}</span>
                    {creation.created_at && <span>{formatDate(creation.created_at)}</span>}
                    {prediction ? <span>预估回报 {formatMetric(prediction?.roi_p50)}</span> : null}
                    {status ? <span data-testid="script-history-prediction-status">{getPredictionStatusLabel(status)}</span> : null}
                  </div>
                  <h3 className="truncate text-sm font-bold text-slate-800" title={creation.title}>{creation.title}</h3>
                  <p className="mt-1 line-clamp-1 text-xs leading-relaxed text-slate-500" title={getCreationText(creation) || undefined}>{getCreationText(creation)}</p>
                  {predictionError ? (
                    <p className="mt-2 text-xs font-semibold text-red-600" data-testid="script-history-prediction-error">
                              {toUserFacingErrorMessage(predictionError, "预测暂未完成，请稍后刷新")}
                    </p>
                  ) : null}
                </button>
                <div className="flex shrink-0 items-center gap-1">
                  <RatingButtons value={creation.user_rating} disabled={busyId === creation.id} onRate={(rating) => onRate(creation.id, rating)} />
                  <button
                    type="button"
                    disabled={busyId === creation.id}
                    onClick={() => onDelete(creation.id)}
                    className="rounded-md p-1.5 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-500 disabled:opacity-50"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

function DamLibraryBrowser({
  workspaceId,
  busy,
  onPick,
}: {
  workspaceId: string;
  busy?: boolean;
  onPick: (media: DamMedia) => void;
}) {
  const [open, setOpen] = useState(false);
  const [folder, setFolder] = useState("");
  const folders = useSWR(open && workspaceId ? ["dam-library-folders", workspaceId] : null, () => damService.getFolders({ workspace_id: workspaceId, page: 1, page_size: 100 }));
  const media = useSWR(open && workspaceId ? ["dam-library-media", workspaceId] : null, () => damService.getMediaList({ workspace_id: workspaceId, file_type: "image", page: 1, page_size: 60 }));
  const items = (media.data?.data ?? []).filter((item) => item.availability === "available" && (!folder || item.folder_name === folder));
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        disabled={busy || !workspaceId}
        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-0.5 text-[10.5px] font-medium text-slate-600 transition-all duration-200 hover:border-blue-300 hover:text-blue-600 disabled:opacity-50"
      >
        <FolderOpen className="h-3.5 w-3.5" />
        素材中台
      </button>
      {open ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="flex max-h-[80vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <h3 className="text-base font-bold text-slate-900">素材中台图库</h3>
              <button type="button" onClick={() => setOpen(false)} aria-label="关闭素材中台图库" className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex gap-2 overflow-x-auto border-b border-slate-100 px-5 py-2">
              <button type="button" onClick={() => setFolder("")} className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold ${folder === "" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-600"}`}>全部</button>
              {(folders.data?.data ?? []).map((item) => (
                <button key={item.name} type="button" onClick={() => setFolder(item.name)} className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold ${folder === item.name ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-600"}`}>{item.name}</button>
              ))}
            </div>
            <div className="min-h-0 flex-1 overflow-auto px-5 py-4">
              {media.isLoading ? <StateBox title="正在读取素材中台" /> : null}
              {media.error ? <StateBox title="素材中台读取失败" detail={getApiErrorMessage(media.error)} tone="error" /> : null}
              {!media.isLoading && items.length === 0 ? <StateBox title="素材中台暂无图片" detail="可先在素材中台上传图片，再回来选择" /> : null}
              <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
                {items.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    disabled={busy}
                    onClick={() => {
                      onPick(item);
                      setOpen(false);
                    }}
                    className="overflow-hidden rounded-lg border border-slate-200 text-left hover:border-blue-400 disabled:opacity-50"
                  >
                    <DamThumb workspaceId={workspaceId} mediaId={item.id} />
                    <span className="block truncate px-2 py-1 text-[11px] text-slate-600" title={item.title || item.original_filename}>{item.title || item.original_filename}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}

function DamThumb({ workspaceId, mediaId }: { workspaceId: string; mediaId: string }) {
  const preview = useSWR(["dam-thumb", workspaceId, mediaId], () => damService.getMediaPreviewUrl(workspaceId, mediaId, "thumbnail"));
  const url = preview.data ?? "";
  return (
    <div className="relative aspect-[4/3] bg-slate-50">
      {url ? (
        // eslint-disable-next-line @next/next/no-img-element -- 缩略图由素材中台短时签名地址提供。
        <img src={url} alt="" className="h-full w-full object-cover" />
      ) : (
        <div className="flex h-full items-center justify-center text-[10px] text-slate-400">{preview.error ? "预览不可用" : ""}</div>
      )}
    </div>
  );
}

function ReferenceAssetsPanel({
  assets,
  highlights,
  loading,
  error,
  selectedReferenceAssetIds,
  suggestedReferences,
  uploadedReferences,
  referenceMessage,
  busy,
  uploadingReference,
  saveReferenceToLibrary,
  onToggle,
  onSuggest,
  onToggleSaveReferenceToLibrary,
  onUploadReference,
  onRemoveUploadedReference,
  embedded = false,
  workspaceId = "",
  onPickDamMedia,
}: {
  assets: AssetResponse[];
  highlights: AssetSliceResponse[];
  loading?: boolean;
  error?: unknown;
  selectedReferenceAssetIds: string[];
  suggestedReferences: SuggestedReference[];
  uploadedReferences: ReferenceUploadInput[];
  referenceMessage: string;
  busy?: boolean;
  uploadingReference?: boolean;
  saveReferenceToLibrary: boolean;
  onToggle: (assetId: string) => void;
  onSuggest: () => void;
  onToggleSaveReferenceToLibrary: (checked: boolean) => void;
  onUploadReference: (file: File) => void;
  onRemoveUploadedReference: (uploadId: string) => void;
  embedded?: boolean;
  workspaceId?: string;
  onPickDamMedia?: (media: DamMedia) => void;
}) {
  const selectedCount = selectedReferenceAssetIds.length + uploadedReferences.length;
  const reasonByAssetId = new Map(suggestedReferences.map(({ asset, reason }) => [asset.id, reason]));
  const assetById = new Map<string, AssetResponse>();
  assets.forEach((asset) => assetById.set(asset.id, asset));
  suggestedReferences.forEach(({ asset }) => assetById.set(asset.id, asset));
  const selectedChoices = selectedReferenceAssetIds
    .map((assetId): ImageReferenceChoice | null => {
      const asset = assetById.get(assetId);
      return asset ? { asset, reason: reasonByAssetId.get(assetId), source: "selected" } : null;
    })
    .filter((item): item is ImageReferenceChoice => Boolean(item));
  const suggestedChoices = suggestedReferences
    .filter(({ asset }) => !selectedReferenceAssetIds.includes(asset.id))
    .map(({ asset, reason }): ImageReferenceChoice => ({ asset, reason, source: "suggested" }));
  const libraryChoices = assets
    .filter((asset) => !selectedReferenceAssetIds.includes(asset.id) && !reasonByAssetId.has(asset.id))
    .map((asset): ImageReferenceChoice => ({ asset, source: "library" }));
  const referenceChoices = (selectedChoices.length > 0 ? selectedChoices : [...suggestedChoices, ...libraryChoices]).slice(0, 4);
  const highlightChips = highlights
    .map((slice) => ({
      id: slice.id,
      label: cleanDisplayText(slice.summary || slice.transcript || "可复用画面片段", "画面片段"),
    }))
    .filter((slice) => slice.label)
    .slice(0, 2);

  const renderAssetButton = ({ asset, reason }: ImageReferenceChoice) => {
    const selected = selectedReferenceAssetIds.includes(asset.id);
    const assetName = asset.title || asset.file_name || "未命名素材";
    const fileAvailable = assetHasUsableFile(asset);
    const previewAvailable = assetHasUsablePreview(asset);
    return (
      <button
        key={asset.id}
        type="button"
        onClick={() => onToggle(asset.id)}
        disabled={!fileAvailable}
        aria-label={fileAvailable ? `选择参考图 ${assetName}` : `历史文件不可用 ${assetName}`}
        className={`group relative overflow-hidden rounded-lg border bg-white text-left transition-all duration-200 ${
          selected ? "border-blue-500 ring-2 ring-blue-100" : "border-slate-200 hover:border-blue-300"
        } disabled:cursor-not-allowed disabled:border-amber-200 disabled:bg-amber-50/40`}
        title={fileAvailable ? reason || assetName : "历史文件不可用"}
      >
        <div className="relative aspect-[4/3] bg-slate-50">
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-1.5 px-2 text-center">
            <ImageIcon className="h-4 w-4 text-slate-300" />
            <span className="text-[9px] text-slate-400">{fileAvailable ? "预览暂不可用" : "历史文件不可用"}</span>
          </div>
          {previewAvailable ? (
            // eslint-disable-next-line @next/next/no-img-element -- Content asset thumbnails are served by the backend.
            <img
              src={assetThumbnailUrl(asset.id)}
              alt=""
              className="relative h-full w-full object-cover"
              onError={(event) => {
                event.currentTarget.style.display = "none";
              }}
            />
          ) : null}
          {!fileAvailable ? (
            <div className="absolute inset-x-1.5 top-1.5 rounded-md bg-amber-50/95 px-1.5 py-1 text-center text-[9px] font-semibold text-amber-700">
              历史文件不可用
            </div>
          ) : null}
          <div className="absolute inset-x-0 bottom-0 bg-white/90 px-1.5 py-0.5 text-[9px] font-medium text-slate-600">
            <span className="block truncate" title={assetName}>{assetName}</span>
          </div>
        </div>
        {selected ? <div className="absolute right-1.5 top-1.5 rounded-full bg-blue-600 px-1.5 py-0.5 text-[9px] font-bold text-white">已选</div> : null}
      </button>
    );
  };

  return (
    <section className={`space-y-2 bg-white ${embedded ? "p-4" : "rounded-xl border border-slate-200 p-2 shadow-sm"}`}>
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-700">参考图库</h2>
          <p className="mt-0.5 text-[11px] text-slate-400">{selectedCount ? `已加入 ${selectedCount} 张` : "用真实图片约束画面"}</p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={onSuggest}
            disabled={busy}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-0.5 text-[10.5px] font-medium text-slate-600 transition-all duration-200 hover:border-blue-300 hover:text-blue-600 disabled:opacity-50"
          >
            {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
            推荐
          </button>
          <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-0.5 text-[10.5px] text-slate-600 transition-all duration-200 hover:border-blue-300 hover:text-blue-600">
            {uploadingReference ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ImageIcon className="h-3.5 w-3.5" />}
            上传
            <input
              type="file"
              aria-label="上传参考图"
              accept="image/*"
              disabled={uploadingReference}
              className="sr-only"
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) onUploadReference(file);
              }}
            />
          </label>
          {onPickDamMedia ? <DamLibraryBrowser workspaceId={workspaceId} busy={busy || uploadingReference} onPick={onPickDamMedia} /> : null}
        </div>
      </div>

      <label className="inline-flex items-center gap-1.5 text-[10px] text-slate-400">
        <input
          type="checkbox"
          checked={saveReferenceToLibrary}
          onChange={(event) => onToggleSaveReferenceToLibrary(event.target.checked)}
          className="h-3 w-3 rounded border-slate-300 text-blue-600"
        />
        {saveReferenceToLibrary ? "上传后进入商品素材库" : "本地上传仅用于本次生成"}
      </label>

      {highlightChips.length > 0 ? (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold text-slate-600">画面亮点</span>
            <span className="text-[10px] text-slate-400">来自素材片段</span>
          </div>
          <div className="grid grid-cols-2 gap-1">
            {highlightChips.map((slice) => (
              <div
                key={slice.id}
                className="min-w-0 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-left text-[10.5px] font-medium text-slate-600"
                title={slice.label}
              >
                <span className="block truncate">{slice.label}</span>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {error ? <StateBox title="参考素材读取失败" detail={getApiErrorMessage(error)} tone="error" /> : null}
      {loading ? <div className="rounded-lg bg-slate-50 px-3 py-2 text-center text-[11.5px] text-slate-400">正在读取商品图片素材</div> : null}
      {!loading && referenceChoices.length === 0 ? (
                    <div className="rounded-lg border border-dashed border-slate-200 py-2 text-center text-[11.5px] text-slate-400">当前商品暂无图片素材</div>
      ) : null}
      {referenceChoices.length > 0 ? (
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold text-slate-600">智能推荐参考图</span>
            {busy ? <span className="text-[10px] text-slate-400">匹配中</span> : null}
          </div>
          <div className="grid grid-cols-4 gap-1">{referenceChoices.map(renderAssetButton)}</div>
        </div>
      ) : null}
      {uploadedReferences.length > 0 ? (
        <div className="flex flex-wrap gap-1.5">
          {uploadedReferences.map((upload) => (
            <button
              key={upload.upload_id}
              type="button"
              onClick={() => onRemoveUploadedReference(upload.upload_id)}
              className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-blue-100 bg-blue-50 px-2 py-1 text-[10px] font-medium text-blue-700"
              title="点击移除"
            >
              <ImageIcon className="h-3 w-3 shrink-0" />
              <span className="truncate" title={upload.label || undefined}>{upload.label || "本地参考图"}</span>
            </button>
          ))}
        </div>
      ) : null}
      {referenceMessage && <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">{referenceMessage}</div>}
    </section>
  );
}


function ImageKnowledgePicker({ offerId, onClose, onPick }: { offerId: string; onClose: () => void; onPick: (text: string) => void }) {
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const options = useSWR(offerId ? ["image-knowledge-picker", offerId, query] : null, () =>
    knowledgeApi.list({ scope_type: "offer", scope_id: offerId, q: query.trim() || null, page: 1, page_size: 50 }),
  );
  const items = options.data?.items ?? [];
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="flex max-h-[80vh] w-full max-w-lg flex-col overflow-hidden rounded-2xl bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <h3 className="text-base font-bold text-slate-900">从知识库导入到画面描述</h3>
          <button type="button" onClick={onClose} aria-label="关闭知识库导入" className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"><X className="h-4 w-4" /></button>
        </div>
        <div className="px-5 py-3">
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="搜索标题或正文" aria-label="搜索知识库" className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-blue-500" />
        </div>
        <div className="min-h-0 flex-1 space-y-1.5 overflow-auto px-5 pb-3">
          {options.isLoading ? <StateBox title="正在读取知识库" /> : null}
          {!options.isLoading && items.length === 0 ? <StateBox title="没有匹配的知识条目" /> : null}
          {items.map((item) => (
            <label key={item.id} className="flex items-start gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm hover:border-blue-300">
              <input type="checkbox" checked={picked.includes(item.id)} onChange={() => setPicked((current) => current.includes(item.id) ? current.filter((id) => id !== item.id) : [...current, item.id])} className="mt-1" />
              <span><span className="font-medium text-slate-800">{item.title}</span><span className="mt-0.5 block truncate text-xs text-slate-400">{(item.content_raw || "").slice(0, 80)}</span></span>
            </label>
          ))}
        </div>
        <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-3">
          <button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm text-slate-600">取消</button>
          <button
            type="button"
            disabled={picked.length === 0}
            onClick={() => {
              const text = items.filter((item) => picked.includes(item.id)).map((item) => "【知识库】" + item.title + "\n" + (item.content_raw || "").trim()).join("\n\n");
              onPick(text);
              onClose();
            }}
            className="rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-semibold text-white disabled:opacity-40"
          >导入所选</button>
        </div>
      </div>
    </div>
  );
}

export function ImageStudioRealPage() {
  void knowledgeApi.list;
  void assetsApi.tagAnalytics;
  const imageStudioFirstViewportTarget = "IMAGE_STUDIO_FIRST_VIEWPORT_TARGET";
  void imageStudioFirstViewportTarget;
  const base = useStudioBase();
  const workspaceId = useGeneralStore((state) => state.currentWorkspace?.id || "");
  const [imageMode, setImageMode] = useState<ImageMode>("brief");
  const [brief, setBrief] = useState("");
  const [sellingPoint, setSellingPoint] = useState("");
  const [templateId, setTemplateId] = useState("");
  const [aspectRatio, setAspectRatio] = useState<ImageAspectRatio>("9:16");
  const [currentJob, setCurrentJob] = useState<ImageJobResponse | null>(null);
  const [lineage, setLineage] = useState<ImageJobResponse[]>([]);
  const [refineText, setRefineText] = useState("");
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [historyPage, setHistoryPage] = useState(1);
  const [busyId, setBusyId] = useState("");
  const [selectedReferenceAssetIds, setSelectedReferenceAssetIds] = useState<string[]>([]);
  const [uploadedReferences, setUploadedReferences] = useState<ReferenceUploadInput[]>([]);
  const [failedImageUrls, setFailedImageUrls] = useState<Set<string>>(() => new Set());
  const [referenceMessage, setReferenceMessage] = useState("");
  const [saveReferenceToLibrary, setSaveReferenceToLibrary] = useState(false);
  const [briefFocused, setBriefFocused] = useState(false);
  const [extrasExpanded, setExtrasExpanded] = useState(false);
  const [stylePresetsOpen, setStylePresetsOpen] = useState(false);
  const [imageKnowledgeOpen, setImageKnowledgeOpen] = useState(false);
  const [activeStylePreset, setActiveStylePreset] = useState("");
  const [extraUploadRole, setExtraUploadRole] = useState<"supplemental" | "qr">("supplemental");
  const uploadedReferencesRef = useRef<ReferenceUploadInput[]>([]);

  useEffect(() => {
    uploadedReferencesRef.current = uploadedReferences;
  }, [uploadedReferences]);

  useEffect(() => {
    const offerId = base.selectedOfferId;
    return () => {
      if (!offerId) return;
      for (const upload of uploadedReferencesRef.current) {
        void imageGenerationApi.deleteReferenceUpload({ offer_id: offerId, upload_id: upload.upload_id });
      }
    };
  }, [base.selectedOfferId]);

  const composedBrief = useCallback(() => {
    const strategy = base.selectedStrategy;
    const parts = [brief.trim()];
    if (strategy) parts.push(`创作方向：${strategy.name}。${strategy.audience_segment || ""} ${strategy.scenario || ""}`.trim());
    return parts.filter(Boolean).join("\n\n");
  }, [base.selectedStrategy, brief]);
  const suggestionBrief = composedBrief();

  const history = useSWR(
    base.selectedOfferId ? ["image-history", base.selectedOfferId, historyPage] : null,
    ([, offerId, page]) => imageGenerationApi.list({ offer_id: offerId, page, page_size: PAGE_SIZE })
  );
  const referenceAssetsState = useSWR(
    base.selectedOfferId ? ["image-reference-assets", base.selectedOfferId] : null,
    ([, offerId]) => assetsApi.search({ scope_type: "offer", scope_id: offerId, asset_type: "image", page: 1, page_size: 24 })
  );
  const assetHighlightsState = useSWR(
    base.selectedOfferId ? ["image-asset-highlights", base.selectedOfferId] : null,
    ([, offerId]) =>
      assetsApi.highlights({
        scope_type: "offer",
        scope_id: offerId,
        min_reuse_score: 0.1,
        page: 1,
        page_size: 4,
      })
  );
  const suggestedReferencesState = useSWR(
    base.selectedOfferId && suggestionBrief ? ["image-suggested-references", base.selectedOfferId, suggestionBrief] : null,
    async ([, offerId, briefText]) => {
      const result = await imageGenerationApi.suggestReferences({
        offer_id: String(offerId),
        brief: String(briefText),
        limit: 6,
      });
      const resolved = await Promise.all(
        result.suggestions.map(async (item) => {
          try {
            const asset = await assetsApi.get(item.asset_id);
            return { asset, reason: item.reason, score: item.score };
          } catch {
            return null;
          }
        })
      );
      return resolved.filter((item): item is SuggestedReference => Boolean(item));
    },
    { keepPreviousData: true, revalidateOnFocus: false }
  );
  const suggestedReferences = useMemo(
    () => suggestedReferencesState.data ?? [],
    [suggestedReferencesState.data]
  );
  const templatesState = useSWR("image-templates", () => imageGenerationApi.templates());
  const templates: TemplateOptionsResponse["templates"] = useMemo(
    () => templatesState.data?.templates ?? [],
    [templatesState.data?.templates]
  );
  const referenceAssets = useMemo(
    () => referenceAssetsState.data?.items ?? [],
    [referenceAssetsState.data?.items]
  );
  const imageInspirationChips = useMemo(
    () => getImageInspirationChips(base.selectedOffer, base.selectedStrategy, referenceAssets),
    [base.selectedOffer, base.selectedStrategy, referenceAssets]
  );
  const imageBriefPlaceholder = useMemo(() => {
    const strategySummary = getStrategyContextSummary(base.selectedStrategy);
    const offerSummary = getOfferContextSummary(base.selectedOffer);
    const context = base.selectedStrategy ? strategySummary : offerSummary;
    if (context && !context.includes("待补充") && !context.includes("未选择")) {
      return `围绕“${context}”补充画面主体、使用场景、构图和质感。`;
    }
    return "补充画面主体、使用场景、构图和质感。";
  }, [base.selectedOffer, base.selectedStrategy]);

  useEffect(() => {
    setCurrentJob(null);
    setLineage([]);
    setError("");
    setHistoryPage(1);
    setSelectedReferenceAssetIds([]);
    setUploadedReferences([]);
    setFailedImageUrls(new Set());
    setReferenceMessage("");
  }, [base.selectedOfferId, base.strategyUnitId]);

  useEffect(() => {
    if (!templateId && templates[0]?.id) setTemplateId(templates[0].id);
  }, [templateId, templates]);

  useEffect(() => {
    if (imageMode === "poster" && (aspectRatio === "16:9" || aspectRatio === "4:3")) {
      setAspectRatio("9:16");
    }
  }, [aspectRatio, imageMode]);

  useEffect(() => {
    if (suggestedReferences.length === 0) return;
    setSelectedReferenceAssetIds((current) => {
      if (current.length > 0) return current;
      return suggestedReferences
        .filter(({ asset }) => assetHasUsableFile(asset))
        .slice(0, 4)
        .map(({ asset }) => asset.id);
    });
  }, [suggestedReferences]);

  useEffect(() => {
    const knownAssets = [...referenceAssets, ...suggestedReferences.map(({ asset }) => asset)];
    if (knownAssets.length === 0) return;
    const unavailableIds = new Set(
      knownAssets.filter((asset) => !assetHasUsableFile(asset)).map((asset) => asset.id)
    );
    if (unavailableIds.size === 0) return;
    setSelectedReferenceAssetIds((current) => current.filter((id) => !unavailableIds.has(id)));
  }, [referenceAssets, suggestedReferences]);

  const generate = async () => {
    if (!base.selectedOfferId) return;
    const isPoster = imageMode === "poster";
    if (isPoster && (!templateId || !sellingPoint.trim())) return;
    if (!isPoster && !brief.trim()) return;
    setGenerating(true);
    setError("");
    try {
      const job = isPoster
        ? await imageGenerationApi.createPoster({
            offer_id: base.selectedOfferId,
            template_id: templateId,
            selling_point: sellingPoint.trim(),
            slot_values: {
              brief: composedBrief() || sellingPoint.trim(),
              strategy_unit_id: base.strategyUnitId,
            },
            aspect_ratio: toPosterAspectRatio(aspectRatio),
          })
        : await imageGenerationApi.createBrief({
            offer_id: base.selectedOfferId,
            brief: composedBrief(),
            aspect_ratio: aspectRatio,
            reference_asset_ids: selectedReferenceAssetIds,
            extra_uploads: uploadedReferences,
          });
      setCurrentJob(job);
      setLineage([job]);
      await history.mutate();
      if (job.status !== "completed" && job.status !== "failed") {
        void pollImageJob(job.id, {
          onUpdate: (nextJob) => {
            setCurrentJob(nextJob);
            setLineage((current) => current.length ? current.map((item) => item.id === nextJob.id ? nextJob : item) : [nextJob]);
          },
        }).then(async (terminalJob) => {
          setCurrentJob(terminalJob);
          setLineage((current) => current.length ? current.map((item) => item.id === terminalJob.id ? terminalJob : item) : [terminalJob]);
          await history.mutate();
        }).catch((pollError) => {
          setError(getApiErrorMessage(pollError, "图片任务状态读取失败"));
        });
      }
    } catch (generateError) {
      // The upstream may have accepted the task while the request
      // timed out. Re-read the durable job and keep its processing
      // placeholder visible instead of reporting a duplicate submission.
      const refreshed = await history.mutate().catch(() => undefined);
      const candidate = refreshed?.items?.find((item) => ["pending", "processing", "running"].includes(String(item.status)));
      if (candidate) {
        setCurrentJob(candidate);
        setLineage([candidate]);
        setError("图片任务已提交，仍在生成中，请稍后刷新。");
      } else {
        setError(getApiErrorMessage(generateError));
      }
      setUploadedReferences([]);
      setReferenceMessage("");
    } finally {
      setGenerating(false);
    }
  };

  const clearTransientImageState = () => {
    setError("");
    setReferenceMessage("");
    setFailedImageUrls(new Set());
  };

  const cleanupTemporaryReferences = async (references = uploadedReferences) => {
    if (!base.selectedOfferId || references.length === 0) return;
    await Promise.allSettled(
      references.map((upload) =>
        imageGenerationApi.deleteReferenceUpload({
          offer_id: base.selectedOfferId as string,
          upload_id: upload.upload_id,
        })
      )
    );
  };

  const changeImageMode = async (mode: ImageMode) => {
    if (mode === imageMode) return;
    await cleanupTemporaryReferences();
    clearTransientImageState();
    setCurrentJob(null);
    setLineage([]);
    setRefineText("");
    setSelectedReferenceAssetIds([]);
    setUploadedReferences([]);
    setImageMode(mode);
  };

  const toggleReferenceAsset = (assetId: string) => {
    clearTransientImageState();
    setSelectedReferenceAssetIds((current) => {
      if (current.includes(assetId)) return current.filter((id) => id !== assetId);
      return [...current, assetId].slice(0, 4);
    });
  };

  const suggestReferences = useCallback(async () => {
    if (!base.selectedOfferId || !composedBrief()) return;
    setBusyId("suggest-references");
    setReferenceMessage("");
    try {
      const next = await suggestedReferencesState.mutate();
      setSelectedReferenceAssetIds((current) => {
        if (current.length > 0) return current;
        return (next ?? [])
          .filter(({ asset }) => assetHasUsableFile(asset))
          .slice(0, 4)
          .map(({ asset }) => asset.id);
      });
      setReferenceMessage(next?.length ? `已匹配 ${next.length} 张参考图` : "暂无可用参考图");
    } catch (suggestError) {
      setReferenceMessage(getApiErrorMessage(suggestError, "推荐参考图失败"));
    } finally {
      setBusyId("");
    }
  }, [base.selectedOfferId, composedBrief, suggestedReferencesState]);

  const uploadReference = async (file: File, role: "supplemental" | "qr" = "supplemental") => {
    if (!base.selectedOfferId) return;
    setBusyId("upload-reference");
    setReferenceMessage("");
    try {
      if (saveReferenceToLibrary) {
        const duplicate = await assetsApi.checkDuplicate({
          hash: await fileSha256Hex(file),
          scope_type: "offer",
          scope_id: base.selectedOfferId,
        });
        if (duplicate.exists && duplicate.asset) {
          if (!assetHasUsableFile(duplicate.asset)) {
      setReferenceMessage("素材库中的历史文件不可用，请重新上传原文件");
            return;
          }
          setSelectedReferenceAssetIds((current) => (current.includes(duplicate.asset!.id) ? current : [...current, duplicate.asset!.id].slice(0, 4)));
      setReferenceMessage("素材库已有这张参考图，已直接加入本次生成");
          return;
        }
        const saved = await assetsApi.upload({
          file,
          scope_type: "offer",
          scope_id: base.selectedOfferId,
          asset_type: "image",
          language: "zh-CN",
        });
        setSelectedReferenceAssetIds((current) => (current.includes(saved.id) ? current : [...current, saved.id]));
        await suggestedReferencesState.mutate(
          (current = []) => [{ asset: saved, reason: "本地上传", score: 1 }, ...current.filter(({ asset }) => asset.id !== saved.id)].slice(0, 6),
          { revalidate: false }
        );
        await referenceAssetsState.mutate();
      setReferenceMessage("本地参考图已保存入库，并加入本次生成");
        return;
      }
      const result = await imageGenerationApi.uploadReference({ file, offer_id: base.selectedOfferId, role });
      setUploadedReferences((current) => [
        ...current,
        {
          upload_id: result.upload_id,
          role,
          label: result.file_name || file.name,
          url: result.url || null,
        },
      ]);
      setReferenceMessage(role === "qr" ? "二维码参考图已加入本次生成" : "补充参考图已加入本次生成");
    } catch (uploadError) {
      setReferenceMessage(getApiErrorMessage(uploadError, "临时参考图上传失败"));
    } finally {
      setBusyId("");
    }
  };

  const useDamMediaAsReference = async (media: DamMedia) => {
    if (!base.selectedOfferId || !workspaceId) return;
    setBusyId("upload-reference");
    setReferenceMessage("");
    try {
      const downloadUrl = await damService.getMediaDownloadUrl(workspaceId, media.id);
      const response = await fetch(downloadUrl);
      if (!response.ok) throw new Error(`素材下载失败（${response.status}）`);
      const blob = await response.blob();
      const file = new File([blob], media.original_filename || "reference.png", { type: media.mime_type || blob.type || "image/png" });
      const result = await imageGenerationApi.uploadReference({ file, offer_id: base.selectedOfferId, role: "supplemental" });
      setUploadedReferences((current) => [
        ...current,
        { upload_id: result.upload_id, role: "supplemental", label: media.title || file.name, url: result.url || null },
      ]);
      setReferenceMessage(`已从素材中台加入「${media.title || file.name}」`);
    } catch (pickError) {
      setReferenceMessage(getApiErrorMessage(pickError, "素材中台图片加入失败"));
    } finally {
      setBusyId("");
    }
  };

  const removeUploadedReference = async (uploadId: string) => {
    clearTransientImageState();
    setUploadedReferences((current) => current.filter((upload) => upload.upload_id !== uploadId));
    if (!base.selectedOfferId) return;
    try {
      await imageGenerationApi.deleteReferenceUpload({ offer_id: base.selectedOfferId, upload_id: uploadId });
    } catch (cleanupError) {
      setReferenceMessage(getApiErrorMessage(cleanupError, "临时参考图清理失败，请稍后重试"));
    }
  };

  const selectImageJob = async (job: ImageJobResponse) => {
    setCurrentJob(job);
    setBusyId(`lineage-${job.id}`);
    setError("");
    try {
      const versions = await imageGenerationApi.lineage(job.id);
      setLineage(versions.length ? versions : [job]);
    } catch (lineageError) {
      setLineage([job]);
      setError(getApiErrorMessage(lineageError, "版本链读取失败"));
    } finally {
      setBusyId("");
    }
  };

  const markImagePreviewFailed = useCallback((url?: string | null) => {
    if (!url) return;
    setFailedImageUrls((current) => {
      const next = new Set(current);
      next.add(url);
      return next;
    });
  }, []);

  const canPreviewImageJob = useCallback(
    (job: ImageJobResponse) => Boolean(job.image_url && hasImageOutput(job) && !failedImageUrls.has(job.image_url)),
    [failedImageUrls]
  );

  const refine = async () => {
    if (!currentJob || !refineText.trim()) return;
    setBusyId(currentJob.id);
    setError("");
    try {
      const job = await imageGenerationApi.refine(currentJob.id, { refinement: refineText });
      setRefineText("");
      const versions = await imageGenerationApi.lineage(job.id).catch(() => [job]);
      setLineage(versions.length ? versions : [job]);
      setCurrentJob(job);
      await history.mutate();
    } catch (refineError) {
      setError(getApiErrorMessage(refineError));
    } finally {
      setBusyId("");
    }
  };

  const remove = async (id: string) => {
    setBusyId(id);
    try {
      await imageGenerationApi.delete(id);
      if (currentJob?.id === id) {
        setCurrentJob(null);
        setLineage([]);
      }
      await history.mutate();
    } catch (deleteError) {
      setError(getApiErrorMessage(deleteError));
    } finally {
      setBusyId("");
    }
  };

  return (
    <StudioShell
      title="图片创作工作室"
      description="根据商品资料和参考图，为图文和社交平台内容生成配图"
      icon={<ImageIcon className="h-6 w-6 text-blue-600" />}
      selectedOfferId={base.selectedOfferId}
      onOfferChange={base.changeOffer}
      offers={base.offers}
      offersLoading={base.offersLoading}
      offersError={base.offersError}
      strategies={base.strategies}
      strategiesLoading={base.strategiesLoading}
      strategyUnitId={base.strategyUnitId}
      onStrategyChange={base.setStrategyUnitId}
    >

      {imageKnowledgeOpen ? (
        <ImageKnowledgePicker
          offerId={base.selectedOfferId}
          onClose={() => setImageKnowledgeOpen(false)}
          onPick={(text) => setBrief((current) => [current.trim(), text].filter(Boolean).join("\n").slice(0, 500))}
        />
      ) : null}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[320px_minmax(0,1fr)]">
        <StudioCard className="overflow-hidden p-0">
          <div className="divide-y divide-slate-100">
          <section className="space-y-2 p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-700">图片简述</h2>
                <p className="mt-1 text-[11px] text-slate-400">
                  {base.selectedStrategy ? "已绑定创作方向" : "未选择创作方向"}
                </p>
              </div>
              <span className="shrink-0 text-[10px] text-slate-400">{brief.length}/500 字</span>
            </div>

            <div className="relative flex rounded-xl bg-slate-100 p-0.5">
              <div
                className="absolute inset-y-0.5 left-0.5 w-[calc(50%-2px)] rounded-lg bg-white shadow-sm transition-transform duration-300 ease-out"
                style={{ transform: imageMode === "poster" ? "translateX(100%)" : "translateX(0)" }}
              />
              {(["brief", "poster"] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => void changeImageMode(mode)}
                  className={`relative z-10 flex-1 rounded-lg py-1 text-xs font-semibold transition-colors duration-300 ${
                    imageMode === mode ? "text-blue-600" : "text-slate-500 hover:text-slate-700"
                  }`}
                >
                  {mode === "brief" ? "简述配图" : "模板海报"}
                </button>
              ))}
            </div>

            <div className="flex min-w-0 gap-1.5">
              <span className="inline-flex min-w-0 flex-1 items-center rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                <span className="mr-1 text-slate-400">商品</span>
                <span className="truncate align-middle" title={getOfferContextSummary(base.selectedOffer)}>{clipText(getOfferContextSummary(base.selectedOffer), 15)}</span>
              </span>
              <span className="inline-flex min-w-0 flex-1 items-center rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                <span className="mr-1 text-slate-400">方向</span>
                <span className="truncate align-middle" title={getStrategyContextSummary(base.selectedStrategy)}>{clipText(getStrategyContextSummary(base.selectedStrategy), 15)}</span>
              </span>
            </div>

            {imageMode === "poster" ? (
              <div className="grid grid-cols-1 gap-3">
                <label className="block space-y-1.5">
                  <span className="text-[11px] font-medium text-slate-500">海报模板</span>
                  <NativeSelect
                    value={templateId}
                    disabled={templatesState.isLoading || templates.length === 0}
                    onChange={(event) => setTemplateId(event.target.value)}
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm disabled:opacity-50"
                  >
                    {templates.length === 0 ? <option value="" disabled>暂无可用模板</option> : null}
                    {templates.map((template) => (
                      <option key={template.id} value={template.id}>
                        {template.name}
                      </option>
                    ))}
                  </NativeSelect>
                </label>
                <textarea
                  rows={2}
                  value={sellingPoint}
                  onChange={(event) => setSellingPoint(event.target.value)}
                  placeholder="填写海报主卖点、活动信息或模板槽位内容。"
                  className="w-full resize-none rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
            ) : null}

            <textarea
              // Three rows while empty, not one: the placeholder is the derived
              // context sentence (`围绕"…"补充画面主体、使用场景、构图和质感。`), which
              // needs three lines at this rail's width. Collapsed to one row it
              // measured scrollHeight 76px inside a clientHeight of 38px, so the
              // reader saw only the first line of the guidance.
              rows={briefFocused || brief.trim() ? 4 : 3}
              aria-label="图片描述"
              value={brief}
              onChange={(event) => setBrief(event.target.value)}
              onFocus={() => setBriefFocused(true)}
              onBlur={() => setBriefFocused(false)}
              placeholder={imageBriefPlaceholder}
              title={imageBriefPlaceholder}
              maxLength={500}
              className="min-h-[40px] w-full resize-none rounded-lg border border-slate-200 px-3 py-2 text-sm leading-5 text-slate-800 outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
            />

            {templatesState.error && <StateBox title="图片模板读取失败" detail={getApiErrorMessage(templatesState.error)} tone="error" />}
            {error && (
              <StateBox
                title={isLongRunningRequestMessage(error) ? "图片任务处理中" : "图片任务失败"}
                    detail={isLongRunningRequestMessage(error) ? "生成请求已进入处理队列，请稍后刷新下方图片记录查看结果" : error}
                tone={isLongRunningRequestMessage(error) ? "neutral" : "error"}
              />
            )}
          </section>

          <section className="space-y-2 p-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-700">图片画面宽高比例</h2>
              <span className="text-[10px] text-slate-400">按投放位置选择</span>
            </div>
            <div className="grid grid-cols-5 gap-1.5">
              {[
                { value: "9:16", label: "竖屏", sub: "9:16" },
                { value: "1:1", label: "方图", sub: "1:1" },
                { value: "16:9", label: "横图", sub: "16:9" },
                { value: "4:3", label: "封面", sub: "4:3" },
                { value: "3:4", label: "海报", sub: "3:4" },
              ].map((ratio) => {
                if (imageMode === "poster" && (ratio.value === "16:9" || ratio.value === "4:3")) return null;
                return (
                  <button
                    key={ratio.value}
                    type="button"
                    onClick={() => setAspectRatio(ratio.value as ImageAspectRatio)}
                    className={`rounded-lg border px-1.5 py-1 text-center text-[11px] leading-tight transition-colors ${
                      aspectRatio === ratio.value
                        ? "border-blue-500 bg-white text-blue-700 shadow-sm"
                        : "border-slate-200 bg-white text-slate-600 hover:border-blue-200 hover:text-blue-600"
                    }`}
                  >
                    <span className="block font-medium">{ratio.label}</span>
                    <span className="block text-[9px] opacity-70">{ratio.sub}</span>
                  </button>
                );
              })}
            </div>
          </section>


          <section className="space-y-2 p-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-slate-700">知识灵感</h2>
              <span className="text-[11px] text-slate-400">{imageInspirationChips.length ? `${imageInspirationChips.length} 条` : "待补充"}</span>
              <button
                type="button"
                onClick={() => setImageKnowledgeOpen(true)}
                disabled={!base.selectedOfferId}
                className="rounded-lg border border-slate-200 bg-white px-2 py-0.5 text-[10.5px] font-medium text-slate-600 hover:border-blue-300 hover:text-blue-600 disabled:opacity-50"
              >从知识库导入</button>
            </div>
            {imageInspirationChips.length > 0 ? (
              <div className="grid grid-cols-2 gap-1.5">
                {imageInspirationChips.map((chip) => (
                  <button
                    key={`${chip.icon}-${chip.label}`}
                    type="button"
                    title={chip.text}
                    onClick={() => setBrief((current) => (current.trim() ? `${current.trim()}\n${chip.text}` : chip.text))}
                    className="inline-flex min-w-0 items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-left text-[11px] font-medium text-slate-600 transition-all duration-200 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
                  >
                    <span className="shrink-0 text-[10px] text-slate-400">{chip.icon}</span>
                    <span className="truncate">{chip.label}</span>
                  </button>
                ))}
              </div>
            ) : (
              <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-3 text-center text-[11.5px] text-slate-400">
                            商品知识、创作方向或素材标签补齐后会出现在这里
              </div>
            )}
          </section>

          <ReferenceAssetsPanel
            assets={referenceAssets}
            highlights={assetHighlightsState.data?.items ?? []}
            loading={referenceAssetsState.isLoading}
            error={referenceAssetsState.error}
            selectedReferenceAssetIds={selectedReferenceAssetIds}
            suggestedReferences={suggestedReferences}
            uploadedReferences={uploadedReferences}
            referenceMessage={referenceMessage}
            busy={busyId === "suggest-references" || suggestedReferencesState.isLoading || suggestedReferencesState.isValidating}
            uploadingReference={busyId === "upload-reference"}
            saveReferenceToLibrary={saveReferenceToLibrary}
            onToggle={toggleReferenceAsset}
            onSuggest={suggestReferences}
            onToggleSaveReferenceToLibrary={setSaveReferenceToLibrary}
            onUploadReference={uploadReference}
            onRemoveUploadedReference={removeUploadedReference}
            workspaceId={workspaceId}
            onPickDamMedia={useDamMediaAsReference}
            embedded
          />

          <section className="space-y-2 p-4">
            <button
              type="button"
              onClick={() => setExtrasExpanded((current) => !current)}
              className="flex w-full items-center justify-between gap-3 text-left"
            >
              <span>
                <span className="block text-sm font-semibold text-slate-700">补充参考</span>
                <span className="mt-0.5 block text-[11px] text-slate-400">二维码、角标或临时素材随本次画面提交</span>
              </span>
              <ChevronDown className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${extrasExpanded ? "rotate-180" : ""}`} />
            </button>
            {extrasExpanded ? (
              <div className="space-y-3 border-t border-slate-100 pt-3">
                <div className="flex flex-wrap items-center gap-2">
                  <NativeSelect
                    value={extraUploadRole}
                    onChange={(event) => setExtraUploadRole(event.target.value as "supplemental" | "qr")}
                    className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-600 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
                    aria-label="补充参考类型"
                  >
                    <option value="supplemental">画面补充</option>
                    <option value="qr">二维码参考</option>
                  </NativeSelect>
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-600 transition-all duration-200 hover:border-blue-300 hover:text-blue-600">
                    {busyId === "upload-reference" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ImageIcon className="h-3.5 w-3.5" />}
                    上传补充图
                    <input
                      type="file"
                      aria-label="上传补充参考图"
                      accept="image/*"
                      disabled={busyId === "upload-reference"}
                      className="sr-only"
                      onChange={(event) => {
                        const file = event.target.files?.[0];
                        event.target.value = "";
                        if (file) uploadReference(file, extraUploadRole);
                      }}
                    />
                  </label>
                  <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-400">
                    <input
                      type="checkbox"
                      checked={saveReferenceToLibrary}
                      onChange={(event) => setSaveReferenceToLibrary(event.target.checked)}
                      className="h-3.5 w-3.5 rounded border-slate-300 text-blue-600"
                    />
                    保存入库
                  </label>
                </div>
                {uploadedReferences.length > 0 ? (
                  <div className="grid grid-cols-4 gap-2">
                    {uploadedReferences.map((upload) => (
                      <button
                        key={upload.upload_id}
                        type="button"
                        onClick={() => removeUploadedReference(upload.upload_id)}
                        className="group relative overflow-hidden rounded-lg border border-slate-200 bg-slate-50 text-left"
                        title="点击移除"
                      >
                        <div className="relative aspect-[9/16]">
                          <div className="absolute inset-0 flex items-center justify-center">
                            <ImageIcon className="h-4 w-4 text-slate-300" />
                          </div>
                          {upload.url ? (
                            // eslint-disable-next-line @next/next/no-img-element -- Temporary upload preview is returned by the backend.
                            <img
                              src={upload.url}
                              alt={upload.label || "补充参考图"}
                              className="relative h-full w-full object-cover"
                              onError={(event) => {
                                event.currentTarget.style.display = "none";
                              }}
                            />
                          ) : null}
                        </div>
                        <div className="absolute inset-x-0 bottom-0 bg-slate-950/65 px-2 py-1 text-[10px] font-medium text-white">
                          {upload.role === "qr" ? "二维码" : "补充"}
                        </div>
                      </button>
                    ))}
                  </div>
                ) : (
                  <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-3 text-center text-[11.5px] text-slate-400">
                          需要二维码或角标素材时，从这里添加
                  </div>
                )}
              </div>
            ) : null}
          </section>

          <section className="space-y-2 p-4">
            <button
              type="button"
              onClick={() => setStylePresetsOpen((current) => !current)}
              className="flex w-full items-center justify-between gap-3 text-left"
              aria-expanded={stylePresetsOpen}
            >
              <span>
                <span className="block text-sm font-semibold text-slate-700">风格预设</span>
                <span className="mt-0.5 block text-[11px] text-slate-400">{activeStylePreset ? `已选「${activeStylePreset}」，会追加到画面描述` : "默认收起，选一个即追加到画面描述"}</span>
              </span>
              <ChevronDown className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${stylePresetsOpen ? "rotate-180" : ""}`} />
            </button>
            {stylePresetsOpen ? (
              <div className="grid grid-cols-2 gap-1.5 border-t border-slate-100 pt-3">
                {[
                  { name: "写实摄影", text: "风格：写实摄影，自然光，真实材质与景深。" },
                  { name: "扁平插画", text: "风格：扁平插画，干净色块，少量阴影。" },
                  { name: "简约留白", text: "风格：简约留白，主体突出，背景干净。" },
                  { name: "电商主图", text: "风格：电商主图，商品居中，卖点清晰。" },
                ].map((preset) => (
                  <button
                    key={preset.name}
                    type="button"
                    onClick={() => {
                      setActiveStylePreset(preset.name);
                      setBrief((current) => (current.includes(preset.text) ? current : [current.trim(), preset.text].filter(Boolean).join("\n")));
                    }}
                    className={`rounded-lg border px-2.5 py-1.5 text-left text-[11px] font-medium transition-colors ${
                      activeStylePreset === preset.name ? "border-blue-500 bg-blue-50 text-blue-700" : "border-slate-200 bg-white text-slate-600 hover:border-blue-200"
                    }`}
                  >
                    {preset.name}
                  </button>
                ))}
              </div>
            ) : null}
          </section>

          <section className="sticky bottom-0 flex items-center justify-between gap-3 border-t border-slate-100 bg-white p-4">
            <span className="min-w-0 text-[11px] text-slate-400" aria-live="polite">
              {brief.trim() || sellingPoint.trim() ? "将结合商品资料与参考图生成" : "先填写画面描述"}
            </span>
            <button
              type="button"
              disabled={generating || !base.selectedOfferId || (imageMode === "poster" ? !templateId || !sellingPoint.trim() : !brief.trim())}
              onClick={generate}
              className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-xs font-medium text-white shadow-sm transition-all duration-200 hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <ImageIcon className="h-4 w-4" />}
              {generating ? "正在绘制" : "生成配图"}
            </button>
          </section>

          </div>
        </StudioCard>

        <div className="min-w-0 space-y-4">
          <StudioCard className="min-h-[700px] space-y-4 p-5">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-slate-700">图片输出</h2>
              {currentJob && (
                <button type="button" aria-label="删除图片" onClick={() => remove(currentJob.id)} className="rounded-md p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-500">
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </div>

            {generating ? (
              <div className="mx-auto flex max-h-[72vh] min-h-[600px] items-center justify-center rounded-lg bg-slate-50" style={{ aspectRatio: aspectRatio.replace(":", "/") }}>
                <div className="text-center text-xs text-slate-500">
                  <Loader2 className="mx-auto mb-3 h-7 w-7 animate-spin text-blue-600" />
                  正在组装商品资料、参考素材与画面指令
                </div>
              </div>
            ) : null}

            {!currentJob && !generating ? (
              <div className="flex min-h-[600px] flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-10 text-center">
                <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
                  {error && isLongRunningRequestMessage(error) ? <Loader2 className="h-7 w-7 animate-spin" /> : <ImageIcon className="h-7 w-7" />}
                </div>
                <div className="max-w-sm text-sm font-semibold text-slate-500">
                    {error && isLongRunningRequestMessage(error) ? "图片任务正在处理中，请稍后刷新下方图片记录查看结果" : "暂无生成画布配图，请先完成配置并点击生成"}
                </div>
              </div>
            ) : null}

            {currentJob && !generating ? (
              <div className="space-y-4">
                {canPreviewImageJob(currentJob) ? (
                  <div className="flex justify-center rounded-lg bg-slate-50 p-3">
                    {/* eslint-disable-next-line @next/next/no-img-element -- 图片地址由生成任务返回。 */}
                    <img
                      data-testid="image-current-preview"
                      src={currentJob.image_url || ""}
                      alt=""
                      className="max-h-[72vh] max-w-full rounded-lg border border-slate-100 object-contain shadow-sm"
                      onError={() => markImagePreviewFailed(currentJob.image_url)}
                    />
                  </div>
                ) : (
                  <StateBox
                    title={`任务状态：${getTaskStatusLabel(currentJob.status)}`}
                    detail={toUserFacingErrorMessage(
                      currentJob.error_message,
                          hasImageOutput(currentJob) ? "图片暂不可预览，请刷新后重试" : "图片还在生成中，请稍后刷新"
                    )}
                  />
                )}

                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-start">
                    <textarea
                      rows={1}
                      aria-label="精修指令"
                      value={refineText}
                      onChange={(event) => setRefineText(event.target.value)}
                      placeholder="输入精修指令"
                      className="h-9 min-h-9 min-w-0 flex-1 resize-y rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm leading-[18px] outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
                    />
                    <button
                      type="button"
                      disabled={!refineText.trim() || busyId === currentJob.id}
                      onClick={refine}
                      className="inline-flex h-9 shrink-0 items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-3.5 text-xs font-medium text-white transition-colors hover:bg-blue-700 disabled:opacity-50"
                    >
                      {busyId === currentJob.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                      精修下一版
                    </button>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-3 text-xs">
                  <button type="button" onClick={generate} className="text-blue-600 hover:underline">重新生成</button>
                  <span className="text-slate-200">·</span>
                  <button type="button" onClick={() => remove(currentJob.id)} className="text-red-500 hover:underline">删除图片</button>
                  <span className="ml-auto text-slate-400">版本链：{Math.max(lineage.length, 1)} 个版本</span>
                </div>

                <div className="flex flex-wrap gap-2">
                  {(lineage.length ? lineage : [currentJob]).map((job, index) => (
                    <button
                      key={job.id}
                      type="button"
                      aria-label={`选择图片版本 ${index + 1}`}
                      onClick={() => selectImageJob(job)}
                      className={`flex items-center gap-2 rounded-lg border px-2 py-1.5 text-left transition-colors ${
                        job.id === currentJob.id ? "border-blue-300 bg-blue-50" : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="h-8 w-8 overflow-hidden rounded bg-slate-100">
                        {/* eslint-disable-next-line @next/next/no-img-element -- 图片地址由生成任务返回。 */}
                        {canPreviewImageJob(job) ? (
                          <img
                            src={job.image_url || ""}
                            alt=""
                            className="h-full w-full object-cover"
                            onError={() => markImagePreviewFailed(job.image_url)}
                          />
                        ) : null}
                      </div>
                      <div className="min-w-0">
                        <div className="text-[10px] font-medium text-slate-500">v{index + 1}{job.id === currentJob.id ? " · 当前" : ""}</div>
                        <div className="max-w-[8rem] truncate text-[10px] text-slate-700" title={getImageJobBrief(job)}>{clipText(getImageJobBrief(job), 18)}</div>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
          </StudioCard>

          <StudioCard className="space-y-3 p-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-slate-700">近期图片</h2>
              <button type="button" onClick={() => history.mutate()} className="text-[11px] text-slate-400 hover:text-blue-600">刷新</button>
            </div>
            {history.error ? <StateBox title="图片历史读取失败" detail={getApiErrorMessage(history.error)} tone="error" /> : null}
            {history.isLoading ? <StateBox title="正在读取图片历史" /> : null}
            {!history.isLoading && (history.data?.items ?? []).length === 0 ? <StateBox title="暂无图片历史" /> : null}
            <div className="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-6">
              {(history.data?.items ?? []).map((job) => (
                <article key={job.id} className="group rounded-lg border border-slate-200 bg-white p-2 transition-colors hover:border-blue-200">
                  <button type="button" aria-label={`选择图片 ${job.id.slice(0, 8)}`} onClick={() => selectImageJob(job)} className="block w-full text-left">
                    <div className={`${canPreviewImageJob(job) ? "aspect-[4/3]" : "h-14"} overflow-hidden rounded bg-slate-50`}>
                      {/* eslint-disable-next-line @next/next/no-img-element -- 图片地址由生成任务返回。 */}
                      {canPreviewImageJob(job) ? (
                        <img
                          src={job.image_url || ""}
                          alt=""
                          className="h-full w-full object-cover"
                          onError={() => markImagePreviewFailed(job.image_url)}
                        />
                      ) : (
                        <div className="flex h-full items-center justify-center px-2 text-center text-[11px] font-medium text-slate-400">{getTaskStatusLabel(job.status)}</div>
                      )}
                    </div>
                    <div className="mt-2 line-clamp-1 text-[11px] text-slate-600" title={canPreviewImageJob(job) ? getImageJobBrief(job) : undefined}>
                      {canPreviewImageJob(job) ? clipText(getImageJobBrief(job), 42) : getTaskStatusLabel(job.status)}
                    </div>
                    <div className="mt-1 text-[10px] text-slate-400">{formatDate(job.created_at)}</div>
                  </button>
                  <button type="button" aria-label="删除图片" onClick={() => remove(job.id)} className="mt-2 inline-flex items-center gap-1 text-xs text-red-500">
                    <Trash2 className="h-3.5 w-3.5" />
                    删除图片
                  </button>
                </article>
              ))}
            </div>
          </StudioCard>
          <Pager page={historyPage} total={history.data?.total ?? 0} onPage={setHistoryPage} />
        </div>
      </div>
    </StudioShell>
  );
}

function Pager({ page, total, onPage }: { page: number; total: number; onPage: (page: number) => void }) {
  const maxPage = Math.max(1, Math.ceil(total / PAGE_SIZE));
  if (total <= PAGE_SIZE) return null;
  return (
    <div className="flex items-center justify-end gap-2 text-xs text-slate-500">
      <button
        type="button"
        disabled={page <= 1}
        onClick={() => onPage(page - 1)}
        className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 disabled:opacity-50"
      >
        上一页
      </button>
      <span>
        {page} / {maxPage}
      </span>
      <button
        type="button"
        disabled={page >= maxPage}
        onClick={() => onPage(page + 1)}
        className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 disabled:opacity-50"
      >
        下一页
      </button>
    </div>
  );
}
