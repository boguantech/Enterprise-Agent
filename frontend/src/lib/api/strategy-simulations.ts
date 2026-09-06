import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import type { ApiRecord } from "./types";

export interface StrategySimulationReviewCreate {
  creation_id: string;
  refresh?: boolean;
}

export interface StrategySimulationReview {
  id: string;
  workspace_id: string;
  offer_id?: string | null;
  creation_id: string;
  platform?: string | null;
  status: "pending" | "running" | "completed" | "failed" | string;
  verdict?: "recommended" | "needs_adjustment" | "not_recommended" | string | null;
  verdict_reason?: string | null;
  risk_level?: string | null;
  raw_score?: number | null;
  adjusted_score?: number | null;
  oransim_request?: ApiRecord | null;
  oransim_response?: ApiRecord | null;
  per_platform_roi?: ApiRecord | null;
  review_summary?: ApiRecord | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface RankedCreation {
  creation_id: string;
  workspace_id: string;
  offer_id?: string | null;
  title: string;
  platform?: string | null;
  raw_score?: number | null;
  adjusted_score?: number | null;
  platform_multiplier: number;
  platform_sample_count?: number;
  platform_learning_active?: boolean;
  rank_reason: string;
}

export interface StrategyLearningStatus {
  workspace_id: string;
  offer_id: string;
  platform?: string | null;
  sample_count: number;
  threshold: number;
  learning_active: boolean;
  platform_multipliers: Record<string, number>;
  platform_roi_deltas: Record<string, number>;
  platform_sample_counts: Record<string, number>;
  platform_sample_count?: number;
  platform_learning_active?: boolean;
  platform_multiplier?: number;
  last_metrics_at?: string | null;
  computed_at?: string | null;
}

export const strategySimulationsApi = {
  createReview: (payload: StrategySimulationReviewCreate) =>
    contentApi
      .post<StrategySimulationReview>("/api/v1/strategy-simulations/reviews", payload)
      .then(unwrapData),

  listReviews: (creationId: string) =>
    contentApi
      .get<StrategySimulationReview[]>("/api/v1/strategy-simulations/reviews", {
        params: { creation_id: creationId },
      })
      .then(unwrapData),

  getReview: (reviewId: string) =>
    contentApi.get<StrategySimulationReview>(`/api/v1/strategy-simulations/reviews/${reviewId}`).then(unwrapData),

  rankedCreations: (params: { offer_id: string; platform: string }) =>
    contentApi
      .get<RankedCreation[]>("/api/v1/strategy-simulations/ranked-creations", { params })
      .then(unwrapData),

  learningStatus: (params: { offer_id: string; platform?: string | null }) =>
    contentApi
      .get<StrategyLearningStatus>("/api/v1/strategy-simulations/learning-status", { params })
      .then(unwrapData),
};
