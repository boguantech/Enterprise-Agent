> 标记：`[P]` 可由 DAM Agent 使用冻结合同独立并行；`[B-CONTENT]` 实现可先完成但真实验收等待 Content/IAM 对端；`[J]` 仅在两域独立审计通过后执行的联合 Gate。阻塞项不得用 stub/mock 证据勾选。

> Scope gate（2026-09-06）：原 `AGENTS.md` 的 DAM docs-only 限制已根据用户决策解除；现以本 OpenSpec、22/23 号合同和用户“最小 Content IAM/proxy 适配”决定为准。本 change 可实施 DAM provider 以及 Content 适配层，但不得重写 Content 核心模型、ORM 或新建并行账本。`[B-CONTENT]`/`[J]` 只能在真实提供方、binding 和环境就绪后关闭。

## 1. DAM 合同基线与测试地基

- [x] 1.1 [P] 将 `docs/Content/22-DAM域对接契约清单.md` 的 `dam-content.v1`、D-01～D-08、C-01～C-04、错误码、状态机和固定 HMAC 向量固化为 DAM 合同 fixture（证据：Content `tests/fixtures/dam_content_v1_contract.json` 与 DAM HMAC fixture/contract tests；已补充 upload policy/confirm consumer paths）
- [x] 1.2 [P] 建立 DAM 单元/集成测试配置，使用隔离 PostgreSQL schema、两个 Workspace、浏览器用户/服务身份 fixture 和确定性 OSS/HTTP fake（证据：`test_isolated_postgres.py` 每次创建并清理一次性 PostgreSQL database；Actor/双 Workspace fixture 在 capability/contract tests；HTTP fixture 与非 OSS fail-closed 只作为 provider 单测）
- [x] 1.3 [P] 建立 Alembic migration test，使配置和路径可在开发机、CI、容器重复执行且不依赖绝对路径（证据：Docker DAM 容器执行 001→011，重复 `alembic upgrade head` 幂等通过）
- [x] 1.4 [P] 生成 DAM 目标 OpenAPI baseline，机械检查 D-01～D-08 path、envelope、字段、枚举、分页和错误响应，不允许静默字段别名（证据：`apps/api-dam/tests/test_openapi_baseline.py` 检查核心合同 path/method、成功与稳定错误响应；运行 `PYTHONPATH=apps/api-dam python -m pytest apps/api-dam/tests -q` 通过）
- [x] 1.5 [P] 在 DAM handover/API 文档记录本 change、Content 对端 change、IAM 前置、任务标记和禁止平行账本/客户端/页面的复用红线（证据：`apps/api-dam/README.md` 当前复用映射与真实 binding/provider 前置说明）
- [x] 1.6 [P] 为 DAM 现有 `UploadTask`、`MediaFile`、`MediaTag`、`ReviewTask`、`FinishedVideo`、OSS client、权限依赖、worker 和 `damApi` 建立需求到代码复用映射（证据：`apps/api-dam/README.md` 当前复用映射表；Content `damApi`/proxy 与 DAM typed gateway 测试）

## 2. Content IAM 投影、HMAC 与合同深模块

- [x] 2.1 [P] 删除 DAM 本地登录/注册/密码 JWT 路径；复用 Content HttpOnly Cookie + `dam-proxy`，DAM 业务 API 只接受 Content 服务 HMAC（证据：`main.py` 不挂载历史 auth router，bearer 入口 fail-closed 为 `DAM_BROWSER_AUTH_DISABLED`，OpenAPI baseline 断言无 login/register，D-01～D-08/上传合同使用 `verify_content_hmac`）
- [x] 2.2 [P] 实现 RFC 8785 canonical JSON、canonical query、SHA-256 body hash、current/previous key HMAC 和 constant-time 验签，使 22 号固定向量逐字节通过（证据：`apps/api-dam/tests/test_contract_protocol.py` 固定向量测试）
- [x] 2.3 [P] 实现 timestamp 窗口、nonce 持久防重放、contract version、correlation ID、Idempotency-Key 和安全响应 envelope（证据：`dependencies/service_auth.py` 持久化 nonce/idempotency receipt，`integrations/contract.py` 统一 envelope；固定向量与 DAM/Content adapter 测试通过）
- [x] 2.4 [P] 在每个服务读/命令执行时校验 Content signed Actor、目标 Workspace 和 DAM capability projection；D-02～D-08 GET 使用纳入 canonical query/HMAC 的必填 `actor_id`，path/body Workspace 不一致直接拒绝，super_admin 仅允许显式切换（证据：`require_content_hmac_actor` 已挂载 D-02～D-08 与 upload 读取/命令；`test_actor_workspace_matrix.py` 覆盖 active/disabled/pending/cross-Workspace fail-closed）
- [x] 2.5 [P] 实现 403/404 防资源枚举、请求体大小限制、稳定错误码和服务端安全日志，禁止输出 signature、secret、短期 URL 或完整私密 payload（证据：service auth body limit/error codes、Content `log_dam_security_event` 脱敏事件与签名失败回归测试）
- [x] 2.6 [P] 升级现有 `ContentGateway` 为统一 typed outbound client，替换旧 `X-Internal-Key`、旧 `/api/v1/content/internal/*` path 和宽松 DTO（证据：`apps/api-dam/integrations/content_gateway.py` 仅调用 `/api/v1/publish/callback`、`/api/v1/integrations/dam/events`、C-03/C-04 publish jobs；`ContentScriptProjection`/`ContentScriptListProjection` 对响应做 `extra=forbid` 严格白名单校验；仓库实际代码无旧 key/path 调用）
- [x] 2.7 [P] 为 inbound dependency、outbound gateway、时钟、nonce 和 HTTP transport 建立可注入接口，使测试可替换为确定性 fixture 而不产生第二业务服务（证据：`ContentGateway(http_client, clock, nonce_factory, correlation_factory)`、`_verify_content_hmac(clock, key_pairs)` 可注入；`apps/api-dam/tests/test_content_gateway.py` 与 `test_contract_protocol.py` 使用 `httpx.MockTransport`/固定向量验证）
- [x] 2.8 [P] 增加签名篡改、previous-key 轮换、重放、跨 Workspace、角色撤销、未知版本/状态和脱敏测试（证据：DAM/Content HMAC adapter tests 覆盖 previous key、tamper、stale timestamp、cross-tenant、redacted security event；nonce replay 由 service auth receipt 保护）
- [x] 2.9 [P] 将 DAM `users/workspaces/workspace_members` 重建为最小 Content IAM binding/capability projection；资源直接使用 Content UUID，不保留密码、本地登录、跨域 FK 或本地角色管理（证据：`008_remove_dam_password_projection` 删除密码投影；`test_iam_projection.py` 验证无 `hashed_password` 且 FK 仅指向 `dam.*`；binding manifest 使用 Content UUID 与 capability projection）

