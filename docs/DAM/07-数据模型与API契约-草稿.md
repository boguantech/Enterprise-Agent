# DAM 数据模型与API契约 — 草稿

> 版本: v0.1-draft | 状态: 草稿 | 日期: 2026-05-26
> 
> 本文档基于以下信息起草：
> 1. `docs/common/*` 与 `docs/DAM/*` 中已确认的产品/DDD/协作文档
> 2. 旧 DAM 项目 `D:\南通实习\media-platform` 的真实接口与行为
> 
> **重要说明**：本文档不是旧系统接口的原样抄录，而是面向新架构（FastAPI + modular monolith + dam/content 分域）的迁移版契约草稿。
> 其中“素材/上传/成片”大量继承旧系统成熟行为；“方案/脚本审核”则按新域边界重组，不再沿用旧项目中 DAM 对 proposal/script 的主 CRUD 归属。

---

## 0. 起草原则

### 0.1 迁移原则

- **优先继承成熟链路**：OSS 上传任务、回调验签、素材下载、文件夹打包下载、成片审核等，优先复用旧项目已验证的行为。
- **不继承错误边界**：旧项目中的 `proposals` / `scripts` 虽在同一后端中实现，但新架构中它们应归属 `content` 域；DAM 仅保留只读消费与审核执行职责。
- **统一接口风格**：新系统统一使用 `/api/v1/dam/*` 路径前缀、JWT 认证、统一响应格式。
- **统一上传范式**：素材与成片尽量统一为“创建上传任务 → 直传 OSS → 回调/确认落库”的模式，避免新系统内部存在两套上传心智模型。

### 0.2 与旧系统的主要差异

| 主题 | 旧系统 | 新草稿 |
|------|--------|--------|
| 路由前缀 | `/api/files/*`, `/api/finished-videos/*` | `/api/v1/dam/*` |
| 方案/脚本归属 | 在旧 DAM 项目内 | 迁移到 `content` 域维护 |
| 成片上传 | `presign + confirm` 两步 | 建议对齐为 UploadTask 风格 |
| 响应结构 | DRF 原始对象/数组为主 | 统一包装为 `data` / `detail` / `meta` |
| 权限表达 | 角色类权限判断 | 明确到权限码 |

---

## 第一部分：数据模型草稿

## 实体: 素材文件 (MediaFile)

### 表名
`dam.media_files`

### 业务描述
素材文件是 DAM 域的核心聚合根，承载图片、视频、压缩包等原始素材的元数据、存储定位、标签和脚本关联信息。
上传成功后由 UploadTask 驱动落库，供 DAM 自身管理与 Content 域筛选引用。

### 字段清单

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|--------|------|
| id | UUID | PK | gen_random_uuid() | 主键 |
| workspace_id | UUID | FK→dam.workspaces.id, NOT NULL | — | 所属 Workspace |
| title | varchar(255) | NOT NULL | — | 素材标题，默认取原始文件名去后缀 |
| original_filename | varchar(255) | NOT NULL | — | 原始上传文件名 |
| storage_key | varchar(500) | UNIQUE, NOT NULL | — | OSS / MinIO 对象 key |
| file_type | varchar(20) | NOT NULL | 'other' | 文件类型枚举 |
| mime_type | varchar(100) | — | '' | MIME 类型 |
| file_size | bigint | NOT NULL | 0 | 文件大小（字节） |
| thumbnail_key | varchar(500) | nullable | — | 缩略图对象 key |
| note | text | — | '' | 上传备注 |
| folder_name | varchar(255) | — | '' | 文件夹名 |
| relative_path | varchar(500) | — | '' | 文件夹上传时的相对路径 |
| uploaded_by | UUID | FK→dam.users.id, NOT NULL | — | 上传者 |
| upload_task_id | UUID | FK→dam.upload_tasks.id, nullable | — | 来源上传任务 |
| review_status | varchar(20) | nullable | — | 如需参与审核时的状态扩展位 |
| custom_tags | jsonb | NOT NULL | '[]' | 手工自定义标签 |
| created_at | timestamptz | NOT NULL | now() | 创建时间 |
| updated_at | timestamptz | NOT NULL | now() | 更新时间 |

### 索引

| 索引名 | 字段 | 类型 | 说明 |
|--------|------|------|------|
| idx_media_files_workspace | workspace_id | btree | Workspace 内列表查询 |
| idx_media_files_uploaded_by | uploaded_by | btree | 按上传者筛选 |
| idx_media_files_file_type | file_type | btree | 按类型筛选 |
| idx_media_files_ws_created | workspace_id, created_at desc | btree | 按时间倒序列表 |
| idx_media_files_ws_folder | workspace_id, folder_name | btree | 文件夹操作 |

### 关联关系

