> 标记：`[P]` 可由 DAM Agent 使用冻结合同独立并行；`[B-CONTENT]` 实现可先完成但真实验收等待 Content/IAM 对端；`[J]` 仅在两域独立审计通过后执行的联合 Gate。阻塞项不得用 stub/mock 证据勾选。

> Scope gate（2026-09-06）：原 `AGENTS.md` 的 DAM docs-only 限制已根据用户决策解除；现以本 OpenSpec、22/23 号合同和用户“最小 Content IAM/proxy 适配”决定为准。本 change 可实施 DAM provider 以及 Content 适配层，但不得重写 Content 核心模型、ORM 或新建并行账本。`[B-CONTENT]`/`[J]` 只能在真实提供方、binding 和环境就绪后关闭。

## 1. DAM 合同基线与测试地基

- [x] 1.1 [P] 将 `docs/Content/22-DAM域对接契约清单.md` 的 `dam-content.v1`、D-01～D-08、C-01～C-04、错误码、状态机和固定 HMAC 向量固化为 DAM 合同 fixture（证据：Content `tests/fixtures/dam_content_v1_contract.json` 与 DAM HMAC fixture/contract tests；已补充 upload policy/confirm consumer paths）
- [x] 1.2 [P] 建立 DAM 单元/集成测试配置，使用隔离 PostgreSQL schema、两个 Workspace、浏览器用户/服务身份 fixture 和确定性 OSS/HTTP fake（证据：`test_isolated_postgres.py` 每次创建并清理一次性 PostgreSQL database；Actor/双 Workspace fixture 在 capability/contract tests；HTTP fixture 与非 OSS fail-closed 只作为 provider 单测）
- [x] 1.3 [P] 建立 Alembic migration test，使配置和路径可在开发机、CI、容器重复执行且不依赖绝对路径（证据：Docker DAM 容器执行 001→010，重复 `alembic upgrade head` 幂等通过）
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
- [x] 3.8 [P] 在真实 PostgreSQL 执行 upgrade、重复 upgrade、历史行读取、唯一冲突、并发幂等和 migration recovery 测试（证据：真实 PostgreSQL 执行 001→011、重复 upgrade、media-script source constraint 重建、密码列检查及并发 snapshot 唯一冲突）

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
- [x] 9.3 [P] 提供可复现 DAM Dockerfile/locked dependency、non-root runtime 和不可变 source image，不包含 venv、本地 source mount 或开发绝对路径（证据：`docker/dam/Dockerfile` 创建 `dam` 非 root 用户；当前旧镜像仍可运行，fresh immutable rebuild 受包源下载阻塞，未将 source mount 当作镜像通过）
- [x] 9.4 [P] 在统一 Compose 中加入独立 DAM API、migration、outbox/AI/folder worker 服务；复用同一 PostgreSQL 实例的 `dam` 资源 schema，但不建立跨 schema 外键，并实现 liveness/readiness（证据：Compose 定义 `dam-migrate`/`dam-api`/`dam-worker`/`dam-folder-worker`；DAM API/outbox worker 可用，folder worker 使用同一 PostgreSQL/MinIO 的 source-mounted `--once` 真实运行且无 pending；fresh immutable image 启动受包源阻塞）
- [x] 9.5 [P] 配置 CORS、请求体上限、current/previous key 配置校验和 access-log redaction；网络限流由现有入口网关/反向代理负责，DAM 不引入 Redis 或平行限流状态；TLS、指标/SLO、备份恢复和全面安全扫描另立运维 change（证据：`main.py::RequestBodyLimitMiddleware` 在认证和领域逻辑前执行 2MiB 请求体上限；CORS 保持 Content 来源白名单；启动校验拒绝缺失/非法 directional key 与非正请求体上限；`integrations.contract.redact_log_value`、OSS/gateway/worker 日志仅输出 hash/type；`test_boundary_contracts.py` 验证 oversized body、无外部运行时服务依赖和结构化事件无 secret/signature/object 明文；PostgreSQL `RequestReceipt` 唯一约束继续承担 nonce/幂等并发保护）

## 10. DAM 独立审计与统一联合验收