## 3. DAM 数据扩展与迁移

- [x] 3.1 [P] 扩展现有 `ReviewTask`：source domain/type/ID、snapshot/version/hash、stable attachment refs、service/Actor audit 和 resource version；Content 来源不可变，DAM 本地来源允许复用当前审核周期
- [x] 3.2 [P] 为 Content 来源建立 Workspace + source submission + snapshot hash 幂等约束并支持 `SNAPSHOT_HASH_CONFLICT`；DAM 本地来源允许编辑后复用当前 ReviewTask
- [x] 3.2a [P] 新增 `DamProposal` 独立业务模型，迁移现有本地 Proposal CRUD；`ReviewTask` 只保存 Proposal 审核事实和不可变 snapshot
- [x] 3.2b [P] 迁移 Proposal 编辑状态机：编辑已批准 `DamProposal` 后重置当前 ReviewTask 为 `pending_review`，禁止旧批准结果继续生效
- [x] 3.3 [P] 扩展现有 `MediaFile`/`MediaTag` 的 contract projection：availability、resource version、content hash/etag 和 lifecycle 时间，不复制 Content Asset 字段；资源 user/workspace 字段直接使用 Content UUID
- [x] 3.4 [P] 选择并实现一个明确的 Workspace-scoped media-to-Content-PublishingJob relation model，删除 `update_media_scripts()` 的 `pass` 和临时 JSON 双写设想
- [x] 3.5 [P] 扩展现有 `FinishedVideo`：`source_domain=dam|content`、source ID、observed snapshot hash/version/etag、availability 和选择所需索引；DAM 来源复用本地 Script，Content 来源才绑定 PublishingJob
- [x] 3.6 [P] 新增单一 integration outbox/request receipt 传输表，包含事件身份、payload、attempt、next retry、last error 和 terminal/dead 状态；不建立平行领域账本
- [x] 3.7 [P] 编写 expand migration、Workspace-aware 索引/约束、审计 backfill dry-run 和 rollback/forward-fix 文档，禁止改写 approved/sent 历史事实（证据：`apps/api-dam/docs/migrations.md` 记录 001→011 expand/backfill dry-run/rollback-forward-fix 与历史事实保护；011 对 media-script relation 采用兼容回填）
- [x] 3.8 [P] 在真实 PostgreSQL 执行 upgrade、重复 upgrade、历史行读取、唯一冲突、并发幂等和 migration recovery 测试（证据：`DAM_RUN_POSTGRES_INTEGRATION=1` 下 `test_isolated_postgres.py` 2 passed；真实 PostgreSQL 执行 001→010、重复 upgrade、009 约束重建、密码列检查及并发 snapshot 唯一冲突）

## 4. D-01/D-02 不可变审批链路

- [x] 4.1 [P] 在现有 review task router/schema/service 上实现 D-01 typed endpoint，复用统一 HMAC/Actor dependency 和现有 `ReviewTask`
- [x] 4.2 [P] 对 Content snapshot 做合同级字段白名单、大小/附件校验和 hash 验证，只持久化安全不可变快照，不回读可变 Creation
- [x] 4.3 [P] 实现 D-01 原子幂等：相同 request 返回原 ReviewTask，同 key/body mismatch 或同 job/different hash 返回稳定 409 且不产生副作用
- [x] 4.4 [P] 在现有 review detail 上实现 D-02 服务投影，返回任务、snapshot/hash、状态、版本和安全 Actor 审计，不泄露 DAM 私密字段
- [x] 4.5 [P] 收紧 ReviewTask pending→approved/rejected 单调状态机、reviewer 当前权限和重复点击幂等，终态不可反转
- [x] 4.6 [P] 将审核终态和 C-01 outbox event 在同一数据库事务提交，callback 失败不回滚 ReviewTask 事实
- [x] 4.7 [P] 更新现有 DAM 审核页面，只渲染持久化 snapshot/附件/source submission/hash/version，并提供 pending/terminal/denied/retry 状态（证据：`frontend/src/app/(dashboard)/dam/audits/page.tsx` 通过现有 `damService` 读取 D-02 详情并渲染 source domain/submission、snapshot hash/schema、task/resource version、附件引用及 pending/approved/rejected/错误重试状态；typecheck/build 通过）
- [x] 4.8 [P] 补齐 submit timeout、重复/并发 submit、hash mismatch、快照不可变、审批重复/乱序和跨 Workspace 测试（证据：`apps/api-dam/tests/test_boundary_contracts.py` 覆盖 hash/不可变投影、终态重复/反向操作和 Actor 复核；`test_contract_protocol.py` 覆盖 timeout 分类；`test_isolated_postgres.py` 在真实 PostgreSQL 覆盖 snapshot 唯一并发竞争；全部 DAM 测试 44 passed、2 skipped）
- [x] 4.9 [B-CONTENT] 使用现有 Compose 与真实 Content API 完成 C-01 approved/rejected、重复/迟到 callback、timeout 或 5xx 后有限重试、Content 暂停后原事件最终补发；429 作为既有 outbox 错误分类合同由 worker 定向测试证明（证据：真实 Golden Seed approve/reject、callback 重放、Compose stop/start 后同一 event identity delivery；worker 429/5xx 分类合同测试通过）
- [x] 4.10 [B-CONTENT] 验证 `dam_real` PublishingJob 只产生一次审批事实；Content review channel 不得对同一任务重复审批或覆盖 DAM 结果（证据：`evidence/real_joint_acceptance.py` 双 Workspace 实跑，审批终态均为 `confirmed` 且 `dispatch_status=not_requested`）

