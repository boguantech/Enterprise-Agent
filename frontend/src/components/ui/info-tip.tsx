import * as React from "react"

import { CircleAlert } from "lucide-react"

import { cn } from "@/lib/utils"

type InfoTipProps = {
  label: string
  children: React.ReactNode
  className?: string
}

function InfoTip({ label, children, className }: InfoTipProps) {
  const tooltipId = React.useId()

  return (
    <span className={cn("group/info-tip relative inline-flex shrink-0", className)}>
      <button
        type="button"
        aria-label={label}
        aria-describedby={tooltipId}
        className="inline-flex size-4 items-center justify-center rounded-full text-slate-400 transition-colors hover:bg-blue-50 hover:text-blue-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500/30"
      >
        <CircleAlert className="size-3.5" aria-hidden="true" />
      </button>
      <span
        id={tooltipId}
        role="tooltip"
        className="pointer-events-none absolute right-0 bottom-[calc(100%+0.45rem)] z-50 w-64 translate-y-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-[11px] font-normal leading-5 text-slate-600 opacity-0 shadow-lg transition duration-150 group-hover/info-tip:translate-y-0 group-hover/info-tip:opacity-100 group-focus-within/info-tip:translate-y-0 group-focus-within/info-tip:opacity-100"
      >
        {children}
      </span>
    </span>
  )
}

export { InfoTip }
