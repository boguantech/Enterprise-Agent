import { contentApi } from "@/lib/request";
import { contentApiStream } from "@/lib/request/stream";
import { unwrapData } from "./http";
import type { KnowledgeItemCreate, KnowledgeItemResponse } from "./knowledge";
import { normalizePage, type ApiRecord, type PaginatedResponse } from "./types";

export type OfferType = "product" | "service" | "bundle" | "solution";
export type OfferModel =
  | "physical_product"
  | "digital_product"
  | "local_service"
  | "professional_service"
  | "package"
  | "solution";

export interface OfferResponse {
  id: string;
  workspace_id: string;
  name: string;
  offer_type: OfferType | string;
  offer_model?: OfferModel | string | null;
  description?: string | null;
  positioning?: string | null;
  target_audience_json?: ApiRecord | unknown[] | null;
  target_scenarios_json?: ApiRecord | unknown[] | null;
  core_selling_points_json?: ApiRecord | unknown[] | null;
  objections_json?: ApiRecord | unknown[] | null;
  proofs_json?: ApiRecord | unknown[] | null;
  pricing_info_json?: ApiRecord | unknown[] | null;
  locale: string;
  status: string;
  primary_objective?: string | null;
  secondary_objectives_json?: ApiRecord | unknown[] | null;
  conv_value_cny?: number | null;
  platform_budget_json?: ApiRecord | null;
  learning_rate_gamma?: number | null;
  platform_target_roi_json?: ApiRecord | null;
  created_at: string;
  updated_at: string;
}

export interface OfferCreate {
  workspace_id: string;
  name: string;
  offer_type?: OfferType;
  offer_model?: OfferModel | null;
  description?: string | null;
  positioning?: string | null;
  target_audience_json?: ApiRecord | unknown[] | null;
  target_scenarios_json?: ApiRecord | unknown[] | null;
  core_selling_points_json?: ApiRecord | unknown[] | null;
  objections_json?: ApiRecord | unknown[] | null;
  proofs_json?: ApiRecord | unknown[] | null;
  pricing_info_json?: ApiRecord | unknown[] | null;
  locale?: string;
  primary_objective?: string | null;
  secondary_objectives_json?: ApiRecord | unknown[] | null;
  conv_value_cny?: number | null;
  platform_budget_json?: ApiRecord | null;
  learning_rate_gamma?: number | null;
  platform_target_roi_json?: ApiRecord | null;
}

export interface OfferWithKnowledgeCreate {
  command_id: string;
  offer: OfferCreate;
  knowledge_items: KnowledgeItemCreate[];
}

export interface OfferWithKnowledgeResponse {
  offer: OfferResponse;
  knowledge_items: KnowledgeItemResponse[];
  duplicate: boolean;
}

export type OfferUpdate = Partial<Omit<OfferCreate, "workspace_id">> & {
  status?: string | null;
};

export interface ScoreBreakdown {
  profile?: number;
  knowledge?: number;
  strategy?: number;
  assets?: number;
  brandkit?: number;
  total: number;
  next_action?: string;
}

export interface WorkspaceCompletenessResponse {
  company_total?: number;
  brandkit?: number;
  offer_avg?: number;
  next_action?: string;
  offers?: Record<string, ScoreBreakdown>;
}

export interface OfferContextSummary {
  offer: OfferResponse;
  workspace?: unknown;
  workspace_knowledge?: unknown;
  offer_knowledge?: unknown;
  knowledge_items: KnowledgeItemResponse[];
  workspace_assets?: unknown;
  offer_assets?: unknown;
  assets: unknown[];
  selling_points: unknown[];
  target_audiences: unknown[];
  target_scenarios: unknown[];
  available_proof_assets: number;
}

export interface OfferCoverageReview {
  offer_id: string;
  knowledge_count: number;
  knowledge_by_type: Record<string, number>;
  asset_count: number;
  asset_by_type: Record<string, number>;
  strategy_unit_count: number;
  topic_count: number;
  missing: string[];
  readiness_score: number;
  next_action: string;
  next_action_label: string;
}

export interface KnowledgeInferenceReport {
  success: boolean;
  offer_id: string;
  written_count?: number;
  updated_count?: number;
  by_type?: Record<string, number>;
  model_label?: string | null;
  reason?: string | null;
}

export interface InferredKnowledgeItem {
  knowledge_type: string;
  title: string;
  content_raw: string;
  confidence: number;
  _selected?: boolean;
  _editing?: boolean;
}

export interface InferOfferKnowledgeRequest {
  name: string;
  offer_type: string;
  description: string;
  language?: string;
  existing_knowledge?: Array<{
    knowledge_type: string;
    title: string;
    content_raw?: string;
  }> | null;
}

export interface InferOfferKnowledgeResponse {
  offer_name: string;
  description?: string | null;
  suggestions: Record<string, InferredKnowledgeItem[]>;
}

