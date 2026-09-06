# 2026-08-28 主审计问题记录

本记录只覆盖用户选择的审计问题 1、2、3、4、8、11、12、17、19。它是 change-local 审计输入，不替代最终 acceptance matrix、handover 或 playbook。所有结论使用 implemented / tested / verified / blocked 四态；历史通过证据不构成当前签署。

## 问题 1：前端 production build 失败

问题：当前 Compose/生产构建无法稳定产出并加载 frontend `/login` 与首个 Next chunk。

原因：Next/Turbopack 将 `frontend/src/app` 错误推断为 workspace root，构建时找不到 `next/package.json`；当前 build 失败，容器 chunk 证据未成立。

解决方案：固定 frontend 工作目录、Node 与 pnpm/Corepack 版本，使用 immutable production image 构建；在 fresh Compose 中验证 `/login`、首个 Next chunk、静态资源和刷新均返回有效响应。

修改对象：`close-content-canonical-audit-failures` 的 build/Compose 验收任务；必要时由持有 frontend 构建 lease 的 owner 修改 `frontend/` 构建配置和 Compose 文件。

预期效果：`pnpm --dir frontend build` 通过，fresh Compose 的 `/login` 和首个 Next chunk 可复验，状态从 blocked/tested 进入 verified 的必要条件成立。

当前四态：implemented；tested；verified；已解除 BUILD-ROOT-01（见 `verify-report-20260830.md`）。

独立验收：`pnpm --dir frontend build`；`docker compose build frontend && docker compose up -d frontend nginx`；`Invoke-WebRequest http://localhost:18081/login`；检查首个 `/_next/static/*` chunk HTTP 200。

## 问题 2：前端静态合同失败

问题：Content creation、Settings、Reports、Publish、KOL、FAQ、global admin 等静态合同仍有失败，导致 requirement 与页面实现不一致。

原因：静态测试仍命中“模拟成功”等旧文案或旧技术字段；部分页面未通过共享 API/helper 暴露 `authApi.me`、catalog、拒绝态、分页和语义化状态；两个 UI parity change 没有 delta spec，strict validate 直接失败。

解决方案：逐项将失败断言映射到现有组件/API/共享类型，删除成功 fallback 和旧文案；补齐两个 UI change 的 delta spec 与场景；重新运行静态集合、typecheck、build 和受影响浏览器链路。

修改对象：`close-content-canonical-audit-failures`、`restructure-content-workshop-and-publish-center`、`implement-content-metrics-roi-governance`、`fix-content-settings-oransim-runtime-routing`、`refine-content-surface-clarity`、两个 UI parity change 的 spec/tasks 与对应 owner 文件。

预期效果：受影响静态合同全部通过，页面只显示当前业务语义，失败/拒绝态来自真实 API，UI change strict validate 不再因缺少 delta 失败。

当前四态：implemented；tested；verified；已解除 FE-CONTRACT-02（见 `verify-report-20260830.md`）。

独立验收：`node --test frontend/tests/*.test.mjs`；`pnpm --dir frontend typecheck`；`pnpm --dir frontend build`；两个 UI change 分别运行 `openspec validate <CHANGE> --strict`。

## 问题 3：重复创建 client、DTO、账本、状态机、组件或 fallback

问题：跨域实现存在重复能力风险，且必须证明没有新增平行 client、DTO、账本、状态机、组件或成功 fallback。

原因：静态合同和代码审计发现页面级请求/类型、旧 metrics aggregate、Provider mock/Stub fallback、Assistant 专用链与共享主干之间存在漂移风险；当前只有局部 grep 证据，没有统一重复扫描结果。

解决方案：对前端请求、后端 schema/service、metrics ledger、prediction snapshot、MCP handler、状态终态和 fallback 做 owner 级扫描；删除重复实现或将调用收敛到既有 API/helper/service；为每个保留的兼容 guard 添加负向测试。

修改对象：主审计 change 的重复能力扫描记录；域 change 仅修改各自 owner 模块，禁止主审计扩建业务实现。

预期效果：每类能力只有一个事实源，旧输入仅可被拒绝而不能恢复旧产品能力，审计记录可追溯到代码路径和测试。

当前四态：implemented；tested；verified；已解除 DUP-03（扫描结果与负向合同见 `verify-report-20260830.md`）。

