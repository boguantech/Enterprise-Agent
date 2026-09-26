## Context

跨域 umbrella change 和 `docs/Content/22-DAM域对接契约清单.md` 已固定三条链路、HMAC、状态机与联合 Gate。本 change 只承担当前 Content 仓库的实现和证据，不修改 DAM 仓库。

代码审计确认 Content 已有可深化能力：

- 本地 cookie/JWT 登录、`User.workspace_id` 单 Workspace 关系与 `account_context_service` 授权。
- `Asset.scope_type/scope_id`、`metadata_json/tags_json`、`AssetService`、文件/缩略图路由和现有素材 UI。
- `PublishingJob.payload_snapshot/review_status/approval_status/remote_refs/last_error`、`PublishingService`、review-list 和发布中心。
- `TaskRun.unique_key/params/attempts`、handler registry、worker claim、重试和 stale-lock 恢复。
- `ContentAuditRecord` 与 `create_content_audit_record`、`app.cli` 管理入口。
- `/api/v1/publish/callback`、`/publish/jobs/{id}/dam-review` 的旧骨架。
- `contentApi`、`frontend/src/lib/api/*`、SWR 与现有素材/审核/发布组件。

审计也确认以下缺口：

- 当前仓库不存在旧文档所称的独立 IAM 前置 change，也没有 DAM identity 字段、binding importer 或 binding 验证状态。把它作为前置会让 Content change 永久不可执行。
- 旧 DAM 调用在 API 请求内同步使用 `urllib`、宽松响应别名和 `X-Callback-Key`；callback 不验证 HMAC/Workspace/hash/version/replay，也不推进审批终态。
- `TaskRun.unique_key` 没有数据库唯一索引，当前“先查再插”无法抵抗并发；异常分支 `rollback()` 还会破坏调用方外层事务。
- `Asset` 没有 `workspace_id` 字段，Workspace 归属必须通过 `scope_type="workspace" + scope_id` 表达。
- 现有 Content 日志会输出原始 user/workspace 标识；不能直接复用于跨域安全日志。
- `PublishingService.create_job` 强制要求 review channel；成片 job 不能硬套该入口，也不能误用会写 `dam_compatibility_bypass` 的 compatibility helper。
- `frontend/AGENTS.md` 的 `damApi/dam_token` 纪律属于独立 DAM 页面历史边界；Content 三链路若使用它会绕过 Content cookie 授权、HMAC 和短期 URL 管控。
- canonical `content-browser-acceptance` 只描述 compat 行为；real mode 必须通过本 change 的 delta spec 增量定义，不能覆盖 compat 历史要求。

完整证据与复用图见 `content-code-reuse-audit.md`。

## Goals / Non-Goals

**Goals:**

- 只在 Content 仓库实现 22 号合同的身份绑定、调用方、接收方和 Content 业务状态推进。
- 移除幽灵前置，把最小 binding 模型、expand migration、strict manifest 解析/导入、审计、fail-closed 与测试并入本 change。
- 把所有 DAM HTTP/HMAC/DTO/错误转换收敛到一个可注入 contract adapter。
- 深化现有 Asset、PublishingJob、TaskRun、ContentAuditRecord、CLI 和前端页面，不创建平行业务表、第二登录、第二请求层或重复页面。
- 在 DAM 未完成时用严格 stub 完成 Content implementation readiness；真实 provider、真实 binding manifest 和双 Workspace 证据单独保留联合 Gate。

**Non-Goals:**

- 不修改 `C:\Users\24965\Desktop\refactoring_project` 或实现 DAM D-01～D-08、ReviewTask、MediaFile、FinishedVideo、outbox、worker、IAM membership/role 或 DAM 前端。
- 不重构 Content 登录、不重键 User/Workspace、不创建共享 IAM 数据库或通用外部身份平台。
- 不按 email、名称、首次远端响应或运行时猜测建立 binding。
- 不复制 DAM 二进制、业务表或审批账本。
- 不改造独立 DAM 页面，不删除其历史 `damApi` 能力；只禁止 Content 页面导入或调用它。
- 不实现自动平台发送或自动指标抓取。