export interface ExtractTextResponse {
  text: string;
  source: string;
  filename?: string | null;
}

export type OfferKnowledgeStreamEventHandler = (event: "thinking" | "result" | "error", payload: unknown) => void;

export const offersApi = {
  list: (params?: { workspace_id?: string | null; page?: number; page_size?: number }) =>
    contentApi
      .get<PaginatedResponse<OfferResponse>>("/api/v1/offers", { params })
      .then(unwrapData)
      .then(normalizePage),

  get: (offerId: string) =>
    contentApi.get<OfferResponse>(`/api/v1/offers/${offerId}`).then(unwrapData),

  create: (payload: OfferCreate) =>
    contentApi.post<OfferResponse>("/api/v1/offers", payload).then(unwrapData),

  createWithKnowledge: (payload: OfferWithKnowledgeCreate) =>
    contentApi
      .post<OfferWithKnowledgeResponse>("/api/v1/offers/with-knowledge", payload)
      .then(unwrapData),

  update: (offerId: string, payload: OfferUpdate) =>
    contentApi.patch<OfferResponse>(`/api/v1/offers/${offerId}`, payload).then(unwrapData),

  delete: (offerId: string) =>
    contentApi.delete(`/api/v1/offers/${offerId}`).then(unwrapData),

  logos: (params?: { workspace_id?: string | null; offer_id?: string | null }) =>
    contentApi.get<Record<string, string | null>>("/api/v1/offers/logos", { params }).then(unwrapData),

  completenessScores: (workspaceId?: string | null) =>
    contentApi
      .get<WorkspaceCompletenessResponse>("/api/v1/offers/completeness-scores", {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then(unwrapData),

  context: (offerId: string) =>
    contentApi.get<OfferContextSummary>(`/api/v1/offers/${offerId}/context`).then(unwrapData),

  consumptionSummary: (offerId: string) =>
    contentApi
      .get<Record<string, unknown>>(`/api/v1/offers/${offerId}/consumption_summary`)
      .then(unwrapData),

  coverageReview: (offerId: string) =>
    contentApi.get<OfferCoverageReview>(`/api/v1/offers/${offerId}/coverage-review`).then(unwrapData),

  inferPersistedKnowledge: (offerId: string, payload?: { language?: string; user_hint?: string }) =>
    contentApi
      // Same LLM work as ``inferOfferKnowledge`` below, so it needs the same
      // budget. The 15s client default aborted the request while the server was
      // still generating, so the "AI 推断" button reported failure on runs that
      // actually succeeded. Measured end-to-end latency for one 7-category run
      // ranged from ~25s to ~172s on the same model, so the budget is set to the
      // 300s ceiling nginx allows rather than to a typical run.
      .post<KnowledgeInferenceReport>(`/api/v1/offers/${offerId}/infer-knowledge`, payload ?? {}, { timeout: 300000 })
      .then(unwrapData),

  inferOfferKnowledge: (payload: InferOfferKnowledgeRequest) =>
    contentApi
      .post<InferOfferKnowledgeResponse>("/api/v1/ai/infer-offer-knowledge", payload, { timeout: 300000 })
      .then(unwrapData),

  streamInferOfferKnowledge: (
    payload: InferOfferKnowledgeRequest,
    onEvent: OfferKnowledgeStreamEventHandler,
    signal?: AbortSignal
  ) =>
    contentApiStream({
      path: "/api/v1/ai/infer-offer-knowledge-stream",
      payload,
      signal,
      onEvent: ({ event, data }) => {
        const record = data && typeof data === "object" ? (data as Record<string, unknown>) : null;
        const eventName = event === "message" && typeof record?.type === "string" ? record.type : event;
        if (eventName === "thinking") onEvent("thinking", typeof record?.text === "string" ? record.text : data);
        if (eventName === "result") onEvent("result", data);
        if (eventName === "error") onEvent("error", data);
      },
    }),

  extractText: (payload: { url?: string; file?: File }) => {
    const form = new FormData();
    if (payload.url) form.append("url", payload.url);
    if (payload.file) form.append("file", payload.file);
    return contentApi.post<ExtractTextResponse>("/api/v1/ai/extract-text", form).then(unwrapData);
  },

  toKnowledgeItems: (
    offerId: string,
    suggestions: Record<string, InferredKnowledgeItem[]>,
    sourceRef = "offer_create_wizard"
  ): KnowledgeItemCreate[] =>
    Object.values(suggestions)
      .flat()
      .filter((item) => item._selected !== false)
      .map((item) => ({
        scope_type: "offer",
        scope_id: offerId,
        knowledge_type: item.knowledge_type,
        title: item.title,
        content_raw: item.content_raw,
        source_type: "ai_inferred",
        source_ref: sourceRef,
        language: "zh-CN",
        confidence: item.confidence,
      })),
};
