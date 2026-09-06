# 2026-08-28 选定审计问题记录

本记录只覆盖问题 1、2、3、4、8、11、12、17、19。每项使用 implemented / tested / verified / blocked 四态；历史通过记录不构成当前签署。所有 task 在主审计复核前保持未勾选。

## 问题 1：前端 production build 失败

- 归属 change：`close-content-canonical-audit-failures`；分摊：`fix-content-publish-acceptance-gaps`、`restructure-content-workshop-and-publish-center`
- task：`7.1 BUILD-ROOT-01`
- 问题：Next/Turbopack 将 `frontend/src/app` 误识别为 workspace root，生产构建和 fresh Compose chunk 无法证明可用。
- 原因：前端 workspace/package-manager 边界、Compose 镜像与 Corepack 固定不一致。
- 解决方案：固定 workspace root、Node/pnpm/Corepack 和 immutable frontend image；在当前 worktree fresh Compose 验证 `/login` 与首个 Next chunk HTTP 200。
- 修改对象：`frontend/package.json`、Next 配置、`docker/content/docker-compose.yml`、构建文档与 change-local evidence。
- 预期效果：`pnpm --dir frontend build`、镜像构建和运行时首屏请求稳定通过。
- 独立验收：`pnpm --dir frontend typecheck`; `pnpm --dir frontend build`; `docker compose build frontend nginx`; `Invoke-WebRequest http://localhost:18081/login`。
- 当前四态：implemented partial / tested blocked / verified blocked。

## 问题 2：前端静态合同与 UI delta 不完整

- 归属 change：`close-content-canonical-audit-failures`；分摊：`restructure-content-workshop-and-publish-center`、`fix-content-publish-acceptance-gaps`、`fix-content-settings-oransim-runtime-routing`、`refine-content-surface-clarity`、`refine-content-workbench-ui-parity-round-2`、`refine-content-legacy-ui-parity`
- task：`7.2 FE-CONTRACT-02` 及各分摊 change 的 `2026-08-28` 收口 task。
- 问题：193 项前端静态测试仍有失败，且 UI change 必须以真实 delta spec 通过 strict validate。
- 原因：页面文案、共享 API/helper、拒绝态和历史静态断言发生漂移；部分 change 只有任务没有 delta。
- 解决方案：按 owner 修复受影响合同，复用 `contentApi`/SWR/共享类型与既有组件；补 delta spec 后重跑 typecheck/build 和桌面/窄屏回放。
- 修改对象：各分摊 change 的 `specs/*/spec.md`、`tasks.md`、对应页面与静态测试。
- 预期效果：静态合同清零，两个 UI change strict 通过，运行时路径与文档一致。
- 独立验收：`node --test frontend/tests/*.test.mjs`; `pnpm --dir frontend typecheck`; `pnpm --dir frontend build`; 两个 UI change 的 `openspec validate --strict`。
- 当前四态：implemented partial / tested blocked / verified blocked。

## 问题 3：重复 client/DTO/账本/状态机/组件/fallback

- 归属 change：`close-content-canonical-audit-failures`
- task：`7.3 DUP-03`
- 问题：请求层仍存在独立 SSE token/fetch 逻辑，旧 aggregate alias 与兼容路径残留，需证明没有第二套成功能力。
- 原因：历史兼容实现未完成退役，认证/request 和旧指标语义存在旁路。
- 解决方案：扫描并删除或委托既有实现；兼容 guard 只能拒绝旧输入；为每个退役路径补负向回归。
- 修改对象：`frontend/src/lib/request/*`、Content metrics/provider/publishing 运行路径、相关测试和 change-local evidence。
- 预期效果：每类能力只有一个 client、DTO、账本、状态机、组件和成功路径。
- 独立验收：`rg -n "axios|fetch\\(|class .*Client|interactions|total_interactions|Stub|mock|fallback" frontend apps/api/content` 加域定向合同测试。
- 当前四态：implemented partial / tested blocked / verified blocked。

## 问题 4：后端测试合同漂移与 PostgreSQL migration skip

- 归属 change：`close-content-canonical-audit-failures`；分摊：Assistant、Metrics、Provider、LightGBM、DAM changes。
- task：`7.4 BE-CONTRACT-04`、`PG-SKIP-04`
- 问题：fake/session、路径层级和 OpenAPI collection failure 尚未清零，迁移测试缺数据库时 skip。
- 原因：测试替身未跟随新参数，容器路径假设失效，真实 PostgreSQL URL 未在验收环境提供。
- 解决方案：修复测试合同和路径解析；在 disposable PostgreSQL 执行 expand -> backfill/显式清理 -> contract，核对 approved/sent 不变。
- 修改对象：后端定向测试、迁移测试、Alembic evidence、OpenAPI collection helper。
- 预期效果：后端定向/全量测试可收集并通过，迁移不以 skip 代替证据。
- 独立验收：域定向 pytest、`python -m pytest -q`、`alembic heads/current/upgrade head`、`python -m pytest -q tests/test_dam_postgres_migration.py`。
- 当前四态：implemented partial / tested blocked / verified blocked。

## 问题 8：24 小时自动拉取链残留

