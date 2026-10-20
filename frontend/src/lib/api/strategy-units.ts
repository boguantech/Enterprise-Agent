import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import type { AssetResponse } from "./assets";
import type { KnowledgeItemResponse } from "./knowledge";
import { normalizePage, type PaginatedResponse } from "./types";
import type { TopicPlanGenerateRequest, TopicPlanGenerateResponse } from "./topic-plans";

export interface StrategyUnitResponse {
  id: string;
  workspace_id: string;
  offer_id: string;
  name: string;
  audience_segment?: string | null;
  scenario?: string | null;
  marketing_objective?: string | null;
  channel?: string | null;
  status: string;
  language: string;
  notes?: string | null;
  asset_count: number;
  topic_count: number;
  coverage_score?: number | null;
  trend_status: string;
  created_at: string;
  updated_at: string;
}

export interface StrategyUnitCreate {
  workspace_id: string;
  offer_id: string;
  name?: string | null;
  audience_segment?: string | null;
  scenario?: string | null;
  marketing_objective?: string | null;
  channel?: string | null;
  status?: string;
  language?: string;
  notes?: string | null;
}

export type StrategyUnitUpdate = Partial<Omit<StrategyUnitCreate, "workspace_id" | "offer_id">> & {
  status?: string | null;
  asset_count?: number | null;
  topic_count?: number | null;
  coverage_score?: number | null;
  trend_status?: string | null;
};

export interface KnowledgeLinkResponse {
  id: string;
  strategy_unit_id: string;
  knowledge_item_id: string;
  role?: string | null;
  priority?: number | null;
  note?: string | null;
  created_at?: string;
  updated_at?: string;
  knowledge_item?: KnowledgeItemResponse | null;
}

export interface KnowledgeLinkCreate {
  knowledge_item_id: string;
  role?: string | null;
  priority?: number | null;
  note?: string | null;
}

export interface AssetLinkResponse {
  id: string;
  strategy_unit_id: string;
  asset_id: string;
  role?: string | null;
  priority?: number | null;
  note?: string | null;
  created_at?: string;
  updated_at?: string;
  asset?: AssetResponse | null;
}

export interface AssetLinkCreate {
  asset_id: string;
  role?: string | null;
  priority?: number | null;
  note?: string | null;
}

export interface RecommendedKnowledgeResponse {
  unit_id: string;
  offer_id: string;
  items: KnowledgeItemResponse[];
  total: number;
}

export interface RecommendedAssetsResponse {
  unit_id: string;
  offer_id: string;
  items: AssetResponse[];
  total: number;
}

export interface StrategyUnitCoverageReview {
  unit_id: string;
  offer_id: string;
  total_offer_knowledge: number;
  linked_knowledge: number;
  knowledge_coverage: number;
  total_offer_assets: number;
  linked_assets: number;
  asset_coverage: number;
  topic_count: number;
  next_action: string;
  next_action_label: string;
  is_ready_to_generate: boolean;
}

export const strategyUnitsApi = {
  list: (params?: {
    offer_id?: string | null;
    workspace_id?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<StrategyUnitResponse>>("/api/v1/strategy-units", { params })
      .then(unwrapData)
      .then(normalizePage),

  get: (unitId: string) =>
    contentApi.get<StrategyUnitResponse>(`/api/v1/strategy-units/${unitId}`).then(unwrapData),

  create: (payload: StrategyUnitCreate) =>
    contentApi.post<StrategyUnitResponse>("/api/v1/strategy-units", payload).then(unwrapData),

  update: (unitId: string, payload: StrategyUnitUpdate) =>
    contentApi.patch<StrategyUnitResponse>(`/api/v1/strategy-units/${unitId}`, payload).then(unwrapData),

  delete: (unitId: string) =>
    contentApi.delete(`/api/v1/strategy-units/${unitId}`).then(unwrapData),

  listKnowledgeLinks: (unitId: string, params?: { page?: number; page_size?: number }) =>
    contentApi
      .get<PaginatedResponse<KnowledgeLinkResponse>>(`/api/v1/strategy-units/${unitId}/knowledge-links`, { params })
      .then(unwrapData)
      .then(normalizePage),

  createKnowledgeLink: (unitId: string, payload: KnowledgeLinkCreate) =>
    contentApi
      .post<KnowledgeLinkResponse>(`/api/v1/strategy-units/${unitId}/knowledge-links`, payload)
      .then(unwrapData),

  deleteKnowledgeLink: (unitId: string, linkId: string) =>
    contentApi.delete(`/api/v1/strategy-units/${unitId}/knowledge-links/${linkId}`).then(unwrapData),

  listAssetLinks: (unitId: string, params?: { page?: number; page_size?: number }) =>
    contentApi
      .get<PaginatedResponse<AssetLinkResponse>>(`/api/v1/strategy-units/${unitId}/asset-links`, { params })
      .then(unwrapData)
      .then(normalizePage),

  createAssetLink: (unitId: string, payload: AssetLinkCreate) =>
    contentApi.post<AssetLinkResponse>(`/api/v1/strategy-units/${unitId}/asset-links`, payload).then(unwrapData),

  deleteAssetLink: (unitId: string, linkId: string) =>
    contentApi.delete(`/api/v1/strategy-units/${unitId}/asset-links/${linkId}`).then(unwrapData),

  recommendedKnowledge: (unitId: string) =>
    contentApi
      .get<RecommendedKnowledgeResponse>(`/api/v1/strategy-units/${unitId}/recommended-knowledge`)
      .then(unwrapData),

  recommendedAssets: (unitId: string) =>
    contentApi.get<RecommendedAssetsResponse>(`/api/v1/strategy-units/${unitId}/recommended-assets`).then(unwrapData),

  reviewCoverage: (unitId: string) =>
    contentApi.get<StrategyUnitCoverageReview>(`/api/v1/strategy-units/${unitId}/review-coverage`).then(unwrapData),

  generateTopics: (unitId: string, payload: TopicPlanGenerateRequest = {}) =>
    contentApi
      .post<TopicPlanGenerateResponse>(`/api/v1/strategy-units/${unitId}/generate-topics`, payload, { timeout: 300000 })
      .then(unwrapData),
};
