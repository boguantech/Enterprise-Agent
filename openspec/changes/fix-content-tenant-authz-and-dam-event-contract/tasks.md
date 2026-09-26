> 顺序纪律：文档先行 → 代码接线 → 测试补全 → 真实容器验收。禁止新增迁移/schema/中间件/第二套链路；禁止用 mock/stub/静态 fixture 作为通过证据。

## 1. 文档先行

- [x] 1.1 建立本 change 的 proposal/design/tasks 与 spec delta（`content-tenant-write-authz` 新增，`dam-content-integration-provider` 修改）
- [x] 1.2 在 `verification-evidence.md` 记录真实复现命令与输出（跨 Workspace 201/204、Docker 重启后 Exited）

## 2. Content 写路由租户授权（CRITICAL）

- [x] 2.1 `POST/GET/PATCH/DELETE /strategy-units` 接入 `ensure_scope_access` + `enforce_request_workspace_id`（证据：`apps/api/content/app/api/strategy_units.py`）
- [x] 2.2 `strategy-units/{id}/knowledge-links|asset-links` 写与读按 strategy unit 归属授权（证据：`apps/api/content/app/api/strategy_unit_links.py`）
- [x] 2.3 `PATCH /topic-plans/{id}/rating`、`DELETE /topic-plans/{id}`、`GET /topic-plans/{id}` 按 plan 归属授权（证据：`apps/api/content/app/api/topic_plans.py`）
- [x] 2.4 `apps/script-writer/suggest-topic`、`apps/script-writer/generate/stream` 按 offer 归属授权（证据：`apps/api/content/app/api/apps.py`）

## 3. DAM 事件契约与 worker 自愈（HIGH）

- [x] 3.1 `media.tags_changed` 两处 outbox payload 补全信封与结构化 `source_tags_snapshot`；信封单点化到 `_lifecycle_event()`（证据：`apps/api-dam/routers/media.py`）
- [x] 3.2 `run_integration_outbox_worker` 主循环异常兜底，单次异常不终止进程（证据：`apps/api-dam/workers/run_integration_outbox_worker.py`）
- [x] 3.3 Compose 常驻服务补 `restart: unless-stopped`，DB/一次性迁移保持 `"no"`（证据：`docker-compose.yml`）

## 4. 前端真实事实（HIGH）

- [x] 4.1 删除 `dam/videos` 伪造"AI 抽帧 4 帧已就绪"块
- [x] 4.2 `dam/audits` 支持 `finished_video` 类型与 Tab 归属
- [x] 4.3 `dam/scripts` 从真实 `metadata` 读取字段，缺失显示"未提供"
- [x] 4.4 修复 `frontend/tests/video-real-e2e.spec.ts` 的类型错误与两处失效选择器（原文案/`审核` 按钮已不存在）

## 5. 测试补全

- [x] 5.1 Content 跨 Workspace 拒绝回归测试（strategy-units / topic-plans / script-writer）（证据：`apps/api/content/tests/test_tenant_write_authz.py`，已证伪：回滚修复后 201 复现）
- [x] 5.2 DAM `media.tags_changed` payload 契约测试（证据：`apps/api-dam/tests/test_media_lifecycle_envelope.py`）
- [x] 5.3 前端静态回归断言（证据：`frontend/tests/dam-real-facts-static.test.mjs`，回滚修复后 6/6 失败）

## 6. 真实容器验收

- [x] 6.1 真实 Cookie 回归：同 Workspace 正向写成功（201/204），跨 Workspace 写/删 403（证据：`verification-evidence.md` 第 1 节）
- [x] 6.2 DAM outbox：真实写入 `media.tags_changed` 并由 worker 投递成功（`delivered`，`attempt_count=1`，无 `dead_letter`）
- [x] 6.3 `docker compose up -d` 健康检查全绿（8/8 healthy）+ `openspec validate --strict` 通过
- [x] 6.4 Chromium 点击验收关键用户流程：API key 配置 / 角色权限加载 / 导入商品 / 脚本生成 **4/5 全绿**；企业信息生图创建路径真实通过（真实 `POST /api/v1/image-jobs` 落库），其 lineage/history 断言因验收规格与产品面漂移未复现，**未记为通过**（见 `verification-evidence.md` 第 6、7 节）
- [x] 6.5 运行时新发现 HIGH：`PATCH /media/{id}/tags` 提交后 500（`MissingGreenlet`），复用同文件既有 `selectinload` 模式修复并真实复验为 200（见 `verification-evidence.md` 第 3 节）

## 7. 文档同步

- [x] 7.1 更新 `verification-evidence.md`（真实命令与输出）；handover 与验收矩阵以本文件为事实来源同步
- [x] 7.2 记录未实施项与残余风险（迁移类、配置默认值类）到 `verification-evidence.md` 第 9 节
- [x] 7.3 记录本轮新发现但未实施项：Content 测试缺少 `tests/conftest.py` 导致测试绑定到环境 `DATABASE_URL`（含 `table.create()` 污染真实库）
- [x] 7.4 对齐失效的 Chromium 验收规格（retired Oransim/日志/版本 Tab、`Content 角色` select、商品向导三步与按钮文案）；已删除产品能力对应的用例，未以改绿方式掩盖
