import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type PaginatedResponse } from "./types";

export type BrandScopeType = "workspace" | "offer";
export type BrandKitStatus = "draft" | "active" | "archived";

export interface BrandKitResponse {
  id: string;
  scope_type: BrandScopeType | string;
  scope_id: string;
  name?: string | null;
  description?: string | null;
  brand_voice?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BrandKitCreate {
  scope_type: BrandScopeType;
  scope_id: string;
  name?: string | null;
  description?: string | null;
  brand_voice?: string | null;
  status?: BrandKitStatus;
}

export type BrandKitUpdate = Partial<Pick<BrandKitCreate, "name" | "description" | "brand_voice">>;

export interface BrandKitColor {
  id: string;
  brandkit_id: string;
  role: string;
  hex: string;
  priority: number;
  created_at?: string;
  updated_at?: string;
}

export interface BrandKitFont {
  id: string;
  brandkit_id: string;
  role: string;
  font_name: string;
  font_url?: string | null;
  priority: number;
  created_at?: string;
  updated_at?: string;
}

export interface BrandKitAssetLink {
  id: string;
  brandkit_id: string;
  asset_id: string;
  role: string;
  priority: number;
  note?: string | null;
  asset?: {
    id: string;
    original_filename?: string | null;
    storage_uri?: string | null;
    mime_type?: string | null;
  } | null;
}

export interface BrandKitWorkspaceBundle {
  workspace_kit: BrandKitResponse | null;
  offer_kits: BrandKitResponse[];
  offers: Record<string, string>;
}

export interface UploadedAsset {
  id: string;
  original_filename?: string | null;
  storage_uri?: string | null;
  mime_type?: string | null;
}

export interface BrandVoiceSuggestionJob {
  id: string;
  brandkit_id: string;
  status: "pending" | "running" | "completed" | "failed" | "cancelled";
  progress?: number | null;
  suggestion?: string | null;
  error_message?: string | null;
  cancel_requested: boolean;
  created_at: string;
  started_at?: string | null;
  finished_at?: string | null;
}

const waitFor = (milliseconds: number) => new Promise<void>((resolve) => window.setTimeout(resolve, milliseconds));

export async function pollBrandVoiceSuggestion(
  kitId: string,
  jobId: string,
  options: { maxPolls?: number; intervalMs?: number } = {}
): Promise<BrandVoiceSuggestionJob> {
  const maxPolls = options.maxPolls ?? 75;
  const intervalMs = options.intervalMs ?? 2_000;
  for (let index = 0; index < maxPolls; index += 1) {
    const job = await brandsApi.getVoiceSuggestionJob(kitId, jobId);
    if (["completed", "failed", "cancelled"].includes(job.status)) return job;
    if (index + 1 < maxPolls) await waitFor(intervalMs);
  }
  throw new Error("品牌语气建议仍在处理中，请稍后返回查看；系统不会重复提交。");
}

export const brandsApi = {
  list: (params?: {
    scope_type?: BrandScopeType;
    scope_id?: string;
    workspace_id?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<BrandKitResponse>>("/api/v1/brandkits", { params })
      .then(unwrapData)
      .then(normalizePage),

  listForWorkspace: (workspaceId: string) =>
    contentApi
      .get<BrandKitWorkspaceBundle>(`/api/v1/brandkits/for-workspace/${workspaceId}`)
      .then(unwrapData),

  assetFileUrl: (assetId: string) => `/api/v1/assets/${assetId}/file`,

  get: (kitId: string) =>
    contentApi.get<BrandKitResponse>(`/api/v1/brandkits/${kitId}`).then(unwrapData),

  create: (payload: BrandKitCreate) =>
    contentApi.post<BrandKitResponse>("/api/v1/brandkits", payload).then(unwrapData),

  update: (kitId: string, payload: BrandKitUpdate) =>
    contentApi.patch<BrandKitResponse>(`/api/v1/brandkits/${kitId}`, payload).then(unwrapData),

  delete: (kitId: string) =>
    contentApi.delete(`/api/v1/brandkits/${kitId}`).then(unwrapData),

  colors: (kitId: string) =>
    contentApi.get<BrandKitColor[]>(`/api/v1/brandkits/${kitId}/colors`).then(unwrapData),

  createColor: (kitId: string, payload: { role?: string; hex: string; priority?: number }) =>
    contentApi.post<BrandKitColor>(`/api/v1/brandkits/${kitId}/colors`, payload).then(unwrapData),

  updateColor: (kitId: string, colorId: string, payload: { role?: string; hex?: string; priority?: number }) =>
    contentApi.patch<BrandKitColor>(`/api/v1/brandkits/${kitId}/colors/${colorId}`, payload).then(unwrapData),

  deleteColor: (kitId: string, colorId: string) =>
    contentApi.delete(`/api/v1/brandkits/${kitId}/colors/${colorId}`).then(unwrapData),

  fonts: (kitId: string) =>
    contentApi.get<BrandKitFont[]>(`/api/v1/brandkits/${kitId}/fonts`).then(unwrapData),

  createFont: (kitId: string, payload: { role?: string; font_name: string; font_url?: string | null; priority?: number }) =>
    contentApi.post<BrandKitFont>(`/api/v1/brandkits/${kitId}/fonts`, payload).then(unwrapData),

  updateFont: (
    kitId: string,
    fontId: string,
    payload: { role?: string; font_name?: string; font_url?: string | null; priority?: number }
  ) =>
    contentApi.patch<BrandKitFont>(`/api/v1/brandkits/${kitId}/fonts/${fontId}`, payload).then(unwrapData),

  deleteFont: (kitId: string, fontId: string) =>
    contentApi.delete(`/api/v1/brandkits/${kitId}/fonts/${fontId}`).then(unwrapData),

  assetLinks: (kitId: string, pageSize = 100) =>
    contentApi
      .get<PaginatedResponse<BrandKitAssetLink>>(`/api/v1/brandkits/${kitId}/asset-links`, {
        params: { page_size: pageSize },
      })
      .then(unwrapData)
      .then(normalizePage),

  createAssetLink: (
    kitId: string,
    payload: { asset_id: string; role?: string; priority?: number; note?: string | null }
  ) =>
    contentApi.post<BrandKitAssetLink>(`/api/v1/brandkits/${kitId}/asset-links`, payload).then(unwrapData),

  deleteAssetLink: (kitId: string, linkId: string) =>
    contentApi.delete(`/api/v1/brandkits/${kitId}/asset-links/${linkId}`).then(unwrapData),

  setPrimaryAssetLink: (kitId: string, linkId: string) =>
    contentApi.post<BrandKitAssetLink>(`/api/v1/brandkits/${kitId}/asset-links/${linkId}/set-primary`).then(unwrapData),

  suggestVoice: (kitId: string, payload: { url?: string; file?: File }) => {
    const form = new FormData();
    if (payload.url) form.append("url", payload.url);
    if (payload.file) form.append("file", payload.file);
    return contentApi
      .post<{ brand_voice: string }>(`/api/v1/brandkits/${kitId}/suggest-voice`, form, { timeout: 210_000 })
      .then(unwrapData);
  },

  createVoiceSuggestionJob: (kitId: string, payload: { url?: string; file?: File }) => {
    const form = new FormData();
    if (payload.url) form.append("url", payload.url);
    if (payload.file) form.append("file", payload.file);
    return contentApi
      .post<BrandVoiceSuggestionJob>(`/api/v1/brandkits/${kitId}/voice-suggestion-jobs`, form)
      .then(unwrapData);
  },

  getVoiceSuggestionJob: (kitId: string, jobId: string) =>
    contentApi
      .get<BrandVoiceSuggestionJob>(`/api/v1/brandkits/${kitId}/voice-suggestion-jobs/${jobId}`)
      .then(unwrapData),

  cancelVoiceSuggestionJob: (kitId: string, jobId: string) =>
    contentApi
      .post<BrandVoiceSuggestionJob>(`/api/v1/brandkits/${kitId}/voice-suggestion-jobs/${jobId}/cancel`)
      .then(unwrapData),

  deleteVoiceSuggestionJob: (kitId: string, jobId: string) =>
    contentApi
      .delete(`/api/v1/brandkits/${kitId}/voice-suggestion-jobs/${jobId}`)
      .then(unwrapData),

  uploadAsset: (payload: { file: File; scope_type?: string; scope_id?: string; asset_type?: string }) => {
    const form = new FormData();
    form.append("file", payload.file);
    if (payload.scope_type) form.append("scope_type", payload.scope_type);
    if (payload.scope_id) form.append("scope_id", payload.scope_id);
    if (payload.asset_type) form.append("asset_type", payload.asset_type);
    return contentApi.post<UploadedAsset>("/api/v1/assets/upload", form).then(unwrapData);
  },
};
