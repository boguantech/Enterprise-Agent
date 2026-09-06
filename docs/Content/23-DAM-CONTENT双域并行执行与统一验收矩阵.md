# DAM / Content 双域并行执行与统一验收矩阵

## 2026-08-11 continuation evidence handoff

Content evidence bundle fresh：后端全量 `451 passed, 8 skipped`、定向 DAM/RBAC/Settings `86 passed`、OpenAPI `220/301` exact、focused lint/typecheck、前端静态 `19 passed`/typecheck/build、真实 PostgreSQL/compose smoke、真实 Cookie super_admin 第二 Workspace Settings 保存/刷新/恢复和 Content 页面点击均通过。联合 handoff 仍只交付证据与 blocker：真实 manifest、DAM provider/IAM/secret、观测阈值演练、四角色 Cookie、D/C 流量和 G3-G5 未签署；compat/stub/static 不计入联合完成。

## 2026-08-11 分层验收矩阵（当前执行口径）

| 层级 | 可验收范围 | 当前状态 | 不能推出的结论 |
| --- | --- | --- | --- |
| Content-owned readiness | Content 登录/RBAC/Settings、Offer/Knowledge/Asset/Creation、compat 审核与发布账本、草稿/人工发送、Reports/Strategy、API/worker、迁移、OpenAPI、定向 lint/typecheck/build、审计和 fail-closed | 可继续深测；局部定向测试通过 | 不能推出真实 DAM D/C/IAM 流量通过 |
| DAM-real operation gate | 送审、来源素材引用、成片回流按三个 capability 独立开启；每项都需真实 provider、binding、secret、worker 和回调/漂移证据 | 仍按 `[B-DAM]`/`[B-ID-DATA]`/`[B-SECRET]`/`[J]` 阻塞 | 不能把 compat 空列表、stub 结果或静态按钮视为 real 成功 |
| Joint G3–G5 | 四角色 Cookie、双 Workspace 隔离、IAM 撤销传播、观测阈值/通知/恢复演练、canary/rollback 交接 | 未签署 | 不能 archive 或宣称联合生产完成 |

后续深测应优先收口第一层，并为第二、三层准备可复现命令和 blocker 证据；不得通过新增 alias、第二 client、identity ledger、outbox 或 mock 数据来“提前关闭”后两层。

## 2026-07-31 Capability gate 统一验收规则

每个外部动作使用独立能力字段和控件断言：审核提交、来源素材引用、已审核成片回流、外部草稿/发送分别检查 enabled/ready、失败读取、阻断文案和请求计数。关闭或读取失败只影响对应控件；其余 Content 路由、输入、保存、分页、刷新、删除和本地账本必须继续真实可用。`real` 缺 provider/identity/secret/真实流量/环境时结果为 blocker，禁止以 compat、stub 或模拟成功升级；`compat` 只证明兼容路径。

当前 Content 子裁决为 CAP-GATE-01～03 内部通过、CAP-GATE-04 联合阻塞：前端 static 9/9、后端 operation-scoped status 定向文件 10 passed；真实 cookie 下 status/jobs 均 200、发布历史和 Content/策略仿真 CRUD 可用。G3～G5、real-only 控件和 D/C 真实流量未执行，仍按 blocker 处理。

> 状态：执行口径  
> 联合合同：`docs/Content/22-DAM域对接契约清单.md`  
> Content change：`implement-content-side-dam-integration`  
> DAM change：`implement-dam-side-content-integration`  
> 联合 Gate：`add-dam-content-three-flow-production-integration`  
> Content 身份绑定：由 `implement-content-side-dam-integration` 内建；真实双 Workspace binding 数据是 G3 环境输入，不是独立 change  
> 共同账号/权限/设置：Content-owned 项并入 Content change 第 11 组；DAM 权威项归 DAM change；不新建第三个 owner  
> 2026-08-06 设置/角色裁决：系统设置仅 platform global admin；模型设置按当前 Workspace 隔离，由切换后的超级管理员维护；Content 当前只冻结 `super_admin`、`workspace_admin`、`content_user` 三类角色，`normal_user` 不开通 Content 域；Workspace admin 只管理本 Workspace 用户与三类角色绑定，不得管理模型/仿真设置；超级管理员切换后业务数据严格继承 Workspace admin 作用域  
> 2026-08-10 superseded：旧“平台日志设置”与广义 Workspace 模型设置不再实施；设置继承面仅为 `persona_ai_enabled`、`prediction_profile`。`[W1-GUEST-CLEANUP]` 与 `[W1-PROD-DOCS]` 是两个独立 Security owner，分别承担 Guest 全链删除和生产 API docs 关闭；`main.py` 与 DAM owner 串行，`setting_service.py` 继续由 Provider Settings owner 独占。  
> 最后更新：2026-08-06

