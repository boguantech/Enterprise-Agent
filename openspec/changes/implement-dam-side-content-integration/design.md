## Context

## 当前实施合同：路线 B 与债务清扫

Content 现有 `/integrations/dam` 增加 HMAC 视觉命令，输入为 DAM Workspace、Actor、UploadTask 标识与有界图片字节；复用 binding、nonce receipt、单一 `asset_tagging/vision_llm` 场景、显式 Workspace 授权及视觉 adapter。Content 不保存 DAM 素材或任务，不返回密钥、endpoint 或具体模型。DAM 用既有 S3 adapter 读取图片，视频使用通用本地帧提取；不使用厂商媒体处理。Content 校验授权后结束数据库事务，再执行视觉 I/O；无配置、撤销、非法输入或模型失败均显式失败，无默认配置或文本回退。

UploadTask 与 FolderDownloadTask 各增加 lease_token/lease_expires_at 和领取索引；短事务 skip-locked 领取并提交，I/O 在 session 外执行，终态与标签写入必须同时校验当前未过期 token。过期任务可重领，迟到结果不写入；AI transient failure 有限重试，永久授权失败保留失败事实。租约覆盖有界调用，文件夹长任务续租复用同一行。

本次按用户授权重建本地现有 Compose，复读 Golden Seed，禁止清理无关数据。冗余 client、平行状态/审批账本、Redis、隐式默认与过度回退均为需清扫的反模式。13.10/13.12 每项以实际测试和交互证据关闭；10.9/10.10 保持原状。

## 重点冲突裁决（2026-09-08，manifest ETL）

所有环境的 `content-dam-bindings.v1` 都是一次性 ETL。现有 Content CLI 严格解析、默认 dry-run，由 active global-admin 在单事务内 apply，复用已有唯一约束与审计。不计算、要求或保存 manifest hash，不接受 `expected_sha256`；重复输入按数据库映射及验证状态判断幂等，输入文件不成为运行时依赖。Content binding 与 DAM capability 数据库 projection 是运行时唯一事实。HMAC/OSS secret 仍为服务运行时必需配置。

重点经典反模式：以散列校验普通文本差异、普通生产测试/Golden Seed 数据并设为阻塞。除用户明确要求外，新增或主动使用 hash/sha256 必须先询问授权，目的仅限安全、完整性、幂等。本任务要求的服务 HMAC、RequestReceipt 和审批快照完整性继续按现有合同执行。缺外部摘要不是阻塞条件；已有有效 projection 后不再以缺 manifest 文件阻塞运行时验收。

## 实施冲突记录（2026-09-07，隔离 PostgreSQL）

任务 1.2/3.8 要求每次测试使用隔离 PostgreSQL，但现有 Alembic `env.py` 仅读取仓库内 `.env`，会把测试迁移固定落到共享 `unified_platform`。统一口径为：Alembic 优先读取当前进程 `DATABASE_URL`，仅在未提供时回退仓库 `.env`；集成测试创建一次性数据库，执行 001→008、重复 upgrade、历史事实读取、唯一约束竞争和 downgrade/upgrade recovery，完成后删除该测试数据库。

## 实施冲突记录（2026-09-07，素材 folder/tag/batch）

`apps/api-dam/README.md` 的历史 TODO 与当前 change 的 D-03～D-05/素材要求不一致：现有运行时代码只有 folder 下载链接/任务轮询，没有真实 folder list/navigation 或 tag-dimension CRUD；同时 local storage 分支会生成 DAM JWT 下载地址，形成 OSS 未就绪时的伪成功。统一口径为：复用现有 `MediaFile`、`MediaTag`、`TagDimension`、`TagOption`、`FolderDownloadTask` 和 `damApi`，补齐 Workspace-scoped 的 folder list、tag-dimension/options CRUD 与 batch/folder 行为；当 `STORAGE_BACKEND != oss` 时所有需要对象存储的同步/异步打包和短 URL 均显式 fail-closed，不生成 JWT、短 URL 或成功替代响应。该范围不新建素材库、状态库、请求层或页面树。

## 实施冲突记录（2026-09-07，观测边界）

canonical spec 将 metrics/SLO、备份演练和全面扫描留给独立运维 change，但本 change 仍要求安全错误、access-log redaction 和可验证的观测事实。统一口径为：只在现有 DAM logger/Content security-event 路径上增加结构化脱敏断言与最小计数/状态观测测试，不引入新的指标后端、账本或运行时 mock。

## 实施冲突记录（2026-09-07，Redis 限流反模式）

