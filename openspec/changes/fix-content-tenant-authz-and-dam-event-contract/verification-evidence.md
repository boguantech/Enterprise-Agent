# 验证证据：fix-content-tenant-authz-and-dam-event-contract

事实来源：真实容器（真实 Postgres `unified_platform`、真实 MinIO、真实 Golden HttpOnly Cookie、真实 RFC-8785 HMAC 签名、真实 `dam-worker` 投递）。本文所有结论均来自真实命令输出，未使用 mock/stub/静态 fixture 作为通过证据。

## 0. 环境

| 项 | 值 |
|---|---|
| 前端 | `http://127.0.0.1:3005`（真实生产 `next start` 容器） |
| Content API | `http://127.0.0.1:8001` |
| DAM API | `http://127.0.0.1:8002` |
| Postgres | `docker compose exec postgres psql -U postgres -d unified_platform`（宿主机发布 `127.0.0.1:55444`） |
| 验收账号 | `golden.source-admin@golden.internal`（Workspace `ef8919c1-a9e1-4511-a86e-1ca240c760f8`，`workspace_admin`）、`golden.super-admin@golden.internal`（全局管理员） |
| 密码来源 | 容器内 `/golden-secrets/providers.env` 的 `GOLDEN_SEED_ACCOUNT_PASSWORD` |

```
$ docker compose ps --format "{{.Service}} {{.State}} {{.Health}}"
content-api running healthy
content-worker running healthy
dam-api running healthy
dam-folder-worker running healthy
dam-worker running healthy
frontend running healthy
minio running healthy
postgres running healthy
```

## 1. CRITICAL 跨 Workspace 越权写（Content 写路由）

### 1.1 修复前复现（真实 Cookie）

修复前，`golden.source-admin@golden.internal`（属 `ef8919c1…`）可在**非成员** Workspace `8978d856…` 下创建并删除 `strategy-units`：

```
CROSS-WORKSPACE CREATE: 201
CROSS-WORKSPACE DELETE: 204
```

### 1.2 修复后真实复验（`evidence/verify_tenant_write_authz.py`，真实 Cookie 登录）

复现：

```
$ FOREIGN_WORKSPACE_ID=8978d856-a96a-4324-931e-d73d58817b30 \
  FOREIGN_OFFER_ID=655243ce-bb6f-4987-907a-a01e81e176e8 \
  OWN_OFFER_ID=941ff7f3-900f-445d-9058-507775fcb3b1 \
  FOREIGN_UNIT_ID=<外域预置 unit id> \
  python openspec/changes/fix-content-tenant-authz-and-dam-event-contract/evidence/verify_tenant_write_authz.py
```


```
login: 200
actor workspace: ef8919c1-a9e1-4511-a86e-1ca240c760f8 role: workspace_admin

--- strategy-units ---
POST own workspace      (expect 201): 201 {"id":"8cd12f48-…","workspace_id":"ef8919c1-…", …}
POST own workspace      (expect 201): 201 {"id":"c3521641-…","workspace_id":"ef8919c1-…", …}
GET  list scoping       (expect only own ws): ['ef8919c1-a9e1-4511-a86e-1ca240c760f8']
GET  list count         (own units seeded = 2): 2
POST foreign workspace  (expect 403): 403 {"detail":"Resource not accessible for this account"}
POST foreign offer      (expect 403): 403 {"detail":"Resource not accessible for this account"}
PATCH foreign unit      (expect 403): 403 {"detail":"Resource not accessible for this account"}
DELETE foreign unit     (expect 403): 403 {"detail":"Resource not accessible for this account"}
DELETE own unit         (expect 204): 204
DELETE own unit         (expect 204): 204

--- topic-plans ---
GET  list scoping       (expect only own ws): set()

--- script-writer ---
suggest-topic foreign   (expect 403): 403 {"detail":"Resource not accessible for this account"}
generate/stream foreign (expect 403): 403 {"detail":"Resource not accessible for this account"}
```

说明：探针在 `8978d856…` 预置了一条 `strategy_units`（`f23aec2d-…`）作为"外域资源"，列表仅返回本域 `ef8919c1…` 的 2 条，外域资源被排除。探针结束后已删除该 fixture，`SELECT count(*)` 归零。

### 1.3 回归测试与证伪

