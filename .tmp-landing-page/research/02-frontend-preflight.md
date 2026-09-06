# 阶段一交付物 1b｜前端 Pre-flight 扫描（Hallmark Step 0）

来源：`frontend/` 实读。所有结论带 file:line。

---

## Pre-flight findings

```
· Framework      : Next.js 16.2.6 (App Router) + React 19.2.4   (frontend/package.json)
· CSS            : Tailwind CSS v4 (CSS-first @theme inline)     (globals.css:1-3)
· Fonts (实际)   : Geist + Geist Mono via next/font/google       (app/layout.tsx:1-13)
· Fonts (声明未加载): --font-sans:"Inter" / --font-heading:"Alice"  (globals.css:10-12) ⚠️ 冲突
· Palette        : @theme token 存在（primary #155eef）但业务页几乎不用；
                   真实视觉语言是硬编码 slate-50/slate-900 + blue-600
· Motion         : ❌ 无 framer-motion / gsap / motion
                   仅 tw-animate-css + 手写 overflow-marquee keyframe (globals.css:226-249)
· Icons          : lucide-react ^1.16.0
· Dark mode      : token + @custom-variant 已定义 (globals.css:5,87-120)
                   但无 next-themes、无切换入口 → 预留未启用
· Spacing/Radius : --radius 0.75rem 基准，7 级派生 (globals.css:42-48)
· State          : zustand ^5.0.13；数据获取 swr ^2.4.1
· Scripts        : dev / build / start / lint / typecheck(tsc --noEmit)；无 test script
```

**Hallmark 将保留**：Geist 字体栈、blue-600 主色调性、`rounded-xl` + `shadow-sm` 卡片语言、Tailwind v4 `@theme` token 机制。
**Hallmark 将引入**：营销页 macrostructure、字号尺度（现有页面最大仅 `text-2xl`，首发页需自建 display 尺度）、纯 CSS 动效纪律、slop-test gates。

### ⚠️ 需决策的冲突项
1. `globals.css:10-12` 声明 `Inter` / `Alice` 但**从未加载字体文件**，会静默 fallback。首发页若要用 `--font-heading`，必须显式加载，否则等于用系统字体。
2. `@theme` 语义 token（`bg-background`/`text-primary`）与业务页硬编码 slate/blue 调色板**双轨并存**。首发页需明确站哪一边。

---

## 1. 路由结构（关键：根路由是干净的）

```
app/
├── page.tsx              # / → redirect("/login")  ← 纯重定向空壳，无既有视觉资产
├── layout.tsx            # RootLayout，挂 Geist 字体变量
├── globals.css
├── (auth)/login/         # /login，client 组件，成功后 router.push("/settings")
└── (dashboard)/
    ├── layout.tsx        # 鉴权网关：useEffect → authApi.me()，失败 router.replace("/login")  (:336)
    ├── admin/users/ · settings/ · dam/{scripts,videos,audits}/
    └── content/          # 14 个子页面（offers/brands/knowledge/kols/reports/
                          #  strategy-simulations/publish/article/script/topic/image/...）
```

- **`app/page.tsx` 当前全文只有 5 行**：`import { redirect }` + `redirect("/login")`。改写它是最小侵入方案。
- **无 `middleware.ts`**（Glob 无结果）。鉴权完全在 `(dashboard)/layout.tsx` 客户端做。
- **`next.config.ts` 无根路由 redirect**，唯一动作是 `rewrites()` 把 `/api/:path*` → `CONTENT_API_INTERNAL_URL`（默认 `localhost:8001`）。
- ✅ **结论**：首发页放在 `app/page.tsx`，不在 `(dashboard)` 组内 → 天然公开路由，不被登录网关拦截。`/login` 完全不受影响。

## 2. 设计 token 实测值

| token | Light | Dark |
|---|---|---|
| background | `#f8fafc` | `#0b0f19` |
| foreground | `#0f172a` | `#f8fafc` |
| card | `#ffffff` | `#131926` |
| **primary** | **`#155eef`** | `#3b82f6` |
| muted-foreground | `#64748b` | — |
| border / input | `#e2e8f0` | `#1e293b` |
| ring | `#3b82f6` | — |
| chart-1..5 | `#3b82f6` `#10b981` `#f59e0b` `#6366f1` `#ec4899` | — |

## 3. 组件体系（比预期薄很多）

`frontend/src/components/ui/` **只有 6 个文件**，全部扁平：

