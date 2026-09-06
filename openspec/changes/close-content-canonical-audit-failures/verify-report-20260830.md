# 2026-08-30 当前验证报告

本报告覆盖审计问题 1、2、3、4、8、11、12、17、19。结论按 implemented / tested / verified / blocked 四态记录；普通 Chromium 网页验收是当前硬门禁，多浏览器仅作附加证据。历史 run 不计入当前签署。

## 当前 revision 与公共门禁

- revision：当前 worktree `HEAD 11b1634eb545aa36eca30a71076eabe5a002dfd5` 加未提交改动。
- `pnpm --dir frontend typecheck`：通过。
- `pnpm --dir frontend build`：通过；Next 16.2.6 Turbopack 产出 `/login`、`/content`、`/settings`、`/content/reports`、`/content/publish` 等路由。
- `node --test frontend/tests/*.test.mjs`：196 passed，0 failed，0 skipped。
- 后端定向合同与迁移：通过；async PostgreSQL 下迁移 3 passed，Metrics/Prediction/Assistant 组合定向通过。
- 后端全量：525 passed，5 skipped，0 failed；5 个 skip 属外部 provider/DAM 条件，不伪装成通过。
- `git diff --check`：exit 0；仅有换行格式提示。
- live/static OpenAPI：对象递归相等；两侧 226 paths、305 schemas，diff 0。
- Compose：当前 API、frontend、nginx、PostgreSQL、worker、Oransim、PI runtime 均 healthy。

## 普通浏览器证据

- Golden Seed Chromium Cookie/RBAC：5 passed；source/clone 两 Workspace 的 workspace_admin/content_user 均被拒绝 Provider 控制面，super_admin 可读取两个 Workspace 安全面。
- Golden super-admin 的 Content reachable Assistant/image/reports/script 路由回放：Chromium 1 passed（2026-08-30）；此前一次重复登录因 API rate limit 进入登录页已从当前通过统计排除。
- 外部平台 executor 与缺失真实 DAM/provider 仍保持 blocked；Oransim prediction 已通过当前 API 的 approved non-mock Provider 真实双 Workspace probe，普通网页功能不因附加浏览器矩阵伪造为 verified。

## 任务四态

### 已收口

- 问题 1 / BUILD-ROOT-01：implemented、tested、verified；build、Compose 健康、`/login` 与 Next chunk 已复验。
- 问题 2 / FE-CONTRACT-02：implemented、tested、verified；196 个静态合同、typecheck、production build 通过；两个 UI change strict validate 通过。
- 问题 3 / DUP-03：implemented、tested、verified；扫描确认请求统一走 `contentApi`/既有 API helper，旧字段仅保留 ingest/拒绝测试，未发现新增 ledger/client/DTO/state-machine/fallback 产品能力。
- 问题 4 / BE-CONTRACT-04、PG-SKIP-04：implemented、tested、verified；定向/全量后端、真实 async PostgreSQL migration、OpenAPI 递归 diff 均通过。
- 问题 19 / DOC-DRIFT-19：implemented、tested、verified；本报告冻结当前 revision、四态、owner、解除条件；历史证据明确不可签署。受影响普通 Chromium 链路已重跑。

### 保持阻断

- 问题 8 / METRICS-POLL-08：implemented、tested、verified blocked；24 小时 poll/sync API 已 fail-closed，负向测试通过；当前 Compose 尚缺一个带合法 immutable metrics snapshot 的 PATCH→ledger→report/diagnostic 200→DB 复读全链，任务保持 `[ ]`。
- 问题 11 / METRICS-INTERACTIONS-11：implemented、tested、verified blocked；Instagram `total_interactions` 仅作 ingest alias，canonical DTO/storage/report/ROI/OpenAPI 禁止旧 aggregate，合同和 migration 通过；仍缺当前 Compose 合法 snapshot 的真实 metrics 写入/报告复读证据，任务保持 `[ ]`。
- 问题 12 / PROVIDER-REAL-12：implemented、tested pass、verified partial；Provider/Prediction 定向测试通过，两个授权 Workspace 已通过当前 API 的真实 non-mock probe，分别得到八条 `source=llm` Soul provenance、`parse_error_count=0`、bounded calibration 与 immutable snapshot。Compose/orchestration 与 authenticated browser replay 仍未形成当前 revision 的完整证据，Provider change 的 real-run task 保持 `[ ]`。
- 问题 17 / ASSIST-CLEANUP-17：implemented partial、tested pass、verified blocked；cleanup CLI、MCP token 失效和 contract migration 测试通过；当前数据库/备份均已是零，缺可授权复演的历史 12+1 条旧数据及清理前后证据，任务保持 `[ ]`。

## 未完成项的统一解除条件

- Metrics：在同一当前 Compose revision 创建合法 prediction snapshot 绑定的 disposable PublishingJob，执行手工 metrics 写入、ledger/report/diagnostic 读取和 PostgreSQL 复读；不得恢复 24 小时自动拉取。
- Provider/Prediction：注入 approved non-mock credential，执行两个 Workspace 的真实 Cookie 8-Soul probe，持久化脱敏 provenance/snapshot，确认 `source=llm` 且零 parse error。
- Assistant：仅在目标数据环境有明确授权且能证明 12+1 来源时执行 cleanup；否则不构造历史数据、不标记 verified。

## 2026-08-31 主审计复验增补

- 普通 Chromium 仍为硬门禁；前端 API 页面可达，未将 Firefox/WebKit 作为阻断。
- 真实 Provider：在 Golden Workspace 与多租户复验 Workspace 各执行一次既有 prediction review 链；两条响应均为 `profile=lightgbm_persona_accuracy`、`persona_source=llm`、`provider=openai`、`parse_error_count=0`，各自产生 immutable `prediction_snapshot_id`。本次使用的已批准 provider config 未写入密钥。
- 真实 Provider 的 disposable Creation、StrategySimulationReview、PublishingJob、Channel 已通过现有 DELETE API 清理；两个 Workspace prediction override 已删除并复原为 `global_default/lightgbm_fast`。
- `frontend/test-results` 复核仅保留 `.last-run.json`，未发现历史截图目录；因此任务 5.4 已勾选。
- 外部平台 executor 仍因所有可用平台账号 `unverified/expired` fail-closed；未伪造 `draft_saved`、`completed` 或 remote id。Metrics PATCH 前置的 confirmed-send fact 因此仍是 blocked，问题 8/11 不得改为 verified。
