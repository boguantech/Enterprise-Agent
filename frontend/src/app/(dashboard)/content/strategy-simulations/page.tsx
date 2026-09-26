"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  ChevronRight,
  Loader2,
  RefreshCw,
  Search,
  TrendingUp,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { creationsApi, type CreationResponse } from "@/lib/api/creations";
import { offersApi, type OfferResponse } from "@/lib/api/offers";
import { contentTypeLabel } from "@/lib/content-labels";
import {
  strategySimulationsApi,
  type RankedCreation,
  type StrategyLearningStatus,
  type StrategySimulationReview,
} from "@/lib/api/strategy-simulations";

const PLATFORM_OPTIONS = [
  { value: "douyin", label: "抖音" },
  { value: "xiaohongshu", label: "小红书" },
  { value: "bilibili", label: "B站" },
  { value: "kuaishou", label: "快手" },
];

const verdictLabel: Record<string, string> = {
  recommended: "建议通过",
  needs_adjustment: "建议调整",
  not_recommended: "不建议发布",
};

const verdictClass: Record<string, string> = {
  recommended: "bg-emerald-50 text-emerald-700 border-emerald-100",
  needs_adjustment: "bg-amber-50 text-amber-700 border-amber-100",
  not_recommended: "bg-red-50 text-red-700 border-red-100",
};

const reviewStatusLabel: Record<string, string> = {
  pending: "等待执行",
  running: "正在仿真",
  completed: "评审完成",
  failed: "仿真失败",
};

function formatScore(value?: number | null) {
  if (typeof value !== "number" || Number.isNaN(value)) return "-";
  return value.toFixed(3);
}

function formatPlatformRoi(value: unknown) {
  if (typeof value === "number") return formatScore(value);
  if (!value || typeof value !== "object") return "-";
  const data = value as Record<string, unknown>;
  const roi = typeof data.roi === "number" ? `ROI ${formatScore(data.roi)}` : null;
  const revenue = typeof data.revenue === "number" ? `营收 ${Math.round(data.revenue).toLocaleString("zh-CN")}` : null;
  const cost = typeof data.cost === "number" ? `成本 ${Math.round(data.cost).toLocaleString("zh-CN")}` : null;
  return [roi, revenue, cost].filter(Boolean).join(" / ") || "-";
}

