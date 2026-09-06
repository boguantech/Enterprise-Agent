"use client";

import Link from "next/link";
import useSWR from "swr";
import { ShieldAlert } from "lucide-react";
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

  if (error || !me?.content_enabled) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-8 max-w-2xl">
        <div className="w-11 h-11 rounded-xl bg-red-50 text-red-600 flex items-center justify-center mb-4">
          <ShieldAlert className="w-5 h-5" />
        </div>
        <h1 className="text-xl font-bold text-slate-900">无权限访问 Content 功能</h1>
        <p className="mt-2 text-sm text-slate-500 leading-6">
          Content 域功能页仅面向管理员开放。请联系超级管理员在用户角色页面分配 Content 管理员权限。
        </p>
        <Link
          href="/settings"
          className="mt-5 inline-flex items-center rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
        >
          返回设置页
        </Link>
      </div>
    );
  }

  return <>{children}</>;
}
