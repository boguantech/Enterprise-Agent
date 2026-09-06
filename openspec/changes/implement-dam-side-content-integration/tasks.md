> 标记：`[P]` 可由 DAM Agent 使用冻结合同独立并行；`[B-CONTENT]` 实现可先完成但真实验收等待 Content/IAM 对端；`[J]` 仅在两域独立审计通过后执行的联合 Gate。阻塞项不得用 stub/mock 证据勾选。

## 1. DAM 合同基线与测试地基

- [ ] 1.1 [P] 将 `docs/Content/22-DAM域对接契约清单.md` 的 `dam-content.v1`、D-01～D-08、C-01～C-04、错误码、状态机和固定 HMAC 向量固化为 DAM 合同 fixture
- [ ] 1.2 [P] 建立 DAM 单元/集成测试配置，使用隔离 PostgreSQL schema、两个 Workspace、浏览器用户/服务身份 fixture 和确定性 OSS/HTTP fake
- [ ] 1.3 [P] 建立 Alembic migration test，使配置和路径可在开发机、CI、容器重复执行且不依赖绝对路径
- [ ] 1.4 [P] 生成 DAM 目标 OpenAPI baseline，机械检查 D-01～D-08 path、envelope、字段、枚举、分页和错误响应，不允许静默字段别名
- [ ] 1.5 [P] 在 DAM handover/API 文档记录本 change、Content 对端 change、IAM 前置、任务标记和禁止平行账本/客户端/页面的复用红线
- [ ] 1.6 [P] 为 DAM 现有 `UploadTask`、`MediaFile`、`MediaTag`、`ReviewTask`、`FinishedVideo`、OSS client、权限依赖、worker 和 `damApi` 建立需求到代码复用映射

## 2. DAM IAM、HMAC 与合同深模块

- [ ] 2.1 [P] 建立统一 inbound service contract dependency，复用现有配置/权限基础能力并与浏览器 JWT dependency 严格隔离
- [ ] 2.2 [P] 实现 RFC 8785 canonical JSON、canonical query、SHA-256 body hash、current/previous key HMAC 和 constant-time 验签，使 22 号固定向量逐字节通过
- [ ] 2.3 [P] 实现 timestamp 窗口、nonce 持久防重放、contract version、correlation ID、Idempotency-Key 和安全响应 envelope
- [ ] 2.4 [P] 在每个服务读/命令执行时按 DAM 权威 User/Workspace/WorkspaceMember 重新验证 signed Actor 当前角色，path/body Workspace 不一致直接拒绝
- [ ] 2.5 [P] 实现 403/404 防资源枚举、请求体大小限制、稳定错误码和服务端安全日志，禁止输出 signature、secret、短期 URL 或完整私密 payload
- [ ] 2.6 [P] 升级现有 `ContentGateway` 为统一 typed outbound client，替换旧 `X-Internal-Key`、旧 `/api/v1/content/internal/*` path 和宽松 DTO
- [ ] 2.7 [P] 为 inbound dependency、outbound gateway、时钟、nonce 和 HTTP transport 建立可注入接口，使测试可替换为确定性 fixture 而不产生第二业务服务
- [ ] 2.8 [P] 增加签名篡改、previous-key 轮换、重放、跨 Workspace、角色撤销、未知版本/状态和脱敏测试
- [ ] 2.9 [P] 深化现有 DAM User/Workspace/WorkspaceMember/auth service，交付统一管理所需的版本化安全 projection/command provider：账号与成员状态、`dam_role`、`content_enabled`、邀请/重置/停用/撤销状态；不得返回密码/hash/token，不得定义 Content 的 `super_admin|workspace_admin|content_user` 角色或使用遗留 `content_role` 提升 Content 权限

## 3. DAM 数据扩展与迁移

