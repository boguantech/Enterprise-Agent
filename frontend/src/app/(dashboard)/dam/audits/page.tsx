"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import {
  FileCheck,
  CheckCircle,
  XCircle,
  FileText,
  User,
  Clock,
  ChevronRight,
  Download,
  Info,
  Sparkles,
  AlertCircle,
} from "lucide-react";
import { damService } from "@/lib/api/dam";
import { getApiErrorMessage } from "@/lib/api/http";
import { openDamDownload, resolveDamDownloadUrl } from "@/lib/dam-download";
import { useGeneralStore } from "@/lib/store";
import { MarkdownMessage } from "@/components/markdown-message";

interface AuditItem {
  id: string;
  title: string;
  submittedAt: string;
  type: "script" | "proposal" | "media" | "finished_video";
  body: string;
  details: {
    fileName?: string;
    fileSize?: string | number;
  };
  target_id: string;
  target_type: string;
  status: "pending_review" | "approved" | "rejected";
  taskVersion: number;
  submittedByName?: string | null;
  reviewerName?: string | null;
  reviewedAt?: string | null;
  rejectReason?: string | null;
  sourceScriptId?: string | null;
  attachmentRefs?: Array<{ filename?: string; role?: string; size?: number; availability?: string }>;
}

export default function AuditsPage() {
  const [activeTab, setActiveTab] = useState<"script" | "proposal" | "media" | "finished_video">("script");
  const [statusFilter, setStatusFilter] = useState<"pending_review" | "approved" | "rejected">("pending_review");
  const [audits, setAudits] = useState<AuditItem[]>([]);
  const [scripts, setScripts] = useState<Array<{ id: string; title: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedAudit, setSelectedAudit] = useState<AuditItem | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [showRejectForm, setShowRejectForm] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [reviewBusy, setReviewBusy] = useState(false);
  const reviewLock = useRef(false);
  const [videoPreview, setVideoPreview] = useState<{ id: string; url: string | null; reason: string | null } | null>(null);

  const workspaceId = useGeneralStore((state) => state.currentWorkspace?.id || "");

  const loadAudits = useCallback(async () => {
    if (!workspaceId) return;
    try {
      setLoading(true);
      setError(null);
      const [response, scriptResponse] = await Promise.all([damService.getReviewTasks({
        workspace_id: workspaceId,
        status: statusFilter,
        page: 1,
        page_size: 100,
      }), damService.getApprovedScripts(workspaceId)]);
      setScripts(scriptResponse.data.map(script => ({ id: script.publishing_job_id || script.id || "", title: script.title })));

      const transformed: AuditItem[] = response.data.map((task) => ({
        id: task.id,
        title: task.title || task.display_title || `${task.target_type} - ${task.target_id}`,
        submittedAt: new Date(task.created_at).toLocaleString("zh-CN"),
        type: task.target_type as AuditItem["type"],
        body: task.summary || task.display_summary || "",
        details: {
          fileName: task.attachment_refs?.[0]?.filename,
          fileSize: task.attachment_refs?.[0]?.size,
        },
        target_id: task.target_id,
        target_type: task.target_type,
        status: task.status,
        taskVersion: task.task_version,
        submittedByName: task.submitted_by_name,
        reviewerName: task.reviewer_name,
        reviewedAt: task.reviewed_at,
        rejectReason: task.reject_reason,
        sourceScriptId: task.source_script_submission_id,
        attachmentRefs: task.attachment_refs,
      }));

      setAudits(transformed);
    } catch (err) {
      console.error("Failed to load review tasks:", err);
      setError("加载审核任务失败，请检查权限后重试");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, workspaceId]);

  // 加载审核任务
  useEffect(() => {
    void Promise.resolve().then(loadAudits);
  }, [loadAudits]);

  const handleSelectAudit = async (item: AuditItem) => {
    setSelectedAudit(item);
    setShowRejectForm(false);
    setVideoPreview(item.type === "finished_video" ? { id: item.target_id, url: null, reason: null } : null);
    if (item.type === "finished_video") {
      try {
        const url = await damService.getVideoPreviewUrl(workspaceId, item.target_id);
        setVideoPreview((current) => (current?.id === item.target_id ? { id: item.target_id, url, reason: null } : current));
      } catch (error) {
        const reason = getApiErrorMessage(error, "该成片的在线预览地址暂不可用。");
        setVideoPreview((current) => (current?.id === item.target_id ? { id: item.target_id, url: null, reason } : current));
      }
    }
    try {
      const detail = await damService.getReviewTaskDetail(workspaceId, item.id);
      if (statusFilter === "pending_review" && detail.status !== "pending_review") {
        setAudits((current) => current.filter((audit) => audit.id !== item.id));
      }
      setSelectedAudit((current) => current?.id === item.id ? {
        ...current,
        status: detail.status,
        title: detail.display_title || current.title,
        body: typeof detail.snapshot_json?.body === "string" ? detail.snapshot_json.body : detail.body ?? detail.display_summary ?? "",
        taskVersion: detail.task_version || current.taskVersion,
        submittedByName: detail.submitted_by_name,
        reviewerName: detail.reviewer_name,
        reviewedAt: detail.reviewed_at,
        rejectReason: detail.reject_reason,
        sourceScriptId: detail.source_script_submission_id,
        attachmentRefs: detail.attachment_refs || current.attachmentRefs,
        details: {
          ...current.details,
          fileName: detail.attachment_refs?.[0]?.filename || current.details.fileName,
          fileSize: detail.attachment_refs?.[0]?.size || current.details.fileSize,
        },
      } : current);
    } catch (err) {
      console.error("Failed to load review task detail:", err);
      triggerToast("审核详情暂不可用，请稍后重试。\n");
    }
  };

  const triggerToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2500);
  };

  /**
   * Resolve the review target's file through the shared download decision.
   *
   * The endpoint is picked from the review task's own `target_type`, so the
   * same object downloads from the same endpoint here as it does on `/dam`
   * (`media`) or `/dam/videos` (`finished_video`). Targets without a file
   * payload (script/proposal) get a stable reason instead of a guessed route.
   */
  const handleDownloadTarget = async (item: AuditItem) => {
    if (!workspaceId) return;
    try {
      openDamDownload(await resolveDamDownloadUrl(workspaceId, item.target_type, item.target_id));
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "当前任务未返回可用的下载地址。"));
    }
  };

  const handleApprove = async (id: string) => {
    if (!selectedAudit || selectedAudit.id !== id) return;
    if (reviewLock.current) return;
    reviewLock.current = true;
    setReviewBusy(true);
    try {
      await damService.approveReviewTask(workspaceId, { id, task_version: selectedAudit.taskVersion }, "审核通过");
      await loadAudits();
      setSelectedAudit(null);
      triggerToast("已通过审核！回执已异步派发至业务模块。");
    } catch (err) {
      console.error("Failed to approve:", err);
      triggerToast(getApiErrorMessage(err, "审核通过失败，请刷新当前状态后重试。"));
      await loadAudits();
      setSelectedAudit(null);
    } finally {
      reviewLock.current = false;
      setReviewBusy(false);
    }
  };

  const handleRejectSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAudit) return;
    if (reviewLock.current) return;
    reviewLock.current = true;
    setReviewBusy(true);

    try {
      await damService.rejectReviewTask(workspaceId, { id: selectedAudit.id, task_version: selectedAudit.taskVersion }, rejectReason);
      setAudits(audits.filter((a) => a.id !== selectedAudit.id));
      setSelectedAudit(null);
      setShowRejectForm(false);
      setRejectReason("");
      triggerToast("审核已被驳回，已通知提交人修改。");
    } catch (err) {
      console.error("Failed to reject:", err);
      triggerToast(getApiErrorMessage(err, "驳回失败，请刷新当前状态后重试。"));
      await loadAudits();
      setSelectedAudit(null);
    } finally {
      reviewLock.current = false;
      setReviewBusy(false);
    }
  };

  const filteredItems = audits.filter((audit) => audit.type === activeTab && audit.status === statusFilter);

  return (
    <div className="space-y-6">
      {/* Toast */}
      {toast && (
        <div className="fixed top-4 right-4 z-50 px-4 py-3 bg-slate-800 text-white rounded-lg shadow-lg text-sm flex items-center gap-2">
          <FileCheck className="w-4 h-4 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      {/* Error Alert */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg flex items-center gap-2">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          <span className="text-sm">{error}</span>
          <button type="button" onClick={() => void loadAudits()} className="ml-auto rounded-md border border-red-200 px-2 py-1 text-xs font-semibold hover:bg-red-100">重试</button>
        </div>
      )}

      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">审核中心</h1>
        <p className="text-sm text-slate-500 mt-1">
          在此审批内容域提交的脚本与策划方案，以及素材域提审的成品视频。
        </p>
      </div>

      <div className="flex gap-2">
        {([
          ["pending_review", "待审核"],
          ["approved", "已通过"],
          ["rejected", "已驳回"],
        ] as const).map(([status, label]) => (
          <button
            key={status}
            type="button"
            onClick={() => { setStatusFilter(status); setSelectedAudit(null); }}
            className={`rounded-lg border px-3 py-1.5 text-sm font-semibold ${
              statusFilter === status ? "border-blue-600 bg-blue-50 text-blue-700" : "border-slate-200 bg-white text-slate-600"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-200 gap-4">
        {[
          { id: "script", name: "脚本", count: audits.filter(a => a.type === "script").length },
          { id: "proposal", name: "方案", count: audits.filter(a => a.type === "proposal").length },
          { id: "media", name: "素材", count: audits.filter(a => a.type === "media").length },
          { id: "finished_video", name: "成片", count: audits.filter(a => a.type === "finished_video").length },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => {
              setActiveTab(tab.id as AuditItem["type"]);
              setSelectedAudit(null);
              setShowRejectForm(false);
            }}
            className={`pb-3 text-sm font-semibold transition-all relative cursor-pointer ${
              activeTab === tab.id
                ? "text-blue-600 border-b-2 border-blue-600"
                : "text-slate-400 hover:text-slate-600"
            }`}
          >
            <span>{tab.name}</span>
            {tab.count > 0 && (
              <span className="ml-1.5 px-2 py-0.5 bg-red-500 text-white text-[10px] rounded-full font-bold">
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Audit Panels */}
      <div className="flex flex-col lg:flex-row gap-8 items-start">
        {/* Left List */}
        <div className="flex-1 bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm divide-y divide-slate-100 w-full">
          {loading ? (
            <div className="p-12 text-center text-slate-400 text-sm">
              <div className="flex items-center justify-center gap-2">
                <div className="w-4 h-4 border-2 border-slate-300 border-t-blue-600 rounded-full animate-spin"></div>
                <span>加载中...</span>
              </div>
            </div>
          ) : filteredItems.length === 0 ? (
            <div className="p-12 text-center text-slate-400 text-sm">
              {statusFilter === "pending_review" ? "暂无等待审核的项目" : "暂无已通过的项目"}
            </div>
          ) : (
            filteredItems.map((item) => (
              <div
                key={item.id}
                onClick={() => {
                  void handleSelectAudit(item);
                }}
                className={`p-4 hover:bg-slate-50 transition-all flex items-center justify-between cursor-pointer ${
                  selectedAudit?.id === item.id ? "bg-slate-50/80 border-l-4 border-blue-600" : ""
                }`}
              >
                <div className="space-y-1.5 min-w-0">
                  <h3 className="font-bold text-slate-800 text-sm truncate" title={item.title}>{item.title}</h3>
                  <div className="text-xs text-slate-400 flex items-center gap-3">
                    <span className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5" />
                      {item.submittedAt}
                    </span>
                  </div>
                </div>
                <ChevronRight className="w-4 h-4 text-slate-300 shrink-0 ml-4" />
              </div>
            ))
          )}
        </div>

        {/* Right Drawer/Panel */}
        <div className="w-full lg:w-[480px] shrink-0 bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden sticky top-24 min-h-[400px] flex flex-col justify-between">
          {selectedAudit ? (
            <div className="flex-1 flex flex-col justify-between p-6">
              <div className="space-y-6">
                {/* Header */}
                <div className="border-b border-slate-50 pb-4">
                  <div className="text-[10px] font-bold text-blue-600 uppercase tracking-wider mb-1">
                    {selectedAudit.type === "script"
                      ? "拍摄分镜脚本"
                      : selectedAudit.type === "proposal"
                        ? "策划方案提审"
                        : selectedAudit.type === "finished_video"
                          ? "成片审批"
                          : "素材审批"}
                  </div>
                  <h2 className="text-base font-bold text-slate-800">{selectedAudit.title}</h2>
                    <div className="mt-2 text-sm text-slate-700"><MarkdownMessage content={selectedAudit.body || "暂无正文。"} /></div>
                  <div className="mt-3 inline-flex rounded-full bg-amber-50 px-2.5 py-1 text-[10px] font-semibold text-amber-700">
                    {selectedAudit.status === "pending_review" ? "等待审核" : selectedAudit.status === "approved" ? "审核通过" : "已驳回"}
                  </div>
                </div>

                {/* Details rendering based on type */}
                <div className="text-xs space-y-4">
                  <div className="grid grid-cols-2 gap-3 rounded-lg border border-blue-100 bg-blue-50/50 p-3">
                    <div><span className="text-slate-400 block">提交人</span><span className="font-semibold text-slate-700">{selectedAudit.submittedByName || "未返回"}</span></div>
                    <div><span className="text-slate-400 block">提交时间</span><span className="font-semibold text-slate-700">{selectedAudit.submittedAt}</span></div>
                    {selectedAudit.type === "finished_video" && <div className="col-span-2"><span className="text-slate-400 block">关联脚本</span><span className="font-semibold text-slate-700">{scripts.find(script => script.id === selectedAudit.sourceScriptId)?.title || "未返回"}</span></div>}
                    <div><span className="text-slate-400 block">审核人</span><span className="font-semibold text-slate-700">{selectedAudit.reviewerName || "未返回"}</span></div>
                    <div><span className="text-slate-400 block">审核时间</span><span className="font-semibold text-slate-700">{selectedAudit.reviewedAt ? new Date(selectedAudit.reviewedAt).toLocaleString("zh-CN") : "未审核"}</span></div>
                  </div>
                  {selectedAudit.status === "rejected" && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800"><span className="font-semibold">驳回理由：</span>{selectedAudit.rejectReason || "未返回"}</div>}
                  {selectedAudit.type === "proposal" && (
                    <div className="space-y-3">
                      <h4 className="font-bold text-slate-700">策划方案详情</h4>
                      <div className="space-y-2.5 bg-slate-50 p-3.5 rounded-lg border border-slate-100">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-1.5 overflow-hidden">
                            <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                            <span className="font-semibold text-slate-700 truncate" title={selectedAudit.details.fileName}>{selectedAudit.details.fileName}</span>
                            <span className="text-[10px] text-slate-400">({selectedAudit.details.fileSize})</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {selectedAudit.type === "finished_video" && (
                    <div className="space-y-3">
                      <h4 className="font-bold text-slate-700">在线预览</h4>
                      <div className="aspect-video overflow-hidden rounded-lg bg-black">
                        {videoPreview?.id === selectedAudit.target_id && videoPreview.url ? (
                          <video
                            src={videoPreview.url}
                            controls
                            playsInline
                            preload="metadata"
                            className="h-full w-full object-contain"
                          />
                        ) : (
                          <p className="flex h-full items-center justify-center px-3 text-center text-[11px] text-slate-300">
                            {videoPreview?.reason || "正在获取该成片的在线预览地址…"}
                          </p>
                        )}
                      </div>
                    </div>
                  )}

                  {(selectedAudit.type === "media" || selectedAudit.type === "finished_video") && (
                    <div className="space-y-3">
                      <h4 className="font-bold text-slate-700">成片参数信息</h4>
                      <div className="space-y-2.5 bg-slate-50 p-3.5 rounded-lg border border-slate-100">
                        <div className="border-t border-slate-200/50 pt-2.5 mt-2 flex items-center justify-between">
                          <span className="text-[10px] text-slate-400">下载需通过当前合同授权</span>
                          <button
                            onClick={() => void handleDownloadTarget(selectedAudit)}
                            className="text-blue-600 hover:text-blue-800 hover:underline font-bold text-xs flex items-center gap-0.5"
                          >
                            <Download className="w-3.5 h-3.5" />
                            <span>下载成片</span>
                          </button>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Action Buttons */}
              <div className="pt-6 border-t border-slate-100 space-y-3">
                {selectedAudit.status !== "pending_review" ? (
                  <p className="text-xs text-slate-500">该任务已完成审核。</p>
                ) : !showRejectForm ? (
                  <div className="flex gap-3">
                    <button
                      onClick={() => setShowRejectForm(true)}
                      disabled={reviewBusy}
                      className="flex-1 py-2 border border-red-200 text-red-600 hover:bg-red-50 text-xs font-semibold rounded-lg transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                    >
                      <XCircle className="w-4 h-4" />
                      <span>驳回申请</span>
                    </button>
                    <button
                      onClick={() => handleApprove(selectedAudit.id)}
                      disabled={reviewBusy}
                      className="flex-1 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                    >
                      <CheckCircle className="w-4 h-4" />
                      <span>同意通过</span>
                    </button>
                  </div>
                ) : (
                  <form onSubmit={handleRejectSubmit} className="space-y-3">
                    <div>
                      <label htmlFor="audit-reject-reason" className="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1.5">
                        驳回理由
                      </label>
                      <textarea
                        id="audit-reject-reason"
                        required
                        rows={2}
                        value={rejectReason}
                        onChange={(e) => setRejectReason(e.target.value)}
                        placeholder="请输入驳回理由，如：第三场分镜 narration 需要包含更多产品核心卖点陈述。"
                        className="w-full px-3 py-2 border border-red-200 rounded-lg text-xs focus:outline-none focus:ring-2 focus:ring-red-500/20 focus:border-red-500 resize-none bg-red-50/50"
                      />
                    </div>
                    <div className="flex gap-2 justify-end">
                      <button
                        type="button"
                        onClick={() => setShowRejectForm(false)}
                        className="px-3 py-1.5 border border-slate-200 rounded-lg text-slate-600 hover:bg-slate-50 text-xs font-semibold"
                      >
                        取消
                      </button>
                      <button
                        type="submit"
                        disabled={reviewBusy}
                        className="px-4 py-1.5 bg-red-600 hover:bg-red-700 text-white rounded-lg text-xs font-semibold"
                      >
                        确认驳回
                      </button>
                    </div>
                  </form>
                )}
              </div>
            </div>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center text-slate-400 p-6 text-center">
              <Info className="w-8 h-8 text-slate-300 mb-2" />
              <p className="text-sm font-semibold">请在左侧选择需要审核的条目</p>
              <p className="text-xs mt-1 text-slate-400">选中后，可在此查看其详细参数和分镜并执行审批动作。</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