原 9.5 将 DAM 请求限流实现为 Redis 分布式中间件，但当前合同没有限流对象、阈值、容量目标或故障策略；PostgreSQL 请求收据已覆盖 nonce、防重放、幂等和并发正确性，Redis 不增加业务正确性。把 Redis 作为 DAM 必需运行时依赖会扩大部署面，并在 Redis 故障时阻断本可由数据库/HMAC 正常完成的 Content 服务请求，属于把入口网关职责下沉到业务服务的过度设计。统一口径为：DAM 只保留请求体上限、CORS、双向 key 校验和日志脱敏；网络层限流由现有入口网关/反向代理按其容量与安全策略负责，本 change 不新增 Redis、限流账本或替代实现。

## 实施冲突记录（2026-09-07，对象存储 provider 耦合）

当前 `integrations/oss_client.py` 直接依赖 `oss2`，并将阿里云 OSS 的 POST policy、回调公钥、`x-oss-process` 和 endpoint 拼接规则暴露到业务链路；Compose 虽启动 MinIO，但无法证明本地测试覆盖了独立、可替换的存储实现。统一原则为：业务层只依赖对象存储能力端口（预签名上传、HEAD、短期读取、删除、流式读取、分片写入），数据库只保存 provider-neutral object key/metadata；provider 选择、endpoint、签名协议和 provider-specific media processing 必须封装在单一 adapter 内。MinIO 仅作为本地真实 S3-compatible 验收后端，生产通过配置切换到阿里云对象存储；本地 provider 不进入生产合同，测试完成后可删除其专用编排。任何无法由两端共同支持的回调或媒体处理能力必须显式降级为异步/服务端能力，不得把 OSS 特性写入领域模型或伪造成功。

## 冲突记录（2026-09-06）

原 `AGENTS.md` 的 DAM docs-only 限制与本 change 不一致。用户已决定以当前 OpenSpec 和 22/23 号合同为实施依据，并允许本 change 对 Content 适配层做必要的最小修改；根 `AGENTS.md` 已同步更新。不改 Content 核心模型与 ORM，不新建跨域主数据。该冲突不再阻塞 DAM provider 与 Content proxy/IAM 适配实施。

- 历史 `docs/Content/HANDOFF-DAM-INTEGRATION.md` 曾描述“DAM 可保留自有 JWT/浏览器直连”；该表述与 22 号合同 2026-09-05 更新、canonical spec 及本 change 的 `Content IAM authoritative` 决策冲突。现统一以“浏览器仅经 Content `dam-proxy`、D-01～D-08 仅接受 Content 服务 HMAC、DAM 不签发浏览器 JWT/不维护密码主表”为准；历史文档仅作迁移线索，不能作为实现或验收依据。
- 现有 `proposals.py` 将 `ReviewTask` 当作 Proposal 主记录，违反 canonical spec 的 `DamProposal` 独立模型要求；现统一改为 `DamProposal` 保存业务字段，`ReviewTask` 只保存当前审核周期事实。
- 现有 004/005 migration 仅覆盖 media-script relation 与少量 review identity，未覆盖 canonical spec 要求的 snapshot JSON、task/resource version、actor audit、availability、outbox/request receipt 等字段；后续 migration 只做 expand/backfill，不改写历史 approved/sent 事实。
- 当前接线冲突：Content `dam-proxy` 原先仅覆盖 D-03～D-08 读取。根据用户决策，合同所需的 Content proxy/IAM 适配层一并纳入本 change：仅修改现有路由、service、`contentApi`和绑定输入入口，禁止重建网络层、Content 核心主数据模型和状态账本。历史兼容只保留于明确编译/迁移路径，不参与 real 请求。

DAM 当前已经存在 `UploadTask`、`MediaFile`、`MediaTag`、DAM 本地 `Script`/`Proposal`、`ReviewTask`、`FinishedVideo`、OSS client、路由、worker 和前端 `damApi`，但跨域部分仍是兼容草稿：认证仍由 DAM 自签 JWT，浏览器仍直连 DAM，`ContentGateway` 使用兼容路径，`ReviewTask` 缺完整不可变 snapshot/hash，`update_media_scripts()` 曾为空实现，AI tagging 未形成正式 worker，FinishedVideo 只保存未验证来源，且缺可靠 integration outbox。