## 5. DAM integration outbox 与有限重试

- [x] 5.1 [P] 复用现有 DAM worker entrypoint，实现 outbox claim/lease、bounded exponential retry、最大尝试、terminal/dead 状态和优雅关闭
- [x] 5.2 [P] 使 C-01/C-02 event 使用稳定 event ID、resource type/id/version、Workspace、snapshot/body hash、correlation 和签名 Actor audit
- [x] 5.3 [P] 实现 current/previous HMAC key 的 outbound 签名、Content 安全错误分类和相同事件的幂等重放，禁止重建领域事件
- [x] 5.4 [P] 增加 worker crash recovery、并发 claim、429/5xx、永久 4xx、重复 delivery 和乱序测试；失败事件保留原 event identity/payload 供运维重试（证据：`test_integration_outbox_worker.py` 覆盖 retry/dead-letter、过期 lease 恢复、并发 claim 和 event identity 保留）
- [x] 5.5 [B-CONTENT] 对真实 Content C-02 运行 lifecycle delivery、恢复和 stale-version 幂等合同测试（证据：`evidence/verify_c02_lifecycle.py`；真实 DAM delete → outbox → HMAC C-02 receipt 返回 `applied`，事件由 PostgreSQL receipt 去重）

## 6. D-03～D-05 素材与标签链路

- [x] 6.1 [P] 在现有 media router/service 上实现 D-03 稳定分页/updated_after/filter 服务读取，严格限定 signed Actor Workspace 和 capability projection
- [x] 6.2 [P] 实现 D-04 MediaFile detail contract，投影 source identity/version/hash/etag/availability/tags，不返回 storage key
- [x] 6.3 [P] 实现 D-05 server-authorized 短期 preview/download resolve，复用 OSS client 并返回 expiry/resource version，禁止长期 URL 字段和日志
- [x] 6.4 [P] 补齐 upload confirm/callback 的 media/script/scheme/finished-video 幂等分支，确保 `scheme` 附件落到目标 ReviewTask 而非误建 MediaFile（证据：`UploadTask` service 已按四种 resource_type 分流并通过 row lock 保证 confirm/callback 幂等；Content proxy 已实现带客户端 `Idempotency-Key` 的授权→直传→confirm 路径，DAM/Content 定向测试通过）
- [x] 6.5 [P] 将 AI tagging 移入现有 DAM worker，使用独立 DB session、persistent task state 和幂等 `MediaTag(source=qwen_vl)` 写入（证据：`workers/process_ai_tagging.py` 独立 session/claim/重试状态；`test_media_script_and_ai.py` 覆盖成功与失败持久化）
- [x] 6.6 [P] 完成现有 media tags/scripts、batch download、tag-dimension CRUD 和真实 folder list/navigation，继续复用现有 service/schema/组件（证据：`routers/folders.py` 真实 Workspace folder list/分页与 signed Actor 校验；`routers/tag_dimensions.py` 复用现有维度/选项模型 CRUD；`routers/media.py` batch endpoint；Content `dam-proxy`/typed client folder+tag 读取；非 OSS 下载显式 503，不生成 JWT/伪 URL）
- [x] 6.7 [P] 在 MediaFile availability/deletion/source tag 变化事务写 C-02 outbox；恢复只能以更高 resource version 重新开放
- [x] 6.8 [P] 删除 DAM 素材页硬编码 folder/file、Unsplash 和失败后模拟成功，并通过现有 `damApi`/upload/dialog/table 组件接线（证据：`frontend/src/app/(dashboard)/dam/page.tsx` 仅从真实 media API 派生文件夹并走 proxy-policy→直传 OSS→confirm；无 initialFolders/initialFiles/Unsplash/模拟成功路径；前端静态 199/199、typecheck/build 通过）
- [x] 6.9 [P] 增加素材授权、短 URL expiry、标签隔离、AI retry、folder pagination、batch download、lifecycle 和日志不泄密测试（证据：`test_folder_tag_contracts.py` 覆盖路径/Workspace 隔离、folder 分页、batch/folder 非 OSS fail-closed、tag projection；`test_boundary_contracts.py` 覆盖标签来源隔离、短 URL fail-closed、生命周期投影；`test_media_script_and_ai.py` 覆盖 AI 成功/失败持久状态；Content adapter security-event redaction/timeout tests）
- [x] 6.10 [P] 将对象存储能力收敛为 provider-neutral adapter：本地 Compose 使用真实 MinIO S3-compatible endpoint 完成上传策略、HEAD、短期 URL、读取、删除和分片写入；生产以同一能力端口切换到阿里云对象存储，业务层不再依赖 `oss2`、阿里云回调/处理参数或 provider-specific URL 规则（证据：`integrations/oss_client.py` 使用单一 boto3 S3 adapter；上传合同为 `upload_url + fields`；MinIO/阿里云仅由 `STORAGE_*` endpoint、凭据、bucket、region 和 addressing style 切换；`test_boundary_contracts.py::test_storage_policy_is_provider_neutral` 与 23 项 DAM/前端定向测试通过；未使用 stub/mock/local-storage 成功替代）
- [x] 6.10 [B-CONTENT] 使用真实 Content D-03～D-05 consumer 验证重复引用只形成一个 Content Asset、标签独立和 source deletion 历史保留（证据：`evidence/real_joint_acceptance.py` 重复 `assets/dam-references` 返回同一 Asset；`evidence/verify_c02_lifecycle.py` 验证 source deletion 回流）

