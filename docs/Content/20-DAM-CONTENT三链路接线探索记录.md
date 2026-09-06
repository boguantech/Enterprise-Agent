# DAM / Content 三链路接线探索记录

## 2026-08-06 多租户设置与角色模型裁决（已确认）

> **Superseded（2026-08-10）**：本节旧“平台日志设置”与广义 Workspace “模型/API Key/Agent/仿真/业务规则/数据参数/额度”属于历史规格，不再实施。现行产品继承面只允许 `persona_ai_enabled` 与 `prediction_profile`；Provider/credential 治理另属独立变更，版本/升级/日志/Oransim 技术参数/容器/mock/api/人口规模/CLI/Guest token 从 Settings 产品面删除。Guest 全链删除与生产 API docs 关闭分别由 `[W1-GUEST-CLEANUP]`、`[W1-PROD-DOCS]` owner 负责。

- “系统设置”保留为平台级配置，仅供 platform global admin 管理平台默认值、Provider/模型目录与可选 Provider、安全策略等基础能力；Provider/API Key 等部署密钥继续由 secret store 管理，不能下沉到普通 Workspace admin。
- 在现有头像菜单 `/settings` 内增加“模型设置”Tab 作为 Workspace 级业务配置面，但维护者不是 Workspace admin：platform global admin 先切换当前 Workspace 后维护该 Workspace 的模型/API Key、Agent 参数、仿真模型、业务规则和数据参数；保存、读取、额度读取/分配和运行时解析均以当前 Workspace 为唯一作用域，租户之间完全隔离，不新增独立路由。
- 租户 API Key 采用应用加密后存 Content DB，按 Workspace 保存密文/版本/脱敏状态，主密钥由 secret store/env 注入；平台级 Provider 密钥仍由 secret store 管理，任何前端、日志和 DAM 请求只拿到掩码或安全引用。
- 超级管理员采用双层作用域：未切换时可管理所有租户/Workspace/账号等管理元数据；切换后继承该 Workspace admin 的业务数据可见范围，不得直接枚举其他租户业务数据。
- Content 当前阶段固定三类角色：`super_admin`、`workspace_admin`、`content_user`；`normal_user` 不属于 Content 角色，Content 未开通时直接拒绝域访问。Workspace admin 只管理本 Workspace 用户生命周期（新增、编辑、启停、邮箱、Content 密码重置）和三类角色绑定，不管理模型/仿真或系统设置；普通 `content_user` 只能使用本 Workspace Content 业务功能，不可查看用户列表、角色管理或任一设置页。可组合权限包/Workspace-local 模板先记录为后续未决，不在当前任务线程实现。
- 以上是对 22/23 号合同及 `implement-content-side-dam-integration` 原有第 11 组任务的增量裁决，不创建新文档或新 change。DAM 仍只负责其权威 User/Workspace/WorkspaceMember、`dam_role` 与 DAM 凭证 provider；Content 负责页面、作用域、平台设置 guard 和安全投影。

## 2026-08-04 后续裁决说明

本文保留 2026-07-24 三链路探索事实，不直接重写历史问题。共同账号、Workspace、权限、凭证和全局设置的后续裁决已融入 22/23 号合同与 `implement-content-side-dam-integration` 原有 spec/tasks：认证分域、DAM 身份权威、Content `/admin/users` 统一入口、共享成员加分域角色、凭证分域、secret/platform/workspace 设置分层。

因此，本文后续章节中仍把“服务身份、Actor 映射、删除同步或全局开关”列为未决的问题，只代表当时探索状态；与 22/23 号合同和原 Content change 的后续裁决冲突时以后者为准。三条业务链路、不可变快照、软引用、单主成片和无第三次审批等已确认事实继续有效。

> 状态：探索中，不是实施规格  
> 日期：2026-07-24  
> 范围：DAM 图片软引用、DAM 审批、DAM 成片与 Content 发送任务关联  
> 代码基线：Content 当前 worktree + `C:\Users\24965\Desktop\refactoring_project` DAM 当前代码