| 关系 | 目标表 | 说明 |
|------|--------|------|
| 多对一 | dam.workspaces | 所属 Workspace |
| 多对一 | dam.users | 上传者 |
| 一对一 | dam.upload_tasks | 可追溯到上传任务 |
| 多对多 | dam.media_tags | 结构化标签 |
| 多对多 | content.shooting_scripts | 与已发布脚本建立引用关系 |

### 枚举值

| 字段 | 值 | 说明 |
|------|----|------|
| file_type | image | 图片 |
| | video | 视频 |
| | package | 压缩包 |
| | document | 文档 |
| | other | 其他 |

### 备注/注意事项
- 旧系统根据文件后缀推断 `file_type`，新系统可沿用，但建议保留 MIME 类型作为补充。
- `relative_path` 必须为相对路径，禁止 `/` 开头和 `..`。
- 文件删除需同时删除对象存储文件，避免孤儿对象。

---

## 实体: 上传任务 (UploadTask)

### 表名
`dam.upload_tasks`

### 业务描述
上传任务用于承接“先签名直传 OSS、后回调/确认落库”的上传链路，是保证对象存储与数据库一致性的核心中间实体。

### 字段清单

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|--------|------|
| id | UUID | PK | gen_random_uuid() | 主键 |
| workspace_id | UUID | FK→dam.workspaces.id, NOT NULL | — | 所属 Workspace |
| uploaded_by | UUID | FK→dam.users.id, NOT NULL | — | 上传发起人 |
| status | varchar(20) | NOT NULL | 'pending' | 任务状态 |
| storage_key | varchar(500) | UNIQUE, NOT NULL | — | 预分配 OSS key |
| original_filename | varchar(255) | NOT NULL | — | 原始文件名 |
| content_type | varchar(100) | — | '' | MIME 类型 |
| expected_size | bigint | NOT NULL | 0 | 前端上报大小 |
| actual_size | bigint | NOT NULL | 0 | OSS 确认大小 |
| etag | varchar(128) | — | '' | OSS ETag |
| title | varchar(255) | — | '' | 预填标题 |
| note | text | — | '' | 预填备注 |
| folder_name | varchar(255) | — | '' | 文件夹名 |
| relative_path | varchar(500) | — | '' | 相对路径 |
| city | varchar(100) | — | '' | 城市标签快捷值 |
| script_ids_cache | jsonb | NOT NULL | '[]' | 关联脚本缓存 |
| tag_option_ids_cache | jsonb | NOT NULL | '[]' | 结构化标签缓存 |
| media_file_id | UUID | FK→dam.media_files.id, nullable | — | 落库后的正式素材 |
| expire_at | timestamptz | nullable | — | 上传签名失效时间 |
| callback_received_at | timestamptz | nullable | — | 收到 OSS 回调时间 |
| error_message | text | — | '' | 错误信息 |
| created_at | timestamptz | NOT NULL | now() | 创建时间 |
| updated_at | timestamptz | NOT NULL | now() | 更新时间 |

### 索引

| 索引名 | 字段 | 类型 | 说明 |
|--------|------|------|------|
| idx_upload_tasks_workspace | workspace_id | btree | Workspace 查询 |
| idx_upload_tasks_uploaded_by | uploaded_by | btree | 用户轮询任务 |
| idx_upload_tasks_status | status | btree | 状态筛选/清理 |
| idx_upload_tasks_expire_at | expire_at | btree | 过期任务清理 |

### 关联关系

| 关系 | 目标表 | 说明 |
|------|--------|------|
| 多对一 | dam.workspaces | 所属 Workspace |
| 多对一 | dam.users | 上传发起人 |
| 一对一 | dam.media_files | 任务完成后关联正式素材 |

### 枚举值

| 字段 | 值 | 说明 |
|------|----|------|
| status | pending | 已创建，等待 OSS 上传与确认 |
| | ready | 已落库成功 |
| | failed | 失败 |
| | orphaned | 已上传但未完成落库，需要清理 |
| | deleted | 关联资源已删除 |

### 备注/注意事项
- 旧系统 `UploadTaskConfirmView` 与 `OssCallbackView` 都支持将 `pending -> ready`，新系统应保留这种双通路幂等机制。
- 需要行锁 / 幂等保证，防止重复回调重复落库。

---

## 实体: 素材标签 (MediaTag / MediaTagOption)

### 表名
`dam.media_tags`

### 业务描述
用于保存素材的结构化标签与 AI/手工标注结果。旧系统使用 `tags.TagOption` 共享标签体系；新系统建议 DAM 域内显式定义素材标签关系，必要时通过共享标签表承载维度与选项。

