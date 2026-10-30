"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import useSWR from "swr";
import {
  ArrowLeft,
  BarChart3,
  CheckCircle2,
  FileText,
  Film,
  Loader2,
  RefreshCw,
  Send,
  Settings,
  Library,
  BookOpen,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Pager } from "@/components/ui/pager";
import { authApi } from "@/lib/api/auth";
import { useGeneralStore } from "@/lib/store";
import { assetsApi } from "@/lib/api/assets";
import { creationsApi, type CreationResponse } from "@/lib/api/creations";
import { damService } from "@/lib/api/dam";
import { getApiErrorMessage } from "@/lib/api/http";
import { contentPerformanceSourceLabel, contentPlatformLabel, contentTypeLabel, isScriptContentType, metricFieldLabel, platformMetricLabel } from "@/lib/content-labels";
import {
  manualSourceReferenceError,
  normalizeSourceReference,
  resolveCatalogIdentity,
} from "@/lib/publish-manual-metrics";
import { ManualMetricFields } from "./_components/manual-metric-fields";
import {
  publishApi,
  type ContentPerformanceMetrics,
  type ExternalExecutionRef,
  type PlatformAccount,
  type PublishJob,
  type PublishMode,
  type PublishPlatform,
  type PlatformMetricCatalogField,
  type PlatformMetricsCatalogEntry,
  type PublishingExecutorJob,
  type PublishingExecutorCapabilities,
} from "@/lib/api/publish";

type PublishTab = "available" | "history";
type DrawerState = { type: "evidence" | "performance"; job: PublishJob } | null;

const modeLabel: Record<PublishMode, string> = {
  draft: "草稿",
  direct: "历史执行",
  manual: "人工",
};

const publicObservationLabel: Record<NonNullable<ExternalExecutionRef["public_observation_status"]>, string> = {
  not_started: "未开始",
  running: "核验中",
  manual_required: "需人工确认",
  failed: "核验失败",
  completed: "已确认公开",
};

const statusTone: Record<string, string> = {
  待发送: "border-amber-100 bg-amber-50 text-amber-700",
  执行中: "border-blue-100 bg-blue-50 text-blue-700",
  草稿成功: "border-indigo-100 bg-indigo-50 text-indigo-700",
  执行完成: "border-emerald-100 bg-emerald-50 text-emerald-700",
  用户已发送: "border-emerald-100 bg-emerald-50 text-emerald-700",
  失败: "border-red-100 bg-red-50 text-red-700",
  需人工处理: "border-orange-100 bg-orange-50 text-orange-700",
  审核通过: "border-emerald-100 bg-emerald-50 text-emerald-700",
  等待送审: "border-amber-100 bg-amber-50 text-amber-700",
  正在送审: "border-blue-100 bg-blue-50 text-blue-700",
  审核中: "border-indigo-100 bg-indigo-50 text-indigo-700",
  已驳回: "border-red-100 bg-red-50 text-red-700",
};

const executionHistoryStatuses = new Set(["submitted", "running", "draft_saved", "local_draft_saved", "user_confirmed_sent", "completed", "failed", "manual_required"]);
const terminalTaskStatuses = new Set(["completed", "failed"]);
const PUBLISH_PAGE_SIZE = 100;

// The page filters by Chinese display labels; the jobs endpoint filters by the
// stored content_type. Mapping here keeps "可发布 N 条" and "共 M 条" on the
// same server-filtered population.
const SERVER_CONTENT_TYPE: Record<string, string> = {
  图文: "article",
  脚本: "script",
  视频: "video",
  图片: "image",
  选题: "topic",
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function formatDate(value?: string | null) {
  if (!value) return "未记录";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN");
}

function formatDatetimeLocal(value?: string | null) {
  const date = value ? new Date(value) : new Date();
  if (Number.isNaN(date.getTime())) return "";
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

const accountVerificationLabels: Record<PlatformAccount["verification_status"], string> = {
  unverified: "未验证",
  verified: "已验证",
  expired: "已过期",
};

function accountVerificationLabel(status: PlatformAccount["verification_status"]) {
  return accountVerificationLabels[status] ?? status;
}

function validateScheduledAt(value: string) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime()) || date.getTime() <= new Date().getTime()) return "请选择未来时间";
  return null;
}

function summarize(value?: string | null, max = 72) {
  const text = (value || "创作内容").replace(/\bAI\b/g, "智能").replace(/\s+/g, " ").trim();
  return text.length > max ? `${text.slice(0, max)}...` : text;
}

function getSnapshot(job: PublishJob) {
  return isRecord(job.payload_snapshot) ? job.payload_snapshot : {};
}

function getExternalExecution(job: PublishJob): ExternalExecutionRef | null {
  const refs = isRecord(job.remote_refs) ? job.remote_refs : {};
  const external = refs.external_execution;
  return isRecord(external) ? (external as unknown as ExternalExecutionRef) : null;
}

function getDamReview(job: PublishJob) {
  const refs = isRecord(job.remote_refs) ? job.remote_refs : {};
  return isRecord(refs.dam_review) ? refs.dam_review : null;
}

function getReviewStatusLabel(value: unknown) {
  const status = String(value || "").trim();
  if (!status) return "已记录";
  if (status === "pending_review") return "审核中";
  if (status === "approved") return "审核通过";
  if (status === "rejected") return "审核未通过";
  if (status === "failed") return "审核失败";
  return "已记录";
}

function getContentPerformance(job: PublishJob): ContentPerformanceMetrics | null {
  const refs = isRecord(job.remote_refs) ? job.remote_refs : {};
  const actual = isRecord(refs.actual_metrics) ? refs.actual_metrics : {};
  const performance = actual.content_performance;
  return isRecord(performance) ? (performance as unknown as ContentPerformanceMetrics) : null;
}

function getContentText(creation?: CreationResponse | null, job?: PublishJob | null) {
  const snapshot = job ? getSnapshot(job) : {};
  return (
    creation?.content ||
    creation?.body ||
    creation?.script ||
    (typeof snapshot.content === "string" ? snapshot.content : "") ||
    (typeof snapshot.body === "string" ? snapshot.body : "") ||
    (typeof snapshot.script === "string" ? snapshot.script : "")
  );
}

function getRawTitle(job: PublishJob, creation?: CreationResponse | null) {
  const snapshot = getSnapshot(job);
  return (
    creation?.title ||
    (typeof snapshot.title === "string" ? snapshot.title : "") ||
    (typeof snapshot.creation_title === "string" ? snapshot.creation_title : "") ||
    (typeof snapshot.content_title === "string" ? snapshot.content_title : "")
  );
}

function getTitle(job: PublishJob, creation?: CreationResponse | null) {
  return summarize(getRawTitle(job, creation), 80);
}

function getCreationType(creation?: CreationResponse | null, job?: PublishJob | null) {
  const snapshot = job ? getSnapshot(job) : {};
  const type =
    (typeof snapshot.content_type === "string" ? snapshot.content_type : "") ||
    creation?.content_type ||
    (creation?.source_app === "script_writer" ? "script" : "article");
  if (isScriptContentType(type)) return "脚本";
  if (type === "video") return "视频";
  if (type === "script") return "脚本";
  if (type === "image") return "图片";
  if (type === "topic") return "选题";
  return "图文";
}

function isScriptCreation(creation?: CreationResponse | null, job?: PublishJob | null) {
  const snapshot = job ? getSnapshot(job) : {};
  if (snapshot.content_type === "video") return false;
  return isScriptContentType(snapshot.content_type) || isScriptContentType(creation?.content_type) || creation?.source_app === "script_writer";
}

function getTags(creation?: CreationResponse | null) {
  if (Array.isArray(creation?.tags) && creation.tags.length > 0) return creation.tags.slice(0, 6);
  const structuredTags = creation?.structured_content?.tags;
  if (Array.isArray(structuredTags)) return structuredTags.map((item) => String(item)).slice(0, 6);
  return [];
}

function getCoverUrl(creation?: CreationResponse | null) {
  const structuredCover = creation?.structured_content?.cover_url || creation?.structured_content?.cover_image_url;
  if (typeof structuredCover === "string") return structuredCover;
  return creation?.cover_image_url || "";
}

function inferPlatform(job: PublishJob, creation?: CreationResponse | null, fallback?: string | null): PublishPlatform {
  const external = getExternalExecution(job);
  const values = [
    fallback,
    external?.platform,
    job.source_platform_id,
    creation?.metadata_json?.default_platform,
    creation?.metadata_json?.platform,
    creation?.structured_content?.default_platform,
    creation?.structured_content?.platform,
    ...(Array.isArray(creation?.tags) ? creation.tags : []),
  ]
    .map((value) => String(value || "").toLowerCase())
    .filter(Boolean);

  if (values.some((value) => value.includes("wechat_official") || value.includes("公众号"))) return "wechat_official_account";
  if (values.some((value) => value.includes("wechat_channels") || value.includes("视频号"))) return "wechat_channels";
  return "xiaohongshu";
}

