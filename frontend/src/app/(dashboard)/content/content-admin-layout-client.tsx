"use client";

import useSWR from "swr";
import { ContentDomainRefusal } from "@/components/content-domain-refusal";
import { authApi } from "@/lib/api/auth";

export function ContentAdminLayoutClient({ children }: { children: React.ReactNode }) {
  const { data: me, error, isLoading } = useSWR("auth-me", authApi.me);

  if (isLoading) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-8 text-sm text-slate-500">
        正在验证 Content 管理员权限...
      </div>
    );
  }

  // Content access off is not a role-assignment problem. The shared layout
  // already refuses /content, but these pages fetch on mount, so this gate
  // stays and its denied state must say 没有权限.
  if (error || !me?.content_access_enabled) {
    return <ContentDomainRefusal />;
  }

  return <>{children}</>;
}
