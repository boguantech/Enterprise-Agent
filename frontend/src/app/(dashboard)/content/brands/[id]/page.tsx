"use client";

import { use, useMemo, useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import {
  ArrowLeft,
  Check,
  FileText,
  Loader2,
  Palette,
  Plus,
  Save,
  Sparkles,
  Type,
  Upload,
  X,
} from "lucide-react";
import {
  brandsApi,
  pollBrandVoiceSuggestion,
  type BrandKitColor,
  type BrandVoiceSuggestionJob,
} from "@/lib/api/brands";
import { getApiErrorMessage } from "@/lib/api/http";

const voicePresets = [
  { label: "亲切和气", text: "语气亲切、口语化，像经验丰富的顾问在和用户聊天。强调真实使用场景，避免夸张承诺。" },
  { label: "权威顾问", text: "语气专业、证据充分，以清晰判断和可验证信息建立信任。适合高客单价和 B2B 内容。" },
  { label: "数码评测", text: "聚焦参数与硬核体验，行文富有逻辑性，适合需要对比和解释的内容。" },
  { label: "安全稳健", text: "以数据和安全测试为核心，表达严谨专业，强调可控、可靠和长期价值。" },
  { label: "轻松幽默", text: "表达生动活泼，适合年轻化平台种草，但不夸张承诺，不制造焦虑。" },
];

const fontOptions = [
  "Alice",
  "Playfair Display",
  "DM Serif Display",
  "Libre Baskerville",
  "Inter",
  "Poppins",
  "Montserrat",
  "Lato",
  "Open Sans",
  "IBM Plex Sans",
  "Noto Sans SC",
  "Noto Serif SC",
  "ZCOOL XiaoWei",
];

function formatDate(value?: string | null) {
  if (!value) return "未记录";
  return new Date(value).toLocaleDateString("zh-CN");
}

function compactText(value?: string | null, max = 88) {
  const text = value?.replace(/\s+/g, " ").trim();
  if (!text) return "尚未填写";
  return text.length > max ? `${text.slice(0, max)}...` : text;
}

export default function BrandKitEditPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [colorDrafts, setColorDrafts] = useState<Record<string, string>>({});
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [brandVoice, setBrandVoice] = useState("");
  const [working, setWorking] = useState<string | null>(null);
  const [voiceJob, setVoiceJob] = useState<BrandVoiceSuggestionJob | null>(null);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const { data: kit, error: kitError, isLoading: kitLoading, mutate: mutateKit } = useSWR(
    ["brandkit", id],
    () => brandsApi.get(id),
    {
      onSuccess: (data) => {
        setName(data.name ?? "");
        setDescription(data.description ?? "");
        setBrandVoice(data.brand_voice ?? "");
      },
    }
  );
  const { data: colors = [], mutate: mutateColors } = useSWR(["brandkit-colors", id], () => brandsApi.colors(id));
  const { data: fonts = [], mutate: mutateFonts } = useSWR(["brandkit-fonts", id], () => brandsApi.fonts(id));
  const { data: linksPage, mutate: mutateLinks } = useSWR(["brandkit-asset-links", id], () => brandsApi.assetLinks(id));

  const assetLinks = useMemo(() => linksPage?.items ?? [], [linksPage?.items]);
  const logoLinks = useMemo(
    () =>
      assetLinks
        .filter((link) => link.role === "logo")
        .sort((a, b) => (a.priority ?? 999) - (b.priority ?? 999)),
    [assetLinks]
  );
  const primaryLogo = logoLinks[0] ?? null;
  const alternateLogos = logoLinks.slice(1);

  const showMessage = (type: "success" | "error", text: string) => {
    setMessage({ type, text });
    setTimeout(() => setMessage(null), 3000);
  };

  const saveKit = async () => {
    setWorking("save-kit");
    setMessage(null);
    try {
      await brandsApi.update(id, {
        name: name.trim() || null,
        description: description.trim() || null,
        brand_voice: brandVoice.trim() || null,
      });
      await mutateKit();
      showMessage("success", "品牌资料已保存");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "保存失败"));
    } finally {
      setWorking(null);
    }
  };

  const applyVoicePreset = async (text: string) => {
    setWorking("voice-preset");
    setMessage(null);
    try {
      setBrandVoice(text);
      await brandsApi.update(id, { brand_voice: text });
      await mutateKit();
      showMessage("success", "品牌语气已套用");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "套用语气失败"));
    } finally {
      setWorking(null);
    }
  };

  const saveColor = async (color: BrandKitColor, value: string) => {
    const hex = value.trim().toUpperCase();
    if (!/^#[0-9A-F]{6}$/.test(hex)) {
      setMessage({ type: "error", text: "请输入完整的六位十六进制色值，例如 #1E40AF。" });
      return;
    }
    if (hex === color.hex.toUpperCase()) return;
    setWorking(`color-${color.id}`);
    setMessage(null);
    try {
      await brandsApi.updateColor(id, color.id, { hex });
      await mutateColors();
      setColorDrafts((current) => {
        const next = { ...current };
        delete next[color.id];
        return next;
      });
    } catch (err) {
      setMessage({ type: "error", text: getApiErrorMessage(err, "色值保存失败，修改已保留，请重试。") });
    } finally {
      setWorking(null);
    }
  };

  const setNamedFont = async (role: string, fontName: string) => {
    const existing = fonts.find((font) => font.role === role);
    if (existing) {
      await brandsApi.updateFont(id, existing.id, { font_name: fontName });
    } else {
      await brandsApi.createFont(id, { role, font_name: fontName, priority: 0 });
    }
    await mutateFonts();
  };

  const addColor = async () => {
    setWorking("add-color");
    setMessage(null);
    try {
      const defaultRoles = ["primary", "secondary", "tertiary", "accent"];
      const nextRole = defaultRoles.find((role) => !colors.some((color) => color.role === role)) || "custom";
      await brandsApi.createColor(id, { role: nextRole, hex: "#000000", priority: colors.length + 1 });
      await mutateColors();
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "添加色值失败"));
    } finally {
      setWorking(null);
    }
  };

  const deleteColor = async (color: BrandKitColor) => {
    setWorking(`delete-color-${color.id}`);
    setMessage(null);
    try {
      await brandsApi.deleteColor(id, color.id);
      await mutateColors();
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "删除色值失败"));
    } finally {
      setWorking(null);
    }
  };

  const uploadAsset = async (file: File) => {
    setWorking("upload-asset");
    setMessage(null);
    if (!kit) {
      showMessage("error", "品牌资料尚未加载，请刷新后重试");
      setWorking(null);
      return;
    }
    try {
      const asset = await brandsApi.uploadAsset({
        file,
        scope_type: kit.scope_type,
        scope_id: kit.scope_id,
        asset_type: "image",
      });
      await brandsApi.createAssetLink(id, { asset_id: asset.id, role: "logo", priority: assetLinks.length + 1 });
      await mutateLinks();
      showMessage("success", "Logo 已上传并关联");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "上传 Logo 失败"));
    } finally {
      setWorking(null);
    }
  };

  const deletePrimaryLogo = async () => {
    if (!primaryLogo) return;
    setWorking(`delete-link-${primaryLogo.id}`);
    setMessage(null);
    try {
      await brandsApi.deleteAssetLink(id, primaryLogo.id);
      await mutateLinks();
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "移除 Logo 失败"));
    } finally {
      setWorking(null);
    }
  };

  const suggestVoiceFromFile = async (file: File) => {
    setWorking("suggest-voice");
    setMessage(null);
    try {
      const submitted = await brandsApi.createVoiceSuggestionJob(id, { file });
      setVoiceJob(submitted);
      const result = await pollBrandVoiceSuggestion(id, submitted.id);
      setVoiceJob(result);
      if (result.status !== "completed" || !result.suggestion) {
        throw new Error(result.error_message || (result.status === "cancelled" ? "品牌语气建议已取消" : "品牌语气建议未完成"));
      }
      setBrandVoice(result.suggestion);
      showMessage("success", "品牌语气已提取");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "提取品牌语气失败"));
    } finally {
      setWorking(null);
    }
  };

  const cancelVoiceSuggestion = async () => {
    if (!voiceJob || !["pending", "running"].includes(voiceJob.status)) return;
    try {
      const cancelled = await brandsApi.cancelVoiceSuggestionJob(id, voiceJob.id);
      setVoiceJob(cancelled);
      showMessage("error", cancelled.status === "cancelled" ? "品牌语气建议已取消" : "已请求取消，结果不会自动保存");
    } catch (err) {
      showMessage("error", getApiErrorMessage(err, "取消品牌语气建议失败"));
    }
  };

  if (kitLoading) {
    return (
      <div className="flex min-h-[420px] items-center justify-center text-sm text-slate-400">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        正在读取品牌资料...
      </div>
    );
  }

  if (kitError || !kit) {
    return (
      <div className="mx-auto max-w-4xl rounded-xl border border-red-100 bg-white p-8 text-red-600">
        {getApiErrorMessage(kitError, "品牌资料读取失败")}
      </div>
    );
  }

  const primaryHex = colors.find((color) => color.role === "primary")?.hex || "#1E5EEF";
  const secondaryHex = colors.find((color) => color.role === "secondary")?.hex || "#6366F1";
  const titleFont = fonts.find((font) => font.role === "title")?.font_name || "Noto Sans SC";
  const bodyFont = fonts.find((font) => font.role === "body")?.font_name || "Inter";
  const scopeLabel = kit.scope_type === "workspace" ? "企业级规范" : "商品级规范";

  return (
    <div className="mx-auto max-w-[920px] px-4 py-6 md:px-8">
      <div className="mb-6 flex flex-col gap-4 border-b border-gray-200 pb-5 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          <Link
            href="/content/brands"
            className="mt-1 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-gray-200 text-slate-500 transition-all duration-200 hover:bg-slate-50 hover:text-slate-800"
            aria-label="返回品牌资产"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div className="min-w-0">
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <span className="rounded-lg bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">{scopeLabel}</span>
              <span className="text-xs text-slate-400">更新于 {formatDate(kit.updated_at)}</span>
            </div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900 md:text-[26px]">配置统一品牌规范</h1>
            <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-500">
              维护语气、标识、配色和字体，保存后供内容生产链路统一引用。
            </p>
          </div>
        </div>
        <button
          onClick={saveKit}
          disabled={working !== null}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white shadow-sm transition-all duration-200 hover:bg-blue-700 hover:shadow-md disabled:cursor-not-allowed disabled:opacity-50"
        >
          {working === "save-kit" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          保存配置
        </button>
      </div>

      {message && (
        <div
          className={`mb-5 inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium ${
            message.type === "success" ? "border-emerald-100 bg-emerald-50 text-emerald-700" : "border-red-100 bg-red-50 text-red-600"
          }`}
        >
          <Check className="h-4 w-4" />
          {message.text}
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
        <aside className="space-y-5">
          <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold tracking-tight text-slate-900">当前规范</h2>
            <div className="mt-4 space-y-3">
              <SummaryLine label="名称" value={name || "未命名"} />
              <SummaryLine label="语气摘要" value={compactText(brandVoice)} />
              <SummaryLine label="Logo" value={primaryLogo ? "已关联" : "未上传"} />
              <SummaryLine label="色值" value={`${colors.length} 个`} />
              <SummaryLine label="字体" value={`${fonts.length} 项`} />
            </div>
          </section>

          <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold tracking-tight text-slate-900">品牌引用预览</h2>
            <div className="mt-4 overflow-hidden rounded-lg border border-gray-200 bg-slate-950 text-white">
              <div className="h-2" style={{ backgroundColor: secondaryHex }} />
              <div className="p-4" style={{ backgroundColor: primaryHex }}>
                <div className="mb-10 inline-flex rounded-lg bg-white/20 px-2.5 py-1 text-xs font-semibold">
                  {scopeLabel}
                </div>
                <div className="text-xl font-semibold tracking-tight" style={{ fontFamily: titleFont }}>
                  {name || "未命名品牌"}
                </div>
                <p className="mt-3 line-clamp-3 text-sm leading-6 text-white/85" style={{ fontFamily: bodyFont }} title={brandVoice || undefined}>
                  {compactText(brandVoice, 120)}
                </p>
              </div>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-3">
              <ColorPreview label="主色" value={primaryHex} />
              <ColorPreview label="辅助色" value={secondaryHex} />
            </div>
          </section>
        </aside>

        <main className="min-w-0 space-y-5">
          <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center gap-2">
              <FileText className="h-4 w-4 text-blue-600" />
              <h2 className="text-sm font-semibold tracking-tight text-slate-900">基础资料</h2>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <label className="block">
                <span className="text-xs font-semibold text-slate-500">规范名称</span>
                <input
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="输入规范名称"
                  className="mt-2 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm transition-all duration-200 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </label>
              <label className="block">
                <span className="text-xs font-semibold text-slate-500">说明</span>
                <input
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                  placeholder="填写使用范围或注意事项"
                  className="mt-2 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm transition-all duration-200 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </label>
            </div>
          </section>

          <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-blue-600" />
                <h2 className="text-sm font-semibold tracking-tight text-slate-900">品牌语气</h2>
              </div>
              <div className="flex items-center gap-2">
                {voiceJob && ["pending", "running"].includes(voiceJob.status) && (
                  <button
                    type="button"
                    onClick={cancelVoiceSuggestion}
                    className="rounded-lg border border-gray-200 px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  >
                    取消生成
                  </button>
                )}
                <label className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-slate-700 transition-all duration-200 hover:bg-slate-50">
                  {working === "suggest-voice" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                  {working === "suggest-voice" ? "正在生成建议" : "从资料提取语气"}
                  <input
                    type="file"
                    className="hidden"
                    disabled={working === "suggest-voice"}
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) suggestVoiceFromFile(file);
                      event.currentTarget.value = "";
                    }}
                  />
                </label>
              </div>
            </div>
            <textarea
              value={brandVoice}
              onChange={(event) => setBrandVoice(event.target.value)}
              placeholder="填写品牌语气要求"
              className="min-h-[150px] w-full resize-y rounded-lg border border-gray-300 px-3 py-2 text-sm leading-6 text-slate-700 transition-all duration-200 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <div className="mt-4 flex flex-col gap-2 text-sm sm:flex-row sm:items-center">
              <span className="shrink-0 text-xs font-semibold text-slate-400">快速套用</span>
              <div className="flex flex-wrap gap-2">
                {voicePresets.map((preset) => (
                  <button
                    key={preset.label}
                    onClick={() => applyVoicePreset(preset.text)}
                    disabled={working !== null}
                    className="rounded-lg bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-600 transition-all duration-200 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-50"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
          </section>

          <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center gap-2">
              <Upload className="h-4 w-4 text-blue-600" />
              <h2 className="text-sm font-semibold tracking-tight text-slate-900">Logo 管理</h2>
            </div>
            <div className="rounded-xl border border-dashed border-gray-200 bg-slate-50 p-6">
              {primaryLogo ? (
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex min-w-0 items-center gap-4">
                    <div className="flex h-20 w-28 shrink-0 items-center justify-center rounded-lg border border-gray-200 bg-white p-3">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={brandsApi.assetFileUrl(primaryLogo.asset_id)} alt="Logo" className="max-h-14 max-w-full object-contain" />
                    </div>
                    <div className="min-w-0">
                      <div className="text-sm font-semibold text-slate-900">主 Logo</div>
                      <div className="mt-1 text-xs text-slate-400">已关联到当前品牌规范。</div>
                    </div>
                  </div>
                  <button
                    onClick={deletePrimaryLogo}
                    disabled={working !== null}
                    className="inline-flex items-center justify-center gap-2 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-slate-600 transition-all duration-200 hover:border-red-100 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                  >
                    <X className="h-4 w-4" />
                    移除
                  </button>
                </div>
              ) : (
                <label className="flex cursor-pointer flex-col items-center justify-center gap-3 rounded-lg bg-white px-4 py-8 text-center transition-all duration-200 hover:bg-blue-50">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-gray-200 bg-white text-slate-500">
                    {working === "upload-asset" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                  </div>
                  <div>
                    <div className="text-sm font-medium text-slate-700">上传企业 Logo 图片</div>
                    <div className="mt-1 text-xs text-slate-400">支持 PNG、JPG、WEBP、SVG</div>
                  </div>
                  <input
                    type="file"
                    className="hidden"
                    accept="image/*"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) uploadAsset(file);
                    }}
                  />
                </label>
              )}
              {alternateLogos.length > 0 ? (
                <div className="mt-4 flex flex-wrap gap-3 border-t border-gray-200 pt-4">
                  {alternateLogos.map((logo) => (
                    <div key={logo.id} className="rounded-lg border border-gray-200 bg-white px-3 py-2">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={brandsApi.assetFileUrl(logo.asset_id)} alt="备用 Logo" className="h-8 max-w-24 object-contain" />
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          </section>

          <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center justify-between gap-4">
              <div className="flex items-center gap-2">
                <Palette className="h-4 w-4 text-blue-600" />
                <h2 className="text-sm font-semibold tracking-tight text-slate-900">色彩系统</h2>
              </div>
              <button
                onClick={addColor}
                disabled={working !== null}
                className="inline-flex items-center justify-center gap-1 rounded-lg bg-blue-50 px-4 py-2 text-sm font-medium text-blue-700 transition-all duration-200 hover:bg-blue-100 disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
                添加色值
              </button>
            </div>
            {colors.length === 0 ? (
              <div className="rounded-lg border border-dashed border-gray-200 bg-slate-50 p-6 text-center text-sm text-slate-400">
                暂无配置色彩
              </div>
            ) : (
              <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,14rem),1fr))] gap-3">
                {colors.map((color) => (
                  <div key={color.id} className="flex items-center gap-3 rounded-lg border border-gray-200 bg-slate-50 p-3">
                    <div className="relative h-10 w-10 shrink-0 overflow-hidden rounded-lg border border-white shadow-sm" style={{ backgroundColor: color.hex }}>
                      <input
                        type="color"
                        value={color.hex}
                        disabled={working !== null}
                        onChange={(event) => void saveColor(color, event.target.value)}
                        className="absolute inset-0 h-[200%] w-[200%] -translate-x-1/4 -translate-y-1/4 cursor-pointer opacity-0"
                        aria-label={`${color.role} 色值`}
                      />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="text-xs font-semibold capitalize text-slate-400">{color.role}</div>
                      <input
                        type="text"
                        value={colorDrafts[color.id] ?? color.hex}
                        disabled={working !== null}
                        onChange={(event) => setColorDrafts((current) => ({ ...current, [color.id]: event.target.value }))}
                        onBlur={(event) => void saveColor(color, event.target.value)}
                        onKeyDown={(event) => { if (event.key === "Enter") event.currentTarget.blur(); }}
                        className="mt-1 w-full bg-transparent text-sm font-semibold uppercase text-slate-800 outline-none"
                        aria-label={`${color.role} 色值文本`}
                      />
                    </div>
                    <button
                      onClick={() => deleteColor(color)}
                      disabled={working !== null}
                      className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-400 transition-all duration-200 hover:bg-white hover:text-red-500 disabled:opacity-50"
                      aria-label="删除色值"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center gap-2">
              <Type className="h-4 w-4 text-blue-600" />
              <h2 className="text-sm font-semibold tracking-tight text-slate-900">字体系统</h2>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              {(["title", "body"] as const).map((role) => {
                const font = fonts.find((item) => item.role === role);
                return (
                  <label key={role} className="block rounded-lg border border-gray-200 bg-slate-50 p-4">
                    <span className="text-xs font-semibold text-slate-400">{role === "title" ? "标题字体" : "正文字体"}</span>
                    <select
                      value={font?.font_name ?? ""}
                      onChange={(event) => setNamedFont(role, event.target.value)}
                      className="mt-2 w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm font-medium text-slate-800 transition-all duration-200 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500"
                    >
                      <option value="">未设置</option>
                      {fontOptions.map((option) => (
                        <option key={option} value={option}>
                          {option}
                        </option>
                      ))}
                    </select>
                  </label>
                );
              })}
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}

function SummaryLine({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-3">
      <div className="text-xs font-semibold text-slate-400">{label}</div>
      <div className="mt-1 line-clamp-2 text-sm font-semibold leading-5 text-slate-800" title={value}>{value}</div>
    </div>
  );
}

function ColorPreview({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-3">
      <div className="text-xs font-semibold text-slate-400">{label}</div>
      <div className="mt-2 flex min-w-0 items-center gap-2">
        <span className="h-4 w-4 shrink-0 rounded-full border border-white shadow-sm" style={{ backgroundColor: value }} />
        <span className="truncate text-sm font-semibold text-slate-800" title={value}>{value}</span>
      </div>
    </div>
  );
}
