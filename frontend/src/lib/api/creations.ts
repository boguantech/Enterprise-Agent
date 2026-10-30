import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type ApiRecord, type PaginatedResponse } from "./types";

export interface CreationResponse {
  id: string;
  workspace_id?: string | null;
  offer_id?: string | null;
  title: string;
  content?: string | null;
  content_type?: string | null;
  tags?: string[] | null;
  source_note?: string | null;
  source_app?: string | null;
  user_rating?: number | null;
  status?: string | null;
  script?: string | null;
  body?: string | null;
  structured_content?: ApiRecord | null;
  cover_image_url?: string | null;
  review_batch_id?: string | null;
  batch_id?: string | null;
  creative_direction?: ApiRecord | null;
  oransim_prediction?: ApiRecord | null;
  prediction_status?: "pending" | "running" | "completed" | "failed" | string | null;
  prediction_error?: string | null;
  video_count?: number;
  latest_video?: ApiRecord | null;
  metadata_json?: ApiRecord | null;
  created_at: string;
  updated_at: string;
}

export interface CreationCreate {
  workspace_id?: string;
  offer_id?: string | null;
  title: string;
  content_type?: string | null;
  source_app?: string | null;
  script?: string | null;
  body?: string | null;
  structured_content?: ApiRecord | null;
  metadata_json?: ApiRecord | null;
}

export type CreationUpdate = Partial<Omit<CreationCreate, "workspace_id">> & {
  status?: string | null;
  cover_image_url?: string | null;
};

export interface ReviewBatchCreateRequest {
  creation_ids: string[];
  target_type?: string;
  note?: string | null;
}

export interface ReviewBatchCreateResponse {
  review_batch_id: string;
  item_count: number;
  items: Array<{
    creation_id: string;
    title: string;
    roi_p50?: number | null;
    platform_id?: string | null;
  }>;
}

export interface ReviewChannelOption {
  id: string;
  name: string;
  adapter_type: string;
}

export interface ReviewListItemResponse {
  creation_id: string;
  title: string;
  roi_p50?: number | null;
  platform_id?: string | null;
  prediction_status?: string | null;
  kol_profile_id?: string | null;
  kol_display_name?: string | null;
}

export interface ReviewListResponse {
  review_batch_id: string;
  workspace_id: string;
  items: ReviewListItemResponse[];
  review_channels: ReviewChannelOption[];
}

export interface ReviewListSubmitResponse {
  review_batch_id: string;
  created_count: number;
  jobs: Array<{
    publishing_job_id: string;
    creation_id: string;
    review_channel_id: string | null;
    review_status: string;
    approval_status: string;
    dispatch_status: string;
    created_at: string;
  }>;
}

export interface UpdateSectionRequest {
  new_text?: string;
  media_id?: string | null;
}

export interface RefineSectionsRequest {
  constraint: string;
  section_ids: string[];
  config_id?: string | null;
  model_override?: string | null;
  language?: string | null;
}

export interface BrollPlanItem {
  type?: string | null;
  insert_after_char?: number | null;
  duration_seconds?: number | null;
  prompt?: string | null;
  asset_id?: string | null;
  asset_mode?: string | null;
  matched_asset?: ApiRecord | null;
}

export interface RegenerateBrollPlanResponse {
  broll_plan?: BrollPlanItem[];
  structured_content?: ApiRecord | null;
}

export interface BrollSuggestionMatch {
  shot_index: number;
  matched_asset?: ApiRecord | null;
  reason?: string | null;
}

export interface BrollSuggestionsResponse {
  matches?: BrollSuggestionMatch[];
}

export const creationsApi = {
  list: (params?: {
    workspace_id?: string | null;
    offer_id?: string | null;
    content_type?: string | null;
    source_app?: string | null;
    review_batch_id?: string | null;
    batch_id?: string | null;
    q?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<CreationResponse>>("/api/v1/creations", { params })
      .then(unwrapData)
      .then(normalizePage),

  get: (creationId: string) =>
    contentApi.get<CreationResponse>(`/api/v1/creations/${creationId}`).then(unwrapData),

  create: (payload: CreationCreate) =>
    contentApi.post<CreationResponse>("/api/v1/creations", payload).then(unwrapData),

  update: (creationId: string, payload: CreationUpdate) =>
    contentApi.patch<CreationResponse>(`/api/v1/creations/${creationId}`, payload).then(unwrapData),

  rate: (creationId: string, payload: { rating: 1 | -1 | null }) =>
    contentApi.patch<CreationResponse>(`/api/v1/creations/${creationId}/rating`, payload).then(unwrapData),

  delete: (creationId: string) =>
    contentApi.delete(`/api/v1/creations/${creationId}`).then(unwrapData),

  offerCounts: (workspaceId?: string | null) =>
    contentApi
      .get<Array<{ offer_id: string; name: string; count: number }>>("/api/v1/creations/offer-counts", {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then(unwrapData),

  sourceCounts: (params?: { workspace_id?: string | null; offer_id?: string | null }) =>
    contentApi.get<Record<string, number>>("/api/v1/creations/source-counts", { params }).then(unwrapData),

  createReviewBatch: (payload: ReviewBatchCreateRequest) =>
    contentApi.post<ReviewBatchCreateResponse>("/api/v1/creations/review-batches", payload).then(unwrapData),

  getReviewList: (reviewBatchId: string) =>
    contentApi.get<ReviewListResponse>(`/api/v1/creations/review-list/${reviewBatchId}`).then(unwrapData),

  submitReviewList: (
    reviewBatchId: string,
    payload: {
      items: Array<{ creation_id: string; kol_profile_id?: string | null }>;
    }
  ) =>
    contentApi
      .post<ReviewListSubmitResponse>(`/api/v1/creations/review-list/${reviewBatchId}/submit`, payload)
      .then(unwrapData),

  regenerateBrollPlan: (creationId: string, payload: { constraint?: string | null } = {}) =>
    contentApi
      .post<RegenerateBrollPlanResponse>(`/api/v1/creations/${creationId}/regenerate-broll-plan`, payload, { timeout: 300000 })
      .then(unwrapData),

  brollSuggestions: (creationId: string, params?: { aspect?: string }) =>
    contentApi
      .post<BrollSuggestionsResponse>(`/api/v1/creations/${creationId}/broll-suggestions`, undefined, { params })
      .then(unwrapData),

  refineSections: (creationId: string, payload: RefineSectionsRequest) =>
    contentApi.post<CreationResponse>(`/api/v1/creations/${creationId}/refine-sections`, payload).then(unwrapData),

  updateSection: (creationId: string, sectionId: string, payload: UpdateSectionRequest) =>
    contentApi
      .patch<CreationResponse>(`/api/v1/creations/${creationId}/sections/${sectionId}`, payload)
      .then(unwrapData),
};
