> 顺序纪律：文档先行 → 代码接线 → 测试补全 → 真实容器验收。禁止新增迁移/schema/中间件/第二套链路；禁止用 mock/stub/静态 fixture 作为通过证据。

## 1. 文档先行

- [x] 1.1 建立 proposal/design/tasks 与 spec delta（`dam-media-tagging-surface` 新增，`content-dam-integration-adapter` 修改）
- [x] 1.2 在 `verification-evidence.md` 记录真实复现命令与输出

## 2. Content 停止拷贝 DAM 标签（HIGH 语义漂移）

- [x] 2.1 `reference_dam_media` 不再调用 `_initial_dam_tags`；软引用 `tags_json=None`、`parse_status="pending"`（证据：`app/application/asset_service.py`）
- [x] 2.2 删除 `_initial_dam_tags`（无引用即删，不留兼容层）
- [x] 2.3 `_auto_tag` 支持可选 `image_path` 覆盖（默认行为不变）
- [x] 2.4 `run_parse` 支持 `source_domain=="dam"`：经 D-05 短时访问落临时文件、跳过缩略图落盘、用后即删
- [x] 2.5 `enqueue_asset_parse`/`trigger_parse`/`_handle_asset_parse` 透传触发用户；建引用后入队既有 `asset.parse`
- [x] 2.6 追加：`_dam_media_source_projection`/`apply_dam_media_lifecycle` 移除 `source_tags_snapshot`/`custom_tags_snapshot`（Content 不再保存任何 DAM 标签副本）；启动补队列排除 `source_domain='dam'`

## 3. DAM 标签浏览器写面（HIGH 能力不可达）

- [x] 3.1 DAM 新增 `GET /media/{id}/ai-tags` 与 `POST /media/{id}/ai-tags/retry`（复用既有 `UploadTask.ai_tag_*` 与既有 worker 领取机制）
- [x] 3.2 `dam-proxy` 新增 `PATCH /media/{id}/tags`、`GET /media/{id}/ai-tags`、`POST /media/{id}/ai-tags/retry`
- [x] 3.3 `dam-proxy` 新增 tag-dimensions 的维度/选项 `POST/PATCH/DELETE`
- [x] 3.4 `DamContractClient` 补齐上述方法（复用 `_request` 既有签名与重放保护）
- [x] 3.5 追加：`PATCH /media/{id}/tags` 与 `PATCH /media/{id}` 响应改用 D-03 契约投影，删除泄漏 `storage_key`/预签名 URL 的 `_enrich_response`

## 4. 前端真实接线

- [x] 4.1 「添加标签」接通真实目录选择与保存；修正 `dam/page.tsx:613` 与按钮矛盾的自述文案
- [x] 4.2 标签维度/选项目录维护 UI（增删改），权限由后端强制、前端只呈现业务错误
- [x] 4.3 「重新打标」按钮 + AI 打标状态（状态/次数/失败原因）展示
- [x] 4.4 追加：删除指向不存在路由的 `damApi.uploadMedia()`；`getTagDimensions` 改为真实类型

## 5. 测试补全

- [x] 5.1 Content `tests/conftest.py` 固定测试 `DATABASE_URL`（阻止绑定宿主库）
- [x] 5.2 `patch_media_tags` 真实路由 + 真实 ORM 回归测试（含证伪：移除 eager-load 后 `MissingGreenlet` 失败）
- [x] 5.3 Content 标签解耦回归测试（DAM 引用不再导入 DAM 标签；断言更新为 `tags_json is None` + `parse_status=="pending"`）
- [x] 5.4 dam-proxy 新路由注册断言 + 前端静态断言（含"控件必须调用真实 API"）

## 6. 真实容器验收

