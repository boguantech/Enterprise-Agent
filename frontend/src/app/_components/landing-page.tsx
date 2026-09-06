import Link from "next/link";

import { LandingReveal } from "./landing-reveal";

/**
 * 公开品牌展示首发页（路由 /）。Server Component，HTML 首屏直出。
 *
 * 视觉方向：蓝图刻线 —— 浅色单一纸面，1px 发丝线承担结构，零卡片零阴影零圆角。
 * 叙事结构：四阶段工作流（读懂 → 产出 → 交付 → 回流）。
 *
 * 三条内容纪律：
 *   · 不虚构：无客户 Logo、无数据指标、无证言、无未具备的功能
 *   · 无转化机制：无表单、无试用、登录仅作弱化的次级导航项（导航与页脚共 2 处）
 *   · 抽象示意：全部图形由 CSS 绘制，不使用产品截图，不依赖任何接口
 *
 * 样式落位见 globals.css 末尾的首发页区块；token 作用域限定在 [data-landing]。
 */

const CHAIN = [
  { n: "01", name: "读懂", desc: "企业与商品规范 · 知识沉淀 · 品牌语调", href: "#stage-01" },
  { n: "02", name: "产出", desc: "选题 · 图文 · 短视频脚本 · 配图与海报", href: "#stage-02" },
  { n: "03", name: "交付", desc: "审核流转 · 团队确认 · 全程留痕", href: "#stage-03" },
  { n: "04", name: "回流", desc: "表现录入 · 分平台校准 · 内容覆盖", href: "#stage-04" },
] as const;

const SURFACE = [
  { k: "企业资产", v: "商品与服务规范 · 知识沉淀 · 品牌套件 · 素材资产 · KOL 与合作" },
  // 创作产出为 4 项：原有第 5 项「内容提案」在代码里只是审核提交的枚举值，
  // 没有对应功能入口，已移除。请勿为凑齐 5 项补回来。
  { k: "创作产出", v: "选题工坊 · 图文创作 · 短视频脚本 · 配图与海报" },
  { k: "审核交付", v: "审核流转 · 交付确认 · 渠道配置 · 任务编排" },
  { k: "洞察回流", v: "表现录入 · 分平台校准 · 内容覆盖 · 报表" },
  { k: "平台底座", v: "多工作空间 · 模型与供应商配置 · 对话助手与长期记忆 · 权限与配额" },
] as const;

const AUDIENCE = [
  { who: "内容营销团队", ctx: "同时服务多个品牌与项目，交付量大。", care: "换人换项目，口径不变" },
  { who: "增长团队", ctx: "需要持续供应内容支撑渠道增长。", care: "内容规划有依据" },
  { who: "企业运营团队", ctx: "把 AI 引入既有运营流程。", care: "流程受控、可交代" },
] as const;

/** 眉标签：等宽编号 + 宽字距中文。 */
function Eyebrow({ n, text }: { n: string; text: string }) {
  return (
    <span className="lp-label">
      <span className="lp-label__n">{n}</span>
      <span className="lp-label__t">{text}</span>
    </span>
  );
}

/** 分支枢纽示意：一个源头分出若干去处。用于 Hero 与阶段 01/02。 */
function HubVignette({
  hub,
  nodes,
  active,
  cols,
}: {
  hub: string;
  nodes: readonly string[];
  active: number;
  cols: 3 | 4;
}) {
  return (
    <figure className={`lp-vig lp-vig--${cols} lp-reveal m-0`} aria-hidden="true">
      <div className="lp-vig__hub">{hub}</div>
      <div className="lp-vig__stem" />
      <div className="lp-vig__branch">
        <div className="lp-vig__row">
          {nodes.map((node, i) => (
            <div className="lp-vig__cell" key={node}>
              <span className={`lp-vig__node${i === active ? " lp-vig__node--on" : ""}`}>{node}</span>
            </div>
          ))}
        </div>
      </div>
    </figure>
  );
}

/**
 * 阶段区块外壳：承载 12 栏导轨、裁切编号与交替翻转。
 *
 * 注意 className 里插值放在最前：若写成 `py-[112px]${flip ? ... }`，
 * Tailwind 的类名提取器会把 `py-[112px]${flip` 当成一个候选而匹配失败，
 * 那条工具类不会被生成（实测 paddingTop 为 0，导致锚点落点被导航遮挡）。
 */