## 1. 已确认业务决策

1. DAM 图片进入 Content 素材库采用软引用。文件主权、存储和生命周期仍属于 DAM，Content 不复制文件。
2. 正式 DAM 送审触发点是内容工坊“发布前确认”页的“确认提交”。
3. 审批对象是本次提交的不可变快照；复用 `PublishingJob.payload_snapshot`，不新增第二套审批或发布账本。
4. Creation 仍是可持续编辑的上游创作主对象。每次提交生成新快照和新审批；旧 PublishingJob 永远消费旧快照。
5. 脚本审批通过后进入 DAM 制作链，不直接开放 Content 平台发送；图文审批通过后可进入 Content 发布中心。
6. DAM 成片关联 Content `PublishingJob`。每个视频 PublishingJob 固定一个主 `FinishedVideo`。
7. 跨服务调用采用服务身份 + actor 审计；DAM 在服务鉴权后重新校验 actor 的 Workspace 成员和权限，不把短期用户 Token 存入异步队列。
8. DAM 删除源文件时，Content 活动引用自动解除；已审批、已发送 PublishingJob 的历史快照保留并标记源已删除。
9. DAM 标签在引用时导入为来源快照，Content 标签此后独立维护；不做双向实时同步。
10. DAM 审核保存完整脱敏提交快照与 hash，不在审核时回读当前可变 Creation。
11. DAM 成片审批通过后不改写原脚本审批 job。用户在 Content 发布中心选择一个 approved FinishedVideo，创建新的视频发送 PublishingJob。
12. 新视频 PublishingJob 不做第三次审批；只有来源脚本 job approved、FinishedVideo approved 且 Workspace/可用性校验通过时，才直接创建 confirmed 发送 job。

## 2. 当前真实主链

```text
Offer 商品详情
  -> 知识 / 素材 / BrandKit / Strategy Unit
  -> 选题 / 图文 / 脚本工作室
  -> 保存 Creation
  -> 内容工坊点击“送去确认”
  -> POST /api/v1/creations/review-batches
  -> Creation.review_batch_id
  -> 发布前确认页检查内容、选择 KOL
  -> POST /api/v1/creations/review-list/{batch_id}/submit
  -> 当前兼容旁路直接创建 confirmed PublishingJob
  -> 发布中心
  -> 非脚本内容配置平台草稿
  -> TaskRun: submitted -> running -> draft_saved/local_draft_saved | manual_required | failed
  -> 用户在平台人工发送
  -> POST /api/v1/publishing-jobs/{id}/confirm-sent
  -> user_confirmed_sent
  -> PATCH /api/v1/publishing-jobs/{id}/metrics
  -> remote_refs.actual_metrics
  -> KOL ROI / Strategy Learning 刷新
```

关键前端触发位在 `frontend/src/app/(dashboard)/content/page.tsx` 的 `handlePushReview()` 与 `handleSubmitReviewList()`。商品详情只提供创作上下文和工作室入口，不直接触发审批。发布中心位于 `frontend/src/app/(dashboard)/content/publish/page.tsx`。

## 3. 已有可复用能力

### 3.1 Content

| 能力 | 当前载体 | 可复用结论 |
|---|---|---|
| 商品、知识、素材、策略上下文 | Offer、Knowledge、Asset、BrandKit、StrategyUnit | 保留现有聚合与工作室入口 |
| 创作主对象 | `Creation` | 保持为上游可编辑对象 |
| 提交分组 | `Creation.review_batch_id` + review-list API | 保留现有发布前确认 UI 和 KOL 选择 |
| 冻结内容 | `PublishingJob.payload_snapshot` | 深化为唯一获批发送快照 |
| 审批门禁 | `review_status`、`approval_status`、`confirmed_at` | 直接承接 DAM 状态，不新增账本 |
| 外部任务 | `TaskRun` + publishing executor | 复用作 DAM 送审 outbox/worker 和平台草稿任务 |
| 平台执行输入 | `PublishExecutionTaskParams.creation_snapshot/assets` | 改为从获批 payload snapshot 构造，不再回读当前 Creation |
| 素材标签/解析 | Asset `tags_json`、parse job、搜索、tag analytics | DAM 软引用 Asset 复用同一素材页面和标签能力 |
| 人工发送与回填 | `user_confirmed_sent` + metrics catalog + `actual_metrics` | 原样保留 |
| DAM 预埋边界 | `/publish/jobs/{id}/dam-review`、`/publish/callback`、`remote_refs.dam_review` | DTO 可复用，实现语义需修正 |

