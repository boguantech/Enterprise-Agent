# DAM 技术设计文档（SDD）

> 版本: v0.2 | 状态: 草稿 | 日期: 2026-05-26
>
> 本文档聚焦统一内容中台中 DAM 域的技术设计，基于 `docs/DAM/04-DDD领域模型.md`、`docs/DAM/07-数据模型与API契约-草稿.md` 与通用 SDD 框架整理。
> 共享用户、认证与 Workspace 约束以 `docs/common/*` 为准。

---

## 1. 系统架构总览

### 1.1 架构定位

DAM 域采用**双独立服务**架构（2026-05-26 确认）：

- 部署形态上，DAM 是一个独立的 FastAPI 进程，监听端口 **8002**，拥有独立的 PostgreSQL 实例
- Content 域是另一个独立的 FastAPI 进程，监听端口 **8001**，拥有独立的 PostgreSQL 实例
- 两个服务通过内部 HTTP API 互相调用，不共享数据库连接
- 代码组织上，DAM 拥有独立的 routers / services / models / schemas / dependencies
- 数据组织上，DAM 使用 `dam` schema，其中 `dam.users`、`dam.workspaces`、`dam.workspace_members` 是全局共享表（见下方说明）

> **共享表说明**：`dam.users`、`dam.workspaces`、`dam.workspace_members` 物理上位于 DAM 的 PostgreSQL 实例，但属于全局共享数据，不是 DAM 域私有。DAM 负责用户注册/登录/JWT 签发；Content 通过 HTTP 调用 DAM 的认证接口验证 token，不直连 DAM 数据库。

### 1.2 DAM 在整体系统中的位置

```text
Browser / Next.js
        │
        ▼
  /api/v1/dam/*
        │
        ▼
 FastAPI DAM Routers
        │
        ▼
 DAM Application Services
        │
        ├── Core Shared Capabilities
        │   ├── Auth / Current User
        │   ├── Workspace Scope
        │   ├── Permission Check
        │   └── DB Session / Config / Logging
        │
        ├── DAM Domain Models
        │   ├── MediaFile
        │   ├── UploadTask
        │   ├── MediaTag
        │   ├── FinishedVideo
        │   └── ReviewTask
        │
        ├── Infrastructure Adapters
        │   ├── OSS / MinIO Adapter
        │   ├── AI Vision Adapter
        │   ├── Download Packaging Worker
        │   └── Notification Adapter
        │
        ▼
 PostgreSQL(dam/core/content) + OSS/MinIO
```

### 1.3 DAM 的核心职责拆分

DAM 技术实现围绕以下 5 条主链路组织：

1. **素材上传链路**：创建上传任务、获取签名、OSS 直传、回调/确认落库
2. **素材管理链路**：素材查询、详情、下载、标签维护、脚本关联
3. **成片管理链路**：成片上传、列表、详情、审核、下载
4. **审核工作台链路**：承接来自 Content 的 proposal/script 审核请求并输出结论
5. **异步增强链路**：AI 打标、通知发送、文件夹打包下载、过期任务清理

---

## 2. 技术栈与域内约束

### 2.1 DAM 域采用的技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| Web API | FastAPI | 提供 RESTful 接口 |
| 语言 | Python 3.11+ | 与主应用保持一致 |
| ORM | SQLAlchemy（异步） | 映射 `dam` schema 模型 |
| 数据迁移 | Alembic | 管理 DAM 相关表结构 |
| 数据库 | PostgreSQL | 使用独立 `dam` schema |
| 对象存储端口 | S3-compatible adapter | 本地 MinIO、生产阿里云仅通过配置替换，不进入业务模型 |
| 任务状态/协作 | PostgreSQL | 复用现有任务表与事务，支持追溯、并发领取和重启恢复 |
| AI 能力 | Content `asset_tagging/vision_llm` provider capability（路线待决） | DAM worker 负责任务与 MediaTag 事实；provider/model/key 由唯一治理链路负责，禁止固定 DashScope/qwen-vl-plus |
| 前端 | Next.js + TypeScript | 消费 `/api/v1/dam/*` 接口 |

### 2.2 DAM 域的实现约束

- 所有查询和写入必须带 `workspace_id` 作用域
- DAM 不直查或直写 Content 主业务表状态，只通过共享服务或明确接口边界交互
- Phase G+ 中 Content 已预留 `POST /api/v1/publish/jobs/{job_id}/dam-review` 与 `POST /api/v1/publish/callback`：DAM 只需提供 `review-tasks` 创建与审核后回调能力；Content 只记录 `remote_refs.dam_review`，不会替代 DAM 的审核列表、权限和审核执行。
- 上传文件必须先经过 UploadTask，不能绕过数据库直接写业务记录
- 对象存储访问统一经 provider-neutral 适配层封装，领域/路由/前端不得直接调用厂商 SDK、拼接 provider URL 或依赖厂商回调/处理参数
- 所有可重试链路必须按幂等方式设计，尤其是回调、确认和审核动作

