"use client";

import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import useSWR from "swr";
import { Archive, ArrowLeft, Bot, Check, ChevronLeft, ChevronRight, Edit3, MessageSquarePlus, RefreshCw, Send, Square, Trash2, X } from "lucide-react";
import {
  assistantApi,
  type AssistantMemoryResponse,
  type AssistantMemoryStatus,
  type AssistantMessageResponse,
  type AssistantPendingAction,
  type AssistantThreadResponse,
} from "@/lib/api/assistant";
import { authApi } from "@/lib/api/auth";
import { offersApi } from "@/lib/api/offers";
import { useGeneralStore } from "@/lib/store";
import { getApiErrorMessage, toUserFacingErrorMessage } from "@/lib/api/http";
import { MarkdownMessage } from "@/components/markdown-message";
import { appendThinkingText, StreamThinkingPanel } from "../_components/stream-thinking-panel";

type MemoryFilter = AssistantMemoryStatus | "all";
type RailPanel = "threads" | "thread-actions" | "memories";
type LocalMessage = Pick<AssistantMessageResponse, "id" | "role" | "content" | "created_at" | "metadata_json"> & {
  thinking?: string;
  tools?: string[];
  isAnswerDone?: boolean;
  thinkingOpen?: boolean;
};

function pendingActions(message: LocalMessage): AssistantPendingAction[] {
  const raw = message.metadata_json?.pending_actions;
  return Array.isArray(raw) ? raw.filter(isObject) as unknown as AssistantPendingAction[] : [];
}

const MEMORY_STATUS_LABEL: Record<string, string> = {
  candidate: "候选记忆",
  accepted: "已接受",
  rejected: "已拒绝",
};

const INTERNAL_ASSISTANT_MESSAGE_PATTERNS = [
  /no confirmed assistant memories/i,
  /no relevant knowledge items found/i,
];

