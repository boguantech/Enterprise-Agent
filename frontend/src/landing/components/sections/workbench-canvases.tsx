"use client";

import NumberFlow from "@number-flow/react";
import {
  animate,
  motion,
  useMotionValue,
  useMotionValueEvent,
  useReducedMotion,
} from "framer-motion";
import { useEffect, useState } from "react";
import { EASE_CINEMATIC, T_BASE } from "@/landing/lib/motion";
import { useI18n } from "@/landing/lib/i18n/provider";
import { cn } from "@/landing/lib/utils";

/* ============================================================================
   §6 四步各自的画布 —— 四种形态, 不再共用一个「字段+按钮」模板
   ----------------------------------------------------------------------------
   01 入库  逐条向下吸入 + 计数跳动        (方案 01-A)
   02 写字  先出骨架, 再逐行逐字填入        (方案 02-B + 打字机)
   03 排版  双卡并列, 按渠道风格成型        (方案 03-A)
   04 读数  折线逐段画出 + 数字沿上沿跳动    (方案 04-B ∪ 04-C)

   ⚠ 共同约束:
     · 只动 transform / opacity / box-shadow, 不碰布局属性
     · 状态迁移一律放进 setTimeout 回调, 不在 effect 体内同步 setState
     · reduced-motion 下直接落终态, 无循环、无补间
     · 不用 ✓ 符号
     · 节点不得靠 opacity 压暗后叠在描边上 (§4 环踩过的坑)
   ========================================================================== */

/**
 * 步进器: active 为真时从 0 走到 count。
 * loop=true 时到顶后停 holdMs 再归零重播 (用于需要持续有画面的步骤);
 * loop=false 时到顶即停。换步由 key 重挂载而重置。
 */
function useSequence(
  count: number,
  active: boolean,
  stepMs: number,
  loop = false,
  holdMs = 1400,
) {
  const [i, setI] = useState(0);

  useEffect(() => {
    if (!active) return;
    const atEnd = i >= count;
    if (atEnd && !loop) return;
    // 状态迁移一律放进 setTimeout 回调, 不在 effect 体内同步 setState
    const t = setTimeout(
      () => setI(atEnd ? 0 : i + 1),
      atEnd ? holdMs : stepMs,
    );
    return () => clearTimeout(t);
  }, [i, count, active, stepMs, loop, holdMs]);

  return active ? i : count;
}

function Readout({
  label,
  value,
  unit,
  duration = 520,
}: {
  label: string;
  value: number;
  unit: string;
  duration?: number;
}) {
  const { locale } = useI18n();

  return (
    <div className="mt-4 flex items-baseline justify-between gap-2 border-t-token pt-3.5">
      <span className="font-mono text-[0.7rem] uppercase tracking-[0.18em] text-muted-foreground">
        {label}
      </span>
      <span className="text-2xl font-bold tabular-nums tracking-tight">
        <NumberFlow
          value={value}
          locales={locale === "zh" ? "zh-CN" : "en-US"}
          format={{ maximumFractionDigits: 0, useGrouping: true }}
          trend={1}
          willChange
          transformTiming={{
            duration,
            easing: "cubic-bezier(0.16, 1, 0.3, 1)",
          }}
          spinTiming={{
            duration,
            easing: "cubic-bezier(0.16, 1, 0.3, 1)",
          }}
          opacityTiming={{
            duration: Math.min(duration, 260),
            easing: "ease-out",
          }}
        />
        <span className="ml-1 text-sm font-semibold text-muted-foreground">
          {unit}
        </span>
      </span>
    </div>
  );
}

/* ─────────────────────── 01 数据沉淀 · 入库 ─────────────────────── */

/* 文件名类内容不翻译 (产品手册.pdf 等属示例文件名, 双语下保持一致) */
const SOURCES = ["产品手册.pdf", "品牌规范.doc", "历史素材 ×12"];
const BASE_FROM = 125;

