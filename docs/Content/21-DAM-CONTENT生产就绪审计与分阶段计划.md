# DAM / CONTENT 生产就绪审计与分阶段计划

## 2026-08-23 当前版本审批与 Provider 边界覆盖

- 当前 Content 版本不提供人工内容审批中心，也不把兼容期“用户确认后待发布”写成 DAM/外部审批通过；Content 只保留未来送审、回调和状态投影接口。
- DAM/工作流系统负责审批人员、规则、队列、审批审计和审批主事实；Content 负责不可变提交快照、业务发布账本和状态门禁。
- Provider 配置、密钥生命周期、配额、价格和成本不属于 DAM，也不应扩展为 Content 的完整控制面；过渡期 Content 仅保留全局管理员管理、最小 Workspace 授权投影和本地 adapter 调用。
- 本节只调整当前业务职责边界，不改变未来真实 DAM 三链路合同；具体联调仍以真实 manifest、IAM、签名、幂等和双 Workspace 证据为准。

## 2026-08-11 continuation fresh Content-owned gate

本轮 Content-owned 结果为：全量 `451 passed, 8 skipped`；运行时 OpenAPI 与快照 `220 paths / 301 schemas` 对象级相等；focused Python lint/typecheck、前端静态 `19 passed`、typecheck、26-route build、真实 PostgreSQL/Content compose smoke 和真实 Cookie Settings/Workspace/Content 页面回放通过。当前生产容器仍为 compat、0 active DAM binding，DAM OpenAPI/provider、IAM projection/command、secret、真实四角色 Cookie 与观测演练缺失；G3-G5、9.5/9.6/9.7/9.8/11.7/11.10/11.11/11.12 继续 blocked，不使用 mock/stub/compat 代替。

## 2026-08-11 Content-owned readiness 与 DAM-real 生产门槛分层

本审计将“Content 全功能可用”定义为 Content-owned readiness：本地内容业务、compat 审核/发布账本、权限与 Settings、API/worker、迁移、审计、错误可见和 operation-scoped capability gate 均可独立运行与深测。DAM provider、binding、secret、IAM 合同、真实 Cookie 或观测栈缺失时，只关闭对应 real-only 动作，不能使 Content 本地 CRUD、分页、刷新、删除和历史账本失效。

“生产就绪/联合生产完成”仍是更高门槛：必须补齐真实 `content-dam-bindings.v1`、权威 DAM OpenAPI/D/C 流量、IAM projection/command contract、四角色 Cookie、双 Workspace、secret 轮换、告警阈值/通知/恢复演练和 G3～G5 证据。当前只能继续推进 Content 深测和 blocker 交接，不能用 mock/stub/compat 或静态 UI 代替 real 证据。

以下历史章节中标记为 superseded 的广义 Settings、旧 IAM 前置、旧 OpenAPI 数量和旧浏览器状态只用于追溯；本节及最新日期章节是当前验收口径。

## 2026-08-06 批次：多租户设置/角色增量事实

> **Superseded（2026-08-10）**：旧“平台日志设置”和广义 Workspace 模型/API Key/Agent/仿真/业务规则/数据参数/额度不再是产品范围。Wave 1 只实现 `persona_ai_enabled`、`prediction_profile` 的全局默认与 Workspace override，以及固定角色/域开通边界；Guest 全链删除与生产 API docs 关闭分别登记为 `[W1-GUEST-CLEANUP]`、`[W1-PROD-DOCS]` 独立 owner。历史事实保留，不静默融合。