22 号合同与 umbrella change 是联合业务规范。本 change 只切出 DAM 实施责任；Content 负责统一用户、Workspace、登录 Cookie 和 RBAC，DAM 负责素材、DAM 本地脚本/提案、审核和成片资源。两个域允许存在相似业务对象，但不得共享主数据、状态或数据库外键。任务使用 `[P]`、`[B-CONTENT]`、`[J]` 标识可并行、跨域阻塞和联合 Gate，但 OpenSpec checkbox 仍是每个 Agent 的独立执行账本。首期以现有模块为复用边界，不为审计、追踪或状态展示另建平行业务链路。

## Goals / Non-Goals

**Goals:**

- 在现有 DAM 聚合、路由和页面上实现 22 号合同的 DAM provider/consumer 责任，同时保留 DAM 本地 Script/Proposal 的独立业务闭环。
- 将 Content Cookie/JWT 到 DAM capability projection、inbound HMAC、outbound Content client、最小 outbox、幂等和安全错误收敛成深模块。
- 允许两个 Agent 先用固定合同 fixture 并行推进，在明确的 provider Gate 才互相阻塞。
- DAM 与 Content 分别审计代码、迁移、租户隔离和运行安全，最终由 umbrella 统一验收。

**Non-Goals:**

- 不在当前 Content worktree 修改 `refactoring_project` 业务代码；apply 时由 DAM Agent 在 DAM 仓库执行。
- 不复制 Content `Creation`、`Asset`、`PublishingJob`、`TaskRun` 或平台发送账本；DAM 本地 Script/Proposal 不是 Content 主数据复制，而是独立 bounded context 业务对象。
- 不新建第二套 DAM 素材、审批、成片、OSS 或前端请求层。
- 不把合同 stub、localStorage token 或 mock UI 证据视为真实跨域/生产通过。
- 不实现外部平台自动发送或自动指标抓取。

## Decisions

### 1. 以 22 号合同为单一交接合同

DAM D-01～D-08、Content C-01～C-04、HMAC 向量、错误码和状态机直接消费 22 号文档；双方生成 OpenAPI 和合同 fixture 做机械差异检查。历史 README、旧 `/api/v1/content/internal/*` path 和字段别名只作为迁移输入，不形成第二份合同。

### 2. Content IAM 是统一权威，DAM 只消费能力投影

浏览器请求由 Content `dam-proxy` 读取 HttpOnly `od_access_token`，解析当前用户和 Workspace/RBAC，再以服务 HMAC 调用 DAM。DAM 不签发浏览器 JWT、不保存密码、不维护用户和 Workspace 主表。Content 通过 IAM 命令将 DAM 域角色投影到 DAM 资源授权边界；DAM 每次请求校验投影状态、目标 Workspace 和资源归属。Content `super_admin` 可显式选择目标 Workspace，普通用户只能访问自身 Workspace。

浏览器 Cookie/JWT 和服务 HMAC 使用不同 dependency/credential，不允许相互替代。DAM 资源直接复用 Content user/workspace UUID，不建立 DAM UUID 映射或跨 schema 外键；跨域存在性和权限由 Content proxy 与 DAM capability projection 校验。根据 2026-09-06 业务决策，D-02～D-08 每个 GET 都携带签名 `actor_id` 查询参数；该参数进入 canonical query/HMAC，DAM 在每次读取时按 Actor、Workspace 和当前 capability projection 复核，Content proxy 只注入已验证 binding 的 Actor UUID。

### 3. 一个 inbound contract dependency 和一个 outbound Content gateway

在 DAM adapter/integration 边界统一实现 canonical JSON、HMAC、请求收据、idempotency、DTO、超时/错误和日志脱敏。所有 D endpoint 复用 inbound dependency；outbox worker 和 C-03/C-04 读取复用升级后的 `ContentGateway`。router/service 不重复组 header、签名、重试或字段别名。

### 4. 只深化现有业务聚合

- `ReviewTask` 只保存审核事实，增加 source domain/type/ID、snapshot/version/hash、attachment refs、service/Actor audit 和 resource version。Content 来源按 Workspace + source submission + hash 幂等且不可变；DAM 本地来源为当前审核周期，允许编辑后复用并覆盖同一任务，不承诺跨周期历史不可变。DAM Proposal 另建独立业务模型保存标题、摘要、附件、创建者和业务状态，禁止继续把 ReviewTask 当作 Proposal 主数据表。
- `MediaFile`/`MediaTag` 继续主权素材和标签；只增加 availability/resource version/hash/etag 等合同所需投影字段。
- media-to-script 使用唯一明确关系表，保存 Workspace、MediaFile、`source_domain`、source ID 和 observed snapshot/version；DAM 来源复用本地 Script，Content 来源才调用 C-03/C-04；拒绝 JSON cache + relation table 双写。
- `FinishedVideo` 增加 `source_domain`、source ID、observed hash/version/etag 和 availability；继续复用现有 DAM review fields。
- `UploadTask`、OSS callback/finalize 与 worker 继续复用；补齐 `scheme` 分支、AI tagging 持久任务和 race idempotency，不建立新上传系统。

