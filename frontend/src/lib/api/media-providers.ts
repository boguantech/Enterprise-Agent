import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";

export type MediaProviderName = string;

export interface MediaProviderConfig {
  id: string;
  provider: string;
  label: string;
  has_credentials: boolean;
  credential_keys: string[];
  defaults: {
    avatar_id?: string | null;
    voice_id?: string | null;
    aspect_ratio?: "portrait" | "landscape" | "square" | null;
  };
  is_active: boolean;
}

export interface AvatarItem {
  id: string;
  name?: string | null;
  display_name?: string | null;
  preview_url?: string | null;
  thumbnail_url?: string | null;
  gender?: string | null;
  aspect_ratio?: string | null;
  tags?: string[];
  extras?: Record<string, unknown>;
}

export interface VoiceItem {
  id: string;
  name?: string | null;
  display_name?: string | null;
  gender?: string | null;
  language?: string | null;
  preview_url?: string | null;
  tags?: string[];
  extras?: Record<string, unknown>;
}

export interface TagCategory {
  key?: string;
  label?: string;
  values?: Array<Record<string, unknown>>;
}

export interface MediaProviderPayload {
  provider: MediaProviderName;
  label: string;
  credentials: Record<string, string>;
  defaults?: MediaProviderConfig["defaults"];
}

export const mediaProvidersApi = {
  list: () => contentApi.get<MediaProviderConfig[]>("/api/v1/media-providers").then(unwrapData),
  create: (payload: MediaProviderPayload) =>
    contentApi.post<MediaProviderConfig>("/api/v1/media-providers", payload).then(unwrapData),
  update: (id: string, payload: Partial<MediaProviderPayload>) =>
    contentApi.put<MediaProviderConfig>(`/api/v1/media-providers/${id}`, payload).then(unwrapData),
  delete: (id: string) => contentApi.delete<void>(`/api/v1/media-providers/${id}`).then(unwrapData),
  activate: (id: string) => contentApi.post<MediaProviderConfig>(`/api/v1/media-providers/${id}/activate`).then(unwrapData),
  validate: (provider: MediaProviderName, credentials: Record<string, string>) =>
    contentApi.post<{ ok: boolean }>("/api/v1/media-providers/validate", { provider, credentials }).then(unwrapData),

  avatars: (configId: string, params?: { sort?: "latest" | "hottest" | "default" }) =>
    contentApi.get<AvatarItem[]>(`/api/v1/media-providers/${configId}/avatars`, { params }).then(unwrapData),

  voices: (configId: string) =>
    contentApi.get<VoiceItem[]>(`/api/v1/media-providers/${configId}/voices`).then(unwrapData),

  avatarTags: (configId: string) =>
    contentApi.get<TagCategory[]>(`/api/v1/media-providers/${configId}/avatar-tags`).then(unwrapData),

  voiceTags: (configId: string) =>
    contentApi.get<TagCategory[]>(`/api/v1/media-providers/${configId}/voice-tags`).then(unwrapData),

  previewVoice: (configId: string, voiceId: string, text: string) =>
    contentApi
      .post<{ audio_url: string }>(`/api/v1/media-providers/${configId}/voices/${encodeURIComponent(voiceId)}/preview`, { text })
      .then(unwrapData),
};
