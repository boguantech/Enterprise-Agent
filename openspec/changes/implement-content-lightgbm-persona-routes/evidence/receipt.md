已主动唤醒主审计线程

# implement-content-lightgbm-persona-routes 问题12局部回执

## Diff 摘要

- 在 `prediction_service.py` 增加 Persona 顶层及逐 Soul `parse_errors`/`parse_error_count` 零值门禁；非零解析标记统一失败为 `persona_parse_error`。
- 快照持久化再次脱敏 Persona provenance，公开 prediction 与失败响应投影安全的 `persona_provenance`；敏感 raw response 字段不落库。
- 已存在 PublishingJob×platform 绑定遇到不同 prediction snapshot ID 时抛出 `prediction_snapshot_binding_immutable`，不静默改绑。
- Delta spec 明确上述场景与四态；task 4.1 保持未勾选，真实 Provider 前置缺失时维持 verified blocked。

## Requirement/scenario -> code -> test -> real evidence

| requirement/scenario | code | test | real evidence |
|---|---|---|---|
| Persona 仅接受完整 `source=llm` | `predict_creation` / `_validate_persona_response` | `test_persona_non_llm_sources_fail_closed`、`test_real_persona_records_safe_usage_latency_and_never_raw_content` | DeepSeek 8-Soul probe TaskRun `664642e2-61e9-414a-9bf0-f42a52fb5f62` 返回 422；授权后的 Golden Seed Content 任务 `90a60fa9-3791-4c0e-86df-b4f22a0900a9` 以 8 Soul、`source=llm` 成功并已回滚授权 |
| mock/synthetic/fallback/timeout/解析失败 fail-closed | `predict_creation`、`PredictionRouteError`、`_redacted_failed_persona_provenance` | `test_persona_non_llm_sources_fail_closed`、`test_persona_timeout_fails_closed`、`test_persona_parse_failure_fails_closed`、`test_persona_explicit_parse_errors_fail_closed`、`test_persona_parse_errors_list_fail_closed` | 真实 Oransim 422 只记录失败快照 `e64cb4f3-bc61-4fa3-b4d5-dd23f60805b6`，无 mock 成功证据 |
| 快照 provenance 与脱敏 | `persist_prediction_result`、`PredictionResultProjection`、`PredictionSnapshotResponse` | `test_completed_snapshot_persists_provenance_and_persona_hashes`、`test_prediction_snapshot_redacts_prompt_secret_endpoint_and_full_card`、`test_failed_persona_snapshot_persists_stable_failure_source` | 失败快照保留 provider/model/source 尝试信息，不含 secret/raw prompt/card/response |
| PublishingJob×platform×snapshot 不可改绑 | `freeze_publishing_prediction_snapshot` | `test_existing_publishing_binding_cannot_be_replaced`；现有 report/strategy consumers 继续按绑定查询 | 容器真实闭环未完成，需真实 DB 双 Workspace 复读 |
| Provider alias 与 approved active policy | `_build_llm_provider_override`（既有实现） | alias/policy 参数化测试 | 真实 credential/key 不可用；Compose Oransim 曾为 `LLM_MODE=mock`，不作 verified 证据 |

## 修改文件

- `apps/api/content/app/application/prediction_service.py`
- `apps/api/content/app/schemas/prediction.py`
- `apps/api/content/tests/test_prediction_lightgbm_persona_routes.py`
- `openspec/changes/implement-content-lightgbm-persona-routes/specs/prediction-routes/spec.md`
- `openspec/changes/implement-content-lightgbm-persona-routes/tasks.md`
- 本 receipt（change-local evidence）

## 命令与退出码

