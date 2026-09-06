import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type ApiRecord, type PaginatedResponse } from "./types";

export interface KOLProfileResponse {
  id: string;
  platform: string;
  handle: string;
  display_name: string;
  niche: string;
  follower_count?: number | null;
  avg_views?: number | null;
  engagement_rate?: number | null;
  language: string;
  region?: string | null;
  price_tier?: string | null;
  content_style_tags?: string[] | null;
  profile_url?: string | null;
  notes?: string | null;
  metadata_json?: ApiRecord | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface KOLProfileCreate {
  platform: string;
  handle: string;
  display_name: string;
  niche: string;
  follower_count?: number | null;
  avg_views?: number | null;
  engagement_rate?: number | null;
  language?: string;
  region?: string | null;
  price_tier?: string | null;
  content_style_tags?: string[] | null;
  profile_url?: string | null;
  notes?: string | null;
  metadata_json?: ApiRecord | null;
  is_active?: boolean;
}

export type KOLProfileUpdate = Partial<KOLProfileCreate>;

export interface WorkspaceKOLRelationResponse {
  id: string;
  workspace_id: string;
  kol_profile_id: string;
  status: string;
  is_preferred: boolean;
  fit_score?: number | null;
  average_roi_p50?: number | null;
  notes?: string | null;
  metadata_json?: ApiRecord | null;
  kol_profile?: KOLProfileResponse | null;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceKOLRelationCreate {
  workspace_id: string;
  kol_profile_id: string;
  status?: string;
  is_preferred?: boolean;
  fit_score?: number | null;
  average_roi_p50?: number | null;
  notes?: string | null;
  metadata_json?: ApiRecord | null;
}

export type WorkspaceKOLRelationUpdate = Partial<Omit<WorkspaceKOLRelationCreate, "workspace_id" | "kol_profile_id">>;

export const kolsApi = {
  listProfiles: (params?: {
    platform?: string | null;
    niche?: string | null;
    q?: string | null;
    active_only?: boolean | null;
    activity?: "active" | "inactive" | "all";
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<KOLProfileResponse>>("/api/v1/ai/kol-profiles", { params })
      .then(unwrapData)
      .then(normalizePage),

  getProfile: (profileId: string) =>
    contentApi.get<KOLProfileResponse>(`/api/v1/ai/kol-profiles/${profileId}`).then(unwrapData),

  createProfile: (payload: KOLProfileCreate) =>
    contentApi.post<KOLProfileResponse>("/api/v1/ai/kol-profiles", payload).then(unwrapData),

  updateProfile: (profileId: string, payload: KOLProfileUpdate) =>
    contentApi.patch<KOLProfileResponse>(`/api/v1/ai/kol-profiles/${profileId}`, payload).then(unwrapData),

  deleteProfile: (profileId: string) =>
    contentApi.delete(`/api/v1/ai/kol-profiles/${profileId}`).then(unwrapData),

  listRelations: (params?: {
    workspace_id?: string | null;
    kol_profile_id?: string | null;
    status?: string | null;
    is_preferred?: boolean | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<WorkspaceKOLRelationResponse>>("/api/v1/ai/workspace-kol-relations", { params })
      .then(unwrapData)
      .then(normalizePage),

  getRelation: (relationId: string) =>
    contentApi.get<WorkspaceKOLRelationResponse>(`/api/v1/ai/workspace-kol-relations/${relationId}`).then(unwrapData),

  createRelation: (payload: WorkspaceKOLRelationCreate) =>
    contentApi.post<WorkspaceKOLRelationResponse>("/api/v1/ai/workspace-kol-relations", payload).then(unwrapData),

  updateRelation: (relationId: string, payload: WorkspaceKOLRelationUpdate) =>
    contentApi
      .patch<WorkspaceKOLRelationResponse>(`/api/v1/ai/workspace-kol-relations/${relationId}`, payload)
      .then(unwrapData),

  deleteRelation: (relationId: string) =>
    contentApi.delete(`/api/v1/ai/workspace-kol-relations/${relationId}`).then(unwrapData),
};