- [ ] 3.1 [P] 扩展现有 `ReviewTask`：source submission ID、immutable snapshot/version/hash、stable attachment refs、service/Actor audit 和 monotonic resource version
- [ ] 3.2 [P] 为 ReviewTask 建立 Workspace + source submission + snapshot hash 唯一约束，并支持同 submission 不同 hash 的 `SNAPSHOT_HASH_CONFLICT`
- [ ] 3.3 [P] 扩展现有 `MediaFile`/`MediaTag` 的 contract projection：availability、resource version、content hash/etag 和 lifecycle 时间，不复制 Content Asset 字段
- [ ] 3.4 [P] 选择并实现一个明确的 Workspace-scoped media-to-Content-PublishingJob relation model，删除 `update_media_scripts()` 的 `pass` 和临时 JSON 双写设想
- [ ] 3.5 [P] 扩展现有 `FinishedVideo`：Content source PublishingJob、source ReviewTask、observed snapshot hash/version/etag、availability 和选择所需索引
- [ ] 3.6 [P] 新增 integration outbox、delivery attempt/dead-letter、incoming nonce/idempotency receipt 等传输表，schema 不承载 Review/Media/Video 领域状态
- [ ] 3.7 [P] 编写 expand migration、Workspace-aware 索引/约束、审计 backfill dry-run 和 rollback/forward-fix 文档，禁止改写 approved/sent 历史事实
- [ ] 3.8 [P] 在真实 PostgreSQL 执行 upgrade、重复 upgrade、历史行读取、唯一冲突、并发幂等和 migration recovery 测试

## 4. D-01/D-02 不可变审批链路

- [ ] 4.1 [P] 在现有 review task router/schema/service 上实现 D-01 typed endpoint，复用统一 HMAC/Actor dependency 和现有 `ReviewTask`
- [ ] 4.2 [P] 对 Content snapshot 做合同级字段白名单、大小/附件校验和 hash 验证，只持久化安全不可变快照，不回读可变 Creation
- [ ] 4.3 [P] 实现 D-01 原子幂等：相同 request 返回原 ReviewTask，同 key/body mismatch 或同 job/different hash 返回稳定 409 且不产生副作用
- [ ] 4.4 [P] 在现有 review detail 上实现 D-02 服务投影，返回任务、snapshot/hash、状态、版本和安全 Actor 审计，不泄露 DAM 私密字段
- [ ] 4.5 [P] 收紧 ReviewTask pending→approved/rejected 单调状态机、reviewer 当前权限和重复点击幂等，终态不可反转
- [ ] 4.6 [P] 将审核终态和 C-01 outbox event 在同一数据库事务提交，callback 失败不回滚 ReviewTask 事实
- [ ] 4.7 [P] 更新现有 DAM 审核页面，只渲染持久化 snapshot/附件/source submission/hash/version，并提供 pending/terminal/denied/retry 状态
- [ ] 4.8 [P] 补齐 submit timeout、重复/并发 submit、hash mismatch、快照不可变、审批重复/乱序和跨 Workspace 测试
- [ ] 4.9 [B-CONTENT] 使用真实 Content C-01 验证 approved/rejected、重复/迟到 callback、失败重试和 Content 不可用后最终补发

## 5. DAM integration outbox、dead letter 与 reconciliation

- [ ] 5.1 [P] 实现独立 outbox worker entrypoint、claim/lease、bounded exponential retry、最大尝试、dead-letter 和优雅关闭
- [ ] 5.2 [P] 使 C-01/C-02 event 使用稳定 event ID、resource type/id/version、Workspace、snapshot/body hash、correlation 和签名 Actor audit
- [ ] 5.3 [P] 实现 current/previous HMAC key 的 outbound 签名、Content 安全错误分类和相同事件的幂等重放，禁止重建领域事件
- [ ] 5.4 [P] 实现 dead-letter 查询、授权审计和 operator replay；重放复用原 event identity/payload 且不能改写业务终态
- [ ] 5.5 [P] 为 MediaFile/FinishedVideo lifecycle 建立 updated_after + page 的稳定 reconciliation 查询与 worker checkpoint
- [ ] 5.6 [P] 增加 worker crash recovery、并发 claim、429/5xx、永久 4xx、重复 delivery、乱序和 poison event 测试
- [ ] 5.7 [B-CONTENT] 对真实 Content C-02 运行 lifecycle delivery、漏事件 reconciliation、恢复和 stale-version 幂等合同测试

## 6. D-03～D-05 素材与标签链路

