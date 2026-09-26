## DAM 侧实现使用说明

本文用于让 DAM 团队在不读取 Content 内部 ORM 和页面代码的情况下，独立完成 DAM 侧实现，并在 Content 完成对应接口后直接进行合同测试和真实联调。

若本文与历史 DAM README、旧 callback 草稿或现有 DTO 冲突：

1. 正式接线以本文和关联 OpenSpec 为准。
2. 当前代码只作为可复用实现，不作为最终跨域合同。
3. 双方不得根据猜测增加别名字段或静默兼容未知状态。
4. 合同变更必须提升 `contract_version` 或通过兼容字段扩展，并同步双方 OpenAPI 和合同测试。

本合同只覆盖三条链路：

1. DAM `MediaFile` 被 Content 作为现有 `Asset` 软引用。
2. Content 图文/脚本不可变快照进入 DAM `ReviewTask`，审核结果回传 Content。
3. DAM approved `FinishedVideo` 被 Content 选中后创建新的单主成片视频 `PublishingJob`。

外部平台自动发送和自动指标抓取不在本合同范围内。

## 2. 不可违反的域边界

| 业务对象                          | 主权域  | 对接规则                                                     |
| --------------------------------- | ------- | ------------------------------------------------------------ |
| 素材二进制、OSS key、DAM 原始标签 | DAM     | Content 不复制文件，不保存长期预签名 URL                     |
| Content 素材引用、Content 标签    | Content | 复用现有 `Asset`；首次导入 DAM 标签后独立编辑                |
| 创作内容与提交快照                | Content | `Creation` 可继续编辑；`PublishingJob.payload_snapshot` 不可变 |
| 审核记录与审核结论                | DAM     | 复用 `ReviewTask`，不得建立第二套审批账本                    |
| 发布和发送任务                    | Content | 复用 `PublishingJob`、`TaskRun`，DAM 不保存平台发送账本      |
| 成片二进制与成片审核              | DAM     | 复用 `FinishedVideo`                                         |
| 跨域可靠投递                      | 双方    | Content 复用 `TaskRun`；DAM outbox 只承担传输，不是业务账本  |

DAM 侧禁止：

- 复制 Content `Creation`、`PublishingJob` ORM 表。
- 以 Content 当前可变内容覆盖已送审快照。
- 将 Content callback 失败解释为审核失败或回滚 DAM 已完成审核。
- 将短期预签名 URL作为 `MediaFile`/`FinishedVideo` 的长期合同字段。
- 新建与现有 `ReviewTask`、`MediaFile`、`FinishedVideo` 重复的业务主表。

## 3. 通用协议

### 3.1 基础格式

| 项目             | 约定                                                   |
| ---------------- | ------------------------------------------------------ |
| 协议             | HTTPS；开发环境可使用受控 HTTP                         |
| Content API 前缀 | `/api/v1/*`                                            |
| DAM API 前缀     | `/api/v1/dam/{workspace_id}/*`                         |
| Content-Type     | `application/json; charset=utf-8`                      |
| UUID             | 小写或大写输入均可，输出使用标准带连字符小写字符串     |
| 时间             | UTC RFC3339，例如 `2026-07-28T08:30:00Z`               |
| 金额/计数        | 本合同不传浮点业务金额；文件大小使用整数 byte          |
| JSON 未提供字段  | 表示“不修改/未知”                                      |
| JSON `null`      | 仅用于合同明确允许清空的可空字段                       |
| 分页             | `page >= 1`，`1 <= page_size <= 100`                   |
| 排序             | 同页按 `updated_at DESC, id DESC` 稳定排序             |
| 合同版本         | 请求与事件必须携带 `contract_version="dam-content.v1"` |

跨域 payload 和 path 中的 `workspace_id`、`actor.actor_id` 使用 DAM IAM 的权威 UUID。Content 可以继续保留现有本地 User/Workspace 主键，但必须维护唯一、可审计的 DAM identity binding；不得按邮箱、名称或请求时临时猜测映射。Content 内部业务表仍使用本地主键，只有跨域服务投影和签名 payload 使用 DAM 权威 ID。

### 3.2 成功响应

单对象：