- `python -m pytest -q tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py`：0（49 passed）。
- `python -m compileall -q app tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py`：0。
- `openspec status --change implement-content-lightgbm-persona-routes --json`：0（11/13 complete；3.5、4.1 未完成）。
- `openspec validate implement-content-lightgbm-persona-routes --strict`：0。
- `git diff --check`：0（仅换行符提示）。
- `git ls-files --error-unmatch apps/api/content/tests/test_prediction_lightgbm_persona_routes.py`：0；`.gitignore:42` 已有显式否定规则，未覆盖其他 ignore 改动。
- 源码 OpenAPI 生成（`DATABASE_URL=sqlite+aiosqlite:///:memory:`）：0；prediction 设置路径存在，schema 字符串包含 `persona_provenance`。
- 真实容器 `GET http://localhost:18001/health`：0/HTTP 200，`database=connected`。
- 真实容器未认证 prediction defaults/workspace prediction：0/HTTP 401。
- 运行容器 `/openapi.json`：HTTP 200，但旧镜像不含新 `persona_provenance` schema；不能作为新实现 verified。
- `docker compose ... ps` / inspect：非 0，Docker named-pipe/config 权限拒绝；无法重建或重启 API/worker。
- Oransim health probe `GET http://localhost:18003/health`：HTTP 404；无真实 8-Soul 成功证据。

## 重复能力扫描

未新增 client、DTO、store、ledger、state machine 或 fallback。复用现有 `prediction_service.py`、`PredictionSnapshot`、`PublishingPredictionSnapshot`、`persist_prediction_result` 与任务处理器；仅扩展既有 DTO 投影字段。

## 任务与四态

- 1.1–3.4：既有实现，`implemented/tested`；不重新勾选或改写主审计任务。
- 3.5：`[ ]`，设置页 owner 未在本轮范围。
- 4.1：`implemented partial`、`tested`；`verified blocked`，保持 `[ ]`。

## Blockers

- `PROVIDER-REAL-12`：真实非 mock `source=llm` 八 Soul 成功响应不可用；解除条件为配置 active+approved 的真实 Provider/key，完成 Content 正式任务并保存 redacted snapshot。
- `PROVIDER-REAL-12`：双 Workspace Cookie/DB 复读与三浏览器闭环缺失；解除条件为 global-admin cookie 与两 Workspace 真实数据，在 API 与浏览器完成绑定/继承验收。
- 容器重建 blocker：已解除。当前执行身份已完成 `docker compose ... up -d --build api content-worker`，重建后运行时 OpenAPI 已包含 `persona_provenance`；此前 named-pipe 权限拒绝仅为重建前历史尝试。
- 效果声明 gate：真实 10,000 条或连续 30 天仅限制外部效果/准确性声明，不阻断基本路由可用性；当前无真实数据，保持外部部署 blocker。
- `feature_version`：Oransim 未返回时按已核实 `model_version=0.2.0-alpha -> demo_v2` 受控合同记录，不作为当前功能硬阻塞。

## 仍由 Provider-REAL-12 阻塞的证据

双 Workspace cookie/DB 复读与三浏览器闭环仍未验证。真实 Persona 成功响应、numeric KPI 及重建后运行时 OpenAPI 新 DTO 已有单 Workspace/容器证据；不得以 mock Compose、HTTP 200、synthetic benchmark 或历史快照替代缺失的双 Workspace/浏览器 verified 证据；不 archive。

## Owner 冲突（未静默融合）

已修复 `apps/api/content/app/application/setting_service.py:841-846`：`oransim_prediction` 缺少 scene binding 现在直接返回 `None`，不再选择任意 active credential。对应 fixture `test_missing_scene_fails_closed_and_explicit_bad_scene_does_not_fallback` 已更新并通过。

- 更新结论：越权 fallback 代码冲突已解除；真实 Provider 授权、双 Workspace DB 复读与三浏览器闭环仍属 `PROVIDER-REAL-12` blocker。
- 需确认方：主审计线程复核本修复并决定 4.1 是否可更新为 tested/verified；真实成功 Persona 证据仍不可伪造。

## 追加真实容器证据（2026-08-29）

