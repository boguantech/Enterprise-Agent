"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import useSWR from "swr";
import {
  FolderOpen,
  Video,
  FileCheck,
  Sparkles,
  Settings,
  LogOut,
  ChevronDown,
  Menu,
  X,
  Shield,
  FileText,
  Users,
  Package,
  Image as LucideImage,
  BarChart,
  Bot,
  LineChart,
  Send,
  CheckCircle2,
  ExternalLink,
  Loader2,
  MessageCircle,
} from "lucide-react";
import { useGeneralStore, type Workspace } from "@/lib/store";
import { authApi, type MeResponse } from "@/lib/api/auth";
import { canOpenArea, guardedAreaForPath } from "@/lib/route-access";
import { RouteAccessRefusal } from "@/components/route-access-refusal";
import { feedbackApi } from "@/lib/api/feedback";
import { getApiErrorMessage } from "@/lib/api/http";
import { workspacesApi } from "@/lib/api/workspaces";

interface SidebarSubItem {
  name: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
}

interface SidebarItem {
  name: string;
  href?: string;
  icon?: React.ComponentType<{ className?: string }>;
  isAccordion?: boolean;
  groupKey?: "knowledge" | "studio";
  defaultHref?: string;
  subItems?: SidebarSubItem[];
  isDividerLabel?: boolean;
}

interface SidebarGroup {
  label: string;
  items: SidebarItem[];
}

const feedbackTypeOptions = [
  "使用问题",
  "内容建议",
  "数据异常",
  "其他反馈",
];

function toFeedbackMessage(error: unknown, fallback = "提交暂未完成，请稍后重试。") {
  const message = getApiErrorMessage(error, fallback);
  if (/not configured|503/i.test(message)) return "当前反馈入口暂未启用，请通过备用通道联系团队。";
  if (/Failed to deliver/i.test(message)) return "反馈暂未送达，请稍后重试或使用备用通道。";
  return message;
}

