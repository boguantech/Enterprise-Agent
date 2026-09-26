---
linear_story_id:
linear_story_identifier:
linear_story_title:
linear_story_url:
linear_story_state:
linear_team:
linear_project:
---

## Why

## 冲突记录（2026-09-06）

原仓库级 `AGENTS.md` 曾限制 DAM 后端只读骨架，与本 change 要求不一致。用户已明确决定以当前 OpenSpec 与 22/23 号合同为准，并允许对 Content 进行最小 IAM/proxy 适配层修改，但不重写 Content 核心模型与 ORM。根 `AGENTS.md` 已同步更新，本条不再作实施阻塞。

历史 DAM handover 中关于本地 JWT/浏览器直连的描述已被 22 号合同与 canonical spec supersede；实现与验收统一遵循 Content `dam-proxy` + 服务 HMAC。现有 Proposal CRUD 误把 `ReviewTask` 当主表，必须先迁移到独立 `DamProposal`，未完成前不得宣称 Proposal 链路符合合同。

当前前端/代理接线原先不完整：Content `dam-proxy` 只覆盖读取，前端保留 DAM 直连写入路径。根据用户决策，必要的 proxy/IAM 适配层已纳入本 change 做最小接入；Content 核心主数据与 ORM 不改。联合浏览器 Gate 仍仅在真实 binding/provider/secret 就绪后关闭。

联合 change 已固定 DAM/Content 三条链路，但其任务混合双方责任，无法让 DAM Agent 独立实施和审计。需要一个 DAM-only implementation change，以 22 号合同为唯一跨域交付口径，把可独立并行的 DAM 能力、依赖 Content provider 的阻塞项和最终联合 Gate 明确分开。

## What Changes

- 在 DAM 仓库深化现有 `UploadTask`、`MediaFile`、`MediaTag`、`ReviewTask`、`FinishedVideo`、OSS client、权限依赖、worker 和 `damApi`；禁止建立平行素材库、审批账本、成片账本、请求层、状态库或重复页面。
- 由 Content IAM 作为统一用户、Workspace 和 RBAC 权威；DAM 不再签发浏览器 JWT、不维护密码和独立身份主表。DAM 只消费 Content 的 DAM 域角色投影（`dam_admin`、`dam_operator`、`dam_editor`、`dam_copywriter`、`dam_downloader`、`dam_pending`），并在每次请求校验当前用户、目标 Workspace 和投影状态。Content `super_admin` 可显式选择目标 Workspace，普通用户只能访问自身 Workspace。
- 在现有 DAM 路由上实现 22 号合同 D-01～D-08，统一 `dam-content.v1` DTO、RFC 8785/HMAC、current/previous key、nonce、防重放、幂等、安全错误和 OpenAPI；合同验证集中为一套可复用 fixture/contract test，不重复建设多套审计系统。
- 扩展现有 `ReviewTask` 保存 Content PublishingJob ID、不可变 snapshot/hash、稳定附件引用、Actor 审计和版本；终态与 callback outbox 同事务提交。
- 扩展现有 `MediaFile`/`MediaTag` 和明确的 Content script submission 软关系，提供可用性/版本/标签投影、短期对象存储访问和最小 lifecycle outbox；业务层不依赖具体 OSS/S3 provider，复用现有 `updated_after` 查询，不新增独立 reconciliation 账本。
- 保留 DAM 自有 Script/Proposal、文案、拍摄结构及其 CRUD/审核链路；Content 自有脚本/PublishingJob 继续独立存在。DAM Proposal 使用独立业务模型，`ReviewTask` 仅保存当前审核周期事实：DAM 本地对象编辑后允许复用并覆盖当前任务；Content 来源仍保存不可变 snapshot/hash/version。素材和成片关系统一保存 `source_domain=dam|content`、source ID、Workspace、snapshot/hash；DAM 来源复用本地审核链路，Content 来源才同步调用 C-03/C-04 验证。
- 对 `dam_real` Content PublishingJob，DAM 是唯一内容审批权威：Content 只冻结 snapshot/hash、提交一次 DAM ReviewTask 并接收 C-01 回写；不得再通过 Content review channel 对同一任务重复审批。非 `dam_real` 的普通 Content 发布任务继续使用现有 Content 审批流程。
- DAM 对 `dam_real` 的批准只写入 Content `approval_status`；不得自动触发外部平台发送。发送仍由 Content 用户显式发起，沿用现有 `dispatch_status` 和发送队列。
- DAM 本地 Script 的 `approved/rejected/archived` 状态只由 ReviewTask 审核链写入；编辑器 PATCH 只能修改业务内容，修改后当前审核周期回到 `pending_review`，拍摄进度单独使用 `shoot_status`。
- DAM 本地 Proposal 遵循相同状态规则：编辑已批准 Proposal 后，当前 ReviewTask 回到 `pending_review`，不得继续使用旧批准结果。
- 浏览器统一使用 Content 的 HttpOnly `od_access_token` Cookie，并通过 Content `dam-proxy` 访问 DAM；Content proxy 负责身份/Workspace/RBAC，DAM 仅接受服务 HMAC。上传采用 proxy 获取一次性对象存储授权、浏览器直传兼容存储、proxy confirm；本地使用真实 MinIO S3-compatible 容器，生产通过配置切换到阿里云对象存储，业务代码不感知 provider。复用现有 DAM worker 完成 AI 标签和 outbox 有限重试；生产首期只完成启动校验、错误脱敏、Docker、migration、readiness、请求体上限、CORS 和前端真实接线；入口网关负责网络限流，DAM 不引入 Redis 限流或平行限流状态。移除内联 mock、Unsplash 和失败后模拟成功。指标/SLO、备份演练和全面安全扫描另立运维 change。
- 按 `[P]` 可并行、`[B-CONTENT]` 等待 Content、`[J]` 联合验收标记任务；DAM change 独立严格校验，最终与 Content change 一起进入 umbrella Gate。
- 收口生产安全边界：所有可达 DAM 业务写命令必须把 HMAC 中签名 Actor 解析为当前 DAM capability projection，并以该 Actor 的真实 UUID、Workspace membership 和角色执行 owner、审计与状态机判断；服务主体不得获得隐式管理员身份或零 UUID。
- DAM IAM HTTP 管理面不再创建、修改、禁用 User/Workspace/WorkspaceMember projection。Content 是 IAM 唯一权威，投影写入只允许通过已有受审计、幂等的一次性 ETL/同步边界；DAM HTTP 只提供受 Workspace 限定的 Actor projection 读取。
- 删除不可达的厂商 OSS callback 合同；上传只保留 provider-neutral S3-compatible policy、对象直传和 confirm。Compose 是 loopback 绑定的本地验收栈，默认开发凭据不得被解释为生产配置；非 DEBUG 启动继续拒绝默认数据库/对象存储凭据。
- CORS 来源使用环境白名单，method/header 固定最小集合；请求体限制在 ASGI receive 流上累计字节，覆盖 chunked/缺失 Content-Length；异常日志只记录脱敏 path、异常类型和 correlation，不记录 traceback 或异常正文。视频 snapshot 不可用时显式降级为空，multipart 上传返回 provider-neutral 对象结果而不是下载 URL。