/**
 * 01 入库 —— 三条资料逐条「落位入库」。
 *
 * ⚠ 修复「翻到数据沉淀页时左侧一片空白」:
 *   原写法 opacity: gone ? 0 : 1 让吸入的条目淡出到 0 且永不恢复,
 *   序列跑完三条全隐形 → 画布空白。
 *   实测: visibleRows 由 8 掉到 7 后不再回升。
 *   现改为「落位」而非「消失」—— 条目始终可见, 入库后转为主色描边并
 *   出现入库标记; 且序列循环重播, 任何时刻画布都有内容。
 */
export function IngestCanvas({ active }: { active: boolean }) {
  const { t } = useI18n();
  const reduce = useReducedMotion();
  // +1 是让「全部入库」的终态停留一拍, 然后归零重播
  const step = useSequence(SOURCES.length + 1, active && !reduce, 780, true);
  const landed = reduce ? SOURCES.length : Math.min(step, SOURCES.length);

  return (
    <div>
      <div className="space-y-1.5">
        {SOURCES.map((s, idx) => {
          const isIn = idx < landed;
          return (
            <motion.div
              key={s}
              /* 只动 x 与 border/背景 —— 绝不把 opacity 降到 0 */
              animate={{ x: isIn ? 6 : 0 }}
              transition={reduce ? { duration: 0 } : T_BASE}
              className={cn(
                "flex items-center justify-between gap-2 border-token px-2.5 py-1.5 rounded-token-sm",
                isIn ? "bg-surface-2" : "bg-background",
              )}
              style={{ borderColor: isIn ? "var(--primary)" : undefined }}
            >
              <span className="truncate text-xs">{s}</span>
              <motion.span
                aria-hidden
                animate={{ opacity: isIn ? 1 : 0.45 }}
                transition={reduce ? { duration: 0 } : T_BASE}
                className="shrink-0 font-mono text-[0.6rem] tracking-tighter text-primary"
              >
                {isIn ? t("inStore") : "→→→"}
              </motion.span>
            </motion.div>
          );
        })}
      </div>
      <Readout
        label={t("mIngest")}
        value={BASE_FROM + landed}
        unit={t("uItem")}
      />
    </div>
  );
}

/* ─────────────────────── 02 策略生成 · 写字 ─────────────────────── */

const FIELD_KEYS = [
  { k: "fieldAudience", v: "valAudience" },
  { k: "fieldScene", v: "valScene" },
  { k: "fieldPain", v: "valPain" },
] as const;

const CHAR_MS = 42;

/** 先出三行骨架, 再逐行逐字写入 —— 骨架体现「先拆解结构」, 逐字保住打字机 */
export function StrategyCanvas({ active }: { active: boolean }) {
  const { t } = useI18n();
  const reduce = useReducedMotion();
  const [row, setRow] = useState(0); // 当前正在写第几行
  const [n, setN] = useState(0); // 当前行已写字数
  const strategyCount =
    25 +
    (reduce ? FIELD_KEYS.length : Math.min(row, FIELD_KEYS.length));

  useEffect(() => {
    if (!active || reduce || row >= FIELD_KEYS.length) return;

    const target = t(FIELD_KEYS[row].v);
    let delay: number;
    let next: () => void;

    if (n < target.length) {
      delay = CHAR_MS;
      next = () => setN((v) => v + 1);
    } else {
      delay = 300; // 本行写完, 略停再换行
      next = () => {
        setRow((v) => v + 1);
        setN(0);
      };
    }
    /* ⚠ 定时器变量必须叫 timer 而非 t: 后者会遮蔽 i18n 的 t(), 导致
       「Block-scoped variable 't' used before its declaration」 */
    const timer = setTimeout(next, delay);
    return () => clearTimeout(timer);
  }, [row, n, active, reduce, t]);

  return (
    <div>
      <div className="space-y-1.5">
        {FIELD_KEYS.map((f, i) => {
          const done = reduce || i < row;
          const writing = !reduce && i === row;
          const full = t(f.v);
          const text = done ? full : writing ? full.slice(0, n) : "";
          return (
            <div
              key={f.k}
              className="flex items-center gap-2 border-token bg-background px-2.5 py-1.5 rounded-token-sm"
            >
              <span className="w-8 shrink-0 font-mono text-[0.6rem] text-muted-foreground">
                {t(f.k)}
              </span>
              <span className="relative min-w-0 flex-1">
                {/* 骨架条: 该行还没轮到时占位 */}
                <motion.span
                  aria-hidden
                  animate={{ opacity: done || writing ? 0 : 1 }}
                  transition={reduce ? { duration: 0 } : T_BASE}
                  className="absolute inset-y-[3px] left-0 w-2/3 bg-token-strong/30 rounded-token-sm"
                />
                <span className="block truncate text-xs font-semibold">
                  {text}
                  {writing && (
                    <span
                      aria-hidden
                      className="ml-0.5 inline-block h-3 w-px translate-y-[1px] bg-primary animate-pulse-node"
                    />
                  )}
                </span>
              </span>
            </div>
          );
        })}
      </div>
      <Readout
        label={t("mStrategy")}
        value={strategyCount}
        unit={t("uPiece")}
      />
    </div>
  );
}

