# Content 侧 DAM 集成代码复用审计

## 2026-08-11 continuation reuse verification

本轮没有新增 identity ledger、DAM client、outbox、素材库或共享密码表。复用图对应实现已通过 Content 全量 `451 passed, 8 skipped`、DAM/RBAC/Settings 定向 `86 passed`、唯一 `DamContractClient` ghost scan、focused lint/typecheck、前端静态/typecheck/build 和真实 Content compose/Cookie smoke；真实 DAM provider、manifest、IAM contract、四角色 Cookie 和联合 G3-G5 仍保持 blocker。

> 审计日期：2026-07-30  
> 范围：当前 Content 仓库后端、前端、Alembic、测试与 `implement-content-side-dam-integration`  
> 修改边界：已按本文复用图完成 Content-owned 实现；未修改 DAM 仓库、未新增平行业务账本/页面/请求层

## 0. 实施后复核

| 层 | 落点 | 复用结果 |
| --- | --- | --- |
| identity | `User`、`Workspace`、`dam_identity_service`、`app.cli import-dam-bindings` | 只增加 nullable binding 与 strict manifest；本地 cookie/User.workspace_id 主权不变 |
| reliability | `TaskRun` active unique/savepoint、`InboundDamReceipt` | outbound 继续用 TaskRun；receipt 只存 transport nonce/event/body hash/safe response，不成为业务账本 |
| approval | `review_list`、`PublishingService`、`PublishingJob.payload_snapshot/snapshot_hash`、C-01 | compat 复用既有 helper；real 原子 job+task、执行前复核、单调 callback，删除旧同步 `_post_json`/callback key/alias |
| media | `AssetService`、现有 Asset/file/thumbnail、C-02/reconciliation | 只保存 soft source identity/version/hash/tag snapshot，不复制二进制/短链，不覆盖用户标签 |
| video | `PublishingService`、现有 PublishingJob/executor、C-03/C-04 | 一个 approved+available 成片创建新的 confirmed video job；原脚本不变、无第三审批、执行前 D-07 重验 |
| frontend | `assetsApi`、`publishApi`、现有内容工坊/发布中心 | 全部通过 contentApi；无 `damApi`、`dam_token`、page fetch、inline mock、失败模拟成功或重复页面 |

本次验证已证明 Content implementation readiness：D-01～D-08 确定性 strict stub、C-01/C-02 receipt、C-03/C-04 Workspace 投影、HMAC 固定向量、SQLite 全量回归、隔离 PostgreSQL migration/约束/并发锁、前端 typecheck/build 和 OpenSpec strict。可重现命令、版本、失败证据与 blocked owner 见 `verification-evidence.md`。真实 DAM provider、真实 binding 数据和联合浏览器验收仍 blocked，不得从这些结果外推生产可用。

## 1. 审计结论

Content 不缺第二套素材、审批、发布、任务、审计或前端请求能力。缺口集中在：明确的 DAM 身份投影、严格跨域 adapter、数据库并发幂等、incoming replay receipt，以及把旧同步骨架接入现有聚合。

旧文档所称的独立 IAM 前置 change 在仓库中不存在。继续等待它会让所有 real-mode 工作永久 blocked；最小 binding 必须作为本 Content change 的基础任务实现，但不得扩展成登录重构或共享 IAM。

### 1.1 2026-08-04 共同账号、权限与设置增量审计

