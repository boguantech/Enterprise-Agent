# 阶段一交付物 7｜交互与动效说明

对象：`prototypes/06-hifi-blueprint.html`（方向 A · 蓝图刻线，轮次 6 已定）
动效档位：**B · 单层滚动揭示**（轮次 7 已定）
登录入口：**2 处，导航 + 页脚**（轮次 8 已定）

本文档是**实现契约**，不是效果描述。所有数值都从原型代码里逐条取出，
Phase 2 落到 Next.js 时按此实现，不重新发明。

---

## 0. 三条不可协商的原则

```
1  零动效库          不引入 framer-motion / gsap / motion
                    全部效果 = CSS transition + IntersectionObserver
                    （项目现有依赖只有 tw-animate-css）

2  只有一种揭示动作   opacity + translateY。不做绘制、计数、分步点亮
                    （轮次 7 排除了 C · 分层编排）

3  动效是可选层       关掉 JS 或开启减弱动效后，页面退化成
                    "方向 A · 静态优先"且内容完整可读
                    —— 动效永远不能是内容可见的前提
```

---

## 1. 时长与缓动（全站仅两档）

| 类别 | 时长 | 缓动 | 用在哪 |
|---|---|---|---|
| **交互反馈** | `.18s` | `cubic-bezier(.22,1,.36,1)` | hover / focus 的颜色、下划线、位移 |
| **入场揭示** | `.5s` | 同上 | 滚动揭示的 opacity + transform |
| 例外一处 | `.16s` | 同上 | skip link 的 `top` |
| 例外一处 | `.4s` | 同上 | Hero 句读方块 `scale`，延迟 `.5s`，仅一次 |

```css
--ease: cubic-bezier(.22,1,.36,1);
```

**为何与 `globals.css` 的 120–160ms 不统一**：那是**交互反馈**的基线，
本页的 `.18s` 与之同类、量级一致，可视为一致。
而 `.5s` 属于**入场揭示**，语义不同，不需要向交互反馈对齐。
这条界限要写进实现说明，避免 review 时被当成不一致。

**明确禁止**：弹性/回弹缓动（`cubic-bezier` 的 y 值超出 0–1 之外的过冲写法）、
`ease-in`（入场用 in 会让元素"慢启动"，读成卡顿）、任何超过 `.5s` 的过渡。

---

## 2. 滚动揭示（唯一的入场动作）

### 2.1 状态机

```
默认态（无 JS / JS 未接管）
  .reveal            opacity: 1   transform: none        ← 内容可见

JS 接管后（<html> 加上 .js-reveal）
  .js-reveal .reveal opacity: 0   translateY(10px)       ← 开始隐藏
  + .is-in           opacity: 1   transform: none        ← 进入视口后揭示

减弱动效
  两态均 !important 强制 opacity:1 / transform:none / transition:none
```

关键在于**顺序**：CSS 的默认态是可见，隐藏只发生在 JS 主动加类之后。
这样 JS 失败、被拦、或爬虫抓取时，页面是完整的。

> 这一条是原型阶段修掉的真实缺陷。初版把 `opacity: 0` 写成默认值，
> 结果任何没被滚到的区块永久不可见 —— 一个内容黑洞。详见决策日志交付物 6 记录。

### 2.2 触发参数

```js
rootMargin: '0px 0px -8% 0px'   // 元素进入视口 8% 后才算进入，避免贴边就触发
threshold:  0.06                // 露出 6% 即可，长区块不必等整块进来
```

`observe` 后即 `unobserve`：**揭示是一次性的**，回滚不会重播。
重播会让长页面反复动，读成不安定。

### 2.3 阶梯延迟（有封顶）

```js
e.target.style.transitionDelay = Math.min(i * 45, 180) + 'ms';
```

`i` 是本批回调里的序号。封顶 180ms 是必需的：
一屏内可能同时进入 20+ 个元素，不封顶时末位延迟接近 1 秒，
用户已经滚过去了内容才出来，会被读成页面卡住。

> 同样是实测发现的缺陷：初版无封顶，`stillHidden` 报出 21 个元素滞留。

### 2.4 兜底

```js
setTimeout(() => els.forEach(el => el.classList.add('is-in')), 2500);
```