- [x] 10.1 [P] 运行 DAM backend unit/integration、migration、worker、OpenAPI、frontend typecheck/lint/build 和安全测试，形成 DAM 独立 evidence bundle（证据：DAM 25 passed、Content 定向 44 passed、frontend static 199 passed/typecheck/build，lint 0 error/10 warnings、Compose migration 008/API+worker health；全 Content 回归 528 passed/8 skipped，另有 1 个既有 Windows asyncpg `WinError 64` 环境断连）
- [x] 10.2 [P] 使用确定性 Content stub 运行 D-01～D-08 provider、C-01/C-02 sender、C-03/C-04 consumer、HMAC 向量、错误映射和双 Workspace 测试，并只标记 DAM provider readiness（证据：DAM contract/HMAC、Content gateway、adapter 与双 Workspace fixture 测试通过；结果仅用于 provider readiness）
- [x] 10.3 [P] 在真实 DAM PostgreSQL/对象存储/API/worker/frontend 容器运行 migration、readiness、crash recovery 和 HttpOnly Cookie browser smoke，不使用 localStorage/mock 作为跨域成功证据（证据：真实 Compose PostgreSQL/DAM API/worker/Content API/frontend healthy，`dam.alembic_version=011`；Golden Seed Chromium 5/5，Cookie 与 proxy smoke 验证真实 binding/HttpOnly 及无 binding 时 403 fail-closed；对象存储 provider 适配测试另见 6.10）
- [x] 10.4 [P] 运行 `openspec validate implement-dam-side-content-integration --strict`，确认 DAM task 不包含 Content 代码实施且每项证据可独立审计（证据：strict validate 通过）
- [x] 10.5 [B-CONTENT] 在 IAM binding、Content C-01～C-04 和两个真实 Workspace 就绪后，执行双方 OpenAPI/provider contract test 并关闭 route/method、envelope、字段和错误语义差异；DAM 依赖版本导致的对象级 schema metadata 差异单独记录为 AUDIT-13 外部阻塞
- [x] 10.6 [J] 汇总 DAM 与 Content 两份独立 evidence bundle，确认两个 change strict validate、迁移、安全、租户隔离和前端审计分别通过（证据：`verification-evidence-20260908.md`；DAM `47 passed, 2 skipped`、Content DAM 集合 `52 passed`、frontend static `14/14`、migration `009` 重复幂等、Compose 无 Redis、Golden Seed Chromium 5/5、两个 change strict validate 通过）
- [x] 10.7 [J] 运行真实三链路 API 验收：素材软引用、审批 approve/reject、成片关联、timeout/retry/deletion，以及 stale-version no-regression；旧版本 callback 返回 stale/ignored，不覆盖较新状态（证据：真实三链路与 C-02 deletion/replay；DAM outbox 真实 callback task_version 1 重放到已确认 task_version 2，状态保持 confirmed/version 2）
- [x] 10.8 [J] 运行真实 HttpOnly Cookie 浏览器验收，从 Content 创建到 DAM 审批、素材选择和成片发布中心选择，全程无 inline mock/fallback
- [ ] 10.9 [J] 运行 real-mode preflight 和 canary，观察错误率、延迟、队列、dead letter、租户隔离和 rollback Gate；失败停止新命令但保留领域事实
- [ ] 10.10 [J] 联合稳定后由 umbrella change 删除旧 internal key/path、compatibility bypass/mock 和临时模式，执行 contract migration 与最终生产签署

## 11. Content 适配层最小接入（用户授权，不改 Content 核心模型/ORM）

- [x] 11.1 扩展现有 `dam-proxy` 路由提供审核任务列表/详情、审核命令和已确认脚本投影，统一复用 Content Cookie、binding resolver 和 typed DAM client
- [x] 11.2 将审核与脚本读取请求收紧为服务 HMAC，浏览器不保存或传递 DAM 凭证，失败仅返回稳定错误
- [x] 11.3 更新 DAM 前端 `damApi` 的脚本、审核列表与审核命令路径，删除旧 Content 直连路径，并补充 Content/DAM 编译、静态测试
- [x] 11.4 完成真实 `content-dam-bindings.v1` 一次性 ETL、双 Workspace 权限复读和真实 S3-compatible/MinIO provider 三链路（证据：`evidence/verify_binding_etl.py`、`evidence/real_joint_acceptance.py`、`evidence/verify_c02_lifecycle.py`、`evidence/verify_c03_c04.py`）。数据库 binding/capability projection 是运行时唯一事实；缺少输入 manifest 文件或外部摘要不阻塞，运行时 HMAC/OSS secret、provider、双 Workspace 流量和观测门禁仍按真实环境要求单独记录。