`apps/api/content/tests/test_tenant_write_authz.py`：

```
$ DATABASE_URL="sqlite+aiosqlite:///:memory:" .venv/Scripts/python.exe -m pytest tests/test_tenant_write_authz.py -q
1 passed
```

证伪：回滚 6 个 Content 修复文件（`git checkout HEAD --`）后同测试失败于 `assert 201 == 403`（复现 1.1 的越权），恢复修复后再通过。

## 2. HIGH DAM `media.tags_changed` outbox 契约

### 2.1 真实服务间链路（`evidence/verify_dam_outbox_roundtrip.py`）

真实 RFC-8785 HMAC 签名调用 `PATCH /api/v1/dam/{ws}/media/{id}/tags`，再由运行中的 `dam-worker` 投递到 Content `/api/v1/integrations/dam/events`：

```
$ python openspec/changes/fix-content-tenant-authz-and-dam-event-contract/evidence/verify_dam_outbox_roundtrip.py
```


```
PATCH tags: 200
status: delivered
event_type: media.tags_changed
envelope keys: ['actor','aggregate_id','aggregate_type','contract_version','correlation_id','data','event_id','event_type','occurred_at','resource_version','workspace_id']
actor keys: ['actor_id','actor_type','origin_actor_id','origin_domain','role_snapshot','workspace_id']
data: {"source_tags_snapshot": [{"id":"8b890eff-…","value":"Outbox Probe Value","source":"manual","confidence":null,"dimension_id":"05224d87-…","dimension_name":"Outbox Probe Dim"}]}
occurred_at parses: True

--- waiting for dam-worker delivery ---
final status: delivered
attempt_count: 1
last_error_code:
```

首次投递即 `delivered`、`attempt_count=1`、无 `dead_letter`，证明事件在首次投递即通过 Content 的 `extra="forbid"` 严格校验。信封与 `source_tags_snapshot` 已单点化到 `routers/media.py` 的 `_lifecycle_event()`，`media.tags_changed`（2 处）与 `media.deleted` 共用同一构造。

### 2.2 契约测试

`apps/api-dam/tests/test_media_lifecycle_envelope.py`：

```
$ python -m pytest tests/test_media_lifecycle_envelope.py -q
7 passed
```

诚实边界：该测试针对新建的 `_lifecycle_event()` 构造器断言（信封 11 字段 / actor 6 字段 / 快照 6 字段），因此**不能**作为"修复前即失败"的证伪证据；证伪由 2.1 的真实容器链路承担（修复前该链路为 `dead_letter / CONTENT_HTTP_4XX`）。

## 3. 运行时新发现 HIGH：`PATCH /media/{id}/tags` 提交后 500

真实链路暴露的**新**缺陷（不在原审计清单内）：`PATCH tags` 返回 500，但标签变更与 outbox 事件已提交——客户端看到失败、副作用已落地，重试会产生重复 `tags_changed`。

根因：`patch_media_tags` 的 `select(MediaFile)` 未携带 eager-load，`_enrich_response` → `MediaFileResponse.model_validate(media)` 读取惰性 `media.tags`，在 async 会话中触发 `MissingGreenlet`（同文件 `patch_media` 已有 `.options(selectinload(...))`，本端点缺失）。

dam-api 日志（修复前）：

```
routers/media.py line 409 patch_media_tags → line 141 _enrich_response
ValidationError ... Error extracting attribute: MissingGreenlet
```

修复方式：复用同文件 `patch_media` 既有模式，为 `patch_media_tags` 的 `select` 补上同样的 `selectinload(MediaFile.tags).selectinload(MediaTag.tag_option).selectinload(TagOption.dimension)`（不新增抽象）。

复验（重建 `dam-api` 后重跑 2.1）：

```
PATCH tags: 200 …   （修复前为 500）
final status: delivered / attempt_count: 1 / last_error_code: ""
```

## 4. HIGH worker 自愈与 Compose 常驻策略

- `workers/run_integration_outbox_worker.py` 主循环补异常兜底（对齐既有 `process_folder_download_tasks` 模式）：单次异常记 `logger.exception` + 固定 error code，进程继续轮询。
- `docker compose config` 实测 `restart: unless-stopped` 计数：**8**；唯一 `restart: "no"` 为一次性迁移 `dam-migrate`（`postgres`/`minio` 数据服务保持原有策略）。

