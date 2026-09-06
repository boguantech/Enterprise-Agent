import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";

export interface FeedbackStatus {
  enabled: boolean;
  fallback_url: string;
}

export interface FeedbackSubmitRequest {
  message: string;
  email?: string | null;
  page_url?: string | null;
  user_agent?: string | null;
}

export const feedbackApi = {
  status: () => contentApi.get<FeedbackStatus>("/api/v1/feedback/status").then(unwrapData),

  submit: (payload: FeedbackSubmitRequest) =>
    contentApi.post<void>("/api/v1/feedback", payload).then(unwrapData),
};
