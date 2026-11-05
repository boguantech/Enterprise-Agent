"use client";

import { useRef, useState } from "react";
import { knowledgeApi, type KnowledgeItemResponse } from "@/lib/api/knowledge";
import { getApiErrorMessage } from "@/lib/api/http";

/** Full-content editing for both the library and offer knowledge cards. */
export function KnowledgeEditor({ item, onSaved }: {
  item: KnowledgeItemResponse;
  onSaved: () => void | Promise<unknown>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const open = async () => {
    setTitle(item.title);
    setContent(item.content_raw ?? "");
    setError(null);
    setBusy(true);
    dialog.current?.showModal();
    try {
      const current = await knowledgeApi.get(item.id);
      setTitle(current.title);
      setContent(current.content_raw ?? "");
    } catch (err) {
      setError(getApiErrorMessage(err, "知识读取失败，请关闭后重试。"));
      dialog.current?.close();
    } finally {
      setBusy(false);
    }
  };
  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await knowledgeApi.update(item.id, { title: title.trim(), content_raw: content });
      await onSaved();
      dialog.current?.close();
    } catch (err) {
      setError(getApiErrorMessage(err, "保存失败，草稿已保留。"));
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <button type="button" onClick={open} className="mt-2 rounded-lg px-2 py-1 text-xs font-semibold text-blue-700 hover:bg-blue-50 focus-visible:ring-2 focus-visible:ring-blue-500">
        查看 / 编辑
      </button>
      {error && <p role="alert" className="text-xs text-red-600">{error}</p>}
      <dialog ref={dialog} aria-label="查看与编辑知识" onCancel={(event) => { if (busy) event.preventDefault(); }} className="fixed inset-0 m-auto max-h-[90vh] w-[min(48rem,94vw)] overflow-y-auto rounded-xl border border-slate-200 bg-white p-6 shadow-xl backdrop:bg-slate-900/40">
        <form onSubmit={save} className="space-y-4">
          <h2 className="text-lg font-semibold">查看与编辑知识</h2>
          <label className="block text-sm">标题
            <input required maxLength={512} disabled={busy} value={title} onChange={(e) => setTitle(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 p-2" />
          </label>
          <label className="block text-sm">完整正文
            <textarea disabled={busy} value={content} onChange={(e) => setContent(e.target.value)} rows={14} className="mt-1 w-full whitespace-pre-wrap rounded-lg border border-slate-300 p-3 leading-6" />
          </label>
          {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
          <div className="flex justify-end gap-3">
            <button type="button" disabled={busy} onClick={() => dialog.current?.close()} className="rounded-lg border px-4 py-2">取消</button>
            <button disabled={busy || !title.trim()} className="rounded-lg bg-blue-600 px-4 py-2 text-white disabled:opacity-50">{busy ? "处理中…" : "保存知识"}</button>
          </div>
        </form>
      </dialog>
    </>
  );
}
