主审计需发送继续审计以唤醒

# Metrics audit receipt 2026-08-29

主审计接管记录：Metrics 执行线程 `019fe741-0f8a-7593-aad0-0df5128bc4f2` 已结束，但平台拒绝其主动唤醒主审计线程，错误为 `MCP tool call requires approval, but approval policy is never`。本记录保存其当前回执，不替代真实 PostgreSQL、Compose 或浏览器证据。

## Scope

- 问题8 `METRICS-POLL-08`：源码精确扫描显示 `poll_task` 仅保留 fail-closed 入口，`sync_metrics` 仅为阶段枚举，未发现 `POLL_WINDOW`；其余 `reconcile/24h` 命中属于非 Metrics 域。
- 问题11 `METRICS-INTERACTIONS-11`：`total_interactions` 仅出现在 Instagram ingest alias 和旧字段过滤集合；canonical DTO/storage/report/ROI/frontend/OpenAPI 不暴露旧 aggregate。目录边界为 `instagram_action_total`。

## Evidence mapping

| Requirement/scenario | Code | Test / command | Real evidence | State |
|---|---|---|---|---|
| 24h polling cannot create work | `publishing_service.py` fail-closed poll methods; executor/task guards | precise source scan; metrics contract checks | Docker/Compose unavailable | implemented; tested blocked; verified blocked |
| Instagram alias normalizes to canonical key | `platform_metrics_catalog.py` Instagram alias; canonical consumers | catalog/ROI/legacy schema checks | PostgreSQL cleanup not run | implemented partial; tested blocked; verified blocked |
| No legacy OpenAPI exposure | runtime schema and static snapshot | recursive live/static diff: components equal, 224 common paths equal; live-only `/health`, `/health/oransim` | live service diff only, no fresh Compose | tested partial; verified blocked |

## Commands and exit codes

- `openspec status --change implement-content-metrics-roi-governance --json`: 0
- `openspec validate implement-content-metrics-roi-governance --strict`: 0
- `git diff --check`: 0
- requested metrics pytest: 1 during collection because environment supplied sync `psycopg2` to SQLAlchemy async engine; no valid PostgreSQL test run
- Docker/Compose and Alembic migration: 1 because Docker named pipe/config permission was denied and database URL was overridden with a sync driver
- recursive live/static OpenAPI diff: 0 for comparison; live-only `/health` and `/health/oransim` remain a main-audit contract discrepancy

## Duplicate-capability scan

No second Metrics client, DTO, store, ledger, state machine, component, or success fallback was introduced by this rerun. Legacy names remain only at the documented ingest/filter or fail-closed guard boundaries.

## Outstanding tasks and blockers

- `tasks.md` 7.1 and 7.2 remain `[ ]`.
- `PG-SKIP-04`: provide disposable PostgreSQL and execute expand/backfill/contract, proving historical `approved`/`sent` unchanged.
- `BUILD-ROOT-01`/Compose runtime and live Cookie/browser evidence remain outside this Metrics rerun.
- Main audit must send `继续审计` or otherwise resume the next serial phase because cross-thread wakeup was rejected.

四态结论：7.1 `implemented blocked / tested blocked / verified blocked`; 7.2 `implemented partial / tested blocked / verified blocked`。不得据此 archive 或标记 archive-ready。

## Current superseding snapshot (2026-08-29)

The preflight above is retained as historical context only. It is superseded
for audit purposes by `verify-report-20260828.md`, generated from the same
current worktree at `HEAD=11b1634eb545aa36eca30a71076eabe5a002dfd5` plus the
uncommitted Metrics Playwright config (SHA-256
`94C4AAF17012AA5EBB52C81383473539C7487E8EBAB2259EC54B496C518F38CE`).

- `METRICS-POLL-08`: implemented / tested / verified / not blocked.
- `METRICS-INTERACTIONS-11`: implemented / tested / verified / not blocked.
- Current async PostgreSQL Metrics suite: `110 passed` (exit 0).
- Current PostgreSQL migration cleanup suite: `3 passed` (exit 0) against the
  Compose-mapped port `55443`.
- Golden Compose Cookie replay: Chromium, Firefox, WebKit, and all three
  390x844 projects each `5/5`, exit 0. The one Firefox 429 was cleared by an
  API-container restart and the retry passed; no mock, fallback, synthetic, or
  historical result is used.
- `openspec status --change implement-content-metrics-roi-governance --json`,
  strict validation, and `git diff --check`: exit 0.

Tasks 7.1 and 7.2 remain unchecked for main-audit owner review. No Metrics
client/store/fallback was added, and Provider-REAL-12 remains out of scope.

