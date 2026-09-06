# 阶段一交付物 9｜验收标准

对象：Phase 2 落地的公开首发页（占用 `/` 路由）
前置决策：方向 A（轮次 6）· 动效档 B（轮次 7）· 登录入口 2 处（轮次 8）

**本文档的原则**：每一条都必须**可执行、可产出证据、能判定通过或失败**。
不写"视觉协调""体验流畅"这类无法判定的条目。

---

## 0. 项目既有验收惯例（已核对，Phase 2 必须沿用）

| 项 | 现状 |
|---|---|
| 静态断言测试 | `frontend/tests/*-static.test.mjs`，`node:test` + `node:assert/strict`，读源码文件做正则断言 |
| 浏览器验收 | `frontend/tests/*-acceptance.spec.ts`，Playwright |
| Playwright 配置 | `frontend/tests/playwright.config.ts`：`testDir: "."`、chromium 单 project、`retries: 1`、`workers: 1` |
| baseURL | `process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005"` |
| 移动端验收方式 | **无独立 mobile project**，用 `page.setViewportSize()` 在同一 spec 内切档（既有 spec 用 `{ width: 390, height: 800 }`，命名 `narrow`） |
| 证据目录 | `output/playwright/<主题>/`，`fullPage: true` 截图 |
| 可用脚本 | `pnpm -C frontend typecheck`、`build`、`lint`。**无 `test` 脚本**，静态测试需直接 `node --test` |

调用范式（照既有 playbook）：

```bash
ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test \
  tests/landing-page-acceptance.spec.ts \
  --config tests/playwright.config.ts --reporter=line --retries=0
```

**注意**：既有 acceptance spec 大多需要登录（`signIn()` 走 `/api/v1/auth/signin`）。
首发页是**公开页，验收不得登录**——这正是要验的点之一（见 4.1）。

---

## 1. 门禁类（必须全过，任一失败即不通过）

### 1.1 构建与类型

| # | 断言 | 命令 | 通过标准 |
|---|---|---|---|
| G1 | 类型检查无错 | `pnpm -C frontend typecheck` | 退出码 0 |
| G2 | 生产构建成功 | `pnpm -C frontend build` | 退出码 0 |
| G3 | Lint 无错 | `pnpm -C frontend lint` | 退出码 0 |
| G4 | 依赖未变更 | `git diff --stat frontend/package.json frontend/pnpm-lock.yaml` | **输出为空** |

G4 是硬约束：轮次 7 已定不引入动效库，交付物 8 已定不新增素材依赖。

### 1.2 响应式与 Hallmark 门禁（7 档）

沿用 `.tmp-landing-page/tools/check-landing.mjs` 的口径，
移植成 `frontend/tests/landing-responsive-acceptance.spec.ts`：

| # | 断言 | 档位 | 通过标准 |
|---|---|---|---|
| R1 | 无横向滚动 | 320/375/390/414/768/1024/1440 | `documentElement.scrollWidth <= innerWidth + 1` |
| R2 | `overflow-x` 是 `clip` 而非 `hidden` | 同上 | `getComputedStyle(body).overflowX === 'clip'` |
| R3 | 无可点**文本标签**折行 | 同上 | 排除块级堆叠链接后，行数 > 1 的数量为 0 |
| R4 | 无超出视口宽度的元素 | 同上 | 逐元素 `rect.width <= innerWidth + 1` |
| R5 | 点击区实测达 40px | 320/375/390/414 | `elementFromPoint` 在扩域上下边缘均命中目标 |
| R6 | 无斜体标题（gate 38a） | 同上 | `h1~h4` 的 `fontStyle` 全为 `normal` |
| R7 | 无禁用表面效果 | 同上 | 渐变文字 = 0、导航外 `backdrop-filter: blur` = 0、`conic-gradient` = 0 |

**R3 的实现细节不可省**：必须排除 `.skip` 以及子元素为 block/grid/flex
或分处不同行的链接，否则 S1 的四条链路行（数字+名称+说明堆叠）会被误判。
原型阶段踩过这个假警报。

**R5 的实现细节不可省**：必须用真实命中测试，不能只量 `getBoundingClientRect().height`。
两个登录链接靠 `.tap::before` 扩域，量盒子会得出约 22px 的错误结论。

当前原型基线：**7 档全过**。

### 1.3 动效健壮性

| # | 断言 | 方法 | 通过标准 |
|---|---|---|---|
| M1 | 滚完整页后无揭示滞留 | 分步滚到底 → 回顶 → 等 1200ms | `.reveal` 中 `opacity !== '1'` 的数量 **= 0** |
| M2 | **禁用 JS 时内容完整** | `browser.newContext({ javaScriptEnabled: false })` | 全部 `.reveal` 的 `opacity === '1'`；正文文本可见 |
| M3 | 减弱动效时内容完整 | `newContext({ reducedMotion: 'reduce' })` | 同 M2，且 `transitionDuration` 无长过渡 |
| M4 | 揭示延迟有封顶 | 读源码断言 | 出现 `Math.min(` 与上限值，不存在裸 `i * 45` |