---

## 3. 代码组织设计

### 3.1 后端目录建议

```text
apps/api/dam/
├── routers/
│   ├── media.py                # 素材查询、详情、下载、编辑
│   ├── upload_tasks.py         # 上传任务创建、查询、确认、OSS回调
│   ├── videos.py               # 成片上传、列表、详情、审核、下载
│   ├── review_tasks.py         # 统一审核任务
│   └── folders.py              # 文件夹下载相关接口
├── services/
│   ├── media_service.py
│   ├── upload_task_service.py
│   ├── video_service.py
│   ├── review_task_service.py
│   ├── tagging_service.py
│   └── download_service.py
├── models/
│   ├── media_file.py
│   ├── upload_task.py
│   ├── media_tag.py
│   ├── finished_video.py
│   └── review_task.py
├── schemas/
│   ├── media.py
│   ├── upload_task.py
│   ├── video.py
│   └── review_task.py
├── repositories/
│   ├── media_repository.py
│   ├── upload_task_repository.py
│   ├── video_repository.py
│   └── review_task_repository.py
├── dependencies/
│   ├── permissions.py
│   └── workspace.py
└── integrations/
    ├── oss_client.py
    ├── ai_vision_client.py
    ├── notification_client.py
    └── content_gateway.py
```

### 3.2 分层职责

| 层 | 职责 |
|----|------|
| routers | HTTP 参数解析、响应封装、依赖注入 |
| services | 编排业务用例、事务控制、权限后的业务判断 |
| repositories | 聚焦查询与持久化细节，避免 service 拼 SQL |
| models | 领域实体的 ORM 映射 |
| schemas | 请求/响应数据结构 |
| integrations | OSS、AI、通知、跨域能力适配 |
| dependencies | 当前用户、角色、Workspace、权限注入 |

### 3.3 路由规划

| 模块 | 路径前缀 | 说明 |
|------|----------|------|
| 上传任务 | `/api/v1/dam/upload-tasks` | 素材上传任务 |
| 素材 | `/api/v1/dam/media` | 素材列表、详情、编辑、下载 |
| 文件夹下载 | `/api/v1/dam/media/folders` | 文件夹打包与下载 |
| 成片 | `/api/v1/dam/videos` | 成片上传、列表、审核、下载 |
| 审核任务 | `/api/v1/dam/review-tasks` | 跨域统一审核任务 |

---

## 4. 核心组件设计

### 4.1 UploadTaskService

**职责**

- 创建上传任务
- 分配 `storage_key`
- 生成 OSS/MinIO 直传策略
- 处理前端主动确认
- 处理 OSS 回调
- 驱动 `UploadTask -> MediaFile` 落库

**关键方法建议**

- `create_upload_task(...)`
- `get_upload_task(...)`
- `confirm_upload_task(task_id, user)`
- `handle_oss_callback(payload, headers)`
- `finalize_upload_task(task)`

**实现要点**

- `pending -> ready` 只允许发生一次
- 回调与主动确认共用同一落库核心逻辑
- 通过数据库事务和行锁保证幂等
- 后续打标、通知在事务提交后异步执行

### 4.2 MediaService

**职责**

- 素材分页查询与筛选
- 素材详情聚合
- 标签更新
- 脚本关联维护
- 下载地址生成
- 素材删除

**实现要点**

- 列表查询按 `workspace_id` 强过滤
- 关键词搜索至少覆盖 `title` 与标签文本
- 编辑/删除要校验 owner 或管理员权限
- 删除时同时清理对象存储文件

### 4.3 VideoService

**职责**

- 成片上传任务创建
- 成片列表与详情查询
- 成片信息更新
- 成片审核
- 成片下载地址生成

**实现要点**

- 建议复用 UploadTask 机制，而不是保留完全独立上传范式
- 上传者只能编辑自己且未审核通过的成片
- 审核通过后冻结修改能力
- 审核动作同步写 `FinishedVideo` 状态，并记录 `ReviewTask` 或统一审计记录

### 4.4 ReviewTaskService

**职责**

- 接收 Content 域发布的审核请求
- 创建待审核任务
- 返回待审核列表
- 执行通过/驳回
- 将审核结果回传给 Content

**实现要点**

- 同一 `target_type + target_id` 同时只能存在一个活跃待审核任务
- DAM 只维护审核记录和审核结论，不负责改变 Content 主对象生命周期
- 审核完成后通过 `content_gateway` 回写结果或发起域内服务调用

### 4.5 TaggingService

**职责**

- 消费素材入库事件
- 调用 AI 视觉服务识别标签
- 合并人工标签、继承标签、AI 标签
- 保存 `MediaTag`

