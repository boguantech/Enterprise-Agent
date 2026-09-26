"use client";

import {
  animate,
  motion,
  type MotionValue,
  useMotionValue,
  useReducedMotion,
  useTransform,
} from "framer-motion";
import { useEffect } from "react";
import {
  EASE_CINEMATIC,
  T_BASE,
  T_SLOW,
  VIEWPORT_ONCE,
  fade,
  fadeUp,
} from "@/landing/lib/motion";
import { Container, Eyebrow, Section } from "@/landing/components/ui/primitives";
import { useI18n } from "@/landing/lib/i18n/provider";

/**
 * 顺时针闭环: 策略 → 生产 → 分发 → 回流 → 再回到策略。
 * pos   = 节点在环上的位置 (圆心 50%, 半径 30%, 45° 处偏移 30%×cos45° ≈ 21%)
 * angle = 绕环光点从 12 点钟方向顺时针运动时与节点相遇的角度。
 * 光点与节点光环共同读取同一个 MotionValue，避免两套 CSS 动画时钟漂移。
 */
const LOOP = [
  { pos: "left-[29%] top-[29%]", angle: 315 },
  { pos: "left-[71%] top-[29%]", angle: 45 },
  { pos: "left-[71%] top-[71%]", angle: 135 },
  { pos: "left-[29%] top-[71%]", angle: 225 },
] as const;

const ORBIT_SECONDS = 9;

/**
 * copy.md §4 物理拓扑排版: 左右对半切割 (Split Screen)
 *   左半碎片化旧链路 (暗) vs 右半运营中枢新闭环 (亮 / 发光真环)。
 *   来源: memory.md 6.3 备选「左右对半切割」, 已升为【当前选用】。
 *
 * ⚠ 中缝不放连接标签 —— 否则等于把「两卡之间夹一枚胶囊」的旧结构旋转 90°。
 *   「重组与进化」改由一道光流跨越中缝、落入右侧环并触发环自绘来演绎。
 *
 * ⚠ 移动端: 旧链路降为无边框短带, 环占满宽 —— 保持主次悬殊,
 *   避免小屏退化成「两张平等堆叠卡片」。
 *
 * ⚠ 明暗对比用 surface-2 / surface 表达, 而非写死灰与白,
 *   否则在 sketch 纸张主题与 dark 主题下会击穿色彩域。
 */
export function Transformation() {
  const { t } = useI18n();
  return (
    <Section id="transformation">
      <Container>
        {/* 居中标题 —— 此处居中是对的: 它同时统管左右两半 */}
        <motion.div
          variants={fadeUp}
          initial="hidden"
          whileInView="show"
          viewport={VIEWPORT_ONCE}
          className="mx-auto max-w-2xl text-center"
        >
          <Eyebrow>{t("transEyebrow")}</Eyebrow>
          <h2 className="mt-5 text-3xl font-bold leading-tight tracking-tight md:text-4xl">
            {t("transH2a")}
            <br />
            {t("transH2b")}
          </h2>
        </motion.div>

        <div className="relative mt-16 grid items-center gap-6 md:grid-cols-2 md:gap-10">
          <FragmentSide />
          <GutterStreak />
          <LoopSide />
        </div>
      </Container>
    </Section>
  );
}

