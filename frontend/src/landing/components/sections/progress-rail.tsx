"use client";

import { motion, useScroll, useSpring } from "framer-motion";
import { useEffect, useState } from "react";
import { useI18n } from "@/landing/lib/i18n/provider";
import { cn } from "@/landing/lib/utils";
import { NEXT_STEP_URL } from "@/landing/lib/links";

/* ============================================================================
   右侧薄进度栏 + 顶部阅读进度条
   ----------------------------------------------------------------------------
   七个区块全列且都有文字标签。当前项常显名称，其余项仅在 hover / focus 时显示。
   位置: 右侧垂直居中 —— 与右下角主题切换器 (fixed bottom-5 right-5)
        和顶部语言切换器三者各居一方, 零位置冲突。
   ⚠ 用 IntersectionObserver 判定当前区块 (与 §6 同一手法),
     不在 scroll 事件里读 getBoundingClientRect —— scrollytelling spec 红线。
   ========================================================================== */

const SECTIONS = [
  { id: "top", key: "progTop" },
  { id: "stakes", key: "progStakes" },
  { id: "transformation", key: "progIdea" },
  { id: "foundation", key: "progFoundation" },
  { id: "workbench", key: "progWorkbench" },
  { id: "enterprise", key: "progEnterprise" },
  { id: "next-step", key: "progContact" },
] as const;

export function ProgressRail() {
  const { t } = useI18n();
  const [active, setActive] = useState(0);

  /* 顶部阅读进度条: spring 平滑, 避免逐帧抖动 */
  const { scrollYProgress } = useScroll();
  const bar = useSpring(scrollYProgress, {
    stiffness: 120,
    damping: 30,
    restDelta: 0.001,
  });

  useEffect(() => {
    const els = SECTIONS.map((s) => document.getElementById(s.id)).filter(
      (el): el is HTMLElement => !!el,
    );
    if (!els.length) return;

    const ob = new IntersectionObserver(
      (entries) => {
        // 视口中央留一条窄判定带；超长 scrollytelling 区块也能稳定命中。
        const best = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (!best) return;
        const idx = SECTIONS.findIndex((s) => s.id === best.target.id);
        if (idx >= 0) setActive(idx);
      },
      { threshold: 0, rootMargin: "-45% 0px -45% 0px" },
    );
    els.forEach((el) => ob.observe(el));
    return () => ob.disconnect();
  }, []);

  return (
    <>
      {/* 顶部阅读进度条 —— scrollytelling spec 明确允许 */}
      <motion.div
        aria-hidden
        style={{ scaleX: bar }}
        className="fixed inset-x-0 top-0 z-[60] h-[2px] origin-left bg-primary"
      />

      {/* 右侧竖轨 */}
      <nav
        aria-label={t("progIdea")}
        className="fixed right-4 top-1/2 z-40 hidden -translate-y-1/2 flex-col items-end gap-2.5 lg:flex"
      >
        {SECTIONS.map((s, i) => {
          const on = i === active;
          const done = i < active;
          return (
            <a
              key={s.id}
              href={s.id === "next-step" ? NEXT_STEP_URL : `#${s.id}`}
              aria-current={on ? "true" : undefined}
              className="group flex items-center justify-end gap-2"
            >
              {/* 当前项常显名称；其余项仅 hover / 键盘聚焦时展开 */}
              <span
                className={cn(
                  "font-mono text-[0.6rem] tracking-wide transition-opacity duration-200",
                  on
                    ? "text-primary opacity-100"
                    : "text-muted-foreground opacity-0 group-hover:opacity-70 group-focus:opacity-70",
                )}
              >
                {t(s.key)}
              </span>

              {/* 节点: 当前项拉长为短横条, 已过项实心, 未到项描边 */}
              <motion.span
                aria-hidden
                animate={{ width: on ? 16 : 6 }}
                transition={{ duration: 0.24, ease: [0.16, 1, 0.3, 1] }}
                className={cn(
                  "block h-[3px] shrink-0 rounded-token-sm",
                  on
                    ? "bg-primary"
                    : done
                      ? "bg-token-strong"
                      : "bg-token-strong/40",
                )}
              />
            </a>
          );
        })}
      </nav>
    </>
  );
}