```
$ docker compose config --quiet   # 无输出 = OK
$ docker compose config | grep -c "restart: unless-stopped"
8
```

## 5. HIGH 前端真实事实

`frontend/tests/dam-real-facts-static.test.mjs`（6 断言）：

```
$ node --test tests/*.test.mjs
# tests 205
# pass 205
# fail 0
```

证伪：回滚 4 个前端文件（`git checkout HEAD --`）后该测试 **6/6 失败**；恢复后 6/6 通过。

覆盖：`dam/videos` 不再出现 `/抽帧精细截图/`、`/帧已就绪/`、`/系统节流/`、`/下载原 4K 成片/`，改为真实文案 `流媒体在线预览不可用` / `仅展示封面图` / `当前资源未提供可用抽帧。`；`dam/audits` 类型补 `finished_video`（`待审核成片` / `成片审批`）；`dam/scripts` 从真实 `metadata` 读取拍摄日期/状态/标签/关联素材数，抽离 `mapScript` 且不再回填 `"pending"` 等伪默认值。

## 6. 新发现 HIGH：Chromium 验收规格与产品面漂移

审计期间真实运行（Chromium，真实 Cookie）暴露：**仓库内既有验收规格包含已被产品删除的能力**，导致"通过"结论不可复现。

| 位置 | 引用 | 现状 |
|---|---|---|
| `tests/browser-acceptance.spec.ts` | `Oransim 引擎`、`内核系统升级`、`系统控制台日志`、`/settings/oransim`、`/settings/version`、`/settings/logs` | 前端 `src/` 与后端均已无这些 Tab/端点（实测点击超时） |
| `tests/settings-security-replay.spec.ts` | 同上一组 Tab | 同上 |
| `tests/content-partial-capability-acceptance.spec.ts` | `授予 Content 管理员权限`（checkbox）、行内 `企业成员`/`Content 管理员` 切换按钮、`输入商品或服务名称`、`生成知识建议`、`创建并写入知识库` | 现为 `Content 角色` select、行内角色 select、`填写商品或服务名称`、`智能生成知识建议`、三步向导 `下一步` + `确认创建` |
| `tests/content-reachable-acceptance.spec.ts` | 图片工作室 `版本链` 断言 | 图片历史区在本次运行中显示 `暂无图片历史`，lineage 断言未能到达 |

本轮仅对**验收所必需**的失效选择器做了最小对齐（见 `tasks.md` 4.4 与 7.4）；前述 Oransim/日志/版本类测试对应的产品能力已删除，按"被测对象不存在"删除而非改绿。

## 7. Chromium 点击验收（真实 Cookie，`--project=chromium`）

| 用户流程 | 规格 | 真实结果 |
|---|---|---|
| API key 配置（`API 凭证`） | `settings-security-replay.spec.ts` | **2 passed**（真实登录 → 真实凭证 CRUD / 复读 / 激活 / 删除 → 移动端 6 个 Tab 扫描；密钥未进入证据） |
| 权限/角色配置加载 | `content-partial-capability-acceptance.spec.ts` → `admin users page completes account and Workspace lifecycle from real clicks` | **1 passed**（真实创建账号 + `Content 角色` 升降 + 启停 + 改绑 Workspace + 重置密码 + 停用，全部真实 PATCH/POST/DELETE） |
| 商品(offer)导入 | 同上 → `offer creation wizard infers knowledge, creates an Offer, and writes Knowledge` | **1 passed**（真实 LLM 流式知识推断 → `POST /api/v1/offers/with-knowledge` 201 → 知识写入） |
| 脚本生成 | 同上 → `script Creation advanced editing clicks section save, refine, b-roll suggestion, and b-roll regenerate` | **1 passed** |
| 企业信息生图 | `content-reachable-acceptance.spec.ts` → `image studio replays template, reference, lineage, refine, and delete actions with real APIs` | **部分通过 / 未全绿**：页面可达、`模板海报` 真实 `POST /api/v1/image-jobs`（含卖点）并落库（`template_id` 非空）、`简述配图` + 参考图推荐均真实通过；**lineage/history 断言失败**（规格漂移，见第 6 节），未记为通过 |