- [ ] 6.1 [P] 在现有 media router/service 上实现 D-03 稳定分页/updated_after/filter 服务读取，严格限定 signed Actor Workspace
- [ ] 6.2 [P] 实现 D-04 MediaFile detail contract，投影 source identity/version/hash/etag/availability/tags，不返回 storage key
- [ ] 6.3 [P] 实现 D-05 server-authorized 短期 preview/download resolve，复用 OSS client 并返回 expiry/resource version，禁止长期 URL 字段和日志
- [ ] 6.4 [P] 补齐 upload confirm/callback 的 media/script/scheme/finished-video 幂等分支，确保 `scheme` 附件落到目标 ReviewTask 而非误建 MediaFile
- [ ] 6.5 [P] 将 AI tagging 移入现有 DAM worker，使用独立 DB session、persistent task state 和幂等 `MediaTag(source=qwen_vl)` 写入
- [ ] 6.6 [P] 完成现有 media tags/scripts、batch download、tag-dimension CRUD 和真实 folder list/navigation，继续复用现有 service/schema/组件
- [ ] 6.7 [P] 在 MediaFile availability/deletion/source tag 变化事务写 C-02 outbox；恢复只能以更高 resource version 重新开放
- [ ] 6.8 [P] 删除 DAM 素材页硬编码 folder/file、Unsplash 和失败后模拟成功，并通过现有 `damApi`/upload/dialog/table 组件接线
- [ ] 6.9 [P] 增加素材授权、短 URL expiry、标签隔离、AI retry、folder pagination、batch download、lifecycle/reconciliation 和日志不泄密测试
- [ ] 6.10 [B-CONTENT] 使用真实 Content D-03～D-05 consumer 验证重复引用只形成一个 Content Asset、标签独立和 source deletion 历史保留

## 7. Content script 关系与成片链路

- [ ] 7.1 [P] 在 media-to-script relation service 中调用 typed C-03 校验 source submission，失败/未知/跨 Workspace/非 confirmed 均 fail closed
- [ ] 7.2 [P] 使用 C-04 实现 DAM 脚本来源选择查询、稳定分页和最小白名单展示，不持久化 Content 私密执行字段
- [ ] 7.3 [P] 更新现有 finished-video upload/edit，使 source submission 必填并冻结 observed snapshot hash/version，禁止接受未校验 UUID
- [ ] 7.4 [P] 复用现有 `FinishedVideo` 与 `ReviewTask` 完成 pending_review→approved/rejected，已 approved 成片禁止可变替换
- [ ] 7.5 [P] 在现有 videos router 上实现 D-06 approved+available 稳定列表和 D-07 same-Workspace detail contract
- [ ] 7.6 [P] 实现 D-08 短期视频访问，复用 OSS client；download 成功不能替代 D-07 availability/version 校验
- [ ] 7.7 [P] 对视频 rejected/deleted/unavailable/恢复写 C-02 outbox，保持 source script、review task 和历史版本可审计
- [ ] 7.8 [P] 更新现有 DAM 成片页面/上传弹窗，复用 `damApi` 和现有组件选择 C-04 confirmed script，展示 review/availability/错误状态
- [ ] 7.9 [P] 增加 source script 缺失/跨域/未确认、审批终态、不可变成片、D-06/D-07 过滤、短 URL 和 lifecycle 测试
- [ ] 7.10 [B-CONTENT] 使用真实 C-03/C-04 验证来源脚本并用真实 Content D-06～D-08 consumer 验证单主成片、无第三次审批和执行前失效阻断

## 8. DAM 前端真实接线与静态红线

