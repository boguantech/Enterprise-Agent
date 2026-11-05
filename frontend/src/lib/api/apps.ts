import { contentApi } from "@/lib/request";
import { contentApiStream } from "@/lib/request/stream";
import { unwrapData } from "./http";

export interface LLMOptionResponse {
  id: string;
  label: string;
  provider: string;
  model_name: string;
  is_active: boolean;
}

export interface GenerationLayerPreview {
  name: "brandkit" | "memory";
  scope: string;
  count: number;
  status: "resolved" | "available" | "injected" | "absent" | "not_applicable";
  available: boolean;
  resolved: boolean;
  injected: boolean;
}

export interface TopicStudioContextPreview {
  offer_id: string;
  offer_name: string;
  strategy_unit_id?: string | null;
  unit_name?: string | null;
  audience_segment?: string | null;
  scenario?: string | null;
  channel?: string | null;
  marketing_objective?: string | null;
  knowledge_count: number;
  linked_knowledge_count: number;
  asset_count: number;
  linked_asset_count: number;
  surface: "topic" | "script" | "image";
  brandkit: GenerationLayerPreview;
  memory: GenerationLayerPreview;
  is_ready: boolean;
}

export interface TopicStudioRunRequest {
  offer_id: string;
  strategy_unit_id?: string | null;
  count?: number;
  language?: string;
  channel?: string | null;
  config_id?: string | null;
  model_override?: string | null;
  instruction?: string | null;
  external_context_text?: string | null;
  external_context_url?: string | null;
}

export interface ScriptWriterRequest {
  offer_id: string;
  strategy_unit_id?: string | null;
  topic?: string;
  goal?: string;
  tone?: string | null;
  word_count?: number;
  cta?: string | null;
  industry?: string | null;
  reference?: string | null;
  extra_req?: string | null;
  language?: string | null;
  config_id?: string | null;
  model_override?: string | null;
  external_context_text?: string | null;
  external_context_url?: string | null;
  platform_id?: string | null;
  persona_id?: string | null;
  goal_id?: string | null;
  structure_id?: string | null;
  save_creation?: boolean;
  source_app?: string;
  topic_plan_id?: string | null;
  layout_image_ids?: string[];
}

export interface ScriptWriterBatchRequest extends ScriptWriterRequest {
  version_count: number;
  total_budget?: number | null;
  duration_sec?: number | null;
  visual_style?: string | null;
  music_mood?: string | null;
  has_celeb?: boolean | null;
  category?: string | null;
  own_brand?: string | null;
  competitors?: string[];
  kol_profile_id?: string | null;
  kol_niche?: string | null;
  target_niches?: string[] | null;
  platform_alloc?: Record<string, number> | null;
}

export interface ScriptWriterBatchCreation {
  creation_id: string;
  version_index: number;
  title: string;
  script: string;
  structured_content?: Record<string, unknown> | null;
  creative_direction?: Record<string, unknown> | null;
  prediction_task_id?: string | null;
}

export interface ScriptWriterBatchDone {
  batch_id: string;
  offer_id: string;
  version_count: number;
  created_count: number;
  creations: ScriptWriterBatchCreation[];
}

export interface ScriptWriterOption {
  id: string;
  name: string;
  emoji?: string;
  description?: string;
  content_type?: string;
  aspect_ratio?: string;
  section_ids?: string[];
  max_script_chars?: number;
  tags?: string[];
}

export interface ScriptSuggestTopicResponse {
  topic: string;
}

export interface KBQAStyleResponse {
  style_id: string;
  name: string;
  description: string;
  icon: string;
}

export interface KBQAAskRequest {
  offer_id: string;
  question: string;
  style_id?: string;
  language?: string | null;
  config_id?: string | null;
  model_override?: string | null;
}

export interface KBQAReferencedKnowledge {
  knowledge_id?: string | null;
  title: string;
  knowledge_type: string;
}