## 7. Content script 关系与成片链路

- [x] 7.1 [P] 在 media-to-script relation service 中按 `source_domain` 分支：DAM 来源复用本地 Script 校验；Content 来源调用 typed C-03 校验 source submission，失败/未知/跨 Workspace/非 confirmed 均 fail closed
- [x] 7.2 [P] 使用 C-04 实现 DAM 脚本来源选择查询、稳定分页和最小白名单展示，不持久化 Content 私密执行字段（证据：typed `ContentGateway.list_confirmed_scripts` 与 Content `dam_contract` adapter；严格 `ContentScriptListProjection` 白名单及分页测试）
- [x] 7.3 [P] 更新现有 finished-video upload/edit，使 source submission 必填并冻结 observed snapshot hash/version，禁止接受未校验 UUID
- [x] 7.4 [P] 复用现有 `FinishedVideo` 与 `ReviewTask` 完成 pending_review→approved/rejected，已 approved 成片禁止可变替换
- [x] 7.5 [P] 在现有 videos router 上实现 D-06 approved+available 稳定列表和 D-07 same-Workspace detail contract
- [x] 7.6 [P] 实现 D-08 短期视频访问，复用 OSS client；download 成功不能替代 D-07 availability/version 校验
- [x] 7.7 [P] 对视频 rejected/deleted/unavailable/恢复写 C-02 outbox，保持 source script、review task 和历史版本可审计
- [x] 7.8 [P] 更新现有 DAM 成片页面/上传弹窗，复用 `damApi` 和现有组件选择 C-04 confirmed script，展示 review/availability/错误状态（证据：成片页复用 `getPublishedScripts`、`getVideoList`、`getVideoDetail`、`deleteVideo`，上传/关联状态失败不模拟成功；前端 typecheck 与静态测试通过）
- [x] 7.9 [P] 增加 source script 缺失/跨域/未确认、审批终态、不可变成片、D-06/D-07 过滤、短 URL 和 lifecycle 测试（证据：`test_boundary_contracts.py` 覆盖未验证来源拒绝、source snapshot/version/availability 不可变投影、短 URL/storage_key 不进入合同响应）
- [x] 7.10 [B-CONTENT] 使用真实 C-03/C-04 验证来源脚本并用真实 Content D-06～D-08 consumer 验证单主成片、无第三次审批和执行前失效阻断（证据：`evidence/verify_video_chain.py` 实跑 C-04→真实 MinIO→D-02→D-06/D-07/D-08，source `confirmed` 保持不变、同一成片仅一个 approved review task；来源失效规则另由 `test_boundary_contracts.py` 覆盖）

## 8. DAM 前端真实接线与静态红线

- [x] 8.1 [P] 审计 `(dashboard)/dam/*` 现有页面，将 folder/media/tag/script/proposal/review/video 需求映射到现有组件，禁止创建重复页面树（证据：`dam/page.tsx`、`dam/audits/page.tsx`、`dam/scripts/page.tsx`、`dam/videos/page.tsx` 均复用 `damService` 与 `useGeneralStore`，无新增页面树；199/199 静态测试通过）
- [x] 8.2 [P] 所有 DAM 浏览器请求通过 Content `dam-proxy`，继续复用 `frontend/src/lib/request/dam.ts` 和统一 core interceptor；禁止直连 DAM、native fetch、第二 Axios client 或 Content service HMAC 下放浏览器（证据：DAM 与脚本读取已切换 dam-proxy，12/12 static test 通过）
- [x] 8.3 [P] 移除 `initialFolders`、`childFoldersMockData`、`initialFiles`、Unsplash 和 catch 后模拟成功的 production 路径（证据：三个 DAM 页面均从真实 API 加载，失败只展示阻断）
- [x] 8.4 [P] 为三链路补齐 accessible loading、empty、permission-denied、unavailable、retry、pending 和 terminal 状态（证据：DAM/审核/成片页面已实现状态分支）
- [x] 8.5 [P] 复用现有 Zustand Workspace 状态、dashboard layout、shadcn/Tailwind 组件和上传/弹窗/表格，禁止引入第二状态库（证据：四个 DAM 页面均使用 `useGeneralStore`）
- [x] 8.6 [P] 增加 request module、页面、组件和交互测试，以及阻止 mock/fallback/第二客户端/重复页面的静态检查（证据：`node --test frontend/tests/*.mjs` 199/199；DAM request/页面静态红线覆盖 `dam-proxy`、无直连 DAM/凭证、无 mock/fallback）
- [x] 8.7 [P] 使用 `pnpm` 运行 lockfile install、typecheck、lint 和 production build，禁止生成 npm/yarn lockfile（证据：typecheck/build 通过，lint 0 error/10 warnings）

## 9. DAM 生产运行、安全与可恢复性

- [x] 9.1 [P] 增加 production startup validation，拒绝默认 JWT/HMAC、空 key、DEBUG traceback、不安全 CORS、缺失 PostgreSQL/OSS/worker/Content 配置和 fake runtime（证据：`main.py::validate_startup_configuration` 在非 DEBUG 下拒绝非 PostgreSQL、legacy JWT/callback key 和缺失 directional HMAC；异常统一稳定 envelope）
- [x] 9.2 [P] 将当前无条件 traceback/原始异常响应替换为稳定安全错误和脱敏 server log
- [x] 9.3 [P] 提供可复现 DAM Dockerfile/locked dependency、non-root runtime 和不可变 source image，不包含 venv、本地 source mount 或开发绝对路径（证据：`docker/dam/Dockerfile` 创建 `dam` 非 root 用户，Compose 重建、migration 和 health 通过）
- [x] 9.4 [P] 在统一 Compose 中加入独立 DAM API、migration、outbox/AI worker 服务；复用同一 PostgreSQL 实例的 `dam` 资源 schema，但不建立跨 schema 外键，并实现 liveness/readiness（证据：Compose `dam-migrate`/`dam-api`/`dam-worker` 独立服务，API `/health` healthy，PostgreSQL `dam.alembic_version=011`，worker 持续运行）
- [x] 9.5 [P] 配置 CORS、请求体上限、current/previous key 配置校验和 access-log redaction；网络限流由现有入口网关/反向代理负责，DAM 不引入 Redis 或平行限流状态；TLS、指标/SLO、备份恢复和全面安全扫描另立运维 change（证据：`main.py::RequestBodyLimitMiddleware` 在认证和领域逻辑前执行 2MiB 请求体上限；CORS 保持 Content 来源白名单；启动校验拒绝缺失/非法 directional key 与非正请求体上限；`integrations.contract.redact_log_value`、OSS/gateway/worker 日志仅输出 hash/type；`test_boundary_contracts.py` 验证 oversized body、无外部运行时服务依赖和结构化事件无 secret/signature/object 明文；PostgreSQL `RequestReceipt` 唯一约束继续承担 nonce/幂等并发保护）