## Decisions

### 1. Binding 是现有 User/Workspace 的最小 expand，不是新 IAM

不存在的独立 IAM change 是幽灵依赖，必须从前置文档和本 change 移除。Content 仍以本地 `User.id`、`User.workspace_id`、`Workspace.id` 和 cookie 登录做本域授权；DAM Actor/Workspace UUID 只是跨域投影。

最小字段：

- `users.dam_actor_id UUID NULL`
- `users.dam_binding_enabled BOOLEAN NOT NULL DEFAULT false`
- `users.dam_binding_verified_at TIMESTAMPTZ NULL`
- `workspaces.dam_workspace_id UUID NULL`
- `workspaces.dam_binding_enabled BOOLEAN NOT NULL DEFAULT false`
- `workspaces.dam_binding_verified_at TIMESTAMPTZ NULL`

约束：

- `dam_actor_id` 和 `dam_workspace_id` 分别用 partial unique index 保证非空值唯一。
- enabled 要求对应 remote UUID 与 verified-at 同时非空；verified-at 也要求 remote UUID 非空。
- migration 只做 nullable expand 和默认 disabled，不猜测、不自动回填。
- real binding 还要求本地 User/Workspace 均 active，且 `user.workspace_id` 等于请求的 local Workspace。

备选的 polymorphic binding 表会失去对 User/Workspace 的直接外键与类型约束；两张 binding 表则为当前一对一投影增加无收益的聚合和 repository。现有对象可空扩展是最小且可数据库约束的方案。

### 2. 所有环境的 manifest 都是一次性 ETL

导入后以现有 User/Workspace 数据库 binding projection 为运行时唯一事实，不读取 manifest 文件，不计算或要求 manifest hash，不提供 `expected_sha256`。HMAC 与对象存储 secret 继续作为服务运行时必需配置。

复用 `app.cli` 和一个 application service，增加 `import-dam-bindings` 子命令；不开放普通产品 API，不新增独立脚本作为第二入口。

manifest 固定为：

```json
{
  "schema_version": "content-dam-bindings.v1",
  "generated_at": "2026-07-30T00:00:00Z",
  "bindings": [
    {
      "local_user_id": "00000000-0000-4000-8000-000000000001",
      "local_workspace_id": "00000000-0000-4000-8000-000000000002",
      "dam_actor_id": "00000000-0000-4000-8000-000000000003",
      "dam_workspace_id": "00000000-0000-4000-8000-000000000004",
      "enabled": true,
      "verified_at": "2026-07-30T00:00:00Z"
    }
  ]
}
```

parser 使用 typed schema、`extra=forbid`、UTC timestamp、批次大小上限和 manifest 内 local/remote 唯一校验。CLI 默认 dry-run；apply 必须提供 active global-admin `--actor-user-id`，并在单一事务中验证：

- 每个 local User/Workspace 存在且 active。
- User 当前属于 manifest 指定 Workspace。
- enabled 行具备 verified-at。
- local 与 DAM UUID 在批次和数据库中均唯一。
- 相同 mapping 重放幂等；不同 remote UUID 覆盖既有 mapping 永远返回冲突，不隐式 rebind。

整批任何一行失败则零写入。成功、dry-run、幂等重放、禁用和冲突都复用 `ContentAuditRecord` 写 actor、schema version、count 和稳定结果码；不写 email、名称、完整 manifest 或远端私密数据。

### 3. 每个跨域阶段重新解析 binding 并 fail closed

建立一个可注入 resolver，输入 local `user_id + workspace_id`，输出 typed `DamActorBinding`。API 排队前解析一次；TaskRun 只保存 local actor/workspace ID、排队时 observed DAM IDs 和合同元数据，不保存 token。worker 实际发送前再次解析，并要求当前 binding 仍 active/verified 且与 observed IDs 一致。

