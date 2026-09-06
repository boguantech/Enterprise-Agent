import { damApi } from "@/lib/request/dam";

export interface DamScript {
  id: string;
  title: string;
  content: string;
  status: "draft" | "published";
  workspace_id: string;
  created_by: string;
  created_at: string;
  updated_at: string;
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
  title?: string;
  original_filename?: string;
  filename: string;
  file_type: string;
  file_size: number;
  oss_key: string;
  thumbnail_url?: string;
  preview_url?: string;
  folder_name?: string;
  note?: string;
  custom_tags?: string[];
  duration?: number;
  resolution?: string;
  upload_status: "pending" | "uploading" | "completed" | "failed";
  workspace_id: string;
  uploaded_by: string;
  created_at: string;
  metadata?: Record<string, any>;
}

export interface DamReviewTask {
  id: string;
  target_type: "script" | "proposal" | "media";
  target_id: string;
  status: "pending" | "approved" | "rejected";
  reviewer_id?: string;
  review_comment?: string;
  reject_reason?: string;
  workspace_id: string;
  created_at: string;
  updated_at: string;
}

export interface DamVideo {
  id: string;
  title: string;
  oss_key: string;
  thumbnail_url?: string;
  duration: number;
  resolution: string;
  file_size: number;
  status: "processing" | "completed" | "failed";
  workspace_id: string;
  created_by: string;
  created_at: string;
  metadata?: Record<string, any>;
}

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page?: number;
  page_size?: number;
}

/**
 * DAM API Service
 * 封装所有 DAM 域的 API 调用
 */
export const damService = {
  // ========== Scripts (C-03/C-04 接口) ==========

  /**
   * C-03: 获取已发布脚本列表
   */
  async getPublishedScripts(params: {
    workspace_id: string;
    limit?: number;
    offset?: number;
  }): Promise<PaginatedResponse<DamScript>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get(`/api/v1/dam/${workspace_id}/scripts`, { params: query });
    return response.data;
  },

  /**
   * C-04: 获取单个脚本详情
   */
  async getScriptDetail(workspaceId: string, scriptId: string): Promise<DamScript> {
    const response = await damApi.get(`/api/v1/dam/${workspaceId}/scripts/${scriptId}`);
    return response.data.data;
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
  }): Promise<PaginatedResponse<DamMedia>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get(`/api/v1/dam/${workspace_id}/media`, { params: query });
    return response.data;
  },

  /**
   * 上传素材
   */
  async uploadMedia(file: File, metadata: {
    workspace_id: string;
    folder_id?: string;
  }): Promise<DamMedia> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("workspace_id", metadata.workspace_id);
    if (metadata.folder_id) {
      formData.append("folder_id", metadata.folder_id);
    }

    const response = await damApi.post("/api/v1/dam/media/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return response.data.data;
  },

  /**
   * 删除素材
   */
  async deleteMedia(workspaceId: string, mediaId: string): Promise<void> {
    await damApi.delete(`/api/v1/dam/${workspaceId}/media/${mediaId}`);
  },

  // ========== Review Tasks (审核任务) ==========

  /**
   * 获取审核任务列表
   */
  async getReviewTasks(params: {
    workspace_id: string;
    status?: "pending" | "approved" | "rejected";
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<DamReviewTask>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get(`/api/v1/dam/${workspace_id}/review-tasks`, { params: query });
    return response.data;
  },

  /**
   * 审核通过
   */
  async approveReviewTask(workspaceId: string, taskId: string, comment?: string): Promise<void> {
    await damApi.post(`/api/v1/dam/${workspaceId}/review-tasks/${taskId}/review`, {
      action: "approve", review_comment: comment,
    });
  },

  /**
   * 审核驳回
   */
  async rejectReviewTask(workspaceId: string, taskId: string, reason: string): Promise<void> {
    await damApi.post(`/api/v1/dam/${workspaceId}/review-tasks/${taskId}/review`, {
      action: "reject", reject_reason: reason,
    });
  },

  // ========== Videos (成片管理) ==========

  /**
   * 获取成片列表
   */
  async getVideoList(params: {
    workspace_id: string;
    page?: number;
    page_size?: number;
    status?: string;
  }): Promise<PaginatedResponse<DamVideo>> {
    const { workspace_id, ...query } = params;
    const response = await damApi.get(`/api/v1/dam/${workspace_id}/videos`, { params: query });
    return response.data;
  },

  /**
   * 获取成片详情
   */
  async getVideoDetail(workspaceId: string, videoId: string): Promise<DamVideo> {
    const response = await damApi.get(`/api/v1/dam/${workspaceId}/videos/${videoId}`);
    return response.data.data;
  },

  /**
   * 删除成片
   */
  async deleteVideo(workspaceId: string, videoId: string): Promise<void> {
    await damApi.delete(`/api/v1/dam/${workspaceId}/videos/${videoId}`);
  },
};