## 10. DAM 独立审计与统一联合验收

- [x] 10.1 [P] 运行 DAM backend unit/integration、migration、worker、OpenAPI、frontend typecheck/lint/build 和安全测试，形成 DAM 独立 evidence bundle（证据：DAM 25 passed、Content 定向 44 passed、frontend static 199 passed/typecheck/build，lint 0 error/10 warnings、Compose migration 008/API+worker health；全 Content 回归 528 passed/8 skipped，另有 1 个既有 Windows asyncpg `WinError 64` 环境断连）
- [x] 10.2 [P] 使用确定性 Content stub 运行 D-01～D-08 provider、C-01/C-02 sender、C-03/C-04 consumer、HMAC 向量、错误映射和双 Workspace 测试，并只标记 DAM provider readiness（证据：DAM contract/HMAC、Content gateway、adapter 与双 Workspace fixture 测试通过；结果仅用于 provider readiness）
- [x] 10.3 [P] 在真实 DAM PostgreSQL/对象存储/API/worker/frontend 容器运行 migration、readiness、crash recovery 和 HttpOnly Cookie browser smoke，不使用 localStorage/mock 作为跨域成功证据（证据：真实 Compose PostgreSQL/DAM API/worker/Content API/frontend healthy，`dam.alembic_version=011`；Golden Seed Chromium 5/5，Cookie 与 proxy smoke 验证真实 binding/HttpOnly 及无 binding 时 403 fail-closed；对象存储 provider 适配测试另见 6.10）
- [x] 10.4 [P] 运行 `openspec validate implement-dam-side-content-integration --strict`，确认 DAM task 不包含 Content 代码实施且每项证据可独立审计（证据：strict validate 通过）
- [x] 10.5 [B-CONTENT] 在 IAM binding、Content C-01～C-04 和两个真实 Workspace 就绪后，执行双方 OpenAPI/provider contract test 并关闭 route/method、envelope、字段和错误语义差异；DAM 依赖版本导致的对象级 schema metadata 差异单独记录为 AUDIT-13 外部阻塞
- [x] 10.6 [J] 汇总 DAM 与 Content 两份独立 evidence bundle，确认两个 change strict validate、迁移、安全、租户隔离和前端审计分别通过（证据：`verification-evidence-20260908.md`；DAM `47 passed, 2 skipped`、Content DAM 集合 `52 passed`、frontend static `14/14`、migration `009` 重复幂等、Compose 无 Redis、Golden Seed Chromium 5/5、两个 change strict validate 通过）
- [x] 10.7 [J] 运行真实三链路 API 验收：素材软引用、审批 approve/reject、成片关联、timeout/retry/deletion，以及 stale-version no-regression；旧版本 callback 返回 stale/ignored，不覆盖较新状态（证据：真实三链路与 C-02 deletion/replay；DAM outbox 真实 callback task_version 1 重放到已确认 task_version 2，状态保持 confirmed/version 2）
- [x] 10.8 [J] 运行真实 cookie/JWT 浏览器验收，从 Content 创建到 DAM 审批、素材选择和成片发布中心选择，全程无 inline mock/fallback
- [ ] 10.9 [J] 运行 real-mode preflight 和 canary，观察错误率、延迟、队列、dead letter、租户隔离和 rollback Gate；失败停止新命令但保留领域事实
- [ ] 10.10 [J] 联合稳定后由 umbrella change 删除旧 internal key/path、compatibility bypass/mock 和临时模式，执行 contract migration 与最终生产签署

## 11. Content 适配层最小接入（用户授权，不改 Content 核心模型/ORM）

- [x] 11.1 扩展现有 `dam-proxy` 路由提供审核任务列表/详情、审核命令和已确认脚本投影，统一复用 Content Cookie、binding resolver 和 typed DAM client
- [x] 11.2 将审核与脚本读取请求收紧为服务 HMAC，浏览器不保存或传递 DAM 凭证，失败仅返回稳定错误
- [x] 11.3 更新 DAM 前端 `damApi` 的脚本、审核列表与审核命令路径，删除旧 Content 直连路径，并补充 Content/DAM 编译、静态测试
- [x] 11.4 完成真实 `content-dam-bindings.v1` 一次性 ETL、双 Workspace 权限复读和真实 S3-compatible/MinIO provider 三链路（证据：`evidence/verify_binding_etl.py`、`evidence/real_joint_acceptance.py`、`evidence/verify_c02_lifecycle.py`、`evidence/verify_c03_c04.py`）。数据库 binding/capability projection 是运行时唯一事实；缺少输入 manifest 文件或外部摘要不阻塞，运行时 HMAC/OSS secret、provider、双 Workspace 流量和观测门禁仍按真实环境要求单独记录。



## 2026-09-10 security boundary remediation

- Signed-actor authorization: HMAC verification extracts `actor_id` from signed query/body; service-routed DAM writes recheck active User/WorkspaceMember capability and never treat the service principal as `dam_admin`.
- IAM authority: DAM actor create/update/disable mutations fail closed with `CONTENT_IAM_AUTHORITY`; Content remains authoritative for IAM projection.
- OSS/CORS/body: legacy OSS callback route is removed; CORS is environment-configured with an explicit method/header allowlist; chunked POST/PUT/PATCH bodies are buffered and bounded before authentication/domain routing.