**M2 是最重要的一条**。原型初版把 `opacity: 0` 当默认值，
造成"未滚到即永久不可见"的内容黑洞。这条断言存在的唯一目的就是防止它回归。

当前原型基线：M1 在 1440/390/320 三档均为 `stillHidden=0`。

### 1.4 锚点落点

| # | 断言 | 档位 | 通过标准 |
|---|---|---|---|
| A1 | 锚点落点不被吸顶导航遮挡 | 768/1024/1440 | 点击后，目标区块**顶部第一个可读元素**（眉标签）的 `top` > 导航 `bottom` |
| A2 | 落点空白不过量 | 同上 | 净空在 24–110px 之间 |

覆盖 6 个锚点：`#chain` `#surface` `#stage-01` `#stage-02` `#stage-03` `#stage-04`。

**A1 的断言对象必须是眉标签而不是 h2**。h2 在标签下方约 30–60px，
用 h2 会漏判——标签已被导航压住时 h2 仍能测出"通过"。

**A2 存在的原因**：原型阶段我加过 `scroll-margin-top: 96px`，
结果与区块自身 128px 内边距叠加，落点出现约 150px 空白。只验 A1 抓不到这个问题。

当前原型基线：3 档 × 6 锚点 = **18/18 过，净空 62–70px**。

---

## 2. 路由与兼容

| # | 断言 | 通过标准 |
|---|---|---|
| P1 | `/` 返回首发页 | 状态 200；含 Hero 主标文本；**不发生**到 `/login` 的跳转 |
| P2 | `/login` 未受影响 | 状态 200；登录表单 `#login-email` / `#login-password` 存在 |
| P3 | 登录成功后仍去 `/settings` | `(auth)/login/page.tsx` 的 `router.push("/settings")` 未被改动 |
| P4 | dashboard 鉴权守卫未受影响 | `(dashboard)/layout.tsx` 的 `router.replace("/login")` 未被改动 |
| P5 | 未新增 middleware | `frontend/` 下不存在 `middleware.ts` |
| P6 | 未登录可完整浏览 `/` | 全新 context（无 cookie/storage）下，页面全部区块可见 |
| P7 | 已登录访问 `/` 看到首发页 | **这是预期行为**，非 bug。断言不被重定向到工作台 |

P7 需要显式断言，否则未来有人"顺手"加个已登录跳转，就悄悄改变了品牌页的公开性。

---

## 3. 内容与立场（静态断言，`landing-content-static.test.mjs`）

### 3.1 必须存在

| # | 断言 |
|---|---|
| C1 | Hero 主标为 `一次读懂　持续产出`，**不含句号**（轮次 5） |
| C2 | 品牌名为 `AI 内容营销平台`（轮次 3） |
| C3 | 四阶段编号与名称齐全：`01 读懂` `02 产出` `03 交付` `04 回流`（轮次 4） |
| C4 | 三类受众齐全：`内容营销团队` `增长团队` `企业运营团队`（任务书要求泛化） |
| C5 | 登录链接恰好 **2 处**，均 `href="/login"`（轮次 8） |
| C6 | 页面自己声明 metadata，标题不落到根 layout 的 `钱言AI` 模板 |

### 3.2 必须不存在（编造与转化机制禁令）

| # | 断言：源码中不得出现 |
|---|---|
| N1 | 表单元素：`<form` `<input` `<textarea`（首发页无任何表单） |
| N2 | 转化文案：`免费试用` `立即注册` `预约演示` `联系销售` `限时` `倒计时` |
| N3 | 编造凭证：客户 Logo、用户证言、奖项徽章、媒体报道 |
| N4 | 编造数字：任何未经核实的百分比/倍数/客户数指标 |
| N5 | 技术英文与内部字段名（轮次 2） |
| N6 | 真实产品截图引用（轮次 2：只用抽象示意） |
| N7 | 重绘的浏览器框 / 手机壳（gate 47） |
| N8 | Google Fonts 外链 `fonts.googleapis.com`（交付物 8 第 2.4 节） |
| N9 | 动效库导入：`framer-motion` `gsap` `motion`（轮次 7） |
| N10 | S8 收束段落后新增的 CTA/登录链接（轮次 8，原型已留防回归注释） |

N10 需要专门断言。页面结尾没有行动号召，很容易被后来者当成缺陷"修复"。

### 3.3 素材约束

