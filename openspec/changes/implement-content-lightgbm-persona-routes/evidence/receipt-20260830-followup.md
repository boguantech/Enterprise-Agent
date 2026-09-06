主审计需发送继续审计以唤醒

# implement-content-lightgbm-persona-routes 问题12完整回执（2026-08-30）

## Change / diff 摘要

- 当前 OpenSpec 状态为 `10/13`；任务 `3.3`、`3.5`（Wave4 owner）和 `4.1` 保持 `[ ]`，未 archive、未 push。
- 本轮仅更新 change-local evidence；未修改主审计 handover、静态 OpenAPI、全局 acceptance matrix、browser playbook、Settings UI、Metrics 或 Provider 配置代码。
- 既有实现复用 `prediction_service.py`、`PredictionSnapshot`、`PublishingPredictionSnapshot`、既有 DTO 和任务处理器；未新增 client、store、snapshot 表、fallback 或 mock 成功路径。

## Requirement / scenario -> code -> test -> real evidence

| requirement/scenario | code | test | real evidence |
|---|---|---|---|
| Provider 解析必须 Workspace override → `oransim_prediction` scene → active+approved credential，禁止旁路 fallback | `setting_service.resolve_prediction_llm_config`、`get_llm_config_for_scene`、`_get_approved_provider` | missing scene、unrelated active provider、空引用和 Workspace authorization tests | Golden Seed DB 只读确认 active+approved credential=1、scene binding=1；运行时 Oransim 仍 mock/no key，不能作为真实 Provider closure |
| Provider 别名规范化 | `prediction_service._build_llm_provider_override` | alias 参数化测试、active/approved policy 负向测试 | 仅代码/定向测试证据；未将 mock 配置标为真实 |
| Persona 必须 8 条真实 `source=llm`、顶层/逐 Soul `parse_error=0` | `predict_creation`、`_assert_no_persona_parse_errors`、`_validate_persona_response` | 8 Soul、非 llm、partial、显式 parse error tests | 既有单 Workspace 成功快照仅作实现结构证据；当前容器不重跑成功任务 |
| mock/synthetic/fallback/timeout/parse failure fail-closed 且不产生 numeric KPI | `PredictionRouteError`、`_redacted_failed_persona_provenance` | mock/synthetic/fallback、timeout、parse failure、partial tests | 失败快照保留脱敏 provider/model/source 尝试信息，无 numeric KPI |
| Snapshot 绑定 PublishingJob×platform×prediction snapshot 且不可静默改绑 | `freeze_publishing_prediction_snapshot`、`persist_prediction_result` | immutable binding、snapshot provenance tests | PostgreSQL 表存在；双 Workspace 复读仍缺 |
| Provenance 脱敏 | `_redact_prediction_snapshot_value`、Prediction projection schema | secret/prompt/card/raw response redaction tests | SQL 仅布尔检查无敏感字段；不输出 secret/hash 原文 |

## 命令与退出码

- `openspec status --change implement-content-lightgbm-persona-routes --json`: 0，`10/13`。
- `openspec validate implement-content-lightgbm-persona-routes --strict`: 0。
- `git diff --check`: 0（仅 LF/CRLF 提示）。
- `python -m pytest -q tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py`: 0，`50 passed`。
- `python -m compileall -q app tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py`: 0。
- `git ls-files --error-unmatch apps/api/content/tests/test_prediction_lightgbm_persona_routes.py apps/api/content/tests/test_prediction_settings_governance.py`: 0；`.gitignore` 已显式否定两项规则。
- `docker compose -f docker/content/docker-compose.yml up -d --no-build --force-recreate api content-worker`: 0；API healthy、worker running。
- `GET http://127.0.0.1:18001/health`: HTTP 200，database connected。
- 容器内 `alembic current`: 0，`prov1_workspace_authorizations (head)`。
- 运行时 `/openapi.json`: HTTP 200，`PredictionResultProjection.persona_provenance` 存在，`persona_source` 为可空字符串；预测路径存在。
- Oransim 只读 preflight：`LLM_MODE=mock`、`api_key_set=false`。
- 主审计发送尝试：`mcp__codex_app__send_message_to_thread(019ff6c2-5a9c-7b72-ab3b-887d385058fb)`: 被拒绝，原因 `session ... is archived`；解除条件为主审计先 unarchive/发送继续审计。

## 四态与未完成任务

- `1.1–3.4`: `implemented/tested`；定向验证通过。
- `3.3`: `verified blocked`；缺当前 non-mock Provider、global-admin HttpOnly Cookie、三浏览器认证闭环。
- `3.5`: `verified blocked`；由 Wave4 负责 Settings UI 真实回放，本 owner 只提供两中文路径/effective/source/恢复继承验收口径。
- `4.1 / PROVIDER-REAL-12`: `implemented/tested`、`verified blocked`；缺当前非 mock 八 Soul、双 Workspace Cookie/DB 刷新复读和三浏览器闭环。

## Blocker / 解除条件

- `PROVIDER-REAL-12`: Oransim 默认运行配置为 mock/no key；解除条件是注入 active+approved 非 mock Provider/key，经 Content 正式 Persona 任务保存 redacted snapshot，并完成双 Workspace Cookie/DB 与三浏览器验收。
- `GLOBAL-ADMIN-COOKIE`: 当前无可复读的 global-admin HttpOnly Cookie；解除条件是提供真实登录 Cookie，不用 localStorage/mock token 替代。
- 本轮已通过 ask-user-input 请求一次性真实 Provider 授权；未收到可执行答复，因此没有修改 Provider 配置、没有执行新的真实 Persona 调用，也没有改变当前业务设置。
- Golden Seed 当前可用 credential 为 `openai / gpt-5.6-terra`，并非 DeepSeek；已再次通过 ask-user-input 请求确认是否允许以 OpenAI 取证，未收到可执行选择，故不将 OpenAI 自动等同于 DeepSeek。
- `HANDOVER-DOC-CONFLICT`: `docs/Content/00-AGENT-HANDOVER.md:120` 仍保留“无 scene 时使用 active global policy”旧句，与当前 scene 缺失即 422 fail-closed 代码/spec 冲突；本轮未修改受保护文件，需主审计确认后统一。
- `feature_version`: 上游未返回时按 `model_version=0.2.0-alpha -> demo_v2` 受控合同记录，仅影响独立追溯声明，不阻断任务；禁止新增 MD5、重复 hash 校验或把 hash 作为成功门禁。
- 真实 10,000 条/连续 30 天数据仅限制效果声明；`conversion_estimate` 仅展示，不进入 ROI 校准。

## 重复能力扫描

未新增 client、DTO、store、ledger、state machine、snapshot 表或 fallback；所有 response、snapshot、resolver、provenance 逻辑均复用既有 Content 能力。

## 主审计当前 revision 复核补充

- live/static `PredictionResultProjection` 对 `persona_provenance` 和 `persona_source` 递归比较一致（parity=true）；未产生 OpenAPI 差异。
- `docker compose ... exec api alembic current`：`prov1_workspace_authorizations (head)`；无多头迁移。
- 当前定向预测/治理测试仍为 `50 passed`；未引入新的测试脚本、临时缓存或垃圾日志。
- 主审计要求的真实 `source=llm` 证据当前不可用：Oransim `LLM_MODE=mock`、`api_key_set=false`，故 `4.1` 继续 `verified blocked`，解除条件不变。
