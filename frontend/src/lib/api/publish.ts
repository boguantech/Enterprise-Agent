import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type PaginatedResponse } from "./types";

export interface FeishuConfig {
  id?: string;
  workspace_id?: string;
  app_id: string;
  has_app_secret?: boolean;
  has_bot_verification_token?: boolean;
  is_active: boolean;
}

export interface PublicChannelAuthConfig {
  approval_configured: boolean;
  bot_configured: boolean;
}

export interface PublicChannelRoutingConfig {
  chat_configured: boolean;
  approver_configured: boolean;
}

export interface PublicChannelHealth {
  ok: boolean;
  message?: string | null;
  checked_at?: string | null;
}

export interface PublishChannel {
  id: string;
  workspace_id?: string;
  name: string;
  adapter_type: "feishu_approval" | "feishu_bot" | "wecom_bot" | "telegram_bot" | "discord_webhook";
  role: "review" | "dispatch";
  is_active: boolean;
  endpoint_configured?: boolean;
  auth_config?: PublicChannelAuthConfig | null;
  routing_config?: PublicChannelRoutingConfig | null;
  message_preset?: { health?: PublicChannelHealth | null } | null;
}

export interface FeishuApprovalDefinition {
  approval_code: string;
  approval_name: string;
  form_schema?: Array<Record<string, unknown>>;
  required_field_count?: number;
  requires_node_approver?: boolean;
}

export interface FeishuDirectoryUser {
  open_id?: string | null;
  user_id?: string | null;
  name: string;
  department_ids?: string[];
}

export interface FeishuDirectoryDepartment {
  department_id: string;
  name: string;
}

