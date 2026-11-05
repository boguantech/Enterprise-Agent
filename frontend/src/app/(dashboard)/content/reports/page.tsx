"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import useSWR from "swr";
import { BarChart3, Loader2, RefreshCw, Save, TrendingDown, TrendingUp, X } from "lucide-react";
import { authApi } from "@/lib/api/auth";
import { useGeneralStore } from "@/lib/store";
import { creationsApi, type CreationResponse } from "@/lib/api/creations";
import { reportsApi, type PredictionVsActualItem } from "@/lib/api/reports";
import { publishApi, type PlatformMetricsCatalogEntry } from "@/lib/api/publish";
import { getApiErrorMessage } from "@/lib/api/http";
import { strategyUnitsApi, type StrategyUnitResponse } from "@/lib/api/strategy-units";
import { SkeletonCustom } from "@/components/ui/skeleton-custom";
import { DateRangeField } from "@/components/ui/date-range-field";
import { NativeSelect } from "@/components/ui/native-select";
import { contentPlatformLabel, platformMetricLabel } from "@/lib/content-labels";

function isoDate(offsetDays: number) {
  const date = new Date();
  date.setDate(date.getDate() + offsetDays);
  return date.toISOString().slice(0, 10);
}

function formatPercent(value?: number | null) {
  if (value === null || value === undefined) return "-";
  return `${value.toFixed(2)}%`;
}

function formatNumber(value: number) {
  return new Intl.NumberFormat("zh-CN").format(value);
}

function formatMoney(value?: number | null) {
  if (value === null || value === undefined) return "-";
  return `¥${new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 0 }).format(value)}`;
}

function formatRoi(value?: number | null) {
  if (value === null || value === undefined) return "-";
  return value.toFixed(3);
}

const emptySummary = {
  total_scripts: 0,
  total_direct_attributed_net_revenue_cny: 0,
  total_actual_spend_cny: 0,
  total_conversion_estimate_revenue_cny: 0,
  total_conversions: 0,
  avg_direct_attribution_roi: null,
  avg_predicted_roi: null,
  avg_deviation_pct: null,
  overestimated_count: 0,
  underestimated_count: 0,
  matched_count: 0,
};

function directionLabel(item: PredictionVsActualItem) {
  if (item.deviation_direction === "not_applicable") return "不计算 ROI";
  if (item.deviation_direction === "underestimated") return "低估";
  if (item.deviation_direction === "overestimated") return "高估";
  return "匹配";
}

const marketingObjectiveOptions = [
  { value: "", label: "未指定目标" },
  { value: "reach_growth", label: "扩大触达" },
  { value: "lead_generation", label: "线索获取" },
  { value: "conversion", label: "转化成交" },
  { value: "education", label: "认知教育" },
  { value: "traffic_redirect", label: "流量跳转" },
  { value: "other", label: "其他" },
];

function reportContextText(item: PredictionVsActualItem) {
  return [
    `报告回流：${item.script_title}`,
    `渠道：${contentPlatformLabel(item.platform)}`,
    `预估 ROI：${formatRoi(item.predicted_roi_p50)}（${item.predicted_roi_range || "无区间"}）`,
    `直接归因 ROI：${formatRoi(item.direct_attribution_roi)}`,
    `转化估算 ROI（非真实 ROI）：${formatRoi(item.conversion_estimate_roi)}`,
    `偏差：${directionLabel(item)} ${formatPercent(item.deviation_pct)}`,
    `发布时间：${new Date(item.published_at).toLocaleString("zh-CN")}`,
  ].join("\n");
}

