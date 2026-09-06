## 1. 文档与现状对齐

- [x] 1.1 映射现有 `LLMConfig`、`MediaProviderConfig`、scene/preset、Settings、resolver、adapter 和 `UsageEvent`，标出复用点与旁路。
- [x] 1.2 更新中文 API 契约与 handover：全局共享池 + 显式 Workspace 授权；仅全局管理员配置；当前不做 Provider/内容人工审批。
- [x] 1.3 删除价格、成本、共享配额结算和 DAM capability 归属，保留未来平台/DAM/工作流接口说明。

## 2. 最小数据与密钥边界

- [x] 2.1 新增唯一 Provider–Workspace authorization relation，支持一个 Key 多 Workspace、一个 Workspace 独立 Key、active/revoked、capability scope 和审计字段。
- [x] 2.2 为现有 Provider 增加 secret reference/version/redacted status（真实密钥由 Fernet 封装保护），接入既有 channel_secrets Fernet 封装；禁止新增明文密钥写入。
- [x] 2.3 保持现有 scene/preset/profile 结构，不新增 Workspace model-setting 子系统或 capability enum。
- [x] 2.4 将 `UsageEvent` 收缩为调用观测与外部 `usage_ref` 关联；不添加价格版本、单位价格或成本结算字段。

## 3. 权限与调用链

- [x] 3.1 全局管理员维护 Provider、模型、启用状态、授权和 scene/profile；Workspace 管理员、content_user、viewer 无凭证管理权限。
- [x] 3.2 统一 resolver 校验 Workspace 授权、Provider active、模型兼容性和 channel_secrets Fernet 封装 可用性后调用既有 adapter。
- [x] 3.3 阻断未经授权、已撤销、未启用、模型不兼容、channel_secrets Fernet 封装 不可用和 Provider unavailable 的调用；禁止自动切换或成功 fallback。
- [x] 3.4 将旧 `is_approved` 作为兼容状态处理，不新增 Provider 审批单、审批人、审批历史或内容审批中心。

## 4. 前端与接口

- [x] 4.1 复用现有 Settings、`settingsApi`、`contentApi`、SWR、共享类型和组件；仅全局管理员看到配置控件。
- [x] 4.2 Workspace/普通用户只获得 available/unavailable 和业务错误，不返回 key、secret reference、endpoint、Provider config ID、价格或配额原文。
- [x] 4.3 删除失败后模拟成功和页面级 Provider client/DTO/store；当前内容确认直接进入待发布。
- [x] 4.4 保留未来 DAM/工作流送审、回调和状态投影接口，但不在当前 UI 提供审批表单或审批队列。

## 5. 迁移、测试与验收

- [x] 5.1 执行授权关系 expand/backfill/contract；记录映射计数，无法确定归属的 Provider 保持 blocked。
- [x] 5.2 执行 channel_secrets Fernet 封装 迁移与回读验证；确认数据库、日志、DTO、浏览器和证据无明文密钥。
- [x] 5.3 补 Golden 双 Workspace × `super_admin|workspace_admin|content_user` 的 Cookie/RBAC、授权/撤销和零副作用测试；`viewer` 不属于当前角色模型。
- [x] 5.4 补 resolver fail-closed、模型兼容性、幂等 `usage_ref` 和 Provider unavailable 测试；不测试 Content 价格/成本结算。
- [x] 5.5 对 live/static OpenAPI 做递归对象级 diff，并执行 `openspec validate add-workspace-scoped-provider-capability-governance --strict`。
- [x] 5.6 完成 Golden Seed 筛选、关系图、克隆重键和全库 refresh/rollback ETL；保留不超过 2 个 Workspace、5 个用户及完整业务关联；刷新前必须完成私有备份并验证可恢复。
- [x] 5.7 将既有 `right_codes_image` adapter 登记到既有 Provider Catalog，复用 Media Provider、Fernet、authorization、preset 和图片 Job，不新增 Provider 子系统。

## 6. 真实验收与交接

- [x] 6.1 使用当前 worktree 重建 fresh Compose，验证 API/worker/frontend/PostgreSQL/channel_secrets Fernet 封装 健康。
- [x] 6.2 使用 Codex APIs 文本模型和 Right Codes 图片模型，通过既有模型获取、真实业务调用与两 Workspace 验证授权成功、撤销失败、跨租户零副作用和 fail-closed。
- [x] 6.3 使用真实 HttpOnly Cookie 回放全局管理员、Workspace 管理员、content_user；只验安全投影与业务可用状态。
- [x] 6.4 回放当前“用户确认 → 待发布”链路；确认没有本地审批表单、隐藏自审或伪造外部审批事实。
- [x] 6.5 生成 change-local verify-report，按 implemented/tested/verified/blocked 四态交回主审计；不得自行 archive-ready。
- [x] 6.6 以 Golden Seed 完整替换当前本地数据库并重启当前 Compose；先验证私有备份可恢复，再完成真实浏览器点击验收。
