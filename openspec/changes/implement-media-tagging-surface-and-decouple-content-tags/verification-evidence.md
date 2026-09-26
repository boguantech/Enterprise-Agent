# 验证证据：implement-media-tagging-surface-and-decouple-content-tags

事实来源：真实容器（真实 Postgres/MinIO、真实 Golden HttpOnly Cookie、真实 HMAC 签名、真实 `dam-worker`/`content-worker`）。本文结论均来自真实命令输出。

## 0. 环境

8/8 healthy（`docker compose ps`）；`openspec validate <change> --strict` → valid（见第 7 节）。

## 1. Content 停止拷贝 DAM 标签（HIGH 语义漂移）

代码事实（修前）：`asset_service.py::_initial_dam_tags` 把 DAM 维度标签与 `custom_tags` **整体拷入** `assets.tags_json`，`_refresh_dam_asset_source` 只刷新版本/可用性、**从不刷新标签**，且 Content 侧无 `media.tags_changed` 消费者 → 快照永久陈旧。

修复：删除 `_initial_dam_tags`；软引用 `tags_json=None`、`parse_status="pending"`；`_dam_media_source_projection` 与 `apply_dam_media_lifecycle` 移除 `source_tags_snapshot`/`custom_tags_snapshot`（Content 不再保存 DAM 标签副本）；DAM 引用素材改由 **Content 自己的流水线** 打标（`run_parse` 新增 `source_domain=="dam"` 分支：经既有 D-05 短时访问落临时文件 → 既有 metadata/slice/`_auto_tag` → `finally` 删除临时文件；不落 Content 存储、不生成缩略图）。

测试：

```
$ pytest -q            # apps/api/content，conftest 固定 sqlite
532 passed, 8 skipped
```

## 2. Content `tests/conftest.py`（HIGH 测试隔离）

新增 `apps/api/content/tests/conftest.py`（导入期固定 `DATABASE_URL=sqlite+aiosqlite:///:memory:`），对齐 DAM 既有做法。

修复前该文件缺失时，`test_article_cover_async_execution.py` 抢先 `from app.config import settings`，使 engine 绑定宿主 `postgresql://ship@127.0.0.1:5432/ship`，`test_wave1_security.py` 真实报 `UndefinedColumnError: users.content_enabled`。

```
$ pytest tests/test_wave1_security.py -q      # 不显式设置 DATABASE_URL
15 passed in 4.65s
```

## 3. DAM 标签浏览器写面（HIGH 能力不可达）

新增：DAM `GET/POST /media/{id}/ai-tags[/retry]`；DAM `PATCH /media/{id}/tags` 与 `PATCH /media/{id}` 的响应从内部形态（含 `storage_key`/预签名 URL）改为既有 D-03 契约投影 `contract_ok(_contract_media_response(...))`，删除已无引用的 `_enrich_response`；Content `dam_proxy` 新增 9 条路由（标签写入、AI 状态读、重跑、维度/选项 CRUD），`DamContractClient` 补齐对应签名调用。

真实验收（`evidence/verify_media_tagging_surface.py`，真实 Cookie → `dam-proxy` → 签名 DAM）：

```
--- 1. AI tagging status is readable through the proxy ---
GET  ai-tags: 200 {"data":{"media_file_id":"...","status":"failed","attempts":3,"error":"VISUAL_TAGGING_PROBE_FAILURE"}}
POST ai-tags/retry  (expect 200, status pending): 200 {"data":{...,"status":"pending","attempts":0,"error":""}}
db ai_tag_status: pending

--- 2. Tag catalog maintenance through the proxy ---
POST tag-dimensions (expect 201): 201 {"data":{"id":"...","name":"probe-dim-...","options":[{...}]}}
POST dimension option (expect 201): 201 {"data":{"id":"...","value":"probe-option-2"}}
PATCH dimension (expect 200): 200 {"data":{...,"ai_prompt":"probe prompt",...}}

--- 3. Manual tag write through the proxy ---
PATCH media tags (expect 200): 200 {"data":{...}}
persisted tag values: ['probe-option']
storage_key leaked: False
GET  media (read-back): 200
read-back tag values: ['probe-option']
```

`PATCH dimension` 需要 `dam_admin`，`POST` 需要 `dam_editor`——真实角色边界由 DAM 强制。

## 4. Content 自打标（真实源对象）

