import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type NormalizedPage, type PaginatedResponse } from "./types";

export interface AccountResponse {
  id: string;
  email: string;
  is_active: boolean;
  content_role: "none" | "super_admin" | "workspace_admin" | "content_user";
  access: "content" | "dam" | "both";
  is_global_admin: boolean;
  dam_binding_status: "unbound" | "disabled" | "unverified" | "verified";
  /** Concrete role from the DAM projection; null when there is no DAM side. */
  dam_role: DamRole | null;
  workspace_id: string | null;
  quota_policy_id: string | null;
}

export type DamRole =
  | "dam_admin"
  | "dam_operator"
  | "dam_editor"
  | "dam_copywriter"
  | "dam_downloader";

export interface AccountCreateRequest {
  email: string;
  password: string;
  workspace_id: string;
  content_role?: "super_admin" | "workspace_admin" | "content_user";
  access: "content" | "dam" | "both";
  /** Required when access === "dam"; optional override when access === "both". */
  dam_role?: DamRole;
  quota_policy_id?: string | null;
}

export interface AccountUpdateRequest {
  workspace_id?: string | null;
  is_active?: boolean;
  content_role?: "none" | "super_admin" | "workspace_admin" | "content_user";
  quota_policy_id?: string | null;
}

export const adminApi = {
  listAccounts: () => contentApi.get<AccountResponse[]>("/api/v1/admin/accounts").then(unwrapData),
  createAccount: (payload: AccountCreateRequest) =>
    contentApi.post<AccountResponse>("/api/v1/admin/accounts", payload).then(unwrapData),
  updateAccount: (accountId: string, payload: AccountUpdateRequest) =>
    contentApi.patch<AccountResponse>(`/api/v1/admin/accounts/${accountId}`, payload).then(unwrapData),
  resetPassword: (accountId: string, password: string) =>
    contentApi.post<AccountResponse>(`/api/v1/admin/accounts/${accountId}/reset-password`, { password }).then(unwrapData),
  deactivateAccount: (accountId: string) =>
    contentApi.delete<AccountResponse>(`/api/v1/admin/accounts/${accountId}`).then(unwrapData),
};

// ── Governance surfaces (global-admin-only) ──────────────────────────────────
//
// Six endpoints behind the 治理 tab. All of them stay `require_global_admin_user`
// on the server; a Workspace administrator gets 403 and the tab does not expose
// a fallback. Provider responses carry no credential value nor credential key
// names (the server redacts them), and audit summaries are redacted server-side.

export interface ProviderAuthorizationResponse {
  id: string;
  provider_kind: string;
  provider_config_id: string;
  workspace_id: string;
  capability_scope: string[] | null;
  is_active: boolean;
  revoked_at: string | null;
  reason: string | null;
}

export interface ProviderAuthorizationCreate {
  provider_kind: "llm" | "media";
  provider_config_id: string;
  workspace_id: string;
  capability_scope?: string[];
  reason?: string | null;
}

export interface ProviderConfigResponse {
  id: string;
  provider_kind: string;
  provider_code: string;
  label: string;
  display_name_internal: string | null;
  has_credentials: boolean;
  defaults: Record<string, unknown>;
  is_active: boolean;
  is_internal_only: boolean;
}

export interface ProviderConfigCreate {
  provider_kind: string;
  provider_code: string;
  label: string;
  display_name_internal?: string | null;
  credentials: Record<string, string>;
  defaults?: Record<string, unknown>;
  is_active?: boolean;
}

export interface ProviderConfigUpdate {
  provider_kind?: string;
  provider_code?: string;
  label?: string;
  display_name_internal?: string | null;
  credentials?: Record<string, string>;
  defaults?: Record<string, unknown>;
  is_active?: boolean;
  is_internal_only?: boolean;
}

export interface CapabilityPresetCreate {
  capability: string;
  preset_name: string;
  provider_config_id?: string | null;
  quota_policy_id?: string | null;
  model_code?: string | null;
  voice_id?: string | null;
  is_default?: boolean;
  is_active?: boolean;
}

export type CapabilityPresetUpdate = Partial<Omit<CapabilityPresetCreate, "capability">>;

export interface CapabilityPresetResponse {
  id: string;
  capability: string;
  preset_name: string;
  provider_config_id: string | null;
  quota_policy_id: string | null;
  model_code: string | null;
  voice_id: string | null;
  is_default: boolean;
  is_active: boolean;
}

export interface QuotaPolicyCreate {
  name: string;
  daily_image_requests?: number | null;
  daily_video_requests?: number | null;
  daily_tts_characters?: number | null;
  max_concurrent_jobs?: number | null;
  is_active?: boolean;
}

export type QuotaPolicyUpdate = Partial<QuotaPolicyCreate>;

