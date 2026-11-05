import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type ApiRecord, type PaginatedResponse } from "./types";

export type ScopeType = "workspace" | "offer";
export type KnowledgeType =
  | "brand"
  | "audience"
  | "scenario"
  | "pain_point"
  | "selling_point"
  | "objection"
  | "proof"
  | "faq"
  | "general";
export type KnowledgeSourceType = "manual" | "file" | "url" | "imported" | "ai_inferred" | "web_extract";

export interface KnowledgeItemCreate {
  scope_type: ScopeType;
  scope_id: string;
  knowledge_type?: KnowledgeType | string;
  title: string;
  content_raw?: string | null;
  content_structured_json?: ApiRecord | null;
  source_type?: KnowledgeSourceType | string;
  source_ref?: string | null;
  language?: string;
  tags_json?: ApiRecord | null;
  confidence?: number | null;
}

export type KnowledgeItemUpdate = Partial<Omit<KnowledgeItemCreate, "scope_type" | "scope_id">>;

export interface KnowledgeItemResponse {
  id: string;
  scope_type: string;
  scope_id: string;
  knowledge_type: string;
  title: string;
  content_raw?: string | null;
  content_structured_json?: ApiRecord | null;
  source_type: string;
  source_ref?: string | null;
  language: string;
  confidence?: number | null;
  tags_json?: ApiRecord | null;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeBatchUpsertResult {
  updated: number;
  created: number;
  items: KnowledgeItemResponse[];
}

export const knowledgeApi = {
  get: (knowledgeId: string) =>
    contentApi.get<KnowledgeItemResponse>(`/api/v1/knowledge/${knowledgeId}`).then(unwrapData),

  list: (params: {
    scope_type?: ScopeType;
    scope_id?: string;
    q?: string | null;
    knowledge_type?: KnowledgeType[];
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<KnowledgeItemResponse>>("/api/v1/knowledge", {
        params,
        paramsSerializer: { indexes: null },
      })
      .then(unwrapData)
      .then(normalizePage),

  create: (payload: KnowledgeItemCreate) =>
    contentApi.post<KnowledgeItemResponse>("/api/v1/knowledge", payload).then(unwrapData),

  update: (knowledgeId: string, payload: KnowledgeItemUpdate) =>
    contentApi.patch<KnowledgeItemResponse>(`/api/v1/knowledge/${knowledgeId}`, payload).then(unwrapData),

  delete: (knowledgeId: string) =>
    contentApi.delete(`/api/v1/knowledge/${knowledgeId}`).then(unwrapData),

  batchUpsert: (payload: { scope_type: ScopeType; scope_id: string; items: KnowledgeItemCreate[] }) =>
    contentApi.post<KnowledgeBatchUpsertResult>("/api/v1/knowledge/batch-upsert", payload).then(unwrapData),
};
