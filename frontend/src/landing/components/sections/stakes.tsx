"use client";

import NumberFlow, { type Format } from "@number-flow/react";
import { motion } from "framer-motion";
import { VIEWPORT_ONCE, fadeUp, zPushIn } from "@/landing/lib/motion";
import { Container, Eyebrow, Section } from "@/landing/components/ui/primitives";
import { useI18n } from "@/landing/lib/i18n/provider";

/** 中文原文逐字取自 qianyan_landing_v4_marketing.html (SSOT 派生), 未作改写;
    现已移入 lib/i18n/dict.ts 以支持双语。 */
const ITEM_KEYS = [
  { no: 1, title: "stake1", body: "stake1Body" },
  { no: 2, title: "stake2", body: "stake2Body" },
  { no: 3, title: "stake3", body: "stake3Body" },
] as const;

const STAKE_NUMBER_FORMAT: Format = {
  minimumIntegerDigits: 2,
  useGrouping: false,
};

/**
 * copy.md §3 物理拓扑排版: 左右分栏穿梭式 (Left-Right Split)
 *   左侧标题区 Sticky 粘性定位, 右侧 3 项滚动穿梭。
 * 右侧入场动效: 3D Z 轴推入聚焦 — 由暗黑深处放大推至眼前。
 */
export function Stakes() {
  const { t } = useI18n();

  return (
    <Section id="stakes">
      <Container>
        <div className="grid gap-12 md:grid-cols-2 md:gap-16">
          {/*
            左栏: Sticky 且内容在视口内垂直居中。

            ⚠ 三个都被数据否掉的写法, 别再踩:
              1. h-fit + top-28 → 左栏塌成内容高度(实测 172px), 粘住后贴页面上方
              2. h-screen → leftColH(900) == gridH(900), 无可粘余量, 直接随页滚
                 (boxTop 实测 -288), 还把 gridH 从 1124 压到 900 挤坏右栏
              3. 内层 min-h-[70vh] → 又把外层撑到与网格等高, 同一个坑换位置踩
            正解: 外层 h-fit 保证 sticky 生效, 粘附点直接设在
                  「视口中线 − 内容半高」= top-[calc(50vh-6.2rem)];
                  再靠右栏 min-h 提供滚动行程。
            验证: boxTop 在三个滚动深度恒为 351px, innerCenterY == 450。
          */}
          <div className="md:sticky md:top-[calc(50vh-6.2rem)] md:h-fit md:self-start">
            <motion.div
              variants={fadeUp}
              initial="hidden"
              whileInView="show"
              viewport={VIEWPORT_ONCE}
            >
              <Eyebrow>{t("stakesEyebrow")}</Eyebrow>
              <h2 className="mt-5 text-3xl font-bold leading-tight tracking-tight md:text-4xl">
                {t("stakesH2a")}
                <br />
                {t("stakesH2b")}
              </h2>
              {/* ⚠ max-w-md 会让这句在第二行只剩一个字 (挂尾)。
                  收到 max-w-sm 并在语义停顿处主动断行, 两行各自成句。 */}
              <p className="mt-5 max-w-sm leading-relaxed text-muted-foreground">
                {t("stakesLead1")}
                <br className="hidden sm:inline" />
                {t("stakesLead2")}
              </p>
            </motion.div>
          </div>

          {/*
            右栏: 3D Z 轴推入。

            ⚠ 每张卡给 min-h 是左栏 sticky 能否粘住的前提 ——
              sticky 可粘余量 = 容器高 − 元素高 − top。
              实测原先 rightColH 仅 630px, 内容 198px + top 351px,
              余量只剩 81px, 左栏几乎立刻随页滚出(boxTop 一路降到 -280)。
              现每卡 min-h-[34vh], 右栏约 1000px+, 余量充足, 左栏才真正粘住。
              这也与 §6 工作台用 min-h 制造滚动行程的做法一致。
          */}
          <ol className="space-y-6" style={{ perspective: "1000px" }}>
            {ITEM_KEYS.map((item) => (
              <motion.li
                key={item.no}
                variants={zPushIn}
                initial="hidden"
                whileInView="show"
                viewport={{ once: true, amount: 0.5 }}
                className="flex flex-col justify-center border-token bg-surface p-6 shadow-token-md rounded-token md:min-h-[34vh] md:p-7"
                style={{ transformStyle: "preserve-3d" }}
              >
                <span className="font-mono text-sm font-semibold text-primary">
                  <NumberFlow
                    value={item.no}
                    format={STAKE_NUMBER_FORMAT}
                    animated={false}
                  />
                </span>
                <h3 className="mt-2 text-xl font-bold tracking-tight md:text-2xl">
                  {t(item.title)}
                </h3>
                <p className="mt-3 leading-relaxed text-muted-foreground">
                  {t(item.body)}
                </p>
              </motion.li>
            ))}
          </ol>
        </div>
      </Container>
    </Section>
  );
}
