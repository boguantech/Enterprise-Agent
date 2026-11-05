"use client";

import { FileResults, useFileBatch } from "@/components/file-batch";
import { KnowledgeEditor } from "../../_components/knowledge-editor";

/* eslint-disable @next/next/no-img-element */
/* eslint-disable react-hooks/set-state-in-effect */

import { use, useEffect, useMemo, useState } from "react";
import { isAxiosError } from "axios";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import useSWR from "swr";
import {
  ArrowLeft,
  BarChart3,
  BookOpen,
  FilePlus2,
  FileText,
  Image as ImageIcon,
  Layers,
  Loader2,
  Plus,
  RefreshCcw,
  Save,
  Search,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { SkeletonCustom } from "@/components/ui/skeleton-custom";
import {
  assetsApi,
  assetHasUsableFile,
  assetHasUsablePreview,
  assetFileUrl,
  assetThumbnailUrl,
  type AssetProcessingJobResponse,
  type AssetResponse,
  type AssetSliceResponse,
  type AssetType,
  type TagAnalyticsItem,
} from "@/lib/api/assets";
import { getApiErrorMessage } from "@/lib/api/http";
import { knowledgeApi, type KnowledgeItemResponse } from "@/lib/api/knowledge";
import {
  brandsApi,
  type BrandKitAssetLink,
  type BrandKitColor,
  type BrandKitFont,
} from "@/lib/api/brands";
import {
  memoriesApi,
  type MemoryResponse,
  type MemoryScopeType,
  type MemorySurface,
} from "@/lib/api/memories";
import { offersApi, type OfferCoverageReview, type OfferResponse } from "@/lib/api/offers";
import {
  contentActionLabel,
  isInternalFieldName,
  knowledgeTypeLabel,
  KNOWLEDGE_TYPE_LABELS,
  offerCoverageMissingLabel,
} from "@/lib/content-labels";
import {
  strategyUnitsApi,
  type AssetLinkResponse,
  type KnowledgeLinkResponse,
  type StrategyUnitCoverageReview,
  type StrategyUnitResponse,
} from "@/lib/api/strategy-units";

type TabKey = "overview" | "knowledge" | "assets" | "strategy" | "brandkit" | "memory";

const tabs: Array<{ key: TabKey; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { key: "overview", label: "总览", icon: BarChart3 },
  { key: "knowledge", label: "知识", icon: BookOpen },
  { key: "assets", label: "素材", icon: ImageIcon },
  { key: "strategy", label: "策略", icon: Layers },
  { key: "brandkit", label: "品牌", icon: Sparkles },
  { key: "memory", label: "记忆", icon: FileText },
];

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

const marketingObjectiveOptions = [
  { value: "", label: "未指定目标" },
  { value: "reach_growth", label: "扩大触达" },
  { value: "lead_generation", label: "线索获取" },
  { value: "conversion", label: "转化成交" },
  { value: "education", label: "认知教育" },
  { value: "traffic_redirect", label: "流量跳转" },
  { value: "other", label: "其他" },
];

const sourceTypeLabels: Record<string, string> = {
  manual: "人工补充",
  ai_inferred: "智能整理",
  ai_generated: "内容生成",
  imported: "导入",
  script_writer: "脚本创作",
  content_studio: "内容创作",
  topic_studio: "选题工坊",
  image_studio: "图片创作",
};

const channelLabels: Record<string, string> = {
  douyin: "抖音",
  xiaohongshu: "小红书",
  wechat_gzh: "公众号",
  wechat_video: "视频号",
  blog: "博客长文",
  tiktok: "TikTok",
  youtube_shorts: "YouTube Shorts",
  linkedin: "LinkedIn",
  instagram_carousel: "Instagram 图集",
  x_twitter: "X 短帖",
};

const assetTypeLabels: Record<string, string> = {
  image: "图片",
  video: "视频",
  audio: "音频",
  document: "文档",
  text: "文本",
};

const tagCategoryLabels: Record<string, string> = {
  manual: "业务标签",
  subject: "主体",
  usage: "用途",
  channel: "渠道",
  channel_fit: "适配渠道",
  scene: "场景",
  scenario: "场景",
  style: "风格",
  audience: "受众",
  selling_point: "卖点",
  content_form: "内容形式",
};

const tagValueLabels: Record<string, string> = {
  image_with_text: "图文海报",
  product_demo: "产品展示",
  scenario_showcase: "场景展示",
  brand_poster: "品牌海报",
  material_texture: "材质纹理",
  case_showcase: "案例展示",
  text_post: "图文",
  article: "长图文",
  video: "短视频",
};

const processingJobTypeLabels: Record<string, string> = {
  parse: "素材识别",
  tag: "标签识别",
  vision_parse: "画面识别",
  thumbnail: "缩略图生成",
};

const memorySurfaceOptions: Array<{ value: MemorySurface; label: string; description: string }> = [
  { value: "all", label: "全部创作", description: "图片和脚本都会引用" },
  { value: "image", label: "图片创作", description: "用于画面风格和素材选择" },
  { value: "script", label: "脚本创作", description: "用于口播结构和表达习惯" },
];

const memoryScopeOptions: Array<{ value: MemoryScopeType; label: string; description: string }> = [
  { value: "offer", label: "当前商品", description: "只影响这个商品" },
  { value: "workspace", label: "企业共用", description: "同企业商品都会引用" },
];

function scoreColor(score: number) {
  if (score >= 80) return "text-emerald-600";
  if (score >= 60) return "text-blue-600";
  if (score >= 40) return "text-amber-500";
  return "text-red-500";
}

function normalizeScore(value?: number | null) {
  if (value === null || value === undefined) return 0;
  return Math.round(value <= 1 ? value * 100 : value);
}

function offerTypeLabel(value?: string | null) {
  const labels: Record<string, string> = {
    product: "产品",
    service: "服务",
    solution: "解决方案",
  };
  return labels[value || ""] || "商品";
}

function offerStatusLabel(value?: string | null) {
  const labels: Record<string, string> = {
    draft: "草稿",
    active: "启用中",
    inactive: "已停用",
    archived: "已归档",
  };
  return labels[value || ""] || "未设置";
}

function assetParseStatusLabel(value?: string | null) {
  const labels: Record<string, string> = {
    pending: "待识别",
    processing: "识别中",
    done: "已识别",
    parsed: "已识别",
    failed: "识别失败",
  };
  return labels[value || ""] || "待识别";
}

function assetStatusLabel(value?: string | null) {
  const labels: Record<string, string> = {
    active: "可用",
    inactive: "停用",
    archived: "已归档",
    deleted: "已删除",
  };
  return labels[value || ""] || "可用";
}

function processingStatusLabel(value?: string | null) {
  const labels: Record<string, string> = {
    pending: "待处理",
    running: "处理中",
    processing: "处理中",
    completed: "已完成",
    done: "已完成",
    failed: "处理失败",
  };
  return labels[value || ""] || "待处理";
}

function strategyStatusLabel(value?: string | null) {
  const labels: Record<string, string> = {
    active: "启用中",
    draft: "草稿",
    paused: "暂停",
    archived: "已归档",
  };
  return labels[value || ""] || "未设置";
}

function sourceTypeLabel(value?: string | null) {
  if (!value) return "来源未标注";
  return sourceTypeLabels[value] || "其他来源";
}

function channelLabel(value?: string | null) {
  if (!value) return "未指定渠道";
  return channelLabels[value] || (isInternalFieldName(value) ? "其他渠道" : value);
}

function brandRoleLabel(value?: string | null) {
  const labels: Record<string, string> = {
    primary: "主视觉",
    secondary: "辅助视觉",
    accent: "强调色",
    logo: "品牌标识",
    general: "品牌资产",
  };
  return labels[value || ""] || (isInternalFieldName(value) ? "品牌资产" : value || "品牌资产");
}

function assetTypeLabel(value?: string | null) {
  if (!value) return "素材";
  return assetTypeLabels[value] || "其他素材";
}

function tagCategoryLabel(value?: string | null) {
  if (!value) return "";
  return tagCategoryLabels[value] || "标签";
}

function tagValueLabel(value?: string | null) {
  if (!value) return "";
  const objectiveLabel = marketingObjectiveOptions.find((option) => option.value === value)?.label;
  return channelLabels[value] || objectiveLabel || tagValueLabels[value] || (isInternalFieldName(value) ? "其他标签" : value);
}

function formatTagLabel(category: string, value: string) {
  const label = tagCategoryLabel(category);
  const text = tagValueLabel(value);
  return label ? `${label}:${text}` : text;
}

function processingJobTypeLabel(value?: string | null) {
  if (!value) return "处理记录";
  return processingJobTypeLabels[value] || "处理记录";
}

function memorySurfaceLabel(value?: string | null) {
  return memorySurfaceOptions.find((option) => option.value === value)?.label || "全部创作";
}

function memoryScopeLabel(value?: string | null) {
  return memoryScopeOptions.find((option) => option.value === value)?.label || "当前商品";
}

function memorySourceLabel(value?: string | null) {
  const labels: Record<string, string> = {
    manual: "手动记录",
    refine_capture: "优化沉淀",
    mcp: "外部沉淀",
  };
  return labels[value || ""] || "手动记录";
}

function strategyTextLabel(value?: string | null) {
  if (!value) return "";
  let next = value;
  for (const [raw, label] of Object.entries(channelLabels)) {
    next = next.replaceAll(raw, label);
  }
  for (const option of marketingObjectiveOptions) {
    if (option.value) next = next.replaceAll(option.value, option.label);
  }
  return next;
}

function uniqueKnowledgeTitles(items: KnowledgeItemResponse[], type: string, currentValue?: string) {
  return Array.from(
    new Set([
      ...items.filter((item) => item.knowledge_type === type).map((item) => item.title.trim()).filter(Boolean),
      ...(currentValue?.trim() ? [currentValue.trim()] : []),
    ])
  );
}

function knowledgeChannelOptions(items: KnowledgeItemResponse[], currentValue?: string | null) {
  const source = items
    .map((item) => `${item.title}\n${item.content_raw ?? ""}\n${JSON.stringify(item.content_structured_json ?? {})}`)
    .join("\n")
    .toLowerCase();
  const detected = Object.entries(channelLabels)
    .filter(([value, label]) => source.includes(value.toLowerCase()) || source.includes(label.toLowerCase()))
    .map(([value]) => value);
  return Array.from(new Set([...detected, ...(currentValue?.trim() ? [currentValue.trim()] : [])]));
}

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
      <div className="text-xs text-slate-400 mb-1">{label}</div>
      <div className="text-xl font-semibold text-slate-900">{value}</div>
    </div>
  );
}

function actionLabel(value?: string | null) {
  return contentActionLabel(value);
}