function FeedbackDialog({
  open,
  onClose,
  pageUrl,
  userEmail,
}: {
  open: boolean;
  onClose: () => void;
  pageUrl: string;
  userEmail: string;
}) {
  const { data: status, error, isLoading, mutate } = useSWR(open ? "feedback-status" : null, feedbackApi.status);
  const [feedbackType, setFeedbackType] = useState(feedbackTypeOptions[0]);
  const [message, setMessage] = useState("");
  const [email, setEmail] = useState("");
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => {
      setNotice(null);
      setFormError(null);
      setEmail((current) => current || userEmail);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [open, userEmail]);

  if (!open) return null;

  const enabled = Boolean(status?.enabled);
  const fallbackUrl = status?.fallback_url?.trim();

  const submitFeedback = async () => {
    if (!message.trim()) {
      setFormError("请先写下要反馈的内容。");
      return;
    }
    setSending(true);
    setNotice(null);
    setFormError(null);
    try {
      await feedbackApi.submit({
        message: `【${feedbackType}】\n${message.trim()}`,
        email: email.trim() || null,
        page_url: pageUrl,
        user_agent: typeof navigator === "undefined" ? null : navigator.userAgent,
      });
      setNotice("反馈已发送，感谢你的帮助。");
      setMessage("");
    } catch (err) {
      setFormError(toFeedbackMessage(err));
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/35 px-4 py-6">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-md">
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold tracking-tight text-slate-900">意见反馈</h2>
            <p className="mt-1 text-sm leading-6 text-slate-500">告诉我们哪里不好用，团队会尽快处理。</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600"
            aria-label="关闭反馈"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 px-5 py-4">
          {isLoading && (
            <div className="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              正在读取反馈入口状态...
            </div>
          )}
          {error && (
            <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">
              {toFeedbackMessage(error, "反馈入口暂时不可用。")}
            </div>
          )}
          {!isLoading && !error && !enabled && (
            <div className="rounded-lg border border-amber-100 bg-amber-50 px-3 py-2 text-sm leading-6 text-amber-700">
              当前反馈入口暂未启用。{fallbackUrl ? "你可以打开备用通道继续联系团队。" : "请稍后再试。"}
            </div>
          )}
          {notice && (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
              <CheckCircle2 className="h-4 w-4" />
              {notice}
            </div>
          )}
          {formError && (
            <div className="rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-600">
              {formError}
            </div>
          )}

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-slate-700">反馈类型</span>
            <select
              value={feedbackType}
              onChange={(event) => setFeedbackType(event.target.value)}
              disabled={!enabled}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500 disabled:bg-slate-50 disabled:text-slate-400"
            >
              {feedbackTypeOptions.map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-slate-700">反馈内容</span>
            <textarea
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              disabled={!enabled}
              rows={5}
              maxLength={4000}
              className="w-full resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm leading-6 outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500 disabled:bg-slate-50 disabled:text-slate-400"
              placeholder="请描述你遇到的问题或希望改进的地方"
            />
          </label>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-slate-700">联系方式</span>
            <input
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              disabled={!enabled}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500 disabled:bg-slate-50 disabled:text-slate-400"
              placeholder="便于我们跟进，可留空"
            />
          </label>
        </div>

        <div className="flex flex-col gap-2 border-t border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-end">
          {fallbackUrl && !enabled && (
            <a
              href={fallbackUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 transition-all duration-200 hover:bg-slate-50"
            >
              <ExternalLink className="h-4 w-4" />
              打开备用通道
            </a>
          )}
          <button
            type="button"
            onClick={() => mutate()}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 transition-all duration-200 hover:bg-slate-50"
          >
            刷新状态
          </button>
          <button
            type="button"
            onClick={submitFeedback}
            disabled={!enabled || sending || !message.trim()}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-all duration-200 hover:bg-blue-700 disabled:opacity-40"
          >
            {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <MessageCircle className="h-4 w-4" />}
            发送反馈
          </button>
        </div>
      </div>
    </div>
  );
}

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [mounted, setMounted] = useState(false);
  const [showWorkspaceMenu, setShowWorkspaceMenu] = useState(false);
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [showFeedback, setShowFeedback] = useState(false);
  const [userEmail, setUserEmail] = useState("user@example.com");
  const [isAdmin, setIsAdmin] = useState(false);
  const [isGlobalAdmin, setIsGlobalAdmin] = useState(false);
  const [contentEnabled, setContentEnabled] = useState(false);
  const [damBindingEnabled, setDamBindingEnabled] = useState(false);
  const [contentRole, setContentRole] = useState<"super_admin" | "workspace_admin" | "content_user" | "none" | null>(null);
  const [routeIdentity, setRouteIdentity] = useState<Pick<
    MeResponse,
    "content_access_enabled" | "content_role" | "is_global_admin" | "dam_binding_enabled"
  > | null>(null);

  // 折叠组各自独立展开：点开一组不会收起另一组
  const [openGroups, setOpenGroups] = useState<Array<"knowledge" | "studio">>([]);

  const {
    workspaces,
    currentWorkspace,
    sidebarOpen,
    setSidebarOpen,
    setWorkspaces,
    setCurrentWorkspace,
    toggleSidebar,
  } = useGeneralStore();
  const canSwitchWorkspace = isGlobalAdmin && workspaces.length > 1;
  const workspaceName = currentWorkspace?.name || "当前企业";
  const workspaceRole = currentWorkspace?.role || (contentRole === "super_admin" ? "平台超级管理员" : contentRole === "workspace_admin" ? "Workspace 管理员" : "Content 用户");

  const toggleWorkspaceMenu = () => {
    if (!canSwitchWorkspace) return;
    setShowWorkspaceMenu((open) => !open);
  };

  const selectWorkspace = (workspace: Workspace) => {
    if (!canSwitchWorkspace) return;
    setShowWorkspaceMenu(false);
    setCurrentWorkspace(workspace);
  };

  useEffect(() => {
    let ignore = false;
    authApi
      .me()
      .then(async (me) => {
        if (ignore) return;
        if (me.email) {
          setUserEmail(me.email);
          localStorage.setItem("user_email", me.email);
        }
        setContentEnabled(me.content_access_enabled === true);
        setDamBindingEnabled(me.dam_binding_enabled === true);
        setContentRole(me.content_role);
        setIsAdmin(me.content_role === "super_admin" || me.content_role === "workspace_admin");
        setIsGlobalAdmin(me.is_global_admin);
        setRouteIdentity({
          content_access_enabled: me.content_access_enabled,
          content_role: me.content_role,
          is_global_admin: me.is_global_admin,
          dam_binding_enabled: me.dam_binding_enabled,
        });
        if (me.is_global_admin) {
          // The workspace list is a convenience, not the session: a refused or
          // failing read must degrade the switcher instead of reaching the
          // catch below, which would send a signed-in operator back to /login.
          // Only 401 means "sign in again", and `lib/request/core.ts` already
          // handles that status.
          let page: Awaited<ReturnType<typeof workspacesApi.list>> | null = null;
          try {
            page = await workspacesApi.list({ page: 1, page_size: 100 });
          } catch {
            page = null;
          }
          if (ignore) return;
          const nextWorkspaces: Workspace[] = (page?.items ?? []).map((workspace) => ({
            id: workspace.id,
            name: workspace.name,
            role: "全局管理员",
          }));
          setWorkspaces(nextWorkspaces);
          const storedWorkspaceId = localStorage.getItem("current_workspace_id");
          setCurrentWorkspace(
            nextWorkspaces.find((workspace) => workspace.id === storedWorkspaceId) ??
              nextWorkspaces.find((workspace) => workspace.id === me.workspace_id) ??
              nextWorkspaces[0] ??
              (me.workspace_id
                ? { id: me.workspace_id, name: "当前企业", role: "全局管理员" }
                : null)
          );
        } else if (me.workspace_id) {
          const workspace: Workspace = {
            id: me.workspace_id,
            name: "当前企业",
            role: me.content_role === "workspace_admin" ? "Workspace 管理员" : "Content 用户",
          };
          setWorkspaces([workspace]);
          setCurrentWorkspace(workspace);
        } else {
          setWorkspaces([]);
          setCurrentWorkspace(null);
        }
      })
      .catch(() => {
        if (!ignore) router.replace("/login");
      })
      .finally(() => {
        if (!ignore) setMounted(true);
      });
    return () => {
      ignore = true;
    };
  }, [router, setCurrentWorkspace, setWorkspaces]);

  useEffect(() => {
    const media = window.matchMedia("(max-width: 767px)");
    const syncMobileSidebar = () => {
      if (media.matches) setSidebarOpen(false);
    };
    syncMobileSidebar();
    media.addEventListener("change", syncMobileSidebar);
    return () => media.removeEventListener("change", syncMobileSidebar);
  }, [setSidebarOpen]);

  const closeSidebarOnMobile = () => {
    if (window.innerWidth < 768) setSidebarOpen(false);
  };

  // 监听当前路由，自动将匹配激活页面的父折叠组展开
  useEffect(() => {
    let nextGroup: "knowledge" | "studio" | null = null;
    if (
      pathname.startsWith("/content/offers") ||
      pathname.startsWith("/content/brands") ||
      pathname.startsWith("/content/knowledge") ||
      pathname.startsWith("/content/kols") ||
      pathname.startsWith("/content/reports") ||
      pathname.startsWith("/content/strategy-simulations")
    ) {
      nextGroup = "knowledge";
    } else if (
      pathname.startsWith("/content/studio") ||
      pathname.startsWith("/content/image") ||
      pathname.startsWith("/content/assistant") ||
      pathname.startsWith("/content/publish") ||
      pathname === "/content"
    ) {
      nextGroup = "studio";
    }
    queueMicrotask(() =>
      setOpenGroups((current) =>
        nextGroup && !current.includes(nextGroup) ? [...current, nextGroup] : current
      )
    );
  }, [pathname]);

  const handleGroupClick = (groupKey: "knowledge" | "studio", defaultHref: string) => {
    // 1. 如果侧边栏是收缩窄版，点击时先将其展开为宽版
    if (!sidebarOpen) {
      toggleSidebar();
      setOpenGroups((current) => (current.includes(groupKey) ? current : [...current, groupKey]));
      router.push(defaultHref);
      return;
    }

    // 2. 已展开则收起；未展开则追加，另一组保持原状
    if (openGroups.includes(groupKey)) {
      setOpenGroups((current) => current.filter((key) => key !== groupKey));
    } else {
      setOpenGroups((current) => [...current, groupKey]);
      router.push(defaultHref);
    }
  };

  const isGroupActive = (groupKey: "knowledge" | "studio") => {
    if (groupKey === "knowledge") {
      return (
        pathname.startsWith("/content/offers") ||
        pathname.startsWith("/content/brands") ||
        pathname.startsWith("/content/knowledge") ||
        pathname.startsWith("/content/kols") ||
        pathname.startsWith("/content/reports") ||
        pathname.startsWith("/content/strategy-simulations")
      );
    }
    if (groupKey === "studio") {
      return (
        pathname.startsWith("/content/studio") ||
        pathname.startsWith("/content/image") ||
        pathname.startsWith("/content/assistant") ||
        pathname.startsWith("/content/publish") ||
        pathname === "/content"
      );
    }
    return false;
  };

  const handleLogout = async () => {
    try {
      await authApi.signout();
    } catch { /* ignore client-side logout errors */ }
    localStorage.removeItem("dam_token");
    localStorage.removeItem("content_token");
    localStorage.removeItem("user_email");
    router.push("/login");
  };

  if (!mounted) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <div className="text-sm text-slate-400">Loading...</div>
      </div>
    );
  }

  const contentGroup: SidebarGroup = {
    label: "内容生产域",
    items: [
      {
        name: "企业资产",
        isAccordion: true,
        groupKey: "knowledge",
        defaultHref: "/content/offers",
        icon: Package,
        subItems: [
          { name: "品牌与产品", href: "/content/offers", icon: Package },
          { name: "知识库", href: "/content/knowledge", icon: Sparkles },
          { name: "达人合作", href: "/content/kols", icon: Users },
          { name: "成效分析", href: "/content/reports", icon: BarChart },
          { name: "策略仿真", href: "/content/strategy-simulations", icon: LineChart },
        ],
      },
      {
        name: "创作工具",
        isAccordion: true,
        groupKey: "studio",
        defaultHref: "/content/studio",
        icon: Sparkles,
        subItems: [
          { name: "创作台", href: "/content/studio", icon: Sparkles },
          { name: "图片创作", href: "/content/image", icon: LucideImage },
          { name: "AI助手", href: "/content/assistant", icon: Bot },
          { name: "审核中心", href: "/content", icon: FileCheck },
          { name: "发布中心", href: "/content/publish", icon: Send },
        ],
      },
    ],
  };

  const menuGroups: SidebarGroup[] = [
    ...(damBindingEnabled ? [{
      label: "素材资产域",
      items: [
        { name: "素材中台", href: "/dam", icon: FolderOpen },
        { name: "分镜脚本", href: "/dam/scripts", icon: FileText },
        { name: "成品视频", href: "/dam/videos", icon: Video },
        { name: "质量管理", href: "/dam/audits", icon: FileCheck },
      ],
    }] : []),
    ...(contentEnabled ? [contentGroup] : []),
    ...(isAdmin ? [{
      label: "系统管理",
      items: [
        { name: "用户管理", href: "/admin/users", icon: Users },
      ],
    }] : []),
  ];

  return (
    <div className="min-h-screen flex overflow-x-hidden bg-slate-50 text-slate-900 font-sans">
      {/* Sidebar - Desktop */}
      <aside
        className={`fixed top-0 bottom-0 left-0 z-40 bg-white border-r border-slate-200 transition-all duration-300 flex flex-col ${
          sidebarOpen ? "w-64" : "w-64 -translate-x-full md:w-20 md:translate-x-0"
        }`}
      >
        {/* Sidebar Header */}
        <div className="h-16 flex items-center justify-between px-4 border-b border-slate-100">
          <div className="flex items-center gap-2 overflow-hidden">
            <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white shrink-0">
              <Shield className="w-4 h-4" />
            </div>
            {sidebarOpen && (
              <span className="font-bold text-sm text-slate-800 tracking-tight whitespace-nowrap">
                统一内容中台
              </span>
            )}
          </div>
          <button
            onClick={toggleSidebar}
            className="p-1 hover:bg-slate-100 rounded-lg text-slate-400 hover:text-slate-600 transition-colors md:hidden"
            aria-label="Close sidebar"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Workspace Switcher */}
        {sidebarOpen ? (
          <div className="px-4 py-3 relative border-b border-slate-50">
            <button
              onClick={toggleWorkspaceMenu}
              disabled={!canSwitchWorkspace}
              className="w-full flex items-center justify-between p-2 rounded-lg bg-slate-50 border border-slate-200 hover:bg-slate-100 transition-all text-left disabled:cursor-default disabled:hover:bg-slate-50"
              aria-label={canSwitchWorkspace ? "切换工作空间" : "当前企业"}
            >
              <div className="overflow-hidden">
                <div className="text-xs text-slate-400 font-medium leading-none">
                  {canSwitchWorkspace ? "工作空间" : "所属企业"}
                </div>
                <div className="text-sm font-semibold text-slate-800 truncate mt-1" title={workspaceName}>
                  {workspaceName}
                </div>
              </div>
              {canSwitchWorkspace ? <ChevronDown className="w-4 h-4 text-slate-400 shrink-0 ml-2" /> : null}
            </button>

            {canSwitchWorkspace && showWorkspaceMenu && (
              <div className="absolute left-4 right-4 mt-1 max-h-[min(calc(100vh-128px),384px)] overflow-y-auto overscroll-contain bg-white border border-slate-200 shadow-lg rounded-lg py-1.5 z-50">
                {workspaces.map((ws) => (
                  <button
                    key={ws.id}
                    data-workspace-id={ws.id}
                    onClick={() => selectWorkspace(ws)}
                    className={`w-full text-left px-3 py-2 text-sm hover:bg-slate-50 transition-colors flex items-center justify-between ${
                      currentWorkspace?.id === ws.id
                        ? "text-blue-600 font-semibold"
                        : "text-slate-700"
                    }`}
                  >
                    <span>{ws.name}</span>
                    <span className="text-[10px] bg-slate-100 text-slate-500 px-1.5 py-0.5 rounded">
                      {ws.role}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <div className="h-14 flex items-center justify-center border-b border-slate-50">
            <div className="w-8 h-8 rounded-full bg-slate-100 border border-slate-200 flex items-center justify-center text-xs font-bold text-slate-600 select-none">
              {workspaceName.charAt(0)}
            </div>
          </div>
        )}

        {/* Sidebar Nav */}
        <div className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
          {menuGroups.map((group, idx) => (
            <div key={idx} className="space-y-1.5">
              {sidebarOpen && (
                <div className="px-3 text-[10px] font-bold text-slate-400 uppercase tracking-wider select-none">
                  {group.label}
                </div>
              )}
              <nav className="space-y-1">
                {group.items.map((item) => {
                  // 1. 分隔标题项
                  if (item.isDividerLabel) {
                    return sidebarOpen ? (
                      <div
                        key={item.name}
                        className="px-3 pt-3 pb-1 text-[10px] font-bold text-slate-400 uppercase tracking-wider select-none"
                      >
                        {item.name}
                      </div>
                    ) : null;
                  }

                  // 2. 手风琴折叠项
                  if (item.isAccordion) {
                    const isExpanded = item.groupKey ? openGroups.includes(item.groupKey) : false;
                    const isParentActive = item.groupKey ? isGroupActive(item.groupKey) : false;
                    const ParentIcon = item.icon;

                    return (
                      <div key={item.name} className="space-y-1">
                        <button
                          onClick={() => {
                            if (item.groupKey && item.defaultHref) {
                              handleGroupClick(item.groupKey, item.defaultHref);
                            }
                          }}
                          className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-all cursor-pointer ${
                            isParentActive
                              ? "bg-blue-50 text-blue-700 font-medium"
                              : "text-slate-500 hover:text-slate-900 hover:bg-slate-100/50"
                          }`}
                        >
                          {ParentIcon && <ParentIcon className="w-[18px] h-[18px] shrink-0" />}
                          {sidebarOpen && (
                            <>
                              <span>{item.name}</span>
                              <ChevronDown
                                className={`w-4 h-4 ml-auto text-slate-400 transition-transform duration-300 shrink-0 ${
                                  isExpanded ? "rotate-180" : ""
                                }`}
                              />
                            </>
                          )}
                        </button>

                        {/* CSS Grid 高度平滑拉伸动画容器 */}
                        <div
                          className={`grid transition-all duration-300 ease-in-out ${
                            sidebarOpen && isExpanded
                              ? "grid-rows-[1fr] opacity-100 mt-1"
                              : "grid-rows-[0fr] opacity-0 pointer-events-none"
                          }`}
                        >
                          <div className="overflow-hidden pl-4 space-y-1 border-l border-slate-100 ml-5">
                            {item.subItems?.map((subItem) => {
                              const isSubActive =
                                subItem.href === "/content"
                                  ? pathname === "/content" || pathname.startsWith("/content/creations")
                                  : pathname === subItem.href ||
                                    pathname.startsWith(subItem.href + "/") ||
                                    // 品牌规范（/content/brands/*）属于「品牌与产品」的配置页，保持该子项高亮
                                    (subItem.href === "/content/offers" && pathname.startsWith("/content/brands"));
                              const SubIcon = subItem.icon;
                              return (
                                <Link
                                  key={subItem.name}
                                  href={subItem.href}
                                  onClick={closeSidebarOnMobile}
                                  className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-all ${
                                    isSubActive
                                      ? "bg-blue-600 text-white font-medium shadow-sm shadow-blue-100"
                                      : "text-slate-500 hover:text-slate-900 hover:bg-slate-100/50"
                                  }`}
                                >
                                  <SubIcon className="w-4 h-4 shrink-0" />
                                  <span>{subItem.name}</span>
                                </Link>
                              );
                            })}
                          </div>
                        </div>
                      </div>
                    );
                  }

                  // 3. 普通平铺单项
                  const isActive =
                    item.href === "/content"
                      ? pathname === "/content"
                      : item.href === "/dam"
                      ? pathname === "/dam"
                      : item.href
                      ? pathname === item.href || pathname.startsWith(item.href + "/")
                      : false;
                  const Icon = item.icon;

                  return (
                    <Link
                      key={item.name}
                      href={item.href || "#"}
                      onClick={closeSidebarOnMobile}
                      className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-all ${
                        isActive
                          ? "bg-blue-50 text-blue-700 font-medium"
                          : "text-slate-500 hover:text-slate-900 hover:bg-slate-100/50"
                      }`}
                    >
                      {Icon && <Icon className="w-[18px] h-[18px] shrink-0" />}
                      {sidebarOpen && <span>{item.name}</span>}
                    </Link>
                  );
                })}
              </nav>
            </div>
          ))}
        </div>

        {/* Sidebar Footer */}
        <div className="p-3 border-t border-slate-100">
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm text-red-500 hover:bg-red-50 transition-all cursor-pointer"
          >
            <LogOut className="w-[18px] h-[18px]" />
            {sidebarOpen && <span>退出系统</span>}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div
        className={`min-w-0 flex-1 flex flex-col overflow-x-hidden transition-all duration-300 ${
          sidebarOpen ? "pl-0 md:pl-64" : "pl-0 md:pl-20"
        }`}
      >
        {/* Top Navbar */}
        <header className="h-16 bg-white border-b border-slate-200 flex items-center justify-between px-6 sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              onClick={toggleSidebar}
              className="p-1.5 hover:bg-slate-100 rounded-lg text-slate-400 hover:text-slate-600 transition-colors"
              aria-label="Toggle sidebar"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="text-xs text-slate-400 font-medium select-none hidden sm:flex items-center gap-1.5">
              {(() => {
                const getBreadcrumbs = () => {
                  if (pathname === "/settings") {
                    return [
                      { name: "系统设置", href: "/settings" }
                    ];
                  }
                  if (pathname.startsWith("/admin/users")) {
                    return [
                      { name: "系统管理", href: "#" },
                      { name: "用户管理", href: "/admin/users" }
                    ];
                  }
                  if (pathname.startsWith("/dam")) {
                    const items = [{ name: "素材中台", href: "/dam" }];
                    if (pathname.includes("/scripts")) {
                      items.push({ name: "分镜脚本", href: "/dam/scripts" });
                    } else if (pathname.includes("/videos")) {
                      items.push({ name: "成品视频", href: "/dam/videos" });
                    } else if (pathname.includes("/audits")) {
                      items.push({ name: "质量管理", href: "/dam/audits" });
                    }
                    return items;
                  }
                  if (pathname.startsWith("/content")) {
                    if (pathname === "/content") {
                      return [
                        { name: "创作工具", href: "/content/studio" },
                        { name: "审核中心", href: "/content" },
                      ];
                    }
                    if (pathname.startsWith("/content/offers")) {
                      const items = [
                        { name: "品牌与产品", href: "/content/offers" },
                      ];
                      // /content/offers/[id] or deeper
                      const parts = pathname.split("/").filter(Boolean);
                      if (parts.length >= 3) {
                        items.push({ name: "商品详情", href: pathname });
                      }
                      return items;
                    }
                    if (pathname.includes("/studio")) {
                      return [{ name: "创作台", href: "/content/studio" }];
                    }
                    if (pathname.includes("/article")) {
                      return [
                        { name: "创作工具", href: "/content/studio" },
                        { name: "图文创作", href: "/content/studio?step=2" },
                      ];
                    }
                    if (pathname.includes("/script")) {
                      return [
                        { name: "创作工具", href: "/content/studio" },
                        { name: "脚本创作", href: "/content/studio?step=3" },
                      ];
                    }
                    if (pathname.includes("/topic")) {
                      return [
                        { name: "创作工具", href: "/content/studio" },
                        { name: "选题策略", href: "/content/studio?step=1" },
                      ];
                    }
                    if (pathname.includes("/image")) {
                      return [
                        { name: "创作工具", href: "/content/studio" },
                        { name: "图片创作", href: "/content/image" },
                      ];
                    }
                    if (pathname.includes("/brands")) {
                      return [
                        { name: "品牌与产品", href: "/content/offers" },
                        { name: "品牌规范", href: pathname },
                      ];
                    }
                    if (pathname.includes("/knowledge")) {
                      return [
                        { name: "企业资产", href: "/content/offers" },
                        { name: "知识库", href: "/content/knowledge" },
                      ];
                    }
                    if (pathname.includes("/assistant")) {
                      return [{ name: "AI助手", href: "/content/assistant" }];
                    }
                    if (pathname.includes("/reports")) {
                      return [{ name: "成效分析", href: "/content/reports" }];
                    }
                    if (pathname.includes("/strategy-simulations")) {
                      return [{ name: "策略仿真", href: "/content/strategy-simulations" }];
                    }
                    if (pathname.includes("/publish")) {
                      return [
                        { name: "创作工具", href: "/content/studio" },
                        { name: "发布中心", href: "/content/publish" },
                      ];
                    }
                    if (pathname.includes("/kols")) {
                      return [{ name: "达人合作", href: "/content/kols" }];
                    }
                    return [{ name: "审核中心", href: "/content" }];
                  }
                  return [];
                };

                const crumbs = getBreadcrumbs();
                return crumbs.map((crumb, i) => (
                  <span key={crumb.href} className="flex items-center gap-1.5">
                    {i > 0 && <span className="text-slate-300">/</span>}
                    {i === crumbs.length - 1 ? (
                      <span className="text-slate-700 font-semibold">{crumb.name}</span>
                    ) : (
                      <Link href={crumb.href} className="hover:text-blue-600 transition-colors">
                        {crumb.name}
                      </Link>
                    )}
                  </span>
                ));
              })()}
            </div>
          </div>

          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={() => setShowFeedback(true)}
              className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600"
              aria-label="意见反馈"
              title="意见反馈"
            >
              <MessageCircle className="w-5 h-5" />
            </button>

            {/* Profile Dropdown */}
            <div className="relative">
              <button
                onClick={() => setShowUserMenu(!showUserMenu)}
                className="flex items-center gap-2 hover:bg-slate-50 p-1.5 rounded-lg transition-colors text-left"
              >
                <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 font-bold select-none text-xs">
                  {userEmail.charAt(0).toUpperCase()}
                </div>
                <div className="hidden md:block select-none">
                  <div className="text-xs font-semibold text-slate-800 leading-none">
                    {userEmail.split("@")[0]}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">{workspaceRole}</div>
                </div>
                <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
              </button>

              {showUserMenu && (
                <div className="absolute right-0 mt-1.5 bg-white border border-slate-200 shadow-lg rounded-lg py-1 w-48 z-50">
                  <div className="px-3 py-2 border-b border-slate-50 text-xs text-slate-400 break-all select-none">
                    {userEmail}
                  </div>
                  {isGlobalAdmin && (
                    <Link
                      href="/settings"
                      onClick={() => setShowUserMenu(false)}
                      className="w-full text-left px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 flex items-center gap-2"
                    >
                      <Settings className="w-4 h-4" />
                      <span>设置</span>
                    </Link>
                  )}
                  <button
                    onClick={handleLogout}
                    className="w-full text-left px-3 py-2 text-sm text-red-500 hover:bg-red-50 flex items-center gap-2 cursor-pointer border-t border-slate-50"
                  >
                    <LogOut className="w-4 h-4" />
                    <span>退出登录</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Content Body */}
        <main className="min-w-0 flex-1 w-full max-w-7xl overflow-x-hidden p-4 md:p-8 mx-auto">
          {(() => {
            // One check for every guarded URL, before the page mounts. Menu
            // hiding is not the boundary; a direct URL must not render the shell.
            const area = guardedAreaForPath(pathname);
            if (area && routeIdentity && !canOpenArea(area, routeIdentity)) {
              return <RouteAccessRefusal area={area} me={routeIdentity} />;
            }
            return children;
          })()}
        </main>
      </div>
      <FeedbackDialog
        open={showFeedback}
        onClose={() => setShowFeedback(false)}
        pageUrl={typeof window === "undefined" ? "" : window.location.href}
        userEmail={userEmail}
      />
    </div>
  );
}



