## 1. 文档、租约与 canonical 口径

- [x] 1.1 取得 `frontend/tests/canonical-real-rerun-20260824.spec.ts`、Offer、Asset、Nginx 与主审计文档的文件 lease；记录当前 dirty worktree 基线，不覆盖其他 owner 改动。
- [x] 1.2 以 106 个 `matrix_id` 为唯一分母，写入 change-local 决策表：58 `verified`、31 `tested`、10 `failed`、7 `blocked`，逐项映射 owner、断言、解除条件和清理条件；历史通过只保留线索。
- [x] 1.3 已取得主审计 lease，并将同一四态、责任、解除条件和清理规则同步到 `docs/Content/25-UNIFIED-AUDIT-LEDGER-20260824.md` 与 `docs/playbook/browser-click-acceptance.md`；未修改静态 OpenAPI、handover 或其他 owner 内容。
- [x] 1.4 定义 append-only run record 与 106-ID canonical projection 的去重规则，确保每个重放记录保留 HTTP、trace、evidence path、owner、failure reason 和 cleanup，且同一 `matrix_id` 不产生歧义分母。

## 2. 验收契约与 fixture 修复

- [x] 2.1 将 canonical runner 的状态改为由已执行的操作和断言导出；删除 `AI-SCENE-01`、`ASSET-AI-01`、`OFFER-10`、`UI-01`、`SIM-02`、`STUDIO-02~04` 等预填结果。每个 31-row operation 完成后立即追加到 `runs-20260825.jsonl`。
- [x] 2.2 把 `DCI-MCP-01` 拆为无 token 的 exact `/mcp` 401 负向用例，把 `DCI-MCP-02` 改为现有 scoped disposable token 的 authenticated `initialize`、协议协商、删除与失效复读。
- [x] 2.3 把 `REPORT-02` 改为当前语义 heading/role 与刷新断言；通过现有 Script Writer/Prediction task 取得真实 completed snapshot 后建立 immutable report fixture，并复用既有 platform normalizer 比较绑定；以真实 source-card/focus DOM 重新回放 `UI-01`，不沿用静态历史结果。
- [x] 2.4 使用 disposable Offer-scoped BrandKit 完成 `BRAND-02~05` 的资料、颜色/字体、Logo/Asset、voice job 单独操作、终态和 DELETE/404；不创建第二个 Workspace singleton。
- [x] 2.5 复用现有 AI Provider acceptance test 完成 `AI-SCENE-01` 与 `ASSET-AI-01` 的安全场景写入、真实调用/终态、失败分支、恢复与精确清理；Provider 不可用时保留 `blocked`，不预填 `failed`。最终 replay 为 Asset done/TaskRun completed、scene API reread、invalid-model failed branch，且 fixture cleanup 均为 DELETE/404。
- [x] 2.8 读取 active Codex-compatible LLM 的 `has_key`/approval、scene binding 和 Workspace authorization；若配置完整，仅通过现有 API 补齐 `vision_llm` scope/binding，然后复用既有 Provider acceptance fixture 重放 6 个 Provider-terminal ID。已完成 preflight、同一 config credential replacement、vision scope/binding 和六项 trace-complete terminal replay；最新 canonical 均为 `verified`。
- [x] 2.6 按 `tested-closure-decision-table.md` 回放 25 个 local `tested` ID；逐项由 fresh operation 收口为 `verified` 或 `failed`，不得以 GET/UI 可达性替代操作、刷新和清理。
- [x] 2.7 按同表回放 6 个 Provider-terminal `tested` ID；仅使用既有授权与 adapter，无法安全取得终态时写明 owner/解除条件并收口为 `blocked`。本轮已取得真实终态并以 HTTP、trace、API/DB、refresh、DELETE/404 收口为 `verified`。

## 3. Content-owned 最小实现