| # | 断言 |
|---|---|
| S1 | 无 `<img>` / `<Image` / `<svg>` / `<video>` |
| S2 | 无 `url(` 图片引用 |
| S3 | 无 API 调用（轮次 2：零接口依赖） |

---

## 4. 浏览器真实点击验收（`landing-page-acceptance.spec.ts`）

按任务书要求，桌面 + 移动两档，用 `setViewportSize` 切换（沿用既有 spec 惯例）。

### 4.1 桌面（1440 × 900）

| # | 动作 | 断言 |
|---|---|---|
| D1 | 无 cookie 访问 `/` | 200，Hero 主标可见，**未跳转登录** |
| D2 | 点导航 `能力链路` | 滚到 `#chain`，眉标签在导航下沿之外 |
| D3 | 点导航 `平台能力` | 滚到 `#surface`，同上 |
| D4 | 依次点 S1 的四条链路行 | 分别到达 `#stage-01`…`#stage-04`，各自眉标签均不被遮挡 |
| D5 | 点导航 `登录` | 到达 `/login`，登录表单可见 |
| D6 | 键盘 Tab 走一遍 | 每个可聚焦元素都有可见焦点环（`outline` 非 `none`）；顺序符合文档流 |
| D7 | 聚焦 skip link 并回车 | 跳到主内容区 |
| D8 | 滚完整页 | 无揭示滞留（M1）；全页截图存证 |

### 4.2 移动（390 × 800，命名 `narrow`）

| # | 动作 | 断言 |
|---|---|---|
| B1 | 访问 `/` | 无横向滚动；Hero 主标 2 行不溢出 |
| B2 | 检查导航 | 锚点隐藏，仅 `登录` 可见（gate 49 修复的预期结果） |
| B3 | 点 `登录` | 到达 `/login`（验证 `.tap` 扩域在真实点击下有效） |
| B4 | 检查裁切编号 | `< 1024px` 不显示 |
| B5 | 四阶段布局 | 单列堆叠，文案与示意不并排 |
| B6 | 滚完整页 | 无揭示滞留；全页截图存证 |

### 4.3 证据产出

```
output/playwright/landing-page/
  landing-desktop.png     1440 全页
  landing-narrow.png      390  全页
  landing-nojs.png        禁用 JS 后的 1440 全页（M2 证据）
  landing-reduced.png     减弱动效下的 1440 全页（M3 证据）
```

`landing-nojs.png` 必须与 `landing-desktop.png` 内容量一致——这是 M2 的可视证据。

---

## 5. 需要你确认后才能定稿的验收项

以下 3 项**取决于你的决定**，不是我能自行判定的：

| # | 事项 | 为何需要你定 |
|---|---|---|
| Q1 | 页面标题（metadata）的确切文案 | 根 layout 的 `template: "%s \| 钱言AI"` 会把子页标题拼上"钱言AI"。若对外只想露 `AI 内容营销平台`，需用 `title: { absolute: ... }`。**确切文案待你给** |
| Q2 | 全页文案终审 | 交付物 8 第 5 节列出的待审条目，尤其 **S6 五组能力行**——不能承诺尚未具备的能力 |
| Q3 | `globals.css` 的 Inter/Alice 未加载问题是否另开一项修 | 影响全部后台页，超出本任务范围。本次仅记录，不改 |

---

## 6. 不在验收范围内（明确排除，避免争议）

| 项 | 原因 |
|---|---|
| WCAG 全量合规判定 | 完整验证需要辅助技术实测与专家评审，脚本无法判定。本文档只验可脚本化的部分（焦点环、语义标注、对比度） |
| 与产品内页的风格一致性 | 轮次 6 已明确接受"对外品牌页 / 对内工作台"两种气质。不作为缺陷 |
| Lighthouse 分数 | 项目无既有基线，新立一个阈值没有依据 |
| 跨浏览器 | 既有 Playwright 配置只有 chromium 单 project。扩展到 firefox/webkit 需你决定是否值得 |
| 深色模式 | 本页不做深浅切换（方向 A 是单一纸面）。项目预留的 `.dark` token 与本页无关 |

---

## 7. 当前原型的基线数据（Phase 2 不得低于这些）

```
tools/check-landing.mjs   7 档全过
  overflow=false  clipOk=true  wrappedLabels=[]  wide=[]
  smallTaps=[]    italicHeads=0  banned=0
  h1 = 44px(320/375/390/414) / 48px(768) / 63px(1024) / 88px(1440)，全档 2 行

tools/shot-landing.mjs    stillHidden = 0 / 0 / 0  （1440 / 390 / 320）

tools/check-anchor.mjs    18/18 过，净空 62–70px  （3 档 × 6 锚点）

素材                      图片 0 · SVG 0 · 图标 0 · API 0 · 新增依赖 0
登录入口                  2 处（导航 + 页脚）
页面自带 JS               约 20 行内联
```
