"use client";

import {
  motion,
  useReducedMotion,
  useScroll,
  useTransform,
} from "framer-motion";
import { useRef } from "react";
import { VIEWPORT_ONCE, fadeUp } from "@/landing/lib/motion";
import { Container, Eyebrow, Section } from "@/landing/components/ui/primitives";
import { useI18n } from "@/landing/lib/i18n/provider";

/**
 * 表面执行层三项 —— parts 为代码里真实存在的内部结构, 不是占位词。
 * ⚠ 已修掉「分镜」: 代码中无此概念, 真实字段是 visual_direction(画面指导)
 *   与独立的 broll_plan[]; 「黄金三秒」「AIDA」同样不存在, 一律不用。
 * ⚠ 图片类型只用 图文海报 / 产品展示 —— 二者有后端 content_forms id;
 *   场景展示/品牌海报/材质纹理/案例展示 是前端死标签, 后端无对应 id。
 */
const SURFACE = [
  { label: "exec1", parts: "exec1Parts", hint: "exec1Hint", kind: "text" },
  { label: "exec2", parts: "exec2Parts", hint: "exec2Hint", kind: "video" },
  { label: "exec3", parts: "exec3Parts", hint: "exec3Hint", kind: "image" },
] as const;

/**
 * 产物预览 —— 纯 CSS 矩形拼的极简骸架, 零图片、零图标库依赖。
 * 让「文案 / 短视频脚本 / 图片」一眼看出产出物形态,
 * 而不是三个只有两行字的素盒子。
 */
function OutputPreview({ kind }: { kind: "text" | "video" | "image" }) {
  if (kind === "text") {
    // 文本骸架: 四条长短不一的行
    return (
      <div aria-hidden className="flex flex-col gap-1.5">
        {["100%", "72%", "92%", "48%"].map((w, i) => (
          <span
            key={i}
            className="block h-1.5 bg-token-strong/35 rounded-token-sm"
            style={{ width: w }}
          />
        ))}
      </div>
    );
  }

  if (kind === "video") {
    // 播放框 + 下方分镜条
    return (
      <div aria-hidden className="flex flex-col gap-2">
        <div className="flex h-10 items-center justify-center border-token bg-token-strong/10 rounded-token-sm">
          <span className="text-[0.6rem] text-primary">▶</span>
        </div>
        <div className="flex gap-1">
          {[0, 1, 2, 3, 4].map((i) => (
            <span
              key={i}
              className="h-2.5 flex-1 bg-token-strong/35 rounded-token-sm"
            />
          ))}
        </div>
      </div>
    );
  }

  // 图片网格: 2×3 方块
  return (
    <div aria-hidden className="grid grid-cols-3 gap-1">
      {Array.from({ length: 6 }).map((_, i) => (
        <span
          key={i}
          className="aspect-square bg-token-strong/35 rounded-token-sm"
        />
      ))}
    </div>
  );
}

/* 底座五项已移入词典 (baseItems), 随语言切换 */

/**
 * copy.md §5 视觉交互排版 (Layer Peel): 微距剥离 (Shallow Depth)
 *   表面执行层向下滚动时浮起、失焦, 与底层 Z 轴微距错位;
 *   核心资产底座深埋在下, 发光清晰可见。
 *
 * ⚠ 与 §4 的三重区隔:
 *   1. 轴向 —— §4 横向对照, §5 纵向景深
 *   2. 主体 —— §4 是环, §5 是带侧壁厚度的板材
 *   3. 标题 —— §4 居中 (统管两半), §5 左对齐 (打破全站居中节奏)
 *
 * ⚠ 只倾斜「板材」, 文字层保持平面直立:
 *   中文字形在 rotateX 下会发虚, sketch 的 2px 硬边斜着会出锯齿。
 *   薄 / 厚 由侧壁高度直接读出, 不写「薄」「厚」二字。
 *
 * ⚠ 此处用 useScroll 连续位移是安全的 —— 它属于 §5, 不属于 §6 工作台。
 *   scrollytelling 的离散状态红线只约束 §6。
 */