缺失、未验证、停用、重复、User/Workspace 不匹配、Workspace inactive 或排队后撤销统一返回稳定业务错误并写安全审计。real mode 不排队/不发送/不推进成功，也不调用 compatibility confirm。DAM endpoint 仍负责实时复核其本地 membership/role，Content 不复制 DAM IAM。

### 4. 一个 DAM contract adapter 承担全部跨域协议

Content 建立一个可依赖注入的 adapter，复用现有配置约定与 Python HTTP 基础依赖，统一负责：

- D-01～D-08 typed DTO、严格 envelope 与 `dam-content.v1` 枚举。
- RFC 8785 canonical JSON、SHA-256、HMAC current/previous key、timestamp、nonce、correlation ID 和 Idempotency-Key。
- connect/total timeout、429/5xx retryable 分类、4xx/409 稳定错误映射。
- 普通日志/异常中的签名、短期 URL、完整 payload、本地和 DAM 原始标识脱敏。

应用 service 只能调用 typed methods，页面只能调用 Content API modules。删除旧 `_post_json` 与宽松响应 alias，不保留双栈 fallback。

### 5. 一个 inbound transport receipt，不承载业务事实

新增 Content-owned inbound receipt：

- `service_id/key_id/nonce/event_id`
- DAM Workspace UUID、body hash
- 首次安全 HTTP 状态与响应 JSON
- `created_at/expires_at`

数据库分别约束 `service_id + key_id + nonce` 和 `service_id + event_id` 唯一，receiver 在业务状态推进前原子占位。相同 event/body 返回首次安全响应；相同 event 不同 body/Workspace 返回冲突；nonce replay 在窗口内拒绝。Asset/Review/Publish 状态仍只属于 Asset/PublishingJob。

### 6. TaskRun 并发幂等先补数据库约束

为 active `pending|running` TaskRun 增加 partial unique index `(unique_key)`，并把 `enqueue_task` 的 IntegrityError 路径改为 savepoint/constraint-safe 查询，禁止 rollback 调用方外层事务。随后 review-list real mode 才能在同一事务可靠创建 pending PublishingJob 与 `dam.review.submit` TaskRun。

TaskRun 继续承担 outbound submit/reconciliation，不新增 Content outbox。

### 7. 审批提交冻结唯一 canonical snapshot

review-list 依据全局 `compat|real` 分支：

- compat 继续复用现有 `create_compatibility_approved_job`，保留 canonical acceptance 行为。
- real 在一个事务内创建 pending PublishingJob 与唯一 TaskRun；快照由一个 builder 生成，RFC 8785 hash 写入新增的 nullable/indexed `PublishingJob.snapshot_hash`。

旧历史 job 允许 `snapshot_hash=NULL`；受控 backfill 可以计算现有 payload hash，但不得把历史 compat job重写成真实 DAM 审批。新 real job 必须非空。D-01 成功写 delivered 与 `remote_refs.dam_review`；失败只写 retry fact。C-01 验证 HMAC/receipt/DAM Workspace/job/task/hash/version 后单调推进 confirmed/rejected。

### 8. DAM 素材仍落现有 Asset scope

Asset 增加 `source_domain/source_resource_id` 两个最小索引字段；唯一约束使用 `scope_type + scope_id + source_domain + source_resource_id`。DAM 引用必须是 `scope_type="workspace"`，Workspace 归属读取 `scope_id`，不得引用不存在的 `Asset.workspace_id`。

版本、availability、checksum/etag、source tags 和展示元数据继续放 `metadata_json.source`。短期 URL 每次由现有 `/assets/{id}/file|thumbnail` 路由经 adapter 调 D-05 解析/代理，不写 `storage_uri/preview_uri`、普通日志或前端缓存账本。Content 用户标签继续用 `tags_json`；只有首次引用初始化，来源刷新不覆盖。

