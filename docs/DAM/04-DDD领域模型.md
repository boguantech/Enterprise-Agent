# 统一内容中台 - DAM领域模型

> 版本: v0.2 | 状态: 草稿 | 日期: 2026-05-26
> 
> 本文档聚焦 DAM 域自身的领域边界、聚合与核心业务规则。
> 共享用户、认证与 Workspace 结构以 `docs/common/04-共享用户模型与认证最小约束.md` 为准。

---

## 1. 限界上下文 (Bounded Context)

### 1.1 DAM 的职责边界

DAM 域是统一内容中台中的素材资产域，负责以下能力：

1. 素材上传与存储管理
2. OSS / MinIO 上传与下载管道
3. 素材标签管理与 AI 视觉打标
4. 已发布脚本的只读消费与素材关联
5. 成片上传、审核、下载
6. 对 Content 发布的选题/脚本执行审核
7. 通知触发（状态变更通知）

DAM 不负责：

- 品牌、产品、知识库管理
- 选题主 CRUD
- 脚本主 CRUD
- AI 内容生成
- 发布分发

这些能力归 Content 域维护。

### 1.2 上下文关系

| 上游 | 下游 | 关系模式 | 说明 |
|------|------|---------|------|
| Core/IAM | DAM | Conformist | DAM 依赖共享用户、Workspace、认证上下文 |
| DAM | Content | Partnership | Content 读取 DAM 素材能力 |
| Content | DAM | Partnership | Content 发布选题/脚本到 DAM 审核 |
| OSS/MinIO | DAM | Infrastructure Dependency | 对象存储由基础设施提供 |
| AI Vision Service | Content/DAM 协作 | Generic Subdomain | 视觉 provider 必须由唯一治理链路选择；当前 DAM 直连 DashScope/qwen-vl-plus 与 Golden Seed/权限体系脱节，路线待决 |

### 1.3 核心业务规则

- 所有 DAM 数据必须按 `workspace_id` 隔离
- 用户权限由共享认证上下文 + `dam_role` 决定
- 素材和成片的对象存储写入必须通过受控上传链路进入数据库
- DAM 只消费 Content 已发布脚本，不拥有脚本主数据
- Content 的选题/脚本审核在 DAM 执行，但审核对象主数据仍归 Content

---

## 2. 共享核心依赖

> **重要说明：schema 命名约定（2026-05-26 确认）**
>
> `dam.users`、`dam.workspaces`、`dam.workspace_members` 这三张表虽然物理上位于 DAM 的 PostgreSQL 实例、放在 `dam` schema 下，但它们是**全局共享表**，不是 DAM 域私有数据。
>
> - DAM 负责这三张表的写入（用户注册/登录/JWT 签发、Workspace 创建）
> - Content 域通过 HTTP 调用 DAM API 读取用户和 Workspace 信息，不直接连接这个数据库
> - 表名前缀 `dam.` 是物理存储位置，不代表数据归 DAM 域独占
>
> 原文档中所有 `core.users` / `core.workspaces` / `core.workspace_members` 的引用，均等价于 `dam.users` / `dam.workspaces` / `dam.workspace_members`。

### 2.1 User（共享引用）

DAM 不定义 `User` 的主表结构，只依赖以下最小字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 用户主键 |
| email | string | 登录邮箱 |
| display_name | string | 展示名称 |
| is_super_admin | boolean | 是否超级管理员 |
| status | enum | active / pending / disabled |

### 2.2 Workspace（共享引用）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | Workspace 主键 |
| name | string | 企业/项目名称 |
| content_enabled | boolean | 是否已开通 Content 域 |
| status | enum | active / disabled |

### 2.3 WorkspaceMembership（共享引用）

| 字段 | 类型 | 说明 |
|------|------|------|
| user_id | UUID | 用户 ID |
| workspace_id | UUID | Workspace ID |
| dam_role | enum | dam_admin / dam_operator / dam_editor / dam_copywriter / dam_downloader / dam_pending |
| content_role | enum | content_admin / none |

---

## 3. DAM 核心实体

## 3.1 MediaFile（素材文件）⭐ 聚合根

### 业务语义
素材文件是 DAM 域最核心的资产实体，代表一个已受控进入系统、可被查看、筛选、关联、下载的文件对象。