export function Foundation() {
  const ref = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion();
  const { t, ta } = useI18n();

  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });

  /* ⚠⚠ 文字层禁止任何连续 transform / opacity 动画 —— 这是「表面执行层字体糊」
     的真正根因, 前四轮都归错了因:
       实测祖先链: transform: matrix(1.00881, 0, 0, 1.00881, 0, -19.3857)
                   + slab-stage 的 perspective: 1400px
       非整数 scale(1.00881) 会让文字先按 1x 光栅化成纹理再重采样放大;
       perspective 又把该层提为合成层, subpixel 抗锯齿彻底失效。
       → 不是 blur(早已移除), 也不是 opacity(曾降到 0.5, 只是次要因素)。
     结论: 承载文字的层保持 transform:none。景深改由金字塔几何承担
     (86% vs 100% 宽度差 + 三根支柱 + 侧壁厚度 6px/16px),
     流动感移到无文字的支柱上 —— 那里可以随便动。
     scrollYProgress 仅保留给支柱光效, 不再驱动文字层。 */
  const flowOpacity = useTransform(
    scrollYProgress,
    [0.1, 0.3, 0.8, 1],
    [0.3, 1, 1, 0.3],
  );
  /* ⚠ blur 已彻底移除。
     曾试 3.5px、再收到 1.2px, 用户两次指出「模糊看不清」——
     中文字形笔画密, 任何量级的 blur 打在正文上都会先牺牲可读性。
     「微距 = 浅景深 = 前景脱焦」这个机制说得通, 但表达它不值得赔上正文可读性。
     景深改由三者承担: opacity 递减 + 上浮位移 + 侧壁厚度(6px vs 16px)。 */

  return (
    <Section id="foundation">
      <Container>
        {/* 左对齐标题 —— 刻意打破全站 5/8 区块的居中节奏 */}
        <motion.div
          variants={fadeUp}
          initial="hidden"
          whileInView="show"
          viewport={VIEWPORT_ONCE}
          className="max-w-2xl"
        >
          <Eyebrow>{t("foundEyebrow")}</Eyebrow>
          <h2 className="mt-5 text-3xl font-bold leading-tight tracking-tight md:text-4xl">
            {t("foundH2")}
          </h2>
          <p className="mt-6 leading-relaxed text-muted-foreground">
            {t("foundLead")}
          </p>
        </motion.div>

        {/* 金字塔舞台: 执行层窄在上 (86%), 底座宽在下 (100%) */}
        <div ref={ref} className="slab-stage mt-16">
          {/* 表面执行层 —— 窄在上。
              ⚠ 这一层承载文字, 故 transform 必须为 none:
                非整数 scale 会让文字重采样发虚, 祖先 perspective 又会
                提为合成层使 subpixel 抗锯齿失效。景深交给几何, 不靠变换。 */}
          <div className="relative z-10 mx-auto w-[86%]">
            <Slab thickness={6}>
              <div className="flex items-baseline justify-between gap-2">
                <p className="font-mono text-[0.7rem] uppercase tracking-[0.2em] text-muted-foreground">
                  {t("execLayer")}
                </p>
                <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted-foreground/70">
                  {t("execLayerEn")}
                </p>
              </div>
              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                {SURFACE.map((s) => (
                  <div
                    key={s.label}
                    /* label/parts/hint 现为词典键, 经 t()/ta() 取值 */
                    className="flex flex-col border-token bg-surface-2 px-3 py-2.5 rounded-token-sm"
                  >
                    <p className="text-sm font-semibold">{t(s.label)}</p>

                    {/* 真实内部结构 —— 取代原先的大片留白 */}
                    <ul className="mt-1.5 space-y-1">
                      {ta(s.parts).map((p) => (
                        <li key={p} className="flex items-center gap-1.5">
                          <span
                            aria-hidden
                            className="size-1 shrink-0 bg-primary rounded-token-sm"
                          />
                          <span className="truncate text-[0.7rem] text-muted-foreground">
                            {p}
                          </span>
                        </li>
                      ))}
                    </ul>

                    {/* 形态缩略 */}
                    <div className="mt-2.5 border-t-token pt-2">
                      <OutputPreview kind={s.kind} />
                    </div>
                    <p className="mt-2 font-mono text-[0.6rem] text-muted-foreground">
                      {t(s.hint)}
                    </p>
                  </div>
                ))}
              </div>
            </Slab>
          </div>

          {/* 三根支柱: 承载关系由几何给出; 光效放在这里 ——
              支柱不含文字, 可以随便动, 不会引发文字重采样发虚。 */}
          <div aria-hidden className="mx-auto flex w-[86%] justify-around py-4">
            {[0, 1, 2].map((i) => (
              <span
                key={i}
                className="relative block h-7 w-px overflow-hidden bg-token-strong/45"
              >
                <motion.span
                  style={reduce ? undefined : { opacity: flowOpacity }}
                  className="animate-flow-down absolute inset-x-0 top-0 block h-1/2 bg-primary"
                  /* 逐根错开, 形成自上而下依次注入底座的观感 */
                  transition={{ delay: i * 0.25 }}
                />
              </span>
            ))}
          </div>

          {/* 核心资产底座 —— 宽在下, 发光, 厚侧壁 */}
          <motion.div
            variants={fadeUp}
            initial="hidden"
            whileInView="show"
            viewport={VIEWPORT_ONCE}
          >
            <Slab thickness={16} glow>
              <div className="flex items-baseline justify-between gap-2">
                <p className="font-mono text-[0.7rem] uppercase tracking-[0.2em] text-primary">
                  {t("assetBase")}
                </p>
                <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-primary/70">
                  {t("assetBaseEn")}
                </p>
              </div>
              <ul className="mt-5 flex flex-wrap gap-2.5">
                {ta("baseItems").map((b) => (
                  <li
                    key={b}
                    className="border-token bg-background px-4 py-2.5 text-sm font-semibold shadow-token-sm rounded-token-sm"
                  >
                    {b}
                  </li>
                ))}
              </ul>
              <p className="mt-6 text-sm leading-relaxed text-muted-foreground">
                {t("baseNote")}
              </p>
            </Slab>
          </motion.div>
        </div>
      </Container>
    </Section>
  );
}

