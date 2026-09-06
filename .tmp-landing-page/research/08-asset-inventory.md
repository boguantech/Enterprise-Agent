# 阶段一交付物 8｜素材清单

对象：`prototypes/06-hifi-blueprint.html`

**结论先行：本页需要新增的图片、图标、插画、视频素材数量为 0。**
所有视觉元素由 CSS 绘制。但这**不等于"零准备工作"**——
字体与文案有三项必须在 Phase 2 前处理的真实问题，见第 4 节。

---

## 1. 图形素材：0 个

实测（`grep -c "<img\|<svg\|<video\|<iframe"` → `0`）：

| 类别 | 数量 | 说明 |
|---|---|---|
| 位图（png/jpg/webp） | 0 | — |
| SVG 文件 / 内联 SVG | 0 | 示意图全部用 div + border + background 绘制 |
| 图标字体 / 图标库 | 0 | 页面无图标。箭头是文字字符 `→` |
| 视频 / Lottie / 动图 | 0 | — |
| Logo 文件 | 0 | 品牌名为纯文字，见第 3 节 |
| `url()` 引用 | 0 | 渐变全部是 `linear-gradient` / `repeating-linear-gradient`，非图片 |

### 六个示意图的绘制方式

全部 `aria-hidden="true"`，纯 CSS：

| 位置 | 类型 | 实现 |
|---|---|---|
| Hero | 分支枢纽（4 节点） | 绝对定位的 1px 线 + 方形节点，一个节点用强调色边框 |
| 阶段 01 | 分支枢纽（3 节点） | 同上，节点数不同 |
| 阶段 02 | 分支枢纽（4 节点） | 同上 |
| 阶段 03 | 阶梯（4 级） | 等宽行 + 编号 + 第三级高亮 |
| 阶段 04 | 校准条 | 三条不等长横条 + 一条虚线基准 |
| 12 栏导轨 | 背景 | `repeating-linear-gradient`，约 4% 墨色 |
| 裁切编号 | 文字 | `font-size: clamp(200px,21vw,300px)`，7% 墨色，被页面边缘裁切 |

**三种示意类型不重复形状**（枢纽 / 阶梯 / 校准条），
这是刻意的——重复同一形状三次就变成"三等分图标卡片行"（gate 3）。

### 为何是 0 个

轮次 2 已定：不使用真实产品截图，改用抽象示意。
Hallmark gate 47 禁止重绘浏览器框/手机壳。
两条叠加后，剩下的表达手段只有 CSS 绘制的抽象关系图——所以 0 素材不是节省，是推导结果。

---

## 2. 字体：0 个新增文件，但有 3 个真实问题

### 2.1 已核对的现状

| 事实 | 位置 |
|---|---|
| 项目用 `next/font/google` 加载 Geist + Geist Mono | `src/app/layout.tsx:2,5,10` |
| 暴露为 `--font-geist-sans` / `--font-geist-mono` | 同上，`variable` 字段 |
| Tailwind token 映射 | `globals.css:10-12` |

```css
/* globals.css 现状 */
--font-sans:    "Inter", var(--font-sans);      /* ← 问题 A */
--font-mono:    var(--font-geist-mono);          /* ← 正常 */
--font-heading: "Alice", var(--font-sans);       /* ← 问题 B */
```

### 2.2 问题 A｜`--font-sans` 自引用，且 Inter 从未被加载

`--font-sans: "Inter", var(--font-sans)` 在 `@theme inline` 里**引用了自己**。
同时全项目搜索 `Inter`：只出现在这一行，**没有任何地方加载 Inter 字体**
（无 `next/font` 导入、无 `@font-face`、无 `<link>`）。

后果：`font-sans` 实际落到浏览器默认无衬线字体，
而 `layout.tsx` 加载的 `--font-geist-sans` **全项目零消费**
（搜索 `font-geist-sans` 只有 `layout.tsx:6` 的声明本身）。

即：**项目下载了 Geist Sans，但没有用它。**

**对本页的处置**：首发页自己声明字体栈，不依赖 `--font-sans`：

```css
--font-sans: "Geist", ui-sans-serif, system-ui, "PingFang SC", "Microsoft YaHei", sans-serif;
```

这样能真正用上已经下载的 Geist。**不去修 `globals.css` 的问题 A**——
那会影响全部后台页的字体渲染，属于超出本任务范围的改动，
需单独评估。此处只做记录，供你决定是否另开一项。

### 2.3 问题 B｜`--font-heading` 引用未加载的 Alice

同上，`Alice` 全项目无加载。本页不使用 `font-heading`，不受影响，仅记录。

### 2.4 问题 C｜原型的 Google Fonts `<link>` 必须在 Phase 2 移除

原型第 8–10 行有：

```html
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Geist:..." rel="stylesheet" />
```