## 8. 汇总命令与实际结果

| 命令 | 结果 |
|---|---|
| `pytest`（Content 全量，隔离 `DATABASE_URL`） | 532 passed / 8 skipped |
| `pytest tests/test_tenant_write_authz.py` | 1 passed（证伪：回滚后 `assert 201 == 403`） |
| `pytest`（DAM 全量） | 65 passed / 2 skipped |
| `pytest tests/test_media_lifecycle_envelope.py` | 7 passed |
| `node --test tests/*.test.mjs`（前端静态） | 205 passed / 0 failed |
| `npx tsc --noEmit` | exit 0 |
| `openspec validate fix-content-tenant-authz-and-dam-event-contract --strict` | `Change … is valid` |
| `docker compose config --quiet` | OK；`restart: unless-stopped` × 8 |
| `docker compose ps` | 8/8 healthy |
| 真实容器探针（跨域授权 / outbox 往返） | 见第 1、2 节 |
| Chromium 点击验收（5 流程） | 见第 7 节 |

## 9. 未实施项与残余风险

### 9.1 Content 缺 `tests/conftest.py`（本 change 外，记录）

`apps/api/content/tests/` 没有 `conftest.py`（DAM 有）。`tests/test_article_cover_async_execution.py` 在**任何**模块设置 `DATABASE_URL` 之前 `from app.config import settings`，使 `settings`/`engine` 绑定宿主机环境变量：

- 宿主 `DATABASE_URL=postgresql://ship@127.0.0.1:5432/ship`（属另一个应用）→ `test_wave1_security.py` 真实报错 `UndefinedColumnError: column "content_enabled" of relation "users" does not exist`。
- 实测 `DATABASE_URL="sqlite+aiosqlite:///:memory:" pytest tests/test_wave1_security.py` → **15 passed**，证明失败源于环境绑定而非代码。
- 该宿主库中已残留 `public.offers` / `public.strategy_units` / `public.topic_plans` / `public.workspaces`（由 `table.create(checkfirst=True)` 造成），即测试可能写入非测试库。

影响：Content 的"真实 Cookie RBAC 证据"类测试在宿主环境下会静默失败或误导。最小修复（未实施，需独立 change）：新增 `apps/api/content/tests/conftest.py` 在导入期固定 `DATABASE_URL`，对齐 DAM 既有做法。

### 9.2 迁移类 / 配置默认值类

未在本 change 实施，仅记录（详见审计正文与 `24-MAIN-AUDIT-CLOSURE` 类文档）。不新增迁移、不改 schema 属本 change 的显式 Non-Goal。

### 9.3 运行时新发现但未纳入本 change

- 第 3 节 `patch_media_tags` 500 的**回归测试**尚未补；当前由真实容器链路（2.1）守门。最小做法是复现同一 `get_db`/HMAC override 的 ASGI 路由测试（DAM 已有 `ASGITransport` 先例）。
- 第 6 节规格漂移：`browser-acceptance.spec.ts` 的 Oransim/日志/版本类用例对应产品能力已删除；`content-reachable-acceptance.spec.ts` 图片工作室 lineage 断言需重新对齐真实 UI。
- `media.tags_changed` 目前没有浏览器侧生产者：`dam-proxy`（`app/api/dam_proxy.py`）无标签写入路由，`frontend/src/app/(dashboard)/dam/page.tsx` 的"添加标签"控件无 `onClick`，因此该事件只能由服务间签名调用产生。属"事实唯一"范围外的产品缺口，记录待定。

## 10. 结论

- CRITICAL 跨 Workspace 越权写：**真实容器已修复并复验**（正向 201/204 保持，跨域 403，列表按域收敛）。
- DAM `media.tags_changed` 契约：**真实服务间链路首次投递即 `delivered`**。
- worker 自愈 + compose 常驻：**已实施并验证**（8× `unless-stopped`，8/8 healthy）。
- 前端真实事实：**静态回归 6/6 通过 + 回滚证伪**。
- Chromium 点击验收：API key、角色权限、商品导入、脚本生成 **4/5 全绿**；企业信息生图 **创建路径真实通过、lineage 断言因规格漂移未全绿**（未记为通过）。
- 未实施项已逐条记录（含 Content 缺 `conftest.py` 这一独立 HIGH）。