function Stage({
  id,
  n,
  eyebrow,
  title,
  body,
  quality,
  flip,
  children,
}: {
  id: string;
  n: string;
  eyebrow: string;
  title: string;
  body: string;
  quality: string;
  flip?: boolean;
  children: React.ReactNode;
}) {
  return (
    <section
      className={`${flip ? "lp-stage--flip " : ""}lp-snap-item relative overflow-x-clip py-[112px]`}
      id={id}
      aria-labelledby={`${id}-t`}
    >
      <div className="lp-rails" aria-hidden="true" />
      <div className="relative mx-auto max-w-[var(--lp-shell)] px-[var(--lp-gutter)]">
        <div className="lp-reveal mb-12 border-t-2 border-[var(--lp-ink)] pt-3">
          <Eyebrow n={n} text={eyebrow} />
        </div>
        <div className="lp-stage__grid">
          <div className="lp-stage__copy lp-reveal">
            <span className="lp-numeral" aria-hidden="true" data-value={Number(n)}>
              {n}
            </span>
            <h2
              className="relative m-0 text-[clamp(26px,2.2vw+14px,40px)] leading-[1.28]"
              id={`${id}-t`}
            >
              {title}
            </h2>
            <p className="relative mt-4 max-w-[34em] text-[15px] text-[var(--lp-muted)]">{body}</p>
            <p className="relative mt-7 border-l-2 border-[var(--lp-accent)] pl-4 text-[14px] text-[var(--lp-ink)]">
              {quality}
            </p>
          </div>
          {children}
        </div>
      </div>
    </section>
  );
}

/** 区块头：眉标签 + 标题 + 可选副文。 */
function BandHead({ n, eyebrow, title, id, sub }: { n: string; eyebrow: string; title: string; id: string; sub?: string }) {
  return (
    <div className="lp-reveal">
      <Eyebrow n={n} text={eyebrow} />
      <h2 className="m-0 mt-4 max-w-[22em] text-[clamp(24px,2vw+12px,36px)] leading-[1.3]" id={id}>
        {title}
      </h2>
      {sub ? <p className="mt-4 max-w-[40em] text-[15px] text-[var(--lp-muted)]">{sub}</p> : null}
    </div>
  );
}