## 1. 目的

本文只负责调度、依赖和证据汇合，不复制 22 号合同字段，也不替代两个 domain change 的 design/spec/tasks。两个 Agent 各自只修改自己负责的仓库和 task checkbox；可使用同一冻结 fixture 并行实现，跨域真实 provider 未就绪时记录 blocked，双方独立审计通过后统一验收。

## 2. Source of Truth 与责任

| 层级 | Source of Truth | 负责人 | 允许修改 |
| --- | --- | --- | --- |
| 跨域字段、HMAC、状态机 | 22 号合同 + umbrella specs | 双方合同 owner | 先评审再同时更新双方 fixture/OpenAPI |
| Content 技术实现 | `implement-content-side-dam-integration` | Content Agent | 当前 Content 仓库，不修改 DAM 仓库 |
| DAM 技术实现 | `implement-dam-side-content-integration` | DAM Agent | `refactoring_project`，不修改 Content 业务代码 |
| Content DAM identity binding | `implement-content-side-dam-integration` | Content Agent | 在现有 User/Workspace 上做最小 expand、严格 manifest 导入、审计与 fail-closed；不重构登录、不另建 IAM |
| 共同账号/Workspace/权限/设置 | 22 号合同 + 两个 domain change | Content/DAM 各自 owner | Content 负责 global-admin 授权、统一管理入口、安全投影/consumer；DAM 负责权威成员、角色、凭证/provider；联合 Gate 汇总双租户证据 |
| Guest 全链删除 | Content handover + Content change 11.* | `[W1-GUEST-CLEANUP]` | 独立于 DAM IAM；删除路由/Portal/Cookie/middleware/service/model/migration/OpenAPI，`main.py` 与 DAM owner 串行交接 |
| 生产 API docs 关闭 | Content handover + Content change 11.* | `[W1-PROD-DOCS]` | 独立环境门禁；production 关闭 docs/redoc/openapi 且不打包静态契约，development/test 保留 |
| 生产签署 | umbrella change | 联合验收 owner | 汇总证据，不代替单域审计 |

双方共同遵守以下红线：

- Content 复用 `Asset`、`PublishingJob`、`TaskRun`、`PublishingService`、发布中心和 `contentApi`。
- DAM 复用 `UploadTask`、`MediaFile`、`MediaTag`、`ReviewTask`、`FinishedVideo`、OSS client、权限依赖、worker 和 `damApi`。
- 禁止新增平行素材库、审批账本、发布/成片账本、前端请求层或重复页面。
- DAM integration outbox 只承担可靠传输；Content outbound 继续复用 `TaskRun`。
- stub/mock 只证明单域 implementation readiness，不能证明真实联调或生产通过。

## 3. 任务标记

| 标记 | 含义 | 勾选规则 |
| --- | --- | --- |
| `[P]` 或 Content 未标记任务 | 可依据冻结合同独立并行 | 本域代码和本域测试通过即可勾选 |
| `[B-ID-DATA]` | 等待真实 binding manifest/双 Workspace 数据 | Content 模型、迁移、解析器、导入器和 stub 测试可完成；真实数据导入与 G3 验收保持未勾选 |
| `[B-CONTENT]` | DAM 实现等待 Content provider | 可以完成 stub 测试，真实 provider 验收不得提前勾选 |
| `[B-DAM]` | Content 实现等待 DAM provider | 可以完成 consumer/stub 测试，真实 provider 验收不得提前勾选 |
| `[B-DAM-IAM]` | 等待 DAM 权威账号、成员、角色、凭证和管理 provider | Content 权限收紧、安全 DTO/UI 已完成；版本化 path、strict projection/command DTO、撤销语义和 provider fixture 未冻结前，consumer/stub/TaskRun 对账不得猜协议实现，真实统一写入和多租户 G5 不得通过 |
| `[J]` | 联合 Gate | 两域独立审计全部通过后才能执行和勾选 |

