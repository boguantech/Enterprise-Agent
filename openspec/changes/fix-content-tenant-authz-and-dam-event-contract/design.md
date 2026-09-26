## Context

审计以真实容器为事实来源（HttpOnly Cookie 登录、真实 Postgres/MinIO、Docker Desktop 重启观测），已复现跨 Workspace 越权写、DAM outbox 契约违例、worker 无自愈。修复必须满足仓库红线：业务事实唯一、高内聚低耦合、复用既有代码、不引入新中间件/第二套链路。

## Goals / Non-Goals

- Goals：让 Content 写路由的对象级授权与既有 `assets.py` 模式一致；让 DAM 生命周期事件在首次投递即通过接收方严格校验；让常驻 worker 在异常与容器重启后可自愈；让前端不再伪造后端未返回的事实。
- Non-Goals：不改 schema/不新增迁移；不新增鉴权原语或网关；不重构 workspace 解析；不改审核状态机；不新增 provider 耦合。

## Decisions

### D1 Content 写路由复用既有 workspace 原语（不新增中间件）

`account_context_service` 已提供两个语义正确的原语：

- `ensure_scope_access(db, request, scope_type="offer", scope_id=...)`：校验目标 offer 属于当前账号 Workspace（`assets.py:105,133` 已是此用法）。
- `enforce_request_workspace_id(db, request, workspace_id)`：非全局管理员必须与账号 Workspace 一致，否则 403；全局管理员可显式切换。

四组路由按资源形态接入：

| 路由 | 授权方式 |
|---|---|
| `POST /strategy-units` | `ensure_scope_access(offer, data.offer_id)` + `enforce_request_workspace_id(data.workspace_id)`，并用返回值覆写 `workspace_id` |
| `GET/PATCH/DELETE /strategy-units/{id}` | 先取资源 → `enforce_request_workspace_id(unit.workspace_id)` |
| `*/knowledge-links`、`*/asset-links` | 先取 strategy unit → `enforce_request_workspace_id(su.workspace_id)` |
| `PATCH /topic-plans/{id}/rating`、`DELETE /topic-plans/{id}` | 先取 plan → `enforce_request_workspace_id(plan.workspace_id)` |
| `POST /apps/script-writer/suggest-topic`、`/generate/stream` | `ensure_scope_access(offer, offer_id)` |

列表端点沿用既有 `workspace_id` 过滤参数，用 `enforce_request_workspace_id` 的返回值注入，全局管理员无 header 时保持原有全量语义（行为不变）。

### D2 DAM 事件信封复用既有完整形态

`media.deleted`（`routers/media.py:462-486`）、`video.*`、`review_tasks` 已构造完整信封。修复只是让两处 `media.tags_changed` 与它们一致：补 `contract_version`/`correlation_id`/`occurred_at`/`actor`，并把 `source_tags_snapshot` 从裸字符串改为 `DamLifecycleSourceTag` 结构（`id/value/dimension_id/dimension_name/source`）。为此需要一个本地投影函数，从 `MediaFile.tags → MediaTag → TagOption → TagDimension` 取字段，**不新增模型**。

### D3 worker 自愈边界

`process_folder_download_tasks` 已有 `try/except` 主循环模式，`run_integration_outbox_worker` 没有。修复对齐到同一模式（记 `logger.exception` + 固定 error code，单次异常不终止进程）。容器层仅补 `restart: unless-stopped`，不改 healthcheck 语义（心跳仍为真实就绪证据）。

### D4 前端只呈现真实事实

删除伪造抽帧块；`finished_video` 走真实类型与 Tab；脚本字段从 `metadata` 读取，缺失显示"未提供"。不新增数据源、不新增状态库。

### D5 运行时新发现：`PATCH /media/{id}/tags` 提交后 500

真实容器链路（第 2 节 outbox 往返）暴露：`patch_media_tags` 在 `await db.commit()` 后调用 `_enrich_response`，后者经 `MediaFileResponse.model_validate(media)` 读取惰性 `media.tags`，async 会话下抛 `MissingGreenlet` → 500；而标签变更与 outbox 事件已提交，客户端看到失败但副作用已落地，重试将产生重复 `tags_changed`。

修复：**不新增抽象**，直接对齐同文件 `patch_media` 既有写法——为 `patch_media_tags` 的 `select(MediaFile)` 补 `.options(selectinload(MediaFile.tags).selectinload(MediaTag.tag_option).selectinload(TagOption.dimension))`，使 `db.refresh` 复用同一 loader 策略。复验：`PATCH tags: 200`，投递仍 `delivered`。

## Risks / Trade-offs

- 列表端点注入 workspace 过滤会改变全局管理员"无 header 即全量"的边界吗？不会：`enforce_request_workspace_id` 对全局管理员无 header 时返回 `None`，保持原语义。
- `strategy-units` 收敛后，任何既有跨 Workspace 依赖会被拒绝——这是期望行为；以真实 Cookie 回归验证正向路径不受影响。
- `restart: unless-stopped` 会让本地 `compose down` 后仍自动拉起，符合"常驻服务"语义；`postgres`/`minio`/`dam-migrate` 保持原策略。

## Migration Plan

无数据库迁移。部署即生效；回滚为还原路由依赖与 compose 策略。

## Open Questions

无。
