"use client";

import { Loader2, UploadCloud } from "lucide-react";

export function FileExtractDropzone({
  disabled = false,
  loading = false,
  onFile,
}: {
  disabled?: boolean;
  loading?: boolean;
  onFile: (file: File) => void;
}) {
  return (
    <label
      className={`group flex h-20 w-full items-center justify-center rounded-lg border-2 border-dashed bg-white px-4 text-center transition-all duration-200 ${
        disabled
          ? "cursor-not-allowed border-slate-200 opacity-60"
          : "cursor-pointer border-slate-200 hover:border-blue-300 hover:bg-blue-50/40 focus-within:border-blue-400 focus-within:ring-2 focus-within:ring-blue-100"
      }`}
    >
      <span className="flex flex-col items-center gap-1.5 text-xs text-slate-400 transition-colors group-hover:text-blue-600">
        {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <UploadCloud className="h-5 w-5" />}
        <span>{loading ? "正在提取文件内容" : "点击上传 PDF / DOC / DOCX / PPTX / XLSX / CSV / TXT / MD"}</span>
      </span>
      <input
        type="file"
        accept=".pdf,.doc,.docx,.pptx,.xlsx,.csv,.txt,.md"
        disabled={disabled}
        className="sr-only"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) onFile(file);
        }}
      />
    </label>
  );
}