| 范围 | 现有可复用事实 | 当前缺口 | Content-owned 收口 |
| --- | --- | --- | --- |
| 管理入口 | `/admin/users`、`adminApi`、`/api/v1/admin/accounts`、`/api/v1/workspaces` 已存在且由 global-admin guard 保护 | 页面未展示 binding、分域角色/凭证或 DAM 权威状态 | 原页面/组件/API 增量扩展，只走 `contentApi`；不新增管理页或第二 client |
| Content 身份 | `User`、`Workspace`、六个 DAM binding 字段、strict manifest/resolver 已实现 | binding 不是共同账号生命周期；Content 仍是单 Workspace 本地授权 | 保留分域认证和本地主键；只增加安全管理投影/consumer，不建共享 User/membership 表 |
| Content 角色 | `is_admin` 与 `CONTENT_GLOBAL_ADMIN_EMAILS`/`require_global_admin_user` 已存在 | 当前只有二态，无法表达 `super_admin|workspace_admin|content_user` 三类角色和 `normal_user` 未开通 Content | 本阶段冻结三类固定 Content 角色与 `content_enabled` 门禁；`normal_user` 不得访问 Content；复用现有 guard，不信任 DAM `content_role`；模板/权限包后续另行冻结 |
| 系统设置 | `setting.py`、setting service、`SystemSetting`、McpToken、Provider/scene/media capability API 已存在 | LLM、Oransim、MCP Token、日志、media capability 等多数只用 `require_admin_user`，数据却是全局 scope | 系统设置收紧为 `require_global_admin_user`；普通 Workspace admin 403/no-disclosure |
| Workspace 模型设置 | 现有 `/settings` 页面/SWR/request state、LLM/Oransim/scene-routing、capability preset、quota 和 Workspace scope 可复用 | `LLMConfig`/`SystemSetting` 无 Workspace scope，`LLMConfig.api_key` 还是明文列，尚无“模型设置”Tab；当前代码不能证明租户隔离 | 在原 `/settings` 内新增 Tab，由切换到当前 Workspace 的超级管理员维护；复用现有 service/组件并补 scope；API Key 改为部署主密钥应用加密密文+版本+脱敏状态；Workspace admin/普通 User 403；不能证明 same-Workspace 授权则 fail closed，不新建路由/通用 settings 表 |
| 超级管理员作用域 | `account_context_service` 已支持 `X-Workspace-Id` 与 Workspace 切换 | global admin 当前可直接绕过业务 scope，不能表达“切换后继承 Workspace admin” | 管理元数据可跨租户；选定 Workspace 后业务/模型/仿真查询和写入复用当前作用域，禁止旁路 |
| DAM 权威事实 | DAM 现有 User/Workspace/WorkspaceMember、`dam_role`、`content_role`、`content_enabled` 和 auth routes | Content 不消费成员/角色/凭证生命周期；DAM `content_role` 没有冻结映射，旧代码仍称共享 JWT | Content 复用单一 HMAC adapter 做 typed consumer/stub；真实 provider 标 `[B-DAM-IAM]`，不复制 DAM 表或 JWT |
| 凭证 | Content 已有 reset-password；两域各有独立 password hash | 统一页面若共用密码会破坏分域认证 | 仅触发域内邀请/重置并展示安全状态；禁止复制密码/hash/token |
| 可靠恢复 | `TaskRun`、binding resolver、`ContentAuditRecord` 已存在 | DAM 权威写后 Content 投影失败尚无管理用例 | 复用现有 TaskRun/Audit 完成幂等重试和对账；不新增 identity ledger/outbox |

显式冲突裁决：共同账号/权限/设置不再新建 24 号文档或第三个 OpenSpec owner。Content-owned 项按 tasks 11.* 接续本 change；DAM 权威成员/角色/凭证 provider 归 DAM change；22/23 号合同和 umbrella Gate 只定义边界与联合证据。“租户管理员维护模型设置”被裁决为“超级管理员切换到该 Workspace 后维护”，Workspace admin 不管理模型/仿真设置。此前记录的“预设权限包组合 Workspace-local 模板”被最新业务裁决 supersede：当前只实现三类固定 Content 角色，模板/权限包另行评审。

## 2. 代码复用图