| 文件 | 说明 |
|---|---|
| `button.tsx` | 基于 `@base-ui/react/button`（**不是 Radix**）+ cva。variants: default/outline/secondary/ghost/destructive/link；sizes: xs/sm/default(h-8)/lg(h-9)/icon* |
| `native-select.tsx` | 原生 `<select>` 包装 + OptGroup |
| `info-tip.tsx` | hover/focus tooltip |
| `overflow-marquee.tsx` | 文本溢出 hover 跑马灯 |
| `date-range-field.tsx` | 日期区间 |
| `skeleton-custom.tsx` | 骨架屏 |

**没有 `card.tsx` / `dialog.tsx` / `input.tsx` / `badge.tsx`**。业务页所有卡片都是手写 div + Tailwind。
且 `Button` 组件"建了但业务代码基本没采用"——login、dashboard、publish 都手写 `<button className>`。

## 4. 现有页面真实视觉语言（首发页要融合的对象）

```
卡片      : rounded-xl border border-slate-200 bg-white p-4 shadow-sm
空状态    : rounded-xl border border-dashed border-slate-200 bg-white p-12 text-center text-sm text-slate-400
提示条    : rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-700
警告条    : rounded-xl border border-amber-100 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-800
主按钮    : bg-blue-600 hover:bg-blue-700 text-white rounded-lg + focus:ring-2 focus:ring-blue-500/20
输入框    : border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500
页面底色  : bg-slate-50
H1 最大   : text-2xl font-bold text-slate-900   ← 后台风格，字号克制
图标      : lucide, w-4 h-4 / w-5 h-5
```

**关键取舍点**：现有页面是"扁平企业后台"（小字号、弱阴影、无渐变）。首发页需要 Hero 尺度的 display 字号——这必然要**突破**现有尺度，而非照搬。需确认突破幅度。

## 5. API 层（首发页大概率不需要）

- `frontend/src/lib/request/core.ts:5-45` → `createApiInstance`，axios + `withCredentials`。
- **401 处理（:31-42）**：清 token 并 `window.location.href = "/login"` —— **硬跳转整页刷新**。
- `contentApi`：`NEXT_PUBLIC_CONTENT_API_URL`，token key `content_token`，带 `X-Workspace-Id`。
- `damApi`：`NEXT_PUBLIC_DAM_API_URL`（默认 `localhost:8002`），token key `dam_token`。
- ⚠️ **首发页若调任何 API，401 会把公开访客弹到 `/login`**。所以首发页应为纯静态，零 API 依赖。

## 6. 测试与验收基础设施

- **`*.test.mjs`**：Node 原生 `node:test` + `fs.readFileSync` 正则断言源码，**不起浏览器**。是"契约守护"测试。
- **`*.spec.ts`**：Playwright 真实浏览器。配置 `frontend/tests/playwright.config.ts`，`baseURL` 默认 `http://127.0.0.1:3005`（`ACCEPTANCE_BASE_URL` 可覆盖），`headless`，仅 chromium，`workers: 1`。
- 运行方式无 npm script 封装，需手动 `pnpm exec playwright test tests/xxx.spec.ts --config tests/playwright.config.ts`。
- ✅ 首发页应按此约定交付：`landing-*-static.test.mjs` + `landing-*-acceptance.spec.ts`。

## 7. 素材现状（几乎空白）

- **`frontend/public/`**：只有 Next 脚手架 5 个占位 SVG（file/globe/next/vercel/window）。**零品牌资产、零 logo、零产品图**。
- **仓库根**：24 张 `acceptance-*.png` + `wechat-*.png` / `xhs-*.png` 验收留档。
  - ⚠️ 画面含验收专用账号（如 `acceptance-admin@example.com`）等测试数据，直接用于公开页需**脱敏或重截**。
  - 最完整的一批是 `acceptance-20260717-214407-*`（同时间戳，覆盖 settings/offer/publish/admin 全流程）。
- **`docs/playbook/assets/`**：`architecture-overview.svg`（架构图，矢量，可能可直接复用）+ `settings-oransim-unreachable.png`。
- **PPT 提取**：14 张图存于 `.tmp-landing-page/assets/ppt-media/`。但其中产品截图是**旧版 UI（"钱言AI" 深色侧边栏）**，与当前产品不一致，**不可作为当前能力证据**。仅 `slide01/12/16` 的浅色科技蓝插画可作视觉语言参考。