## 2026-09-13 re-audit scope

后续实现必须优先收口现有 DAM 页面真实操作与 DTO 漂移、migration 011 downgrade 的 DAM 来源保护、outbox 的短事务/错误分类、两个 worker 的 health/readiness，以及 fresh current-source OpenAPI/provider diff。以上属于实现与验收证据，不改变 10.9/10.10 发布门禁，也不允许通过 mock、stub、fallback 或新增平行 client/状态库/账本完成。

## 2026-09-13 current debt scope

本 change 继续承担当前审计确认的非发布债务：移除运行时配置邮箱 super-admin 提权；统一媒体关联写命令的 body signed Actor；为 DAM Script 写命令接入现有 RequestReceipt replay；补齐存储 503/retryable 与完整安全 envelope；为 AI tagging/folder download 在现有任务表补租约和短事务；清理私有 object key 日志；修正 DAM 错误/空态、成片上传回读、文件夹层级、登录预填凭据、设置页角色边界、Brand Kit 部分失败和 provider approval 文案；将 frontend runner 切为 non-root，并在允许 recreate 后复核 MinIO 端口和干净 Golden Seed。

以上只允许深化现有 Content auth/proxy、DAM dependency/router/service/model/worker、S3 adapter、前端页面/request helper 和 Compose。禁止新增 client、状态库、审批/幂等/投递账本、Redis、provider 领域分支、模拟成功和普通文件 hash 门禁。发布门禁 10.9/10.10 保持原状态。

### DAM 视觉打标 provider 治理债务

当前 DAM 视觉打标由 `ai_vision_client.py` 直接调用 DashScope `qwen-vl-plus`，密钥来自 DAM `DASHSCOPE_API_KEY`。Golden Seed 私有配置只覆盖 Content 文本 LLM 与图片生成 provider，未覆盖 DAM 视觉理解；因此当前不能宣称 DAM 识图的 provider、API key、Workspace 授权、撤销和真实运行证据完整。Content 已有 `asset_tagging/vision_llm`、`LLMConfig`、`ModelSceneConfig`、加密凭据、provider authorization 和视觉 adapter，可作为复用基础；DAM `UploadTask`/worker/`MediaTag` 继续作为 DAM 事实。

