"use client";
import Link from "next/link";

import { motion, useMotionValueEvent, useScroll } from "framer-motion";
import { useRef, useState } from "react";
import { Button, Container } from "@/landing/components/ui/primitives";
import { LOCALES } from "@/landing/lib/i18n/dict";
import { useI18n } from "@/landing/lib/i18n/provider";
import { cn } from "@/landing/lib/utils";
import { NEXT_STEP_URL } from "@/landing/lib/links";

/** 顶部四项主导航 —— 与右侧进度栏的理念 / 产品 / 方案 / 安全保持同步 */
const NAV = [
  { key: "navIdea", href: "#transformation" },
  { key: "navProduct", href: "#foundation" },
  { key: "navSolution", href: "#workbench" },
  { key: "navSecurity", href: "#enterprise" },
] as const;

/**
 * copy.md §1 交互排版:
 *   向下滚动时立即收起（完全隐藏，0.2s 无阻尼），向上滚动瞬间切回。
 * ⚠ 此处是唯一刻意偏离电影感长尾缓动的地方 —— 文案明确要求「无阻尼」,
 *   故用 linear 0.2s, 而非 0.5s cubic-bezier(.16,1,.3,1)。
 */
export function SiteHeader() {
  const { scrollY } = useScroll();
  const [hidden, setHidden] = useState(false);
  const last = useRef(0);
  const { t, locale, setLocale } = useI18n();

  useMotionValueEvent(scrollY, "change", (y) => {
    const prev = last.current;
    last.current = y;
    // 顶部区域始终保持可见
    if (y < 80) {
      setHidden(false);
      return;
    }
    if (y > prev + 4) setHidden(true);
    else if (y < prev - 4) setHidden(false);
  });

  return (
    <motion.header
      animate={{ y: hidden ? "-100%" : "0%" }}
      transition={{ duration: 0.2, ease: "linear" }}
      className="fixed inset-x-0 top-0 z-50 border-b-token bg-background/85 backdrop-blur-md"
    >
      <Container className="flex h-16 items-center justify-between gap-4">
        <a
          href="#top"
          className="flex items-baseline gap-2 font-bold tracking-tight"
        >
          <span className="text-lg">{t("brand")}</span>
          <span className="hidden font-mono text-[0.7rem] font-normal text-muted-foreground sm:inline">
            {t("brandTag")}
          </span>
        </a>

        <nav className="hidden items-center gap-8 md:flex">
          {NAV.map((n) => (
            <a
              key={n.key}
              href={n.href}
              className="interactive-token font-mono text-sm text-muted-foreground hover:text-foreground"
            >
              {t(n.key)}
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-2.5">
          {/* 语言切换器: 顶部导航右侧, 与 CTA 同行 —— 仅两字宽, 不拥挤。
              与右下角主题切换器、右侧竖轨进度栏三者各居一方, 零位置冲突。 */}
          <div
            role="group"
            aria-label={locale === "zh" ? "切换语言" : "Switch language"}
            className="flex items-center overflow-hidden border-token rounded-token-sm"
          >
            {LOCALES.map((l) => (
              <button
                key={l.id}
                type="button"
                onClick={() => setLocale(l.id)}
                aria-pressed={locale === l.id}
                className={cn(
                  "switch-token px-2 py-1 font-mono text-[0.7rem] font-semibold",
                  locale === l.id
                    ? "bg-primary text-primary-foreground"
                    : "bg-transparent text-muted-foreground hover:text-foreground",
                )}
              >
                {l.label}
              </button>
            ))}
          </div>

          <Button as={Link} href={NEXT_STEP_URL}>
            {t("ctaDemo")}
          </Button>
        </div>
      </Container>
    </motion.header>
  );
}