### 字段清单

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|--------|------|
| id | UUID | PK | gen_random_uuid() | 主键 |
| workspace_id | UUID | FK→dam.workspaces.id, NOT NULL | — | 所属 Workspace |
| media_file_id | UUID | FK→dam.media_files.id, NOT NULL | — | 关联素材 |
| tag_option_id | UUID | FK→dam.tag_options.id, nullable | — | 结构化标签选项 |
| tag_text | varchar(255) | nullable | — | 非结构化标签文本 |
| source | varchar(20) | NOT NULL | 'manual' | 标签来源 |
| confidence | numeric(5,4) | nullable | — | AI 置信度 |
| created_by | UUID | FK→dam.users.id, nullable | — | 手工标注人 |
| created_at | timestamptz | NOT NULL | now() | 创建时间 |

### 索引

| 索引名 | 字段 | 类型 | 说明 |
|--------|------|------|------|
| idx_media_tags_media | media_file_id | btree | 按素材查询标签 |
| idx_media_tags_workspace | workspace_id | btree | Workspace 级查询 |
| idx_media_tags_option | tag_option_id | btree | 按标签筛选素材 |

### 关联关系

| 关系 | 目标表 | 说明 |
|------|--------|------|
| 多对一 | dam.media_files | 所属素材 |
| 多对一 | dam.tag_options | 结构化选项 |
| 多对一 | dam.users | 标注者 |

### 枚举值

| 字段 | 值 | 说明 |
|------|----|------|
| source | manual | 手工标注 |
| | qwen_vl | AI 视觉识别 |
| | inherited_script | 从脚本继承 |
| | inherited_proposal | 从选题继承 |

### 备注/注意事项
- 旧系统上传素材时会合并“用户预选标签 + 已审核脚本标签 + 已通过方案标签 + AI 打标”。
- 新系统中“从 proposal 继承标签”最终应通过 Content 提供的数据完成，不应让 DAM 直查 Content schema。

---

## 实体: 成片 (FinishedVideo)

### 表名
`dam.finished_videos`

### 业务描述
成片是 DAM 域负责审核与分发的成品视频聚合根，可关联脚本、上传者和审核信息。

### 字段清单

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|--------|------|
| id | UUID | PK | gen_random_uuid() | 主键 |
| workspace_id | UUID | FK→dam.workspaces.id, NOT NULL | — | 所属 Workspace |
| title | varchar(255) | NOT NULL | — | 成片标题 |
| description | text | — | '' | 成片描述 |
| storage_key | varchar(500) | NOT NULL | — | 视频对象 key |
| mime_type | varchar(100) | — | '' | MIME 类型 |
| file_size | bigint | NOT NULL | 0 | 文件大小 |
| script_id | UUID | 软引用→content.creations.id（无FK约束，2026-05-26确认：DAM不建ShootingScript表，直接引用Content的creation_id），nullable | — | 关联脚本 |
| uploaded_by | UUID | FK→dam.users.id, NOT NULL | — | 上传者 |
| review_status | varchar(20) | NOT NULL | 'pending_review' | 审核状态 |
| reject_reason | text | — | '' | 驳回原因 |
| review_comment | text | — | '' | 审核备注 |
| reviewed_by | UUID | FK→dam.users.id, nullable | — | 审核者 |
| reviewed_at | timestamptz | nullable | — | 审核时间 |
| created_at | timestamptz | NOT NULL | now() | 创建时间 |
| updated_at | timestamptz | NOT NULL | now() | 更新时间 |

### 索引

| 索引名 | 字段 | 类型 | 说明 |
|--------|------|------|------|
| idx_finished_videos_workspace | workspace_id | btree | Workspace 列表 |
| idx_finished_videos_status | review_status | btree | 审核状态筛选 |
| idx_finished_videos_script | script_id | btree | 按脚本查询 |
| idx_finished_videos_uploaded_by | uploaded_by | btree | 按上传者查询 |

### 关联关系

| 关系 | 目标表 | 说明 |
|------|--------|------|
| 多对一 | dam.workspaces | 所属 Workspace |
| 多对一 | dam.users | 上传者 |
| 多对一 | dam.users | 审核者 |
| 多对一 | content.creations（软引用，无FK约束） | 关联脚本（Content的creation_id） |

### 枚举值

| 字段 | 值 | 说明 |
|------|----|------|
| review_status | pending_review | 待审核 |
| | approved | 已通过 |
| | rejected | 已驳回 |

### 备注/注意事项
- 旧系统允许上传者修改未通过审核的成片，不允许修改已通过成片。
- 下载权限与素材不同：Downloader 可查看/下载已通过资源，管理员/运营可见全部。

---

## 实体: 审核任务 (ReviewTask)

### 表名
`dam.review_tasks`

### 业务描述
审核任务承接来自 Content 的选题/脚本审核请求，以及 DAM 内部的成片审核动作，是新架构下统一审核流的核心聚合根。