探针在 DAM bucket 上传真实 1×1 PNG，再走 `POST /api/v1/assets/dam-references`：

```
upload probe object: {'storage_key': 'probe/tag-surface.png', 'etag': 'a47b360f...', 'size': 68}
POST assets/dam-references (expect 201): 201
content asset tags_json: null                         <- 不再镜像 DAM 标签（DAM 侧此时有 'probe-option'）
content asset parse_status: pending
asset.parse task rows: 1
source metadata keys: etag,domain,checksum,updated_at,resource_id,availability,source_deleted,resource_version
waiting for the existing asset.parse worker to finish...
content asset parse_status after worker: failed
content asset tags_json after worker: null
content asset confidence: NULL
processing job error: All connection attempts failed
```

结论：
- **解耦成立**：Content 的 `tags_json` 为 `null`，来源元数据不含任何标签快照键；即使 DAM 侧已有标签也不被引用。
- **自打标链路成立**：worker 领取 `asset.parse` → 走 DAM 分支 → D-05 短时访问 + 真实对象下载成功（否则错误码为 `SOURCE_FILE_UNRETRIEVABLE`，而不是 provider 连接错误）→ 进入 `_auto_tag` → 因 **provider 不可达** 诚实失败（`parse_status=failed`，未伪造标签）。
- 该失败属外部依赖/配置问题，见 `evidence/tech-debt-candidates.md` C-01/C-02。

## 5. Chromium 点击验收（真实 Cookie，chromium）

`frontend/tests/dam-media-tagging-acceptance.spec.ts`：

```
$ npx playwright test dam-media-tagging-acceptance.spec.ts --config=tests/playwright.config.ts --project=chromium
1 passed (4.7s)
```

覆盖：真实登录 → `/dam` → 网格视图 → 打开素材详情 → `AI 智能打标` Tab → 真实打标状态标签渲染 → 打开标签选择（真实目录加载）→ 选中选项 → 保存 → toast「素材标签已保存。」→ 标签回显。

DB 复核（点击流程真实落库）：

```
        title         | source | tag_text |     option_value      |     dimension
----------------------+--------+----------+-----------------------+--------------------
 acceptance-tag-media | manual |          | acceptance-tag-option | acceptance-tag-dim
```

探针数据已全部清理（`leftover_media=0 leftover_dims=0 leftover_opts=0 leftover_assets=0`）。

## 6. 测试与静态门禁

| 命令 | 结果 |
|---|---|
| `pytest -q`（Content 全量） | 532 passed / 8 skipped |
| `pytest tests/test_wave1_security.py -q` | 15 passed（无需手动设 DATABASE_URL） |
| `pytest -q`（DAM 全量） | 66 passed / 2 skipped |
| `pytest tests/test_media_tags_route.py -q` | 1 passed（真实路由 + 真实 ORM） |
| `pytest tests/test_dam_proxy_routes.py -q` | 2 passed（含新增 9 条代理路由注册断言） |
| `node --test tests/*.test.mjs` | 207 passed / 0 failed |
| `npx tsc --noEmit` | OK |
| `openspec validate <change> --strict` | valid |
| `docker compose config --quiet` | OK |

### 6.1 `patch_media_tags` 回归测试的证伪

`tests/test_media_tags_route.py` 用真实 async SQLAlchemy 会话 + 真实路由驱动 `PATCH /media/{id}/tags`，并同时锁定"契约投影不外泄 `storage_key`/`preview_url`"。

证伪（临时移除该端点的 `selectinload` 选项后重跑）：

```
ERROR main:main.py:162 unhandled DAM exception ... error_type=MissingGreenlet
FAILED tests/test_media_tags_route.py::test_tag_write_returns_the_committed_projection_without_a_lazy_load_failure
```

恢复后 1 passed。即该测试确实锁死了"提交后序列化失败 → 客户端 500 但副作用已落地"这一缺陷类。

### 6.2 测试失败原因说明（诚实边界）

首版测试曾在**新建会话**里复用 `media` 对象导致恒 500——根因是 identity map 中已存在的对象不会被带 options 的 `SELECT` 重新加载。改为"每请求一个新会话"（与生产 `get_db` 一致）后通过；这不是产品缺陷，已在该测试注释中写明。

## 7. 新发现且已收口的缺陷（审计副产品）

### 7.1 事件契约缺失（已按用户决策"不补"收口）

