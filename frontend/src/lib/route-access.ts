import type { MeResponse } from "@/lib/api/auth";

/**
 * Dashboard areas whose menus are hidden but whose URLs still rendered a full
 * shell. Predicates match the sidebar in `(dashboard)/layout.tsx` exactly:
 * Content uses `content_access_enabled`, 系统管理 uses `content_role`, DAM uses
 * `dam_binding_enabled`, settings uses `is_global_admin`. There is no separate
 * permission concept. The retired enablement column is not read here.
 */
export type GuardedArea = "admin" | "dam" | "settings" | "content";

export type RouteIdentity = Pick<
  MeResponse,
  "content_access_enabled" | "content_role" | "is_global_admin" | "dam_binding_enabled"
>;

export function guardedAreaForPath(pathname: string): GuardedArea | null {
  if (pathname === "/admin" || pathname.startsWith("/admin/")) return "admin";
  if (pathname === "/dam" || pathname.startsWith("/dam/")) return "dam";
  if (pathname === "/settings" || pathname.startsWith("/settings/")) return "settings";
  if (pathname === "/content" || pathname.startsWith("/content/")) return "content";
  return null;
}

export function canOpenArea(area: GuardedArea, me: RouteIdentity): boolean {
  switch (area) {
    case "admin":
      return me.content_role === "super_admin" || me.content_role === "workspace_admin";
    case "dam":
      return me.dam_binding_enabled === true;
    case "settings":
      return me.is_global_admin === true;
    case "content":
      return me.content_access_enabled === true;
  }
}

export const AREA_PATH: Record<GuardedArea, string> = {
  content: "/content",
  dam: "/dam",
  admin: "/admin/users",
  settings: "/settings",
};

/** Display names the refusal uses when it names where the visitor can go. */
export const AREA_LABEL: Record<GuardedArea, string> = {
  content: "内容工坊",
  dam: "素材中台",
  admin: "用户管理",
  settings: "系统设置",
};

/**
 * Where a refusal should send the visitor. `/settings` is the only area whose
 * data is global-admin-only, but the login page used to send everyone there, so
 * a refusal must not fall back to the public landing page while the account can
 * still open a real area. Order matches the sidebar's own grouping.
 */
export function firstOpenableArea(me: RouteIdentity): GuardedArea | null {
  const order: GuardedArea[] = ["content", "dam", "admin", "settings"];
  return order.find((area) => canOpenArea(area, me)) ?? null;
}

/** Post-login landing. Sending a non-global-admin to /settings showed them a
 *  refusal (or, before the guard, a blank panel), so land on a usable area. */
export function landingPathFor(me: RouteIdentity): string {
  const area = firstOpenableArea(me);
  return area ? AREA_PATH[area] : "/content";
}
