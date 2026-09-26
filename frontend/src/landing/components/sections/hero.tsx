"use client";
import Link from "next/link";

import { motion, useReducedMotion } from "framer-motion";
import { Fragment, useEffect, useState } from "react";
import { T_SLOW, fadeUp, stagger } from "@/landing/lib/motion";
import { Button, Container, Eyebrow, Section } from "@/landing/components/ui/primitives";
import { useI18n } from "@/landing/lib/i18n/provider";
import { cn } from "@/landing/lib/utils";
import { NEXT_STEP_URL } from "@/landing/lib/links";

/* 打字机三句已移入词典 (heroH1a/b/c), 随语言切换;
   最长句在组件内实时计算 (英文长度与中文不同, 不能用模块级常量)。 */

const TYPE_MS = 50; // copy.md: 匀速机械式（每字50ms）
const HOLD_MS = 2200;

function useTypewriter(lines: string[], enabled: boolean) {
  const [idx, setIdx] = useState(0);
  const [len, setLen] = useState(0);
  const [erasing, setErasing] = useState(false);

  useEffect(() => {
    if (!enabled) return;
    const current = lines[idx];

    // 所有状态迁移一律放进 setTimeout 回调, 绝不在 effect 体内同步 setState,
    // 否则每敲一个字都会触发级联渲染。
    let delay: number;
    let advance: () => void;

    if (!erasing && len < current.length) {
      delay = TYPE_MS;
      advance = () => setLen((n) => n + 1);
    } else if (!erasing) {
      delay = HOLD_MS;
      advance = () => setErasing(true);
    } else if (len > 0) {
      delay = TYPE_MS / 2.5;
      advance = () => setLen((n) => n - 1);
    } else {
      // 擦除完毕, 切下一句
      delay = TYPE_MS;
      advance = () => {
        setErasing(false);
        setIdx((i) => (i + 1) % lines.length);
      };
    }

    const t = setTimeout(advance, delay);
    return () => clearTimeout(t);
  }, [enabled, erasing, idx, len, lines]);

  return { text: lines[idx].slice(0, len), typing: !erasing };
}

export function Hero() {
  const reduce = useReducedMotion();
  const { t } = useI18n();
  /* 打字机三句随语言切换 —— 从词典取, 不再用模块级常量 */
  const lines = [t("heroH1a"), t("heroH1b"), t("heroH1c")];
  const longest = lines.reduce((a, b) => (b.length > a.length ? b : a));
  const { text, typing } = useTypewriter(lines, !reduce);

  return (
    <Section id="top" className="pt-32 md:pt-40">
      <Container>
        <motion.div
          variants={stagger(0.1)}
          initial="hidden"
          animate="show"
          className="mx-auto max-w-3xl text-center"
        >
          <motion.div variants={fadeUp}>
            <Eyebrow>{t("heroEyebrow")}</Eyebrow>
          </motion.div>

          {/* 诚实性: 三句真实文案始终存在于 DOM, 供读屏与搜索引擎读取 */}
          <h1 className="sr-only">{lines.join(" ")}</h1>

          {/* 用最长文案的不可见副本撑开高度, 打字过程零布局抖动。
              比写死 min-h 更稳: 中文字宽随 style 字体变化, 固定高度会算错行数。 */}
          <motion.div variants={fadeUp} className="relative mt-5">
            <span
              aria-hidden
              className="invisible block text-3xl font-bold leading-[1.35] tracking-tight md:text-5xl"
            >
              {longest}
            </span>
            <p
              aria-hidden={!reduce}
              className="absolute inset-0 text-3xl font-bold leading-[1.35] tracking-tight md:text-5xl"
            >
              {reduce ? lines[0] : text}
              {!reduce && (
                <span
                  className={cn(
                    "ml-1 inline-block h-[0.95em] w-[0.09em] translate-y-[0.08em] bg-primary",
                    typing ? "animate-pulse-node" : "opacity-40",
                  )}
                />
              )}
            </p>
          </motion.div>

          {/* 副标题与 CTA 同行 —— CTA 不再另占一行, 为拓扑图省出垂直空间。
              ⚠ 间距拉大到 gap-9 (原 gap-5 过近): 副标题是长句, 与按钮贴太紧
                会让按钮像句子的一部分。同时给副标题留右侧内边距做视觉缓冲。 */}
          <motion.div
            variants={fadeUp}
            className="mx-auto mt-7 flex max-w-3xl flex-col items-center gap-5 sm:flex-row sm:justify-center sm:gap-9"
          >
            <p className="max-w-xl text-base leading-relaxed text-muted-foreground sm:pr-2 sm:text-left md:text-lg">
              {t("heroLead")}
            </p>
            <Button as={Link} href={NEXT_STEP_URL} size="lg" className="shrink-0">
              预约演示
            </Button>
          </motion.div>
        </motion.div>

        <PipelineGraph />
      </Container>
    </Section>
  );
}

