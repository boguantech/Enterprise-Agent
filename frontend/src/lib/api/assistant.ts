import { contentApi } from "@/lib/request";
import { contentApiStream, type StreamEvent } from "@/lib/request/stream";
import { unwrapData } from "./http";
import type { ApiRecord } from "./types";

export type AssistantThreadStatus = "active" | "archived";
export type AssistantMessageRole = "user" | "assistant" | "tool" | "system";
export type AssistantMemoryStatus = "candidate" | "accepted" | "rejected";

export interface AssistantRoleResponse {
  id: string;
  name_zh: string;
  name_en: string;
  emoji: string;
  description_zh: string;
  description_en: string;
}

export interface AssistantThreadCreate {
  title?: string | null;
  workspace_id?: string | null;
  focus_offer_id?: string | null;
  role_id?: string | null;
}

export interface AssistantThreadUpdate {
  title?: string | null;
  focus_offer_id?: string | null;
  role_id?: string | null;
  status?: AssistantThreadStatus | null;
}

export interface AssistantThreadResponse {
  id: string;
  workspace_id: string;
  focus_offer_id?: string | null;
  role_id: string;
  title: string;
  status: AssistantThreadStatus;
  channel: string;
  context_summary?: string | null;
  context_window_tokens: number;
  last_message_at?: string | null;
  last_message_preview?: string | null;
  created_by_user_id?: string | null;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AssistantMessageResponse {
  id: string;
  workspace_id: string;
  thread_id: string;
  sequence: number;
  role: AssistantMessageRole;
  content: string;
  metadata_json?: ApiRecord | null;
  created_at: string;
  updated_at: string;
}

export type AssistantActionStatus = "pending" | "executing" | "executed" | "failed" | "cancelled";
export interface AssistantPendingAction {
  id: string;
  tool_name: string;
  summary: string;
  status: AssistantActionStatus;
  result?: ApiRecord | null;
  error?: string | null;
}

export interface AssistantActionResponse {
  message_id: string;
  action_id: string;
  status: AssistantActionStatus;
  result?: ApiRecord | null;
  error?: string | null;
}

export interface AssistantChatRequest {
  message: string;
  workspace_id?: string | null;
  focus_offer_id?: string | null;
  role_id?: string | null;
  config_id?: string | null;
  model_override?: string | null;
}

export interface AssistantStreamOptions {
  signal?: AbortSignal;
  onEvent?: (event: StreamEvent) => void;
}

export interface AssistantMemoryResponse {
  id: string;
  workspace_id: string;
  scope_type: "workspace" | "offer";
  scope_id?: string | null;
  surface: "all" | "assistant" | "topic" | "article" | "script" | "image";
  memory_type: "rule" | "preference" | "prohibition";
  is_active: boolean;
  content: string;
  status: AssistantMemoryStatus;
  confidence?: number | null;
  source: string;
  source_thread_id?: string | null;
  source_message_id?: string | null;
  created_by_user_id?: string | null;
  accepted_by_user_id?: string | null;
  rejected_by_user_id?: string | null;
  accepted_at?: string | null;
  rejected_at?: string | null;
  metadata_json?: ApiRecord | null;
  created_at: string;
  updated_at: string;
}

export interface AssistantMemoryAcceptRequest {
  content?: string | null;
  override_memory_id?: string | null;
}

export interface AssistantMemoryUpdateRequest {
  content?: string | null;
  status?: AssistantMemoryStatus | null;
  surface?: AssistantMemoryResponse["surface"] | null;
  is_active?: boolean | null;
  override_memory_id?: string | null;
}

export const assistantApi = {
  listRoles: () =>
    contentApi.get<AssistantRoleResponse[]>("/api/v1/assistant/roles").then(unwrapData),

  listThreads: (params?: { status?: "active" | "archived" | "all"; workspace_id?: string | null }) =>
    contentApi.get<AssistantThreadResponse[]>("/api/v1/assistant/threads", { params }).then(unwrapData),

  createThread: (payload: AssistantThreadCreate) =>
    contentApi.post<AssistantThreadResponse>("/api/v1/assistant/threads", payload).then(unwrapData),

  getThread: (threadId: string) =>
    contentApi.get<AssistantThreadResponse>(`/api/v1/assistant/threads/${threadId}`).then(unwrapData),

  updateThread: (threadId: string, payload: AssistantThreadUpdate) =>
    contentApi.patch<AssistantThreadResponse>(`/api/v1/assistant/threads/${threadId}`, payload).then(unwrapData),

  deleteThread: (threadId: string) =>
    contentApi.delete(`/api/v1/assistant/threads/${threadId}`).then(unwrapData),

  listMessages: (threadId: string) =>
    contentApi.get<AssistantMessageResponse[]>(`/api/v1/assistant/threads/${threadId}/messages`).then(unwrapData),

  confirmAction: (threadId: string, messageId: string, actionId: string) =>
    contentApi.post<AssistantActionResponse>(`/api/v1/assistant/threads/${threadId}/messages/${messageId}/actions/${actionId}/confirm`).then(unwrapData),

  cancelAction: (threadId: string, messageId: string, actionId: string) =>
    contentApi.post<AssistantActionResponse>(`/api/v1/assistant/threads/${threadId}/messages/${messageId}/actions/${actionId}/cancel`).then(unwrapData),

  // SSE exception: this stream endpoint intentionally uses the request-layer stream helper instead of unwrapData.
  streamMessage: (threadId: string, payload: AssistantChatRequest, options: AssistantStreamOptions = {}) =>
    contentApiStream({
      path: `/api/v1/assistant/threads/${threadId}/messages/stream`,
      payload,
      signal: options.signal,
      onEvent: options.onEvent,
    }),

  listMemories: (params?: { status?: "candidate" | "accepted" | "rejected" | "all"; workspace_id?: string | null }) =>
    contentApi.get<AssistantMemoryResponse[]>("/api/v1/assistant/memories", { params }).then(unwrapData),

  acceptMemory: (memoryId: string, payload: AssistantMemoryAcceptRequest = {}) =>
    contentApi.post<AssistantMemoryResponse>(`/api/v1/assistant/memories/${memoryId}/accept`, payload).then(unwrapData),

  rejectMemory: (memoryId: string) =>
    contentApi.post<AssistantMemoryResponse>(`/api/v1/assistant/memories/${memoryId}/reject`).then(unwrapData),

  updateMemory: (memoryId: string, payload: AssistantMemoryUpdateRequest) =>
    contentApi.patch<AssistantMemoryResponse>(`/api/v1/assistant/memories/${memoryId}`, payload).then(unwrapData),

  deleteMemory: (memoryId: string) =>
    contentApi.delete(`/api/v1/assistant/memories/${memoryId}`).then(unwrapData),

  optimizePrompt: (text: string) =>
    contentApi.post<{ text: string }>("/api/v1/ai/optimize-prompt", { text }).then(unwrapData),
};
