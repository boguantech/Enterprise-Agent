## Why

独立审计用真实容器（真实 Golden HttpOnly Cookie、真实 Postgres、真实 MinIO）复现了三类已上线缺陷，它们不属于"记录证据"职责，必须由独立实现 change 收口：

1. **CRITICAL 跨 Workspace 越权写（Content）**：`strategy-units`、`strategy-unit-links`、`topic-plans`、`apps/script-writer` 四组路由只依赖全局中间件的"已登录"判定，没有对象级/租户级鉴权。实测：`golden.source-admin@golden.internal`（属 Workspace `ef8919c1…`）成功在**非成员** Workspace `8978d856…` 创建 `strategy-units`（201），并在同一会话跨 Workspace 删除（204）。根因是这些路由没有调用仓库既有的 `ensure_scope_access` / `enforce_request_workspace_id`，与 `assets.py`、`memory.py` 等已有正确用法不一致。
2. **HIGH DAM outbox 契约违例**：`PATCH /media/{id}/tags` 与 `PATCH /media/{id}` 写入的 `media.tags_changed` 事件缺 `contract_version`/`correlation_id`/`occurred_at`/`actor`，且 `source_tags_snapshot` 是裸字符串；Content 接收模型 `DamLifecycleEventRequest`（`extra="forbid"`）会返回 422，网关将 4xx 归类为不可重试，事件直接进入 `dead_letter`。
3. **HIGH worker 无自愈**：`dam-worker` 主循环无 `try/except`，且 Compose 全栈未声明 `restart:` 策略。实测 Docker Desktop 重启后 `reset-unified-*` 全部 `Exited` 而未恢复（同期带 restart 策略的相邻栈自动恢复）。

同批审计还确认前端三处真实缺口（假抽帧、审核丢弃 `finished_video`、刷新丢字段），它们使"看起来有功能"但事实为空，属于同一"事实唯一"红线，一并收口。

## What Changes

- 为四组 Content 写路由接入**既有** `ensure_scope_access`（按 offer 归属）与 `enforce_request_workspace_id`（按资源当前 workspace），不新增中间件、不新增鉴权原语、不新增路由层。
- 修正 DAM 两处 `media.tags_changed` outbox 事件，复用与 `media.deleted` / `video.*` 完全相同的信封与 Actor 结构，使事件在首次投递即符合 `dam-content.v1`。
- 为 `dam-worker` 主循环增加异常兜底（稳定错误码 + 继续轮询），并为 `dam-worker`/`dam-folder-worker`/`content-*` 等常驻服务声明 `restart: unless-stopped`（数据库/一次性迁移任务保持 `restart: "no"`）。
- 前端：删除 `dam/videos` 伪造的"AI 抽帧 4 帧已就绪"块；`dam/audits` 补齐 `finished_video` 类型与其 Tab 归属；`dam/scripts` 从真实 `metadata` 读取拍摄状态/日期/标签/关联素材数，缺失时显示"未提供"而非伪造默认值。

## Capabilities

### New Capabilities

- `content-tenant-write-authz`: Content 写路由必须以已认证账号的 Workspace 归属为唯一事实，对目标资源做对象级授权，任何跨 Workspace 读取/写入/删除一律 fail-closed。

### Modified Capabilities

- `dam-content-integration-provider`: 明确所有 DAM→Content 生命周期事件（含 `media.tags_changed`）必须使用同一完整信封与结构化 `source_tags_snapshot`，首次投递即通过 Content 严格校验。

## Impact

- Backend(Content)：`app/api/strategy_units.py`、`app/api/strategy_unit_links.py`、`app/api/topic_plans.py`、`app/api/apps.py`（script-writer 两个端点）。复用 `account_context_service` 既有原语，不改 ORM、不迁表。
- Backend(DAM)：`routers/media.py` 两处 outbox payload、`workers/run_integration_outbox_worker.py`。
- Ops：`docker-compose.yml` restart 策略。
- Frontend：`src/app/(dashboard)/dam/{videos,audits,scripts}/page.tsx`，复用既有 `damApi` 与类型。
- Tests：Content 定向测试（跨 Workspace 拒绝）、DAM outbox payload 契约测试、前端静态回归断言、真实容器 Cookie/Chromium 验收。
- 明确不做：不新增 Alembic 迁移、不改 schema、不新增请求层/状态库/审批账本/provider 耦合、不引入新中间件或第二套链路。
