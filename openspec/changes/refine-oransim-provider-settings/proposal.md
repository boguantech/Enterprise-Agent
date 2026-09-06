## Why

Content 的预测 profile 已经收敛到 LightGBM 与真实 Persona，但现有设置合同只描述 Workspace 的业务开关，未完整定义仿真引擎 Provider、model、场景绑定和凭证边界。当前 active DeepSeek 配置与已经验证的真实 Persona benchmark 存在 endpoint 差异（缺少 `/v1`），导致 Oransim 运行时返回 `mock-fallback`；这必须在真实数据进入预测闭环前解决。

## What Changes

- 建立统一的 Oransim Provider 设置合同：全局 Provider 凭证池、全局 `oransim_prediction` 场景默认绑定、Workspace 对已批准 Provider/model 的引用覆盖。
- Workspace 设置只保存 Provider/model 引用与业务 profile，不保存 API key、base URL 密钥或其他凭证材料。
- 明确 Provider 解析优先级、Workspace 继承/恢复继承、全局管理员权限和审计字段，保证 Content 预测与设置页使用同一来源。
- 为 `lightgbm_persona_accuracy` 固定真实 LLM Soul 运行参数和 fail-closed 验证证据；`mock-fallback`、解析失败、超时和 Provider 错误不得进入 Persona 成功结果。
- 对当前已验证的 DeepSeek 配置补齐正式 endpoint/model/streaming 运行要求，并以真实 8-Soul probe 验证，而不是以 HTTP 200 或 synthetic benchmark 代替。
- **BREAKING**：Workspace 不再允许直接写入或覆盖 Provider 凭证；旧的隐式环境 Provider 选择不再作为 Content 正式 Persona 的唯一来源。

## Coverage and Supersession

- `docs/Content/00-AGENT-HANDOVER.md` 是 Content 业务裁决源；本 proposal 只概括本 change 的业务影响，`design.md` 负责技术决策，delta spec 负责可验收行为，`tasks.md` 负责实施顺序，四者不得反向覆盖 handover。
- 本 change 是 handover 所要求的“Provider 引用及凭证治理另开变更”。它只给既有 Workspace prediction setting 增加安全的 `provider_config_id` / model reference；不会把 API key、base URL secret、token、prompt、population、lifecycle 或 Provider 运行参数扩进 Workspace 存储。
- `implement-content-lightgbm-persona-routes` 继续拥有 LightGBM/Persona profile 与 prediction snapshot 基础合同；本 change 只收紧其 Provider 解析、真实 8-Soul 成功门禁、脱敏来源和 Provider telemetry。冲突时以 handover 最新裁决和本 change 的 delta spec 为准。
- 现有 OpenAPI `/api/v1/*` 路径保持不迁移；不修改 Oransim 源码，不创建第二套 credential store、Provider client、scene selector 或 settings 表。

## Capabilities

### New Capabilities

- `oransim-provider-settings`: 定义全局凭证池、场景默认绑定、Workspace Provider/model 引用、继承和权限审计合同。

### Modified Capabilities

- None. 当前仓库没有既有 Provider/Settings capability spec；现有预测路由 change 的 profile 合同保持不变。

## Impact

- Content 设置 DTO/API、Provider 场景解析、Workspace 设置继承和真实 Persona 任务运行链。
- 复用 `llm_configs`、`model_scene_configs` 与现有 Settings service 的 `system_settings` Workspace override；不新增 settings 表，不修改 Oransim fallback 源码。
- Settings 页面 Provider/仿真配置区域、OpenAPI 快照、Content handover/API/策略仿真文档。
- 需要真实 Provider 凭证、模型 endpoint、8-Soul probe 和不包含 mock/synthetic/fallback 的验收证据。