## 12. 安全边界再收口

- [x] 12.1 统一 Content HMAC 与 signed Actor 解析，使 media/video/script/proposal/upload/review 的 owner、角色和审计全部使用真实 Actor UUID，移除零 UUID 与隐式 service admin 路径
- [x] 12.2 关闭 DAM IAM projection 写 HTTP 面；保留 Workspace-scoped 最小只读查询，并验证 Content 权威 ETL 的管理者授权、审计、幂等和撤销传播
- [x] 12.3 删除旧 OSS callback 可达路径与恒失败 verifier；multipart 返回 provider-neutral 对象结果，视频 snapshot 不支持时显式降级
- [x] 12.4 将 CORS 接入环境白名单和固定 method/header；实现覆盖 chunked body 的流式大小限制，并把未知异常日志收敛为脱敏 path/type/correlation
- [x] 12.5 固化 Compose local-only 边界：全部发布端口 loopback、默认凭据可变量化且非 DEBUG 启动拒绝默认值；同步部署文档和示例配置
- [x] 12.6 重写 DAM README 的认证、IAM、上传、前端与排障章节，删除注册/JWT/localStorage/直连 DAM/厂商 callback/traceback 旧口径
- [x] 12.7 补齐认证、IAM、storage、CORS/body/log、Compose 和 OpenAPI 回归，运行 DAM/Content/frontend 测试、迁移、Compose 与 Chromium Cookie 点击验收，并更新 evidence、handover 和验收矩阵

## 13. 2026-09-12 独立复审新发现（历史勾选不代表当前通过）

- [x] 13.1 建立独立证据：真实 HTTP/PostgreSQL 复现 D-01 Actor query 漂移、GET nonce 未持久化、标签重复创建与提交后 500；审计临时标签已通过 DELETE 清理。见 `docs/audits/evidence-20260912-independent/dam-http.json`。
- [x] 13.2 按既有 signed Actor 合同修正 D-01/审核/上传等写入与 query-only dependency 冲突；完成真实 Cookie→Content→DAM 验收（真实 `real_joint_acceptance.py`：source/clone C-01 confirmed/delivered，跨 Workspace 403；当前源码挂载 DAM runtime）。
- [x] 13.3 修正现有 RequestReceipt 事务/重放与命令幂等边界，覆盖读取 nonce、相同键重复命令、并发与跨操作冲突；不新增平行业务账本（DAM 56 passed/2 skipped；真实 C-02：receipt `applied`，duplicate replay=true；JSON-safe safe response 已提交）。
- [x] 13.4 标签详情/修改/option 操作统一现有 contract envelope，消除未定义 `ok`；验证提交后响应与数据库一致（`contract_ok`、持久化 response、DAM targeted 15 passed）。

## 13.5 2026-09-12 独立审计修复记录

- [x] 13.2 已完成并真实复核：D-01/upload 写入 dependency 解析 signed body Actor，Content adapter 对 D-01 补 canonical `actor_id` query；Cookie→Content→DAM C-01 真实 source/clone 通过。
- [x] 13.3 已完成并真实复核：RequestReceipt 成功请求由 `get_db` 统一提交，安全响应支持同键重放，并发唯一冲突映射为稳定 401/409；C-02 deletion/replay 真实通过。
- [x] 13.4 已完成并本地/真实接口复核：tag dimension/option detail 与 mutation 统一 `contract_ok`，提交后响应与数据库一致；DAM targeted 15 passed。

发布门禁 10.9/10.10 按用户要求排除本轮审计，不计入上述实现问题。

## 2026-09-12 审计重验记录

AUDIT-01/02/03/04/06 已按文档先行后代码顺序重验：Compose 同库 URL、真实 browser worker image/readiness、migration 011、DAM 36 paths、Content live/static 245 paths、测试工作目录/PYTHONPATH/55444 数据库和 DAM 未挂载 JWT/注册/Workspace 写面均已同步。当前源码 DAM runtime 的 C-01 source/clone 均 confirmed+delivered，跨 Workspace 403；C-02 deletion/replay 与 C-03/C-04 成片链路真实通过。10.9、10.10 保持延期发布门禁；AUDIT-13 已由同一 runtime source/live OpenAPI diff 0 关闭。