- 已确认将“系统设置”与“模型设置”拆层：系统设置继续是 platform global admin 的平台默认/Provider/安全策略入口；模型设置是当前 Workspace 的隔离配置，但由切换到该 Workspace 的超级管理员维护，Workspace admin 不得写入模型、仿真或数据参数。
- 已确认租户 API Key 使用应用加密后存 Content DB（密文/版本/脱敏状态），主密钥由 channel_secrets Fernet 封装/env 注入；当前 `LLMConfig.api_key` 明文且无 Workspace scope，迁移、轮换和 no-disclosure 验收仍未完成。
- 超级管理员的管理元数据权限与业务数据权限分离：未选 Workspace 可管理租户、Workspace、账号和模板元数据；选定 Workspace 后业务数据、仿真数据和模型配置遵循该 Workspace admin 作用域，后端不得因 `is_global_admin` 直接放宽业务查询。
- Content 当前阶段冻结三类角色：`super_admin`、`workspace_admin`、`content_user`；`normal_user` 视为未开通 Content 域的用户。Workspace admin 的 Content-owned 权限范围收敛为本 Workspace 用户新增/编辑/停用、邮箱、Content 密码重置和三类角色绑定；普通 `content_user` 无用户列表、角色管理或设置权限。可组合权限包/Workspace-local 模板暂不实现，作为后续未决。
- **2026-08-11 状态复写**：第 11 组已完成 Content-owned 的三类固定角色、`content_enabled`、`/admin/users`、global-admin Settings guard、双 Workspace 两字段 override、分域安全状态和 no-disclosure 回归；旧 `LLMConfig`/广义 Workspace 设置/API Key 范围已 superseded，不再实施。剩余 11.7/11.10/11.11 只因 DAM 权威 IAM projection/command 合同与 provider fixture 未冻结而标记 `[B-DAM-IAM]`，11.12 的四角色真实 Cookie/G5 标记 `[J]`；不得由 Content 自创协议或第二 client。

## 2026-08-04 批次：共同账号、权限与设置缺口

本批次原始缺口已由 2026-08-11 状态复写：三链路最小 DAM UUID binding、Content 固定角色、统一管理入口与两字段 Settings 权限已在 Content 侧实施并回归；共同账号的 DAM 权威成员/`dam_role`/邀请重置、撤销传播、对账和真实四角色浏览器证据仍未闭环。DAM 遗留 `content_role` 不得映射为 Content 权限，浏览器不得直连 DAM。

目标边界和显式冲突已直接融入 22/23 号合同；Content-owned 可执行项统一并入 `implement-content-side-dam-integration` 第 11 组 tasks，DAM 权威成员/角色/凭证能力继续归 DAM change 和联合 Gate。未完成统一管理、platform settings 权限收紧、分域邀请/重置、撤销传播、对账和真实双 Workspace 证据前，本文“未达到多租户生产门槛”的结论保持不变。

> 审计对象：
>
> - Content：`C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters`
> - DAM：`C:\Users\24965\Desktop\refactoring_project`
>
> 本文采用“批次记录”方式维护。每一批先记录证据，再记录结论和下一步；未完成项不会标记为“已可生产”。
>
> 2026-07-28 已固化 OpenSpec change：`add-dam-content-three-flow-production-integration`。本文负责事实、审计和阶段计划；规范性行为、状态机、合同和可执行任务以该 change 的 `proposal.md`、`design.md`、`specs/*/spec.md`、`tasks.md` 为准。当前 change 为 apply-ready，不表示实现已完成。

## 0. 审计口径

“完成”分为三个层次，不能混为一个百分比：

1. **代码实现**：路由、模型、服务或页面是否存在。
2. **可验证**：是否有自动化测试、真实容器或浏览器证据。
3. **可生产**：是否通过安全、租户隔离、可靠性、运维和回滚门禁。

本阶段的业务目标仍按三条主链路审计：

1. DAM 图片/素材被 Content 引用、打标，并保留素材归属。
2. Content 脚本/图文生成不可变提交快照，送 DAM 审批，审批状态回传。
3. DAM 成片与 Content 发送任务关联；审批完成后可在 Content 发布中心生成新的发送任务。

## 批次 1：基础验证与当前基线（2026-07-28）