- [x] 3.1 在 production 与 Compose-mounted development Nginx 配置增加 exact `/mcp` 到同一 API upstream 的代理，并保留 `/mcp/` legacy transport 和既有 token boundary；为 401/200 协商各加定向回归。
- [x] 3.2 在现有 UI namespace 抽取三处同构 page-local pager 并复用到 Offer，绑定 `offersApi.list` 的 `page`、`page_size`、`total`、刷新和末页删除后的页码钳制；不创建 API、store 或 DTO。
- [x] 3.3 在 Asset `asset_tagging/vision_llm` 调用边界把 Stub、scene、secret 和 Provider 解析失败映射为既有 Asset/TaskRun failed terminal，并清空 stale tags/confidence；保留元数据、文件、TaskRun 和 retry 主干。
- [x] 3.4 读取运行 worker 的脱敏环境投影，确认其 Provider decrypt-key material 与 API 一致；仅在缺失时通过现有 Compose env 投影补齐，不输出或记录密钥值。
- [x] 3.5 固定 mounted frontend pnpm `10.12.0`、Compose Node image tag 与 Corepack latest 行为，设置非交互 CI 安装并持久化现有 Corepack 缓存；标准 frontend command 必须能提供 `/login` 和首个 Next chunk 的 HTTP 200。
- [x] 3.6 修正 canonical runner 的真实页面导航前置与运行时断言：展开现有侧栏手风琴后再点击目标链接，使用 `/health`，接受带完整 shell/chunk 证据的 `304`，不把合法缓存响应或错误 API 路径记为失败。

## 4. 定向与相关回归

- [x] 4.1 运行 Asset/provider 定向 Python 测试，补充 Stub/解密失败/scene 失败不写 `done` 的回归，并运行相关 TaskRun/cleanup 测试。
- [x] 4.2 运行 Offer、BrandKit、Reports、MCP 与 canonical browser 的定向 Node/Playwright 测试；每个 ID 实际执行其声明的操作。
- [x] 4.3 运行受影响后端全量、前端静态集合、typecheck、build、lint 与 OpenSpec strict；失败按 owner 归档，不用 skip 改写为通过。

## 5. 真实验收、状态更新与清理

- [x] 5.1 使用当前 worktree fresh Compose、Golden Cookie 和 Chromium/Firefox/WebKit 回放已解除的 Content-owned IDs，执行点击→API/DB 复读→刷新→失败/重试→精确清理→DELETE/404。
- [x] 5.2 `A11Y-01`、`CAP-GATE-04`、`PUBLISH-07` 保持 DAM real external `blocked`，直到 manifest/provider/IAM/secret/observability 与 real-only keyboard harness 就绪；不点击审批、外发或发布。
- [x] 5.3 `SIM-02`、`STUDIO-02~04` 仅在允许的 Provider 终态前置可用时重放；否则记录 Provider owner、解除条件、零外发并保持 `blocked`。
- [x] 5.4 每个完成 ID 立即追加唯一 run evidence、刷新 canonical 106-ID projection，并清理临时脚本、token、cookie、Offer、BrandKit、Asset、TaskRun、Creation 与测试文件；本轮复核 `frontend/test-results` 仅保留 `.last-run.json`，八个历史截图目录均不存在；审计 disposable Creation/Job/Channel 已通过 API 删除，Workspace prediction 设置已恢复。

## 6. 2026-08-25 三角度 failed 收口续项

- [x] 6.1 以最新 JSONL 统计冻结 `58 verified / 31 tested / 10 failed / 7 blocked`，并在 `docs/Content/27-CONTENT-FAILED-TRIAGE-AND-RELEASE-GATE-20260825.md` 的文档先行执行契约中为每个 ID 绑定需求、断言、owner、解除条件、清理条件和唯一 run 记录规则；global matrix/playbook 仍待 main-audit lease。
- [x] 6.2 角度一：重放 `BRAND-02~05`、`OFFER-10`、`REPORT-02`、`UI-01`；修复现有 fixture/契约/页面状态缺口，复用现有 API、service、组件、DTO、状态机，完成 API/DB、刷新、失败/重试和 DELETE/404 证据。
- [x] 6.3 角度二：读取 `AI-SCENE-01`、`ASSET-AI-01` 的既有 Provider `has_key`、active config、scene binding、Workspace authorization；配置完整才执行真实 terminal success/failure/timeout，配置不完整则记录 Provider owner 并保持 `blocked`。
- [x] 6.4 角度三：重放 `DCI-MCP-02` 的 exact `/mcp` authenticated initialize、协议协商、token 删除和失效复读；与无 token 401 负向路径分离，不记录明文 token。
- [x] 6.5 每项完成立即追加 canonical JSONL，保留 HTTP、trace、evidence path、owner、失败原因和清理结果；禁止预填状态、mock、fallback、第二 client/store/DTO 或平行实现。
- [x] 6.6 完成定向测试、相关测试、OpenSpec strict、build/lint/typecheck 和真实 Compose/Cookie/浏览器回放；只有 Content-owned failed 清零且剩余 Provider/DAM blocker 具备解除条件时，才提交生产测试准入评审，不执行部署或外发。