export interface QuotaPolicyResponse {
  id: string;
  name: string;
  daily_image_requests: number | null;
  daily_video_requests: number | null;
  daily_tts_characters: number | null;
  max_concurrent_jobs: number | null;
  is_active: boolean;
}

export interface UsageEventResponse {
  id: string;
  account_id: string | null;
  workspace_id: string | null;
  capability: string;
  preset_id: string | null;
  provider_code: string | null;
  model_code: string | null;
  request_units: number;
  output_units: number;
  status: string;
  error_code: string | null;
  object_type: string | null;
  object_id: string | null;
  usage_ref: string | null;
  detail_json: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
}

export interface ContentAuditRecordResponse {
  id: string;
  account_id: string | null;
  workspace_id: string | null;
  capability: string | null;
  object_type: string;
  object_id: string | null;
  status: string;
  /** Server-redacted: never carries an internal storage path. */
  request_summary: string | null;
  /** Server-redacted: never carries an internal storage path. */
  output_summary: string | null;
  moderation_flags: Record<string, unknown> | null;
  operator_notes: string | null;
  created_at: string;
}

export interface GovernanceListParams {
  page?: number;
  page_size?: number;
  account_id?: string;
  workspace_id?: string;
  capability?: string;
}

function governanceQuery(params?: GovernanceListParams) {
  if (!params) return undefined;
  const query: Record<string, string | number> = {};
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    query[key] = value as string | number;
  }
  return query;
}

export const governanceApi = {
  listProviderAuthorizations: (params?: {
    provider_kind?: string;
    provider_config_id?: string;
    workspace_id?: string;
  }) =>
    contentApi
      .get<ProviderAuthorizationResponse[]>("/api/v1/admin/provider-authorizations", {
        params: governanceQuery(params),
      })
      .then(unwrapData),
  createProviderAuthorization: (payload: ProviderAuthorizationCreate) =>
    contentApi
      .post<ProviderAuthorizationResponse>("/api/v1/admin/provider-authorizations", payload)
      .then(unwrapData),
  revokeProviderAuthorization: (authorizationId: string, reason?: string) =>
    contentApi
      .post<ProviderAuthorizationResponse>(
        `/api/v1/admin/provider-authorizations/${authorizationId}/revoke`,
        { reason: reason ?? null }
      )
      .then(unwrapData),

  listProviders: () =>
    contentApi.get<ProviderConfigResponse[]>("/api/v1/admin/providers").then(unwrapData),
  createProvider: (payload: ProviderConfigCreate) =>
    contentApi.post<ProviderConfigResponse>("/api/v1/admin/providers", payload).then(unwrapData),
  updateProvider: (providerId: string, payload: ProviderConfigUpdate) =>
    contentApi
      .patch<ProviderConfigResponse>(`/api/v1/admin/providers/${providerId}`, payload)
      .then(unwrapData),

  listCapabilityPresets: () =>
    contentApi.get<CapabilityPresetResponse[]>("/api/v1/admin/capability-presets").then(unwrapData),
  createCapabilityPreset: (payload: CapabilityPresetCreate) =>
    contentApi
      .post<CapabilityPresetResponse>("/api/v1/admin/capability-presets", payload)
      .then(unwrapData),
  updateCapabilityPreset: (presetId: string, payload: CapabilityPresetUpdate) =>
    contentApi
      .patch<CapabilityPresetResponse>(`/api/v1/admin/capability-presets/${presetId}`, payload)
      .then(unwrapData),

  listQuotas: () =>
    contentApi.get<QuotaPolicyResponse[]>("/api/v1/admin/quotas").then(unwrapData),
  createQuota: (payload: QuotaPolicyCreate) =>
    contentApi.post<QuotaPolicyResponse>("/api/v1/admin/quotas", payload).then(unwrapData),
  updateQuota: (policyId: string, payload: QuotaPolicyUpdate) =>
    contentApi
      .patch<QuotaPolicyResponse>(`/api/v1/admin/quotas/${policyId}`, payload)
      .then(unwrapData),

  listUsage: (params?: GovernanceListParams): Promise<NormalizedPage<UsageEventResponse>> =>
    contentApi
      .get<PaginatedResponse<UsageEventResponse>>("/api/v1/admin/usage", {
        params: governanceQuery(params),
      })
      .then(unwrapData)
      .then(normalizePage),
  listContentAudit: (
    params?: GovernanceListParams
  ): Promise<NormalizedPage<ContentAuditRecordResponse>> =>
    contentApi
      .get<PaginatedResponse<ContentAuditRecordResponse>>("/api/v1/admin/content-audit", {
        params: governanceQuery(params),
      })
      .then(unwrapData)
      .then(normalizePage),
};