### 1.1 已确认的验证结果

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| Content 前端 TypeScript | 通过 | `frontend` 执行 `pnpm typecheck`，`tsc --noEmit` 退出码 0 |
| OpenSpec 全量校验 | 通过 | `openspec validate --all`：20/20；其中 change 16/16、spec 4/4 |
| Content 测试显式 SQLite 收集 | 通过 | `DATABASE_URL=sqlite+aiosqlite:///./.pytest-temp-audit.sqlite3 python -m pytest --collect-only -q`：308 tests |
| Content 测试显式 SQLite 执行 | 通过 | 同一 SQLite 配置：303 passed, 5 skipped |
| Content OpenAPI 快照 | 已存在 | `docs/Content/api-contracts/openapi-schema.json`：218 paths、276 schemas |
| DAM Python 语法 | 通过 | `python -m compileall -q apps/api-dam` 通过；仅第三方依赖出现 SyntaxWarning |
| DAM 自动化测试 | 缺失 | `apps/api-dam` 未发现测试目录/测试文件，不能形成与 Content 等价的回归门禁 |

### 1.2 当前验证边界

- Content **默认环境**下 pytest 收集曾因 `DATABASE_URL` 使用同步 `psycopg2` 而被 SQLAlchemy async engine 拒绝；这不是业务测试失败，但说明默认 CI/本地入口不稳定。生产/CI 必须固定异步驱动并在启动前校验。
- Content 的 303/5 结果只证明当前 SQLite 测试配置下的单元/契约行为，不证明真实 PostgreSQL、OSS、DAM、LLM、平台账号或浏览器执行链路已通过。
- DAM 只有编译级证据，没有单元测试、API 集成测试、迁移测试、租户越权测试或浏览器验收证据。

### 1.3 Content 当前完成度判断

- **内部 Content 领域能力**：代码和测试覆盖较高，工作台、知识库、品牌、生成、发布账本、手动发送确认、手工指标、平台草稿等已有大量实现。
- **Content 对外发布能力**：当前产品语义是“草稿优先/人工确认发送/人工回填指标”，不应对外宣称所有平台均支持自动发送和自动回传。
- **DAM 集成**：当前仍是兼容 bypass 和预埋接口，不是可用的实时 DAM 审批链路。
- **生产状态**：未达到“全部功能可用无异常、可直接多租户投放”的门槛。

### 1.4 DAM 当前完成度判断

- **已有代码骨架**：媒体、上传任务、文件夹、脚本、方案、成片、审核任务、Workspace/JWT/角色权限、OSS 直传等主干路由和模型已经存在。
- **尚未闭环**：Content 回写、AI 标签持久化、脚本软引用、方案上传分流、批量下载、标签维度 CRUD、文件夹真实页面等仍有 TODO 或实现缺口。
- **生产阻断**：全局异常处理无 `DEBUG` 守卫、默认 JWT/DEBUG 不安全、无 DAM 测试门禁、前端仍有 mock/演示数据、跨域回调契约不一致。

## 批次 2：DAM 代码事实（待下一批补充）

以下问题已在源码中定位，下一批将逐条补充文件行号、请求/响应契约和修复验收条件：

1. `services/upload_task_service.py` 的 `_finalize_upload_task()` 只分流 `script`、`finished_video` 和默认 `media`；请求 schema 虽允许 `resource_type="scheme"`，但没有 `scheme` 分支，方案上传会落入 media 分支。
2. `services/media_service.py` 的 `update_media_scripts()` 以“未来增加字段/关联表”为注释，函数主体为 `pass`；当前不存在可靠的 Content 脚本软引用。
3. `_trigger_ai_tagging()` 只记录 AI 标签日志，尚未以独立数据库会话写入 `MediaTag`。
4. `routers/review_tasks.py` 审核后 `content_gateway.notify_review_result()` 仍为注释/TODO；`integrations/content_gateway.py` 使用 `/api/v1/content/internal/review-callback` + `X-Internal-Key`，而 Content 现有回调契约为 `/api/v1/publish/callback` + `X-Callback-Key`，双方不能直接互通。
5. `main.py` 全局异常处理器无条件返回 `detail` 和 `traceback`；`config.py` 默认 `JWT_SECRET="change-me"`、`DEBUG=True`。
6. DAM README 的 TODO 清单仍明确列出上述回写、AI session、批量下载、标签维度、真实文件夹、脚本/方案上传等未完成项；README 与当前 `scheme` 代码分支存在不一致，需以运行时代码和测试为准。

## 批次 2：DAM 代码事实（2026-07-28 已确认）