### 3.2 DAM

| 能力 | 当前载体 | 可复用结论 |
|---|---|---|
| 素材主对象 | `MediaFile` | 作为图片/视频文件 source of truth |
| 结构化/自由标签 | `MediaTag`、`TagDimension`、`TagOption`、`custom_tags` | 可作为 DAM 原始标签；Content 可保存导入快照或映射结果 |
| 受控上传 | `UploadTask` + OSS confirm/callback | 保留，不让 Content 直接写 DAM 存储 |
| 统一审核 | `ReviewTask` | 保留审核任务聚合和 `pending_review/approved/rejected` 状态机 |
| 成片 | `FinishedVideo` | 保留成片主权和脚本软引用 |
| DAM -> Content 出口 | `integrations/content_gateway.py` | 保留单一网关位置，修正契约和可靠性 |
| 前端页面 | `/dam`、`/dam/audits`、`/dam/videos` | 页面骨架和列表/审核/成片选择可复用，需清理 mock 与补真实动作 |

## 4. 三条链路的当前缺口

### 4.1 DAM 图片软引用到 Content Asset

当前 DAM 已有 `MediaFile` 列表、详情、下载和临时预览 URL；Content 已有 Asset 上传、解析、标签、搜索和缩略图接口，但两边尚未接通。

缺口：

1. Content `Asset` 没有稳定的 DAM source identity。现有 `storage_uri` 是 Content 本地存储路径，不能保存会过期的 DAM 预签名 URL。
2. 没有“引用 DAM MediaFile 为 Content Asset”的应用接口和幂等规则。
3. 没有 DAM 服务端受控预览/读取契约供 Content 使用；前端临时 URL 不能当长期引用。
4. DAM `PATCH /media/{id}/tags` 和 `PATCH /media/{id}/scripts` 只有 schema/service 草稿，路由未实现。
5. `update_media_scripts()` 仍为 `pass`，`MediaFile` 也没有真实 `script_ids` 字段或关联表。
6. DAM AI 视觉服务能算出标签，但 `_trigger_ai_tagging()` 只记录日志，没有把 `qwen_vl` 标签写回 `MediaTag`。
7. DAM 素材页的 AI 特征、脚本关联、部分缩略图/存储文案仍有硬编码或演示内容，不能作为已接线证据。
8. DAM 删除事件需要解除未审批/未发送的活动 Asset 引用和待执行视频选择；已审批、已发送快照只标记 `source_deleted` 并保留审计事实。

建议边界：

```text
DAM MediaFile (owner)
  -> Content 引用动作
  -> 现有 Asset (scope_type/scope_id/asset_type/tags_json)
       metadata_json.source = {
         domain: "dam",
         media_file_id,
         observed_at,
         source_updated_at,
         availability,
         source_tags_snapshot
       }
  -> 预览时由 Content 后端向 DAM 换取短期可读 URL或代理流
```

第一阶段优先复用 `metadata_json` 和现有 Asset 标签/搜索能力；DAM 标签只作为 `source_tags_snapshot` 导入，Content `tags_json` 独立维护且不反写 DAM。若后续需要数据库级唯一约束和高频 source 查询，再评估显式 source columns/index，不先新建平行素材表。

### 4.2 Content -> DAM 审批 -> Content 回传

当前 Content 的 review-list submit 固定调用 `create_compatibility_approved_job()`，直接写：

