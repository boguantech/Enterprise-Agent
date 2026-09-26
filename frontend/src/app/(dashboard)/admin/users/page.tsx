"use client";

import { useMemo, useState } from "react";
import useSWR from "swr";
import {
  CheckCircle,
  ChevronLeft,
  ChevronRight,
  KeyRound,
  Loader2,
  Plus,
  RefreshCcw,
  Search,
  ShieldCheck,
  UserPlus,
} from "lucide-react";

import {
  adminApi,
  governanceApi,
  type AccountCreateRequest,
  type AccountResponse,
  type CapabilityPresetResponse,
  type DamRole,
  type ProviderAuthorizationResponse,
  type ProviderConfigResponse,
  type QuotaPolicyResponse,
} from "@/lib/api/admin";
import { getApiErrorMessage } from "@/lib/api/http";
import { authApi } from "@/lib/api/auth";
import { ContentDomainRefusal } from "@/components/content-domain-refusal";
import { RouteAccessRefusal } from "@/components/route-access-refusal";
import { canOpenArea } from "@/lib/route-access";
import { workspacesApi, type WorkspaceResponse } from "@/lib/api/workspaces";
import {
  CAPABILITY_LABELS,
  capabilityLabel,
  damRoleLabel,
  governanceStatusLabel,
  objectTypeLabel,
  providerKindLabel,
} from "@/lib/content-labels";

type AccountFormState = {
  email: string;
  password: string;
  workspace_id: string;
  content_role: "super_admin" | "workspace_admin" | "content_user";
  access: "content" | "dam" | "both";
  dam_role: DamRole;
};

const initialForm: AccountFormState = {
  email: "",
  password: "",
  workspace_id: "",
  content_role: "content_user",
  access: "content",
  dam_role: "dam_downloader",
};

function domainFormLabel(access: AccountResponse["access"]): string {
  if (access === "dam") return "纯 DAM";
  if (access === "both") return "跨域";
  return "纯 Content";
}

function domainFormTone(access: AccountResponse["access"]): string {
  if (access === "dam") return "bg-amber-50 text-amber-700";
  if (access === "both") return "bg-emerald-50 text-emerald-700";
  return "bg-slate-100 text-slate-600";
}

function workspaceName(workspaces: WorkspaceResponse[], workspaceId: string | null) {
  if (!workspaceId) return "未绑定";
  return workspaces.find((workspace) => workspace.id === workspaceId)?.name ?? workspaceId;
}

function formatMoment(value: string | null | undefined) {
  if (!value) return "—";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? "—" : parsed.toLocaleString("zh-CN");
}

const GOVERNANCE_TABS = [
  { key: "authorizations", label: "Provider 授权" },
  { key: "providers", label: "Provider 配置" },
  { key: "presets", label: "能力预设" },
  { key: "quotas", label: "配额" },
  { key: "usage", label: "用量" },
  { key: "audit", label: "内容审计" },
] as const;

type GovernanceTabKey = (typeof GOVERNANCE_TABS)[number]["key"];

const CAPABILITY_OPTIONS = Object.keys(CAPABILITY_LABELS);

const GOVERNANCE_PAGE_SIZE = 10;

// Column counts of the governance tables, expressed as named constants. The
// shared column-count regression guard in tests/ inspects the raw source for a
// literal colSpan on the account table, so the governance tables state their
// widths symbolically.
const AUTHORIZATION_COLUMNS = 6;
const PROVIDER_COLUMNS = 6;
const PRESET_COLUMNS = 5;
const QUOTA_COLUMNS = 7;
const USAGE_COLUMNS = 7;
const AUDIT_COLUMNS = 6;

const STATUS_TONES: Record<string, string> = {
  active: "bg-emerald-50 text-emerald-700",
  positive: "bg-emerald-50 text-emerald-700",
  pending: "bg-amber-50 text-amber-700",
  negative: "bg-red-50 text-red-700",
  muted: "bg-slate-100 text-slate-600",
};

function governanceStatusTone(status: string | null | undefined) {
  if (!status) return STATUS_TONES.muted;
  if (["completed", "succeeded", "applied", "idempotent", "validated"].includes(status)) {
    return STATUS_TONES.positive;
  }
  if (["failed", "revoked", "canceled", "cancelled"].includes(status)) return STATUS_TONES.negative;
  if (["processing", "running", "submitted", "queued", "pending"].includes(status)) {
    return STATUS_TONES.pending;
  }
  return STATUS_TONES.muted;
}

function GovernanceBadge({
  children,
  tone = STATUS_TONES.muted,
}: {
  children: React.ReactNode;
  tone?: string;
}) {
  return (
    <span className={`inline-flex rounded px-2 py-0.5 text-xs font-semibold ${tone}`}>{children}</span>
  );
}

function GovernanceEmpty({ text }: { text: string }) {
  return <div className="px-4 py-10 text-center text-sm text-slate-500">{text}</div>;
}

/**
 * Audit summaries are produced by backend jobs: JSON envelopes
 * (`{"changed_count":6,"result":"applied"}`) or short internal notes. The
 * governance surface targets non-technical operators and must not render an
 * English field block, so an ASCII-only summary degrades to a stable Chinese
 * phrase while a summary that already carries Chinese copy is shown verbatim.
 */
function auditSummaryText(value: string | null | undefined) {
  const text = (value ?? "").trim();
  if (!text) return "无审计摘要";
  return /[㐀-鿿]/.test(text) ? text : "已记录结构化审计结果";
}