### 2.1 资源上传分流存在硬缺口

- `schemas/upload_task.py` 的 `UploadTaskCreateRequest.resource_type` 允许 `media|script|scheme|finished_video`。
- `services/upload_task_service.py::_finalize_upload_task()` 实际只有：
  - `script`：创建 `Script` + `ReviewTask`；
  - `finished_video`：创建 `FinishedVideo` + `ReviewTask`；
  - `else`：创建 `MediaFile`。
- 没有 `scheme` 分支。因此“方案上传”不会创建带附件的 `ReviewTask`，而会被当成普通媒体。README 中将 scheme 标为完成与运行时代码不一致，必须以代码 + 回归测试重新定版。

### 2.2 素材—脚本引用尚未实现

- `services/media_service.py::update_media_scripts()` 函数主体为 `pass`。
- `MediaFile` 当前没有可查询的 `script_ids` 关系字段/关联表。
- 上传任务虽接收 `script_ids`，但没有可靠的跨域存在性校验、删除/失效策略、历史快照或查询过滤。
- 因此“DAM 图片引用到 Content 素材中打标”目前只能做临时 URL/JSON 级拼接，不能作为稳定的生产关系模型。

### 2.3 AI 打标没有持久化闭环

- `_trigger_ai_tagging()` 通过后台线程调用视觉模型，只记录日志。
- 注释明确指出需要独立数据库 session 才能写 `MediaTag(source="qwen_vl")`；当前没有写入标签表、重试状态、幂等键或失败可见状态。
- 生产上会出现“模型返回标签，但素材详情看不到标签”的假成功。

### 2.4 审批回写当前是存根，且跨域协议不匹配

- `routers/review_tasks.py::execute_review()` 更新 DAM 自身 `ReviewTask`/脚本/成片状态后，`content_gateway.notify_review_result()` 仍为注释。
- DAM Gateway 使用：
  - URL：`/api/v1/content/internal/review-callback`
  - Header：`X-Internal-Key`
- Content 现有接收端使用：
  - URL：`POST /api/v1/publish/callback`
  - Header：`X-Callback-Key`
- Content 提交端默认路径是 `/api/v1/dam/review-tasks`，而 DAM 路由实际挂在 `/api/v1/dam/{workspace_id}/review-tasks`；Content 的提交 payload 使用 `title/summary/target_data`，DAM 创建 schema 只接收 `display_title/display_summary`，且 DAM 路由要求 DAM 用户 JWT。两边当前不能直接互调。

### 2.5 生产安全硬缺口

- `apps/api-dam/main.py` 的全局异常 handler 无条件返回异常文本和 traceback。
- `apps/api-dam/config.py` 默认 `JWT_SECRET="change-me"`、`DEBUG=True`，且 Content 回调密钥默认为空。
- DAM 没有等价的自动化测试、迁移回归和越权测试。
- DAM 前端仍有文件夹/视频演示数据和 mock/外链图片；即使部分请求包装器已接真实 API，也不能视为生产 UI 已完成。

## 批次 3：跨域合同事实（2026-07-28 已确认）

### 3.1 Content → DAM 提交合同

Content 已预埋 `POST /api/v1/publish/jobs/{job_id}/dam-review`，内部会调用 DAM review-task URL；但当前实现存在以下硬错位：

| 维度 | Content 当前 | DAM 当前 | 影响 |
| --- | --- | --- | --- |
| 路径 | 默认 `/api/v1/dam/review-tasks` | `/api/v1/dam/{workspace_id}/review-tasks` | 请求无法命中真实路由 |
| 请求标题字段 | `title`、`summary` | `display_title`、`display_summary` | Pydantic 请求模型不兼容 |
| 快照字段 | 放在 `target_data.payload_snapshot` | DAM `ReviewTask` 没有快照/hash 字段 | 审批事实没有持久化 |
| 鉴权 | Content 发送 `X-Callback-Key`（且该 header 语义是回调） | DAM 创建路由要求 DAM 用户 JWT + Workspace 角色 | 服务到服务调用无法认证 |
| 身份 | `created_by` 可为空 | DAM `ReviewTask.created_by` 为必填 FK | 无法安全映射 actor |
| 幂等 | 仅按返回的 `review_task_id` 写 `remote_refs` | 仅应用层查询 pending task | 重试/并发可能重复任务 |

