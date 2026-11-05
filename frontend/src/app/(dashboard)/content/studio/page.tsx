"use client";

import { useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { BookOpen, FileText, Lightbulb, Sparkles, Video } from "lucide-react";
import useSWR from "swr";

import { NativeSelect } from "@/components/ui/native-select";
import {
  StrategyContextCard,
  TextStudioRealPage,
  TopicContextPreviewCard,
  TopicStudioRealPage,
  useStudioBase,
} from "../_components/studio-real-pages";
import { appsApi } from "@/lib/api/apps";
import type { TopicPlanResponse } from "@/lib/api/topic-plans";

/**
 * 创作台：把「选题 → 内容 → 脚本」串成一条可回退的流水线，并保留「上下文」页签。
 *
 * 四个页签都原地切换、不跳页：
 * - 选题 / 内容 / 脚本直接复用原有工作室组件（embedded 模式）
 * - 上下文完整展示商品资料、知识/素材计数、品牌语气与偏好记忆，不做简化
 * 数据仍按原契约写入 topic_plans / creations，不改后端；独立路由仍可用。
 */

type StepKey = "topic" | "article" | "script" | "context";

const STEPS: Array<{ key: StepKey; index: number; label: string; icon: typeof FileText }> = [
  { key: "topic", index: 1, label: "选题", icon: Lightbulb },
  { key: "article", index: 2, label: "内容", icon: FileText },
  { key: "script", index: 3, label: "脚本", icon: Video },
];

/** 上下文是参考页签，不参与流水线编号，固定在步骤条最右侧。 */
const CONTEXT_STEP = { key: "context" as const, label: "上下文", icon: BookOpen };

function WizardNotice({
  title,
  detail,
  tone = "empty",
}: {
  title: string;
  detail?: string;
  tone?: "empty" | "error";
}) {
  return (
    <div
      className={`rounded-xl border p-6 text-sm ${
        tone === "error" ? "border-rose-200 bg-rose-50 text-rose-700" : "border-slate-200 bg-white text-slate-500"
      }`}
    >
      <div className="font-semibold">{title}</div>
      {detail ? <div className="mt-1 text-xs opacity-80">{detail}</div> : null}
    </div>
  );
}

export default function StudioWizardPage() {
  const base = useStudioBase();
  const searchParams = useSearchParams();
  const initialStep = searchParams.get("step");
  const [step, setStep] = useState<StepKey>(
    initialStep === "2" ? "article" : initialStep === "3" ? "script" : initialStep === "4" ? "context" : "topic",
  );
  const [seed, setSeed] = useState<{ planId: string; text: string } | null>(null);

  // 上下文页签的数据：与原来左栏完全同源，不做简化。
  const contextPreview = useSWR(
    base.selectedOfferId ? ["wizard-context", base.selectedOfferId, base.strategyUnitId] : null,
    ([, offerId, strategyId]) =>
      appsApi.topicContextPreview({
        offer_id: offerId as string,
        strategy_unit_id: (strategyId as string) || null,
        surface: "topic",
      }),
  );

  const activeIndex = useMemo(
    () => (step === "context" ? 0 : STEPS.find((item) => item.key === step)?.index ?? 1),
    [step],
  );

  const handleUseTopic = (plan: TopicPlanResponse, target: "article" | "script") => {
    setSeed({
      planId: plan.id,
      text: [plan.title, plan.hook].filter(Boolean).join("\n\n"),
    });
    setStep(target === "script" ? "script" : "article");
  };

  return (
    <div className="mx-auto max-w-[1680px] space-y-4 px-0">
      <div className="rounded-[22px] border border-slate-200 bg-white px-5 py-3 shadow-sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <div className="mb-1 flex items-center gap-3">
              <h1 className="flex items-center gap-2 truncate text-2xl font-bold tracking-tight text-slate-900">
                <Sparkles className="h-6 w-6 text-blue-600" />
                <span>创作台</span>
              </h1>
            </div>
            <p className="ml-8 hidden text-sm leading-6 text-slate-500 xl:block">
              选题 → 内容 → 脚本一条流水线；每一步都可单独使用，产物自动进入历史记录
            </p>
          </div>
          <div className="grid min-w-0 grid-cols-1 gap-3 md:grid-cols-[auto_minmax(13rem,1fr)_auto_minmax(12rem,1fr)] md:items-center lg:w-[58%] xl:w-[620px]">
            <label className="grid min-w-0 grid-cols-[3rem_1fr] items-center gap-2 md:contents">
              <span className="shrink-0 whitespace-nowrap text-sm font-semibold text-slate-500">商品</span>
              <NativeSelect
                value={base.selectedOfferId}
                disabled={base.offersLoading || base.offers.length === 0}
                onChange={(event) => base.changeOffer(event.target.value)}
                className="min-w-0 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50"
              >
                <option value="" disabled hidden>选择商品</option>
                {base.offers.map((offer) => (
                  <option key={offer.id} value={offer.id}>{offer.name}</option>
                ))}
              </NativeSelect>
            </label>
            <label className="grid min-w-0 grid-cols-[3rem_1fr] items-center gap-2 md:contents">
              <span className="shrink-0 whitespace-nowrap text-sm font-semibold text-slate-500">方向</span>
              <NativeSelect
                value={base.strategyUnitId}
                disabled={base.strategiesLoading || !base.selectedOfferId}
                onChange={(event) => base.setStrategyUnitId(event.target.value)}
                className="min-w-0 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50"
              >
                <option value="">不绑定创作方向</option>
                {base.strategies.map((unit) => (
                  <option key={unit.id} value={unit.id}>{unit.name}</option>
                ))}
              </NativeSelect>
            </label>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 shadow-sm">
        {STEPS.map((item) => {
          const Icon = item.icon;
          const active = item.key === step;
          const done = item.index < activeIndex;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => setStep(item.key)}
              className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm transition-colors ${
                active
                  ? "bg-blue-700 text-white"
                  : done
                    ? "border border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100"
                    : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              <span className={`flex size-5 items-center justify-center rounded-full text-[11px] font-bold ${active ? "bg-white/20" : "bg-slate-100 text-slate-500"}`}>
                {item.index}
              </span>
              <Icon className="size-3.5" />
              {item.label}
            </button>
          );
        })}
        <div className="ml-auto flex flex-wrap items-center gap-3">
          {seed ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs text-emerald-700">
              <BookOpen className="size-3" />
              已带入选题
            </span>
          ) : null}
          <button
            type="button"
            onClick={() => setStep("context")}
            className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm transition-colors ${
              step === "context"
                ? "bg-blue-700 text-white"
                : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            <CONTEXT_STEP.icon className="size-3.5" />
            {CONTEXT_STEP.label}
          </button>
        </div>
      </div>

      {base.offersError ? (
        <WizardNotice title="商品列表读取失败" detail={base.offersError} tone="error" />
      ) : base.offersLoading ? (
        <WizardNotice title="正在加载当前工作空间商品" />
      ) : base.offers.length === 0 ? (
        <WizardNotice title="暂无可用商品" detail="请先在商品页面创建商品，创作台会围绕真实商品生成内容" />
      ) : step === "topic" ? (
        <TopicStudioRealPage embedded hideContextRail providedBase={base} onUseTopic={handleUseTopic} />
      ) : step === "article" ? (
        <TextStudioRealPage
          key={`article-${seed?.planId ?? "empty"}`}
          mode="article"
          embedded
          hideContextRail
          showPublishAction
          providedBase={base}
          initialTopic={seed?.text}
          initialTopicPlanId={seed?.planId}
        />
      ) : step === "script" ? (
        <TextStudioRealPage
          key={`script-${seed?.planId ?? "empty"}`}
          mode="script"
          embedded
          hideContextRail
          showPublishAction
          providedBase={base}
          initialTopic={seed?.text}
          initialTopicPlanId={seed?.planId}
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <StrategyContextCard
            offer={base.selectedOffer}
            strategy={base.selectedStrategy}
            preview={contextPreview.data}
          />
          <TopicContextPreviewCard
            preview={contextPreview.data}
            loading={contextPreview.isLoading}
            error={contextPreview.error}
          />
        </div>
      )}
    </div>
  );
}