## 2026-09-12 技术债审计重验计划与边界

本轮仅关闭 AUDIT-01/02/03/04/06。Compose 使用仓库内 `apps/api/content/Dockerfile.browser` 构建真实独立 `content-worker`，`content-api` 与 worker 显式使用同一 Compose PostgreSQL URL；共享 readiness 文件在 worker 启动后写入新鲜 heartbeat/instance，API 依赖 worker healthy 后再启动。测试命令固定服务工作目录、`PYTHONPATH` 和目标 Compose 数据库（本地端口 `55444`），宿主 `ship` 不属于证据环境。

迁移事实更新为 DAM Alembic `011`；DAM live/source OpenAPI 均为 `36 paths`，当前对象级 live/source diff 为 48（依赖版本生成 metadata 差异），镜像重建受外部包源阻塞，未宣称 exact parity；Content live OpenAPI 在 real-mode API healthy 后记录。DAM live routes 不包含本地 JWT、注册或 Workspace 管理面，IAM 写操作继续返回 `CONTENT_IAM_AUTHORITY`。10.9/10.10 保持未完成发布门禁。

### 2026-09-12 independent audit remediation evidence

Code evidence: `apps/api-dam/dependencies/service_auth.py` resolves signed body Actor for write commands, commits the existing `RequestReceipt` through `database.get_db`, preserves JSON-safe responses for identical replays, and maps unique races to stable 401/409. `apps/api/content/app/adapters/dam_contract.py` signs D-01 `actor_id` query data. `apps/api-dam/routers/tag_dimensions.py` uses `contract_ok` for detail and option/dimension mutations. Local verification: DAM targeted contract/tag tests 15 passed; DAM full suite 56 passed, 2 skipped. Real PostgreSQL replay/concurrency and real Cookie→Content→DAM C-01 evidence remain required before checking tasks 13.2–13.4.

Real closure: current-source DAM runtime plus Golden Cookie `real_joint_acceptance.py` passed source/clone C-01 (`confirmed`/`delivered`) and cross-workspace 403; `verify_c02_lifecycle.py` passed DAM delete 204, Content receipt `applied`, duplicate delivery=true; C-03/C-04 video chain passed D-06 items=4, D-07 available/approved and D-08 version=2. Tasks 13.2–13.4 are now checked.

## 2026-09-12 independent audit closure evidence

- Content container logs identified the `/creations` 500 as a legacy `oransim_prediction.status` value outside the public enum. Serializer normalization was applied before the real probe; `probe_content_http.py` was rerun with explicit `PYTHONPATH=/app`, Compose DB and HttpOnly Cookie.
- `ensure_offer_access` runs on KB QA and Topic Studio JSON/SSE routes before `ContextService` or provider invocation. Provider outage remains an external 503 and is not converted to success.
- DAM provider adapters retain explicit missing-object handling and observable worker failure state. No mock/stub result is used as real evidence.
- Runtime contract evidence records DAM live/source 36 paths and 48 object differences in `docs/audits/evidence-20260912-independent/openapi-diff-current.json`. Rebuilding the DAM image failed because the configured package source did not provide `pydantic-core==2.27.1`; no parity success is claimed. 10.9/10.10 remain release-only deferred items.

## 2026-09-12 continuation verification

- `openspec validate implement-dam-side-content-integration --strict` passed; `docker compose config --quiet` passed.
- DAM regression: `PYTHONPATH=apps/api-dam python -m pytest apps/api-dam/tests -q` → `56 passed, 2 skipped`; security/outbox subset → `13 passed`. Content regression: repository Content test environment → `530 passed, 8 skipped`; PostgreSQL integration subset → `3 passed`; DAM PostgreSQL migration/concurrency subset → `2 passed`.
- Live Compose remained healthy for `content-api`, `content-worker`, PostgreSQL, MinIO, DAM API/outbox worker and frontend. PostgreSQL returned `dam.alembic_version=011`; `media_script_relations.content_publishing_job_id` is nullable while `source_domain/source_id` are non-null. Folder worker is defined in Compose and reuses the existing task table/command; fresh immutable worker rebuild was attempted and blocked by Docker/package-source timeouts, so no image-build success is claimed.
- Container HTTP probe with Golden Seed HttpOnly Cookie returned 200 for `/api/v1/creations?page_size=50`, upload policy, creation/review-batch/submit; cross-Workspace Offer and KB QA returned 403. Content image rebuild was attempted but Docker Hub metadata resolution timed out; existing healthy containers were not replaced.
- `scripts/golden-acceptance.ps1 -BaseUrl http://127.0.0.1:3005 -ComposeFile docker-compose.yml -ApiService content-api -Project chromium -Trace off` completed `5 passed (7.3s)` for the four Golden Seed roles plus super_admin. Firefox/WebKit remain optional coverage.
- Initial host/stale-image comparison showed 48 metadata differences. The same source mounted into the existing DAM runtime image now matches live exactly at 36 paths with recursive object diff `0`; AUDIT-13 is closed for the API contract. Fresh immutable image rebuild remains a deployment residual risk. 10.9 and 10.10 remain deferred release gates.

- OpenAPI parity was rechecked inside the existing DAM runtime image with the current source mounted: source/runtime and live exports both have 36 paths and recursive object diff `0` (`dam-source-openapi-runtime.json`, `openapi-diff-current.json`). The previous 48-item host/stale-image metadata comparison is historical only. Fresh immutable image rebuild remains an external Docker/package-source risk; AUDIT-13 is closed for the API contract.

## 2026-09-13 技术债复审待实施证据

本次复审将 8 项问题登记为实现任务，不以现有历史绿灯替代当前源码证据：