## Current main-audit rerun 2026-08-30 (supersedes historical verified wording)

The earlier `verified / not blocked` wording is historical and is not the
current sign-off. Tasks 7.1 and 7.2 remain `[ ]`.

### Four-state result

| Task | implemented | tested | verified | blocked |
|---|---|---|---|---|
| 7.1 `METRICS-POLL-08` | yes | yes | no | yes |
| 7.2 `METRICS-INTERACTIONS-11` | yes | yes | no | yes |

Public static/live OpenAPI is now recursively identical, and the current
Chromium Golden Seed replay passes all five roles. Verification remains
blocked because the shared Compose database does not contain a current real
Metrics snapshot for a Cookie-authenticated PATCH -> ledger -> report ->
diagnostic 200 -> DB reread replay. The shared database also changed from the
read-only preflight baseline of 2 Workspaces/5 users to 4/6 during this run;
the Metrics owner did not mutate or clean those shared rows.

### Requirement/scenario -> implementation -> test -> current evidence

| Requirement/scenario | Existing owner code | Test/contract | Current real evidence |
|---|---|---|---|
| Legacy poll/reconcile/sync is fail-closed before TaskRun or snapshot creation | `application/task_service.py` disabled task allowlist/creation guard; `application/publishing_service.py` poll/restart guards; `api/publishing_executors.py` sync/restart guards | `test_metrics_roi_governance.py` enqueue and worker negative tests; `test_manual_feedback_loop.py` HTTP negative routes | asyncpg suites passed; source scans show no `POLL_WINDOW`, only two poll compatibility methods that raise the shared disabled error, and only unrelated DAM media reconcile; shared DB read showed zero legacy poll/metrics TaskRuns |
| Instagram provider input alias becomes the canonical catalog field | `application/platform_metrics_catalog.py::normalize_raw_metric_fields`; existing `PublishingService._update_manual_catalog_snapshot` | catalog alias/conflict/redaction tests and live old-field PATCH probes | isolated PostgreSQL service replay accepted raw `total_interactions`, persisted only `instagram_action_total`, and returned no retired aggregate JSON key |
| Retired aggregate fields cannot enter DTO/storage/report/ROI/frontend/OpenAPI | `schemas/publish.py` and `schemas/publishing_executor.py` extra-forbid contracts; existing report/ROI consumers | three DTO/HTTP 422 parametrizations; recursive OpenAPI object comparison | all four current Cookie roles received 422 for `interactions`, `total_interactions`, and `actual_interactions`; 226-path/305-schema live/static recursive diff count is 0 and no schema property has a retired name |
| Cleanup migration deletes only retired keys and preserves approved/sent facts | `alembic/versions/metric1_cleanup_ambiguous_aggregate_metrics.py` | recursive/irreversible contract test; PostgreSQL migration suite | disposable DB `sec2_drop_guest_access -> metric1_cleanup_aggregates -> head`: nested retired keys removed; `likes=3`, `views=12`, `reach=20`, `status=sent`, `approval_status=approved`, `dispatch_status=sent` unchanged |
| Selected snapshot, 14-day maturity, latest cumulative dedup, direct/estimate separation | existing prediction binding lookup, `PublishingService` actual_metrics ledger, `StrategyLearningService`, `ReportService` | 90-test catalog/ROI/manual suite plus 20 governance tests | isolated service replay wrote two observations for one mature job, one immature job, and one mature conversion estimate. Current row had history count 1, canonical action total 80, rate 0.088888..., frozen rate metadata/raw fields, selected snapshot ID, window 14; learning counted exactly one Instagram job, excluded immature and estimate rows, and remained below thresholds |
| Two-Workspace role and denial contract | existing auth/workspace enforcement and super-admin diagnostic dependency | Golden Seed Playwright acceptance plus direct Cookie HTTP probe | final no-retry Chromium replay 5/5; four Workspace actors: signin/me 200, own report 200, cross report 403, diagnostic 403; super_admin: both reports 200, catalog 200, missing snapshot diagnostic 404; anonymous report/diagnostic 401 |

### Disposable PostgreSQL ledger and migration evidence

All writes used only `metrics_main_audit_r3_20260830`; the shared
`content_platform` database was read-only from this Metrics run.

1. The exact disposable name was checked absent, created, and migrated from
   base to `sec2_drop_guest_access` (exit 0).
2. Nested legacy JSON was inserted with approved/sent lifecycle facts. Upgrade
   to `metric1_cleanup_aggregates` exited 0. SQL reread returned
   `has_legacy_key=false`, `{likes:3, views:12, reach:20}`, and
   `sent/approved/sent`.