`workers/process_ai_tagging.py::_persist_ai_tags` 落库 AI 标签时**不发** `media.tags_changed`；经分析，Content 不消费 DAM 标签（第 1 节），补发只会制造无消费者的事实，故按决策不补，记录于本节。

### 7.2 探针污染共享数据（已修复 + 环境已修复）

`fix-content-tenant-authz-and-dam-event-contract/evidence/verify_dam_outbox_roundtrip.py` 早期版本在 cleanup 中删除了**共享的 Golden Seed DAM 投影行**（`dam.workspaces`/`dam.users`/`dam.workspace_members` 用的是绑定 ID 且种子为 `ON CONFLICT DO NOTHING`），导致后续所有 golden actor 在 DAM 侧收到 `ACTOR_NOT_AUTHORIZED`。

处置：
- 该探针 cleanup 已改为只删除探针自有行，并写明原因。
- 环境已按 `golden_seed.py::_seed_dam_projection` 的**同一确定性公式**（`uuid5(NAMESPACE_URL, "golden-dam-workspace:{ws}")` / `"golden-dam-actor:{user}"` / `"golden-dam-membership:{actor}:{ws}"`）用仅 INSERT 的脚本恢复：`evidence/repair_golden_dam_projection.py`。
- 复核：`dam_workspace_id=ebb37162-141d-59dd-8ca2-3533bbfecbdf`、`dam_actor_id=ded73dd5-1f4a-546a-b9eb-7c266ddb038a`，与 Content 侧绑定一致，后续验收全部通过。

### 7.3 本 change 探针的 FK 顺序缺陷（已修复）

`dam.media_files.upload_task_id` 与 `dam.upload_tasks.media_file_id` 互为外键（环）。探针 cleanup 原先按单向顺序删除会被 FK 阻断并**中断后续语句**（psql 单事务），造成残留。已改为"先置 `upload_task_id=NULL`，再删两侧"，并在第 4 节流程中显式覆盖 `asset_processing_jobs`。

## 8. 未实施项与残余风险

| 项 | 说明 |
|---|---|
| 视觉 provider 配置（C-01/C-02） | `asset_tagging` 场景绑定纯文本 provider 且容器出网失败 → Content 对 DAM 引用的自打标**当前必然失败**（诚实失败，不伪造）。需配置决策。 |
| 前端接线异常清单（W4–W16） | 见 `evidence/frontend-wiring-audit.md`，本轮未实施。 |
| 迁移/配置候选（M-01 等） | 见 `evidence/tech-debt-candidates.md`，本轮未实施。 |
| `content-reachable-acceptance.spec.ts` 图片工作室 lineage 断言 | 仍与真实 UI 漂移（`版本链` 断言未复现）；本轮未改。 |
| DAM 引用素材在打标完成前 `tags_json` 为空 | 设计结果（不再用 DAM 标签填充）；b-roll/风格匹配在打标完成前对该素材信号为空。 |

## 9. 观察到的并行变更（非本 change，未修复）

验收收尾时发现工作树在**本 change 编辑之后**被另一组改动更新（`app/models/user.py` 18:36、`app/application/workspace_binding_service.py` 18:34，均为本地时间，晚于本 change 的 `asset_service.py` 18:12）：

- `User.content_enabled` 列被移除，`content_role` 增加 `'none'` 取值（`models/user.py:24,39`）。
- 该重构**尚未完成**：`workspace_binding_service.py:34` 的 `WorkspaceSplitCandidate` 仍声明 `content_enabled: bool`，但 `:95` 已改为读 `user.content_role` → `AttributeError: 'WorkspaceSplitCandidate' object has no attribute 'content_role'`。
- 5 个测试文件仍构造/读取已移除字段（`test_assistant_pi_runtime_memory` 1 处、`test_dam_identity_bindings` 2 处、`test_mcp_production_auth` 3 处、`test_wave1_security` 1 处、`test_workspace_binding_service` 6 处）。

影响：Content 全量 `pytest -q` 为 **14 failed / 519 passed / 8 skipped**，14 条失败全部落在上述 5 个文件；本 change 自己新增/修改的测试（`test_tenant_write_authz.py`、`test_dam_proxy_routes.py`、`test_dam_media_integration.py`）在适配新模型（去掉 `content_enabled=`）后 **9 passed**，DAM 侧 **8 passed**。