**实现要点**

- AI 打标失败不影响素材主流程成功
- 标签来源需记录 `source`
- 对“城市/地域”标签保留单独处理入口

### 4.6 DownloadService

**职责**

- 生成单文件下载地址
- 判断文件夹同步/异步下载模式
- 执行异步打包
- 管理短时下载令牌或临时压缩包

**实现要点**

- 小文件夹同步返回链接，大文件夹走异步任务
- 下载链接必须短期有效
- 异步打包状态持久化到现有 `folder_download_tasks` 表，以支持追溯、并发领取和重启恢复；不引入 Redis 状态副本

---

## 5. 核心业务流程设计

### 5.1 素材上传流程

```text
前端创建上传任务
  → DAM 创建 UploadTask(status=pending)
  → 返回 storage_key + OSS 签名
  → 前端直传 OSS/MinIO
  → OSS 回调 或 前端主动 confirm
  → DAM 校验对象存在性与元数据
  → 事务内创建 MediaFile + 更新 UploadTask(status=ready)
  → 提交事务
  → 异步触发 AI 打标 / 通知 / 后续处理
```

### 5.2 素材下载流程

```text
用户请求下载素材
  → 权限校验（workspace + role）
  → 查询 MediaFile
  → 通过 OSS 适配器生成临时签名 URL
  → 返回 JSON: { data: { url } }
```

### 5.3 文件夹下载流程

```text
用户请求文件夹下载
  → 统计文件夹总文件数与总大小
  → 若低于阈值：生成同步下载链接
  → 若高于阈值：创建异步打包任务
  → 前端轮询任务状态
  → 打包完成后返回 ZIP 下载地址
```

### 5.4 成片审核流程

```text
上传者提交成片
  → 成片进入 pending_review
  → DAM Operator / DAM Admin 审核
  → approve: 状态改为 approved
  → reject: 状态改为 rejected 并记录 reject_reason
  → 通知上传者和相关角色
```

### 5.5 Content 跨域审核流程

```text
Content 发布 proposal/script
  → 调用 DAM ReviewTask 创建入口
  → DAM 创建 pending_review 任务
  → DAM 审核人处理任务
  → DAM 记录审核结论
  → 通过共享服务/网关回传 Content `POST /api/v1/publish/callback`
  → Content 幂等更新 `remote_refs.dam_review`
  → Content 不自动确认 publishing_job，也不自动触发平台草稿/直发 executor
```

---

## 6. 数据与事务设计

### 6.1 核心表

DAM 第一阶段核心表与 DDD 保持一致：

- `dam.media_files`
- `dam.upload_tasks`
- `dam.media_tags`
- `dam.finished_videos`
- `dam.review_tasks`

如需支持文件夹异步打包，可新增：

- `dam.folder_download_tasks`（建议）

### 6.2 事务边界

| 场景 | 事务要求 |
|------|----------|
| UploadTask 完成落库 | `upload_tasks` 与 `media_files` 同事务 |
| 素材删除 | 数据记录删除与对象删除尽量保持一致，必要时补偿 |
| 成片审核 | `finished_videos` 状态更新与审核记录同事务 |
| 统一审核任务执行 | `review_tasks` 状态更新本地事务完成，回写 Content 走事务后动作 |

### 6.3 幂等与并发控制

- 上传确认与 OSS 回调必须支持重复请求幂等
- `review_tasks` 需限制重复待审核任务
- 删除素材/成片时需防止重复删除同一对象
- 异步任务回写状态时应带版本判断或状态前置校验

---

## 7. 接口设计约束

### 7.1 响应格式

DAM 域接口统一采用以下风格：

**单对象响应**

```json
{
  "data": {},
  "meta": {
    "request_id": "req_xxx"
  }
}
```

**列表响应**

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

**错误响应**

```json
{
  "detail": "错误描述",
  "meta": {
    "request_id": "req_xxx"
  }
}
```

### 7.2 权限接入方式

建议在 router 层通过依赖注入完成：

- 当前用户认证
- 当前 Workspace 解析
- 角色/权限码校验

示意：

```text
request
  → get_current_user
  → get_current_workspace
  → require_permission("dam:media:view")
  → service 执行业务
```

### 7.3 跨域访问约束

- DAM 供 Content 使用的能力优先暴露为域边界清晰的 API / gateway
- 单体内部可通过 service/gateway 调用减少 HTTP 成本，但语义上仍按跨域接口设计
- DAM 不应通过 ORM 直接拼装 Content 聚合细节

---

## 8. 安全设计

### 8.1 认证与授权

- 除 OSS 回调接口外，全部 DAM 接口要求登录
- 用户身份从共享认证上下文注入
- 业务授权由 `workspace membership + dam_role + permission code` 共同决定
- `is_super_admin=true` 可越过普通 Workspace 角色限制

