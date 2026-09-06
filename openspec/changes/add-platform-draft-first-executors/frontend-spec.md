# 发布中心与平台账号组件对齐后端能力拓展 Spec

> 状态：Phase G+ 前端交付规格，不在本阶段修改前端代码  
> 适用页面：`/settings`、`/content/publish`（用户可见名：`发布中心`）  
> API 纪律：所有请求必须经 `contentApi` 与 `frontend/src/lib/api/publish.ts` 或既有相邻 helper，禁止 raw `fetch`，禁止 `/api/v1/content/*`，禁止新增第二发布工作台。
> 页面信息架构、用户可见命名、组件位置与交互主链路以后续 `restructure-content-workshop-and-publish-center` 变更和 `2026-07-05-内容工坊与发布中心强分层和发布入口后置决策` 为准；本文件只补执行层与平台账号相关的前端能力。

## 1. 统一业务口径

本阶段后端能力按“默认草稿、直发显式、DAM 审核预留、公开后回传、ROI 与内容表现解耦”对齐。前端实现时必须保持以下语义：

- 平台范围首期只开放小红书 `xiaohongshu` 与公众号 `wechat_official_account`。
- API 请求仍显式传 `mode`；界面默认选中 `draft`。
- `direct` 只有账号 `permissions_json.allowed_modes` 包含 `direct`、capabilities 支持该平台 `direct`、且 capabilities `direct_publish_enabled=true` 时才可用；公众号 direct 还要求 `auth_type=api_token`，browser profile 公众号仍按草稿优先展示。
- 草稿态 `draft_saved` 只能展示草稿 ID、草稿 URL、证据和“等待公开”状态，不能显示“同步指标”主动作。
- 只有 `remote_refs.external_execution.status=completed` 且存在公开 `remote_id` 后，才能显示内容表现同步动作。
- DAM 审核状态是展示/预留信息，不自动确认发布任务，不自动触发草稿或直发。
- ROI 回填继续使用 `PATCH /api/v1/publishing-jobs/{id}/metrics`；平台内容表现只读写 `remote_refs.actual_metrics.content_performance`。

## 2. 设置页平台账号区域

### 2.1 页面位置

在现有设置页新增“平台账号”区域，建议放在系统设置主内容区中，和 LLM/媒体供应商等配置同级，不新增侧边栏入口。

### 2.2 数据接口

组件挂载时并发读取：

- `GET /api/v1/platform-accounts?workspace_id={workspaceId}&platform={optional}&is_active={optional}`
- `GET /api/v1/publishing-executors/capabilities`

账号创建/编辑：

- `POST /api/v1/platform-accounts`
- `PATCH /api/v1/platform-accounts/{id}`
- `DELETE /api/v1/platform-accounts/{id}`

登录/验证任务：

- `POST /api/v1/platform-accounts/{id}/login`
- `POST /api/v1/platform-accounts/{id}/verify`
- `GET /api/v1/platform-accounts/tasks/{task_run_id}`

### 2.3 请求参数

创建账号表单字段：

- `workspace_id`: 当前 Workspace。
- `platform`: 只允许 `xiaohongshu`、`wechat_official_account`。
- `account_name`: 必填。
- `remote_account_id`: 可选，显示平台侧账号标识。
- `auth_type`: 默认 `browser_profile`。
- `credential_meta`: 只允许非密钥元数据，例如 `browser_profile`、`profile_label`、`last_login_task_id`。
- `permissions_json.allowed_modes`: 默认 `["draft"]`；小红书可勾选 `direct`；公众号只有在 `auth_type=api_token` 且团队明确配置直发测试账号时才展示 `direct`，否则只展示 `draft`。
- `permissions_json.can_read_metrics`: 默认按 capabilities 显示；首期小红书可开，公众号可展示为后续。
- `permissions_json.remote_id_required`: 默认 `true`。
- `is_active`: 启停开关。

登录/验证 task 响应字段：

- `task_run_id`
- `platform_account_id`
- `task_type`
- `task_status`
- `action`
- `last_error`
- `last_verified_at`
- `credential_meta`
- `created_at`
- `updated_at`

### 2.4 UIUX

账号列表每行展示平台图标/名称、账号名、状态、允许模式、最近验证时间、登录态摘要和操作按钮。

按钮规则：

- “登录”：账号启用且 capabilities `account_login_tasks_enabled=true` 时显示；点击后进入 loading，成功 toast “登录任务已创建”。
- “验证”：账号启用时显示；任务运行中禁用并展示 spinner。
- “编辑”：始终显示。
- “删除”：二次确认；删除后刷新列表。

轮询规则：

- login/verify 创建任务后每 2 秒轮询 `GET /platform-accounts/tasks/{task_run_id}`。
- `completed` 时刷新账号列表并 toast。
- `failed` 时停止轮询，展示 `last_error.message`；不得把失败模拟成成功。
- `pending/running` 超过 5 分钟后显示“任务仍在执行，可稍后刷新”，保留轮询停止按钮。

空态：

- 未配置账号时显示“暂无平台账号”，主按钮为“新增平台账号”。
- capabilities 未启用执行器时，账号仍可配置，但登录/验证按钮显示禁用原因。

## 3. `发布中心`(`/content/publish`) 外部执行组件

### 3.1 页面位置

不新增发布工作台。在现有发布中心列表或任务详情区中增加以下组件：

