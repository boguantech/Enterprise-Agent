"use client";

import NumberFlow, { type Format } from "@number-flow/react";
import { motion, useInView } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { T_BASE, VIEWPORT_ONCE, fadeUp } from "@/landing/lib/motion";
import { Container, Eyebrow, Section } from "@/landing/components/ui/primitives";
import { useI18n } from "@/landing/lib/i18n/provider";
import { cn } from "@/landing/lib/utils";
import {
  IngestCanvas,
  ProduceCanvas,
  ReflowCanvas,
  StrategyCanvas,
} from "./workbench-canvases";

/* ============================================================================
   copy.md §6 工作台沉浸演示 — scrollytelling 方案
   ----------------------------------------------------------------------------
   分工: 滚动定「第几步」, 篇内自动演「一段真实操作」。

   ⚠ 四步各自一种形态, 不再共用一个「字段 + 按钮」模板 ——
     四种操作性质本来就不同, 硬套同一模板会让每步都像在填同一张表:
       01 入库 (逐条吸入 + 计数)
       02 写字 (先出骨架, 再逐行逐字填入 —— 唯一使用打字机的一步)
       03 排版 (双卡并列, 按渠道风格成型)
       04 读数 (折线逐段画出 + 数字沿曲线上沿跳动)

   ⚠ 第四步是「成效回流」而非「营销发送」: 四步由此闭合成环
     (沉淀 → 生成 → 生产 → 回流 → 再沉淀), 与 Hero 学习闭环、§4 真环互相印证。
     用词对齐代码: reports 页用「发布回流 / 实际互动率 / 预测 vs 实际」。

   ⚠ scrollytelling spec 红线, 逐条遵守:
     · 用 IntersectionObserver 触发离散状态, 禁止在 scroll 里连续 scrub
     · 只动 transform / opacity, 不改 top/width/height 等布局属性
     · 一次一个焦点: 每步只演一段操作
     · 真实数值以文本常驻 DOM (读屏 / SEO 可读)
     · reduced-motion 下瞬时落到终态, 无补间、无逐字
   ========================================================================== */

const STEPS = [
  { no: 1, title: "step1", body: "step1Body" },
  { no: 2, title: "step2", body: "step2Body" },
  { no: 3, title: "step3", body: "step3Body" },
  { no: 4, title: "step4", body: "step4Body" },
] as const;

const STEP_NUMBER_FORMAT: Format = {
  minimumIntegerDigits: 2,
  useGrouping: false,
};

/** 按当前激活步骤渲染对应画布 */
function StepCanvas({ index, active }: { index: number; active: boolean }) {
  if (index === 0) return <IngestCanvas active={active} />;
  if (index === 1) return <StrategyCanvas active={active} />;
  if (index === 2) return <ProduceCanvas active={active} />;
  return <ReflowCanvas active={active} />;
}

export function Workbench() {
  const { t } = useI18n();
  const [active, setActive] = useState(0);

  return (
    <Section id="workbench">
      <Container>
        <div className="md:grid md:grid-cols-2 md:gap-14">
          {/* ---------- 左半区: 标题 + Sticky 画布 (桌面) ---------- */}
          <div className="md:sticky md:top-24 md:h-fit md:self-start">
            <motion.div
              variants={fadeUp}
              initial="hidden"
              whileInView="show"
              viewport={VIEWPORT_ONCE}
            >
              <Eyebrow>{t("wbEyebrow")}</Eyebrow>
              <h2 className="mt-5 text-3xl font-bold leading-tight tracking-tight md:text-4xl">
                {t("wbH2a")}
                <br />
                {t("wbH2b")}
              </h2>
              <p className="mt-5 leading-relaxed text-muted-foreground">
                {t("wbLead")}
              </p>
            </motion.div>

            <div className="mt-8 hidden md:block">
              <Console active={active} />
            </div>
          </div>

          {/* ---------- 右半区: 移动端置顶画布 + 步骤 ---------- */}
          <div>
            {/*
              移动端把画布 sticky 到顶部, 与步骤同列 —— 否则画布会先滚走,
              自动演示在手机上等于看不到。
              spec: 「移动端 sticky 画布置顶, 文字在下方; 绝不让画布挤掉文字」
              该副本 aria-hidden: 真实数值由桌面副本与步骤正文承载, 避免读屏重复。
            */}
            <div
              aria-hidden
              className="sticky top-16 z-20 -mx-6 mb-8 bg-background/95 px-6 pb-4 pt-3 backdrop-blur-sm md:hidden"
            >
              <Console active={active} />
            </div>

            <ol>
              {STEPS.map((step, i) => (
                <StepBlock
                  key={step.no}
                  step={step}
                  index={i}
                  isActive={active === i}
                  onEnter={setActive}
                />
              ))}
            </ol>
          </div>
        </div>
      </Container>
    </Section>
  );
}