Blocked 是允许的交付状态，必须记录缺失 provider、环境、owner 和解除条件；不得改成模拟成功，也不得为了消除 blocked 引入临时字段别名、旧 internal path 或跨仓库业务复制。

## 4. 并行与阻塞依赖矩阵

| 工作流 | Content Agent 可立即并行 | DAM Agent 可立即并行 | 真实阻塞点 | 联合完成证据 |
| --- | --- | --- | --- | --- |
| 合同与安全 | Content tasks 1.*、2.*、4.* | DAM tasks 1.*、2.* | 真实 binding manifest、双方 OpenAPI | 绑定导入审计、固定 HMAC 向量、签名篡改、双 Workspace、OpenAPI 无差异 |
| 审批链路 | Content tasks 2.*、4.1～4.8 | DAM tasks 3.*、4.1～4.8、5.1～5.6 | DAM 4.9 等 Content C-01；Content 9.5 等 DAM D-01/D-02 | 不可变 hash、重复提交、approve/reject、失败不通过、callback replay |
| 素材软引用 | Content tasks 5.* | DAM tasks 6.1～6.9 | DAM 5.7/6.10 等 Content C-02/consumer；Content 9.5 等 D-03～D-05 | 幂等 Asset、短 URL 不落库、标签独立、删除/恢复/reconciliation |
| 成片关联 | Content tasks 6.* | DAM tasks 7.1～7.9 | DAM 7.10 等 Content C-03/C-04/consumer；Content 9.5 等 D-06～D-08 | verified script、approved+available、单主成片、无第三次审批、preflight |
| 前端 | Content tasks 7.* | DAM tasks 8.* | 真实 provider 与登录环境 | 两端无第二 client/mock/fallback，完整 loading/error/denied/terminal 状态 |
| 账号/权限/设置 | Content tasks 11.*（`/settings` global-admin guard、同页 Workspace 模型设置 Tab、超管切换业务隔离、三类固定 Content 角色与 `content_enabled` 门禁） | DAM identity/auth tasks（权威账号、成员、`dam_role`、`content_enabled`、凭证 provider） | DAM IAM 管理合同、邀请 provider、真实迁移数据 | 系统设置 403、模型设置按 Workspace 隔离、超管切换后业务越权 403、normal_user 域访问拒绝、三类角色边界、统一用户管理、分域凭证/角色、撤销传播和对账 |
| 生产运行 | Content tasks 8.*、9.1～9.4 | DAM tasks 9.*、10.1～10.4 | secret、真实 binding manifest、真实 PostgreSQL/OSS/worker、两个 Workspace | 单域 runtime/security/migration evidence bundle |
| 联合验收 | Content tasks 9.5～9.7 | DAM tasks 10.5～10.10 | 上述单域 Gate 全部通过 | 真实 API+browser+failure+canary+rollback 证据 |

## 5. Gate 顺序