### 字段清单

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|--------|------|
| id | UUID | PK | gen_random_uuid() | 主键 |
| workspace_id | UUID | FK→dam.workspaces.id, NOT NULL | — | 所属 Workspace |
| target_type | varchar(30) | NOT NULL | — | 审核对象类型 |
| target_id | UUID | NOT NULL | — | 审核对象 ID（来自 Content 的 creation_id，软引用无 FK 约束） |
| title | varchar(255) | nullable | — | 展示标题，便于 DAM 列表阅读（由 Content 传入） |
| summary | text | nullable | — | 摘要信息（由 Content 传入） |
| target_data | jsonb | nullable | '{}' | 关键字段快照（由 Content 传入，用于 DAM 审核时展示详情） |
| source_domain | varchar(20) | NOT NULL | — | 来源域 |
| status | varchar(20) | NOT NULL | 'pending_review' | 审核状态 |
| review_comment | text | — | '' | 审核备注 |
| reject_reason | text | — | '' | 驳回原因 |
| created_by | UUID | FK→dam.users.id, NOT NULL | — | 发起人 |
| reviewer_id | UUID | FK→dam.users.id, nullable | — | 审核人 |
| reviewed_at | timestamptz | nullable | — | 审核时间 |
| created_at | timestamptz | NOT NULL | now() | 创建时间 |
| updated_at | timestamptz | NOT NULL | now() | 更新时间 |

### 索引

| 索引名 | 字段 | 类型 | 说明 |
|--------|------|------|------|
| idx_review_tasks_workspace | workspace_id | btree | Workspace 列表 |
| idx_review_tasks_status | status | btree | 待审核列表 |
| idx_review_tasks_target | target_type, target_id | btree | 幂等去重与追溯 |
| idx_review_tasks_source_domain | source_domain | btree | 跨域统计 |

### 关联关系

| 关系 | 目标表 | 说明 |
|------|--------|------|
| 多对一 | dam.workspaces | 所属 Workspace |
| 多对一 | dam.users | 发起人 |
| 多对一 | dam.users | 审核人 |

### 枚举值

| 字段 | 值 | 说明 |
|------|----|------|
| target_type | proposal | 选题 |
| | script | 脚本 |
| | finished_video | 成片 |
| source_domain | content | 来自 Content 域 |
| | dam | 来自 DAM 域 |
| status | pending_review | 待审核 |
| | approved | 已通过 |
| | rejected | 已驳回 |

### 备注/注意事项
- 新系统建议将成片审核也收敛到 ReviewTask 记录层，即使保留 `videos/{id}/review` 业务接口。
- `target_type + target_id + status in pending_review` 可作为幂等约束候选。

---

## 第二部分：API契约草稿

### 2.1 通用响应格式

```json
{
  "data": {},
  "detail": "",
  "meta": {
    "request_id": "req_xxx"
  }
}
```

列表接口：

```json
{
  "data": [],
  "total": 100,
  "page": 1,
  "page_size": 20,
  "meta": {
    "request_id": "req_xxx"
  }
}
```

错误响应：

```json
{
  "detail": "错误描述",
  "meta": {
    "request_id": "req_xxx"
  }
}
```

### 2.2 认证与权限原则

- 除 OSS 回调接口外，全部接口要求 JWT。
- OSS 回调接口不走用户认证，但必须走回调验签。
- 下面的 `permissions` 为建议权限码，最终应与 `docs/common/03-权限矩阵.md` 对齐。

---

# A. 素材上传与管理

```yaml
# ============================================
# API: 创建素材上传任务
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: POST /api/v1/dam/upload-tasks
summary: 创建素材上传任务并返回OSS直传签名
description: |
  前端在上传素材前先调用此接口。
  后端预创建 UploadTask，生成受控 storage_key，并返回 OSS/MinIO 直传所需签名信息。
  旧系统对应接口为 POST /api/files/upload-tasks/。
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        required:
          - filename
        properties:
          filename:
            type: string
            description: 原始文件名
          file_size:
            type: integer
            description: 文件大小（字节）
          content_type:
            type: string
            description: MIME类型
          title:
            type: string
            description: 素材标题，为空时默认取文件名
          note:
            type: string
            description: 备注
          folder_name:
            type: string
            description: 文件夹名
          relative_path:
            type: string
            description: 文件夹上传相对路径
          city:
            type: string
            description: 城市标签快捷值
          script_ids:
            type: array
            items:
              type: string
              format: uuid
            description: 关联脚本ID列表
          tag_option_ids:
            type: array
            items:
              type: string
              format: uuid
            description: 预选结构化标签
responses:
  201:
    description: 创建成功
    content:
      application/json:
        schema:
          type: object
          properties:
            data:
              type: object
              properties:
                task_id:
                  type: string
                  format: uuid
                status:
                  type: string
                  example: pending
                storage_key:
                  type: string
                expire_at:
                  type: string
                  format: date-time
                upload:
                  type: object
                  description: OSS直传参数（policy/signature/host等）
  400:
    description: 参数错误
permissions:
  - dam:media:upload
notes: |
  - relative_path 必须为相对路径，不能包含 ..
  - 文件夹散传时，folder_name 为空则 relative_path 也必须为空
  - 返回结构建议将旧系统散落字段包装到 data.upload 下
```