/* ─────────────────────── 03 文案生产 · 排版 ─────────────────────── */

const GZH_BODY = ["100%", "88%", "96%", "72%", "92%", "64%"];

export function ProduceCanvas({ active }: { active: boolean }) {
  const { t } = useI18n();
  const reduce = useReducedMotion();
  const phase = useSequence(6, active && !reduce, 140);
  const built = reduce || phase >= 1;
  const produced = reduce ? 46 : 40 + phase;

  return (
    <div>
      <div className="grid grid-cols-2 gap-2.5">
        {/* 小红书: 竖图 + 标签 */}
        <div className="border-token bg-background p-2 rounded-token-sm">
          <p className="mb-1.5 font-mono text-[0.6rem] font-semibold text-primary">
            小红书
          </p>
          <motion.div
            animate={{ opacity: built ? 1 : 0.25 }}
            transition={reduce ? { duration: 0 } : T_BASE}
            className="grid grid-cols-3 gap-0.5"
          >
            {[0, 1, 2].map((i) => (
              <span
                key={i}
                className="aspect-[3/4] bg-token-strong/40 rounded-token-sm"
              />
            ))}
          </motion.div>
          <motion.div
            animate={{ opacity: built ? 1 : 0 }}
            transition={
              reduce ? { duration: 0 } : { ...T_BASE, delay: 0.18 }
            }
            className="mt-1.5 flex gap-1"
          >
            {["#通勤", "#效率"].map((t) => (
              <span key={t} className="text-[0.55rem] text-primary">
                {t}
              </span>
            ))}
          </motion.div>
        </div>

        {/* 公众号: 标题 + 正文 + 引述 + 配图 */}
        <div className="border-token bg-background p-2 rounded-token-sm">
          <p className="mb-1.5 font-mono text-[0.6rem] font-semibold text-primary">
            公众号
          </p>
          <motion.span
            animate={{ opacity: built ? 1 : 0.2, width: built ? "78%" : "24%" }}
            transition={reduce ? { duration: 0 } : T_BASE}
            className="block h-1.5 bg-token-strong/55 rounded-token-sm"
          />
          <div className="mt-1.5 space-y-[3px]">
            {GZH_BODY.map((w, i) => (
              <motion.span
                key={i}
                animate={{ opacity: built ? 1 : 0.2, width: built ? w : "18%" }}
                transition={
                  reduce
                    ? { duration: 0 }
                    : { ...T_BASE, delay: 0.06 + i * 0.05 }
                }
                className="block h-[3px] bg-token-strong/40 rounded-token-sm"
              />
            ))}
          </div>
          <motion.div
            animate={{ opacity: built ? 1 : 0 }}
            transition={reduce ? { duration: 0 } : { ...T_BASE, delay: 0.42 }}
            className="mt-1.5 border-l-token pl-1.5"
          >
            {["70%", "52%"].map((w, i) => (
              <span
                key={i}
                className="mt-[3px] block h-[3px] bg-primary/35 rounded-token-sm"
                style={{ width: w }}
              />
            ))}
          </motion.div>
          <motion.span
            animate={{ opacity: built ? 1 : 0 }}
            transition={reduce ? { duration: 0 } : { ...T_BASE, delay: 0.52 }}
            className="mt-1.5 block h-4 w-full bg-token-strong/25 rounded-token-sm"
          />
        </div>
      </div>
      <Readout label={t("mProduce")} value={produced} unit={t("uUnit")} />
    </div>
  );
}