目标合同必须同时包含 `workspace_id`、`source_submission_id`、`snapshot_hash`、脱敏 `payload_snapshot`、`idempotency_key`、服务身份和原始 actor 审计信息；DAM 审核界面只能消费持久化快照，不能回读可变 Creation 作为审批依据。

### 3.2 DAM → Content 回调合同

- Content 现有接收端是 `POST /api/v1/publish/callback`，以 `X-Callback-Key` 校验，并通过 `review_task_id` 找回 PublishingJob。
- DAM Gateway 目前调用 `/api/v1/content/internal/review-callback`，使用 `X-Internal-Key`，并且审核路由没有实际调用 Gateway。
- Content 回调当前只更新 `remote_refs.dam_review`，历史测试明确保持 approval pending；因此即使 DAM 将来回调成功，也还需要明确“approved/rejected 如何推进 Content 门禁”。
- 生产合同必须提供签名/时间戳/nonce 或等价 replay 防护、回调幂等、乱序处理、失败重试和死信查询；不能仅依赖一个可选明文 header。

### 3.3 DAM FinishedVideo → Content PublishingJob

- DAM `FinishedVideo` 有 `script_id`，但没有 Content `PublishingJob`/提交快照的稳定 source identity。
- Content 发布中心目前没有“已审批 DAM 成片选择器”和“从成片创建视频 PublishingJob”的真实接口。
- 目标关系必须是：已审批脚本提交 → DAM `FinishedVideo`（单主成片）→ Content 新建视频 PublishingJob；不得改写原脚本审批 job，也不得在视频选定后再伪造第三次审批。
- 新视频 job 必须保存 `dam_finished_video_id`、来源脚本 job、DAM approval 状态/版本/hash 快照；执行前重新校验成片仍属于同一 Workspace 且为 approved/available。

### 3.4 DAM 图片 → Content Asset

- DAM `MediaFile` 是二进制、标签和生命周期的唯一主权方；Content 不应复制文件或长期保存预签名 URL。
- Content 现有 `Asset` 可复用来保存软引用及 `metadata_json.source` 快照，但目前没有引用动作、稳定 source identity、短期 URL 换取/代理流和删除 tombstone 协议。
- DAM 标签首次引用应落为 Content 的来源标签快照；之后 Content 标签独立维护，不能把一次引用升级为双向实时同步。

## 批次 4：生产交付与多租户门禁事实（2026-07-28 已确认）

### 4.1 Content 的门禁是“部分存在”，不是完整生产策略

- Content `runtime_security.validate_runtime_security()` 已在 production/staging 拒绝默认 `SECRET_KEY`、`DISABLE_AUTH=true`、空 `APP_URL`、fake executor。
- 但该校验没有强制 `DAM_CALLBACK_KEY`/服务身份、CORS 白名单、异步数据库驱动、存储可写性、外部依赖 readiness，也没有阻止默认 `DAM_API_BASE=""` 时产品仍被误认为已接 DAM。
- Content `main.py` 当前 lifespan 会直接执行 `alembic upgrade head`。多租户生产应将迁移作为独立发布步骤，采用向后兼容迁移和回滚策略，不能依赖多副本同时启动抢迁移。

### 4.2 DAM 缺少可重复部署单元

- `refactoring_project` 未发现 DAM `Dockerfile` 或 `docker-compose*.yml`。
- DAM 只有 `/health` 存活响应，没有数据库/OSS/Redis 就绪探针，也没有 worker/上传后处理的部署定义。
- `apps/api-dam/alembic.ini` 含开发机绝对路径（`C:/Users/djy/refactoring_project/...`），迁移在另一台机器/容器不可直接运行。
- `database.py` 使用 `echo=settings.DEBUG`，而 DAM 默认 `DEBUG=True`；若未额外覆盖，SQL/异常调试信息会泄露到日志。

