"use client";

import { MarkdownMessage } from "@/components/markdown-message";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import useSWR from "swr";
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  ExternalLink,
  FileText,
  Image as ImageIcon,
  Lightbulb,
  Loader2,
  Pen,
  RefreshCw,
  Search,
  Send,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { SkeletonCustom } from "@/components/ui/skeleton-custom";
import { authApi } from "@/lib/api/auth";
import { useGeneralStore } from "@/lib/store";
import { creationsApi, type CreationResponse, type ReviewListResponse } from "@/lib/api/creations";
import { getApiErrorMessage } from "@/lib/api/http";
import { kolsApi, type KOLProfileResponse } from "@/lib/api/kols";
import { offersApi } from "@/lib/api/offers";
import { publishApi, type DamIntegrationStatus, type PublishJob } from "@/lib/api/publish";
import { isScriptContentType } from "@/lib/content-labels";

type ContentType = "article" | "script" | "topic" | "image" | "video" | string;
type ViewMode = "creations" | "review" | "queue";
type CreationBusinessStatus = "草稿" | "待审批" | "审批驳回" | "待发布" | "已发布";

const PAGE_SIZE = 10;

const contentTypeConfig: Record<string, { label: string; icon: React.ReactNode; color: string; studio: string }> = {
  article: { label: "图文", icon: <Pen className="w-3 h-3" />, color: "bg-blue-50 text-blue-700 border-blue-100", studio: "/content/studio?step=2" },
  script: { label: "脚本", icon: <FileText className="w-3 h-3" />, color: "bg-purple-50 text-purple-700 border-purple-100", studio: "/content/studio?step=3" },
  topic: { label: "选题", icon: <Lightbulb className="w-3 h-3" />, color: "bg-amber-50 text-amber-700 border-amber-100", studio: "/content/studio?step=1" },
  image: { label: "图片", icon: <ImageIcon className="w-3 h-3" />, color: "bg-pink-50 text-pink-700 border-pink-100", studio: "/content/image" },
  video: { label: "视频脚本", icon: <FileText className="w-3 h-3" />, color: "bg-slate-50 text-slate-500 border-slate-200", studio: "/content/studio?step=3" },
};

const statusConfig: Record<string, { label: string; color: string }> = {
  draft: { label: "草稿", color: "text-slate-400" },
  published: { label: "已发布", color: "text-emerald-600" },
  in_review: { label: "确认中", color: "text-blue-600" },
  archived: { label: "已归档", color: "text-slate-300" },
};

const sourceAppLabel: Record<string, string> = {
  content_studio: "图文工作室",
  script_writer: "脚本工作室",
  topic_studio: "选题工作室",
  manual: "手动录入",
  "mcp:external": "外部导入",
};

const sourceAppColor: Record<string, string> = {
  content_studio: "bg-blue-50 text-blue-600 border-blue-100",
  script_writer: "bg-purple-50 text-purple-600 border-purple-100",
  topic_studio: "bg-amber-50 text-amber-600 border-amber-100",
  manual: "bg-slate-50 text-slate-500 border-slate-200",
  "mcp:external": "bg-indigo-50 text-indigo-600 border-indigo-100",
};

const publishStatusConfigMap: Record<string, { label: string; color: string; dot: string }> = {
  queued: { label: "等待送审", color: "text-amber-600", dot: "bg-amber-400" },
  sending: { label: "正在送审", color: "text-blue-600", dot: "bg-blue-400" },
  delivered: { label: "已送达", color: "text-blue-600", dot: "bg-blue-400" },
  failed: { label: "处理失败", color: "text-red-500", dot: "bg-red-400" },
  pending: { label: "等待结果", color: "text-blue-600", dot: "bg-blue-400" },
  confirmed: { label: "审核通过", color: "text-emerald-600", dot: "bg-emerald-400" },
  approved: { label: "审批通过", color: "text-emerald-600", dot: "bg-emerald-400" },
  rejected: { label: "已驳回", color: "text-red-500", dot: "bg-red-400" },
  not_requested: { label: "未请求", color: "text-slate-400", dot: "bg-slate-300" },
};

const businessStatusConfig: Record<CreationBusinessStatus, { color: string; bg: string }> = {
  草稿: { color: "text-slate-500", bg: "bg-slate-50 border-slate-200" },
  待审批: { color: "text-blue-600", bg: "bg-blue-50 border-blue-100" },
  审批驳回: { color: "text-red-600", bg: "bg-red-50 border-red-100" },
  待发布: { color: "text-amber-700", bg: "bg-amber-50 border-amber-100" },
  已发布: { color: "text-emerald-700", bg: "bg-emerald-50 border-emerald-100" },
};

function getCreationStatusConfig(status?: string | null) {
  return statusConfig[status || "draft"] ?? { label: "待处理", color: "text-slate-500" };
}

function getSourceLabel(source?: string | null) {
  return sourceAppLabel[source || ""] || "其他来源";
}

function getSourceColor(source?: string | null) {
  return sourceAppColor[source || ""] || sourceAppColor.manual;
}

function formatDate(value?: string | null) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  const now = new Date();
  const diffDays = Math.floor((now.getTime() - d.getTime()) / 86400000);
  if (diffDays === 0) return "今天";
  if (diffDays === 1) return "昨天";
  if (diffDays < 7) return `${diffDays} 天前`;
  return d.toLocaleDateString("zh-CN", { month: "short", day: "numeric" });
}

function creationContent(creation: CreationResponse) {
  return creation.content || creation.body || creation.script || "";
}