function nowIso() {
  return new Date().toISOString();
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isVisibleAssistantMessage(item: LocalMessage) {
  // MCP result payloads are persisted for server-side audit/context only.
  // The live browser receives lifecycle labels and must never render the
  // complete tool payload after refresh.
  if (item.role === "tool") return false;
  if (item.role === "user") return true;
  const content = item.content.trim();
  if (!content) return true;
  return !INTERNAL_ASSISTANT_MESSAGE_PATTERNS.some((pattern) => pattern.test(content));
}

export default function AssistantPage() {
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null);
  const [selectedRoleId, setSelectedRoleId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [optimizingPrompt, setOptimizingPrompt] = useState(false);
  const [sending, setSending] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [streamNotice, setStreamNotice] = useState<string | null>(null);
  const [localMessages, setLocalMessages] = useState<LocalMessage[]>([]);
  const [memoryFilter, setMemoryFilter] = useState<MemoryFilter>("candidate");
  const [sessionRailOpen, setSessionRailOpen] = useState(true);
  const [railPanel, setRailPanel] = useState<RailPanel>("threads");
  const streamControllerRef = useRef<AbortController | null>(null);
  const streamGenerationRef = useRef(0);
  const streamLocalIdsRef = useRef<Set<string> | null>(null);
  const actionBusyRef = useRef<Set<string>>(new Set());

  const { data: me } = useSWR("auth-me", authApi.me);
  // Follow the Workspace selected in the sidebar switcher. Falling back to the
  // identity's own Workspace keeps first paint working before the store hydrates.
  const storeWorkspaceId = useGeneralStore((state) => state.currentWorkspace?.id ?? null);
  const workspaceId = storeWorkspaceId ?? me?.workspace_id ?? null;
  const [focusOfferId, setFocusOfferId] = useState<string>("");
  const { data: offersPage } = useSWR(workspaceId ? ["assistant-offers", workspaceId] : null, () => offersApi.list({ workspace_id: workspaceId, page: 1, page_size: 100 }));
  const offers = offersPage?.items ?? [];

  const { data: roles = [], error: rolesError } = useSWR("assistant-roles", assistantApi.listRoles);
  const {
    data: threads = [],
    error: threadsError,
    isLoading: threadsLoading,
    mutate: mutateThreads,
  } = useSWR(["assistant-threads", workspaceId], () => assistantApi.listThreads({ workspace_id: workspaceId, status: "active" }));

  const activeThread = useMemo<AssistantThreadResponse | null>(
    () => threads.find((thread) => thread.id === selectedThreadId) ?? threads[0] ?? null,
    [selectedThreadId, threads]
  );
  const threadId = selectedThreadId ?? activeThread?.id ?? null;

  const {
    data: messages = [],
    error: messagesError,
    isLoading: messagesLoading,
    mutate: mutateMessages,
  } = useSWR(threadId ? ["assistant-messages", threadId] : null, () => assistantApi.listMessages(threadId as string));

  const {
    data: memories = [],
    error: memoriesError,
    isLoading: memoriesLoading,
    mutate: mutateMemories,
  } = useSWR(["assistant-memories", workspaceId, memoryFilter], () =>
    assistantApi.listMemories({ workspace_id: workspaceId, status: memoryFilter })
  );

  const selectedRole = roles.find((role) => role.id === (selectedRoleId ?? activeThread?.role_id)) ?? roles[0] ?? null;
  const visibleMessages: LocalMessage[] = (localMessages.length ? [...(messages as LocalMessage[]), ...localMessages] : (messages as LocalMessage[])).filter(isVisibleAssistantMessage);
  const loading = threadsLoading || messagesLoading;
  const pageError = rolesError || threadsError || messagesError;
  const assistantUnavailableReason = rolesError
    ? getApiErrorMessage(rolesError, "问答角色读取失败")
    : !workspaceId
      ? "当前账号未绑定企业，暂时无法创建问答会话"
      : roles.length === 0 || !selectedRole
        ? "问答角色未准备好，暂时无法创建会话或发送消息"
        : null;

  const stopActiveStream = useCallback((showNotice = true) => {
    if (!streamControllerRef.current) return;
    streamGenerationRef.current += 1;
    streamControllerRef.current.abort();
    streamControllerRef.current = null;
    const localIds = streamLocalIdsRef.current;
    streamLocalIdsRef.current = null;
    if (localIds) {
      setLocalMessages((current) => current.filter((item) => !localIds.has(item.id)));
    }
    setSending(false);
    setStreaming(false);
    setStreamError(null);
    setStreamNotice(showNotice ? "已停止生成，页面将只保留服务端已保存的消息。" : null);
    void Promise.all([mutateMessages(), mutateThreads(), mutateMemories()]);
  }, [mutateMemories, mutateMessages, mutateThreads]);

  useEffect(() => () => {
    streamGenerationRef.current += 1;
    streamControllerRef.current?.abort();
    streamControllerRef.current = null;
  }, []);

  const createThread = async () => {
    if (!workspaceId || assistantUnavailableReason) return null;
    const roleId = selectedRoleId ?? selectedRole?.id ?? null;
    const thread = await assistantApi.createThread({
      workspace_id: workspaceId,
      role_id: roleId,
      title: "新的问答会话",
    });
    setSelectedThreadId(thread.id);
    mutateThreads();
    return thread;
  };

  const archiveThread = async (thread: AssistantThreadResponse) => {
    if (thread.id === threadId) stopActiveStream(false);
    await assistantApi.updateThread(thread.id, { status: "archived" });
    if (thread.id === threadId) setSelectedThreadId(null);
    mutateThreads();
  };

  const deleteThread = async (thread: AssistantThreadResponse) => {
    if (!window.confirm(`确认删除对话「${thread.title}」？`)) return;
    if (thread.id === threadId) stopActiveStream(false);
    await assistantApi.deleteThread(thread.id);
    if (thread.id === threadId) setSelectedThreadId(null);
    mutateThreads();
  };

  const sendMessage = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const text = message.trim();
    if (!text || sending || assistantUnavailableReason) return;
    setStreamError(null);
    setStreamNotice(null);
    setMessage("");
    setSending(true);
    const controller = new AbortController();
    const generation = streamGenerationRef.current + 1;
    streamGenerationRef.current = generation;
    streamControllerRef.current?.abort();
    streamControllerRef.current = controller;
    const isCurrentGeneration = () => streamGenerationRef.current === generation;
    let localIds = new Set<string>();
    const removeLocalPair = () => {
      if (streamGenerationRef.current !== generation) return;
      streamLocalIdsRef.current = null;
      setLocalMessages((current) => current.filter((item) => !localIds.has(item.id)));
    };

    try {
      const thread = threadId ? activeThread : await createThread();
      if (!isCurrentGeneration() || controller.signal.aborted) return;
      const targetThreadId = threadId ?? thread?.id;
      if (!targetThreadId) throw new Error("缺少可用问答会话");

      setStreaming(true);

      const assistantLocalId = `stream-${Date.now()}`;
      const userLocalId = `user-${Date.now()}`;
      localIds = new Set([userLocalId, assistantLocalId]);
      streamLocalIdsRef.current = localIds;
      setLocalMessages((current) => [
        ...current,
        { id: userLocalId, role: "user", content: text, created_at: nowIso() },
        { id: assistantLocalId, role: "assistant", content: "", created_at: nowIso(), thinking: "", tools: [], isAnswerDone: false, thinkingOpen: true },
      ]);

      await assistantApi.streamMessage(
        targetThreadId,
        {
          message: text,
          workspace_id: workspaceId,
          role_id: selectedRole?.id ?? null,
          focus_offer_id: focusOfferId || null,
        },
        {
          signal: controller.signal,
          onEvent: ({ event: eventName, data }) => {
            if (streamGenerationRef.current !== generation) return;
            const updateAssistant = (updater: (item: LocalMessage) => LocalMessage) => {
              setLocalMessages((current) => {
                if (streamGenerationRef.current !== generation) return current;
                return current.map((item) => item.id === assistantLocalId ? updater(item) : item);
              });
            };
            if (eventName === "token") {
              const chunk = typeof data === "string" ? data : "";
              updateAssistant((item) => ({ ...item, content: item.content + chunk }));
            }
            if (eventName === "thinking" && typeof data === "string") {
              updateAssistant((item) => ({ ...item, thinking: appendThinkingText(item.thinking ?? "", data), thinkingOpen: !item.isAnswerDone }));
            }
            if (eventName === "thinking_done") {
              updateAssistant((item) => ({ ...item, thinkingOpen: false }));
            }
            if (eventName === "tool_end" && isObject(data)) {
              const label = typeof data.label === "string" ? data.label : typeof data.name === "string" ? data.name : "";
              if (label) updateAssistant((item) => ({ ...item, tools: [...(item.tools ?? []), label] }));
            }
            if (eventName === "action_required" && isObject(data)) {
              updateAssistant((item) => ({ ...item, metadata_json: { ...(item.metadata_json ?? {}), pending_actions: [...pendingActions(item), { ...data, status: "pending" }] } }));
            }
            if (eventName === "answer_done") {
              setSending(false);
              updateAssistant((item) => ({ ...item, isAnswerDone: true, thinking: "", thinkingOpen: false }));
              void Promise.all([mutateMessages(), mutateThreads()]).then(() => {
                if (isCurrentGeneration()) removeLocalPair();
              });
            }
            if (eventName === "memory_candidate") {
              void mutateMemories();
            }
            if (eventName === "error" && isObject(data)) {
              setStreamError(toUserFacingErrorMessage(data.message, "助手回复暂未完成，请稍后重试。"));
              setSending(false);
              updateAssistant((item) => ({ ...item, isAnswerDone: true, thinking: "", thinkingOpen: false }));
            }
          },
        }
      );

      if (!isCurrentGeneration()) return;
      await Promise.all([mutateMessages(), mutateThreads(), mutateMemories()]);
      removeLocalPair();
    } catch (error) {
      if (!isCurrentGeneration()) return;
      if (streamControllerRef.current === null) return;
      if (error instanceof DOMException && error.name === "AbortError") return;
      setStreamError(getApiErrorMessage(error, "发送消息失败"));
      setSending(false);
      removeLocalPair();
    } finally {
      if (!isCurrentGeneration()) return;
      if (controller.signal.aborted || streamControllerRef.current !== controller) return;
      streamControllerRef.current = null;
      streamLocalIdsRef.current = null;
      setStreaming(false);
      setSending(false);
    }
  };

  const acceptMemory = async (memory: AssistantMemoryResponse) => {
    await assistantApi.acceptMemory(memory.id, {});
    mutateMemories();
  };

  const rejectMemory = async (memory: AssistantMemoryResponse) => {
    await assistantApi.rejectMemory(memory.id);
    mutateMemories();
  };

  const updateMemory = async (memory: AssistantMemoryResponse) => {
    const content = window.prompt("编辑记忆内容", memory.content);
    if (content === null) return;
    await assistantApi.updateMemory(memory.id, { content });
    mutateMemories();
  };

  const deleteMemory = async (memory: AssistantMemoryResponse) => {
    if (!window.confirm("确认删除这条记忆？")) return;
    await assistantApi.deleteMemory(memory.id);
    mutateMemories();
  };

  const confirmAction = async (messageId: string, actionId: string) => {
    if (!threadId) return;
    const key = `${messageId}:${actionId}`;
    if (actionBusyRef.current.has(key)) return;
    actionBusyRef.current.add(key);
    try {
      await assistantApi.confirmAction(threadId, messageId, actionId);
      await mutateMessages();
    } finally {
      actionBusyRef.current.delete(key);
    }
  };

  const cancelAction = async (messageId: string, actionId: string) => {
    if (!threadId) return;
    const key = `${messageId}:${actionId}`;
    if (actionBusyRef.current.has(key)) return;
    actionBusyRef.current.add(key);
    try {
      await assistantApi.cancelAction(threadId, messageId, actionId);
      await mutateMessages();
    } finally {
      actionBusyRef.current.delete(key);
    }
  };

  return (
    <div className={`grid min-h-[calc(100vh-9rem)] gap-4 lg:gap-6 ${sessionRailOpen ? "lg:grid-cols-[300px_minmax(0,1fr)]" : "lg:grid-cols-[72px_minmax(0,1fr)]"}`}>
      <aside className="order-2 flex min-h-[320px] flex-col rounded-xl border border-slate-200 bg-white shadow-sm lg:order-1 lg:min-h-[640px]">
        <div className={`flex items-center border-b border-slate-100 p-3 ${sessionRailOpen ? "justify-between" : "justify-center"}`}>
          {sessionRailOpen ? (
            <>
              <div className="min-w-0">
                <h2 className="font-bold text-slate-900">
                  {railPanel === "threads" ? "会话列表" : railPanel === "thread-actions" ? "会话整理" : "记忆整理"}
                </h2>
                <p className="truncate text-xs text-slate-500">
                  {railPanel === "threads" ? "当前工作空间的问答记录" : railPanel === "thread-actions" ? "归档或删除当前会话" : "管理助手候选记忆"}
                </p>
              </div>
              <div className="flex items-center gap-1">
                {railPanel === "threads" ? (
                  <button onClick={createThread} disabled={Boolean(assistantUnavailableReason)} className="rounded-lg bg-blue-600 p-2 text-white hover:bg-blue-700 disabled:opacity-40" title={assistantUnavailableReason ?? "新建会话"}>
                    <MessageSquarePlus className="w-4 h-4" />
                  </button>
                ) : (
                  <button onClick={() => setRailPanel("threads")} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" title="返回会话列表">
                    <ArrowLeft className="w-4 h-4" />
                  </button>
                )}
                <button onClick={() => setSessionRailOpen(false)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" title="收起会话侧栏">
                  <ChevronLeft className="w-4 h-4" />
                </button>
              </div>
            </>
          ) : (
            <button onClick={() => setSessionRailOpen(true)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" title="展开会话侧栏">
              <ChevronRight className="w-4 h-4" />
            </button>
          )}
        </div>

        {sessionRailOpen ? (
          <>
            <div className="min-h-0 flex-1 overflow-y-auto p-2">
              {railPanel === "threads" ? (
                threadsLoading ? (
                  <div className="p-4 text-sm text-slate-500">正在加载会话...</div>
                ) : threadsError ? (
                  <div className="p-4 text-sm text-red-600">{getApiErrorMessage(threadsError)}</div>
                ) : !threads.length ? (
                  <div className="p-4 text-sm text-slate-500">暂无会话，发送第一条消息会自动创建。</div>
                ) : (
                  <div className="space-y-1">
                    {threads.map((thread) => (
                      <button
                        key={thread.id}
                        onClick={() => {
                          stopActiveStream(false);
                          setSelectedThreadId(thread.id);
                          setRailPanel("threads");
                        }}
                        className={`w-full rounded-lg p-3 text-left transition-colors ${thread.id === threadId ? "bg-blue-50 text-blue-800" : "hover:bg-slate-50"}`}
                      >
                        <div className="truncate text-sm font-semibold" title={thread.title}>{thread.title}</div>
                        <div className="mt-1 truncate text-xs text-slate-500" title={thread.last_message_preview || undefined}>{thread.last_message_preview || "暂无消息"}</div>
                      </button>
                    ))}
                  </div>
                )
              ) : null}

              {railPanel === "thread-actions" ? (
                <div className="space-y-3 p-2">
                  <button onClick={() => setRailPanel("threads")} className="inline-flex items-center gap-2 text-sm font-semibold text-blue-600 hover:text-blue-700">
                    <ArrowLeft className="w-4 h-4" />
                    返回会话列表
                  </button>
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                    <p className="text-sm font-semibold text-slate-800">{activeThread?.title ?? "未选择会话"}</p>
                    <p className="mt-1 text-xs text-slate-500">{activeThread?.last_message_preview || "选择一个会话后可进行整理。"}</p>
                  </div>
                  <div className="grid gap-2">
                    <button disabled={!activeThread} onClick={() => activeThread && archiveThread(activeThread)} className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-40">
                      <Archive className="w-4 h-4" />
                      归档当前会话
                    </button>
                    <button disabled={!activeThread} onClick={() => activeThread && deleteThread(activeThread)} className="flex items-center gap-2 rounded-lg border border-red-100 px-3 py-2 text-sm text-red-600 hover:bg-red-50 disabled:opacity-40">
                      <Trash2 className="w-4 h-4" />
                      删除当前会话
                    </button>
                    <button onClick={() => { mutateThreads(); mutateMessages(); mutateMemories(); }} className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50">
                      <RefreshCw className="w-4 h-4" />
                      刷新会话状态
                    </button>
                  </div>
                </div>
              ) : null}

              {railPanel === "memories" ? (
                <div className="space-y-3 p-2">
                  <button onClick={() => setRailPanel("threads")} className="inline-flex items-center gap-2 text-sm font-semibold text-blue-600 hover:text-blue-700">
                    <ArrowLeft className="w-4 h-4" />
                    返回会话列表
                  </button>
                  <select value={memoryFilter} onChange={(event) => setMemoryFilter(event.target.value as MemoryFilter)} className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500">
                    <option value="candidate">候选记忆</option>
                    <option value="accepted">已接受</option>
                    <option value="rejected">已拒绝</option>
                    <option value="all">全部</option>
                  </select>
                  {memoriesLoading ? (
                    <div className="p-4 text-sm text-slate-500">正在加载记忆...</div>
                  ) : memoriesError ? (
                    <div className="p-4 text-sm text-red-600">{getApiErrorMessage(memoriesError)}</div>
                  ) : !memories.length ? (
                    <div className="p-4 text-sm text-slate-500">暂无该状态的记忆。</div>
                  ) : (
                    <div>
                      {memories.map((memory) => (
                        <MemoryCard
                          key={memory.id}
                          memory={memory}
                          onAccept={() => acceptMemory(memory)}
                          onReject={() => rejectMemory(memory)}
                          onEdit={() => updateMemory(memory)}
                          onDelete={() => deleteMemory(memory)}
                        />
                      ))}
                    </div>
                  )}
                </div>
              ) : null}
            </div>

            <div className="grid grid-cols-2 gap-2 border-t border-slate-100 p-3">
              <button onClick={() => setRailPanel("thread-actions")} className={`rounded-lg border px-3 py-2 text-sm font-semibold transition-colors ${railPanel === "thread-actions" ? "border-blue-200 bg-blue-50 text-blue-700" : "border-slate-200 text-slate-600 hover:bg-slate-50"}`}>
                会话整理
              </button>
              <button onClick={() => setRailPanel("memories")} className={`rounded-lg border px-3 py-2 text-sm font-semibold transition-colors ${railPanel === "memories" ? "border-blue-200 bg-blue-50 text-blue-700" : "border-slate-200 text-slate-600 hover:bg-slate-50"}`}>
                记忆整理
              </button>
            </div>
          </>
        ) : (
          <div className="flex flex-1 flex-col items-center gap-2 p-3">
                  <button onClick={createThread} disabled={Boolean(assistantUnavailableReason) || streaming} className="rounded-lg bg-blue-600 p-2 text-white hover:bg-blue-700 disabled:opacity-40" title={assistantUnavailableReason ?? "新建会话"}>
              <MessageSquarePlus className="w-4 h-4" />
            </button>
            <button onClick={() => { setSessionRailOpen(true); setRailPanel("thread-actions"); }} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" title="会话整理">
              <Archive className="w-4 h-4" />
            </button>
            <button onClick={() => { setSessionRailOpen(true); setRailPanel("memories"); }} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" title="记忆整理">
              <Check className="w-4 h-4" />
            </button>
          </div>
        )}
      </aside>

      <main className="relative z-10 order-1 flex min-h-[560px] min-w-0 flex-col rounded-xl border border-slate-200 bg-white shadow-sm lg:order-2 lg:min-h-[640px]">
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-blue-50 p-2 text-blue-700">
              <Bot className="w-5 h-5" />
                </div>
                <div>
                  <h1 className="font-bold text-slate-900">智能问答</h1>
                  <p className="text-xs text-slate-500">{selectedRole ? `${selectedRole.name_zh} / ${selectedRole.description_zh}` : "读取问答角色中"}</p>
                </div>
              </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-1.5 text-xs text-slate-500">
              聚焦商品
              <select
                value={focusOfferId}
                onChange={(event) => setFocusOfferId(event.target.value)}
                disabled={streaming}
                aria-label="聚焦商品"
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 disabled:bg-slate-50 disabled:text-slate-400"
              >
                <option value="">整个工作空间</option>
                {offers.map((offer) => (
                  <option key={offer.id} value={offer.id}>{offer.name}</option>
                ))}
              </select>
            </label>
            <select value={selectedRole?.id ?? ""} onChange={(event) => setSelectedRoleId(event.target.value)} disabled={!roles.length || streaming} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500 disabled:bg-slate-50 disabled:text-slate-400">
              {roles.map((role) => (
                <option key={role.id} value={role.id}>{role.name_zh}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          {loading ? (
            <StateText text="正在加载问答消息..." />
          ) : pageError ? (
            <StateText tone="error" text={getApiErrorMessage(pageError)} />
          ) : !threadId ? (
            <StateText text="选择或新建一个会话后开始对话。" />
          ) : !visibleMessages.length ? (
            <StateText text="这个会话还没有消息，发送一条问题开始。" />
          ) : (
            <div className="space-y-4">
              {visibleMessages.map((item) => (
                <div key={item.id} className={`flex ${item.role === "user" ? "justify-end" : "justify-start"}`}>
                  <div className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-6 ${item.role === "user" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-800"}`}>
                    {item.role === "assistant" && item.tools?.length ? (
                      <div className="mb-2 flex flex-wrap gap-1">
                        {item.tools.slice(-3).map((tool) => (
                          <span key={tool} className="rounded-full bg-white/80 px-2 py-0.5 text-[11px] font-medium text-slate-500">
                            {tool}
                          </span>
                        ))}
                      </div>
                    ) : null}
                    {item.role === "assistant" ? (
                      <StreamThinkingPanel
                        text={item.thinking ?? ""}
                        open={Boolean(item.thinkingOpen && !item.isAnswerDone)}
                        onOpenChange={(open) =>
                          setLocalMessages((current) =>
                            current.map((candidate) => candidate.id === item.id ? { ...candidate, thinkingOpen: open } : candidate)
                          )
                        }
                        active={Boolean(item.thinkingOpen && !item.isAnswerDone)}
                        className="mb-2 bg-white/70"
                      />
                    ) : null}
                    {item.role === "assistant" ? (
                      <MarkdownMessage content={item.content || (streaming ? "正在生成..." : "")} />
                    ) : (
                      <div className="whitespace-pre-wrap">{item.content}</div>
                    )}
                    {item.role === "assistant" && pendingActions(item).length ? (
                      <div className="mt-3 space-y-2 border-t border-slate-200 pt-3">
                        {pendingActions(item).map((action) => (
                          <div key={action.id} className="rounded-lg border border-amber-200 bg-amber-50 p-2 text-xs text-amber-900">
                            <div className="font-semibold">{action.summary || `准备执行 ${action.tool_name}`}</div>
                            {action.status === "pending" ? (
                              <div className="mt-2 flex gap-2">
                                <button onClick={() => void confirmAction(item.id, action.id)} className="rounded bg-emerald-600 px-2 py-1 font-semibold text-white hover:bg-emerald-700">确认执行</button>
                                <button onClick={() => void cancelAction(item.id, action.id)} className="rounded border border-slate-300 bg-white px-2 py-1 font-semibold text-slate-700 hover:bg-slate-50">取消</button>
                              </div>
                            ) : <div className="mt-1 text-slate-600">状态：{action.status}{action.error ? `（${action.error}）` : ""}</div>}
                          </div>
                        ))}
                      </div>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {streamError && <div className="mx-4 mb-3 rounded-lg border border-red-100 bg-red-50 p-3 text-sm text-red-700">{streamError}</div>}
        {streamNotice && !streamError && <div className="mx-4 mb-3 rounded-lg border border-blue-100 bg-blue-50 p-3 text-sm text-blue-700">{streamNotice}</div>}
        {assistantUnavailableReason && !streamError && <div className="mx-4 mb-3 rounded-lg border border-amber-100 bg-amber-50 p-3 text-sm text-amber-700">{assistantUnavailableReason}</div>}
        <form onSubmit={sendMessage} className="relative z-20 border-t border-slate-100 bg-white p-4">
          <div className="mb-2">
            <button
              type="button"
              disabled={!message.trim() || optimizingPrompt}
              onClick={() => {
                setOptimizingPrompt(true);
                setStreamError("");
                void assistantApi.optimizePrompt(message).then((result) => setMessage(result.text)).catch((error) => {
                  setStreamError(getApiErrorMessage(error, "提示词优化失败。"));
                }).finally(() => setOptimizingPrompt(false));
              }}
              className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-600 disabled:opacity-40"
            >
              {optimizingPrompt ? "优化中" : "优化提示词"}
            </button>
          </div>
          <div className="flex gap-2">
            <textarea
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              onKeyDown={(event) => {
                if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }}
              placeholder="输入问题，回车发送，Shift+回车换行。助手会读取当前工作空间知识与已确认记忆..."
              className="min-h-12 flex-1 resize-none rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-blue-500"
            />
            {streaming ? (
              <button type="button" onClick={() => stopActiveStream(true)} className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-slate-700 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800">
                <Square className="w-4 h-4" />
                停止生成
              </button>
            ) : (
              <button type="submit" disabled={Boolean(assistantUnavailableReason) || sending || !message.trim()} className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40">
                <Send className="w-4 h-4" />
                发送
              </button>
            )}
          </div>
        </form>
      </main>

    </div>
  );
}

function StateText({ text, tone = "empty" }: { text: string; tone?: "empty" | "error" }) {
  return (
    <div className={`rounded-xl border p-10 text-center text-sm ${tone === "error" ? "border-red-100 bg-red-50 text-red-700" : "border-dashed border-slate-300 bg-white text-slate-500"}`}>
      {text}
    </div>
  );
}

function MemoryCard({
  memory,
  onAccept,
  onReject,
  onEdit,
  onDelete,
}: {
  memory: AssistantMemoryResponse;
  onAccept: () => void;
  onReject: () => void;
  onEdit: () => void;
  onDelete: () => void;
}) {
  return (
    <div className="mb-3 rounded-lg border border-slate-200 p-3 text-sm">
      <p className="leading-6 text-slate-700">{memory.content}</p>
      <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
        <span>{MEMORY_STATUS_LABEL[memory.status] ?? "记忆"}</span>
        <span>{memory.confidence ? `${Math.round(memory.confidence * 100)}%` : ""}</span>
      </div>
      <div className="mt-3 flex gap-1">
        {memory.status !== "accepted" && (
          <button onClick={onAccept} className="rounded p-1.5 text-emerald-700 hover:bg-emerald-50" title="接受" aria-label="接受记忆">
            <Check className="w-4 h-4" />
          </button>
        )}
        {memory.status !== "rejected" && (
          <button onClick={onReject} className="rounded p-1.5 text-red-600 hover:bg-red-50" title="拒绝" aria-label="拒绝记忆">
            <X className="w-4 h-4" />
          </button>
        )}
        <button onClick={onEdit} className="rounded p-1.5 text-slate-500 hover:bg-slate-100" title="编辑" aria-label="编辑记忆">
          <Edit3 className="w-4 h-4" />
        </button>
        <button onClick={onDelete} className="rounded p-1.5 text-slate-500 hover:bg-slate-100" title="删除" aria-label="删除记忆">
          <Trash2 className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