### 4.3 DAM 默认配置未 fail-closed

- `JWT_SECRET="change-me"`、`DEBUG=True`、`CONTENT_CALLBACK_KEY=""`、本地 storage 等默认值均可启动。
- `main.py` 未实现类似 Content 的 production runtime validation；没有在 production 环境拒绝弱密钥、空回调密钥或不安全 storage backend。
- 全局异常 handler 返回 `traceback`；这必须在 debug 环境外改为稳定错误码，并将详细堆栈仅写服务端脱敏日志。

### 4.4 前端交付门禁

- Content 前端 `pnpm typecheck` 已通过。
- DAM 前端执行 `pnpm exec tsc --noEmit` 失败，原因是本地 `frontend/node_modules/typescript/bin/tsc` 不存在；尚未形成可复现的安装/锁定/类型检查门禁。
- DAM `/dam` 页面仍使用 `initialFolders`、`childFoldersMockData`、`initialFiles` 和 Unsplash 演示缩略图；文件夹视图没有绑定真实列表 API。该页面必须在生产构建前清理 mock 和外链演示资产。

### 4.5 多租户需要测试而不能只看路径参数

- DAM 多数查询带 `workspace_id`，权限依赖也会检查 WorkspaceMember/dam_role；这是好的边界基础。
- 但跨域目标 ID、脚本软引用、FinishedVideo 与 Content job 关联、回调重放以及服务身份重新校验尚无集成测试。
- Content 已有 workspace 解析/强制检查和大量静态测试，但尚未有真实 DAM 两租户互相读取/回调越权的合同测试。
- 发布前必须增加：A workspace token 读取 B workspace 资源返回 404/403、服务回调伪造/重放被拒绝、被移除成员的待审任务不能继续推进、历史快照在源删除后仍只读可审计。

## 批次 3：Content/DAM 跨域契约（待下一批补充）

目标是把“预埋接口”和“可运行接口”分开列出，重点核对：

- DAM 图片引用：对象 URL/签名、来源 ID、workspace、删除/失效状态、Content Asset 快照。
- 审批：不可变 payload snapshot、幂等键、服务身份、回调签名/重放保护、approved/rejected/pending_review 状态映射。
- 视频：PublishingJob ↔ DAM ReviewTask ↔ FinishedVideo 一对一主关联、审批后新建视频发送任务、历史快照保留。

## 批次 4：生产安全与多租户门禁（待下一批补充）

至少包括：

- 密钥/回调密钥/数据库密码不得使用默认值；启动时 fail closed。
- CORS、APP_URL、TLS、反向代理、限流、健康/就绪探针、日志脱敏。
- 所有 DAM/Content 查询和跨域回调都必须携带并验证 workspace/租户边界。
- OSS 对象权限、签名 TTL、删除与历史快照策略、备份/恢复演练。
- Alembic 迁移必须脱离应用启动自动迁移，采用发布前迁移、向后兼容和回滚策略。
- outbox/重试/幂等/死信、审计日志、指标和告警。

## 批次 5：最终交付路线（待审计完成后冻结）

最终计划将按以下 gate 组织：

1. G0 需求与边界冻结。
2. G1 DAM 本域补齐并通过单测/集成测。
3. G2 Content ↔ DAM 合同测试和真实回调闭环。
4. G3 三条业务主链路真实容器 + 浏览器验收。
5. G4 多租户/安全/可靠性/迁移/备份演练。
6. G5 灰度、监控、回滚、生产发布。

只有 G0-G5 全部通过，才能将 DAM/CONTENT 标记为“可多租户生产投放”。

## 下一阶段逐步计划（以现有能力为基线，不重复造轮子）

### 范围冻结（2026-07-28）

本轮按“当前已文档化范围”交付：闭环 DAM 素材引用、DAM 审批回传、DAM 成片与 Content 视频发送任务关联，以及现有平台的草稿优先/人工确认发送/人工指标回填。外部平台全自动发送和自动指标拉取不纳入本轮生产 Gate，作为后续版本单独立项，避免把未具备真实账号、平台契约和运行时证据的能力误报为已完成。