## 7. 2026-08-28 选定审计问题局部收口

- [x] 7.1 [问题1][BUILD-ROOT-01] 按现有 frontend owner 修复 Next/Turbopack workspace root 与 immutable Compose build；独立验收：`pnpm --dir frontend build`、`docker compose build frontend`、`Invoke-WebRequest http://localhost:18081/login` 和首个 Next chunk HTTP 200。四态：implemented / tested / verified；证据见 `verify-report-20260830.md`。
  - 当前 run revision：`HEAD 11b1634eb545aa36eca30a71076eabe5a002dfd5` 加当前工作区改动；build、Compose image、18081/login、首个 chunk 与普通 Chromium Cookie 页面链路均已复验，当前问题 1 `verified`。Firefox 与 Publish snapshot 属其他附加验收范围，不回退本问题结论。
- [x] 7.2 [问题2][FE-CONTRACT-02] 收口受影响前端静态合同、共享 API/helper、拒绝态与两个 UI delta spec；独立验收：`node --test frontend/tests/*.test.mjs`、`pnpm --dir frontend typecheck`、`pnpm --dir frontend build`、两个 UI change strict validate。四态：implemented / tested / verified；196/196、typecheck/build、strict 与普通 Chromium 证据见 `verify-report-20260830.md`。
  - 当前 run revision：`HEAD 11b1634eb545aa36eca30a71076eabe5a002dfd5` 加当前工作区改动；静态合同 196/196、typecheck/build、strict、目标 lint 与普通 Chromium Cookie 页面链路均已通过，当前问题 2 `verified`。Publish snapshot 与 Firefox 属其他附加验收范围，不回退本问题结论。
  - 本轮复验约束：Firefox 仅单次重跑；若仍 `browserContext.newPage` 初始化失败，必须请求可用浏览器运行环境，不能用 Chromium/WebKit 替代三浏览器闭环。
- [x] 7.3 [问题3][DUP-03] 运行跨前后端重复 client/DTO/ledger/state-machine/component/fallback 扫描，按 owner 删除或委托既有能力并补负向测试；独立验收：`rg -n "axios|fetch\\(|class .*Client|interactions|total_interactions|Stub|mock|fallback" frontend apps/api/content` 加各域定向合同测试。四态：implemented / tested / verified；扫描结果与兼容 guard 解释见 `verify-report-20260830.md`。
- [x] 7.4 [问题4][BE-CONTRACT-04][PG-SKIP-04] 修复 fake/session、路径和 OpenAPI collection failure，在 disposable PostgreSQL 实跑 migration；独立验收：域定向 pytest、`python -m pytest -q`、`alembic heads/current/upgrade head`、`python -m pytest -q tests/test_dam_postgres_migration.py`。四态：implemented / tested / verified；全量 525 passed/0 failed、迁移 3 passed、OpenAPI diff=0，见 `verify-report-20260830.md`。
- [x] 7.5 [问题19][DOC-DRIFT-19] 统一当前 run revision、四态、owner、解除/清理条件，历史通过降级为非签署上下文；修改 matrix/playbook 后重跑受影响业务链。独立验收：所有目标 change `openspec status --change ... --json`、strict validate、`git diff --check` 与最新 matrix/playbook run evidence。四态：implemented / tested / verified；当前报告、strict/status 与普通 Chromium 链路见 `verify-report-20260830.md`。

### 2026-08-31 main-integration audit run

Task 5.4 is closed: `frontend/test-results` contains only `.last-run.json` and
the disposable Provider/Metrics acceptance rows created during this run were
deleted through existing APIs. Tasks 7.1-7.5 are closed for the selected audit
scope with current-worktree evidence in `verify-report-20260830.md`; Metrics
send-fact, external platform executor and Assistant historical-provenance
blockers remain owned by their domain changes.
