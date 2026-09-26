import type { Metadata } from "next";

import { Enterprise } from "@/landing/components/sections/enterprise";
import { Foundation } from "@/landing/components/sections/foundation";
import { Hero } from "@/landing/components/sections/hero";
import { NextStep } from "@/landing/components/sections/next-step";
import { ProgressRail } from "@/landing/components/sections/progress-rail";
import { SiteHeader } from "@/landing/components/sections/site-header";
import { Stakes } from "@/landing/components/sections/stakes";
import { Transformation } from "@/landing/components/sections/transformation";
import { Workbench } from "@/landing/components/sections/workbench";
import { ThemeProvider, themeInitScript } from "@/landing/components/theme/theme-provider";
import { ThemeSwitcher } from "@/landing/components/theme/theme-switcher";
import { LandingHtmlScope } from "@/landing/components/theme/landing-html-scope";
import { LocaleProvider, localeInitScript } from "@/landing/lib/i18n/provider";

import "@/landing/landing.css";

/*
 * 公开品牌落地页（根路由）。
 *
 * 这是从 Desktop/tmp_cro_page 整体搬入的独立视觉区段，不是宿主设计系统的一部分：
 * 它自带 @theme 矩阵、--geo-radius 等宿主没有的 token、亮/暗矩阵、三套物理风格
 * （bento/fluent/sketch）与中英双语。宿主根 layout 保持极简，因此这里的字体、
 * ThemeProvider 与 LocaleProvider 都只在本路由生效。
 *
 * 两处必须同时成立，且都是本次接入时踩过的坑：
 *
 * 1) 主题属性写在 <html> 上（theme-provider.tsx 与两段 inline script 都用
 *    document.documentElement），而 landing.css 的选择器是
 *    `html:has(.landing-root)[data-style=...]`。所以 `.landing-root` 必须同时出现在
 *    <html> 和包裹 <div> 上：前者让属性选择器命中（字体变量必须落在 <html>，
 *    否则 Tailwind preflight 的 `html{font-family:var(--font-page-sans)}` 取到
 *    undefined），后者是 :has() 的依据、并承载布局样式。只放 <div> 会让整套
 *    主题/字体/风格切换全部失效（渲染成默认 bento·light 且不套用字体）。
 *
 * 2) 字体改为自托管（public/landing/fonts/），不再用 next/font/google。原因是
 *    构建期需要访问 fonts.googleapis.com，而本机代理不稳定（实测 5 次里 2 次成功），
 *    next/font 只重试 3 次 ×100ms，会让 `next build` 随机失败——不可部署。
 *    自托管后构建完全离线，且中文字体按 Google 的 unicode-range 切片按需加载。
 */
export const metadata: Metadata = {
  // absolute 绕开根 layout 的 template "%s | 钱言AI"：这是对外品牌页，
  // 标签栏是品牌资产本身，不加内部导航后缀。
  title: { absolute: "钱思 AI | 您的 AI 营销平台" },
  description:
    "将您的营销策略、数据资产与多模态内容生产无缝接驳，驱动从策略生成到全渠道交付的闭环业务。",
};

export default function RootPage() {
  return (
    <>
      {/* 自托管字体：4 个 family 均由本地 CSS 声明 @font-face，路径 /landing/fonts/*。 */}
      <link rel="stylesheet" href="/landing/fonts/figtree.css" />
      <link rel="stylesheet" href="/landing/fonts/jetbrains.css" />
      <link rel="stylesheet" href="/landing/fonts/noto-sans-sc.css" />
      <link rel="stylesheet" href="/landing/fonts/zcool-kuaile.css" />

      {/* 首屏绘制前同步落地主题与语言属性，消除闪烁（原落地应用的 <head> 做法）。 */}
      <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      <script dangerouslySetInnerHTML={{ __html: localeInitScript }} />

      {/* 把类名写到 <html>，与 theme-provider 写在同一元素上，属性选择器才会命中。 */}
      <script
        dangerouslySetInnerHTML={{
          __html: `document.documentElement.classList.add("landing-root");`,
        }}
      />

      <LocaleProvider>
        <ThemeProvider>
          {/* 只负责卸载时的清理（见组件注释：beforeunload 对客户端跳转不触发）。 */}
          <LandingHtmlScope />
          <div className="landing-root">
            <SiteHeader />
            {/* 右侧薄进度栏 + 顶部阅读进度条（七点全列，当前项常显名称） */}
            <ProgressRail />
            <main>
              <Hero />
              <Stakes />
              <Transformation />
              <Foundation />
              <Workbench />
              <Enterprise />
              <NextStep />
            </main>
            <ThemeSwitcher />
          </div>
        </ThemeProvider>
      </LocaleProvider>
    </>
  );
}
