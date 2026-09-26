"use client";

import Link from "next/link";
import { ShieldAlert } from "lucide-react";
import { AREA_LABEL, AREA_PATH, firstOpenableArea, type GuardedArea, type RouteIdentity } from "@/lib/route-access";

const COPY: Record<GuardedArea, { title: string; body: string }> = {
  content: {
    title: "当前账号未开通 Content 内容生产",
    body: "这个账号的 Content 访问没有打开，所以打不开内容生产页面。这不是角色没分对，联系管理员开通 Content 访问后再试。",
  },
  dam: {
    title: "当前账号没有 DAM 绑定",
    body: "素材资产域需要账号已绑定 DAM。当前没有这个绑定，所以页面不会打开。联系管理员完成 DAM 绑定后再试。",
  },
  admin: {
    title: "当前账号不是管理员",
    body: "用户管理只对超级管理员和 Workspace 管理员开放。当前角色打不开这个页面。",
  },
  settings: {
    title: "当前账号不是全局管理员",
    body: "系统设置只对全局管理员开放。当前账号打不开这个页面。",
  },
};

/**
 * Full-page refusal for a route the sidebar would have hidden. It replaces the
 * dashboard shell's children, so the denied area's controls never render.
 * Copy names the real trigger (Content access, DAM binding, or admin role).
 * It must not tell the reader to assign a role on the user-role page when the
 * domain itself was not granted.
 *
 * The action points at the first area this account can actually open, because
 * `/` is the public brand page: sending a signed-in visitor there drops them out
 * of the console entirely.
 */
export function RouteAccessRefusal({ area, me }: { area: GuardedArea; me: RouteIdentity }) {
  const copy = COPY[area];
  const reachable = firstOpenableArea(me);
  const href = reachable ? AREA_PATH[reachable] : "/";
  const label = reachable ? `前往${AREA_LABEL[reachable]}` : "返回首页";
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-red-50 text-red-600">
          <ShieldAlert className="h-5 w-5" />
        </div>
        <h1 className="text-xl font-bold text-slate-900">{copy.title}</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">{copy.body}</p>
        <Link
          href={href}
          className="mt-5 inline-flex items-center rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
        >
          {label}
        </Link>
      </div>
    </div>
  );
}
