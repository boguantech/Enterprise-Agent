"use client";

import { useState, useEffect } from "react";
import { Search, Plus, Eye, Edit3, Trash2, CheckCircle2, AlertCircle, FileText, Calendar, Link as LinkIcon } from "lucide-react";
import { damService, DamScript } from "@/lib/api/dam";

interface ScriptItem {
  id: string;
  title: string;
  shootingDate: string;
  reviewStatus: "review" | "approved" | "rejected";
  shootingStatus: "pending" | "shooting" | "done" | "";
  author: string;
  tags: string[];
  associatedMediaCount: number;
}

export default function ShootingScriptsPage() {
  const [scripts, setScripts] = useState<ScriptItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [activeTab, setActiveTab] = useState<"all" | "review" | "approved" | "rejected">("all");
  
  // 筛选器
  const [shootingFilter, setShootingFilter] = useState("all");
  const [authorFilter, setAuthorFilter] = useState("all");

  // 新建脚本弹窗状态
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newScript, setNewScript] = useState({
    title: "",
    author: "admin",
    tags: "",
    shootingStatus: "pending",
  });

  const [toast, setToast] = useState<string | null>(null);

  // 从 localStorage 或 context 获取 workspace_id
  const workspaceId = typeof window !== "undefined" ? localStorage.getItem("current_workspace_id") || "" : "";

  // 加载脚本数据
  useEffect(() => {
    if (!workspaceId) return;

    const loadScripts = async () => {
      try {
        setLoading(true);
        setError(null);
        const response = await damService.getPublishedScripts({
          workspace_id: workspaceId,
          limit: 100,
          offset: 0,
        });

        // 转换后端数据到前端格式
        const transformed: ScriptItem[] = response.data.map((script) => ({
          id: script.id,
          title: script.title,
          shootingDate: script.metadata?.shooting_date || "",
          reviewStatus: script.metadata?.review_status || "review",
          shootingStatus: script.metadata?.shooting_status || "",
          author: script.metadata?.author || script.created_by,
          tags: script.metadata?.tags || [],
          associatedMediaCount: script.metadata?.associated_media_count || 0,
        }));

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

  const handleCreateScript = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newScript.title.trim()) return;

    const item: ScriptItem = {
      id: `sc_${scripts.length + 1}`,
      title: newScript.title,
      shootingDate: newScript.shootingStatus === "shooting" ? "2026-05-28" : "",
      reviewStatus: "review", // 默认提审状态
      shootingStatus: newScript.shootingStatus as any,
      author: newScript.author,
      tags: newScript.tags ? newScript.tags.split(",") : [],
      associatedMediaCount: 0,
    };

    setScripts([item, ...scripts]);
    setShowCreateModal(false);
    setNewScript({ title: "", author: "admin", tags: "", shootingStatus: "pending" });
    triggerToast("新脚本已创建并提交审核！");
  };

  const handleUpdateStatus = (id: string, current: string) => {
    const nextStatus = current === "shooting" ? "done" : current === "done" ? "pending" : "shooting";
    setScripts(
      scripts.map((s) => (s.id === id ? { ...s, shootingStatus: nextStatus as any } : s))
    );
    triggerToast("拍摄状态已更新！");
  };

  const handleApprove = (id: string) => {
    setScripts(
      scripts.map((s) => (s.id === id ? { ...s, reviewStatus: "approved", shootingStatus: "pending" } : s))
    );
    triggerToast("脚本审核已通过！已转入拍摄流。");
  };

  const handleDelete = (id: string) => {
    if (confirm("确定要删除此脚本吗？")) {
      setScripts(scripts.filter((s) => s.id !== id));
      triggerToast("已删除脚本");
    }
  };

  const filteredScripts = scripts.filter((s) => {
    const matchesSearch = s.title.toLowerCase().includes(debouncedSearch.toLowerCase()) || s.tags.some(t => t.includes(debouncedSearch));
    const matchesTab = activeTab === "all" || s.reviewStatus === activeTab;
    const matchesShooting = shootingFilter === "all" || s.shootingStatus === shootingFilter;
    const matchesAuthor = authorFilter === "all" || s.author === authorFilter;
    return matchesSearch && matchesTab && matchesShooting && matchesAuthor;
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

  const getShootingBadge = (status: string) => {
    switch (status) {
      case "shooting":
        return <span className="px-2 py-0.5 text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-100 rounded">拍摄中</span>;
      case "done":
        return <span className="px-2 py-0.5 text-xs font-semibold bg-slate-100 text-slate-600 border border-slate-200 rounded">拍摄完成</span>;
      case "pending":
        return <span className="px-2 py-0.5 text-xs font-semibold bg-slate-50 text-slate-500 border border-slate-100 rounded">待开始</span>;
      default:
        return <span className="text-slate-300">-</span>;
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
              onClick={() => setActiveTab(tab.id as any)}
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

        {/* Dropdowns */}
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={shootingFilter}
            onChange={(e) => setShootingFilter(e.target.value)}
            className="px-3 py-2 border border-slate-200 rounded-lg text-sm text-slate-600 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="all">按拍摄状态筛选</option>
            <option value="pending">待开始</option>
            <option value="shooting">拍摄中</option>
            <option value="done">拍摄完成</option>
          </select>

          <select
            value={authorFilter}
            onChange={(e) => setAuthorFilter(e.target.value)}
            className="px-3 py-2 border border-slate-200 rounded-lg text-sm text-slate-600 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="all">按提交人筛选</option>
            <option value="admin">admin</option>
            <option value="admin2">admin2</option>
            <option value="shiwen">shiwen</option>
          </select>
        </div>
      </div>

      {/* Script Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-100 text-slate-500 text-xs font-semibold uppercase">
                <th className="py-3 px-4">脚本标题</th>
                <th className="py-3 px-4">拍摄日期</th>
                <th className="py-3 px-4">审核状态</th>
                <th className="py-3 px-4">拍摄状态</th>
                <th className="py-3 px-4">提交人</th>
                <th className="py-3 px-4">脚本标签</th>
                <th className="py-3 px-4">关联素材</th>
                <th className="py-3 px-4 text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {loading ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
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
                    <td className="py-3 px-4 font-bold text-slate-800">{s.title}</td>
                    <td className="py-3 px-4 text-xs text-slate-500">
                      {s.shootingDate ? (
                        <span className="flex items-center gap-1">
                          <Calendar className="w-3.5 h-3.5 text-slate-400" />
                          {s.shootingDate}
                        </span>
                      ) : (
                        <span className="text-slate-300">-</span>
                      )}
                    </td>
                    <td className="py-3 px-4">{getStatusBadge(s.reviewStatus)}</td>
                    <td className="py-3 px-4">{getShootingBadge(s.shootingStatus)}</td>
                    <td className="py-3 px-4 text-xs text-slate-600">{s.author}</td>
                    <td className="py-3 px-4">
                      {s.tags.length > 0 ? (
                        <div className="flex gap-1">
                          {s.tags.map((tag) => (
                            <span key={tag} className="text-[10px] bg-slate-100 text-slate-600 px-1.5 py-0.5 rounded">
                              {tag}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="text-slate-300">-</span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-600">
                      <span className="flex items-center gap-1">
                        <LinkIcon className="w-3.5 h-3.5 text-slate-400" />
                        {s.associatedMediaCount} 个
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors" title="详情">
                          <Eye className="w-4 h-4" />
                        </button>
                        <button className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors" title="编辑">
                          <Edit3 className="w-4 h-4" />
                        </button>
                        {s.reviewStatus === "review" && (
                          <button
                            onClick={() => handleApprove(s.id)}
                            className="px-2 py-0.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded text-xs font-semibold cursor-pointer border border-blue-100"
                          >
                            审核
                          </button>
                        )}
                        {s.reviewStatus === "approved" && (
                          <button
                            onClick={() => handleUpdateStatus(s.id, s.shootingStatus)}
                            className="px-2 py-0.5 bg-slate-50 text-slate-700 hover:bg-slate-100 rounded text-xs font-semibold cursor-pointer border border-slate-200"
                          >
                            更新状态
                          </button>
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
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md p-6">
            <h2 className="text-lg font-bold text-slate-900 mb-4">新建拍摄脚本</h2>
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
                <label htmlFor="script-tags" className="block text-sm font-medium text-slate-700 mb-1.5">
                  脚本标签 (英文逗号分隔)
                </label>
                <input
                  id="script-tags"
                  type="text"
                  value={newScript.tags}
                  onChange={(e) => setNewScript({ ...newScript, tags: e.target.value })}
                  placeholder="工艺,耐磨,测试"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-slate-50/50 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>

              <div>
                <label htmlFor="script-author" className="block text-sm font-medium text-slate-700 mb-1.5">
                  提交人
                </label>
                <select
                  id="script-author"
                  value={newScript.author}
                  onChange={(e) => setNewScript({ ...newScript, author: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                >
                  <option value="admin">admin</option>
                  <option value="admin2">admin2</option>
                  <option value="shiwen">shiwen</option>
                </select>
              </div>

              <div>
                <label htmlFor="script-shooting-status" className="block text-sm font-medium text-slate-700 mb-1.5">
                  初始拍摄状态
                </label>
                <select
                  id="script-shooting-status"
                  value={newScript.shootingStatus}
                  onChange={(e) => setNewScript({ ...newScript, shootingStatus: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                >
                  <option value="pending">待开始</option>
                  <option value="shooting">直接开拍 (拍摄中)</option>
                </select>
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
    </div>
  );
}
