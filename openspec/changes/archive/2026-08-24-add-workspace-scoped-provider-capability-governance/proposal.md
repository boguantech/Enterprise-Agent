## Why

Content 当前已具备全局 `LLMConfig`、`MediaProviderConfig`、scene/preset、Provider adapter 和安全投影能力。缺口是一个 API Key 被哪些 Workspace 使用、Workspace 场景引用是否有效，以及密钥如何离开业务域；不是在 Content 内重建 Provider 控制面、计费系统或审批中心。

本 change 采用过渡混合模式：短期复用 Content 现有本地 Provider 调用，补齐最小 Workspace 授权关系和 channel_secrets Fernet 封装 迁移；外部 AI 能力平台就绪后，沿同一内部调用接口迁出 Provider、密钥、配额和成本职责。

## What Changes

- 全局管理员继续维护全局 Provider 配置、模型、启用状态和 Workspace 授权关系。
- 一个 API Key 可授权多个 Workspace；一个 Workspace 也可使用独立 API Key。授权关系必须显式、可撤销并带审计字段，不新增全局共享开关。
- Workspace 只保存既有 scene/profile 引用；当前仅全局管理员可写，Workspace 管理员和普通用户不能管理 Provider 或凭证。
- 运行时复用现有 resolver/adapter，先校验 Workspace 授权、Provider 启用和模型兼容性；失败时 fail-closed，不自动切换 Provider。
- Provider 密钥迁移到既有 现有 channel_secrets Fernet 封装/部署密钥边界；普通 DTO、日志、浏览器、TaskRun 和内容证据不出现密钥。
- `UsageEvent` 仅记录 Content 调用结果、Workspace、capability、模型摘要、幂等引用和外部 `usage_ref`；价格、配额预占、成本结算由平台 AI 能力服务负责。
- 当前版本不建设 Content 内人工 Provider 审批，也不建设内容审批中心。用户确认内容后进入待发布；未来 DAM/工作流系统负责审批人员、规则、队列和审计，Content 只保留送审/回调接口与状态投影。

## Capabilities

### New Capabilities

- `workspace-provider-binding-governance`: 最小 Provider–Workspace 授权关系、全局管理员权限、channel_secrets Fernet 封装 边界。
- `workspace-safe-model-selection`: 复用现有 scene/preset/profile 引用和安全可用状态。
- `provider-usage-accounting`: Content 调用观测与外部 `usage_ref` 关联，不承担价格或结算事实。
- `golden-seed-acceptance-data`: 本机私有、可 refresh 的双 Workspace 生产验收数据集；复用既有数据模型、Provider、场景和任务链路。

### Modified Capabilities

- 无。Provider 治理不属于 `content-dam-integration-adapter`；DAM/工作流审批只保留未来协作接口。`right_codes_image` 仅登记到既有 Provider Catalog，以复用现有媒体配置、Fernet、授权和图片 Job 链，不新建 Catalog 或控制面。

## Impact

- 后端：新增最小授权关系与 channel_secrets Fernet 封装 迁移，复用现有 resolver、adapter、Settings 和 `UsageEvent`。
- API/前端：保持现有 `settingsApi`、`contentApi`、SWR 和 Settings 页面；仅全局管理员维护配置，Workspace 只消费安全状态。
- 外部职责：Provider catalog、密钥生命周期、模型验证、租户授权主事实、配额、价格、成本和人工审批由平台 AI 能力服务或 DAM/工作流系统负责。
- 验收：strict、对象级 OpenAPI、channel_secrets Fernet 封装/数据库迁移、两 Workspace Cookie/RBAC、Provider 授权撤销、fail-closed、真实 Compose 和浏览器权限回放。
- Golden Seed：筛选一个完整业务 Workspace，ETL 克隆并重键为第二个租户；私有凭据只从 Docker 本地卷在 refresh 时注入，随后走既有真实模型获取与业务调用链。

