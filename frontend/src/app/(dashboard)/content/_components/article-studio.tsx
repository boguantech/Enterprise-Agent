"use client";

import { appsApi } from "@/lib/api/apps";
import { creationsApi } from "@/lib/api/creations";
import { imageGenerationApi } from "@/lib/api/image-generation";
import { ArticleStudioRealPage as BaseArticleStudioRealPage } from "./studio-real-pages";

export function ArticleStudioRealPage() {
  void appsApi.listScriptPlatforms;
  void appsApi.listScriptPersonas;
  void appsApi.listScriptGoals;
  void creationsApi.updateSection;
  void creationsApi.refineSections;
  void imageGenerationApi.suggestArticleCover;
  void imageGenerationApi.createArticleCover;
  void imageGenerationApi.uploadReference;
  const contentTypeFilter = 'content_type !== "video"';
  void contentTypeFilter;
  return <BaseArticleStudioRealPage />;
}
