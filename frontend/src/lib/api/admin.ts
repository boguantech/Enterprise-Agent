import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";

export interface AccountResponse {
  id: string;
  email: string;
  is_active: boolean;
  content_role: "super_admin" | "workspace_admin" | "content_user";
  content_enabled: boolean;
  is_global_admin: boolean;
  dam_binding_status: "unbound" | "disabled" | "unverified" | "verified";
  workspace_id: string | null;
  quota_policy_id: string | null;
}

export interface AccountCreateRequest {
  email: string;
  password: string;
  workspace_id: string;
  content_role?: "super_admin" | "workspace_admin" | "content_user";
  content_enabled?: boolean;
  quota_policy_id?: string | null;
}

export interface AccountUpdateRequest {
  workspace_id?: string | null;
  is_active?: boolean;
  content_role?: "super_admin" | "workspace_admin" | "content_user";
  content_enabled?: boolean;
  quota_policy_id?: string | null;
}

export const adminApi = {
  listAccounts: () => contentApi.get<AccountResponse[]>("/api/v1/admin/accounts").then(unwrapData),
  createAccount: (payload: AccountCreateRequest) =>
    contentApi.post<AccountResponse>("/api/v1/admin/accounts", payload).then(unwrapData),
  updateAccount: (accountId: string, payload: AccountUpdateRequest) =>
    contentApi.patch<AccountResponse>(`/api/v1/admin/accounts/${accountId}`, payload).then(unwrapData),
  resetPassword: (accountId: string, password: string) =>
    contentApi.post<AccountResponse>(`/api/v1/admin/accounts/${accountId}/reset-password`, { password }).then(unwrapData),
  deactivateAccount: (accountId: string) =>
    contentApi.delete<AccountResponse>(`/api/v1/admin/accounts/${accountId}`).then(unwrapData),
};
