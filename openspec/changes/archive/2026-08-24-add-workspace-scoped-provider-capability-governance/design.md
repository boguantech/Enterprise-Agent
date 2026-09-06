## Context

Content 是内容生产、生成任务和发布账本域，不是 Provider 控制面、计费域或人工审批域。当前实现已有两类 Provider 配置、场景/能力选择、adapter、全局管理员 Settings 和安全投影；本 change 只补齐过渡期必须的 Workspace 使用授权与密钥安全边界。

## Goals / Non-Goals

**Goals:**

- 一个全局 Provider/API Key 可显式授权多个 Workspace，也支持 Workspace 使用独立 Key。
- 仅全局管理员维护 Provider、授权和场景/profile；Workspace 用户不接触技术配置。
- 复用现有 resolver、scene/preset、Provider adapter、Settings、`contentApi` 和 SWR。
- 密钥迁移到既有 现有 channel_secrets Fernet 封装/部署密钥边界，Content 只获得服务端调用所需的短时解析值。
- 调用结果写入 Content 业务观测，并关联外部 `usage_ref`；不把 Content UsageEvent 变成计费账本。
- 为未来平台 AI 能力服务保留小型可替换接口，不提前猜测 endpoint、认证或 DTO。

**Non-Goals:**

- 不在 Content 建 Provider catalog、独立 relay、模型市场或完整审批流。
- 不在 Content 建价格版本、共享配额预占、成本结算或第二账本。
- 不允许 Workspace 管理员自助维护凭证或 Provider；不新增第二套 capability enum。
- 当前版本不实现内容审批中心、DAM 审批人员/规则/队列；只保留送审/回调接口和状态投影。
- 不立即接入尚未冻结合同的外部 AI 能力 API。

## Decisions

### 1. 最小授权关系

新增唯一的 Provider–Workspace authorization relation，关联 `LLMConfig` 或 `MediaProviderConfig` 与 Workspace，记录 active/revoked、capability scope、actor、reason 和时间。一个 Key 可绑定多个 Workspace；授权只能由全局管理员逐条新增或撤销。不得用全局共享布尔开关代替关系。

### 2. 权限与投影

全局管理员维护 Provider、模型、启用状态、授权和场景/profile；Workspace 管理员、Content 用户和 viewer 只能获得当前 Workspace 的安全可用状态。不得返回或持久化 API key、endpoint、原始 Provider config ID、原始 quota、价格或内部 channel_secrets Fernet 封装 内容。

### 3. 现有调用 resolver

现有调用入口继续通过统一 resolver：解析 Workspace 场景/profile → 校验授权、启用状态和模型兼容性 → 调用既有 adapter → 写入 Content 结果观测。无授权、撤销、未启用、模型不兼容或 Provider 不可用时 fail-closed，不自动切换另一个 Provider。

### 4. 密钥边界

真实密钥迁移到既有 channel_secrets Fernet 封装/部署密钥边界。数据库可保留 Fernet 加密封装值、版本和脱敏状态，但不得保存明文；channel_secrets Fernet 封装不可用时拒绝调用。密钥不得进入 DTO、日志、浏览器 DOM、TaskRun、截图或内容证据。

### 5. 用量事实归属

Content 的 `UsageEvent` 只保存业务调用关联：Workspace、capability、模型摘要、状态、幂等引用、外部 `usage_ref` 和必要 units。平台 AI 能力服务拥有配额、价格、成本和结算真相，后续由独立合同接入。

### 6. 审批归属

当前 Content 不建设 Provider 人工审批或内容审批中心。用户确认后进入待发布；未来外部 DAM/工作流系统负责审批，Content 仅消费 approved/rejected 等稳定状态并保留提交快照/回调事实。

### 7. 本机 Golden Seed 与真实 Provider 验收

