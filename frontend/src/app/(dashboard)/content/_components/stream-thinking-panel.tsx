"use client";

import { ChevronDown, Loader2 } from "lucide-react";

export const THINKING_TEXT_LIMIT = 1000;

export function appendThinkingText(current: string, chunk: string) {
  return `${current}${chunk}`.slice(-THINKING_TEXT_LIMIT);
}

export function StreamThinkingPanel({
  text,
  open,
  onOpenChange,
  title = "思考过程",
  active = false,
  className = "",
}: {
  text: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title?: string;
  active?: boolean;
  className?: string;
}) {
  const visibleText = text.slice(-THINKING_TEXT_LIMIT).trim();
  if (!visibleText) return null;

  return (
    <section className={`rounded-lg border border-slate-200 bg-slate-50/90 text-xs text-slate-500 ${className}`}>
      <button
        type="button"
        onClick={() => onOpenChange(!open)}
        className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left"
      >
        <span className="inline-flex min-w-0 items-center gap-2 font-semibold text-slate-700">
          {active ? <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-slate-400" /> : null}
          <span className="truncate" title={title}>{title}</span>
        </span>
        <ChevronDown className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open ? (
        <div className="border-t border-slate-200/70 px-3 py-2">
          <pre className="max-h-[calc(5*1.55em)] overflow-y-auto whitespace-pre-wrap break-words font-sans text-[12px] leading-[1.55] text-slate-500 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
            {visibleText}
          </pre>
        </div>
      ) : null}
    </section>
  );
}
