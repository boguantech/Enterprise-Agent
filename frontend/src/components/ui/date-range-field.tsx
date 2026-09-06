import { CalendarRange } from "lucide-react";

type DateRangeFieldProps = {
  startDate: string;
  endDate: string;
  onStartDateChange: (value: string) => void;
  onEndDateChange: (value: string) => void;
};

export function DateRangeField({
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
}: DateRangeFieldProps) {
  return (
    <fieldset aria-label="日期区间" className="min-w-0">
      <legend className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-slate-700">
        <CalendarRange className="size-4 text-slate-500" aria-hidden="true" />
        日期区间
      </legend>
      <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-end gap-2 rounded-xl border border-slate-200 bg-slate-50/70 p-2 shadow-xs transition-[border-color,box-shadow] focus-within:border-blue-500 focus-within:ring-3 focus-within:ring-blue-500/15">
        <label className="min-w-0">
          <span className="mb-1 block text-[10px] font-medium text-slate-400">开始</span>
          <input
            type="date"
            value={startDate}
            max={endDate || undefined}
            onChange={(event) => onStartDateChange(event.target.value)}
            className="h-9 w-full min-w-0 rounded-lg border border-slate-200 bg-white px-2 text-xs text-slate-700 outline-none"
          />
        </label>
        <span className="pb-2.5 text-xs text-slate-300" aria-hidden="true">至</span>
        <label className="min-w-0">
          <span className="mb-1 block text-[10px] font-medium text-slate-400">结束</span>
          <input
            type="date"
            value={endDate}
            min={startDate || undefined}
            onChange={(event) => onEndDateChange(event.target.value)}
            className="h-9 w-full min-w-0 rounded-lg border border-slate-200 bg-white px-2 text-xs text-slate-700 outline-none"
          />
        </label>
      </div>
    </fieldset>
  );
}