function actionDisplayLabel(value?: string | null, backendLabel?: string | null) {
  const localLabel = actionLabel(value);
  if (localLabel !== "继续完善资料" && localLabel !== "待完善") return localLabel;
  if (backendLabel && /[\u3400-\u9fff]/.test(backendLabel) && !/[a-z]+_[a-z]+/i.test(backendLabel)) return backendLabel;
  return localLabel;
}

function actionTab(value?: string | null): TabKey {
  const map: Record<string, TabKey> = {
    add_knowledge: "knowledge",
    link_knowledge: "knowledge",
    upload_assets: "assets",
    link_assets: "assets",
    create_strategy: "strategy",
    create_strategy_unit: "strategy",
    generate_topics: "strategy",
  };
  return value ? map[value] ?? "knowledge" : "knowledge";
}

function OverviewCapabilityRow({
  icon,
  label,
  value,
  detail,
  onClick,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  detail: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="group flex w-full min-w-0 items-center gap-3 rounded-lg border border-slate-100 bg-white px-3 py-3 text-left transition-colors hover:border-blue-200 hover:bg-blue-50"
    >
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-slate-50 text-slate-500 transition-colors group-hover:bg-white group-hover:text-blue-600">
        {icon}
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2">
          <span className="truncate text-sm font-semibold text-slate-900">{label}</span>
          <span className="text-lg font-semibold tabular-nums text-slate-900">{value}</span>
        </span>
        <span className="mt-0.5 block truncate text-xs text-slate-400">{detail}</span>
      </span>
    </button>
  );
}

function OverviewTab({
  coverage,
  consumption,
  onSelectTab,
}: {
  coverage?: OfferCoverageReview;
  consumption?: Record<string, unknown>;
  onSelectTab: (tab: TabKey) => void;
}) {
  const readiness = normalizeScore(coverage?.readiness_score);
  const bySource = consumption?.by_source && typeof consumption.by_source === "object" ? consumption.by_source : {};
  const sourceEntries = Object.entries(bySource);
  const missingItems = coverage?.missing ?? [];
  const nextTab = actionTab(coverage?.next_action);
  const nextActionLabel = actionDisplayLabel(coverage?.next_action, coverage?.next_action_label);
  const readinessWidth = `${Math.max(0, Math.min(100, readiness))}%`;

  return (
    <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-baseline justify-between gap-3">
          <h2 className="font-semibold text-slate-900">知识库完整度</h2>
          <span className={`text-3xl font-bold tabular-nums ${scoreColor(readiness)}`}>{readiness}%</span>
        </div>
        <p className="mt-2 text-sm leading-6 text-slate-500">按真实资料覆盖情况计算当前完整度</p>
        <div className="mt-5 h-2 rounded-full bg-slate-100">
          <div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: readinessWidth }} />
        </div>

        <div className="mt-5">
          <div className="mb-2 text-xs font-semibold text-slate-400">待完善</div>
          <div className="flex flex-wrap gap-2">
            {missingItems.length > 0 ? (
              missingItems.slice(0, 4).map((item) => (
                <span key={item} className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700">
                  {offerCoverageMissingLabel(item)}
                </span>
              ))
            ) : (
              <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700">已就绪</span>
            )}
          </div>
        </div>

        {missingItems.length > 0 ? (
          <button
            type="button"
            onClick={() => onSelectTab(nextTab)}
            className="mt-5 inline-flex w-full items-center justify-center rounded-lg border border-blue-100 bg-blue-50 px-3 py-2 text-sm font-medium text-blue-700 transition-colors hover:bg-blue-100"
          >
            {nextActionLabel}
          </button>
        ) : null}
      </section>

      <section className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="font-semibold text-slate-900">内容准备</h2>
            <p className="mt-1 text-sm text-slate-500">围绕当前商品检查知识、素材和创作方向</p>
          </div>
          <span className="text-xs text-slate-400">资料引用 {String(consumption?.creations_total ?? 0)} 次</span>
        </div>

        <div className="grid gap-3 md:grid-cols-2">
          <OverviewCapabilityRow
            icon={<BookOpen className="h-4 w-4" />}
            label="知识条目"
            value={coverage?.knowledge_count ?? 0}
            detail="补充卖点、场景与常见问题"
            onClick={() => onSelectTab("knowledge")}
          />
          <OverviewCapabilityRow
            icon={<ImageIcon className="h-4 w-4" />}
            label="素材文件"
            value={coverage?.asset_count ?? 0}
            detail="管理图片、文档和文案素材"
            onClick={() => onSelectTab("assets")}
          />
          <OverviewCapabilityRow
            icon={<Layers className="h-4 w-4" />}
            label="策略单元"
            value={coverage?.strategy_unit_count ?? 0}
            detail="维护平台表达方向和创作约束"
            onClick={() => onSelectTab("strategy")}
          />
          <OverviewCapabilityRow
            icon={<Sparkles className="h-4 w-4" />}
            label="内容选题"
            value={coverage?.topic_count ?? 0}
            detail="查看策略方向沉淀出的选题"
            onClick={() => onSelectTab("strategy")}
          />
        </div>

        <div className="mt-4 border-t border-slate-100 pt-4 text-sm">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-slate-900">使用记录</span>
            <span className="text-slate-500">当前商品资料已被引用 {String(consumption?.creations_total ?? 0)} 次</span>
          </div>
          <div className="flex flex-wrap gap-2 text-xs text-slate-500">
            {sourceEntries.length === 0 ? (
              <span>暂无引用记录</span>
            ) : (
              sourceEntries.map(([source, count]) => (
                <span key={source} className="rounded-full bg-slate-50 px-2.5 py-1">
                  {sourceTypeLabel(source)} {String(count)}
                </span>
              ))
            )}
          </div>
        </div>
      </section>
    </div>
  );
}

