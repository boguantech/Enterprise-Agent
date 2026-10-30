"use client";

import Link from "next/link";
import { ArrowLeft, Ban, FileText, Image as ImageIcon } from "lucide-react";

export default function ContentVideosExcludedPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3 border-b border-slate-200 pb-4">
        <Link href="/content" className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">视频生成已排除</h1>
          <p className="mt-1 text-sm leading-6 text-slate-500">当前验收范围聚焦文本、图片、素材、知识、策略、发布和助手链路。</p>
        </div>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-start gap-4">
          <div className="rounded-xl bg-slate-100 p-3 text-slate-600">
            <Ban className="h-6 w-6" />
          </div>
          <div className="min-w-0">
            <h2 className="text-lg font-semibold text-slate-900">本期不开放视频链路</h2>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              本轮只验收内容策划、文案生成、图片创作、素材打标、知识沉淀、策略复盘、发布中心和智能问答。
              直达本页时仅展示范围说明，不提供生成表单，也不把视频能力计入当前完成项。
            </p>
          </div>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <Link href="/content/studio?step=3" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition-colors hover:border-blue-200 hover:bg-blue-50/30">
          <FileText className="h-5 w-5 text-blue-600" />
          <h3 className="mt-3 font-semibold text-slate-900">继续脚本创作</h3>
          <p className="mt-1 text-sm leading-6 text-slate-500">脚本工作室仍作为文本生成闭环的一部分验收，生成结果会保存为创作历史。</p>
        </Link>
        <Link href="/content/image" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition-colors hover:border-blue-200 hover:bg-blue-50/30">
          <ImageIcon className="h-5 w-5 text-blue-600" />
          <h3 className="mt-3 font-semibold text-slate-900">继续图片创作</h3>
          <p className="mt-1 text-sm leading-6 text-slate-500">图片工作室继续使用真实商品、品牌和参考素材生成视觉内容，不降级为视频链路。</p>
        </Link>
      </section>
    </div>
  );
}