最小修复方向（属于该重构，不在本 change 内）：给 `WorkspaceSplitCandidate` 补 `content_role` 字段（或让 `:95` 读回该 dataclass 实际拥有的字段），并把 5 个测试文件同步到新模型。

## 10. 结论

- Content 对 DAM 标签的二次维护（语义漂移根因）**已消除**，并以真实容器证明不再镜像。
- DAM 标签能力（人工改标签、目录维护、AI 状态/重跑）**浏览器全链路可达**：API 级真实签名验收 + Chromium 点击验收 + DB 落库复核。
- Content 对 DAM 引用的自打标链路**已接通**（当时的失败被误判为 provider 配置问题；真实原因与修复见第 11.1 节，第二轮已跑通）。
- Content 测试隔离缺陷（绑定宿主库）**已修复**并复验。

## 11. 追加修复（2026-09-14 第二轮决策）

### 11.1 D-05 短时访问按受众分别签名（原"A 场景"）

**更正上一版结论**：Content 自打标此前失败并非"模型不支持视觉"，也不是"容器出网失败"。实测：容器内对 `deepseek-flash@api.deepseek.com` 发带图请求 → `VISION CALL OK`；`api.deepseek.com -> 401`（可达）。真实原因是 **DAM 的 `get_download_url` 固定用 `STORAGE_PUBLIC_ENDPOINT=http://localhost:9000` 签名**，而 Content 在容器内服务端拉取该 URL 必然 `ConnectError`（容器内 `localhost:9000` 无服务；`minio:9000` 才通）。SigV4 把 `Host` 纳入签名，故不能改主机名。

修复（按受众分别签名）：

- DAM `oss_client.get_download_url(..., public: bool)`；`GET /media/{id}/download?audience=browser|service`（默认 `browser`）。
- Content `DamContractClient.get_media_download(..., audience)`；`AssetService.get_dam_media_access` 固定传 `service`（服务端消费方）。
- `videos/{id}/download` 未加 `audience`：目前无服务端消费方，不提前扩展。

### 11.2 解析步骤覆盖 `metadata_json` 导致来源身份被抹掉（真实容器发现）

`run_parse` 的 Step 1 用提取结果**整体替换** `metadata_json`。对 DAM 引用而言该文档同时承载来源身份（`source`: 身份/版本/可用性），被覆盖后 `get_dam_media_access` 报 `SOURCE_UNAVAILABLE` → `GET /assets/{id}/file` 409。

修复：DAM 引用解析时合并而非替换（保留 `source` 块）。回归测试 `tests/test_dam_media_integration.py::test_dam_reference_parse_preserves_the_source_provenance_block`，**已证伪**（回退修复后 `KeyError: 'source'`）。

### 11.3 模型目录从代码移入 `system_settings`（含 B1–B4）

删除代码内三张模型表（`_BUILTIN_RECOMMENDED_MODEL_RULES`、`_STATIC_MODELS`、`_NON_CHAT_MODEL_PREFIXES`），改由 `system_settings` 承载：`llm.model_recommendation_rules` / `llm.static_model_fallbacks` / `llm.non_chat_model_prefixes`。未配置时代码不持有意见（不过滤、不伪造回退目录、取 provider 目录首项）。

另修：`image_service` 静默回退 `or "gpt-4o-mini"` → 无 `model_name` 即走既有空态；`media_providers` 静态 TTS 模型目录 → 空；适配器默认型号（`google_image` / `google_veo.generate_image` / `openai_compatible` TTS）→ 未配置即显式失败。

测试：`tests/test_llm_model_catalog_policy.py`（6 项：无配置=无意见、规则顺序、策略解析与坏值忽略、按配置过滤、无 introspection 时 503）。

### 11.4 第二轮真实容器复验

```
--- 4. Content no longer mirrors DAM tags ---
content asset tags_json: null
content asset parse_status: pending
asset.parse task rows: 1
source metadata keys: etag,domain,checksum,updated_at,resource_id,availability,source_deleted,resource_version
waiting for the existing asset.parse worker to finish...
content asset parse_status after worker: done
content asset tags_json after worker: {"usage": [], "subject": [], "scenario": [], "channel_fit": [], "content_form": [], "campaign_type": [], "selling_point": []}
content asset confidence: 0.05
processing job error:
source metadata after worker: etag,domain,checksum,updated_at,resource_id,availability,source_deleted,resource_version

--- 5. Server-side DAM source proxy (pre-existing path) ---
GET  assets/{id}/file: 200 image/png 68 bytes
```