/** 左半: 碎片化的旧链路 —— 暗沉、歪斜、游离 */
function FragmentSide() {
  const reduce = useReducedMotion();
  const { t, ta } = useI18n();

  return (
    <motion.div
      variants={fade}
      initial="hidden"
      whileInView="show"
      viewport={VIEWPORT_ONCE}
      /* 移动端: 无边框短带, 仅靠背景色差区分, 体量明显小于右侧环 */
      className="bg-surface-2 px-5 py-5 rounded-token md:border-token md:px-7 md:py-10"
    >
      <p className="text-center font-mono text-xs uppercase tracking-[0.2em] text-muted-foreground">
        {t("oldChain")}
      </p>

      <div className="mt-5 flex flex-wrap items-center justify-center gap-2.5 md:mt-8 md:gap-3">
        {ta("oldNodes").map((n, i) => (
          <motion.span
            key={n}
            initial={reduce ? undefined : { opacity: 0, y: 8 }}
            whileInView={reduce ? undefined : { opacity: 0.5, y: 0 }}
            viewport={VIEWPORT_ONCE}
            transition={{ ...T_SLOW, delay: i * 0.06 }}
            /* 杂乱无章的图标游离: 轻微不规则旋转 */
            style={{ rotate: `${(i % 2 === 0 ? -1 : 1) * (2 + i)}deg` }}
            className="border-token bg-background px-3 py-1.5 text-xs text-muted-foreground rounded-token-sm md:px-3.5 md:py-2 md:text-sm"
          >
            {n}
          </motion.span>
        ))}
      </div>

      <p className="mt-5 text-center text-xs leading-relaxed text-muted-foreground md:mt-8 md:text-sm">
        {t("oldChainNote")}
      </p>
    </motion.div>
  );
}

/**
 * 中缝光流: 一道光从左侧碎片区掉入右侧环。
 * 这是「重组与进化」的唯一表达 —— 用动作演, 不用标签说。
 */
function GutterStreak() {
  const reduce = useReducedMotion();
  if (reduce) return null;

  return (
    <motion.span
      aria-hidden
      initial={{ opacity: 0, x: -28 }}
      whileInView={{ opacity: [0, 1, 1, 0], x: 28 }}
      viewport={VIEWPORT_ONCE}
      transition={{
        duration: 0.45,
        ease: EASE_CINEMATIC,
        times: [0, 0.2, 0.7, 1],
      }}
      className="pointer-events-none absolute left-1/2 top-1/2 hidden h-px w-16 -translate-x-1/2 -translate-y-1/2 bg-primary md:block"
    />
  );
}

/** 右半: 运营中枢新闭环 —— 亮、发光、真环自转 */
function LoopSide() {
  const { t } = useI18n();
  return (
    <motion.div
      variants={fadeUp}
      initial="hidden"
      whileInView="show"
      viewport={VIEWPORT_ONCE}
      className="border-token bg-surface px-6 py-8 shadow-token-glow rounded-token md:px-7 md:py-10"
    >
      <p className="text-center font-mono text-xs uppercase tracking-[0.2em] text-primary">
        {t("newLoop")}
      </p>

      <ClosedLoop />

      <p className="mt-6 text-center text-xs leading-relaxed text-muted-foreground md:text-sm">
        {t("newLoopNote")}
      </p>
    </motion.div>
  );
}

/**
 * 真闭环 —— 正圆 + 入场自绘 + 永续绕环光点
 *
 * ⚠ 环路径归为「内容几何」(同 Hero 管道连接线), 三个 style 下恒为正圆,
 *   闭环语义不因主题而残; 环上四节点属 chrome, 照旧走 token 物理域。
 */
