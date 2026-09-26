"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import { T_BASE, T_FAST } from "@/landing/lib/motion";
import { cn } from "@/landing/lib/utils";
import { FONTS, STYLES, THEMES, useTheme } from "./theme-provider";

/**
 * 全局视觉切换器 — 风格、色彩、字体三个维度各自独立。
 * 悬浮于右下角, 折叠态为一枚胶囊, 展开后复用同一控制面完成预览。
 */
export function ThemeSwitcher() {
  const { style, theme, font, setStyle, setTheme, setFont } = useTheme();
  const [open, setOpen] = useState(false);

  return (
    <div className="fixed bottom-5 right-5 z-[100] flex flex-col items-end gap-3">
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 12, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.96 }}
            transition={T_BASE}
            className="w-[17rem] origin-bottom-right border-token bg-surface p-4 shadow-token-lg rounded-token"
          >
            {/* 轴向一: 视觉风格 (物理域) */}
            <p className="mb-2 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted-foreground">
              视觉风格 · Design Style
            </p>
            <div className="mb-4 flex flex-col gap-1.5">
              {STYLES.map((s) => {
                const active = s.id === style;
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setStyle(s.id)}
                    aria-pressed={active}
                    className={cn(
                      "interactive-token flex flex-col items-start px-3 py-2 text-left rounded-token-sm",
                      active
                        ? "bg-primary text-primary-foreground"
                        : "bg-surface-2 text-foreground hover:bg-surface",
                    )}
                  >
                    <span className="text-sm font-semibold">{s.label}</span>
                    <span
                      className={cn(
                        "text-[0.7rem]",
                        active
                          ? "text-primary-foreground/75"
                          : "text-muted-foreground",
                      )}
                    >
                      {s.hint}
                    </span>
                  </button>
                );
              })}
            </div>

            {/* 轴向二: 色彩主题 (色彩域) */}
            <p className="mb-2 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted-foreground">
              色彩主题 · Color Theme
            </p>
            <div
              role="group"
              aria-label="色彩主题"
              className="grid grid-cols-2 gap-1.5"
            >
              {THEMES.map((t) => {
                const active = t.id === theme;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTheme(t.id)}
                    aria-pressed={active}
                    className={cn(
                      "interactive-token px-3 py-2 text-sm font-semibold rounded-token-sm",
                      active
                        ? "bg-primary text-primary-foreground"
                        : "bg-surface-2 text-foreground hover:bg-surface",
                    )}
                  >
                    {t.label}
                  </button>
                );
              })}
            </div>

            {/* 字体沿用同一全局控制面与持久化状态，不另起一套系统 */}
            <div className="mt-4 border-t-token pt-3">
              <p className="mb-2 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted-foreground">
                页面字体 · Font
              </p>
              <div
                role="group"
                aria-label="页面字体"
                className="grid grid-cols-2 gap-1.5"
              >
                {FONTS.map((f) => {
                  const active = f.id === font;
                  return (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => setFont(f.id)}
                      aria-pressed={active}
                      className={cn(
                        "interactive-token min-h-12 px-2.5 py-2 text-left rounded-token-sm",
                        active
                          ? "bg-primary text-primary-foreground"
                          : "bg-surface-2 text-foreground hover:bg-surface",
                      )}
                    >
                      <span className="block text-xs font-semibold leading-tight">
                        {f.label}
                      </span>
                      <span
                        className={cn(
                          "mt-1 block text-[0.6rem] leading-tight",
                          active
                            ? "text-primary-foreground/75"
                            : "text-muted-foreground",
                        )}
                      >
                        {f.hint}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <motion.button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label="打开主题切换面板"
        whileTap={{ scale: 0.97 }}
        transition={T_FAST}
        className="interactive-token flex items-center gap-2 border-token bg-surface px-4 py-2.5 shadow-token-md rounded-token"
      >
        <span
          aria-hidden
          className="size-2.5 shrink-0 bg-primary rounded-token-sm"
        />
        <span className="font-mono text-xs font-semibold tracking-wide">
          {STYLES.find((s) => s.id === style)?.label} ·{" "}
          {THEMES.find((t) => t.id === theme)?.label}
        </span>
      </motion.button>
    </div>
  );
}