结论：Content 对 DAM 引用的自打标**已真实跑通**（`parse_status=done`、真实 `tags_json` 与 `confidence`、无错误），来源身份在解析后仍完整；既有 `assets/{id}/file` 服务端代理从 409/502 恢复为 200。1×1 探针图返回空标签集是诚实结果（画面无内容）。

### 11.5 门禁（第二轮）

| 命令 | 结果 |
|---|---|
| `pytest -q`（Content 全量） | 549 passed / 8 skipped |
| `pytest -q`（DAM 全量） | 66 passed / 2 skipped |
| `node --test tests/*.test.mjs` | 212 passed / 0 failed |
| `npx tsc --noEmit` | OK |
| `openspec validate --strict`（两 change） | 均 valid |
| `docker compose ps` | 8/8 healthy |

## 12. 同类项收口（2026-09-14 第三轮决策）

### 12.1 K1 `_is_image_model_name` 外部化

新增 `llm.image_model_prefixes`（与 `llm.non_chat_model_prefixes` 同一族）。`_is_image_model_name(model, prefixes)` 只按运维声明的家族判定；**未配置时返回 False**，即不再按名字静默跳过任何模型的对话探测。测试：`tests/test_llm_model_catalog_policy.py::test_image_model_prefixes_are_operator_declared`。

### 12.2 K3/N2 移除死端点与内置目录

`GET /media-providers/catalog` 与其目录构建逻辑（225 行）以及 `app/adapters/video/chanjing_models.py`（454 行、15 条 vendor 型号表）已删除。依据：该端点**无任何前端/测试消费者**（`mediaProvidersApi` 在 `frontend/src` 零引用），且承载代码内置 vendor 目录。Content OpenAPI 快照同步重生成（paths 254 → 253）。

### 12.3 K4 文案中性化

`/catalog` 构建逻辑移除后，剩余用户可见文案中不再含版本化型号（grep `kling|seedream|happyhorse|hailuo|vidu|doubao|seedance|可灵|即梦` 在 `title|summary|description|detail|message` 中为空）。前端原本即无写死型号。

### 12.4 K2 保持（已单点化）

`chanjing.py:CHANJING_NO_FIRST_FRAME_MARKERS` 按决策保持：它是 vendor 未公开的能力事实，已在适配器与 `setting_service._video_model_ref_caps` 之间单点共享并 fail-closed。同类保留项：`chanjing_image.py` 的 `_CLARITY_DEFAULT`（每模型默认清晰度，含 `2048` 兜底）与 `_REF_UNSUPPORTED_MARKERS`（拒绝不支持的参考图模式）。

### 12.5 顺带收口（同类，审计发现）

| 项 | 处理 |
|---|---|
| `chanjing_image.py` 适配器默认型号 `"doubao-seedream-4.5"`（工厂与 `__init__` 两处） | 移除；未配置即 `PROVIDER_NOT_CONFIGURED`（与 B4 一致） |
| `image_service._ensure_image_model_compatible` | 原先**只有测试引用、生产未接线** → 改为在 `_build_image_provider_from_media_config` / `_build_image_provider_from_llm` 计算 `chosen_model` 后调用，使"空模型"真正 fail-closed（`IMAGE_MODEL_UNAVAILABLE`） |
| `image_service._default_model_for_provider(provider)` | docstring 声称按 provider 取首个模型、实现只是返回全局 `settings.IMAGE_MODEL` → 更名 `_default_image_model()`、去掉未使用的 `provider` 参数、文档如实描述 |
| `media_providers.py` 未使用的 `registered_image_provider_codes` 导入 | 删除 |

### 12.6 第三轮真实容器复验（策略代码路径）

```
$ docker compose exec -T content-api python - < evidence/verify_model_catalog.py
active llm_config: f104a782-df6b-4123-98f9-deda01e66a7a
configured policies: <none>
login: 200
GET  /settings/llm/{id}/models: 200
model count: 2
first 8: ['deepseek-flash', 'deepseek-v4-pro']
```

证明"未配置策略 = 代码不持有意见"：返回的是 provider **自身**的完整模型列表，未过滤、未替换；推荐值即列表首项。

