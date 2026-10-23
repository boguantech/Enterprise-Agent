"use client";

import { useRef, useState } from "react";
import { getApiErrorMessage } from "@/lib/api/http";

export interface FileResult<T> {
  id: string;
  file: File;
  status: "pending" | "working" | "success" | "error";
  result?: T;
  error?: string;
}

/** Serial, per-file outcomes. Transport and domain identity stay with the caller. */
export function useFileBatch<T>(process: (file: File) => Promise<T>) {
  const [items, setItems] = useState<FileResult<T>[]>([]);
  const [busy, setBusy] = useState(false);
  const running = useRef(false);
  const run = async (selected: FileResult<T>[]) => {
    if (running.current || !selected.length) return;
    running.current = true;
    setBusy(true);
    try {
      for (const item of selected) {
        setItems((rows) => rows.map((row) => row.id === item.id ? { ...row, status: "working", error: undefined } : row));
        try {
          const result = await process(item.file);
          setItems((rows) => rows.map((row) => row.id === item.id ? { ...row, result, status: "success" } : row));
        } catch (error) {
          setItems((rows) => rows.map((row) => row.id === item.id ? { ...row, status: "error", error: getApiErrorMessage(error, "文件处理失败，请重试。") } : row));
        }
      }
    } finally {
      running.current = false;
      setBusy(false);
    }
  };
  const add = async (files: File[]) => {
    if (running.current) return;
    const rows: FileResult<T>[] = files.map((file) => ({ id: crypto.randomUUID(), file, status: "pending" }));
    setItems((current) => [...current, ...rows]);
    await run(rows);
  };
  return {
    items, busy, add,
    retry: () => run(items.filter((item) => item.status === "error")),
    remove: (id: string) => { if (!running.current) setItems((rows) => rows.filter((row) => row.id !== id)); },
    clear: () => { if (!running.current) setItems([]); },
  };
}

export function FileResults<T>({ items, busy, retry, remove }: {
  items: FileResult<T>[];
  busy: boolean;
  retry: () => Promise<void>;
  remove: (id: string) => void;
}) {
  if (!items.length) return null;
  const labels = { pending: "等待处理", working: "处理中", success: "已完成", error: "失败" };
  return <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-3 text-sm" aria-live="polite">
    {items.map((item) => <div key={item.id} className="flex items-start justify-between gap-3">
      <div className="min-w-0 break-words"><span>{item.file.name}</span> · <span>{labels[item.status]}</span>
        {item.error && <p className="text-red-600">{item.error}</p>}
      </div>
      <button type="button" disabled={busy} onClick={() => remove(item.id)} aria-label={`移除记录 ${item.file.name}`} className="shrink-0 text-slate-500 disabled:opacity-50">移除</button>
    </div>)}
    {items.some((item) => item.status === "error") && <button type="button" disabled={busy} onClick={() => void retry()} className="text-blue-700 disabled:opacity-50">仅重试失败文件</button>}
  </div>;
}
