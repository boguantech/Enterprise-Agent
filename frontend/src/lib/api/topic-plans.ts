import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type ApiRecord, type PaginatedResponse } from "./types";

export interface TopicPlanResponse {
  id: string;
  workspace_id?: string;
  offer_id?: string | null;
  strategy_unit_id?: string | null;
  source_mode?: string | null;
  title: string;
  hook?: string | null;
  angle?: string | null;
  target_audience_json?: ApiRecord | unknown[] | null;
  target_scenario_json?: ApiRecord | unknown[] | null;
  key_points_json?: ApiRecord | string[] | null;
  recommended_asset_ids_json?: ApiRecord | string[] | null;
  channel?: string | null;
  language?: string | null;
  score_relevance?: number | null;
  score_conversion?: number | null;
  score_asset_readiness?: number | null;
  status: string;
  user_rating?: number | null;
  relevance_tier?: "strong" | "medium" | "weak" | null;
  risk_of_forced_relevance?: number | null;
  do_not_associate?: string[] | null;
  hotspot?: {
    event?: string | null;
    keywords?: string[] | null;
    public_attention?: string | null;
    risk_zones?: string[] | null;
  } | null;
  created_at?: string;
  updated_at?: string;
}

export interface TopicPlanGenerateRequest {
  count?: number;
  channel?: string | null;
  language?: string;
  user_hint?: string | null;
  extra_context?: string | null;
}

export interface TopicPlanGenerateResponse {
  offer_id?: string;
  count?: number;
  plans?: TopicPlanResponse[];
  thinking?: string | null;
  hotspot?: TopicPlanResponse["hotspot"];
}

export const topicPlansApi = {
  list: (params?: {
    offer_id?: string;
    strategy_unit_id?: string;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<TopicPlanResponse>>("/api/v1/topic-plans", { params })
      .then(unwrapData)
      .then(normalizePage),

  get: (topicId: string) =>
    contentApi.get<TopicPlanResponse>(`/api/v1/topic-plans/${topicId}`).then(unwrapData),

  rate: (topicId: string, payload: { rating: number }) =>
    contentApi.patch<TopicPlanResponse>(`/api/v1/topic-plans/${topicId}/rating`, payload).then(unwrapData),

  delete: (topicId: string) =>
    contentApi.delete<void>(`/api/v1/topic-plans/${topicId}`).then(unwrapData),

  generateForStrategyUnit: (unitId: string, payload: TopicPlanGenerateRequest = {}) =>
    contentApi
      .post<TopicPlanGenerateResponse>(`/api/v1/strategy-units/${unitId}/generate-topics`, payload, { timeout: 300000 })
      .then(unwrapData),
};
