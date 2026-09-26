"use client";

import { motion, useInView, useReducedMotion } from "framer-motion";
import { useEffect, useId, useRef, useState } from "react";
import { T_BASE, VIEWPORT_ONCE, fadeUp } from "@/landing/lib/motion";
import { Container, Eyebrow, Section } from "@/landing/components/ui/primitives";
import { useI18n } from "@/landing/lib/i18n/provider";
import { cn } from "@/landing/lib/utils";

/** 中文原文取自 qianyan_landing_v4_marketing.html; 现已移入 dict.ts 支持双语 */
const CONTROL_KEYS = [
  { title: "ent1", hint: "ent1Hint" },
  { title: "ent2", hint: "ent2Hint" },
] as const;

/**
 * copy.md §7 微交互排版: 居中放大呈现 Linear.app 风格的极简拨动开关
 * 动效反馈: 【全局流光辐射】—— 勾选时触发安全绿色微光, 辐射整个组件边缘。
 *
 * ⚠ 进入视口后自动依次勾选, 终态两项全开 ——
 *   原本一开一关是个残局, 与「全局可控的安全边界」这句自相矛盾。
 * ⚠ 仍可手动点击推翻: 自动演示只负责首次呈现, 不劫持用户操作。
 * ⚠ reduced-motion 下直接落到终态 (两项全开), 无逐项补间。
 */
export function Enterprise() {
  const ref = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion();
  const inView = useInView(ref, { once: true, amount: 0.5 });
  const { t } = useI18n();

  // 已自动勾选到第几项: -1 = 都还没勾, 0 = 勾了第一项, 1 = 两项全开
  const [reached, setReached] = useState(-1);

  useEffect(() => {
    if (!inView) return;

    if (reduce) {
      // 瞬时落到终态, 不做逐项补间
      const t = setTimeout(() => setReached(CONTROL_KEYS.length - 1), 0);
      return () => clearTimeout(t);
    }

    if (reached >= CONTROL_KEYS.length - 1) return;

    // 首项延迟 600ms, 之后每 600ms 勾一项
    const t = setTimeout(() => setReached((n) => n + 1), 600);
    return () => clearTimeout(t);
  }, [inView, reached, reduce]);

  return (
    <Section id="enterprise">
      <Container>
        <motion.div
          variants={fadeUp}
          initial="hidden"
          whileInView="show"
          viewport={VIEWPORT_ONCE}
          className="mx-auto max-w-2xl text-center"
        >
          <Eyebrow>{t("entEyebrow")}</Eyebrow>
          <h2 className="mt-5 text-3xl font-bold leading-tight tracking-tight md:text-4xl">
            {t("entH2")}
          </h2>
          <p className="mt-6 leading-relaxed text-muted-foreground">
            {t("entLead")}
          </p>
        </motion.div>

        {/* 居中放大的控制面 */}
        <motion.div
          ref={ref}
          variants={fadeUp}
          initial="hidden"
          whileInView="show"
          viewport={VIEWPORT_ONCE}
          className="mx-auto mt-14 max-w-xl space-y-4"
        >
          {CONTROL_KEYS.map((c, i) => (
            <ToggleRow
              key={c.title}
              title={t(c.title)}
              hint={t(c.hint)}
              autoOn={i <= reached}
            />
          ))}
        </motion.div>
      </Container>
    </Section>
  );
}

function ToggleRow({
  title,
  hint,
  autoOn,
}: {
  title: string;
  hint: string;
  autoOn: boolean;
}) {
  const reduce = useReducedMotion();
  const id = useId();

  // null = 尚未被用户干预, 跟随自动演示; 一旦手动点击就固定为用户的选择
  const [manual, setManual] = useState<boolean | null>(null);
  const on = manual ?? autoOn;

  return (
    <motion.div
      /* 全局流光辐射: 安全绿微光辐射整个组件边缘 */
      animate={{
        boxShadow: on
          ? "0 0 0 1px var(--safe), 0 0 26px 2px color-mix(in srgb, var(--safe) 34%, transparent)"
          : "0 0 0 0 rgb(0 0 0 / 0)",
      }}
      transition={reduce ? { duration: 0 } : T_BASE}
      className="border-token bg-surface p-5 rounded-token md:p-6"
    >
      <div className="flex items-center justify-between gap-5">
        <div>
          <label
            htmlFor={id}
            className="block text-base font-bold tracking-tight md:text-lg"
          >
            {title}
          </label>
          <p className="mt-1 text-sm text-muted-foreground">{hint}</p>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          {/* 开启状态由开关本身 + 绿光辐射表达, 不再另加符号 */}

          {/* Linear.app 风格极简拨动开关.
              用 switch-token 而非 interactive-token: 后者按下会 scale 整枚开关,
              连带把 absolute 销子一起压变形。 */}
          <button
            id={id}
            type="button"
            role="switch"
            aria-checked={on}
            aria-label={title}
            onClick={() => setManual(!on)}
            className={cn(
              "switch-token relative flex h-7 w-12 items-center px-0.5 rounded-token-sm",
              on ? "bg-safe" : "bg-surface-2 border-token",
            )}
          >
            <motion.span
              aria-hidden
              animate={{ x: on ? 21 : 1 }}
              transition={reduce ? { duration: 0 } : T_BASE}
              className={cn(
                "size-5 rounded-token-sm",
                on ? "bg-background" : "bg-token-strong",
              )}
            />
          </button>
        </div>
      </div>
    </motion.div>
  );
}