- 归属 change：`implement-content-metrics-roi-governance`
- task：`7.1 METRICS-POLL-08`
- 问题：`CONTENT_EXECUTOR_POLL_WINDOW_HOURS=24` 及 external publish poll/restart 符号仍可达或未完成负向证明。
- 原因：旧 executor reconciliation 兼容链未完全退役。
- 解决方案：从运行路径和可达 UI 移除自动 polling；兼容 guard 只拒绝旧输入；补测试证明不会 enqueue/restart 自动 poll。
- 修改对象：Metrics/publishing executor 调度代码、配置、测试和 change-local evidence。
- 预期效果：系统不再执行或恢复 24 小时自动拉取，旧输入稳定拒绝。
- 独立验收：`rg -n "POLL_WINDOW|poll_task|reconcile|sync_metrics|24.?hour|24h" apps/api/content`; metrics/poll 定向 pytest；无新 TaskRun/snapshot 证据。
- 当前四态：implemented blocked / tested blocked / verified blocked。

## 问题 11：旧 interactions 语义边界

- 归属 change：`implement-content-metrics-roi-governance`
- task：`7.2 METRICS-INTERACTIONS-11`
- 问题：Instagram provider raw `total_interactions` alias 与对外旧 aggregate key 的边界必须固定。
- 原因：provider payload 使用旧原始字段，而 canonical DTO/storage/report 必须禁止 generic aggregate。
- 解决方案：待业务确认后，优先采用“仅内部 ingest alias -> `instagram_action_total`；DTO/storage/report/OpenAPI/frontend 不暴露旧 key”；补 422 与 cleanup migration 测试。
- 修改对象：`platform_metrics_catalog.py`、metrics DTO/service/report/ROI、OpenAPI/static types、cleanup migration 与测试。
- 预期效果：兼容 provider 原始 payload，同时唯一 canonical 账本不恢复 interactions 聚合。
- 独立验收：catalog/ROI pytest、旧字段 422、migration cleanup、live/static OpenAPI 递归 diff。
- 当前四态：implemented partial / tested blocked / verified blocked；等待业务确认。

## 问题 12：Oransim 真实 Provider/binding 与 Persona 证据

- 归属 change：`refine-oransim-provider-settings`（credential/binding/fail-closed）；`implement-content-lightgbm-persona-routes`（snapshot/provenance/runtime）。
- task：两 change 的 `4.1 PROVIDER-REAL-12`。
- 问题：当前 Compose 使用 mock，缺 8 条 `source=llm`、双 Workspace Cookie/DB 复读和真实 snapshot provenance。
- 原因：真实 credential、scene binding、provider 响应和浏览器证据不可复验。
- 解决方案：复用既有 resolver/adapter，完成 approved credential、binding、非 mock 8-Soul probe、fail-closed failure、snapshot/provenance 和双 Workspace 回放。
- 修改对象：Provider/Prediction 专属代码、测试、fresh Compose evidence；不新增 client/store/fallback。
- 预期效果：真实 provider 成功与失败终态可追溯，密钥不落日志/DTO，外部声明有证据。
- 独立验收：两组 prediction/provider pytest；fresh Compose 非 mock probe；双 Workspace API/DB 复读；三浏览器 Cookie 回放。
- 当前四态：implemented partial / tested blocked / verified blocked。

## 问题 17：Assistant 13 条旧数据、contract、MCP 与动作终态

- 归属 change：`refactor-assistant-pi-runtime-memory`
- task：`12.1 ASSIST-CLEANUP-17`
- 问题：数据库为零不能证明已执行授权 cleanup；缺少 13 条精确删除、scoped token 重签、contract 和 confirm/cancel/provider-failure 当前证据。
- 原因：一次性操作依赖目标环境确认，历史 handover 记录与当前 DB 状态未形成可审计链。
- 解决方案：记录 cleanup 前后计数与命令身份；只删除目标 13 条；重签 token；执行 expand/backfill/contract；回放确认、取消、重复确认和 provider failure，核对非目标表不变。
- 修改对象：Assistant cleanup CLI、MCP token、migration/test/evidence；不改 Metrics/Prediction/DAM。
- 预期效果：旧数据清理可复核，token 旧值 401，新值 scoped，动作终态稳定且无重复副作用。
- 独立验收：Assistant pytest、pi-runtime test/typecheck/build、cleanup 前后 SQL、MCP initialize/DELETE/401、confirm/cancel/provider-failure API/DB/SSE、`alembic upgrade head`。
- 当前四态：implemented partial / tested blocked / verified blocked。

## 问题 19：历史/current 验收文档冲突

- 归属 change：`close-content-canonical-audit-failures`
- task：`7.5 DOC-DRIFT-19`
- 问题：playbook/matrix 同时保留历史通过和当前联合验收阻塞，容易把旧证据误当当前签署。
- 原因：历史记录未明确降级为上下文，修改矩阵后未重放受影响业务链。
- 解决方案：统一当前 run revision、四态、owner、解除/清理条件；历史只能作 non-signing context；修改后重跑并链接新 run evidence。
- 修改对象：主审计 handover、matrix、playbook、audit closure 和 change-local evidence。
- 预期效果：任何当前 task 的状态都能由当前 run 唯一复现，外部/DAM 保持 `[ ] / blocked`，不提前 archive-ready。
- 独立验收：目标 change `status --change --json`、strict validate、`git diff --check`、最新 matrix/playbook run evidence 与受影响业务链重放。
- 当前四态：implemented partial / tested blocked / verified blocked。
