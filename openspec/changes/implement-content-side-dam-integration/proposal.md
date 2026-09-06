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

统一跨域 change 已经固定 DAM/Content 三条链路和联合生产门禁，但其任务混合了 Content、DAM、共享合同和运维责任，且旧文档引用了当前仓库中不存在的独立 IAM 前置 change。需要一个只覆盖本仓库 Content 责任的 implementation change，把最小身份绑定与三链路接线放入同一可执行账本，在不修改 DAM 仓库、不复制现有聚合、登录和前端能力的前提下完成 Content 侧 implementation readiness。

## What Changes

- 2026-07-30 未覆盖链路重开：保留现有独立 `content-worker`，修正 real preflight 将“API 内嵌 worker”误当成“系统存在 worker”的部署判断；contract probe 规范名统一为 `DAM_CONTRACT_PROBE_VERIFIED`。
- `dam_real` PublishingJob 的 legacy confirm/reject 固定拒绝，real confirmed/rejected 只接受签名 C-01；内容工坊复用 integration status 与现有状态组件呈现真实审核状态。
- 生产 MCP 复用现有 `McpToken`/Settings/Bearer 校验并强制 token-required；Content 本轮补齐可测试的结构化安全事件，真实告警规则和通知在目标监控栈未提供前保持 `[B-OBS]`。
- 前端来源素材 card、成片/引用控件复用现有 card 与 Button 组件；静态产物和键盘路径阻断生产联合 Gate，metadata/card 同批交付但不单独阻断 real 联调。
- 移除不存在的独立 IAM 幽灵前置；Content 保留现有 cookie 登录、本地 User/Workspace 主键和授权关系，在现有对象上增加最小、可空、唯一、可审计的 DAM Actor/Workspace binding。
- 在现有 Content 管理 CLI 与应用服务中增加版本化 binding manifest 的严格解析、默认 dry-run、hash 校验、原子导入、禁用/冲突审计和复读；manifest 只接受显式 local/remote UUID，不按邮箱、名称或远端响应猜测映射。
- real mode 在排队、发送和执行时都重新解析绑定；User/Workspace 绑定缺失、未验证、停用、重复、归属不一致或排队后撤销时 fail closed，不调用 DAM、不确认任务、不回退 compatibility。
- 在现有 Content 应用层增加统一 DAM service client，负责 `dam-content.v1` DTO、RFC 8785 body hash、HMAC current/previous key、nonce、防重放、幂等和安全错误映射；不得在各 service/page 内重复签名或 HTTP 逻辑。
- 复用现有 `Asset`/`AssetService`，实现 DAM `MediaFile` 的幂等软引用、来源标签快照、短期访问解析、生命周期事件和 reconciliation；不复制二进制、不保存长期预签名 URL、不新建素材库。
- 复用现有 `PublishingJob.payload_snapshot`、`TaskRun`、review-list、`PublishingService` 和 `/api/v1/publish/callback`，实现不可变 snapshot/hash、真实 DAM pending 审批、审批回调和失败不自动通过。
- 复用现有发布中心、`PublishingJob` 和 executor，选择一个 approved/available DAM `FinishedVideo` 创建新的 confirmed 视频 job，并在执行前重新校验；不改写脚本 job、不增加第三次审批。
- 复用 `contentApi` 与 `frontend/src/lib/api/*`，补 DAM 素材选择、审批状态和成片选择 UI；不增加第二请求层、重复页面、内联 mock 或失败后模拟成功。
- 提供 Content 身份 manifest/导入审计、迁移、单元、契约消费、双 Workspace 授权和浏览器测试；真实 DAM provider 与真实 binding 数据验证继续由 umbrella change 联合 Gate 追踪。
- 兼容期保留临时全局 `compat|real` 开关；`real` 模式失败不得回退 confirmed。联合灰度稳定后再由 umbrella change 负责删除兼容路径。
- 本 change 的最小 binding 不等于共同账号/权限/设置完成。本 change 继续承担 Content-owned 安全补差：Settings 只保留 `persona_ai_enabled`、`prediction_profile` 的全局默认与 Workspace override，并统一使用 platform global-admin guard；版本、升级、日志、Oransim 技术参数、容器、mock/api、人口规模、CLI、Guest token 从产品设置删除。实现 `super_admin|workspace_admin|content_user` 与 `content_enabled` 的显式边界，禁止用 `is_admin` 冒充三角色合同。旧平台日志设置与广义 Workspace 模型/API Key/Agent/仿真/业务规则/数据参数/额度规格明确 superseded。Guest 全链删除 `[W1-GUEST-CLEANUP]` 与生产 API docs 关闭 `[W1-PROD-DOCS]` 分别登记独立 owner；DAM 权威 IAM provider 继续为外部 Gate。

## Capabilities

### New Capabilities

- `content-dam-integration-adapter`: Content 侧 DAM IAM 绑定、服务合同 client/receiver、素材软引用、审批门禁、成片发布适配和本仓库生产验证。

### Modified Capabilities

- `content-browser-acceptance`: 保留 compat 的“已审核待发送”行为，同时增加 real mode 的真实 pending/approved/rejected、身份缺失拒绝和失败不模拟成功验收；不改变平台草稿/人工反馈能力。

## Impact

- 后端：复用 `account_context_service`、`app.cli`、`ContentAuditRecord`、User/Workspace、DAM client/HMAC、Asset、PublishingJob/TaskRun、review-list、callback、lifecycle events、reconciliation、video job 和 executor preflight。
- 数据库：仅 Content PostgreSQL 的 User/Workspace binding、snapshot/hash、Asset source identity、TaskRun 并发幂等和 incoming transport receipt 等最小字段或约束；不得复制 DAM `MediaFile`、`ReviewTask`、`FinishedVideo` 表。
- 前端：`frontend/` 现有 Content 素材库、发布前确认和发布中心；请求统一经过已有 API modules。
- 合同依赖：`docs/Content/22-DAM域对接契约清单.md`、umbrella change `add-dam-content-three-flow-production-integration` 的 design/specs。
- 外部边界：不修改 `C:\Users\24965\Desktop\refactoring_project` DAM 代码；DAM D-01～D-08、outbox、权威 IAM membership/role 校验和 DAM 前端由对方团队负责。真实双 Workspace binding manifest 是联调环境输入，不是另一个 Content change。
- 当前联合边界：DAM 域未完成时 `[B-DAM]`、`[B-ID-DATA]`、`[B-SECRET]`、G3～G5 与真实 callback/双租户浏览器路径继续阻塞；不得用 stub、猜测 UUID、remote ID 或 compat 成功替代。
- 生产治理边界：受控 manifest 可证明三链路 binding 合同，但不能代替日常账号生命周期、分域凭证/角色、统一管理和 settings 隔离；Content-owned 实施与证据归本 change 第 11 组，DAM 权威 provider 与真实双租户证据归外部/联合 Gate。
