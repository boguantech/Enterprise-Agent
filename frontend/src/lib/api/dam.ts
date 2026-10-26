import { damApi } from "@/lib/request/dam";
import { isAxiosError } from "axios";

export interface DamScript {
  id?: string;
  publishing_job_id?: string;
  title: string;
  content: string;
  status?: "draft" | "published" | "confirmed" | "pending_review" | "approved" | "rejected" | "archived";
  workspace_id: string;
  created_by: string;
  created_at: string;
  updated_at: string;
  reject_reason?: string;
  review_comment?: string;
  metadata?: {
    shooting_date?: string;
    review_status?: "review" | "approved" | "rejected";
    shooting_status?: "pending" | "shooting" | "done" | "";
    author?: string;
    tags?: string[];
    associated_media_count?: number;
  };
}

export interface DamMedia {
  id: string;
  title: string;
  original_filename: string;
  folder_name: string;
  file_type: string;
  file_size: number;
  mime_type: string;
  checksum: string;
  etag: string;
  resource_version: number;
  availability: "available" | "unavailable" | "deleted";
  custom_tags: string[];
  workspace_id: string;
  created_at: string;
  updated_at: string;
  script_submission_ids: string[];
  tags: Array<{ id: string; value: string; dimension_id: string | null; dimension_name: string | null; source: string; confidence?: number | null }>;
}

export interface DamTagOption {
  id: string;
  dimension_id: string;
  value: string;
  ai_style_prompt: string;
  order: number;
}

export interface DamTagDimension {
  id: string;
  workspace_id: string | null;
  name: string;
  is_system: boolean;
  ai_prompt: string;
  order: number;
  options: DamTagOption[];
}

export interface DamMediaAiTags {
  media_file_id: string;
  status: string;
  attempts: number;
  error: string;
}

export interface DamReviewTask {
  id: string;
  title?: string;
  summary?: string;
  display_title?: string | null;
  display_summary?: string | null;
  origin_actor_id?: string | null;
  target_type: "script" | "proposal" | "media" | "finished_video";
  target_id: string;
  status: "pending_review" | "approved" | "rejected";
  reviewer_id?: string;
  submitted_by_name?: string | null;
  reviewer_name?: string | null;
  source_script_submission_id?: string | null;
  review_comment?: string;
  reject_reason?: string;
  workspace_id: string;
  source_submission_id?: string | null;
  source_domain?: "content" | "dam";
  snapshot_hash?: string;
  snapshot_schema_version?: string | null;
  snapshot_json?: Record<string, unknown>;
  body?: string | null;
  attachment_refs?: Array<{
    ref_type?: string;
    ref_id?: string;
    role?: string;
    filename?: string;
    mime_type?: string;
    size?: number;
    checksum?: string;
    availability?: string;
  }>;
  task_version: number;
  resource_version?: number;
  reviewed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DamVideo {
  id: string;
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
  workspace_id: string;
  reviewed_at?: string | null;
  uploaded_by?: string | null;
  uploader_name?: string | null;
  reviewer_name?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DamUploadTaskPolicy {
  task_id: string;
  status: string;
  storage_key: string;
  expire_at?: string | null;
  upload_url: string;
  fields: Record<string, string>;
}

export interface DamUploadSession {
  key: string;
  workspaceId: string;
  policy?: DamUploadTaskPolicy;
  stored: boolean;
}

export const DAM_UPLOAD_MAX_BYTES = 500 * 1024 * 1024;

/**
 * 上传任务的单对象投影（`GET upload-tasks/{id}` → `DamUploadTaskDetailProjection`）。
 *
 * 创建响应（`DamUploadTaskPolicy`）只携带上传凭据，不含任务的真实落库状态；
 * 续传/重试前一律按 id 复读本投影，SHALL NOT 依赖创建时的返回值。
 * `status` 的已知取值为 `pending` / `ready` / `failed` / `orphaned` / `deleted`。
 */
export interface DamUploadTaskDetail {
  id: string;
  status: string;
  storage_key: string;
  original_filename: string;
  expected_size: number;
  created_at: string;
  expire_at?: string | null;
  relative_path: string;
  media_file_id?: string | null;
  error_message: string;
}

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page?: number;
  page_size?: number;
}

/**
 * 文件夹异步打包任务状态（`media/folders/download-tasks/{id}` 的 data 投影）。
 * 只有 `done` 携带 `download_url` / `expires_in`，只有 `failed` 携带 `error_message`。
 */
export interface DamFolderDownloadTask {
  id: string;
  status: "pending" | "running" | "done" | "failed" | "expired";
  folder_name: string;
  total_files: number;
  total_size: number;
  filename?: string;
  download_url?: string | null;
  expires_in?: number | null;
  error_message?: string;
  created_at?: string;
}

/**
 * `media/folders/download-link` 的响应：创建任务后的凭据。
 * 后端仅实现异步模式（`mode` 恒为 `async`），故 `task_id` 必然存在。
 */
export interface DamFolderDownloadLink {
  mode: "async";
  task_id: string;
  status: string;
  filename: string;
  total_files: number;
  total_size: number;
}

/**
 * DAM API Service
 * 封装所有 DAM 域的 API 调用
 */
export const damService = {
  async createUploadTask(metadata: {
    workspace_id: string;
    filename: string;
    file_size: number;
    content_type?: string;
    resource_type?: "media" | "script" | "scheme" | "finished_video";
    title?: string;
    note?: string;
    folder_name?: string;
    relative_path?: string;
    script_ids?: string[];
  }, idempotencyKey = crypto.randomUUID()): Promise<DamUploadTaskPolicy> {
    const { workspace_id, ...body } = metadata;
    const response = await damApi.post("/api/v1/dam-proxy/upload-tasks", body, {
      params: { workspace_id },
      headers: { "Idempotency-Key": idempotencyKey },
    });
    return response.data.data;
  },

  async confirmUploadTask(workspaceId: string, taskId: string, idempotencyKey = `dam-upload-confirm:${taskId}`): Promise<{ resource_type: string; resource_id?: string | null }> {
    const response = await damApi.post(`/api/v1/dam-proxy/upload-tasks/${taskId}/confirm`, {}, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": idempotencyKey },
    });
    return response.data.data;
  },

