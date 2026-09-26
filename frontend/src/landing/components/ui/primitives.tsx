import type { ComponentPropsWithoutRef, ElementType, ReactNode } from "react";
import { cn } from "@/landing/lib/utils";

/* ============================================================================
   共享物理原语 (Shared Physical Primitives)
   ----------------------------------------------------------------------------
   ⚠ 架构红线: 全站的圆角 / 边框 / 阴影只允许经由这些 token 类表达
     rounded-token* · border-token* · shadow-token-*
   JSX 中一律禁止写死 rounded-lg / shadow-md / border-2。
   ========================================================================== */

/** 版心容器 */
export function Container({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("mx-auto w-full max-w-6xl px-6 md:px-8", className)}>
      {children}
    </div>
  );
}

/** 区块 — 统一 py-20 md:py-28 节奏 */
export function Section({
  id,
  className,
  children,
}: {
  id?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section id={id} className={cn("py-20 md:py-28", className)}>
      {children}
    </section>
  );
}

/** 眉题 (Eyebrow) */
export function Eyebrow({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <p
      className={cn(
        "font-mono text-xs uppercase tracking-[0.2em] text-primary",
        className,
      )}
    >
      {children}
    </p>
  );
}

/** 卡片 — 承载当前 style 的全部物理属性 */
export function Card({
  className,
  children,
  interactive = false,
  elevation = "md",
}: {
  className?: string;
  children: ReactNode;
  interactive?: boolean;
  elevation?: "sm" | "md" | "lg";
}) {
  return (
    <div
      className={cn(
        "border-token bg-surface rounded-token",
        elevation === "sm" && "shadow-token-sm",
        elevation === "md" && "shadow-token-md",
        elevation === "lg" && "shadow-token-lg",
        interactive && "interactive-token hover:shadow-token-glow",
        className,
      )}
    >
      {children}
    </div>
  );
}

type ButtonProps<T extends ElementType> = {
  as?: T;
  variant?: "primary" | "ghost";
  size?: "md" | "lg";
  className?: string;
  children: ReactNode;
} & Omit<ComponentPropsWithoutRef<T>, "as" | "className" | "children">;

/** 按钮 — 物理属性全部来自 token, 微观反馈走 interactive-token */
export function Button<T extends ElementType = "button">({
  as,
  variant = "primary",
  size = "md",
  className,
  children,
  ...rest
}: ButtonProps<T>) {
  const Tag = (as ?? "button") as ElementType;
  return (
    <Tag
      className={cn(
        "interactive-token inline-flex items-center justify-center gap-2 font-semibold rounded-token-sm",
        size === "md" && "px-5 py-2.5 text-sm",
        size === "lg" && "px-7 py-3.5 text-base",
        variant === "primary" &&
          "bg-primary text-primary-foreground shadow-token-sm hover:shadow-token-glow",
        variant === "ghost" &&
          "border-token bg-transparent text-foreground hover:bg-surface-2",
        className,
      )}
      {...rest}
    >
      {children}
    </Tag>
  );
}

/** 单行标签 */
export function Tag({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "border-token inline-flex items-center bg-surface-2 px-2.5 py-1 font-mono text-[0.7rem] tracking-wide text-muted-foreground rounded-token-sm",
        className,
      )}
    >
      {children}
    </span>
  );
}
