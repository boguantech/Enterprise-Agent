"use client";

import { FormEvent, useMemo, useRef, useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { Edit3, Plus, RefreshCw, Search, Trash2, Users, X } from "lucide-react";
import { authApi } from "@/lib/api/auth";
import { useGeneralStore } from "@/lib/store";
import { Pager } from "@/components/ui/pager";
import {
  kolsApi,
  type KOLProfileCreate,
  type KOLProfileResponse,
  type WorkspaceKOLRelationCreate,
  type WorkspaceKOLRelationResponse,
} from "@/lib/api/kols";
import { getApiErrorMessage } from "@/lib/api/http";
import { contentPlatformLabel } from "@/lib/content-labels";

type TabKey = "profiles" | "relations";
type ActiveFilter = "active" | "inactive" | "all";

const profileDefaults: KOLProfileCreate = {
  platform: "",
  handle: "",
  display_name: "",
  niche: "",
  follower_count: null,
  avg_views: null,
  engagement_rate: null,
  language: "zh-CN",
  region: "",
  price_tier: "",
  content_style_tags: [],
  profile_url: "",
  notes: "",
  is_active: true,
};

const relationDefaults: Omit<WorkspaceKOLRelationCreate, "workspace_id"> = {
  kol_profile_id: "",
  status: "prospect",
  is_preferred: false,
  fit_score: null,
  average_roi_p50: null,
  notes: "",
};

function numberOrNull(value: FormDataEntryValue | null) {
  const text = String(value ?? "").trim();
  return text ? Number(text) : null;
}

function splitTags(value: FormDataEntryValue | null) {
  return String(value ?? "")
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);
}

function formatNumber(value?: number | null) {
  if (value === null || value === undefined) return "-";
  return new Intl.NumberFormat("zh-CN").format(value);
}

function statusLabel(status?: string | null) {
  const labels: Record<string, string> = {
    prospect: "潜在",
    active: "合作中",
    paused: "暂停",
    blocked: "屏蔽",
  };
  return labels[status ?? ""] ?? status ?? "-";
}

function toKolsBusinessError(error: unknown, fallback = "请求失败，请稍后重试") {
  const message = getApiErrorMessage(error, fallback);
  if (message === "KOL profile already exists") {
    return "该平台账号已存在，请勿重复创建。";
  }
  if (message === "Workspace-KOL relation already exists") {
    return "当前企业已存在该达人合作关系，请勿重复创建。";
  }
  if (/request\s+failed|status\s+code\s+\d+/i.test(message)) {
    return "请求暂未完成，请检查必填内容后重试。";
  }
  return message;
}

