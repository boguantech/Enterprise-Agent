# 迁移类 / 配置类 技术债候选清单（2026-09-14）

按用户要求：**本轮不实施**，先出候选清单 + 影响评估，供逐条决策。

> 更正（2026-09-14 追加）：本文件初版的 C-01/C-02 结论**是错的**。当时把 Content 自打标失败归因于"视觉场景绑定纯文本模型"与"容器出网失败"。真实原因与更正见下方"原始误判更正"。

## 原始误判更正

| 初版结论 | 实测结果 |
|---|---|
| C-01：`asset_tagging` 绑定纯文本 `deepseek-flash`，视觉不可用 | **错**。容器内用该场景配置对 `deepseek-flash@api.deepseek.com` 发带图请求 → `VISION CALL OK`；`adapter.extract_asset_tags(image_path=...)` → `TAGS OK`。该模型可识图 |
| C-02：容器无法访问 provider（`All connection attempts failed`） | **错**。`api.deepseek.com -> 401`（可达）；`baidu.com -> 200` |

真实根因：`All connection attempts failed` 来自**素材源下载**（不是模型）。DAM 的 `get_download_url` 固定以 `STORAGE_PUBLIC_ENDPOINT=http://localhost:9000` 签名，而容器内服务端拉取该 URL 必然 `ConnectError`（容器内 `localhost:9000` 无服务，`minio:9000` 才通）。SigV4 会把 `Host` 纳入签名，因此不能简单改主机名。

**已按决策在本 change 内修复**（见 `verification-evidence.md` 第 4 节）：D-05 增加签名内的 `audience` 选择器，服务端消费方取 `service` 端点签名，浏览器仍取公网端点签名。

## A. 配置默认值类（仍待决策）

| # | 位置 | 现象 | 触发条件 | 影响面 | 最小修复 | 需迁移 | 验证命令 |
|---|---|---|---|---|---|---|---|
| C-03 | `docker-compose.yml` | `content-worker` 未声明 `depends_on: dam-api`；其 DAM 调用依赖默认网络 DNS + `DAM_API_BASE` | 冷启动竞态 | LOW：启动瞬间 DAM 不可达时任务重试即可 | 视需要补 `depends_on`（会牺牲启动并行度） | 否 | `docker compose config` |
| C-04 | `apps/api/content/app/main.py` 启动补队列 | 启动时把 `parse_status in (pending, processing)` 的资产重新入队；本轮已排除 `source_domain='dam'`（它们需要引用者身份才能读源） | 容器重启 | 已收口（本轮） | — | 否 | `apps/api/content/tests` 全量 |
| C-05 | `dam.media_files.upload_task_id` 互环外键（原 M-01） | 见下方 B 段 | — | LOW | — | 是 | — |

## A2. 模型目录已外部化（本轮已实施，记录配置方式）

原 `_BUILTIN_RECOMMENDED_MODEL_RULES` / `_STATIC_MODELS` / `_NON_CHAT_MODEL_PREFIXES` 已从代码删除，改为 `system_settings`（KV/JSONB，无需迁移）：

| key | 形状 | 未配置时的行为 |
|---|---|---|
| `llm.model_recommendation_rules` | `{"openai": [["prefix","gpt-5"], ["contains","flash"]]}` | 无偏好，取 provider 自己返回的首个模型 |
| `llm.static_model_fallbacks` | `{"minimax": ["..."]}` | 无回退目录；对无 introspection 的 provider 诚实返回 503「模型目录未配置」 |
| `llm.non_chat_model_prefixes` | `["tts-","text-embedding-"]` | 不过滤，原样返回 provider 目录 |
| `llm.image_model_prefixes` | `["dall-e","gpt-image"]` | 不按名字跳过任何模型的对话探测（即总是探测） |

配置说明（写入数据时）：模型 id 必须来自 provider 自身的模型列表（即 `POST /settings/llm/fetch-models` 的返回），**不得凭猜测填写**；该接口已支持读取上述策略并返回真实可选项。

