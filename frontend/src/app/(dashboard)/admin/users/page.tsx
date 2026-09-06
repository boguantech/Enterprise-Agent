"use client";

import { useMemo, useState } from "react";
import useSWR from "swr";
import {
  CheckCircle,
  KeyRound,
  Loader2,
  Plus,
  RefreshCcw,
  Search,
  UserPlus,
} from "lucide-react";

import {
  adminApi,
  type AccountCreateRequest,
  type AccountResponse,
} from "@/lib/api/admin";
import { getApiErrorMessage } from "@/lib/api/http";
import { authApi } from "@/lib/api/auth";
import { workspacesApi, type WorkspaceResponse } from "@/lib/api/workspaces";

type AccountFormState = {
  email: string;
  password: string;
  workspace_id: string;
  content_role: "super_admin" | "workspace_admin" | "content_user";
  content_enabled: boolean;
};

const initialForm: AccountFormState = {
  email: "",
  password: "",
  workspace_id: "",
  content_role: "content_user",
  content_enabled: true,
};

function workspaceName(workspaces: WorkspaceResponse[], workspaceId: string | null) {
  if (!workspaceId) return "未绑定";
  return workspaces.find((workspace) => workspace.id === workspaceId)?.name ?? workspaceId;
}

export default function UserManagementPage() {
  const [search, setSearch] = useState("");
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [form, setForm] = useState<AccountFormState>(initialForm);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const { data: me } = useSWR("admin-current-account", () => authApi.me());
  const canGrantSuperAdmin = me?.content_role === "super_admin";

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
      content_enabled: form.content_enabled,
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
          <table className="w-full min-w-[980px] border-collapse text-left">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <th className="px-4 py-3">账号</th>
                <th className="px-4 py-3">Workspace</th>
                <th className="px-4 py-3">Content 权限</th>
                <th className="px-4 py-3">状态</th>
                <th className="px-4 py-3">改绑 Workspace</th>
                <th className="px-4 py-3 text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {(accountsLoading || workspacesLoading) && (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                    <span className="inline-flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      正在读取真实账号数据
                    </span>
                  </td>
                </tr>
              )}

              {!accountsLoading && !workspacesLoading && filteredAccounts.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                    暂无账号
                  </td>
                </tr>
              )}

              {!accountsLoading &&
                !workspacesLoading &&
                filteredAccounts.map((account) => (
                  <tr key={account.id} className="transition-colors hover:bg-slate-50/60">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{account.email}</div>
                      <div className="mt-1 font-mono text-xs text-slate-400">{account.id}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {workspaceName(workspaces, account.workspace_id)}
                    </td>
                    <td className="px-4 py-3">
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
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() =>
                          runAccountAction(
                            account.id,
                            () => adminApi.updateAccount(account.id, { is_active: !account.is_active }),
                            account.is_active ? "账号已停用" : "账号已启用"
                          )
                        }
                        disabled={busyId === account.id}
                        className={`rounded border px-2 py-1 text-xs font-semibold transition-colors ${
                          account.is_active
                            ? "border-emerald-100 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                            : "border-slate-200 bg-slate-50 text-slate-500 hover:bg-slate-100"
                        } disabled:cursor-not-allowed disabled:opacity-60`}
                      >
                        {account.is_active ? "启用中" : "已停用"}
                      </button>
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
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-2">
                        <button
                          onClick={() => resetPassword(account)}
                          disabled={busyId === account.id}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                        >
                          <KeyRound className="h-3.5 w-3.5" />
                          重置密码
                        </button>
                        <button
                          onClick={() =>
                            runAccountAction(
                              account.id,
                              () => adminApi.deactivateAccount(account.id),
                              "账号已停用"
                            )
                          }
                          disabled={busyId === account.id || !account.is_active}
                          className="rounded-lg border border-red-200 bg-white px-3 py-2 text-xs font-medium text-red-700 transition-colors hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          停用
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </div>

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

              <label className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
                <span>开通 Content 域</span>
                <input
                  type="checkbox"
                  checked={form.content_enabled}
                  onChange={(event) => setForm({ ...form, content_enabled: event.target.checked })}
                  className="h-4 w-4 accent-blue-600"
                />
              </label>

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
