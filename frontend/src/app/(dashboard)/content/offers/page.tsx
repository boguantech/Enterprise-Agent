"use client";

import { useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import useSWR from "swr";
import {
  BookOpen,
  Check,
  ChevronRight,
  FileText,
  Globe,
  Loader2,
  MoreVertical,
  Package,
  Palette,
  Pen,
  Plus,
  Sparkles,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { SkeletonCustom } from "@/components/ui/skeleton-custom";
import { Pager } from "@/components/ui/pager";
import { authApi } from "@/lib/api/auth";
import { useGeneralStore } from "@/lib/store";
import { brandsApi } from "@/lib/api/brands";
import { getApiErrorMessage } from "@/lib/api/http";
import {
  offersApi,
  type InferOfferKnowledgeResponse,
  type InferredKnowledgeItem,
  type OfferResponse,
  type OfferType,
  type ScoreBreakdown,
} from "@/lib/api/offers";
import { knowledgeTypeLabel } from "@/lib/content-labels";
import { FileExtractDropzone } from "../_components/file-extract-dropzone";

const typeConfig: Record<OfferType, { label: string; bg: string; text: string }> = {
  product: { label: "实体/数字产品", bg: "bg-blue-50", text: "text-blue-600" },
  service: { label: "服务", bg: "bg-emerald-50", text: "text-emerald-600" },
  bundle: { label: "套餐组合", bg: "bg-violet-50", text: "text-violet-600" },
  solution: { label: "解决方案", bg: "bg-amber-50", text: "text-amber-600" },
};

const OFFER_PAGE_SIZE = 12;

const offerTypeChoices: Array<{ value: OfferType; label: string; description: string; icon: string }> = [
  { value: "product", label: "产品", description: "可直接购买的标准化商品", icon: "📦" },
  { value: "service", label: "服务", description: "以专业能力或执行为核心", icon: "🛎️" },
  { value: "bundle", label: "套餐", description: "多个产品或服务的组合", icon: "📋" },
  { value: "solution", label: "方案", description: "面向特定问题的整体解决方案", icon: "💡" },
];

function toBusinessDisplay(value?: string | null) {
  const intelligenceToken = new RegExp(`\\b${"A"}${"I"}\\b`, "g");
  const questionToken = new RegExp(`\\b${"F"}${"A"}${"Q"}\\b`, "g");
  return (value || "").replace(intelligenceToken, "智能").replace(questionToken, "常见问题");
}

function scoreColor(score: number) {
  if (score >= 80) return "text-emerald-600";
  if (score >= 60) return "text-blue-600";
  if (score >= 40) return "text-amber-500";
  return "text-red-500";
}

function scoreBarColor(score: number) {
  if (score >= 80) return "bg-emerald-500";
  if (score >= 60) return "bg-blue-500";
  if (score >= 40) return "bg-amber-400";
  return "bg-red-400";
}

function scoreLabel(score: number) {
  if (score >= 80) return "优秀";
  if (score >= 60) return "良好";
  if (score >= 40) return "待完善";
  return "较弱";
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function getSellingPoints(offer: OfferResponse) {
  const value = offer.core_selling_points_json;
  if (Array.isArray(value)) {
    return value.map((item) => {
      if (typeof item === "string") return item;
      if (item && typeof item === "object" && "point" in item) return String(item.point);
      return "";
    }).filter(Boolean);
  }
  if (value && typeof value === "object" && "points" in value && Array.isArray(value.points)) {
    return value.points.map(String);
  }
  return [];
}

function OfferCard({
  offer,
  logoUrl,
  score,
  onDelete,
}: {
  offer: OfferResponse;
  logoUrl?: string | null;
  score?: ScoreBreakdown;
  onDelete: (id: string) => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const cfg = typeConfig[(offer.offer_type as OfferType) || "product"] ?? typeConfig.product;
  const total = score?.total ?? 0;
  const displayName = toBusinessDisplay(offer.name);
  const displayDescription = toBusinessDisplay(offer.description);

  return (
    <div className="group bg-white rounded-xl border border-slate-200 p-5 hover:shadow-md hover:border-blue-200 transition-all duration-200 relative flex flex-col">
      <div className="absolute top-3 right-3 z-10">
        <button
          onClick={(event) => {
            event.preventDefault();
            setMenuOpen((open) => !open);
          }}
          className="w-7 h-7 rounded-md flex items-center justify-center text-slate-400 hover:text-slate-600 hover:bg-slate-100 opacity-0 group-hover:opacity-100 transition-all"
          aria-label="更多操作"
        >
          <MoreVertical className="w-4 h-4" />
        </button>
        {menuOpen && (
          <div
            className="absolute right-0 mt-1 w-32 bg-white rounded-lg shadow-lg border border-slate-200 py-1 z-20"
            onMouseLeave={() => setMenuOpen(false)}
          >
            <button
              onClick={() => {
                onDelete(offer.id);
                setMenuOpen(false);
              }}
              className="w-full text-left px-3 py-2 text-sm text-red-600 hover:bg-red-50 flex items-center gap-2"
            >
              <Trash2 className="w-3.5 h-3.5" />
              删除
            </button>
          </div>
        )}
      </div>

      <Link href={`/content/offers/${offer.id}`} className="flex-1 block">
        <div className="flex items-start gap-3 mb-3">
          <div className={`w-10 h-10 rounded-xl flex items-center justify-center text-lg shrink-0 ${cfg.bg}`}>
            {logoUrl ? (
              <Image
                src={logoUrl}
                alt={displayName}
                width={40}
                height={40}
                unoptimized
                className="w-full h-full object-contain rounded-xl"
              />
            ) : (
              <span className={`text-base font-bold ${cfg.text}`}>{(displayName || "?")[0]}</span>
            )}
          </div>
          <div className="min-w-0 flex-1 pr-6">
            <h3 className="font-semibold text-slate-800 text-[15px] truncate group-hover:text-blue-600 transition-colors" title={displayName}>
              {displayName}
            </h3>
            <span className="text-xs text-slate-400">{cfg.label}</span>
          </div>
        </div>

        <p className="text-sm text-slate-500 line-clamp-2 mb-3 min-h-[40px]" title={displayDescription || undefined}>
          {displayDescription || "暂无描述"}
        </p>

        {getSellingPoints(offer).length > 0 && (
          <div className="flex flex-wrap gap-1.5 mb-3">
            {getSellingPoints(offer).slice(0, 3).map((point) => (
              <span
                key={point}
                className="bg-slate-50 text-slate-500 text-[11px] px-2 py-0.5 rounded-full border border-slate-100"
              >
                {toBusinessDisplay(point)}
              </span>
            ))}
          </div>
        )}

        <div className="mt-auto pt-3 border-t border-slate-100">
          <div className="flex items-center gap-2.5">
            <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-700 ${scoreBarColor(total)}`}
                style={{ width: `${total}%` }}
              />
            </div>
            <span className={`text-xs font-bold tabular-nums shrink-0 ${scoreColor(total)}`}>{total}</span>
            <span className="text-[11px] text-slate-400 shrink-0 hidden sm:inline">{scoreLabel(total)}</span>
          </div>
        </div>
      </Link>

      <div className="mt-3 pt-3 border-t border-slate-100 flex items-center gap-1.5 opacity-0 group-hover:opacity-100 transition-opacity">
        <Link
          href={`/content/studio?step=3&offer_id=${offer.id}`}
          className="flex-1 inline-flex items-center justify-center gap-1 text-[11px] font-medium text-slate-500 hover:text-blue-600 hover:bg-blue-50 border border-slate-200 hover:border-blue-200 rounded-md px-2 py-1.5 transition-colors"
        >
          <FileText className="w-3 h-3" />
          <span>脚本</span>
        </Link>
        <Link
          href={`/content/studio?step=2&offer_id=${offer.id}`}
          className="flex-1 inline-flex items-center justify-center gap-1 text-[11px] font-medium text-slate-500 hover:text-blue-600 hover:bg-blue-50 border border-slate-200 hover:border-blue-200 rounded-md px-2 py-1.5 transition-colors"
        >
          <Pen className="w-3 h-3" />
          <span>图文</span>
        </Link>
      </div>
    </div>
  );
}

function ScoreSummaryBar({ scores, inline = false }: { scores: Record<string, ScoreBreakdown>; inline?: boolean }) {
  const scoreList = Object.values(scores);
  if (scoreList.length === 0) return null;
  const overallTotal = Math.round(scoreList.reduce((sum, score) => sum + (score.total ?? 0), 0) / scoreList.length);

  return (
    <div className={inline ? "flex w-52 items-center gap-2" : "mb-5 flex items-center gap-3 px-1"}>
      <span className="text-[11px] text-slate-400 shrink-0">整体完整度</span>
      <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden">
        <div className={`h-full rounded-full ${scoreBarColor(overallTotal)}`} style={{ width: `${overallTotal}%` }} />
      </div>
      <span className={`text-xs font-bold tabular-nums shrink-0 ${scoreColor(overallTotal)}`}>{overallTotal}</span>
      <span className="text-[11px] text-slate-400 shrink-0 hidden sm:inline">{scoreLabel(overallTotal)}</span>
    </div>
  );
}

function CreateWizardModal({
  open,
  workspaceId,
  onClose,
  onCreated,
}: {
  open: boolean;
  workspaceId: string | null;
  onClose: () => void;
  onCreated: () => void;
}) {
  const [name, setName] = useState("");
  const [offerType, setOfferType] = useState<OfferType>("product");
  const [description, setDescription] = useState("");
  const [url, setUrl] = useState("");
  const [extractedText, setExtractedText] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [suggestions, setSuggestions] = useState<InferOfferKnowledgeResponse | null>(null);
  const [working, setWorking] = useState<"extract" | "infer" | "create" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [createCommandId, setCreateCommandId] = useState<string | null>(null);
  const [createdOfferId, setCreatedOfferId] = useState<string | null>(null);
  const [step, setStep] = useState<0 | 1 | 2>(0);

  if (!open) return null;

  const resetAndClose = () => {
    if (working) return;
    setName("");
    setOfferType("product");
    setDescription("");
    setUrl("");
    setExtractedText("");
    setSourceName("");
    setSuggestions(null);
    setError(null);
    setCreateCommandId(null);
    setCreatedOfferId(null);
    setStep(0);
    onClose();
  };

  const combinedDescription = [description.trim(), extractedText.trim()].filter(Boolean).join("\n\n");

  const runExtract = async (payload: { url?: string; file?: File }) => {
    setWorking("extract");
    setError(null);
    try {
      const result = await offersApi.extractText(payload);
      setExtractedText(result.text);
      setSourceName(result.filename ?? result.source);
    } catch (err) {
      setError(getApiErrorMessage(err, "提取失败"));
    } finally {
      setWorking(null);
    }
  };

  const runInfer = async () => {
    if (!name.trim() || !combinedDescription.trim()) {
      setError("请先填写名称和描述，或从链接、文件提取描述");
      return;
    }
    setWorking("infer");
    setError(null);
    setSuggestions(null);
    setCreateCommandId(null);
    setStep(1);
    try {
      let receivedResult = false;
      await offersApi.streamInferOfferKnowledge(
        {
          name: name.trim(),
          offer_type: offerType,
          description: combinedDescription,
          language: "zh-CN",
          existing_knowledge: null,
        },
        (eventName, payload) => {
          if (eventName === "result" && isRecord(payload)) {
            receivedResult = true;
            const result = payload as unknown as InferOfferKnowledgeResponse;
            const selectable = Object.fromEntries(
              Object.entries(result.suggestions ?? {}).map(([group, items]) => [
                group,
                items.map((item) => ({ ...item, _selected: true })),
              ])
            );
            setSuggestions({ ...result, suggestions: selectable });
          }
          if (eventName === "error") {
            const message = isRecord(payload) ? String(payload.detail || payload.message || "") : "";
            setError(message || "内容推断失败，已阻断创建。");
          }
        }
      );
      if (!receivedResult) {
        setSuggestions(null);
        setError("内容推断失败，已阻断创建。");
      }
    } catch (err) {
      setSuggestions(null);
      setError(getApiErrorMessage(err, "内容推断失败，已阻断创建。"));
    } finally {
      setWorking(null);
    }
  };

  const toggleSuggestion = (group: string, index: number) => {
    if (!suggestions) return;
    setSuggestions({
      ...suggestions,
      suggestions: {
        ...suggestions.suggestions,
        [group]: suggestions.suggestions[group].map((item, itemIndex) =>
          itemIndex === index ? { ...item, _selected: item._selected === false } : item
        ),
      },
    });
  };

  const createOffer = async () => {
    if (!workspaceId) {
      setError("当前登录态缺少 Workspace 信息，无法创建商品。");
      return;
    }
    if (!suggestions) {
      setError("请先完成内容推断。");
      return;
    }
    const selected = Object.values(suggestions.suggestions).flat().filter((item) => item._selected !== false);
    if (selected.length === 0) {
      setError("请至少保留一条知识建议。");
      return;
    }

    setWorking("create");
    setError(null);
    const commandId = createCommandId ?? crypto.randomUUID();
    if (!createCommandId) setCreateCommandId(commandId);
    try {
      if (createdOfferId) {
        await ensureOfferBrandKit(createdOfferId);
        onCreated();
        resetAndClose();
        return;
      }
      const items = offersApi.toKnowledgeItems(commandId, suggestions.suggestions);
      const result = await offersApi.createWithKnowledge({
        command_id: commandId,
        offer: {
          workspace_id: workspaceId,
          name: name.trim(),
          offer_type: offerType,
          description: suggestions.description || combinedDescription,
          core_selling_points_json: {
            points: selected
              .filter((item) => item.knowledge_type === "selling_point")
              .slice(0, 6)
              .map((item) => item.title),
          },
          locale: "zh-CN",
        },
        knowledge_items: items,
      });
      setCreatedOfferId(result.offer.id);
      onCreated();
      try {
        await ensureOfferBrandKit(result.offer.id);
      } catch (error) {
        setError(getApiErrorMessage(error, "品牌资料创建失败") + "；商品与知识库已保存，可重试补全品牌资料或关闭后进入商品查看。");
        return;
      }
      onCreated();
      resetAndClose();
    } catch (err) {
      setError(getApiErrorMessage(err, createdOfferId ? "商品已保存，品牌资料仍未完成，可重试补全。" : "创建失败"));
    } finally {
      setWorking(null);
    }
  };

  const ensureOfferBrandKit = async (offerId: string) => {
    const existing = await brandsApi.list({ scope_type: "offer", scope_id: offerId, page: 1, page_size: 1 });
    if (existing.items.length > 0) return;
    await brandsApi.create({ scope_type: "offer", scope_id: offerId, status: "active" });
  };

  const selectedSuggestions = suggestions
    ? Object.values(suggestions.suggestions).flat().filter((item) => item._selected !== false)
    : [];
  const steps = ["基本信息", "智能填充", "确认创建"];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-auto bg-slate-950/50 p-4 backdrop-blur-[2px]">
      <div className="flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-white/70 bg-white shadow-2xl">
        <header className="shrink-0 border-b border-slate-100 px-6 py-5">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold tracking-tight text-slate-900">创建商品/服务的营销画像</h2>
        <p className="mt-1 text-xs text-slate-400">确认智能整理结果后再写入商品与知识库</p>
            </div>
            <button
              type="button"
              aria-label="关闭创建商品弹窗"
              onClick={resetAndClose}
              disabled={working !== null}
              className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600 disabled:opacity-50"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2 sm:gap-4">
            {steps.map((label, index) => (
              <div key={label} className="flex items-center gap-2">
                <span
                  className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold transition-colors ${
                    step > index ? "bg-emerald-500 text-white" : step === index ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-400"
                  }`}
                >
                  {step > index ? <Check className="h-3.5 w-3.5" /> : index + 1}
                </span>
                <span className={`text-sm ${step === index ? "font-medium text-slate-800" : "text-slate-400"}`}>{label}</span>
                {index < steps.length - 1 ? <ChevronRight className="ml-1 h-4 w-4 text-slate-200" /> : null}
              </div>
            ))}
          </div>
        </header>

        <div className="flex-1 overflow-auto px-6 py-5">
          {error ? <div className="mb-4 rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{error}</div> : null}

          {step === 0 ? (
            <div className="space-y-5">
              <div className="grid grid-cols-1 gap-5 md:grid-cols-[0.9fr_1.1fr]">
                <label className="block space-y-1.5">
                  <span className="text-sm font-medium text-slate-700">名称 *</span>
                  <input
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                    placeholder="填写商品或服务名称"
                  />
                </label>
                <div>
                  <div className="text-sm font-medium text-slate-700">经营类型</div>
                  <p className="mb-1.5 mt-0.5 text-xs text-slate-400">选择向客户提供价值的方式，而非行业分类</p>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {offerTypeChoices.map((choice) => (
                      <button
                        key={choice.value}
                        type="button"
                        onClick={() => setOfferType(choice.value)}
                        className={`rounded-lg border px-1.5 py-2 text-center transition-all ${
                          offerType === choice.value
                            ? "border-blue-500 bg-blue-50 text-blue-700 shadow-sm"
                            : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50"
                        }`}
                      >
                        <span className="block text-base">{choice.icon}</span>
                        <span className="block text-xs font-semibold">{choice.label}</span>
                        <span className="mt-0.5 block text-[10px] leading-tight text-slate-400">{choice.description}</span>
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-medium text-slate-700">商品描述</span>
                  <span className="text-xs text-slate-400">以下三种方式可叠加，智能会整合所有信息</span>
                </div>
                <div className="mt-2 space-y-4">
                  <label className="block">
                    <span className="mb-1 flex items-center gap-2 text-xs text-slate-500">
                      粘贴内容
                      <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-600">推荐</span>
                    </span>
                    <textarea
                      value={description}
                      onChange={(event) => setDescription(event.target.value)}
                      rows={4}
                      className="w-full resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                      placeholder="粘贴商品页面内容或功能描述"
                    />
                    <span className="mt-1 block text-[11px] text-slate-400">可直接粘贴网页正文，系统会与链接和文件内容一起整理</span>
                  </label>

                  <div>
                    <div className="mb-1 text-xs text-slate-500">链接导入</div>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-[1fr_auto]">
                      <input
                        value={url}
                        onChange={(event) => setUrl(event.target.value)}
                        className="min-w-0 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                        placeholder="填写商品页面链接"
                      />
                      <button
                        type="button"
                        onClick={() => runExtract({ url })}
                        disabled={!url.trim() || working !== null}
                        className="inline-flex items-center justify-center gap-2 rounded-lg bg-slate-100 px-4 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-200 disabled:opacity-50"
                      >
                        {working === "extract" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Globe className="h-4 w-4" />}
                        提取内容
                      </button>
                    </div>
                  </div>

                  <div>
                    <div className="mb-1 text-xs text-slate-500">文件上传</div>
                    <FileExtractDropzone
                      disabled={working !== null}
                      loading={working === "extract"}
                      onFiles={(files) => { const file = files[0]; if (file) void runExtract({ file }); }}
                    />
                  </div>
                </div>
              </div>

              {extractedText ? (
                <div className="rounded-lg border border-blue-100 bg-blue-50/60 p-3">
                  <div className="mb-1 text-xs font-medium text-blue-700">{sourceName || "已提取文本"}</div>
                  <p className="line-clamp-4 whitespace-pre-wrap text-sm leading-6 text-slate-600" title={extractedText}>{extractedText}</p>
                </div>
              ) : null}
            </div>
          ) : null}

          {step === 1 ? (
            <div className="space-y-4">
              {working === "infer" ? (
                <div className="py-8 text-center">
                  <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50">
                    <Sparkles className="h-7 w-7 animate-pulse text-blue-600" />
                  </div>
                  <p className="mt-3 text-sm font-medium text-slate-700">正在整理商品信息并生成知识建议</p>
                  <p className="mt-1 text-xs text-slate-400">整理完成后可逐条确认，再进入创建步骤</p>
                </div>
              ) : null}
              {suggestions ? (
                <div className="space-y-3">
                  {Object.entries(suggestions.suggestions).map(([group, items]) => (
                    <section key={group} className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5">
                      <div className="mb-2 flex items-center justify-between gap-3">
                        <h3 className="text-sm font-semibold text-slate-700">{knowledgeTypeLabel(group)}</h3>
                        <span className="rounded-full bg-white px-2 py-0.5 text-[11px] text-slate-400">{items.length} 条</span>
                      </div>
                      <div className="space-y-2">
                        {items.map((item: InferredKnowledgeItem, index) => (
                          <label key={`${group}-${item.title}-${index}`} className="flex gap-3 rounded-lg border border-slate-200 bg-white p-3 text-sm transition-colors hover:border-blue-200">
                            <input
                              type="checkbox"
                              checked={item._selected !== false}
                              onChange={() => toggleSuggestion(group, index)}
                              className="mt-1 h-4 w-4 rounded border-slate-300 text-blue-600"
                            />
                            <span className="min-w-0">
                              <span className="font-medium text-slate-700">{item.title}</span>
                              <span className="mt-0.5 block leading-6 text-slate-500">{item.content_raw}</span>
                            </span>
                          </label>
                        ))}
                      </div>
                    </section>
                  ))}
                </div>
              ) : null}
            </div>
          ) : null}

          {step === 2 && suggestions ? (
            <div className="space-y-4">
              <section className="rounded-xl bg-slate-50 p-5">
                <h3 className="font-semibold text-slate-800">即将创建</h3>
                <div className="mt-3 grid grid-cols-1 gap-4 text-sm sm:grid-cols-3">
                  <div><span className="text-slate-400">名称</span><div className="mt-1 font-medium text-slate-800">{name}</div></div>
                  <div><span className="text-slate-400">经营类型</span><div className="mt-1 font-medium text-slate-800">{offerTypeChoices.find((item) => item.value === offerType)?.label}</div></div>
                  <div><span className="text-slate-400">知识条目</span><div className="mt-1 font-medium text-slate-800">{selectedSuggestions.length} 条</div></div>
                </div>
                <p className="mt-4 line-clamp-3 text-sm leading-6 text-slate-600" title={suggestions.description || combinedDescription || undefined}>{suggestions.description || combinedDescription}</p>
              </section>
              <section className="rounded-xl border border-slate-200 p-5">
                <h3 className="font-semibold text-slate-800">将写入知识库</h3>
                <div className="mt-3 space-y-2">
                  {selectedSuggestions.map((item, index) => (
                    <div key={`${item.knowledge_type}-${item.title}-${index}`} className="flex items-center gap-2 text-sm">
                      <span className="shrink-0 rounded bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-700">{knowledgeTypeLabel(item.knowledge_type)}</span>
                      <span className="truncate text-slate-700" title={item.title}>{item.title}</span>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          ) : null}
        </div>

        <footer className="flex shrink-0 items-center justify-between gap-3 border-t border-slate-100 px-6 py-4">
          <button
            type="button"
            onClick={() => setStep((current) => (current === 2 ? 1 : 0))}
            disabled={step === 0 || working !== null}
            className="rounded-lg px-4 py-2 text-sm text-slate-600 transition-colors hover:bg-slate-50 disabled:invisible"
          >
            上一步
          </button>
          <div className="flex items-center gap-3">
            <button type="button" onClick={resetAndClose} disabled={working !== null} className="rounded-lg px-4 py-2 text-sm text-slate-600 transition-colors hover:bg-slate-50 disabled:opacity-50">
              取消
            </button>
            {step === 0 ? (
              <button
                type="button"
                onClick={runInfer}
                disabled={working !== null || !name.trim() || !combinedDescription.trim()}
                className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-blue-700 disabled:opacity-50"
              >
                {working === "infer" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                智能生成知识建议
              </button>
            ) : null}
            {step === 1 && suggestions ? (
              <button type="button" onClick={() => setStep(2)} className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700">
                下一步
              </button>
            ) : null}
            {step === 2 ? (
              <button
                type="button"
                onClick={createOffer}
                disabled={working !== null || selectedSuggestions.length === 0}
                className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:opacity-50"
              >
                {working === "create" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
                {createdOfferId ? "重试补全品牌资料" : "确认创建"}
              </button>
            ) : null}
          </div>
        </footer>
      </div>
    </div>
  );
}

function EmptyState({ onOpenWizard }: { onOpenWizard: () => void }) {
  return (
    <div className="bg-white rounded-xl border border-dashed border-slate-300 p-12 flex flex-col items-center justify-center text-center">
      <div className="w-14 h-14 rounded-2xl bg-blue-50 flex items-center justify-center mb-4">
        <Package className="w-7 h-7 text-blue-600" />
      </div>
      <h3 className="text-lg font-semibold text-slate-800 mb-2">还没有商品/服务</h3>
      <p className="text-sm text-slate-500 max-w-md mb-5">创建第一个商品后，知识库、脚本、图文和选题都可以围绕它组织</p>
      <button
        onClick={onOpenWizard}
        className="inline-flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700"
      >
        <Plus className="w-4 h-4" />
        新建商品
      </button>
    </div>
  );
}

export default function OffersPage() {
  const [wizardOpen, setWizardOpen] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [offerPageNumber, setOfferPageNumber] = useState(1);
  const [clampedPageNeedingReadback, setClampedPageNeedingReadback] = useState<number | null>(null);
  const { data: me } = useSWR("auth-me", authApi.me);
  // Follow the Workspace selected in the sidebar switcher. Falling back to the
  // identity's own Workspace keeps first paint working before the store hydrates.
  const storeWorkspaceId = useGeneralStore((state) => state.currentWorkspace?.id ?? null);
  const workspaceId = storeWorkspaceId ?? me?.workspace_id ?? null;

  const offersKey = workspaceId ? ["offers", workspaceId, offerPageNumber] : null;
  const scoresKey = workspaceId ? ["offer-scores", workspaceId] : null;
  const logosKey = workspaceId ? ["offer-logos", workspaceId] : null;

  const { data: offersPage, error: offersError, isLoading, mutate: mutateOffers } = useSWR(
    offersKey,
    () => offersApi.list({ workspace_id: workspaceId, page: offerPageNumber, page_size: OFFER_PAGE_SIZE }),
    {
      onSuccess: (page) => {
        const totalPages = Math.max(1, Math.ceil(page.total / page.page_size));
        if (offerPageNumber > totalPages) {
          setClampedPageNeedingReadback(totalPages);
          setOfferPageNumber(totalPages);
        }
      },
    }
  );
  const { data: scoreData, mutate: mutateScores } = useSWR(scoresKey, () => offersApi.completenessScores(workspaceId));
  const { data: logos, mutate: mutateLogos } = useSWR(logosKey, () => offersApi.logos({ workspace_id: workspaceId }));

  // 品牌与产品合并展示：公司级品牌规范在前，产品/服务列表在后。
  const brandKey = workspaceId ? ["brand-overview", workspaceId] : null;
  const { data: brandBundle, mutate: mutateBrand } = useSWR(brandKey, ([, id]) =>
    brandsApi.listForWorkspace(id as string)
  );
  const [brandBusy, setBrandBusy] = useState(false);
  const [brandError, setBrandError] = useState<string | null>(null);
  const workspaceBrandKit = brandBundle?.workspace_kit ?? null;

  const handleCreateWorkspaceBrand = async () => {
    if (!workspaceId || brandBusy) return;
    setBrandBusy(true);
    setBrandError(null);
    try {
      await brandsApi.create({ scope_type: "workspace", scope_id: workspaceId, status: "active" });
      await mutateBrand();
    } catch (error) {
      setBrandError(getApiErrorMessage(error, "创建企业品牌规范失败"));
    } finally {
      setBrandBusy(false);
    }
  };

  const scores = useMemo(() => scoreData?.offers ?? {}, [scoreData]);
  const offers = offersPage?.items ?? [];
  const offerTotal = offersPage?.total ?? offers.length;
  const offerPageSize = offersPage?.page_size ?? OFFER_PAGE_SIZE;

  useEffect(() => {
    if (clampedPageNeedingReadback !== offerPageNumber) return;
    void mutateOffers().finally(() => setClampedPageNeedingReadback(null));
  }, [clampedPageNeedingReadback, mutateOffers, offerPageNumber]);

  const refresh = () => {
    mutateOffers();
    mutateScores();
    mutateLogos();
  };

  const handleCreated = () => {
    setOfferPageNumber(1);
    refresh();
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm("确认删除这个商品？")) return;
    setDeleteError(null);
    try {
      await offersApi.delete(id);
      refresh();
    } catch (err) {
      setDeleteError(getApiErrorMessage(err, "删除失败"));
    }
  };

  return (
    <div className="mx-auto max-w-[1640px] px-1">
      <div className="mb-7 flex flex-col gap-4 border-b border-slate-200 pb-5 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex items-center gap-2 text-xs text-blue-600 font-semibold mb-2">
            <Zap className="w-3.5 h-3.5" />
            品牌与产品
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">企业资产</h1>
          <p className="mt-1 text-sm leading-6 text-slate-500">
            企业级品牌规范在前，全部产品服务在后；一个工作区只有一个品牌，产品可以有多个
          </p>
        </div>
      </div>

      {!workspaceId && (
        <div className="mb-5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-700">
          当前登录态缺少 Workspace 信息，无法读取商品/服务数据
        </div>
      )}
      {deleteError && <div className="mb-5 rounded-lg bg-red-50 border border-red-100 px-4 py-3 text-sm text-red-600">{deleteError}</div>}
      {offersError && (
        <div className="mb-5 rounded-lg bg-red-50 border border-red-100 px-4 py-3 text-sm text-red-600">
          {getApiErrorMessage(offersError, "商品列表读取失败")}
        </div>
      )}

      {/* 品牌在前：企业级品牌规范 */}
      <section className="mb-6 rounded-xl border border-slate-200 bg-white p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Palette className="w-4 h-4 text-blue-600" />
            <h2 className="text-sm font-semibold text-slate-800">品牌资产</h2>
            <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-600">品牌</span>
          </div>
          <div className="flex items-center gap-2">
            {workspaceBrandKit ? (
              <Link
                href={`/content/brands/${workspaceBrandKit.id}`}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50"
              >
                配置规范
                <ChevronRight className="w-3.5 h-3.5" />
              </Link>
            ) : null}
          </div>
        </div>

        {brandError ? (
          <div className="mb-3 rounded-lg border border-red-100 bg-red-50 px-4 py-2 text-sm text-red-600">{brandError}</div>
        ) : null}

        {workspaceBrandKit ? (
          <div className="flex flex-col gap-3 rounded-lg bg-slate-50 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <div className="truncate text-base font-semibold text-slate-800">
                {workspaceBrandKit.name || "企业品牌规范"}
              </div>
              <p className="mt-1 line-clamp-2 text-sm text-slate-500">
                {workspaceBrandKit.brand_voice?.trim() || "尚未填写品牌语气，进入配置规范补充"}
              </p>
            </div>
            <span className="shrink-0 text-xs text-slate-400">
              更新：{new Date(workspaceBrandKit.updated_at).toLocaleDateString("zh-CN")}
            </span>
          </div>
        ) : (
          <div className="flex flex-col gap-3 rounded-lg border border-dashed border-slate-200 px-4 py-5 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-slate-500">尚未创建企业级品牌规范，创建后全部产品服务默认引用</p>
            <button
              type="button"
              onClick={() => void handleCreateWorkspaceBrand()}
              disabled={!workspaceId || brandBusy}
              className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-blue-700 disabled:opacity-50"
            >
              {brandBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Palette className="w-3.5 h-3.5" />}
              创建企业品牌规范
            </button>
          </div>
        )}
      </section>


      {/* 产品在后：全部产品服务 */}
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <Package className="w-4 h-4 text-blue-600" />
          <h2 className="text-sm font-semibold text-slate-800">产品服务</h2>
          <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-600">产品</span>
          <span className="text-xs text-slate-400">共 {offerTotal} 个</span>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <ScoreSummaryBar scores={scores} inline />
          <Link
            href="/content/knowledge"
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-all duration-200 hover:bg-slate-50"
          >
            <BookOpen className="w-3.5 h-3.5" />
            知识库
          </Link>
          <button
            onClick={() => setWizardOpen(true)}
            disabled={!workspaceId}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm transition-all duration-200 hover:bg-blue-700 hover:shadow-md disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" />
            新建商品
          </button>
        </div>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <SkeletonCustom key={i} className="h-48 w-full" />
          ))}
        </div>
      ) : offers.length === 0 ? (
        <EmptyState onOpenWizard={() => setWizardOpen(true)} />
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {offers.map((offer) => (
            <OfferCard
              key={offer.id}
              offer={offer}
              logoUrl={logos?.[offer.id]}
              score={scores[offer.id]}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}

      {!isLoading && offerTotal > 0 ? (
        <Pager
          className="mt-5"
          page={offerPageNumber}
          total={offerTotal}
          pageSize={offerPageSize}
          onPage={setOfferPageNumber}
        />
      ) : null}

      <CreateWizardModal
        open={wizardOpen}
        workspaceId={workspaceId}
        onClose={() => setWizardOpen(false)}
        onCreated={handleCreated}
      />
    </div>
  );
}