### 9. 成片创建使用 PublishingService 内的专用动作

现有 `PublishingService.create_job` 强制 review channel，`create_compatibility_approved_job` 又会写错误的 bypass 事实。因此在同一个 `PublishingService` 内增加专用 `create_job_from_dam_finished_video`，复用 `PublishingJobRepository`、状态 helper、公共 DTO 和现有发布中心，不建立第二个 service/ledger。

该动作验证 binding、same Workspace、来源脚本 job confirmed、D-07 approved+available、单主成片，创建新的 channel-free confirmed video PublishingJob 并冻结来源。原脚本 job 不变、无第三次审批。executor 建 TaskRun 前再次解析 binding 并调用 D-07；漂移进入 blocked/retryable。

### 10. Content 前端只走 contentApi，保留用户语义

Content 素材、审核和成片交互只扩展 `assetsApi`/`publishApi` 或同目录 helper，复用内容工坊、Asset 卡片/抽屉、审核队列、发布状态和发布中心。Content 页面不得 import `damApi`；独立 DAM 页面及其历史请求层不属于本 change。

用户可见文案继续使用“素材、审核中、已通过、已驳回、成片”等业务语义，不暴露 DAM acronym、HMAC、remote ID 或内部 stage。real 失败展示真实失败/重试/阻塞，不回退“已审核待发送”。

### 11. 兼容切换保持临时、全局和单向

增加临时全局 `compat|real`。切到 real 前检查 migration、目标流量涉及的 bindings、DAM contract probe、HMAC key 和 worker。real runtime 失败停止新提交并保留 pending/failed，不自动切回 compat。compat 删除和全量 canary 签署仍归 umbrella Gate。

### 12. real worker 使用现有独立 service readiness

生产拓扑保留现有 `content-worker` 独立运行 `task_worker_loop`，API 继续 `CONTENT_API_EMBEDDED_WORKER=false`。`CONTENT_API_EMBEDDED_WORKER` 只描述当前进程，不再作为“部署中是否存在 worker”的 real Gate。

API 与 worker 已共享 `content_worker_profiles` readiness volume；real preflight/提交门禁复用该文件，检查 heartbeat 时间、worker instance 和陈旧状态。独立 worker 未就绪时拒绝 real 新提交，不回退 compat。不得同时开启 API 内嵌 worker来绕过 preflight，也不新增第三套 worker/队列。

contract probe 的唯一配置名为 `DAM_CONTRACT_PROBE_VERIFIED`，与 Settings、应用 `.env.example`、guard 和测试一致；Docker 不保留 `DAM_CONTRACT_PROBE_OK` 别名。

### 13. real 审批终态只来自签名 C-01

`payload_snapshot.review_mode=dam_real` 是 legacy action 的稳定门禁。现有 confirm/reject endpoint 与 `PublishingService` 继续服务 compat job，但对 real job 返回现有 `ConflictError` 映射的 HTTP 409，且不修改数据库、不排队平台任务。C-01 HMAC/receipt/Workspace/hash/version 校验是 real confirmed/rejected 的唯一入口。

内容工坊复用 `publish/dam-integration-status`、`publishApi`/`contentApi` 和现有审核状态组件。compat 继续显示“已审核待发送”；real 显示“已提交审核/审核中/已通过/已驳回/提交失败”等业务语义，未就绪时禁用新提交，不展示本地 confirm/reject，也不暴露 DAM acronym、remote ID、HMAC、nonce 或内部 stage。

### 14. 生产 MCP 复用现有 token 生命周期

生产部署固定 `ALLOW_OPEN_ACCESS=false`，并复用现有 `McpToken`、Settings 创建/列表/删除 API、Bearer 哈希校验和 `last_used_at`。Streamable HTTP 与 SSE 均要求有效 token；撤销后立即拒绝。显式 open-access 只允许非生产 bootstrap，不新增静态 MCP secret、第二 token 表或第二认证中间件。

