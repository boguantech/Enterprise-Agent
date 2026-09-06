import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";

export type MemoryScopeType = "workspace" | "offer";
export type MemorySurface = "all" | "image" | "script";
export type MemorySource = "manual" | "refine_capture" | "mcp";

export interface MemoryResponse {
  id: string;
  workspace_id: string;
  scope_type: MemoryScopeType;
  scope_id: string;
  surface: MemorySurface;
  content: string;
  source: MemorySource;
  source_ref?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface MemoryListResponse {
  items: MemoryResponse[];
}

export interface MemoryCreate {
  scope_type: MemoryScopeType;
  scope_id: string;
  content: string;
  surface?: MemorySurface;
  source?: MemorySource;
  source_ref?: string | null;
}

export interface MemoryUpdate {
  content?: string;
  surface?: MemorySurface;
  is_active?: boolean;
}

export const memoriesApi = {
  list: (params?: {
    scope_type?: MemoryScopeType;
    scope_id?: string;
    surface?: MemorySurface;
    active_only?: boolean;
  }) => contentApi.get<MemoryListResponse>("/api/v1/memories", { params }).then(unwrapData),

  forOffer: (offerId: string, params?: { surface?: MemorySurface; active_only?: boolean }) =>
    contentApi.get<MemoryListResponse>(`/api/v1/memories/for-offer/${offerId}`, { params }).then(unwrapData),

  create: (payload: MemoryCreate) =>
    contentApi.post<MemoryResponse>("/api/v1/memories", payload).then(unwrapData),

  update: (memoryId: string, payload: MemoryUpdate) =>
    contentApi.patch<MemoryResponse>(`/api/v1/memories/${memoryId}`, payload).then(unwrapData),

  delete: (memoryId: string) => contentApi.delete(`/api/v1/memories/${memoryId}`),
};