- Golden Seed DB 查询：存在一条 active+approved `openai` credential，model `gpt-5.6-terra`，key 非空；secret 内容未输出。
- `docker compose -f docker/content/docker-compose.yml up -d --build api content-worker`：退出码 0；API/worker 镜像重建并重启。
- 运行时 `/openapi.json`：HTTP 200，包含 `/api/v1/settings/prediction-defaults`、`/api/v1/workspaces/{workspace_id}/settings/prediction` 与 `persona_provenance`。
- 真实 `predict.oransim` task `b92919e0-194d-4667-a0e7-b51d411b1350`：失败 `PROVIDER_WORKSPACE_UNAUTHORIZED`，旧代码未持久化 snapshot。
- 修复后真实 task `b92919e9-194d-4667-a0e7-b51d411b1350`：失败 `PROVIDER_WORKSPACE_UNAUTHORIZED`；snapshot `d510ed31-2a9d-4376-a234-6c8b5eb9a3c5` 已持久化，`profile=lightgbm_persona_accuracy`、`mode=lightgbm_persona`、`status=failed`，provenance 仅含 `provider=openai`、`model=gpt-5.6-terra`、`source=global_scene_default`、`attempt_only=true`、safe config id，无 numeric KPI。
- 全局业务设置已恢复 `prediction_profile=lightgbm_fast`、`persona_ai_enabled=false`。
- 定向 pytest：49 passed；compileall、OpenSpec strict、diff check、追踪性检查均通过。
- 尝试向主审计线程 `019ff6c2-5a9c-7b72-ab3b-887d385058fb` 发送更新时，平台返回 session archived；解除条件为主审计线程先 unarchive/发送继续审计后再复核本 receipt。

## 追加真实 Provider 任务证据（2026-08-29，授权后即时回滚）

- 依据用户授权，临时启用 Golden Seed 中 `openai` active+approved credential（model `gpt-5.6-terra`）与单一 Workspace 授权，并将全局 profile 临时切换为 `lightgbm_persona_accuracy`；任务完成后删除授权并恢复 `persona_ai_enabled=false`、`prediction_profile=lightgbm_fast`。
- Content 正式任务 `90a60fa9-3791-4c0e-86df-b4f22a0900a9`：`status=completed`，snapshot `94df6a45-c9be-47b6-bebb-13e73bc4ac79`；`profile=lightgbm_persona_accuracy`、`mode=lightgbm_persona`、`persona_source=llm`、`provider=openai`、`model=gpt-5.6-terra`、`feature_version=demo_v2`，8 条 Soul，`parse_error_count=0`，产生 numeric KPI。
- 成功快照 provenance 仅保留 provider/model/source、Soul 结果、hash、safe config/snapshot 引用与安全 telemetry；未写入 secret、raw prompt、card 或 raw response。查询确认授权回滚后匹配授权行数为 `0`，全局设置恢复为 `{"persona_ai_enabled": false, "prediction_profile": "lightgbm_fast"}`。
- 该单 Workspace 任务证明真实 `source=llm` 路径可用，但不解除 `PROVIDER-REAL-12` 的双 Workspace Cookie/DB 与三浏览器闭环门禁；10k/30 天仍仅限制效果声明。
- 复核更正：本节所述 `up -d --build api content-worker` 后的运行时 OpenAPI 已确认包含 `persona_provenance`；前文“旧镜像不含字段”仅对应重建前的历史容器观察，不作为当前运行时结论。

## 追加治理解析与运行时复核（本轮）

