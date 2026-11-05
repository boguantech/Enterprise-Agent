"use client";

import { FileResults, type FileResult } from "@/components/file-batch";
import type { ExtractTextResponse } from "@/lib/api/offers";
import { Loader2, UploadCloud } from "lucide-react";

export function FileExtractDropzone({
  disabled = false,
  loading = false,
  onFiles,
}: {
  disabled?: boolean;
  loading?: boolean;
  onFiles: (files: File[]) => void;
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
        <span>{loading ? "正在提取文件内容" : "可多选 PDF / DOC / DOCX / PPTX / XLSX / CSV / TXT / MD"}</span>
      </span>
      <input
        type="file"
        multiple
        accept=".pdf,.doc,.docx,.pptx,.xlsx,.csv,.txt,.md"
        disabled={disabled}
        className="sr-only"
        onChange={(event) => {
          const files = Array.from(event.target.files ?? []);
          event.target.value = "";
          if (files.length) onFiles(files);
        }}
      />
    </label>
  );
}

export function DocumentResults(props: {
  items: FileResult<ExtractTextResponse>[];
  busy: boolean;
  retry: () => Promise<void>;
  remove: (id: string) => void;
}) {
  return <div className="space-y-2">
    <FileResults {...props} />
    {props.items.filter((item) => item.status === "success").map((item) => (
      <details key={item.id} className="rounded-lg border border-slate-200 bg-white p-3 text-sm">
        <summary className="cursor-pointer text-blue-700">查看提取内容 · {item.file.name}</summary>
        <pre className="mt-2 max-h-60 overflow-y-auto whitespace-pre-wrap break-words font-sans leading-6">{item.result?.text}</pre>
      </details>
    ))}
  </div>;
}