function creationType(creation: CreationResponse): ContentType {
  const type = creation.content_type || "";
  if (isScriptContentType(type)) return "script";
  if (type) return type;
  if (creation.source_app === "script_writer") return "script";
  if (creation.source_app === "topic_studio") return "topic";
  return "article";
}

function compactSummary(value: string) {
  return value.replace(/\s+/g, " ").trim();
}

function toCreationBusinessError(error: unknown, fallback = "操作失败") {
  const message = getApiErrorMessage(error, fallback);
  if (/No active .* review channel/i.test(message)) return "暂无可用确认渠道，请先在设置页维护审批/通知渠道。";
  if (/already have an active review submission/i.test(message)) return "这组内容已经在确认流程中，请刷新审核队列查看进度。";
  if (/Submit .* match/i.test(message)) return "确认内容已变更，请刷新后重试。";
  if (/Review .* not found/i.test(message)) return "这组确认内容已不可用，请返回列表重新送去确认。";
  if (/KOL .* not found/i.test(message)) return "所选达人档案已不可用，请刷新后重试。";
  if (/not found/i.test(message)) return "这组确认内容暂时无法读取，请刷新后重试。";
  return message;
}

function labelPublishStatus(status?: string | null) {
  return publishStatusConfigMap[status || ""]?.label || "待处理";
}

function getReviewStatusConfig(job: PublishJob) {
  if (["confirmed", "approved", "rejected"].includes(job.approval_status)) {
    return publishStatusConfigMap[job.approval_status];
  }
  if (job.approval_status === "failed") return { ...publishStatusConfigMap.failed, label: "审批失败" };
  if (job.review_status === "failed") return { ...publishStatusConfigMap.failed, label: "送审失败" };
  if (job.review_status === "delivered" && job.approval_status === "pending") {
    return { ...publishStatusConfigMap.delivered, label: "审核中" };
  }
  return publishStatusConfigMap[job.review_status] || { label: "待确认", color: "text-slate-500", dot: "bg-slate-400" };
}

function labelPredictionStatus(status?: string | null) {
  if (status === "completed") return "已完成测算";
  if (status === "failed") return "测算未完成";
  return "等待测算";
}

function formatBusinessScore(value?: number | null) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "待补充";
  return value.toFixed(2);
}

function jobTitle(job: PublishJob) {
  const snapshot = job.payload_snapshot || {};
  const title = snapshot.title || snapshot.creation_title || snapshot.content_title;
  return typeof title === "string" && title.trim() ? title.trim() : "发送内容";
}