```mermaid
flowchart LR
    Cookie["真实 cookie/JWT"] --> Account["account_context_service<br/>本地 User.workspace_id 授权"]
    Account --> Binding["现有 User / Workspace<br/>最小 DAM UUID binding + resolver"]
    Binding --> Client["单一 DAM contract adapter<br/>DTO / RFC8785 / HMAC / timeout / error"]

    ReviewUI["现有内容工坊审核队列"] --> ReviewAPI["现有 review-list API"]
    ReviewAPI --> Snapshot["唯一 canonical snapshot builder"]
    Snapshot --> Job["现有 PublishingJob<br/>payload_snapshot + snapshot_hash"]
    Snapshot --> Task["现有 TaskRun<br/>dam.review.submit"]
    Task --> Client
    Client --> ReviewTask["DAM ReviewTask（外部 provider）"]
    ReviewTask --> Callback["现有 /publish/callback<br/>升级为 HMAC receiver"]
    Callback --> Receipt["新增最小 inbound receipt<br/>仅传输防重放"]
    Receipt --> Job
    Job --> PublishUI["现有发布中心 / 状态组件"]

    Media["DAM MediaFile（外部 provider）"] --> Client
    Client --> AssetSvc["现有 AssetService / AssetRepository"]
    AssetSvc --> Asset["现有 Asset<br/>scope_type=workspace + scope_id"]
    Asset --> AssetRoute["现有 file / thumbnail 路由"]
    AssetRoute --> AssetUI["现有素材 Tab / card / drawer"]

    Video["DAM FinishedVideo（外部 provider）"] --> Client
    Client --> PublishSvc["现有 PublishingService<br/>专用成片应用动作"]
    PublishSvc --> VideoJob["新的现有类型 PublishingJob<br/>不是新账本"]
    VideoJob --> Executor["现有 executor / TaskRun"]

    Binding --> Audit["现有 ContentAuditRecord"]
    Client --> Audit
    Receipt --> Audit
```

## 3. 逐能力复用与缺口

| 目标 | 直接复用 | 当前事实 | 只补的最小缺口 |
| --- | --- | --- | --- |
| 本地认证/租户 | `app/application/account_context_service.py`、`User.workspace_id` | 已拒绝非真实用户、未绑定 Workspace 和跨 Workspace header | User/Workspace DAM UUID 投影、resolver、执行前复核 |
| binding 导入 | `app/cli.py`、application service 结构 | 已有 direct-DB 管理 CLI，但无外部 identity importer | 一个 strict manifest parser/import service 与 CLI subcommand |
| binding 审计 | `ContentAuditRecord`、`quota_service.create_content_audit_record` | 已有 actor/workspace/capability/object/status 与 JSON 摘要 | 安全 binding audit schema；禁止 email/名称/完整 manifest |
| 审批账本 | `PublishingJob.payload_snapshot/review_status/approval_status/remote_refs` | 已有 compat 与旧 DAM ref；callback 当前不推进终态 | snapshot_hash、单调 callback、真实 pending 状态 |
| outbound 可靠任务 | `TaskRun`、handler registry、worker recovery | 已有 retry/claim/stale-lock；`unique_key` 没有 DB unique | active partial unique + savepoint-safe enqueue + DAM handlers |
| inbound 防重放 | 无可复用业务表；业务状态继续复用 PublishingJob/Asset | 不能把 nonce/event 塞进业务 JSON 充当可靠收据 | 一个最小 transport receipt 表 |
| 素材 | `AssetService`、`AssetRepository`、`Asset.metadata_json/tags_json` | Asset 租户字段是 `scope_type/scope_id`，没有 `workspace_id` | `source_domain/source_resource_id` + partial unique；其余放 source snapshot |
| 素材访问 | `/assets/{id}/file`、`/thumbnail`、`assetsApi` | 已有 cookie 授权、统一前端 URL | DAM source 时 server-side D-05 resolve/proxy；URL 不落库 |
| 送审 HTTP | 旧 `PublishingService._post_json` | 同步 urllib、`X-Callback-Key`、宽松 alias、请求内调用 | 删除旧路径，建立一个 typed adapter |
| review-list | `api/review_list.py`、`create_compatibility_approved_job` | 整批事务已存在；当前总是 compat confirmed | 显式 `compat|real` 分支，real 原子建 job + TaskRun |
| 成片发布 | `PublishingService`、`PublishingJobRepository`、发布中心、executor | `create_job` 强制 review channel；compat helper 会写错误 bypass | 同一 service 内专用 channel-free confirmed video job 动作 |
| Content 前端 | `contentApi`、`assetsApi`、`publishApi`、SWR、现有页面 | Content 页面已集中走 Content 后端；发布中心已有审批 ref 展示 | 增量 DTO/控件/状态，不 import `damApi` |
| 验收 | 后端 pytest、Node 静态测试、Playwright、OpenAPI snapshot | 有旧骨架/compat 测试；缺 migration/provider/identity/replay 覆盖 | 新增 identity/migration/contract/two-workspace/real-cookie 证据 |