2.5 秒后无条件揭示全部。IntersectionObserver 在某些嵌套滚动容器、
或页面被程序化滚动时可能不触发；这一行保证任何情况下都不留白。

### 2.5 承载揭示的元素清单

```
Hero        标签行 · 主标 · 副文 · 元信息行 · Hero 示意图
S1          区块头 · 四条链路行（逐条阶梯）
S2–S5       每阶段的 文案块 · 示意图
S6          区块头 · 五组能力行
S7          区块头 · 三个受众块
S8          收束陈述
```

不承载揭示的：导航、页脚、12 栏导轨、裁切编号、`hr` 规则线。
**结构元素不动**——这是"蓝图"气质的一部分，图纸的框不会淡入。

---

## 3. hover / focus 明细

| 元素 | 效果 | 数值 |
|---|---|---|
| 导航锚点 | 下划线由左展开 | `::after` `scaleX(0→1)`，`transform-origin: left`，`.18s` |
| 导航登录 | 箭头右移 | `span translateX(3px)`，`.18s` |
| S1 链路行 | 底色变化 + 名称右移 | `background: var(--paper-2)`；`.chain__name translateX(6px)`，`.18s` |
| 示意图 | 节点边框提亮 | `.vig:hover .vig__node { border-color: var(--accent-weak) }` |
| 能力行 | 无 hover | 非交互元素，不给假可点反馈 |

**位移只有 3px 与 6px 两个值**，且都是水平方向。
垂直位移留给揭示（10px），不在 hover 里用——两者混用会读成抖动。

**禁止**：卡片 `translateY` 上浮（那是方向 B 的语汇，A 无卡片）、
`box-shadow` 加深（A 无阴影）、`scale` 放大（发丝线放大会失真）。

---

## 4. 键盘与焦点

```css
:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
```

- 用 `:focus-visible` 而非 `:focus`，鼠标点击不出现焦点环
- `outline` 而非 `box-shadow`，因为 A 方向全页无阴影
- `offset: 3px` 让焦点环脱离发丝线，不与 1px 边界糊在一起

**skip link**（`.skip`）：默认 `top: -100px`，`:focus` 时 `top: 12px`，`.16s` 过渡。
它被检测脚本的 tap-target 与 gate 49 检查显式排除（未聚焦时在视口外，量不到）。

**Tab 顺序**：文档流顺序即可，无 `tabindex` 干预。
可聚焦元素共 2（导航）+ 4（链路行）+ 1（页脚）= 7 个 + skip link。

---

## 5. 锚点滚动

```css
html { scroll-behavior: smooth; }
:target { scroll-margin-top: 8px; }
@media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }
```

**`scroll-margin-top` 为何只有 8px**：吸顶导航高 74px，看似需要约 96px 的让位，
但区块自身已有 128px 顶部内边距，天然让出约 54px 净空。
叠加 96px 会让锚点落点出现约 150px 空白——**实测过，确实难看**，所以退回 8px 缓冲。

真正的回归保障不是这个数值，而是 `tools/check-anchor.mjs`：
它模拟真实点击，然后断言**区块顶部第一个可读元素**（眉标签，不是 h2）
落在导航下沿之外。

实测 3 档 × 6 个锚点 = 18 个落点全过，净空 62–70px：

```
@768 / @1024 / @1440  ×  #chain #surface #stage-01 #stage-02 #stage-03 #stage-04
gap = 62 ~ 70px       全部 ok
```

注意断言对象是**眉标签**而不是 h2。用 h2 会漏判：
h2 在标签下方约 30–60px，即使标签已被导航压住，h2 仍可能测出"通过"。

---

## 6. 减弱动效降级（单一开关，全量生效）

```css
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  .reveal, .js-reveal .reveal {
    opacity: 1 !important; transform: none !important; transition: none !important;
  }
  * { animation: none !important; transition-duration: .01ms !important; }
}
```

JS 侧同时短路：

```js
if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
```

即**在加 `.js-reveal` 之前就返回**，隐藏态根本不会被应用。
CSS 的 `!important` 是第二道保险（应对运行中切换系统设置）。

降级后的页面 = 方向 A · 静态优先，内容 100% 完整。

---

## 7. 无障碍标注

