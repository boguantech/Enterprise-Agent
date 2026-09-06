import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";

export interface LLMConfig {
  id: string;
  label: string;
  provider: string;
  has_key: boolean;
  base_url: string;
  model_name: string;
  is_active: boolean;
  is_approved: boolean;
}

export interface LLMConfigPayload {
  label: string;
  provider: string;
  api_key: string;
  base_url: string;
  model_name: string;
  is_approved?: boolean;
}

export interface SceneModelConfig {
  model_type: string;
  model_type_label?: string;
  config_id: string | null;
  config_label?: string | null;
  model_name: string | null;
}

export interface SceneSection {
  scene_key: string;
  label: string;
  icon: string;
  scene_type?: string;
  model_configs: SceneModelConfig[];
}

export interface LLMSceneConfigsResponse {
  sections: SceneSection[];
}

export interface MediaCapabilityConfig {
  capability: string;
  label: string;
  icon: string;
  description: string;
  current_provider_config_id: string | null;
  current_model_code: string | null;
  current_voice_id: string | null;
  options: Array<Record<string, unknown>>;
}

export interface MediaCapabilitiesResponse {
  capabilities: MediaCapabilityConfig[];
}

export type PredictionProfile = "lightgbm_fast" | "lightgbm_persona_accuracy";

export interface PredictionSettingsValues {
  persona_ai_enabled: boolean;
  prediction_profile: PredictionProfile;
}

export interface PredictionSettingsResponse extends PredictionSettingsValues {
  effective: PredictionSettingsValues;
  source: "workspace_override" | "global_default";
  override?: Partial<PredictionSettingsValues> | null;
}

export interface EndpointModelsResponse {
  models: string[];
}

export interface McpTokenResponse {
  id: string;
  label: string;
  token_preview: string;
  created_at: string;
  last_used_at?: string | null;
  workspace_id: string;
  tool_profiles: string[];
  is_active: boolean;
  expires_at?: string | null;
}

export interface McpTokenCreatedResponse extends McpTokenResponse {
  raw_token: string;
}

export const settingsApi = {
  listLLM: () => contentApi.get<LLMConfig[]>("/api/v1/settings/llm").then(unwrapData),
  createLLM: (payload: LLMConfigPayload) => contentApi.post<LLMConfig>("/api/v1/settings/llm", payload).then(unwrapData),
  updateLLM: (id: string, payload: Partial<LLMConfigPayload>) =>
    contentApi.put<LLMConfig>(`/api/v1/settings/llm/${id}`, payload).then(unwrapData),
  deleteLLM: (id: string) => contentApi.delete<void>(`/api/v1/settings/llm/${id}`).then(unwrapData),
  activateLLM: (id: string) => contentApi.post<LLMConfig>(`/api/v1/settings/llm/${id}/activate`).then(unwrapData),
  fetchModels: (payload: { api_key: string; base_url: string; provider: string }) =>
    contentApi
      .post<{ models: string[]; recommended: string }>("/api/v1/settings/llm/fetch-models", payload)
      .then(unwrapData),
  getLLMModels: (configId: string) =>
    contentApi.get<EndpointModelsResponse>(`/api/v1/settings/llm/${configId}/models`).then(unwrapData),
  validateLLM: (payload: { api_key: string; base_url: string; model_name: string; provider: string }) =>
    contentApi.post<{ ok: boolean }>("/api/v1/settings/llm/validate", payload).then(unwrapData),
  getScenes: () => contentApi.get<LLMSceneConfigsResponse>("/api/v1/settings/llm/scenes").then(unwrapData),
  updateScenes: (updates: Array<{ scene_key: string; model_type: string; config_id: string | null; model_name: string | null }>) =>
    contentApi.put<LLMSceneConfigsResponse>("/api/v1/settings/llm/scenes", { updates }).then(unwrapData),
  listMcpTokens: () => contentApi.get<McpTokenResponse[]>("/api/v1/settings/mcp-tokens").then(unwrapData),
  createMcpToken: (payload: { label: string; workspace_id: string; tool_profiles: string[]; expires_at?: string | null }) =>
    contentApi.post<McpTokenCreatedResponse>("/api/v1/settings/mcp-tokens", payload).then(unwrapData),
  deleteMcpToken: (tokenId: string) => contentApi.delete<void>(`/api/v1/settings/mcp-tokens/${tokenId}`).then(unwrapData),
  getMediaCapabilities: () =>
    contentApi.get<MediaCapabilitiesResponse>("/api/v1/settings/media-capabilities").then(unwrapData),
  getPredictionDefaults: () => contentApi.get<PredictionSettingsResponse>("/api/v1/settings/prediction-defaults").then(unwrapData),
  updatePredictionDefaults: (payload: Partial<PredictionSettingsValues>) =>
    contentApi.patch<PredictionSettingsResponse>("/api/v1/settings/prediction-defaults", payload).then(unwrapData),
  getWorkspacePrediction: (workspaceId: string) =>
    contentApi.get<PredictionSettingsResponse>(`/api/v1/workspaces/${workspaceId}/settings/prediction`, {
      headers: { "X-Workspace-ID": workspaceId },
    }).then(unwrapData),
  updateWorkspacePrediction: (workspaceId: string, payload: Partial<PredictionSettingsValues>) =>
    contentApi.patch<PredictionSettingsResponse>(`/api/v1/workspaces/${workspaceId}/settings/prediction`, payload, {
      headers: { "X-Workspace-ID": workspaceId },
    }).then(unwrapData),
  clearWorkspacePrediction: (workspaceId: string) =>
    contentApi.delete<PredictionSettingsResponse>(`/api/v1/workspaces/${workspaceId}/settings/prediction`, {
      headers: { "X-Workspace-ID": workspaceId },
    }).then(unwrapData),
};