### 8.2 OSS 安全控制

- 不向前端暴露永久 OSS 凭证
- 所有上传必须通过后端签发短时策略
- 回调接口必须进行签名校验、bucket 校验和对象存在性校验
- 下载地址必须是短期签名地址，避免长期裸链泄露

### 8.3 输入与数据安全

- `relative_path` 禁止绝对路径和 `..`
- 文件名、标题、备注等文本字段需做长度限制
- 标签、脚本关联等数组字段需验证 UUID 合法性
- 审核驳回理由等用户输入进入日志前应避免原样拼接造成污染

### 8.4 审计要求

以下操作建议记录审计日志：

- 创建上传任务
- 上传确认成功/失败
- 删除素材
- 更新素材标签/脚本关联
- 成片审核
- proposal/script 审核执行

---

## 9. 可观测性设计

### 9.1 日志

关键日志点：

- upload task 创建
- OSS 回调验签结果
- 上传确认与落库结果
- 文件夹打包任务创建/完成/失败
- AI 打标请求与失败原因
- 审核任务创建与审核决定

建议日志字段：

- `request_id`
- `workspace_id`
- `user_id`
- `task_id` / `media_file_id` / `video_id` / `review_task_id`
- `storage_key`
- `event_name`

### 9.2 指标

建议优先关注以下指标：

| 指标 | 含义 |
|------|------|
| dam_upload_task_created_total | 上传任务创建次数 |
| dam_upload_task_ready_total | 上传成功次数 |
| dam_upload_task_failed_total | 上传失败次数 |
| dam_oss_callback_verify_failed_total | OSS回调验签失败次数 |
| dam_media_download_total | 素材下载次数 |
| dam_video_review_total | 成片审核次数 |
| dam_review_task_pending_total | 当前待审核任务数 |
| dam_ai_tagging_failed_total | AI打标失败次数 |

### 9.3 告警建议

- OSS 回调验签失败率异常升高
- 上传任务长时间停留在 `pending`
- 文件夹打包失败率连续升高
- AI 打标调用失败率超阈值
- 待审核任务积压超阈值

---

## 10. 部署与运行要求

### 10.1 开发环境依赖

DAM 开发至少依赖以下服务：

- PostgreSQL
- MinIO
- FastAPI API 服务
- Next.js Web 服务

### 10.2 配置项建议

| 配置项 | 说明 |
|--------|------|
| `DATABASE_URL` | PostgreSQL 连接串 |
| `OSS_ENDPOINT` | OSS / MinIO 地址 |
| `OSS_BUCKET` | DAM 文件存储桶 |
| `OSS_ACCESS_KEY` | OSS 访问 key |
| `OSS_SECRET_KEY` | OSS 密钥 |
| `OSS_CALLBACK_URL` | 上传回调地址 |
| `MEDIA_UPLOAD_EXPIRE_SECONDS` | 上传签名有效期 |
| `MEDIA_DOWNLOAD_EXPIRE_SECONDS` | 下载链接有效期 |
| 视觉 provider 配置 | 由 `implement-dam-side-content-integration` 13.11 决策；优先复用 Content provider/scene/authorization，密钥不得进入 DAM 或浏览器 |
| `ZIP_TEMP_DIR` | 文件夹打包临时目录 |

### 10.3 运行约束

- API 实例必须能访问对象存储
- 文件夹异步打包实例必须具备可控的临时磁盘空间
- OSS 回调地址在各环境中必须可被对象存储服务访问

---

## 11. 当前待确认决策

1. **成片上传是否完全复用 UploadTask？**
   - 建议：是，统一上传心智模型。

2. **成片审核是否统一沉淀到 ReviewTask？**
   - 建议：是，业务接口可保留 `videos/{id}/review`，底层统一审计。

3. **文件夹异步打包状态落在哪里？**
   - 已确定：复用 `folder_download_tasks` 表；数据库事务、并发领取和恢复语义已经覆盖需求，不建立 Redis 状态副本。

4. **Content 与 DAM 的审核回写走 service 还是 HTTP？**
   - 建议：单体阶段可走 service/gateway，但接口边界固定为 DAM `review-tasks` + Content `POST /api/v1/publish/callback`。Phase G+ 中 Content 侧已实现接口引用与回调记录，DAM 后端实现仍由 DAM 域负责。

5. **AI 打标是同步轻量执行还是异步任务化？**
   - 建议：异步任务化，不阻塞素材上传主流程。

---

## 12. 建议的实现顺序

1. 先落 DAM ORM 模型与 Alembic 迁移
2. 再实现 UploadTask + MediaFile 主链路
3. 然后补素材列表、详情、下载、标签与脚本关联
4. 再实现 FinishedVideo 与 ReviewTask 审核链路
5. 最后补 AI 打标、文件夹下载、通知等异步增强能力
