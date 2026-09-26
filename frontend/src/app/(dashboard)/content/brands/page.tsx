"use client";

import { useEffect, useMemo, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import Link from "next/link";
import useSWR from "swr";
import {
  Building2,
  ChevronRight,
  FileText,
  Palette,
  RefreshCw,
  Search,
  Sparkles,
  Type,
} from "lucide-react";
import { authApi } from "@/lib/api/auth";
import { useGeneralStore } from "@/lib/store";
import { brandsApi, type BrandKitResponse } from "@/lib/api/brands";
import { getApiErrorMessage } from "@/lib/api/http";
import { SkeletonCustom } from "@/components/ui/skeleton-custom";

function compactVoice(text?: string | null) {
  const value = text?.replace(/\s+/g, " ").trim();
  if (!value) return "尚未填写品牌语气，可进入规范页补充";
  return value.length > 92 ? `${value.slice(0, 92)}...` : value;
}

function formatDate(value?: string | null) {
  if (!value) return "未记录";
  return new Date(value).toLocaleDateString("zh-CN");
}

function normalizeBrandHex(value?: string | null) {
  const hex = value?.trim();
  if (!hex || !/^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i.test(hex)) return null;
  return hex.toUpperCase();
}

function isLightColor(hex: string) {
  const raw = hex.length === 4
    ? hex.slice(1).split("").map((char) => char + char).join("")
    : hex.slice(1);
  const red = Number.parseInt(raw.slice(0, 2), 16);
  const green = Number.parseInt(raw.slice(2, 4), 16);
  const blue = Number.parseInt(raw.slice(4, 6), 16);
  return (red * 299 + green * 587 + blue * 114) / 1000 > 180;
}

function buildBrandColorSurface(colors: Array<{ hex?: string | null; priority?: number; role?: string }>) {
  const palette = colors
    .slice()
    .sort((a, b) => (a.priority ?? 0) - (b.priority ?? 0))
    .map((color) => normalizeBrandHex(color.hex))
    .filter((hex, index, values): hex is string => Boolean(hex) && values.indexOf(hex) === index);

  if (palette.length === 1) {
    const foreground = isLightColor(palette[0]) ? "#0f172a" : "#ffffff";
    return {
      palette,
      background: palette[0],
      foreground,
      mutedForeground: isLightColor(palette[0]) ? "rgba(15, 23, 42, 0.72)" : "rgba(255, 255, 255, 0.82)",
      chipBackground: isLightColor(palette[0]) ? "rgba(15, 23, 42, 0.08)" : "rgba(255, 255, 255, 0.18)",
    };
  }

  if (palette.length > 1) {
    return {
      palette,
      background: `linear-gradient(135deg, ${palette.join(", ")})`,
      foreground: "#ffffff",
      mutedForeground: "rgba(255, 255, 255, 0.84)",
      chipBackground: "rgba(255, 255, 255, 0.18)",
    };
  }

  return {
    palette,
    background: "var(--color-slate-100)",
    foreground: "var(--color-slate-800)",
    mutedForeground: "var(--color-slate-500)",
    chipBackground: "rgba(15, 23, 42, 0.06)",
  };
}

function BrandKitSummary({
  kit,
  title,
  subtitle,
  scopeLabel,
  levelLabel,
}: {
  kit: BrandKitResponse;
  title: string;
  subtitle?: string | null;
  scopeLabel: string;
  levelLabel: "公司级" | "产品服务级";
}) {
  const { data: colors = [] } = useSWR(["brandkit-colors", kit.id], () => brandsApi.colors(kit.id));
  const { data: fonts = [] } = useSWR(["brandkit-fonts", kit.id], () => brandsApi.fonts(kit.id));

  const colorSurface = buildBrandColorSurface(colors);
  const palette = colorSurface.palette;
  const colorValue = palette.length ? palette.join(" / ") : "未设置";
  const titleFont = fonts.find((font) => font.role === "title")?.font_name || "未设置";
  const bodyFont = fonts.find((font) => font.role === "body")?.font_name || "未设置";
  const surfaceStyle: CSSProperties = {
    background: colorSurface.background,
    color: colorSurface.foreground,
  };

  return (
    <article className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm transition-all duration-200 hover:shadow-md">
      <div className="p-5" style={surfaceStyle}>
        <div className="mb-5 flex items-start justify-between gap-3">
          <span className="rounded-lg px-3 py-1 text-xs font-semibold tracking-wide" style={{ background: colorSurface.chipBackground }}>
            {levelLabel}
          </span>
          <span className="text-xs font-medium" style={{ color: colorSurface.mutedForeground }}>更新：{formatDate(kit.updated_at)}</span>
        </div>
        <h3 className="truncate text-2xl font-semibold tracking-tight" title={title}>{title}</h3>
        <p className="mt-2 line-clamp-2 text-sm leading-6" style={{ color: colorSurface.mutedForeground }} title={subtitle || undefined}>{compactVoice(subtitle)}</p>
      </div>

      <div className="p-5">
        <div className="mb-4 flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="text-xs font-semibold text-slate-400">{scopeLabel}</div>
            <div className="mt-1 truncate text-sm font-semibold text-slate-800">Workspace 统一视觉</div>
          </div>
          <Link
            href={`/content/brands/${kit.id}`}
            className="inline-flex shrink-0 items-center justify-center gap-1 rounded-lg px-4 py-2 text-sm font-medium text-blue-700 transition-all duration-200 hover:bg-blue-50"
          >
            配置规范
            <ChevronRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-3 border-t border-gray-100 pt-4 sm:grid-cols-3">
          <BrandSpec label="配色" value={colorValue} colors={palette} />
          <BrandSpec label="标题字体" value={titleFont} icon={<Type className="h-4 w-4" />} />
          <BrandSpec label="正文字体" value={bodyFont} icon={<FileText className="h-4 w-4" />} />
        </div>
      </div>
    </article>
  );
}

function BrandSpec({
  label,
  value,
  colors,
  icon,
}: {
  label: string;
  value: string;
  colors?: string[];
  icon?: ReactNode;
}) {
  return (
    <div className="min-w-0 rounded-lg bg-slate-50 px-3 py-3">
      <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-slate-400">
        {icon}
        {label}
      </div>
      <div className="flex min-w-0 items-center gap-2">
        {colors?.length ? (
          <span className="flex shrink-0 items-center">
            {colors.slice(0, 4).map((color, index) => (
              <span
                key={`${color}-${index}`}
                className="h-4 w-4 rounded-full border border-white shadow-sm"
                style={{ backgroundColor: color, marginLeft: index === 0 ? 0 : -4 }}
              />
            ))}
          </span>
        ) : null}
        <span className="truncate text-sm font-semibold text-slate-800" title={value}>{value}</span>
      </div>
    </div>
  );
}

export default function BrandListPage() {
  const [ensureError, setEnsureError] = useState("");
  const [ensuring, setEnsuring] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const { data: me } = useSWR("auth-me", authApi.me);
  // Follow the Workspace selected in the sidebar switcher. Falling back to the
  // identity's own Workspace keeps first paint working before the store hydrates.
  const storeWorkspaceId = useGeneralStore((state) => state.currentWorkspace?.id ?? null);
  const workspaceId = storeWorkspaceId ?? me?.workspace_id ?? null;

  const bundleState = useSWR(
    workspaceId ? ["brandkits-for-workspace", workspaceId] : null,
    ([, id]) => brandsApi.listForWorkspace(id)
  );
  const bundle = bundleState.data;
  const workspaceName = bundle?.workspace_kit?.name || me?.email || "当前企业";

  const offerKits = useMemo(() => {
    let kits = bundle?.offer_kits ?? [];
    const keyword = searchQuery.trim().toLowerCase();
    if (keyword) {
      kits = kits.filter((kit) => {
        const name = bundle?.offers?.[kit.scope_id] || kit.name || "";
        return name.toLowerCase().includes(keyword);
      });
    }
    return kits;
  }, [bundle?.offer_kits, bundle?.offers, searchQuery]);

  useEffect(() => {
    if (!workspaceId || bundleState.isLoading || bundle?.workspace_kit || ensuring) return;
    let cancelled = false;
    async function ensureWorkspaceBrandKit() {
      setEnsuring(true);
      setEnsureError("");
      try {
        await brandsApi.create({ scope_type: "workspace", scope_id: workspaceId!, status: "active" });
      } catch (error) {
        const message = getApiErrorMessage(error);
        if (!/already has a brand kit|Only one company-level|already/i.test(message)) setEnsureError(message);
      } finally {
        if (!cancelled) {
          setEnsuring(false);
          await bundleState.mutate();
        }
      }
    }
    ensureWorkspaceBrandKit();
    return () => {
      cancelled = true;
    };
  }, [bundle?.workspace_kit, bundleState, ensuring, workspaceId]);

  const error = ensureError || (bundleState.error ? getApiErrorMessage(bundleState.error, "品牌资料读取失败") : "");
  const totalKits = (bundle?.workspace_kit ? 1 : 0) + (bundle?.offer_kits.length ?? 0);
  const updatedAt = [bundle?.workspace_kit, ...(bundle?.offer_kits ?? [])]
    .map((kit) => kit?.updated_at)
    .filter(Boolean)
    .sort()
    .at(-1);

  return (
    <div className="mx-auto max-w-[1640px] px-1">
      <div className="mb-5 flex flex-col gap-4 border-b border-gray-200 pb-5 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-slate-400">
            <Palette className="h-4 w-4 text-blue-600" />
            品牌资产
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">品牌套件中心</h1>
          <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-500">
            维护企业与商品的语气、色值、Logo 和字体，供内容工坊与商品详情统一取用
          </p>
        </div>
        <button
          type="button"
          onClick={() => bundleState.mutate()}
          className="inline-flex items-center justify-center gap-2 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-slate-600 transition-all duration-200 hover:bg-slate-50 hover:text-slate-800"
        >
          <RefreshCw className="h-4 w-4" />
          刷新
        </button>
      </div>

      {!workspaceId && (
        <div className="mb-5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-700">
          当前登录态缺少企业信息，无法读取品牌资料
        </div>
      )}
      {error && <div className="mb-5 rounded-lg border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-600">{error}</div>}

      {bundleState.isLoading || ensuring ? (
        <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
          <SkeletonCustom className="h-80 w-full rounded-xl" />
          <div className="space-y-5">
            <SkeletonCustom className="h-44 w-full rounded-xl" />
            <SkeletonCustom className="h-56 w-full rounded-xl" />
          </div>
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
              <aside className="order-2 space-y-5 lg:order-1">
            <section className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
              <h2 className="text-sm font-semibold tracking-tight text-slate-900">品牌概览</h2>
              <div className="mt-4 grid grid-cols-2 gap-3">
                <OverviewMetric label="规范套件" value={String(totalKits)} />
                <OverviewMetric label="商品规范" value={String(bundle?.offer_kits.length ?? 0)} />
              </div>
              <div className="mt-4 rounded-lg bg-slate-50 px-3 py-3 text-sm">
                <div className="text-xs font-semibold text-slate-400">当前企业</div>
                <div className="mt-1 truncate font-semibold text-slate-800" title={workspaceName}>{workspaceName}</div>
              </div>
              <div className="mt-3 rounded-lg bg-slate-50 px-3 py-3 text-sm">
                <div className="text-xs font-semibold text-slate-400">最近更新</div>
                <div className="mt-1 font-semibold text-slate-800">{formatDate(updatedAt)}</div>
              </div>
            </section>

            <section className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
              <h2 className="text-sm font-semibold tracking-tight text-slate-900">筛选</h2>
              <div className="relative mt-4">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="输入商品名称"
                  className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 pl-9 text-sm transition-all duration-200 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </section>

            <section className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
              <h2 className="text-sm font-semibold tracking-tight text-slate-900">使用提示</h2>
              <div className="mt-4 space-y-3 text-sm leading-6 text-slate-500">
                <div className="flex gap-2">
                  <Sparkles className="mt-1 h-4 w-4 shrink-0 text-blue-600" />
                  企业规范会作为默认品牌基础，商品规范用于覆盖专属语气和视觉
                </div>
                <div className="flex gap-2">
                  <Building2 className="mt-1 h-4 w-4 shrink-0 text-blue-600" />
                  商品规范跟随真实商品创建，不在此处单独新增
                </div>
              </div>
            </section>
          </aside>

              <div className="order-1 min-w-0 space-y-10 lg:order-2">
            <section>
              <div className="mb-4 flex items-center justify-between gap-4">
                <div>
                  <h2 className="text-sm font-semibold tracking-tight text-slate-700">公司级品牌规范</h2>
                  <p className="mt-1 text-xs text-slate-400">全局企业规范，作为所有商品内容的默认引用</p>
                </div>
              </div>
              {bundle?.workspace_kit ? (
                <BrandKitSummary
                  kit={bundle.workspace_kit}
                  title={workspaceName}
                  subtitle={bundle.workspace_kit.brand_voice}
                  scopeLabel="企业级"
                  levelLabel="公司级"
                />
              ) : (
                <div className="rounded-xl border border-dashed border-gray-200 bg-slate-50 p-8 text-center text-sm text-slate-400">
                  企业品牌资料正在准备
                </div>
              )}
            </section>

            <section>
              <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <h2 className="text-sm font-semibold tracking-tight text-slate-700">产品/服务级品牌规范</h2>
                  <p className="mt-1 text-xs text-slate-400">当前显示 {offerKits.length} 个商品规范</p>
                </div>
              </div>
              {offerKits.length === 0 ? (
                <div className="rounded-xl border border-dashed border-gray-200 bg-slate-50 p-8 text-center text-sm text-slate-400">
                  暂无匹配的商品品牌资料 创建商品后系统会准备对应设定
                </div>
              ) : (
                <div className="space-y-4">
                  {offerKits.map((kit) => (
                    <BrandKitSummary
                      key={kit.id}
                        kit={kit}
                        title={bundle?.offers?.[kit.scope_id] || kit.name || "未命名商品"}
                        subtitle={kit.brand_voice}
                        scopeLabel="商品级"
                        levelLabel="产品服务级"
                      />
                  ))}
                </div>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}

function OverviewMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-3">
      <div className="text-xs font-semibold text-slate-400">{label}</div>
      <div className="mt-1 text-xl font-semibold tracking-tight text-slate-900">{value}</div>
    </div>
  );
}