- `review_status=delivered`
- `approval_status=confirmed`
- `dispatch_status=not_requested`
- `payload_snapshot.review_mode=dam_compatibility_bypass`

这意味着当前没有真实 DAM 审批门禁。

虽然 Content 已预埋 DAM submit/callback，但与 DAM 当前代码存在以下错位：

| 项目 | Content 当前预埋 | DAM 当前实现 | 结论 |
|---|---|---|---|
| 创建路径 | 默认 `/api/v1/dam/review-tasks` | `/api/v1/dam/{workspace_id}/review-tasks` | 路径不匹配 |
| 请求字段 | `title`、`summary`、`target_data`、`callback_url` | `display_title`、`display_summary`，不接受 target_data/callback_url | DTO 不匹配 |
| target_id | Creation ID | 文档预期 Content 业务对象 ID | 未锁定提交快照 |
| 鉴权 | `X-Callback-Key` | 用户 JWT + DAM role | 鉴权不匹配 |
| DAM 回调目标 | Content `/api/v1/publish/callback` | gateway 写 `/api/v1/content/internal/review-callback` | 路径不匹配 |
| 回调 Header | Content 校验 `X-Callback-Key` | DAM 发 `X-Internal-Key` | Header 不匹配 |
| 回调执行 | Content 只更新 `remote_refs.dam_review` | DAM execute_review 中调用仍是 TODO | 闭环缺失 |
| 审批门禁 | callback 不改变 `approval_status` | DAM 输出 approved/rejected | 通过后仍不能/不应自动放行 |
| 可靠性 | 同步 HTTP helper | DAM gateway 返回 bool，未落 outbox/retry | 无可靠重试与死信 |
| 幂等 | 依赖 review_task_id 查询 | DAM 仅应用层检查活跃任务 | 缺跨重试 idempotency key/数据库约束 |

正式状态机应为：

```text
确认提交
  -> 创建 PublishingJob(snapshot_hash, immutable payload)
  -> review_status=queued, approval_status=pending
  -> 同事务创建 DAM submit TaskRun/outbox
  -> worker POST DAM（幂等键 = publishing_job_id + snapshot_hash）
  -> DAM ReviewTask.pending_review
  -> Content review_status=delivered，remote_refs.dam_review 写 task id
  -> DAM approve/reject
  -> DAM callback/outbox
       approved -> Content approval_status=confirmed, confirmed_at=...
       rejected -> Content approval_status=rejected
  -> 只有 confirmed 的非脚本 job 可配置平台草稿
  -> confirmed 脚本进入 DAM 制作链
```

审批中请求失败必须保留 pending/failed 事实并可重试，禁止回退到 compatibility confirmed。

### 4.3 DAM FinishedVideo 与 Content PublishingJob

当前 DAM `FinishedVideo` 只有 `script_id` 软引用；Content `PublishingJob` 没有 DAM video identity。DAM 成片上传会创建 `FinishedVideo + ReviewTask`，但初始 `script_id=None`，之后由 DAM 视频页 PATCH 关联脚本。

缺口：

1. Content 没有查询“某已审批脚本对应的 DAM approved videos”的接口适配器。
2. DAM 没有按 Content PublishingJob 反查/声明使用关系的字段或接口。
3. Content 发布中心没有 DAM 已审批成片选择器，也没有“从成片创建视频发送 Job”的动作。
4. 新视频 PublishingJob snapshot 和 executor assets 尚不能保存 `dam_finished_video_id`、来源脚本审批 job、source version/hash、审批状态快照。
5. DAM 对 `script_id` 只做 UUID 软写入，没有通过 Content gateway 验证脚本存在、Workspace 一致且已审批。
6. 成片被删除、替换、驳回或权限收回时，未定义已绑定但未执行 job 的门禁。
7. 当前平台 payload builder 主要围绕图文封面/结构化 assets，视频平台单主成片契约未形成。

建议关系：

