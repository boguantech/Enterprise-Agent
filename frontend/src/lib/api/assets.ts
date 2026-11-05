import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type ApiRecord, type PaginatedResponse } from "./types";

export type AssetScopeType = "workspace" | "offer" | "brandkit" | string;
export type AssetType = "image" | "video" | "document" | "audio" | string;
export type AssetAvailability = "available" | "unavailable" | "deleted";
export type AssetPreviewAvailability = "available" | "unavailable";

export interface AssetResponse {
  id: string;
  scope_type: string;
  scope_id: string;
  asset_type: string;
  file_name: string;
  title?: string | null;
  mime_type?: string | null;
  storage_uri?: string | null;
  preview_uri?: string | null;
  metadata_json?: ApiRecord | null;
  parse_status: string;
  status: string;
  language: string;
  tags_json?: Record<string, string[]> | string[] | null;
  content_text?: string | null;
  confidence?: number | null;
  hook_score?: number | null;
  reuse_score?: number | null;
  file_hash?: string | null;
  source_domain?: string | null;
  source_resource_id?: string | null;
  availability: AssetAvailability;
  preview_availability: AssetPreviewAvailability;
  created_at: string;
  updated_at: string;
}

export interface AssetProcessingJobResponse {
  id: string;
  asset_id: string;
  job_type: string;
  status: string;
  started_at?: string | null;
  finished_at?: string | null;
  error_msg?: string | null;
  retry_count: number;
  created_at: string;
  updated_at: string;
}

export interface AssetSliceResponse {
  id: string;
  asset_id: string;
  slice_type: string;
  start_ms?: number | null;
  end_ms?: number | null;
  transcript?: string | null;
  summary?: string | null;
  usage_tags_json?: ApiRecord | null;
  scene_tags_json?: ApiRecord | null;
  audience_tags_json?: ApiRecord | null;
  selling_point_refs_json?: ApiRecord | null;
  channel_fit_json?: ApiRecord | null;
  hook_score?: number | null;
  proof_score?: number | null;
  reuse_score?: number | null;
  confidence?: number | null;
  created_at: string;
  updated_at: string;
}

export interface AssetUpdate {
  title?: string | null;
  tags_json?: Record<string, string[]> | null;
}

export interface AssetCopyCreate {
  scope_type: AssetScopeType;
  scope_id: string;
  title: string;
  content_text: string;
  tags?: Record<string, string[]>;
  language?: string;
}

export interface DuplicateCheckResponse {
  exists: boolean;
  asset?: AssetResponse | null;
}

export interface TagAnalyticsItem {
  tag: string;
  count: number;
  category?: string | null;
}

export interface TagAnalyticsResponse {
  items: TagAnalyticsItem[];
}

export interface SourceMediaCandidate {
  id: string;
  title: string;
  original_filename: string;
  file_type: "image" | "video" | "document";
  mime_type: string;
  file_size: number;
  resource_version: number;
  availability: "available" | "unavailable" | "deleted";
  tags: Array<{ value: string; dimension_name: string }>;
  custom_tags: string[];
  updated_at: string;
}

interface SourceMediaPage {
  data: SourceMediaCandidate[];
  total: number;
  page: number;
  page_size: number;
}

export const assetFileUrl = (assetId: string) => `/api/v1/assets/${assetId}/file`;
export const assetThumbnailUrl = (assetId: string) => `/api/v1/assets/${assetId}/thumbnail`;
export const assetHasUsableFile = (asset: AssetResponse) => asset.availability === "available";
export const assetHasUsablePreview = (asset: AssetResponse) => asset.preview_availability === "available" || (asset.source_domain === "dam" && asset.availability === "available");

export const ASSET_UPLOAD_MAX_BYTES = 25 * 1024 * 1024;

export const assetsApi = {
  list: (params?: {
    scope_type?: AssetScopeType | null;
    scope_id?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<AssetResponse>>("/api/v1/assets", { params })
      .then(unwrapData)
      .then(normalizePage),

  search: (params?: {
    q?: string | null;
    asset_type?: AssetType | null;
    tags?: string | null;
    status?: string | null;
    scope_type?: AssetScopeType | null;
    scope_id?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<AssetResponse>>("/api/v1/assets/search", { params })
      .then(unwrapData)
      .then(normalizePage),

  checkDuplicate: (params: {
    hash: string;
    scope_type?: AssetScopeType | null;
    scope_id?: string | null;
  }) => contentApi.get<DuplicateCheckResponse>("/api/v1/assets/check-duplicate", { params }).then(unwrapData),

  highlights: (params?: {
    scope_type?: AssetScopeType | null;
    scope_id?: string | null;
    min_hook_score?: number;
    min_proof_score?: number;
    min_reuse_score?: number;
    slice_type?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<AssetSliceResponse>>("/api/v1/assets/highlights", { params })
      .then(unwrapData)
      .then(normalizePage),

  tagAnalytics: (params?: {
    scope_type?: AssetScopeType | null;
    scope_id?: string | null;
    asset_type?: AssetType | null;
    category?: string | null;
  }) =>
    contentApi
      .get<TagAnalyticsResponse>("/api/v1/assets/tag-analytics", { params })
      .then(unwrapData),

  get: (assetId: string) =>
    contentApi.get<AssetResponse>(`/api/v1/assets/${assetId}`).then(unwrapData),

  update: (assetId: string, payload: AssetUpdate) =>
    contentApi.patch<AssetResponse>(`/api/v1/assets/${assetId}`, payload).then(unwrapData),

  delete: (assetId: string) =>
    contentApi.delete<void>(`/api/v1/assets/${assetId}`).then(unwrapData),

  parse: (assetId: string) =>
    contentApi.post<AssetResponse>(`/api/v1/assets/${assetId}/parse`).then(unwrapData),

  processingJobs: (assetId: string) =>
    contentApi
      .get<AssetProcessingJobResponse[]>(`/api/v1/assets/${assetId}/processing-jobs`)
      .then(unwrapData),

  slices: (assetId: string) =>
    contentApi.get<AssetSliceResponse[]>(`/api/v1/assets/${assetId}/slices`).then(unwrapData),

  upload: (payload: {
    file: File;
    scope_type: AssetScopeType;
    scope_id: string;
    asset_type: AssetType;
    language?: string;
  }) => {
    if (payload.file.size > ASSET_UPLOAD_MAX_BYTES) {
      return Promise.reject(new Error("单个素材文件不能超过 25 MiB。"));
    }
    const form = new FormData();
    form.append("file", payload.file);
    form.append("scope_type", payload.scope_type);
    form.append("scope_id", payload.scope_id);
    form.append("asset_type", payload.asset_type);
    form.append("language", payload.language ?? "zh-CN");
    return contentApi.post<AssetResponse>("/api/v1/assets/upload", form).then(unwrapData);
  },

  copy: (payload: AssetCopyCreate) =>
    contentApi.post<AssetResponse>("/api/v1/assets/copy", payload).then(unwrapData),

  referenceMedia: (mediaId: string) =>
    contentApi
      .post<AssetResponse>("/api/v1/assets/dam-references", { media_id: mediaId })
      .then(unwrapData),

  listSourceMedia: (params?: { q?: string | null; page?: number; page_size?: number }) =>
    contentApi
      .get<SourceMediaPage>("/api/v1/assets/dam-candidates", { params })
      .then(unwrapData),
};