function ClosedLoop() {
  const reduce = useReducedMotion();
  const { ta } = useI18n();
  const orbitAngle = useMotionValue(reduce ? LOOP[0].angle : 0);

  useEffect(() => {
    if (reduce) {
      orbitAngle.set(LOOP[0].angle);
      return;
    }

    orbitAngle.set(0);
    const controls = animate(orbitAngle, 360, {
      duration: ORBIT_SECONDS,
      ease: "linear",
      repeat: Infinity,
    });
    return () => controls.stop();
  }, [orbitAngle, reduce]);

  return (
    <div
      className="relative mx-auto mt-6 aspect-square w-full max-w-[17rem]"
      role="img"
      aria-label="闭环拓扑：策略 → 生产 → 分发 → 回流，回流的结果数据再次驱动策略，形成持续运转的闭环"
    >
      <svg
        viewBox="0 0 200 200"
        className="absolute inset-0 h-full w-full"
        aria-hidden
      >
        {/* 底环: 主色常驻，未被光点经过时也保持完整蓝环 */}
        <circle
          cx="100"
          cy="100"
          r="60"
          fill="none"
          stroke="var(--primary)"
          strokeWidth="1.25"
          opacity="0.55"
        />
        {/* 入场自绘: 从 12 点钟方向描出一整圈 */}
        <motion.circle
          cx="100"
          cy="100"
          r="60"
          fill="none"
          stroke="var(--primary)"
          strokeWidth="1.5"
          strokeLinecap="round"
          initial={{ pathLength: reduce ? 1 : 0 }}
          whileInView={{ pathLength: 1 }}
          viewport={VIEWPORT_ONCE}
          transition={reduce ? { duration: 0 } : { ...T_SLOW, delay: 0.35 }}
          style={{ rotate: -90, transformOrigin: "100px 100px" }}
        />
      </svg>

      {/* 中枢核心 */}
      <motion.span
        aria-hidden
        initial={{ opacity: 0, scale: 0.8 }}
        whileInView={{ opacity: 1, scale: 1 }}
        viewport={VIEWPORT_ONCE}
        transition={reduce ? { duration: 0 } : { ...T_BASE, delay: 0.5 }}
        className="animate-glow-breathe absolute left-1/2 top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 bg-primary rounded-token-sm"
      />

      {/*
        绕环光点 —— 父层旋转 + 子层顶端偏移。
        父层刻意用 inset 百分比定位居中 (不占用 transform),
        这样 animation 的 rotate 才不会被 translate 覆盖。
        reduced-motion 下冻结在策略节点，节点仍保留完整主色描边。
      */}
      <motion.div
        aria-hidden
        style={{ rotate: orbitAngle }}
        className="absolute left-[20%] top-[20%] h-[60%] w-[60%]"
      >
        <span className="absolute left-1/2 top-0 size-2.5 -translate-x-1/2 -translate-y-1/2 bg-primary shadow-token-glow rounded-token-sm" />
      </motion.div>

      {/* 环上四节点: 常驻主色环；光点接近时由同一角度值连续增强光环 */}
      {LOOP.map((n, i) => (
        <LoopNode
          key={ta("loopNodes")[i]}
          label={ta("loopNodes")[i]}
          pos={n.pos}
          targetAngle={n.angle}
          orbitAngle={orbitAngle}
          reduce={Boolean(reduce)}
          index={i}
        />
      ))}
    </div>
  );
}

function LoopNode({
  label,
  pos,
  targetAngle,
  orbitAngle,
  reduce,
  index,
}: {
  label: string;
  pos: string;
  targetAngle: number;
  orbitAngle: MotionValue<number>;
  reduce: boolean;
  index: number;
}) {
  const glow = useTransform(orbitAngle, (angle) => {
    const distance = Math.abs(
      ((((angle - targetAngle + 180) % 360) + 360) % 360) - 180,
    );
    return Math.max(0, 1 - distance / 20);
  });

  return (
    <span
      className={`absolute ${pos} -translate-x-1/2 -translate-y-1/2`}
    >
      <motion.span
        initial={{ opacity: 0, scale: 0.9 }}
        whileInView={{ opacity: 1, scale: 1 }}
        viewport={VIEWPORT_ONCE}
        transition={
          reduce ? { duration: 0 } : { ...T_BASE, delay: 0.5 + index * 0.08 }
        }
        className="relative block"
      >
        <motion.span
          aria-hidden
          style={{ opacity: glow }}
          className="pointer-events-none absolute -inset-1.5 bg-primary/25 blur-md rounded-token-sm"
        />
        <span
          className="relative block border-token bg-background px-3 py-1.5 text-sm font-semibold shadow-token-sm rounded-token-sm"
          style={{
            borderColor: "var(--primary)",
            boxShadow:
              "0 0 0 1px color-mix(in srgb, var(--primary) 30%, transparent)",
          }}
        >
          {label}
        </span>
      </motion.span>
    </span>
  );
}