/**
 * 板材 —— 倾斜的装饰面 + 可见侧壁 + 平面直立的内容层
 *
 * thickness 直接决定侧壁高度: 表层 6px, 底座 16px。
 * 这就是「薄 / 厚」的全部表达, 不靠文字声明。
 */
function Slab({
  children,
  thickness,
  glow = false,
}: {
  children: React.ReactNode;
  thickness: number;
  glow?: boolean;
}) {
  // 上表面的进深与侧壁厚度同源: 厚板材的顶面也退得更深
  const depth = thickness * 2.2;

  return (
    /* 顶部留出上表面探出的空间, 避免它压到上一个元素 */
    <div className="relative" style={{ paddingTop: depth * 0.67 }}>
      {/*
        板材上表面 —— 绕底边后仰, 从内容顶边向纵深退去。
        底边与内容顶边重合 (translateY(-depth) 后 bottom 落在 y=0),
        rotateX 绕底边前缩为 depth×cos48° ≈ 0.67×depth 的可见带。
      */}
      <div
        className="slab-stage pointer-events-none absolute inset-x-2 top-0"
        style={{ height: depth * 0.67 }}
        aria-hidden
      >
        <div
          className="slab-face absolute inset-x-0 bottom-0 border-token bg-surface-2"
          style={{ height: depth }}
        />
      </div>

      {/* 侧壁: 厚度直接可见, 这就是「薄 / 厚」的全部表达 */}
      <div
        aria-hidden
        className="absolute inset-x-3 bottom-0 bg-token-strong/25 rounded-token"
        style={{ height: thickness, transform: `translateY(${thickness}px)` }}
      />

      {/* 内容层: rotate 0, 文字始终锐利 */}
      <div
        className={`relative border-token bg-surface px-6 py-6 rounded-token md:px-8 md:py-7 ${
          glow ? "shadow-token-glow" : "shadow-token-lg"
        }`}
      >
        {children}
      </div>
    </div>
  );
}