- [ ] 8.1 [P] 审计 `(dashboard)/dam/*` 现有页面，将 folder/media/tag/script/proposal/review/video 需求映射到现有组件，禁止创建重复页面树
- [ ] 8.2 [P] 所有 DAM 浏览器请求继续复用 `frontend/src/lib/request/dam.ts` 和统一 core interceptor，禁止 native fetch、第二 Axios client 或 Content service HMAC 下放浏览器
- [ ] 8.3 [P] 移除 `initialFolders`、`childFoldersMockData`、`initialFiles`、Unsplash 和 catch 后模拟成功的 production 路径
- [ ] 8.4 [P] 为三链路补齐 accessible loading、empty、permission-denied、unavailable、retry、pending 和 terminal 状态
- [ ] 8.5 [P] 复用现有 Zustand Workspace 状态、dashboard layout、shadcn/Tailwind 组件和上传/弹窗/表格，禁止引入第二状态库
- [ ] 8.6 [P] 增加 request module、页面、组件和交互测试，以及阻止 mock/fallback/第二客户端/重复页面的静态检查
- [ ] 8.7 [P] 使用 `pnpm` 运行 lockfile install、typecheck、lint 和 production build，禁止生成 npm/yarn lockfile

## 9. DAM 生产运行、安全与可恢复性

- [ ] 9.1 [P] 增加 production startup validation，拒绝默认 JWT/HMAC、空 key、DEBUG traceback、不安全 CORS、缺失 PostgreSQL/OSS/worker/Content 配置和 fake runtime
- [ ] 9.2 [P] 将当前无条件 traceback/原始异常响应替换为稳定安全错误和脱敏 server log
- [ ] 9.3 [P] 提供可复现 DAM Dockerfile/locked dependency、non-root runtime 和不可变 source image，不包含 venv、本地 source mount 或开发绝对路径
- [ ] 9.4 [P] 分离 migration、API、outbox/reconciliation/AI worker 命令，并实现数据库、OSS、队列及合同配置的 liveness/readiness
- [ ] 9.5 [P] 配置 TLS proxy、CORS、body/rate limit、secret store current/previous key、access-log redaction 和轮换演练
- [ ] 9.6 [P] 增加 upload/AI/review/outbox/callback/dead-letter/reconciliation/video 指标、SLO、告警和 correlation dashboard
- [ ] 9.7 [P] 编写并执行 PostgreSQL、OSS metadata、ReviewTask snapshot 和 outbox backup/restore drill，记录 RPO/RTO 与证据
- [ ] 9.8 [P] 运行依赖、容器、secret、服务鉴权、Workspace 隔离和 signed-request 安全扫描并清零生产级问题

## 10. DAM 独立审计与统一联合验收

- [ ] 10.1 [P] 运行 DAM backend unit/integration、migration、worker、OpenAPI、frontend typecheck/lint/build 和安全测试，形成 DAM 独立 evidence bundle
- [ ] 10.2 [P] 使用确定性 Content stub 运行 D-01～D-08 provider、C-01/C-02 sender、C-03/C-04 consumer、HMAC 向量、错误映射和双 Workspace 测试，并只标记 DAM provider readiness
- [ ] 10.3 [P] 在真实 DAM PostgreSQL/OSS/API/worker/frontend 容器运行 migration、readiness、crash recovery 和浏览器 JWT smoke，不使用 localStorage/mock 作为跨域成功证据
- [ ] 10.4 [P] 运行 `openspec validate implement-dam-side-content-integration --strict`，确认 DAM task 不包含 Content 代码实施且每项证据可独立审计
- [ ] 10.5 [B-CONTENT] 在 IAM binding、Content C-01～C-04 和两个真实 Workspace 就绪后，执行双方 OpenAPI/provider contract test 并关闭所有合同差异
- [ ] 10.6 [J] 汇总 DAM 与 Content 两份独立 evidence bundle，确认两个 change strict validate、迁移、安全、租户隔离和前端审计分别通过
- [ ] 10.7 [J] 运行真实三链路 API 验收：素材软引用、审批 approve/reject、成片关联，以及 timeout/retry/replay/deletion/reconciliation/rollback
- [ ] 10.8 [J] 运行真实 cookie/JWT 浏览器验收，从 Content 创建到 DAM 审批、素材选择和成片发布中心选择，全程无 inline mock/fallback
- [ ] 10.9 [J] 运行 real-mode preflight 和 canary，观察错误率、延迟、队列、dead letter、租户隔离和 rollback Gate；失败停止新命令但保留领域事实
- [ ] 10.10 [J] 联合稳定后由 umbrella change 删除旧 internal key/path、compatibility bypass/mock 和临时模式，执行 contract migration 与最终生产签署