| Gate | 进入条件 | 通过条件 | 失败/阻塞处理 |
| --- | --- | --- | --- |
| G0 合同冻结 | 22 号合同和固定 fixture 可读 | 两域 DTO/HMAC fixture hash 一致 | 先修合同，不开始真实联调 |
| G0.5 身份/设置合同冻结 | 22/23 号合同与两个 domain change 可读 | 系统设置（平台默认/Provider/安全策略）与 Workspace 模型设置（超级管理员切换后维护）分层；双层超管作用域、三类固定 Content 角色/`content_enabled` 门禁和 IAM 管理 fixture 无冲突 | 先修原有 specs/tasks，不开放统一写入口 |
| G1 Content 独立审计 | Content 非外部实现完成 | binding 模型/迁移/strict manifest dry-run+import、审计、Content tests、OpenAPI、frontend、双租户 stub、strict validate 通过 | 只回到 Content change 修复 |
| G2 DAM 独立审计 | DAM `[P]` 实现完成 | DAM tests、migration、worker、OpenAPI、frontend、双租户 stub、strict validate 通过 | 只回到 DAM change 修复 |
| G3 Provider 合同 | G1、G2 通过，真实双 Workspace binding manifest 与 provider 环境就绪 | 先原子导入并复读 binding，再完成 D-01～D-08 与 C-01～C-04 双向真实合同测试 | 保留 blocked evidence，不得走 compatibility success |
| G4 三链路 E2E | G3 通过 | 三条 happy path 与 retry/replay/cross-tenant/deletion/reconciliation 全绿 | 定位 owner 后只修对应 domain，重新跑受影响 Gate |
| G5 Canary/生产签署 | G4、两个 domain change、运行安全、rollback drill 通过 | 统一管理、设置隔离、分域凭证、撤销传播和 canary 租户隔离满足阈值，umbrella sign-off | 停止新命令、保留 pending/terminal 事实并回滚 |

G1 与 G2 可以完全并行，完成顺序不构成依赖。Content binding 的模型、迁移、解析、导入、审计、系统设置 global-admin 授权、Workspace 模型设置作用域、超管切换后的业务隔离、三类固定 Content 角色/`content_enabled` 门禁、统一用户管理和 fail-closed 属于 G1；DAM 权威账号、成员、角色、凭证和 provider 属于 G2。G3 可使用受控真实 binding 先验证业务合同，但 G5 多租户生产签署必须关闭 `[B-DAM-IAM]`。G4/G5 不允许跳级。

## 6. 分别审计规则

每个 domain evidence bundle 至少包含：

1. change 名称、commit/构建镜像、OpenAPI hash、contract fixture hash。
2. 未完成/blocked task、责任 owner、解除条件和预计重跑 Gate。
3. migration upgrade/recovery、真实 PostgreSQL、worker crash recovery 结果。
4. 单元、集成、契约、双 Workspace 越权、安全和前端 build 结果。
5. 日志/指标证明无 secret、签名、短 URL、完整私密 payload 泄漏。
6. `openspec validate <domain-change> --strict` 输出。

Content auditor 不替 DAM task 打勾，DAM auditor 不替 Content task 打勾。联合 auditor 只消费两份只读 evidence bundle 和 G3～G5 结果，不以 umbrella task 覆盖单域失败。

## 7. 统一验收完成定义

只有同时满足以下条件，才能声明 DAM/Content 三链路可生产使用：

- Content change 与 DAM change 各自全部非外部任务完成，strict validate 通过。
- Content DAM identity binding 真实、唯一、启用并完成双 Workspace 审计。
- 两个 domain change 的身份/设置任务完成：统一管理页真实可用，DAM 权威身份与 Content 投影可对账，两域凭证分离，Content/DAM 角色分别生效，平台设置仅 global admin 可管理。
- 双方 OpenAPI、固定 HMAC 向量、provider/consumer contract test 无差异。
- 素材、审批、成片三链路真实 API 与浏览器 E2E 全部通过。
- retry、replay、乱序、跨租户、源删除、reconciliation、worker 恢复和 rollback 全部通过。
- real mode 不存在失败后 compatibility confirm、内联 mock 或 simulated success。
- umbrella canary 和最终生产签署完成后，才删除临时 compatibility 路径并归档对应 change。

## 8. 2026-07-30 当前 Gate 账本

