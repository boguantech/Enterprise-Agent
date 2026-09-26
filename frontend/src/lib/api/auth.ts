import { contentApi } from "@/lib/request";
import { unwrapData } from "./http";

export interface SetupStatusResponse {
  needs_setup: boolean;
}

export interface MeResponse {
  id: string | null;
  email: string | null;
  is_active: boolean;
  content_role: "super_admin" | "workspace_admin" | "content_user" | "none" | null;
  /** Domain-aware Content access derived by the backend from the Content role
   *  plus the Workspace Content domain grant. The retired `content_enabled`
   *  column is gone; use this field for every Content show/hide decision. */
  content_access_enabled: boolean;
  /** @deprecated Use content_role/content_access_enabled. */
  is_admin: boolean;
  is_global_admin: boolean;
  workspace_id: string | null;
  dam_actor_id?: string | null;
  dam_binding_enabled?: boolean;
  access_token?: string | null;
}

export interface SetupRequest {
  email: string;
  password: string;
  password_confirm: string;
}

export interface SignInRequest {
  email: string;
  password: string;
}

export const authApi = {
  setupStatus: () => contentApi.get<SetupStatusResponse>("/api/v1/auth/setup-status").then(unwrapData),
  setup: (payload: SetupRequest) => contentApi.post<MeResponse>("/api/v1/auth/setup", payload).then(unwrapData),
  signin: (payload: SignInRequest) => contentApi.post<MeResponse>("/api/v1/auth/signin", payload).then(unwrapData),
  signout: () => contentApi.post<{ message: string }>("/api/v1/auth/signout").then(unwrapData),
  me: () => contentApi.get<MeResponse>("/api/v1/auth/me").then(unwrapData),
};



