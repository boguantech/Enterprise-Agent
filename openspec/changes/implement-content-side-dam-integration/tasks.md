> 调度标记：未标记任务是 Content 可独立完成项；`[B-ID-DATA]` 只等待真实 binding manifest/双 Workspace 数据，不阻塞模型、迁移、解析、导入器和 stub 测试；`[B-DAM]` 等待真实 DAM 三链路 provider；`[B-DAM-IAM]` 等待 DAM 权威账号/成员/角色/凭证管理 provider；`[J]` 只在两域独立审计通过后执行。任何 blocked 不得用 stub/mock 成功替代。

## 1. 合同、冲突和代码复用基线

- [x] 1.1 更新 `docs/Content/00-AGENT-HANDOVER.md`、22 号合同和 23 号矩阵，移除不存在的独立 IAM 幽灵前置，明确 binding 由本 change 负责且 real mode fail closed
- [x] 1.2 完成 Content 后端、前端、迁移和测试只读审计，并在 `content-code-reuse-audit.md` 固化复用图、现状缺口、文档冲突、风险、阻塞项和执行顺序
- [x] 1.3 将 22 号合同的 `dam-content.v1`、D-01～D-08、C-01～C-04、错误码、状态机和固定 HMAC 向量固化为 Content-owned consumer/provider fixture
- [ ] 1.4 [B-DAM] 导入并严格校验 DAM OpenAPI，使 path、envelope、必填字段、枚举和错误响应与 22 号合同一致；禁止 Content 静默增加别名
- [x] 1.5 为 Content 责任建立合同 diff，确保同一 `source_submission_id` 不同 `snapshot_hash` 冲突，重新送审必须使用新的 PublishingJob ID
- [x] 1.6 更新 Content OpenAPI 文档和浏览器验收 ID，只记录本 change 新增的 Content API，不迁移现有 `/api/v1/*` 路径

## 2. 最小 DAM 身份绑定、导入与 fail-closed

- [x] 2.1 在现有 `User` 增加 nullable unique `dam_actor_id`、`dam_binding_enabled`、`dam_binding_verified_at`，在现有 `Workspace` 增加对应 `dam_workspace_id`、enabled 和 verified-at；不新增登录、membership 或通用身份表
- [x] 2.2 编写 nullable expand migration、partial unique index 和 enabled/verified check constraint；历史行默认 unbound/disabled，不按 email、名称或现有数据猜测回填
- [x] 2.3 定义 `content-dam-bindings.v1` typed manifest，使用 strict/extra-forbid 解析、UTC timestamp、批次上限及 manifest 内 local/remote UUID 唯一校验
- [x] 2.4 在 application service 实现 dry-run 和单事务原子 apply，校验 User/Workspace active、`User.workspace_id` 归属、enabled/verified、数据库唯一性和既有 mapping 冲突
- [x] 2.5 扩展现有 `app.cli` 增加 `import-dam-bindings`；默认 dry-run，apply 为一次性 ETL，只要求 active global-admin `actor_user_id`，不新增平行脚本或产品 API
- [x] 2.6 复用 `ContentAuditRecord`/审计 helper 记录 dry-run、apply、幂等重放、禁用、冲突和拒绝的 actor/schema/count/result；禁止保存 email、名称、完整 manifest 或远端私密数据
- [x] 2.7 实现可注入 binding resolver，稳定区分 unbound/unverified/disabled/conflict/workspace-mismatch/inactive，并只返回 typed DAM Actor/Workspace 投影
- [x] 2.8 在 API 排队前与 TaskRun 实际执行前分别解析当前 binding；任务只保存 local actor/workspace、observed DAM IDs 和合同元数据，排队后撤销或漂移必须失败且不发送
- [x] 2.9 为 manifest 解析、无外部摘要导入、未知字段、重复 UUID、跨 Workspace、inactive、exact replay、partial failure rollback、审计脱敏和 queued-then-revoked 编写单元/集成测试
- [x] 2.10 为 binding expand、upgrade、历史行读取、约束冲突和 forward-fix 编写迁移测试并在真实 PostgreSQL 执行

## 3. Content 数据扩展与并发幂等