说明：该检查在容器内执行，因为本轮 `docker compose up -d content-api content-worker` 之后**宿主机到 8001 的端口代理失效**（容器内 `localhost:8001/health` = 200，宿主机 `curl 127.0.0.1:8001` = 000/56；`restart` 与 `--force-recreate` 均未恢复，`docker inspect` 显示 HostConfig 绑定仍在）。同期的 8002/3005 正常。属 Docker Desktop 端口代理状态问题，非本 change 代码所致，未继续在本轮处置。

### 12.7 门禁（第三轮）

| 命令 | 结果 |
|---|---|
| `pytest -q`（Content 全量） | 550 passed / 8 skipped |
| `pytest -q`（DAM 全量） | 66 passed / 2 skipped |
| `node --test tests/*.test.mjs` | 212 passed / 0 failed |
| `npx tsc --noEmit` | OK |
| `openspec validate --strict` | valid |
| 残留引用 `media-providers/catalog` | 0 |

## 13. 前端接线异常收口（第四轮决策）

### 13.1 C-03 `content-worker` 启动依赖

核实：启动路径（`scripts/browser-worker-entrypoint.sh` → `task_worker_loop`）**不含任何 DAM 调用**，只有浏览器 profile 回收、周期任务（飞书轮询/周报）、轮询 `task_runs`；`dam.media.reconcile` 有 handler 但无人入队。DAM 仅在被领取的任务里被调用，冷启动未命中由任务自身重试（`asset.parse` `max_attempts=2`）且 worker 主循环自带 `try/except`。

处置：`content-worker` 补 `dam-api: {condition: service_started}`（不等 healthy，保留启动并行度）。`docker compose config` 已确认生效。

### 13.2 C-05/M-01 互环外键

核实：`alembic/versions/001_initial_dam_schema.py:166-182` 显式创建两个互指外键（注释原文 "foreign keys with circular references"），两侧**无 `ondelete`**；两列在模型里 `nullable=True` + `use_alter=True`。**应用路径安全**：DAM `delete_media` 为软删（`availability="deleted"`）且在删除前先把关联 `upload_tasks.media_file_id` 置 NULL；只有硬删行（脚本/运维）需先置 NULL。

处置（按决策）：**不改 schema**，把"硬删行必须先置 NULL 再删"写入 `evidence/tech-debt-candidates.md` 作为运维约定。

### 13.3 W4–W16 统一最小诚实修复

13 项逐一核实后**全部按"停止伪造"处理**（仅前端与文案，未新增跨域字段）：

| 项 | 处理 |
|---|---|
| W4 | 移除 `uploadedBy: "—"` / `thumbnail: ""` 常量与其渲染（抽屉"上传人"、卡片"上传人"、缩略图分支、预览头图 `<img>`） |
| W5 | 删除"仅展示封面图"（dam 与 videos 两处；D-03/D-06 投影无缩略图） |
| W6 | 移除成片页 `uploadedBy`/`thumbnail` 常量与渲染；搜索去掉 `uploadedBy` 条件、placeholder 改"搜索视频标题…" |
| W7 | 删除写死的上传人输入（`uploadedBy: "shiwen"` + `#video-uploader`），改为说明"上传人由当前登录身份决定" |
| W8 | 关联脚本无法解析时回退 `"无"`，不再渲染裸 UUID |
| W9 | 移除 `submittedBy`（`origin_actor_id` 从未被投影）与列表里的身份渲染，保留真实提交时间 |
| W10 | 移除 `snapshot_json.target_audience/objectives` 与 `details.scenes/duration/resolution/associatedScript` 的渲染与模型字段（契约均无这些键） |
| W11 | 「下载成片」接通既有 `/videos/{id}/download` 代理（media 走 `/media/{id}/download`）；删除无后端路由的「下载大纲」；删除"成片下载通道已就绪"改为"下载需通过当前合同授权" |
| W12 | 脚本行模型只保留 `id/title/reviewStatus`；删除 `script.metadata?.*` 全部读取、拍摄状态/提交人筛选项与相关列 |
| W13 | 不再回退 `script.created_by`（UUID 当人名） |
| W14 | 来源域回退改为 `"未返回"` |
| W15 | 平台选项 **值** 改为读页面已拉取的 `executorCapabilitiesSWR.data.supported_platforms`（收紧到账号创建枚举）；只保留封闭枚举的显示名映射 `PLATFORM_LABELS` |
| W16 | 删除 `SHIPPED_PLATFORM/PERSONA/STRUCTURE/GOAL_OPTIONS` 静默兜底；API 失败/为空时显式提示"渠道选项读取失败"/"创作选项读取失败，请刷新后重试" |

