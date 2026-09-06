---
linear_story_id:
linear_story_identifier:
linear_story_title:
linear_story_url:
linear_story_state:
linear_team:
linear_project:
---

## Why

联合 change 已固定 DAM/Content 三条链路，但其任务混合双方责任，无法让 DAM Agent 独立实施和审计。需要一个 DAM-only implementation change，以 22 号合同为唯一跨域交付口径，把可独立并行的 DAM 能力、依赖 Content provider 的阻塞项和最终联合 Gate 明确分开。

## What Changes

- 在 DAM 仓库深化现有 `UploadTask`、`MediaFile`、`MediaTag`、`ReviewTask`、`FinishedVideo`、OSS client、权限依赖、worker 和 `damApi`；禁止建立平行素材库、审批账本、成片账本、请求层或重复页面。
- 由 DAM IAM 作为跨域 User/Workspace 权威；服务请求复核当前 Workspace membership/role，DAM outbound event 在 outbox 入队前完成 Actor 授权并签名审计断言。DAM 只维护自身 `dam_role`、成员、凭证生命周期与 `content_enabled` 权威状态，不定义或写入 Content 的 `super_admin|workspace_admin|content_user` 角色，也不因遗留 `content_role` 向 Content 提权。
- 在现有 DAM 路由上实现 22 号合同 D-01～D-08，统一 `dam-content.v1` DTO、RFC 8785/HMAC、current/previous key、nonce、防重放、幂等、安全错误和 OpenAPI。
- 扩展现有 `ReviewTask` 保存 Content PublishingJob ID、不可变 snapshot/hash、稳定附件引用、Actor 审计和版本；终态与 callback outbox 同事务提交。
- 扩展现有 `MediaFile`/`MediaTag` 和明确的 Content script submission 软关系，提供可用性/版本/标签投影、短期 OSS 访问和 lifecycle outbox/reconciliation。
- 扩展现有 `FinishedVideo`，只允许绑定经 Content C-03/C-04 验证的 same-Workspace confirmed script submission，并向 Content 暴露 approved + available 成片。
- 完成 DAM worker、dead letter、审计重放、生产配置、迁移、容器、可观测性和前端真实接线；移除内联 mock、Unsplash 和失败后模拟成功。
- 按 `[P]` 可并行、`[B-CONTENT]` 等待 Content、`[J]` 联合验收标记任务；DAM change 独立严格校验，最终与 Content change 一起进入 umbrella Gate。

## Capabilities

### New Capabilities

- `dam-content-integration-provider`: DAM 侧 IAM/服务合同、不可变审批、素材投影与事件、成片来源验证、可靠 outbox、DAM 前端和生产验证。

### Modified Capabilities

无。本 change 是 umbrella 规范的 DAM 责任切片，不改变 canonical 联合业务要求。

## Impact

- 实施仓库：`C:\Users\24965\Desktop\refactoring_project`；本 change 只存放交付 spec/task，不在当前 Content worktree 实装 DAM 代码。
- DAM 后端：`apps/api-dam/` 的 models、routers、schemas、services、integrations、workers、Alembic、配置和部署入口。
- DAM 前端：`frontend/` 现有 DAM 页面、`damApi`、上传/表格/弹窗和 Workspace 状态。
- API：DAM D-01～D-08；DAM 消费 Content C-03/C-04；DAM 通过 outbox 投递 C-01/C-02。
- 合同：`docs/Content/22-DAM域对接契约清单.md`、协调矩阵 `docs/Content/23-DAM-CONTENT双域并行执行与统一验收矩阵.md` 和 umbrella change。
- 并行对端：`implement-content-side-dam-integration`。最小 IAM binding、统一 Content 管理入口和 Content 设置授权由该 Content change 内建，不存在 `align-content-auth-with-dam-iam` 前置；DAM 权威账号、成员、`dam_role`、凭证和实时校验继续由本 DAM change 负责，并在多租户生产 G5 前完成。
