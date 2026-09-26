/**
 * 流体与电影感 (Fluid & Cinematic) 动效物理引擎
 * ---------------------------------------------------------------
 * memory.md §4 【当前选用】流体与电影感
 * copy.md   §UX 基座: 0.4s - 0.6s 长尾缓动
 *
 * 这是「宏观入场」尺度, 与各 style 的「微观反馈」尺度 (--geo-micro,
 * 150-200ms) 完全分离, 两者互不干扰。
 *
 * 禁止 bounce / elastic / spring 曲线 (scrollytelling 自检清单红线)。
 */
import type { Transition, Variants } from "framer-motion";

/** 长尾缓动曲线 — 快起慢收, 电影级减速 */
export const EASE_CINEMATIC = [0.16, 1, 0.3, 1] as const;

export const T_FAST: Transition = {
  duration: 0.4,
  ease: EASE_CINEMATIC,
};

export const T_BASE: Transition = {
  duration: 0.5,
  ease: EASE_CINEMATIC,
};

export const T_SLOW: Transition = {
  duration: 0.6,
  ease: EASE_CINEMATIC,
};

/** 触发一次即止, 且必须整体进入视口一小段才触发 */
export const VIEWPORT_ONCE = { once: true, amount: 0.35 } as const;

/** 标准淡入上浮 */
export const fadeUp: Variants = {
  hidden: { opacity: 0, y: 24 },
  show: { opacity: 1, y: 0, transition: T_BASE },
};

/** 淡入 (无位移) — 用于大面积容器, 避免整块画布抖动 */
export const fade: Variants = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: T_BASE },
};

/**
 * copy.md §3: 3D Z 轴推入聚焦 — 由暗黑深处放大推至眼前
 * 仅动 transform / opacity, 不碰布局属性
 */
export const zPushIn: Variants = {
  hidden: { opacity: 0, scale: 0.86, z: -160, filter: "blur(6px)" },
  show: {
    opacity: 1,
    scale: 1,
    z: 0,
    filter: "blur(0px)",
    transition: T_SLOW,
  },
};

/** 子元素依次入场 */
export const stagger = (staggerChildren = 0.08, delayChildren = 0): Variants => ({
  hidden: {},
  show: {
    transition: { staggerChildren, delayChildren },
  },
});