独立验收：`rg -n "axios|fetch\(|class .*Client|BaseModel|interactions|total_interactions|Stub|mock|fallback|create.*Ledger|state machine" frontend apps/api/content`；运行各域定向合同测试；检查新增文件与 owner lease。

## 问题 4：后端测试失败与测试合同漂移

问题：定向后端测试存在 FakeSession/API 参数不匹配、容器路径假设错误及 OpenAPI 测试 collection failure，迁移测试曾因缺环境 skip。

原因：实现先于测试 fixture/contract 更新，测试使用旧 fake 接口和宿主路径层级；PostgreSQL URL 未提供时 skip 被误读为通过。

解决方案：按域修复 fake/session 和调用签名，使用容器内稳定路径或环境注入；迁移测试必须在 disposable PostgreSQL 实跑，skip 只能记录 blocked；重新执行定向、全量和 OpenAPI 合同测试。

修改对象：主审计测试门禁 task；Assistant、Provider、LightGBM、Metrics、DAM owner 各自的测试 fixture 与 migration/OpenAPI 测试。

预期效果：定向测试 collection 与断言均通过，迁移 expand/backfill/contract 有真实 PostgreSQL 证据，失败不再被 skip 或路径错误掩盖。

当前四态：implemented；tested；verified；已解除 BE-CONTRACT-04、PG-SKIP-04（真实 async PostgreSQL 迁移与全量回归见 `verify-report-20260830.md`）。

独立验收：`Set-Location apps/api/content; python -m pytest -q <域定向测试>`；`python -m pytest -q`；`alembic heads; alembic current; alembic upgrade head`；`$env:CONTENT_DAM_POSTGRES_URL=...; python -m pytest -q tests/test_dam_postgres_migration.py`。

## 问题 8：24 小时自动拉取链仍可达

问题：运行路径仍保留 24 小时 metrics poll/reconcile/sync 任务和 deadline 测试。

原因：旧 `CONTENT_EXECUTOR_POLL_WINDOW_HOURS=24`、`submit_external_publish_poll_task`、`restart_external_publish_poll_task` 及相关 worker/test 未从产品路径退役。

解决方案：保留必要的旧输入拒绝 guard，但禁用 public polling、reconcile、delayed scraping 和 queued legacy task 的新 TaskRun/写入；删除或改写 24h 成功语义测试，保留稳定负向测试。

修改对象：`implement-content-metrics-roi-governance` 的 metrics scheduling/executor/task tests；历史 `add-platform-draft-confirmation-metrics-loop` 仅作 superseded 记录。

预期效果：手工 cumulative snapshot 是唯一 metrics 写入路径，任何 legacy poll 调用均 fail-closed 且不产生 TaskRun 或 snapshot。

当前四态：implemented blocked；tested blocked；verified blocked；blocker METRICS-POLL-08。

独立验收：`rg -n "POLL_WINDOW|poll_task|reconcile|sync_metrics|24.?hour|24h" apps/api/content`；运行 metrics 定向测试；对禁用 route/worker 断言无新 TaskRun、无 snapshot 写入。

## 问题 11：旧 interactions 语义残留

问题：Instagram provider raw `total_interactions` 仍可能进入旧 aggregate 语义，需与 canonical metrics contract 明确区分。

原因：上游原始字段名与产品 aggregate key 相同，旧映射容易被 DTO、storage、报告或 ROI 消费者复用；当前代码仍存在 alias 映射。

解决方案：按已确认裁决保留 `total_interactions` 仅作为 Instagram ingest alias，归一化为 `instagram_action_total`；canonical DTO、storage、报告、ROI、OpenAPI 和前端类型禁止旧 aggregate key，migration 递归清理历史 aggregate keys 且不伪造分项事实。

修改对象：`implement-content-metrics-roi-governance` 的 catalog、metrics write/read、migration、DTO/OpenAPI 和合同测试。

预期效果：兼容上游原始响应但不恢复旧 interactions 产品能力；旧客户端稳定 422，历史 JSON 清理可审计，ROI 只读分项与 direct attribution。

当前四态：implemented partial；tested blocked；verified blocked；blocker METRICS-INTERACTIONS-11。

独立验收：`python -m pytest -q tests/test_platform_metrics_catalog.py tests/test_strategy_simulation_roi_v2.py`；旧字段 422 测试；migration JSON cleanup 测试；静态/live OpenAPI 递归 diff。