export function LandingPage() {
  return (
    <div data-landing className="min-h-screen scroll-smooth">
      {/* lp-skip 这个类名是给验收测试用的排除标记：跳转链接未聚焦时在视口外，
          量不到真实尺寸，若不排除会被误判为触摸区不足与折行。 */}
      <a
        className="lp-skip lp-tap sr-only focus:not-sr-only focus:fixed focus:left-6 focus:top-3 focus:z-[60] focus:border focus:border-[var(--lp-rule)] focus:bg-[var(--lp-paper)] focus:px-3 focus:py-2 focus:text-[14px]"
        href="#main"
      >
        跳至主要内容
      </a>

      <div className="lp-nav-wrap">
        <nav className="lp-nav" aria-label="主导航">
          <span className="text-[15px] font-semibold tracking-[-0.01em] whitespace-nowrap">
            AI 内容营销平台
          </span>
          {/* 窄屏隐藏锚点：胶囊被挤压后三个可点文本会折行。页面短，不设汉堡菜单。 */}
          <div className="hidden gap-6 text-[14px] text-[var(--lp-muted)] md:flex">
            <a className="lp-nav__link lp-tap" href="#chain">
              能力链路
            </a>
            <a className="lp-nav__link lp-tap" href="#surface">
              平台能力
            </a>
          </div>
          <Link
            className="lp-login lp-tap ml-auto text-[14px] font-medium whitespace-nowrap"
            href="/login"
          >
            登录 <span className="lp-login__arrow" aria-hidden="true">→</span>
          </Link>
        </nav>
      </div>

      <main id="main">
        {/* S0 Hero */}
        <header className="lp-snap-item mx-auto max-w-[var(--lp-shell)] px-[var(--lp-gutter)] pt-[96px] pb-[96px]">
          <div className="grid items-center gap-12 lg:grid-cols-[1.05fr_0.95fr]">
            <div>
              <h1 className="lp-reveal m-0 text-[clamp(44px,5.4vw+8px,88px)] leading-[1.04] tracking-[-0.03em]">
                一次读懂
                <br />
                持续产出
                <span className="lp-period" aria-hidden="true" />
              </h1>
              <p className="lp-reveal mt-8 max-w-[36em] text-[16px] text-[var(--lp-muted)]">
                企业规范、知识与品牌语调沉淀一次，选题、图文、脚本与配图持续复用；审核与交付全程留痕。
              </p>
              {/* 受众行带场景限定，把「多品牌多项目」这条主线带进首屏 */}
              <div className="lp-reveal mt-10 border-t border-[var(--lp-rule)] pt-4 text-[13px] text-[var(--lp-neutral)]">
                <p>同时服务多个品牌与项目的内容、增长与运营团队</p>
              </div>
            </div>
            <HubVignette hub="一份规范" nodes={["选题", "图文", "脚本", "配图"]} active={1} cols={4} />
          </div>
        </header>

        {/* S1 链路总览 */}
        <section
          className="lp-snap-item mx-auto max-w-[var(--lp-shell)] px-[var(--lp-gutter)] py-[128px]"
          id="chain"
          aria-labelledby="chain-t"
        >
          <BandHead
            n="00"
            eyebrow="链路总览"
            title="一条完整的链路，不是一堆工具"
            id="chain-t"
            sub="从读懂要卖的东西开始，到持续产出、审核交付，再到真实表现回到下一轮规划。"
          />
          <hr className="my-10 h-px border-0 bg-[var(--lp-rule)]" />
          <div>
            {CHAIN.map((row) => (
              <a className="lp-chain__row lp-reveal" href={row.href} key={row.n}>
                <span className="lp-chain__n">{row.n}</span>
                <span className="lp-chain__name">{row.name}</span>
                <span className="lp-chain__desc">{row.desc}</span>
              </a>
            ))}
          </div>
        </section>

        {/* S2–S5 四阶段 */}
        <Stage
          id="stage-01"
          n="01"
          eyebrow="起点"
          title="先读懂你要卖的东西"
          body="企业与商品规范、产品资料与常见问答结构化沉淀；品牌色值、字体与语调统一维护，可从参考图提取风格。"
          quality="后续每一次创作，都基于同一份理解"
        >
          <div className="lp-stage__vig">
            <HubVignette
              hub="商品与服务规范"
              nodes={["知识沉淀", "品牌语调", "素材资产"]}
              active={0}
              cols={3}
            />
          </div>
        </Stage>

        <Stage
          id="stage-02"
          n="02"
          eyebrow="产出"
          title="让内容持续地产出"
          body="受众、场景与目标共同组织选题；图文、短视频脚本、配图与海报按平台格式适配，流式产出，即改即用；创作时自动匹配可用素材。"
          quality="换人、换项目，口径保持一致"
          flip
        >
          <div className="lp-stage__vig">
            <HubVignette
              hub="同一份知识"
              nodes={["选题工坊", "图文创作", "短视频脚本", "配图与海报"]}
              active={2}
              cols={4}
            />
          </div>
        </Stage>

        <Stage
          id="stage-03"
          n="03"
          eyebrow="交付"
          title="审核与交付全程留痕"
          body="内容进入审核流转，状态可追踪；发布动作由团队确认后执行。"
          quality="每一步都能回溯，发布始终由你决定"
        >
          <figure className="lp-stage__vig lp-reveal m-0" aria-hidden="true">
            <div className="lp-ladder">
              {[
                { n: "01", name: "草拟" },
                { n: "02", name: "审核" },
                { n: "03", name: "待团队确认", on: true },
                { n: "04", name: "已交付" },
              ].map((step) => (
                <div className={`lp-ladder__step${step.on ? " lp-ladder__step--on" : ""}`} key={step.n}>
                  <span className="lp-ladder__n">{step.n}</span>
                  <span className="lp-ladder__name">{step.name}</span>
                  <span className="lp-ladder__bar" />
                </div>
              ))}
            </div>
          </figure>
        </Stage>

        <Stage
          id="stage-04"
          n="04"
          eyebrow="回流"
          title="让结果回到下一轮"
          body="记录真实表现，按平台分别校准预期；内容覆盖缺口可被看见。"
          quality="下一轮规划依据真实表现，而非猜测"
          flip
        >
          <figure className="lp-stage__vig lp-reveal m-0" aria-hidden="true">
            <div className="lp-calib">
              {[
                { k: "平台 甲", w: "74%" },
                { k: "平台 乙", w: "42%" },
                { k: "平台 丙", w: "91%" },
              ].map((row) => (
                <div className="lp-calib__row" key={row.k}>
                  <span className="lp-calib__k">{row.k}</span>
                  <span className="lp-calib__track">
                    <span
                      className="lp-calib__fill"
                      style={{ "--lp-w": row.w } as React.CSSProperties}
                    />
                  </span>
                </div>
              ))}
              <span className="lp-calib__base" />
              <span className="lp-calib__baselabel">基准</span>
            </div>
          </figure>
        </Stage>

        {/* S6 平台能力面 */}
        <section
          className="lp-snap-item mx-auto max-w-[var(--lp-shell)] px-[var(--lp-gutter)] py-[128px]"
          id="surface"
          aria-labelledby="surf-t"
        >
          {/* 标题用「五组」而非具体模块数：模块数是随版本变化的快照值，
              且页面自身列出的分组数就能核对，不需要外部信源。 */}
          <BandHead n="05" eyebrow="平台能力" title="五组能力，覆盖从企业资产到洞察回流" id="surf-t" />
          <hr className="my-10 h-px border-0 bg-[var(--lp-rule)]" />
          <div>
            {SURFACE.map((group) => (
              <div
                className="lp-surface__group lp-reveal grid gap-2 border-b border-[var(--lp-rule-2)] px-1 py-6 md:grid-cols-[8em_minmax(0,1fr)] md:gap-8"
                key={group.k}
              >
                <span className="text-[14px] font-medium">{group.k}</span>
                <p className="m-0 text-[14px] text-[var(--lp-muted)]">{group.v}</p>
              </div>
            ))}
          </div>
        </section>

        {/* S7 为谁而建 */}
        <section
          className="lp-snap-item mx-auto max-w-[var(--lp-shell)] px-[var(--lp-gutter)] py-[128px]"
          aria-labelledby="aud-t"
        >
          <BandHead n="06" eyebrow="为谁而建" title="三类团队，同一条链路" id="aud-t" />
          <hr className="my-10 h-px border-0 bg-[var(--lp-rule)]" />
          <div className="grid gap-8 md:grid-cols-3">
            {AUDIENCE.map((col) => (
              <div
                className="lp-aud__col lp-reveal border-t border-[var(--lp-rule)] pt-5"
                key={col.who}
              >
                <h3 className="m-0 text-[17px]">{col.who}</h3>
                <p className="mt-3 text-[14px] text-[var(--lp-muted)]">{col.ctx}</p>
                <p className="mt-4 text-[13px] text-[var(--lp-accent)]">{col.care}</p>
              </div>
            ))}
          </div>
        </section>

        {/* S8 收束陈述 */}
        <section
          className="lp-snap-item mx-auto max-w-[var(--lp-shell)] px-[var(--lp-gutter)] pt-[144px] pb-[96px] lg:text-center"
          aria-labelledby="close-t"
        >
          <h2
            className="lp-reveal m-0 max-w-[26em] text-[clamp(28px,3.2vw+12px,56px)] leading-[1.24] tracking-[-0.026em] lg:mx-auto lg:max-w-[30em]"
            id="close-t"
          >
            内容营销的复利，来自可复用的知识、可追溯的流程和可依据的判断
          </h2>
          {/*
            此处刻意留空，不放登录链接。收束段落后的槽位在落地页惯例里是主 CTA 位；
            放登录会宣布「本页目标是让人登录」，与无转化机制的要求相悖。
            登录只出现在导航与页脚两个工具位。请勿在后续迭代中补一个 CTA 回来。
          */}
        </section>
      </main>

      <footer className="lp-snap-item border-t border-[var(--lp-rule)] py-8">
        <div className="mx-auto max-w-[var(--lp-shell)] px-[var(--lp-gutter)]">
          <div className="flex flex-wrap items-center gap-x-8 gap-y-3 text-[13px] text-[var(--lp-neutral)]">
            <span className="font-medium text-[var(--lp-ink)]">AI 内容营销平台</span>
            <span>一次读懂　持续产出</span>
            <Link className="lp-tap ml-auto" href="/login">
              登录
            </Link>
          </div>
        </div>
      </footer>

      <LandingReveal />
    </div>
  );
}