## 4. 实施前关键代码事实（由第 0 节实施后复核 supersede）

### 4.1 身份和授权

- `app/models/user.py` 只有本地 email/password/active/admin/workspace；`app/models/workspace.py` 只有 Content 业务资料和 active/test，没有 DAM binding。
- `account_context_service.enforce_request_workspace_id`、`require_account_workspace_id`、`resolve_request_workspace_scope` 已是 Content 本地授权唯一复用点。
- 当前应用关系近似“一账号一个 Workspace”；不需要另建 membership。本 change 只投影 DAM Actor/Workspace，不改变该关系。
- `app.cli` 已用 argparse + `async_session_factory` 承载受控管理操作，应扩展现有入口，不另建身份导入脚本或产品 API。

### 4.2 审批

- `PublishingService.create_compatibility_approved_job` 明确写 `review_mode=dam_compatibility_bypass`、`delivered/confirmed`，只能留给 compat。
- `submit_dam_review` 直接在请求内调用 `_submit_dam_review_request`；`_post_json` 使用 `urllib`、15 秒固定 timeout 和 `X-Callback-Key`。
- `_extract_dam_review_task_id` 接受 `review_task_id/task_id/id`，`_extract_dam_review_url` 接受三个 URL alias，与 strict contract 冲突。
- `apply_dam_review_callback` 只更新 `remote_refs.dam_review`，现有测试还明确断言 `approval_status` 保持 pending；real contract 必须替换这一历史期望。
- `_build_dam_review_payload` 使用可变 Creation ID 作为 target、接受 callback URL body，并未生成 canonical snapshot/hash/Actor envelope。

### 4.3 TaskRun

- model 有 `unique_key`，migration 只创建 task_type/entity/status 索引，没有 unique index。
- `enqueue_task` 的先查后插存在竞态；IntegrityError 后调用整个 session rollback，会回滚同事务内新建的 PublishingJob。
- worker 的 claim、attempt、retry、stale-lock recovery 和 handler registry可以直接复用。

### 4.4 Asset

- `Asset` 的租户事实是 `scope_type/scope_id`。change 旧文案中“Asset.workspace_id”是错误实现暗示，已改为 `scope_type=workspace + scope_id`。
- `metadata_json`、`tags_json` 足够保存 DAM source snapshot 与 Content 独立标签；只有稳定 source identity 需要显式列和数据库唯一约束。
- `/assets/{id}/file|thumbnail` 已有 Content cookie 授权，是 D-05 server-side resolve/proxy 的复用位置。

### 4.5 前端

- `frontend/src/lib/request/dam.ts` 只定义并导出独立 `damApi/dam_token`；本次审计未发现 Content page/helper 使用它。
- `assetsApi`、`publishApi` 已集中使用 `contentApi`；内容工坊使用 SWR 读取 review-list/jobs，发布中心已有 Asset 证据选择与 DAM review ref 的内部读取。
- canonical 静态测试要求发布中心不出现用户可见 `DAM` 文案。新 UI 应显示“审核中/已通过/已驳回/成片”等业务术语。
- `frontend/src/app/(dashboard)/dam/*` 仍含 `mockVideos/mockScripts/mockAuditItems`。这些是 DAM-owned 页面事实，不属于本 Content change；不得为消除扫描结果越界修改。

### 4.6 Migration 和测试

