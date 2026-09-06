import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type ApiRecord, type PaginatedResponse } from "./types";

export interface VideoJobResponse {
  id: string;
  creation_id: string;
  status: string;
  provider?: string | null;
  provider_config_id?: string | null;
  provider_task_id?: string | null;
  script?: string | null;
  params?: ApiRecord | null;
  video_url?: string | null;
  cover_url?: string | null;
  duration_seconds?: number | null;
  progress?: number | null;
  error_message?: string | null;
  metadata_json?: ApiRecord | null;
  started_at?: string | null;
  finished_at?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface VideoJobWithCreationResponse extends VideoJobResponse {
  creation_title?: string | null;
  creation_content_type?: string | null;
  creation?: ApiRecord | null;
  offer_id?: string | null;
  offer_name?: string | null;
}

export interface VideoGenerateRequest {
  script: string;
  provider_config_id?: string | null;
  avatar_id: string;
  voice_id: string;
  aspect_ratio?: "portrait" | "landscape" | "square";
  caption?: boolean;
  subtitle_style?: string;
  subtitle_color?: string | null;
  subtitle_stroke?: string | null;
  broll?: boolean;
  broll_plan?: ApiRecord[] | null;
  broll_provider_config_id?: string | null;
  broll_model_code?: string | null;
  name?: string | null;
  provider_extras?: ApiRecord;
  metadata_json?: ApiRecord | null;
}

export const videosApi = {
  list: (params?: {
    status?: string | null;
    provider?: string | null;
    offer_id?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<VideoJobWithCreationResponse>>("/api/v1/videos", { params })
      .then(unwrapData)
      .then(normalizePage),

  get: (videoId: string) =>
    contentApi.get<VideoJobResponse>(`/api/v1/videos/${videoId}`).then(unwrapData),

  delete: (videoId: string) =>
    contentApi.delete(`/api/v1/videos/${videoId}`).then(unwrapData),

  listForCreation: (creationId: string) =>
    contentApi.get<VideoJobResponse[]>(`/api/v1/creations/${creationId}/videos`).then(unwrapData),

  generateForCreation: (creationId: string, payload: VideoGenerateRequest) =>
    contentApi.post<VideoJobResponse>(`/api/v1/creations/${creationId}/videos`, payload).then(unwrapData),
};