function jobReviewBatchId(job: PublishJob) {
  const value = job.payload_snapshot?.review_batch_id;
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

function getExternalExecutionStatus(job: PublishJob) {
  const external = job.remote_refs?.external_execution;
  if (!external || typeof external !== "object" || Array.isArray(external)) return null;
  const status = (external as { status?: unknown }).status;
  return typeof status === "string" ? status : null;
}

function getCreationBusinessStatus(creation: CreationResponse, relatedJobs: PublishJob[]): CreationBusinessStatus {
  if (creation.status === "published" || relatedJobs.some((job) => getExternalExecutionStatus(job) === "completed")) return "已发布";
  if (relatedJobs.some((job) => job.approval_status === "confirmed")) return "待发布";
  if (relatedJobs.some((job) => job.approval_status === "rejected")) return "审批驳回";
  if (creation.review_batch_id || creation.status === "in_review" || relatedJobs.length > 0) return "待审批";
  return "草稿";
}

function inferDefaultPlatform(creation: CreationResponse, relatedJobs: PublishJob[]) {
  const candidates = [
    ...relatedJobs.map((job) => job.source_platform_id),
    creation.metadata_json?.default_platform,
    creation.metadata_json?.platform,
    creation.structured_content?.default_platform,
    creation.structured_content?.platform,
    ...(Array.isArray(creation.tags) ? creation.tags : []),
  ]
    .map((value) => String(value || "").toLowerCase())
    .filter(Boolean);

  if (candidates.some((value) => value.includes("公众号") || value.includes("wechat_official"))) return "wechat_official_account";
  if (candidates.some((value) => value.includes("视频号") || value.includes("wechat_channels"))) return "wechat_channels";
  if (candidates.some((value) => value.includes("小红书") || value.includes("xiaohongshu"))) return "xiaohongshu";
  return "xiaohongshu";
}

function ErrorPanel({ error }: { error: unknown }) {
  return (
    <div className="rounded-xl border border-red-100 bg-red-50 p-4 text-sm text-red-700">
      <div className="flex items-center gap-2 font-semibold">
        <AlertCircle className="h-4 w-4" />
        内容读取失败
      </div>
      <p className="mt-2 leading-6">{toCreationBusinessError(error, "内容读取失败")}</p>
    </div>
  );
}

function CreationCard({
  creation,
  offerName,
  relatedJobs,
  working,
  onDelete,
  onPushReview,
  onOpenReview,
}: {
  creation: CreationResponse;
  offerName?: string;
  relatedJobs: PublishJob[];
  working: boolean;
  onDelete: (id: string) => void;
  onPushReview: (id: string) => void;
  onOpenReview: (batchId: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const type = creationType(creation);
  const typeCfg = contentTypeConfig[type] ?? contentTypeConfig.article;
  const businessStatus = getCreationBusinessStatus(creation, relatedJobs);
  const statusCfg = businessStatusConfig[businessStatus] ?? getCreationStatusConfig(creation.status);
  const studioLink = `${typeCfg.studio}?creation_id=${creation.id}`;
  const publishLink = `/content/publish?content_id=${creation.id}&default_platform=${inferDefaultPlatform(creation, relatedJobs)}`;
  const content = compactSummary(creationContent(creation));
  const sourceApp = creation.source_app || "manual";
  const canGoPublish = businessStatus === "待发布" || businessStatus === "已发布";
  const canEditInWorkshop = businessStatus !== "待发布";

  return (
    <div data-creation-id={creation.id} className={`rounded-xl border bg-white transition-all hover:shadow-sm ${creation.status === "in_review" ? "border-blue-200" : "border-slate-200"}`}>
      <div className="cursor-pointer p-4" onClick={() => setExpanded(!expanded)}>
        <div className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
              {creation.offer_id && (
                <Link
                  href={`/content/offers/${creation.offer_id}`}
                  onClick={(event) => event.stopPropagation()}
                  className="max-w-[180px] truncate rounded border border-violet-100 bg-violet-50 px-1.5 py-0.5 text-[11px] font-medium text-violet-700 hover:bg-violet-100"
                  title={offerName || "商品详情"}
                >
                  {offerName || "商品详情"}
                </Link>
              )}
              <span className={`flex items-center gap-0.5 rounded border px-1.5 py-0.5 text-[11px] font-medium ${typeCfg.color}`}>
                {typeCfg.icon}
                {typeCfg.label}
              </span>
              <span className={`rounded border px-1.5 py-0.5 text-[11px] font-medium ${getSourceColor(sourceApp)}`}>
                {getSourceLabel(sourceApp)}
              </span>
            </div>
            <h3 className="line-clamp-2 max-h-11 overflow-hidden text-[15px] font-semibold leading-snug text-slate-800" title={creation.title}>{creation.title}</h3>
            <p className="mt-1 line-clamp-2 max-h-10 overflow-hidden text-[13px] leading-5 text-slate-500" title={content || undefined}>{content || "暂无正文内容"}</p>
            {creation.source_note && <p className="mt-1.5 text-[11px] italic text-slate-400">{creation.source_note}</p>}
          </div>

          <div className="flex shrink-0 items-center gap-2 self-start">
            <span className="hidden text-[11px] tabular-nums text-slate-400 sm:inline">{formatDate(creation.created_at)}</span>
            <span className={`rounded border px-1.5 py-0.5 text-[11px] font-medium ${statusCfg.bg} ${statusCfg.color}`}>{businessStatus}</span>
            {canGoPublish && (
              <Link
                href={publishLink}
                onClick={(event) => event.stopPropagation()}
                className="inline-flex items-center gap-1 rounded-md border border-blue-100 bg-blue-50 px-2 py-1 text-[11px] font-medium text-blue-600 hover:bg-blue-100"
                title="去发布"
                aria-label="去发布"
              >
                <Send className="h-3 w-3" />
                去发布
              </Link>
            )}
            {canEditInWorkshop && (
              <Link
                href={studioLink}
                onClick={(event) => event.stopPropagation()}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-400 hover:bg-slate-50 hover:text-slate-600"
                  title="在工作室中打开"
                  aria-label="在工作室中打开"
                >
                  <ExternalLink className="h-3 w-3" />
                </Link>
            )}
            {creation.review_batch_id ? (
              <button
                onClick={(event) => {
                  event.stopPropagation();
                  onOpenReview(creation.review_batch_id as string);
                }}
                data-action="open-confirmation"
                className="inline-flex items-center gap-1 rounded-md border border-blue-100 bg-blue-50 px-2 py-1 text-[11px] font-medium text-blue-600 hover:bg-blue-100"
                title="查看确认"
                  aria-label="查看确认"
                >
                  <CheckCircle2 className="h-3 w-3" />
                </button>
            ) : creation.status !== "in_review" && (
              <button
                onClick={(event) => {
                  event.stopPropagation();
                  onPushReview(creation.id);
                }}
                disabled={working}
                data-action="send-confirmation"
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-400 hover:bg-slate-50 hover:text-blue-600 disabled:opacity-40"
                title="送去确认"
                aria-label="送去确认"
              >
                <Send className="h-3 w-3" />
              </button>
            )}
            <button
              onClick={(event) => {
                event.stopPropagation();
                onDelete(creation.id);
              }}
              disabled={working}
              data-action="delete-creation"
              className="p-1 text-slate-300 transition-colors hover:text-red-500 disabled:opacity-40"
              title="删除"
              aria-label="删除"
            >
              {working ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </div>

      {expanded && (
        <div className="border-t border-slate-100 px-4 pb-4 pt-3">
          {content ? <div className="text-sm leading-6 text-slate-600"><MarkdownMessage content={content} /></div> : <p className="text-sm text-slate-400">暂无正文内容</p>}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {canGoPublish && (
              <Link
                href={publishLink}
                className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-medium text-blue-600 hover:border-blue-300 hover:text-blue-800"
              >
                <Send className="h-3.5 w-3.5" />
                去发布
              </Link>
            )}
            {canEditInWorkshop && (
              <Link
                href={studioLink}
                className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 px-3 py-1.5 text-xs font-medium text-blue-600 hover:border-blue-300 hover:text-blue-800"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                在工作室中编辑
              </Link>
            )}
            {creation.review_batch_id ? (
              <button
                onClick={() => onOpenReview(creation.review_batch_id as string)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 px-3 py-1.5 text-xs font-medium text-blue-600 hover:border-blue-300 hover:text-blue-800"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                查看确认
              </button>
            ) : creation.status !== "in_review" && (
              <button
                onClick={() => onPushReview(creation.id)}
                disabled={working}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:border-slate-300 hover:text-slate-800 disabled:opacity-40"
              >
                <Send className="h-3.5 w-3.5" />
                    送去确认
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function QueueView({
  jobs,
  loading,
  error,
}: {
  jobs: PublishJob[];
  loading: boolean;
  error: unknown;
}) {
  if (loading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3].map(i => <SkeletonCustom key={i} className="h-16 w-full" />)}
      </div>
    );
  }
  if (error) return <ErrorPanel error={error} />;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-700">审核队列</h3>
          <p className="mt-0.5 text-xs text-slate-400">查看内容送审后的审批记录。</p>
        </div>
        <Link href="/content/publish" className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700">
          发布中心
        </Link>
      </div>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        {jobs.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-400">暂无审核记录</div>
        ) : (
          <div className="divide-y divide-slate-100">
            {jobs.map((job) => {
              const review = getReviewStatusConfig(job);
              return (
                <div key={job.id} className="flex items-center gap-3 px-4 py-3.5">
                  <span className={`h-2 w-2 shrink-0 rounded-full ${review.dot}`} />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium text-slate-800" title={jobTitle(job)}>{jobTitle(job)}</div>
                    <div className="mt-0.5 text-xs text-slate-400">
                      送审 {labelPublishStatus(job.review_status)} / 审批 {labelPublishStatus(job.approval_status)} / 通知 {labelPublishStatus(job.dispatch_status)}
                    </div>
                  </div>
                  <span className={`shrink-0 text-xs font-medium ${review.color}`}>{review.label}</span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

function ReviewWorkspace({
  selectedReviewBatchId,
  reviewList,
  loading,
  error,
  kols,
  selectedKols,
  submitting,
  integrationStatus,
  integrationStatusError,
  onSelectKol,
  onSubmit,
}: {
  selectedReviewBatchId: string | null;
  reviewList?: ReviewListResponse;
  loading: boolean;
  error: unknown;
  kols: KOLProfileResponse[];
  selectedKols: Record<string, string>;
  submitting: boolean;
  integrationStatus?: DamIntegrationStatus;
  integrationStatusError: unknown;
  onSelectKol: (creationId: string, kolId: string) => void;
  onSubmit: () => void;
}) {
  if (!selectedReviewBatchId) {
    return (
      <div className="rounded-xl border border-dashed border-slate-200 bg-white px-6 py-16 text-center">
        <h3 className="text-base font-semibold text-slate-800">暂无待处理内容</h3>
        <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">
          从创作列表点击“送去确认”后，可在这里检查内容和达人建议。
        </p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <SkeletonCustom className="h-20 w-full rounded-xl" />
        {[1, 2, 3].map((item) => <SkeletonCustom key={item} className="h-28 w-full rounded-xl" />)}
      </div>
    );
  }

  if (error) return <ErrorPanel error={error} />;

  const items = reviewList?.items ?? [];
  const integrationReady = Boolean(
    integrationStatus && (integrationStatus.mode === "compat" || integrationStatus.ready)
  );
  const canSubmit = items.length > 0 && !submitting && integrationReady && Boolean(
    integrationStatus?.review_submission_enabled,
  );

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="flex items-center gap-1.5 text-sm font-semibold text-slate-800">
              <Users className="h-4 w-4 text-blue-500" />
              发布前确认
            </h2>
            <p className="mt-1 text-xs leading-5 text-slate-500">当前展示内容级预估；达人测算请前往策略仿真。</p>
          </div>
          <div className="flex min-w-0 flex-col gap-2 sm:flex-row sm:items-center">
            <Link href="/content/strategy-simulations" className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition-colors hover:border-blue-200 hover:text-blue-700">
              <ExternalLink className="h-3.5 w-3.5" />
              打开策略仿真
            </Link>
            <button
              type="button"
              onClick={onSubmit}
              disabled={!canSubmit}
              className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-all duration-200 hover:bg-blue-700 disabled:opacity-40"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              提交审核
            </button>
          </div>
        </div>
        {integrationStatusError ? (
          <p className="mt-3 text-xs leading-5 text-red-600">审核能力状态读取失败，当前已停止提交，请稍后重试。</p>
        ) : !integrationStatus ? (
          <p className="mt-3 text-xs leading-5 text-slate-500">正在确认审核能力状态...</p>
        ) : integrationStatus.mode === "real" && (!integrationStatus.ready || !integrationStatus.review_submission_enabled) ? (
          <p className="mt-3 text-xs leading-5 text-amber-700">
            跨域审核前置尚未就绪：{integrationStatus.status_message || "审核能力尚未开启"}，当前已停止提交，请联系管理员完成配置。
          </p>
        ) : integrationStatus.mode === "real" ? (
          <p className="mt-3 text-xs leading-5 text-slate-500">提交后请在审核队列查看“审核中 / 审核通过 / 已驳回 / 审批失败”，本页面不提供本地确认或驳回。</p>
        ) : null}
      </div>

      <div className="grid gap-3">
        {items.map((item, index) => (
          <div key={item.creation_id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
              <div className="min-w-0">
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500">内容 {index + 1}</span>
                  <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-600">{labelPredictionStatus(item.prediction_status)}</span>
                </div>
                <h3 className="line-clamp-2 text-[15px] font-semibold leading-snug text-slate-900" title={item.title}>{item.title}</h3>
                <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-500">
                  <span>内容级预估回报：<b className="font-semibold text-slate-700">{formatBusinessScore(item.roi_p50)}</b></span>
                </div>
              </div>
              <label className="w-full min-w-0 md:w-64">
                <span className="mb-1 block text-xs font-medium text-slate-600">合作达人</span>
                <select
                  value={selectedKols[item.creation_id] ?? ""}
                  onChange={(event) => onSelectKol(item.creation_id, event.target.value)}
                  className="w-full min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
                >
                  <option value="">不指定达人</option>
                  {kols.map((kol) => (
                    <option key={kol.id} value={kol.id}>{kol.display_name}</option>
                  ))}
                </select>
              </label>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ControlRail({
  view,
  setView,
  totalCreations,
  pageCount,
  queueCount,
  reviewCount,
  search,
  setSearch,
  filterType,
  setFilterType,
  filterSource,
  setFilterSource,
  filterOffer,
  setFilterOffer,
  sourceOptions,
  offers,
  hasFilters,
  clearFilters,
  reviewBatchOptions,
  selectedReviewBatchId,
  setSelectedReviewBatchId,
}: {
  view: ViewMode;
  setView: (view: ViewMode) => void;
  totalCreations: number;
  pageCount: number;
  queueCount: number;
  reviewCount: number;
  search: string;
  setSearch: (value: string) => void;
  filterType: string;
  setFilterType: (value: string) => void;
  filterSource: string;
  setFilterSource: (value: string) => void;
  filterOffer: string;
  setFilterOffer: (value: string) => void;
  sourceOptions: string[];
  offers: Array<{ id: string; name: string }>;
  hasFilters: boolean;
  clearFilters: () => void;
  reviewBatchOptions: Array<{ id: string; title: string; count: number }>;
  selectedReviewBatchId: string | null;
  setSelectedReviewBatchId: (batchId: string) => void;
}) {
  return (
    <aside className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-800">创作概览</h2>
          <p className="mt-1 text-xs leading-5 text-slate-500">按商品、来源和内容类型定位可复用内容。</p>
        </div>
        <Link href="/content/publish" className="shrink-0 text-xs font-medium text-blue-600 hover:text-blue-700">
          发布中心
        </Link>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2 text-center">
        <div className="min-w-0 rounded-lg bg-slate-50 px-2 py-3">
          <div className="text-lg font-semibold tabular-nums text-slate-900">{totalCreations}</div>
          <div className="mt-0.5 text-[11px] text-slate-500">全部创作</div>
        </div>
        <div className="min-w-0 rounded-lg bg-slate-50 px-2 py-3">
          <div className="text-lg font-semibold tabular-nums text-slate-900">{pageCount}</div>
          <div className="mt-0.5 text-[11px] text-slate-500">当前列表</div>
        </div>
        <div className="min-w-0 rounded-lg bg-slate-50 px-2 py-3">
          <div className="text-lg font-semibold tabular-nums text-slate-900">{reviewCount}</div>
          <div className="mt-0.5 text-[11px] text-slate-500">待审批</div>
        </div>
        <div className="min-w-0 rounded-lg bg-slate-50 px-2 py-3">
          <div className="text-lg font-semibold tabular-nums text-slate-900">{queueCount}</div>
          <div className="mt-0.5 text-[11px] text-slate-500">审核记录</div>
        </div>
      </div>

      <div className="mt-4 grid w-full grid-cols-3 gap-0.5 rounded-lg bg-slate-100 p-0.5">
        <button
          onClick={() => setView("creations")}
          className={`min-w-0 rounded-md px-2 py-2 text-sm font-medium transition-colors ${
            view === "creations" ? "bg-white text-slate-800 shadow-sm" : "text-slate-500 hover:text-slate-700"
          }`}
        >
          创作列表
        </button>
        <button
          onClick={() => setView("review")}
          className={`min-w-0 rounded-md px-2 py-2 text-sm font-medium transition-colors ${
            view === "review" ? "bg-white text-slate-800 shadow-sm" : "text-slate-500 hover:text-slate-700"
          }`}
        >
          发布前确认
        </button>
        <button
          onClick={() => setView("queue")}
          className={`min-w-0 rounded-md px-2 py-2 text-sm font-medium transition-colors ${
            view === "queue" ? "bg-white text-slate-800 shadow-sm" : "text-slate-500 hover:text-slate-700"
          }`}
        >
          审核队列
        </button>
      </div>

      {view === "review" && <div data-testid="review-batch-picker" className="mt-5 border-t border-slate-100 pt-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-slate-800">待确认内容</h2>
          <span className="text-xs text-slate-400">{reviewBatchOptions.length} 组</span>
        </div>
        {reviewBatchOptions.length === 0 ? (
          <p className="mt-3 text-xs leading-5 text-slate-400">暂无需要确认的内容。</p>
        ) : (
          <div className="mt-3 space-y-2">
            {reviewBatchOptions.slice(0, 4).map((option) => (
              <button
                key={option.id}
                type="button"
                onClick={() => {
                  setSelectedReviewBatchId(option.id);
                  setView("review");
                }}
                className={`w-full min-w-0 rounded-lg border px-3 py-2 text-left transition-colors ${
                  selectedReviewBatchId === option.id ? "border-blue-200 bg-blue-50" : "border-slate-100 bg-slate-50 hover:border-slate-200"
                }`}
              >
                <span className="block truncate text-xs font-medium text-slate-700" title={option.title}>{option.title}</span>
                <span className="mt-0.5 block text-[11px] text-slate-400">{option.count} 条内容待检查</span>
              </button>
            ))}
          </div>
        )}
      </div>}

      {view === "creations" && <div data-testid="creation-filters" className="mt-5 space-y-3 border-t border-slate-100 pt-4">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            type="text"
            placeholder="搜索创作标题或内容..."
            className="w-full min-w-0 rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          />
        </div>
        <select value={filterType} onChange={(event) => setFilterType(event.target.value)} className="w-full min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none">
          <option value="">全部类型</option>
          {Object.entries(contentTypeConfig).filter(([key]) => key !== "video").map(([value, { label }]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <select value={filterSource} onChange={(event) => setFilterSource(event.target.value)} className="w-full min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none">
          <option value="">全部来源</option>
          {sourceOptions.map((source) => (
            <option key={source} value={source}>{getSourceLabel(source)}</option>
          ))}
        </select>
        <select value={filterOffer} onChange={(event) => setFilterOffer(event.target.value)} className="w-full min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none">
          <option value="">全部商品</option>
          {offers.map((offer) => (
            <option key={offer.id} value={offer.id}>{offer.name}</option>
          ))}
        </select>
        {hasFilters && (
          <button onClick={clearFilters} className="inline-flex items-center gap-1 px-1 py-1 text-xs font-medium text-slate-500 transition-colors hover:text-blue-600">
            <X className="h-3.5 w-3.5" />
            清除筛选
          </button>
        )}
      </div>}
    </aside>
  );
}

export default function CreationsPage() {
  const searchParams = useSearchParams();
  const queryReviewBatchId = searchParams.get("review_batch_id");
  const [view, setView] = useState<ViewMode>(() => queryReviewBatchId ? "review" : "creations");
  const [search, setSearch] = useState("");
  const [filterSource, setFilterSource] = useState("");
  const [filterOffer, setFilterOffer] = useState("");
  const [filterType, setFilterType] = useState("");
  const [page, setPage] = useState(1);
  const [workingId, setWorkingId] = useState<string | null>(null);
  const [selectedReviewBatchId, setSelectedReviewBatchId] = useState<string | null>(() => queryReviewBatchId);
  const [selectedKols, setSelectedKols] = useState<Record<string, string>>({});
  const [submittingReview, setSubmittingReview] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const { data: me } = useSWR("auth-me", authApi.me);
  // Follow the Workspace selected in the sidebar switcher. Falling back to the
  // identity's own Workspace keeps first paint working before the store hydrates.
  const storeWorkspaceId = useGeneralStore((state) => state.currentWorkspace?.id ?? null);
  const workspaceId = storeWorkspaceId ?? me?.workspace_id ?? null;

  const {
    data: creationsPage,
    error: creationsError,
    isLoading: creationsLoading,
    mutate: mutateCreations,
  } = useSWR(
    workspaceId ? ["content-creations", workspaceId, page, filterSource, filterOffer, filterType, search] : null,
    () =>
      creationsApi.list({
        workspace_id: workspaceId,
        page,
        page_size: PAGE_SIZE,
        source_app: filterSource || null,
        offer_id: filterOffer || null,
        content_type: filterType || null,
        q: search || null,
      })
  );

  const { data: offersPage } = useSWR(workspaceId ? ["content-creation-offers", workspaceId] : null, () =>
    offersApi.list({ workspace_id: workspaceId, page: 1, page_size: 100 })
  );

  const {
    data: jobsPage,
    error: jobsError,
    isLoading: jobsLoading,
    mutate: mutateJobs,
  } = useSWR(workspaceId ? ["content-publish-jobs", workspaceId] : null, () =>
    publishApi.listJobs({ workspace_id: workspaceId as string, page: 1, page_size: 20 })
  );
  const { data: integrationStatus, error: integrationStatusError } = useSWR(
    workspaceId ? ["content-dam-integration-status", workspaceId] : null,
    () => publishApi.getDamIntegrationStatus(workspaceId as string)
  );

  const {
    data: reviewList,
    error: reviewError,
    isLoading: reviewLoading,
    mutate: mutateReviewList,
  } = useSWR(selectedReviewBatchId ? ["content-confirmation", selectedReviewBatchId] : null, () =>
    creationsApi.getReviewList(selectedReviewBatchId as string)
  );

  const { data: kolsPage } = useSWR(workspaceId ? ["content-review-kols", workspaceId] : null, () =>
    kolsApi.listProfiles({ active_only: true, page: 1, page_size: 100 })
  );

  const creations = useMemo(() => creationsPage?.items ?? [], [creationsPage?.items]);
  const jobs = useMemo(() => jobsPage?.items ?? [], [jobsPage?.items]);
  const offers = useMemo(() => offersPage?.items ?? [], [offersPage?.items]);
  const kols = useMemo(() => kolsPage?.items ?? [], [kolsPage?.items]);
  const offerNameById = useMemo(
    () => new Map(offers.map((offer) => [offer.id, offer.name])),
    [offers]
  );
  const jobsByCreationId = useMemo(() => {
    const grouped = new Map<string, PublishJob[]>();
    for (const job of jobs) {
      const rows = grouped.get(job.creation_id) ?? [];
      rows.push(job);
      grouped.set(job.creation_id, rows);
    }
    return grouped;
  }, [jobs]);
  const sourceOptions = useMemo(
    () => Array.from(new Set(creations.map((creation) => creation.source_app).filter(Boolean))) as string[],
    [creations]
  );
  const hasFilters = Boolean(search || filterSource || filterOffer || filterType);
  const totalCreations = creationsPage?.total ?? creations.length;
  const queueCount = jobsPage?.total ?? jobs.length;
  const totalPages = Math.max(1, Math.ceil((creationsPage?.total ?? 0) / PAGE_SIZE));
  const reviewBatchOptions = useMemo(() => {
    const grouped = new Map<string, { id: string; title: string; count: number }>();
    for (const creation of creations) {
      if (!creation.review_batch_id) continue;
      const existing = grouped.get(creation.review_batch_id);
      if (existing) {
        existing.count += 1;
      } else {
        grouped.set(creation.review_batch_id, { id: creation.review_batch_id, title: creation.title || "待确认内容", count: 1 });
      }
    }
    for (const job of jobs) {
      const batchId = jobReviewBatchId(job);
      if (!batchId || grouped.has(batchId)) continue;
      grouped.set(batchId, { id: batchId, title: jobTitle(job), count: 1 });
    }
    return Array.from(grouped.values());
  }, [creations, jobs]);
  const activeReviewBatchOptions = useMemo(() => {
    if (!selectedReviewBatchId || reviewBatchOptions.some((option) => option.id === selectedReviewBatchId)) return reviewBatchOptions;
    const firstItem = reviewList?.items[0];
    return [
      {
        id: selectedReviewBatchId,
        title: firstItem?.title || "待确认内容",
        count: reviewList?.items.length || 1,
      },
      ...reviewBatchOptions,
    ];
  }, [reviewBatchOptions, reviewList, selectedReviewBatchId]);
  const reviewCount = activeReviewBatchOptions.reduce((sum, option) => sum + option.count, 0);

  useEffect(() => {
    if (!queryReviewBatchId || queryReviewBatchId === selectedReviewBatchId) return;
    const timer = window.setTimeout(() => {
      setSelectedReviewBatchId(queryReviewBatchId);
      setSelectedKols({});
      setView("review");
    }, 0);
    return () => window.clearTimeout(timer);
  }, [queryReviewBatchId, selectedReviewBatchId]);

  useEffect(() => {
    if (!selectedReviewBatchId && activeReviewBatchOptions.length > 0) {
      const timer = window.setTimeout(() => setSelectedReviewBatchId(activeReviewBatchOptions[0].id), 0);
      return () => window.clearTimeout(timer);
    }
  }, [activeReviewBatchOptions, selectedReviewBatchId]);

  useEffect(() => {
    if (!reviewList) return;
    const timer = window.setTimeout(() => {
      setSelectedKols((current) => {
        const next = { ...current };
        for (const item of reviewList.items) {
          if (next[item.creation_id] === undefined) next[item.creation_id] = item.kol_profile_id || "";
        }
        return next;
      });
    }, 0);
    return () => window.clearTimeout(timer);
  }, [reviewList]);

  const clearFilters = () => {
    setSearch("");
    setFilterSource("");
    setFilterOffer("");
    setFilterType("");
    setPage(1);
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm("确定要删除这条创作内容吗？")) return;
    setWorkingId(id);
    setActionMessage(null);
    setActionError(null);
    try {
      await creationsApi.delete(id);
      await mutateCreations();
      setActionMessage("创作内容已删除，列表已刷新。");
    } catch (error) {
      setActionError(toCreationBusinessError(error, "删除失败"));
    } finally {
      setWorkingId(null);
    }
  };

  const handlePushReview = async (id: string) => {
    setWorkingId(id);
    setActionMessage(null);
    setActionError(null);
    try {
      const result = await creationsApi.createReviewBatch({ creation_ids: [id], target_type: "creation", note: "内容工坊提交审核" });
      setSelectedReviewBatchId(result.review_batch_id);
      setSelectedKols({});
      setView("review");
      await mutateCreations();
      await mutateJobs();
      setActionMessage("创作内容已送去确认，请检查内容和达人后提交。");
    } catch (error) {
      setActionError(toCreationBusinessError(error, "提交失败"));
    } finally {
      setWorkingId(null);
    }
  };

  const handleOpenReview = (batchId: string) => {
    setSelectedReviewBatchId(batchId);
    setSelectedKols({});
    setView("review");
  };

  const handleSubmitReviewList = async () => {
    if (!reviewList || !selectedReviewBatchId) return;
    if (!integrationStatus || (integrationStatus.mode === "real" && (!integrationStatus.ready || !integrationStatus.review_submission_enabled))) {
      setActionError("审核能力尚未就绪，当前已停止提交。");
      return;
    }
    setSubmittingReview(true);
    setActionMessage(null);
    setActionError(null);
    try {
      await creationsApi.submitReviewList(selectedReviewBatchId, {
        items: reviewList.items.map((item) => ({
          creation_id: item.creation_id,
          kol_profile_id: selectedKols[item.creation_id] || null,
        })),
      });
      await mutateReviewList();
      await mutateCreations();
      await mutateJobs();
      setView("queue");
      setActionMessage(
        integrationStatus.mode === "real"
          ? "内容已提交审核，请在审核队列查看结果。"
          : "内容已审核待发送，平台草稿入口已刷新。"
      );
    } catch (error) {
      setActionError(toCreationBusinessError(error, "确认提交失败"));
    } finally {
      setSubmittingReview(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="max-w-2xl">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">内容工坊</h1>
          <p className="mt-1 text-sm leading-6 text-slate-500">管理系统生成与手动创建的内容，完成发布前确认后进入审核队列。</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              mutateCreations();
              mutateJobs();
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            刷新
          </button>
          <Link href="/content/studio?step=2" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900">
            <Pen className="h-4 w-4" />
            写图文
          </Link>
          <Link href="/content/studio?step=3" className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700">
            <FileText className="h-4 w-4" />
            写脚本
          </Link>
        </div>
      </div>

      {actionMessage && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4" />
          {actionMessage}
        </div>
      )}
      {actionError && <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{actionError}</div>}

      <div className="grid items-start gap-4 lg:grid-cols-[320px_minmax(0,1fr)]">
        <ControlRail
          view={view}
          setView={(nextView) => {
            setView(nextView);
            if (nextView === "creations") setPage(1);
          }}
          totalCreations={totalCreations}
          pageCount={creations.length}
          queueCount={queueCount}
          reviewCount={reviewCount}
          search={search}
          setSearch={(value) => {
            setSearch(value);
            setPage(1);
          }}
          filterType={filterType}
          setFilterType={(value) => {
            setFilterType(value);
            setPage(1);
          }}
          filterSource={filterSource}
          setFilterSource={(value) => {
            setFilterSource(value);
            setPage(1);
          }}
          filterOffer={filterOffer}
          setFilterOffer={(value) => {
            setFilterOffer(value);
            setPage(1);
          }}
          sourceOptions={sourceOptions}
          offers={offers}
          hasFilters={hasFilters}
          clearFilters={clearFilters}
          reviewBatchOptions={activeReviewBatchOptions}
          selectedReviewBatchId={selectedReviewBatchId}
          setSelectedReviewBatchId={(batchId) => handleOpenReview(batchId)}
        />

        <section className="min-w-0 space-y-4">
          {view === "creations" && (
            <>
              <div className="flex flex-col gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-slate-800">创作列表</h2>
                  <p className="mt-0.5 text-xs text-slate-400">共 {totalCreations} 条创作{hasFilters ? "（已筛选）" : ""}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Link href="/content/studio?step=1" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:border-blue-500 hover:text-blue-600">
                    <Lightbulb className="h-3.5 w-3.5" />
                    选题工坊
                  </Link>
                  <Link href="/content/image" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:border-blue-500 hover:text-blue-600">
                    <ImageIcon className="h-3.5 w-3.5" />
                    图片创作
                  </Link>
                </div>
              </div>

              {creationsError ? (
                <ErrorPanel error={creationsError} />
              ) : creationsLoading ? (
                <div className="space-y-2">
                  {[1, 2, 3, 4].map(i => <SkeletonCustom key={i} className="h-32 w-full rounded-xl" />)}
                </div>
              ) : creations.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 bg-white px-6 py-16 text-center">
                  <h3 className="mb-1 text-base font-semibold text-slate-800">{hasFilters ? "未找到匹配的创作内容" : "还没有任何创作"}</h3>
                  <p className="mb-6 text-xs text-slate-400">{hasFilters ? "尝试调整筛选条件" : "选择商品后使用创作工作室开始生产内容"}</p>
                  {!hasFilters && (
                    <div className="flex flex-wrap justify-center gap-2">
                      <Link href="/content/studio?step=3" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 transition-colors hover:border-blue-500 hover:text-blue-600">
                        <FileText className="h-4 w-4" />
                        写脚本
                      </Link>
                      <Link href="/content/studio?step=2" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 transition-colors hover:border-blue-500 hover:text-blue-600">
                        <Pen className="h-4 w-4" />
                        写图文内容
                      </Link>
                      <Link href="/content/studio?step=1" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 transition-colors hover:border-blue-500 hover:text-blue-600">
                        <Lightbulb className="h-4 w-4" />
                        生成选题
                      </Link>
                    </div>
                  )}
                </div>
              ) : (
                <>
                  <div className="space-y-2">
                    {creations.map((creation) => (
                      <CreationCard
                        key={creation.id}
                        creation={creation}
                        offerName={creation.offer_id ? offerNameById.get(creation.offer_id) : undefined}
                        relatedJobs={jobsByCreationId.get(creation.id) ?? []}
                        working={workingId === creation.id}
                        onDelete={handleDelete}
                        onPushReview={handlePushReview}
                        onOpenReview={handleOpenReview}
                      />
                    ))}
                  </div>
                  {totalPages > 1 && (
                    <div className="mt-4 flex items-center justify-center gap-2 text-sm">
                      <button onClick={() => setPage((value) => Math.max(1, value - 1))} disabled={page <= 1} className="rounded-lg border border-slate-200 px-3 py-1.5 transition-colors hover:bg-slate-50 disabled:opacity-30">
                        <ChevronLeft className="h-4 w-4" />
                      </button>
                      <span className="tabular-nums text-slate-500">{page} / {totalPages}</span>
                      <button onClick={() => setPage((value) => Math.min(totalPages, value + 1))} disabled={page >= totalPages} className="rounded-lg border border-slate-200 px-3 py-1.5 transition-colors hover:bg-slate-50 disabled:opacity-30">
                        <ChevronRight className="h-4 w-4" />
                      </button>
                    </div>
                  )}
                </>
              )}
            </>
          )}

          {view === "review" && (
            <ReviewWorkspace
              selectedReviewBatchId={selectedReviewBatchId}
              reviewList={reviewList}
              loading={reviewLoading}
              error={reviewError}
              kols={kols}
              selectedKols={selectedKols}
              submitting={submittingReview}
              integrationStatus={integrationStatus}
              integrationStatusError={integrationStatusError}
              onSelectKol={(creationId, kolId) => setSelectedKols((current) => ({ ...current, [creationId]: kolId }))}
              onSubmit={handleSubmitReviewList}
            />
          )}

          {view === "queue" && <QueueView jobs={jobs} loading={jobsLoading} error={jobsError} />}
        </section>
      </div>
    </div>
  );
}