Content 审批边界：`dam_real` PublishingJob 只有一条审批链。Content 创建并冻结稳定 snapshot/hash 后，通过现有 TaskRun 投递 DAM；DAM 的 approved/rejected 回调是该任务唯一审批结果。Content 的 review channel 不得再次生成或覆盖同一 `dam_real` 任务的审批事实；普通非 DAM 发布任务不受此约束。

批准与发送保持两条独立状态机：C-01 只更新 `approval_status` 和审核回执，不直接设置 `dispatch_status=queued`，也不自动调用外部平台。只有 Content 用户显式执行发送动作后，现有 dispatch 队列才可运行。DAM 本地 Script/Proposal 的审核终态由 ReviewTask 唯一驱动；编辑已批准对象后当前审核周期回到 `pending_review`，`shoot_status` 独立表示拍摄进度。

### 5. outbox 只承担跨域可靠传输

只新增一张 integration outbox 表，保存事件身份、合同 payload、attempts、next_attempt_at、last_error 和 terminal/dead 状态；不新增独立 delivery-attempt、dead-letter、reconciliation-checkpoint 或 operator-replay 业务表。请求 nonce/idempotency 复用同一请求收据机制或现有基础设施。审核终态、素材/成片 lifecycle 事实与 outbox 行在同事务提交；worker 独立 session、bounded exponential retry，耗尽后保留原事件行供运维重试，不重建领域事件。

### 6. 短期访问不成为持久合同字段

D-05/D-08 通过现有 OSS client 动态生成短期 URL、expiry 和 resource version。数据库、OpenAPI 稳定对象、access log 和前端持久 store 都不保存 URL；Content 必须先经 D-04/D-07 做状态校验，download 成功不替代可用性校验。

### 7. 跨域依赖按 Gate 而不是按文件耦合

- `[P]`：模型/迁移、HMAC、D endpoint、最小 outbox、DAM 前端、local tests 可用固定合同 fixture 立即并行。
- `[B-CONTENT]`：Content IAM capability 投影、Content 来源的 C-03/C-04 provider 验证、真实 callback/event delivery 等等待 Content 对端；DAM 本地 Script/Proposal 流程可独立验收。
- `[J]`：双方 OpenAPI diff、真实三链路、timeout、429/5xx、永久 4xx 三类有限投递矩阵、canary 和 compatibility removal 只在两个 change 各自审计通过后运行。

任何阻塞项只能记录 blocked evidence，不得用 mock 成功勾选真实 Gate。

### 8. DAM 前端只复用 damApi 和现有页面

`frontend/src/lib/request/dam.ts` 继续作为 DAM 请求模块；页面只通过统一 request layer 访问后端，并复用现有上传、表格、弹窗和 `(dashboard)/dam/*` 路由。删除硬编码 folders/files、Unsplash 和 fallback success，不迁移到第二状态库或第二页面树。

### 9. signed Actor 是唯一业务执行主体

Content→DAM HMAC 只证明调用服务；业务授权、owner 和审计主体必须来自同一签名请求中的 Actor。统一认证依赖从 canonical query、顶层 `actor_id` 或 D-01 的嵌套 `actor.actor_id` 提取 Actor UUID，验签后读取当前 `User`/`WorkspaceMember` projection。所有本地 media/video/script/proposal/upload/review 命令继续复用现有 router/service，但只接收这个真实 Actor；零 UUID service principal、隐式 `dam_admin` 和 service-owned 领域事实全部禁止。

Content super_admin 仍需以显式 Actor UUID 和目标 Workspace 调用；DAM 依据该 Workspace 当前 membership 授权，global 标记不覆盖 Workspace capability。资源 owner 判断和 outbox Actor audit 都保存该 signed Actor UUID。读取保持必填 query actor；写请求可使用签名 query 或 body actor，多个来源必须相同。权限复核先于资源查找和幂等返回。

### 10. IAM projection 写入不暴露为 DAM HTTP 管理面

Content 是 User、Workspace、成员、角色、启停和撤销的唯一权威。DAM `/iam/actors` 写接口返回稳定 `CONTENT_IAM_AUTHORITY`，不创建 Workspace、不修改用户、不遍历修改成员关系。只读 Actor 查询必须包含签名 `workspace_id` 和 `actor_id`，并只返回该 Workspace 的最小 capability projection。投影导入/撤销继续复用既有 Content 侧原子 ETL、global-admin 审计和幂等数据库约束，不新增 DAM 审批账本或管理表。