function formatTime(value?: string | null) {
  if (!value) return "尚未更新";
  return new Date(value).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function normalizePlatformValue(value?: string | null) {
  const text = (value || "").trim().toLowerCase();
  if (!text) return "";
  return { xiaohongshu: "xhs", rednote: "xhs", 小红书: "xhs" }[text] || text;
}

function platformDisplayLabel(value: string) {
  const normalized = normalizePlatformValue(value);
  return PLATFORM_OPTIONS.find((item) => normalizePlatformValue(item.value) === normalized)?.label ?? "其他平台";
}

function getCreationText(creation: CreationResponse) {
  return (
    creation.title +
    " " +
    (creation.body || creation.script || creation.content || "") +
    " " +
    (creation.source_app || "")
  ).toLowerCase();
}

export default function StrategySimulationsPage() {
  const [offers, setOffers] = useState<OfferResponse[]>([]);
  const [creations, setCreations] = useState<CreationResponse[]>([]);
  const [selectedOfferId, setSelectedOfferId] = useState("");
  const [selectedCreationId, setSelectedCreationId] = useState("");
  const [platform, setPlatform] = useState(PLATFORM_OPTIONS[0].value);
  const [query, setQuery] = useState("");
  const [reviews, setReviews] = useState<StrategySimulationReview[]>([]);
  const [learningStatus, setLearningStatus] = useState<StrategyLearningStatus | null>(null);
  const [ranked, setRanked] = useState<RankedCreation[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshingReview, setRefreshingReview] = useState(false);
  const [loadingScope, setLoadingScope] = useState(false);
  const [error, setError] = useState("");

  const selectedOffer = offers.find((offer) => offer.id === selectedOfferId) || null;
  const selectedCreation = creations.find((creation) => creation.id === selectedCreationId) || null;
  const latestReview = reviews[0] || null;
  const reviewInFlight = latestReview?.status === "pending" || latestReview?.status === "running";

  const visibleCreations = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return creations
      .filter((creation) => !selectedOfferId || creation.offer_id === selectedOfferId)
      .filter((creation) => !needle || getCreationText(creation).includes(needle))
      .slice(0, 30);
  }, [creations, query, selectedOfferId]);

  const loadInitial = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [offerPage, creationPage] = await Promise.all([
        offersApi.list({ page: 1, page_size: 50 }),
        creationsApi.list({ page: 1, page_size: 50 }),
      ]);
      setOffers(offerPage.items);
      setCreations(creationPage.items);
      const firstCreation = creationPage.items[0];
      setSelectedCreationId((current) => current || firstCreation?.id || "");
    } catch {
      setError("当前数据读取失败，请稍后重试或联系管理员");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadReview = useCallback(async (creationId: string) => {
    if (!creationId) {
      setReviews([]);
      return;
    }
    try {
      const list = await strategySimulationsApi.listReviews(creationId);
      setReviews(list);
    } catch {
      setReviews([]);
    }
  }, []);

  const loadScope = useCallback(async (offerId: string, targetPlatform: string) => {
    if (!offerId) {
      setLearningStatus(null);
      setRanked([]);
      return;
    }
    setLoadingScope(true);
    try {
      const [status, rankedCreations] = await Promise.all([
        strategySimulationsApi.learningStatus({ offer_id: offerId, platform: targetPlatform }),
        strategySimulationsApi.rankedCreations({ offer_id: offerId, platform: targetPlatform }),
      ]);
      setLearningStatus(status);
      setRanked(rankedCreations);
    } catch {
      setLearningStatus(null);
      setRanked([]);
    } finally {
      setLoadingScope(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadInitial();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadInitial]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadReview(selectedCreationId);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadReview, selectedCreationId]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadScope(selectedOfferId, platform);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadScope, selectedOfferId, platform]);

  useEffect(() => {
    if (!selectedCreationId || !reviewInFlight) return;
    const timer = window.setInterval(() => {
      void loadReview(selectedCreationId);
      if (selectedOfferId) void loadScope(selectedOfferId, platform);
    }, 2000);
    return () => window.clearInterval(timer);
  }, [loadReview, loadScope, platform, reviewInFlight, selectedCreationId, selectedOfferId]);

  const handleOfferChange = (offerId: string) => {
    setSelectedOfferId(offerId);
    const nextCreation = offerId
      ? creations.find((creation) => creation.offer_id === offerId)
      : creations[0];
    setSelectedCreationId(nextCreation?.id || "");
  };

  const handleRefreshReview = async () => {
    if (!selectedCreationId) return;
    setRefreshingReview(true);
    setError("");
    try {
      const review = await strategySimulationsApi.createReview({
        creation_id: selectedCreationId,
        refresh: latestReview?.status === "completed" || latestReview?.status === "failed",
      });
      setReviews((current) => [review, ...current.filter((item) => item.id !== review.id)]);
      if (selectedOfferId) await loadScope(selectedOfferId, platform);
    } catch {
      setError("仿真评审未完成，仿真服务暂不可用，请稍后重试");
    } finally {
      setRefreshingReview(false);
    }
  };

  const normalizedPlatform = normalizePlatformValue(learningStatus?.platform || platform);
  const platformSampleCount =
    learningStatus?.platform_sample_count ?? learningStatus?.platform_sample_counts?.[normalizedPlatform] ?? 0;
  const platformMultiplier =
    learningStatus?.platform_multiplier ?? learningStatus?.platform_multipliers?.[normalizedPlatform] ?? 1;
  const totalSampleCount = learningStatus?.sample_count ?? 0;
  const threshold = learningStatus?.threshold ?? 20;
  const platformLearningActive = Boolean(
    learningStatus?.platform_learning_active ?? (learningStatus?.learning_active && platformSampleCount > 0)
  );
  const learningHint = platformLearningActive
    ? `平台样本 ${platformSampleCount} 条，校准权重已生效`
    : learningStatus?.learning_active
      ? "商品总样本已达阈值，但当前平台暂无有效样本，展示排序使用 Oransim 原始 ROI"
      : `总样本阈值 ${threshold} 条，当前仍处于冷启动，展示排序使用 Oransim 原始 ROI`;

  return (
    <div className="space-y-6">
      <div className="border-b border-slate-200 pb-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2">
            <Activity className="w-6 h-6 text-blue-600" />
            策略仿真
          </h1>
          <p className="mt-1 text-sm leading-6 text-slate-500">
            复用 Oransim 预测、发布回填和 ROI 学习权重，辅助内容发布前评审与后续展示排序
          </p>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-100 text-red-700 rounded-xl px-4 py-3 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="bg-white rounded-xl border border-slate-200 p-10 text-center text-sm text-slate-400">
          <Loader2 className="w-5 h-5 animate-spin mx-auto mb-2" />
          正在读取策略数据
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            <section className="lg:col-span-4 bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-4">
              <div>
                <h2 className="text-sm font-bold text-slate-800">评审范围</h2>
                <p className="text-xs text-slate-400 mt-1">选择商品、平台和需要评审的创作内容</p>
              </div>

              <label className="block space-y-1.5">
                <span className="text-xs font-medium text-slate-500">商品/服务</span>
                <NativeSelect
                  value={selectedOfferId}
                  onChange={(event) => handleOfferChange(event.target.value)}
                  className="w-full text-sm border border-slate-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 bg-white"
                >
                  <option value="">全部商品/服务</option>
                  {offers.map((offer) => (
                    <option key={offer.id} value={offer.id}>
                      {offer.name}
                    </option>
                  ))}
                </NativeSelect>
              </label>

              <label className="block space-y-1.5">
                <span className="text-xs font-medium text-slate-500">平台</span>
                <NativeSelect
                  value={platform}
                  onChange={(event) => setPlatform(event.target.value)}
                  className="w-full text-sm border border-slate-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 bg-white"
                >
                  {PLATFORM_OPTIONS.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </NativeSelect>
              </label>

              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="搜索标题或内容"
                  className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                />
              </div>

              <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
                {visibleCreations.length === 0 ? (
                  <div className="border border-dashed border-slate-200 rounded-xl p-4 text-center text-xs text-slate-400">
                    当前范围暂无创作内容
                  </div>
                ) : (
                  visibleCreations.map((creation) => (
                    <button
                      key={creation.id}
                      onClick={() => setSelectedCreationId(creation.id)}
                      className={`w-full text-left rounded-xl border p-3 transition-all ${
                        selectedCreationId === creation.id
                          ? "border-blue-200 bg-blue-50"
                          : "border-slate-200 bg-white hover:border-blue-100 hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-slate-800 line-clamp-2" title={creation.title}>{creation.title}</p>
                          <p data-testid="creation-type-label" className="text-[11px] text-slate-400 mt-1">{contentTypeLabel(creation.content_type)}</p>
                        </div>
                        <ChevronRight className="w-4 h-4 text-slate-300 shrink-0 mt-1" />
                      </div>
                    </button>
                  ))
                )}
              </div>
            </section>

            <section className="lg:col-span-8 space-y-5">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4">
                  <p className="text-[11px] font-bold text-slate-400 uppercase">样本数</p>
                  <p className="text-2xl font-bold text-slate-800 mt-1 tabular-nums">{platformSampleCount}</p>
                    <p className="text-xs text-slate-400 mt-1">平台样本 / 商品总样本 {totalSampleCount}，启用阈值 {threshold}</p>
                </div>
                <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4">
                  <p className="text-[11px] font-bold text-slate-400 uppercase">平台权重</p>
                  <p className="text-2xl font-bold text-slate-800 mt-1 tabular-nums">{platformMultiplier.toFixed(3)}</p>
                  <p className="text-xs text-slate-400 mt-1">{platformLearningActive ? "平台级学习已激活" : "使用 Oransim 原始 ROI"}</p>
                </div>
                <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4">
                  <p className="text-[11px] font-bold text-slate-400 uppercase">更新时间</p>
                  <p className="text-sm font-semibold text-slate-800 mt-2">{formatTime(learningStatus?.computed_at)}</p>
                  <p className="text-xs text-slate-400 mt-1">最近指标 {formatTime(learningStatus?.last_metrics_at)}</p>
                </div>
              </div>
              <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-xs leading-6 text-blue-800">
                    商品级学习在有效 ROI 样本达到 {threshold} 条后才激活；平台级校准还要求当前平台有有效样本；{learningHint}
              </div>

              <div className="bg-white rounded-xl border border-slate-200 shadow-sm">
                <div className="p-4 border-b border-slate-100 flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="text-sm font-bold text-slate-800">仿真评审</h2>
                    <p className="text-xs text-slate-400 mt-1 truncate" title={selectedCreation?.title || undefined}>
                          {selectedCreation?.title || "请选择一条创作内容"}
                    </p>
                  </div>
                  <Button
                    onClick={handleRefreshReview}
                    disabled={!selectedCreationId || refreshingReview || reviewInFlight}
                    className="bg-blue-600 text-white hover:bg-blue-700"
                  >
                    {refreshingReview ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
                    {refreshingReview
                      ? "正在提交"
                      : reviewInFlight
                        ? "仿真进行中"
                        : latestReview
                          ? "重新评审"
                          : "开始仿真"}
                  </Button>
                </div>

                <div className="p-4">
                  {!latestReview ? (
                        <div className="border border-dashed border-slate-200 rounded-xl p-6 text-center">
                          <p className="text-sm font-medium text-slate-700">当前内容尚未仿真</p>
                      <p className="text-xs text-slate-400 mt-1">点击开始仿真后，任务会在后台运行；离开或刷新页面不会中断</p>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
                      <div className="md:col-span-5 space-y-3">
                        <span className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-bold ${reviewInFlight ? "bg-slate-50 text-slate-600 border-slate-200" : verdictClass[latestReview.verdict || ""] || "bg-slate-50 text-slate-600 border-slate-200"}`}>
                          {reviewInFlight
                            ? reviewStatusLabel[latestReview.status] || latestReview.status
                            : verdictLabel[latestReview.verdict || ""] || reviewStatusLabel[latestReview.status] || latestReview.status}
                        </span>
                        <p className="text-sm text-slate-700 leading-6">
                          {latestReview.verdict_reason || latestReview.error_message ||
                            (reviewInFlight ? "仿真任务已提交，页面会自动刷新进度" : "评审已保存")}
                        </p>
                        <div className="text-xs text-slate-400">风险等级：{latestReview.risk_level || "-"}</div>
                      </div>
                      <div className="md:col-span-7 grid grid-cols-2 gap-3">
                        <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                          <p className="text-[11px] text-slate-400">原始预测分</p>
                          <p className="text-xl font-bold text-slate-800 tabular-nums">{formatScore(latestReview.raw_score)}</p>
                        </div>
                        <div className="rounded-xl border border-blue-100 bg-blue-50 p-3">
                          <p className="text-[11px] text-blue-500">校准展示分</p>
                          <p className="text-xl font-bold text-blue-700 tabular-nums">{formatScore(latestReview.adjusted_score)}</p>
                        </div>
                        <div className="col-span-2 rounded-xl border border-slate-100 bg-white p-3">
                          <p className="text-[11px] text-slate-400 mb-2">平台 ROI</p>
                          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                            {Object.entries(latestReview.per_platform_roi || {}).slice(0, 8).map(([key, value]) => (
                              <div key={key} className="rounded-lg bg-slate-50 px-2 py-1.5">
                                    <p className="text-[10px] text-slate-400 truncate">{platformDisplayLabel(key)}</p>
                                <p className="text-xs font-semibold text-slate-700 truncate" title={formatPlatformRoi(value)}>{formatPlatformRoi(value)}</p>
                              </div>
                            ))}
                            {Object.keys(latestReview.per_platform_roi || {}).length === 0 && (
                              <p className="text-xs text-slate-400">暂无平台拆分</p>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 shadow-sm">
                <div className="p-4 border-b border-slate-100 flex items-center justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-bold text-slate-800 flex items-center gap-2">
                      <TrendingUp className="w-4 h-4 text-blue-600" />
                      展示排序
                    </h2>
                    <p className="text-xs text-slate-400 mt-1">
                          {selectedOffer?.name || "全部商品/服务"} · {PLATFORM_OPTIONS.find((item) => item.value === platform)?.label}
                    </p>
                  </div>
                  {loadingScope && <Loader2 className="w-4 h-4 text-slate-400 animate-spin" />}
                </div>

                <div className="divide-y divide-slate-100">
                  {ranked.length === 0 ? (
                        <div className="p-6 text-center text-sm text-slate-400">当前范围暂无可排序的创作内容</div>
                  ) : (
                    ranked.slice(0, 8).map((item, index) => (
                      <div key={item.creation_id} className="p-4 flex items-center gap-3">
                        <span className="w-7 h-7 rounded-lg bg-slate-100 text-slate-600 font-bold text-xs flex items-center justify-center shrink-0">
                          {index + 1}
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="text-sm font-semibold text-slate-800 truncate" title={item.title}>{item.title}</p>
                          <p className="text-xs text-slate-400 mt-0.5">{item.rank_reason}</p>
                        </div>
                        <div className="text-right shrink-0">
                          <p className="text-sm font-bold text-slate-800 tabular-nums">{formatScore(item.adjusted_score)}</p>
                              <p className="text-[11px] text-slate-400 tabular-nums">原始分 {formatScore(item.raw_score)}</p>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </section>
          </div>

        </>
      )}
    </div>
  );
}