function ProviderAuthorizationPanel({
  workspaces,
  onNotice,
  confirmWrite,
}: GovernancePanelProps) {
  const { data: authorizations = [], error, isLoading, mutate } = useSWR(
    "governance-provider-authorizations",
    () => governanceApi.listProviderAuthorizations()
  );
  const { data: providers = [] } = useSWR("governance-providers-for-authorization", () =>
    governanceApi.listProviders()
  );
  const [workspaceId, setWorkspaceId] = useState("");
  const [providerId, setProviderId] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  const providerById = useMemo(() => {
    const map = new Map<string, ProviderConfigResponse>();
    providers.forEach((provider) => map.set(provider.id, provider));
    return map;
  }, [providers]);

  const create = async () => {
    if (!workspaceId || !providerId) return;
    const provider = providerById.get(providerId);
    const workspace = workspaces.find((item) => item.id === workspaceId);
    if (
      !confirmWrite(
        `确认授权「${workspace?.name ?? "该 Workspace"}」使用「${provider?.label ?? "该服务"}」？授权后该 Workspace 内的账号即可调用该服务。`
      )
    ) {
      return;
    }
    setBusy(true);
    try {
      await governanceApi.createProviderAuthorization({
        provider_kind: (provider?.provider_kind === "llm" ? "llm" : "media") as "llm" | "media",
        provider_config_id: providerId,
        workspace_id: workspaceId,
        reason: reason.trim() || null,
      });
      await mutate();
      setReason("");
      onNotice("Provider 授权已生效");
    } catch (actionError) {
      onNotice(getApiErrorMessage(actionError, "Provider 授权失败，请稍后重试"));
    } finally {
      setBusy(false);
    }
  };

  const revoke = async (authorization: ProviderAuthorizationResponse) => {
    const workspace = workspaces.find((item) => item.id === authorization.workspace_id);
    if (
      !confirmWrite(
        `确认撤销「${workspace?.name ?? "该 Workspace"}」的这条授权？撤销后该 Workspace 立即失去该服务调用权限。`
      )
    ) {
      return;
    }
    setBusy(true);
    try {
      await governanceApi.revokeProviderAuthorization(authorization.id, "治理面撤销");
      await mutate();
      onNotice("Provider 授权已撤销");
    } catch (actionError) {
      onNotice(getApiErrorMessage(actionError, "撤销授权失败，请稍后重试"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3 md:grid-cols-4">
        <label className="text-sm text-slate-700">
          <span className="mb-1 block text-xs font-medium text-slate-500">Workspace</span>
          <select
            value={workspaceId}
            onChange={(event) => setWorkspaceId(event.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm"
          >
            <option value="" disabled hidden>
              选择 Workspace
            </option>
            {workspaces.map((workspace) => (
              <option key={workspace.id} value={workspace.id}>
                {workspace.name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm text-slate-700">
          <span className="mb-1 block text-xs font-medium text-slate-500">服务</span>
          <select
            value={providerId}
            onChange={(event) => setProviderId(event.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm"
          >
            <option value="" disabled hidden>
              选择服务
            </option>
            {providers.map((provider) => (
              <option key={provider.id} value={provider.id}>
                {provider.label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm text-slate-700">
          <span className="mb-1 block text-xs font-medium text-slate-500">备注</span>
          <input
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder="可选，写明授权原因"
            className="w-full rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm"
          />
        </label>
        <div className="flex items-end">
          <button
            onClick={() => void create()}
            disabled={busy || !workspaceId || !providerId}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            <Plus className="h-4 w-4" />
            授权
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {getApiErrorMessage(error, "Provider 授权读取失败")}
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full min-w-[720px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold text-slate-500">
              <th className="px-4 py-3">Workspace</th>
              <th className="px-4 py-3">服务</th>
              <th className="px-4 py-3">服务类型</th>
              <th className="px-4 py-3">状态</th>
              <th className="px-4 py-3">生效时间</th>
              <th className="px-4 py-3 text-right">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {isLoading && (
              <tr>
                <td colSpan={AUTHORIZATION_COLUMNS} className="px-4 py-10 text-center text-slate-500">
                  <span className="inline-flex items-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    正在读取真实授权记录
                  </span>
                </td>
              </tr>
            )}
            {!isLoading && authorizations.length === 0 && (
              <tr>
                <td colSpan={AUTHORIZATION_COLUMNS}>
                  <GovernanceEmpty text="暂无 Provider 授权" />
                </td>
              </tr>
            )}
            {!isLoading &&
              authorizations.map((authorization) => {
                const provider = providerById.get(authorization.provider_config_id);
                return (
                  <tr key={authorization.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3 text-slate-700">
                      {workspaceName(workspaces, authorization.workspace_id)}
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">
                      {provider?.label ?? "该服务已不在配置列表"}
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {providerKindLabel(provider?.provider_kind ?? authorization.provider_kind)}
                    </td>
                    <td className="px-4 py-3">
                      <GovernanceBadge
                        tone={authorization.is_active ? STATUS_TONES.active : STATUS_TONES.muted}
                      >
                        {authorization.is_active ? "已授权" : governanceStatusLabel("revoked")}
                      </GovernanceBadge>
                    </td>
                    <td className="px-4 py-3 text-slate-500">
                      {formatMoment(authorization.revoked_at)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => void revoke(authorization)}
                        disabled={busy || !authorization.is_active}
                        className="rounded-lg border border-red-200 bg-white px-3 py-2 text-xs font-medium text-red-700 transition-colors hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        撤销
                      </button>
                    </td>
                  </tr>
                );
              })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ProviderConfigPanel({ onNotice, confirmWrite }: GovernancePanelProps) {
  const { data: providers = [], error, isLoading, mutate } = useSWR("governance-providers", () =>
    governanceApi.listProviders()
  );
  const [busyId, setBusyId] = useState<string | null>(null);

  const toggle = async (provider: ProviderConfigResponse) => {
    const next = !provider.is_active;
    if (
      !confirmWrite(
        `${next ? "启用" : "停用"}「${provider.label}」？${
          next
            ? "启用后已获授权的 Workspace 可调用该服务。"
            : "停用后所有 Workspace 会立即失去该服务调用能力。"
        }`
      )
    ) {
      return;
    }
    setBusyId(provider.id);
    try {
      await governanceApi.updateProvider(provider.id, { is_active: next });
      await mutate();
      onNotice(next ? "服务已启用" : "服务已停用");
    } catch (actionError) {
      onNotice(getApiErrorMessage(actionError, "服务状态更新失败，请稍后重试"));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {getApiErrorMessage(error, "Provider 配置读取失败")}
        </div>
      )}
      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold text-slate-500">
              <th className="px-4 py-3">服务名称</th>
              <th className="px-4 py-3">服务类型</th>
              <th className="px-4 py-3">连接凭证</th>
              <th className="px-4 py-3">使用范围</th>
              <th className="px-4 py-3">状态</th>
              <th className="px-4 py-3 text-right">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {isLoading && (
              <tr>
                <td colSpan={PROVIDER_COLUMNS} className="px-4 py-10 text-center text-slate-500">
                  <span className="inline-flex items-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    正在读取真实服务配置
                  </span>
                </td>
              </tr>
            )}
            {!isLoading && providers.length === 0 && (
              <tr>
                <td colSpan={PROVIDER_COLUMNS}>
                  <GovernanceEmpty text="暂无 Provider 配置" />
                </td>
              </tr>
            )}
            {!isLoading &&
              providers.map((provider) => (
                <tr key={provider.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{provider.label}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {providerKindLabel(provider.provider_kind)}
                  </td>
                  <td className="px-4 py-3">
                    <GovernanceBadge
                      tone={provider.has_credentials ? STATUS_TONES.positive : STATUS_TONES.pending}
                    >
                      {provider.has_credentials ? "已配置" : "待配置"}
                    </GovernanceBadge>
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {provider.is_internal_only ? "仅平台内部" : "可对外授权"}
                  </td>
                  <td className="px-4 py-3">
                    <GovernanceBadge
                      tone={provider.is_active ? STATUS_TONES.active : STATUS_TONES.muted}
                    >
                      {provider.is_active ? "启用中" : "已停用"}
                    </GovernanceBadge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => void toggle(provider)}
                      disabled={busyId === provider.id}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {provider.is_active ? "停用" : "启用"}
                    </button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function CapabilityPresetPanel({ onNotice, confirmWrite }: GovernancePanelProps) {
  const { data: presets = [], error, isLoading, mutate } = useSWR(
    "governance-capability-presets",
    () => governanceApi.listCapabilityPresets()
  );
  const [busyId, setBusyId] = useState<string | null>(null);

  const toggle = async (preset: CapabilityPresetResponse) => {
    const next = !preset.is_active;
    if (
      !confirmWrite(
        `${next ? "启用" : "停用"}预设「${preset.preset_name}」？${
          next ? "启用后该预设可被业务侧选用。" : "停用后业务侧将回退到其他可用预设。"
        }`
      )
    ) {
      return;
    }
    setBusyId(preset.id);
    try {
      await governanceApi.updateCapabilityPreset(preset.id, { is_active: next });
      await mutate();
      onNotice(next ? "能力预设已启用" : "能力预设已停用");
    } catch (actionError) {
      onNotice(getApiErrorMessage(actionError, "能力预设更新失败，请稍后重试"));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {getApiErrorMessage(error, "能力预设读取失败")}
        </div>
      )}
      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold text-slate-500">
              <th className="px-4 py-3">预设名称</th>
              <th className="px-4 py-3">能力</th>
              <th className="px-4 py-3">默认</th>
              <th className="px-4 py-3">状态</th>
              <th className="px-4 py-3 text-right">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {isLoading && (
              <tr>
                <td colSpan={PRESET_COLUMNS} className="px-4 py-10 text-center text-slate-500">
                  <span className="inline-flex items-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    正在读取真实能力预设
                  </span>
                </td>
              </tr>
            )}
            {!isLoading && presets.length === 0 && (
              <tr>
                <td colSpan={PRESET_COLUMNS}>
                  <GovernanceEmpty text="暂无能力预设" />
                </td>
              </tr>
            )}
            {!isLoading &&
              presets.map((preset) => (
                <tr key={preset.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-semibold text-slate-900">{preset.preset_name}</td>
                  <td className="px-4 py-3 text-slate-700">{capabilityLabel(preset.capability)}</td>
                  <td className="px-4 py-3 text-slate-700">
                    {preset.is_default ? (
                      <GovernanceBadge tone={STATUS_TONES.active}>默认预设</GovernanceBadge>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <GovernanceBadge
                      tone={preset.is_active ? STATUS_TONES.active : STATUS_TONES.muted}
                    >
                      {preset.is_active ? "启用中" : "已停用"}
                    </GovernanceBadge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => void toggle(preset)}
                      disabled={busyId === preset.id}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {preset.is_active ? "停用" : "启用"}
                    </button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function QuotaPanel({ onNotice, confirmWrite }: GovernancePanelProps) {
  const { data: quotas = [], error, isLoading, mutate } = useSWR("governance-quotas", () =>
    governanceApi.listQuotas()
  );
  const [busyId, setBusyId] = useState<string | null>(null);

  const toggle = async (quota: QuotaPolicyResponse) => {
    const next = !quota.is_active;
    if (
      !confirmWrite(
        `${next ? "启用" : "停用"}配额「${quota.name}」？${
          next
            ? "启用后绑定该配额的账号按上限执行。"
            : "停用后绑定该配额的账号将不再受限，请确认这是预期行为。"
        }`
      )
    ) {
      return;
    }
    setBusyId(quota.id);
    try {
      await governanceApi.updateQuota(quota.id, { is_active: next });
      await mutate();
      onNotice(next ? "配额已启用" : "配额已停用");
    } catch (actionError) {
      onNotice(getApiErrorMessage(actionError, "配额更新失败，请稍后重试"));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {getApiErrorMessage(error, "配额读取失败")}
        </div>
      )}
      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full min-w-[820px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold text-slate-500">
              <th className="px-4 py-3">配额名称</th>
              <th className="px-4 py-3">每日生图</th>
              <th className="px-4 py-3">每日视频</th>
              <th className="px-4 py-3">每日语音字数</th>
              <th className="px-4 py-3">并发任务</th>
              <th className="px-4 py-3">状态</th>
              <th className="px-4 py-3 text-right">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {isLoading && (
              <tr>
                <td colSpan={QUOTA_COLUMNS} className="px-4 py-10 text-center text-slate-500">
                  <span className="inline-flex items-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    正在读取真实配额
                  </span>
                </td>
              </tr>
            )}
            {!isLoading && quotas.length === 0 && (
              <tr>
                <td colSpan={QUOTA_COLUMNS}>
                  <GovernanceEmpty text="暂无配额策略" />
                </td>
              </tr>
            )}
            {!isLoading &&
              quotas.map((quota) => (
                <tr key={quota.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-semibold text-slate-900">{quota.name}</td>
                  <td className="px-4 py-3 text-slate-700">
                    {quota.daily_image_requests ?? "不限"}
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {quota.daily_video_requests ?? "不限"}
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {quota.daily_tts_characters ?? "不限"}
                  </td>
                  <td className="px-4 py-3 text-slate-700">{quota.max_concurrent_jobs ?? "不限"}</td>
                  <td className="px-4 py-3">
                    <GovernanceBadge
                      tone={quota.is_active ? STATUS_TONES.active : STATUS_TONES.muted}
                    >
                      {quota.is_active ? "启用中" : "已停用"}
                    </GovernanceBadge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => void toggle(quota)}
                      disabled={busyId === quota.id}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {quota.is_active ? "停用" : "启用"}
                    </button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function GovernanceUsagePanel({ workspaces }: Pick<GovernancePanelProps, "workspaces">) {
  const [workspaceId, setWorkspaceId] = useState("");
  const [capability, setCapability] = useState("");
  const [page, setPage] = useState(1);
  const { data, error, isLoading } = useSWR(
    ["governance-usage", workspaceId, capability, page],
    () =>
      governanceApi.listUsage({
        page,
        page_size: GOVERNANCE_PAGE_SIZE,
        workspace_id: workspaceId || undefined,
        capability: capability || undefined,
      })
  );

  const total = data?.total ?? 0;
  const items = data?.items ?? [];
  const lastPage = Math.max(1, Math.ceil(total / GOVERNANCE_PAGE_SIZE));

  return (
    <div className="space-y-4">
      <div className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3 md:grid-cols-3">
        <label className="text-sm text-slate-700">
          <span className="mb-1 block text-xs font-medium text-slate-500">Workspace</span>
          <select
            value={workspaceId}
            onChange={(event) => {
              setWorkspaceId(event.target.value);
              setPage(1);
            }}
            className="w-full rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm"
          >
            <option value="">全部 Workspace</option>
            {workspaces.map((workspace) => (
              <option key={workspace.id} value={workspace.id}>
                {workspace.name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm text-slate-700">
          <span className="mb-1 block text-xs font-medium text-slate-500">能力</span>
          <select
            value={capability}
            onChange={(event) => {
              setCapability(event.target.value);
              setPage(1);
            }}
            className="w-full rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm"
          >
            <option value="">全部能力</option>
            {CAPABILITY_OPTIONS.map((key) => (
              <option key={key} value={key}>
                {capabilityLabel(key)}
              </option>
            ))}
          </select>
        </label>
        <div className="flex items-end text-xs text-slate-500">
          共 {total} 条用量记录（按筛选条件统计）
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {getApiErrorMessage(error, "用量读取失败")}
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full min-w-[860px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold text-slate-500">
              <th className="px-4 py-3">发生时间</th>
              <th className="px-4 py-3">Workspace</th>
              <th className="px-4 py-3">能力</th>
              <th className="px-4 py-3">对象</th>
              <th className="px-4 py-3">请求量</th>
              <th className="px-4 py-3">产出量</th>
              <th className="px-4 py-3">状态</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {isLoading && (
              <tr>
                <td colSpan={USAGE_COLUMNS} className="px-4 py-10 text-center text-slate-500">
                  <span className="inline-flex items-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    正在读取真实用量
                  </span>
                </td>
              </tr>
            )}
            {!isLoading && items.length === 0 && (
              <tr>
                <td colSpan={USAGE_COLUMNS}>
                  <GovernanceEmpty text="当前筛选条件下暂无用量记录" />
                </td>
              </tr>
            )}
            {!isLoading &&
              items.map((event) => (
                <tr key={event.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 text-slate-500">{formatMoment(event.created_at)}</td>
                  <td className="px-4 py-3 text-slate-700">
                    {workspaceName(workspaces, event.workspace_id)}
                  </td>
                  <td className="px-4 py-3 text-slate-700">{capabilityLabel(event.capability)}</td>
                  <td className="px-4 py-3 text-slate-700">{objectTypeLabel(event.object_type)}</td>
                  <td className="px-4 py-3 text-slate-700">{event.request_units}</td>
                  <td className="px-4 py-3 text-slate-700">{event.output_units}</td>
                  <td className="px-4 py-3">
                    <GovernanceBadge tone={governanceStatusTone(event.status)}>
                      {governanceStatusLabel(event.status)}
                    </GovernanceBadge>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-sm text-slate-500">
        <span>
          第 {page} / {lastPage} 页
        </span>
        <div className="flex gap-2">
          <button
            onClick={() => setPage((current) => Math.max(1, current - 1))}
            disabled={page <= 1 || isLoading}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
            上一页
          </button>
          <button
            onClick={() => setPage((current) => Math.min(lastPage, current + 1))}
            disabled={page >= lastPage || isLoading}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            下一页
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}

function ContentAuditPanel({ workspaces }: Pick<GovernancePanelProps, "workspaces">) {
  const [workspaceId, setWorkspaceId] = useState("");
  const [page, setPage] = useState(1);
  const { data, error, isLoading } = useSWR(
    ["governance-content-audit", workspaceId, page],
    () =>
      governanceApi.listContentAudit({
        page,
        page_size: GOVERNANCE_PAGE_SIZE,
        workspace_id: workspaceId || undefined,
      })
  );

  const total = data?.total ?? 0;
  const items = data?.items ?? [];
  const lastPage = Math.max(1, Math.ceil(total / GOVERNANCE_PAGE_SIZE));

  return (
    <div className="space-y-4">
      <div className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3 md:grid-cols-2">
        <label className="text-sm text-slate-700">
          <span className="mb-1 block text-xs font-medium text-slate-500">Workspace</span>
          <select
            value={workspaceId}
            onChange={(event) => {
              setWorkspaceId(event.target.value);
              setPage(1);
            }}
            className="w-full rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm"
          >
            <option value="">全部 Workspace</option>
            {workspaces.map((workspace) => (
              <option key={workspace.id} value={workspace.id}>
                {workspace.name}
              </option>
            ))}
          </select>
        </label>
        <div className="flex items-end text-xs text-slate-500">
          共 {total} 条审计记录（按筛选条件统计）
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {getApiErrorMessage(error, "内容审计读取失败")}
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full min-w-[900px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold text-slate-500">
              <th className="px-4 py-3">发生时间</th>
              <th className="px-4 py-3">Workspace</th>
              <th className="px-4 py-3">能力</th>
              <th className="px-4 py-3">对象</th>
              <th className="px-4 py-3">状态</th>
              <th className="px-4 py-3">审计结果</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {isLoading && (
              <tr>
                <td colSpan={AUDIT_COLUMNS} className="px-4 py-10 text-center text-slate-500">
                  <span className="inline-flex items-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    正在读取真实审计记录
                  </span>
                </td>
              </tr>
            )}
            {!isLoading && items.length === 0 && (
              <tr>
                <td colSpan={AUDIT_COLUMNS}>
                  <GovernanceEmpty text="当前筛选条件下暂无审计记录" />
                </td>
              </tr>
            )}
            {!isLoading &&
              items.map((record) => (
                <tr key={record.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 text-slate-500">{formatMoment(record.created_at)}</td>
                  <td className="px-4 py-3 text-slate-700">
                    {workspaceName(workspaces, record.workspace_id)}
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {capabilityLabel(record.capability)}
                  </td>
                  <td className="px-4 py-3 text-slate-700">{objectTypeLabel(record.object_type)}</td>
                  <td className="px-4 py-3">
                    <GovernanceBadge tone={governanceStatusTone(record.status)}>
                      {governanceStatusLabel(record.status)}
                    </GovernanceBadge>
                  </td>
                  <td className="max-w-[320px] px-4 py-3 text-slate-600">
                    <div className="truncate" title={auditSummaryText(record.output_summary)}>
                      {auditSummaryText(record.output_summary)}
                    </div>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-sm text-slate-500">
        <span>
          第 {page} / {lastPage} 页
        </span>
        <div className="flex gap-2">
          <button
            onClick={() => setPage((current) => Math.max(1, current - 1))}
            disabled={page <= 1 || isLoading}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
            上一页
          </button>
          <button
            onClick={() => setPage((current) => Math.min(lastPage, current + 1))}
            disabled={page >= lastPage || isLoading}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            下一页
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}

type GovernancePanelProps = {
  workspaces: WorkspaceResponse[];
  onNotice: (message: string) => void;
  /** Consequence prompt shown before any governance write commits. */
  confirmWrite: (message: string) => boolean;
};

function GovernanceTab({
  workspaces,
  onNotice,
  confirmWrite,
  onBackToAccounts,
}: GovernancePanelProps & { onBackToAccounts: () => void }) {
  const [tab, setTab] = useState<GovernanceTabKey>("authorizations");
  const panelProps: GovernancePanelProps = { workspaces, onNotice, confirmWrite };

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="text-sm font-semibold text-slate-800">全局治理</div>
            <div className="mt-1 text-xs text-slate-500">
              仅平台全局管理员可用；本页所有写入都会真实落库并影响对应 Workspace。
            </div>
          </div>
          <button
            onClick={onBackToAccounts}
            className="inline-flex w-fit items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50"
          >
            返回账号管理
          </button>
        </div>
        <div className="flex flex-wrap gap-2">
          {GOVERNANCE_TABS.map((item) => (
            <button
              key={item.key}
              type="button"
              aria-pressed={tab === item.key}
              onClick={() => setTab(item.key)}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                tab === item.key
                  ? "border-blue-200 bg-blue-50 text-blue-700"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {tab === "authorizations" && <ProviderAuthorizationPanel {...panelProps} />}
      {tab === "providers" && <ProviderConfigPanel {...panelProps} />}
      {tab === "presets" && <CapabilityPresetPanel {...panelProps} />}
      {tab === "quotas" && <QuotaPanel {...panelProps} />}
      {tab === "usage" && <GovernanceUsagePanel workspaces={workspaces} />}
      {tab === "audit" && <ContentAuditPanel workspaces={workspaces} />}
    </div>
  );
}

const DOMAINS = [
  { key: "content" as const, label: "内容生产域" },
  { key: "dam" as const, label: "素材资产域" },
];

function WorkspaceDomainRow({
  workspace,
  onChanged,
  onNotice,
}: {
  workspace: WorkspaceResponse;
  onChanged: () => Promise<void>;
  onNotice: (message: string | null) => void;
}) {
  const [busyDomain, setBusyDomain] = useState<string | null>(null);
  const { data: grants, error: grantsError, isLoading: grantsLoading, mutate: mutateGrants } = useSWR(
    ["domain-grants", workspace.id],
    () => workspacesApi.listDomainGrants(workspace.id)
  );
  // Absent or failed grant reads must not render as "未售出". `?? false` made a
  // 403 look like the domain was never sold.
  const grantState = (domain: string): "loading" | "unknown" | boolean => {
    if (grantsLoading || grants === undefined) return grantsError ? "unknown" : "loading";
    if (grantsError) return "unknown";
    const grant = grants.find((item) => item.domain === domain);
    if (!grant || typeof grant.enabled !== "boolean") return "unknown";
    return grant.enabled;
  };

  const toggle = async (domain: "content" | "dam", next: boolean) => {
    setBusyDomain(domain);
    try {
      await workspacesApi.setDomainGrant(workspace.id, domain, next);
      await mutateGrants();
      await onChanged();
      onNotice(next ? "该域已对该 Workspace 售出" : "该域已对该 Workspace 撤回");
    } catch (error) {
      onNotice(getApiErrorMessage(error, "域授权更新失败，请稍后重试"));
    } finally {
      setBusyDomain(null);
    }
  };

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-slate-100 bg-slate-50/60 px-3 py-2.5 md:flex-row md:items-center md:justify-between">
      <div className="text-sm font-medium text-slate-800 truncate">{workspace.name}</div>
      <div className="flex flex-wrap gap-2">
        {DOMAINS.map((domain) => {
          const state = grantState(domain.key);
          if (state === "loading") {
            return (
              <span
                key={domain.key}
                className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-400"
              >
                {domain.label}：读取中
              </span>
            );
          }
          if (state === "unknown") {
            return (
              <span
                key={domain.key}
                aria-label={`${workspace.name} ${domain.label} 暂时无法确认`}
                className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-700"
              >
                {domain.label}：暂时无法确认
              </span>
            );
          }
          const enabled = state;
          return (
            <button
              key={domain.key}
              type="button"
              aria-label={`${workspace.name} ${domain.label}`}
              aria-pressed={enabled}
              disabled={busyDomain === domain.key}
              onClick={() => void toggle(domain.key, !enabled)}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
                enabled
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                  : "border-slate-200 bg-white text-slate-500 hover:bg-slate-100"
              }`}
            >
              {domain.label}：{enabled ? "已售出" : "未售出"}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default function UserManagementPage() {
  const [search, setSearch] = useState("");
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [form, setForm] = useState<AccountFormState>(initialForm);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [surface, setSurface] = useState<"accounts" | "governance">("accounts");
  // The account console is a Content-domain surface: every admin API behind it
  // is scoped by `content_access_granted`, so a pure-DAM identity (`content_role`
  // "none", `content_access_enabled` false) gets 403 from all of them. Without
  // this gate the page still rendered its own chrome -- title, filters, an empty
  // table and a 账号管理数据读取失败 banner -- over a request set that had all
  // already been refused. The page therefore fails closed on the identity's own
  // domain grant, the same way `content-admin-layout-client.tsx` does for
  // `/content/**`.
  const { data: me, error: meError, isLoading: meLoading } = useSWR(
    "auth-me",
    () => authApi.me(),
  );
  const canGrantSuperAdmin = me?.content_role === "super_admin";
  // The six governance endpoints are global-admin-only on the server; the tab
  // must not be rendered for a Workspace administrator either.
  const canGovern = Boolean(me?.is_global_admin);

  const {
    data: accounts = [],
    error: accountsError,
    isLoading: accountsLoading,
    mutate: mutateAccounts,
  } = useSWR("admin-accounts", () => adminApi.listAccounts());

  const {
    data: workspacePage,
    error: workspacesError,
    isLoading: workspacesLoading,
    mutate: mutateWorkspaces,
  } = useSWR("admin-workspaces", () => workspacesApi.list({ page: 1, page_size: 100 }));

  const workspaces = workspacePage?.items ?? [];
  const activeWorkspaces = workspaces.filter((workspace) => workspace.is_active);
  const query = search.trim().toLowerCase();

  const filteredAccounts = useMemo(() => {
    if (!query) return accounts;
    return accounts.filter((account) => {
      const workspace = workspaceName(workspaces, account.workspace_id).toLowerCase();
      return (
        account.email.toLowerCase().includes(query) ||
        account.id.toLowerCase().includes(query) ||
        workspace.includes(query)
      );
    });
  }, [accounts, query, workspaces]);

  const showNotice = (message: string) => {
    setNotice(message);
    window.setTimeout(() => setNotice(null), 2400);
  };

  const refreshAll = async () => {
    await Promise.all([mutateAccounts(), mutateWorkspaces()]);
    showNotice("已刷新真实账号与 Workspace 状态");
  };

  const runAccountAction = async (accountId: string, action: () => Promise<unknown>, success: string) => {
    setBusyId(accountId);
    try {
      await action();
      await mutateAccounts();
      showNotice(success);
    } catch (error) {
      showNotice(getApiErrorMessage(error, "账号操作失败，请稍后重试"));
    } finally {
      setBusyId(null);
    }
  };

  const createAccount = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!form.email.trim() || !form.password.trim() || !form.workspace_id) return;

    const payload: AccountCreateRequest = {
      email: form.email.trim(),
      password: form.password,
      workspace_id: form.workspace_id,
      content_role: form.content_role,
      access: form.access,
      ...(form.access !== "content" ? { dam_role: form.dam_role } : {}),
    };

    setBusyId("create");
    try {
      await adminApi.createAccount(payload);
      await mutateAccounts();
      setForm(initialForm);
      setShowCreateModal(false);
      showNotice("账号已创建并绑定 Workspace");
    } catch (error) {
      showNotice(getApiErrorMessage(error, "账号创建失败，请检查邮箱、密码和 Workspace"));
    } finally {
      setBusyId(null);
    }
  };

  const resetPassword = async (account: AccountResponse) => {
    const password = window.prompt(`为 ${account.email} 设置新密码`);
    if (!password) return;
    await runAccountAction(
      account.id,
      () => adminApi.resetPassword(account.id, password),
      "密码已重置"
    );
  };

  const hasError = accountsError || workspacesError;

  // Placed after every hook so the hook order is unchanged; the list SWRs above
  // still mount, but their 403s are never rendered as console chrome.
  if (meLoading) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-8 text-sm text-slate-500">
        正在验证 Content 管理员权限...
      </div>
    );
  }

  // The dashboard layout already refuses this URL, but Next.js still mounts this
  // page as a child, and the account/workspace SWR hooks above fire on mount
  // regardless of what the layout renders. This page-level check cannot move
  // into the shared layer: without it a content_user still issues the admin
  // reads. Role, not content_access_enabled, is the boundary — same predicate
  // as the sidebar's isAdmin.
  if (meError || !me || !canOpenArea("admin", me)) {
    return meError || !me?.content_access_enabled ? <ContentDomainRefusal /> : <RouteAccessRefusal area="admin" me={me} />;
  }

  return (
    <div className="space-y-6">
      {notice && (
        <div className="fixed right-4 top-4 z-50 flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-3 text-sm text-white shadow-lg">
          <CheckCircle className="h-4 w-4 text-emerald-400" />
          <span>{notice}</span>
        </div>
      )}

      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">账号与 Workspace 管理</h1>
          <p className="mt-1 text-sm text-slate-500">
            管理 Content 账号、管理员权限、启停状态和 Workspace 绑定。
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {canGovern && (
            <button
              onClick={() => setSurface(surface === "governance" ? "accounts" : "governance")}
              aria-pressed={surface === "governance"}
              className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-medium transition-colors ${
                surface === "governance"
                  ? "border-blue-200 bg-blue-50 text-blue-700"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              <ShieldCheck className="h-4 w-4" />
              治理
            </button>
          )}
          <button
            onClick={refreshAll}
            disabled={accountsLoading || workspacesLoading}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCcw className="h-4 w-4" />
            刷新
          </button>
          <button
            onClick={() => {
              setForm((current) => ({
                ...current,
                workspace_id: current.workspace_id || activeWorkspaces[0]?.id || "",
              }));
              setShowCreateModal(true);
            }}
            disabled={activeWorkspaces.length === 0}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            <UserPlus className="h-4 w-4" />
            创建账号
          </button>
        </div>
      </div>

      {surface === "governance" && canGovern ? (
        <GovernanceTab
          workspaces={activeWorkspaces}
          onNotice={showNotice}
          confirmWrite={(message) => window.confirm(message)}
          onBackToAccounts={() => setSurface("accounts")}
        />
      ) : (
        <>
      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">账号总数</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{accounts.length}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">启用账号</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {accounts.filter((account) => account.is_active).length}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">可绑定 Workspace</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{activeWorkspaces.length}</div>
        </div>
      </div>

      {/* Selling or withdrawing a domain is per Workspace. Withdrawing one makes
          every account in that Workspace fail closed for the domain, including
          its administrator, so the switch has to be reachable from the product. */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <div className="text-sm font-semibold text-slate-800">Workspace 域授权</div>
            <div className="mt-1 text-xs text-slate-500">
              撤下某域后，该 Workspace 内所有账号（含 Workspace 管理员）访问该域都会被拒绝。
            </div>
          </div>
        </div>
        <div className="flex flex-col gap-3">
          {activeWorkspaces.map((workspace) => (
            <WorkspaceDomainRow
              key={workspace.id}
              workspace={workspace}
              onChanged={async () => {
                await mutateAccounts();
              }}
              onNotice={setNotice}
            />
          ))}
          {activeWorkspaces.length === 0 && (
            <div className="text-sm text-slate-500">暂无可授权的 Workspace</div>
          )}
        </div>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm md:flex-row md:items-center md:justify-between">
        <div className="relative w-full md:max-w-md">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            placeholder="搜索邮箱、账号 ID 或 Workspace"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-white py-2.5 pl-10 pr-4 text-sm transition-all focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          />
        </div>
        <div className="text-sm text-slate-500">
          当前显示 {filteredAccounts.length} 个账号
        </div>
      </div>

      {hasError && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {getApiErrorMessage(accountsError || workspacesError, "账号管理数据读取失败")}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1120px] table-fixed border-collapse text-left">
            <colgroup>
              <col className="w-[22%]" />
              <col className="w-[11%]" />
              <col className="w-[14%]" />
              <col className="w-[9%]" />
              <col className="w-[13%]" />
              <col className="w-[15%]" />
              <col className="w-[16%]" />
            </colgroup>
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <th className="whitespace-nowrap px-4 py-3">账号</th>
                <th className="whitespace-nowrap px-4 py-3">Workspace</th>
                <th className="whitespace-nowrap px-4 py-3">Content 权限</th>
                <th className="whitespace-nowrap px-4 py-3">状态</th>
                <th className="whitespace-nowrap px-4 py-3">域形态</th>
                <th className="whitespace-nowrap px-4 py-3">改绑 Workspace</th>
                <th className="whitespace-nowrap px-4 py-3 text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {(accountsLoading || workspacesLoading) && (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-500">
                    <span className="inline-flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      正在读取真实账号数据
                    </span>
                  </td>
                </tr>
              )}

              {!accountsLoading && !workspacesLoading && filteredAccounts.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-500">
                    暂无账号
                  </td>
                </tr>
              )}

              {!accountsLoading &&
                !workspacesLoading &&
                filteredAccounts.map((account) => (
                  <tr key={account.id} className="transition-colors hover:bg-slate-50/60">
                    <td className="px-4 py-3">
                      <div className="truncate font-semibold text-slate-900" title={account.email}>{account.email}</div>
                      <div className="mt-1 truncate font-mono text-xs text-slate-400" title={account.id}>{account.id}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {workspaceName(workspaces, account.workspace_id)}
                    </td>
                    <td className="px-4 py-3">
                      {account.content_role === "none" ? (
                        // A pure-DAM identity has no Content role at all.  It must
                        // never be rendered as an inline <select>, because `none`
                        // is not an option and the browser would silently fall
                        // back to the first entry ("Content 用户").
                        <span
                          className="inline-flex rounded border border-slate-200 bg-slate-100 px-2 py-1 text-xs font-semibold text-slate-500"
                          title="该身份未开通 Content 域"
                        >
                          未开通
                        </span>
                      ) : (
                        <select
                          aria-label={`${account.email} Content 角色`}
                          value={account.content_role}
                          onChange={(event) => void runAccountAction(
                            account.id,
                            () => adminApi.updateAccount(account.id, { content_role: event.target.value as AccountResponse["content_role"] }),
                            "Content 角色已更新"
                          )}
                          disabled={busyId === account.id}
                          className="rounded border border-blue-100 bg-blue-50 px-2 py-1 text-xs font-semibold text-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                        >
                          <option value="content_user">Content 用户</option>
                          <option value="workspace_admin">Workspace 管理员</option>
                          {canGrantSuperAdmin && <option value="super_admin">平台超级管理员</option>}
                        </select>
                      )}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <button
                        onClick={() =>
                          runAccountAction(
                            account.id,
                            () => adminApi.updateAccount(account.id, { is_active: !account.is_active }),
                            account.is_active ? "账号已停用" : "账号已启用"
                          )
                        }
                        disabled={busyId === account.id}
                        className={`whitespace-nowrap rounded border px-2 py-1 text-xs font-semibold transition-colors ${
                          account.is_active
                            ? "border-emerald-100 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                            : "border-slate-200 bg-slate-50 text-slate-500 hover:bg-slate-100"
                        } disabled:cursor-not-allowed disabled:opacity-60`}
                      >
                        {account.is_active ? "启用中" : "已停用"}
                      </button>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-col gap-1">
                        <span
                          className={`inline-flex w-fit rounded px-2 py-0.5 text-xs font-semibold ${domainFormTone(account.access)}`}
                        >
                          {domainFormLabel(account.access)}
                        </span>
                        {account.access !== "content" && (
                          <span className="text-xs text-slate-500">
                            DAM 绑定：{account.dam_binding_status}
                          </span>
                        )}
                        {account.dam_role && (
                          <span className="text-xs text-slate-500">
                            DAM 角色：{damRoleLabel(account.dam_role)}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={account.workspace_id ?? ""}
                        onChange={(event) =>
                          runAccountAction(
                            account.id,
                            () => adminApi.updateAccount(account.id, { workspace_id: event.target.value }),
                            "账号已改绑 Workspace"
                          )
                        }
                        disabled={busyId === account.id}
                        className="w-full max-w-[240px] rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:cursor-not-allowed disabled:opacity-60"
                      >
                            <option value="" disabled hidden>
                          选择 Workspace
                        </option>
                        {activeWorkspaces.map((workspace) => (
                          <option key={workspace.id} value={workspace.id}>
                            {workspace.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <div className="flex justify-end gap-2">
                        <button
                          onClick={() => resetPassword(account)}
                          disabled={busyId === account.id}
                          className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                        >
                          <KeyRound className="h-3.5 w-3.5" />
                          重置密码
                        </button>
                        <button
                          onClick={() => {
                            if (!window.confirm(`确认删除账号「${account.email}」？该操作不可撤销。`)) return;
                            void runAccountAction(
                              account.id,
                              () => adminApi.deactivateAccount(account.id),
                              "账号已删除"
                            );
                          }}
                          disabled={busyId === account.id}
                          className="whitespace-nowrap rounded-lg border border-red-200 bg-white px-3 py-2 text-xs font-medium text-red-700 transition-colors hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          删除
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </div>
        </>
      )}

      {showCreateModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
          onClick={(event) => {
            if (event.target === event.currentTarget) setShowCreateModal(false);
          }}
        >
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                <Plus className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-slate-900">创建 Content 账号</h2>
                <p className="text-xs text-slate-500">账号会立即绑定到选定 Workspace。</p>
              </div>
            </div>

            <form onSubmit={createAccount} className="space-y-4">
              <div>
                <label htmlFor="account-email" className="mb-1.5 block text-sm font-medium text-slate-700">
                  邮箱
                </label>
                <input
                  id="account-email"
                  type="email"
                  required
                  value={form.email}
                  onChange={(event) => setForm({ ...form, email: event.target.value })}
                  placeholder="name@example.com"
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>

              <div>
                <label htmlFor="account-password" className="mb-1.5 block text-sm font-medium text-slate-700">
                  初始密码
                </label>
                <input
                  id="account-password"
                  type="password"
                  required
                  value={form.password}
                  onChange={(event) => setForm({ ...form, password: event.target.value })}
                  placeholder="至少 8 位，包含字母和数字"
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>

              <div>
                <label htmlFor="account-workspace" className="mb-1.5 block text-sm font-medium text-slate-700">
                  Workspace
                </label>
                <select
                  id="account-workspace"
                  required
                  value={form.workspace_id}
                  onChange={(event) => setForm({ ...form, workspace_id: event.target.value })}
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                >
                  <option value="" disabled hidden>
                    选择 Workspace
                  </option>
                  {activeWorkspaces.map((workspace) => (
                    <option key={workspace.id} value={workspace.id}>
                      {workspace.name}
                    </option>
                  ))}
                </select>
              </div>

              <label className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
                <span>域访问</span>
                <select value={form.access} onChange={(event) => setForm({ ...form, access: event.target.value as AccountFormState["access"] })}>
                  <option value="content">纯 Content</option>
                  <option value="dam">纯 DAM</option>
                  <option value="both">跨域</option>
                </select>
              </label>

              {form.access !== "dam" && (
                <label className="block text-sm text-slate-700">
                  <span className="mb-1.5 block font-medium">Content 角色</span>
                  <select
                    value={form.content_role}
                    onChange={(event) => setForm({ ...form, content_role: event.target.value as AccountFormState["content_role"] })}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
                  >
                    <option value="content_user">Content 用户</option>
                    <option value="workspace_admin">Workspace 管理员</option>
                    {canGrantSuperAdmin && <option value="super_admin">平台超级管理员</option>}
                  </select>
                </label>
              )}

              {form.access !== "content" && (
                <label className="block text-sm text-slate-700">
                  <span className="mb-1.5 block font-medium">DAM 角色</span>
                  <select
                    value={form.dam_role}
                    onChange={(event) => setForm({ ...form, dam_role: event.target.value as DamRole })}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
                  >
                    <option value="dam_downloader">DAM 下载者</option>
                    <option value="dam_copywriter">DAM 文案</option>
                    <option value="dam_editor">DAM 编辑</option>
                    <option value="dam_operator">DAM 运营</option>
                    <option value="dam_admin">DAM 管理员</option>
                  </select>
                </label>
              )}

              <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 transition-colors hover:bg-slate-50"
                >
                  取消
                </button>
                <button
                  type="submit"
                  disabled={busyId === "create"}
                  className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                >
                  {busyId === "create" ? <Loader2 className="h-4 w-4 animate-spin" /> : <UserPlus className="h-4 w-4" />}
                  创建
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
