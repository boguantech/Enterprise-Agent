"use client"

import * as React from "react"

import { cn } from "@/lib/utils"

type OverflowMarqueeProps = {
  children: React.ReactNode
  className?: string
  title?: string
}

function OverflowMarquee({ children, className, title }: OverflowMarqueeProps) {
  const containerRef = React.useRef<HTMLSpanElement>(null)
  const trackRef = React.useRef<HTMLSpanElement>(null)
  const [overflowDistance, setOverflowDistance] = React.useState(0)
  const accessibleLabel = title || (typeof children === "string" ? children : undefined)

  const measure = React.useCallback(() => {
    const container = containerRef.current
    const track = trackRef.current
    if (!container || !track) return
    setOverflowDistance(Math.max(0, track.scrollWidth - container.clientWidth))
  }, [])

  React.useEffect(() => {
    measure()
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure)
    if (containerRef.current) observer?.observe(containerRef.current)
    return () => observer?.disconnect()
  }, [children, measure])

  return (
    <span
      ref={containerRef}
      className={cn("overflow-marquee group block min-w-0 overflow-hidden whitespace-nowrap", className)}
      style={{ textOverflow: "ellipsis" }}
      title={accessibleLabel}
      aria-label={accessibleLabel}
      tabIndex={overflowDistance > 0 ? 0 : -1}
      onPointerEnter={measure}
      onFocus={measure}
    >
      <span
        ref={trackRef}
        data-overflow={overflowDistance > 0 ? "true" : "false"}
        className="overflow-marquee__track inline-block min-w-0 max-w-full overflow-hidden text-ellipsis whitespace-nowrap group-hover:text-slate-900"
        style={{ "--overflow-marquee-distance": `${overflowDistance}px` } as React.CSSProperties}
      >
        {children}
      </span>
    </span>
  )
}

export { OverflowMarquee }