function getPublishStatus(job: PublishJob, task?: PublishingExecutorJob | null) {
  const external = getExternalExecution(job);
  const platformStatus = task?.platform_status || external?.status;
  if (job.review_status === "failed") {
    return { label: "失败", description: "送审未完成，当前不会被视为审核通过或自动进入发布。" };
  }
  if (job.approval_status === "pending") {
    if (job.review_status === "queued") return { label: "等待送审", description: "审核任务已排队，正在等待发送。" };
    if (job.review_status === "sending") return { label: "正在送审", description: "审核任务正在发送，尚未形成审核结果。" };
    if (job.review_status === "delivered") return { label: "审核中", description: "内容已送达审核队列，正在等待结果。" };
  }
  if (["rejected", "denied"].includes(job.approval_status)) {
    return { label: "已驳回", description: "历史审核记录已驳回，仅供查看，不会开放草稿执行动作" };
  }
  if (["accepted", "approved"].includes(job.approval_status)) {
    return { label: "历史已审核", description: "该记录使用旧审核状态，仅供查看，不会自动迁移或重新执行" };
  }
  if (task?.task_status === "failed" || task?.failure_message) {
    return { label: "失败", description: task.failure_message || "草稿任务执行未完成，请检查账号登录状态后重试" };
  }
  if (task && !terminalTaskStatuses.has(task.task_status)) {
    return { label: "执行中", description: "草稿任务已提交，正在等待执行回执" };
  }
  if (platformStatus === "draft_saved") {
    return { label: "草稿成功", description: "草稿已生成，可跳转平台继续公开" };
  }
  if (platformStatus === "local_draft_saved") {
    return { label: "本地草稿已保存", description: "草稿保存在当前浏览器登录态，请在同一会话中打开并由人工继续处理" };
  }
  if (platformStatus === "user_confirmed_sent") {
    return { label: "用户已发送", description: "用户已发送（未由平台核验），可录入手工累计表现" };
  }
  if (platformStatus === "completed") {
    return { label: "执行完成", description: "历史执行已完成，可查看链接与成效" };
  }
  if (platformStatus === "manual_required") {
    return { label: "需人工处理", description: "系统未能自动完成，需要人工继续" };
  }
  if (platformStatus === "failed" || job.last_error || job.review_status === "failed" || job.dispatch_status === "failed") {
    return { label: "失败", description: "执行或通知链路失败，请查看证据与错误信息" };
  }
  if (platformStatus === "submitted" || platformStatus === "running") {
    return { label: "执行中", description: "历史执行任务已提交，正在等待执行回执" };
  }
  return { label: "待创建草稿", description: "审核通过，可配置平台账号后创建草稿" };
}

function isExecutionHistory(job: PublishJob, task?: PublishingExecutorJob | null) {
  if (task || job.last_error) return true;
  if (job.approval_status === "pending" || job.approval_status === "rejected") return true;
  if (["rejected", "denied", "accepted", "approved"].includes(job.approval_status)) return true;
  if (!["queued", "delivered"].includes(job.review_status)) return true;
  if (!["not_requested", "queued", "delivered"].includes(job.dispatch_status)) return true;
  const external = getExternalExecution(job);
  return Boolean(external?.status && executionHistoryStatuses.has(external.status));
}

function getExecutorDisabledReason(
  platform: PublishPlatform,
  mode: PublishMode,
  account: PlatformAccount | null,
  capabilities?: PublishingExecutorCapabilities | null,
) {
  if (!account) return "请先选择平台账号";
  if (!account.is_active) return "平台账号已停用";
  if (account.verification_status !== "verified" || !account.last_verified_at) return "请先在设置页重新验证平台账号";
    if (capabilities) {
    if (!capabilities.enabled) return "执行器未启用";
    if (!capabilities.supported_platforms?.includes(platform)) return "当前平台暂未接入执行器";
    if (!capabilities.supported_modes_by_platform?.[platform]?.includes(mode)) return `当前平台暂不支持${modeLabel[mode]}`;
    if (mode === "draft") {
      if (!capabilities.opencli_configured) return "平台草稿服务未就绪";
    }
  }
   return null;
}

function MetricValue({ label, value }: { label: string; value?: number | null }) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
      <div className="text-[11px] text-slate-400">{label}</div>
      <div className="mt-1 text-sm font-semibold tabular-nums text-slate-800">{value ?? "-"}</div>
    </div>
  );
}

function visiblePerformanceMetrics(performance: ContentPerformanceMetrics, entries: PlatformMetricsCatalogEntry[]) {
  return Object.entries(performance)
    .filter(([key, value]) => !["snapshot_at", "source", "recorded_at"].includes(key) && typeof value === "number")
    .map(([key, value]) => {
      if (key === "content_engagement_rate") {
        return { key, label: "内容互动率（%）", value: Number(value) * 100 };
      }
      const label = platformMetricLabel(key, entries);
      return label ? { key, label, value: Number(value) } : null;
    })
    .filter((item): item is { key: string; label: string; value: number } => Boolean(item));
}

function resolveCatalogEntry(
  job: PublishJob,
  creation: CreationResponse | null | undefined,
  entries: PlatformMetricsCatalogEntry[],
) {
  const refs = isRecord(job.remote_refs) ? job.remote_refs : {};
  const actual = isRecord(refs.actual_metrics) ? refs.actual_metrics : {};
  return resolveCatalogIdentity(entries, [
    actual.platform_key,
    getExternalExecution(job)?.platform,
    job.source_platform_id,
    creation?.metadata_json?.default_platform,
    creation?.metadata_json?.platform,
    creation?.structured_content?.default_platform,
    creation?.structured_content?.platform,
  ]);
}

function metricUnitLabel(field: PlatformMetricCatalogField) {
  if (field.unit === "percent") return "%";
  if (field.unit === "CNY") return "元";
  if (field.unit === "minutes") return "分钟";
  if (field.unit === "seconds") return "秒";
  return "";
}