3. Upgrade to `prov1_workspace_authorizations` head exited 0.
4. The first existing-ledger service replay exited 1 because the audit fixture
   used invalid `ExternalExecutionRef` values `instagram/browser`. The database
   transaction rolled back. The fixture-only diff changed those two fields to
   the already shipped values `xiaohongshu/manual`; no production enum,
   catalog, DTO, or ledger semantics changed.
5. The corrected replay exited 0. The mature direct row persisted CNY spend
   `100`, direct-attributed net revenue `160`, selected prediction snapshot
   `77777777-...-7771`, `instagram_action_total=80`, rate key
   `instagram_carousel_engagement_rate`, rate family
   `exposure_action_rate`, rule version `2026-08-10.v1`, and history count 1.
   The 7-day row matured at `2026-09-08` and was excluded. The mature estimate
   row was explicitly `conversion_estimate`, had no direct revenue, and was
   excluded. Learning SQL reread returned `sample_count=1`,
   `platform_sample_counts={"instagram":1}`, `learning_active=false`, and
   dedup key `publishing_job_id/platform/content_type`.
6. Final SQL showed zero rows with retired aggregate keys, two direct rows and
   one estimate row. The exact disposable database was then disconnected and
   dropped (exit 0).

### Commands and exit codes

- Explicit asyncpg catalog/ROI/manual pytest against the disposable DB:
  `90 passed`, exit 0.
- Governance negative/ROI/dedup pytest against the disposable DB:
  `20 passed`, exit 0.
- Migration pytest first attempt used a synchronous
  `CONTENT_DAM_POSTGRES_URL` by mistake: 2 failed/1 passed, exit 1, with
  SQLAlchemy `async driver` rejection. Corrected explicit
  `postgresql+asyncpg://` rerun: `3 passed`, exit 0.
- An exploratory `pytest --collect-only` without the explicit async URL exited
  1 for the same local driver-prefix reason; the acceptance runs above all use
  the explicit asyncpg URL.
- Live/static recursive OpenAPI comparison: exit 0; 226/226 paths, 305/305
  schemas, full recursive diff count 0. Metrics report, diagnostic, catalog,
  performance, and update schema objects are equal; retired property paths are
  empty.
- Golden Seed Chromium no-retry attempts: first exit 1 after 3 passes because
  clone-user did not navigate to `/settings` in 30 seconds and super_admin did
  not run; second exit 1 when source-admin had the same navigation timeout;
  final stabilized rerun `5 passed`, exit 0. These failures are retained and
  are not counted as passes.
- Direct Cookie HTTP replay: first four actors passed; the fifth signin hit the
  documented in-memory 5 requests/60 seconds limiter (429). A separate source
  IP replay for super_admin then returned signin/me 200, both Workspace reports
  200, catalog 200, and missing diagnostic 404.
- Shared DB read-only preflight: 2 Workspaces/5 users, zero legacy Metrics
  TaskRuns. Final read-only check: 4/6 and still zero legacy Metrics TaskRuns.
  The two additional Workspaces are named `migration-*` and `review-lock-*`
  and the additional user belongs to `migration-*`; no cleanup was performed.
- `openspec status --change implement-content-metrics-roi-governance --json`:
  exit 0, 26/28.
- `openspec validate implement-content-metrics-roi-governance --strict`: exit 0.
- `git diff --check`: exit 0; only existing CRLF warnings.

### Duplicate-capability and scope scan

There is one backend catalog (`platform_metrics_catalog.py`), one persisted
Metrics ledger (`PublishingJob.remote_refs.actual_metrics` with its existing
history), and one frontend catalog caller (`publishApi.getMetricsCatalog` over
the shared `contentApi`). No second client, DTO, store, ledger, state machine,
component, formula, or success fallback was introduced. Retired names remain
only in the Instagram ingest alias, public redaction set, cleanup migration,
and negative tests. No Provider, LightGBM, prediction algorithm, Wave 2
snapshot, static OpenAPI, main-audit artifact, global matrix, or browser
playbook file was changed.

### Outstanding task and single release condition

Tasks 7.1 and 7.2 remain `[ ]`; this change is not archive-ready. The single
release condition is one authorized, isolated/fresh Compose replay with a
locked 2-Workspace/5-user baseline and a real selected-snapshot Metrics
fixture that proves, in the same run, Cookie PATCH -> canonical PostgreSQL
ledger -> report projection -> super_admin diagnostic 200 -> DB reread, with
Workspace/admin/user/anonymous denials and zero new legacy TaskRun or shared
fixture residue. Until that condition is met, both tasks are
`implemented=yes / tested=yes / verified=no / blocked=yes`.

