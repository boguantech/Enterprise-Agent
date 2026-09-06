import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";

export interface PublicCapabilityItem {
  capability: string;
  label: string;
  icon: string;
  description: string;
  enabled: boolean;
}

export interface CapabilityStatusResponse {
  capabilities: PublicCapabilityItem[];
}

export const capabilitiesApi = {
  list: () =>
    contentApi.get<CapabilityStatusResponse>("/api/v1/capabilities").then(unwrapData),

  get: async (capability: string) => {
    const result = await capabilitiesApi.list();
    return result.capabilities.find((item) => item.capability === capability) ?? null;
  },
};