- Alembic 当前单一 head 为 `dam2_nullable_compat_channel`。
- 现有 migration 测试主要是读取 migration 文件字符串，没有覆盖真实 upgrade/constraint/rollback。
- 本 change 必须先扫描历史 active TaskRun 重复 key，再创建 partial unique；发现冲突需 exact IDs 阻塞，不能静默删除。
- 真实 binding 无安全可推断 backfill。migration 只能默认 unbound/disabled；真实数据由 strict manifest 导入。

## 5. 显式文档冲突与裁决

| 冲突 | 代码/文档事实 | 本 change 裁决 |
| --- | --- | --- |
| repo `AGENTS.md` 写“Content 后端完全复用、不迁表、不改 ORM” | 新合同要求身份唯一、snapshot hash、source identity、receipt 和 DB 并发约束；用户本轮明确要求把最小模型/迁移并入任务 | 本轮只改文档，不改业务代码；apply 前必须把“允许最小 expand、禁止重写/迁表/复制 ORM”作为经 owner 确认的例外，不把规划误写成已获实施授权 |
| 22/23 与旧 change 等待独立 IAM 前置 | 仓库中不存在该 change | 移除幽灵依赖；Content G1 负责实现，G3 只等真实 manifest 数据 |
| `frontend/AGENTS.md` 要求 DAM/Content 双 localStorage token | 根 handover 与 canonical acceptance 要求 Content 真实 cookie；跨域 HMAC/短 URL不能进浏览器 | 独立 DAM 页面可保留；Content 三链路只走 `contentApi` 后端代理 |
| canonical browser spec 只允许 DAM 未落地 compat | 新 change 要增加 real mode | 新增完整 MODIFIED delta，保留 compat scenario 并增加 real scenarios |
| umbrella/design 写复用 `PublishingService.create_job` | 当前方法强制 review channel；compat helper会写 bypass | 在同一 PublishingService/repository 内加专用成片动作，不新建 service/ledger |
| 旧 test 断言 DAM callback 不确认 job | 22 号合同要求 approved/rejected 推进终态 | 旧测试属于骨架期；apply 时改为单调终态、replay/hash/Workspace 测试 |

## 6. 风险

| 风险 | 影响 | 控制 |
| --- | --- | --- |
| binding manifest 来源或 owner 不明确 | 无法真实导入 | `[B-ID-DATA]`；需要 schema v1、out-of-band SHA-256、active global-admin actor |
| historical TaskRun active key 重复 | unique migration 失败 | upgrade 前扫描并阻塞，不自动清理 |
| `snapshot_hash` 历史 NULL/异形 JSON | callback/查询兼容 | expand nullable；real 新写强制；受控 hash-only backfill |
| receipt 变成第二业务账本 | 域事实分裂 | receipt 禁止业务状态/公开 CRUD，TTL 清理 |
| Content proxy 短期 URL 增加带宽 | API 资源压力 | 流式/timeout/body limit；不缓存长期 URL |
| real 全局开关扩大故障 | 多租户提交受阻 | canary 实例、preflight、停止新提交、事实不回退 |
| 原始标识/URL 日志泄漏 | 安全与租户泄漏 | hash/稳定码日志、自动安全断言、禁止完整 payload |
| 两套 DAM client 并存 | 合同漂移 | 删除旧 `_post_json`；静态检查 Content 不 import `damApi` |

## 7. 阻塞项

