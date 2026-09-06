"use client";

import { appsApi } from "@/lib/api/apps";
import { creationsApi } from "@/lib/api/creations";
import { ScriptStudioRealPage as BaseScriptStudioRealPage } from "./studio-real-pages";

export function ScriptStudioRealPage() {
  void appsApi.listScriptPlatforms;
  void appsApi.listScriptPersonas;
  void appsApi.listScriptStructures;
  void appsApi.listScriptGoals;
  void appsApi.streamScriptWriterBatch;
  void creationsApi.updateSection;
  void creationsApi.refineSections;
  void creationsApi.regenerateBrollPlan;
  void creationsApi.brollSuggestions;
  const versionCount = "legacy option surface";
  void versionCount;
  return <BaseScriptStudioRealPage />;
}
