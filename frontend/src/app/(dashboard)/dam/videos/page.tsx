"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import {
  Search,
  Plus,
  Eye,
  Download,
  Trash2,
  X,
  Link as LinkIcon,
  FileCheck,
  UploadCloud,
  FileText,
  Info,
  Loader2,
  Pencil,
} from "lucide-react";
import { getApiErrorMessage } from "@/lib/api/http";
import { formatBytes } from "@/lib/format-bytes";
import { damService, uploadDamFile, type DamVideo, type DamUploadSession } from "@/lib/api/dam";
import {
  downloadDamTargetsInSequence,
  openDamDownload,
  resolveDamDownloadUrl,
} from "@/lib/dam-download";
import { useGeneralStore } from "@/lib/store";

interface VideoItem {
  id: string;
  title: string;
  associatedScriptTitle: string; // 允许为 "无"
  associatedScriptId: string;
  reviewStatus: "approved" | "review" | "rejected";
  availability: "available" | "unavailable" | "deleted";
  fileSize: string;
  createdAt: string;
  note?: string;
  /** `videos/{id}` 单对象投影的真实字段；列表行为 undefined，抽屉读取后填充。 */
  resourceVersion?: number;
  mimeType?: string;
  originalFilename?: string;
  reviewedAt?: string | null;
  uploaderName: string;
  reviewerName: string;
}

/** 成片抽屉的单对象读取状态：详情数据不来自列表行内快照。 */
interface VideoDetail {
  video: VideoItem;
  loading: boolean;
  error: string | null;
}

/** 预览控件在 URL 不可获取时给出的稳定业务原因（按真实 lifecycle 字段分档）。 */
const VIDEO_PREVIEW_AVAILABILITY_REASON: Record<
  Exclude<VideoItem["availability"], "available">,
  string
> = {
  unavailable: "该成片当前标记为暂不可用。",
  deleted: "该成片已删除。",
};

interface VideoPreview {
  video: VideoItem;
  /** 后端 D-08 下发的一次性短期访问 URL；null 表示尚未取到或取不到。 */
  url: string | null;
  /** url 为 null 时的稳定业务原因；正在获取时为 null。 */
  reason: string | null;
}

/**
 * 单一投影器：D-06 列表行与 D-07 单对象读取产出同一种 `VideoItem`，
 * 避免"列表一份、详情另一份"导致两个面互相矛盾。
 */
function mapVideoItem(
  video: DamVideo,
  scripts: Array<{ id: string; title: string }>,
): VideoItem {
  return {
    id: video.id,
    title: video.title || video.original_filename,
    associatedScriptTitle: scripts.find((script) => script.id === video.source_script_submission_id)?.title || "无",
    associatedScriptId: video.source_script_submission_id,
    reviewStatus: video.review_status === "approved" ? "approved" : video.review_status === "rejected" ? "rejected" : "review",
    availability: video.availability,
    fileSize: formatBytes(video.file_size),
    createdAt: new Date(video.created_at).toLocaleDateString("zh-CN"),
    note: "",
    resourceVersion: video.resource_version,
    mimeType: video.mime_type,
    originalFilename: video.original_filename,
    reviewedAt: video.reviewed_at ?? null,
    uploaderName: video.uploader_name || "未返回",
    reviewerName: video.reviewer_name || "未返回",
  };
}