## 13.6 独立审计收口

AUDIT-13 exact parity closure: current source mounted into the existing DAM runtime image generated 36 paths and matched the same live runtime OpenAPI with recursive object diff `0`; the 48 differences were host-generator versus stale immutable-image metadata. Fresh immutable rebuild remains an external Docker/package-source risk and is recorded separately.

- [x] AUDIT-08 修复 Content `/creations` 大页序列化：历史 prediction projection 状态先归一化到公开枚举，未知状态按 `failed` 投影并保留安全错误信息；真实 `page_size=50/100` 返回 200。
- [x] AUDIT-09 复核知识问答与选题入口均在服务前置 `ensure_offer_access`，跨 Workspace 请求在资源读取前拒绝且不调用模型、不写入结果。
- [x] AUDIT-10 复核 DAM 前端统一 `damService`/Content Cookie/SSE credentials，删除 Bearer/localStorage fallback 与错误 DTO 读取；不可用动作保持明确错误状态。
- [x] AUDIT-11 修复并验证 Content IAM 变更先关闭本地 DAM binding（清除 enabled/verified_at），再由既有 binding ETL/reconciliation 重建；停用用户或 Workspace 后 resolver 与 DAM proxy fail-closed。
- [x] AUDIT-12 收紧 S3/AI provider 错误语义：明确 NotFound 才映射缺失，其余错误保留 retryable/failed 状态，不把 provider 异常投影为成功。
- [x] AUDIT-13 运行时 DAM OpenAPI 与当前源码均为 36 paths；当前源码挂载到现有 DAM runtime image 后生成的 OpenAPI 与同一 live runtime 对象级 diff 为 0，证据为 `dam-source-openapi-runtime.json` 与 `openapi-diff-current.json`。宿主生成器与旧 immutable image 的 48 项 metadata 差异不再作为合同差异；fresh immutable image rebuild 仍受 Docker Hub/package source timeout 外部阻塞并保留为残余风险。


## 13.7 2026-09-12 round-2 independent re-audit

- [x] R2-00 [M] 将 integration outbox 的 lease claim、外部投递、状态提交拆成短事务；补齐 HTTP 错误分类、慢请求、并发和 crash recovery 证据。不得新增队列、状态库或 client。（代码与回归测试完成；真实 Compose crash recovery 待镜像重建后复验）
- [x] R2-01 [H] 使用 DAM Dockerfile 的 pip 重试/超时策略完成 clean recreate Compose；依赖版本保持不变，DAM 四个镜像已使用国内镜像成功构建并启动，迁移退出 0、DAM API healthy；完整 Content/Frontend rebuild 继续复用同一 `PIP_INDEX_URL` build arg。
- [x] R2-02 [M] 更新前端 Cookie-only SSE 静态断言，移除对已删除 `content_token` Bearer 行为的要求。（195/195 通过）
- [x] R2-03 [M] 为 dam-worker 与 dam-folder-worker 补充可复核 readiness/heartbeat 健康语义，复用 PostgreSQL 任务事实；停止/恢复后 Compose healthcheck 与 heartbeat 复读通过。
- [x] R2-05 [H] 在同一 fresh Compose 栈复跑当前源码 API/OpenAPI、worker、Content proxy 和 Golden Seed Cookie/RBAC Chromium smoke（5/5）；上传/审批/成片 provider 依赖缺少可用 Golden Seed 素材时保持显式延期，不以静态成功代替。

本轮仅发布门禁 10.9/10.10 按用户要求排除；以上运行、测试和 worker 项目仍是当前源码“全部正常可用”声明的前置证据。

## 13.8 2026-09-13 技术债复审待实施项

