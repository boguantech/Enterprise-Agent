import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";

export interface PredictionVsActualItem {
  publishing_job_id: string;
  creation_id: string;
  script_title: string;
  platform?: string | null;
  prediction_snapshot_id?: string | null;
  predicted_roi_p50?: number | null;
  predicted_roi_p35?: number | null;
  predicted_roi_p65?: number | null;
  predicted_roi_range?: string | null;
  direct_attribution_roi?: number | null;
  direct_attributed_net_revenue_cny?: number | null;
  actual_spend_cny?: number | null;
  conversion_estimate_revenue_cny?: number | null;
  conversion_estimate_roi?: number | null;
  revenue_attribution: "direct_attribution" | "conversion_estimate" | "unavailable";
  actual_conversions?: number | null;
  engagement_rate?: number | null;
  engagement_metric_label_zh: string;
  engagement_rate_semantic_zh?: string | null;
  unavailable_reason?: string | null;
  roi_eligible?: boolean;
  deviation_ratio?: number | null;
  deviation_pct?: number | null;
  deviation_direction: string;
  published_at: string;
  status: string;
}

export interface PredictionVsActualSummary {
  total_scripts: number;
  total_direct_attributed_net_revenue_cny: number;
  total_actual_spend_cny: number;
  total_conversion_estimate_revenue_cny: number;
  total_conversions: number;
  avg_direct_attribution_roi?: number | null;
  avg_predicted_roi?: number | null;
  avg_deviation_pct?: number | null;
  overestimated_count: number;
  underestimated_count: number;
  matched_count: number;
}

export interface PredictionVsActualReportResponse {
  workspace_id: string;
  start_date: string;
  end_date: string;
  platform?: string | null;
  generated_at: string;
  items: PredictionVsActualItem[];
  summary: PredictionVsActualSummary;
}

export const reportsApi = {
  predictionVsActual: (params: {
    workspace_id: string;
    start_date: string;
    end_date: string;
    platform?: string | null;
  }) =>
    contentApi
      .get<PredictionVsActualReportResponse>("/api/v1/reports/prediction-vs-actual", { params })
      .then(unwrapData),
};