- `setting_service.get_llm_config_for_scene` 与 `resolve_prediction_llm_config` 仅沿 Workspace override → `oransim_prediction`/`text_llm` scene → active+approved credential 解析；scene 缺失、配置失效或授权失败均返回 `None`/稳定 422，不查询任意 active credential。
- 新增治理 fixture `test_prediction_defaults_do_not_select_unrelated_active_provider_when_scene_missing`，显式将任意 active-provider fallback 替换为断言失败；与既有 missing-scene fixture 一并通过。
- 定向命令：`python -m pytest -q tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py`：退出码 0，50 passed；`python -m compileall -q app tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py`：0；`openspec validate implement-content-lightgbm-persona-routes --strict`：0；`git diff --check`：0。
- 容器命令：`docker compose -f docker/content/docker-compose.yml up -d --build api content-worker`：退出码 0；`GET /health`：HTTP 200、database connected；未认证 prediction defaults：HTTP 401；运行时 `/openapi.json`：HTTP 200，包含三个 prediction 路径及 `persona_provenance`。
- Golden Seed 中 active+approved `openai` credential（model `gpt-5.6-terra`）及 `oransim_prediction` scene 绑定仍存在；查询未输出 secret。既有真实 Content Persona 任务 `90a60fa9-3791-4c0e-86df-b4f22a0900a9` / snapshot `94df6a45-c9be-47b6-bebb-13e73bc4ac79` 复读确认 `completed`、`source=llm`、8 Soul、`parse_error_count=0`、无 raw prompt/card/response；失败快照 `d510ed31-2a9d-4376-a234-6c8b5eb9a3c5` 仍保留 configuration attempt provenance 且无 numeric KPI。
- 当前仍不得宣称全量生产 verified：双 Workspace Cookie/DB 与三浏览器闭环仍受 `PROVIDER-REAL-12` 阻塞；10,000 条/30 天仅限制效果声明，`feature_version` 缺失按 `model_version=0.2.0-alpha → demo_v2` 受控合同记录，不构成功能硬阻塞。
- 运行时快照 SQL 复核（仅布尔结果，不输出内容）：成功快照 `94df6a45...` 与失败快照 `d510ed31...` 的 provenance 均 `contains_secret_keys=false`（无 `api_key`、`base_url`、raw response/card/prompt 字段）。
- 当前 Oransim 容器只读环境核对：`LLM_MODE=mock`、`api_key_set=false`。因此历史单 Workspace 成功快照仅作为实现/脱敏结构证据，不能解除当前真实 Provider verified 门禁；不得以 HTTP 200 或该历史快照宣称当前生产闭环。

## 2026-08-30 串行复核

- `openspec status --change implement-content-lightgbm-persona-routes --json`：退出码 0，`10/13`；未勾选 `3.3`、`3.5`、`4.1`。`3.3` 记录当前 Oransim `LLM_MODE=mock`、`api_key_set=false`；Content `18081` 已可达但无 authenticated global-admin Cookie，无法完成真实浏览器回放；`4.1` 继续受 `PROVIDER-REAL-12` 阻塞。
- `openspec validate implement-content-lightgbm-persona-routes --strict`：退出码 0；`git diff --check`：退出码 0（仅 LF/CRLF 提示）；定向 `pytest`：`50 passed`；`compileall`：退出码 0。
- `openspec/specs/prediction-routes/spec.md` 已由本 change delta 同步创建；design/spec 明确 Legacy/Hawkes 仅作存量迁移与拒绝 guard，不是可达成功或运行时 fallback。未修改主审计 handover、静态 OpenAPI、全局 matrix 或 browser playbook。
- 静态/运行时 DTO 差异已报告集成线程：live `PredictionResultProjection` 含可空数组 `persona_provenance`，`persona_source` 为可空普通字符串；静态 OpenAPI 仍缺 `persona_provenance` 且将 `persona_source` 限为 `const=llm`。本轮遵守 owner 边界不直接修改静态 OpenAPI。
- PostgreSQL 只读复核：Alembic 当前 `prov1_workspace_authorizations`；`prediction_snapshots` 与 `publishing_prediction_snapshots` 表均存在；Golden Seed active+approved credential 与 `oransim_prediction` scene 绑定存在，未输出 secret。
- `docker compose -f docker/content/docker-compose.yml up -d --build api content-worker`：退出码 0；`/health` HTTP 200/database connected；未认证 prediction defaults HTTP 401；运行时 `/openapi.json` HTTP 200 且含 `persona_provenance`。
- 真实 Provider 现状：Oransim 仍 mock/无 key，故不执行新的真实 8-Soul 调用，不将历史成功快照、HTTP 200 或 synthetic/mock 结果计为当前 verified。已有失败快照仍保留稳定 failure source 与脱敏 provider/model/source attempt 证据。