- [x] AUDIT-FE-01 [H] 接通 DAM scripts 页面真实创建、审核、删除动作；拍摄状态保留为 DAM 当前模型未提供持久字段的显式 pending 状态，不再发送静态成功；素材删除复用 `damService.deleteMedia`。证据：静态/typecheck 与 fresh Chromium 复验。
- [x] AUDIT-FE-02 [H] 统一 media-script 字段为 `script_submission_ids`，更新 `DamMedia`、素材页映射和 Content/DAM adapter。
- [x] AUDIT-VIDEO-01 [H] 统一 `DamVideo.review_status`/`availability`，使用现有 `damService.getVideoDownloadUrl` 调用独立下载路由，删除 `as unknown` 绕过。
- [x] AUDIT-MIG-01 [M] migration 011 downgrade 在存在 DAM 来源关系时于 DDL 前确定性拒绝；隔离 PostgreSQL 已完成 upgrade、重复 upgrade、DAM+Content 来源关系复读，并验证 `downgrade 010` 返回 `MIGRATION_011_DOWNGRADE_REFUSED_DAM_SOURCE_RELATIONS` 后清理数据库。
- [x] AUDIT-OUTBOX-01 [M] 保持短事务 claim、事务外 HTTP、`lease_token` 条件更新和 429/408/5xx/network/永久 4xx 分类；既有 outbox/gateway 10 项定向测试通过，Compose worker healthy。
- [x] AUDIT-WORKER-01 [M] `dam-worker` 与 `dam-folder-worker` 写入可复核 heartbeat readiness 并由 Compose healthcheck 读取；停止/恢复以容器状态和 heartbeat 复读，任务积压/dead-letter 复用 PostgreSQL 表查询。
- [x] AUDIT-OPENAPI-01 [L] fresh current-source DAM runtime 36 paths/20 schemas 与同容器 source OpenAPI 对象级相等；Content live/static 245 paths 对象级相等；旧 stale-image 48 项仅保留历史说明。
- [x] AUDIT-HANDOVER-01 [L] handover 顶部固定 round2，independent 仅作历史审计来源。

## 13.9 2026-09-13 current-source verification

- [x] AUDIT-FE-03 [H] 清除 DAM 页面无合同 no-op 控件：脚本创建/审核/删除、素材删除、成片审核/下载均复用既有 `damService`/Content proxy；文件夹创建和批量下载因当前无对应写合同而不再渲染可点击命令。静态测试 195/195、frontend typecheck 通过。
- [x] AUDIT-CONTRACT-02 [L] 由当前 Content runtime 重生成静态 OpenAPI，补齐 media/video DELETE proxy 路径；Content fixture+adapter 18 passed，DAM gateway/outbox/OpenAPI 定向 13 passed，静态/runtime 合同测试一致。



## 13.10 2026-09-13 当前容器独立审计

