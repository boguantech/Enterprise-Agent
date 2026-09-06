"use client";

type PagerProps = {
  page: number;
  total: number;
  pageSize: number;
  onPage: (page: number) => void;
  className?: string;
};

export function Pager({ page, total, pageSize, onPage, className = "" }: PagerProps) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const legalPage = Math.min(page, totalPages);

  return (
    <div className={`flex items-center justify-between text-sm text-slate-500 ${className}`.trim()}>
      <span>共 {total} 条，第 {legalPage} / {totalPages} 页</span>
      <div className="flex gap-2">
        <button type="button" disabled={legalPage <= 1} onClick={() => onPage(legalPage - 1)} className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-40">
          上一页
        </button>
        <button type="button" disabled={legalPage >= totalPages} onClick={() => onPage(legalPage + 1)} className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-40">
          下一页
        </button>
      </div>
    </div>
  );
}