### Phase 0：冻结范围、合同和可观测基线

**复用：** `docs/Content/20-DAM-CONTENT三链路接线探索记录.md` 的业务决策、Content 现有 `PublishingJob.payload_snapshot`/`TaskRun`、DAM 现有 `ReviewTask`/`MediaFile`/`FinishedVideo`。

工作项：

1. 冻结“当前可交付产品范围”：图文审批后进入 Content 发布中心；脚本审批后进入 DAM 制作；成片审批后在 Content 选择并新建视频 job；平台发送保持当前草稿优先/人工确认语义。
2. 以双方 OpenAPI/Schema 生成对象级合同 diff，明确 workspace、服务身份、actor、snapshot hash、idempotency key、状态和错误码。
3. 约定服务到服务认证、密钥轮换、时间戳/replay window、回调重试和死信查询。
4. 先补可观测字段和关联 ID：`correlation_id`、`publishing_job_id`、`review_task_id`、`finished_video_id`、`snapshot_hash`。

**Gate 0：** 合同文档、状态机、错误码、序列图和验收 ID 评审通过；没有未决字段就不能进入实现。

### Phase 1：DAM 本域补齐

**复用：** 保留 DAM `UploadTask` + OSS 直传/confirm/callback、`MediaFile`、`MediaTag`、`ReviewTask`、现有角色依赖和 `damApi` 请求封装。

工作项：

1. 增加 `scheme` 专用落库分支，创建/更新 `ReviewTask` 方案附件；为 script/scheme/finished_video/media 各写幂等测试。
2. 明确素材—脚本关系：优先增加显式关联表或稳定 JSON 字段（只能选一种），由 `content_gateway` 校验脚本存在、Workspace 一致和 approved 状态；补查询过滤和删除/失效策略。
3. 将 AI 打标移入可重试 worker，使用独立 session、任务状态和幂等键写入 `MediaTag(source=qwen_vl)`；失败要可见、可重试，禁止只写日志。
4. 实现缺失的 media tags/scripts 路由、批量下载、标签维度 CRUD；将 Folder 页面改为真实 API。
5. 增加 DAM 单测、API 集成测、迁移测、越权测和上传/审核/下载回归。
6. 清理 DAM 页面内联 mock、演示数据、Unsplash 外链，统一复用现有 `damApi`、上传组件和真实响应。

**Gate 1：** DAM 独立测试全绿；四种资源类型均能真实落库；AI 标签可在详情读取；两 Workspace 隔离测试通过；前端可在无网络外链下构建并通过类型检查。

### Phase 2：统一 Content ↔ DAM 审批合同

**复用：** Content 现有 `/publish/jobs/{id}/dam-review`、`/publish/callback`、`remote_refs.dam_review`；DAM 现有 `ReviewTask` 和 `content_gateway`，不新增第二套审批中心。

工作项：

1. 将 DAM 创建接口统一为服务调用专用 endpoint（路径含 workspace 或从签名主体解析），请求携带 `source_submission_id`、`snapshot_hash`、脱敏 `payload_snapshot` 和幂等键。
2. DAM `ReviewTask` 增加快照/来源/幂等字段或复用现有 JSON 扩展，但必须能审计完整提交内容；审批 UI 只读快照。
3. 对齐唯一回调路径、header/signature、状态映射：`pending_review → approved/rejected`；回调必须幂等、可重放检测、可重试。
4. DAM 审核完成后真实调用 gateway；失败进入 outbox/retry，不阻塞已提交的本地审计记录。
5. Content review-list submit 删除 `dam_compatibility_bypass`，改为创建 pending `PublishingJob` + DAM submit `TaskRun/outbox`；失败只能是 pending/failed/retryable，不能假装 confirmed。
6. Content executor 只消费获批 `payload_snapshot`，不得重新读取可变 `Creation` 作为审批事实。

**Gate 2：** 真实双服务环境中 submit → pending_review → approved/rejected → Content 状态更新闭环；重复提交、重复回调、乱序回调、超时、拒绝、服务重启恢复全部通过。

### Phase 3：DAM 图片引用到 Content 素材库