### 11. 对象存储、部署和 HTTP 防护采用显式边界

上传合同只有 S3-compatible policy→直传→confirm。删除厂商 OSS callback 验签函数和路由，不保留恒失败的可达入口。视频 snapshot 是可选 adapter 能力；当前 provider 不支持时返回空并由 AI tagging 记录 unavailable，不伪造图片。multipart 上传返回对象引用、ETag 和 size，下载 URL只能由单独短期 resolve 生成。

根 Compose 只用于本地真实验收：需要宿主访问的端口全部绑定 `127.0.0.1`，开发默认凭据通过变量提供并在文档中标记 local-only；生产使用部署级 Compose/secret store，DAM 非 DEBUG 启动拒绝默认 PostgreSQL/MinIO 凭据。CORS 使用 `CORS_ORIGINS` 环境白名单和固定 method/header；ASGI 请求体中间件按 receive chunk 累计并在超过上限时立即 413。全局异常日志只输出脱敏 path、异常类型与 correlation，不输出异常正文或 traceback。

## Risks / Trade-offs

- [Content provider 尚未就绪] → DAM local contract fixture 与真实 provider 证据分账；`[B-CONTENT]` 和 `[J]` 保持未完成。
- [IAM UUID 历史数据不一致] → real mode 依赖前置 binding/backfill 审计；不按 email/name 自动合并。
- [新增 outbox 被误用为业务账本] → schema/API 只允许 transport state；领域状态始终从原聚合读取。
- [事件乱序或重复] → event ID、resource version、terminal rules、request receipt 和相同安全响应共同保证幂等。
- [现有模型字段不足] → expand migration 只补合同/索引字段，禁止重建聚合或跨域 FK。
- [当前 DAM 测试/部署基础薄弱] → 先建立隔离 PostgreSQL、迁移测试、可复现容器和 worker entrypoint，再宣称生产就绪；指标、备份恢复和全面扫描不阻塞本 change 首期业务上线。
- [前端认证边界] → 浏览器只使用 Content HttpOnly Cookie，经 `dam-proxy` 调用 DAM；service HMAC 只存在服务间。真实联合验收不得以 localStorage、浏览器 Bearer 或 mock 伪造登录成功。

## Migration Plan

1. 冻结 22 号合同 fixture、DAM OpenAPI target 和固定 HMAC 向量；保持现有行为未切 real。
2. 部署 expand migration：review snapshot、resource version、media relation、video source、request receipt、outbox 和索引。
3. 部署 inbound contract dependency、D-01～D-08、升级 ContentGateway 和最小 outbox worker，以确定性 fixture 验证但不宣称联调。
4. 分别启用不可变审批、素材 lifecycle、成片来源验证和 DAM 前端真实接线。
5. Content C-01～C-04 与 IAM binding 就绪后运行 provider contract 和双 Workspace 真实验证。
6. 两个 domain audit 均通过后进入 umbrella real-mode canary；失败停止新命令、保留领域事实并回滚 deployment/config。
7. 联合稳定后由 umbrella change 删除 compatibility 路径和旧 internal key/path，执行 contract migration。

## Open Questions

无新的业务决策待定。DAM apply 前必须获得：DAM 仓库写权限、可运行 PostgreSQL/OSS/worker 环境、secret store current/previous key、Content C-01～C-04 OpenAPI/环境以及两个真实 Workspace。

## 2026-09-13 已知技术债实施设计

本节覆盖 `AUDIT-20260913-01～19`，是后续 Agent 的当前实施入口。发布门禁 10.9/10.10 不在本节范围。实现按“文档→最小代码→测试→真实容器/Chromium→evidence”推进，每完成一组立即同步 tasks、delta/main spec、handover、验收矩阵和 evidence。

### 授权与 Actor

- Content 数据库角色和当前 Workspace membership 是运行时唯一授权事实。删除 HTTP 依赖中的配置邮箱自动提权；如需兼容历史数据，只允许复用现有 CLI/迁移做一次性、可审计写入。
- DAM 读取合同保持 query Actor；有 JSON body 的写命令统一复用 `require_content_hmac_actor_body()`。媒体关联 PATCH 当前 adapter 已发送 body Actor，因此只切换现有路由依赖，不增加双参数兼容和第二认证路径。
- Content proxy、DAM capability projection、资源 owner 与审计继续使用同一 Actor UUID；禁用、撤销、跨 Workspace 和 Actor 不一致均在资源读取/写入前失败。