### 核心字段

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| workspace_id | UUID | 所属 Workspace |
| title | string | 素材标题 |
| original_filename | string | 原始文件名 |
| storage_key | string | 对象存储 key |
| file_type | enum | image / video / package / document / other |
| mime_type | string | MIME 类型 |
| file_size | bigint | 文件大小 |
| thumbnail_key | string | 缩略图对象 key |
| note | text | 备注 |
| folder_name | string | 文件夹名 |
| relative_path | string | 文件夹上传相对路径 |
| uploaded_by | UUID | 上传者 |
| upload_task_id | UUID | 来源上传任务 |
| custom_tags | jsonb | 手工标签 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### 业务规则

- `storage_key` 必须唯一，指向实际对象存储位置
- `relative_path` 必须是相对路径，不能包含 `..`
- 删除素材时必须清理对象存储文件
- 素材可以关联多个已发布脚本
- 素材标签可以来自用户选择、脚本继承、AI 打标

---

## 3.2 UploadTask（上传任务）⭐ 聚合根

### 业务语义
UploadTask 不是临时工具对象，而是保障“OSS 文件存在”和“数据库记录存在”一致性的业务聚合。

### 核心字段

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| workspace_id | UUID | 所属 Workspace |
| uploaded_by | UUID | 发起人 |
| status | enum | pending / ready / failed / orphaned / deleted |
| storage_key | string | 预分配对象 key |
| original_filename | string | 原始文件名 |
| content_type | string | MIME 类型 |
| expected_size | bigint | 前端上报大小 |
| actual_size | bigint | 实际对象大小 |
| etag | string | 对象摘要 |
| title | string | 预填标题 |
| note | text | 预填备注 |
| folder_name | string | 文件夹名 |
| relative_path | string | 相对路径 |
| city | string | 城市标签快捷值 |
| script_ids_cache | jsonb | 脚本关联缓存 |
| tag_option_ids_cache | jsonb | 标签缓存 |
| media_file_id | UUID | 成功落库后的素材ID |
| expire_at | datetime | 签名过期时间 |
| callback_received_at | datetime | 回调接收时间 |
| error_message | text | 错误信息 |

### 业务规则

- 任务只能由上传者本人确认查询
- `pending -> ready` 必须幂等
- OSS 回调与前端主动 confirm 都可以推进任务完成
- 后处理失败不应回滚已完成的素材落库

---

## 3.3 MediaTag（素材标签）

### 业务语义
MediaTag 保存素材的结构化标签和来源信息，支持人工标签、AI 标签以及跨域继承标签。

### 核心字段

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| workspace_id | UUID | 所属 Workspace |
| media_file_id | UUID | 素材 ID |
| tag_option_id | UUID | 结构化标签选项 |
| tag_text | string | 非结构化标签文本 |
| source | enum | manual / qwen_vl / inherited_script / inherited_proposal |
| confidence | float | AI 置信度 |
| created_by | UUID | 标注人 |
| created_at | datetime | 创建时间 |

### 业务规则

- AI 标签与人工标签可以共存
- 若存在“地域维度”标签，需要单独处理城市值
- 从 Content 继承的标签只依赖共享接口，不直查 Content schema

---

## 3.4 FinishedVideo（成片）⭐ 聚合根

### 业务语义
FinishedVideo 表示可被审核与下载的成品视频，是 DAM 的交付物聚合根。

### 核心字段

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| workspace_id | UUID | 所属 Workspace |
| title | string | 标题 |
| description | text | 描述 |
| storage_key | string | 视频对象 key |
| mime_type | string | MIME 类型 |
| file_size | bigint | 文件大小 |
| script_id | UUID | 关联脚本 |
| uploaded_by | UUID | 上传者 |
| review_status | enum | pending_review / approved / rejected |
| reject_reason | text | 驳回原因 |
| review_comment | text | 审核备注 |
| reviewed_by | UUID | 审核者 |
| reviewed_at | datetime | 审核时间 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### 业务规则

- 上传者只能修改自己未通过审核的成片
- 已通过审核的成片不能再次修改
- 下载权限受 `dam_role` 控制
- 成片审核可以对外暴露业务接口，但底层可同时落统一审核记录

---

## 3.5 ReviewTask（审核任务）⭐ 聚合根

### 业务语义
ReviewTask 是新架构下 DAM 审核流的统一抽象，承接来自 Content 的选题/脚本审核请求，以及 DAM 自己的成片审核记录。

### 核心字段

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| workspace_id | UUID | 所属 Workspace |
| target_type | enum | proposal / script / finished_video |
| target_id | UUID | 审核对象 ID |
| source_domain | enum | content / dam |
| status | enum | pending_review / approved / rejected |
| review_comment | text | 审核备注 |
| reject_reason | text | 驳回原因 |
| created_by | UUID | 发起人 |
| reviewer_id | UUID | 审核人 |
| reviewed_at | datetime | 审核时间 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### 业务规则

