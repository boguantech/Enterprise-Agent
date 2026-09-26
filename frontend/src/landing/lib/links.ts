/**
 * 落地页唯一的对外入口常量。
 *
 * 原值是外部博客 https://blog.cooingcode.space/；按要求改为进入本平台控制台。
 * 用 /login 而不是 /content：/login 是文档级入口，未登录访客得到登录/首次创建
 * 管理员表单，已登录访客由 (dashboard) 层的客户端守卫接管并进入控制台。
 * 这样一条链接同时覆盖两种状态，不会把已登录用户卡在登录页。
 */
export const NEXT_STEP_URL = "/login";

/** 控制台入口是否走 App Router 客户端跳转（站内路由必须 true）。 */
export const NEXT_STEP_IS_INTERNAL = true;
