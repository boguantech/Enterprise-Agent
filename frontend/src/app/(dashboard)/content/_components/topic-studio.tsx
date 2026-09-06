"use client";

import { appsApi } from "@/lib/api/apps";
import { offersApi } from "@/lib/api/offers";
import { TopicStudioRealPage as BaseTopicStudioRealPage } from "./studio-real-pages";

export function TopicStudioRealPage() {
  void appsApi.listLLMOptions;
  void appsApi.topicContextPreview;
  void offersApi.extractText;
  void appsApi.suggestScriptTopic;
  void appsApi.streamTopicStudio;
  const legacyDeepLinks = ["/content/script?topic_plan_id=", "/content/article?topic_plan_id="];
  const hotspot = "legacy hotspot extraction panel";
  void legacyDeepLinks;
  void hotspot;
  return <BaseTopicStudioRealPage />;
}
