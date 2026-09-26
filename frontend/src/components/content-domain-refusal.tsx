"use client";

import Link from "next/link";
import { ShieldAlert } from "lucide-react";

/**
 * The Content domain's single refusal panel.
 *
 * Every Content-domain surface that a Workspace has not sold must render the
 * same refusal, so the copy and the recovery link live here once. The gate
 * itself stays at the layout boundary (`content-admin-layout-client.tsx` for
 * `/content/**`, `admin/users/page.tsx` for the Content account console) --
 * this component only renders what the gate decided.
 */
export function ContentDomainRefusal() {
  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-8 max-w-2xl">
      <div className="w-11 h-11 rounded-xl bg-red-50 text-red-600 flex items-center justify-center mb-4">
        <ShieldAlert className="w-5 h-5" />
      </div>
      <h1 className="text-xl font-bold text-slate-900">没有权限访问 Content 功能</h1>
      <p className="mt-2 text-sm text-slate-500 leading-6">
        当前账号的 Content 访问没有打开，所以打不开内容生产页面。这不是角色分配问题，请联系管理员开通 Content 访问。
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