- DAM 审核徽标：显示 `remote_refs.dam_review.status`。
- 外部执行状态列/区域：显示 `remote_refs.external_execution.status`、平台、模式、远端 ID、远端 URL。
- 动作区：提交 DAM 审核、保存草稿、直发、同步内容表现。
- 证据抽屉：展示 artifacts/evidence/debug refs。
- 内容表现抽屉：展示 `actual_metrics.content_performance`。

### 3.2 数据接口

任务列表/详情继续复用：

- `GET /api/v1/publish/jobs`
- `GET /api/v1/publish/jobs/{id}`
- `POST /api/v1/publish/jobs/{id}/confirm`
- `POST /api/v1/publish/jobs/{id}/reject`
- `PATCH /api/v1/publishing-jobs/{id}/metrics`

新增动作：

- `POST /api/v1/publish/jobs/{job_id}/dam-review`
- `POST /api/v1/publishing-executors/jobs`
- `GET /api/v1/publishing-executors/jobs/{task_run_id}`
- `GET /api/v1/publishing-executors/jobs/{task_run_id}/artifacts`
- `POST /api/v1/publishing-executors/jobs/{task_run_id}/sync-metrics`
- `GET /api/v1/publishing-executors/capabilities`
- `GET /api/v1/platform-accounts`

### 3.3 动作参数

DAM 送审：

```json
{
  "target_type": "script",
  "note": "optional reviewer note"
}
```

外部执行：

```json
{
  "publishing_job_id": "uuid",
  "platform_account_id": "uuid",
  "mode": "draft"
}
```

`mode` 规则：

- 默认 `draft`。
- `direct` 必须用户显式选择，且账号允许 direct。
- `manual` 不作为首期按钮展示，仅保留 schema 兼容。

### 3.4 按钮显隐与禁用

“提交 DAM 审核”：

- job 存在且未有 `dam_review.status=pending_review` 时显示。
- 点击后写入 `remote_refs.dam_review`；成功 toast “已提交 DAM 审核”。
- DAM 未配置或调用失败时展示后端错误，不切换为 pending。

“保存草稿”：

- job `approval_status=confirmed` 时显示。
- 至少存在一个 active 平台账号。
- 默认选择 `mode=draft`。
- 提交后轮询 executor task。

“直发”：

- 只在平台 capabilities、账号权限、capabilities `direct_publish_enabled=true` 都允许 `direct` 时显示。
- 公众号直发仅对 `auth_type=api_token` 账号显示；browser_profile 公众号账号不展示直发入口。
- 需要二次确认，确认文案必须说明直发会公开内容。
- 后端拒绝时展示错误，不降级为草稿。

“同步内容表现”：

- 只在 `external_execution.status=completed` 且有 `remote_id` 时显示。
- `draft_saved/manual_required/failed` 状态禁用或隐藏。
- 点击后创建 metrics pull task，并轮询到完成。

### 3.5 状态文案

外部执行状态：

- `draft_saved`: “草稿已保存，等待人工公开”
- `completed`: “已公开，支持同步内容表现”
- `manual_required`: “需要人工处理”
- `failed`: “执行失败”
- `pending/running`: 读取 TaskRun 状态，展示“执行中”

DAM 审核状态：

- `pending_review`: “DAM 待审核”
- `approved`: “DAM 已通过”
- `rejected`: “DAM 已驳回”
- `failed`: “DAM 送审失败”

### 3.6 证据抽屉

入口：

- 状态列中的“证据”图标按钮。
- 失败态中的“查看调试信息”按钮。

布局：

- 顶部摘要：平台、模式、状态、远端 ID、远端 URL、执行时间。
- 证据区：`evidence_refs` 列表，支持复制链接。
- 调试区：`debug_refs` 和 `last_error`，失败时展开。
- DAM 区：`dam_review.review_task_id`、状态、审核意见、驳回原因、审核人、审核时间。

### 3.7 内容表现抽屉

入口：

- `completed` 状态下显示“内容表现”按钮。

字段：

- `views`
- `likes`
- `comments`
- `shares`
- `saves`
- `collects`
- `follows`
- `snapshot_at`
- `source`
- `recorded_at`

展示规则：

- 无数据时显示“公开后可同步内容表现”。
- 草稿态不展示同步按钮。
- 不展示 `cost/revenue/conversions` 编辑项；ROI 仍在现有手工回填弹窗处理。

## 4. 错误态与刷新

- 所有 mutation 成功后刷新 job 列表和当前详情。
- executor task 轮询每 2 秒一次，`completed/failed` 停止。
- DAM submit 失败展示 `last_error.message`，并允许重试。
- OpenAPI 返回 401/403 时按现有登录/权限处理，不在组件内模拟成功。
- 后端返回 `REMOTE_ID_NOT_FOUND` 时，展示“平台动作完成但未捕获稳定 ID”，引导查看证据抽屉。

## 5. 验收清单

- 组件不出现 `/api/v1/content/*` 形式的当前运行路径。
- 所有请求通过 `contentApi` 或 `frontend/src/lib/api/publish.ts`。
- `/content/publish` 不声称真实平台直发、DAM 强门禁或自动回传已经完成。
- 草稿保存后无内容表现同步按钮。
- 直发按钮只在显式权限、capabilities、后端 direct 开关和平台认证类型都满足时出现。
- Evidence drawer 能展示 `remote_refs.external_execution`、`remote_refs.dam_review`、`last_error`。
- 内容表现抽屉只读取 `remote_refs.actual_metrics.content_performance`，不覆盖 ROI 字段。