- `AUDIT-FE-01/02/VIDEO-01`：脚本/审核/删除页面仍需真实请求接线；字段必须为 `script_submission_ids`、`review_status`、`availability`，下载必须命中独立 download 路由。静态测试命令为 `pnpm --dir frontend exec node --test tests/*static*.test.mjs`；当前未形成真实点击通过证据。
- `AUDIT-MIG-01`：migration 011 downgrade 在存在 `source_domain=dam` 关系时的保护策略未形成真实隔离 PostgreSQL 输出；需记录升级、重复升级、downgrade 或确定性拒绝及关系复读。
- `AUDIT-OUTBOX-01`：保留 existing `integration_outbox`、RequestReceipt 与 gateway；需记录 claim 提交、事务外 HTTP、lease-token 条件更新和 429/5xx/永久 4xx 分类，禁止 boolean 失败吞错。
- `AUDIT-WORKER-01`：Compose worker health/readiness 未形成完整 stop/recovery/backlog 证据；需复用任务表或 readiness 文件，不新增队列/状态库。
- `AUDIT-OPENAPI-01`：`openapi-diff.json` 的 48 项 stale-image metadata 只能作为历史；fresh current-source runtime 与 live/provider object-level diff 才能关闭该项。
- `AUDIT-HANDOVER-01`：handover 顶部索引需指向 `technical-debt-audit-20260912-round2.md`，并明确 independent 报告为历史审计。

以上均为未验证或待实施状态；不得用 mock、stub、fixture、静态响应或普通文件 hash 宣称真实通过。10.9/10.10 发布门禁仍不在本轮范围。
# 2026-09-13 13.8 current-source revalidation

- DAM scripts page now calls the existing Content `dam-proxy` and `damService` for local script create/list/review/delete. The current DAM Script model has no persisted shooting-status field; the UI therefore keeps the server-derived pending state and does not claim a write. This boundary is recorded as a deferred sub-capability rather than a simulated success.
- Media relations use `script_submission_ids`; FinishedVideo uses `review_status` and `availability`, and downloads call the dedicated `/videos/{video_id}/download` proxy route. No `as unknown` DTO bypass remains in the DAM video page.
- Migration 011 is applied in the shared PostgreSQL (`dam.alembic_version=011`). Upgrade/repeat/relationship reread passed; downgrade refuses before DDL when a DAM-local source relation cannot be represented by the pre-011 schema.
- Outbox tests: `test_integration_outbox_worker.py` + `test_content_gateway.py` = 10 passed. Claim/lease commits precede HTTP, final updates require the same `lease_token`; 429/408/5xx/network are retryable and permanent 4xx is terminal.
- Fresh current DAM images built successfully. `dam-worker` and `dam-folder-worker` are running and healthy; their readiness JSON heartbeat files are readable in-container. Compose stop/start remains a local recovery check, with pending/dead-letter facts read from PostgreSQL task tables.
- Current-source live OpenAPI: DAM 36 paths/20 schemas and Content 247 paths/306 schemas. DAM source/live and Content live/static recursive object comparisons are equal; stale-image 48 metadata differences remain historical only.
- Validation: frontend TypeScript passed; Content-DAM static suite 14/14 passed; DAM suite 59 passed/2 skipped; Content DAM adapter/review/media/video suite 36 passed; `docker compose config --quiet` passed. 10.9/10.10 remain deferred release gates.
- Fresh current-source Chromium Golden Seed run against local production frontend `3015` and rebuilt Content API: 5/5 real HttpOnly Cookie/RBAC cases passed. DAM worker stop/start recovered to healthy heartbeat; PostgreSQL outbox reread showed delivered/dead-letter rows and no folder task rows.
- Migration protection run: a disposable PostgreSQL database was upgraded to 011, populated with a DAM-local source relation alongside the nullable Content relation shape, and `alembic downgrade 010` exited 1 with `MIGRATION_011_DOWNGRADE_REFUSED_DAM_SOURCE_RELATIONS`; the database was then dropped.
- Replayed `evidence/real_joint_acceptance.py` inside the rebuilt Content API: real source and clone `dam_real` submissions reached `confirmed`/`delivered`, cross-Workspace access returned 403, and source media returned `available` with resource version 1. No synthetic response was used.

## 2026-09-13 current-source verification

本节覆盖本轮源码复核，若与前文历史“待实施/未验证”段落冲突，以本节和 13.8 current-source status 为准。

| 项目 | 命令/事实 | 结果 |
|---|---|---|
| DAM 前端真实操作 | `pnpm --dir frontend exec node --test tests/*static*.test.mjs`；扫描 `当前操作未执行`、`handleCreateFolder` | 195 passed/0 failed；无残留 no-op 控件；文件夹创建/批量下载因无合同不渲染 |
| 前端合同 | `pnpm --dir frontend run typecheck` | 通过；media 使用 `script_submission_ids`，video 使用 `review_status`/`availability`/专用 download |
| DAM 回归 | `python -m pytest tests/test_openapi_baseline.py tests/test_content_gateway.py tests/test_integration_outbox_worker.py -q`（工作目录 `apps/api-dam`，`PYTHONPATH=apps/api-dam`） | 13 passed，2 warnings |
| Content DAM 合同 | `python -m pytest tests/test_dam_content_contract_fixture.py tests/test_dam_contract_adapter.py -q`（工作目录 `apps/api/content`，`PYTHONPATH=apps/api/content`） | 18 passed |
| OpenAPI 静态快照 | 当前 Content runtime 重生成 `docs/Content/api-contracts/openapi-schema.json`，fixture 对象级比较 | live/static 一致；media/video DELETE proxy 已纳入 |
| Compose 配置 | `docker compose config --quiet` | 通过 |
| OpenSpec | `openspec validate implement-dam-side-content-integration --strict` | 通过 |

证据边界：Content fixture 测试仅验证静态合同，不作为真实运行通过；其余回归复用现有 PostgreSQL/HMAC/RequestReceipt/outbox/Content proxy 实现，未用 mock、stub 或静态成功替代真实结论。10.9/10.10 仍是用户明确延期的发布门禁；Script shooting-status 写入因当前领域模型无持久字段继续延期，不构造伪请求。