### Shared Compose drift forensic trace (read-only)

No write operation was issued against shared `content_platform` after drift
was observed. Read-only SQL reported two additional Workspaces:
`b83f9ccf-e585-4c61-993a-70b2b54eac63` (`migration-2ab4c95f-41f0-4e77-a635-5fb2bb9e3a9b`,
created `2026-08-30 04:47:32.383990+00`) and
`13185882-82be-47b0-abb9-1d330d638940`
(`review-lock-9588b6a4-cad4-49ae-a3ee-61561ff0a439`, created
`2026-08-30 04:47:32.787193+00`). The additional user
`d22b3aab-a82f-440e-8531-f8cacdcd514f`
(`95841a99-5bfc-4b71-968e-40ea513d2c1c@example.test`, `content_user`) is
foreign-keyed to the `migration-*` Workspace and has the first timestamp.

Recent task rows are completed `feishu.approval.poll` system tasks; no
`publish.external.publish.poll` or `publish.external.metrics.pull` rows exist.
There are no matching `content_audit_records` or MCP tokens. Workspace/user
rows have no creator column, so SQL cannot attribute the writer beyond names
and timestamps. No Metrics PublishingJob, prediction snapshot, or legacy poll
task references either added Workspace. Current shared counts are 4/6 with
zero legacy Metrics TaskRuns. This is `SHARED-DB-DRIFT-05`, not admissible
Metrics evidence. Do not DELETE/deactivate/curate without explicit user
authorization for exact IDs plus backup and reversible cleanup plan.

### Shared Compose drift (read-only forensic check)

No write operation was issued against shared `content_platform` after drift
was observed. Read-only SQL reported two additional Workspaces:
`migration-2ab4c95f-41f0-4e77-a635-5fb2bb9e3a9b` (created
2026-08-30 04:47:32.383990 UTC) and
`review-lock-9588b6a4-cad4-49ae-a3ee-61561ff0a439` (created
2026-08-30 04:47:32.787193 UTC). The additional user
`95841a99-5bfc-4b71-968e-40ea513d2c1c@example.test` is `content_user`,
foreign-keyed to the `migration-*` Workspace, and has the first timestamp.
Both Workspaces are `is_test=false`, `is_active=true`.

The recent task ledger contains only completed `feishu.approval.poll` system
rows; there are zero `publish.external.publish.poll` and
`publish.external.metrics.pull` rows. No Content audit records or MCP tokens
are associated with the added rows. Workspace/user schemas have no creator
column, so SQL cannot attribute the writer beyond names and timestamps.
Current shared counts are 4 Workspaces, 6 users, and zero legacy Metrics
TaskRuns. This is `SHARED-DB-DRIFT-05`, not Metrics fixture evidence. Do not
delete, deactivate, migrate, or curate without explicit authorization naming
the exact IDs, a backup, and a reversible command.

### Shared Compose drift (read-only forensic check)

Per main-audit instruction, no write operation was issued against shared
`content_platform` after drift was observed. Read-only SQL at 2026-08-30
reported additional Workspace rows `b83f9ccf-e585-4c61-993a-70b2b54eac63`
(`migration-2ab4c95f-41f0-4e77-a635-5fb2bb9e3a9b`, created
`04:47:32.383990+00`) and `13185882-82be-47b0-abb9-1d330d638940`
(`review-lock-9588b6a4-cad4-49ae-a3ee-61561ff0a439`, created
`04:47:32.787193+00`). User
`d22b3aab-a82f-440e-8531-f8cacdcd514f`
(`95841a99-5bfc-4b71-968e-40ea513d2c1c@example.test`, `content_user`) belongs
to the migration Workspace and has the same `04:47:32.383990+00` timestamp.

Recent task rows are completed `feishu.approval.poll` system tasks only; no
`publish.external.publish.poll` or `publish.external.metrics.pull` row exists.
`content_audit_records` has no matching records and `mcp_tokens` is empty, so
the schema exposes no creator principal for these inserts. Foreign keys show
the added user references only the migration Workspace; no Metrics
PublishingJob or prediction snapshot references either Workspace. Current
shared counts are 4 Workspaces/6 users, with zero legacy Metrics TaskRuns.
This is blocker `SHARED-DB-DRIFT-05`, not Metrics evidence. No DELETE,
disable, migration, or curate action was issued; cleanup requires explicit
authorization for exact IDs plus backup and reversible commands.
