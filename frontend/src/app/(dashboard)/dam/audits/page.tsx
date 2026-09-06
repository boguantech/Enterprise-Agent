"use client";

import { useState, useEffect } from "react";
import {
  FileCheck,
  CheckCircle,
  XCircle,
  FileText,
  User,
  Clock,
  ChevronRight,
  Eye,
  Download,
  Info,
  Sparkles,
  AlertCircle,
} from "lucide-react";
import { damService, DamReviewTask } from "@/lib/api/dam";

interface AuditItem {
  id: string;
  title: string;
  submittedBy: string;
  submittedAt: string;
  type: "script" | "proposal" | "media";
  summary: string;
  details: any;
  target_id: string;
  target_type: string;
}

export default function AuditsPage() {
  const [activeTab, setActiveTab] = useState<"script" | "proposal" | "media">("script");
  const [audits, setAudits] = useState<AuditItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedAudit, setSelectedAudit] = useState<AuditItem | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [showRejectForm, setShowRejectForm] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const workspaceId = typeof window !== "undefined" ? localStorage.getItem("current_workspace_id") || "" : "";

  // 加载审核任务
  useEffect(() => {
    if (!workspaceId) return;

    const loadAudits = async () => {
      try {
        setLoading(true);
        setError(null);
        const response = await damService.getReviewTasks({
          workspace_id: workspaceId,
          status: "pending",
          page: 1,
          page_size: 100,
        });

        // 转换后端数据到前端格式
        const transformed: AuditItem[] = response.data.map((task) => ({
          id: task.id,
          title: `${task.target_type} - ${task.target_id}`,
          submittedBy: task.workspace_id,
          submittedAt: new Date(task.created_at).toLocaleString("zh-CN"),
          type: task.target_type as "script" | "proposal" | "media",
          summary: `待审核的 ${task.target_type}`,
          details: {},
          target_id: task.target_id,
          target_type: task.target_type,
        }));

        setAudits(transformed);
      } catch (err) {
        console.error("Failed to load review tasks:", err);
        setError("加载审核任务失败，请刷新重试");
      } finally {
        setLoading(false);
      }
    };

    loadAudits();
  }, [workspaceId]);

  const triggerToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2500);
  };

  const handleApprove = async (id: string) => {
    try {
      await damService.approveReviewTask(workspaceId, id, "审核通过");
      setAudits(audits.filter((a) => a.id !== id));
      setSelectedAudit(null);
      triggerToast("已通过审核！回执已异步派发至业务模块。");
    } catch (err) {
      console.error("Failed to approve:", err);
      triggerToast("审核通过失败，请重试");
    }
  };

  const handleRejectSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAudit) return;

    try {
      await damService.rejectReviewTask(workspaceId, selectedAudit.id, rejectReason);
      setAudits(audits.filter((a) => a.id !== selectedAudit.id));
      setSelectedAudit(null);
      setShowRejectForm(false);
      setRejectReason("");
      triggerToast("审核已被驳回，已通知提交人修改。");
    } catch (err) {
      console.error("Failed to reject:", err);
      triggerToast("驳回失败，请重试");
    }
  };

  const filteredItems = audits.filter((a) => a.type === activeTab);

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
        </div>
      )}

      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">统一审核中心</h1>
        <p className="text-sm text-slate-500 mt-1">
          作为 Workspace Admin，在此一站式审批从 Content 域推送的脚本与策划大纲，以及 DAM 域提审的成品视频。
        </p>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-200 gap-4">
        {[
          { id: "script", name: "待审核脚本", count: audits.filter(a => a.type === "script").length },
          { id: "proposal", name: "待审核方案", count: audits.filter(a => a.type === "proposal").length },
          { id: "media", name: "待审核素材", count: audits.filter(a => a.type === "media").length },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => {
              setActiveTab(tab.id as any);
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
            <div className="p-12 text-center text-slate-400 text-sm">暂无等待审核的项目</div>
          ) : (
            filteredItems.map((item) => (
              <div
                key={item.id}
                onClick={() => {
                  setSelectedAudit(item);
                  setShowRejectForm(false);
                }}
                className={`p-4 hover:bg-slate-50 transition-all flex items-center justify-between cursor-pointer ${
                  selectedAudit?.id === item.id ? "bg-slate-50/80 border-l-4 border-blue-600" : ""
                }`}
              >
                <div className="space-y-1.5 min-w-0">
                  <h3 className="font-bold text-slate-800 text-sm truncate">{item.title}</h3>
                  <div className="text-xs text-slate-400 flex items-center gap-3">
                    <span className="flex items-center gap-1">
                      <User className="w-3.5 h-3.5" />
                      {item.submittedBy}
                    </span>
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
                    {selectedAudit.type === "script" ? "拍摄分镜脚本" : selectedAudit.type === "proposal" ? "策划方案提审" : "素材审批"}
                  </div>
                  <h2 className="text-base font-bold text-slate-800">{selectedAudit.title}</h2>
                  <p className="text-xs text-slate-400 mt-2">{selectedAudit.summary}</p>
                </div>

                {/* Details rendering based on type */}
                <div className="text-xs space-y-4">
                  {selectedAudit.type === "script" && (
                    <div className="space-y-3">
                      <h4 className="font-bold text-slate-700 flex items-center gap-1">
                        <Sparkles className="w-3.5 h-3.5 text-blue-500" />
                        <span>脚本分镜表</span>
                      </h4>
                      <div className="border border-slate-100 rounded-lg overflow-hidden divide-y divide-slate-50">
                        {selectedAudit.details.scenes.map((sc: any) => (
                          <div key={sc.scene_no} className="p-3 bg-slate-50/50 space-y-1">
                            <div className="font-bold text-slate-700">分镜 {sc.scene_no} ({sc.duration})</div>
                            <p className="text-slate-500 mt-0.5">{sc.narration}</p>
                            <div className="text-[10px] text-slate-400 mt-1">B-roll: {sc.b_roll}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {selectedAudit.type === "proposal" && (
                    <div className="space-y-3">
                      <h4 className="font-bold text-slate-700">策划方案详情</h4>
                      <div className="space-y-2.5 bg-slate-50 p-3.5 rounded-lg border border-slate-100">
                        <div>
                          <span className="text-slate-400 block mb-0.5">目标人群:</span>
                          <span className="text-slate-700 font-semibold">{selectedAudit.details.targetAudience}</span>
                        </div>
                        <div>
                          <span className="text-slate-400 block mb-0.5">营销目标:</span>
                          <span className="text-slate-700 font-semibold">{selectedAudit.details.objectives}</span>
                        </div>
                        <div className="border-t border-slate-200/50 pt-2.5 mt-2 flex items-center justify-between">
                          <div className="flex items-center gap-1.5 overflow-hidden">
                            <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                            <span className="font-semibold text-slate-700 truncate">{selectedAudit.details.fileName}</span>
                            <span className="text-[10px] text-slate-400">({selectedAudit.details.fileSize})</span>
                          </div>
                          <button
                            onClick={() => triggerToast(`已成功下载策划附件 ${selectedAudit.details.fileName}`)}
                            className="text-blue-600 hover:text-blue-800 hover:underline font-bold text-xs shrink-0 flex items-center gap-0.5"
                          >
                            <Download className="w-3.5 h-3.5" />
                            <span>下载大纲</span>
                          </button>
                        </div>
                      </div>
                    </div>
                  )}

                  {selectedAudit.type === "media" && (
                    <div className="space-y-3">
                      <h4 className="font-bold text-slate-700">成片参数信息</h4>
                      <div className="space-y-2.5 bg-slate-50 p-3.5 rounded-lg border border-slate-100">
                        <div className="grid grid-cols-2 gap-3">
                          <div>
                            <span className="text-slate-400 block mb-0.5">视频长度:</span>
                            <span className="text-slate-700 font-semibold">{selectedAudit.details.duration}</span>
                          </div>
                          <div>
                            <span className="text-slate-400 block mb-0.5">分辨率:</span>
                            <span className="text-slate-700 font-semibold">{selectedAudit.details.resolution}</span>
                          </div>
                        </div>
                        <div>
                          <span className="text-slate-400 block mb-0.5">关联脚本:</span>
                          <span className="text-slate-700 font-semibold">{selectedAudit.details.associatedScript}</span>
                        </div>
                        <div className="border-t border-slate-200/50 pt-2.5 mt-2 flex items-center justify-between">
                          <span className="text-[10px] text-slate-400">成片下载通道已就绪</span>
                          <button
                            onClick={() => triggerToast(`已成功下载成品视频 ${selectedAudit.details.videoUrl}`)}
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
                {!showRejectForm ? (
                  <div className="flex gap-3">
                    <button
                      onClick={() => setShowRejectForm(true)}
                      className="flex-1 py-2 border border-red-200 text-red-600 hover:bg-red-50 text-xs font-semibold rounded-lg transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                    >
                      <XCircle className="w-4 h-4" />
                      <span>驳回申请</span>
                    </button>
                    <button
                      onClick={() => handleApprove(selectedAudit.id)}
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