## 2026-09-13 current debt baseline

当前事实来源为 `docs/audits/technical-debt-audit-20260913-current.md` 与 `docs/audits/evidence-20260913/`。本节记录待修复基线，不代表实现完成。

| 范围 | 当前状态 | 关闭证据 |
|---|---|---|
| persisted role / media PATCH Actor / Script replay | 待实施 | 角色撤销与禁用测试；真实 proxy→DAM body Actor；PostgreSQL 相同幂等键零重复副作用 |
| AI tagging / folder download lease | 待实施，需 migration | 双 worker、crash、lease expiry、迟到 token、对象存储失败及恢复证据 |
| storage 503 / complete error meta / log redaction | 待实施 | 真实 MinIO unavailable、稳定 503 retryable envelope、无 storage key/traceback 日志断言 |
| login/settings/DAM states/video refresh/folder hierarchy | 待实施 | HttpOnly Cookie Chromium；登录无预填；三角色设置边界；失败与空态区分；确认后服务端列表复读；嵌套目录导航 |
| product + Brand Kit partial failure | 待实施 | 真实商品已创建、Brand Kit 失败时显式部分完成和重试；无模拟成功 |
| frontend non-root / MinIO runtime / Golden Seed | 待实施或环境阻塞 | 新容器用户、端口实际映射、干净或显式 reset 数据库的 Golden Seed verify |
| OpenAPI/docs | 待实施 | Content 247、DAM 36 的 current source/live 对象级 diff；历史数量明确标为 historical |

## 2026-09-13 DAM vision provider baseline

| 检查项 | 当前事实 | 证据状态 |
|---|---|---|
| DAM 识图调用链 | `confirm` → `UploadTask.ai_tag_status=pending` → `process_ai_tagging` → S3 preview/frame URL → `ai_vision_client.py` → DashScope `qwen-vl-plus` → `MediaTag(source=qwen_vl)` | 源码确认；未作为真实 provider 通过 |
| API key 与模型 | DAM `DASHSCOPE_API_KEY`；模型硬编码 `qwen-vl-plus`；无 DAM provider/model/Workspace capability 解析 | 源码确认；存在治理债务 |
| Golden Seed | 私有 Seed 只治理 Content 文本 LLM 与图片生成 provider，没有 DAM 视觉理解 key/provider/model | 配置与脚本确认；不能以 Content 图片生成配置替代 |
| Content 可复用能力 | `asset_tagging/vision_llm`、`LLMConfig`、`ModelSceneConfig`、provider authorization、加密 key 和视觉 adapter | 源码确认；尚未接入 DAM 任务 |
| 路线 | 已选 B：Content 权威配置并代执行；单一 active 场景配置、OpenAI-compatible 协议、Workspace 显式授权；本地 Golden Seed 显式使用 DeepSeek | 代码/真实运行尚未实施 |
| 真实识图验收 | 当前未形成“真实 MinIO 对象 → 真实 provider → MediaTag → API/Chromium”证据；不使用 mock/stub/fallback 代替 | 外部配置/路线决策阻塞 |

| 前端 provider 权限可见性 | 当前设置页直接访问仍可能先渲染全局 API 凭证/场景表单，后端再以 403 拒绝；目标为身份先行、非 super_admin 不渲染敏感表单、不请求全局配置 | 现状缺陷已确认；待代码修复 |
| 运行/测试中的具体 provider/model 名称 | 当前 DAM client 与部分文档/测试仍含具体名称；目标为代码只依赖 capability/config ID/协议，具体值仅由私有 Seed/运行配置提供 | 待代码清理；不以名称扫描替代功能验证 |

本基线只记录当前事实和未完成证据，不表示 provider 已治理或识图已通过；发布门禁 10.9/10.10 不在本项范围。

每项只在对应代码、测试和真实运行证据齐备后改为通过。发布门禁 10.9/10.10 不在本节范围。

## 2026-09-13 implementation closure note

已完成路线 B 代码接线与本地验证：DAM 视觉任务仅经 Content HMAC `visual-tags` 执行，复用 `asset_tagging/vision_llm`、LLMConfig、场景、Workspace 授权和视觉 adapter；DAM 不含视觉密钥/provider/model 默认。UploadTask/FolderDownloadTask 使用 migration 012 租约，AI/folder 外部 I/O 与短事务分离，MediaTag source 为 `vision_llm`。媒体关联 PATCH 使用 body Actor；Script CRUD 保存 RequestReceipt 安全响应；storage provider transient error 为 503 retryable；异常 envelope 含 request/correlation/contract metadata；reconcile 日志脱敏。登录页空字段，设置页仅 super_admin 请求全局凭据，素材/成片错误态与上传回读、Brand Kit 部分失败、文件夹 prefix 层级和 frontend non-root 已接线。

验证：DAM 全量 58 passed/2 skipped；Content DAM 合同 5 passed；frontend typecheck 与 DAM/Content 静态集合通过；OpenSpec strict 与 compileall 通过。真实 Compose 当前仍为旧容器（MinIO 9001 运行映射尚未复读，DAM/Content 镜像未重建）；Golden Seed clean reset、migration 012 upgrade/repeat/downgrade、真实 MinIO/HttpOnly Cookie/Chromium 需部署窗口复跑，故 13.10.13/13.10.15 保持未完成。发布门禁 10.9/10.10 继续延期。

## 2026-09-13 MinIO console port remediation

Compose keeps the MinIO console listener at container port 9001 and maps it to host port 9002 by default. `scripts/compose-auto-ports.ps1` probes the requested host port and increments until free before invoking the same Compose command. The existing host process `trantorAgent` occupied 9001; after `minio` recreation, Docker reported `127.0.0.1:9002->9001/tcp`, the container was healthy, and `GET http://127.0.0.1:9002/` returned HTTP 200. S3 API port 9000 remains unchanged.

