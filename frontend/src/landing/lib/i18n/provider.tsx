"use client";

import {
  createContext,
  useCallback,
  useContext,
  useSyncExternalStore,
} from "react";
import {
  DEFAULT_LOCALE,
  DICT,
  type DictKey,
  type Locale,
  LOCALES,
} from "./dict";

/* ============================================================================
   i18n —— 与二维主题系统同一套架构:
     真实状态存在 <html lang> 属性上, 由 <head> 内联脚本在首屏绘制前写入,
     React 侧用 useSyncExternalStore 订阅, 不在 effect 里 setState。
     (react-hooks/set-state-in-effect 是 error 级, 见 pitfalls.md)
   ========================================================================== */

export const LOCALE_KEY = "qy-locale-v1";

/** 阻塞式内联脚本: 必须放 <head> 内且不可 async/defer */
export const localeInitScript = `
(function(){
  try {
    var l = localStorage.getItem("${LOCALE_KEY}") || "${DEFAULT_LOCALE}";
    if (l !== "zh" && l !== "en") l = "${DEFAULT_LOCALE}";
    document.documentElement.setAttribute("lang", l === "en" ? "en" : "zh-CN");
    document.documentElement.setAttribute("data-locale", l);
  } catch (e) {
    document.documentElement.setAttribute("data-locale", "${DEFAULT_LOCALE}");
  }
})();
`;

function subscribe(onChange: () => void) {
  const ob = new MutationObserver(onChange);
  ob.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-locale"],
  });
  return () => ob.disconnect();
}

function readLocale(): Locale {
  const v = document.documentElement.getAttribute("data-locale") as Locale | null;
  return v && LOCALES.some((x) => x.id === v) ? v : DEFAULT_LOCALE;
}

type Ctx = {
  locale: Locale;
  setLocale: (l: Locale) => void;
  /** 取单条文案 */
  t: (k: DictKey) => string;
  /** 取数组型文案 (chip 列表等) */
  ta: (k: DictKey) => readonly string[];
};

const LocaleContext = createContext<Ctx | null>(null);

export function LocaleProvider({ children }: { children: React.ReactNode }) {
  const locale = useSyncExternalStore(
    subscribe,
    readLocale,
    () => DEFAULT_LOCALE,
  );

  const setLocale = useCallback((l: Locale) => {
    const el = document.documentElement;
    el.setAttribute("data-locale", l);
    el.setAttribute("lang", l === "en" ? "en" : "zh-CN");
    try {
      localStorage.setItem(LOCALE_KEY, l);
    } catch {
      /* localStorage 不可用时静默降级 */
    }
  }, []);

  const t = useCallback(
    (k: DictKey) => {
      const v = DICT[locale][k];
      return Array.isArray(v) ? v.join(" · ") : (v as string);
    },
    [locale],
  );

  const ta = useCallback(
    (k: DictKey) => {
      const v = DICT[locale][k];
      return Array.isArray(v) ? v : [v as string];
    },
    [locale],
  );

  return (
    <LocaleContext.Provider value={{ locale, setLocale, t, ta }}>
      {children}
    </LocaleContext.Provider>
  );
}

export function useI18n() {
  const ctx = useContext(LocaleContext);
  if (!ctx) throw new Error("useI18n 必须在 LocaleProvider 内使用");
  return ctx;
}