export default function KolsPage() {
  const [tab, setTab] = useState<TabKey>("profiles");
  const [profilePage, setProfilePage] = useState(1);
  const [relationPage, setRelationPage] = useState(1);
  const [query, setQuery] = useState("");
  const [platform, setPlatform] = useState("");
  const [niche, setNiche] = useState("");
  const [activeFilter, setActiveFilter] = useState<ActiveFilter>("active");
  const [relationStatus, setRelationStatus] = useState("");
  const [profileDialog, setProfileDialog] = useState<KOLProfileResponse | "create" | null>(null);
  const [relationDialog, setRelationDialog] = useState<WorkspaceKOLRelationResponse | "create" | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [fitScoreError, setFitScoreError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const submitLockRef = useRef(false);
  const { mutate: mutateSWR } = useSWRConfig();

  const { data: me } = useSWR("auth-me", authApi.me);
  // Follow the Workspace selected in the sidebar switcher. Falling back to the
  // identity's own Workspace keeps first paint working before the store hydrates.
  const storeWorkspaceId = useGeneralStore((state) => state.currentWorkspace?.id ?? null);
  const workspaceId = storeWorkspaceId ?? me?.workspace_id ?? null;

  const profileKey = ["kol-profiles", query, platform, niche, activeFilter, profilePage];
  const relationKey = workspaceId ? ["kol-relations", workspaceId, relationStatus, relationPage] : null;

  const {
    data: profilesPage,
    error: profilesError,
    isLoading: profilesLoading,
    mutate: mutateProfiles,
  } = useSWR(profileKey, () =>
    kolsApi.listProfiles({
      q: query || null,
      platform: platform || null,
      niche: niche || null,
      activity: activeFilter,
      page: profilePage,
      page_size: 10,
    }),
    {
      onSuccess: (page) => {
        const totalPages = Math.max(1, Math.ceil(page.total / page.page_size));
        if (profilePage > totalPages) setProfilePage(totalPages);
      },
    },
  );

  const { data: profileOptionsPage, mutate: mutateProfileOptions } = useSWR("kol-profile-options", () =>
    kolsApi.listProfiles({ active_only: false, page: 1, page_size: 100 })
  );

  const {
    data: relationsPage,
    error: relationsError,
    isLoading: relationsLoading,
    mutate: mutateRelations,
  } = useSWR(relationKey, () =>
    kolsApi.listRelations({
      workspace_id: workspaceId,
      status: relationStatus || null,
      page: relationPage,
      page_size: 10,
    }),
    {
      onSuccess: (page) => {
        const totalPages = Math.max(1, Math.ceil(page.total / page.page_size));
        if (relationPage > totalPages) setRelationPage(totalPages);
      },
    },
  );

  const profiles = useMemo(() => profilesPage?.items ?? [], [profilesPage?.items]);
  const relations = relationsPage?.items ?? [];
  const profileOptions = useMemo(() => profileOptionsPage?.items ?? [], [profileOptionsPage?.items]);
  const profileMap = useMemo(() => new Map(profileOptions.map((item) => [item.id, item])), [profileOptions]);

  const refresh = () => {
    mutateProfiles();
    mutateProfileOptions();
    mutateRelations();
  };

  const submitProfile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitLockRef.current) return;
    submitLockRef.current = true;
    setSubmitting(true);
    setFormError(null);
    const data = new FormData(event.currentTarget);
    const payload: KOLProfileCreate = {
      platform: String(data.get("platform") || "").trim(),
      handle: String(data.get("handle") || "").trim(),
      display_name: String(data.get("display_name") || "").trim(),
      niche: String(data.get("niche") || "").trim(),
      follower_count: numberOrNull(data.get("follower_count")),
      avg_views: numberOrNull(data.get("avg_views")),
      engagement_rate: numberOrNull(data.get("engagement_rate")),
      language: String(data.get("language") || "zh-CN").trim(),
      region: String(data.get("region") || "").trim() || null,
      price_tier: String(data.get("price_tier") || "").trim() || null,
      content_style_tags: splitTags(data.get("content_style_tags")),
      profile_url: String(data.get("profile_url") || "").trim() || null,
      notes: String(data.get("notes") || "").trim() || null,
      is_active: data.get("is_active") === "on",
    };
    try {
      if (profileDialog === "create") {
        await kolsApi.createProfile(payload);
      } else if (profileDialog) {
        await kolsApi.updateProfile(profileDialog.id, payload);
      }
      await Promise.all([mutateProfiles(), mutateProfileOptions()]);
      setProfileDialog(null);
    } catch (error) {
      setFormError(toKolsBusinessError(error, "保存达人档案失败"));
    } finally {
      submitLockRef.current = false;
      setSubmitting(false);
    }
  };

  const submitRelation = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!workspaceId) {
      setFormError("当前账号未绑定企业，无法维护合作关系");
      return;
    }
    setFormError(null);
    setFitScoreError(null);
    const data = new FormData(event.currentTarget);
    const fitScore = numberOrNull(data.get("fit_score"));
    if (fitScore !== null && (fitScore < 0 || fitScore > 1)) {
      setFitScoreError("匹配度必须在 0–1 之间");
      return;
    }
    if (submitLockRef.current) return;
    submitLockRef.current = true;
    setSubmitting(true);
    const payload: WorkspaceKOLRelationCreate = {
      workspace_id: workspaceId,
      kol_profile_id: String(data.get("kol_profile_id") || "").trim(),
      status: String(data.get("status") || "prospect"),
      is_preferred: data.get("is_preferred") === "on",
      fit_score: fitScore,
      average_roi_p50: numberOrNull(data.get("average_roi_p50")),
      notes: String(data.get("notes") || "").trim() || null,
    };
    try {
      if (relationDialog === "create") {
        await kolsApi.createRelation(payload);
      } else if (relationDialog) {
        await kolsApi.updateRelation(relationDialog.id, {
          status: payload.status,
          is_preferred: payload.is_preferred,
          fit_score: payload.fit_score,
          average_roi_p50: payload.average_roi_p50,
          notes: payload.notes,
        });
      }
      await mutateRelations();
      setRelationDialog(null);
    } catch (error) {
      setFormError(toKolsBusinessError(error, "保存合作关系失败"));
    } finally {
      submitLockRef.current = false;
      setSubmitting(false);
    }
  };

  const deleteProfile = async (profile: KOLProfileResponse) => {
    if (!window.confirm(`确认删除达人档案「${profile.display_name}」？`)) return;
    await kolsApi.deleteProfile(profile.id);
    if (profiles.length === 1 && profilePage > 1) {
      const nextPage = Math.max(1, profilePage - 1);
      const nextKey = ["kol-profiles", query, platform, niche, activeFilter, nextPage];
      const refreshedPage = await kolsApi.listProfiles({
        q: query || null,
        platform: platform || null,
        niche: niche || null,
        activity: activeFilter,
        page: nextPage,
        page_size: 10,
      });
      await mutateSWR(nextKey, refreshedPage, { revalidate: false });
      setProfilePage(nextPage);
    } else {
      await mutateProfiles();
    }
    await mutateProfileOptions();
  };

  const deleteRelation = async (relation: WorkspaceKOLRelationResponse) => {
    if (!window.confirm("确认删除这条合作关系？")) return;
    await kolsApi.deleteRelation(relation.id);
    mutateRelations();
  };

  const profileInitial = profileDialog && profileDialog !== "create" ? profileDialog : profileDefaults;
  const relationInitial = relationDialog && relationDialog !== "create" ? relationDialog : relationDefaults;

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 border-b border-slate-200 pb-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold text-blue-600">
            <Users className="w-4 h-4" />
            达人资源
          </div>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">达人管理</h1>
          <p className="mt-1 text-sm text-slate-500">维护达人档案和当前企业的合作关系。</p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600 shadow-sm">
          当前企业
        </div>
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-[320px_minmax(0,1fr)]">
        <aside className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-bold text-slate-900">筛选与动作</h2>
              <p className="mt-1 text-xs text-slate-500">按档案或合作名单快速定位。</p>
            </div>
            <button onClick={refresh} className="rounded-lg p-2 text-slate-500 transition-all duration-200 hover:bg-slate-100" title="刷新">
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>

          <div className="mt-4 grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-sm font-semibold text-slate-600">
            {[
              ["profiles", "达人池"],
              ["relations", "合作名单"],
            ].map(([id, label]) => (
              <button
                key={id}
                onClick={() => setTab(id as TabKey)}
                className={`rounded-lg px-3 py-2 transition-all duration-200 ${tab === id ? "bg-white text-blue-700 shadow-sm" : "hover:text-slate-900"}`}
              >
                {label}
              </button>
            ))}
          </div>

          <button onClick={() => (tab === "profiles" ? setProfileDialog("create") : setRelationDialog("create"))} className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-all duration-200 hover:bg-blue-700 active:scale-95">
            <Plus className="w-4 h-4" />
            {tab === "profiles" ? "新增达人档案" : "新增合作关系"}
          </button>

          {tab === "profiles" ? (
            <div className="mt-4 space-y-3">
              <label className="relative block">
                <Search className="absolute left-3 top-1/2 w-4 h-4 -translate-y-1/2 text-slate-400" />
                <input value={query} onChange={(event) => { setQuery(event.target.value); setProfilePage(1); }} placeholder="搜索名称、账号或领域" className="w-full rounded-lg border border-gray-300 bg-white py-2 pl-9 pr-3 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" />
              </label>
              <input value={platform} onChange={(event) => { setPlatform(event.target.value); setProfilePage(1); }} placeholder="平台" className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" />
              <input value={niche} onChange={(event) => { setNiche(event.target.value); setProfilePage(1); }} placeholder="擅长领域" className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500" />
              <select value={activeFilter} onChange={(event) => { setActiveFilter(event.target.value as ActiveFilter); setProfilePage(1); }} className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500">
                <option value="active">仅启用</option>
                <option value="inactive">仅停用</option>
                <option value="all">全部</option>
              </select>
            </div>
          ) : (
            <div className="mt-4 space-y-2">
              <label className="text-xs font-semibold text-slate-500">关系状态</label>
              <select value={relationStatus} onChange={(event) => { setRelationStatus(event.target.value); setRelationPage(1); }} className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500">
                <option value="">全部</option>
                <option value="prospect">潜在</option>
                <option value="active">合作中</option>
                <option value="paused">暂停</option>
                <option value="blocked">屏蔽</option>
              </select>
            </div>
          )}
        </aside>

        <section className="min-w-0 space-y-3">
          <div className="flex flex-col gap-2 rounded-xl border border-slate-200 bg-white p-4 shadow-sm md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="font-bold text-slate-900">{tab === "profiles" ? "达人池" : "合作名单"}</h2>
              <p className="mt-1 text-xs text-slate-500">
                {tab === "profiles" ? "沉淀可复用达人档案，供合作关系选择。" : "维护当前企业与达人之间的合作状态。"}
              </p>
            </div>
            <span className="text-sm text-slate-500">
              共 {tab === "profiles" ? profilesPage?.total ?? 0 : relationsPage?.total ?? 0} 条
            </span>
          </div>

          {tab === "profiles" ? (
            <>
              <DataPanel loading={profilesLoading} error={profilesError} empty={!profiles.length} emptyText="暂无符合条件的达人档案">
                <table className="w-full min-w-[920px] text-left text-sm">
                  <thead className="bg-slate-50 text-xs text-slate-500">
                    <tr>
                      <th className="px-4 py-3">达人</th>
                      <th className="px-4 py-3 whitespace-nowrap">平台 / 领域</th>
                      <th className="px-4 py-3 whitespace-nowrap">粉丝 / 平均播放</th>
                      <th className="px-4 py-3 whitespace-nowrap">互动率</th>
                      <th className="px-4 py-3 whitespace-nowrap">状态</th>
                      <th className="px-4 py-3 text-right whitespace-nowrap">操作</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {profiles.map((profile) => (
                      <tr key={profile.id} className="hover:bg-slate-50/60">
                        <td className="px-4 py-3">
                          <div className="font-semibold text-slate-900">{profile.display_name}</div>
                          <div className="text-xs text-slate-500">{profile.handle}</div>
                        </td>
                        <td className="px-4 py-3 text-slate-600 whitespace-nowrap">{contentPlatformLabel(profile.platform)} / {profile.niche}</td>
                        <td className="px-4 py-3 text-slate-600 whitespace-nowrap">{formatNumber(profile.follower_count)} / {formatNumber(profile.avg_views)}</td>
                        <td className="px-4 py-3 text-slate-600 whitespace-nowrap">{profile.engagement_rate ?? "-"}</td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className={`inline-block whitespace-nowrap rounded px-2 py-1 text-xs font-semibold ${profile.is_active ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"}`}>
                            {profile.is_active ? "启用" : "停用"}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <RowActions onEdit={() => setProfileDialog(profile)} onDelete={() => deleteProfile(profile)} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </DataPanel>
              <Pager page={profilePage} total={profilesPage?.total ?? 0} pageSize={profilesPage?.page_size ?? 10} onPage={setProfilePage} />
            </>
          ) : (
            <>
              <DataPanel loading={relationsLoading || !workspaceId} error={relationsError} empty={!relations.length} emptyText={workspaceId ? "暂无合作关系" : "当前账号未绑定企业"}>
                <table className="w-full min-w-[760px] text-left text-sm">
                  <thead className="bg-slate-50 text-xs text-slate-500">
                    <tr>
                      <th className="px-4 py-3">达人</th>
                      <th className="px-4 py-3">状态</th>
                      <th className="px-4 py-3">优先</th>
                      <th className="px-4 py-3">匹配度 / 预估回报</th>
                      <th className="px-4 py-3">备注</th>
                      <th className="px-4 py-3 text-right">操作</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {relations.map((relation) => {
                      const profile = relation.kol_profile ?? profileMap.get(relation.kol_profile_id);
                      return (
                        <tr key={relation.id} className="hover:bg-slate-50/60">
                          <td className="px-4 py-3">
                            <div className="font-semibold text-slate-900">{profile?.display_name ?? relation.kol_profile_id}</div>
                            <div className="text-xs text-slate-500">{profile ? `${contentPlatformLabel(profile.platform)} / ${profile.niche}` : "档案信息待刷新"}</div>
                          </td>
                          <td className="px-4 py-3 text-slate-600">{statusLabel(relation.status)}</td>
                          <td className="px-4 py-3 text-slate-600">{relation.is_preferred ? "是" : "否"}</td>
                          <td className="px-4 py-3 text-slate-600">{relation.fit_score ?? "-"} / {relation.average_roi_p50 ?? "-"}</td>
                          <td className="max-w-xs truncate px-4 py-3 text-slate-600" title={relation.notes || undefined}>{relation.notes || "-"}</td>
                          <td className="px-4 py-3 text-right">
                            <RowActions onEdit={() => setRelationDialog(relation)} onDelete={() => deleteRelation(relation)} />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </DataPanel>
              <Pager page={relationPage} total={relationsPage?.total ?? 0} pageSize={relationsPage?.page_size ?? 10} onPage={setRelationPage} />
            </>
          )}
        </section>
      </div>

      {profileDialog && (
        <Modal title={profileDialog === "create" ? "新增达人档案" : "编辑达人档案"} onClose={() => !submitting && setProfileDialog(null)} error={formError}>
          <form onSubmit={submitProfile} className="grid gap-3 md:grid-cols-2">
            <TextInput name="platform" label="平台" defaultValue={profileInitial.platform} required />
            <TextInput name="handle" label="平台账号" defaultValue={profileInitial.handle} required />
            <TextInput name="display_name" label="达人名称" defaultValue={profileInitial.display_name} required />
            <TextInput name="niche" label="擅长领域" defaultValue={profileInitial.niche} required />
            <TextInput name="follower_count" label="粉丝数" type="number" defaultValue={profileInitial.follower_count ?? ""} />
            <TextInput name="avg_views" label="平均播放" type="number" defaultValue={profileInitial.avg_views ?? ""} />
            <TextInput name="engagement_rate" label="达人互动率" type="number" step="0.0001" defaultValue={profileInitial.engagement_rate ?? ""} />
            <TextInput name="language" label="语言" defaultValue={profileInitial.language} />
            <TextInput name="region" label="地区" defaultValue={profileInitial.region ?? ""} />
            <TextInput name="price_tier" label="报价区间" defaultValue={profileInitial.price_tier ?? ""} />
            <TextInput name="content_style_tags" label="风格标签（逗号分隔）" defaultValue={(profileInitial.content_style_tags ?? []).join(", ")} />
            <TextInput name="profile_url" label="主页链接" defaultValue={profileInitial.profile_url ?? ""} />
            <label className="md:col-span-2 text-sm">
              <span className="mb-1 block font-medium text-slate-700">备注</span>
              <textarea name="notes" defaultValue={profileInitial.notes ?? ""} className="min-h-20 w-full rounded-lg border border-slate-200 px-3 py-2 outline-none focus:border-blue-500" />
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input name="is_active" type="checkbox" defaultChecked={profileInitial.is_active} />
              启用
            </label>
            <FormActions onCancel={() => setProfileDialog(null)} submitting={submitting} />
          </form>
        </Modal>
      )}

      {relationDialog && (
        <Modal title={relationDialog === "create" ? "新增合作关系" : "编辑合作关系"} onClose={() => !submitting && setRelationDialog(null)} error={formError}>
          <form onSubmit={submitRelation} noValidate className="grid gap-3 md:grid-cols-2">
            <label className="md:col-span-2 text-sm">
              <span className="mb-1 block font-medium text-slate-700">达人档案</span>
              <select name="kol_profile_id" defaultValue={relationInitial.kol_profile_id} disabled={relationDialog !== "create"} required className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 outline-none focus:border-blue-500 disabled:bg-slate-50">
                <option value="" disabled hidden>请选择达人</option>
                {profileOptions.map((profile) => (
                  <option key={profile.id} value={profile.id}>{profile.display_name} / {profile.platform}</option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              <span className="mb-1 block font-medium text-slate-700">状态</span>
              <select name="status" defaultValue={relationInitial.status} className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 outline-none focus:border-blue-500">
                <option value="prospect">潜在</option>
                <option value="active">合作中</option>
                <option value="paused">暂停</option>
                <option value="blocked">屏蔽</option>
              </select>
            </label>
            <label className="text-sm">
              <span className="mb-1 block font-medium text-slate-700">匹配度（0–1）</span>
              <input
                name="fit_score"
                type="number"
                min="0"
                max="1"
                step="0.01"
                defaultValue={relationInitial.fit_score ?? ""}
                aria-invalid={fitScoreError ? true : undefined}
                aria-describedby={fitScoreError ? "kol-fit-score-error" : undefined}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 outline-none focus:border-blue-500"
              />
              {fitScoreError ? (
                <span id="kol-fit-score-error" data-testid="kol-fit-score-error" className="mt-1 block text-xs text-red-600">
                  {fitScoreError}
                </span>
              ) : null}
            </label>
            <TextInput name="average_roi_p50" label="预估回报" type="number" step="0.01" defaultValue={relationInitial.average_roi_p50 ?? ""} />
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input name="is_preferred" type="checkbox" defaultChecked={relationInitial.is_preferred} />
              优先合作
            </label>
            <label className="md:col-span-2 text-sm">
              <span className="mb-1 block font-medium text-slate-700">备注</span>
              <textarea name="notes" defaultValue={relationInitial.notes ?? ""} className="min-h-20 w-full rounded-lg border border-slate-200 px-3 py-2 outline-none focus:border-blue-500" />
            </label>
            <FormActions onCancel={() => setRelationDialog(null)} submitting={submitting} />
          </form>
        </Modal>
      )}
    </div>
  );
}

function DataPanel({
  loading,
  error,
  empty,
  emptyText,
  children,
}: {
  loading: boolean;
  error: unknown;
  empty: boolean;
  emptyText: string;
  children: React.ReactNode;
}) {
  if (loading) return <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">正在加载达人资料...</div>;
  if (error) return <div className="rounded-xl border border-red-100 bg-red-50 p-6 text-sm text-red-700">{toKolsBusinessError(error)}</div>;
  if (empty) return <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">{emptyText}</div>;
  return <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"><div className="overflow-x-auto">{children}</div></div>;
}

function RowActions({ onEdit, onDelete }: { onEdit: () => void; onDelete: () => void }) {
  return (
    <div className="inline-flex gap-1">
      <button onClick={onEdit} className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900" title="编辑">
        <Edit3 className="w-4 h-4" />
      </button>
      <button onClick={onDelete} className="rounded p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600" title="删除">
        <Trash2 className="w-4 h-4" />
      </button>
    </div>
  );
}


function Modal({ title, error, onClose, children }: { title: string; error: string | null; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 px-4" onClick={(event) => event.target === event.currentTarget && onClose()}>
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl bg-white p-6 shadow-md">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-900">{title}</h2>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
            <X className="w-5 h-5" />
          </button>
        </div>
        {error && <div className="mb-4 rounded-lg border border-red-100 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
        {children}
      </div>
    </div>
  );
}

function TextInput({ label, ...props }: React.InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="text-sm">
      <span className="mb-1 block font-medium text-slate-700">{label}</span>
      <input {...props} className="w-full rounded-lg border border-slate-200 px-3 py-2 outline-none focus:border-blue-500" />
    </label>
  );
}

function FormActions({ onCancel, submitting }: { onCancel: () => void; submitting: boolean }) {
  return (
    <div className="md:col-span-2 flex justify-end gap-2 border-t border-slate-100 pt-4">
      <button type="button" onClick={onCancel} disabled={submitting} className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50">取消</button>
      <button type="submit" disabled={submitting} aria-busy={submitting} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50">
        {submitting ? "提交中…" : "保存"}
      </button>
    </div>
  );
}