/* ─────────────────────── 04 成效回流 · 读数 ─────────────────────── */

/* 实际线折点 (viewBox 120×46)。数字沿这条线上沿跑, 必须按弧长参数化 ——
   pathLength 是按弧长归一的, 用线性插值会与描线头脱节。 */
const PTS: [number, number][] = [
  [4, 36],
  [30, 31],
  [56, 22],
  [82, 14],
  [112, 7],
];
const SEGS = PTS.slice(1).map(([x, y], i) =>
  Math.hypot(x - PTS[i][0], y - PTS[i][1]),
);
const TOTAL = SEGS.reduce((a, b) => a + b, 0);

function pointAt(t: number): [number, number] {
  let remain = Math.max(0, Math.min(1, t)) * TOTAL;
  for (let i = 0; i < SEGS.length; i++) {
    if (remain <= SEGS[i]) {
      const r = SEGS[i] === 0 ? 0 : remain / SEGS[i];
      const [x0, y0] = PTS[i];
      const [x1, y1] = PTS[i + 1];
      return [x0 + (x1 - x0) * r, y0 + (y1 - y0) * r];
    }
    remain -= SEGS[i];
  }
  return PTS[PTS.length - 1];
}

const FROM = 1240;
const PEAK = 1284;

export function ReflowCanvas({ active }: { active: boolean }) {
  /* ⚠ 别名为 tr: 本组件已有表示路径进度的状态变量 t, 直接解构会撞名 */
  const { t: tr } = useI18n();
  const reduce = useReducedMotion();
  const progress = useMotionValue(reduce ? 1 : 0);
  const [t, setT] = useState(reduce ? 1 : 0);
  const [readout, setReadout] = useState(reduce ? PEAK : FROM);

  // MotionValue 订阅回调不属于 effect 体, 此处 setState 不触发 set-state-in-effect
  useMotionValueEvent(progress, "change", (v) => setT(v));

  useEffect(() => {
    if (reduce || !active) return;
    const timer = setTimeout(() => setReadout(PEAK), 0);
    const controls = animate(progress, 1, {
      duration: 1.5,
      ease: EASE_CINEMATIC,
    });
    return () => {
      clearTimeout(timer);
      controls.stop();
    };
  }, [progress, reduce, active]);

  const [hx, hy] = pointAt(reduce ? 1 : t);
  /* left 已删: 沿曲线飞的小数字按要求移除, 不再需要横向定位 */

  return (
    <div>
      <div className="relative h-[4.25rem]">
        <svg viewBox="0 0 120 46" className="h-full w-full" aria-hidden>
          {/* 预测线: 虚线常驻 */}
          <polyline
            points="4,35 30,30 56,26 82,21 112,17"
            fill="none"
            stroke="var(--border-strong)"
            strokeWidth="1"
            strokeDasharray="3 3"
          />
          {/* 实际线: 逐段画出 */}
          <motion.polyline
            points={PTS.map((p) => p.join(",")).join(" ")}
            fill="none"
            stroke="var(--primary)"
            strokeWidth="1.6"
            strokeLinecap="round"
            style={{ pathLength: progress }}
          />
          <circle cx={hx} cy={hy} r="2" fill="var(--primary)" />
        </svg>
      </div>

      <div className="mt-1 flex gap-3">
        <span className="font-mono text-[0.6rem] text-muted-foreground">
          — — {tr("predicted")}
        </span>
        <span className="font-mono text-[0.6rem] text-primary">
          —— {tr("actual")}
        </span>
      </div>

      {/* 方案 04-D: 全页只保留这一个数字, 随曲线绘制滚动上升。
          原先沿曲线上沿飞的小数字已按要求删除 —— 一个页面一个数据。 */}
      <Readout
        label={tr("mReflow")}
        value={reduce ? PEAK : readout}
        unit={tr("uTime")}
        duration={1500}
      />
    </div>
  );
}