export default function ContentPublishPage() {
  const searchParams = useSearchParams();
  const queryContentId = searchParams.get("content_id");
  const queryPublishingJobId = searchParams.get("publishing_job_id");
  const queryPlatform = searchParams.get("default_platform");
  const [tab, setTab] = useState<PublishTab>("available");
  const [search, setSearch] = useState("");
  const [platformFilter, setPlatformFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [jobPage, setJobPage] = useState(1);
  const [selectedFinishedVideoId, setSelectedFinishedVideoId] = useState("");
  const [selectedJob, setSelectedJob] = useState<PublishJob | null>(null);
  const [publishConfig, setPublishConfig] = useState<{
    platform: PublishPlatform;
    accountId: string;
    scheduledAt: string;
    mode: PublishMode;
  }>({ platform: "xiaohongshu", accountId: "", scheduledAt: "", mode: "draft" });
  const [scheduledError, setScheduledError] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [drawer, setDrawer] = useState<DrawerState>(null);
  const [working, setWorking] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [transientNotice, setTransientNotice] = useState<string | null>(null);
  const [executorTaskByJobId, setExecutorTaskByJobId] = useState<Record<string, PublishingExecutorJob>>({});
  const [metricsJob, setMetricsJob] = useState<PublishJob | null>(null);
  const [metricsDraft, setMetricsDraft] = useState({
    platform_key: "",
    content_type_key: "",
    snapshot_at: formatDatetimeLocal(),
    cost: "",
    revenue: "",
    conversions: "",
    source_reference: "",
    evidence_asset_id: "",
    values: {} as Record<string, string>,
    unavailable: {} as Record<string, boolean>,
  });

  const { data: me } = useSWR("auth-me", authApi.me);
  // Follow the Workspace selected in the sidebar switcher. Falling back to the
  // identity's own Workspace keeps first paint working before the store hydrates.
  const storeWorkspaceId = useGeneralStore((state) => state.currentWorkspace?.id ?? null);
  const workspaceId = storeWorkspaceId ?? me?.workspace_id ?? null;

  const { data: integrationStatus, error: integrationStatusError } = useSWR(
    workspaceId ? ["content-integration-status", workspaceId] : null,
    () => publishApi.getDamIntegrationStatus(workspaceId as string),
    { revalidateOnFocus: false },
  );

  const {
    data: finishedVideosPage,
    error: finishedVideosError,
    isLoading: finishedVideosLoading,
    mutate: mutateFinishedVideos,
  } = useSWR(
    workspaceId && integrationStatus?.mode === "real" && integrationStatus.finished_video_enabled
      ? ["publish-center-finished-videos", workspaceId]
      : null,
    () => publishApi.listFinishedVideos({
      workspace_id: workspaceId as string,
      page: 1,
      page_size: 20,
    }),
    { revalidateOnFocus: false },
  );
  const finishedVideos = useMemo(
    () => finishedVideosPage?.data ?? [],
    [finishedVideosPage?.data],
  );
  const selectedFinishedVideo = finishedVideos.find((video) => video.id === selectedFinishedVideoId) ?? null;
  const { data: selectedFinishedVideoScript, error: selectedFinishedVideoScriptError } = useSWR(
    workspaceId && selectedFinishedVideo ? ["publish-finished-video-script", workspaceId, selectedFinishedVideo.source_script_submission_id] : null,
    async () => {
      const page = await damService.getApprovedScripts(workspaceId as string);
      return page.data.find((script) => script.publishing_job_id === selectedFinishedVideo?.source_script_submission_id || script.id === selectedFinishedVideo?.source_script_submission_id) ?? null;
    },
    { revalidateOnFocus: false },
  );

  const {
    data: sourceMediaPage,
    error: sourceMediaError,
    isLoading: sourceMediaLoading,
    mutate: mutateSourceMedia,
  } = useSWR(
    workspaceId && integrationStatus?.mode === "real" && integrationStatus.media_reference_enabled
      ? ["publish-center-source-media", workspaceId]
      : null,
    () => assetsApi.listSourceMedia({ page: 1, page_size: 12 }),
    { revalidateOnFocus: false },
  );
  const sourceMedia = useMemo(() => sourceMediaPage?.data ?? [], [sourceMediaPage?.data]);

  const {
    data: jobsPage,
    error: jobsError,
    isLoading: jobsLoading,
    mutate: mutateJobs,
  } = useSWR(
    workspaceId ? ["publish-center-jobs", workspaceId, search.trim(), platformFilter, typeFilter, jobPage] : null,
    () =>
      publishApi.listJobs({
        workspace_id: workspaceId as string,
        q: search.trim() || null,
        platform: platformFilter || null,
        content_type: SERVER_CONTENT_TYPE[typeFilter] ?? null,
        page: jobPage,
        page_size: PUBLISH_PAGE_SIZE,
      }),
    {
      onSuccess: (page) => {
        const totalPages = Math.max(1, Math.ceil(page.total / page.page_size));
        if (jobPage > totalPages) setJobPage(totalPages);
      },
    },
  );

  const { data: creationsPage, error: creationsError } = useSWR(workspaceId ? ["publish-center-creations", workspaceId] : null, () =>
    creationsApi.list({ workspace_id: workspaceId, page: 1, page_size: 100 })
  );

  const {
    data: platformAccounts = [],
    error: accountsError,
    isLoading: accountsLoading,
    mutate: mutateAccounts,
  } = useSWR(workspaceId ? ["publish-center-platform-accounts", workspaceId] : null, () =>
    publishApi.listPlatformAccounts({ workspace_id: workspaceId as string, is_active: true })
  );

  const { data: capabilities, error: capabilitiesError } = useSWR(
    "publish-center-executor-capabilities",
    () => publishApi.getExecutorCapabilities(),
    { revalidateOnFocus: false }
  );

  const { data: metricsCatalog, error: metricsCatalogError } = useSWR(
    "publish-center-metrics-catalog",
    publishApi.getMetricsCatalog,
    { revalidateOnFocus: false },
  );

  const { data: evidenceAssetsPage, mutate: mutateEvidenceAssets } = useSWR(
    workspaceId ? ["publish-center-evidence-assets", workspaceId] : null,
    () => assetsApi.list({ scope_type: "workspace", scope_id: workspaceId, page: 1, page_size: 100 }),
    { revalidateOnFocus: false },
  );
  const evidenceAssets = useMemo(
    () => (evidenceAssetsPage?.items ?? []).filter((asset) => asset.asset_type === "image"),
    [evidenceAssetsPage?.items],
  );

  const jobs = useMemo(() => jobsPage?.items ?? [], [jobsPage?.items]);
  const creations = useMemo(() => creationsPage?.items ?? [], [creationsPage?.items]);
  const creationById = useMemo(() => new Map(creations.map((creation) => [creation.id, creation])), [creations]);

  const activeAccounts = useMemo(
    () => platformAccounts.filter(
      (account) => account.is_active && account.verification_status === "verified" && Boolean(account.last_verified_at),
    ),
    [platformAccounts],
  );
  const selectedMetricsCatalogEntry = useMemo(
    () => (metricsCatalog?.entries ?? []).find((entry) => entry.canonical_platform === metricsDraft.platform_key) ?? null,
    [metricsCatalog?.entries, metricsDraft.platform_key],
  );
  const selectedMetricFields = selectedMetricsCatalogEntry?.metrics_by_content_type[metricsDraft.content_type_key] ?? [];

  const filteredJobs = useMemo(() => {
    // Platform, type and `q` are applied by the server (see the jobs SWR key),
    // so `jobsPage.total` describes exactly the population rendered here. The
    // available/history split below is a client-side partition of that
    // population, which is why the two tab counts add up to the pager total.
    return jobs;
  }, [jobs]);

  const availableJobs = filteredJobs.filter(
    (job) => job.approval_status === "confirmed" && !isExecutionHistory(job, executorTaskByJobId[job.id]),
  );
  const historyJobs = filteredJobs.filter((job) => isExecutionHistory(job, executorTaskByJobId[job.id]));

  const activeExecutorTaskIdsKey = useMemo(() => {
    const taskIds = new Set<string>();
    for (const job of jobs) {
      const tracked = executorTaskByJobId[job.id];
      if (tracked && terminalTaskStatuses.has(tracked.task_status)) continue;
      const external = getExternalExecution(job);
      if (external?.task_run_id && (external.status === "submitted" || external.status === "running")) {
        taskIds.add(external.task_run_id);
      }
    }
    for (const task of Object.values(executorTaskByJobId)) {
      if (!terminalTaskStatuses.has(task.task_status)) taskIds.add(task.task_run_id);
    }
    return Array.from(taskIds).sort().join(",");
  }, [executorTaskByJobId, jobs]);

  useEffect(() => {
    if (!activeExecutorTaskIdsKey) return;
    let cancelled = false;
    let timer: number | undefined;
    const taskIds = activeExecutorTaskIdsKey.split(",").filter(Boolean);

    const poll = async () => {
      const latestTasks = await Promise.allSettled(taskIds.map((taskRunId) => publishApi.getExecutorJob(taskRunId)));
      if (cancelled) return;
      const completedTasks = latestTasks
        .filter((result): result is PromiseFulfilledResult<PublishingExecutorJob> => result.status === "fulfilled")
        .map((result) => result.value);
      const reachedTerminalState = completedTasks.some((task) => terminalTaskStatuses.has(task.task_status));
      setExecutorTaskByJobId((current) => {
        const next = { ...current };
        for (const task of completedTasks) {
          next[task.publishing_job_id] = task;
        }
        return next;
      });
      if (reachedTerminalState) await mutateJobs();
      if (!cancelled) timer = window.setTimeout(poll, 2000);
    };

    timer = window.setTimeout(poll, 2000);
    return () => {
      cancelled = true;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [activeExecutorTaskIdsKey, mutateJobs]);

  useEffect(() => {
    if (!drawer) return;
    const latest = jobs.find((job) => job.id === drawer.job.id);
    if (!latest || latest === drawer.job) return;
    const timer = window.setTimeout(() => setDrawer((current) => current ? { ...current, job: latest } : current), 0);
    return () => window.clearTimeout(timer);
  }, [drawer, jobs]);

  const selectedCreation = selectedJob ? creationById.get(selectedJob.creation_id) : null;
  const selectedAccount = activeAccounts.find((account) => account.id === publishConfig.accountId) ?? null;
  const accountOptions = activeAccounts.filter((account) => account.platform === publishConfig.platform);
  const executorDisabledReason = getExecutorDisabledReason(publishConfig.platform, publishConfig.mode, selectedAccount, capabilities);

  // 平台账号详情由单对象读取驱动：`accountOptions` 是列表过滤结果，不能充当详情。
  const [accountDetail, setAccountDetail] = useState<PlatformAccount | null>(null);
  const [accountDetailLoading, setAccountDetailLoading] = useState(false);
  const [accountDetailError, setAccountDetailError] = useState<string | null>(null);
  const accountId = publishConfig.accountId;

  const loadAccountDetail = useCallback(async () => {
    if (!accountId) {
      setAccountDetail(null);
      setAccountDetailError(null);
      return;
    }
    setAccountDetailLoading(true);
    setAccountDetailError(null);
    try {
      setAccountDetail(await publishApi.getPlatformAccount(accountId));
    } catch (loadError) {
      setAccountDetail(null);
      setAccountDetailError(getApiErrorMessage(loadError, "该平台账号的详情暂不可读，请重试。"));
    } finally {
      setAccountDetailLoading(false);
    }
  }, [accountId]);

  useEffect(() => {
    void loadAccountDetail();
  }, [loadAccountDetail]);

  // 单对象读取是权威值；仅在 id 对得上时才把它当作该账号的详情。
  const readAccount = accountDetail && accountDetail.id === accountId ? accountDetail : null;

  const selectedIsScript = isScriptCreation(selectedCreation, selectedJob);
  const canSubmitExecutor = Boolean(
    selectedJob &&
      publishConfig.accountId &&
      !selectedIsScript &&
      !scheduledError &&
      !executorDisabledReason &&
      !working
  );

  const openConfig = useCallback((job: PublishJob) => {
    const creation = creationById.get(job.creation_id);
    const platform = inferPlatform(job, creation, queryPlatform);
    const account = activeAccounts.find((item) => item.platform === platform);
    setSelectedJob(job);
    setPublishConfig({
      platform,
      accountId: account?.id ?? "",
      scheduledAt: "",
      mode: "draft",
    });
    setScheduledError(null);
    setConfirmOpen(false);
    setError(null);
    setMessage(null);
  }, [activeAccounts, creationById, queryPlatform]);

  useEffect(() => {
    if ((!queryContentId && !queryPublishingJobId) || jobsLoading || availableJobs.length === 0 || selectedJob) return;
    const match = availableJobs.find((job) => queryPublishingJobId ? job.id === queryPublishingJobId : job.creation_id === queryContentId);
    if (!match) return;
    const timer = window.setTimeout(() => openConfig(match), 0);
    return () => window.clearTimeout(timer);
  }, [availableJobs, jobsLoading, openConfig, queryContentId, queryPublishingJobId, selectedJob]);

  useEffect(() => {
    if (!accountsError && !capabilitiesError) return;
    const text = accountsError ? "平台账号暂时读取失败，请稍后重试。" : "平台能力暂时读取失败，请稍后重试。";
    const showTimer = window.setTimeout(() => setTransientNotice(text), 0);
    const hideTimer = window.setTimeout(() => setTransientNotice(null), 5000);
    return () => {
      window.clearTimeout(showTimer);
      window.clearTimeout(hideTimer);
    };
  }, [accountsError, capabilitiesError]);

  const refreshAll = async () => {
    await Promise.allSettled([
      mutateJobs(),
      mutateAccounts(),
      mutateFinishedVideos(),
      mutateSourceMedia(),
      mutateEvidenceAssets(),
    ]);
  };

  const createFinishedVideoJob = async () => {
    if (!workspaceId || !selectedFinishedVideoId) return;
    const selected = finishedVideos.find((video) => video.id === selectedFinishedVideoId);
    if (!selected || selected.review_status !== "approved" || selected.availability !== "available") {
      setError("请选择一条审核通过且当前可用的成片。");
      return;
    }
    setWorking("create-finished-video-job");
    setError(null);
    setMessage(null);
    try {
      await publishApi.createJobFromFinishedVideo(selected.id, workspaceId);
      setSelectedFinishedVideoId("");
      setMessage("成片已加入可发布内容，原脚本审核记录保持不变。");
      await Promise.all([mutateJobs(), mutateFinishedVideos()]);
    } catch (err) {
      setError(getApiErrorMessage(err, "成片加入发布中心失败"));
    } finally {
      setWorking(null);
    }
  };

  const referenceSourceMedia = async (mediaId: string) => {
    setWorking(`reference-media:${mediaId}`);
    setError(null);
    setMessage(null);
    try {
      await assetsApi.referenceMedia(mediaId);
      setMessage("素材引用已加入现有素材库；标签后续编辑不会被来源刷新覆盖。");
      await Promise.all([mutateEvidenceAssets(), mutateSourceMedia()]);
    } catch (err) {
      setError(getApiErrorMessage(err, "素材引用失败"));
    } finally {
      setWorking(null);
    }
  };

  const changePlatform = (platform: PublishPlatform) => {
    const account = activeAccounts.find((item) => item.platform === platform);
    setPublishConfig((current) => ({
      ...current,
      platform,
      accountId: account?.id ?? "",
      mode: "draft",
    }));
  };

  const confirmSubmitExecutor = async () => {
    if (!selectedJob || !canSubmitExecutor) return;
    const nextScheduledError = validateScheduledAt(publishConfig.scheduledAt);
    if (nextScheduledError) {
      setScheduledError(nextScheduledError);
      return;
    }
    setWorking(`execute:${selectedJob.id}`);
    setError(null);
    setMessage(null);
    try {
      const createdTask = await publishApi.submitExecutorJob({
        publishing_job_id: selectedJob.id,
        platform_account_id: publishConfig.accountId,
        mode: "draft",
        scheduled_at: publishConfig.scheduledAt ? new Date(publishConfig.scheduledAt).toISOString() : null,
      });
      setExecutorTaskByJobId((current) => ({ ...current, [createdTask.publishing_job_id]: createdTask }));
      setMessage("草稿任务已提交，可在发布历史查看实时状态");
      setConfirmOpen(false);
      setSelectedJob(null);
      await mutateJobs();
    } catch (err) {
      setError(getApiErrorMessage(err, "发布任务提交失败"));
    } finally {
      setWorking(null);
    }
  };

  const returnContent = async (target: "asset_library" | "knowledge") => {
    if (!selectedJob || !workspaceId) return;
    setWorking(`return:${target}`);
    setError(null);
    try {
      await publishApi.returnContent(selectedJob.id, target);
      setMessage(target === "knowledge" ? "已写入知识库，并同步到素材中台" : "已发送到素材中台");
    } catch (err) {
      setError(getApiErrorMessage(err, "回投失败"));
    } finally {
      setWorking(null);
    }
  };

  const openLocalDraft = async (job: PublishJob) => {
    const task = executorTaskByJobId[job.id];
    const accountId = task?.platform_account_id;
    if (!accountId) {
      setError("当前任务未返回关联平台账号，无法安全打开本地草稿会话。");
      return;
    }
    setWorking(`handoff:${job.id}`);
    setError(null);
    try {
      const handoff = await publishApi.loginPlatformAccount(accountId);
      if (!handoff.handoff_url) throw new Error("当前账号没有可用的一次性浏览器会话链接");
      window.open(handoff.handoff_url, "_blank", "noopener,noreferrer");
      setMessage("已打开当前登录态的本地草稿会话，请人工进入草稿箱；系统不会执行发布。");
    } catch (err) {
      setError(getApiErrorMessage(err, "打开本地草稿会话失败"));
    } finally {
      setWorking(null);
    }
  };

  const openEvidenceDrawer = async (job: PublishJob) => {
    setDrawer({ type: "evidence", job });
    const taskRunId = getExternalExecution(job)?.task_run_id;
    if (!taskRunId) return;
    try {
      const task = await publishApi.getExecutorJob(taskRunId);
      setExecutorTaskByJobId((current) => ({ ...current, [task.publishing_job_id]: task }));
    } catch (err) {
      setError(getApiErrorMessage(err, "最新草稿任务状态读取失败"));
    }
  };

  const confirmUserSent = async (job: PublishJob) => {
    if (!window.confirm("请确认你已在平台侧完成人工发送。Content 不会核验平台是否实际发送，也不会执行发布操作。")) return;
    setWorking(`confirm-sent:${job.id}`);
    setError(null);
    setMessage(null);
    try {
      await publishApi.confirmJobSent(job.id);
      setMessage("已记录：用户已发送（未由平台核验）");
      await mutateJobs();
    } catch (err) {
      setError(getApiErrorMessage(err, "确认状态保存失败"));
    } finally {
      setWorking(null);
    }
  };

  const openMetricsDialog = (job: PublishJob) => {
    const creation = creationById.get(job.creation_id);
    const entry = resolveCatalogEntry(job, creation, metricsCatalog?.entries ?? []);
    if (!entry) {
      setError("当前内容的平台尚未出现在指标目录中，请刷新后重试。");
      return;
    }
    const refs = isRecord(job.remote_refs) ? job.remote_refs : {};
    const metrics = isRecord(refs.actual_metrics) ? refs.actual_metrics : {};
    const manualSnapshot = isRecord(metrics.manual_snapshot) ? metrics.manual_snapshot : {};
    const performance = isRecord(metrics.content_performance) ? metrics.content_performance : {};
    const unavailableFields = isRecord(manualSnapshot.unavailable_fields) ? manualSnapshot.unavailable_fields : {};
    const contentType = typeof metrics.content_type_key === "string" ? metrics.content_type_key : entry.default_content_type;
    const fields = entry.metrics_by_content_type[contentType] ?? [];
    setMetricsJob(job);
    setMetricsDraft({
      platform_key: entry.canonical_platform,
      content_type_key: contentType,
      snapshot_at: formatDatetimeLocal((manualSnapshot.snapshot_at as string | undefined) || (metrics.published_at as string | undefined) || new Date().toISOString()),
      cost: metrics.cost === undefined || metrics.cost === null ? "" : String(metrics.cost),
      revenue: metrics.revenue === undefined || metrics.revenue === null ? "" : String(metrics.revenue),
      conversions: metrics.conversions === undefined || metrics.conversions === null ? "" : String(metrics.conversions),
      source_reference: typeof manualSnapshot.source_reference === "string" ? manualSnapshot.source_reference : "",
      evidence_asset_id: "",
      values: Object.fromEntries(fields.map((field) => [
        field.key,
        performance[field.key] === undefined || performance[field.key] === null ? "" : String(performance[field.key]),
      ])),
      unavailable: Object.fromEntries(fields.map((field) => [field.key, typeof unavailableFields[field.key] === "string"])),
    });
    setError(null);
    setMessage(null);
  };

  const saveMetrics = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!metricsJob) return;
    const entry = (metricsCatalog?.entries ?? []).find((item) => item.canonical_platform === metricsDraft.platform_key);
    const fields = entry?.metrics_by_content_type[metricsDraft.content_type_key] ?? [];
    if (!entry || fields.length === 0) {
      setError(entry?.unsupported_reason || "当前平台/内容类型没有可录入的单条内容指标。");
      return;
    }
    const contentPerformance: Record<string, number> = {};
    const unavailableFields: Record<string, string> = {};
    for (const field of fields) {
      if (field.requiredness === "provisional") continue;
      const raw = metricsDraft.values[field.key]?.trim() ?? "";
      if (metricsDraft.unavailable[field.key]) {
        unavailableFields[field.key] = "平台未提供";
        continue;
      }
      if (!raw) {
        if (field.requiredness === "required_when_visible") {
          setError(`请填写“${metricFieldLabel(field)}”或选择“平台未提供”。`);
          return;
        }
        continue;
      }
      const value = Number(raw);
      if (!Number.isFinite(value) || value < 0 || (field.value_type === "count" && !Number.isInteger(value))) {
        setError(`“${metricFieldLabel(field)}”需要填写有效的非负${field.value_type === "count" ? "整数" : "数值"}。`);
        return;
      }
      contentPerformance[field.key] = value;
    }
    if (Object.keys(contentPerformance).length === 0) {
      setError("请至少填写一项平台实际显示的内容表现数据。");
      return;
    }
    const cost = metricsDraft.cost.trim() ? Number(metricsDraft.cost) : null;
    const revenue = metricsDraft.revenue.trim() ? Number(metricsDraft.revenue) : null;
    const conversions = metricsDraft.conversions.trim() ? Number(metricsDraft.conversions) : null;
    if (cost !== null && (!Number.isFinite(cost) || cost < 0)) {
      setError("成本只能留空或填写非负数。");
      return;
    }
    if (cost !== null && cost > 0 &&
      (revenue === null || !Number.isFinite(revenue) || revenue < 0) &&
      (conversions === null || !Number.isFinite(conversions) || conversions < 0)
    ) {
      setError("正成本样本如需计算 ROI，请至少填写成交金额或成交数。");
      return;
    }
    const snapshotAt = new Date(metricsDraft.snapshot_at);
    if (Number.isNaN(snapshotAt.getTime())) {
      setError("请选择有效的累计截止时间。");
      return;
    }
    const sourceReferenceError = manualSourceReferenceError(metricsDraft.source_reference);
    if (sourceReferenceError) {
      setError(sourceReferenceError);
      return;
    }
    setWorking(`job:${metricsJob.id}:metrics`);
    setError(null);
    setMessage(null);
    try {
      await publishApi.updateJobMetrics(metricsJob.id, {
        platform_key: metricsDraft.platform_key,
        content_type_key: metricsDraft.content_type_key,
        snapshot_at: snapshotAt.toISOString(),
        source: "manual",
        content_performance: contentPerformance,
        unavailable_fields: unavailableFields,
        source_reference: normalizeSourceReference(metricsDraft.source_reference) || null,
        evidence_asset_id: metricsDraft.evidence_asset_id || null,
        cost,
        revenue,
        conversions: conversions === null ? null : Math.round(conversions),
        currency: "CNY",
        timezone: "Asia/Shanghai",
        exchange_rate_to_cny: 1,
        attribution_window_days: 14,
      });
      setMessage(cost !== null && cost > 0 && (revenue !== null || conversions !== null)
        ? "手工累计表现已保存；该样本具备 ROI 计算条件。"
        : "手工累计表现已保存；零/空成本样本不会计算 ROI。"
      );
      setMetricsJob(null);
      await mutateJobs();
    } catch (err) {
      setError(getApiErrorMessage(err, "回流数据保存失败"));
    } finally {
      setWorking(null);
    }
  };

  const renderJobCard = (job: PublishJob, mode: "available" | "history") => {
    const creation = creationById.get(job.creation_id);
    const status = getPublishStatus(job, executorTaskByJobId[job.id]);
    const platform = inferPlatform(job, creation);
    const external = getExternalExecution(job);
    const reviewRef = getDamReview(job);
    const isScript = isScriptCreation(creation, job);
    const displayStatus =
      mode === "available" && isScript
        ? { label: "审核通过", description: "脚本已完成审核，本页仅保留审核与查看。" }
        : status;
    const contentPerformance = getContentPerformance(job);
    const statusClass = statusTone[displayStatus.label] ?? statusTone["待发送"];
    const tags = getTags(creation);
    const canConfirmSent = external?.status === "draft_saved" || external?.status === "local_draft_saved";
    const canRecordMetrics = external?.status === "user_confirmed_sent" || external?.status === "completed";

    return (
      <article key={job.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600">{contentPlatformLabel(platform)}</span>
              <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600">{getCreationType(creation, job)}</span>
              <span className={`rounded border px-2 py-0.5 text-[11px] font-semibold ${statusClass}`}>{displayStatus.label}</span>
              {reviewRef && (
                <span className="rounded border border-violet-100 bg-violet-50 px-2 py-0.5 text-[11px] font-medium text-violet-700">
                  {getReviewStatusLabel(reviewRef.status)}
                </span>
              )}
            </div>
            <h2 className="mt-2 line-clamp-2 text-base font-semibold leading-snug text-slate-900" title={getRawTitle(job, creation) || undefined}>{getTitle(job, creation)}</h2>
            <p className="mt-1 line-clamp-2 text-sm leading-6 text-slate-500" title={getContentText(creation, job) || undefined}>{summarize(getContentText(creation, job), 110)}</p>
            <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-slate-400">
              <span>最近更新：{formatDate(job.updated_at)}</span>
              <span>商品来源：{creation?.offer_id ? "已绑定商品" : "未绑定商品"}</span>
              {tags.length > 0 && <span>标签：{tags.join(" / ")}</span>}
            </div>
            <p className="mt-2 text-xs leading-5 text-slate-500">{displayStatus.description}</p>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2 lg:justify-end">
            {mode === "available" ? (
              isScript ? (
                <span className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-500">仅审核与查看</span>
              ) : (
                <button
                  type="button"
                  onClick={() => openConfig(job)}
                  disabled={activeAccounts.length === 0}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40"
                >
                  <Send className="h-4 w-4" />
                   配置草稿
                </button>
              )
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => void openEvidenceDrawer(job)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
                >
                  <FileText className="h-4 w-4" />
                  证据
                </button>
                {contentPerformance ? (
                  <button
                    type="button"
                    onClick={() => setDrawer({ type: "performance", job })}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
                  >
                    <BarChart3 className="h-4 w-4" />
                    内容表现
                  </button>
                ) : null}
                {canConfirmSent && (
                  <button
                    type="button"
                    onClick={() => void confirmUserSent(job)}
                    disabled={working === `confirm-sent:${job.id}`}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm font-medium text-emerald-700 transition-colors hover:bg-emerald-100 disabled:opacity-40"
                  >
                    {working === `confirm-sent:${job.id}` ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                    确认已发送
                  </button>
                )}
                {status.label === "本地草稿已保存" && (
                  <button
                    type="button"
                    onClick={() => openLocalDraft(job)}
                    disabled={working === `handoff:${job.id}`}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 px-3 py-2 text-sm font-medium text-indigo-600 hover:bg-indigo-50 disabled:opacity-40"
                  >
                    {working === `handoff:${job.id}` ? <Loader2 className="h-4 w-4 animate-spin" /> : <Settings className="h-4 w-4" />}
                    打开本地草稿
                  </button>
                )}
                {canRecordMetrics && (
                  <button
                    type="button"
                    onClick={() => openMetricsDialog(job)}
                    disabled={!metricsCatalog || Boolean(metricsCatalogError)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50 disabled:opacity-40"
                  >
                    <BarChart3 className="h-4 w-4" />
                    手工累计表现
                  </button>
                )}
              </>
            )}
          </div>
        </div>
      </article>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-slate-200 pb-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center gap-3">
          <Link href="/content" className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600" aria-label="返回内容工坊">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">发布中心</h1>
            <p className="mt-1 text-sm leading-6 text-slate-500">
              管理审批通过后的可发布内容、发布历史、证据和内容表现。平台账号与审批/通知渠道请在设置页维护。
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/settings"
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
          >
            <Settings className="h-4 w-4" />
            设置
          </Link>
          <button
            type="button"
            onClick={refreshAll}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            刷新
          </button>
        </div>
      </div>

      {message && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4" />
          {message}
        </div>
      )}
      {transientNotice && <div className="rounded-lg border border-amber-100 bg-amber-50 px-3 py-2 text-sm text-amber-700">{transientNotice}</div>}
      {error && <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{error}</div>}
      {metricsCatalogError && <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">指标目录暂时不可用，请稍后刷新后再录入表现。</div>}
      {jobsError && <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{getApiErrorMessage(jobsError, "发布任务读取失败")}</div>}
      {creationsError && <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{getApiErrorMessage(creationsError, "创作内容读取失败")}</div>}
      {integrationStatusError && (
        <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">
          跨域能力状态读取失败；当前不会创建成片发布任务。
        </div>
      )}

      {integrationStatus?.mode === "real" && (
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
            <div>
              <div className="flex items-center gap-2">
                <Film className="h-5 w-5 text-blue-600" />
                <h2 className="font-semibold text-slate-900">已审核成片</h2>
              </div>
              <p className="mt-1 text-sm text-slate-500">
                选择一条审核通过且当前可用的成片加入发布中心；原脚本记录不会改变，也不会再次送审。
              </p>
            </div>
            <Button
              type="button"
              onClick={createFinishedVideoJob}
              disabled={!integrationStatus.ready || !integrationStatus.finished_video_enabled || !selectedFinishedVideoId || Boolean(working)}
              className="h-auto bg-blue-600 px-4 py-2 font-semibold text-white hover:bg-blue-700"
            >
              {working === "create-finished-video-job" ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
              加入可发布内容
            </Button>
          </div>

          {!integrationStatus.ready ? (
            <div className="mt-4 rounded-lg border border-amber-100 bg-amber-50 px-3 py-2 text-sm text-amber-800">
              跨域身份或运行前置尚未就绪，成片选择已停止，不会自动切换为兼容成功。
            </div>
          ) : !integrationStatus.finished_video_enabled ? (
            <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-600">
              成片回流能力未开启；当前仅保留发布中心本地账本，外部成片就绪后再开放此控件。
            </div>
          ) : finishedVideosError ? (
            <div className="mt-4 rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">
              成片列表读取失败，请稍后重试；当前不会创建发布任务。
            </div>
          ) : finishedVideosLoading ? (
            <div className="mt-4 rounded-lg border border-slate-100 bg-slate-50 px-3 py-4 text-sm text-slate-500">
              <Loader2 className="mr-2 inline h-4 w-4 animate-spin" />
              正在读取已审核成片...
            </div>
          ) : finishedVideos.length === 0 ? (
            <div className="mt-4 rounded-lg border border-dashed border-slate-200 px-3 py-6 text-center text-sm text-slate-400">
              暂无审核通过且可用的成片。
            </div>
          ) : (
            <div className="mt-4 grid gap-2 md:grid-cols-2">
              {finishedVideos.map((video) => {
                const selected = selectedFinishedVideoId === video.id;
                const selectable = video.review_status === "approved" && video.availability === "available";
                return (
                  <button
                    key={video.id}
                    type="button"
                    onClick={() => selectable && setSelectedFinishedVideoId(video.id)}
                    disabled={!selectable}
                    className={`rounded-lg border p-3 text-left transition-all outline-none focus-visible:border-blue-500 focus-visible:ring-2 focus-visible:ring-blue-500/30 active:translate-y-px ${
                      selected ? "border-blue-400 bg-blue-50" : "border-slate-200 hover:border-blue-200"
                    } disabled:cursor-not-allowed disabled:bg-slate-50 disabled:opacity-60`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-semibold text-slate-900" title={video.title}>{video.title}</div>
                        <div className="mt-1 text-xs text-slate-500">
                              已审核于 {formatDate(video.reviewed_at)}
                        </div>
                      </div>
                      <span className={`mt-0.5 h-4 w-4 shrink-0 rounded-full border-4 ${
                        selected ? "border-blue-600 bg-white" : "border-slate-300 bg-white"
                      }`} />
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          {selectedFinishedVideo && (
            <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="truncate text-sm font-semibold text-slate-900">{selectedFinishedVideo.original_filename || selectedFinishedVideo.title}</h3>
                  <p className="mt-1 text-xs text-slate-500">脚本：{selectedFinishedVideoScript?.title || "未读取到关联脚本"}</p>
                </div>
                <button
                  type="button"
                  className="shrink-0 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700"
                  onClick={() => void navigator.clipboard.writeText(selectedFinishedVideoScript?.content || "").then(() => setMessage("脚本正文已复制。")).catch((error) => setError(getApiErrorMessage(error, "脚本正文复制失败。")))}
                  disabled={!selectedFinishedVideoScript?.content}
                >
                  复制正文
                </button>
              </div>
              {selectedFinishedVideoScriptError ? (
                <p className="mt-3 text-sm text-red-600">{getApiErrorMessage(selectedFinishedVideoScriptError, "关联脚本读取失败。")}</p>
              ) : (
                <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-700">{selectedFinishedVideoScript?.content || "关联脚本暂无正文。"}</p>
              )}
            </div>
          )}

          {integrationStatus.ready && integrationStatus.media_reference_enabled ? (
            <div className="mt-5 border-t border-slate-100 pt-4">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">可引用素材</h3>
                <p className="mt-1 text-xs text-slate-500">
                  引用只保存来源版本与标签快照，不复制文件；后续可继续在现有素材组件中编辑本地标签。
                </p>
              </div>
              {sourceMediaError ? (
                <div className="mt-3 rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">
                  素材来源读取失败，当前不会创建引用。
                </div>
              ) : sourceMediaLoading ? (
                <div className="mt-3 text-sm text-slate-500">
                  <Loader2 className="mr-2 inline h-4 w-4 animate-spin" />
                  正在读取可用素材...
                </div>
              ) : sourceMedia.length === 0 ? (
                <div className="mt-3 rounded-lg border border-dashed border-slate-200 px-3 py-5 text-center text-sm text-slate-400">
                  暂无当前可用的来源素材。
                </div>
              ) : (
                <div className="mt-3 grid gap-2 md:grid-cols-2 xl:grid-cols-3">
                  {sourceMedia.map((media) => {
                    const existing = (evidenceAssetsPage?.items ?? []).find(
                      (asset) => asset.source_domain === "dam" && asset.source_resource_id === media.id,
                    );
                    const sourceTags = [
                      ...media.tags.map((tag) => tag.value),
                      ...media.custom_tags,
                    ].filter(Boolean).slice(0, 3);
                    return (
                      <article key={media.id} className="bg-white rounded-xl border border-slate-200 shadow-sm p-3">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="truncate text-sm font-semibold text-slate-900" title={media.title}>{media.title}</div>
                            <div className="mt-1 text-xs text-slate-500">
                              {media.file_type === "image" ? "图片" : media.file_type === "video" ? "视频" : "文档"}
                            </div>
                          </div>
                          <span className="rounded-full bg-emerald-50 px-2 py-1 text-[11px] font-medium text-emerald-700">可用</span>
                        </div>
                        <div className="mt-2 flex min-h-5 flex-wrap gap-1">
                          {sourceTags.length > 0 ? sourceTags.map((tag) => (
                            <span key={tag} className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">{tag}</span>
                          )) : <span className="text-[11px] text-slate-400">暂无来源标签</span>}
                        </div>
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => referenceSourceMedia(media.id)}
                          disabled={Boolean(existing) || Boolean(working)}
                          className="mt-3 h-auto w-full px-3 py-2 text-xs font-semibold text-slate-700"
                        >
                          {working === `reference-media:${media.id}` ? "正在引用..." : existing ? "已在素材库" : "引用到素材库"}
                        </Button>
                      </article>
                    );
                  })}
                </div>
              )}
            </div>
          ) : integrationStatus.ready ? (
            <div className="mt-5 border-t border-slate-100 pt-4">
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-600">
                来源素材引用能力未开启；本地素材库仍可正常浏览、编辑和删除。
              </div>
            </div>
          ) : null}
        </section>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
          <div className="grid w-full gap-1 rounded-lg bg-slate-100 p-1 sm:w-fit sm:grid-cols-2">
            <button
              type="button"
              onClick={() => {
                setTab("available");
                setJobPage(1);
              }}
              className={`rounded-md px-4 py-2 text-sm font-semibold transition-colors ${tab === "available" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"}`}
            >
              可发布内容
            </button>
            <button
              type="button"
              onClick={() => {
                setTab("history");
                setJobPage(1);
              }}
              className={`rounded-md px-4 py-2 text-sm font-semibold transition-colors ${tab === "history" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"}`}
            >
              发布历史
            </button>
          </div>
          <div className="grid gap-2 md:grid-cols-[minmax(0,1fr)_10rem_10rem]">
            <input
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setJobPage(1);
              }}
              placeholder="搜索标题或正文"
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-blue-500"
            />
            <select
              value={platformFilter}
              onChange={(event) => {
                setPlatformFilter(event.target.value);
                setJobPage(1);
              }}
              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
            >
              <option value="">全部平台</option>
              <option value="xiaohongshu">小红书</option>
              <option value="wechat_official_account">公众号</option>
              <option value="wechat_channels">视频号</option>
            </select>
            <select
              value={typeFilter}
              onChange={(event) => {
                setTypeFilter(event.target.value);
                setJobPage(1);
              }}
              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
            >
              <option value="">全部类型</option>
              <option value="图文">图文</option>
              <option value="脚本">脚本</option>
              <option value="视频">视频</option>
              <option value="图片">图片</option>
              <option value="选题">选题</option>
            </select>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-500">
          <span>可发布 {availableJobs.length} 条</span>
          <span>历史 {historyJobs.length} 条</span>
          <span>平台账号 {activeAccounts.length} 个</span>
          {capabilities && <span>默认发送方式：{modeLabel[capabilities.default_mode]}</span>}
        </div>
      </section>

      {accountsLoading && (
        <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-700">
          <Loader2 className="mr-2 inline h-4 w-4 animate-spin" />
          正在读取平台账号...
        </div>
      )}

      {tab === "available" && activeAccounts.length === 0 && (
        <div className="rounded-xl border border-amber-100 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-800">
          当前没有可用平台账号。请前往设置页维护平台账号后再发布。
          <Link href="/settings" className="ml-2 font-semibold text-amber-900 underline underline-offset-2">打开设置</Link>
        </div>
      )}

      <section className="space-y-3">
        {jobsLoading ? (
          <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-400">
            <Loader2 className="mr-2 inline h-4 w-4 animate-spin" />
            正在读取发布中心数据...
          </div>
        ) : tab === "available" ? (
          availableJobs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-200 bg-white p-12 text-center text-sm text-slate-400">
              暂无可发布内容。内容审批通过后会出现在这里。
            </div>
          ) : (
            availableJobs.map((job) => renderJobCard(job, "available"))
          )
        ) : historyJobs.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-white p-12 text-center text-sm text-slate-400">
            暂无发布历史。
          </div>
        ) : (
          historyJobs.map((job) => renderJobCard(job, "history"))
        )}
      </section>
      <Pager
        className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm"
        page={jobPage}
        total={jobsPage?.total ?? 0}
        pageSize={jobsPage?.page_size ?? PUBLISH_PAGE_SIZE}
        onPage={setJobPage}
      />

      {selectedJob && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/35 px-4 py-6">
          <div className="max-h-[92vh] w-full max-w-4xl overflow-hidden rounded-xl border border-slate-200 bg-white shadow-md">
            <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">配置草稿</h2>
                <p className="mt-1 text-sm text-slate-500">只配置平台、账号和定时；发布方式固定为创建草稿，审核产物保持只读。</p>
              </div>
              <button type="button" onClick={() => setSelectedJob(null)} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600" aria-label="关闭配置草稿">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="max-h-[calc(92vh-76px)] overflow-y-auto p-5">
              <div className="grid gap-3 lg:grid-cols-4">
                <label className="block space-y-1.5">
                  <span className="text-xs font-semibold text-slate-600">平台</span>
                  <select
                    value={publishConfig.platform}
                    onChange={(event) => changePlatform(event.target.value as PublishPlatform)}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
                  >
                    {(capabilities?.supported_platforms?.length ? capabilities.supported_platforms : ["xiaohongshu", "wechat_official_account"] as PublishPlatform[]).map((platform) => (
                      <option key={platform} value={platform}>{contentPlatformLabel(platform)}</option>
                    ))}
                  </select>
                </label>
                <label className="block space-y-1.5">
                  <span className="text-xs font-semibold text-slate-600">账号</span>
                  <select
                    value={publishConfig.accountId}
                    onChange={(event) => setPublishConfig((current) => ({ ...current, accountId: event.target.value }))}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
                  >
                    <option value="" disabled hidden>选择平台账号</option>
                    {accountOptions.map((account) => (
                      <option key={account.id} value={account.id}>
                        {account.account_name}{account.last_verified_at ? "" : "（未验证）"}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block space-y-1.5">
                  <span className="text-xs font-semibold text-slate-600">定时</span>
                  <input
                    type="datetime-local"
                    value={publishConfig.scheduledAt}
                    onChange={(event) => {
                      const nextValue = event.target.value;
                      setPublishConfig((current) => ({ ...current, scheduledAt: nextValue }));
                      setScheduledError(validateScheduledAt(nextValue));
                    }}
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-blue-500"
                  />
                </label>
                <div className="space-y-1.5">
                  <span className="text-xs font-semibold text-slate-600">发送方式</span>
                  <div className="rounded-lg bg-slate-100 px-3 py-2 text-sm font-semibold text-blue-700">创建草稿</div>
                </div>
              </div>

              {/* 所选账号的详情：由 `platform-accounts/{id}` 单对象读取驱动，
                  不用列表过滤结果（`accountOptions`）冒充详情。 */}
              {publishConfig.accountId && (
                <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="flex items-center justify-between gap-3">
                    <span className="font-semibold text-slate-600">账号详情</span>
                    {accountDetailLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-slate-400" />}
                  </div>
                  {accountDetailError ? (
                    <p role="alert" className="mt-2 text-red-600">
                      {accountDetailError}
                      <button type="button" onClick={() => void loadAccountDetail()} className="ml-2 underline">重试</button>
                    </p>
                  ) : readAccount ? (
                    <dl className="mt-2 grid gap-2 sm:grid-cols-2">
                      <div className="flex items-center justify-between gap-3">
                        <dt className="text-slate-400">账号名称</dt>
                        <dd className="font-semibold text-slate-800">{readAccount.account_name}</dd>
                      </div>
                      <div className="flex items-center justify-between gap-3">
                        <dt className="text-slate-400">平台</dt>
                        <dd className="font-semibold text-slate-800">{contentPlatformLabel(readAccount.platform)}</dd>
                      </div>
                      <div className="flex items-center justify-between gap-3">
                        <dt className="text-slate-400">启用状态</dt>
                        <dd className="font-semibold text-slate-800">{readAccount.is_active ? "已启用" : "已停用"}</dd>
                      </div>
                      <div className="flex items-center justify-between gap-3">
                        <dt className="text-slate-400">验证状态</dt>
                        <dd className="font-semibold text-slate-800">{accountVerificationLabel(readAccount.verification_status)}</dd>
                      </div>
                      <div className="flex items-center justify-between gap-3">
                        <dt className="text-slate-400">最近验证时间</dt>
                        <dd className="font-semibold text-slate-800">{readAccount.last_verified_at ? formatDate(readAccount.last_verified_at) : "未验证"}</dd>
                      </div>
                      {readAccount.platform_identity && (
                        <div className="flex items-center justify-between gap-3">
                          <dt className="text-slate-400">平台身份</dt>
                          <dd className="truncate font-semibold text-slate-800" title={readAccount.platform_identity}>{readAccount.platform_identity}</dd>
                        </div>
                      )}
                      {readAccount.status_message && (
                        <div className="sm:col-span-2 text-slate-600">{readAccount.status_message}</div>
                      )}
                    </dl>
                  ) : (
                    <p className="mt-2 text-slate-400">正在读取该账号的最新状态…</p>
                  )}
                </div>
              )}

              {(executorDisabledReason || selectedIsScript || scheduledError || accountOptions.length === 0) && (
                <div className="mt-3 rounded-lg border border-amber-100 bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-800">
                  {accountOptions.length === 0 && "当前平台暂无可用账号，请前往设置页配置。"}
                  {accountOptions.length > 0 && executorDisabledReason && executorDisabledReason}
                  {selectedIsScript && "脚本内容仅用于审核与查看，不进入草稿创建。"}
                  {scheduledError && scheduledError}
                </div>
              )}

              <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">审核产物预览</h3>
                    <p className="mt-1 text-xs text-slate-500">以下内容只读展示，发布中心不修改正文、封面或标签。</p>
                  </div>
                  <span className="rounded-full bg-white px-2 py-1 text-xs font-medium text-slate-500">{getCreationType(selectedCreation, selectedJob)}</span>
                </div>
                <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_220px]">
                  <div className="min-w-0 space-y-3">
                    <div>
                      <div className="text-xs font-semibold text-slate-500">标题</div>
                      <div className="mt-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-900">
                        {getTitle(selectedJob, selectedCreation)}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs font-semibold text-slate-500">正文/摘要</div>
                      <div className="mt-1 max-h-60 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm leading-6 text-slate-700">
                        {getContentText(selectedCreation, selectedJob) || "暂无正文内容"}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs font-semibold text-slate-500">标签</div>
                      <div className="mt-1 flex flex-wrap gap-2">
                        {getTags(selectedCreation).length === 0 ? (
                          <span className="text-xs text-slate-400">暂无标签</span>
                        ) : (
                          getTags(selectedCreation).map((tag) => (
                            <span key={tag} className="rounded-full border border-slate-200 bg-white px-2 py-1 text-xs text-slate-600">{tag}</span>
                          ))
                        )}
                      </div>
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-slate-500">封面</div>
                    {getCoverUrl(selectedCreation) ? (
                      // eslint-disable-next-line @next/next/no-img-element -- 封面地址来自既有 Creation 记录，运行时无法预声明远端域名。
                      <img src={getCoverUrl(selectedCreation)} alt="审核产物封面" className="mt-1 aspect-[4/3] w-full rounded-lg border border-slate-200 object-cover" />
                    ) : (
                      <div className="mt-1 flex aspect-[4/3] w-full items-center justify-center rounded-lg border border-dashed border-slate-200 bg-white text-xs text-slate-400">
                        暂无封面
                      </div>
                    )}
                  </div>
                </div>
              </div>

              <div className="mt-5 flex flex-col gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
                <button
                  type="button"
                  onClick={() => void returnContent("asset_library")}
                  disabled={working !== null}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-40"
                >
                  {working === "return:asset_library" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Library className="h-4 w-4" />}
                  送素材中台
                </button>
                <button
                  type="button"
                  onClick={() => void returnContent("knowledge")}
                  disabled={working !== null}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-40"
                >
                  {working === "return:knowledge" ? <Loader2 className="h-4 w-4 animate-spin" /> : <BookOpen className="h-4 w-4" />}
                  送知识库
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedJob(null)}
                  className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
                >
                  取消
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmOpen(true)}
                  disabled={!canSubmitExecutor}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40"
                >
                  {working === `execute:${selectedJob.id}` ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  创建草稿
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {confirmOpen && selectedJob && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900/40 px-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white shadow-md">
            <div className="border-b border-slate-100 px-5 py-4">
              <h2 className="text-lg font-bold text-slate-900">确认创建草稿吗？</h2>
              <p className="mt-1 text-sm text-slate-500">请核对平台、账号、时间和内容标题。</p>
            </div>
            <div className="space-y-3 px-5 py-4 text-sm">
              <div className="flex items-center justify-between gap-3">
                <span className="text-slate-400">平台</span>
                <span className="font-semibold text-slate-800">{contentPlatformLabel(publishConfig.platform)}</span>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-slate-400">账号</span>
                <span className="font-semibold text-slate-800">{selectedAccount?.account_name || "未选择"}</span>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-slate-400">预计创建草稿时间</span>
                <span className="font-semibold text-slate-800">{publishConfig.scheduledAt ? formatDate(publishConfig.scheduledAt) : "立即创建草稿"}</span>
              </div>
              <div className="flex items-center justify-between gap-3">
                 <span className="text-slate-400">发送方式</span>
                 <span className="font-semibold text-slate-800">创建草稿</span>
              </div>
              <div className="rounded-lg bg-slate-50 px-3 py-2 font-semibold text-slate-800">{getTitle(selectedJob, selectedCreation)}</div>
            </div>
            <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-4">
              <button type="button" onClick={() => setConfirmOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50">
                返回检查
              </button>
              <button type="button" onClick={confirmSubmitExecutor} disabled={!canSubmitExecutor} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40">
                 确认创建草稿
              </button>
            </div>
          </div>
        </div>
      )}

      {drawer && (
        <div className="fixed inset-y-0 right-0 z-50 w-full max-w-xl border-l border-slate-200 bg-white shadow-xl">
          <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
            <div>
              <h2 className="text-lg font-bold text-slate-900">{drawer.type === "evidence" ? "证据" : "内容表现"}</h2>
              <p className="mt-1 text-sm text-slate-500">{getTitle(drawer.job, creationById.get(drawer.job.creation_id))}</p>
            </div>
            <button type="button" onClick={() => setDrawer(null)} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600" aria-label="关闭抽屉">
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="h-[calc(100vh-74px)] overflow-y-auto p-5">
            {drawer.type === "evidence" ? (
              <div className="space-y-4">
                {(() => {
                  const external = getExternalExecution(drawer.job);
                  const executorTask = executorTaskByJobId[drawer.job.id];
                  const publicCandidates = executorTask?.public_candidates || [];
                  const reviewRef = getDamReview(drawer.job);
                  const lastError = isRecord(drawer.job.last_error) ? drawer.job.last_error : null;
                  return (
                    <>
                      <div className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm">
                        <div className="flex items-center justify-between gap-3"><span className="text-slate-400">平台</span><span className="font-semibold text-slate-800">{external?.platform ? contentPlatformLabel(external.platform) : "-"}</span></div>
                        <div className="flex items-center justify-between gap-3"><span className="text-slate-400">发送方式</span><span className="font-semibold text-slate-800">{external?.mode ? modeLabel[external.mode] : "-"}</span></div>
                        <div className="flex items-center justify-between gap-3"><span className="text-slate-400">状态</span><span className="font-semibold text-slate-800">{getPublishStatus(drawer.job).label}</span></div>
                        {external?.public_observation_status && external.public_observation_status !== "not_started" && (
                          <div className="flex items-center justify-between gap-3"><span className="text-slate-400">历史公开核验</span><span className="font-semibold text-slate-800">{publicObservationLabel[external.public_observation_status]}</span></div>
                        )}
                        {external?.status === "user_confirmed_sent" && (
                          <div className="rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2 font-semibold text-emerald-700">
                            用户已发送（未由平台核验） · {formatDate(external.user_confirmation?.confirmed_at)}
                          </div>
                        )}
                        {external?.confirmation_scope === "same_profile_local" && <div className="rounded-lg border border-indigo-100 bg-indigo-50 px-3 py-2 text-indigo-700">同一浏览器登录态本地草稿：不代表平台已确认，也不会自动发布。</div>}
                      </div>
                      <section>
                        <h3 className="text-sm font-semibold text-slate-900">证据引用</h3>
                        <div className="mt-2 space-y-2">
                          {!external?.evidence_available ? (
                            <p className="text-sm text-slate-400">暂无平台确认记录。</p>
                          ) : (
                            <p className="rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">平台确认记录已安全保存。</p>
                          )}
                        </div>
                      </section>
                      {publicCandidates.length > 0 && (
                        <section className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-600">
                          历史记录包含 {publicCandidates.length} 个公开候选；当前产品不再提供候选绑定，候选地址与平台 ID 保持隐藏。
                        </section>
                      )}
                      <section>
                        <h3 className="text-sm font-semibold text-slate-900">确认时间</h3>
                        <div className="mt-2 grid gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm">
                          <div className="flex items-center justify-between gap-3"><span className="text-slate-400">平台时间</span><span className="font-semibold text-slate-800">{formatDate(external?.platform_timestamp)}</span></div>
                          <div className="flex items-center justify-between gap-3"><span className="text-slate-400">核验窗口</span><span className="text-right font-semibold text-slate-800">{formatDate(external?.window_started_at)} 至 {formatDate(external?.window_ended_at)}</span></div>
                          <div className="flex items-center justify-between gap-3"><span className="text-slate-400">确认完成</span><span className="font-semibold text-slate-800">{formatDate(external?.confirmed_at)}</span></div>
                        </div>
                      </section>
                      <section>
                        <h3 className="text-sm font-semibold text-slate-900">审核记录</h3>
                        {reviewRef ? (
                          <div className="mt-2 grid gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm">
                            <div className="flex items-center justify-between gap-3">
                              <span className="text-slate-400">审核状态</span>
                              <span className="font-semibold text-slate-800">{getReviewStatusLabel(reviewRef.status)}</span>
                            </div>
                            <div className="flex items-center justify-between gap-3">
                              <span className="text-slate-400">审核记录</span>
                              <span className="font-semibold text-slate-800">已安全保存</span>
                            </div>
                            <div className="flex items-center justify-between gap-3">
                              <span className="text-slate-400">更新时间</span>
                              <span className="font-semibold text-slate-800">{formatDate(String(reviewRef.updated_at || reviewRef.created_at || ""))}</span>
                            </div>
                          </div>
                        ) : (
                          <p className="mt-2 text-sm text-slate-400">暂无审核记录。</p>
                        )}
                      </section>
                      <section>
                        <h3 className="text-sm font-semibold text-slate-900">执行提示</h3>
                        {lastError ? (
                          <div className="mt-2 space-y-2 rounded-lg border border-red-100 bg-red-50 p-3 text-sm text-red-700">
                            <div className="font-semibold">任务执行未完成，请稍后重试或联系管理员处理。</div>
                          </div>
                        ) : (
                          <p className="mt-2 text-sm text-slate-400">暂无失败信息。</p>
                        )}
                      </section>
                    </>
                  );
                })()}
              </div>
            ) : (
              <div className="space-y-4">
                {(() => {
                  const performance = getContentPerformance(drawer.job);
                  const external = getExternalExecution(drawer.job);
                  if (!performance) {
                    return (
                      <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center text-sm text-slate-500">
                        尚未录入手工累计表现。
                        {external?.status === "user_confirmed_sent" && <p className="mt-2 text-xs text-slate-400">可从发布历史点击“手工累计表现”录入平台后台读数。</p>}
                      </div>
                    );
                  }
                  return (
                    <>
                          <div className="grid grid-cols-2 gap-3">
                            {visiblePerformanceMetrics(performance, metricsCatalog?.entries ?? []).map((metric) => (
                              <MetricValue key={metric.key} label={metric.label} value={metric.key === "content_engagement_rate" ? Number(metric.value.toFixed(2)) : metric.value} />
                            ))}
                          </div>
                      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-600">
                        <div>快照时间：{formatDate(performance.snapshot_at)}</div>
                        <div>来源：{contentPerformanceSourceLabel(performance.source)}</div>
                        <div>记录时间：{formatDate(performance.recorded_at)}</div>
                      </div>
                    </>
                  );
                })()}
              </div>
            )}
          </div>
        </div>
      )}

      {metricsJob && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/30 px-4">
          <div className="max-h-[92vh] w-full max-w-3xl overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl">
            <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
              <div>
                <div className="flex items-center gap-2 text-xs font-semibold text-blue-600">
                  <BarChart3 className="h-4 w-4" />
                  手工累计表现
                </div>
                <h2 className="mt-1 text-lg font-bold text-slate-900">录入平台后台累计读数</h2>
                <p className="mt-1 text-sm text-slate-500">数据由用户人工录入；系统不抓取平台，也不据此核验发送状态。</p>
              </div>
              <button type="button" onClick={() => setMetricsJob(null)} className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600" title="关闭">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={saveMetrics} className="max-h-[calc(92vh-82px)] space-y-5 overflow-y-auto p-5">
              <div className="rounded-lg bg-slate-50 px-3 py-2 text-sm font-medium text-slate-700">
                {getTitle(metricsJob, creationById.get(metricsJob.creation_id))}
              </div>
              <div className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 md:grid-cols-2">
                <div>
                  <div className="text-xs font-semibold text-slate-500">平台</div>
                  <div className="mt-1 text-sm font-semibold text-slate-800">{selectedMetricsCatalogEntry?.display_name || "当前平台"}</div>
                </div>
                <label className="block space-y-1.5">
                  <span className="text-xs font-semibold text-slate-600">内容类型</span>
                  <select
                    value={metricsDraft.content_type_key}
                    onChange={(event) => setMetricsDraft((current) => ({
                      ...current,
                      content_type_key: event.target.value,
                      values: {},
                      unavailable: {},
                    }))}
                    className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500"
                  >
                    {Object.keys(selectedMetricsCatalogEntry?.metrics_by_content_type ?? {}).map((contentType) => (
                      <option key={contentType} value={contentType}>{contentTypeLabel(contentType)}</option>
                    ))}
                  </select>
                </label>
              </div>

              {selectedMetricsCatalogEntry?.unsupported_reason ? (
                <div className="rounded-xl border border-amber-100 bg-amber-50 p-4 text-sm text-amber-700">
                  {selectedMetricsCatalogEntry.unsupported_reason}
                </div>
              ) : (
                <section className="space-y-3">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">平台内容表现</h3>
                    <p className="mt-1 text-xs text-slate-500">必填字段可填写实际值，或明确选择“平台未提供”；0 表示实际观察为零。</p>
                  </div>
                  <ManualMetricFields
                    fields={selectedMetricFields}
                    values={metricsDraft.values}
                    unavailable={metricsDraft.unavailable}
                    unitLabel={metricUnitLabel}
                    labelForField={metricFieldLabel}
                    onValueChange={(key, value) => setMetricsDraft((current) => ({
                      ...current,
                      values: { ...current.values, [key]: value },
                    }))}
                    onUnavailableChange={(key, unavailable) => setMetricsDraft((current) => ({
                      ...current,
                      unavailable: { ...current.unavailable, [key]: unavailable },
                      values: unavailable ? { ...current.values, [key]: "" } : current.values,
                    }))}
                  />
                </section>
              )}

              <section className="space-y-3 border-t border-slate-100 pt-4">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">ROI 输入（可选）</h3>
                  <p className="mt-1 text-xs text-slate-500">成本留空或填 0 时只保存内容表现，不计算 ROI；货币单位统一为人民币。</p>
                </div>
                <div className="grid gap-3 md:grid-cols-3">
                  <label className="block space-y-1.5">
                    <span className="text-xs font-semibold text-slate-600">成本（元）</span>
                    <input type="number" min="0" step="0.01" value={metricsDraft.cost} onChange={(event) => setMetricsDraft((current) => ({ ...current, cost: event.target.value }))} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" placeholder="可留空或填 0" />
                  </label>
                  <label className="block space-y-1.5">
                    <span className="text-xs font-semibold text-slate-600">成交金额（元）</span>
                    <input type="number" min="0" step="0.01" value={metricsDraft.revenue} onChange={(event) => setMetricsDraft((current) => ({ ...current, revenue: event.target.value }))} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" />
                  </label>
                  <label className="block space-y-1.5">
                    <span className="text-xs font-semibold text-slate-600">成交数</span>
                    <input type="number" min="0" step="1" value={metricsDraft.conversions} onChange={(event) => setMetricsDraft((current) => ({ ...current, conversions: event.target.value }))} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" />
                  </label>
                </div>
              </section>

              <div className="grid gap-3 md:grid-cols-2">
                <label className="block space-y-1.5">
                  <span className="text-xs font-semibold text-slate-600">累计截止时间</span>
                  <input type="datetime-local" value={metricsDraft.snapshot_at} onChange={(event) => setMetricsDraft((current) => ({ ...current, snapshot_at: event.target.value }))} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" />
                </label>
                <label className="block space-y-1.5">
                  <span className="text-xs font-semibold text-slate-600">截图证据（可选）</span>
                  <select value={metricsDraft.evidence_asset_id} onChange={(event) => setMetricsDraft((current) => ({ ...current, evidence_asset_id: event.target.value }))} className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500">
                    <option value="">不附截图</option>
                    {evidenceAssets.map((asset) => <option key={asset.id} value={asset.id}>{asset.title || asset.file_name}</option>)}
                  </select>
                </label>
              </div>
              <label className="block space-y-1.5">
                <span className="text-xs font-semibold text-slate-600">来源说明（可选，勿粘贴私有后台链接）</span>
                <input value={metricsDraft.source_reference} onChange={(event) => setMetricsDraft((current) => ({ ...current, source_reference: event.target.value }))} maxLength={500} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" placeholder="例如：平台后台内容分析页，2026-07-17 人工读取" />
              </label>
              <button
                type="submit"
                disabled={working === `job:${metricsJob.id}:metrics` || !metricsDraft.snapshot_at || selectedMetricFields.length === 0}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-all duration-200 hover:bg-blue-700 disabled:opacity-40"
              >
                {working === `job:${metricsJob.id}:metrics` ? <Loader2 className="h-4 w-4 animate-spin" /> : <BarChart3 className="h-4 w-4" />}
                保存累计表现
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