  /**
   * 单对象读取：上传任务的真实状态（`upload.get` 投影）。
   *
   * 续传/重试前必须复读一次：创建接口返回的凭据不反映任务在 DAM 侧的落库结果，
   * 只有本投影带 `status` / `media_file_id` / `error_message`。
   */
  async getUploadTask(workspaceId: string, taskId: string): Promise<DamUploadTaskDetail> {
    const response = await damApi.get(`/api/v1/dam-proxy/upload-tasks/${taskId}`, { params: { workspace_id: workspaceId } });
    return response.data.data as DamUploadTaskDetail;
  },

  async renewUploadPolicy(workspaceId: string, taskId: string): Promise<DamUploadTaskPolicy> {
    const response = await damApi.post(`/api/v1/dam-proxy/upload-tasks/${taskId}/policy`, {}, {
      params: { workspace_id: workspaceId }, headers: { "Idempotency-Key": crypto.randomUUID() },
    });
    return response.data.data;
  },

  // ========== Scripts (C-03/C-04 接口) ==========

  /**
   * C-03: 获取已发布脚本列表
   */
  async getPublishedScripts(params: {
    workspace_id: string;
    limit?: number;
    offset?: number;
  }): Promise<PaginatedResponse<DamScript>> {
    const { workspace_id, limit = 50, offset = 0 } = params;
    const response = await damApi.get(`/api/v1/dam-proxy/scripts`, { params: { workspace_id, page: Math.floor(offset / limit) + 1, page_size: limit } });
    const payload = response.data as {
      data?: DamScript[];
      items?: DamScript[];
      total?: number;
      page?: number;
      page_size?: number;
    };
    const rawItems = (payload.data || payload.items || []) as unknown as Array<Record<string, unknown>>;
    const data: DamScript[] = rawItems.map((item) => {
      const snapshot = (item.payload_snapshot || {}) as Record<string, unknown>;
      const metadata = (snapshot.metadata || {}) as DamScript["metadata"];
      return {
        id: String(item.id || item.publishing_job_id || ""),
        publishing_job_id: item.publishing_job_id ? String(item.publishing_job_id) : (item.id ? String(item.id) : undefined),
        title: String(item.title || snapshot.title || "未命名脚本"),
        content: String(item.content || snapshot.content || ""),
        status: "confirmed",
        workspace_id: String(item.workspace_id || workspace_id),
        created_by: String(item.created_by || snapshot.created_by || ""),
        created_at: String(item.created_at || new Date(0).toISOString()),
        updated_at: String(item.updated_at || item.created_at || new Date(0).toISOString()),
        metadata,
      };
    });
    return {
      data,
      total: payload.total || 0,
      page: payload.page,
      page_size: payload.page_size,
    };
  },