### 13.4 页面标题统一为 4 字（用户指令）

| 路由 | 修前 | 修后 |
|---|---|---|
| `/dam` | 素材库（3） | **素材中台**（4，与侧栏一致） |
| `/dam/scripts` | 拍摄脚本（4） | 拍摄脚本（不变） |
| `/dam/videos` | 成品视频（4） | 成品视频（不变） |
| `/dam/audits` | 统一审核中心（6） | **审核中心**（4） |

### 13.5 被异常锁死的静态断言已重写

`frontend/tests/dam-real-facts-static.test.mjs`：
- 原子断言 `仅展示封面图` 改为 **否定断言**（两页都不得再出现）；
- 原锁死 `script.metadata?.*` 的 5 条断言改为**否定断言**（`script.metadata?.` 与 `script.created_by` 均不得出现）；
- 原锁死 author 筛选表达式的断言改为"`shootingFilter`/`authorFilter`/`getShootingBadge` 均不得出现"。

新增防回归断言：
- `DAM media/video surfaces never render identity or preview fields the contract omits`（`uploadedBy: "—"` / `thumbnail: ""` / `uploadedBy: "shiwen"` / `#video-uploader` 全部不得出现）
- `DAM audit detail renders only snapshot keys the contract defines`
- `DAM audit download resolves through the signed proxy instead of a dead toast`
- `settings-wiring-static`：`supported_platforms` 必须被消费、`PLATFORM_LABELS` 存在、不得再有 `const platformOptions`
- `studio-pages-static`：`SHIPPED_*` 全部不得出现、两个失败提示变量必须存在

### 13.6 门禁（第四轮）

| 命令 | 结果 |
|---|---|
| `node --test tests/*.test.mjs` | 216 passed / 0 failed |
| `npx tsc --noEmit` | OK |
| `docker compose config`（content-worker 依赖） | 已含 `dam-api: service_started` |
| Content `pytest -q` | 550 passed / 8 skipped |
| DAM `pytest -q` | 66 passed / 2 skipped |
| `openspec validate --strict`（两 change） | 均 valid |
| `docker compose ps` | 8/8 healthy |

### 13.7 真实 Chromium 复验

`frontend/tests/dam-wiring-realism-acceptance.spec.ts`（新）：

```
$ npx playwright test dam-wiring-realism-acceptance.spec.ts --config=tests/playwright.config.ts --project=chromium
1 passed (5.6s)
```

覆盖：真实 Cookie 登录后依次打开 `/dam`（素材中台）、`/dam/scripts`（拍摄脚本）、`/dam/audits`（审核中心），断言各自 h1 可见、无 `Application error`/`Internal Server Error`、不再出现"仅展示封面图"与"成片下载通道已就绪"，并且**浏览器 console/page error 为空**（即删除伪造字段后没有 undefined 读取崩溃）。

`dam-media-tagging-acceptance.spec.ts` 复跑 **1 passed**（标题改为"素材中台"后同步更新）；探针数据已清空（`leftover_media=0`）。

### 13.8 环境事件：宿主机 8001 端口代理失效与恢复

第四轮重建容器后，宿主机到 `content-api:8001` 的端口代理失效（容器内 `localhost:8001/health`=200、宿主机 `curl`=000），导致 Chromium 验收首跑失败——因为前端把 `NEXT_PUBLIC_CONTENT_API_URL=http://localhost:8001` 内联进浏览器包，**浏览器是直连 API 主机**而非走 Next 同源 rewrite。

恢复：`docker compose rm -sf content-api && docker compose up -d content-api`（`restart` 与 `up -d --force-recreate --no-deps` 均无效），随后 `127.0.0.1:8001/health`=200、`docker compose ps` 显示 `127.0.0.1:8001->8001/tcp`，Chromium 验收随即通过。

顺带发现（记录待定）：`docker-compose.yml` 的 `NEXT_PUBLIC_CONTENT_API_URL=http://localhost:8001` 使浏览器跨源直连 API，与 playbook 里"浏览器侧保持同源 `/api/*`、由 Next rewrite 转发"的验收口径不一致；若改为同源（空串），浏览器将始终经 Next rewrite 访问 `content-api:8001`，可让前端不再受宿主机端口映射影响。
