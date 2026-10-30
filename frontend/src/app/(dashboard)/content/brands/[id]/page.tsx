"use client";

import { use } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { BrandKitEditor } from "../_components/brand-kit-editor";

/**
 * 品牌规范深链接页：仅提供返回入口，编辑器本体是共享组件，
 * 同一份实现同时供「品牌与产品」内嵌使用。
 */
export default function BrandKitEditPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);

  return (
    <div className="mx-auto max-w-[920px] px-4 py-6 md:px-8">
      <div className="mb-4 flex items-center gap-3">
        <Link
          href="/content/offers"
          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-gray-200 text-slate-500 transition-all duration-200 hover:bg-slate-50 hover:text-slate-800"
          aria-label="返回品牌与产品"
        >
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <span className="text-sm text-slate-500">品牌与产品 / 品牌规范</span>
      </div>
      <BrandKitEditor kitId={id} />
    </div>
  );
}