- [x] 3.1 为现有 `Asset` 增加最小 `source_domain/source_resource_id`，按 `scope_type + scope_id + source_domain + source_resource_id` 建 partial unique；DAM Asset 必须使用 `scope_type=workspace`
- [x] 3.2 为现有 `PublishingJob` 增加 nullable、indexed `snapshot_hash`；新 real job 强制非空，历史 compat job 保持可读且不得被改写成真实 DAM 审批
- [x] 3.3 新增 Content inbound transport receipt，仅保存 service/key、nonce、event ID、DAM Workspace、body hash、安全首次响应和 expiry，并分别约束 nonce/event 唯一
- [x] 3.4 为 active `pending|running` `TaskRun.unique_key` 增加 partial unique index，并修复 `enqueue_task` 冲突路径使用 savepoint/constraint-safe 查询，禁止 rollback 外层业务事务
- [x] 3.5 编写单一向后兼容 expand migration与必要索引/约束，保留 Asset、PublishingJob、TaskRun、User/Workspace 的主键、外键和历史数据
- [x] 3.6 增加迁移前历史 active TaskRun duplicate 扫描；发现重复时阻塞并输出 exact IDs，不静默删除或合并业务事实
- [x] 3.7 增加受控 snapshot hash backfill，只计算现有 `payload_snapshot` 的 canonical hash，不改变历史状态、remote refs 或 approved/sent 事实
- [x] 3.8 为 Asset source 并发唯一、PublishingJob 历史读取、TaskRun savepoint、receipt TTL/unique、upgrade/forward-fix 编写迁移与真实 PostgreSQL 测试

## 4. 统一 DAM contract adapter 与安全能力

- [x] 4.1 在 Content adapter/infrastructure 边界建立一个可依赖注入的 typed DAM client，复用现有配置/HTTP 依赖，禁止 service 自建第二客户端
- [x] 4.2 实现 `dam-content.v1` envelope、D-01～D-08 typed methods 和严格响应模型；未知版本、状态、字段或不安全响应 fail closed
- [x] 4.3 实现 RFC 8785 canonical JSON、SHA-256、current/previous key HMAC 签名/验签，使 22 号固定向量逐字节通过
- [x] 4.4 实现 timestamp 窗口、nonce、correlation ID、Idempotency-Key 和 inbound receipt 原子占位/安全重放响应
- [x] 4.5 统一 connect/total timeout、429/5xx retryable 分类、4xx/409 业务错误映射和有界退避，不在应用 service 复制重试规则
- [x] 4.6 对签名、密钥、短期 URL、完整 payload、本地/DAM 原始标识实施日志和异常脱敏，并替换跨域路径中现有原始 user/workspace 日志
- [x] 4.7 将 client、binding resolver、签名器、时钟、nonce generator 接入现有依赖注入，使测试可替换为确定性 stub
- [x] 4.8 删除旧同步 `_post_json`、`X-Callback-Key` 和宽松 `id/task_id/review_task_id`/URL alias；不保留失败时回退旧协议的双栈

## 5. 审批链路：PublishingJob 与 TaskRun

- [x] 5.1 提取唯一 canonical review snapshot builder，覆盖脚本和非脚本图文，使用现有 payload 字段生成并持久化 `snapshot_hash`
- [x] 5.2 在 review-list 按临时全局模式显式分支：compat 复用现有 channel-free helper；real 在同一事务创建 pending PublishingJob 与 `dam.review.submit` TaskRun，`unique_key=review:<job_id>:<hash>`
- [x] 5.3 实现 D-01 TaskRun handler；执行前重解析 binding，成功写 `review_status=delivered`/`remote_refs.dam_review`，retryable 失败只记录 retry fact，绝不调用 compatibility confirm
- [x] 5.4 升级 `/api/v1/publish/callback` 为 C-01 receiver，验证 HMAC、时间、nonce、event ID、DAM Workspace binding、job/task/hash/version 和 local scope ownership
- [x] 5.5 实现 callback receipt 与单调状态机，使 exact duplicate 返回首次安全结果，stale 成功不覆盖，confirmed/rejected 终态不反转
- [x] 5.6 让同一 PublishingJob 的不同 hash 在提交、重试、callback 三条路径返回稳定 snapshot conflict，并要求新 PublishingJob
- [x] 5.7 更新 executor gate，只允许 confirmed job；执行只消费获批 `payload_snapshot`/稳定 Asset refs，不回读可变 Creation，pending/rejected/submit-failed 均不得建平台 TaskRun
- [x] 5.8 为事务回滚、并发双击、TaskRun 恢复、超时重试、callback replay/乱序、hash/Workspace 越权、binding 撤销和 real 失败不模拟成功编写测试