function formatDateTime(value: string) {
  return new Date(value).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function toReportsBusinessError(error: unknown, fallback = "请求失败，请稍后重试") {
  const status = (error as { response?: { status?: number } })?.response?.status;
  if (status === 401 || status === 403) return "当前账号无权查看此工作空间的成效报告。";
  const message = getApiErrorMessage(error, fallback);
  if (/request\s+failed|status\s+code\s+\d+/i.test(message)) {
    return "请求暂未完成，请稍后重试或联系管理员处理。";
  }
  return message;
}

function chineseMetricText(value: string | null | undefined, fallback: string) {
  const text = String(value || "").trim();
  return /[\u3400-\u9fff]/.test(text) && !/(?:KOL|kol|engagement_rate|rate_key|denominator|numerator)/i.test(text)
    ? text
    : fallback;
}

function engagementText(item: PredictionVsActualItem, catalogEntries: PlatformMetricsCatalogEntry[]) {
  const platform = String(item.platform || "").trim().toLowerCase();
  const matchingEntries = catalogEntries.filter((entry) =>
    [entry.shipped_label, entry.canonical_platform, entry.executor_alias]
      .filter(Boolean)
      .some((value) => value === platform)
  );
  const label = chineseMetricText(
    platformMetricLabel("content_engagement_rate", matchingEntries) || item.engagement_metric_label_zh,
    "内容互动率",
  );
  if (item.engagement_rate !== null && item.engagement_rate !== undefined) {
    const semantic = chineseMetricText(item.engagement_rate_semantic_zh, label);
    return `${semantic} ${formatPercent(item.engagement_rate * 100)}`;
  }
  const reason = chineseMetricText(item.unavailable_reason, "平台目录尚无适用规则或回传字段不足");
  return `${label}暂不可用：${reason}`;
}

export default function ContentReportsPage() {
  const router = useRouter();
  const [startDate, setStartDate] = useState(isoDate(-30));
  const [endDate, setEndDate] = useState(isoDate(0));
  const [platform, setPlatform] = useState("");
  const [adjustingItem, setAdjustingItem] = useState<PredictionVsActualItem | null>(null);
  const [adjustingCreation, setAdjustingCreation] = useState<CreationResponse | null>(null);
  const [adjustError, setAdjustError] = useState("");
  const [loadingAdjustment, setLoadingAdjustment] = useState(false);

  const { data: me, error: meError, isLoading: meLoading } = useSWR("auth-me", authApi.me);
  // Follow the Workspace selected in the sidebar switcher. Falling back to the
  // identity's own Workspace keeps first paint working before the store hydrates.
  const storeWorkspaceId = useGeneralStore((state) => state.currentWorkspace?.id ?? null);
  const workspaceId = storeWorkspaceId ?? me?.workspace_id ?? null;
  const { data: metricsCatalog } = useSWR(
    workspaceId ? "reports:metrics-catalog" : null,
    publishApi.getMetricsCatalog,
    { revalidateOnFocus: false },
  );
  const reportKey = workspaceId ? ["prediction-vs-actual", workspaceId, startDate, endDate, platform] : null;

  const {
    data: report,
    error: reportError,
    isLoading: reportLoading,
    mutate,
  } = useSWR(reportKey, () =>
    reportsApi.predictionVsActual({
      workspace_id: workspaceId as string,
      start_date: startDate,
      end_date: endDate,
      platform: platform || null,
    })
  );

  const platformOptions = useMemo(() => {
    const values = new Set<string>();
    for (const item of report?.items ?? []) {
      if (item.platform) values.add(item.platform);
    }
    if (platform) values.add(platform);
    return [...values].sort();
  }, [platform, report?.items]);

  const items = report?.items ?? [];
  const summary = report?.summary;
  const loading = meLoading || reportLoading;
  const error = meError || reportError;
  const summaryView = summary ?? emptySummary;
  const hasRows = items.length > 0;

  const openStrategyAdjustment = async (item: PredictionVsActualItem) => {
    setAdjustingItem(item);
    setAdjustingCreation(null);
    setAdjustError("");
    setLoadingAdjustment(true);
    try {
      const creation = await creationsApi.get(item.creation_id);
      setAdjustingCreation(creation);
      if (!creation.offer_id) {
        setAdjustError("该内容未绑定商品，无法保存创作方向");
      }
    } catch (err) {
      setAdjustError(toReportsBusinessError(err, "读取内容失败"));
    } finally {
      setLoadingAdjustment(false);
    }
  };

  const closeStrategyAdjustment = () => {
    setAdjustingItem(null);
    setAdjustingCreation(null);
    setAdjustError("");
    setLoadingAdjustment(false);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-4 border-b border-slate-200 pb-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold text-blue-600">
            <BarChart3 className="w-4 h-4" />
            效果复盘
          </div>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">成效分析</h1>
          <p className="mt-1 text-sm leading-6 text-slate-500">对比发布前预估 ROI 与发布后的直接归因 ROI；转化估算始终单独标记。</p>
        </div>
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-[320px_minmax(0,1fr)]">
        <aside className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-bold text-slate-900">筛选与动作</h2>
              <p className="mt-1 text-xs font-medium text-slate-500">当前企业</p>
              <p className="mt-1 text-xs text-slate-500">按时间和渠道查看回流表现。</p>
            </div>
            <button onClick={() => mutate()} disabled={!workspaceId} className="rounded-lg p-2 text-slate-500 transition-all duration-200 hover:bg-slate-100 disabled:opacity-40" title="刷新">
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>

          <div className="mt-4 space-y-3">
            <DateRangeField
              startDate={startDate}
              endDate={endDate}
              onStartDateChange={setStartDate}
              onEndDateChange={setEndDate}
            />
            <label className="text-sm">
              <span className="mb-1 block font-medium text-slate-700">渠道</span>
              <NativeSelect value={platform} onChange={(event) => setPlatform(event.target.value)} className="text-sm">
                <option value="">全部渠道</option>
                 {platformOptions.map((option) => (
                   <option key={option} value={option}>{contentPlatformLabel(option)}</option>
                ))}
              </NativeSelect>
            </label>
          </div>
        </aside>

        <section className="min-w-0 space-y-4">
          {loading ? (
            <div className="space-y-4">
              <div className="grid gap-3 md:grid-cols-4">
                {[1, 2, 3, 4].map((i) => <SkeletonCustom key={i} className="h-24 w-full rounded-xl" />)}
              </div>
              <SkeletonCustom className="h-72 w-full rounded-xl" />
            </div>
          ) : error ? (
            <StateBox tone="error" text={toReportsBusinessError(error, "读取成效报告失败")} />
          ) : !workspaceId ? (
            <StateBox tone="error" text="当前账号未绑定企业，无法读取成效报告" />
          ) : (
            <>
              <div className="grid gap-3 md:grid-cols-4">
                <MetricCard label="发布记录" value={formatNumber(summaryView.total_scripts)} />
                <MetricCard label="实际花费" value={formatMoney(summaryView.total_actual_spend_cny)} />
                <MetricCard label="直接归因净收入" value={formatMoney(summaryView.total_direct_attributed_net_revenue_cny)} />
                <MetricCard label="平均直接归因 ROI" value={formatRoi(summaryView.avg_direct_attribution_roi)} />
                <MetricCard label="平均偏差" value={formatPercent(summaryView.avg_deviation_pct)} />
              </div>

              <div className="grid gap-3 md:grid-cols-3">
                <DirectionCard icon={<TrendingUp className="w-4 h-4" />} label="预估偏高" value={summaryView.overestimated_count} tone="amber" />
                <DirectionCard icon={<TrendingDown className="w-4 h-4" />} label="预估偏低" value={summaryView.underestimated_count} tone="blue" />
                <DirectionCard icon={<BarChart3 className="w-4 h-4" />} label="基本匹配" value={summaryView.matched_count} tone="emerald" />
              </div>

              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="flex flex-col gap-2 border-b border-slate-100 p-4 md:flex-row md:items-center md:justify-between">
                  <div>
                    <h2 className="font-bold text-slate-900">发布回流</h2>
                    <p className="mt-1 text-xs text-slate-500">展示已录入的发布后表现；零/空成本记录保留表现，但不参与 ROI 学习。</p>
                  </div>
                  <span className="text-sm text-slate-500">共 {items.length} 条</span>
                </div>

                {hasRows ? (
                  <div className="divide-y divide-slate-100">
                    {items.map((item) => (
                      <ReportRow
                        key={item.publishing_job_id}
                        item={item}
                        catalogEntries={metricsCatalog?.entries ?? []}
                        onOpen={() => openStrategyAdjustment(item)}
                      />
                    ))}
                  </div>
                ) : (
                  <div className="grid gap-4 p-6 md:grid-cols-[minmax(0,1fr)_280px] md:items-center">
                    <div>
                      <div className="text-sm font-semibold text-slate-900">暂无可复盘的发布记录</div>
                      <p className="mt-2 max-w-xl text-sm leading-6 text-slate-500">
                        当前日期范围内暂无手工累计表现或可复盘 ROI 记录。用户确认发送并录入平台后台读数后，这里会显示真实表现。
                      </p>
                    </div>
                    <div className="border-l border-slate-200 pl-4 text-xs text-slate-500">
                      <div className="font-semibold text-slate-700">需要满足</div>
                      <div className="mt-3 space-y-2">
                        <div>发布任务完成</div>
                            <div>手工累计表现已保存</div>
                        <div>发布前预估已保存</div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </>
          )}
        </section>
      </div>

      {adjustingItem && (
        <StrategyAdjustmentDrawer
          item={adjustingItem}
          creation={adjustingCreation}
          workspaceId={workspaceId}
          loading={loadingAdjustment}
          error={adjustError}
          onClose={closeStrategyAdjustment}
          onSaved={(offerId) => router.push(`/content/offers/${offerId}?tab=strategy`)}
        />
      )}
    </div>
  );
}

function ReportRow({
  item,
  catalogEntries,
  onOpen,
}: {
  item: PredictionVsActualItem;
  catalogEntries: PlatformMetricsCatalogEntry[];
  onOpen: () => void;
}) {
  return (
    <div className="p-4 transition-colors hover:bg-slate-50/70">
      <div className="flex flex-col gap-3 xl:flex-row xl:items-start xl:justify-between">
        <div className="min-w-0">
          <Link href={`/content/publish?publishing_job_id=${item.publishing_job_id}`} className="line-clamp-2 text-sm font-semibold leading-6 text-blue-700 hover:underline" title={item.script_title}>{item.script_title}</Link>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
             <span className="rounded-full bg-slate-100 px-2.5 py-1">{contentPlatformLabel(item.platform)}</span>
            <span>{formatDateTime(item.published_at)}</span>
            <span>已发布内容</span>
          </div>
        </div>
        <button
          onClick={onOpen}
          className="inline-flex shrink-0 items-center justify-center rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-blue-600 transition-all duration-200 hover:bg-blue-50 active:scale-95"
        >
          沉淀方向
        </button>
      </div>

      <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        <ReportFact label="预估 ROI" value={formatRoi(item.predicted_roi_p50)} sub={item.predicted_roi_range || undefined} />
        <ReportFact label="直接归因 ROI" value={formatRoi(item.direct_attribution_roi)} />
        <ReportFact label="实际花费 / 直接归因净收入" value={`${formatMoney(item.actual_spend_cny)} / ${formatMoney(item.direct_attributed_net_revenue_cny)}`} />
        <ReportFact label="偏差" value={item.roi_eligible ? `${directionLabel(item)} ${formatPercent(item.deviation_pct)}` : "仅内容表现，不计算 ROI"} emph />
      </div>
      <div className="mt-2 text-xs text-slate-500">{engagementText(item, catalogEntries)}</div>
      {item.conversion_estimate_revenue_cny !== null && item.conversion_estimate_revenue_cny !== undefined ? (
        <div className="mt-2 text-xs font-medium text-amber-700">
          转化估算（非真实 ROI）：估算净收入 {formatMoney(item.conversion_estimate_revenue_cny)} / 估算 ROI {formatRoi(item.conversion_estimate_roi)}；不进入学习。
        </div>
      ) : null}
    </div>
  );
}

function ReportFact({ label, value, sub, emph = false }: { label: string; value: string | number; sub?: string; emph?: boolean }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2">
      <div className="text-[11px] font-semibold text-slate-400">{label}</div>
      <div className={`mt-1 text-sm font-semibold ${emph ? "text-blue-700" : "text-slate-800"}`}>{value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-400">{sub}</div>}
    </div>
  );
}

function StrategyAdjustmentDrawer({
  item,
  creation,
  workspaceId,
  loading,
  error,
  onClose,
  onSaved,
}: {
  item: PredictionVsActualItem;
  creation: CreationResponse | null;
  workspaceId: string | null;
  loading: boolean;
  error: string;
  onClose: () => void;
  onSaved: (offerId: string) => void;
}) {
  const [strategyId, setStrategyId] = useState("");
  const [draft, setDraft] = useState({
    name: "",
    audience_segment: "",
    scenario: "",
    marketing_objective: "",
     channel: contentPlatformLabel(item.platform) === "-" ? "" : contentPlatformLabel(item.platform),
    notes: reportContextText(item),
  });
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const offerId = creation?.offer_id ?? null;
  const strategiesState = useSWR(
    offerId ? ["report-strategy-adjustment-units", offerId] : null,
    ([, id]) => strategyUnitsApi.list({ offer_id: id, page: 1, page_size: 100 })
  );
  const strategies = strategiesState.data?.items ?? [];
  const selectedStrategy = strategies.find((unit) => unit.id === strategyId) ?? null;

  const applyStrategy = (unitId: string) => {
    setStrategyId(unitId);
    const unit = strategies.find((item) => item.id === unitId) ?? null;
    if (!unit) {
      setDraft((current) => ({
        ...current,
        name: "",
        audience_segment: "",
        scenario: "",
        marketing_objective: "",
        channel: contentPlatformLabel(item.platform) === "-" ? "" : contentPlatformLabel(item.platform),
      }));
      return;
    }
    setDraft((current) => ({
      ...current,
      name: unit.name,
      audience_segment: unit.audience_segment || "",
      scenario: unit.scenario || "",
      marketing_objective: unit.marketing_objective || "",
      channel: unit.channel || (contentPlatformLabel(item.platform) === "-" ? "" : contentPlatformLabel(item.platform)),
      notes: [unit.notes, reportContextText(item)].filter(Boolean).join("\n\n"),
    }));
  };

  const saveAdjustment = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!offerId) {
      setSaveError("该内容未绑定商品，无法保存创作方向");
      return;
    }
    const resolvedWorkspaceId = creation?.workspace_id || workspaceId;
    if (!resolvedWorkspaceId) {
      setSaveError("当前账号或内容缺少 Workspace 信息，无法保存方向");
      return;
    }
    setSaving(true);
    setSaveError("");
    try {
      const payload = {
        name: draft.name.trim() || null,
        audience_segment: draft.audience_segment.trim() || null,
        scenario: draft.scenario.trim() || null,
        marketing_objective: draft.marketing_objective.trim() || null,
        channel: draft.channel.trim() || null,
        notes: draft.notes.trim() || null,
        language: "zh-CN",
        status: selectedStrategy?.status || "active",
      };
      if (selectedStrategy) {
        await strategyUnitsApi.update(selectedStrategy.id, payload);
      } else {
        await strategyUnitsApi.create({ ...payload, workspace_id: resolvedWorkspaceId, offer_id: offerId });
      }
      onSaved(offerId);
    } catch (err) {
      setSaveError(toReportsBusinessError(err, "保存创作方向失败"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/30">
      <div className="ml-auto flex h-full w-full max-w-2xl flex-col bg-white shadow-md">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <div className="text-xs font-semibold text-blue-600">效果复盘</div>
            <h2 className="text-lg font-bold text-slate-900">沉淀创作方向</h2>
          </div>
          <button onClick={onClose} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-600">
            <div className="font-semibold text-slate-800">{item.script_title}</div>
            <div className="mt-1 text-xs">偏差：{directionLabel(item)} {formatPercent(item.deviation_pct)}；直接归因 ROI：{formatRoi(item.direct_attribution_roi)}</div>
          </div>

          {loading ? (
            <div className="rounded-lg border border-slate-200 p-8 text-center text-sm text-slate-400">
              <Loader2 className="mr-2 inline h-4 w-4 animate-spin" />
              正在读取内容...
            </div>
          ) : error ? (
            <div className="rounded-lg border border-amber-100 bg-amber-50 p-3 text-sm text-amber-700">{error}</div>
          ) : null}

          <form onSubmit={saveAdjustment} className="space-y-3">
            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-500">保存位置</span>
              <select value={strategyId} onChange={(event) => applyStrategy(event.target.value)} disabled={!offerId || strategiesState.isLoading} className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500">
                <option value="">创建新的创作方向</option>
                {strategies.map((unit: StrategyUnitResponse) => (
                  <option key={unit.id} value={unit.id}>{unit.name}</option>
                ))}
              </select>
            </label>
            <input value={draft.name} onChange={(event) => setDraft((current) => ({ ...current, name: event.target.value }))} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" placeholder="方向名称" />
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <input value={draft.audience_segment} onChange={(event) => setDraft((current) => ({ ...current, audience_segment: event.target.value }))} className="rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" placeholder="受众" />
              <input value={draft.scenario} onChange={(event) => setDraft((current) => ({ ...current, scenario: event.target.value }))} className="rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" placeholder="场景" />
              <select value={draft.marketing_objective} onChange={(event) => setDraft((current) => ({ ...current, marketing_objective: event.target.value }))} className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500">
                {marketingObjectiveOptions.map((option) => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </select>
              <input value={draft.channel} onChange={(event) => setDraft((current) => ({ ...current, channel: event.target.value }))} className="rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" placeholder="渠道" />
            </div>
            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-500">复盘备注</span>
              <textarea value={draft.notes} onChange={(event) => setDraft((current) => ({ ...current, notes: event.target.value }))} rows={8} className="w-full resize-none rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" />
            </label>
            {saveError && <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">{saveError}</div>}
            <button disabled={saving || loading || !offerId} className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-all duration-200 hover:bg-blue-700 disabled:opacity-50">
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              保存并查看商品方向
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

function StateBox({ text, tone = "empty" }: { text: string; tone?: "empty" | "error" }) {
  return (
    <div className={`rounded-xl border p-10 text-center text-sm ${tone === "error" ? "border-red-100 bg-red-50 text-red-700" : "border-dashed border-slate-300 bg-white text-slate-500"}`}>
      {text}
    </div>
  );
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="text-xs font-semibold text-slate-500">{label}</div>
      <div className="mt-2 text-2xl font-bold text-slate-900">{value}</div>
    </div>
  );
}

function DirectionCard({ icon, label, value, tone }: { icon: React.ReactNode; label: string; value: number; tone: "amber" | "blue" | "emerald" }) {
  const toneClass = {
    amber: "bg-amber-50 text-amber-700",
    blue: "bg-blue-50 text-blue-700",
    emerald: "bg-emerald-50 text-emerald-700",
  }[tone];
  return (
    <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
        <span className={`rounded-lg p-2 ${toneClass}`}>{icon}</span>
        {label}
      </div>
      <div className="text-xl font-bold text-slate-900">{value}</div>
    </div>
  );
}