/* ============================================================================
   copy.md §2 物理拓扑排版 — 中轴总线 + 五阶段标尺 + 双金字塔 (方案 S2-G)
   ----------------------------------------------------------------------------
   左侧五阶段标尺, 内容居中且宽度呈「宽-窄-宽」双金字塔包络:
     输入  [平台方法论] [企业资产]        100%
     理解  [知识抽取: 卖点/受众/场景…]     90%
     生成  [AI 多模态生成引擎: 六层prompt] 62%  ← 腰
     编辑  [文案][脚本][图片] / [审核][仿真]  90%
     发布  国内 4 · 出海 8                100%
                              ╰ 回流校准 ╯ 落在「策略仿真」卡上

   设计约束 (前两轮被否后确立):
   · 连线只走正交, 且用 CSS 边框而非 SVG 斜线 —— 边框天然轴对齐,
     不会因 preserveAspectRatio="none" 拉伸而角度错乱
   · 字号只用三档 (0.56 / 0.68 / 0.8rem), 不再逐处微调
   · 层级靠「阶段标尺 + 宽度包络」表达, 不靠满图箭头

   架构准确性 (全部经 reset 代码库核实):
   · 「理解」层真实存在: ai.py 的 _build_infer_knowledge_system_prompt
     把原始资料抽取为 KnowledgeItem 七类
   · 引擎内是 Composer 六层 prompt: 基底·平台·人格·目标·结构·品牌
   · 「审核确认」与「策略仿真」同为发布前闸门 (PublishingJob 三态机)
   · ⚠ 回流只指向【策略仿真】—— weight_multiplier 仅被 create_review()
     与 ranked_creations() 读取; script_composer.py 对其零读取。
     指向生成引擎是事实错误 (上一版的错), 指向知识库更是虚构。
   · ⚠ 不画 macro_cvr_lift 写回 Oransim: ADR 状态「已提议」, 未实现
   · ⚠ 不用「仿真归因」: `归因` 在 apps/ 源码出现 0 次
   ========================================================================== */

/* 三档字号 —— 本图只允许用这三个 */
const F_TITLE = "text-[0.8rem] font-bold";
const F_BODY = "text-[0.68rem]";
const F_META = "font-mono text-[0.56rem] tracking-[0.1em]";

const SOURCES = [
  {
    label: "平台方法论",
    items: ["写作人格", "平台规则"],
    owned: "platform" as const,
  },
  {
    label: "企业资产",
    items: ["品牌调性", "卖点", "受众", "素材"],
    owned: "tenant" as const,
  },
];

/** KnowledgeItem 七类 (frontend typeOptions 核实) */
const KNOWLEDGE = ["卖点", "受众", "场景", "痛点", "异议", "证据", "常见问题"];
/** Composer 六层 prompt (script_composer.py) */
const COMPOSER = ["基底", "平台", "人格", "目标", "结构", "品牌"];
/** 「图文」按要求统一改称「文案」(唯一例外: 图文海报 是后端 content_forms 的
    verbatim id 标签, 属专有名词, 不改) */
const OUTPUTS = ["文案", "短视频脚本", "图片"];
/** 发布前闸门: 审核确认在前, 策略仿真居最右 (回流落点) */
const GATES = ["审核确认", "策略仿真"];