## 6. DAM MediaFile 软引用到现有 Asset

- [x] 6.1 在现有 `AssetService` 增加 DAM MediaFile 引用动作，解析 binding、调用 D-04 并校验 same DAM Workspace、available 和合同版本
- [x] 6.2 按 local `scope_type=workspace/scope_id` + DAM media ID 并发幂等创建或返回现有 Asset；只持久化 source identity/version/hash/availability/source tag snapshot，不复制二进制
- [x] 6.3 首次引用用 DAM source tags 初始化现有 `tags_json`；后续来源刷新只更新 `metadata_json.source`，不覆盖用户编辑标签
- [x] 6.4 复用现有 `/assets/{id}/file|thumbnail` 授权与路由，后端调用 D-05 解析/代理短期访问；禁止写 `storage_uri/preview_uri`、普通日志或前端缓存账本
- [x] 6.5 实现 C-02 lifecycle receiver，复用统一 HMAC/receipt，并按 resource version 单调更新 `metadata_json.source`
- [x] 6.6 复用现有 TaskRun 建 DAM media reconciliation handler，通过 D-03/D-04 修复漏事件与漂移，不新增 Content outbox
- [x] 6.7 对 unavailable/deleted source 阻断新引用与新执行，同时保留历史 approved/sent snapshot 并记录 `source_deleted`
- [x] 6.8 为并发幂等、双 Workspace 越权、短 URL 不落库、标签独立、事件乱序、deleted 终态、reconciliation 和现有 scope 授权编写测试

## 7. DAM FinishedVideo 与现有发布链

- [x] 7.1 在 Content 后端增加 FinishedVideo list/detail 投影，统一通过 DAM client 调 D-06/D-07，浏览器不得直连 DAM
- [x] 7.2 在现有 `PublishingService` 内增加专用 `create_job_from_dam_finished_video`，复用 PublishingJobRepository/状态 helper；不得硬套强制 review channel 的 `create_job` 或写 compatibility bypass
- [x] 7.3 应用动作验证 binding、same Workspace、来源 script job confirmed、视频 approved+available 且恰好一个主成片
- [x] 7.4 创建新的 channel-free confirmed video PublishingJob，冻结 DAM video、source script job、ReviewTask、version/hash/etag，保持原脚本 job 不变且不做第三次审批
- [x] 7.5 在现有 publish jobs API 实现 C-03/C-04 服务投影和过滤，复用 HMAC、签名 Actor 断言、Workspace ownership 与安全字段 allowlist
- [x] 7.6 executor 建 TaskRun 前重解析 binding 并重新调用 D-07；失效或版本冲突进入 blocked/retryable，禁止改写脚本 job或模拟草稿成功
- [x] 7.7 为跨 Workspace、未审核、不可用、多主成片、script 未 confirmed、重复创建、执行前漂移、无第三审批和原 job 不变性编写测试

## 8. Content 前端、运行配置与可观测性

- [x] 8.1 只在现有 `assetsApi`、`publishApi` 或同目录 Content helper 增加素材引用、审批状态与成片接口，统一使用 `contentApi`
- [x] 8.2 保留独立 DAM 页面历史 `damApi` 边界，但增加静态门禁确保任何 Content page/helper 不 import `damApi`、不读取 `dam_token`、不直连 DAM
- [x] 8.3 复用现有素材 Tab/Asset card/drawer 增加来源、availability、source tag 与 loading/empty/error/denied 状态，不创建第二素材页
- [x] 8.4 复用内容工坊审核队列和发布状态组件展示 queued/sending/delivered/pending/confirmed/rejected/failed；用户文案不暴露 DAM acronym、remote ID、HMAC 或内部 stage
- [x] 8.5 复用发布中心增加 approved 成片单选、来源脚本和版本摘要，在失效/越权/多选时阻止提交；不恢复旧 Content Video CRUD 页面
- [x] 8.6 增加临时全局 `compat|real` 与启动/切换 preflight，检查 migration、目标 binding 覆盖、DAM base URL、current/previous key、worker 和 contract probe
- [x] 8.7 保证 real 任一前置或 runtime 依赖失败时停止新提交并保留 pending/failed，不自动切回 compat
- [x] 8.8 增加按 Workspace hash、operation、contract version、result、latency、retry classification 的安全指标/日志，并为 DAM TaskRun 终态失败发出脱敏 dead-letter 事件；replay/signature/cross-tenant/drift/backlog 的真实阈值、通知和演练继续标记 `[B-OBS]`，不在 Content 自建监控平台
- [x] 8.9 更新浏览器点击验收手册，保持“检查项 / 角色 / 结果 / 备注”表头，覆盖 compat 与 real、两个真实 Workspace 的允许/拒绝路径
- [x] 8.10 增加前端 API/组件/交互/静态测试，阻止 page-level fetch、DAM client import、inline mock、失败模拟成功和用户界面私密字段泄漏