| 处理 | 元素 |
|---|---|
| `aria-hidden="true"` | 全部 6 个示意图（`figure.vig`）、12 栏导轨、裁切编号、导航登录箭头、Hero 句读方块 |
| `aria-labelledby` | 全部 8 个 `section`，各指向自己的标题 id |
| `aria-label="主导航"` | `nav` |
| `.sr-only` | 需要给屏幕阅读器但视觉上不出现的文本 |

**示意图为何全部 `aria-hidden`**：它们是 CSS 绘制的抽象关系图，
没有可朗读的语义；旁边的文案已经把内容说完了。
给它们编 alt 文本反而是重复朗读。

---

## 8. 移动端交互差异（< 768px）

| 项 | 桌面 | 移动端 | 原因 |
|---|---|---|---|
| 导航锚点 | 显示 | **隐藏** | gate 49：胶囊被挤压后三个可点文本全部折两行。页面短，不设 hamburger |
| 裁切编号 | `≥ 1024px` 显示 | 隐藏 | 挂在文案栏外侧留白，窄屏没有那块留白 |
| 阶段栏位 | 12 栏，文案 5 栏 / 示意 6 栏，交替翻转 | 单列全宽堆叠 | 发丝线布局在窄屏最干净的退化方式 |
| 点击区 | `.tap::before inset: -8px -6px` | `inset: -10px -8px` | 触摸需要更大命中区 |
| 揭示动效 | 同桌面 | 同桌面 | 不为窄屏单独降级；减弱动效开关才是降级入口 |

**移动端导航只剩登录一项**这件事，是 gate 49 修复的连带结果，
在结构上反而强化了登录。靠三件事把它压回"次级"：
14px 常规字重文字链（非按钮、无填充、无边框）、右对齐不居中、不用强调色作背景。

---

## 9. 点击区扩域（`.tap`）

```css
.tap { position: relative; }
.tap::before { content: ""; position: absolute; inset: -10px -8px; }
@media (min-width: 768px) { .tap::before { inset: -8px -6px; } }
```

用在两个登录链接上。**为什么不用 padding**：
弱化的文字链一旦有内边距就开始像按钮，破坏"登录不是转化按钮"的要求。
伪元素不占布局，视觉尺寸完全不变。

验证方式是**真实命中测试**而非盒子尺寸：
`tools/check-landing.mjs` 用 `document.elementFromPoint` 在扩域上下边缘各探一次，
确认命中的确实是目标链接。只测 `getBoundingClientRect().height` 会漏判伪元素扩域。

> 初版这三个链接只有约 22px 高，320–414px 全档不达标。是脚本测出来的，看图看不出来。

---

## 10. Phase 2 实现注意（落到 Next.js 时）

| 事项 | 处置 |
|---|---|
| 揭示脚本是客户端行为 | 首发页主体保持 Server Component；揭示逻辑放独立的 `"use client"` 小组件，或用 `<Script>`。不要为了 20 行 JS 把整页变成客户端组件 |
| 不新增依赖 | 不装动效库。`package.json` 不应因本页产生任何变更 |
| `prefers-reduced-motion` | Tailwind v4 用 `motion-reduce:` 变体，或直接在 `globals.css` 写媒体查询。两种都可以，选一种别混 |
| 验收必须继承 `stillHidden` | `tools/shot-landing.mjs` 的这一项要进 acceptance spec，否则揭示滞留会在未来悄悄回归 |
| 验收必须继承锚点净空 | `tools/check-anchor.mjs` 的断言同理 |
| 不改 `globals.css` 现有动效 | marquee keyframes 与 120–160ms 过渡是后台页在用的，本页不碰 |

---

## 11. 量测口径（Phase 2 验收沿用）

| 脚本 | 断言 | 当前结果 |
|---|---|---|
| `tools/check-landing.mjs` | 7 档（320/375/390/414/768/1024/1440）无横向滚动、`overflow-x: clip`、无折行可点标签、无超宽元素、点击区达标、无斜体标题、无禁用效果 | **全过** |
| `tools/shot-landing.mjs` | 3 档（1440/390/320）滚完整页后 `stillHidden === 0` | **0 / 0 / 0** |
| `tools/check-anchor.mjs` | 3 档 × 6 锚点，落点第一个可读元素在导航下沿之外 | **18/18 过，净空 62–70px** |