| Gate / 标记 | 当前结果 | Owner | 解除条件 / 下一步 |
| --- | --- | --- | --- |
| G0 合同冻结 | Content 侧通过 | 双方合同 owner | Content fixture、HMAC 向量、OpenSpec strict 已通过；仍需 `[B-DAM]` 导入并 diff DAM OpenAPI |
| G1 Content 独立实现 | 部分通过 | Content Agent | SQLite 全量、隔离 PostgreSQL migration/新镜像 health/OpenAPI/binding/TaskRun recovery、定向 D/C stub、前端 typecheck/build 已通过；全仓 frontend lint 仍被 DAM-owned 页面 9 个既有 error 阻塞，Content 触及文件 0 error |
| `[B-ID-DATA]` | blocked | Content 运维 + DAM identity data owner | 提供 `content-dam-bindings.v1` 的两个真实 Workspace/Actor 行、外带 SHA-256 和 active global-admin 导入 actor |
| `[B-DAM]` | blocked | DAM team | 提供 strict DAM OpenAPI、base URL、D-01～D-08 provider、outbox C-01/C-02 consumer 与 C-03/C-04 consumer；不得用 Content stub 代替 |
| `[B-SECRET]` | blocked | 双域运维 | secret store 注入 current/previous key，完成轮换、过期 key、signature/replay 告警 |
| `[B-DAM-IAM]` | blocked | DAM identity/auth owner | 交付版本化 IAM path、strict projection/command DTO、撤销/凭证语义和 provider fixture；Content 已完成本域权限/安全 DTO/UI，合同冻结后才在单一 DAM adapter/TaskRun 上实现 consumer 与对账，真实写入后再复读 |
| Content 新镜像运行证据 | 通过 | Content runtime owner | 隔离 API 镜像 `fbf7e798629c` 已完成 migration、health/OpenAPI、mock binding dry-run/apply、双 Workspace isolation 与 stale TaskRun recovery；验证镜像、容器和测试库已删除 |
| G3 | blocked | 双域 owner | G1/G2 均完成后导入真实 binding，并跑 D-01～D-08/C-01～C-04 provider contract |
| G4/G5 `[J]` | blocked | 联合验收 owner | 按 `DCI-*` 用真实 cookie、两个 Workspace、真实 provider 完成三链路、故障、canary、rollback |

当前禁止动作不变：不修改 DAM 仓库，不替 DAM task 打勾，不把确定性 stub 记为真实联调，不在 provider 未就绪时调用 DAM 或制造 compatibility 成功。

## 9. 2026-07-30 未覆盖链路决策增补

本节是 2026-07-30 对三项既有 change 的历史增补，不创建新 SPEC/change。2026-08-04 确认的共同账号、权限与设置直接分入两个既有 domain change：Content-owned 项进入 Content tasks 11.*，DAM 权威项进入 DAM change/外部 Gate；该裁决不改写本节历史执行结果。代码存在或 stub 测试不能判真实通过；内部可修缺陷记失败，缺少 DAM/identity/secret/monitoring 等仓库外输入才记阻塞。

| 范围 | 当前统一口径 | 复用边界 | Gate |
| --- | --- | --- | --- |
| real worker / probe | 继续使用独立 `content-worker`；API embedded worker=false；real 门禁读取共享新鲜 readiness。probe 只使用 `DAM_CONTRACT_PROBE_VERIFIED`。 | 现有 TaskRun worker、readiness volume、Settings/Compose；不增加 worker、队列或配置别名。 | Content-owned，修复与定向容器测试未通过前 G1 不完整。 |
| real 审批 | `dam_real` legacy confirm/reject 固定 409；只有签名 C-01 可推进 confirmed/rejected。工坊复用 integration status/现有组件呈现真实状态。 | `PublishingService`、immutable snapshot、C-01 receipt、`publishApi/contentApi`；不增加审批状态机或页面。 | Content-owned；真实 C-01 仍受 `[B-DAM]` 阻塞。 |
| MCP | 生产 `ALLOW_OPEN_ACCESS=false`，复用现有 McpToken/Settings/Bearer/last_used_at；无 token 与撤销 token 均 401。 | 不新增静态 secret、token 表或认证中间件。 | Content-owned token 回归必须通过。 |
| Creation/Oransim | `manual/content_studio` 显式异步；`script_writer` 保留自动异步且不得重复。review/creation TaskRun 随 Creation 原子删除。 | 现有策略仿真页/API、`predict.oransim`、CreationService、ContentAuditRecord；不新增表、页面或队列。 | Content-owned fresh API/DB/UI 清理闭环。 |
| frontend | 静态 chunk 一致性和新控件键盘路径阻断；card 与“钱言AI” metadata 同批交付但不单独阻断 real 联调。 | 现有 Compose/PNPM、Button/buttonVariants、Asset card、Next metadata。 | ISSUE-55/57 阻断；ISSUE-56/58 同批非单独阻断。 |
| observability | Content 补齐可测试结构化安全事件；真实规则/阈值/通知/演练保持 `[B-OBS]`。 | 现有 logger/adapter/receipt/TaskRun；不在 Content 自建监控平台。 | 日志子项可完成；生产告警保持 blocked。 |
| frontend lint | Content 触及范围 0 error、全仓 typecheck/build 可形成 Content 子门禁；DAM 页面 9 个 lint error 保持 `[B-DAM-UI]`。 | Content 不越界修改 `frontend/src/app/(dashboard)/dam/*`，也不加 ignore。 | Content 子门禁可独立通过；联合全仓 Gate 继续 blocked。 |
| DAM 联合路径 | DAM 域当前未完成，`[B-DAM]/[B-ID-DATA]/[B-SECRET]`、真实 callback、D/C 流量、双租户和 G3～G5 全部保持阻塞。 | 仅允许 strict fixture、固定向量、compat 与 real fail-closed 证据。 | DAM 交付真实 provider/identity/secret 后 fresh 重放；此前禁止模拟成功。 |

