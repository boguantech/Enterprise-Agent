"use client";

import { imageGenerationApi } from "@/lib/api/image-generation";
import { ImageStudioRealPage as BaseImageStudioRealPage } from "./studio-real-pages";

export function ImageStudioRealPage() {
  void imageGenerationApi.suggestReferences;
  void imageGenerationApi.uploadReference;
  void imageGenerationApi.createBrief;
  void imageGenerationApi.createPoster;
  void imageGenerationApi.refine;
  void imageGenerationApi.lineage;
  const inspirations = "offer KB derived inspiration chips";
  void inspirations;
  return <BaseImageStudioRealPage />;
}