  /**
   * C-04: 获取单个脚本详情
   */
  async getScriptDetail(workspaceId: string, scriptId: string): Promise<DamScript> {
    const response = await damApi.get(`/api/v1/dam-proxy/scripts/${scriptId}`, { params: { workspace_id: workspaceId } });
    return response.data.data;
  },

  async listLocalScripts(params: { workspace_id: string; page?: number; page_size?: number; q?: string }): Promise<PaginatedResponse<DamScript>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get("/api/v1/dam-proxy/scripts/local", { params: { workspace_id, ...query } });
    const payload = response.data as PaginatedResponse<DamScript>;
    return { data: payload.data || [], total: payload.total || 0, page: payload.page, page_size: payload.page_size };
  },

  /** Approved sources accepted by both media links and finished-video uploads. */
  async getApprovedScripts(workspaceId: string): Promise<PaginatedResponse<DamScript>> {
    const data: DamScript[] = [];
    for (const source of ["content", "dam"] as const) {
      let page = 1;
      let response: PaginatedResponse<DamScript>;
      do {
        response = source === "content"
          ? await damService.getPublishedScripts({ workspace_id: workspaceId, limit: 100, offset: (page - 1) * 100 })
          : await damService.listLocalScripts({ workspace_id: workspaceId, page, page_size: 100 });
        data.push(...response.data.filter((script) =>
          (source === "content" ? script.status === "confirmed" : script.status === "approved")
          && Boolean(script.publishing_job_id || script.id)
        ));
        page += 1;
      } while (response.data.length > 0 && (page - 1) * 100 < response.total);
    }
    return { data, total: data.length };
  },

  async createLocalScript(workspaceId: string, body: { title: string; content: string }): Promise<DamScript> {
    const response = await damApi.post("/api/v1/dam-proxy/scripts/local", body, { params: { workspace_id: workspaceId }, headers: { "Idempotency-Key": `dam-script:${crypto.randomUUID()}` } });
    return response.data.data;
  },

  async updateLocalScript(workspaceId: string, scriptId: string, body: { title?: string; content?: string }): Promise<DamScript> {
    const response = await damApi.patch(`/api/v1/dam-proxy/scripts/local/${scriptId}`, body, { params: { workspace_id: workspaceId }, headers: { "Idempotency-Key": `dam-script-update:${scriptId}:${crypto.randomUUID()}` } });
    return response.data.data;
  },

  async deleteLocalScript(workspaceId: string, scriptId: string): Promise<void> {
    await damApi.delete(`/api/v1/dam-proxy/scripts/local/${scriptId}`, { params: { workspace_id: workspaceId }, headers: { "Idempotency-Key": `dam-script-delete:${scriptId}` } });
  },

  // ========== Media (素材管理) ==========

  /**
   * 获取素材列表
   */
  async getMediaList(params: {
    workspace_id: string;
    page?: number;
    page_size?: number;
    file_type?: string;
    script_id?: string;
  }): Promise<PaginatedResponse<DamMedia>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get(`/api/v1/dam-proxy/media`, { params: { ...query, workspace_id } });
    const payload = response.data as { data?: DamMedia[]; items?: DamMedia[]; total?: number; page?: number; page_size?: number };
    return { data: payload.data || payload.items || [], total: payload.total || 0, page: payload.page, page_size: payload.page_size };
  },

  async getFolders(params: { workspace_id: string; prefix?: string; page?: number; page_size?: number }): Promise<PaginatedResponse<{ name: string; total_files: number; total_size: number }>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get(`/api/v1/dam-proxy/media/folders`, { params: { ...query, workspace_id } });
    const payload = response.data as PaginatedResponse<{ name: string; total_files: number; total_size: number }>;
    return { data: payload.data || [], total: payload.total || 0, page: payload.page, page_size: payload.page_size };
  },

  async getTagDimensions(params: { workspace_id: string; page?: number; page_size?: number }): Promise<PaginatedResponse<DamTagDimension>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get(`/api/v1/dam-proxy/tag-dimensions`, { params: { ...query, workspace_id } });
    const payload = response.data as PaginatedResponse<DamTagDimension>;
    return { data: payload.data || [], total: payload.total || 0, page: payload.page, page_size: payload.page_size };
  },

  /** 写入素材结构化标签（DAM 侧对 manual 标签做全量替换）。 */
  async saveMediaTags(workspaceId: string, mediaId: string, tagOptionIds: string[], city = ""): Promise<DamMedia> {
    const response = await damApi.patch(
      `/api/v1/dam-proxy/media/${mediaId}/tags`,
      { tag_option_ids: tagOptionIds, city },
      {
        params: { workspace_id: workspaceId },
        headers: { "Idempotency-Key": `dam-media-tags:${mediaId}:${crypto.randomUUID()}` },
      }
    );
    return response.data.data as DamMedia;
  },

  /** 读取素材 AI 视觉打标的真实结果。 */
  async getMediaAiTags(workspaceId: string, mediaId: string): Promise<DamMediaAiTags> {
    const response = await damApi.get(`/api/v1/dam-proxy/media/${mediaId}/ai-tags`, {
      params: { workspace_id: workspaceId },
    });
    return response.data.data as DamMediaAiTags;
  },

  /** 手动重跑 AI 视觉打标（复用既有 worker 领取机制）。 */
  async retryMediaAiTags(workspaceId: string, mediaId: string): Promise<DamMediaAiTags> {
    const response = await damApi.post(`/api/v1/dam-proxy/media/${mediaId}/ai-tags/retry`, undefined, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-media-ai-tags:${mediaId}:${crypto.randomUUID()}` },
    });
    return response.data.data as DamMediaAiTags;
  },

  async createTagDimension(workspaceId: string, body: { name: string; ai_prompt?: string; order?: number; options?: Array<{ value: string; ai_style_prompt?: string; order?: number }> }): Promise<DamTagDimension> {
    const response = await damApi.post(`/api/v1/dam-proxy/tag-dimensions`, body, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-tag-dim:${crypto.randomUUID()}` },
    });
    return response.data.data as DamTagDimension;
  },

  async patchTagDimension(workspaceId: string, dimensionId: string, body: { name?: string; ai_prompt?: string; order?: number }): Promise<DamTagDimension> {
    const response = await damApi.patch(`/api/v1/dam-proxy/tag-dimensions/${dimensionId}`, body, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-tag-dim:${dimensionId}:${crypto.randomUUID()}` },
    });
    return response.data.data as DamTagDimension;
  },

  async deleteTagDimension(workspaceId: string, dimensionId: string): Promise<void> {
    await damApi.delete(`/api/v1/dam-proxy/tag-dimensions/${dimensionId}`, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-tag-dim:${dimensionId}:${crypto.randomUUID()}` },
    });
  },

  async createTagOption(workspaceId: string, dimensionId: string, body: { value: string; ai_style_prompt?: string; order?: number }): Promise<DamTagOption> {
    const response = await damApi.post(`/api/v1/dam-proxy/tag-dimensions/${dimensionId}/options`, body, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-tag-opt:${dimensionId}:${crypto.randomUUID()}` },
    });
    return response.data.data as DamTagOption;
  },

  async patchTagOption(workspaceId: string, dimensionId: string, optionId: string, body: { value?: string; ai_style_prompt?: string; order?: number }): Promise<DamTagOption> {
    const response = await damApi.patch(`/api/v1/dam-proxy/tag-dimensions/${dimensionId}/options/${optionId}`, body, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-tag-opt:${optionId}:${crypto.randomUUID()}` },
    });
    return response.data.data as DamTagOption;
  },

  async deleteTagOption(workspaceId: string, dimensionId: string, optionId: string): Promise<void> {
    await damApi.delete(`/api/v1/dam-proxy/tag-dimensions/${dimensionId}/options/${optionId}`, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-tag-opt:${optionId}:${crypto.randomUUID()}` },
    });
  },

  async linkMediaScripts(workspaceId: string, mediaId: string, scriptIds: string[], idempotencyKey = crypto.randomUUID()): Promise<string[]> {
    const response = await damApi.patch(`/api/v1/dam-proxy/media/${mediaId}/scripts`, {
      script_submission_ids: scriptIds,
    }, { params: { workspace_id: workspaceId }, headers: { "Idempotency-Key": idempotencyKey } });
    return response.data.data.script_submission_ids;
  },

  async getMediaPreviewUrl(workspaceId: string, mediaId: string): Promise<string> {
    const response = await damApi.get(`/api/v1/dam-proxy/media/${mediaId}/preview`, { params: { workspace_id: workspaceId } });
    return response.data.data.url;
  },

  async getMediaDownloadUrl(workspaceId: string, mediaId: string): Promise<string> {
    const response = await damApi.get(`/api/v1/dam-proxy/media/${mediaId}/download`, { params: { workspace_id: workspaceId } });
    return response.data.data.url;
  },

  /**
   * 单对象读取：素材详情（D-04 投影）。
   *
   * 抽屉/详情面 SHALL 用本方法按 id 读取该对象的最新投影，
   * SHALL NOT 复用列表行内快照，也 SHALL NOT 以整表重载代替单对象读取。
   */
  async getMedia(workspaceId: string, mediaId: string): Promise<DamMedia> {
    const response = await damApi.get(`/api/v1/dam-proxy/media/${mediaId}`, { params: { workspace_id: workspaceId } });
    return response.data.data as DamMedia;
  },

  /**
   * 删除素材
   */
  async deleteMedia(workspaceId: string, mediaId: string): Promise<void> {
    await damApi.delete(`/api/v1/dam-proxy/media/${mediaId}`, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-media-delete:${mediaId}` },
    });
  },

  // ========== Review Tasks (审核任务) ==========

  /**
   * 获取审核任务列表
   */
  async getReviewTasks(params: {
    workspace_id: string;
    status?: "pending_review" | "approved" | "rejected";
    target_type?: "script" | "proposal" | "media" | "finished_video";
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<DamReviewTask>> {
    const { workspace_id, status, ...query } = params;
    const response = await damApi.get(`/api/v1/dam-proxy/review-tasks`, { params: { ...query, workspace_id, review_status: status } });
    const payload = response.data as { data?: Array<DamReviewTask & { review_task_id?: string }>; items?: Array<DamReviewTask & { review_task_id?: string }>; total?: number; page?: number; page_size?: number };
    const data = (payload.data || payload.items || []).map((task) => ({
      ...task,
      id: task.id || task.review_task_id || "",
      target_id: task.target_id || task.source_submission_id || "",
      target_type: task.target_type || "script",
    }));
    return { data, total: payload.total || 0, page: payload.page, page_size: payload.page_size };
  },

  async getReviewTaskDetail(workspaceId: string, taskId: string): Promise<DamReviewTask> {
    const response = await damApi.get(`/api/v1/dam-proxy/review-tasks/${taskId}`, { params: { workspace_id: workspaceId } });
    const payload = response.data as { data?: DamReviewTask & { review_task_id?: string } };
    const task = (payload.data || {}) as DamReviewTask & { review_task_id?: string };
    return {
      ...task,
      id: task.id || task.review_task_id || taskId,
      target_id: task.target_id || task.source_submission_id || "",
      target_type: task.target_type || "script",
      workspace_id: task.workspace_id || workspaceId,
      status: task.status || "pending_review",
      created_at: task.created_at || new Date(0).toISOString(),
      updated_at: task.updated_at || task.created_at || new Date(0).toISOString(),
    };
  },

  /**
   * 审核通过
   */
  async approveReviewTask(workspaceId: string, task: Pick<DamReviewTask, "id" | "task_version">, comment = "审核通过"): Promise<void> {
    await damApi.post(`/api/v1/dam-proxy/review-tasks/${task.id}/review`, {
      action: "approve", expected_task_version: task.task_version, review_comment: comment,
    }, { params: { workspace_id: workspaceId } });
  },

  /**
   * 审核驳回
   */
  async rejectReviewTask(workspaceId: string, task: Pick<DamReviewTask, "id" | "task_version">, reason: string): Promise<void> {
    await damApi.post(`/api/v1/dam-proxy/review-tasks/${task.id}/review`, {
      action: "reject", expected_task_version: task.task_version, reject_reason: reason,
    }, { params: { workspace_id: workspaceId } });
  },

  // ========== Videos (成片管理) ==========

  /**
   * 获取成片列表
   */
  async getVideoList(params: {
    workspace_id: string;
    page?: number;
    page_size?: number;
    review_status?: "pending_review" | "approved" | "rejected";
  }): Promise<PaginatedResponse<DamVideo>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get(`/api/v1/dam-proxy/videos`, { params: { ...query, workspace_id } });
    const payload = response.data as { data?: DamVideo[]; items?: DamVideo[]; total?: number; page?: number; page_size?: number };
    return { data: payload.data || payload.items || [], total: payload.total || 0, page: payload.page, page_size: payload.page_size };
  },

  /**
   * 获取成片详情
   */
  async getVideoDetail(workspaceId: string, videoId: string): Promise<DamVideo> {
    const response = await damApi.get(`/api/v1/dam-proxy/videos/${videoId}`, { params: { workspace_id: workspaceId } });
    return response.data.data;
  },

  async getVideoDownloadUrl(workspaceId: string, videoId: string): Promise<string> {
    const response = await damApi.get(`/api/v1/dam-proxy/videos/${videoId}/download`, { params: { workspace_id: workspaceId } });
    return response.data.data.url;
  },

  async getVideoPreviewUrl(workspaceId: string, videoId: string): Promise<string> {
    const response = await damApi.get(`/api/v1/dam-proxy/videos/${videoId}/preview`, { params: { workspace_id: workspaceId } });
    return response.data.data.url;
  },

  async updateVideo(workspaceId: string, videoId: string, body: { title?: string }): Promise<DamVideo> {
    const response = await damApi.patch(`/api/v1/dam-proxy/videos/${videoId}`, body, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-video-update:${videoId}:${crypto.randomUUID()}` },
    });
    return response.data.data as DamVideo;
  },

  // ========== Folder Download Tasks (文件夹异步打包下载) ==========

  /**
   * 创建文件夹异步打包任务。
   *
   * 任意尺寸的文件夹都走异步任务（DAM 没有同步打包器），返回的 task_id
   * 交给轮询接口收敛到终态。
   */
  async createFolderDownload(workspaceId: string, folderName: string): Promise<DamFolderDownloadLink> {
    const response = await damApi.get(`/api/v1/dam-proxy/media/folders/download-link`, {
      params: { workspace_id: workspaceId, folder_name: folderName },
    });
    return response.data.data as DamFolderDownloadLink;
  },

  async getFolderDownloadTask(workspaceId: string, taskId: string): Promise<DamFolderDownloadTask> {
    const response = await damApi.get(`/api/v1/dam-proxy/media/folders/download-tasks/${taskId}`, {
      params: { workspace_id: workspaceId },
    });
    return response.data.data as DamFolderDownloadTask;
  },

  /**
   * 删除成片
   */
  async deleteVideo(workspaceId: string, videoId: string): Promise<void> {
    await damApi.delete(`/api/v1/dam-proxy/videos/${videoId}`, {
      params: { workspace_id: workspaceId },
      headers: { "Idempotency-Key": `dam-video-delete:${videoId}` },
    });
  },
};

/** One task owns create/store/confirm, including retries after a lost response. */
export async function uploadDamFile(
  session: DamUploadSession,
  file: File,
  metadata: Pick<Parameters<typeof damService.createUploadTask>[0], "resource_type" | "title" | "script_ids" | "folder_name" | "relative_path">,
) {
  if (file.size > DAM_UPLOAD_MAX_BYTES) throw new Error("文件超过单文件 500 MiB 上限。");
  if (session.policy) {
    const task = await damService.getUploadTask(session.workspaceId, session.policy.task_id);
    if (task.status === "ready") return;
    if (task.status !== "pending") throw new Error(`上传任务状态为 ${task.status}，请重新选择文件。`);
    if (!session.stored && session.policy.expire_at && Date.parse(session.policy.expire_at) <= Date.now()) {
      session.policy = await damService.renewUploadPolicy(session.workspaceId, session.policy.task_id);
    }
  } else {
    session.policy = await damService.createUploadTask({
      ...metadata, workspace_id: session.workspaceId, filename: file.name,
      file_size: file.size, content_type: file.type,
    }, session.key);
  }
  if (!session.stored) {
    const form = new FormData();
    Object.entries(session.policy.fields).forEach(([key, value]) => form.append(key, value));
    form.append("file", file);
    const response = await fetch(session.policy.upload_url, { method: "POST", body: form });
    if (!response.ok) {
      if (response.status === 413) throw new Error("文件超过上传通道限制（413），请联系管理员核对 500 MiB 文件与 520 MiB 请求上限。");
      if (response.status === 403) {
        const detail = await response.text();
        if (/ExpiredToken|RequestExpired|Policy (?:has )?expired/i.test(detail)) {
          session.policy.expire_at = new Date(0).toISOString();
          throw new Error("上传授权已过期，请重试当前任务以刷新授权。");
        }
        throw new Error("对象存储拒绝上传（403），请检查上传权限。");
      }
      throw new Error(`对象上传失败（${response.status}），请重试当前任务。`);
    }
    session.stored = true;
  }
  try {
    await damService.confirmUploadTask(session.workspaceId, session.policy.task_id);
  } catch (error) {
    if (!isAxiosError(error) || error.response || !["ECONNABORTED", "ETIMEDOUT", "ERR_NETWORK"].includes(error.code ?? "")) throw error;
    const task = await damService.getUploadTask(session.workspaceId, session.policy.task_id);
    if (task.status !== "ready") throw error;
  }
}
