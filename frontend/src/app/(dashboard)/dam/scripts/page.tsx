"use client";

import { MarkdownMessage } from "@/components/markdown-message";

import { useState, useEffect, useRef } from "react";
import { Search, Plus, Trash2, CheckCircle2, AlertCircle, Eye, X, XCircle } from "lucide-react";
import { damService, type DamScript } from "@/lib/api/dam";
import { offersApi } from "@/lib/api/offers";
import { getApiErrorMessage } from "@/lib/api/http";
import { useGeneralStore } from "@/lib/store";

interface ScriptItem {
  id: string;
  title: string;
  content: string;
  reviewStatus: "review" | "approved" | "rejected";
  rejectReason: string;
}

// Single source of truth for projecting a DAM script onto the UI row.
// The local-script projection returns only id/title/status; anything the wire
// does not carry is simply not rendered instead of being invented.
const mapScript = (script: DamScript): ScriptItem => ({
  id: script.id || "",
  title: script.title,
  content: script.content || "",
  reviewStatus: script.status === "approved" ? "approved" : script.status === "rejected" ? "rejected" : "review",
  rejectReason: script.reject_reason || "",
});

export default function ShootingScriptsPage() {
  const [scripts, setScripts] = useState<ScriptItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [activeTab, setActiveTab] = useState<"all" | "review" | "approved" | "rejected">("all");

  // 新建脚本弹窗状态
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [editingScriptId, setEditingScriptId] = useState("");
  const [newScript, setNewScript] = useState({ title: "", content: "" });
  const [extracting, setExtracting] = useState(false);
  const [viewingScript, setViewingScript] = useState<ScriptItem | null>(null);
  const [reviewingScript, setReviewingScript] = useState<ScriptItem | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [reviewBusy, setReviewBusy] = useState(false);
  const reviewLock = useRef(false);

  const [toast, setToast] = useState<string | null>(null);

  const workspaceId = useGeneralStore((state) => state.currentWorkspace?.id || "");

  // 加载脚本数据
  useEffect(() => {
    if (!workspaceId) return;

    const loadScripts = async () => {
      try {
        setLoading(true);
        setError(null);
        const response = await damService.listLocalScripts({ workspace_id: workspaceId, page: 1, page_size: 100 });

        // 转换后端数据到前端格式
        const transformed: ScriptItem[] = response.data.map(mapScript);

        setScripts(transformed);
      } catch (err) {
        console.error("Failed to load scripts:", err);
        setError("加载脚本列表失败，请刷新重试");
      } finally {
        setLoading(false);
      }
    };

    loadScripts();
  }, [workspaceId]);

  // 搜索防抖
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(search);
    }, 300);
    return () => clearTimeout(handler);
  }, [search]);

  const triggerToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2500);
  };

  const reloadScripts = async () => {
    const response = await damService.listLocalScripts({ workspace_id: workspaceId, page: 1, page_size: 100 });
    setScripts(response.data.map(mapScript));
  };

  const handleCreateScript = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newScript.title.trim()) return;
    try { const payload = { title: newScript.title.trim(), content: newScript.content.trim() };
      if (editingScriptId) await damService.updateLocalScript(workspaceId, editingScriptId, payload);
      else await damService.createLocalScript(workspaceId, payload);
      setShowCreateModal(false); setEditingScriptId(""); setNewScript({ title: "", content: "" }); await reloadScripts(); triggerToast("脚本已创建并进入审核。"); } catch { triggerToast("脚本创建失败，请重试。"); }
  };

  const handleReview = async (action: "approve" | "reject") => {
    if (!reviewingScript) return;
    if (reviewLock.current) return;
    if (action === "reject" && !rejectReason.trim()) {
      triggerToast("请填写驳回理由。");
      return;
    }
    reviewLock.current = true;
    setReviewBusy(true);
    try {
      const tasks = await damService.getReviewTasks({ workspace_id: workspaceId, target_type: "script", page: 1, page_size: 100 });
      const task = tasks.data.find((item) => item.target_id === reviewingScript.id && item.status === "pending_review");
      if (!task) throw new Error("review_task_missing");
      if (action === "approve") await damService.approveReviewTask(workspaceId, task, "审核通过");
      else await damService.rejectReviewTask(workspaceId, task, rejectReason.trim());
      setReviewingScript(null);
      setRejectReason("");
      await reloadScripts();
      triggerToast(action === "approve" ? "脚本已通过审核。" : "脚本已驳回。");
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "审核未完成，请刷新当前状态后重试。"));
      await reloadScripts();
    } finally {
      reviewLock.current = false;
      setReviewBusy(false);
    }
  };

  const handleDelete = async (id: string) => {
    try { await damService.deleteLocalScript(workspaceId, id); await reloadScripts(); triggerToast("脚本已删除。"); } catch (error) { triggerToast(getApiErrorMessage(error, "删除失败，请重试。")); }
  };

  const filteredScripts = scripts.filter((s) => {
    const matchesSearch = s.title.toLowerCase().includes(debouncedSearch.toLowerCase());
    const matchesTab = activeTab === "all" || s.reviewStatus === activeTab;
    return matchesSearch && matchesTab;
  });

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "approved":
        return <span className="px-2 py-0.5 text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-100 rounded">已通过</span>;
      case "review":
        return <span className="px-2 py-0.5 text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-100 rounded">待审核</span>;
      case "rejected":
        return <span className="px-2 py-0.5 text-xs font-semibold bg-red-50 text-red-700 border border-red-100 rounded">已驳回</span>;
      default:
        return null;
    }
  };

  return (
    <div className="space-y-6">
      {/* Toast */}
      {toast && (
        <div className="fixed top-4 right-4 z-50 px-4 py-3 bg-slate-800 text-white rounded-lg shadow-lg text-sm flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      {/* Error Alert */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg flex items-center gap-2">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          <span className="text-sm">{error}</span>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">拍摄脚本</h1>
          <p className="text-sm text-slate-500 mt-1">管理内容策划推送的视频口播和分镜脚本，跟踪每日实际拍摄进度。</p>
        </div>

        <button
          onClick={() => setShowCreateModal(true)}
          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors flex items-center gap-2 cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>新建脚本</span>
        </button>
      </div>

      {/* Filter Options */}
      <div className="space-y-4">
        {/* Search */}
        <div className="relative max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            placeholder="搜索脚本标题或标签..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all"
          />
        </div>

        {/* Tabs */}
        <div className="flex border-b border-slate-200 gap-4">
          {[
            { id: "all", name: "全部" },
            { id: "review", name: "待审核", count: scripts.filter(s => s.reviewStatus === "review").length },
            { id: "approved", name: "已通过" },
            { id: "rejected", name: "已驳回" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as "all" | "review" | "approved" | "rejected")}
              className={`pb-3 text-sm font-semibold transition-all relative cursor-pointer ${
                activeTab === tab.id
                  ? "text-blue-600 border-b-2 border-blue-600"
                  : "text-slate-400 hover:text-slate-600"
              }`}
            >
              <span>{tab.name}</span>
              {"count" in tab && (tab.count || 0) > 0 && (
                <span className="ml-1 px-1.5 py-0.5 bg-red-500 text-white text-[10px] rounded-full font-bold">
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </div>

      </div>

      {/* Script Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-100 text-slate-500 text-xs font-semibold uppercase">
                <th className="py-3 px-4">脚本标题</th>
                <th className="py-3 px-4">审核状态</th>
                <th className="py-3 px-4 text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {loading ? (
                <tr>
                  <td colSpan={3} className="py-12 text-center text-slate-400">
                    <div className="flex items-center justify-center gap-2">
                      <div className="w-4 h-4 border-2 border-slate-300 border-t-blue-600 rounded-full animate-spin"></div>
                      <span>加载中...</span>
                    </div>
                  </td>
                </tr>
              ) : filteredScripts.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    暂无符合条件的拍摄脚本
                  </td>
                </tr>
              ) : (
                filteredScripts.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50/50 transition-colors">
                    <td className="py-3 px-4">
                      <button
                        type="button"
                        onClick={() => setViewingScript(s)}
                        className="font-bold text-slate-800 text-left hover:text-blue-600 hover:underline"
                        title="查看脚本内容"
                      >
                        {s.title}
                      </button>
                    </td>
                    <td className="py-3 px-4">{getStatusBadge(s.reviewStatus)}</td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => setViewingScript(s)}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          查看
                        </button>
                        <button
                          onClick={() => { setEditingScriptId(s.id); setNewScript({ title: s.title, content: s.content || "" }); setShowCreateModal(true); }}
                          className="px-2 py-0.5 rounded border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                        >
                          编辑
                        </button>
                        {s.reviewStatus === "review" && (
                          <button
                            onClick={() => { setReviewingScript(s); setRejectReason(""); }}
                            className="px-2 py-0.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded text-xs font-semibold cursor-pointer border border-blue-100"
                          >
                            审核
                          </button>
                        )}
                        {s.reviewStatus === "approved" && (
                          <span className="px-2 py-0.5 bg-slate-50 text-slate-500 rounded text-xs font-semibold border border-slate-200" title="已通过脚本仅可查看；编辑后重新进入审核">
                            状态只读
                          </span>
                        )}
                        <button
                          onClick={() => handleDelete(s.id)}
                          className="p-1 hover:bg-red-50 rounded text-slate-400 hover:text-red-600 transition-colors cursor-pointer"
                          title="删除"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* ── 新建脚本 Modal ── */}
      {showCreateModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowCreateModal(false);
          }}
        >
          <div className="bg-white rounded-xl shadow-xl w-full max-w-3xl max-h-[85vh] overflow-y-auto p-6">
            <h2 className="text-lg font-bold text-slate-900 mb-4">{editingScriptId ? "编辑拍摄脚本" : "新建拍摄脚本"}</h2>
            <form onSubmit={handleCreateScript} className="space-y-4">
              <div>
                <label htmlFor="script-title" className="block text-sm font-medium text-slate-700 mb-1.5">
                  脚本标题
                </label>
                <input
                  id="script-title"
                  type="text"
                  required
                  value={newScript.title}
                  onChange={(e) => setNewScript({ ...newScript, title: e.target.value })}
                  placeholder="如：脚本8: 泽山无机石耐磨测试"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-slate-50/50 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                />
              </div>
              <div>
                <div className="mb-1.5 flex items-center justify-between gap-3">
                  <label htmlFor="script-content" className="block text-sm font-medium text-slate-700">脚本正文</label>
                  <label className="cursor-pointer text-xs font-semibold text-blue-600">
                    {extracting ? "正在提取" : "从文件提取"}
                    <input
                      type="file"
                      accept=".pdf,.docx,.pptx,.xlsx,.csv,.txt,.md,.doc"
                      className="sr-only"
                      disabled={extracting}
                      onChange={(event) => {
                        const file = event.target.files?.[0];
                        event.target.value = "";
                        if (!file) return;
                        if (newScript.content.trim() && !window.confirm("当前脚本正文已有内容，确认用文件提取结果替换吗？")) return;
                        setExtracting(true);
                        void offersApi.extractText({ file }).then((result) => {
                          setNewScript((current) => ({ ...current, content: result.text }));
                        }).catch((error) => {
                          triggerToast(getApiErrorMessage(error, "文件正文提取失败。"));
                        }).finally(() => setExtracting(false));
                      }}
                    />
                  </label>
                </div>
                <textarea
                  id="script-content"
                  value={newScript.content}
                  onChange={(event) => setNewScript({ ...newScript, content: event.target.value })}
                  rows={14}
                  placeholder="正文可选；也可上传 PDF、Word、PPT、表格、CSV、TXT 或 Markdown 提取正文。"
                  className="w-full min-h-[18rem] resize-y rounded-lg border border-slate-200 bg-slate-50/50 px-3 py-2 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
                />
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 border border-slate-200 rounded-lg text-sm text-slate-600 hover:bg-slate-50"
                >
                  取消
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold cursor-pointer"
                >
                  确定创建
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ── 查看脚本 Modal ── */}
      {viewingScript && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setViewingScript(null);
          }}
        >
          <div className="flex max-h-[85vh] w-full max-w-4xl flex-col rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-start justify-between gap-4 border-b border-slate-100 pb-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">{viewingScript.title}</h2>
                <div className="mt-1 flex items-center gap-2 text-xs text-slate-400">
                  {getStatusBadge(viewingScript.reviewStatus)}
                  <span>只读查看</span>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setViewingScript(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label="关闭"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {viewingScript.reviewStatus === "rejected" && <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800"><span className="font-semibold">驳回理由：</span>{viewingScript.rejectReason || "未返回"}</div>}
            <div className="overflow-y-auto break-words rounded-lg bg-slate-50 p-4 text-sm leading-7 text-slate-700">
              <MarkdownMessage content={viewingScript.content || "该脚本暂无正文。"} />
            </div>
            <div className="mt-4 flex justify-end gap-3 border-t border-slate-100 pt-4">
              <button
                type="button"
                onClick={() => {
                  setEditingScriptId(viewingScript.id);
                  setNewScript({ title: viewingScript.title, content: viewingScript.content || "" });
                  setViewingScript(null);
                  setShowCreateModal(true);
                }}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50"
              >
                编辑
              </button>
              <button
                type="button"
                onClick={() => setViewingScript(null)}
                className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
              >
                关闭
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── 审核脚本 Modal ── */}
      {reviewingScript && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setReviewingScript(null);
          }}
        >
          <div className="flex max-h-[85vh] w-full max-w-3xl flex-col rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-start justify-between gap-4 border-b border-slate-100 pb-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">审核脚本 · {reviewingScript.title}</h2>
                <p className="mt-1 text-xs text-slate-400">通过后进入拍摄脚本已通过列表；驳回会记录理由并通知提交人修改。</p>
              </div>
              <button
                type="button"
                onClick={() => setReviewingScript(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label="关闭"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="max-h-[45vh] overflow-y-auto break-words rounded-lg bg-slate-50 p-4 text-sm leading-7 text-slate-700">
              <MarkdownMessage content={reviewingScript.content || "该脚本暂无正文。"} />
            </div>
            <div className="mt-4 space-y-2">
              <label htmlFor="script-reject-reason" className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
                驳回理由（驳回时必填）
              </label>
              <textarea
                id="script-reject-reason"
                rows={3}
                value={rejectReason}
                onChange={(event) => setRejectReason(event.target.value)}
                placeholder="如：第三场分镜需要补充产品核心卖点。"
                className="w-full resize-none rounded-lg border border-red-200 bg-red-50/40 px-3 py-2 text-sm outline-none focus:border-red-500 focus:ring-2 focus:ring-red-500/20"
              />
            </div>
            <div className="mt-4 flex justify-end gap-3 border-t border-slate-100 pt-4">
              <button
                type="button"
                onClick={() => setReviewingScript(null)}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                取消
              </button>
              <button
                type="button"
                disabled={reviewBusy}
                onClick={() => void handleReview("reject")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 px-4 py-2 text-sm font-semibold text-red-600 hover:bg-red-50 disabled:opacity-50"
              >
                <XCircle className="h-4 w-4" />
                驳回
              </button>
              <button
                type="button"
                disabled={reviewBusy}
                onClick={() => void handleReview("approve")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4" />
                通过
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