```yaml
# ============================================
# API: 查询上传任务状态
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/upload-tasks/{id}
summary: 轮询上传任务状态
description: |
  前端上传到 OSS 后轮询该接口，直到任务状态变为 ready。
  旧系统对应 GET /api/files/upload-tasks/{id}/。
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
      format: uuid
    description: 上传任务ID
responses:
  200:
    description: 成功
  404:
    description: 任务不存在
permissions:
  - dam:media:upload
notes: |
  - 只能查询自己发起的任务，除非未来为管理员增加代查能力
  - 返回字段建议至少包含 status、storage_key、media_file_id、error_message、expire_at
```

```yaml
# ============================================
# API: 主动确认上传任务
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: POST /api/v1/dam/upload-tasks/{id}/confirm
summary: 前端主动确认OSS对象并触发落库
description: |
  作为 OSS 回调的补偿路径。
  若回调未达或前端希望主动推进，可调用此接口对 storage_key 做 head_object 校验并完成落库。
  旧系统对应 POST /api/files/upload-tasks/{id}/confirm/。
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
      format: uuid
request_body:
  required: false
responses:
  200:
    description: 确认成功或幂等成功
  400:
    description: OSS对象不存在
  409:
    description: 任务状态不可流转
permissions:
  - dam:media:upload
notes: |
  - 只允许 pending -> ready
  - 已 ready 时应幂等返回成功
  - 需要 select for update / 行锁防重
```

```yaml
# ============================================
# API: OSS回调确认落库
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: POST /api/v1/dam/upload-tasks/oss-callback
summary: OSS回调验签并确认落库
description: |
  对象存储上传完成后由 OSS/MinIO 服务端回调。
  后端执行回调验签、bucket校验、对象存在性校验，并驱动 UploadTask -> MediaFile 落库。
  旧系统对应 POST /api/files/oss-callback/。
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        properties:
          object:
            type: string
            description: 对象key
          key:
            type: string
            description: 部分OSS实现使用key字段
          bucket:
            type: string
          size:
            type: integer
          etag:
            type: string
responses:
  200:
    description: 回调处理成功
  403:
    description: 回调签名校验失败
  404:
    description: 未找到对应上传任务
  409:
    description: 任务状态不可流转
permissions: []
notes: |
  - 不走JWT，但必须做签名验真
  - 应支持重复回调幂等
  - 后处理（打标签/发通知）失败不应回滚 ready 状态
```

```yaml
# ============================================
# API: 素材列表
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/media
summary: 查询素材列表
description: |
  查询当前 Workspace 下的素材列表。
  旧系统对应 GET /api/files/，已支持按类型、脚本、上传者、日期和关键词筛选。
parameters:
  - name: type
    in: query
    required: false
    schema:
      type: string
    description: 文件类型 image/video/package/document/other
  - name: script_id
    in: query
    required: false
    schema:
      type: string
      format: uuid
    description: 关联脚本ID
  - name: uploader_id
    in: query
    required: false
    schema:
      type: string
      format: uuid
    description: 上传者ID
  - name: date_from
    in: query
    required: false
    schema:
      type: string
      format: date
    description: 创建起始日期
  - name: date_to
    in: query
    required: false
    schema:
      type: string
      format: date
    description: 创建结束日期
  - name: q
    in: query
    required: false
    schema:
      type: string
    description: 按标题/标签关键词搜索
  - name: page
    in: query
    required: false
    schema:
      type: integer
  - name: page_size
    in: query
    required: false
    schema:
      type: integer
responses:
  200:
    description: 成功
permissions:
  - dam:media:view
notes: |
  - 新系统建议统一分页返回，不直接返回裸数组
  - 旧系统关键词同时匹配 title 与 tag_options.value
```

```yaml
# ============================================
# API: 素材详情
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/media/{id}
summary: 查询素材详情
description: 返回素材元数据、预览地址、标签、关联脚本等信息。
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
      format: uuid
responses:
  200:
    description: 成功
  404:
    description: 素材不存在
permissions:
  - dam:media:view
```

```yaml
# ============================================
# API: 素材下载
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/media/{id}/download
summary: 获取素材下载地址
description: |
  为私有 OSS 资源生成临时下载地址。
  延续旧系统做法，返回 JSON 中的 url，而不是服务端302跳转。
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
      format: uuid
responses:
  200:
    description: 成功
    content:
      application/json:
        schema:
          type: object
          properties:
            data:
              type: object
              properties:
                url:
                  type: string
  404:
    description: 文件不存在
permissions:
  - dam:media:download
notes: |
  - 旧系统返回 {"url": "..."}，目的是避免前端 axios/blob 处理 302/CORS 问题
  - 本接口适合给 Content 域复用
```