## 10. 2026-07-31 Content 子门禁复验

| 子门禁 | 当前结果 | fresh 证据 | 联合 Gate 影响 |
| --- | --- | --- | --- |
| worker/probe/real 审批/MCP | Content 内部通过 | fresh 独立 worker readiness；canonical probe；legacy confirm/reject 409；production token 回归 | 真实 C-01、D-01～D-08 仍 `[B-DAM]` |
| Creation/Oransim cleanup | Content 内部通过 | manual/studio `not_started`；重复 review 同 ID；1 review/1 TaskRun；4 个 DELETE 204/GET 404、子 DB=0 | 不替代 real DAM 流量 |
| Next chunk/metadata/card | Content 内部通过 | 冷重建、宿主另行 build 后 39 chunk 200；三路由钱言AI标题；390×844 复读 | ISSUE-55 仍缺 fresh Firefox/WebKit 强刷 |
| 键盘 | 代码/静态通过，真实证据阻塞 | 复用 Button/buttonVariants 与原生选择 button；当前 compat 不渲染 real-only 控件，in-app harness 对基线按钮也未派发 activation | ISSUE-57 保持联合阻断；`[B-DAM]` + 三浏览器键盘 harness 后重放 |
| observability | 结构化事件通过 | 字段、级别、脱敏和失败分支测试通过 | 真实规则/通知/演练 `[B-OBS]` |
| frontend lint | Content 子门禁通过 | 0 error/1 warning，typecheck/build 通过 | DAM 9 error `[B-DAM-UI]` 继续阻断联合全仓 Gate |

最新自动化为 backend `363 passed / 8 skipped`、Creation 定向 `72 passed / 4 skipped`、DAM/安全定向 `71 passed`、frontend static 8/8、OpenAPI `223/296` exact parity、三个既有 change strict validate 通过。以上只更新 G1 的 Content-owned 部分；G2、G3～G5 未因此改变。

## 11. 2026-08-11 continuation fresh Content-owned / DAM-real 分层复写

| 验收项 | 当前结果 | 证据 / blocker |
| --- | --- | --- |
| Content 全量回归 | Content-owned 通过 | 显式异步 SQLite `451 passed, 8 skipped`；真实 PostgreSQL 一次性库 `alembic upgrade head` + migration/constraint/lock `3 passed`，数据库已删除 |
| OpenAPI / quality | Content-owned 通过 | `/api/v1/*` runtime 与快照 `220 paths / 301 schemas` exact；focused ruff 通过；5 个 DAM 核心模块 mypy 通过；前端 static `19 passed`、typecheck/build 26 routes 通过 |
| 安全观测 | Content 子项通过，生产告警 blocked | replay/signature/cross-tenant/drift/backlog/dead-letter 脱敏结构化事件有测试；真实阈值、通知路由、触发/恢复演练缺失，标 `[B-OBS]` |
| 真实 binding manifest | blocked `[B-ID-DATA]` | 未发现带 out-of-band SHA-256 的 `content-dam-bindings.v1` 与两个真实 Workspace/Actor；禁止使用显式 mock fixture 标绿。解除后按 `import-dam-bindings --expected-sha256 ... --apply` dry-run/apply/复读 |
| DAM provider / IAM contract | blocked `[B-DAM]` + `[B-DAM-IAM]` | 未交付 strict DAM OpenAPI、D/C provider、版本化 IAM projection/command 与 provider fixture；不得由 Content 猜 alias 或新增 client |
| Cookie / 双 Workspace / G3-G5 | blocked `[J]` | 当前仅 1 个启用 super_admin；已完成其第二 Workspace 两字段保存→刷新→恢复继承子项，缺四角色真实 Cookie、真实 DAM 流量、secret 与联合 Gate 证据 |