### 幂等、错误与日志

- Script create/update/delete 接入现有 `RequestReceipt` 的 `replay_response`/safe response。路由只消费统一 helper，不复制 replay 分支，不新增缓存或幂等表。
- 存储 adapter 统一把 client unavailable、presign transient/provider failure 映射为稳定 retryable storage error；路由只映射领域无关的 503 envelope，禁止伪 URL 和 provider 分支泄漏。
- 全局 error envelope 复用同一 meta 构造函数，未处理异常也返回 request/correlation/contract metadata；日志复用 `redact_log_value()`，不记录 storage key、异常正文或 traceback。

### Worker 事务与租约

- AI tagging 与 folder download 只扩展现有任务模型。最小字段为 lease token、lease expiry 和必要的更新时间/索引；不增加 owner 表、队列或 Redis。
- claim 在独立 session/短事务提交；provider、下载、压缩、上传在事务外执行；完成/失败按 task id + lease token 条件更新。只有 lease 过期的 running 任务可回收，旧 worker 的迟到结果不能覆盖新 owner。
- migration 只做 expand/backfill/index，保留既有任务状态和历史事实。测试必须覆盖双 worker 竞争、crash、过期恢复、旧 token 拒绝和 provider 失败。

### 前端真实状态

- `/settings` 复用现有 `auth/me` 和拒绝态，在任何 Provider/API Key 表单渲染前校验 `super_admin`。不新增前端角色 store。
- 登录页不携带预填验收凭据；真实账号由 Golden Seed/测试运行环境提供。
- DAM media/videos 请求保留 loading/error/denied/empty 四态和现有重试入口；上传确认后复用列表读取。文件夹层级从现有 prefix 构造或按 prefix 查询，不维护第二目录树。
- 商品与 Brand Kit 保持现有 API；若第二步失败，保留已创建商品事实并显示部分完成/重试，禁止 `.catch(() => null)` 和模拟完整成功。
- 当前 Script 模型没有持久 `shoot_status` 时，页面不把 `pending` 或 metadata 投影成权威拍摄事实；相关控件保持禁用/移除，直到独立字段、API、权限和迁移获得明确授权。

### 部署与验收

- frontend runner 在现有 Dockerfile 切换固定 non-root 用户。MinIO 9001 只作为本地运维端口；下次允许 recreate 时按 Compose 实际复读，不改变生产端口边界。
- Golden Seed 使用干净或显式 reset 的独立验收数据库。当前共享库 `workspaces=6, users=15` 只记录为环境阻塞，不能修改校验条件或当作通过。
- 每组必须先完成针对性测试，再用当前源构建/运行的 Compose、真实 PostgreSQL/MinIO、HttpOnly Cookie 和 Chromium 复验。mock/stub/fixture 只证明合同或隔离逻辑，不证明真实链路。

### 明确不做

- 不修改发布门禁 10.9/10.10，不扩展监控/Canary/生产签署范围。
- 不新增 client、状态库、审批/幂等/投递账本、provider 领域分支、Redis 或平行任务表。
- 不为失败添加 fallback、模拟成功或冗余兼容链路。
- 不使用普通文件 hash/sha256 做文档、差异、Seed 或验收门禁；只保留 HMAC、RequestReceipt 与审批快照完整性合同。

## 2026-09-13 DAM 视觉打标 provider 复盘与路线 B 实施合同

### 当前实现和事实边界

- DAM 当前链路为：上传确认 → `UploadTask.ai_tag_status=pending` → `process_ai_tagging` worker → S3-compatible adapter 生成短期预览/视频帧 URL → `apps/api-dam/integrations/ai_vision_client.py` 直接调用 DashScope `qwen-vl-plus` → `MediaTag(source=qwen_vl)`。运行时只读取 DAM `DASHSCOPE_API_KEY`，没有 provider/model/base URL/Workspace 授权解析，也没有 provider 配置快照。
- `apps/api-dam/requirements.txt` 固定 DashScope SDK；`apps/api-dam/config.py` 和 `.env.example` 只声明 `DASHSCOPE_API_KEY`。该链路是代码确认的当前事实，尚未形成 Golden Seed 私有配置和真实 provider 通过证据。
- Golden Seed 当前只治理 Content 文本 LLM 与图片生成 provider；`GOLDEN_SEED_*_IMAGE_*` 不等同于 DAM 视觉理解配置，不能据此宣称 DAM 识图已配置。
- Content 已有可复用的 `asset_tagging/vision_llm` 场景、`LLMConfig`、`ModelSceneConfig`、加密凭据、Workspace provider authorization、`get_ai_adapter` 视觉适配器和 super_admin 配置边界。DAM 的 `MediaTag` 与 Content Asset 标签仍是各自领域事实，不能合并成第二个共享标签库。