export interface PublishJob {
  id: string;
  workspace_id: string;
  creation_id: string;
  review_channel_id: string | null;
  dispatch_channel_id?: string | null;
  source_platform_id?: string | null;
  payload_snapshot: Record<string, unknown>;
  review_status: string;
  approval_status: string;
  dispatch_status: string;
  retry_count_review: number;
  retry_count_dispatch: number;
  max_retries: number;
  remote_refs?: Record<string, unknown> | null;
  last_error?: Record<string, unknown> | null;
  review_delivered_at?: string | null;
  confirmed_at?: string | null;
  dispatch_delivered_at?: string | null;
  feishu_approval_instance_code?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublishJobMetricsUpdate {
  published_at?: string | null;
  platform_key?: string | null;
  content_type_key?: string | null;
  snapshot_at?: string | null;
  source: string;
  content_performance?: Record<string, number> | null;
  unavailable_fields?: Record<string, string>;
  source_reference?: string | null;
  evidence_asset_id?: string | null;
  cost?: number | null;
  revenue?: number | null;
  conversions?: number | null;
  currency?: string;
  timezone?: string;
  exchange_rate_to_cny?: number | null;
  attribution_window_days?: 14;
}

export type PublishPlatform = "xiaohongshu" | "wechat_channels" | "wechat_official_account";
export type CreatePlatformAccountPlatform = "xiaohongshu" | "wechat_official_account";
export type PublishMode = "direct" | "draft" | "manual";

export interface PlatformAccount {
  id: string;
  workspace_id: string;
  platform: PublishPlatform;
  account_name: string;
  platform_identity?: string | null;
  is_active: boolean;
  verification_status: "unverified" | "verified" | "expired";
  last_verified_at?: string | null;
  status_message?: string | null;
  legacy_read_only?: boolean;
  created_at: string;
  updated_at: string;
}

export interface PlatformAccountTaskResponse {
  task_run_id: string;
  platform_account_id: string;
  task_type: string;
  task_status: string;
  action: "login" | "verify" | "cleanup";
  status_message?: string | null;
  last_verified_at?: string | null;
  handoff_url?: string | null;
  handoff_expires_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublishLastError {
  error_code?: string | null;
  stage?: string | null;
  message?: string | null;
  retryable?: boolean;
  failed_at?: string | null;
}

export interface ExternalExecutionRef {
  platform: PublishPlatform;
  mode: PublishMode;
  task_id?: string | null;
  task_run_id?: string | null;
  status: "submitted" | "running" | "completed" | "draft_saved" | "local_draft_saved" | "user_confirmed_sent" | "manual_required" | "failed";
  draft_status?: "draft_saved" | "local_draft_saved" | null;
  user_confirmation?: { confirmed_at?: string | null } | null;
  confirmation_scope?: "platform" | "same_profile_local" | null;
  availability?: "available" | "unavailable" | "unknown";
  availability_reason?: string | null;
  public_observation_status?: "not_started" | "running" | "manual_required" | "failed" | "completed";
  status_summary?: string | null;
  evidence_available?: boolean;
  platform_timestamp?: string | null;
  window_started_at?: string | null;
  window_ended_at?: string | null;
  confirmed_at?: string | null;
  executed_at?: string | null;
}

export interface PublishExecutionTaskParams {
  schema_version: "content.publish.external.v1";
  workspace_id: string;
  publishing_job_id: string;
  creation_id: string;
  platform_account_id: string;
  platform: PublishPlatform;
  mode: PublishMode;
  executor_key: string;
  creation_snapshot: Record<string, unknown>;
  assets: Array<Record<string, unknown>>;
  platform_payload?: Record<string, unknown> | null;
  remote_id_required: boolean;
  requested_by_user_id?: string | null;
}

export interface PublishExternalPollTaskParams {
  schema_version: "content.publish.poll.v1";
  workspace_id: string;
  publishing_job_id: string;
  platform_account_id: string;
  platform: PublishPlatform;
  mode: PublishMode;
  draft_remote_id?: string | null;
  local_draft_id?: string | null;
  draft_remote_url?: string | null;
  source_task_run_id?: string | null;
  poll_attempt: number;
  deadline_at: string;
}

export interface PublishMetricsPullTaskParams {
  schema_version: "content.publish.metrics.v1";
  workspace_id: string;
  publishing_job_id: string;
  platform_account_id: string;
  platform: PublishPlatform;
  remote_id: string;
  remote_url?: string | null;
  source: string;
}

export interface ContentPerformanceMetrics {
  [key: string]: unknown;
  views?: number | null;
  sessions?: number | null;
  clicks?: number | null;
  likes?: number | null;
  comments?: number | null;
  shares?: number | null;
  saves?: number | null;
  collects?: number | null;
  follows?: number | null;
  instagram_action_total?: number | null;
  content_engagement_rate?: number | null;
  engagement_rate_context?: Record<string, unknown> | null;
  snapshot_at: string;
  source: string;
  recorded_at: string;
}

export interface PlatformMetricCatalogField {
  key: string;
  label: string;
  synonyms: string[];
  raw_field_aliases: string[];
  value_type: "count" | "decimal" | "percentage" | "currency" | "duration";
  unit: string;
  requiredness: "required_when_visible" | "optional" | "provisional";
  mapping_target?: string | null;
  source_url: string;
  source_date: string;
  confidence: "verified" | "official_page_pending_review" | "provisional";
}

export interface PlatformEngagementRateRule {
  rate_key: string;
  rate_family:
    | "native_rate"
    | "exposure_action_rate"
    | "content_consumption_action_rate"
    | "audience_action_rate";
  rule_version: string;
  numerator_fields: string[];
  denominator_field: string;
  semantic_label_zh: string;
  numerator_label_zh: string;
  denominator_label_zh: string;
  unavailable_reason: string;
  source_url: string;
  source_date: string;
  confidence: "verified" | "product_defined";
}

export interface PlatformMetricsCatalogEntry {
  shipped_label: string;
  canonical_platform: string;
  display_name: string;
  default_content_type: string;
  executor_alias?: string | null;
  draft_supported: boolean;
  metrics_by_content_type: Record<string, PlatformMetricCatalogField[]>;
  rate_rules_by_content_type: Record<string, PlatformEngagementRateRule>;
  unsupported_reason?: string | null;
}

export interface PlatformMetricsCatalogResponse {
  version: "2026-08-10";
  financial_metadata: {
    currency: "ISO-4217";
    timezone: "IANA";
    exchange_rate_target: "CNY";
    attribution_window_days: 14;
  };
  entries: PlatformMetricsCatalogEntry[];
}

export interface PublicContentCandidate {
  public_url: string;
  title?: string | null;
  published_at?: string | null;
  counters: Record<string, number>;
}

export interface PublishingExecutorJob {
  task_run_id: string;
  publishing_job_id: string;
  platform_account_id?: string | null;
  task_status: string;
  platform: PublishPlatform;
  mode: PublishMode;
  platform_status?: ExternalExecutionRef["status"] | null;
  confirmation_scope?: "platform" | "same_profile_local" | null;
  availability?: "available" | "unavailable" | "unknown";
  availability_reason?: string | null;
  public_observation_status?: "not_started" | "running" | "manual_required" | "failed" | "completed";
  public_candidates: PublicContentCandidate[];
  status_message?: string | null;
  evidence_available: boolean;
  platform_timestamp?: string | null;
  window_started_at?: string | null;
  window_ended_at?: string | null;
  confirmed_at?: string | null;
  content_performance?: ContentPerformanceMetrics | null;
  failure_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublishingExecutorCapabilities {
  enabled: boolean;
  real_runner: boolean;
  supported_platforms: PublishPlatform[];
  supported_modes_by_platform: Partial<Record<PublishPlatform, PublishMode[]>>;
  default_mode: PublishMode;
  account_login_tasks_enabled: boolean;
  draft_polling_enabled: boolean;
  metrics_pull_enabled: boolean;
  opencli_configured?: boolean;
  wechatsync_bridge_configured?: boolean;
  profile_root_configured?: boolean;
  browser_handoff_enabled?: boolean;
  browser_handoff_provider?: string | null;
  browser_runtime_configured?: boolean;
  browser_gateway_enabled?: boolean;
  browser_worker_ready?: boolean;
  browser_max_sessions?: number;
  profile_root_writable?: boolean;
  chromium_configured?: boolean;
  novnc_assets_ready?: boolean;
  draft_only_product?: boolean;
}

export interface DamIntegrationStatus {
  mode: "compat" | "real";
  ready: boolean;
  review_submission_enabled: boolean;
  media_reference_enabled: boolean;
  finished_video_enabled: boolean;
  status_message: string;
}

export interface DamResponseMeta {
  request_id: string;
  correlation_id: string;
  contract_version: "dam-content.v1";
}

export interface DamFinishedVideo {
  id: string;
  workspace_id: string;
  title: string;
  original_filename: string;
  mime_type: string;
  file_size: number;
  checksum: string;
  etag: string;
  source_script_submission_id: string;
  source_script_snapshot_hash: string;
  review_task_id: string;
  review_status: "pending_review" | "approved" | "rejected";
  availability: "available" | "unavailable" | "deleted";
  resource_version: number;
  reviewed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DamListResponse<T> {
  data: T[];
  total: number;
  page: number;
  page_size: number;
  meta: DamResponseMeta;
}

export const publishApi = {
  getFeishuConfig: (workspaceId: string) =>
    contentApi.get<FeishuConfig>("/api/v1/publish/feishu-config", { params: { workspace_id: workspaceId } }).then(unwrapData),
  saveFeishuConfig: (payload: Record<string, unknown>) =>
    contentApi.put<FeishuConfig>("/api/v1/publish/feishu-config", payload).then(unwrapData),
  listChannels: (workspaceId: string) =>
    contentApi.get<PublishChannel[]>("/api/v1/publish/channels", { params: { workspace_id: workspaceId } }).then(unwrapData),
  createChannel: (payload: Record<string, unknown>) =>
    contentApi.post<PublishChannel>("/api/v1/publish/channels", payload).then(unwrapData),
  updateChannel: (id: string, payload: Record<string, unknown>) =>
    contentApi.patch<PublishChannel>(`/api/v1/publish/channels/${id}`, payload).then(unwrapData),
  deleteChannel: (id: string) => contentApi.delete<void>(`/api/v1/publish/channels/${id}`).then(unwrapData),
  checkChannel: (id: string) =>
    contentApi.post<{ ok: boolean; message?: string }>(`/api/v1/publish/channels/${id}/check`).then(unwrapData),
  listApprovals: (workspaceId: string) =>
    contentApi
      .get<FeishuApprovalDefinition[]>("/api/v1/publish/feishu/approvals", { params: { workspace_id: workspaceId } })
      .then(unwrapData),
  listUsers: (workspaceId: string) =>
    contentApi
      .get<FeishuDirectoryUser[]>("/api/v1/publish/feishu/users", { params: { workspace_id: workspaceId, page_size: 50 } })
      .then(unwrapData),
  listDepartments: (workspaceId: string) =>
    contentApi
      .get<FeishuDirectoryDepartment[]>("/api/v1/publish/feishu/departments", {
        params: { workspace_id: workspaceId, page_size: 50 },
      })
      .then(unwrapData),
  listJobs: (params: {
    workspace_id: string;
    status_bucket?: string | null;
    q?: string | null;
    source_platform_id?: string | null;
    platform?: string | null;
    content_type?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<PublishJob>>("/api/v1/publish/jobs", { params })
      .then(unwrapData)
      .then(normalizePage),
  createJob: (payload: {
    workspace_id: string;
    creation_id: string;
    review_channel_id: string;
    dispatch_channel_id?: string | null;
  }) => contentApi.post<PublishJob>("/api/v1/publish/jobs", payload).then(unwrapData),
  getJob: (id: string) => contentApi.get<PublishJob>(`/api/v1/publish/jobs/${id}`).then(unwrapData),
  confirmJob: (id: string) => contentApi.post<PublishJob>(`/api/v1/publish/jobs/${id}/confirm`).then(unwrapData),
  rejectJob: (id: string) => contentApi.post<PublishJob>(`/api/v1/publish/jobs/${id}/reject`).then(unwrapData),
  retryJob: (id: string) => contentApi.post<PublishJob>(`/api/v1/publish/jobs/${id}/retry`).then(unwrapData),
  getDamIntegrationStatus: (workspaceId: string) =>
    contentApi
      .get<DamIntegrationStatus>("/api/v1/publish/dam-integration-status", {
        params: { workspace_id: workspaceId },
      })
      .then(unwrapData),
  listFinishedVideos: (params: { workspace_id: string; q?: string | null; page?: number; page_size?: number }) =>
    contentApi
      .get<DamListResponse<DamFinishedVideo>>("/api/v1/publish/finished-videos", { params })
      .then(unwrapData),
  getFinishedVideo: (videoId: string, workspaceId: string) =>
    contentApi
      .get<{ data: DamFinishedVideo; meta: DamResponseMeta }>(
        `/api/v1/publish/finished-videos/${videoId}`,
        { params: { workspace_id: workspaceId } },
      )
      .then(unwrapData),
  createJobFromFinishedVideo: (videoId: string, workspaceId: string) =>
    contentApi
      .post<PublishJob>(
        "/api/v1/publish/jobs/from-dam-finished-video",
        { video_id: videoId },
        { params: { workspace_id: workspaceId } },
      )
      .then(unwrapData),
  updateJobMetrics: (id: string, payload: PublishJobMetricsUpdate) =>
    contentApi.patch<PublishJob>(`/api/v1/publishing-jobs/${id}/metrics`, payload).then(unwrapData),
  confirmJobSent: (id: string) =>
    contentApi.post<PublishJob>(`/api/v1/publishing-jobs/${id}/confirm-sent`).then(unwrapData),
  listPlatformAccounts: (params: { workspace_id?: string; platform?: PublishPlatform; is_active?: boolean }) =>
    contentApi.get<PlatformAccount[]>("/api/v1/platform-accounts", { params }).then(unwrapData),
  /**
   * Single-object read for one platform account. Detail surfaces must call this
   * instead of filtering `listPlatformAccounts` — a list page is not a detail.
   */
  getPlatformAccount: (id: string) =>
    contentApi.get<PlatformAccount>(`/api/v1/platform-accounts/${id}`).then(unwrapData),
  createPlatformAccount: (payload: { platform: CreatePlatformAccountPlatform; account_name: string }) =>
    contentApi.post<PlatformAccount>("/api/v1/platform-accounts", payload).then(unwrapData),
  updatePlatformAccount: (id: string, payload: { account_name: string }) =>
    contentApi.patch<PlatformAccount>(`/api/v1/platform-accounts/${id}`, payload).then(unwrapData),
  deletePlatformAccount: (id: string) =>
    contentApi.delete<PlatformAccountTaskResponse>(`/api/v1/platform-accounts/${id}`).then(unwrapData),
  enablePlatformAccount: (id: string) =>
    contentApi.post<{ id: string; is_active: boolean }>(`/api/v1/platform-accounts/${id}/enable`).then(unwrapData),
  disablePlatformAccount: (id: string) =>
    contentApi.post<{ id: string; is_active: boolean }>(`/api/v1/platform-accounts/${id}/disable`).then(unwrapData),
  probeBrowserGateway: () =>
    contentApi.get<{ ready: boolean }>("/api/v1/platform-accounts/browser-gateway/probe").then(unwrapData),
  loginPlatformAccount: (id: string) =>
    contentApi.post<PlatformAccountTaskResponse>(`/api/v1/platform-accounts/${id}/login`).then(unwrapData),
  verifyPlatformAccount: (id: string) =>
    contentApi.post<PlatformAccountTaskResponse>(`/api/v1/platform-accounts/${id}/verify`).then(unwrapData),
  getPlatformAccountTask: (taskRunId: string) =>
    contentApi.get<PlatformAccountTaskResponse>(`/api/v1/platform-accounts/tasks/${taskRunId}`).then(unwrapData),
  getExecutorCapabilities: () =>
    contentApi.get<PublishingExecutorCapabilities>("/api/v1/publishing-executors/capabilities").then(unwrapData),
  getMetricsCatalog: () =>
    contentApi.get<PlatformMetricsCatalogResponse>("/api/v1/publishing-executors/metrics-catalog").then(unwrapData),
  submitExecutorJob: (payload: { publishing_job_id: string; platform_account_id: string; mode: PublishMode; scheduled_at?: string | null }) =>
    contentApi.post<PublishingExecutorJob>("/api/v1/publishing-executors/jobs", payload).then(unwrapData),
  getExecutorJob: (taskRunId: string) =>
    contentApi.get<PublishingExecutorJob>(`/api/v1/publishing-executors/jobs/${taskRunId}`).then(unwrapData),
  deleteJob: (id: string) => contentApi.delete<void>(`/api/v1/publish/jobs/${id}`).then(unwrapData),

  returnContent: (jobId: string, target: "asset_library" | "knowledge") =>
    contentApi
      .post<{ asset_library_resource_id: string; knowledge_item_id: string | null }>(
        `/api/v1/publish/jobs/${jobId}/return`,
        { publishing_job_id: jobId },
        { params: { target } },
      )
      .then(unwrapData),
};