这是**为了让 HTML 原型能独立在浏览器里打开**才加的。
落到 Next.js 后必须删掉：项目已通过 `next/font/google` 加载同样的字体，
保留这三行会造成重复请求，并绕过 Next.js 的字体优化与自托管。

**Phase 2 检查项**：首发页组件里不应出现任何 `fonts.googleapis.com`。

### 2.5 字重用量

| 字重 | 用在哪 |
|---|---|
| 400 | 正文、副文、说明文字 |
| 500 | 等宽编号、导航登录、标签编号 |
| 600 | h1 / h2 / h3、链路行名称、品牌名 |

Geist Mono 只用 400 / 500，且**只承载数字编号**，不承载任何英文语义
（轮次 2 的要求：页面无技术英文）。

---

## 3. 品牌标识

| 项 | 处置 |
|---|---|
| Logo 图形 | **无**。品牌名以 15px / 600 字重的纯文字出现在导航与页脚 |
| 品牌名文字 | `AI 内容营销平台`（轮次 3 已定） |
| favicon | 沿用现有 `src/app/favicon.ico`，不新增 |

**注意（真实冲突，需你裁决）**：`src/app/layout.tsx:17-20` 的 metadata 是：

```ts
title: { default: "钱言AI", template: "%s | 钱言AI" }
description: "钱言AI统一内容中台"
```

而轮次 3 定的对外品牌名是 `AI 内容营销平台`。根 layout 不动（轮次 3 已定），
所以首发页必须**自己声明 metadata 覆盖**，否则标题会显示 `钱言AI`。

但 `template: "%s | 钱言AI"` 意味着子页面声明 `title: "X"` 会渲染成 `X | 钱言AI`。
首发页若要完全避开"钱言AI"，需用 `title: { absolute: "..." }` 形式。
**这一项列入 Phase 2 实现清单与验收标准。**

---

## 4. Phase 2 前必须处理的事项汇总

| # | 事项 | 性质 | 处置 |
|---|---|---|---|
| 1 | 移除原型的 3 行 Google Fonts `<link>` | 必做 | 改用项目已有的 `next/font` |
| 2 | 首发页 metadata 覆盖，避开 `钱言AI` 模板 | 必做 | 用 `title: { absolute }`；需你确认对外标题文案 |
| 3 | 字体栈显式声明 Geist，不用 `--font-sans` | 必做 | 因 `--font-sans` 自引用且 Inter 未加载 |
| 4 | `globals.css` 的 Inter / Alice 未加载问题 | **仅记录** | 影响全部后台页，超出本任务范围，不在本次改 |
| 5 | 不新增任何依赖 | 必做 | `package.json` 不应因本页变更 |

---

## 5. 文案素材清单（页面全部可见文字）

文案是本页唯一的"素材"。以下为需要你终审的部分——
**这些是我基于能力审计撰写的，不是产品既有文案**，措辞需你确认无夸大。

| 区块 | 文字 | 状态 |
|---|---|---|
| Hero 主标 | 一次读懂　持续产出 | 轮次 5 已定 |
| Hero 副文 / 元信息 | 见原型 | **待你终审** |
| S1 区块头 | 一条完整的链路，不是一堆工具 | **待你终审** |
| S1 四条链路行 | 读懂 / 产出 / 交付 / 回流 + 各自说明 | 轮次 4 已定结构，措辞待终审 |
| S2–S5 四阶段标题与正文 | 见原型 | **待你终审** |
| S6 五组能力行 | 见原型 | **待你终审**（最需要核对：不能承诺尚未具备的能力） |
| S7 三个受众块 | 内容营销团队 / 增长团队 / 企业运营团队 | 已定（任务书要求泛化） |
| S8 收束陈述 | 内容营销的复利，来自可复用的知识、可追溯的流程和可依据的判断 | **待你终审** |
| 页脚 | AI 内容营销平台 · 一次读懂　持续产出 · 登录 | 已定 |

**不存在于本页的内容**（刻意为之，禁止后续补入）：
客户 Logo 墙、数字指标、用户证言、奖项徽章、媒体报道、价格表、
免费试用、演示预约、表单、倒计时、"限时"字样。
原因：任务书明确禁止编造，且明确禁止转化机制。

---

## 6. 资源开销

| 项 | 数量 |
|---|---|
| 图片请求 | 0 |
| 字体请求（落到 Next.js 后） | 复用项目已有的 Geist + Geist Mono，本页新增 0 |
| API 请求 | 0（轮次 2 已定：不依赖任何接口） |
| 第三方脚本 | 0 |
| 新增 npm 依赖 | 0 |
| 页面自带 JS | 约 20 行内联（滚动揭示） |

首屏可见内容不依赖 JS，也不依赖任何网络资源（除字体与页面自身）。