- [x] 6.1 人工改标签：浏览器点击保存后 DAM 持久化并可在详情回读（API 探针 + Chromium 点击 + DB 复核）
- [x] 6.2 目录维护：新建/修改/删除维度与选项真实生效（`dam_editor` 创建 / `dam_admin` 修改）
- [x] 6.3 AI 打标：状态可见、失败原因可读、手动重跑后回到 `pending` 并由既有 worker 领取
- [x] 6.4 Content 解耦：真实引用 DAM 素材后 `tags_json=null` 且来源元数据无标签快照；自打标链路真实触发（provider 不可达故诚实失败）
- [x] 6.5 `docker compose up -d` 健康全绿（8/8）+ `openspec validate --strict` 通过

## 7. 文档同步与邻近收口

- [x] 7.1 更新 handover 与 `verification-evidence.md`
- [x] 7.2 记录未实施项与残余风险（`verification-evidence.md` 第 8 节）
- [x] 7.3 失效验收规格：已在此前 change 删除 Oransim/日志/版本类用例；图片工作室 lineage 断言仍漂移（记录未修）
- [x] 7.4 输出前端接线异常清单（`evidence/frontend-wiring-audit.md`）与迁移/配置候选清单（`evidence/tech-debt-candidates.md`）
- [x] 7.5 追加：修复探针污染共享 Golden 投影的问题并恢复环境（`evidence/repair_golden_dam_projection.py`）

## 8. 第二轮决策追加（2026-09-14）

- [x] 8.1 `WorkspaceSplitCandidate` 与其 5 个测试的 `content_enabled → content_role` 收口（校验：Content 549 passed / 0 failed）
- [x] 8.2 D-05 短时访问按受众分别签名（`audience=browser|service`）；服务端消费方取内部端点签名
- [x] 8.3 修复 `run_parse` 覆盖 `metadata_json` 抹掉 DAM 来源身份的问题（+ 回归测试，已证伪）
- [x] 8.4 模型目录移出代码：删除 `_BUILTIN_RECOMMENDED_MODEL_RULES` / `_STATIC_MODELS` / `_NON_CHAT_MODEL_PREFIXES`，改由 `system_settings` 三个 key 承载；未配置时代码不持有意见
- [x] 8.5 B1 静态 TTS 模型目录 → 空；B2 静默回退 `gpt-4o-mini` → 既有空态；B4 适配器默认型号 → 未配置即显式失败
- [x] 8.6 新增 `tests/test_llm_model_catalog_policy.py`（6 项）与模型目录策略测试
- [x] 8.7 第二轮真实容器复验：自打标 `parse_status=done` + `assets/{id}/file` 200（见 `verification-evidence.md` 第 11 节）

## 9. 同类项收口（2026-09-14 第三轮决策）

- [x] 9.1 K1：`_is_image_model_name` 外部化到 `llm.image_model_prefixes`；未配置则不按名字跳过（+ 测试）
- [x] 9.2 K3/N2：删除死端点 `GET /media-providers/catalog`（225 行）与 `chanjing_models.py`（454 行、15 条 vendor 型号表）；重生成 OpenAPI 快照（254→253 paths）
- [x] 9.3 K4：清除用户可见文案中的版本化型号（`/catalog` 移除后已无残留）
- [x] 9.4 K2：`CHANJING_NO_FIRST_FRAME_MARKERS`、`_CLARITY_DEFAULT`、`_REF_UNSUPPORTED_MARKERS` 保持（vendor 未公开事实、单点化、fail-closed）
- [x] 9.5 顺带：`chanjing_image` 默认型号移除；`_ensure_image_model_compatible` 真正接线（空模型 fail-closed）；`_default_image_model()` 去死参数并修正文档；删除未使用导入
- [x] 9.6 第三轮真实容器复验：未配置策略下 `/settings/llm/{id}/models` 返回 provider 自身完整列表（无过滤/替换）
- [x] 9.7 记录环境观察：宿主机到 content-api:8001 的端口代理在本轮 recreate 后失效（容器内 200、宿主机 000），非代码所致