/** region: zh — 取自 apps/platforms/*.md frontmatter */
const CH_CN = ["小红书", "公众号", "视频号", "抖音"];
/** region: en / global — 已按要求删除「博客」 */
const CH_GLOBAL = [
  "LinkedIn",
  "X",
  "Reddit",
  "TikTok",
  "YouTube",
  "Instagram",
  "Substack",
  "Discord",
];

/** 单个内容块: 标题 + 可选 chips */
function Node({
  title,
  chips,
  tone = "plain",
}: {
  title: string;
  chips?: readonly string[];
  tone?: "plain" | "accent" | "engine";
}) {
  return (
    <div
      className={cn(
        "border-token px-2.5 py-1.5 rounded-token-sm",
        tone === "engine" && "bg-primary shadow-token-glow",
        tone === "accent" && "bg-surface shadow-token-glow",
        tone === "plain" && "bg-surface-2 shadow-token-sm",
      )}
    >
      <p
        className={cn(
          F_TITLE,
          tone === "engine" ? "text-primary-foreground" : "text-foreground",
        )}
      >
        {title}
      </p>
      {chips && (
        <div className="mt-1 flex flex-wrap gap-1">
          {chips.map((c) => (
            <span
              key={c}
              className={cn(
                F_BODY,
                "border-token px-1.5 rounded-token-sm",
                tone === "engine"
                  ? "border-primary-foreground/30 text-primary-foreground/85"
                  : "bg-background text-muted-foreground",
              )}
            >
              {c}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

/** 渠道行: 国内 / 出海 同一行 */
function ChannelRow() {
  return (
    <div className="border-token bg-surface-2 px-2.5 py-1.5 shadow-token-sm rounded-token-sm">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className={cn(F_META, "font-semibold text-primary")}>国内</span>
        {CH_CN.map((c) => (
          <span key={c} className={F_BODY}>
            {c}
          </span>
        ))}
        <span aria-hidden className="h-3 w-px bg-token-strong/50" />
        <span className={cn(F_META, "font-semibold text-primary")}>出海</span>
        {CH_GLOBAL.map((c) => (
          <span key={c} className={F_BODY}>
            {c}
          </span>
        ))}
      </div>
    </div>
  );
}

/**
 * 阶段间的竖直下引 (正交, 纯 CSS) + 光点下行。
 * 删掉右侧回流轨后, 流动感由这里与 chip 点亮共同承担;
 * 逐段错开 delay, 形成自上而下依次注入的观感。
 */
function Drop({ delay = 0, reduce = false }: { delay?: number; reduce?: boolean }) {
  return (
    <span
      aria-hidden
      className="relative mx-auto block h-3.5 w-px overflow-hidden bg-token-strong/45"
    >
      {!reduce && (
        <span
          className="animate-flow-down absolute inset-x-0 top-0 block h-1/2 bg-primary"
          style={{ animationDelay: `${delay}s` }}
        />
      )}
    </span>
  );
}

/** 双金字塔宽度包络: 宽 → 窄(腰) → 宽。
    ⚠ 阶段名一律两字, 保证在标尺列内单行显示, 不折行。
    「处理」已按要求改称「编辑」。 */
const STAGES = [
  { tag: "输入", w: "w-full" },
  { tag: "理解", w: "w-[90%]" },
  { tag: "生成", w: "w-[62%]" },
  { tag: "编辑", w: "w-[90%]" },
  { tag: "发布", w: "w-full" },
] as const;

function PipelineGraph() {
  const reduce = useReducedMotion();

  const bodies = [
    <div key="in" className="grid grid-cols-2 gap-2">
      {SOURCES.map((s) => (
        <Node
          key={s.label}
          title={s.label}
          chips={s.items}
          tone={s.owned === "tenant" ? "accent" : "plain"}
        />
      ))}
    </div>,
    <Node key="know" title="知识抽取" chips={KNOWLEDGE} />,
    <Node key="gen" title="AI 多模态生成引擎" chips={COMPOSER} tone="engine" />,
    /* 编辑层: 同一层级内分两行 —— 上行三类产出物, 下行两道闸门。
       产出物在闸门之上 (先产出, 再过闸门), 且策略仿真居右下,
       回流轨的终点正好落在它身上。 */
    <div key="proc" className="space-y-1.5">
      <div className="grid grid-cols-3 gap-1.5">
        {OUTPUTS.map((o) => (
          <div
            key={o}
            className="flex items-center justify-center border-token bg-surface px-1 py-1.5 text-center shadow-token-sm rounded-token-sm"
          >
            <span className={F_BODY}>{o}</span>
          </div>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-1.5">
        {GATES.map((g) => (
          <div
            key={g}
            className="border-token bg-surface px-1.5 py-1 text-center shadow-token-glow rounded-token-sm"
          >
            <span className={cn(F_BODY, "font-semibold")}>{g}</span>
          </div>
        ))}
      </div>
    </div>,
    <ChannelRow key="ship" />,
  ];

  return (
    <motion.div
      initial={reduce ? undefined : { opacity: 0, y: 32 }}
      animate={reduce ? undefined : { opacity: 1, y: 0 }}
      transition={{ ...T_SLOW, delay: 0.25 }}
      className="relative mx-auto mt-14 max-w-3xl"
      role="img"
      aria-label="平台流水线：输入层由平台方法论与企业资产构成，经知识抽取理解为卖点、受众、场景等七类知识，驱动 AI 多模态生成引擎的六层提示词；产出文案、短视频脚本与图片，经审核确认与策略仿真两道发布前闸门，分发至国内四个与出海八个渠道；真实成效数据回流校准策略仿真的排序权重"
    >
      {/* 两列网格: 阶段标尺 | 内容(宽度包络)。
          ⚠ 原第三列「回流轨」已按要求整列删除 —— 那条线既没对齐任何卡片,
            也没真正连上策略仿真, 观感是悬空的。闭环语义交给 §4 的真圆环
            独家表达 (它有 pathLength 自绘 + 绕环光点, 是全站最强的闭环表现)。
          流动感改由层内微动效承担: chip 逐个点亮 + 阶段间光点下行。 */}
      <div className="grid grid-cols-[2.6rem_1fr] items-stretch">
        {STAGES.map((st, i) => (
          <Fragment key={st.tag}>
            {/* 左: 阶段标尺 —— 分段短竖线 + 节点交替, 形成 stepper,
                不是一整根连续长线, 也不与内容区边框重合。 */}
            <div className="relative flex items-center justify-end gap-1.5 pr-3">
              <span
                className={cn(
                  F_META,
                  "whitespace-nowrap text-muted-foreground",
                )}
              >
                {st.tag}
              </span>
              <span
                aria-hidden
                className="size-[5px] shrink-0 bg-primary rounded-token-sm animate-pulse-node"
                style={{ animationDelay: `${i * 0.3}s` }}
              />
            </div>

            {/* 中: 内容, 居中 + 宽度包络形成双金字塔 */}
            <div className="flex justify-center py-1">
              <div className={st.w}>{bodies[i]}</div>
            </div>

            {/* 阶段之间: 标尺分段线 | 内容下引光点 */}
            {i < STAGES.length - 1 && (
              <>
                <div aria-hidden className="flex justify-end pr-3">
                  <span className="mr-[1px] block h-6 w-px bg-token-strong/45" />
                </div>
                <div aria-hidden className="flex justify-center">
                  <Drop delay={i * 0.35} reduce={!!reduce} />
                </div>
              </>
            )}
          </Fragment>
        ))}
      </div>
    </motion.div>
  );
}

/* ReflowArc / Funnel / Conduit 均已删除。
   演进过程 (三轮被否后的结论):
     Conduit  等宽竖直管道 → 每层同宽全宽条, 无主次
     Funnel   宽度递变的 SVG 斜线 → 9 处任意角度斜线, 观感「线条胡乱」
     ReflowArc 外侧贝塞尔弧 + 竖排标签 → 悬空, 未真实落在链路上
   现改为「阶段标尺 + 宽度包络 + 纯 CSS 正交边框」:
   边框天然轴对齐, 不会因 preserveAspectRatio="none" 拉伸而角度错乱;
   回流轨的横桩取各行垂直中心, 终点即最右侧的「策略仿真」卡。 */