### 15. 安全事件与真实告警分层交付

Content 本轮复用现有 Python logger、adapter、receipt、binding 和 TaskRun 事实，统一输出可测试的结构化安全事件：operation、contract version、Workspace hash、result、latency、retry classification，以及 replay/signature/cross-tenant/drift/backlog event type。事件不得包含原始 UUID、secret、nonce、短期 URL 或完整 payload。

真实告警阈值、规则、通知路由和触发/恢复演练属于目标监控栈 `[B-OBS]`。仓库当前没有既定 Prometheus/OpenTelemetry/Grafana/Sentry 边界，Content 不自建指标数据库、告警 UI 或通知系统，也不把“日志存在”表述为“告警已生效”。

### 16. 前端继续复用共享组件并分级 Gate

来源素材 card 使用仓库既有 card classes 与 Asset card/drawer；成片加入、成片选择和素材引用优先使用现有 `Button`/`buttonVariants` 的 focus-visible、active、disabled 语义。静态产物必须隔离 `/app/.next` 的可变宿主写入并在 frontend healthy 后才由 Nginx 提供。

静态 chunk 一致性和键盘路径阻断生产联合 Gate；card 规范和以“钱言AI”为根模板的 Next metadata 同批交付但不单独阻断 real 联调。不得新增 DAM 专属前端服务、组件体系、页面或请求层。

### 17. 统一账号与 Workspace 管理深化现有 Content 管理面

统一入口继续使用现有 `/admin/users`、`adminApi`、`/api/v1/admin/accounts` 与 `/api/v1/workspaces`。浏览器只调用 `contentApi`；需要 DAM 权威事实时由 Content 后端通过现有单一 DAM contract adapter 消费版本化 IAM 管理投影，不让页面直连 DAM、保存 `dam_token` 或持有服务密钥。

Content 不新增共享 User、membership 或身份账本。现有 `User`/`Workspace` 与六个 binding 字段继续承载本地账号和远端投影；远端成员/角色/凭证状态优先实时读取安全 provider 投影。需要异步恢复的管理命令复用 `TaskRun`，审计复用 `ContentAuditRecord`，不得建立第二 outbox、operation ledger 或设置库。

### 18. 共同成员状态与分域角色/凭证不强行等价

统一管理 DTO 分别表达 Content 固定三类角色 `super_admin|workspace_admin|content_user`、Content 开通状态、platform global admin、DAM `dam_role`、DAM Workspace 开通状态、binding 状态和两域凭证激活状态。`normal_user` 不属于 Content 角色，Content 未开通时直接拒绝域访问；当前不实现可组合权限包/Workspace-local 模板，后续若需要必须另行冻结权限合同。DAM 遗留 `content_role` 在双方合同冻结前只作为远端兼容字段，不得直接提升 Content `is_admin` 或 global admin。

认证保持分域。Content 密码继续走现有 reset 流程；DAM 邀请/重置由 DAM provider 负责。统一页面不得出现“一次设置两域密码”，不得复制明文密码、password hash、JWT/cookie 或邀请 token；只展示 `not_invited|invited|active|disabled|reset_required` 等安全状态和域内动作。

### 19. 设置按 secret、platform 与 Workspace 模型配置分层

> **Superseded by 2026-08-10 product decision.** 本节旧“平台日志设置”与广义 Workspace 模型/API Key/Agent/仿真/业务规则/数据参数/额度方案只保留为历史决策记录，不得实施或静默融合。