function KnowledgeTab({
  offerId,
  items,
  onChanged,
}: {
  offerId: string;
  items: KnowledgeItemResponse[];
  onChanged: () => void;
}) {
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [knowledgeType, setKnowledgeType] = useState("general");
  const [working, setWorking] = useState<"add" | "infer" | "delete" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const addItem = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!title.trim()) return;
    setWorking("add");
    setError(null);
    try {
      await knowledgeApi.create({
        scope_type: "offer",
        scope_id: offerId,
        title: title.trim(),
        knowledge_type: knowledgeType,
        content_raw: content.trim(),
        source_type: "manual",
        language: "zh-CN",
      });
      setTitle("");
      setContent("");
      onChanged();
    } catch (err) {
      setError(getApiErrorMessage(err, "新增知识失败"));
    } finally {
      setWorking(null);
    }
  };

  const inferKnowledge = async () => {
    setWorking("infer");
    setError(null);
    try {
      const result = await offersApi.inferPersistedKnowledge(offerId, { language: "zh-CN" });
      if (!result.success) {
        setError(result.reason || "知识整理失败");
        return;
      }
      onChanged();
    } catch (err) {
      setError(getApiErrorMessage(err, "知识整理失败"));
    } finally {
      setWorking(null);
    }
  };

  const deleteItem = async (id: string) => {
    setWorking("delete");
    setError(null);
    try {
      await knowledgeApi.delete(id);
      onChanged();
    } catch (err) {
      setError(getApiErrorMessage(err, "删除知识失败"));
    } finally {
      setWorking(null);
    }
  };

  return (
    <div className="space-y-5">
      {error && <div className="rounded-lg bg-red-50 border border-red-100 px-3 py-2 text-sm text-red-600">{error}</div>}

      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-slate-900">商品知识</h2>
          <button
            onClick={inferKnowledge}
            disabled={working !== null}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 text-white px-3 py-2 text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {working === "infer" ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCcw className="w-4 h-4" />}
            智能梳理
          </button>
        </div>

        <form onSubmit={addItem} className="grid grid-cols-1 lg:grid-cols-[160px_1fr_1fr_auto] gap-3 mb-5">
          <select
            value={knowledgeType}
            onChange={(event) => setKnowledgeType(event.target.value)}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
          >
            {Object.entries(KNOWLEDGE_TYPE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            placeholder="标题"
          />
          <input
            value={content}
            onChange={(event) => setContent(event.target.value)}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            placeholder="内容"
          />
          <button
            disabled={working !== null || !title.trim()}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-slate-900 text-white px-3 py-2 text-sm disabled:opacity-50"
          >
            {working === "add" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            添加
          </button>
        </form>

        <div className="space-y-2">
          {items.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-400">
              暂无知识条目
            </div>
          ) : (
            items.map((item) => (
              <div key={item.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3 flex gap-3">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs rounded-full bg-white border border-slate-200 px-2 py-0.5 text-slate-500">
                      {knowledgeTypeLabel(item.knowledge_type)}
                    </span>
                    <span className="text-xs text-slate-400">{sourceTypeLabel(item.source_type)}</span>
                  </div>
                  <div className="font-medium text-sm text-slate-800">{item.title}</div>
                  <p className="text-sm text-slate-500 line-clamp-2 mt-1" title={item.content_raw || undefined}>{item.content_raw || "无正文"}</p>
                  <KnowledgeEditor item={item} onSaved={onChanged} />
                </div>
                <button
                  onClick={() => deleteItem(item.id)}
                  disabled={working !== null}
                  className="h-8 w-8 rounded-lg flex items-center justify-center text-slate-400 hover:bg-red-50 hover:text-red-600"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

function formatTags(tags: AssetResponse["tags_json"]) {
  if (!tags) return "";
  if (Array.isArray(tags)) return tags.join(", ");
  return Object.entries(tags)
    .flatMap(([category, values]) => values.map((value) => formatTagLabel(category, value)))
    .join(", ");
}

function parseTags(input: string) {
  const tags: Record<string, string[]> = {};
  for (const part of input.split(/[,，\n]/).map((item) => item.trim()).filter(Boolean)) {
    const [rawCategory, ...rest] = part.split(/[:：]/);
    const value = rest.length > 0 ? rest.join(":").trim() : rawCategory.trim();
    const category = rest.length > 0 ? rawCategory.trim() || "manual" : "manual";
    if (!value) continue;
    tags[category] = [...(tags[category] ?? []), value];
  }
  return tags;
}

function inferAssetType(file: File): AssetType {
  if (file.type.startsWith("image/")) return "image";
  if (file.type.startsWith("video/")) return "video";
  if (file.type.startsWith("audio/")) return "audio";
  return "document";
}

function AssetPreview({ asset }: { asset: AssetResponse }) {
  const [failed, setFailed] = useState(false);
  if (asset.asset_type === "image") {
    if (!failed && assetHasUsablePreview(asset)) {
      return (
        <div className="relative h-full w-full">
          <img
            src={assetThumbnailUrl(asset.id)}
            alt={asset.title || asset.file_name}
            onError={() => setFailed(true)}
            className="h-full w-full object-cover"
          />
          {!assetHasUsableFile(asset) ? (
            <div className="absolute inset-x-1 bottom-1 rounded bg-amber-50/95 px-1 py-0.5 text-center text-[9px] font-semibold text-amber-700">
              历史文件不可用
            </div>
          ) : null}
        </div>
      );
    }
    return (
      <div className="flex h-full w-full flex-col items-center justify-center gap-1 bg-slate-100 px-2 text-center text-[11px] font-medium text-slate-400">
        <ImageIcon className="h-4 w-4" />
        {assetHasUsableFile(asset) ? "预览暂不可用" : "历史文件不可用"}
      </div>
    );
  }
  return (
    <div className="flex h-full w-full items-center justify-center bg-slate-100 text-xs font-medium text-slate-400">
      {assetTypeLabel(asset.asset_type)}
    </div>
  );
}

function TagAnalyticsStrip({ items }: { items: TagAnalyticsItem[] }) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
      <div className="mb-2 text-xs font-semibold text-slate-500">素材标签分布</div>
      {items.length === 0 ? (
        <div className="text-xs text-slate-400">暂无可统计的标签，上传素材或补充标签后会在这里汇总</div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {items.map((item) => (
            <span key={`${item.category || "tag"}-${item.tag}`} className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-600">
              {item.category ? formatTagLabel(item.category, item.tag) : tagValueLabel(item.tag)}
              <span className="ml-1 text-slate-400">{item.count}</span>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function formatAssetSliceTime(slice: AssetSliceResponse) {
  if (slice.start_ms === null || slice.start_ms === undefined) return "全文片段";
  const start = Math.floor(slice.start_ms / 1000);
  const end = slice.end_ms === null || slice.end_ms === undefined ? null : Math.floor(slice.end_ms / 1000);
  const fmt = (value: number) => `${Math.floor(value / 60)}:${String(value % 60).padStart(2, "0")}`;
  return end === null ? fmt(start) : `${fmt(start)} - ${fmt(end)}`;
}

function formatSliceTags(value?: Record<string, unknown> | null) {
  if (!value) return "";
  return Object.entries(value)
    .flatMap(([category, raw]) => {
      if (Array.isArray(raw)) return raw.map((item) => formatTagLabel(category, String(item)));
      if (typeof raw === "string" || typeof raw === "number") return [formatTagLabel(category, String(raw))];
      return [];
    })
    .join(", ");
}

function AssetsTab({ offerId, onChanged }: { offerId: string; onChanged: () => void }) {
  const [searchDraft, setSearchDraft] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [pageSize, setPageSize] = useState(24);
  const { data, error, isLoading, mutate } = useSWR(
    ["offer-assets", offerId, searchQuery, pageSize],
    () => assetsApi.search({ q: searchQuery || null, scope_type: "offer", scope_id: offerId, page: 1, page_size: pageSize })
  );
  const { data: tagAnalytics, mutate: mutateTagAnalytics } = useSWR(
    ["offer-asset-tags", offerId],
    () => assetsApi.tagAnalytics({ scope_type: "offer", scope_id: offerId })
  );
  const assets = data?.items ?? [];
  const topTags = (tagAnalytics?.items ?? []).slice(0, 12);
  const [working, setWorking] = useState<string | null>(null);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [titleDraft, setTitleDraft] = useState("");
  const [tagDraft, setTagDraft] = useState("");
  const [copyTitle, setCopyTitle] = useState("");
  const [copyText, setCopyText] = useState("");
  const [copyTags, setCopyTags] = useState("");
  const [jobs, setJobs] = useState<Record<string, AssetProcessingJobResponse[]>>({});
  const [drawerAsset, setDrawerAsset] = useState<AssetResponse | null>(null);
  const [slices, setSlices] = useState<Record<string, AssetSliceResponse[]>>({});
  const [sliceLoading, setSliceLoading] = useState(false);
  const [sliceError, setSliceError] = useState<string | null>(null);

  const openCopy = (asset: AssetResponse) => {
    setDrawerAsset(asset);
    setSliceError(null);
  };

  const filteredAssets = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return assets;
    return assets.filter((asset) => {
      const haystack = [
        asset.title,
        asset.file_name,
        asset.content_text,
        assetTypeLabel(asset.asset_type),
        assetParseStatusLabel(asset.parse_status),
        formatTags(asset.tags_json),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return haystack.includes(query);
    });
  }, [assets, searchQuery]);

  const refresh = async () => {
    await mutate();
    await mutateTagAnalytics();
    onChanged();
  };

  const uploads = useFileBatch(async (file: File) => {
    return assetsApi.upload({ file, scope_type: "offer", scope_id: offerId, asset_type: inferAssetType(file), language: "zh-CN" });
  });
  const uploadAsset = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    await uploads.add(files);
    await refresh();
  };

  const startEdit = (asset: AssetResponse) => {
    setEditingId(asset.id);
    setTitleDraft(asset.title || asset.file_name);
    setTagDraft(formatTags(asset.tags_json));
    setMessage(null);
  };

  const saveTags = async () => {
    if (!editingId) return;
    setWorking(editingId);
    setMessage(null);
    try {
      await assetsApi.update(editingId, {
        title: titleDraft.trim() || null,
        tags_json: parseTags(tagDraft),
      });
      setEditingId(null);
      setMessage({ type: "success", text: "素材信息已保存。" });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "保存素材标签失败") });
    } finally {
      setWorking(null);
    }
  };

  const createCopyAsset = async () => {
    const title = copyTitle.trim();
    const content = copyText.trim();
    if (!title || !content) {
      setMessage({ type: "error", text: "请先填写文案标题和正文。" });
      return;
    }
    setWorking("copy");
    setMessage(null);
    try {
      await assetsApi.copy({
        scope_type: "offer",
        scope_id: offerId,
        title,
        content_text: content,
        tags: copyTags.trim() ? parseTags(copyTags) : undefined,
        language: "zh-CN",
      });
      setCopyTitle("");
      setCopyText("");
      setCopyTags("");
      setSearchDraft(title);
      setSearchQuery(title);
      setPageSize(24);
      setMessage({ type: "success", text: "文案素材已保存。" });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "文案素材保存失败") });
    } finally {
      setWorking(null);
    }
  };

  const reparseAsset = async (assetId: string) => {
    setWorking(assetId);
    setMessage(null);
    try {
      await assetsApi.parse(assetId);
      const nextJobs = await assetsApi.processingJobs(assetId);
      setJobs((current) => ({ ...current, [assetId]: nextJobs }));
      setMessage({ type: "success", text: "已提交重新识别，请稍后查看识别记录。" });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "重新识别失败") });
    } finally {
      setWorking(null);
    }
  };

  const loadJobs = async (assetId: string) => {
    setWorking(assetId);
    setMessage(null);
    try {
      const nextJobs = await assetsApi.processingJobs(assetId);
      setJobs((current) => ({ ...current, [assetId]: nextJobs }));
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "识别记录读取失败") });
    } finally {
      setWorking(null);
    }
  };

  const openSlices = async (asset: AssetResponse) => {
    setDrawerAsset(asset);
    setSliceError(null);
    if (slices[asset.id]) return;
    setSliceLoading(true);
    try {
      const nextSlices = await assetsApi.slices(asset.id);
      setSlices((current) => ({ ...current, [asset.id]: nextSlices }));
    } catch (err) {
      setSliceError(getApiErrorMessage(err, "素材片段读取失败"));
    } finally {
      setSliceLoading(false);
    }
  };

  const deleteAsset = async (assetId: string) => {
    if (!window.confirm("确认删除这个素材？")) return;
    setWorking(assetId);
    setMessage(null);
    try {
      await assetsApi.delete(assetId);
      setMessage({ type: "success", text: "素材已删除。" });
      if (drawerAsset?.id === assetId) setDrawerAsset(null);
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "删除素材失败") });
    } finally {
      setWorking(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid gap-4 xl:grid-cols-[320px_minmax(0,1fr)]">
        <aside className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="mb-3">
              <h2 className="font-semibold text-slate-900">商品素材</h2>
              <p className="mt-1 text-xs leading-5 text-slate-400">围绕当前商品管理图片、文档和可复用文案</p>
            </div>
            <div className="flex gap-2">
              <div className="relative min-w-0 flex-1">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={searchDraft}
                  onChange={(event) => setSearchDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      setPageSize(24);
                      setSearchQuery(searchDraft.trim());
                    }
                  }}
                  className="w-full rounded-lg border border-gray-300 px-9 py-2 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500"
                  placeholder="搜索标题、正文或标签"
                />
              </div>
              <button
                onClick={() => {
                  setPageSize(24);
                  setSearchQuery(searchDraft.trim());
                }}
                className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-all duration-200 hover:bg-blue-700 active:scale-95"
              >
                搜索
              </button>
            </div>
            {searchQuery && (
              <button
                onClick={() => {
                  setSearchDraft("");
                  setSearchQuery("");
                  setPageSize(24);
                }}
                className="mt-2 text-xs text-slate-400 hover:text-slate-700"
              >
                清除搜索
              </button>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="mb-3 flex items-center justify-between gap-3">
              <div>
                <div className="text-sm font-semibold text-slate-900">补充素材</div>
                <div className="mt-1 text-xs text-slate-400">上传文件或保存文案，都会进入当前商品素材；单个文件最多 25 MiB</div>
              </div>
              <label className="inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-slate-200 text-slate-500 transition-all duration-200 hover:bg-slate-50 active:scale-95" title="上传素材" aria-label="上传素材">
                {uploads.busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                <input type="file" multiple disabled={uploads.busy} className="hidden" onChange={uploadAsset} />
              </label>
            </div>
              <FileResults {...uploads} retry={async () => { await uploads.retry(); await refresh(); }} />

            <div className="space-y-2">
              <input
                value={copyTitle}
                onChange={(event) => setCopyTitle(event.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500"
                placeholder="文案素材标题"
              />
              <textarea
                value={copyText}
                onChange={(event) => setCopyText(event.target.value)}
                rows={4}
                className="w-full resize-none rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500"
                placeholder="粘贴可复用的卖点、证言或场景文案"
              />
              <input
                value={copyTags}
                onChange={(event) => setCopyTags(event.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500"
                placeholder="标签：场景：外墙，卖点：防火"
              />
              <button
                onClick={createCopyAsset}
                disabled={working === "copy"}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-all duration-200 hover:bg-blue-700 active:scale-95 disabled:opacity-50"
              >
                {working === "copy" ? <Loader2 className="h-4 w-4 animate-spin" /> : <FilePlus2 className="h-4 w-4" />}
                新建文案素材
              </button>
            </div>
          </div>

          <TagAnalyticsStrip items={topTags} />
        </aside>

        <section className="min-w-0 rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-col gap-3 border-b border-slate-100 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="text-sm font-semibold text-slate-900">素材列表</div>
              <div className="mt-1 text-xs text-slate-400">
                共 {data?.total ?? assets.length} 条{searchQuery ? `，当前筛出 ${filteredAssets.length} 条` : ""}
              </div>
            </div>
            {message && (
              <div className={`rounded-lg border px-3 py-2 text-xs ${
                message.type === "success"
                  ? "border-emerald-100 bg-emerald-50 text-emerald-700"
                  : "border-red-100 bg-red-50 text-red-600"
              }`}>
                {message.text}
              </div>
            )}
          </div>

          {error && <div className="m-4 rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{getApiErrorMessage(error, "素材读取失败")}</div>}

          {isLoading ? (
            <div className="space-y-0 p-4">
              {[1, 2, 3, 4, 5].map(i => <SkeletonCustom key={i} className="mb-3 h-24 w-full" />)}
            </div>
          ) : filteredAssets.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-400">
              {searchQuery ? "没有找到匹配的素材。换个关键词或清除搜索后再看。" : "当前商品暂无素材。上传文件或保存文案后，可在这里集中管理。"}
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {filteredAssets.map((asset) => (
                <div key={asset.id} className="p-4 transition-colors hover:bg-slate-50/70">
                  <div className="flex gap-4">
                    <div className="h-24 w-24 shrink-0 overflow-hidden rounded-lg border border-slate-100 bg-slate-50">
                      <AssetPreview asset={asset} />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                        <div className="min-w-0">
                          <div className="truncate text-sm font-semibold text-slate-900" title={asset.title || asset.file_name}>{asset.title || asset.file_name}</div>
                          <div className="mt-1 flex flex-wrap gap-1.5 text-[11px]">
                            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-500">{assetTypeLabel(asset.asset_type)}</span>
                            <span className="rounded-full bg-blue-50 px-2 py-0.5 text-blue-600">{assetParseStatusLabel(asset.parse_status)}</span>
                            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-500">{assetStatusLabel(asset.status)}</span>
                          </div>
                        </div>
                        <div className="flex shrink-0 flex-wrap gap-2">
                          {asset.asset_type === "copy" ? (
                            <button type="button" onClick={() => openCopy(asset)} className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-all duration-200 hover:bg-white active:scale-95">
                              查看文案
                            </button>
                          ) : assetHasUsableFile(asset) ? (
                            <a href={assetFileUrl(asset.id)} target="_blank" rel="noreferrer" className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-all duration-200 hover:bg-white active:scale-95">
                              查看
                            </a>
                          ) : (
                            <button type="button" disabled title="历史文件不可用" className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-700 disabled:cursor-not-allowed disabled:opacity-70">
                              历史文件不可用
                            </button>
                          )}
                          {asset.asset_type === "video" && (
                            <button onClick={() => openSlices(asset)} className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-all duration-200 hover:bg-white active:scale-95">
                              查看视频分段
                            </button>
                          )}
                          <button onClick={() => startEdit(asset)} className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-all duration-200 hover:bg-white active:scale-95">
                            修正
                          </button>
                          <button onClick={() => reparseAsset(asset.id)} disabled={working === asset.id || !assetHasUsableFile(asset)} title={assetHasUsableFile(asset) ? undefined : "历史文件不可用"} className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-all duration-200 hover:bg-white active:scale-95 disabled:cursor-not-allowed disabled:opacity-50">
                            {working === asset.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCcw className="h-3 w-3" />}
                            重新识别
                          </button>
                          <button onClick={() => loadJobs(asset.id)} disabled={working === asset.id} className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-all duration-200 hover:bg-white active:scale-95 disabled:opacity-50">
                            识别记录
                          </button>
                          <button onClick={() => deleteAsset(asset.id)} disabled={working === asset.id} className="rounded-lg border border-red-100 px-3 py-1.5 text-xs font-medium text-red-600 transition-all duration-200 hover:bg-red-50 active:scale-95 disabled:opacity-50">
                            删除
                          </button>
                        </div>
                      </div>

                      <div className="mt-3 line-clamp-2 text-xs leading-5 text-slate-500" title={asset.content_text || formatTags(asset.tags_json) || undefined}>
                        {asset.content_text || formatTags(asset.tags_json) || "暂无业务标签"}
                      </div>

                      {editingId === asset.id && (
                        <div className="mt-4 grid gap-3 rounded-lg border border-blue-100 bg-blue-50 p-3">
                          <input
                            value={titleDraft}
                            onChange={(event) => setTitleDraft(event.target.value)}
                            className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500"
                            placeholder="素材标题"
                          />
                          <textarea
                            value={tagDraft}
                            onChange={(event) => setTagDraft(event.target.value)}
                            rows={3}
                            className="resize-none rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500"
                            placeholder="标签格式：主体：商品，场景：转化，渠道：小红书"
                          />
                          <div className="flex justify-end gap-2">
                            <button onClick={() => setEditingId(null)} className="rounded-lg px-3 py-2 text-sm font-medium text-slate-500 transition-all duration-200 hover:bg-white/70 active:scale-95">取消</button>
                            <button onClick={saveTags} disabled={working === asset.id} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-all duration-200 active:scale-95 disabled:opacity-50">
                              {working === asset.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                              保存
                            </button>
                          </div>
                        </div>
                      )}

                      {jobs[asset.id] && (
                        <div className="mt-4 rounded-lg bg-slate-50 p-3">
                          <div className="mb-2 text-xs font-semibold text-slate-500">识别记录</div>
                          {jobs[asset.id].length === 0 ? (
                            <div className="text-xs text-slate-400">暂无识别记录</div>
                          ) : (
                            <div className="space-y-1">
                              {jobs[asset.id].map((job) => (
                                <div key={job.id} className="grid gap-2 text-xs text-slate-500 sm:grid-cols-[1fr_1fr_2fr]">
                                  <span>{processingJobTypeLabel(job.job_type)}</span>
                                  <span>{processingStatusLabel(job.status)}</span>
                                  <span className="truncate" title={job.error_msg || job.finished_at || job.created_at}>{job.error_msg || job.finished_at || job.created_at}</span>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
              {(data?.total ?? 0) > assets.length && (
                <div className="p-4 text-center">
                  <button
                    onClick={() => setPageSize((current) => current + 24)}
                    className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 transition-all duration-200 hover:bg-slate-50 active:scale-95"
                  >
                    加载更多素材
                  </button>
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      {drawerAsset && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/20">
          <button className="hidden flex-1 cursor-default lg:block" aria-label="关闭片段面板" onClick={() => setDrawerAsset(null)} />
          <aside className="flex h-full w-full max-w-xl flex-col border-l border-slate-200 bg-white shadow-md">
            <div className="flex items-start justify-between gap-4 border-b border-slate-100 p-5">
              <div className="min-w-0">
                <div className="text-xs font-medium text-blue-600">{drawerAsset.asset_type === "copy" ? "文案素材" : "视频分段"}</div>
                <h3 className="mt-1 truncate text-lg font-semibold text-slate-900" title={drawerAsset.title || drawerAsset.file_name}>{drawerAsset.title || drawerAsset.file_name}</h3>
                <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-500">{assetTypeLabel(drawerAsset.asset_type)}</span>
                  <span className="rounded-full bg-blue-50 px-2 py-0.5 text-blue-600">{assetParseStatusLabel(drawerAsset.parse_status)}</span>
                </div>
              </div>
              <button
                onClick={() => setDrawerAsset(null)}
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-200 text-slate-500 transition-all duration-200 hover:bg-slate-50 active:scale-95"
                aria-label="关闭片段面板"
                title="关闭"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto p-5">
              {drawerAsset.content_text && (
                <div className="mb-4 rounded-lg border border-slate-100 bg-slate-50 p-3 text-sm leading-6 text-slate-600">
                  {drawerAsset.content_text}
                </div>
              )}
              {drawerAsset.asset_type === "copy" ? (
                <div className="rounded-lg border border-dashed border-slate-200 p-4 text-xs text-slate-500">
                  文案正文已从素材记录读取；该类型不产生文件下载地址。
                </div>
              ) : sliceError && <div className="mb-4 rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{sliceError}</div>}
              {drawerAsset.asset_type !== "copy" && (sliceLoading ? (
                <div className="space-y-3">
                  {[1, 2, 3].map((item) => <SkeletonCustom key={item} className="h-24 w-full" />)}
                </div>
              ) : (slices[drawerAsset.id] ?? []).length === 0 ? (
                <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-400">
                  暂无视频分段。完成视频处理后，将按时长显示基础分段；当前不包含语音转写或镜头语义识别。
                </div>
              ) : (
                <div className="space-y-3">
                  {(slices[drawerAsset.id] ?? []).map((slice) => {
                    const tags = [
                      formatSliceTags(slice.usage_tags_json),
                      formatSliceTags(slice.scene_tags_json),
                      formatSliceTags(slice.audience_tags_json),
                      formatSliceTags(slice.selling_point_refs_json),
                      formatSliceTags(slice.channel_fit_json),
                    ].filter(Boolean).join(", ");
                    return (
                      <div key={slice.id} className="rounded-lg border border-slate-200 p-4">
                        <div className="mb-2 flex items-center justify-between gap-3">
                          <span className="text-xs font-semibold text-slate-500">{formatAssetSliceTime(slice)}</span>
                          <span className="text-xs text-slate-400">复用分 {normalizeScore(slice.reuse_score)}</span>
                        </div>
                        <p className="text-sm leading-6 text-slate-700">{slice.summary || slice.transcript || "暂无片段说明"}</p>
                        {tags && <div className="mt-3 text-xs leading-5 text-slate-500">{tags}</div>}
                      </div>
                    );
                  })}
                </div>
              ))}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}

function StrategyTab({
  offer,
  knowledgeItems,
  onChanged,
}: {
  offer: OfferResponse;
  knowledgeItems: KnowledgeItemResponse[];
  onChanged: () => void;
}) {
  const [selectedId, setSelectedId] = useState<string | null | undefined>(undefined);
  const [formOpen, setFormOpen] = useState(false);
  const [draft, setDraft] = useState({
    name: "",
    audience_segment: "",
    scenario: "",
    marketing_objective: "",
    channel: "",
    notes: "",
    status: "active",
  });
  const [working, setWorking] = useState<string | null>(null);
  const [message, setMessage] = useState<{ type: "error" | "success"; text: string } | null>(null);

  const listState = useSWR(["offer-strategy-units", offer.id], () =>
    strategyUnitsApi.list({ offer_id: offer.id, page: 1, page_size: 100 })
  );
  const units = useMemo(() => listState.data?.items ?? [], [listState.data?.items]);
  const selectedUnit = units.find((unit) => unit.id === selectedId) ?? null;
  const audienceOptions = uniqueKnowledgeTitles(
    knowledgeItems,
    "audience",
    selectedUnit?.audience_segment ?? draft.audience_segment
  );
  const scenarioOptions = uniqueKnowledgeTitles(
    knowledgeItems,
    "scenario",
    selectedUnit?.scenario ?? draft.scenario
  );
  const channelOptions = knowledgeChannelOptions(knowledgeItems, selectedUnit?.channel ?? draft.channel);
  const detailKey = selectedUnit ? ["strategy-unit-detail", selectedUnit.id] : null;
  const coverageState = useSWR(detailKey ? [...detailKey, "coverage"] : null, () =>
    strategyUnitsApi.reviewCoverage(selectedUnit!.id)
  );
  const knowledgeLinksState = useSWR(detailKey ? [...detailKey, "knowledge-links"] : null, () =>
    strategyUnitsApi.listKnowledgeLinks(selectedUnit!.id, { page: 1, page_size: 100 })
  );
  const assetLinksState = useSWR(detailKey ? [...detailKey, "asset-links"] : null, () =>
    strategyUnitsApi.listAssetLinks(selectedUnit!.id, { page: 1, page_size: 100 })
  );
  const recommendedKnowledgeState = useSWR(detailKey ? [...detailKey, "recommended-knowledge"] : null, () =>
    strategyUnitsApi.recommendedKnowledge(selectedUnit!.id)
  );
  const recommendedAssetsState = useSWR(detailKey ? [...detailKey, "recommended-assets"] : null, () =>
    strategyUnitsApi.recommendedAssets(selectedUnit!.id)
  );

  const refresh = async () => {
    await Promise.all([
      listState.mutate(),
      coverageState.mutate(),
      knowledgeLinksState.mutate(),
      assetLinksState.mutate(),
      recommendedKnowledgeState.mutate(),
      recommendedAssetsState.mutate(),
    ]);
    onChanged();
  };

  useEffect(() => {
    if (selectedId === undefined && units[0]?.id) setSelectedId(units[0].id);
  }, [selectedId, units]);

  useEffect(() => {
    if (!selectedUnit) {
      setDraft({ name: "", audience_segment: "", scenario: "", marketing_objective: "", channel: "", notes: "", status: "active" });
      return;
    }
    setDraft({
      name: strategyTextLabel(selectedUnit.name),
      audience_segment: selectedUnit.audience_segment ?? "",
      scenario: selectedUnit.scenario ?? "",
      marketing_objective: selectedUnit.marketing_objective ?? "",
      channel: selectedUnit.channel ?? "",
      notes: selectedUnit.notes ?? "",
      status: selectedUnit.status ?? "active",
    });
  }, [selectedUnit]);

  const clearForCreate = () => {
    setSelectedId(null);
    setDraft({ name: "", audience_segment: "", scenario: "", marketing_objective: "", channel: "", notes: "", status: "active" });
    setMessage(null);
    setFormOpen(true);
  };

  const openForEdit = () => {
    if (!selectedUnit) return;
    setFormOpen(true);
    setMessage(null);
  };

  const saveUnit = async (event: React.FormEvent) => {
    event.preventDefault();
    setWorking("save-unit");
    setMessage(null);
    try {
      const payload = {
        name: draft.name.trim() || null,
        audience_segment: draft.audience_segment.trim() || null,
        scenario: draft.scenario.trim() || null,
        marketing_objective: draft.marketing_objective.trim() || null,
        channel: draft.channel.trim() || null,
        notes: draft.notes.trim() || null,
        status: draft.status || "active",
        language: "zh-CN",
      };
      const unit = selectedUnit
        ? await strategyUnitsApi.update(selectedUnit.id, payload)
        : await strategyUnitsApi.create({ ...payload, workspace_id: offer.workspace_id, offer_id: offer.id });
      setSelectedId(unit.id);
      setFormOpen(false);
      await refresh();
      setMessage({ type: "success", text: "创作方向已保存" });
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "保存创作方向失败") });
    } finally {
      setWorking(null);
    }
  };

  const deleteUnit = async (unit: StrategyUnitResponse) => {
    if (!window.confirm("确认删除这个创作方向？")) return;
    setWorking(unit.id);
    setMessage(null);
    try {
      await strategyUnitsApi.delete(unit.id);
      setSelectedId(null);
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "删除创作方向失败") });
    } finally {
      setWorking(null);
    }
  };

  const addKnowledge = async (itemId: string) => {
    if (!selectedUnit) return;
    setWorking(`knowledge-${itemId}`);
    setMessage(null);
    try {
      await strategyUnitsApi.createKnowledgeLink(selectedUnit.id, { knowledge_item_id: itemId, role: "general", priority: 0 });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "绑定知识失败") });
    } finally {
      setWorking(null);
    }
  };

  const removeKnowledge = async (link: KnowledgeLinkResponse) => {
    if (!selectedUnit) return;
    setWorking(link.id);
    setMessage(null);
    try {
      await strategyUnitsApi.deleteKnowledgeLink(selectedUnit.id, link.id);
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "移除知识失败") });
    } finally {
      setWorking(null);
    }
  };

  const addAsset = async (assetId: string) => {
    if (!selectedUnit) return;
    setWorking(`asset-${assetId}`);
    setMessage(null);
    try {
      await strategyUnitsApi.createAssetLink(selectedUnit.id, { asset_id: assetId, role: "general", priority: 0 });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "绑定素材失败") });
    } finally {
      setWorking(null);
    }
  };

  const removeAsset = async (link: AssetLinkResponse) => {
    if (!selectedUnit) return;
    setWorking(link.id);
    setMessage(null);
    try {
      await strategyUnitsApi.deleteAssetLink(selectedUnit.id, link.id);
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "移除素材失败") });
    } finally {
      setWorking(null);
    }
  };

  const generateTopics = async () => {
    if (!selectedUnit) return;
    setWorking("generate-topics");
    setMessage(null);
    try {
      const result = await strategyUnitsApi.generateTopics(selectedUnit.id, { channel: selectedUnit.channel || undefined, language: "zh-CN", count: 5 });
      await refresh();
      setMessage({ type: "success", text: `已生成 ${result.plans?.length ?? result.count ?? 0} 个选题` });
    } catch (err) {
      if (isAxiosError(err) && (["ECONNABORTED", "ETIMEDOUT", "ERR_NETWORK"].includes(err.code ?? "") || err.response?.status === 504)) {
        try {
          await refresh();
          setMessage({ type: "error", text: "生成结果尚未确认，已刷新选题列表。请稍后再次刷新查看，避免重复提交。" });
        } catch {
          setMessage({ type: "error", text: "生成结果尚未确认，列表刷新也未完成。请稍后刷新查看，避免重复提交。" });
        }
      } else {
        setMessage({ type: "error", text: getApiErrorMessage(err, "生成选题失败") });
      }
    } finally {
      setWorking(null);
    }
  };

  const canSaveUnit = Boolean(
    draft.name.trim() || draft.audience_segment || draft.scenario || draft.marketing_objective
  );

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-[300px_1fr]">
      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-semibold text-slate-900">创作方向</h2>
          <button onClick={clearForCreate} className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white">
            <Plus className="h-3.5 w-3.5" />
            新建
          </button>
        </div>
        {listState.error ? (
          <div className="rounded-lg border border-red-100 bg-red-50 p-3 text-sm text-red-600">{getApiErrorMessage(listState.error, "策略列表读取失败")}</div>
        ) : listState.isLoading ? (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {[1, 2, 3].map(i => <SkeletonCustom key={i} className="h-40 w-full" />)}
          </div>
        ) : units.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-200 p-6 text-center text-sm text-slate-400">当前商品暂无创作方向</div>
        ) : (
          <div className="space-y-2">
            {units.map((unit) => (
              <button
                key={unit.id}
                onClick={() => setSelectedId(unit.id)}
                className={`w-full rounded-lg border p-3 text-left transition-colors ${
                  selectedId === unit.id ? "border-blue-200 bg-blue-50" : "border-slate-100 bg-slate-50 hover:bg-white"
                }`}
              >
                <div className="truncate text-sm font-semibold text-slate-900" title={strategyTextLabel(unit.name)}>{strategyTextLabel(unit.name)}</div>
                <div className="mt-1 flex flex-wrap gap-1 text-[11px] text-slate-500">
                  {unit.channel && <span className="rounded-full bg-white px-2 py-0.5">{channelLabel(unit.channel)}</span>}
                  <span className="rounded-full bg-white px-2 py-0.5">{strategyStatusLabel(unit.status)}</span>
                  <span className="rounded-full bg-white px-2 py-0.5">{unit.topic_count ?? 0} 选题</span>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>

      <div className="space-y-5">
        {message && (
          <div className={`rounded-lg border px-3 py-2 text-sm ${message.type === "success" ? "border-emerald-100 bg-emerald-50 text-emerald-700" : "border-red-100 bg-red-50 text-red-600"}`}>
            {message.text}
          </div>
        )}

        {selectedUnit ? (
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="truncate font-semibold text-slate-900" title={strategyTextLabel(selectedUnit.name)}>{strategyTextLabel(selectedUnit.name)}</h2>
                  <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-700">{strategyStatusLabel(selectedUnit.status)}</span>
                </div>
                <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-500">
                  {selectedUnit.audience_segment && <span>受众：{selectedUnit.audience_segment}</span>}
                  {selectedUnit.scenario && <span>场景：{selectedUnit.scenario}</span>}
                  {selectedUnit.channel && <span>渠道：{channelLabel(selectedUnit.channel)}</span>}
                </div>
              </div>
              <div className="flex shrink-0 gap-2">
                <button type="button" onClick={openForEdit} className="rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 transition-colors hover:bg-slate-50">编辑</button>
                <button type="button" onClick={() => deleteUnit(selectedUnit)} disabled={working === selectedUnit.id} className="inline-flex items-center gap-1 rounded-lg border border-red-100 px-3 py-2 text-sm text-red-600 hover:bg-red-50 disabled:opacity-50">
                  <Trash2 className="h-3.5 w-3.5" />
                  删除
                </button>
              </div>
            </div>
          </section>
        ) : null}

        {selectedUnit ? (
          <>
            <CoveragePanel coverage={coverageState.data} loading={coverageState.isLoading} error={coverageState.error} />
            <StrategyLinksPanel
              unit={selectedUnit}
              coverage={coverageState.data}
              knowledgeLinks={knowledgeLinksState.data?.items ?? []}
              assetLinks={assetLinksState.data?.items ?? []}
              recommendedKnowledge={recommendedKnowledgeState.data?.items ?? []}
              recommendedAssets={recommendedAssetsState.data?.items ?? []}
              working={working}
              onAddKnowledge={addKnowledge}
              onRemoveKnowledge={removeKnowledge}
              onAddAsset={addAsset}
              onRemoveAsset={removeAsset}
              onGenerateTopics={generateTopics}
            />
          </>
        ) : (
          <div className="rounded-xl border border-dashed border-slate-200 bg-white p-8 text-center text-sm text-slate-400">
            <p>新建创作方向后，可查看覆盖度、绑定知识与素材并生成选题</p>
            <button type="button" onClick={clearForCreate} className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700">新建创作方向</button>
          </div>
        )}
      </div>

      {formOpen ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/45 p-4 backdrop-blur-[2px]" onMouseDown={(event) => event.target === event.currentTarget && setFormOpen(false)}>
          <section className="w-full max-w-lg overflow-hidden rounded-2xl border border-white/70 bg-white shadow-2xl">
            <header className="flex items-start justify-between border-b border-slate-100 px-6 py-4">
              <div>
                <h2 className="font-semibold text-slate-900">{selectedUnit ? "编辑创作方向" : "新建创作方向"}</h2>
                <p className="mt-1 text-xs text-slate-400">受众、场景与渠道优先引用当前商品知识</p>
              </div>
              <button type="button" onClick={() => setFormOpen(false)} className="rounded-lg p-1 text-slate-400 transition-colors hover:bg-slate-50 hover:text-slate-700" aria-label="关闭">
                <X className="h-5 w-5" />
              </button>
            </header>

            <form onSubmit={saveUnit}>
              <div className="max-h-[65vh] space-y-4 overflow-y-auto px-6 py-5">
                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium text-slate-700">名称 <span className="text-xs font-normal text-slate-400">选填，留空将自动命名</span></span>
                  <input value={draft.name} onChange={(event) => setDraft((current) => ({ ...current, name: event.target.value }))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100" placeholder="填写创作方向名称" />
                </label>

                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="block">
                    <span className="mb-1.5 block text-sm font-medium text-slate-700">目标受众</span>
                    <select value={draft.audience_segment} onChange={(event) => setDraft((current) => ({ ...current, audience_segment: event.target.value }))} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100">
                      <option value="" disabled hidden>{audienceOptions.length ? "请选择" : "知识中暂无目标受众"}</option>
                      {audienceOptions.map((option) => <option key={option} value={option}>{option}</option>)}
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1.5 block text-sm font-medium text-slate-700">使用场景</span>
                    <select value={draft.scenario} onChange={(event) => setDraft((current) => ({ ...current, scenario: event.target.value }))} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100">
                      <option value="" disabled hidden>{scenarioOptions.length ? "请选择" : "知识中暂无使用场景"}</option>
                      {scenarioOptions.map((option) => <option key={option} value={option}>{option}</option>)}
                    </select>
                  </label>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="block">
                    <span className="mb-1.5 block text-sm font-medium text-slate-700">营销目标</span>
                    <select value={draft.marketing_objective} onChange={(event) => setDraft((current) => ({ ...current, marketing_objective: event.target.value }))} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100">
                      {marketingObjectiveOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1.5 block text-sm font-medium text-slate-700">渠道</span>
                    <select value={draft.channel} onChange={(event) => setDraft((current) => ({ ...current, channel: event.target.value }))} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100">
                      <option value="" disabled hidden>{channelOptions.length ? "请选择" : "知识中暂无渠道线索"}</option>
                      {channelOptions.map((option) => <option key={option} value={option}>{channelLabel(option)}</option>)}
                    </select>
                  </label>
                </div>

                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium text-slate-700">状态</span>
                  <select value={draft.status} onChange={(event) => setDraft((current) => ({ ...current, status: event.target.value }))} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100">
                    <option value="active">启用中</option>
                    <option value="paused">暂停</option>
                    <option value="archived">已归档</option>
                  </select>
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium text-slate-700">备注</span>
                  <textarea value={draft.notes} onChange={(event) => setDraft((current) => ({ ...current, notes: event.target.value }))} rows={3} className="w-full resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100" placeholder="策略说明、执行要点" />
                </label>
              </div>

              <footer className="flex justify-end gap-3 border-t border-slate-100 px-6 py-4">
                <button type="button" onClick={() => setFormOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 transition-colors hover:bg-slate-50">取消</button>
                <button disabled={working === "save-unit" || !canSaveUnit} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50">
                  {working === "save-unit" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                  {selectedUnit ? "保存" : "创建"}
                </button>
              </footer>
            </form>
          </section>
        </div>
      ) : null}
    </div>
  );
}

function BrandKitTab({ offer }: { offer: OfferResponse }) {
  const kitsState = useSWR(["offer-brandkits", offer.id], () =>
    brandsApi.list({ scope_type: "offer", scope_id: offer.id, page: 1, page_size: 20 })
  );
  const kit = kitsState.data?.items?.[0] ?? null;
  const colorsState = useSWR<BrandKitColor[]>(kit ? ["brandkit-colors", kit.id] : null, () => brandsApi.colors(kit!.id));
  const fontsState = useSWR<BrandKitFont[]>(kit ? ["brandkit-fonts", kit.id] : null, () => brandsApi.fonts(kit!.id));
  const assetLinksState = useSWR(kit ? ["brandkit-assets", kit.id] : null, () => brandsApi.assetLinks(kit!.id, 24));

  if (kitsState.error) {
    return (
      <div className="rounded-xl border border-red-100 bg-red-50 p-5 text-sm text-red-600">
        {getApiErrorMessage(kitsState.error, "品牌套件读取失败")}
      </div>
    );
  }

  if (kitsState.isLoading) {
    return (
      <div className="space-y-4">
        <SkeletonCustom className="h-40 w-full" />
        <SkeletonCustom className="h-48 w-full" />
      </div>
    );
  }

  if (!kit) {
    return (
      <div className="rounded-xl border border-dashed border-slate-200 bg-white p-8 text-center shadow-sm">
        <Sparkles className="mx-auto mb-3 h-8 w-8 text-slate-300" />
        <h2 className="mb-2 text-base font-semibold text-slate-900">未配置品牌套件</h2>
        <p className="mx-auto mb-4 max-w-xl text-sm leading-6 text-slate-500">
          当前商品暂无可读取的品牌名称、语气、颜色、字体或 Logo 资产。请在品牌套件中心维护后再回到这里查看。
        </p>
        <Link
          href="/content/offers"
          className="inline-flex h-10 items-center justify-center rounded-lg bg-blue-600 px-4 text-sm font-medium text-white hover:bg-blue-700"
        >
          前往品牌套件
        </Link>
      </div>
    );
  }

  const colors = colorsState.data ?? [];
  const fonts = fontsState.data ?? [];
  const assetLinks = assetLinksState.data?.items ?? [];
  const linkedAssets = assetLinks.filter((link: BrandKitAssetLink) => link.asset);

  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-blue-600">品牌套件</p>
            <h2 className="mt-2 text-xl font-semibold text-slate-900">{kit.name || offer.name}</h2>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">
              {kit.description || kit.brand_voice || "该品牌套件暂未填写描述或品牌语气。"}
            </p>
          </div>
          <Link href="/content/offers" className="text-sm font-medium text-blue-600 hover:underline">
            前往品牌套件
          </Link>
        </div>
        {kit.brand_voice && (
          <div className="mt-5 rounded-lg border border-slate-100 bg-slate-50 p-4">
            <p className="mb-2 text-xs font-semibold text-slate-500">品牌语气</p>
            <p className="text-sm leading-6 text-slate-700">{kit.brand_voice}</p>
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-4 text-sm font-semibold text-slate-900">品牌色彩</h3>
          {colorsState.error ? (
            <p className="text-sm text-red-600">{getApiErrorMessage(colorsState.error, "品牌色彩读取失败")}</p>
          ) : colors.length === 0 ? (
            <p className="text-sm text-slate-400">暂未配置品牌色彩。</p>
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {colors.map((color) => (
                <div key={color.id} className="flex items-center gap-3 rounded-lg border border-slate-100 p-3">
                  <span className="h-10 w-10 rounded-lg border border-slate-200" style={{ backgroundColor: color.hex }} />
                  <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-800">{brandRoleLabel(color.role)}</p>
                    <p className="text-xs text-slate-500">{color.hex}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-4 text-sm font-semibold text-slate-900">字体配置</h3>
          {fontsState.error ? (
            <p className="text-sm text-red-600">{getApiErrorMessage(fontsState.error, "字体配置读取失败")}</p>
          ) : fonts.length === 0 ? (
            <p className="text-sm text-slate-400">暂未配置品牌字体。</p>
          ) : (
            <div className="space-y-3">
              {fonts.map((font) => (
                <div key={font.id} className="rounded-lg border border-slate-100 p-3">
                  <p className="text-sm font-medium text-slate-800">{font.font_name}</p>
                  <p className="mt-1 text-xs text-slate-500">{brandRoleLabel(font.role)}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="mb-4 text-sm font-semibold text-slate-900">Logo 与品牌资产</h3>
        {assetLinksState.error ? (
          <p className="text-sm text-red-600">{getApiErrorMessage(assetLinksState.error, "品牌资产读取失败")}</p>
        ) : linkedAssets.length === 0 ? (
          <p className="text-sm text-slate-400">暂未绑定 Logo 或品牌资产。</p>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
            {linkedAssets.map((link) => (
              <div key={link.id} className="overflow-hidden rounded-lg border border-slate-100">
                {link.asset?.mime_type?.startsWith("image/") ? (
                  <img
                    src={brandsApi.assetFileUrl(link.asset_id)}
                    alt={link.asset?.original_filename || link.role}
                    className="h-32 w-full object-cover"
                  />
                ) : (
                  <div className="flex h-32 items-center justify-center bg-slate-50">
                    <FileText className="h-8 w-8 text-slate-300" />
                  </div>
                )}
                <div className="p-3">
                  <p className="truncate text-sm font-medium text-slate-800" title={link.asset?.original_filename || brandRoleLabel(link.role)}>
                    {link.asset?.original_filename || brandRoleLabel(link.role)}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">{brandRoleLabel(link.role)}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function CoveragePanel({
  coverage,
  loading,
  error,
}: {
  coverage?: StrategyUnitCoverageReview;
  loading?: boolean;
  error?: unknown;
}) {
  if (error) {
    return <div className="rounded-xl border border-red-100 bg-red-50 p-4 text-sm text-red-600">{getApiErrorMessage(error, "覆盖情况读取失败")}</div>;
  }
  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonCustom className="h-48 w-full" />
        <SkeletonCustom className="h-48 w-full" />
      </div>
    );
  }
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="font-semibold text-slate-900">创作准备</h2>
          <p className="mt-1 text-xs leading-5 text-slate-400">只保留当前创作方向已经选用的资料与下一步动作</p>
        </div>
        <span className="w-fit rounded-full bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
          下一步：{actionLabel(coverage?.next_action)}
        </span>
      </div>
      <div className="grid overflow-hidden rounded-xl border border-slate-200 bg-slate-50/70 sm:grid-cols-3 sm:divide-x sm:divide-slate-200">
        {[
          { label: "已选知识", value: coverage?.linked_knowledge ?? 0 },
          { label: "已选素材", value: coverage?.linked_assets ?? 0 },
          { label: "已有选题", value: coverage?.topic_count ?? 0 },
        ].map((item) => (
          <div key={item.label} className="flex items-center justify-between border-b border-slate-200 px-4 py-3 last:border-b-0 sm:block sm:border-b-0">
            <span className="text-xs font-medium text-slate-500">{item.label}</span>
            <span className="text-base font-semibold tabular-nums text-slate-900 sm:mt-1 sm:block">{item.value}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

function StrategyLinksPanel({
  unit,
  coverage,
  knowledgeLinks,
  assetLinks,
  recommendedKnowledge,
  recommendedAssets,
  working,
  onAddKnowledge,
  onRemoveKnowledge,
  onAddAsset,
  onRemoveAsset,
  onGenerateTopics,
}: {
  unit: StrategyUnitResponse;
  coverage?: StrategyUnitCoverageReview;
  knowledgeLinks: KnowledgeLinkResponse[];
  assetLinks: AssetLinkResponse[];
  recommendedKnowledge: KnowledgeItemResponse[];
  recommendedAssets: AssetResponse[];
  working: string | null;
  onAddKnowledge: (id: string) => void;
  onRemoveKnowledge: (link: KnowledgeLinkResponse) => void;
  onAddAsset: (id: string) => void;
  onRemoveAsset: (link: AssetLinkResponse) => void;
  onGenerateTopics: () => void;
}) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <h2 className="font-semibold text-slate-900">策略素材与选题</h2>
        <div className="flex flex-wrap gap-2">
          <Link href={`/content/studio?step=1&offer_id=${unit.offer_id}&strategy_unit_id=${unit.id}`} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50">
            <Sparkles className="h-4 w-4" />
            去选题工坊
          </Link>
          <button onClick={onGenerateTopics} disabled={working === "generate-topics"} className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white disabled:opacity-50">
            {working === "generate-topics" ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCcw className="h-4 w-4" />}
            生成选题
          </button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <LinkColumn
          title="已绑定知识"
          empty="暂无绑定知识"
          items={knowledgeLinks.map((link) => ({
            id: link.id,
            title: link.knowledge_item?.title || "知识条目",
            meta: knowledgeTypeLabel(link.knowledge_item?.knowledge_type),
            onRemove: () => onRemoveKnowledge(link),
          }))}
        />
        <LinkColumn
          title="已绑定素材"
          empty="暂无绑定素材"
          items={assetLinks.map((link) => ({
            id: link.id,
            title: link.asset?.title || link.asset?.file_name || "素材",
            meta: assetTypeLabel(link.asset?.asset_type),
            onRemove: () => onRemoveAsset(link),
          }))}
        />
        <RecommendationColumn
          title="推荐绑定知识"
          empty="无待绑定知识"
          items={recommendedKnowledge.map((item) => ({
            id: item.id,
            title: item.title,
            meta: knowledgeTypeLabel(item.knowledge_type),
            onAdd: () => onAddKnowledge(item.id),
            disabled: working === `knowledge-${item.id}`,
          }))}
        />
        <RecommendationColumn
          title="推荐绑定素材"
          empty="无待绑定素材"
          items={recommendedAssets.map((asset) => ({
            id: asset.id,
            title: asset.title || asset.file_name,
            meta: assetTypeLabel(asset.asset_type),
            onAdd: () => onAddAsset(asset.id),
            disabled: working === `asset-${asset.id}`,
          }))}
        />
      </div>

      {!coverage?.is_ready_to_generate && (
        <div className="mt-4 rounded-lg border border-amber-100 bg-amber-50 px-3 py-2 text-sm text-amber-700">
          当前策略还未满足生成建议：{actionLabel(coverage?.next_action)}
        </div>
      )}
    </section>
  );
}

function LinkColumn({
  title,
  empty,
  items,
}: {
  title: string;
  empty: string;
  items: Array<{ id: string; title: string; meta: string; onRemove: () => void }>;
}) {
  return (
    <section aria-label={title} className="min-w-0 border-t border-slate-100 py-3 first:border-t-0 lg:first:border-t">
      <div className="mb-2 text-xs font-semibold text-slate-500">{title}</div>
      {items.length === 0 ? (
        <div className="text-xs text-slate-400">{empty}</div>
      ) : (
        <div>
          {items.map((item) => (
            <div key={item.id} className="flex items-center gap-2 border-b border-slate-100 py-2 text-sm last:border-b-0">
              <div className="min-w-0 flex-1">
                <div className="truncate font-medium text-slate-800" title={item.title}>{item.title}</div>
                <div className="text-xs text-slate-400">{item.meta}</div>
              </div>
              <button
                onClick={item.onRemove}
                aria-label={`移除 ${item.title}`}
                title="移除绑定"
                className="rounded-md p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function RecommendationColumn({
  title,
  empty,
  items,
}: {
  title: string;
  empty: string;
  items: Array<{ id: string; title: string; meta: string; onAdd: () => void; disabled?: boolean }>;
}) {
  return (
    <section aria-label={title} className="min-w-0 border-t border-slate-100 py-3 first:border-t-0 lg:first:border-t">
      <div className="mb-2 text-xs font-semibold text-slate-500">{title}</div>
      {items.length === 0 ? (
        <div className="text-xs text-slate-400">{empty}</div>
      ) : (
        <div>
          {items.slice(0, 6).map((item) => (
            <div key={item.id} className="flex items-center gap-2 border-b border-slate-100 py-2 text-sm last:border-b-0">
              <div className="min-w-0 flex-1">
                <div className="truncate font-medium text-slate-800" title={item.title}>{item.title}</div>
                <div className="text-xs text-slate-400">{item.meta}</div>
              </div>
              <button
                onClick={item.onAdd}
                disabled={item.disabled}
                aria-label={`绑定 ${item.title}`}
                title="绑定推荐项"
                className="rounded-md p-1 text-blue-600 hover:bg-blue-50 disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function MemoryTab({ offer, onChanged }: { offer: OfferResponse; onChanged: () => void }) {
  const [surfaceFilter, setSurfaceFilter] = useState<MemorySurface | "">("");
  const [scopeType, setScopeType] = useState<MemoryScopeType>("offer");
  const [surface, setSurface] = useState<MemorySurface>("all");
  const [content, setContent] = useState("");
  const [working, setWorking] = useState<string | null>(null);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editContent, setEditContent] = useState("");
  const [editSurface, setEditSurface] = useState<MemorySurface>("all");

  const {
    data: offerMemoryData,
    error: offerMemoryError,
    isLoading: offerMemoryLoading,
    mutate: mutateOfferMemories,
  } = useSWR(["offer-memories", offer.id], () =>
    memoriesApi.list({ scope_type: "offer", scope_id: offer.id, active_only: false })
  );
  const {
    data: workspaceMemoryData,
    error: workspaceMemoryError,
    isLoading: workspaceMemoryLoading,
    mutate: mutateWorkspaceMemories,
  } = useSWR(["workspace-memories", offer.workspace_id], () =>
    memoriesApi.list({ scope_type: "workspace", scope_id: offer.workspace_id, active_only: false })
  );
  const {
    data: effectiveMemoryData,
    error: effectiveMemoryError,
    isLoading: effectiveMemoryLoading,
    mutate: mutateEffectiveMemories,
  } = useSWR(["effective-memories", offer.id, surfaceFilter], () =>
    memoriesApi.forOffer(offer.id, { active_only: true, surface: surfaceFilter || undefined })
  );

  const offerMemories = offerMemoryData?.items ?? [];
  const workspaceMemories = workspaceMemoryData?.items ?? [];
  const managedMemories = [...offerMemories, ...workspaceMemories].sort(
    (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
  );
  const effectiveMemories = effectiveMemoryData?.items ?? [];
  const activeCount = managedMemories.filter((item) => item.is_active).length;
  const loading = offerMemoryLoading || workspaceMemoryLoading || effectiveMemoryLoading;
  const error = offerMemoryError || workspaceMemoryError || effectiveMemoryError;

  const refresh = async () => {
    await mutateOfferMemories();
    await mutateWorkspaceMemories();
    await mutateEffectiveMemories();
    onChanged();
  };

  const addMemory = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!content.trim()) return;
    setWorking("create");
    setMessage(null);
    try {
      await memoriesApi.create({
        scope_type: scopeType,
        scope_id: scopeType === "offer" ? offer.id : offer.workspace_id,
        content: content.trim(),
        surface,
        source: "manual",
      });
      setContent("");
      setMessage({ type: "success", text: "记忆已保存，后续创作会按范围引用。" });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "记忆保存失败") });
    } finally {
      setWorking(null);
    }
  };

  const startEdit = (memory: MemoryResponse) => {
    setEditingId(memory.id);
    setEditContent(memory.content);
    setEditSurface(memory.surface);
    setMessage(null);
  };

  const saveEdit = async (memory: MemoryResponse) => {
    if (!editContent.trim()) return;
    setWorking(`edit-${memory.id}`);
    setMessage(null);
    try {
      await memoriesApi.update(memory.id, { content: editContent.trim(), surface: editSurface });
      setEditingId(null);
      setMessage({ type: "success", text: "记忆已更新。" });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "记忆更新失败") });
    } finally {
      setWorking(null);
    }
  };

  const toggleMemory = async (memory: MemoryResponse) => {
    setWorking(`toggle-${memory.id}`);
    setMessage(null);
    try {
      await memoriesApi.update(memory.id, { is_active: !memory.is_active });
      setMessage({ type: "success", text: memory.is_active ? "记忆已暂停使用。" : "记忆已恢复使用。" });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "记忆状态更新失败") });
    } finally {
      setWorking(null);
    }
  };

  const removeMemory = async (memory: MemoryResponse) => {
    setWorking(`delete-${memory.id}`);
    setMessage(null);
    try {
      await memoriesApi.delete(memory.id);
      setMessage({ type: "success", text: "记忆已移除。" });
      await refresh();
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "记忆移除失败") });
    } finally {
      setWorking(null);
    }
  };

  return (
    <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
      <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-blue-600">Memory</p>
          <h2 className="mt-1 text-lg font-semibold text-slate-900">商品记忆</h2>
          <p className="mt-2 text-sm text-slate-500">
            记录稳定偏好、禁忌和表达习惯，保持后续图片与脚本创作一致。
          </p>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <StatCard label="可用记忆" value={activeCount} />
          <StatCard label="当前商品" value={offerMemories.length} />
          <StatCard label="企业共用" value={workspaceMemories.length} />
        </div>

        <form onSubmit={addMemory} className="space-y-4">
          <div>
            <div className="mb-2 text-xs font-semibold text-slate-500">使用范围</div>
            <div className="grid grid-cols-2 gap-2">
              {memoryScopeOptions.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => setScopeType(option.value)}
                  className={`rounded-lg border px-3 py-2 text-left transition-colors ${
                    scopeType === option.value
                      ? "border-blue-200 bg-blue-50 text-blue-700"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  <span className="block text-sm font-medium">{option.label}</span>
                  <span className="block text-xs text-slate-400">{option.description}</span>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-2 block text-xs font-semibold text-slate-500">引用场景</label>
            <select
              value={surface}
              onChange={(event) => setSurface(event.target.value as MemorySurface)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              {memorySurfaceOptions.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-2 block text-xs font-semibold text-slate-500">记忆内容</label>
            <textarea
              value={content}
              onChange={(event) => setContent(event.target.value)}
              rows={5}
              maxLength={500}
              className="w-full resize-none rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-100"
              placeholder="填写对外表达边界、承诺口径和引用限制"
            />
            <div className="mt-1 text-right text-xs text-slate-400">{content.length}/500</div>
          </div>

          <button
            disabled={working === "create" || !content.trim()}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:opacity-50"
          >
            {working === "create" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            保存记忆
          </button>
        </form>
      </section>

      <div className="space-y-5 min-w-0">
        {message && (
          <div className={`rounded-lg border px-3 py-2 text-sm ${message.type === "success" ? "border-emerald-100 bg-emerald-50 text-emerald-700" : "border-red-100 bg-red-50 text-red-600"}`}>
            {message.text}
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-red-100 bg-red-50 p-4 text-sm text-red-600">
            {getApiErrorMessage(error, "记忆读取失败")}
          </div>
        )}

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <h2 className="font-semibold text-slate-900">当前会被引用</h2>
              <p className="mt-1 text-sm text-slate-500">按当前商品合并企业共用和商品专属记忆</p>
            </div>
            <select
              value={surfaceFilter}
              onChange={(event) => setSurfaceFilter(event.target.value as MemorySurface | "")}
              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
            >
              <option value="">全部场景</option>
              {memorySurfaceOptions.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
          </div>

          {loading ? (
            <div className="space-y-3">
              <SkeletonCustom className="h-16 w-full" />
              <SkeletonCustom className="h-16 w-full" />
            </div>
          ) : effectiveMemories.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-400">
              暂无可引用记忆。保存第一条记忆后会在这里出现。
            </div>
          ) : (
            <div className="space-y-2">
              {effectiveMemories.map((memory) => (
                <div key={memory.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-white px-2.5 py-1 text-xs text-slate-500">
                      {memoryScopeLabel(memory.scope_type)}
                    </span>
                    <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs text-blue-600">
                      {memorySurfaceLabel(memory.surface)}
                    </span>
                    <span className="text-xs text-slate-400">{memorySourceLabel(memory.source)}</span>
                  </div>
                  <p className="text-sm leading-6 text-slate-700">{memory.content}</p>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">记忆管理</h2>
            <span className="text-xs text-slate-400">共 {managedMemories.length} 条</span>
          </div>

          {managedMemories.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-400">
              还没有沉淀任何商品偏好。
            </div>
          ) : (
            <div className="space-y-3">
              {managedMemories.map((memory) => {
                const isEditing = editingId === memory.id;
                const busy = working?.endsWith(memory.id);
                return (
                  <div key={memory.id} className={`rounded-lg border p-3 ${memory.is_active ? "border-slate-100 bg-white" : "border-slate-100 bg-slate-50 opacity-75"}`}>
                    <div className="mb-3 flex flex-wrap items-center gap-2">
                      <span className="rounded-full bg-slate-50 px-2.5 py-1 text-xs text-slate-500">
                        {memoryScopeLabel(memory.scope_type)}
                      </span>
                      <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs text-blue-600">
                        {memorySurfaceLabel(memory.surface)}
                      </span>
                      <span className={`rounded-full px-2.5 py-1 text-xs ${memory.is_active ? "bg-emerald-50 text-emerald-600" : "bg-slate-100 text-slate-400"}`}>
                        {memory.is_active ? "使用中" : "已暂停"}
                      </span>
                    </div>

                    {isEditing ? (
                      <div className="space-y-3">
                        <textarea
                          value={editContent}
                          onChange={(event) => setEditContent(event.target.value)}
                          rows={3}
                          maxLength={500}
                          className="w-full resize-none rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-100"
                        />
                        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                          <select
                            value={editSurface}
                            onChange={(event) => setEditSurface(event.target.value as MemorySurface)}
                            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
                          >
                            {memorySurfaceOptions.map((option) => (
                              <option key={option.value} value={option.value}>{option.label}</option>
                            ))}
                          </select>
                          <div className="flex gap-2">
                            <button
                              type="button"
                              onClick={() => setEditingId(null)}
                              className="rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-500 hover:bg-slate-50"
                            >
                              取消
                            </button>
                            <button
                              type="button"
                              onClick={() => saveEdit(memory)}
                              disabled={busy || !editContent.trim()}
                              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white disabled:opacity-50"
                            >
                              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                              保存
                            </button>
                          </div>
                        </div>
                      </div>
                    ) : (
                      <>
                        <p className="text-sm leading-6 text-slate-700">{memory.content}</p>
                        <div className="mt-3 flex flex-wrap gap-2">
                          <button
                            type="button"
                            onClick={() => startEdit(memory)}
                            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-50"
                          >
                            编辑
                          </button>
                          <button
                            type="button"
                            onClick={() => toggleMemory(memory)}
                            disabled={busy}
                            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-50 disabled:opacity-50"
                          >
                            {memory.is_active ? "暂停使用" : "恢复使用"}
                          </button>
                          <button
                            type="button"
                            onClick={() => removeMemory(memory)}
                            disabled={busy}
                            className="rounded-lg border border-red-100 px-3 py-1.5 text-xs text-red-600 hover:bg-red-50 disabled:opacity-50"
                          >
                            移除
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export default function OfferDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const isValidOfferId = uuidPattern.test(id);
  const searchParams = useSearchParams();
  const tabParam = searchParams.get("tab");
  const initialTab = tabs.some((tab) => tab.key === tabParam) ? (tabParam as TabKey) : "overview";
  const [activeTab, setActiveTab] = useState<TabKey>(initialTab);
  const [editing, setEditing] = useState(false);
  const [draftDescription, setDraftDescription] = useState("");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const { data: offer, error: offerError, isLoading: offerLoading, mutate: mutateOffer } = useSWR(
    isValidOfferId ? ["offer", id] : null,
    () => offersApi.get(id),
    {
      onSuccess: (data) => setDraftDescription(data.description ?? ""),
    }
  );
  const { data: context, mutate: mutateContext } = useSWR(isValidOfferId ? ["offer-context", id] : null, () => offersApi.context(id));
  const { data: consumption } = useSWR(isValidOfferId ? ["offer-consumption", id] : null, () => offersApi.consumptionSummary(id));
  const { data: coverage, mutate: mutateCoverage } = useSWR(isValidOfferId ? ["offer-coverage", id] : null, () => offersApi.coverageReview(id));

  const knowledgeItems = useMemo(() => context?.knowledge_items ?? [], [context]);
  const refreshOffer = () => {
    mutateOffer();
    mutateContext();
    mutateCoverage();
  };

  useEffect(() => {
    const nextTab = searchParams.get("tab");
    if (tabs.some((tab) => tab.key === nextTab)) setActiveTab(nextTab as TabKey);
  }, [searchParams]);

  const saveOffer = async () => {
    if (!offer) return;
    setSaving(true);
    setSaveError(null);
    try {
      await offersApi.update(offer.id, { description: draftDescription });
      setEditing(false);
      refreshOffer();
    } catch (err) {
      setSaveError(getApiErrorMessage(err, "保存失败"));
    } finally {
      setSaving(false);
    }
  };

  if (!isValidOfferId) {
    return (
      <div className="mx-auto max-w-3xl rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-slate-900">未找到该商品/服务</h1>
        <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-slate-500">
          当前地址不是有效的商品 ID。旧演示地址不会映射到真实业务数据，请从商品/服务库选择已有条目。
        </p>
        <Link
          href="/content/offers"
          className="mt-5 inline-flex h-10 items-center justify-center rounded-lg bg-blue-600 px-4 text-sm font-medium text-white hover:bg-blue-700"
        >
          返回商品/服务库
        </Link>
      </div>
    );
  }

  if (offerLoading) {
    return (
      <div className="min-h-[420px] flex items-center justify-center text-sm text-slate-400">
        <Loader2 className="w-4 h-4 animate-spin mr-2" />
        正在读取商品详情...
      </div>
    );
  }

  if (offerError || !offer) {
    return (
      <div className="mx-auto max-w-3xl rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-slate-900">未找到该商品/服务</h1>
        <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-slate-500">
          {getApiErrorMessage(offerError, "该商品不存在或你没有访问权限。")}
        </p>
        <Link
          href="/content/offers"
          className="mt-5 inline-flex h-10 items-center justify-center rounded-lg bg-blue-600 px-4 text-sm font-medium text-white hover:bg-blue-700"
        >
          返回商品/服务库
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="mb-6">
        <Link href="/content/offers" className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-blue-600 mb-4">
          <ArrowLeft className="w-4 h-4" />
          返回商品/服务
        </Link>
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="mr-1 min-w-0 flex-1 text-2xl font-bold text-slate-900">{offer.name}</h1>
            <span className="rounded-full bg-blue-50 text-blue-600 px-2.5 py-1 text-xs font-medium">{offerTypeLabel(offer.offer_type)}</span>
            <span className="rounded-full bg-slate-50 text-slate-500 px-2.5 py-1 text-xs">{offerStatusLabel(offer.status)}</span>
            <div className="ml-auto flex gap-2">
              {editing ? (
                <button
                  onClick={saveOffer}
                  disabled={saving}
                  className="inline-flex items-center gap-2 rounded-lg bg-blue-600 text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
                >
                  {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                  保存
                </button>
              ) : (
                <button
                  onClick={() => setEditing(true)}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
                >
                  <Save className="w-4 h-4" />
                  编辑摘要
                </button>
              )}
            </div>
          </div>

          {saveError && <div className="mt-4 rounded-lg bg-red-50 border border-red-100 px-3 py-2 text-sm text-red-600">{saveError}</div>}

          {editing ? (
            <textarea
              value={draftDescription}
              onChange={(event) => setDraftDescription(event.target.value)}
              rows={4}
              className="mt-4 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-100"
            />
          ) : (
            <p className="mt-4 line-clamp-2 text-sm leading-6 text-slate-600" title={offer.description || undefined}>{offer.description || "暂无描述"}</p>
          )}
        </div>
      </div>

      <div className="mb-5 flex gap-2 overflow-x-auto">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm shrink-0 border transition-colors ${
                activeTab === tab.key
                  ? "bg-blue-600 border-blue-600 text-white"
                  : "bg-white border-slate-200 text-slate-500 hover:text-slate-900"
              }`}
            >
              <Icon className="w-4 h-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {activeTab === "overview" && <OverviewTab coverage={coverage} consumption={consumption} onSelectTab={setActiveTab} />}
      {activeTab === "knowledge" && (
        <KnowledgeTab offerId={id} items={knowledgeItems} onChanged={refreshOffer} />
      )}
      {activeTab === "assets" && <AssetsTab offerId={id} onChanged={refreshOffer} />}
      {activeTab === "strategy" && <StrategyTab offer={offer} knowledgeItems={knowledgeItems} onChanged={refreshOffer} />}
      {activeTab === "brandkit" && <BrandKitTab offer={offer} />}
      {activeTab === "memory" && (
        <MemoryTab offer={offer} onChanged={refreshOffer} />
      )}
    </div>
  );
}