```yaml
# ============================================
# API: 更新素材标题
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: PATCH /api/v1/dam/media/{id}
summary: 更新素材标题
description: 上传者本人或 DAM Admin 可修改素材标题。
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        required:
          - title
        properties:
          title:
            type: string
responses:
  200:
    description: 更新成功
  403:
    description: 无权修改
permissions:
  - dam:media:update_own
  - dam:media:update_any
```

```yaml
# ============================================
# API: 删除素材
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: DELETE /api/v1/dam/media/{id}
summary: 删除素材
description: |
  删除素材记录及对应对象存储文件。
  上传者可删除自己的素材，DAM Admin 可删除任意素材。
responses:
  204:
    description: 删除成功
  403:
    description: 无权删除
permissions:
  - dam:media:delete_own
  - dam:media:delete_any
notes: |
  - 删除需在事务中执行数据库删除，并尽量保证对象文件同步清理
```

```yaml
# ============================================
# API: 更新素材标签
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: PATCH /api/v1/dam/media/{id}/tags
summary: 更新素材结构化标签与城市标签
description: 上传者本人或 DAM Admin 可修改素材标签。
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        properties:
          tag_option_ids:
            type: array
            items:
              type: string
              format: uuid
          city:
            type: string
responses:
  200:
    description: 更新成功
permissions:
  - dam:media:update_own
  - dam:media:update_any
notes: |
  - 旧系统对“地域维度”单独处理，建议新系统保留此业务规则
```

```yaml
# ============================================
# API: 关联素材到脚本
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: PATCH /api/v1/dam/media/{id}/scripts
summary: 更新素材关联脚本
description: |
  用于拍剪/运营在素材侧维护脚本关联关系。
  旧系统对应 PATCH /api/files/{id}/scripts/。
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        properties:
          script_ids:
            type: array
            items:
              type: string
              format: uuid
responses:
  200:
    description: 更新成功
permissions:
  - dam:script:link_media
notes: |
  - 旧系统会触发标签继承和通知
  - 新系统中 script_id 应来自 Content 域已发布脚本
```

---

# B. 文件夹下载

```yaml
# ============================================
# API: 生成文件夹下载链接/任务
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/media/folders/download-link
summary: 生成文件夹下载链接或异步打包任务
description: |
  根据文件夹总大小决定同步下载还是异步打包。
  小文件夹返回临时下载链接；大文件夹返回异步任务。
  旧系统对应 GET /api/files/folders/download-link/。
parameters:
  - name: folder_name
    in: query
    required: true
    schema:
      type: string
responses:
  200:
    description: 返回同步下载链接
  202:
    description: 返回异步打包任务
  409:
    description: 临时磁盘空间不足
permissions:
  - dam:media:download
notes: |
  - 这是旧系统里较成熟的“同步/异步双模下载”能力，建议完整保留
```

```yaml
# ============================================
# API: 查询文件夹下载任务
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/media/folders/download-tasks/{id}
summary: 查询文件夹打包任务状态
description: 查询异步文件夹打包任务状态及下载地址。
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
      format: uuid
responses:
  200:
    description: 成功
  403:
    description: 无权访问该任务
  404:
    description: 任务不存在
permissions:
  - dam:media:download
```

```yaml
# ============================================
# API: 执行文件夹下载
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/media/folders/download
summary: 下载文件夹ZIP流
description: |
  用于实际返回 ZIP 流。
  可通过登录态或签名 token 访问。
responses:
  200:
    description: ZIP流响应
  400:
    description: 下载链接无效或过期
  401:
    description: 未登录或无效链接
permissions:
  - dam:media:download
notes: |
  - 这是少数可以不返回 JSON 的接口，允许直接返回流式响应
```

---

# C. 成片管理

```yaml
# ============================================
# API: 创建成片上传任务
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: POST /api/v1/dam/videos/upload-tasks
summary: 创建成片上传任务
description: |
  新系统建议不要继续沿用旧系统的 presign/confirm 两步裸接口，
  而是对齐素材上传模型，统一使用 UploadTask 风格。
  若短期兼容旧实现，可在服务内部映射到旧 presign/confirm 流程。
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        required:
          - filename
          - title
        properties:
          filename:
            type: string
          title:
            type: string
          description:
            type: string
          script_id:
            type: string
            format: uuid
responses:
  201:
    description: 成功
permissions:
  - dam:video:upload
notes: |
  - 若你希望迁移成本最低，也可保留旧接口 POST /videos/presign + POST /videos/confirm 作为过渡层
```

