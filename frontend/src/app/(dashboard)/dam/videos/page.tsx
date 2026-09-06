"use client";

import { useState, useEffect } from "react";
import {
  Search,
  Plus,
  Eye,
  Download,
  Trash2,
  CheckCircle2,
  Clock,
  X,
  Link as LinkIcon,
  FileCheck,
  UploadCloud,
  FileText,
  Info,
  Loader2,
} from "lucide-react";
import { damService } from "@/lib/api/dam";

interface VideoItem {
  id: string;
  title: string;
  uploadedBy: string;
  associatedScriptTitle: string; // 允许为 "无"
  associatedScriptId?: string;    // 关联的脚本 ID
  reviewStatus: "approved" | "review" | "rejected";
  downloadUrl: string;
  fileSize: string;
  createdAt: string;
  note?: string;
  thumbnail: string;
}

const availableScripts: { id: string; title: string }[] = [];

export default function FinishedVideosPage() {
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const workspaceId = typeof window !== "undefined" ? localStorage.getItem("current_workspace_id") || "" : "";

  useEffect(() => {
    if (!workspaceId) return;
    damService.getVideoList({ workspace_id: workspaceId, page: 1, page_size: 100 })
      .then((response) => setVideos(response.data.map((video) => ({
        id: video.id,
        title: video.title,
        uploadedBy: video.created_by,
        associatedScriptTitle: "无",
        associatedScriptId: undefined,
        reviewStatus: video.status === "completed" ? "approved" : "review",
        downloadUrl: video.oss_key,
        fileSize: `${video.file_size} B`,
        createdAt: new Date(video.created_at).toLocaleDateString("zh-CN"),
        note: "",
        thumbnail: video.thumbnail_url || "",
      }))))
      .catch((error) => console.error("Failed to load DAM videos", error));
  }, [workspaceId]);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [activeTab, setActiveTab] = useState<"all" | "review" | "approved" | "rejected">("all");
  const [toast, setToast] = useState<string | null>(null);

  // 上传成片弹窗状态
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [newVideo, setNewVideo] = useState({
    title: "",
    uploadedBy: "shiwen",
    associatedScriptId: "无",
  });

  // 详情 Drawer 与 Tab 切换管理关联关系
  const [selectedVideo, setSelectedVideo] = useState<VideoItem | null>(null);
  const [drawerTab, setDrawerTab] = useState<"info" | "scripts">("info");

  // 视频帧 Modal 预览（半屏 Modal 浏览器，不支持流媒体播放）
  const [previewVideo, setPreviewVideo] = useState<VideoItem | null>(null);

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

  const handleDownload = (fileName: string) => {
    triggerToast(`已成功请求预签名下载 URL，正在获取 ${fileName} 视频包...`);
  };

  const handleUploadSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newVideo.title.trim()) return;

    const matchedScript = availableScripts.find((s) => s.id === newVideo.associatedScriptId);

    const item: VideoItem = {
      id: `v_${Date.now()}`,
      title: newVideo.title.endsWith(".mp4") ? newVideo.title : `${newVideo.title}.mp4`,
      uploadedBy: newVideo.uploadedBy,
      associatedScriptTitle: matchedScript ? matchedScript.title : "无",
      associatedScriptId: matchedScript ? matchedScript.id : undefined,
      reviewStatus: "review", // 默认进入待审核
      downloadUrl: `${newVideo.title}.mp4`,
      fileSize: "145.0 MB",
      createdAt: new Date().toISOString().split("T")[0],
      note: "新上传的视频成片提审。",
      thumbnail: "https://images.unsplash.com/photo-1542744094-3a31f103e35f?w=300&auto=format&fit=crop&q=60",
    };

    setVideos([item, ...videos]);
    setShowUploadModal(false);
    setNewVideo({ title: "", uploadedBy: "shiwen", associatedScriptId: "无" });
    triggerToast("成片上传成功，已成功提交审核！");
  };

  const handleApprove = (id: string) => {
    setVideos(
      videos.map((v) => (v.id === id ? { ...v, reviewStatus: "approved" } : v))
    );
    triggerToast("成片审核已通过！已归档至成品视频库。");
  };

  const handleDelete = (id: string) => {
    if (confirm("确定要删除此成品视频记录吗？")) {
      setVideos(videos.filter((v) => v.id !== id));
      triggerToast("已删除视频记录");
    }
  };

  // 详情 Drawer 中切换关联脚本
  const handleToggleScriptLink = (scriptId: string) => {
    if (!selectedVideo) return;
    const script = availableScripts.find((s) => s.id === scriptId);

    setVideos((prev) =>
      prev.map((v) => {
        if (v.id === selectedVideo.id) {
          const isLinked = v.associatedScriptId === scriptId;
          const updated: VideoItem = {
            ...v,
            associatedScriptId: isLinked ? undefined : scriptId,
            associatedScriptTitle: isLinked ? "无" : (script ? script.title : "无"),
          };
          setSelectedVideo(updated);
          return updated;
        }
        return v;
      })
    );
    triggerToast(script ? `已将本视频关联至脚本：${script.title}` : "已解除脚本关联");
  };

  const filteredVideos = videos.filter((v) => {
    const matchesSearch = v.title.toLowerCase().includes(debouncedSearch.toLowerCase()) || v.uploadedBy.toLowerCase().includes(debouncedSearch.toLowerCase());
    const matchesTab = activeTab === "all" || v.reviewStatus === activeTab;
    return matchesSearch && matchesTab;
  });

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "approved":
        return <span className="px-2.5 py-0.5 text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-100 rounded-full">已通过</span>;
      case "review":
        return <span className="px-2.5 py-0.5 text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-100 rounded-full">待审核</span>;
      case "rejected":
        return <span className="px-2.5 py-0.5 text-xs font-semibold bg-red-50 text-red-700 border border-red-100 rounded-full">已驳回</span>;
      default:
        return null;
    }
  };

  return (
    <div className="space-y-6 relative">
      {/* Toast */}
      {toast && (
        <div className="fixed top-4 right-4 z-50 px-4 py-3 bg-slate-800 text-white rounded-lg shadow-lg text-sm flex items-center gap-2">
          <FileCheck className="w-4 h-4 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">成品视频</h1>
          <p className="text-sm text-slate-500 mt-1 font-medium">
            管理剪辑人员提审的成品成片，允许上传时或上传后进行弱关联脚本，支持一站式双重指派及保存。
          </p>
        </div>

        <button
          onClick={() => setShowUploadModal(true)}
          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors flex items-center gap-2 cursor-pointer animate-fade-in"
        >
          <Plus className="w-4 h-4" />
          <span>上传成片</span>
        </button>
      </div>

      {/* Filter Options */}
      <div className="space-y-4">
        {/* Search */}
        <div className="relative max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            placeholder="搜索视频标题或上传人..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all"
          />
        </div>

        {/* Tabs */}
        <div className="flex border-b border-slate-200 gap-4">
          {[
            { id: "all", name: "全部" },
            { id: "review", name: "待审核", count: videos.filter(v => v.reviewStatus === "review").length },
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
      </div>

      {/* Video Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-100 text-slate-500 text-xs font-semibold uppercase">
                <th className="py-3 px-4">视频标题</th>
                <th className="py-3 px-4">上传人</th>
                <th className="py-3 px-4">关联脚本</th>
                <th className="py-3 px-4">审核状态</th>
                <th className="py-3 px-4">文件大小</th>
                <th className="py-3 px-4">创建时间</th>
                <th className="py-3 px-4 text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {filteredVideos.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-slate-400">
                    暂无符合条件的成品视频
                  </td>
                </tr>
              ) : (
                filteredVideos.map((v) => (
                  <tr key={v.id} className="hover:bg-slate-50/50 transition-colors">
                    <td className="py-3 px-4 font-bold text-slate-800">{v.title}</td>
                    <td className="py-3 px-4 text-xs text-slate-600">{v.uploadedBy}</td>
                    <td className="py-3 px-4 text-xs text-slate-500">
                      {v.associatedScriptTitle !== "无" ? (
                        <span className="flex items-center gap-1">
                          <LinkIcon className="w-3.5 h-3.5 text-blue-500" />
                          {v.associatedScriptTitle}
                        </span>
                      ) : (
                        <span className="text-slate-400">无</span>
                      )}
                    </td>
                    <td className="py-3 px-4">{getStatusBadge(v.reviewStatus)}</td>
                    <td className="py-3 px-4 text-xs font-medium text-slate-500">{v.fileSize}</td>
                    <td className="py-3 px-4 text-xs text-slate-500">{v.createdAt}</td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <button
                          onClick={() => {
                            setSelectedVideo(v);
                            setDrawerTab("info");
                          }}
                          className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors"
                          title="管理关联与详情"
                        >
                          <Info className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => setPreviewVideo(v)}
                          className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors"
                          title="流媒体帧浏览"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDownload(v.downloadUrl)}
                          className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors"
                          title="下载"
                        >
                          <Download className="w-4 h-4" />
                        </button>
                        {v.reviewStatus === "review" && (
                          <button
                            onClick={() => handleApprove(v.id)}
                            className="px-2 py-0.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded text-xs font-semibold cursor-pointer border border-blue-100"
                          >
                            通过
                          </button>
                        )}
                        <button
                          onClick={() => handleDelete(v.id)}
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

      {/* ── 详情与脚本多对多关联 Drawer ── */}
      {selectedVideo && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/35 select-none" onClick={() => setSelectedVideo(null)}>
          <div
            className="w-full max-w-lg bg-white h-full shadow-2xl flex flex-col p-6 animate-slide-in relative select-text"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Header */}
            <div className="flex items-center justify-between border-b pb-4">
              <div className="space-y-1">
                <h3 className="text-base font-bold text-slate-900 truncate max-w-sm" title={selectedVideo.title}>
                  {selectedVideo.title}
                </h3>
                <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded uppercase font-semibold">
                  视频成品资产
                </span>
              </div>
              <button onClick={() => setSelectedVideo(null)} className="p-1 hover:bg-slate-100 rounded-full text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Tab Navigation */}
            <div className="flex border-b border-slate-200 mt-4">
              {[
                { id: "info", name: "基本属性", icon: Info },
                { id: "scripts", name: "关联的拍摄脚本", icon: LinkIcon },
              ].map((tab) => {
                const Icon = tab.icon;
                const isSelected = drawerTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    onClick={() => setDrawerTab(tab.id as any)}
                    className={`flex-1 py-2.5 border-b-2 text-xs font-bold transition-all flex items-center justify-center gap-1.5 cursor-pointer ${
                      isSelected
                        ? "border-blue-600 text-blue-600"
                        : "border-transparent text-slate-400 hover:text-slate-600"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    <span>{tab.name}</span>
                  </button>
                );
              })}
            </div>

            {/* Tab Contents */}
            <div className="flex-1 overflow-y-auto py-4 space-y-4 text-left">
              {drawerTab === "info" && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-4 bg-slate-50/50 p-4 rounded-xl border border-slate-100 text-xs">
                    <div>
                      <span className="text-slate-400">视频大小</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedVideo.fileSize}</p>
                    </div>
                    <div>
                      <span className="text-slate-400">上传人</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedVideo.uploadedBy}</p>
                    </div>
                    <div>
                      <span className="text-slate-400">提审日期</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedVideo.createdAt}</p>
                    </div>
                    <div>
                      <span className="text-slate-400">审核状态</span>
                      <div className="mt-0.5">{getStatusBadge(selectedVideo.reviewStatus)}</div>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">描述与备注</span>
                    <p className="text-sm text-slate-600 leading-relaxed bg-white border p-3 rounded-lg min-h-[80px]">
                      {selectedVideo.note || "无描述。"}
                    </p>
                  </div>
                </div>
              )}

              {drawerTab === "scripts" && (
                <div className="space-y-3">
                  <p className="text-xs text-slate-400 leading-normal">
                    允许在上传后对成品视频重新绑定或解除绑定拍摄脚本（弱关联）。
                  </p>
                  <div className="space-y-2">
                    {availableScripts.map((script) => {
                      const isLinked = selectedVideo.associatedScriptId === script.id;
                      return (
                        <div
                          key={script.id}
                          className={`p-3 rounded-xl border flex items-center justify-between text-xs transition-all ${
                            isLinked
                              ? "bg-blue-50/50 border-blue-200 text-blue-700"
                              : "bg-white border-slate-200 text-slate-700"
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                            <span className="font-medium">{script.title}</span>
                          </div>
                          <button
                            onClick={() => handleToggleScriptLink(script.id)}
                            className={`px-3 py-1 rounded-lg text-[10px] font-bold border transition-colors cursor-pointer ${
                              isLinked
                                ? "bg-blue-100 hover:bg-blue-200 border-blue-300 text-blue-800"
                                : "bg-white hover:bg-slate-50 border-slate-200 text-slate-600"
                            }`}
                          >
                            {isLinked ? "解除关联" : "建立关联"}
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>

            {/* Footer */}
            <div className="border-t pt-4 flex gap-2">
              <button
                onClick={() => {
                  handleDownload(selectedVideo.downloadUrl);
                  setSelectedVideo(null);
                }}
                className="flex-1 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <Download className="w-4 h-4" />
                <span>直传云端并获取文件</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── 视频抽帧 Modal 预览（不支持流媒体，仅图片帧，节省带宽） ── */}
      {previewVideo && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4"
          onClick={() => setPreviewVideo(null)}
        >
          <div
            className="bg-white rounded-xl shadow-2xl w-full max-w-2xl overflow-hidden flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div className="flex items-center justify-between p-4 border-b border-slate-100 bg-slate-50">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-blue-600" />
                <span className="font-bold text-sm text-slate-800 truncate max-w-md">{previewVideo.title}</span>
              </div>
              <button onClick={() => setPreviewVideo(null)} className="text-slate-400 hover:text-slate-600 p-1 hover:bg-slate-200/50 rounded-full">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Content - Banner only (saves bandwidth) */}
            <div className="bg-slate-900 aspect-video flex flex-col items-center justify-center p-6 text-center text-white relative">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={previewVideo.thumbnail}
                alt="视频封面帧"
                className="absolute inset-0 w-full h-full object-cover opacity-30 filter blur-xs"
              />
              
              <div className="z-10 space-y-4 max-w-md">
                <div className="w-16 h-16 rounded-full bg-white/20 border border-white/30 flex items-center justify-center mx-auto text-white shadow-lg backdrop-blur-xs">
                  <Loader2 className="w-6 h-6 animate-pulse" />
                </div>
                <div className="space-y-1.5">
                  <h4 className="font-bold text-base">系统节流：流媒体在线预览已被限制</h4>
                  <p className="text-xs text-slate-300 leading-relaxed">
                    为了帮您的服务器节点节省公网流媒体分发带宽（原文件大小：{previewVideo.fileSize}），在此仅展示 AI 抽帧提取的静态头图。
                  </p>
                </div>
              </div>
            </div>

            {/* Video Frame snapshots */}
            <div className="p-4 border-t border-slate-100 bg-slate-50/50">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-2 text-left">AI 抽帧精细截图 (4 帧已就绪)</span>
              <div className="grid grid-cols-4 gap-2">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="aspect-video bg-slate-200 rounded border border-slate-300/40 overflow-hidden relative group cursor-zoom-in">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={`https://images.unsplash.com/photo-1542744094-3a31f103e35f?w=150&auto=format&fit=crop&q=60&sig=${i}`}
                      alt={`帧截图${i}`}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform"
                    />
                    <span className="absolute bottom-1 right-1 text-[8px] bg-black/60 text-white px-1 rounded">00:0{i * 2}s</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-slate-100 flex justify-end gap-2 bg-slate-50">
              <button
                onClick={() => {
                  handleDownload(previewVideo.downloadUrl);
                  setPreviewVideo(null);
                }}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg transition-colors flex items-center gap-1.5 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                <span>下载原 4K 成片</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── 上传成片 Modal ── */}
      {showUploadModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowUploadModal(false);
          }}
        >
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md p-6">
            <h2 className="text-lg font-bold text-slate-900 mb-4">上传成品视频</h2>
            <form onSubmit={handleUploadSubmit} className="space-y-4">
              <div>
                <label htmlFor="video-title" className="block text-sm font-medium text-slate-700 mb-1.5">
                  视频标题
                </label>
                <input
                  id="video-title"
                  type="text"
                  required
                  value={newVideo.title}
                  onChange={(e) => setNewVideo({ ...newVideo, title: e.target.value })}
                  placeholder="请输入视频标题"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-slate-50/50 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                />
              </div>

              <div>
                <label htmlFor="video-uploader" className="block text-sm font-medium text-slate-700 mb-1.5">
                  上传人
                </label>
                <input
                  id="video-uploader"
                  type="text"
                  required
                  value={newVideo.uploadedBy}
                  onChange={(e) => setNewVideo({ ...newVideo, uploadedBy: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-slate-50/50 focus:outline-none focus:ring-2"
                />
              </div>

              <div>
                <label htmlFor="video-associated-script" className="block text-sm font-medium text-slate-700 mb-1.5">
                  关联脚本 (弱关联，可选择“无”)
                </label>
                <select
                  id="video-associated-script"
                  value={newVideo.associatedScriptId}
                  onChange={(e) => setNewVideo({ ...newVideo, associatedScriptId: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                >
                  <option value="无">无 (不绑定具体脚本)</option>
                  {availableScripts.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className="p-4 bg-slate-50 border border-slate-200 rounded-lg text-center cursor-pointer hover:bg-slate-100/50 transition-colors">
                <UploadCloud className="w-8 h-8 text-slate-400 mx-auto mb-2" />
                <span className="text-xs font-semibold text-slate-600">点击或拖拽视频文件到此上传</span>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowUploadModal(false)}
                  className="px-4 py-2 border border-slate-200 rounded-lg text-sm text-slate-600 hover:bg-slate-50"
                >
                  取消
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold cursor-pointer"
                >
                  上传并提审
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