## 9. Content 独立验证与联合 Gate 交接

- [x] 9.1 运行 identity parser/import/audit、binding resolver、应用服务、API、worker、migration 与 frontend tests，记录命令、版本、结果和失败证据
- [x] 9.2 使用确定性 DAM stub 运行 D-01～D-08 consumer、C-01/C-02 receiver、C-03/C-04 provider、固定 HMAC、replay、错误映射与双 Workspace 测试，并仅标记 Content implementation readiness
- [x] 9.3 运行 Content OpenAPI 生成/diff、Python lint/typecheck 和前端 lint/typecheck/build，确认没有第二 client、重复页面、宽松别名或 ghost dependency；2026-08-11 已移除 `next/font/google` 构建期外网依赖并增加离线构建静态门禁，26 routes production build fresh 通过。该勾选只表示 Content-owned 定向验证；全仓 Python/frontend lint 不得写成全绿，DAM-owned 页面既有 error 继续由 `[B-DAM-UI]` 阻塞联合 Gate。
- [x] 9.4 在真实 PostgreSQL 与真实 Content 容器执行 expand、constraint scan、binding dry-run/rollback fixture、TaskRun worker recovery、API smoke 和双 Workspace isolation
- [x] 9.5 [B-ID-DATA] 获取真实 `content-dam-bindings.v1` manifest 做一次性 ETL，原子导入两个真实 Workspace/Actor binding，复读并审计；尚无数据库 projection 时记录数据 owner/解除条件；已有 projection 不依赖 manifest 文件或摘要，禁止猜测
- [ ] 9.6 [B-DAM] DAM provider 可用后运行双方 OpenAPI/provider contract 与真实 D/C 流量；对方未交付时记录外部 Gate，禁止把 stub 结果宣称为真实联调
- [ ] 9.7 [J] 完成真实 cookie 浏览器验收，覆盖身份缺失拒绝、DAM 素材引用、pending/confirmed/rejected、成片单选和执行前失效
- [ ] 9.8 [J] 将 Content evidence、blocked owner/解除条件、canary/rollback 条件交给 umbrella change；兼容删除与生产签署继续由联合 Gate 执行
- [x] 9.9 运行 `openspec validate implement-content-side-dam-integration --strict`，确认所有 Content-owned task 可独立勾选、修改 capability 有完整 delta、且不包含 DAM 代码实施任务

## 10. 2026-07-30 未覆盖链路内部收口