| 标记 | 当前缺失 | Owner | 解除条件 |
| --- | --- | --- | --- |
| `[B-ID-DATA]` | 两个真实 Workspace/Actor 的 binding manifest、外带 SHA-256、授权导入 actor | Content 运维 + DAM IAM 数据 owner | `content-dam-bindings.v1` dry-run/apply/复读/审计全部通过 |
| `[B-DAM]` | DAM OpenAPI、D-01～D-08、HMAC vector/provider、base URL | DAM team | strict OpenAPI/provider contract 无差异 |
| `[B-DAM-IAM]` | DAM 权威账号/Workspace/成员/角色/凭证管理 projection/command provider | DAM identity/auth owner | strict IAM provider contract、分域邀请/重置、撤销传播和双 Workspace 对账通过 |
| `[B-SECRET]` | current/previous key 的 secret-store 注入与轮换窗口 | 双域运维 | preflight、轮换和过期 key 测试通过 |
| `[B-ENV]` | 真实双 Workspace、PostgreSQL、Content/DAM worker/前端联调栈 | 联合验收 owner | G1/G2 后可重复构建并健康 |
| `[B-BOUNDARY]` | 已解除：repo `AGENTS.md` 的历史“不改 ORM/不迁表”与最小 expand 冲突 | 用户/仓库 owner | 用户本轮明确授权 binding/source/hash/receipt/unique 的最小 expand；仍禁止 ORM 重写、迁业务表或 DAM-owned 实现 |

## 8. 可执行顺序

1. G0：冻结 00/22/23、proposal/design/spec/tasks 与两份 delta；strict validate。
2. Identity first：User/Workspace nullable expand → strict manifest parser → dry-run/import/audit → resolver/fail-closed → tests。
3. Reliability foundation：TaskRun active unique/savepoint → receipt → HMAC/client/DTO → 固定向量与错误测试。
4. Approval first vertical slice：canonical snapshot → real transaction → D-01 worker → C-01 monotonic receiver → executor gate。
5. Media slice：Asset source identity → D-04 import → D-05 proxy → C-02/reconciliation → tag/deletion tests。
6. Video slice：D-06/D-07 projection → PublishingService 专用动作 → new confirmed video job → execution preflight。
7. Frontend：只扩展 `assetsApi/publishApi` 和现有页面，补 business-state UI 与静态门禁。
8. G1：全部 Content unit/migration/PostgreSQL/OpenAPI/frontend/container evidence。
9. G3：导入真实 binding manifest，接真实 DAM provider，跑双向合同与双 Workspace。
10. G4/G5：真实 cookie E2E、failure/replay/deletion/reconciliation、canary、rollback；联合签署后才删除 compat。

## 9. 2026-08-11 深测边界与代码/文档差异复核

本次复核冻结“Content 全功能可用”的分层定义：Content-owned readiness 可以独立深测并保持生产可用；DAM-real 素材/审核/成片、IAM 和联合浏览器只按 operation-scoped gate 开启。这样既不因 DAM 缺失阻断本地 Content，也不把 compat/stub 误写成联合生产。

| 复核项 | 代码事实 | 文档修订结论 |
| --- | --- | --- |
| 安全观测 | `log_dam_security_event()` 输出脱敏结构化事件；TaskRun 终态失败输出 dead-letter；测试覆盖 replay/signature/cross-tenant/drift/backlog | 8.8 Content 子项可通过；`[B-OBS]` 的指标阈值、通知和触发/恢复演练仍保持 blocked |
| OpenAPI/质量门禁 | 当前 `/api/v1/*` 快照为 220 paths / 301 schemas；DAM 定向 Ruff、前端静态/typecheck 通过 | 9.3 只表示 Content-owned 定向验证；全仓 lint 的 DAM-owned 错误和任何未执行的全仓 Python lint 不得改写为全绿 |
| 真实输入 | 仅有显式 `mock_content_dam_bindings_v1.json`；没有真实 manifest/provider/IAM fixture | 9.5/9.6/11.7/11.10/11.11 继续按 owner blocker 记录，禁止补猜测协议 |
| 浏览器证据 | 当前只有 super_admin 第二 Workspace 设置子分支；real-only 键盘和四角色 Cookie 未签署 | 9.7/9.8/10.7/11.12 保持未勾选；子分支证据不得升级为 G5 |

已发现的可修正文档问题：manifest CLI 需要 `--manifest <path>`；IAM 解除后复测文件尚未存在，命令只能作为解除条件模板；历史 OpenAPI 数量和旧 Settings/IAM 段落必须以最新日期章节覆盖，不得混用。