```json
{
  "data": {},
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

列表：

```json
{
  "data": [],
  "total": 0,
  "page": 1,
  "page_size": 20,
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

### 3.3 错误响应

```json
{
  "error": {
    "code": "IDEMPOTENCY_PAYLOAD_CONFLICT",
    "message": "Idempotency key was already used with another payload",
    "retryable": false
  },
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

错误响应不得包含：

- traceback、SQL、内部文件路径。
- HMAC secret、签名原文、JWT、Cookie。
- OSS 私有 key、长期 URL、CLI/debug 原文。
- 其他 Workspace 是否存在目标对象的信息。

### 3.4 HTTP 状态和重试

| HTTP              | 语义                             | 调用方自动重试         |
| ----------------- | -------------------------------- | ---------------------- |
| `200`             | 查询/幂等重放成功                | 否                     |
| `201`             | 首次创建成功                     | 否                     |
| `400`             | 请求业务格式错误                 | 否                     |
| `401`             | 服务身份或签名无效               | 否，先修复配置         |
| `403`             | Workspace/Actor 无权限           | 否                     |
| `404`             | 当前 Workspace 内不可见或不存在  | 否                     |
| `409`             | 幂等冲突、非法状态迁移、版本冲突 | 否，进入对账或人工处理 |
| `422`             | 字段校验失败/未知枚举            | 否                     |
| `429`             | 限流                             | 是，遵守 `Retry-After` |
| `500/502/503/504` | 临时服务失败                     | 是，指数退避           |

建议退避：`5s → 30s → 2m → 10m → 30m`，加入 0–20% jitter；超过最大次数进入 dead letter，不得无限重试。

## 4. HMAC 服务鉴权

### 4.1 必须携带的 Header

| Header                | 示例                              | 说明                          |
| --------------------- | --------------------------------- | ----------------------------- |
| `X-Service-Id`        | `content` / `dam`                 | 调用服务身份                  |
| `X-Key-Id`            | `dam-content-2026-07-current`     | 密钥版本                      |
| `X-Timestamp`         | `1785227400`                      | Unix 秒                       |
| `X-Nonce`             | UUID v4                           | 单次请求随机值                |
| `X-Content-Signature` | `v1=9be2...`                      | HMAC-SHA256 小写十六进制      |
| `X-Correlation-Id`    | UUID v4                           | 全链路关联 ID                 |
| `Idempotency-Key`     | `review:<job_id>:<snapshot_hash>` | 所有写请求必填，最长 160 字符 |

### 4.2 签名原文

以 `\n` 连接，末尾不追加换行：

```text
METHOD
PATH
CANONICAL_QUERY
SHA256(RFC8785_JSON_BODY)
TIMESTAMP
NONCE
```

规则：

1. `METHOD` 使用大写。
2. `PATH` 使用反向代理转发后的原始 API path，不包含 scheme、host、fragment。
3. Query 按 key、value 升序，使用 RFC3986 percent encoding；无 query 时为空字符串。
4. JSON body 使用 RFC 8785 JSON Canonicalization Scheme；空 body 的 SHA-256 为标准空字节哈希。
5. `X-Content-Signature = "v1=" + hex(HMAC-SHA256(secret, signing_string_utf8))`。
6. 服务端用恒定时间比较签名。
7. 允许时间误差 `±300` 秒。
8. 相同 `X-Service-Id + X-Key-Id + X-Nonce` 在 10 分钟内只能使用一次。
9. 轮换期只接受 current 和 previous key；过期 key 返回 `401 SERVICE_KEY_EXPIRED`。

### 4.3 Actor 审计对象

所有跨域写请求 body 必须包含：

```json
{
  "actor": {
    "actor_id": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",
    "actor_type": "user",
    "origin_domain": "content",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "role_snapshot": "content_editor"
  }
}
```

约束：

- `actor_id` 是 DAM IAM 权威账号 UUID；异步任务不得保存短期用户 Token。
- Content → DAM 命令由 DAM 使用本地 IAM 数据重新检查 Actor 当前 Workspace membership；Content 必须在排队前完成本地授权并保存稳定 DAM identity binding。
- DAM → Content callback/lifecycle event 由 DAM 在写 outbox 前完成 Actor 当前权限校验，Content 验证 DAM HMAC 签名、时间、Workspace 与本地对象归属后接受该签名 Actor 断言，不再同步回查 DAM IAM，避免形成回调故障环路。
- `role_snapshot` 只用于审计，不得替代实时授权。
- 系统补偿任务使用 `actor_type="service"`，同时保留原始 `origin_actor_id`。

### 4.4 HMAC 固定测试向量

以下 secret 仅用于双方自动化合同测试，严禁用于任何部署环境：

```text
secret = dam-content-contract-test-secret-v1
```

输入：

```text
method    = POST
path      = /api/v1/publish/callback
query     =
timestamp = 1785227400
nonce     = 00000000-0000-4000-8000-000000000003
```

RFC 8785 canonical body：

```json
{"contract_version":"dam-content.v1","event_id":"00000000-0000-4000-8000-000000000001","workspace_id":"00000000-0000-4000-8000-000000000002"}
```

预期 body SHA-256：

```text
8a8acba5146a1e18bb03caf4eff02813bd3c73374661644a5bf13327898e8ab5
```

实际签名原文中 path 后存在一个空 query 行：

```text
POST
/api/v1/publish/callback

8a8acba5146a1e18bb03caf4eff02813bd3c73374661644a5bf13327898e8ab5
1785227400
00000000-0000-4000-8000-000000000003
```

预期 Header：

```text
X-Content-Signature: v1=39d67a6f114aca02190a86ca6e1ffe872a09d48ffda126eca290d95e06025b5c
```

双方实现必须用此向量得到完全一致结果后，才能进入真实接口联调。

## 5. 统一幂等与事件顺序

### 5.1 幂等规则

接收方必须持久化：

- `idempotency_key`
- `workspace_id`
- `request_body_hash`
- 首次 HTTP 状态
- 首次安全响应
- `created_at`
- `expires_at`

行为：

1. 相同 key、Workspace、body hash：返回首次结果，不重复创建对象或推进状态。
2. 相同 key 但 body hash/Workspace 不同：返回 `409 IDEMPOTENCY_PAYLOAD_CONFLICT`。
3. Content 送审 key 固定为 `review:{publishing_job_id}:{snapshot_hash}`。
4. 生命周期事件用稳定 `event_id` 去重。

### 5.2 版本和乱序

- `ReviewTask.task_version`、`MediaFile.resource_version`、`FinishedVideo.resource_version` 均为从 1 开始的单调递增整数。
- 事件携带产生事件时的版本。
- 低于接收端已知版本的事件视为 stale，返回成功但不覆盖状态。
- `deleted` 是资源可用性终态；不得被更旧的 `available` 事件复活。
- 审批 `approved/rejected` 是终态；同一 ReviewTask 不允许相互反转。

## 6. Content 调用 DAM 的接口

### 6.1 接口总表

| 编号 | 接口                                                        | 当前基础   | DAM 必须完成                                               |
| ---- | ----------------------------------------------------------- | ---------- | ---------------------------------------------------------- |
| D-01 | `POST /api/v1/dam/{workspace_id}/review-tasks`              | 路由已存在 | 增加 HMAC/Actor、快照/hash、幂等和目标响应                 |
| D-02 | `GET /api/v1/dam/{workspace_id}/review-tasks/{task_id}`     | 已存在     | 增加服务只读鉴权和合同字段                                 |
| D-03 | `GET /api/v1/dam/{workspace_id}/media`                      | 已存在     | 增加服务只读鉴权、稳定版本/availability、真实 script 过滤  |
| D-04 | `GET /api/v1/dam/{workspace_id}/media/{media_id}`           | 已存在     | 增加服务只读鉴权和目标字段                                 |
| D-05 | `GET /api/v1/dam/{workspace_id}/media/{media_id}/download`  | 已存在     | 返回短期 URL、过期时间和资源版本                           |
| D-06 | `GET /api/v1/dam/{workspace_id}/videos`                     | 已存在     | 增加服务鉴权、来源脚本 submission、approved/available 过滤 |
| D-07 | `GET /api/v1/dam/{workspace_id}/videos/{video_id}`          | 已存在     | 增加服务鉴权和目标字段                                     |
| D-08 | `GET /api/v1/dam/{workspace_id}/videos/{video_id}/download` | 已存在     | 返回短期 URL、过期时间和资源版本                           |
| D-05.folders-download | `GET /api/v1/dam/{workspace_id}/media/folders/download-link` | 已存在 | 任意尺寸文件夹创建异步打包任务，见 6.5.1 |
| D-05.folders-download-task | `GET /api/v1/dam/{workspace_id}/media/folders/download-tasks/{task_id}` | 已存在 | 轮询任务终态并返回短期归档 URL，见 6.5.2 |

浏览器 JWT 行为可以保留；`X-Service-Id=content` 时必须走服务鉴权与服务投影，不要求伪造 DAM 用户 JWT。

> 上述两条 `D-05.folders-*` 为**纯新增端点**，不修改任何既有 payload 形状，故走「兼容字段扩展」路径：`contract_version` 保持 `dam-content.v1`，但必须在 DAM OpenAPI、`dam-proxy` 转发面与合同文档三处同时登记。

### 6.2 D-01 创建审核任务

请求：

```json
{
  "contract_version": "dam-content.v1",
  "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
  "source_domain": "content",
  "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "target_type": "script",
  "target_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "display_title": "南京项目短视频脚本",
  "display_summary": "审批展示用脱敏摘要",
  "actor": {
    "actor_id": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",
    "actor_type": "user",
    "origin_domain": "content",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "role_snapshot": "content_editor"
  },
  "snapshot": {
    "schema_version": "content-submission.v1",
    "hash_algorithm": "sha256",
    "hash": "e7e4a9fb...",
    "payload": {
      "source_creation_id": "15026821-c4ba-4fc2-96e6-91cc1a8dc02e",
      "source_offer_id": "a274d559-4772-4fbc-85a0-4328d4f4bebc",
      "content_type": "script",
      "title": "南京项目短视频脚本",
      "body": "已脱敏的送审正文",
      "structured_content": {},
      "tags": ["南京", "项目实景"],
      "asset_refs": [
        {
          "ref_type": "dam_media",
          "ref_id": "06e32840-ef20-4a26-83d5-7aa6ca26663e",
          "role": "reference",
          "filename": "project-reference.jpg",
          "mime_type": "image/jpeg",
          "size": 2481024,
          "checksum": "sha256:ab12...",
          "availability": "available"
        }
      ]
    }
  }
}
```

字段：

| 字段                      | 必填 | 约束                                                    |
| ------------------------- | ---- | ------------------------------------------------------- |
| `source_submission_id`    | 是   | Content `PublishingJob.id`，是跨域唯一提交 ID           |
| `target_type`             | 是   | `proposal` 或 `script`；非脚本图文统一使用 `proposal`   |
| `target_id`               | 是   | 固定等于 `source_submission_id`，不使用可变 Creation ID |
| `display_title`           | 是   | 1–255 字符，已脱敏                                      |
| `display_summary`         | 是   | 最大 2000 字符，已脱敏                                  |
| `snapshot.schema_version` | 是   | 当前仅 `content-submission.v1`                          |
| `snapshot.hash`           | 是   | `SHA256(RFC8785(snapshot.payload))` 小写 hex            |
| `snapshot.payload`        | 是   | 不可变 JSON；DAM 必须原样持久化                         |
| `asset_refs`              | 否   | 只允许稳定引用，不允许预签名 URL                        |

DAM 校验：

1. path Workspace、Actor Workspace 必须相等。
2. `target_id == source_submission_id`。
3. `snapshot.hash` 与 payload 重算结果相等。
4. `target_type=script` 时 `content_type=script`。
5. 非脚本内容必须使用 `target_type=proposal`。
6. 同一 `source_submission_id + snapshot.hash` 只能有一个 ReviewTask。
7. 同一 `source_submission_id` 使用不同 hash 违反 PublishingJob 不可变约束，必须返回 `409 SNAPSHOT_HASH_CONFLICT`；重新提交必须先在 Content 创建新的 PublishingJob ID，再创建新的 ReviewTask。

成功响应 `201`；幂等重放返回 `200`：

```json
{
  "data": {
    "review_task_id": "25c042de-9aa8-4e3c-b609-a0d33b5be6ac",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
    "target_type": "script",
    "status": "pending_review",
    "snapshot_hash": "e7e4a9fb...",
    "task_version": 1,
    "created_at": "2026-07-28T08:30:00Z",
    "updated_at": "2026-07-28T08:30:00Z"
  },
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

### 6.3 D-02 查询审核任务

服务响应必须包含：

```json
{
  "review_task_id": "25c042de-9aa8-4e3c-b609-a0d33b5be6ac",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "target_type": "script",
  "status": "approved",
  "snapshot_schema_version": "content-submission.v1",
  "snapshot_hash": "e7e4a9fb...",
  "task_version": 2,
  "review_comment": "内容符合要求",
  "reject_reason": null,
  "reviewer": {
    "reviewer_id": "38993137-128e-421d-9f93-c6376235524f"
  },
  "reviewed_at": "2026-07-28T09:00:00Z",
  "created_at": "2026-07-28T08:30:00Z",
  "updated_at": "2026-07-28T09:00:00Z"
}
```

查询响应不得返回 HMAC 信息、内部 outbox、OSS secret 或未脱敏 traceback。

### 6.4 D-03/D-04 素材列表与详情

查询参数：

| 参数                   | 说明                                                         |
| ---------------------- | ------------------------------------------------------------ |
| `type`                 | `image|video|document`                                       |
| `script_submission_id` | Content approved 脚本 `PublishingJob.id`                     |
| `q`                    | 标题搜索                                                     |
| `folder_name`          | 文件夹                                                       |
| `availability`         | `available|unavailable|deleted`；Content 选择器固定传 `available` |
| `updated_after`        | RFC3339，对账游标                                            |
| `page/page_size`       | 分页                                                         |

每个对象的服务投影：

```json
{
  "id": "06e32840-ef20-4a26-83d5-7aa6ca26663e",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "title": "南京项目实景",
  "original_filename": "nanjing-project.jpg",
  "file_type": "image",
  "mime_type": "image/jpeg",
  "file_size": 2481024,
  "checksum": "sha256:ab12...",
  "etag": "oss-etag",
  "resource_version": 3,
  "availability": "available",
  "tags": [
    {
      "id": "589be6e6-b5d8-4095-a591-716475adcc67",
      "value": "南京",
      "dimension_id": "27f96515-5f5a-41f8-a024-f54460127c32",
      "dimension_name": "地域维度",
      "source": "manual",
      "confidence": null
    }
  ],
  "custom_tags": ["项目实景"],
  "script_submission_ids": [
    "dfe1308c-e4f6-4fb9-b762-348661419bfc"
  ],
  "created_at": "2026-07-27T08:00:00Z",
  "updated_at": "2026-07-28T08:00:00Z"
}
```

`storage_key` 不属于 Content 持久合同。DAM 可在浏览器 JWT 响应中继续使用，但服务投影不应要求 Content 保存。

### 6.5 D-05 素材短期访问

响应：

```json
{
  "data": {
    "resource_id": "06e32840-ef20-4a26-83d5-7aa6ca26663e",
    "resource_version": 3,
    "url": "https://short-lived.example/...",
    "expires_at": "2026-07-28T08:40:00Z",
    "content_disposition": "inline",
    "mime_type": "image/jpeg"
  },
  "meta": {}
}
```

要求：

- URL TTL 建议 5–10 分钟，最大不得超过 1 小时。
- URL 不得写入 outbox、普通访问日志、Content Asset 长期字段。
- `availability != available` 时返回 `409 SOURCE_UNAVAILABLE`。

### 6.5.1 D-05.folders-download 文件夹归档下载（创建）

| 项 | 值 |
| --- | --- |
| 路由 | `GET /api/v1/dam/{workspace_id}/media/folders/download-link` |
| 查询参数 | `folder_name`（必填，单层目录名）、`actor_id`（必填，参与 HMAC 签名） |
| 鉴权 | Content 服务 HMAC（`X-Service-Id: content`）+ 签名 actor 的 `dam_role >= dam_downloader`。`actor_id` 必须出现在签名原文的 canonical query 中，调用方无法事后替换 actor |
| 副作用 | 创建一条 `dam.folder_download_tasks` 记录（`status=pending`） |

响应：

```json
{
  "data": {
    "mode": "async",
    "url": null,
    "task_id": "3f7c1c1e-4a5f-4a2e-9c2b-0d5a7f0c1b44",
    "status": "pending",
    "filename": "photos.zip",
    "total_files": 128,
    "total_size": 943718400,
    "expires_in": null
  },
  "meta": {
    "request_id": "...",
    "correlation_id": "...",
    "contract_version": "dam-content.v1"
  }
}
```

要求：

- 响应使用与其他 D-0x 相同的 `{data, meta}` 合同信封（`meta` 含 `request_id` / `correlation_id` / `contract_version`）。
- **任意尺寸的文件夹都走异步打包**，DAM SHALL NOT 按大小阈值分流到同步 ZIP，SHALL NOT 返回 `503 FOLDER_DOWNLOAD_PROVIDER_UNAVAILABLE`。同步打包既会让大文件夹长期占用 HTTP 请求，也要求一个并不存在的同步打包器。
- `url` 在创建响应中恒为 `null`：归档尚未生成，调用方须经 6.5.2 轮询取得真实 URL。
- 文件夹不存在或没有任何可下载文件时返回 `404`。
- 对象存储未启用（`STORAGE_BACKEND` 非 `s3`/`oss`）时返回 `503 STORAGE_PROVIDER_UNAVAILABLE`，且**不创建任务**。
- 打包由 `dam-folder-worker` 真实执行：租约领取任务 → `zipfile` 打包 → 上传对象存储 → 落 `zip_storage_key` + `zip_size`。

### 6.5.2 D-05.folders-download-task 文件夹归档下载（轮询）

| 项 | 值 |
| --- | --- |
| 路由 | `GET /api/v1/dam/{workspace_id}/media/folders/download-tasks/{task_id}` |
| 查询参数 | `actor_id`（必填，参与 HMAC 签名） |
| 鉴权 | 同 6.5.1；此外仅任务发起人或 `dam_admin` 可读取该任务（其余身份 `403`） |
| 轮询语义 | 建议间隔 5 秒。`pending`/`running` 为非终态，`done`/`failed`/`expired` 为终态 |

响应（同样为 `{data, meta}` 合同信封）：

```json
{
  "data": {
    "id": "3f7c1c1e-4a5f-4a2e-9c2b-0d5a7f0c1b44",
    "status": "done",
    "folder_name": "photos",
    "total_files": 128,
    "total_size": 943718400,
    "filename": "photos.zip",
    "download_url": "https://short-lived.example/...",
    "expires_in": 86399,
    "error_message": "",
    "created_at": "2026-07-28T08:00:00Z"
  },
  "meta": {
    "request_id": "...",
    "correlation_id": "...",
    "contract_version": "dam-content.v1"
  }
}
```

要求：

- `status=done` 时才下发 `download_url`（短期 URL，字段语义同 6.5 的要求：不得写入任何长期字段）与 `expires_in`；`zip_storage_key`、`zip_size` 等内部字段**不下发**。
- `status=failed` 时 `error_message` 携带稳定错误码（如 `FOLDER_DOWNLOAD_FAILED`），调用方据此给用户稳定文案，不得以空 URL 伪装成功。
- `status=expired` 表示已过期的归档结果：任务在 `done` 且 `expires_at` 已过时被读取会转写为 `expired`，调用方需重新发起 6.5.1。
- 任务 SHALL NOT 停留在 `pending` 作为终态；worker 不可用时任务保持非终态，由调用方按轮询上限收敛为超时而非伪造成功。

### 6.6 D-06/D-07 成片列表与详情

查询参数：

| 参数                          | 说明                             |
| ----------------------------- | -------------------------------- |
| `review_status`               | Content 选择器固定为 `approved`  |
| `availability`                | Content 选择器固定为 `available` |
| `source_script_submission_id` | approved 脚本 PublishingJob ID   |
| `updated_after`               | 对账游标                         |
| `page/page_size`              | 分页                             |

对象：

```json
{
  "id": "5e274c54-74a1-4bc0-87f4-e33ae0e7bdac",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "title": "南京项目成片",
  "original_filename": "nanjing-final.mp4",
  "mime_type": "video/mp4",
  "file_size": 182480124,
  "checksum": "sha256:cd34...",
  "etag": "oss-video-etag",
  "source_script_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "source_script_snapshot_hash": "e7e4a9fb...",
  "review_task_id": "4ae3d234-50bc-4378-895b-fb8337549e33",
  "review_status": "approved",
  "availability": "available",
  "resource_version": 4,
  "reviewed_at": "2026-07-28T10:00:00Z",
  "created_at": "2026-07-28T09:20:00Z",
  "updated_at": "2026-07-28T10:00:00Z"
}
```

DAM 必须在建立 `source_script_submission_id` 时调用 Content 查询并校验：

- PublishingJob 存在。
- Workspace 相同。
- 内容类型为 script。
- `approval_status=confirmed`。

不得只接受未经验证的 UUID。

### 6.7 D-08 成片短期访问

响应字段与 D-05 相同，`mime_type` 必须为允许的视频类型。Content 创建平台草稿/执行任务前会重新查询 D-07；D-08 成功不替代状态校验。

## 7. DAM 调用 Content 的接口

### 7.1 接口总表

| 编号 | 接口                                           | Content 交付状态             | DAM 用途                      |
| ---- | ---------------------------------------------- | ---------------------------- | ----------------------------- |
| C-01 | `POST /api/v1/publish/callback`                | 已有旧骨架，需升级           | 回传审批结果                  |
| C-02 | `POST /api/v1/integrations/dam/events`         | 目标新增                     | 回传素材/成片删除和可用性变化 |
| C-03 | `GET /api/v1/publish/jobs/{publishing_job_id}` | 已有用户接口，需增加服务投影 | 验证单个脚本 submission       |
| C-04 | `GET /api/v1/publish/jobs`                     | 已有列表，需增加服务过滤     | 查询 approved 脚本 submission |

Content callback base URL必须来自 DAM 部署配置，不接受请求 body 传入任意 `callback_url`，防止 SSRF。

### 7.2 C-01 审批结果回调

请求：

```json
{
  "contract_version": "dam-content.v1",
  "event_id": "4118e88c-d47d-4f21-9fed-ef1f4340f221",
  "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "review_task_id": "25c042de-9aa8-4e3c-b609-a0d33b5be6ac",
  "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "snapshot_hash": "e7e4a9fb...",
  "approval_status": "approved",
  "task_version": 2,
  "review_comment": "内容符合要求",
  "reject_reason": null,
  "reviewer": {
    "reviewer_id": "38993137-128e-421d-9f93-c6376235524f"
  },
  "reviewed_at": "2026-07-28T09:00:00Z",
  "actor": {
    "actor_id": "38993137-128e-421d-9f93-c6376235524f",
    "actor_type": "user",
    "origin_domain": "dam",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "role_snapshot": "dam_operator"
  }
}
```

字段规则：

| 字段              | 规则                                          |
| ----------------- | --------------------------------------------- |
| `event_id`        | DAM outbox 稳定 UUID，重试不得变化            |
| `approval_status` | 仅 `approved|rejected`                        |
| `reject_reason`   | rejected 必填，1–1000 字符；approved 必须为空 |
| `review_comment`  | 可空，最大 1000 字符                          |
| `task_version`    | 终态转换后的 ReviewTask 版本                  |
| `snapshot_hash`   | 必须与 D-01 创建时一致                        |
| `reviewed_at`     | DAM 审核事务提交时间                          |

响应：

```json
{
  "data": {
    "status": "applied",
    "event_id": "4118e88c-d47d-4f21-9fed-ef1f4340f221",
    "publishing_job_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
    "approval_status": "confirmed",
    "duplicate": false
  },
  "meta": {}
}
```

重复回调返回 `200`、`duplicate=true`。回调失败不得撤销 DAM 本地审核结果；必须保留 outbox 并重试。

### 7.3 C-02 生命周期事件

请求：

```json
{
  "contract_version": "dam-content.v1",
  "event_id": "57d80a9d-21f6-4c61-90bc-91a09ccfb3dd",
  "correlation_id": "f453406d-399f-4fb8-8d1e-80910e143870",
  "event_type": "media.deleted",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "aggregate_type": "media_file",
  "aggregate_id": "06e32840-ef20-4a26-83d5-7aa6ca26663e",
  "resource_version": 4,
  "occurred_at": "2026-07-28T10:30:00Z",
  "data": {
    "availability": "deleted",
    "reason_code": "user_deleted"
  },
  "actor": {
    "actor_id": "38993137-128e-421d-9f93-c6376235524f",
    "actor_type": "user",
    "origin_domain": "dam",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "role_snapshot": "dam_admin"
  }
}
```

允许事件：

| `event_type`                 | `aggregate_type` | 必填 data                             |
| ---------------------------- | ---------------- | ------------------------------------- |
| `media.availability_changed` | `media_file`     | `availability`                        |
| `media.deleted`              | `media_file`     | `availability=deleted`、`reason_code` |
| `media.tags_changed`         | `media_file`     | `source_tags_snapshot`                |
| `video.availability_changed` | `finished_video` | `availability`、`review_status`       |
| `video.review_changed`       | `finished_video` | `review_status`、`review_task_id`     |
| `video.deleted`              | `finished_video` | `availability=deleted`、`reason_code` |

Content 对 stale 事件返回 `200`，但不覆盖更新版本。DAM 不得因 Content 返回 stale 而修改自身资源。

### 7.4 C-03/C-04 脚本 submission 查询

C-03 服务投影：

```json
{
  "data": {
    "publishing_job_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "creation_id": "15026821-c4ba-4fc2-96e6-91cc1a8dc02e",
    "content_type": "script",
    "title": "南京项目短视频脚本",
    "approval_status": "confirmed",
    "snapshot_hash": "e7e4a9fb...",
    "confirmed_at": "2026-07-28T09:00:00Z",
    "source_availability": "available",
    "updated_at": "2026-07-28T09:00:00Z"
  },
  "meta": {}
}
```

C-04 查询参数：

```text
workspace_id=<uuid>
content_type=script
approval_status=confirmed
q=<optional>
page=1
page_size=20
```

DAM 只能把 C-03/C-04 当作制作来源查询，不得保存或展示 Content 私密执行字段、平台账号、remote ID、debug ref 或密钥状态。

## 8. 状态机和映射

### 8.1 审批链

```text
Content PublishingJob
  review_status: queued ──▶ delivered
                    └────▶ failed (可重试，不等于 rejected)

  approval_status: pending
                      ├── DAM approved ──▶ confirmed
                      └── DAM rejected ──▶ rejected

DAM ReviewTask
  pending_review ──▶ approved
         └─────────▶ rejected
```

映射：

| DAM               | Content                                                      |
| ----------------- | ------------------------------------------------------------ |
| `pending_review`  | `approval_status=pending`                                    |
| `approved`        | `approval_status=confirmed`                                  |
| `rejected`        | `approval_status=rejected`                                   |
| callback 投递失败 | Content 保持原状态；DAM outbox retry                         |
| DAM 创建失败      | Content `review_status=failed` 或 pending retry；绝不 confirmed |

### 8.2 素材可用性

```text
available ──▶ unavailable ──▶ available
    └──────────────▶ deleted
unavailable ───────▶ deleted
```

`deleted` 不可通过旧事件恢复。若 DAM 恢复物理对象，应创建新 MediaFile ID，或通过新合同版本定义恢复动作。

### 8.3 成片

审核：

```text
pending_review ──▶ approved
         └────────▶ rejected
```

可用性与审核状态分离：

- 只有 `review_status=approved AND availability=available` 可供 Content 新建视频 PublishingJob。
- `approved + unavailable` 不可选择。
- Content 视频 job 创建后不进行第三次审批。
- 执行前 Content 再次调用 D-07 校验。

## 9. DAM 最小数据字段

字段可存于现有表或明确的一对一扩展表，但不得建立重复业务聚合。

### 9.1 ReviewTask 必须补充

| 字段                         | 类型   | 说明                     |
| ---------------------------- | ------ | ------------------------ |
| `source_submission_id`       | UUID   | Content PublishingJob ID |
| `snapshot_schema_version`    | string | `content-submission.v1`  |
| `snapshot_hash`              | string | SHA-256 hex              |
| `snapshot_json`              | JSON   | 脱敏不可变 payload       |
| `attachment_refs`            | JSON   | 稳定附件引用             |
| `source_service_id`          | string | `content`                |
| `origin_actor_id`            | UUID   | 原始操作人               |
| `origin_actor_role_snapshot` | string | 审计用                   |
| `task_version`               | int    | 单调递增                 |
| `correlation_id`             | UUID   | 全链路关联               |

数据库约束建议：

- unique：`workspace_id + source_submission_id + snapshot_hash`
- index：`workspace_id + status + updated_at`
- index：`workspace_id + source_submission_id`

### 9.2 MediaFile 必须补充或保证

| 字段                    | 说明                                      |
| ----------------------- | ----------------------------------------- |
| `checksum/etag`         | 稳定内容版本证据                          |
| `resource_version`      | 每次标签/可用性/关联变化递增              |
| `availability`          | `available|unavailable|deleted`           |
| `script_submission_ids` | 真实关联表或唯一选定实现，不能保留 `pass` |
| `updated_at`            | 对账游标                                  |

### 9.3 FinishedVideo 必须补充

| 字段                          | 说明                             |
| ----------------------------- | -------------------------------- |
| `source_script_submission_id` | approved script PublishingJob ID |
| `source_script_snapshot_hash` | 来源脚本快照 hash                |
| `review_task_id`              | 成片审核任务                     |
| `checksum/etag`               | 内容证据                         |
| `resource_version`            | 单调递增                         |
| `availability`                | `available|unavailable|deleted`  |

### 9.4 IntegrationOutbox

| 字段                      | 说明                                       |
| ------------------------- | ------------------------------------------ |
| `event_id`                | UUID，稳定去重 ID                          |
| `event_type`              | callback/lifecycle 事件类型                |
| `workspace_id`            | 租户                                       |
| `aggregate_type/id`       | 来源对象                                   |
| `aggregate_version`       | 产生事件的资源版本                         |
| `payload_json`            | 已脱敏合同 payload                         |
| `status`                  | `pending|delivering|delivered|dead_letter` |
| `attempt_count`           | 重试次数                                   |
| `next_attempt_at`         | 下次重试时间                               |
| `last_error_code`         | 安全错误码                                 |
| `created_at/delivered_at` | 审计时间                                   |

审核状态和 outbox 状态不得共用一个字段。

## 10. DAM 实现检查清单

### 10.1 后端

- [ ] D-01–D-08 已出现在 DAM OpenAPI。
- [ ] D-05 子章节的两条文件夹归档链路（6.5.1 `media/folders/download-link`、6.5.2 `media/folders/download-tasks/{task_id}`）已出现在 DAM OpenAPI，且 DAM 的 OpenAPI 基线测试覆盖它们。
- [ ] 浏览器 JWT 与服务 HMAC 两种认证不会互相伪造。
- [ ] HMAC 签名、current/previous key、nonce、防重放已实现。
- [ ] Actor 当前 Workspace membership/role 会被重新校验。
- [ ] ReviewTask 保存不可变 snapshot/hash，而不是回读 Creation。
- [ ] 重复送审返回同一 ReviewTask。
- [ ] 同 idempotency key 不同 body 返回 409。
- [ ] 审核终态与 outbox 在同一事务提交。
- [ ] callback 失败不会回滚审核事实。
- [ ] media/video detail 不要求 Content 保存 `storage_key` 或短期 URL。
- [ ] MediaFile script 关联不再是 `pass`，能按 submission 查询。
- [ ] FinishedVideo 不能绑定未验证、跨 Workspace 或未 approved 脚本。
- [ ] 删除/失效/标签变化会产生 outbox 事件。
- [ ] dead letter 可查询、可审计、可幂等重放。
- [ ] reconciliation 支持 `updated_after + page`。

### 10.2 前端

- [ ] DAM 审核详情只展示持久化送审快照。
- [ ] Content-origin task 明确显示来源 submission、hash 和版本。
- [ ] 审核按钮只能对 `pending_review` 生效。
- [ ] 重复点击不会产生第二次状态推进。
- [ ] 成片上传必须选择 C-04 返回的 approved script submission。
- [ ] 素材/成片列表没有内联 mock、Unsplash 或失败后模拟成功。
- [ ] 统一复用 `damApi`，没有第二套 fetch/axios client。

### 10.3 运维

- [ ] 正式 HMAC key 来自 secret store。
- [ ] current/previous key 轮换经过演练。
- [ ] DAM API、worker、migration job 分离。
- [ ] readiness 检查数据库、OSS、队列和 Content 合同探针。
- [ ] production 启动会拒绝默认 JWT、DEBUG、空 HMAC key 和不安全 CORS。
- [ ] access log 不记录 query token、预签名 URL、签名或私密 payload。
- [ ] outbox backlog、callback retry、dead letter、reconciliation drift 有指标和告警。
- [ ] PostgreSQL、对象 metadata、outbox、ReviewTask 快照完成备份恢复演练。

## 11. 双方合同测试

### 11.1 HMAC

- [ ] 双方使用同一固定测试向量得到完全相同的 signature。
- [ ] body 任一字节、path、query、timestamp、nonce 变化均导致签名失败。
- [ ] previous key 在轮换窗口内成功，过期后失败。
- [ ] 重放 nonce 被拒绝且不产生业务副作用。

### 11.2 多租户

- [ ] Workspace A 服务请求不能读取 Workspace B media/video/review。
- [ ] path Workspace 与 body/Actor Workspace 不同直接拒绝。
- [ ] Actor 权限在排队后被撤销，实际执行仍被拒绝。
- [ ] 404/403 不泄露目标是否存在。

### 11.3 审批

- [ ] 创建一次、重试多次，只存在一个 ReviewTask。
- [ ] Creation 后续编辑不改变 DAM 审核内容。
- [ ] snapshot hash 不符拒绝创建。
- [ ] approved/rejected 回调只推进匹配 job/hash。
- [ ] 重复、乱序、伪造 callback 不反转终态。
- [ ] Content 不可用时 DAM outbox 保留并最终补发。

### 11.4 素材

- [ ] 相同 MediaFile 重复引用只创建一个 Content Asset。
- [ ] Content 不保存预签名 URL。
- [ ] DAM 标签变化只更新来源快照，不覆盖 Content 用户标签。
- [ ] 删除事件使活动引用不可用。
- [ ] 已审批/已发送历史只标记 `source_deleted`，不改写事实。
- [ ] 漏失事件可由 reconciliation 修复。

### 11.5 成片

- [ ] 未 approved、跨 Workspace、无来源脚本的成片不可绑定。
- [ ] Content 只能选择 approved + available 成片。
- [ ] 一个视频 PublishingJob 只能有一个主成片。
- [ ] 选择成片不会修改原脚本 PublishingJob，也不触发第三次审批。
- [ ] 执行前 source 失效会阻断，不会模拟成功。

## 12. 联调顺序

1. 双方先交换 OpenAPI 和 HMAC 固定测试向量。
2. DAM 完成 D-01/D-02，Content 完成 C-01，跑审批纯 API 合同测试。
3. DAM 完成 outbox，验证 Content 停机、恢复、重复回调和 dead letter。
4. DAM 完成 D-03–D-05 和 lifecycle events，跑素材软引用；其中 D-05 子章节的文件夹归档链路（6.5.1/6.5.2，含 `dam-folder-worker` 真实打包与轮询终态）需单独联调：小文件夹与大文件夹都必须得到同一个异步任务终态，`done` 返回可下载短期 URL。
5. DAM 完成 C-03/C-04 调用、D-06–D-08，跑成片链。
6. 双方使用两个真实 Workspace 做越权与删除/失效测试。
7. 真实 PostgreSQL、OSS、API、worker、frontend 容器联调。
8. 浏览器真实 cookie/JWT 验收。
9. canary 环境切换 `real`，观察队列、回调、对账和错误率。
10. 全量稳定后删除 compatibility bypass，不保留失败自动通过路径。

## 13. DAM 交付物

DAM 团队交付时必须提供：

- DAM OpenAPI JSON。
- HMAC 固定测试向量和自动化测试。
- 数据库迁移及回滚/向后兼容说明。
- D-01–D-08 API 测试报告。
- outbox、dead letter、reconciliation 测试报告。
- 两 Workspace 越权报告。
- 前端 typecheck/build 和无 mock 扫描结果。
- 真实 PostgreSQL + OSS 容器启动证据。
- 备份恢复演练记录。
- 联调环境 base URL、`X-Service-Id`、`X-Key-Id`，密钥本身只通过 secret store 交付。

只提供页面截图、Swagger 页面或单次成功响应，不视为完成合同交付。