```text
Approved script PublishingJob snapshot
  -> DAM 制作
  -> FinishedVideo(script_submission_ref, approved)
  -> Content 发布中心选择一个主成片并创建新的 video PublishingJob
  -> video PublishingJob.payload_snapshot.primary_video = {
       source: "dam",
       finished_video_id,
       source_review_job_id,
       source_updated_at/version,
       checksum_or_etag,
       approval_status: "approved"
     }
  -> executor 提交前服务端再校验可用性
  -> TaskRun 固化同一 primary_video ref
```

## 5. 前端触发位置与页面调整方向

1. 商品详情：继续只负责创作上下文，不增加审批按钮。
2. 内容工坊“送去确认”：继续创建 review batch，只进入发布前确认，不调用 DAM。
3. 发布前确认“确认提交”：替换 compatibility bypass；展示 `送审中 / DAM 审核中 / 已通过 / 已驳回 / 送审失败可重试`。
4. 发布中心：
   - pending/rejected/failed 只展示状态和处理入口；
   - approved article 才可配置草稿；
   - approved script 只展示审核结果和“进入 DAM 制作链”；
   - 视频发送从 approved DAM FinishedVideo 新建 job；每个 job 只绑定一个主成片。
5. DAM 审核中心：读取冻结摘要/详情，不回读可变 Creation 作为审批事实。
6. DAM 视频页：从已审批脚本提交中选择来源，上传成片后形成明确关联。

## 6. 分阶段计划

### Phase 0：契约定稿

- 定义服务身份 + actor 审计、workspace 传递、幂等键和错误码。
- 定义 DAM MediaFile soft-ref DTO、ReviewTask DTO/callback、FinishedVideo selection DTO。
- 定义 snapshot hash/version 与失效语义。
- 用双方 OpenAPI 做对象级 diff，禁止按猜测接线。

### Phase 1：审批闭环

- 把 review-list submit 从 bypass 改为 pending PublishingJob + TaskRun/outbox。
- 对齐 DAM create/review/callback 路径、字段、鉴权和状态映射。
- executor 改为只消费获批 `payload_snapshot`。
- 增加幂等、乱序回调、重复回调、超时、拒绝和失败不放行测试。

### Phase 2：DAM 图片软引用

- Content 增加引用动作，落现有 Asset；不复制二进制。
- 增加 DAM 受控 resolve/preview 能力和 Content availability 检查。
- 复用 Content Asset 标签、搜索、解析状态和证据选择 UI。
- 清理 DAM 素材页内联 mock，补真实标签保存和 AI 标签持久化。

### Phase 3：脚本制作与成片绑定

- DAM 只接受已审批脚本提交作为制作来源。
- FinishedVideo 建立稳定 script submission 软引用并验证 Workspace/状态。
- Content 发布中心增加 approved video 单选，并从来源脚本 job + 主成片创建新的 video PublishingJob。
- executor 提交前校验成片仍 approved/available，执行后保留历史快照。

### Phase 4：真实验收

- 双服务真实认证、PostgreSQL、容器和浏览器点击验收。
- 覆盖跨 Workspace、权限撤销、删除/tombstone、重复提交、乱序回调和重试。
- 精确 ID 创建、复读、动作、刷新、清理；不使用失败后模拟成功。

## 7. 尚待业务确认

1. 服务身份的具体凭证形态、签名字段、轮换和 replay window。
2. DAM 删除事件采用 webhook/outbox 主动通知，还是 Content 周期性 reconciliation 兜底，或两者并用。
3. 完整脱敏审批快照的最大体积、附件传递方式和字段 allowlist。
4. DAM 标签到 Content 标签的首次映射规则：原样快照、分类映射或同义词归一。

## 8. 本轮不应误判为已完成的能力

- DAM AI 打标函数存在，不等于标签已持久化。
- Content DAM submit/callback DTO 存在，不等于审批闭环已接通。
- DAM `FinishedVideo.script_id` 存在，不等于已经关联 Content PublishingJob。
- DAM/Content 页面有按钮或状态文案，不等于真实接口与门禁已经完成。
- compatibility confirmed job 不等于 DAM approved。