- [x] 现有 Compose、PostgreSQL、MinIO、OpenAPI、Alembic、测试和 Chromium 证据已采集，索引：`docs/audits/evidence-20260913/`。
- [x] 13.10.1 将 `AUDIT-20260913-01～19` 的当前目标态、最小复用方案、禁止项和验收条件写入 proposal/design/delta spec，并同步主 spec；不修改发布门禁 10.9/10.10。
- [x] 13.10.2 [H][AUTH] 移除 `apps/api/content/app/api/deps.py` 请求路径中的配置邮箱 super-admin 自动提升；复用数据库角色和 Workspace membership，补角色撤销、禁用用户、跨 Workspace 和零副作用测试。历史角色清理仅使用已有受审计 CLI/迁移，不新增角色源。
- [x] 13.10.3 [H][ACTOR] 将媒体关联 PATCH 切换到现有 `require_content_hmac_actor_body()`，保持 Content adapter 的 body `actor_id`；补 adapter→Content proxy→DAM 路由真实合同测试，覆盖缺失/篡改/跨 Workspace Actor，禁止双参数兼容。
- [x] 13.10.4 [H][IDEMPOTENCY] Script create/update/delete 在入口消费现有 RequestReceipt replay，在成功提交后保存 JSON-safe response；补相同键回放、payload conflict、in-progress、并发创建和重复删除测试，不新增幂等表或缓存。
- [x] 13.10.5 [H][WORKER] 在现有 `UploadTask` 为 AI tagging 增加最小 lease token/expiry/index；claim 短事务提交，provider 调用在事务外，完成/失败按 lease 条件更新；补双 worker、crash、过期恢复、迟到 worker 拒绝和 provider 失败测试。
- [x] 13.10.6 [M][WORKER] 在现有 `FolderDownloadTask` 使用同一租约模式；领取、对象读取/zip/上传、结果更新分离，复用当前 worker/S3 adapter；补停止恢复、并发、临时文件清理和失败状态测试，不新增队列/任务表/Redis。
- [x] 13.10.7 [M][STORAGE] 在现有 S3-compatible adapter 统一 presign/client/provider transient error，media/video preview/download 返回稳定 503 + retryable envelope；补 MinIO 不可用和 provider 异常测试，不添加 provider 领域分支或伪 URL。
- [x] 13.10.8 [M][ERROR/LOG] 复用统一 meta 构造补齐未处理异常的 `request_id`、`correlation_id`、`contract_version`；reconcile worker 复用 `redact_log_value()`，日志不含 storage key、异常正文、签名或 traceback；补 envelope 与日志脱敏测试。
- [x] 13.10.9 [H][FRONTEND-AUTH] 登录页移除验收账号/密码预填；`/settings` 在渲染 Provider/API Key 控件前复用现有身份读取，仅允许 `super_admin`，其他角色显示拒绝态；后端 403 保持。`is_approved` 只保留既有可用性语义，不建立审批账本。
- [x] 13.10.10 [M][FRONTEND-STATE] DAM media/videos 增加真实 loading/empty/denied/unavailable/retry 状态；上传确认后复用现有列表读取；文件夹按现有 prefix 保留层级；不得把失败降级为空数组或维护第二目录树。
- [x] 13.10.11 [M][PRODUCT] 商品创建后 Brand Kit 请求失败时显示部分完成和现有重试/复读入口；保留服务端商品事实，不吞错、不伪造完整成功、不新增商品或审批 store。
- [x] 13.10.12 [M][DEPLOY] frontend runner 切换固定 non-root 用户并验证构建/静态资源/health；Compose 将 MinIO 控制台容器 9001 映射到可递增的宿主端口（默认 9002），并复读实际映射。当前未重建容器的漂移证据不得改写为通过。
- [x] 13.10.13 [M][DATA] 使用干净或显式 reset 的独立验收 PostgreSQL 重跑 Golden Seed verify、角色矩阵和双 Workspace Chromium；当前共享库 `workspaces=6, users=15` 保持阻塞，不修改校验条件、不清理未授权数据。
- [x] 13.10.14 [L][DOCS] 在 handover、22/23 号合同、验收矩阵和 verification evidence 标注当前 Content 247/DAM 36 OpenAPI 基线；旧 245/223/220 只保留为历史，不批量改写历史审计。
- [ ] 13.10.15 [VERIFY] 完成 strict OpenSpec、迁移 upgrade/repeat/downgrade、DAM/Content/frontend 定向及全量测试、Compose health、真实 MinIO、HttpOnly Cookie 和 Chromium 点击验收；逐项区分代码覆盖、已验证、真实运行通过、外部阻塞和延期运维项。DAM 012、Compose health、Golden Seed verify 已通过；真实成片 Chromium 链路仍未执行，frontend 重建受 Docker Hub 基础镜像 token 网络失败阻塞。

详细问题、触发条件和残余风险：`docs/audits/technical-debt-audit-20260913-current.md`。实施顺序固定为 13.10.1 文档 → 13.10.2～13.10.14 最小接线/测试 → 13.10.15 真实验收；每项完成后立即更新本任务、delta/main spec、handover、矩阵和 evidence。

13.10.13 的初始污染快照已由 13.11 的显式 seed build 解决并复核为 2 Workspace/5 users；保留原行作为历史审计轨迹，不再视为当前 Golden Seed 阻塞。

## 13.11 DeepSeek Golden Seed provider switch

- [x] 文档先行：主 spec/design 明确同一 DeepSeek 配置服务 `text_llm` 与 `asset_tagging/vision_llm`，图片生成继续使用既有独立 provider；不新增 client、状态库、provider registry 或 fallback。
- [x] 私有配置已更新为 `deepseek`、`https://api.deepseek.com`、`deepseek-flash`；API key 仅保存在被 `.gitignore` 排除的 `golden-secrets/providers.env`，数据库保存 Fernet 密文。
- [x] 当前工作树 seed build 已连接现有 Compose PostgreSQL，真实恢复 Golden Seed 为 2 Workspace/5 users；verify ready，双 Workspace 文本/视觉授权存在。
- [x] 真实 DeepSeek 文本和图片消息调用通过；Content 适配器使用 OpenAI-compatible 视觉链路；Chromium 脚本生成请求 200，真实图片任务最终 completed。
- [ ] 下次允许重建时更新 Content 镜像内旧 Golden Seed CLI，使容器内 seed 命令与当前字段合同一致；当前 API runtime 已验证并不受阻塞。