适配器默认模型名已外部化（`B4`）：`google_image` / `google_veo.generate_image` / `openai_compatible` TTS 不再内置型号，未配置时显式报「未配置」（`PROVIDER_NOT_CONFIGURED` / `MODEL_NOT_CONFIGURED` / `TTS_NOT_CONFIGURED`）。

同类但**未改**（记录待定）：`setting_service._is_image_model_name`（`gpt-image*` / `dall-e*` 前缀判定，用于 LLM 校验时跳过对话探测）。属命名约定启发式，与已外部化的 `_NON_CHAT_MODEL_PREFIXES` 同类；未列入本轮 B 清单，故未动。

> 第三轮已处置（2026-09-14）：
> - `_is_image_model_name` → 外部化到 `llm.image_model_prefixes`（见上表）。
> - `GET /media-providers/catalog` 与 `chanjing_models.py`（15 条 vendor 型号表）**已删除**：端点无任何前端/测试消费者。
> - `chanjing_image` 适配器默认型号已移除；`_ensure_image_model_compatible` 由"仅测试引用"改为真正接线（空模型 fail-closed）；`_default_model_for_provider` 更名 `_default_image_model()` 并去掉死参数。
> - 按决策**保留**：`chanjing.py:CHANJING_NO_FIRST_FRAME_MARKERS`、`chanjing_image._CLARITY_DEFAULT`、`chanjing_image._REF_UNSUPPORTED_MARKERS`（vendor 未公开的能力/参数事实，已单点化且 fail-closed）。

## B. 迁移 / schema 类

| # | 位置 | 现象 | 影响面 | 决策 | 需迁移 | 备注 |
|---|---|---|---|---|---|---|
| M-01 | `dam.media_files.upload_task_id` ↔ `dam.upload_tasks.media_file_id` | `alembic/versions/001_initial_dam_schema.py:166-182` 显式创建两个互指外键（注释即写 "foreign keys with circular references"），两侧无 `ondelete`；模型均为 `nullable=True` + `use_alter=True` | **应用路径安全**：DAM `delete_media` 是软删且先置 NULL；仅"硬删行"会被 FK 阻断 | **保持 + 记录约定**（第四轮决策） | 否 | 约定：硬删 media/upload_task 行前必须先置 NULL：`UPDATE dam.media_files SET upload_task_id=NULL` → 删 upload_tasks → 删 media_files（反向同理） |
| M-02 | `openspec/changes/fix-content-tenant-authz-and-dam-event-contract` 记录 | Content `tests/` 曾缺 `conftest.py` → 绑定宿主 `DATABASE_URL`（`ship` 库） | HIGH | **本轮已修复**（新增 `apps/api/content/tests/conftest.py`） | 否 | 见该 change 证据第 9.1 节 |

## C. 说明

- 本轮**未新增任何 Alembic 迁移**，也未修改任何表结构；M-01 若采纳才需要迁移。


## B. 迁移 / schema 类

| # | 位置 | 现象 | 影响面 | 最小修复 | 需迁移 | 备注 |
|---|---|---|---|---|---|---|
| M-01 | `dam.media_files.upload_task_id` ↔ `dam.upload_tasks.media_file_id` | 两列互相外键（`fk_media_files_upload_task_id` / `fk_upload_tasks_media_file_id`），形成环；插入与删除都必须先置 NULL 或使用可延迟约束 | LOW：运维/脚本直改库时易踩坑（本轮验收即被该环阻断一次） | 若确需简化，可去掉其一由另一侧派生；否则仅记录约定 | **是**（改约束） | 本轮未改 schema |
| M-02 | `openspec/changes/fix-content-tenant-authz-and-dam-event-contract` 记录 | Content `tests/` 曾缺 `conftest.py` → 绑定宿主 `DATABASE_URL`（`ship` 库） | HIGH | **本轮已修复**（新增 `apps/api/content/tests/conftest.py`） | 否 | 见该 change 证据第 9.1 节 |

## C. 说明

- 以上均未在本轮实施；仅 C-01/C-02 会直接影响"Content 对 DAM 引用素材自打标"能否成功，建议优先决策。
- 本轮**未新增任何 Alembic 迁移**，也未修改任何表结构；M-01 若采纳才需要迁移。