- 同一业务对象在同一时间只能有一个活跃待审核任务
- 审核完成后必须把结果通知或回写给对象所属域
- Content 主对象状态变化由 Content 维护，DAM 只输出审核结论

---

## 4. 值对象 (Value Objects)

| 值对象 | 所属聚合 | 字段 | 说明 |
|--------|---------|------|------|
| UploadPolicy | UploadTask | {storage_key, host, policy, signature, expire_at} | 上传签名信息 |
| ReviewDecision | ReviewTask / FinishedVideo | {action, reject_reason, review_comment, reviewer_id, reviewed_at} | 审核决定 |
| FolderDownloadToken | MediaFile | {folder_name, user_id, expires_at} | 文件夹下载短期凭证 |
| MediaFilter | MediaFile | {type, script_id, uploader_id, date_from, date_to, q} | 素材列表筛选条件 |

---

## 5. 聚合与事务边界

| 聚合根 | 内部对象 | 事务边界说明 |
|--------|---------|-------------|
| MediaFile | MediaTag（可后续追加） | 素材落库时要求主记录一致；标签可异步补充 |
| UploadTask | — | 上传状态流转必须单聚合强一致 |
| FinishedVideo | — | 成片上传/审核是独立事务边界 |
| ReviewTask | — | 审核流记录独立事务 |

### 5.1 跨聚合规则

- 聚合间通过 ID 引用，不持有对方实体
- MediaFile 与 Content 脚本只通过脚本 ID 建关系
- ReviewTask 与 Content 对象只通过 `target_type + target_id` 关联

### 5.2 一致性原则

- 上传任务完成时，`UploadTask` 与 `MediaFile` 需在同一数据库事务内完成主状态落库
- AI 打标、通知发送允许在事务后异步进行
- Content 审核结果回写允许走共享服务调用，不要求跨域数据库事务

---

## 6. 领域事件 (Domain Events)

| 事件 | 触发时机 | 消费者 | 说明 |
|------|---------|--------|------|
| MediaUploadTaskCreated | 创建上传任务后 | 前端/上传服务 | 用于上传流程开始 |
| MediaStored | UploadTask 完成落库后 | AI打标服务、通知服务 | 素材正式入库 |
| MediaLinkedToScript | 素材关联脚本后 | 通知服务 | 提示关联关系变化 |
| FinishedVideoUploaded | 成片上传成功后 | 通知服务 | 通知相关角色 |
| FinishedVideoReviewed | 成片审核完成后 | 通知服务 | 发送审核结果 |
| ReviewTaskCreated | Content 发布审核请求后 | DAM 工作台 | 出现在待审核列表 |
| ReviewTaskReviewed | 审核任务完成后 | Content 共享服务 | 回写审核结论 |

---

## 7. 权限与角色模型（DAM视角）

### 7.1 DAM 角色

| 角色 | 能力摘要 |
|------|---------|
| dam_admin | DAM 域最高权限，管理成员与审核 |
| dam_operator | 审核成片，查看待审核任务 |
| dam_editor | 上传素材/成片，更新拍摄状态，关联素材 |
| dam_copywriter | 查看素材和脚本 |
| dam_downloader | 下载已通过资源 |
| dam_pending | 仅登录，无业务权限 |

### 7.2 关键权限判断规则

- `is_super_admin = true` 时可越过 Workspace 角色限制
- `dam_pending` 不得访问业务接口
- 上传者（owner）可删除/修改自己的素材和未通过审核的成片
- `dam_admin` 可删除任意素材、成片，并执行审核

---

## 8. 跨域关系说明

### 8.1 DAM → Content

DAM 向 Content 提供：

- 素材搜索
- 素材详情
- 素材下载地址
- 成片状态/结果能力（如后续需要）

### 8.2 Content → DAM

Content 向 DAM 提供：

- 已发布脚本只读列表/详情
- 发布选题到 DAM 审核
- 发布脚本到 DAM 审核
- 接收 DAM 审核结果回写

### 8.3 不能跨域直查的内容

DAM 不应：

- 直接 CRUD Content 的 Proposal / ShootingScript
- 直接写 Content schema 中的业务状态

---

## 9. 当前阶段待确认事项

1. 成片上传是否完全收敛到 UploadTask 模型
2. ReviewTask 是否覆盖所有成片审核记录
3. 标签共享模型是否放在 `core.tag_options`
4. Content 发布审核请求时，是通过共享服务调用还是 HTTP API
5. DAM 私有用户偏好表是否第一期就落地