## 2026-08-30 force-recreate 复核

- `docker compose -f docker/content/docker-compose.yml up -d --no-build --force-recreate api content-worker`：退出码 0；API/worker 容器创建时间为本次复核，API healthy、worker running。
- 重建后 `GET http://127.0.0.1:18001/health`：HTTP 200，`database=connected`；未认证 `GET /api/v1/settings/prediction-defaults`：HTTP 401；运行时 `PredictionResultProjection` 明确包含 `persona_provenance`，且 `persona_source` 为可空字符串。
- Content Nginx `GET http://127.0.0.1:18081/settings`：HTTP 200，页面可达；未持有 global-admin Cookie，因此未执行设置写入或三浏览器点击验收。
- 未认证页面只读检查：`GET /settings` 无 `Set-Cookie`，不能作为已认证 global-admin 证据；未启动第二浏览器会话，也未以 UI 隐藏替代认证验收。

## 2026-08-30 当前 revision 收口复核（问题12）

- `openspec status --change implement-content-lightgbm-persona-routes --json`：退出码 0，`10/13`；`3.3`、`3.5`（Wave4）和 `4.1` 保持 `[ ]`。
- `openspec validate implement-content-lightgbm-persona-routes --strict`：退出码 0；`git diff --check`：退出码 0（仅换行符转换提示）。
- `python -m pytest -q tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py`：退出码 0，`50 passed`；`python -m compileall -q app tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py`：退出码 0。
- `git ls-files --error-unmatch apps/api/content/tests/test_prediction_lightgbm_persona_routes.py`：退出码 0；`.gitignore` 对两个预测测试均有显式否定规则，未覆盖其他用户 ignore 改动。
- `setting_service.py` 当前解析顺序为 Workspace override → `oransim_prediction`/`text_llm` scene → scene 绑定的 active+approved credential；缺失、失效、未批准、越权或不完整引用统一稳定 422，未查询任意 unrelated active provider。别名规范化（分隔符归一化及兼容协议映射）与对应负向测试均通过。
- API/worker 当前 Compose 容器健康；`GET http://127.0.0.1:18001/health` 为 HTTP 200 且数据库已连接；未认证 prediction settings 为 HTTP 401。运行时 `/openapi.json` 的 `PredictionResultProjection` 含可空 `persona_provenance`，`persona_source` 为可空字符串；静态合同当前同字段一致（静态 OpenAPI 不在本轮修改范围）。
- Oransim 只读环境仍为 `LLM_MODE=mock`、`api_key_set=false`。因此不执行新的 mock/合成 Persona 成功任务；既有单 Workspace 真实 `source=llm` 八 Soul 快照仅作实现和脱敏结构证据，不解除 `PROVIDER-REAL-12`。
- 真实容器/DB 仍缺 global-admin HttpOnly Cookie、双 Workspace Cookie/DB 刷新复读和三浏览器闭环；浏览器验收未启动第二会话，未以页面可达或隐藏 UI 替代认证证据。解除条件：提供可复读的 global-admin Cookie 与两个真实 Workspace，完成 API/DB 绑定继承和三浏览器点击验收。
- 失败态证据继续保留：mock/synthetic/fallback、timeout、parse failure、partial/非 `source=llm` 均稳定 fail-closed，快照仅保留脱敏 provider/model/source 尝试信息且无 numeric KPI；不伪造 hash、feature_version 或 8-Soul 成功。
- 发现主审计 owner 文档冲突：`docs/Content/00-AGENT-HANDOVER.md:120` 仍写“active global policy 仅在没有 scene 绑定时使用”，与当前“缺失 scene 必须 422 fail-closed”实现/本 change spec 不一致。本轮不修改该受保护文件；需主审计确认并统一文案。
- `feature_version` 缺失按已核实 `model_version=0.2.0-alpha → demo_v2` 受控合同记录，仅影响独立追溯声明，不阻断任务；`conversion_estimate` 仅展示；10,000 条/连续 30 天仅限制效果声明，当前无真实数据时保留外部部署 gate，不作为代码硬阻塞。