路线 A（0.5–1.5 人日）只参数化 DAM 直连；路线 B（已选，3–5 人日）由 Content 复用现有 provider/权限链路代执行，DAM 只消费结构化识图结果；路线 C（4–7 人日）建立受控统一 provider capability 后仍由 DAM 执行。路线 B 的核心收益是唯一密钥和权限事实，代价是内部调用与超时合同。当前采用单一 active `asset_tagging/vision_llm` 配置、Workspace 显式授权、OpenAI-compatible 协议；本地 Golden Seed 显式使用 DeepSeek，生产 provider 由 super_admin 在 Content 现有配置面切换。路线 B 已确定，前端可见性细则确认后再实施代码。

## Capabilities

### New Capabilities

- `dam-content-integration-provider`: DAM 侧 IAM/服务合同、不可变审批、素材投影与事件、成片来源验证、可靠 outbox、DAM 前端和生产验证。

### Modified Capabilities

无。本 change 是 umbrella 规范的 DAM 责任切片，不改变 canonical 联合业务要求。

## Impact

- 实施仓库：`C:\Users\24965\Desktop\reset-unified`；本 change 只存放交付 spec/task，代码在 DAM 统一仓库实施。
- DAM 后端：`apps/api-dam/` 的 models、routers、schemas、services、integrations、workers、Alembic、配置和部署入口。
- DAM 前端：`frontend/` 现有 DAM 页面、`damApi`、上传/表格/弹窗和 Workspace 状态。
- API：DAM D-01～D-08；DAM 仅对 Content 来源消费 C-03/C-04；DAM 通过 outbox 投递 C-01/C-02。DAM 本地 Script/Proposal API 保持独立，不与 Content PublishingJob 共用状态或主键语义。
- 合同：`docs/Content/22-DAM域对接契约清单.md`、协调矩阵 `docs/Content/23-DAM-CONTENT双域并行执行与统一验收矩阵.md` 和 umbrella change。
- 并行对端：`implement-content-side-dam-integration`。该 change 负责 Content 用户/Workspace/RBAC、HttpOnly Cookie、DAM capability 投影和 `dam-proxy`；本 DAM change 负责 DAM 资源、DAM 本地 Script/Proposal、审核、成片、OSS 和 D-01～D-08 provider。两个域保持主数据解耦，不共享数据库外键。
## 2026-09-13 13.8 scope closure

The follow-up keeps the existing Content proxy, DAM service, PostgreSQL facts, outbox and worker task tables as the only paths. It closes current-source script/media/video contract drift, migration 011 downgrade safety, bounded outbox classification, worker readiness and live/static OpenAPI parity. Shooting-status persistence remains deferred because the current Script model has no such domain field; no simulated success is introduced. Release gates 10.9 and 10.10 remain unchanged.

## 2026-09-13 implementation closure note

已完成路线 B 代码接线与本地验证：DAM 视觉任务仅经 Content HMAC `visual-tags` 执行，复用 `asset_tagging/vision_llm`、LLMConfig、场景、Workspace 授权和视觉 adapter；DAM 不含视觉密钥/provider/model 默认。UploadTask/FolderDownloadTask 使用 migration 012 租约，AI/folder 外部 I/O 与短事务分离，MediaTag source 为 `vision_llm`。媒体关联 PATCH 使用 body Actor；Script CRUD 保存 RequestReceipt 安全响应；storage provider transient error 为 503 retryable；异常 envelope 含 request/correlation/contract metadata；reconcile 日志脱敏。登录页空字段，设置页仅 super_admin 请求全局凭据，素材/成片错误态与上传回读、Brand Kit 部分失败、文件夹 prefix 层级和 frontend non-root 已接线。

验证：DAM 全量 58 passed/2 skipped；Content DAM 合同 5 passed；frontend typecheck 与 DAM/Content 静态集合通过；OpenSpec strict 与 compileall 通过。真实 Compose 当前仍为旧容器（MinIO 9001 运行映射尚未复读，DAM/Content 镜像未重建）；Golden Seed clean reset、migration 012 upgrade/repeat/downgrade、真实 MinIO/HttpOnly Cookie/Chromium 需部署窗口复跑，故 13.10.13/13.10.15 保持未完成。发布门禁 10.9/10.10 继续延期。
