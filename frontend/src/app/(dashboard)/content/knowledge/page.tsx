"use client";

import { useMemo, useState } from "react";
import useSWR from "swr";
import {
  BookOpen,
  FileText,
  FolderOpen,
  Globe,
  Loader2,
  MessageCircle,
  Plus,
  RefreshCcw,
  Search,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { appsApi, type KBQAAskResponse as KnowledgeAskResponse } from "@/lib/api/apps";
import { Pager } from "@/components/ui/pager";
import { authApi } from "@/lib/api/auth";
import { useGeneralStore } from "@/lib/store";
import { getApiErrorMessage, toUserFacingErrorMessage } from "@/lib/api/http";
import {
  knowledgeApi,
  type KnowledgeItemCreate,
  type KnowledgeItemResponse,
  type KnowledgeType,
  type ScopeType,
} from "@/lib/api/knowledge";
import { offersApi } from "@/lib/api/offers";
import { damService, type DamMedia } from "@/lib/api/dam";
import { resolveDamDownloadUrl } from "@/lib/dam-download";
import { knowledgeTypeLabel, KNOWLEDGE_TYPE_LABELS } from "@/lib/content-labels";
import { appendThinkingText, StreamThinkingPanel } from "../_components/stream-thinking-panel";
import { useFileBatch } from "@/components/file-batch";
import { KnowledgeEditor } from "../_components/knowledge-editor";
import { MarkdownMessage } from "@/components/markdown-message";
import { DocumentResults, FileExtractDropzone } from "../_components/file-extract-dropzone";

const typeOptions: Array<{ value: KnowledgeType | "all"; label: string }> = [
  { value: "all", label: "全部类型" },
  ...Object.entries(KNOWLEDGE_TYPE_LABELS).map(([value, label]) => ({ value: value as KnowledgeType, label })),
];
const sourceLabels: Record<string, string> = {
  manual: "手动",
  imported: "导入",
  web_extract: "网页",
  file: "文件",
  ai_infer: "智能整理",
  ai_inferred: "智能整理",
};

function localizeKnowledgeText(value?: string | null) {
  return (value || "")
    .replace(/AI/g, "智能")
    .replace(/FAQ/g, "常见问题")
    .trim();
}

function isKnowledgeAskResponse(value: unknown): value is KnowledgeAskResponse {
  if (!value || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.answer === "string" &&
    typeof record.style_id === "string" &&
    Array.isArray(record.referenced_knowledge)
  );
}

function KnowledgeCard({
  item,
  onDelete,
  onToggle,
  onSaved,
}: {
  item: KnowledgeItemResponse;
  onSaved: () => Promise<unknown>;
  onDelete: (id: string) => void;
  onToggle: (item: KnowledgeItemResponse, flag: "favorite" | "obsolete") => void;
}) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4">
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
          <BookOpen className="w-5 h-5" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <span className="rounded-full bg-slate-50 border border-slate-100 px-2 py-0.5 text-xs text-slate-500">
              {knowledgeTypeLabel(item.knowledge_type)}
            </span>
            <span className="text-xs text-slate-400">{sourceLabels[item.source_type] ?? "知识"}</span>
            <span className="text-xs text-slate-400">{new Date(item.created_at).toLocaleString("zh-CN", { hour12: false, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" })}</span>
            {item.tags_json?.obsolete === true && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-400">已失效</span>}
            {item.confidence != null && <span className="text-xs text-slate-400">{Math.round(item.confidence * 100)}%</span>}
          </div>
          <h3 className="font-semibold text-slate-900 truncate" title={localizeKnowledgeText(item.title)}>{localizeKnowledgeText(item.title)}</h3>
          <p className="text-sm text-slate-500 line-clamp-3 mt-1 whitespace-pre-wrap" title={localizeKnowledgeText(item.content_raw) || undefined}>
            {localizeKnowledgeText(item.content_raw) || "无正文"}
          </p>
          <KnowledgeEditor item={item} onSaved={onSaved} />
        </div>
        <button
          onClick={() => onToggle(item, "favorite")}
          className="rounded-lg px-2 py-1 text-xs font-semibold text-blue-600 hover:bg-blue-50"
        >
          {item.tags_json?.favorite === true ? "取消收藏" : "收藏"}
        </button>
        <button
          onClick={() => onToggle(item, "obsolete")}
          className="rounded-lg px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-slate-100"
        >
          {item.tags_json?.obsolete === true ? "取消失效" : "标记失效"}
        </button>
        <button
          onClick={() => onDelete(item.id)}
          className="w-8 h-8 rounded-lg flex items-center justify-center text-slate-400 hover:bg-red-50 hover:text-red-600"
          aria-label="删除知识"
        >
          <Trash2 className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}

function KnowledgeAnswer({
  answer,
}: {
  answer: KnowledgeAskResponse;
}) {
  return (
    <div className="mt-4 rounded-lg border border-blue-100 bg-blue-50/60 p-4">
      <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-blue-700">
        <span className="rounded-full bg-white px-2 py-0.5">引用知识 {answer.referenced_knowledge.length}</span>
        <span className="rounded-full bg-white px-2 py-0.5">可用资料 {answer.knowledge_count}</span>
        {!answer.has_relevant_knowledge && <span className="rounded-full bg-amber-50 px-2 py-0.5 text-amber-700">相关资料不足</span>}
      </div>
      <MarkdownMessage content={localizeKnowledgeText(answer.answer)} />
      {answer.referenced_knowledge.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {answer.referenced_knowledge.map((item) => (
            <span key={`${item.knowledge_id || item.title}`} className="rounded-full border border-blue-100 bg-white px-2.5 py-1 text-xs text-slate-600">
              {knowledgeTypeLabel(item.knowledge_type)}：{localizeKnowledgeText(item.title)}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export default function KnowledgePage() {
  const [scopeType, setScopeType] = useState<ScopeType>("offer");
  const [selectedOfferId, setSelectedOfferId] = useState("");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<KnowledgeType | "all">("all");
  const [knowledgePageNumber, setKnowledgePageNumber] = useState(1);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [knowledgeType, setKnowledgeType] = useState<KnowledgeType>("general");
  const [url, setUrl] = useState("");
  const [batchText, setBatchText] = useState("");
  const [damOpen, setDamOpen] = useState(false);
  const [damItems, setDamItems] = useState<DamMedia[]>([]);
  const [damLoading, setDamLoading] = useState(false);
  const [damQuery, setDamQuery] = useState("");
  const [damSelected, setDamSelected] = useState<Set<string>>(new Set());
  const [damError, setDamError] = useState<string | null>(null);
  const [working, setWorking] = useState<string | null>(null);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [qaQuestion, setQaQuestion] = useState("");
  const [qaStyleId, setQaStyleId] = useState("professional");
  const [qaWorking, setQaWorking] = useState(false);
  const [qaResult, setQaResult] = useState<KnowledgeAskResponse | null>(null);
  const [qaStreamingAnswer, setQaStreamingAnswer] = useState("");
  const [qaThinking, setQaThinking] = useState("");
  const [qaThinkingOpen, setQaThinkingOpen] = useState(false);
  const [qaError, setQaError] = useState<string | null>(null);

  const { data: me } = useSWR("auth-me", authApi.me);
  // Follow the Workspace selected in the sidebar switcher. Falling back to the
  // identity's own Workspace keeps first paint working before the store hydrates.
  const storeWorkspaceId = useGeneralStore((state) => state.currentWorkspace?.id ?? null);
  const workspaceId = storeWorkspaceId ?? me?.workspace_id ?? null;

  const { data: offersPage } = useSWR(
    workspaceId ? ["knowledge-offers", workspaceId] : null,
    () => offersApi.list({ workspace_id: workspaceId, page: 1, page_size: 100 }),
    {
      onSuccess: (page) => {
        if (!selectedOfferId && page.items[0]) setSelectedOfferId(page.items[0].id);
      },
    }
  );
  const offers = offersPage?.items ?? [];
  const scopeId = scopeType === "workspace" ? workspaceId : selectedOfferId;
  const selectedOffer = offers.find((offer) => offer.id === selectedOfferId) ?? null;

  const { data: qaStyles, error: qaStylesError } = useSWR("knowledge-answer-styles", () => appsApi.listKbQaStyles("zh"), {
    onSuccess: (styles) => {
      if (!styles.some((style) => style.style_id === qaStyleId) && styles[0]) setQaStyleId(styles[0].style_id);
    },
  });

  const {
    data: knowledgePage,
    error: knowledgeError,
    isLoading,
    mutate: mutateKnowledge,
  } = useSWR(
    scopeId ? ["knowledge", scopeType, scopeId, search.trim(), typeFilter, knowledgePageNumber] : null,
    () => knowledgeApi.list({
      scope_type: scopeType,
      scope_id: scopeId ?? undefined,
      q: search.trim() || null,
      knowledge_type: typeFilter === "all" ? undefined : [typeFilter],
      page: knowledgePageNumber,
      page_size: 8,
    }),
    {
      onSuccess: (page) => {
        const totalPages = Math.max(1, Math.ceil(page.total / page.page_size));
        if (knowledgePageNumber > totalPages) setKnowledgePageNumber(totalPages);
      },
    },
  );

  const items = useMemo(() => {
    const records = [...(knowledgePage?.items ?? [])];
    const rank = (item: KnowledgeItemResponse) => {
      const tags = item.tags_json;
      if (tags?.favorite === true) return 0;
      if (tags?.obsolete === true) return 2;
      return 1;
    };
    return records.sort((left, right) => rank(left) - rank(right) || right.created_at.localeCompare(left.created_at));
  }, [knowledgePage]);
  const totalItems = knowledgePage?.total ?? items.length;

  const showMessage = (type: "success" | "error", text: string) => setMessage({ type, text });

  const ensureScope = () => {
    if (!scopeId) {
      showMessage("error", scopeType === "workspace" ? "当前登录态缺少企业信息。" : "请选择商品。");
      return false;
    }
    return true;
  };

  const addManual = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!ensureScope() || !title.trim()) return;
    setWorking("manual");
    setMessage(null);
    try {
      await knowledgeApi.create({
        scope_type: scopeType,
        scope_id: scopeId as string,
        knowledge_type: knowledgeType,
        title: title.trim(),
        content_raw: content.trim(),
        source_type: "manual",
        language: "zh-CN",
      });
      setTitle("");
      setContent("");
      await mutateKnowledge();
      showMessage("success", "知识已添加");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "新增知识失败"));
    } finally {
      setWorking(null);
    }
  };

  const toggleItemFlag = async (item: KnowledgeItemResponse, flag: "favorite" | "obsolete") => {
    const tags = item.tags_json && typeof item.tags_json === "object" ? item.tags_json : {};
    setWorking(`${flag}-${item.id}`);
    setMessage(null);
    try {
      await knowledgeApi.update(item.id, { tags_json: { ...tags, [flag]: tags[flag] !== true } });
      await mutateKnowledge();
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, flag === "favorite" ? "收藏状态保存失败。" : "失效状态保存失败。"));
    } finally {
      setWorking(null);
    }
  };

  const deleteItem = async (id: string) => {
    setWorking(`delete-${id}`);
    setMessage(null);
    try {
      await knowledgeApi.delete(id);
      if (items.length === 1 && knowledgePageNumber > 1) {
        setKnowledgePageNumber((current) => Math.max(1, current - 1));
      } else {
        await mutateKnowledge();
      }
      showMessage("success", "知识已删除");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "删除知识失败"));
    } finally {
      setWorking(null);
    }
  };

  const upsertItems = async (newItems: KnowledgeItemCreate[], successText: string) => {
    if (!ensureScope()) return;
    setWorking("upsert");
    setMessage(null);
    try {
      const scoped = newItems.map((item) => ({
        ...item,
        scope_type: scopeType,
        scope_id: scopeId as string,
      }));
      const result = await knowledgeApi.batchUpsert({ scope_type: scopeType, scope_id: scopeId as string, items: scoped });
      await mutateKnowledge();
      showMessage("success", `${successText}：新增 ${result.created}，更新 ${result.updated}`);
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "批量写入失败"));
    } finally {
      setWorking(null);
    }
  };

  const extractFromUrl = async () => {
    if (!url.trim()) return;
    setWorking("extract-url");
    setMessage(null);
    try {
      const result = await offersApi.extractText({ url: url.trim() });
      await upsertItems(
        [{
          scope_type: scopeType,
          scope_id: scopeId as string,
          knowledge_type: "general",
          title: result.filename || url.trim(),
          content_raw: result.text,
          source_type: "web_extract",
          source_ref: url.trim(),
          language: "zh-CN",
        }],
        "URL 提取完成"
      );
      setUrl("");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "URL 提取失败"));
      setWorking(null);
    }
  };

  const documents = useFileBatch((file: File) => offersApi.extractText({ file }));
  const importDocuments = async () => {
    const successful = documents.items.filter((item) => item.status === "success");
    if (!ensureScope() || !successful.length) return;
    setWorking("extract-file");
    setMessage(null);
    try {
      await knowledgeApi.batchUpsert({
        scope_type: scopeType, scope_id: scopeId as string,
        items: successful.map((item) => ({ scope_type: scopeType, scope_id: scopeId as string, knowledge_type: "general", title: item.file.name, content_raw: item.result!.text, source_type: "file", source_ref: item.file.name, language: "zh-CN" })),
      });
      successful.forEach((item) => documents.remove(item.id));
      await mutateKnowledge();
      showMessage("success", "所选资料已写入知识库");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "资料写入失败，提取结果已保留。"));
    } finally {
      setWorking(null);
    }
  };

  const batchImport = async (event: React.FormEvent) => {
    event.preventDefault();
    const rows = batchText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => {
        const [rowTitle, ...rest] = line.split("|");
        return {
          scope_type: scopeType,
          scope_id: scopeId as string,
          knowledge_type: "general",
          title: rowTitle.trim(),
          content_raw: rest.join("|").trim() || rowTitle.trim(),
          source_type: "imported",
          language: "zh-CN",
        } satisfies KnowledgeItemCreate;
      });
    if (rows.length === 0) return;
    await upsertItems(rows, "批量导入完成");
    setBatchText("");
  };

  const damFiltered = useMemo(() => {
    const keyword = damQuery.trim().toLowerCase();
    if (!keyword) return damItems;
    return damItems.filter((media) =>
      `${media.title} ${media.original_filename}`.toLowerCase().includes(keyword),
    );
  }, [damItems, damQuery]);

  const openDamPicker = async () => {
    setDamOpen(true);
    if (!workspaceId) {
      setDamError("当前登录态缺少企业信息，无法读取素材中台。");
      return;
    }
    if (damItems.length > 0) return;
    setDamLoading(true);
    setDamError(null);
    try {
      const page = await damService.getMediaList({ workspace_id: workspaceId, page: 1, page_size: 100 });
      setDamItems(page.data);
    } catch (err) {
      setDamError(getApiErrorMessage(err, "素材中台读取失败"));
    } finally {
      setDamLoading(false);
    }
  };

  const importFromDam = async () => {
    const picked = damItems.filter((item) => damSelected.has(item.id));
    if (picked.length === 0) return;
    const rows: KnowledgeItemCreate[] = [];
    for (const media of picked) {
      const tags = [...media.custom_tags, ...media.tags.map((tag) => tag.value)];
      let body = `素材类型：${media.file_type}；标签：${tags.join("、") || "无"}`;
      if (media.file_type === "document" && workspaceId) {
        try {
          const assetUrl = await resolveDamDownloadUrl(workspaceId, "media", media.id);
          const extracted = await offersApi.extractText({ url: assetUrl });
          if (extracted.text?.trim()) body = extracted.text.trim();
        } catch {
          // A document that cannot be parsed still imports with its metadata.
        }
      }
      rows.push({
        scope_type: scopeType,
        scope_id: scopeId as string,
        knowledge_type: "general",
        title: media.original_filename || media.title,
        content_raw: body,
        source_type: "imported",
        source_ref: `dam:${media.id}`,
        language: "zh-CN",
      });
    }
    await upsertItems(rows, "从素材中台导入完成");
    setDamSelected(new Set());
    setDamOpen(false);
  };

  const inferForOffer = async () => {
    if (scopeType !== "offer" || !selectedOfferId) {
      showMessage("error", "请选择商品后再智能梳理。");
      return;
    }
    setWorking("infer-offer");
    setMessage(null);
    try {
      const result = await offersApi.inferPersistedKnowledge(selectedOfferId, { language: "zh-CN" });
      if (!result.success) {
        showMessage("error", toUserFacingErrorMessage(result.reason, "当前生成服务暂不可用，请稍后再试或联系管理员处理。"));
        return;
      }
      await mutateKnowledge();
      showMessage("success", `智能梳理完成：新增 ${result.written_count ?? 0}，更新 ${result.updated_count ?? 0}`);
    } catch (err) {
      showMessage("error", localizeKnowledgeText(getApiErrorMessage(err, "智能梳理失败")));
    } finally {
      setWorking(null);
    }
  };

  const askKnowledge = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedOfferId) {
      setQaError("请选择商品后再提问。");
      return;
    }
    if (!qaQuestion.trim()) return;
    setQaWorking(true);
    setQaError(null);
    setQaResult(null);
    setQaStreamingAnswer("");
    setQaThinking("");
    setQaThinkingOpen(true);
    try {
      const payload = {
        offer_id: selectedOfferId,
        question: qaQuestion.trim(),
        style_id: qaStyleId,
        language: "zh-CN",
      };
      let completed = false;
      await appsApi.streamKbQa(payload, (eventName, data) => {
        if (eventName === "thinking" && typeof data === "string") {
          setQaThinking((current) => appendThinkingText(current, data));
        }
        if (eventName === "thinking_done") {
          setQaThinkingOpen(false);
        }
        if (eventName === "answer_token" && typeof data === "string") {
          const chunk = data.replace(/AI/g, "智能").replace(/FAQ/g, "常见问题");
          setQaStreamingAnswer((current) => current + chunk);
        }
        if (eventName === "result" && isKnowledgeAskResponse(data)) {
          completed = true;
          setQaResult(data);
          setQaStreamingAnswer("");
          setQaThinkingOpen(false);
        }
        if (eventName === "error" && data && typeof data === "object" && "message" in data) {
          completed = true;
          setQaError(localizeKnowledgeText(String((data as { message?: unknown }).message || "当前问答服务暂不可用，请稍后再试。")));
          setQaThinking("");
          setQaThinkingOpen(false);
        }
      });
      if (!completed) {
        setQaError("当前问答服务暂不可用，请稍后再试。");
        setQaThinking("");
        setQaThinkingOpen(false);
      }
    } catch (err) {
      setQaError(localizeKnowledgeText(getApiErrorMessage(err, "当前问答服务暂不可用，请稍后再试。")));
      setQaThinking("");
      setQaThinkingOpen(false);
    } finally {
      setQaWorking(false);
    }
  };

  return (
    <div className="mx-auto max-w-[1400px] space-y-5">
      <div className="flex flex-col gap-4 border-b border-slate-200 pb-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2 text-xs text-blue-600 font-semibold mb-2">
            <Sparkles className="w-3.5 h-3.5" />
            知识资料
          </div>
          <h1 className="text-2xl font-bold text-slate-900">知识库</h1>
          <p className="text-sm text-slate-500 mt-1">沉淀企业和商品的卖点、问答与使用场景，支持搜索和类型筛选。</p>
        </div>
        <button
          onClick={inferForOffer}
          disabled={working !== null || scopeType !== "offer" || !selectedOfferId}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-all duration-200 hover:bg-blue-700 disabled:opacity-50"
        >
          {working === "infer-offer" ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCcw className="w-4 h-4" />}
          智能梳理当前商品
        </button>
      </div>

      {message && (
        <div
          className={`mb-5 rounded-lg border px-4 py-3 text-sm ${
            message.type === "success"
              ? "bg-emerald-50 border-emerald-100 text-emerald-700"
              : "bg-red-50 border-red-100 text-red-600"
          }`}
        >
          {message.text}
        </div>
      )}
      {knowledgeError && (
        <div className="mb-5 rounded-lg bg-red-50 border border-red-100 px-4 py-3 text-sm text-red-600">
          {getApiErrorMessage(knowledgeError, "知识列表读取失败")}
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <select
            value={scopeType}
            onChange={(event) => {
              setScopeType(event.target.value as ScopeType);
              setKnowledgePageNumber(1);
            }}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
          >
            <option value="offer">商品级</option>
            <option value="workspace">企业级</option>
          </select>
          {scopeType === "offer" ? (
            <select
              value={selectedOfferId}
              onChange={(event) => {
                setSelectedOfferId(event.target.value);
                setKnowledgePageNumber(1);
              }}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            >
              <option value="" disabled hidden>选择商品</option>
              {offers.map((offer) => (
                <option key={offer.id} value={offer.id}>
                  {localizeKnowledgeText(offer.name)}
                </option>
              ))}
            </select>
          ) : (
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-500">当前企业</div>
          )}
          <div className="relative">
            <Search className="absolute left-3 top-2.5 w-4 h-4 text-slate-400" />
            <input
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setKnowledgePageNumber(1);
              }}
              className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm"
              placeholder="搜索标题/正文"
            />
          </div>
          <select
            value={typeFilter}
            onChange={(event) => {
              setTypeFilter(event.target.value as KnowledgeType | "all");
              setKnowledgePageNumber(1);
            }}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
          >
            {typeOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[380px_minmax(0,1fr)]">
        <div className="order-1 xl:order-1">
          <div className="space-y-4 bg-white rounded-xl border border-slate-200 shadow-sm p-4">
            <form onSubmit={addManual} className="space-y-3">
              <div className="flex items-center gap-2">
                <Plus className="w-4 h-4 text-blue-600" />
                <h2 className="font-semibold text-slate-900">手动添加</h2>
              </div>
              <select
                value={knowledgeType}
                onChange={(event) => setKnowledgeType(event.target.value as KnowledgeType)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              >
                {typeOptions.filter((option) => option.value !== "all").map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
              <input
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
                placeholder="标题"
              />
              <textarea
                value={content}
                onChange={(event) => setContent(event.target.value)}
                rows={3}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
                placeholder="正文"
              />
              <button
                disabled={working !== null || !title.trim()}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 text-white px-4 py-2 text-sm font-medium transition-all duration-200 hover:bg-blue-700 disabled:opacity-50"
              >
                {working === "manual" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
                添加知识
              </button>
            </form>

            <div className="border-t border-slate-100 pt-4">
              <div className="flex items-center gap-2 mb-3">
                <Globe className="w-4 h-4 text-blue-600" />
                <h2 className="font-semibold text-slate-900">网页/文件提取</h2>
              </div>
              <div className="grid grid-cols-[1fr_auto] gap-2 mb-3">
                <input
                  value={url}
                  onChange={(event) => setUrl(event.target.value)}
                  className="min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-sm"
                  placeholder="粘贴网页链接"
                />
                <button
                  onClick={extractFromUrl}
                  disabled={working !== null || !url.trim()}
                  className="rounded-lg bg-slate-900 text-white px-3 py-2 text-sm transition-all duration-200 hover:bg-slate-800 disabled:opacity-50"
                >
                  提取网页
                </button>
              </div>
              <FileExtractDropzone
                disabled={working !== null || documents.busy}
                loading={documents.busy}
                onFiles={(files) => void documents.add(files)}
              />
              <DocumentResults {...documents} />
              {documents.items.some((item) => item.status === "success") && <button type="button" disabled={documents.busy || working !== null} onClick={importDocuments} className="rounded-lg bg-blue-600 px-3 py-2 text-sm text-white disabled:opacity-50">确认导入已提取资料</button>}
              <button
                type="button"
                onClick={() => void openDamPicker()}
                disabled={working !== null || !workspaceId}
                className="mt-3 inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"
              >
                <FolderOpen className="h-4 w-4" />
                从素材中台导入
              </button>
            </div>

            <form onSubmit={batchImport} className="border-t border-slate-100 pt-4">
              <div className="flex items-center gap-2 mb-3">
                <FileText className="w-4 h-4 text-blue-600" />
                <h2 className="font-semibold text-slate-900">批量导入</h2>
              </div>
              <textarea
                value={batchText}
                onChange={(event) => setBatchText(event.target.value)}
                rows={4}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm mb-3"
                placeholder={"每行一条：标题|正文"}
              />
              <button
                disabled={working !== null || !batchText.trim()}
                className="w-full rounded-lg bg-slate-900 text-white px-4 py-2 text-sm transition-all duration-200 hover:bg-slate-800 disabled:opacity-50"
              >
                批量导入
              </button>
            </form>
          </div>
        </div>

        <div className="order-2 xl:order-2">
          <section className="mb-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <div className="mb-1 flex items-center gap-2 text-xs font-semibold text-blue-600">
                  <MessageCircle className="h-4 w-4" />
                  知识问答
                </div>
                <h2 className="font-semibold text-slate-900">用当前商品资料回答问题</h2>
                <p className="mt-1 text-sm text-slate-500">
                  {selectedOffer ? `当前商品：${localizeKnowledgeText(selectedOffer.name)}` : "选择商品后可基于资料提问"}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={qaStyleId}
                  onChange={(event) => setQaStyleId(event.target.value)}
                  className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
                >
                  {(qaStyles ?? []).map((style) => (
                    <option key={style.style_id} value={style.style_id}>
                      {style.icon} {localizeKnowledgeText(style.name)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {qaStylesError && (
              <div className="mb-3 rounded-lg border border-amber-100 bg-amber-50 px-3 py-2 text-sm text-amber-700">
                {getApiErrorMessage(qaStylesError, "问答风格读取失败")}
              </div>
            )}

            <form onSubmit={askKnowledge} className="grid gap-3 md:grid-cols-[minmax(0,1fr)_auto]">
              <textarea
                value={qaQuestion}
                onChange={(event) => setQaQuestion(event.target.value)}
                rows={2}
                maxLength={2000}
                className="min-h-[72px] resize-none rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-100"
                placeholder="例如：这款材料适合用在商场外立面吗？"
              />
              <button
                disabled={qaWorking || !qaQuestion.trim() || !selectedOfferId}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition-all duration-200 hover:bg-slate-800 disabled:opacity-50 md:min-w-[112px]"
              >
                {qaWorking ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                提问
              </button>
            </form>
            <div className="mt-2 text-right text-xs text-slate-400">{qaQuestion.length}/2000</div>

            {qaError && (
              <div className="mt-3 rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">
                {qaError}
              </div>
            )}
            <StreamThinkingPanel
              text={qaThinking}
              open={qaThinkingOpen}
              onOpenChange={setQaThinkingOpen}
              active={qaWorking && !qaResult}
              className="mt-4"
            />
            {qaStreamingAnswer && !qaResult && (
              <div className="mt-4 rounded-lg border border-blue-100 bg-blue-50/60 p-4">
                <MarkdownMessage content={qaStreamingAnswer} />
              </div>
            )}
            {qaResult && <KnowledgeAnswer answer={qaResult} />}
          </section>

          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">知识条目</h2>
            <span className="text-xs text-slate-400">显示 {items.length} / {totalItems}</span>
          </div>
          {isLoading ? (
            <div className="bg-white rounded-xl border border-slate-200 p-10 flex items-center justify-center text-sm text-slate-400">
              <Loader2 className="w-4 h-4 animate-spin mr-2" />
              正在读取知识资料...
            </div>
          ) : items.length === 0 ? (
            <div className="bg-white rounded-xl border border-dashed border-slate-200 p-12 text-center text-sm text-slate-400">
              暂无匹配知识
            </div>
          ) : (
            <div className="space-y-3">
              {items.map((item) => (
                <KnowledgeCard key={item.id} item={item} onDelete={deleteItem} onToggle={toggleItemFlag} onSaved={mutateKnowledge} />
              ))}
            </div>
          )}
          <Pager
            className="mt-4"
            page={knowledgePageNumber}
            total={totalItems}
            pageSize={knowledgePage?.page_size ?? 8}
            onPage={setKnowledgePageNumber}
          />
        </div>
      </div>

      {working && (
        <div className="fixed bottom-5 right-5 rounded-lg bg-slate-900 text-white px-4 py-2 text-sm shadow-lg flex items-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin" />
          正在处理...
        </div>
      )}

      {damOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="flex max-h-[80vh] w-full max-w-xl flex-col rounded-xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <h2 className="text-base font-semibold text-slate-900">从素材中台导入</h2>
              <button type="button" onClick={() => setDamOpen(false)} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100" aria-label="关闭">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="px-5 py-3">
              <input
                value={damQuery}
                onChange={(event) => setDamQuery(event.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
                placeholder="按名称筛选"
              />
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto px-5">
              {damError && <div className="mb-3 rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{damError}</div>}
              {damLoading ? (
                <div className="py-8 text-center text-sm text-slate-400">正在读取素材中台</div>
              ) : damFiltered.length === 0 ? (
                <div className="py-8 text-center text-sm text-slate-400">素材中台还没有可用素材</div>
              ) : (
                damFiltered.map((media) => (
                  <label key={media.id} className="flex cursor-pointer items-center gap-3 border-b border-slate-100 py-2.5 text-sm">
                    <input
                      type="checkbox"
                      checked={damSelected.has(media.id)}
                      onChange={() => setDamSelected((current) => {
                        const next = new Set(current);
                        if (next.has(media.id)) next.delete(media.id); else next.add(media.id);
                        return next;
                      })}
                    />
                    <span className="min-w-0 flex-1 truncate text-slate-700">{media.title || media.original_filename}</span>
                    <span className="shrink-0 text-xs text-slate-400">{media.file_type}</span>
                  </label>
                ))
              )}
            </div>
            <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-4">
              <button type="button" onClick={() => setDamOpen(false)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600">取消</button>
              <button
                type="button"
                onClick={() => void importFromDam()}
                disabled={damSelected.size === 0 || working !== null}
                className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                导入所选
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