export interface KBQAAskResponse {
  answer: string;
  style_id: string;
  referenced_knowledge: KBQAReferencedKnowledge[];
  knowledge_count: number;
  has_relevant_knowledge: boolean;
  thinking?: string | null;
}

export type SseEventHandler<T = unknown> = (event: string, payload: T) => void;

async function postSse<TPayload, TEvent = unknown>(
  path: string,
  payload: TPayload,
  onEvent: SseEventHandler<TEvent>,
  signal?: AbortSignal
) {
  return contentApiStream({
    path,
    payload,
    signal,
    onEvent: ({ event, data }) => onEvent(event, data as TEvent),
  });
}

export const appsApi = {
  listLLMOptions: () =>
    contentApi.get<LLMOptionResponse[]>("/api/v1/apps/llm-options").then(unwrapData),

  topicContextPreview: (params: {
    offer_id: string;
    strategy_unit_id?: string | null;
    surface?: "topic" | "script" | "image";
  }) =>
    contentApi
      .get<TopicStudioContextPreview>("/api/v1/apps/topic-studio/context-preview", { params })
      .then(unwrapData),

  streamTopicStudio: (
    payload: TopicStudioRunRequest,
    onEvent: SseEventHandler<unknown>,
    signal?: AbortSignal
  ) => postSse("/api/v1/apps/topic-studio/run/stream", payload, onEvent, signal),

  listScriptPlatforms: (lang = "zh") =>
    contentApi
      .get<ScriptWriterOption[]>("/api/v1/apps/script-writer/platforms", { params: { lang } })
      .then(unwrapData),

  listScriptPersonas: (lang = "zh") =>
    contentApi
      .get<ScriptWriterOption[]>("/api/v1/apps/script-writer/personas", { params: { lang } })
      .then(unwrapData),

  listScriptStructures: (lang = "zh") =>
    contentApi
      .get<ScriptWriterOption[]>("/api/v1/apps/script-writer/structures", { params: { lang } })
      .then(unwrapData),

  listScriptGoals: (lang = "zh") =>
    contentApi
      .get<ScriptWriterOption[]>("/api/v1/apps/script-writer/goals", { params: { lang } })
      .then(unwrapData),

  suggestScriptTopic: (payload: {
    offer_id: string;
    strategy_unit_id?: string | null;
    goal?: string;
    language?: string | null;
    channel?: string | null;
    external_context_text?: string | null;
    external_context_url?: string | null;
    config_id?: string | null;
    model_override?: string | null;
  }) =>
    contentApi
      // Topic suggestions wait on the same real LLM path used by the three
      // studio surfaces; keep the shared 15s default for ordinary APIs while
      // allowing the existing synchronous suggestion request to finish.
      .post<ScriptSuggestTopicResponse>("/api/v1/apps/script-writer/suggest-topic", payload, { timeout: 90_000 })
      .then(unwrapData),

  streamScriptWriter: (
    payload: ScriptWriterRequest,
    onEvent: SseEventHandler<unknown>,
    signal?: AbortSignal
  ) => postSse("/api/v1/apps/script-writer/generate/stream", payload, onEvent, signal),

  streamScriptWriterBatch: (
    payload: ScriptWriterBatchRequest,
    onEvent: SseEventHandler<unknown>,
    signal?: AbortSignal
  ) => postSse("/api/v1/ai/script-writer/generate/stream", payload, onEvent, signal),

  listKbQaStyles: (lang = "zh") =>
    contentApi
      .get<KBQAStyleResponse[]>("/api/v1/apps/kb-qa/styles", { params: { lang } })
      .then(unwrapData),

  askKbQa: (payload: KBQAAskRequest) =>
    contentApi
      .post<KBQAAskResponse>("/api/v1/apps/kb-qa/ask", payload, { timeout: 210_000 })
      .then(unwrapData),

  streamKbQa: (
    payload: KBQAAskRequest,
    onEvent: SseEventHandler<unknown>,
    signal?: AbortSignal
  ) => postSse("/api/v1/apps/kb-qa/ask/stream", payload, onEvent, signal),
};