## 问题 12：Oransim 真实 Provider、凭证和 binding 未形成证据

问题：当前 Compose 使用 `LLM_MODE=mock`、API 使用 compatibility 模式，缺真实 Provider/binding 和双 Workspace 真实响应证据。

原因：环境尚未切到真实 approved active credential、scene binding 和 Workspace authorization；现有 playbook 仍有 mock-fallback/历史通过记录。

解决方案：复用既有 global credential、scene resolver、Workspace reference 和 adapter，完成 approved/active/binding/authorization 证据；Persona 仅接受 8 条 `source=llm` 完整响应，任何 mock、fallback、parse error、timeout 均 fail-closed。

修改对象：`refine-oransim-provider-settings`、`implement-content-lightgbm-persona-routes` 的 provider/runtime/spec/tasks；主审计只收集对象级和浏览器证据。

预期效果：两个 Workspace 的真实 Cookie 请求使用确定性 Provider 继承；无 secret 泄露、无平行 client/store/fallback；真实 Persona snapshot 含 provenance 和零 parse error。

当前四态：implemented partial；tested blocked；verified blocked；blocker PROVIDER-REAL-12。

独立验收：Provider/LightGBM 定向 pytest；fresh Compose 将 `LLM_MODE` 切到真实 provider 后执行 8-Soul probe；双 Workspace Cookie API/DB 复读；三浏览器回放；检查 snapshot `source=llm`、provider/model/config、hash 和 failure source。

## 问题 17：Assistant 13 条旧数据清理与 contract 未形成授权证据

问题：旧 `assistant_memories`、旧 `memory_entries` 和无 scope MCP token 的一次性清理、token 重签及 contract migration 尚未由最新授权环境证明。

原因：数据库当前计数为零不能证明执行过授权 CLI；tasks 3.5/11.8 未完成，handover 仍保留旧环境计数，confirm/cancel/provider-failure 终态证据不完整。

解决方案：在用户确认目标环境后执行一次性 cleanup CLI，输出脱敏计数并复读 13 条目标记录；重签 scoped MCP token；按 expand → cleanup/backfill → contract 顺序运行 migration；补 confirm/cancel/provider-failure 一次执行、零副作用和终态持久化测试。

修改对象：`refactor-assistant-pi-runtime-memory` 的 cleanup CLI、migration、MCP token、Assistant action tests/tasks；主审计只复核证据。

预期效果：13 条目标旧数据精确清理且业务表不受影响，旧 token 稳定拒绝，新 scoped token 可协商后失效，contract migration 可安全执行，确认/取消/失败链可回放。

当前四态：implemented partial；tested blocked；verified blocked；blocker ASSIST-CLEANUP-17。

独立验收：Assistant 定向 pytest、`pnpm test/typecheck/build`（pi-runtime）；cleanup 前后 SQL 计数；MCP initialize/DELETE/401 复读；confirm/cancel/provider-failure API/DB/SSE 证据；`alembic upgrade head`。

## 问题 19：历史与当前 acceptance 文档冲突

问题：playbook、matrix、handover 和主审计文档同时保留历史“通过”和当前“联合验收阻塞”，读者无法判断当前签署状态。

原因：历史证据未按 run/revision 与当前环境隔离，文档修改后未重跑对应业务链，旧 Provider/Persona/DAM 证据仍被误读为现状。

解决方案：统一四态定义、当前 run revision、owner、解除条件和清理条件；历史记录只保留为不可签署线索；修改 matrix/playbook 后重跑受影响链路并记录唯一 run evidence，不提前勾选或 archive。

修改对象：`close-content-canonical-audit-failures` 的文档与验收 task；主审计独占 `docs/Content/00-AGENT-HANDOVER.md`、静态 OpenAPI、全局 matrix/playbook。

预期效果：所有当前结论可由最新证据唯一推导，历史通过不再覆盖 blocker，文档、代码、测试、契约和真实验收状态一致。

当前四态：implemented；tested；verified；已解除 DOC-DRIFT-19 的 change-local 文档门禁；全局 handover/playbook 的最终归档仍受未选问题与外部 blocker 约束。

独立验收：`openspec status --change "<CHANGE_NAME>" --json`；`openspec validate <CHANGE_NAME> --strict`；`git diff --check`；重跑受影响 acceptance matrix/playbook 链路并核对 revision、owner、四态。