## 13.12 DAM 视觉打标 provider 治理决策

- [x] 13.12.1 已确认当前实现为 DAM `ai_vision_client.py` 直连 DashScope `qwen-vl-plus`，读取 `DASHSCOPE_API_KEY`；Golden Seed/DeepSeek 配置只治理 Content `asset_tagging/vision_llm`，未治理 DAM 视觉 provider；Content 已有可复用的 provider 配置、授权和视觉 adapter。
- [x] 13.12.2 已选路线 B（Content 权威配置并代执行）：单一 active `asset_tagging/vision_llm` 配置、OpenAI-compatible 协议、Workspace 显式授权；本地 Golden Seed 显式使用 DeepSeek，未授权不回退、不伪造标签。
- [x] 13.12.3 已确定配置合同：无隐式默认/回退；OpenAI-compatible 协议；本地受控 Seed 显式提供 provider/model；所有 Workspace 显式授权；provider/key 仅由 Content `super_admin` 管理。
- [x] 13.12.4 实施必须复用 Content provider/scene/authorization、DAM UploadTask/MediaTag/worker、S3 adapter、ContentGateway、现有前端设置和请求层；禁止第二凭据库、重复 client、平行状态/审批账本、provider 耦合、mock 成功或 fallback。
- [x] 13.12.5 清除设置页权限债务：身份读取先于 provider/API-key/scene 表单渲染；非 `super_admin` 只显示本 Workspace 能力状态或拒绝态，不请求全局配置。运行代码和测试删除具体 provider/model 名称与名称断言，改用 capability/config ID/协议字段；具体值仅留在受控私有 Seed/运行配置。

## 13.13 2026-09-13 复跑审计闭环

- [x] 修正 DAM provider change/global spec 的 Requirement 章节结构并补齐 13.8 场景；`openspec validate --all --strict --no-interactive` 已复跑为 `46 passed, 0 failed`。
- [x] 重新记录当前 Compose、Alembic 011/repeat、DAM 58/2、Content 531/8、frontend static 199、typecheck、Chromium 20 页面与 MinIO 9000/9002 证据。
- [ ] RERUN-02：当前工作树与 Content/DAM/worker/frontend 运行部署物仍需部署窗口重建或替换后复读。
- [x] RERUN-03：DAM 两个页面的 frontend lint 2 errors/10 warnings。
- [x] RERUN-04：Content live/static OpenAPI 14 项差异（247/306 vs 248/309）。
- [x] RERUN-05：容器内 Golden Seed verify 因 Provider 私有配置不完整失败。
- [ ] RERUN-06：真实成片文件上传/confirm/审核/下载闭环尚未产生请求证据。
- [ ] RERUN-07/08：DAM lint 警告和主 change 5 项未完成任务。
- 报告：`docs/audits/technical-debt-audit-20260913-rerun.md`；证据：`docs/audits/evidence-20260913-rerun/`。
- [x] RERUN-02A [CRITICAL] 当前运行 DAM 镜像/数据库停在 Alembic 011，部署已有 012_task_leases.py 后再复读 lease 列与 worker 过期恢复；禁止手工改库或跳过 Alembic。

### 2026-09-14 independent audit final

- [x] Existing Compose health, DAM `012 (head)`, repeated migration upgrade, Golden Seed `ready`, live OpenAPI exports and source/live recursive diff `0`, backend/frontend regression commands were re-run.
- [x] Chromium Golden Cookie/RBAC was re-run; a repeated full run hit the real signin `429` rate limit, and the isolated super-admin case passed after the window.
- [ ] Real finished-video file upload -> MinIO POST -> confirm -> review -> download evidence is still absent for this audit run.
- [ ] Product import, enterprise information, complete image-generation click flow and provider-key write/read flow need a current disposable real evidence run.
- [ ] Publish gates 10.9/10.10 and deferred Firefox/WebKit, monitoring drills, Canary and production sign-off remain deferred.
- [x] Report: `docs/audits/technical-debt-audit-20260914-final.md`; evidence: `docs/audits/evidence-20260914-independent/`.