```yaml
# ============================================
# API: 成片列表
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/videos
summary: 查询成片列表
description: |
  查询当前 Workspace 下的成片。
  管理员/运营可见全部；其他低权限角色只可见已通过审核或自己上传的成片。
parameters:
  - name: review_status
    in: query
    required: false
    schema:
      type: string
responses:
  200:
    description: 成功
permissions:
  - dam:video:view
```

```yaml
# ============================================
# API: 成片详情
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/videos/{id}
summary: 查询成片详情
description: 返回成片元数据、关联脚本、审核状态与下载地址信息。
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
      format: uuid
responses:
  200:
    description: 成功
  404:
    description: 视频不存在
permissions:
  - dam:video:view
```

```yaml
# ============================================
# API: 更新成片
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: PATCH /api/v1/dam/videos/{id}
summary: 更新成片信息
description: |
  上传者本人可修改自己未通过审核的成片；已通过审核的成片不可再修改。
request_body:
  required: true
responses:
  200:
    description: 更新成功
  403:
    description: 无权修改或状态不允许
permissions:
  - dam:video:update_own
  - dam:video:update_any
```

```yaml
# ============================================
# API: 审核成片
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: POST /api/v1/dam/videos/{id}/review
summary: 审核成片
description: |
  DAM Operator 或 DAM Admin 审核成片。
  旧系统真实动作参数为 action=approve|reject。
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
      format: uuid
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        required:
          - action
        properties:
          action:
            type: string
            enum: [approve, reject]
          reject_reason:
            type: string
          review_comment:
            type: string
responses:
  200:
    description: 审核成功
  400:
    description: action 非法
  404:
    description: 视频不存在
permissions:
  - dam:video:review
notes: |
  - reject 时建议要求 reject_reason 非空
  - 审核动作建议同步写入 review_tasks 作为统一审计记录
```

```yaml
# ============================================
# API: 下载成片
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/videos/{id}/download
summary: 获取成片下载地址
description: 为私有 OSS 成片生成临时下载地址。
responses:
  200:
    description: 成功
permissions:
  - dam:video:download
```

---

# D. 审核任务与跨域审核流

```yaml
# ============================================
# API: 创建审核任务
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: POST /api/v1/dam/review-tasks
summary: 为来自Content的对象创建审核任务
description: |
  Content 域在发布 proposal 或 script 后调用此接口，
  DAM 创建一条待审核任务并进入待审核列表。
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        required:
          - target_type
          - target_id
        properties:
          target_type:
            type: string
            enum: [proposal, script]
          target_id:
            type: string
            format: uuid
          title:
            type: string
            description: 展示标题，便于DAM列表阅读
          summary:
            type: string
            description: 摘要信息
responses:
  201:
    description: 创建成功
  409:
    description: 已存在待审核任务
permissions:
  - dam:review:create
notes: |
  - 此接口的调用方通常是 Content 域服务，而不是前端直接调用
  - 可考虑要求内部服务鉴权或共享层调用
```

```yaml
# ============================================
# API: 待审核列表
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: GET /api/v1/dam/review-tasks
summary: 查询待审核任务列表
description: 返回 proposal / script / finished_video 等统一审核任务列表。
parameters:
  - name: status
    in: query
    required: false
    schema:
      type: string
  - name: target_type
    in: query
    required: false
    schema:
      type: string
responses:
  200:
    description: 成功
permissions:
  - dam:review:view
```

```yaml
# ============================================
# API: 执行审核任务
# 域: dam
# 最后更新: 2026-05-26
# 维护者: DAM开发者
# ============================================
endpoint: POST /api/v1/dam/review-tasks/{id}/review
summary: 执行统一审核任务
description: |
  DAM Admin 对 proposal/script 等跨域对象执行通过/驳回。
  审核结果需回写或通知 Content 域。
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        required:
          - action
        properties:
          action:
            type: string
            enum: [approve, reject]
          reject_reason:
            type: string
          review_comment:
            type: string
responses:
  200:
    description: 审核成功
  404:
    description: 审核任务不存在
permissions:
  - dam:review:execute
notes: |
  - 审核通过/驳回后需通过共享层更新 Content 对象状态
  - 这里是新架构下替代旧 /api/proposals/{id}/review 和 /api/scripts/{id}/review 的核心接口
```

---

## 第三部分：跨域接口清单

## 跨域接口清单

### DAM→Content 提供的接口
| # | 接口名 | 方法 | 路径 | 提供方 | 消费方 | 优先级 |
|---|--------|------|------|--------|--------|--------|
| 1 | 素材搜索 | GET | /api/v1/dam/media | DAM | Content | P0 |
| 2 | 素材详情 | GET | /api/v1/dam/media/{id} | DAM | Content | P0 |
| 3 | 素材下载地址 | GET | /api/v1/dam/media/{id}/download | DAM | Content | P0 |
| 4 | 文件夹下载链接 | GET | /api/v1/dam/media/folders/download-link | DAM | Content | P1 |
| 5 | 成片列表 | GET | /api/v1/dam/videos | DAM | Content | P1 |