Golden Seed 是本机私有、可完整 refresh 的生产验收数据，不是提交到仓库的 SQL dump 或第二套业务模型。筛选当前唯一具备 Offer、Creation、BrandKit、策略、发布与平台账号关联的高质量 Workspace，原样保留其业务事实；ETL 以既有 ORM/服务的数据关系克隆并重键为第二 Workspace。最终固定为两个 Workspace、五个用户：一个 `super_admin`，每个 Workspace 一个 `workspace_admin` 与一个 `content_user`。当前模型没有 `viewer`，本 change 不扩张角色模型。

Provider 仍复用既有配置和调用链：Codex APIs 的 OpenAI-compatible LLM 使用 `https://www.codexapis.com/v1` 与指定文本模型，能力范围为 `text_llm`；Right Codes 图片能力登记为既有 `right_codes_image` Catalog 项，复用 `MediaProviderConfig`、Fernet、Provider–Workspace authorization、capability preset 和 ImageJob。两个 Provider 都授权给两个 Golden Workspace；撤销测试只撤销一个 Workspace 的单条授权，另一 Workspace 必须不受影响。

Golden Seed 的版本化 ETL 只保存结构、稳定标识、关系和非敏感配置。两把 Provider 密钥、五个验收账号的初始密码，以及保留的本机平台账号/渠道凭据只放入 Docker 本地私有卷；refresh 时读取、通过当前 `channel_secrets` Fernet 密钥封装后写入数据库，绝不输出到日志、文档、Git、镜像或测试证据。完整数据库替换前先把当前库备份到同一台机器的私有卷；历史卷只作只读候选，不能直接挂载为当前数据库。

Golden refresh 的执行顺序固定为：Compose PostgreSQL 备份到 `golden_seed_backup` 私有卷 → 执行 `golden_seed.py curate --apply` 单事务筛选、清理、克隆、重键和 Provider 注入 → 执行 `golden_seed.py verify` → 重启 API/worker/frontend/nginx → 再次 verify（历史业务 `TaskRun` 必须为 0，运行时系统调度任务单独计数）→ 先做 Cookie/RBAC 与安全投影回放，再做真实文本/图片调用。`curate` 任一步失败必须回滚事务；验证失败不得进入真实 Provider 调用。若需要恢复，停止 API/worker，使用同一 PostgreSQL 服务从备份卷恢复，再重启 Compose；不得把历史 PostgreSQL 卷直接挂载为当前数据库。

## Risks / Trade-offs

- [Risk] 过渡期仍有本地 Provider 调用 → [Mitigation] 统一 resolver + 授权校验 + channel_secrets Fernet 封装，外部合同冻结后替换 adapter。
- [Risk] 授权关系与未来平台主事实重复 → [Mitigation] 标注为过渡 projection，迁出时保留引用和迁移映射，不建设第二套运营后台。
- [Risk] 旧 `is_approved` 语义残留 → [Mitigation] 只作兼容字段；当前不增加审批人、审批单或审批历史。
- [Risk] 外部平台合同未冻结 → [Mitigation] 本 change 不猜 endpoint/认证/DTO，只稳定内部调用接口和 `usage_ref`。

## Migration Plan

1. Expand：新增最小授权关系、secret version/redacted status（真实密钥由 Fernet 加密封装保护）和 `UsageEvent` 兼容字段。
2. Backfill：为现有可用 Provider 建立明确授权映射；无法确定 Workspace 的记录保持 blocked，不猜测归属。
3. Secret migration：逐行迁移真实密钥至 channel_secrets Fernet 封装，校验读取和脱敏状态；失败则 fail-closed。
4. Dual-read：现有调用先通过 resolver 读取授权与 channel_secrets Fernet 封装；旧直接 Provider ID 只允许明确的全局管理员兼容路径并记录告警。
5. Contract：禁止 Workspace 管理员访问全局凭证接口；禁止绕过授权关系直接调用；价格/配额/成本不在 Content contract 内。
6. 外部平台就绪后：按独立接口变更迁出 Provider、密钥、配额和成本主事实，Content 保留 profile、业务结果和 usage_ref。

回滚：迁移失败时保留新增关系和引用字段，禁止回写明文密钥；调用不可用则明确阻断，不恢复旁路或模拟成功。