- deployment secret：域名、HMAC/JWT/Provider key、数据库、Redis、OSS 和 CORS 继续由 secret store/env 管理，Content 只返回脱敏 readiness，不提供业务 CRUD。
- product setting：现有 `/settings` 仅由 `super_admin` 从头像菜单进入，产品继承面固定为全局默认与 Workspace override 两级，且 DTO 只允许 `persona_ai_enabled`、`prediction_profile`。超级管理员必须显式切换当前 Workspace 才能读取、写入或恢复 override；`workspace_admin`、`content_user`、`content_enabled=false` 统一 403/no-disclosure。
- removed surface：版本、升级、日志、Oransim 技术参数、容器、mock/api、人口规模、CLI 和 Guest token 从产品 API、页面、OpenAPI 删除。部署健康、审计和故障信息只允许运维系统或独立受控 `super_admin` diagnostic API 使用，不能回流 Settings DTO。
- provider boundary：Provider 目录、凭证、scene routing 与加密治理由独立 Provider change 负责，不扩展本 change 的 Workspace prediction DTO；本 Wave 不修改 Provider owner 的 `setting_service.py`。
- security ownership：Guest 全链删除由 `[W1-GUEST-CLEANUP]` 负责，production docs exposure 由 `[W1-PROD-DOCS]` 负责。两者单独迁移、测试和验收；涉及 `main.py` 时必须与 DAM owner 串行。
- super-admin scope：未选择 Workspace 时只允许租户、Workspace、账号、成员和三类固定角色绑定等管理元数据操作；选择 Workspace 后业务数据与模型/仿真设置必须复用 `account_context_service` 的当前 Workspace scope，禁止 `is_global_admin` 直接绕过业务授权。若现有模型/scene/preset 不能表达 Workspace 归属，先 fail-closed 并更新合同，不猜测或新建第二套设置库。

operation-scoped capability status 继续决定送审、素材、成片和外部发送控件；平台设置或 DAM IAM 读取失败只阻断受影响操作，不关闭 Content 本地 CRUD 和账本。

## Risks / Trade-offs

- [binding manifest 来源尚未提供] → Content 先完成 schema/import/stub；真实导入标 `[B-ID-DATA]`，不恢复幽灵 change。
- [字段式 binding 将外部投影放入核心对象] → 仅六个可空/状态字段与数据库约束，不引入通用身份聚合。
- [global admin CLI 依赖运行配置白名单] → apply 要求 active global admin actor；无合规 actor 只允许 dry-run。
- [TaskRun partial unique migration 遇到历史重复 active key] → migration 前只读扫描并阻塞，禁止静默删除；先人工裁决再 upgrade。
- [历史 payload 形态不统一] → snapshot hash 先 nullable；backfill 只计算原 JSON，不改变业务状态。
- [transport receipt 被误当业务账本] → 无业务状态/公开 CRUD，TTL 清理；Asset/PublishingJob 继续是 source of truth。
- [短期 URL 代理增加 Content 流量] → 复用现有 file/thumbnail 路由，设置 body/timeout/stream 上限；禁止持久化 URL。
- [全局 real 影响全部租户] → 仅 canary 实例使用，preflight 要求目标 bindings 完整，失败停止新提交。
- [frontend/AGENTS 双 Token 与 Content 后端代理冲突] → 本 change 只增加 Content 页面静态门禁，不删除独立 DAM 能力。
- [成片专用方法被误认为第二发布能力] → 方法留在现有 PublishingService/repository/state DTO 内，不建立新模型、路由族或页面。
- [独立 worker readiness 文件陈旧] → 校验 heartbeat/instance，新提交 fail-closed；不得只看持久 volume 中曾经的 `worker_ready=true`。
- [结构化日志被误报为真实告警] → Content 与 `[B-OBS]` 分开裁决，目标监控栈未提供前告警保持 blocked。
- [全仓 lint 被 DAM-owned 页面阻断] → Content 触及范围子门禁可独立裁决；9 个 DAM error 保留 `[B-DAM-UI]` 并继续阻断联合全仓 Gate。
- [普通 Content admin 可访问 platform settings] → 复用 `require_global_admin_user` 收紧平台路由，Workspace 选择另走非 secret、same-Workspace 合同。
- [Workspace 模型设置误归属] → 系统设置与模型设置分离；模型设置只允许切换后 platform global admin，Workspace admin/普通 User 统一 403，密钥只保留安全引用。
- [超级管理员切换后旁路业务授权] → 将当前 Workspace 写入既有作用域解析，global-admin 只绕过管理元数据查询，不绕过业务数据/仿真/模型设置租户过滤。
- [角色边界漂移] → 当前只实现三类固定 Content 角色和 `content_enabled` 门禁；不把 DAM `dam_role`/遗留 `content_role` 映射为 Content 权限，也不在本 change 偷加可组合模板。
- [租户 API Key 明文/跨租户泄漏] → 迁移现有明文列为加密密文+版本，主密钥只来自 secret store/env；轮换、解密失败、跨 Workspace 和响应/日志 no-disclosure 回归未通过前保持 blocked。
- [统一管理页被误解为统一登录] → DTO/UI 分域显示凭证状态和动作，禁止共享密码/Token；DAM provider 未交付时保持 `[B-DAM-IAM]`。
- [DAM `content_role` 隐式提权] → 不映射 `is_admin/global admin`，用合同测试和 403 回归锁定分域角色。

