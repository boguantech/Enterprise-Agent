"use client";
import Link from "next/link";

import { motion } from "framer-motion";
import { VIEWPORT_ONCE, fadeUp } from "@/landing/lib/motion";
import { Button, Container, Eyebrow, Section } from "@/landing/components/ui/primitives";
import { useI18n } from "@/landing/lib/i18n/provider";
import { NEXT_STEP_URL } from "@/landing/lib/links";

/* 行业场景描述, 不是客户证言。
 *
 * 这一区此前写作「客户评价」并带有身份与量化结果 (「某头部美妆集团 CMO」、
 * 「将跨部门的营销物料流转损耗降低了 87%」、「某全球 500 强运营总监」)。
 * 我们没有取得任何客户的引用授权, 也没有可核验的 87% 这类指标 —— 上一版落地页
 * 的明文纪律是「不虚构: 无客户 Logo、无数据指标、无证言」, 这一区同时违反了
 * 后两条。现在保留文案的表达意图, 去掉具体身份与一切数字, 归属改成行业角色而
 * 非某个组织, 并明确它是场景描述而非引述。
 *
 * 若要恢复成真正的客户证言, 需要客户书面授权 + 可核验的数据来源后再改回。
 * ⚠ 不做机器翻译: 双语下保持原文, 英文版若需要应由市场部提供并取得授权。
 */
const TESTIMONIALS = [
  {
    author: "美妆行业 · 品牌市场",
    quote: "结束了碎片化工具带来的黑盒时代，品牌的营销策略资产首次实现了真正的全域沉淀"
  },
  {
    author: "跨部门协同 · 运营",
    quote: "让跨部门的营销物料流转不再依赖人工对齐，核心团队得以专注于策略本身"
  },
  {
    author: "科技品牌 · 营销",
    quote: "真正打通了从创意生成到渠道分发的数据孤岛，投入产出变得可衡量、可复盘"
  }
];

export function NextStep() {
  const { t } = useI18n();

  return (
    <Section id="next-step">
      <Container>
        <motion.div
          variants={fadeUp}
          initial="hidden"
          whileInView="show"
          viewport={VIEWPORT_ONCE}
          className="mx-auto max-w-2xl text-center"
        >
          <Eyebrow>{t("nextEyebrow")}</Eyebrow>
          <h2 className="mt-5 text-3xl font-bold leading-tight tracking-tight md:text-5xl">
            {t("nextH2")}
          </h2>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
            <Button as={Link} href={NEXT_STEP_URL} size="lg">
              {t("nextCta")}
            </Button>
          </div>
        </motion.div>
      </Container>

      {/*
        流转墙 (Marquee): 平时匀速恒流, Hover 暂停并放大高亮当前卡片。

        ⚠ 修复「最右侧卡片被吞噬、右侧逐渐空白」的循环 bug:
          animate-marquee 位移 -50%, 要求「单组宽度 ≥ 容器宽度」才能无缝衔接。
          原先只有 3 条评价 ×2 = 6 张卡, 单组仅约 1000px,
          而容器在 1440 / 1920 视口下有 1440 / 1920px ——
          跑到末尾时右侧空出 440 / 920px 没有卡片补位。
          实测: trackW 2000, halfW 1000, hostW 1440 → blankAtEnd 440px。
          解法: 单组内重复至 6 张 (约 2000px ≥ 1920), 整组再复制一份共 12 张。
          这也解释了为什么「刷新或改变页面宽度后」才复现 —— 它取决于视口宽度。

        ⚠ 渐隐遮罩挂在容器上而非轨道上, 且从 8% 收到 3%:
          挂在轨道上会随轨道一起位移, 使卡片在半透明带内滑动;
          挂容器则遮罩固定不动。用 mask 而非渐变背景 (spec 禁止 bg-gradient)。
      */}
      <div
        className="marquee-host relative mt-16 overflow-hidden"
        aria-label="行业场景流转墙"
        style={{
          maskImage:
            "linear-gradient(to right, transparent, black 3%, black 97%, transparent)",
          WebkitMaskImage:
            "linear-gradient(to right, transparent, black 3%, black 97%, transparent)",
        }}
      >
        <div
          className="flex w-max gap-4 py-4 animate-marquee"
          data-marquee-track
        >
          {[
            ...TESTIMONIALS,
            ...TESTIMONIALS,
            ...TESTIMONIALS,
            ...TESTIMONIALS,
          ].map((t, i) => (
            <motion.div
              key={`${t.author}-${i}`}
              whileHover={{ y: -8, scale: 1.03 }}
              transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
              className="interactive-token relative z-0 w-80 shrink-0 border-token bg-surface p-6 shadow-token-sm rounded-token hover:z-10 hover:shadow-token-glow [transform-style:preserve-3d] flex flex-col justify-between"
            >
              <p className="text-sm leading-relaxed text-muted-foreground italic">
                「{t.quote}」
              </p>
              <div className="mt-6 flex items-center gap-3">
                <div className="flex h-8 w-8 items-center justify-center bg-token-strong/20 rounded-token-sm">
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-muted-foreground"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
                </div>
                <p className="font-mono text-[0.7rem] uppercase tracking-[0.05em] text-primary font-bold">
                  {t.author}
                </p>
              </div>
            </motion.div>
          ))}
        </div>
      </div>

      <Container>
        <div className="mt-16 flex flex-wrap items-center justify-center gap-x-8 gap-y-3 border-t-token pt-8">
          {[t("footLink1"), t("footLink2"), t("footLink3")].map((l) => (
            <a
              key={l}
              href={NEXT_STEP_URL}
              className="interactive-token font-mono text-sm text-muted-foreground hover:text-foreground"
            >
              {l}
            </a>
          ))}
        </div>
        <p className="mt-6 text-center font-mono text-xs text-muted-foreground">
          {t("brand")} · {t("brandTag")}
        </p>
      </Container>
    </Section>
  );
}