- [x] 10.1 修正 real worker preflight：保留独立 `content-worker`，复用共享 readiness 并校验 heartbeat/instance/staleness；API embedded worker 保持 false，停止/陈旧 worker 时 fail-closed。
- [x] 10.2 将 Docker/API/worker 的 contract probe 规范名统一为 `DAM_CONTRACT_PROBE_VERIFIED`，删除 `DAM_CONTRACT_PROBE_OK`，增加 compose-config 与 false/true 定向测试。
- [x] 10.3 对 `payload_snapshot.review_mode=dam_real` 的 legacy confirm/reject 返回稳定 409，保证 compat 无回归，并覆盖有效/重复/乱序/无效签名 C-01 单调状态。
- [x] 10.4 让内容工坊复用 integration-status 和现有审核组件展示 compat/real 分支、未就绪、pending/confirmed/rejected/failed，移除 real 的“已审核待发送”和本地审批动作。
- [x] 10.5 复用现有 McpToken/Settings/Bearer 校验，将生产 Streamable HTTP/SSE 固定为 token-required，覆盖无效、有效、撤销和 last_used_at，禁止新增第二 credential store。
- [x] 10.6 补齐并测试统一结构化安全事件的字段、脱敏和 replay/signature/cross-tenant/drift/backlog 分支；`[B-OBS]` 目标告警规则、通知和演练保持未勾选。
- [ ] 10.7 复用现有 Asset card/drawer 与 Button/buttonVariants 收口来源素材 card、成片/素材控件的 focus/active/selected/disabled 和键盘路径；代码与静态语义已完成，但 compat 不渲染 real-only 控件，当前 in-app Browser 键盘注入对基线按钮也未派发 activation；ISSUE-57 在 `[B-DAM]` 与可用三浏览器键盘 harness 前继续阻断联合 Gate。
- [x] 10.7a 按 `review_submission_enabled`、`media_reference_enabled`、`finished_video_enabled` 分项消费 capability status；关闭或读取失败只禁用/隐藏相关控件并显示原因，Content 本地路由和账本继续可用。前后端回归与当前 cookie 浏览器本地能力复读通过；真实 provider/identity/secret/流量/环境缺失仍记外部 blocker，不得以 compat/stub/模拟成功替代。
- [x] 10.8 完成 Content-owned 定向 lint、全仓 typecheck/build、OpenAPI parity、后端/frontend 定向测试和 strict validate；`[B-DAM-UI]` 的 9 个 DAM lint error 继续阻断联合全仓 Gate但不要求 Content 越界修复。
- [x] 10.9 更新 22/23、acceptance matrix、issue index、playbook、verification evidence 与 handoff，明确内部通过、`[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]/[B-DAM-UI]` owner 和解除条件；不得将 stub/compat 证据升级为 real。

## 11. 共同账号、权限与全局设置 Content-owned 收口（2026-08-04）

> **Wave 3 ownership clarification (2026-08-10)**：平台 metrics catalog、互动率、报告、诊断、ROI、14 天成熟快照与前端指标语义由独立 change `implement-content-metrics-roi-governance` 完整持有。本文 11.4–11.6 的 Settings/账号权限任务不是 metrics implementation owner，不得用其完成状态替代独立 change 的 DTO、migration、OpenAPI、PostgreSQL 和双 Workspace 验收。

> **2026-08-09 覆盖与阻塞记录**：最新 Content handover 将终端设置继承面冻结为 `persona_ai_enabled` 与 `prediction_profile` 两个业务字段，并把版本、升级、日志、Oransim/容器/Provider 参数移出产品设置；本节历史“Workspace 模型/API Key/Agent/仿真/业务规则/额度”范围及“平台日志设置”描述不得直接实施。11.3 仅保留已确认的全局管理员权限审计，日志/版本能力若继续存在只能迁入受控运维诊断；11.4 的广义模型设置在产品裁决返回前保持 blocked，不得扩展 DTO 或新建平行设置表。

> **2026-08-10 owner/覆盖登记**：旧平台日志设置与广义 Workspace 模型设置正式 superseded，不再 blocked 等待实施。`[W1-GUEST-CLEANUP]` 与 `[W1-PROD-DOCS]` 为独立 owner；前者删除 Guest 全链，后者关闭生产 docs。`setting_service.py` 归 Provider Settings owner，本 Wave 不修改；`main.py` 与 DAM owner 串行交接。