## 2026-08-30 当前 revision 真实 Persona 重跑

- Golden Seed active+approved `openai` credential（model `gpt-5.6-terra`）与 `oransim_prediction` scene 绑定存在，Workspace `f66806cf-6f5f-4971-88a8-1a21f9455bb6` 有 active authorization。临时将 `prediction.defaults.v1` 切换为 Persona 后，向既有非测试 `xiaohongshu` Creation `aa17f044-3320-4aef-aca8-7fcb21189a30` 插入受控 `predict.oransim` TaskRun `1d1c2419-4718-4cb6-9485-50ac5eec3ac0`；worker 退出状态 `completed`，随后恢复全局设置为 `{"persona_ai_enabled":false,"prediction_profile":"lightgbm_fast"}`。
- 当前 revision snapshot `e9be6ee5-5e62-4339-9939-2ff26b2ace49`：`status=completed`、`profile=lightgbm_persona_accuracy`、`mode=lightgbm_persona`、`model_version=0.2.0-alpha`、`feature_version=demo_v2`、`persona_source=llm`、8 条 Soul、逐条 `parse_error_count=0`；首条 provenance 为 `provider=openai`、`model=gpt-5.6-terra`、`source=llm`、`provider_source=global_scene_default`，仅含 SHA-256 索引与安全 telemetry。
- Snapshot SQL 仅布尔脱敏复核：`input_secret_keys=false`、`provenance_secret_keys=false`，不含 `api_key`、`base_url`、raw prompt/card/response；未生成 mock/synthetic/fallback 成功结果。
- 先前对不支持的 `wechat_gzh` Creation 的受控 TaskRun `f45807b8-bae5-449d-a184-d91cb83b7c80` 以 `Unsupported Oransim platform` 失败，未进入 Provider 调用；该失败不计为 Persona Provider 证据。
- 该重跑证明当前代码可经 governed non-mock override 完成真实 8-Soul，但仍不足以解除 `PROVIDER-REAL-12`：没有 global-admin HttpOnly Cookie、双 Workspace Cookie/DB 刷新复读和三浏览器点击闭环。运行环境默认 `LLM_MODE=mock`/无环境 key 仍需在真实部署配置中显式切换并重新取证；历史/本次单 Workspace 任务不替代这些门禁。
- Oransim 重建后仍只读显示 `LLM_MODE=mock`、`api_key_set=false`；因此 `3.3` 与 `4.1` 继续保持 `[ ] / verified blocked`，不以容器健康或历史成功快照替代真实非 mock Provider、双 Workspace Cookie/DB、三浏览器闭环。
- 相关 Content acceptance fixture 扩展回归：`python -m pytest -q tests/test_content_acceptance_fixture.py tests/test_content_acceptance_surfaces.py` 退出码 2，收集阶段因本地 `DATABASE_URL` 为同步 `psycopg2` 而被 SQLAlchemy async engine 拒绝；该既有环境 wrapper 问题不改变本 change 定向结果，也未修改无关 fixture。
- 使用真实 Compose PostgreSQL async URL 重跑上述 acceptance fixture：`DATABASE_URL=postgresql+asyncpg://content:***@127.0.0.1:55443/content_platform python -m pytest -q tests/test_content_acceptance_surfaces.py` 退出码 0（13 passed）；`... tests/test_content_acceptance_fixture.py` 退出码 0（10 passed, 3 skipped）。密码仅通过环境变量传递，未写入证据。
- 容器内 `alembic current`：退出码 0，`prov1_workspace_authorizations (head)`；prediction snapshot/binding 表存在，未执行破坏性迁移。