**复用：** Content 现有 `Asset`、`metadata_json`、标签/搜索/解析/预览组件；DAM `MediaFile`、OSS 预签名/下载能力。

工作项：

1. 新增“引用 DAM MediaFile”应用动作，采用 `workspace_id + dam_media_file_id` 幂等。
2. Content Asset 只保存 source identity、观察时间、来源标签快照、availability/version/etag，不复制二进制和长期 URL。
3. Content 后端按需向 DAM 换取短期预览/下载地址或代理流；前端不直接缓存永不过期 URL。
4. DAM 删除/权限撤回通过 outbox webhook，Content 将活动引用置为 unavailable/detached；已批准/已发送快照只写 source_deleted 标记。
5. 复用现有 Content 标签体系，来源标签只做首次导入快照，不做双向同步。

**Gate 3：** 两租户引用、预览、标签、删除、恢复/失效和历史快照验收通过；重复引用不产生重复 Asset。

### Phase 4：DAM 成片与 Content 视频发送

**复用：** DAM `FinishedVideo`/审核任务/视频列表；Content `PublishingJob`、`payload_snapshot`、发布中心、现有 executor/TaskRun。

工作项：

1. DAM 成片上传必须绑定已审批脚本提交（校验 source job、Workspace、状态），形成一个主 `FinishedVideo`。
2. DAM 提供 approved/available 成片查询 DTO，包含版本/hash、来源脚本 job 和审核状态。
3. Content 发布中心增加真实选择器；选择后新建视频 PublishingJob，不改写原脚本审批 job，不新增第三次审批。
4. 视频 job 固化 `dam_finished_video_id`、source review job、版本/hash、审批快照；executor 提交前重新校验资源仍可用。
5. 成片驳回、删除、替换、权限撤回时，未发送 job 进入 blocked/retryable；历史发送记录保持可审计。

**Gate 4：** approved script → FinishedVideo → Content video job → draft/manual send → metrics 的真实链路通过，且只能绑定一个主成片。

### Phase 5：生产安全、运维和多租户

工作项：

1. 为 DAM 增加 production runtime validation：拒绝默认 JWT、DEBUG、空回调密钥/服务身份和不安全 storage；异常响应去除 traceback。
2. 为 DAM 提供 Dockerfile、Compose/Helm 或等价部署单元、独立 migration job、readiness/liveness、worker 和资源限制；修正 alembic 绝对路径。
3. Content/DAM 都强制明确 CORS、TLS、反向代理、限流、body size、日志脱敏和 correlation ID。
4. 迁移采用 expand → backfill → contract，发布前执行，禁止多副本启动抢迁移；提供备份、恢复和灾备演练记录。
5. 加入跨 Workspace 越权、角色撤销、服务回调伪造/replay、OSS 签名过期、删除 tombstone、审计不可篡改测试。
6. 建立指标/告警：上传失败、AI 标签积压、送审延迟、回调失败、死信、成片不可用、发送任务 blocked、租户越权拒绝。

**Gate 5：** 安全扫描、迁移演练、恢复演练、压测和两租户隔离验收均通过；所有密钥来自部署 channel_secrets Fernet 封装。

### Phase 6：真实验收、灰度和生产发布

1. 真实 PostgreSQL + OSS + DAM + Content + worker + frontend 容器启动。
2. 使用真实 cookie/JWT 和两个 Workspace，按浏览器验收手册逐条点击，不接受 localStorage/mock/fallback。
3. 先灰度单租户；观察 24–72 小时错误率、回调延迟、队列积压、资源泄露和审计完整性。
4. 设定回滚：新功能开关关闭后，旧的 Content 草稿/人工确认链仍可用；数据库迁移可向后兼容。
5. 发布后冻结合同版本，任何字段或状态变更必须走 OpenSpec + 合同测试 + 迁移评审。

**最终发布定义：** Gate 0–5 全通过，三条业务主链路各有真实证据，DAM/Content 无生产默认值和 mock 数据，所有多租户/回调/历史快照/回滚场景有自动化或操作记录，才可标记为“可多租户生产投放”。

