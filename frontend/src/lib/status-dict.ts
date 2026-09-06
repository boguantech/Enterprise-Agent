export const StatusDict: Record<string, { label: string; color: string; indicator?: string }> = {
  draft: { label: "草稿", color: "text-slate-600 bg-slate-100 border-slate-200", indicator: "bg-slate-400" },
  in_review: { label: "品质校验中", color: "text-amber-700 bg-amber-50 border-amber-200", indicator: "bg-amber-500" },
  published: { label: "已发布", color: "text-emerald-700 bg-emerald-50 border-emerald-200", indicator: "bg-emerald-500" },
  archived: { label: "已归档", color: "text-slate-500 bg-slate-50 border-slate-200", indicator: "bg-slate-300" },
  enqueued: { label: "排队中", color: "text-blue-700 bg-blue-50 border-blue-200", indicator: "bg-blue-400" },
  running: { label: "生成中", color: "text-[#155eef] bg-[#eff4ff] border-[#d1e0ff]", indicator: "bg-[#155eef]" },
  succeeded: { label: "已完成", color: "text-emerald-700 bg-emerald-50 border-emerald-200", indicator: "bg-emerald-500" },
  failed: { label: "处理失败", color: "text-red-700 bg-red-50 border-red-200", indicator: "bg-red-500" },
  canceled: { label: "已取消", color: "text-slate-600 bg-slate-100 border-slate-200", indicator: "bg-slate-400" }
};

export function getStatusDisplay(status: string | undefined | null) {
  if (!status) return { label: "未知", color: "text-slate-500 bg-slate-100", indicator: "bg-slate-300" };
  return StatusDict[status.toLowerCase()] || { label: status, color: "text-slate-600 bg-slate-100", indicator: "bg-slate-400" };
}
