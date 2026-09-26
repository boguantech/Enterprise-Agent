import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";
import { normalizePage, type NormalizedPage, type PaginatedResponse } from "./types";

export interface WorkspaceResponse {
  id: string;
  name: string;
  workspace_type: string;
  default_locale: string;
  is_active: boolean;
}

export interface WorkspaceCreate {
  name: string;
  workspace_type?: string;
  default_locale?: string;
  is_active?: boolean;
}

export type WorkspaceUpdate = Partial<WorkspaceCreate>;

export type DomainName = "content" | "dam";

export interface DomainGrantResponse {
  workspace_id: string;
  domain: DomainName;
  enabled: boolean;
  role_overrides: Record<string, string>;
}

export const workspacesApi = {
  list: (params?: { page?: number; page_size?: number }): Promise<NormalizedPage<WorkspaceResponse>> =>
    contentApi
      .get<PaginatedResponse<WorkspaceResponse>>("/api/v1/workspaces", { params })
      .then(unwrapData)
      .then(normalizePage),
  create: (payload: WorkspaceCreate) =>
    contentApi.post<WorkspaceResponse>("/api/v1/workspaces", payload).then(unwrapData),
  update: (workspaceId: string, payload: WorkspaceUpdate) =>
    contentApi.patch<WorkspaceResponse>(`/api/v1/workspaces/${workspaceId}`, payload).then(unwrapData),
  deactivate: (workspaceId: string) =>
    contentApi.delete<WorkspaceResponse>(`/api/v1/workspaces/${workspaceId}`).then(unwrapData),
  /** Sell or withdraw one domain for a Workspace. */
  setDomainGrant: (workspaceId: string, domain: DomainName, enabled: boolean) =>
    contentApi
      .put<DomainGrantResponse>(`/api/v1/admin/workspaces/${workspaceId}/domain-grants/${domain}`, { enabled })
      .then(unwrapData),
  listDomainGrants: (workspaceId: string): Promise<DomainGrantResponse[]> =>
    contentApi
      .get<DomainGrantResponse[]>(`/api/v1/admin/workspaces/${workspaceId}/domain-grants`)
      .then(unwrapData),
};