### API key、权限与识图合同

provider 密钥只允许留在服务端配置/既有加密 provider 配置中，浏览器、DAM task payload、MediaTag 和日志均不得保存密钥。super_admin 负责维护全局 provider 配置；Workspace 使用前必须通过既有授权/撤销事实，禁用、撤销、跨 Workspace 或无视觉能力时必须稳定失败，不能回退 DashScope、固定模型或伪造标签。任务成功只表示 DAM 标签事实已持久化，不改变上传成功、媒体可用性或 Content 主数据。

### 路线选择

| 路线 | 实施范围 | 估算 | 收益 | 代价与风险 |
|---|---|---:|---|---|
| A 临时参数化 | 保留 DAM worker/client，复用现有 adapter 边界，将 provider/model/base URL/key 改为配置；仍由 DAM 直接执行 | 0.5–1.5 人日 | 最快消除硬编码，较小改动 | 仍有 DAM 独立密钥和权限治理，Golden Seed/Content provider 不能统一事实；长期会形成第二 provider 配置面 |
| B Content 权威配置 + Content 代执行（推荐） | DAM 保留 UploadTask、worker、MediaTag；复用 Content `asset_tagging/vision_llm`、LLMConfig、授权和视觉 adapter，通过现有 ContentGateway/HMAC 内部命令获取结构化结果 | 3–5 人日 | 唯一密钥/角色/Workspace/revocation 事实，Golden Seed 可统一，DAM 不接触 provider secret，复用最多 | 增加一次内部调用和超时/重试合同；需定义媒体输入、结果 DTO、provider 元数据与任务租约边界 |
| C 统一 provider directory、DAM 代执行 | 扩展现有 provider capability projection，DAM 只解析授权后的执行能力并通过受控短期执行协议调用 provider | 4–7 人日 | DAM 可保持独立 worker 执行，未来多视觉 provider 扩展更灵活 | 需要新的安全执行协议和 secret 边界，复杂度/测试/运维成本最高，当前需求收益不足 |

### 已确定的路线和配置规则

- 已选路线 B：DAM 保留 `UploadTask`、worker、`MediaTag` 和任务状态；Content 复用 `asset_tagging/vision_llm`、`LLMConfig`、`ModelSceneConfig`、加密密钥、Workspace provider authorization 和现有 OpenAI-compatible/视觉 adapter 代执行。DAM 通过现有 ContentGateway/HMAC 调用结构化识图结果，不接触 provider secret。
- 不设隐式默认或 fallback。当前本地 Golden Seed 将 DeepSeek 作为 `asset_tagging/vision_llm` 的显式场景配置；生产可由 `super_admin` 在现有 Content provider 设置中替换 active 配置。协议要求 provider 通过 OpenAI-compatible 视觉接口；DeepSeek 是当前 Seed 配置，不是 DAM 代码默认值。
- 当前模型不支持同一场景按 Workspace 绑定不同 key：`ModelSceneConfig` 是全局场景绑定，`ProviderWorkspaceAuthorization` 仅按 Workspace 授权/撤销该配置。路线 B 首期采用单一 active 配置，所有 Workspace 必须显式授权；需要 Workspace 独立 key 时必须另立需求，新增明确的 Workspace-scene binding 事实和迁移，不在本次范围内。
- provider 设置和密钥管理继续只对 `super_admin` 可见；Workspace 用户只看到自身能力的启用/不可用状态，不看到 API key、密文、完整端点或其他 Workspace 的授权信息。具体页面呈现仍需产品确认。
- 已确认的前端呈现：页面先复用既有身份读取；`super_admin` 才加载 provider/key/scene 管理请求和表单；Workspace 管理员与普通用户只读取本 Workspace 能力状态，或显示拒绝态，不渲染敏感表单，不发起全局 provider 列表请求。
- 运行代码和测试不得出现具体 provider/model 名称、默认 endpoint 或基于名称的断言；它们只使用 capability、scene、model type、config ID 和协议 DTO。具体 provider/model 只由受控私有 Seed/运行配置提供。

本合同已完成路线和前端可见性决策；接下来按“代码接线→测试→真实容器/Chromium”实施，并同步更新 delta/main SPEC、tasks、handover、验收矩阵和 evidence 的关闭条件。不得新增重复 client、状态库、审批账本、provider 领域分支或 fallback。

