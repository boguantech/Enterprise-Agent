import type { Metadata } from "next";

import { LandingPage } from "./_components/landing-page";

export const metadata: Metadata = {
  // absolute 绕开根 layout 的 template "%s | 钱言AI"：
  // 这是对外品牌页，标签栏是品牌资产本身，不加内部导航后缀。
  // 后台工作台页面继续走 template，两者气质分野是刻意的。
  title: { absolute: "AI 内容营销平台" },
  description:
    "企业规范、知识与品牌语调沉淀一次，选题、图文、脚本与配图持续复用；审核与交付全程留痕。",
};

/**
 * 根路由从「重定向到 /login」改为公开品牌展示页。
 *
 * 全项目无 middleware，鉴权是 (dashboard) 层的客户端守卫，
 * 因此本页对所有人可见。已登录用户访问 / 会看到本页而非被送回工作台，
 * 这是预期行为（品牌页对所有人公开），不是缺陷。
 */
export default function RootPage() {
  return <LandingPage />;
}
