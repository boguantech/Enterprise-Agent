"use client";

import Link from "next/link";
import useSWR from "swr";
import { ArrowRight, FileWarning, GitPullRequest, ShieldCheck } from "lucide-react";
import { authApi } from "@/lib/api/auth";

export default function ProposalsPage() {
  const { data: me, error, isLoading } = useSWR("auth-me", authApi.me);

  return (
    <div className="space-y-6">
      <div className="border-b border-slate-200 pb-5">
        <div className="flex items-center gap-2 text-xs font-semibold text-blue-600">
          <FileWarning className="w-4 h-4" />
          旧页面说明
        </div>
        <h1 className="mt-2 text-2xl font-bold text-slate-900">方案管理已停用</h1>
        <p className="mt-1 max-w-3xl text-sm leading-6 text-slate-500">
          这个入口已不再作为日常工作页，内容创作与发布请回到内容工坊。
        </p>
      </div>

      {isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          正在确认管理员登录态...
        </div>
      ) : error || !me?.content_access_enabled ? (
        <div className="rounded-xl border border-red-100 bg-red-50 p-6 text-sm text-red-700">
          当前账号无权查看此说明页。
        </div>
      ) : (
        <div className="grid items-start gap-4 lg:grid-cols-3">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
            <div className="flex items-start gap-3">
              <div className="rounded-xl bg-blue-50 p-2 text-blue-700">
                <GitPullRequest className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-slate-900">为什么不再展示方案列表</h2>
                <div className="mt-3 space-y-3 text-sm leading-6 text-slate-600">
                  <p>
                    旧页面里的方案附件、提交人和流转状态并不来自当前内容系统，继续展示会误导日常使用。
                  </p>
                  <p>
                    创作方向会随着知识、素材和选题持续演进，不再单独维护一份方案列表。
                  </p>
                  <p>
                    最终内容请在内容工坊完成编辑，再进入发布中心流程。
                  </p>
                </div>
              </div>
            </div>
          </section>

          <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="rounded-xl bg-emerald-50 p-2 text-emerald-700 w-fit">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <h2 className="mt-3 text-base font-bold text-slate-900">下一步工作面</h2>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              请从内容工坊查看内容，并在最终产物进入发布前完成确认。
            </p>
            <div className="mt-5 space-y-2">
              <Link href="/content" className="flex items-center justify-between rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">
                前往内容工坊
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link href="/dam/audits" className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50">
                查看内容确认
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