- [x] 11.1 将共同身份/权限/设置事实、冲突和 owner 直接融入 00/20/21/22/23 与本 change proposal/design/spec/tasks，删除独立 24 号文档和并行 governance change
- [x] 11.2 只读审计现有 `User`/`Workspace`/binding、`require_admin_user`/`require_global_admin_user`、admin/workspace/setting API、`SystemSetting`、`/admin/users`、`adminApi` 与 DAM User/Workspace/WorkspaceMember/auth 事实，并在 `content-code-reuse-audit.md` 固化复用和权限缺口
- [x] 11.3 将仍保留的产品设置读写统一收紧到 `require_global_admin_user`，删除版本/升级/日志/Oransim 技术参数/容器/mock/api/人口规模/CLI/Guest token 产品接口，并覆盖 Workspace admin/content_user/content-disabled 的 403/no-disclosure；必要诊断只能放入独立受控运维入口
- [x] 11.4 冻结并验证全局默认 + Workspace override 只包含 `persona_ai_enabled`、`prediction_profile`；超级管理员必须显式切换目标 Workspace，其他角色 403；旧广义 Workspace 模型/API Key/Agent/仿真/业务规则/数据参数/额度合同标记 superseded，不扩展 DTO、不新建设置表且不修改 `setting_service.py`
- [x] 11.5 扩展现有 admin/account/workspace response 与 application service，安全投影 Content 三类固定角色（`super_admin|workspace_admin|content_user`）、`content_enabled`、global-admin、当前 Workspace 上下文、binding、域开通和分域凭证状态；`normal_user` 不得获得 Content 域权限；禁止 password/hash/token、原始 HMAC、完整远端标识和跨租户枚举
- [x] 11.6 扩展现有 `/admin/users` 与 `adminApi`，复用表格、Workspace 选择、Modal、状态徽标和错误组件实现统一管理；Workspace admin 只看/改本 Workspace 用户，支持邮箱、启停、Content 密码重置和三类固定角色绑定；超级管理员未切换时可管理全租户元数据，切换后业务数据按当前 Workspace；只走 `contentApi`，删除静态权限占位，不新增第二页面、请求层或共享密码表单。可组合权限包/Workspace-local 模板留作后续 change，不在本阶段实现
- [ ] 11.7 [B-DAM-IAM] DAM identity/auth owner 冻结版本化 IAM 管理 path、strict projection/command DTO、撤销/凭证语义和 provider fixture 后，复用现有单一 DAM contract adapter 增加 consumer、HMAC、幂等、错误映射和确定性 stub；合同缺失时禁止 Content 自创 alias，应用 service 不自建 HTTP client，浏览器不直连 DAM
- [x] 11.8 保持 Content `super_admin|workspace_admin|content_user`、`content_enabled`、platform global admin、DAM `dam_role` 分域；`normal_user` 与遗留 DAM `content_role` 不得隐式映射 Content `is_admin`；补三类角色降级、Workspace 切换后业务作用域、跨租户、未开通域访问与后端 403 测试
- [x] 11.9 复用现有 Content reset-password 流程并只投影 DAM 邀请/重置安全状态；统一页面和模型设置不得复制明文密码、password hash、JWT/cookie、邀请 token、租户 API Key 明文或用一域凭证替代另一域。Content reset-password/API 与安全 DTO 回归通过；DAM 邀请/重置真实 provider 仍由 `[B-DAM-IAM]` 负责
- [ ] 11.10 [B-DAM-IAM] 在 11.7 的权威写合同与 provider fixture 交付后，对 DAM 权威写成功但 Content 投影失败的路径复用 `TaskRun` 重试、binding resolver 和 `ContentAuditRecord` 对账；相同 operation 幂等、撤销/停用先 fail closed，不新增 identity ledger 或 Content outbox
- [ ] 11.11 [B-DAM-IAM] DAM 交付权威账号/Workspace/成员/`dam_role`/凭证 provider 后，运行真实 consumer contract、分域邀请/重置、撤销传播、版本漂移和两个 Workspace 对账；缺失时只记录 blocker，不用 stub 宣称真实完成
- [ ] 11.12 [J] 使用真实 super_admin、workspace_admin、content_user 与 `content_enabled=false` 账号 Cookie，完成 `/admin/users`、Settings 403、超级管理员切换 Workspace 后两字段 override 读写/恢复、其他角色 no-disclosure、刷新恢复和两个 Workspace 业务隔离证据，并把结果交给 G5；2026-08-11 当前真实 Cookie super_admin 已完成第二 Workspace 两字段保存、刷新复读、恢复继承并清理 override，但环境仅此 1 个启用账号，其他三角色与 DAM 联合链路继续 blocked
- [x] 11.14 `[W1-GUEST-CLEANUP]` 在 DAM owner 释放 `main.py` 后串行删除 Guest 路由、Portal、长期 `od_guest`、middleware allowlist、service、schema、model/table、migration、前端入口和 OpenAPI；存量 Cookie 统一 401 并清除，禁止 410 或兼容链
- [x] 11.15 `[W1-PROD-DOCS]` 独立实现环境化 FastAPI docs：production 的 `/docs`、`/redoc`、`/openapi.json` 均不可达且生产镜像不打包静态契约；development/test 保留并补 probing
- [x] 11.16 运行 Guest cleanup migration、production docs probing、真实 Cookie 和 two-Workspace RBAC evidence；确认未修改 LightGBM 或 metrics 公式，更新 OpenAPI snapshot、playbook 与 verification evidence
- [x] 11.13 按 `openspec-sync-specs` 将本 change 的 `content-dam-integration-adapter` 与 `content-browser-acceptance` delta 幂等同步到主 specs，保持本 change active