### Content→DAM 提供的接口
| # | 接口名 | 方法 | 路径 | 提供方 | 消费方 | 优先级 |
|---|--------|------|------|--------|--------|--------|
| 1 | DAM 审核完成回调 | POST | /api/v1/publish/callback | Content | DAM | P0 |
| 2 | 发布任务详情只读 | GET | /api/v1/publish/jobs/{id} | Content | DAM | P1 |
| 3 | 创作内容详情只读 | GET | /api/v1/creations/{id} | Content | DAM | P1 |

### Phase G+ Content→DAM 调用边界

Content 当前通过 `POST /api/v1/publish/jobs/{job_id}/dam-review` 封装对 DAM `POST /api/v1/dam/review-tasks` 的调用。DAM 成功返回的 `review_task_id` 被 Content 写入 `remote_refs.dam_review`；DAM 审核后调用 Content `POST /api/v1/publish/callback`，Content 只按 `review_task_id` 幂等更新审核引用。

固定约束：

- DAM 继续拥有审核列表、审核权限、审核执行和 ReviewTask 生命周期。
- Content 不实现 DAM 后端，不直写 DAM 表。
- DAM 回调不自动确认 Content 发布任务，不自动触发平台草稿/直发。
- 本阶段 Content 当前运行路径仍为 `/api/v1/*`，不使用收敛目标路径作为当前联调路径。

---

## 第四部分：遗留接口映射关系

| 旧项目接口 | 新草稿接口 | 处理建议 |
|-----------|-----------|---------|
| `POST /api/files/upload-tasks/` | `POST /api/v1/dam/upload-tasks` | 基本继承 |
| `GET /api/files/upload-tasks/{id}/` | `GET /api/v1/dam/upload-tasks/{id}` | 基本继承 |
| `POST /api/files/upload-tasks/{id}/confirm/` | `POST /api/v1/dam/upload-tasks/{id}/confirm` | 基本继承 |
| `POST /api/files/oss-callback/` | `POST /api/v1/dam/upload-tasks/oss-callback` | 基本继承 |
| `GET /api/files/` | `GET /api/v1/dam/media` | 响应格式统一 |
| `GET /api/files/{id}/download/` | `GET /api/v1/dam/media/{id}/download` | 保持返回 JSON url |
| `GET /api/files/folders/download-link/` | `GET /api/v1/dam/media/folders/download-link` | 基本继承 |
| `POST /api/finished-videos/presign/` | `POST /api/v1/dam/videos/upload-tasks` | 建议收敛为统一上传任务 |
| `POST /api/finished-videos/confirm/` | `POST /api/v1/dam/videos/upload-tasks/{id}/confirm` | 建议收敛 |
| `POST /api/finished-videos/{id}/review/` | `POST /api/v1/dam/videos/{id}/review` | 基本继承 |
| `POST /api/proposals/{id}/review/` | `POST /api/v1/dam/review-tasks/{id}/review` | 不直接继承，重构为统一审核任务 |
| `POST /api/scripts/{id}/review/` | `POST /api/v1/dam/review-tasks/{id}/review` | 不直接继承，重构为统一审核任务 |

---

## 第五部分：待确认问题

以下问题需要你和 Content 负责人/架构一起拍板后，草稿才能升成正式契约：

1. **成片上传是否完全统一到 UploadTask 模型？**
   - 我建议：是。
   - 原因：避免素材和成片两套上传心智模型并存。

2. **ReviewTask 是否覆盖成片审核？**
   - 我建议：是，接口保留 `videos/{id}/review`，但底层落统一审核记录。

3. **标签体系是否仍复用共享 `tag_options`？**
   - 我建议：维度/选项走共享层，素材-标签关联留在 DAM 域。

4. **Content 发布 proposal/script 时，是直接调 DAM 接口，还是通过 shared core service？**
   - 我建议：单体阶段可通过 shared core service 或 HTTP gateway，但文档层固定为 Content 封装 `dam-review`、DAM 暴露 `review-tasks`、DAM 回调 Content `publish/callback` 的接口边界。

5. **素材列表是否要立即支持分页、排序、更多筛选项？**
   - 我建议：第一版只保留旧系统已验证筛选项 + 标准分页。

---

## 第六部分：建议的下一步

1. 先按本文档把 **DAM API 契约** 过一遍，确认哪些你认可，哪些要改。
2. 再补一版 **DAM 数据模型正式稿**，把字段类型、约束、索引彻底定死。
3. 然后和 Content 一起对齐 **跨域审核流 + 已发布脚本只读接口**。
4. 最后再开始落 `apps/api/dam/routers + services + models`。