/** 每个 step 用独立 IntersectionObserver 触发离散状态切换 */
function StepBlock({
  step,
  index,
  isActive,
  onEnter,
}: {
  step: (typeof STEPS)[number];
  index: number;
  isActive: boolean;
  onEnter: (i: number) => void;
}) {
  const ref = useRef<HTMLLIElement>(null);
  const { t } = useI18n();
  // rootMargin 对齐 spec 建议的 -45% / -45%: 元素抵达视口中带时才激活
  const inView = useInView(ref, { margin: "-45% 0px -45% 0px" });

  useEffect(() => {
    if (inView) onEnter(index);
  }, [inView, index, onEnter]);

  return (
    <li
      /* 窄屏收紧: 原 70vh 会让四步之间空出大片留白 */
      ref={ref}
      className="flex min-h-[42vh] flex-col justify-center md:min-h-[80vh]"
    >
      <motion.div
        /* 仅动 opacity —— 不改布局属性 */
        animate={{ opacity: isActive ? 1 : 0.4 }}
        transition={T_BASE}
        className={cn(
          "border-l-token py-4 pl-5 md:py-5 md:pl-6",
          isActive ? "border-token-strong" : "",
        )}
        style={{ borderLeftColor: isActive ? "var(--primary)" : undefined }}
      >
        <span className="font-mono text-sm font-semibold text-primary">
          STEP{" "}
          <NumberFlow
            value={step.no}
            format={STEP_NUMBER_FORMAT}
            animated={false}
          />
        </span>
        <h3 className="mt-2 text-2xl font-bold tracking-tight md:text-3xl">
          {t(step.title)}
        </h3>
        {/* 正文行宽收敛在 40ch 内 (spec 要求) */}
        <p className="mt-3 max-w-[40ch] leading-relaxed text-muted-foreground">
          {t(step.body)}
        </p>
      </motion.div>
    </li>
  );
}

/**
 * 操作台外壳 —— 头部进度 + 当前步骤画布。
 * 画布用 key={active} 强制重挂载, 使每步的动画序列从头开始 (滚回去会重播)。
 */
function Console({ active }: { active: number }) {
  const step = STEPS[active];
  const { t } = useI18n();

  return (
    <div className="border-token bg-surface p-4 shadow-token-lg rounded-token md:p-5">
      {/* 任务头: 当前在第几步 */}
      <div className="flex items-center justify-between gap-3 border-b-token pb-3">
        <p className="font-mono text-[0.7rem] uppercase tracking-[0.2em] text-muted-foreground">
          <NumberFlow value={step.no} format={STEP_NUMBER_FORMAT} trend={1} />{" "}
          {t(step.title)}
        </p>
        <div aria-hidden className="flex gap-1">
          {STEPS.map((s, i) => (
            <motion.span
              key={s.no}
              animate={{ opacity: i <= active ? 1 : 0.25 }}
              transition={T_BASE}
              className={cn(
                "h-1 w-4 rounded-token-sm",
                i <= active ? "bg-primary" : "bg-token-strong",
              )}
            />
          ))}
        </div>
      </div>

      <div className="mt-4">
        <StepCanvas key={active} index={active} active />
      </div>
    </div>
  );
}