## 2026-09-13 re-audit execution boundary

### Golden Seed provider correction

Golden Seed text generation and Content `asset_tagging/vision_llm` use one existing governed LLM config with `provider=deepseek`, endpoint `https://api.deepseek.com` and model `deepseek-flash`. Credentials remain only in the ignored private secret file and are Fernet-encrypted in PostgreSQL. This Content configuration does not currently govern the separate DAM `ai_vision_client.py` path, which still directly calls DashScope/qwen-vl-plus. Image generation remains on the existing independent image provider. No fallback, second client, provider registry or tag ledger is introduced.

本轮只按现有模块闭合审计发现：页面复用 `damService` 与 Content proxy，字段以当前 DAM OpenAPI 为准；migration 011 只做保护性 expand/forward-fix；outbox 复用同一表、RequestReceipt 和 gateway，HTTP 不在数据库事务内执行；worker 健康复用 readiness/任务事实；OpenAPI diff 使用同一 fresh runtime 生成 source/live 对象。禁止新建请求 client、状态库、审批/投递账本、provider 领域耦合或成功 fallback。Firefox/WebKit、监控、Canary、rollback 授权和生产签署仍是延期边界。


## 2026-09-12 审计运行合同收口

- Compose 的 `content-api` 与独立 `content-worker` 必须使用同一 Compose PostgreSQL 服务和数据库；worker 不得读取宿主 `DATABASE_URL` 插值。
- `content-worker` 从仓库内 `apps/api/content/Dockerfile.browser` 构建，使用现有 readiness 文件和唯一 worker instance；API 仅在 worker health/readiness 通过后启动，real-mode preflight 继续 fail-closed。
- 本地测试命令必须显式固定工作目录、`PYTHONPATH` 和目标 Compose 数据库（本地端口 `55444`）；不允许连接宿主 `ship` 数据库。
- DAM 当前 migration 为 011，live/source OpenAPI 均为 36 paths；当前源码挂载到同一 runtime 生成 source OpenAPI 后与 live 对象级 recursive diff 为 0。历史 48 项来自运行镜像与宿主 FastAPI/Pydantic 生成器版本差异；fresh immutable image rebuild 仍受 Docker/package source timeout 影响，属于部署残余风险，不是 API 合同差异。10.9/10.10 仍是发布门禁延期项。

## 2026-09-12 independent audit implementation delta

### 2026-09-12 runtime OpenAPI source parity closure

The current DAM source was mounted into the existing runtime image and generated from the same FastAPI/Pydantic runtime as the live service. Both exports contain 36 paths and the recursive object diff is 0 (`docs/audits/evidence-20260912-independent/openapi-diff-current.json`). The earlier 48-item diff compared host-generated metadata with a stale immutable image and is not a provider contract difference. A fresh immutable rebuild remains an external Docker/package-source risk.

- Content Creation collection normalizes legacy prediction status values at the projection boundary; it does not mutate historical facts or relax the public enum.
- Offer-backed KB QA and Topic Studio reuse `ensure_offer_access` before context/provider work.
- The S3 adapter maps only explicit NotFound to absence. Other storage failures and AI provider failures raise stable adapter errors so the existing worker persists failure instead of success.
- Folder downloads reuse `folder_download_tasks` and the existing worker command. Compose provides a distinct consumer without a new queue or state table.

## 2026-09-12 independent audit contract closure

The signed Actor write boundary is body-first and HMAC-covered: Content D-01 adds the same Actor as canonical query data for rolling-image compatibility, while DAM review/upload dependencies resolve the signed body Actor and recheck the current capability projection. The existing RequestReceipt is the only replay/idempotency record; successful requests commit it and its safe response, while concurrent unique conflicts are stable 401/409 errors. Tag dimension/option endpoints reuse `contract_ok`.
## 2026-09-13 13.8 implementation closure

The current-source implementation reuses the existing Content dam-proxy, DAM service, ReviewTask, media relation, FinishedVideo, integration_outbox and folder_download_tasks. Local script commands are proxied with signed binding Actor and idempotency keys. `script_submission_ids`, `review_status`, `availability` and dedicated download routes are the only browser DTO contracts. Migration 011 fails closed before downgrade DDL when DAM-local source relations exist. Worker claim/HTTP/update transactions and retry classification remain separated, and both workers expose readiness heartbeat files consumed by Compose healthchecks. The current Script table has no persisted shooting-status field; that write remains explicitly deferred until its domain migration is authorized.