## Migration Plan

1. 冻结 22/23/本 change 与 `content-browser-acceptance` delta，移除幽灵依赖。
2. 先加 User/Workspace binding nullable expand、TaskRun active unique、Asset source identity、PublishingJob snapshot hash 和 inbound receipt；历史行保持可读。
3. 部署 strict binding parser/importer、resolver、审计与 migration tests；默认 compat，未导入 binding。
4. 用受控 manifest dry-run、原子 apply 和复读导入 canary 双 Workspace；任何冲突整批回滚。
5. 部署 contract adapter、HMAC receiver 和 stub tests，不触发真实 DAM。
6. 依次启用审批、素材、成片 Content 路径，完成真实 provider contract。
7. 完成真实 PostgreSQL、双 Workspace、容器和 cookie 浏览器验收。
8. umbrella canary 切 real；失败停止新提交并回滚部署，不确认 pending job。
9. 在原 change 第 11 组完成 Content platform settings 授权、统一管理入口、安全 IAM consumer/stub 和分域凭证/角色 UI；真实 DAM IAM provider 保持外部 Gate。
10. 联合稳定后由 umbrella change 删除 compat 路径；binding 字段保留为跨域身份投影。

回滚遵循 expand/forward-fix：切回 compat 只停止新的 real 命令，不逆转已 confirmed/rejected/approved/sent 事实；先停 worker/receiver，再回滚应用。已被新代码使用的 binding、snapshot、receipt 和 source identity 列不做破坏性 downgrade，使用 forward-fix 清理。

## Open Questions

2026-07-30 未覆盖链路审计提出的 Content 决策已经收敛为本设计第 12～16 节；2026-08-04～06 共同账号/权限/设置的 Content 决策收敛为第 17～19 节及本 change 第 11 组。当前阶段固定三类 Content 角色 `super_admin|workspace_admin|content_user`，`normal_user` 不开放 Content 域；可组合权限包/Workspace-local 模板若未来需要必须另开变更，不得在本 change 偷加。模型设置正式 API path/schema、`content_enabled` 的 DAM provider 字段与撤销语义仍需在 22 号合同 fixture 冻结前确认。仍未解除的外部 Gate 为：DAM OpenAPI/provider、DAM 权威 IAM 管理/邀请 provider `[B-DAM-IAM]`、真实 binding manifest、联调 base URL、current+previous key（secret store 注入）、两个真实 Workspace、目标监控栈 `[B-OBS]` 和 DAM frontend lint `[B-DAM-UI]`。真实 provider、双租户浏览器、G3～G5、canary 与 rollback 继续 blocked；Content 不制造替代证据。