本节最新结果只更新 Content-owned readiness，不关闭任何外部 Gate；在真实 manifest、provider、IAM、secret、观测和四角色 Cookie 齐备前，不得声明三链路联合生产、canary/rollback 签署或 archive。

## 12. 2026-08-24 Provider capability governance Content-owned fresh acceptance

本节依据 `add-workspace-scoped-provider-capability-governance` 最新 SPEC、Golden Seed 双 Workspace 数据和现有 `docker/content` 容器补充。以下结果只证明 Content-owned Provider 治理、真实 Cookie 和既有业务链路；不改变 DAM provider、IAM、secret、观测或 G3-G5 联合 Gate 的阻塞状态。

| 验收 ID | 业务链路 | 角色 / 前置数据 | 真实点击与后端复读 | 结果 / 口径 |
| --- | --- | --- | --- | --- |
| `PROVIDER-RBAC-01` | 双 Workspace Provider 安全投影与控制面隔离 | Golden `super_admin`、两个 `workspace_admin`、两个 `content_user`；真实 HttpOnly Cookie | 逐角色登录 `/settings` 与 Content 页面；读取 `/auth/me`、Offer、`/capabilities`；普通角色访问 Provider/模型控制面返回 403；页面不出现 key、endpoint、Provider config ID 或 secret 字段 | **Content-owned 通过**；证明 Workspace 隔离和安全投影，不证明 DAM IAM 或联合生产 |
| `PROVIDER-AUTH-02` | Provider–Workspace 授权、撤销与跨租户零副作用 | Codex 文本授权、Right Codes 图片授权均绑定两个 Golden Workspace | 全局管理员撤销源 Workspace 图片授权；真实 Cookie 复读源 Workspace `image_gen.enabled=false`、克隆 Workspace 仍为 `true`；随后恢复同一授权关系并复读 active 状态 | **Content-owned 通过**；撤销只影响单条关系，未读取密钥值，不把恢复动作写成 DAM 撤销传播 |
| `PROVIDER-REAL-03` | Provider 实际生效的素材、场景与 Assistant 业务链路 | Golden Provider 配置已由现有 Fernet 封装注入 | 浏览器点击场景选择、素材上传/识别和 Assistant 发送；复读真实请求、SSE/tool start-end、持久化结果、失败分支和清理结果 | **Content-owned 通过**；Codex/Right Codes 使用既有 resolver、adapter、Asset/TaskRun/Assistant 链路，不以配置存在或静态按钮代替真实调用 |
| `CONTENT-CONFIRM-04` | 用户确认内容进入待发布/发布任务 | Golden Workspace 内容与现有 review channel；不创建 Content 审批中心 | 浏览器打开发布前确认，提交用户确认；复读发布任务状态和页面刷新结果；确认没有本地 Provider 审批表单、隐藏自审、伪造外部审批事实 | **Content-owned 通过**；Content 只保留确认事实和待发布状态，未来 DAM/工作流审批仍属外部 Gate |

本节验收后的矩阵口径：Provider 治理 change 的 Content-owned 任务、真实 Golden Cookie/RBAC、安全投影、授权撤销、实际 Provider 业务调用和“用户确认→待发布”已形成通过证据；DAM 真实 provider、IAM manifest、secret、D/C 流量、观测演练以及联合 G3-G5 仍保持 `[B-DAM]` / `[B-DAM-IAM]` / `[B-SECRET]` / `[J]` 阻塞，不得因为本节通过而归档 DAM 联合 change 或宣称三链路生产完成。
