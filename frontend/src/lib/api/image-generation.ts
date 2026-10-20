import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type ApiRecord, type PaginatedResponse } from "./types";

export interface ImageJobResponse {
  id: string;
  offer_id?: string | null;
  creation_id?: string | null;
  brandkit_id?: string | null;
  parent_job_id?: string | null;
  status: string;
  mode?: string | null;
  provider?: string | null;
  provider_config_id?: string | null;
  template_id?: string | null;
  prompt?: string | null;
  brief?: string | null;
  params?: ApiRecord | null;
  image_url?: string | null;
  preview_url?: string | null;
  progress?: number | null;
  error_message?: string | null;
  metadata_json?: ApiRecord | null;
  started_at?: string | null;
  finished_at?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface PosterJobCreate {
  offer_id: string;
  template_id: string;
  selling_point: string;
  slot_values?: Record<string, string>;
  aspect_ratio?: "9:16" | "1:1" | "3:4" | "4:5";
  qr_url?: string | null;
  qr_asset_uri?: string | null;
}

export interface ReferenceUploadInput {
  upload_id: string;
  role?: "supplemental" | "qr";
  label?: string | null;
  url?: string | null;
}

export interface BriefJobCreate {
  offer_id: string;
  brief: string;
  aspect_ratio?: "9:16" | "1:1" | "16:9" | "4:3" | "3:4" | "4:5";
  reference_asset_ids?: string[];
  extra_asset_ids?: string[];
  extra_uploads?: ReferenceUploadInput[];
  qr_asset_id?: string | null;
  qr_asset_uri?: string | null;
  image_provider_config_id?: string | null;
  image_model_code?: string | null;
}

export interface RefineJobCreate {
  refinement: string;
  config_id?: string | null;
  model_override?: string | null;
}

export interface ArticleCoverJobCreate {
  brief?: string | null;
  aspect_ratio?: string | null;
  platform_id?: string | null;
  asset_ids?: string[];
  extra_json?: ApiRecord | null;
}

export interface TemplateOptionsResponse {
  templates: Array<{
    id: string;
    name: string;
    description?: string | null;
    aspect_ratio?: string | null;
    preview_url?: string | null;
    slots?: Array<ApiRecord>;
  }>;
}

export interface ReferenceUploadResponse {
  upload_id: string;
  url?: string | null;
  file_name?: string | null;
  role?: string | null;
}

export interface ReferenceSuggestionsResponse {
  suggestions: Array<{
    asset_id: string;
    score: number;
    reason: string;
  }>;
}

export interface CoverSuggestionResponse {
  brief?: string | null;
  tags?: string[];
  suggested_asset_ids?: string[];
  aspect_ratio?: string | null;
}

const waitForImageJobPoll = (milliseconds: number) =>
  new Promise<void>((resolve) => setTimeout(resolve, milliseconds));

export interface ImageJobPollOptions {
  maxPolls?: number;
  intervalMs?: number;
  readRetries?: number;
  onUpdate?: (job: ImageJobResponse) => void;
}

export async function pollImageJob(
  jobId: string,
  options: ImageJobPollOptions = {}
): Promise<ImageJobResponse> {
  const maxPolls = options.maxPolls ?? 30;
  const intervalMs = options.intervalMs ?? 5_000;
  const readRetries = Math.max(1, options.readRetries ?? 3);
  let latestJob: ImageJobResponse | null = null;
  for (let index = 0; index < maxPolls; index += 1) {
    let job: ImageJobResponse | null = null;
    let lastError: unknown;
    for (let retry = 0; retry < readRetries; retry += 1) {
      try {
        job = await imageGenerationApi.get(jobId);
        break;
      } catch (error) {
        lastError = error;
        if (retry + 1 < readRetries) await waitForImageJobPoll(Math.min(intervalMs, 2_000) * (retry + 1));
      }
    }
    if (!job) throw lastError ?? new Error("图片任务状态读取失败，请稍后刷新");
    latestJob = job;
    options.onUpdate?.(job);
    if (job.status === "completed" || job.status === "failed") return job;
    if (index + 1 < maxPolls) await waitForImageJobPoll(intervalMs);
  }
  // Keep the durable placeholder visible. The caller can refresh and resume
  // polling without submitting a duplicate upstream task.
  if (latestJob) return latestJob;
  throw new Error("图片任务仍在处理中，请稍后返回查看；系统不会重复提交。");
}

export const imageGenerationApi = {
  templates: (params?: { lang?: string }) =>
    contentApi.get<TemplateOptionsResponse>("/api/v1/image-templates", { params }).then(unwrapData),

  list: (params?: {
    offer_id?: string | null;
    creation_id?: string | null;
    status?: string | null;
    page?: number;
    page_size?: number;
  }) =>
    contentApi
      .get<PaginatedResponse<ImageJobResponse>>("/api/v1/image-jobs", { params })
      .then(unwrapData)
      .then(normalizePage),

  get: (jobId: string) =>
    contentApi.get<ImageJobResponse>(`/api/v1/image-jobs/${jobId}`).then(unwrapData),

  createPoster: (payload: PosterJobCreate) =>
    contentApi.post<ImageJobResponse>("/api/v1/image-jobs", payload).then(unwrapData),

  createBrief: (payload: BriefJobCreate) =>
    // The brief flow submits to the provider and waits for the image in the
    // same request (measured ~50s against the async image vendor), so the 15s
    // client default aborted jobs the server was still completing.
    contentApi.post<ImageJobResponse>("/api/v1/image-jobs/brief", payload, { timeout: 300000 }).then(unwrapData),

  delete: (jobId: string) =>
    contentApi.delete(`/api/v1/image-jobs/${jobId}`).then(unwrapData),

  refine: (jobId: string, payload: RefineJobCreate) =>
    contentApi.post<ImageJobResponse>(`/api/v1/image-jobs/${jobId}/refine`, payload, { timeout: 300000 }).then(unwrapData),

  lineage: (jobId: string) =>
    contentApi.get<ImageJobResponse[]>(`/api/v1/image-jobs/${jobId}/lineage`).then(unwrapData),

  referenceUpload: (payload: { file: File; offer_id: string; role?: string }) => {
    const form = new FormData();
    form.append("file", payload.file);
    form.append("offer_id", payload.offer_id);
    if (payload.role) form.append("role", payload.role);
    return contentApi.post<ReferenceUploadResponse>("/api/v1/image-jobs/reference-upload", form).then(unwrapData);
  },

  deleteReferenceUpload: (payload: { offer_id: string; upload_id: string }) =>
    contentApi.delete("/api/v1/image-jobs/reference-upload", { params: payload }).then(unwrapData),

  suggestReferences: (payload: { offer_id: string; brief: string; limit?: number }) =>
    contentApi.post<ReferenceSuggestionsResponse>("/api/v1/image-jobs/suggest-references", payload).then(unwrapData),

  generateCover: (creationId: string, payload: ArticleCoverJobCreate) =>
    contentApi.post<ImageJobResponse>(`/api/v1/creations/${creationId}/cover`, payload).then(unwrapData),

  suggestCover: (creationId: string, params?: { platform_id?: string | null }) =>
    contentApi.get<CoverSuggestionResponse>(`/api/v1/creations/${creationId}/cover/suggest`, { params, timeout: 120000 }).then(unwrapData),

  uploadReference: (payload: { file: File; offer_id: string; role?: string }) =>
    imageGenerationApi.referenceUpload(payload),

  createArticleCover: (creationId: string, payload: ArticleCoverJobCreate) =>
    imageGenerationApi.generateCover(creationId, payload),

  createArticleCoverAndWait: async (
    creationId: string,
    payload: ArticleCoverJobCreate,
    options: ImageJobPollOptions = {}
  ) => {
    const submitted = await imageGenerationApi.generateCover(creationId, payload);
    options.onUpdate?.(submitted);
    if (submitted.status === "completed" || submitted.status === "failed") return submitted;
    return pollImageJob(submitted.id, options);
  },

  suggestArticleCover: (creationId: string, params?: { platform_id?: string | null }) =>
    imageGenerationApi.suggestCover(creationId, params),
};