export default function FinishedVideosPage() {
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [availableScripts, setAvailableScripts] = useState<{ id: string; title: string }[]>([]);
  const workspaceId = useGeneralStore((state) => state.currentWorkspace?.id || "");

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadedWorkspace, setLoadedWorkspace] = useState("");
  const loadSequence = useRef(0);
  const loadVideos = useCallback(async () => {
    if (!workspaceId) {
      setLoading(false);
      setLoadError(null);
      setLoadedWorkspace("");
      setVideos([]);
      setAvailableScripts([]);
      return;
    }
    const sequence = ++loadSequence.current;
    setLoading(true);
    setLoadError(null);
    try {
    const [videoResponse, scriptResponse] = await Promise.all([
      damService.getVideoList({ workspace_id: workspaceId, page: 1, page_size: 100 }),
      damService.getApprovedScripts(workspaceId),
    ]);
      if (sequence !== loadSequence.current) return;
      setLoadedWorkspace(workspaceId);
      const scripts = scriptResponse.data.map((script) => ({ id: script.publishing_job_id || script.id || "", title: script.title }));
      setAvailableScripts(scripts);
      setVideos(videoResponse.data.map((video) => mapVideoItem(video, scripts)));
    } catch (error) {
      if (sequence === loadSequence.current) setLoadError(getApiErrorMessage(error, "成片列表暂不可用，请重试。"));
    } finally {
      if (sequence === loadSequence.current) setLoading(false);
    }
  }, [workspaceId]);
  useEffect(() => {
    const timer = window.setTimeout(() => void loadVideos(), 0);
    return () => {
      window.clearTimeout(timer);
      loadSequence.current += 1;
    };
  }, [loadVideos]);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [activeTab, setActiveTab] = useState<"all" | "review" | "approved" | "rejected">("all");
  const [toast, setToast] = useState<string | null>(null);

  // 批量下载：逐条走共享判定出的单对象端点，不调用后端批量端点。
  const [batchDownloadBusy, setBatchDownloadBusy] = useState(false);
  const [selectedVideoIds, setSelectedVideoIds] = useState<Set<string>>(new Set());

  // 上传成片弹窗状态
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [newVideo, setNewVideo] = useState({
    title: "",
    associatedScriptId: "无",
  });
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const videoFileInputRef = useRef<HTMLInputElement>(null);
  const uploadSession = useRef<DamUploadSession | null>(null);
  const uploadLock = useRef(false);
  const [uploadBusy, setUploadBusy] = useState(false);
  const [editingVideo, setEditingVideo] = useState<{ id: string; title: string } | null>(null);
  const [editBusy, setEditBusy] = useState(false);
  const [reviewBusy, setReviewBusy] = useState(false);
  const reviewLock = useRef(false);

  // 详情 Drawer 与 Tab 切换管理关联关系
  const [selectedVideoId, setSelectedVideoId] = useState("");
  const [videoDetail, setVideoDetail] = useState<VideoDetail | null>(null);
  const [drawerTab, setDrawerTab] = useState<"info" | "scripts">("info");

  /**
   * 打开抽屉：先以列表行做即时骨架，再按 id 调 **D-07 单对象读取**取最新投影。
   * 抽屉的详情数据源是这次单对象读取的结果，不是列表行内快照。
   */
  const openVideoDetail = useCallback((video: VideoItem) => {
    setSelectedVideoId(video.id);
    setDrawerTab("info");
    setVideoDetail({ video, loading: true, error: null });
  }, []);

  const loadVideoDetail = useCallback(async () => {
    if (!workspaceId || !selectedVideoId) return;
    setVideoDetail((current) =>
      current && current.video.id === selectedVideoId ? { ...current, loading: true, error: null } : current
    );
    try {
      const video = await damService.getVideoDetail(workspaceId, selectedVideoId);
      // 单对象投影是权威值：抽屉展示它，列表行也同步为它，避免两个面相矛盾。
      const projected = mapVideoItem(video, availableScripts);
      setVideoDetail((current) => (current?.video.id === selectedVideoId ? { video: projected, loading: false, error: null } : current));
      setVideos((current) => current.map((item) => (item.id === projected.id ? projected : item)));
    } catch (error) {
      const message = getApiErrorMessage(error, "该成片的详情暂不可读，请重试。");
      setVideoDetail((current) => (current?.video.id === selectedVideoId ? { ...current, loading: false, error: message } : current));
    }
  }, [workspaceId, selectedVideoId, availableScripts]);

  useEffect(() => {
    if (!selectedVideoId) return;
    void loadVideoDetail();
  }, [selectedVideoId, loadVideoDetail]);

  const selectedVideo = videoDetail?.video ?? null;

  const closeVideoDetail = useCallback(() => {
    setSelectedVideoId("");
    setVideoDetail(null);
  }, []);

  // 视频预览 Modal（播放后端 D-08 下发的短期访问 URL）
  const [previewVideo, setPreviewVideo] = useState<VideoPreview | null>(null);

  // 短期访问 URL 不随 D-06 列表投影下发：合同只在 D-08 链路返回它，且要求
  // URL 不得写入长期字段。故打开预览时才按对象取一次。
  const openVideoPreview = async (video: VideoItem) => {
    setPreviewVideo({ video, url: null, reason: null });
    if (video.availability !== "available") {
      setPreviewVideo({ video, url: null, reason: VIDEO_PREVIEW_AVAILABILITY_REASON[video.availability] });
      return;
    }
    try {
      const url = await damService.getVideoPreviewUrl(workspaceId, video.id);
      setPreviewVideo((current) =>
        current?.video.id === video.id ? { video, url, reason: url ? null : "该成片暂无可用在线预览地址。" } : current
      );
    } catch (error) {
      const reason = getApiErrorMessage(error, "该成片的在线预览地址暂不可用，请稍后重试。");
      setPreviewVideo((current) => (current?.video.id === video.id ? { video, url: null, reason } : current));
    }
  };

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

  const handleSaveVideoTitle = async () => {
    if (!editingVideo) return;
    const title = editingVideo.title.trim();
    if (!title) {
      triggerToast("请输入成片标题。");
      return;
    }
    setEditBusy(true);
    try {
      await damService.updateVideo(workspaceId, editingVideo.id, { title });
      setEditingVideo(null);
      await loadVideos();
      triggerToast("成片标题已更新。");
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "成片标题更新失败，请重试。"));
    } finally {
      setEditBusy(false);
    }
  };

  const handleDownload = async (videoId: string) => {
    try {
      // Shared decision module: `/dam`, `/dam/videos` and `/dam/audits` must
      // resolve one object to the same endpoint and the same result.
      openDamDownload(await resolveDamDownloadUrl(workspaceId, "finished_video", videoId));
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "下载地址获取失败，请稍后重试。"));
    }
  };

  const toggleVideoSelected = (videoId: string) => {
    setSelectedVideoIds((current) => {
      const next = new Set(current);
      if (next.has(videoId)) {
        next.delete(videoId);
      } else {
        next.add(videoId);
      }
      return next;
    });
  };

  const handleBatchDownload = async () => {
    const targets = videos
      .filter((video) => selectedVideoIds.has(video.id))
      .map((video) => ({ resourceType: "finished_video" as const, id: video.id, name: video.title }));
    if (targets.length === 0) {
      triggerToast("请先勾选需要下载的成片。");
      return;
    }
    if (batchDownloadBusy) return;
    setBatchDownloadBusy(true);
    triggerToast(`正在逐个获取 ${targets.length} 个成片的下载地址...`);
    try {
      const { succeeded, failed } = await downloadDamTargetsInSequence(workspaceId, targets);
      setSelectedVideoIds(new Set());
      triggerToast(
        failed === 0
          ? `已开始下载 ${succeeded} 个成片。`
          : `已开始下载 ${succeeded} 个成片，${failed} 个获取下载地址失败。`,
      );
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "批量下载未完成，请稍后重试。"));
    } finally {
      setBatchDownloadBusy(false);
    }
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (uploadLock.current) return;
    if (!newVideo.title.trim() || !videoFile || newVideo.associatedScriptId === "无") {
      triggerToast("请选择成片文件和已确认脚本。");
      return;
    }

    const matchedScript = availableScripts.find((s) => s.id === newVideo.associatedScriptId);

    if (!matchedScript) return;
    uploadLock.current = true;
    setUploadBusy(true);
    try {
      const session = uploadSession.current ??= { workspaceId, key: crypto.randomUUID(), stored: false };
      if (session.workspaceId !== workspaceId) throw new Error("请切回原工作空间后重试，或取消本次上传。");
      await uploadDamFile(session, videoFile, { resource_type: "finished_video", title: newVideo.title, script_ids: [newVideo.associatedScriptId] });
      await loadVideos();
      setShowUploadModal(false);
      setVideoFile(null);
      if (videoFileInputRef.current) videoFileInputRef.current.value = "";
      uploadSession.current = null;
      triggerToast("成片上传完成，已进入审核。");
    } catch (error) {
      console.error("Failed to upload DAM video", error);
      triggerToast(getApiErrorMessage(error, "成片上传未完成，请重试当前任务。"));
    } finally {
      uploadLock.current = false;
      setUploadBusy(false);
    }
  };

  const handleApprove = async (id: string) => {
    if (reviewLock.current) return;
    reviewLock.current = true;
    setReviewBusy(true);
    try {
      const tasks = await damService.getReviewTasks({ workspace_id: workspaceId, target_type: "finished_video", status: "pending_review", page: 1, page_size: 100 });
      const task = tasks.data.find((item) => item.target_id === id);
      if (!task) throw new Error("当前没有待审核任务，请刷新列表。");
      await damService.approveReviewTask(workspaceId, task);
      triggerToast("成片已通过审核。");
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "审核未完成，请刷新当前状态后重试。"));
    } finally {
      await loadVideos();
      reviewLock.current = false;
      setReviewBusy(false);
    }
  };

  const handleDelete = (id: string) => {
    if (confirm("确定要删除此成品视频记录吗？")) {
      damService.deleteVideo(workspaceId, id).then(() => {
        setVideos((prev) => prev.filter((v) => v.id !== id));
        triggerToast("已删除视频记录");
      }).catch((error) => triggerToast(getApiErrorMessage(error, "删除失败，请稍后重试。")));
    }
  };

  const filteredVideos = (loadedWorkspace === workspaceId && !loadError && !loading ? videos : []).filter((v) => {
    const matchesSearch = v.title.toLowerCase().includes(debouncedSearch.toLowerCase());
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
      {loading && <p role="status">正在读取成片…</p>}
      {loadError && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">{loadError}<button onClick={() => void loadVideos()} className="ml-4 underline">重试</button></div>}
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
            管理提审的成品视频，可在上传时或上传后关联脚本，并指定剪辑人员和审核人。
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
            placeholder="搜索视频标题..."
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

      {/* Video Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-100 text-slate-500 text-xs font-semibold uppercase">
                <th className="py-3 px-4 w-8">
                  <input
                    type="checkbox"
                    aria-label="全选当前列表成片"
                    checked={filteredVideos.length > 0 && filteredVideos.every((v) => selectedVideoIds.has(v.id))}
                    onChange={(event) => {
                      setSelectedVideoIds(
                        event.target.checked ? new Set(filteredVideos.map((v) => v.id)) : new Set(),
                      );
                    }}
                    className="h-3.5 w-3.5 cursor-pointer accent-blue-600"
                  />
                </th>
                <th className="py-3 px-4">视频标题</th>
                <th className="py-3 px-4">上传人</th>
                <th className="py-3 px-4">关联脚本</th>
                <th className="py-3 px-4">审核状态</th>
                <th className="py-3 px-4">文件大小</th>
                <th className="py-3 px-4">创建时间</th>
                <th className="py-3 px-4 text-right">
                  <button
                    type="button"
                    disabled={batchDownloadBusy || selectedVideoIds.size === 0}
                    onClick={() => void handleBatchDownload()}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold normal-case text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer"
                    title="逐个下载已勾选的成片"
                  >
                    {batchDownloadBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
                    <span>{batchDownloadBusy ? "下载中..." : `批量下载 (${selectedVideoIds.size})`}</span>
                  </button>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {loading || loadError ? null : filteredVideos.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    暂无符合条件的成品视频
                  </td>
                </tr>
              ) : (
                filteredVideos.map((v) => (
                  <tr key={v.id} className="hover:bg-slate-50/50 transition-colors">
                    <td className="py-3 px-4">
                      <input
                        type="checkbox"
                        checked={selectedVideoIds.has(v.id)}
                        onChange={() => toggleVideoSelected(v.id)}
                        aria-label={`选择 ${v.title} 进行批量下载`}
                        className="h-3.5 w-3.5 cursor-pointer accent-blue-600"
                      />
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-bold text-slate-800">{v.title}</div>
                      {v.originalFilename && v.originalFilename !== v.title && (
                        <div className="mt-0.5 truncate text-[10px] text-slate-400" title={v.originalFilename}>
                          原始文件：{v.originalFilename}
                        </div>
                      )}
                      <div className="mt-1 text-[10px] text-slate-400">
                        {v.availability === "available" ? "可用" : v.availability === "deleted" ? "已删除" : "暂不可用"}
                      </div>
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-500">{v.uploaderName}</td>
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
                          onClick={() => openVideoDetail(v)}
                          className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors"
                          title="管理关联与详情"
                        >
                          <Info className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => void openVideoPreview(v)}
                          disabled={v.availability !== "available"}
                          className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                          title={
                            v.availability === "available"
                              ? "在线预览成片"
                              : VIDEO_PREVIEW_AVAILABILITY_REASON[v.availability]
                          }
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => setEditingVideo({ id: v.id, title: v.title })}
                          className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors"
                          title="修改标题"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDownload(v.id)}
                          className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors"
                          title="下载"
                        >
                          <Download className="w-4 h-4" />
                        </button>
                        {v.reviewStatus === "review" && (
                          <button
                            onClick={() => handleApprove(v.id)}
                            disabled={reviewBusy}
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
        <div className="fixed inset-0 z-50 flex justify-end bg-black/35 select-none" onClick={closeVideoDetail}>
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
              <button onClick={closeVideoDetail} className="p-1 hover:bg-slate-100 rounded-full text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* 单对象读取状态：抽屉详情由 D-07 单对象读取驱动，不用列表行内快照冒充详情。 */}
            {videoDetail?.loading && (
              <p role="status" className="mt-3 flex items-center gap-2 text-xs text-slate-400">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>正在读取该成片的最新投影…</span>
              </p>
            )}
            {videoDetail?.error && (
              <p role="alert" className="mt-3 text-xs text-red-600">
                {videoDetail.error}
                <button onClick={() => void loadVideoDetail()} className="ml-2 underline">重试</button>
              </p>
            )}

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
                    onClick={() => setDrawerTab(tab.id as "info" | "scripts")}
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
                      <span className="text-slate-400">资源版本</span>
                      <p className="font-semibold text-slate-800 mt-0.5">
                        {selectedVideo.resourceVersion === undefined ? "读取中…" : `v${selectedVideo.resourceVersion}`}
                      </p>
                    </div>
                    <div>
                      <span className="text-slate-400">提审日期</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedVideo.createdAt}</p>
                    </div>
                    <div><span className="text-slate-400">上传人</span><p className="mt-0.5 font-semibold text-slate-800">{selectedVideo.uploaderName}</p></div>
                    <div><span className="text-slate-400">审核人</span><p className="mt-0.5 font-semibold text-slate-800">{selectedVideo.reviewerName}</p></div>
                    <div>
                      <span className="text-slate-400">审核状态</span>
                      <div className="mt-0.5">{getStatusBadge(selectedVideo.reviewStatus)}</div>
                    </div>
                    <div>
                      <span className="text-slate-400">成片文件</span>
                      <p className="font-semibold text-slate-800 mt-0.5 break-all">
                        {selectedVideo.originalFilename || "读取中…"}
                      </p>
                    </div>
                    <div>
                      <span className="text-slate-400">文件类型</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedVideo.mimeType || "读取中…"}</p>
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
                    成片来源脚本在上传确认后保持不可变。
                  </p>
                  <div className="space-y-2">
                    {availableScripts.length === 0 && (
                      <p className="rounded-lg border border-dashed border-slate-200 px-3 py-6 text-center text-sm text-slate-400">
                        暂无关联的拍摄脚本
                      </p>
                    )}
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
                          <span className={`px-3 py-1 rounded-lg text-[10px] font-bold border ${isLinked ? "bg-blue-100 border-blue-300 text-blue-800" : "bg-slate-50 border-slate-200 text-slate-400"}`}>
                            {isLinked ? "已关联" : "未关联"}
                          </span>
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
                  handleDownload(selectedVideo.id);
                  closeVideoDetail();
                }}
                className="flex-1 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <Download className="w-4 h-4" />
                <span>下载成片</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── 成片预览 Modal：播放后端 D-08 短期访问 URL ── */}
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
                <span className="font-bold text-sm text-slate-800 truncate max-w-md" title={previewVideo.video.title}>{previewVideo.video.title}</span>
              </div>
              <button onClick={() => setPreviewVideo(null)} className="text-slate-400 hover:text-slate-600 p-1 hover:bg-slate-200/50 rounded-full">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Content：真实播放器或稳定的业务原因 */}
            <div className="bg-slate-900 aspect-video flex flex-col items-center justify-center p-6 text-center text-white relative">
              {previewVideo.url ? (
                <video
                  src={previewVideo.url}
                  controls
                  playsInline
                  preload="metadata"
                  className="w-full h-full object-contain bg-black"
                >
                  当前浏览器不支持内联视频播放，可下载后本地查看。
                </video>
              ) : (
                <div className="z-10 space-y-4 max-w-md">
                  <div className="w-16 h-16 rounded-full bg-white/20 border border-white/30 flex items-center justify-center mx-auto text-white shadow-lg backdrop-blur-xs">
                    <Loader2 className="w-6 h-6 animate-pulse" />
                  </div>
                  <div className="space-y-1.5">
                    <h4 className="font-bold text-base">在线预览暂不可用</h4>
                    <p className="text-xs text-slate-300 leading-relaxed">
                      {previewVideo.reason ?? "正在获取该成片的在线预览地址…"}
                    </p>
                  </div>
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-slate-100 flex justify-end gap-2 bg-slate-50">
              <button
                onClick={() => {
                  void handleDownload(previewVideo.video.id);
                  setPreviewVideo(null);
                }}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg transition-colors flex items-center gap-1.5 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                <span>下载成片</span>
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
            if (e.target === e.currentTarget && !uploadBusy && !uploadSession.current) setShowUploadModal(false);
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
                  disabled={uploadBusy || Boolean(uploadSession.current)}
                  type="text"
                  required
                  value={newVideo.title}
                  onChange={(e) => setNewVideo({ ...newVideo, title: e.target.value })}
                  placeholder="请输入视频标题"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-slate-50/50 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                />
              </div>

              <p className="text-xs text-slate-500">
                上传人由当前登录身份决定，上传时由服务端绑定，不在页面端填写。
              </p>

              <div>
                <label htmlFor="video-associated-script" className="block text-sm font-medium text-slate-700 mb-1.5">
                  关联脚本（必选）
                </label>
                <select
                  id="video-associated-script"
                  disabled={uploadBusy || Boolean(uploadSession.current)}
                  value={newVideo.associatedScriptId}
                  onChange={(e) => setNewVideo({ ...newVideo, associatedScriptId: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                >
                  <option value="无" disabled>请选择已确认脚本</option>
                  {availableScripts.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className="p-4 bg-slate-50 border border-slate-200 rounded-lg text-center cursor-pointer hover:bg-slate-100/50 transition-colors" onClick={() => videoFileInputRef.current?.click()}>
                <input ref={videoFileInputRef} type="file" accept="video/*" disabled={uploadBusy || Boolean(uploadSession.current)} className="sr-only" onChange={(event) => setVideoFile(event.target.files?.[0] || null)} />
                <UploadCloud className="w-8 h-8 text-slate-400 mx-auto mb-2" />
                <span className="text-xs font-semibold text-slate-600">{videoFile?.name || "选择视频文件"}</span>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  disabled={uploadBusy}
                  onClick={() => {
                    setShowUploadModal(false);
                    uploadSession.current = null;
                    setVideoFile(null);
                    setNewVideo({ title: "", associatedScriptId: "无" });
                    if (videoFileInputRef.current) videoFileInputRef.current.value = "";
                  }}
                  className="px-4 py-2 border border-slate-200 rounded-lg text-sm text-slate-600 hover:bg-slate-50"
                >
                  取消
                </button>
                <button
                  type="submit"
                  disabled={uploadBusy || !videoFile || newVideo.associatedScriptId === "无"}
                  className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold cursor-pointer"
                >
                  {uploadBusy ? "正在上传并提审…" : "上传并提审"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ── 修改成片标题 Modal ── */}
      {editingVideo && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setEditingVideo(null);
          }}
        >
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">修改成片标题</h2>
            <p className="mt-1 text-xs text-slate-400">
              只改展示标题，不会替换文件，也不会改变来源脚本快照和审核状态。
            </p>
            <div className="mt-4">
              <label htmlFor="video-edit-title" className="mb-1.5 block text-sm font-medium text-slate-700">
                成片标题
              </label>
              <input
                id="video-edit-title"
                type="text"
                required
                value={editingVideo.title}
                onChange={(e) => setEditingVideo({ ...editingVideo, title: e.target.value })}
                className="w-full rounded-lg border border-slate-200 bg-slate-50/50 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              />
            </div>
            <div className="mt-5 flex justify-end gap-3 border-t border-slate-100 pt-4">
              <button
                type="button"
                onClick={() => setEditingVideo(null)}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                取消
              </button>
              <button
                type="button"
                disabled={editBusy}
                onClick={() => void handleSaveVideoTitle()}
                className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {editBusy ? "保存中…" : "保存"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
