"use client";

import {
  createContext,
  useCallback,
  useContext,
  useSyncExternalStore,
} from "react";

/* ============================================================================
   全局视觉控制系统 (Style / Color / Font)
   ----------------------------------------------------------------------------
   样式与色彩两个轴向彼此完全正交, 字体作为独立的排版维度:
     data-style  → 物理域 (圆角/边框/阴影几何/微交互时长)
     data-theme  → 色彩域 (明暗)
     data-font   → 字体域 (仅替换全局字体变量)
   物理域跨明暗恒定不变 → 切换色彩时圆角与边框零抖动。
   ========================================================================== */

export const STYLES = [
  { id: "bento", label: "便当盒", hint: "圆润 · 卡片网格 · 悬停上浮" },
  { id: "fluent", label: "流利设计", hint: "克制 · 分层柔和阴影 · 150ms" },
  { id: "sketch", label: "铅笔手绘", hint: "粗边 · 硬阴影 · 纸张质感" },
] as const;

export const THEMES = [
  { id: "light", label: "白昼" },
  { id: "dark", label: "黑夜" },
] as const;

export const FONTS = [
  {
    id: "current",
    label: "当前字体",
    hint: "Figtree + Noto Sans SC",
  },
  {
    id: "fusion",
    label: "缝合像素",
    hint: "Fusion Pixel Font",
  },
  {
    id: "noto",
    label: "Noto Sans 简体中文",
    hint: "Noto Sans SC",
  },
  {
    id: "zcool",
    label: "ZCOOL KuaiLe",
    hint: "趣味圆体",
  },
] as const;

export type StyleId = (typeof STYLES)[number]["id"];
export type ThemeId = (typeof THEMES)[number]["id"];
export type FontId = (typeof FONTS)[number]["id"];

export const STORAGE_KEY = "qy-theme-v1";
export const DEFAULT_STYLE: StyleId = "bento";
export const DEFAULT_THEME: ThemeId = "dark";
export const DEFAULT_FONT: FontId = "current";

type ThemeContextValue = {
  style: StyleId;
  theme: ThemeId;
  font: FontId;
  setStyle: (s: StyleId) => void;
  setTheme: (t: ThemeId) => void;
  setFont: (f: FontId) => void;
  toggleTheme: () => void;
};

const ThemeContext = createContext<ThemeContextValue | null>(null);

/**
 * 阻塞式内联脚本 — 在首屏绘制前同步写入属性, 消除主题闪烁 (FOUC)。
 * 必须放在 <head> 内且不可 async/defer。
 */
export const themeInitScript = `
(function(){
  try {
    var raw = localStorage.getItem("${STORAGE_KEY}");
    var s = "${DEFAULT_STYLE}", t = "${DEFAULT_THEME}", f = "${DEFAULT_FONT}";
    if (raw) {
      var p = JSON.parse(raw);
      if (p && typeof p.style === "string") s = p.style;
      if (p && typeof p.theme === "string") t = p.theme;
      if (p && typeof p.font === "string") f = p.font;
    }
    var el = document.documentElement;
    el.setAttribute("data-style", s);
    el.setAttribute("data-theme", t);
    el.setAttribute("data-font", f);
    el.style.colorScheme = t;
  } catch (e) {
    document.documentElement.setAttribute("data-style", "${DEFAULT_STYLE}");
    document.documentElement.setAttribute("data-theme", "${DEFAULT_THEME}");
    document.documentElement.setAttribute("data-font", "${DEFAULT_FONT}");
  }
})();
`;

/* ----------------------------------------------------------------------------
   真实主题状态的存放处是 <html> 上的两个属性 —— 它由内联脚本在首屏绘制前写入,
   属于「React 之外的外部状态」。因此用 useSyncExternalStore 订阅它, 而不是
   在 effect 里 setState 去追平 (那会触发级联渲染)。
   服务端快照返回默认值, 与内联脚本默认值一致, 保证 hydration 不失配。
-------------------------------------------------------------------------------*/
function subscribe(onChange: () => void) {
  const ob = new MutationObserver(onChange);
  ob.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-style", "data-theme", "data-font"],
  });
  return () => ob.disconnect();
}

function readAttr<T extends string>(
  name: string,
  valid: readonly { id: T }[],
  fallback: T,
): T {
  const v = document.documentElement.getAttribute(name) as T | null;
  return v && valid.some((x) => x.id === v) ? v : fallback;
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const style = useSyncExternalStore(
    subscribe,
    () => readAttr("data-style", STYLES, DEFAULT_STYLE),
    () => DEFAULT_STYLE,
  );
  const theme = useSyncExternalStore(
    subscribe,
    () => readAttr("data-theme", THEMES, DEFAULT_THEME),
    () => DEFAULT_THEME,
  );
  const font = useSyncExternalStore(
    subscribe,
    () => readAttr("data-font", FONTS, DEFAULT_FONT),
    () => DEFAULT_FONT,
  );

  const persist = useCallback((s: StyleId, t: ThemeId, f: FontId) => {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ style: s, theme: t, font: f }),
      );
    } catch {
      /* localStorage 不可用时静默降级, 不阻断主题切换 */
    }
  }, []);

  // 只写 DOM 属性; MutationObserver 会把变更推回 React。
  const setStyle = useCallback(
    (s: StyleId) => {
      document.documentElement.setAttribute("data-style", s);
      persist(s, theme, font);
    },
    [font, persist, theme],
  );

  const setTheme = useCallback(
    (t: ThemeId) => {
      const el = document.documentElement;
      el.setAttribute("data-theme", t);
      el.style.colorScheme = t;
      persist(style, t, font);
    },
    [font, persist, style],
  );

  const setFont = useCallback(
    (f: FontId) => {
      document.documentElement.setAttribute("data-font", f);
      persist(style, theme, f);
    },
    [persist, style, theme],
  );

  const toggleTheme = useCallback(
    () => setTheme(theme === "dark" ? "light" : "dark"),
    [setTheme, theme],
  );

  return (
    <ThemeContext.Provider
      value={{ style, theme, font, setStyle, setTheme, setFont, toggleTheme }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error("useTheme 必须在 ThemeProvider 内使用");
  return ctx;
}
