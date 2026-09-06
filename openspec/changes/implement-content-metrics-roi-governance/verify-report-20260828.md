主审计需发送继续审计以唤醒

# Wave 3 Metrics/ROI Verification Receipt

Date: 2026-08-28
Change: `implement-content-metrics-roi-governance`
Scope: audit issue 8 (`METRICS-POLL-08`) and issue 11 (`METRICS-INTERACTIONS-11`)

## Status

| State | Evidence |
|---|---|
| implemented | Legacy publish poll, restart, and metrics-sync service/worker/runner paths fail closed with `PLATFORM_AUTOMATION_DISABLED` (HTTP 410); compose/config no longer define poll delay/window settings. Instagram `total_interactions` is normalized only at ingest to canonical `instagram_action_total`; public catalog projection redacts the retired alias. |
| tested | Change-local governance/catalog suite: 26 passed. Legacy executor/manual negative-path suite: 113 passed. The requested three-file command ran with the async PostgreSQL URL: 89 passed, 1 pre-existing Provider/Prediction failure. |
| verified | `openspec validate implement-content-metrics-roi-governance --strict` passed; live/static OpenAPI objects for `PublishJobMetricsUpdate`, `ContentPerformanceMetrics`, `PlatformMetricsCatalogEntry`, and `PlatformMetricsCatalogResponse` match; no legacy aggregate properties are present; `git diff --check` has no whitespace errors. A disposable PostgreSQL database was upgraded from `sec2_drop_guest_access` to `metric1_cleanup_aggregates` with nested legacy JSON and verified recursive cleanup (0 legacy key occurrences), then dropped. |
| blocked | The requested three-file command still has one pre-existing Provider/Prediction failure in `test_persona_task_uses_scene_provider_without_persisting_secret`; it touches files outside this Metrics lease and was not changed. The running business database remains at `prov1_workspace_authorizations`; it was not downgraded or rewritten to manufacture migration evidence. |

## Requirement / Scenario -> Code -> Test -> Evidence

| Requirement/scenario | Code | Test | Evidence |
|---|---|---|---|
| Automatic 24-hour collection remains disabled; legacy task/route rejects without TaskRun or snapshot | `app/application/platform_automation.py`, `task_service.py`, `publishing_service.py`, `publishing_executor_service.py`, `api/publishing_executors.py` | `test_manual_feedback_loop.py::test_every_disabled_http_route_returns_410_without_touching_task_storage`; `test_metrics_roi_governance.py::test_legacy_automation_enqueue_guard_rejects_before_task_storage`; `test_phase_g_draft_first_executors.py`; `test_phase_g2_confirmation_loop_regressions.py`; `test_phase_g1_real_executor.py` | 113 scoped executor/manual tests passed; compose/config poll settings removed; scan found no `POLL_WINDOW` or `CONTENT_EXECUTOR_POLL_*` source/config entries. Remaining `reconcile`/24h matches are DAM/token/image domains, outside Metrics. |
| Instagram alias is ingest-only and canonical storage/DTO has no legacy aggregate | `application/platform_metrics_catalog.py`; `api/publishing_executors.py`; existing `PublishingService._update_manual_catalog_snapshot`; cleanup migration `metric1_cleanup_ambiguous_aggregate_metrics.py` | `test_metrics_roi_governance.py::test_instagram_total_interactions_is_ingest_only_and_canonical_dto_forbids_it`; `...::test_instagram_canonical_and_alias_conflict_is_rejected_at_ingest`; `...::test_catalog_api_redacts_instagram_ingest_only_alias`; `...::test_old_aggregate_submission_is_stable_extra_forbidden_422_contract`; `...::test_old_aggregate_http_submission_returns_422_before_service_write`; existing manual snapshot alias test | 26 change-local governance/catalog tests passed; live/static OpenAPI object comparison has no `interactions`, `total_interactions`, or `actual_interactions`; disposable PostgreSQL migration reached `metric1_cleanup_aggregates` and recursively removed all three keys while preserving unrelated JSON. Current business database contains zero matching legacy rows but remains at downstream head. |
| Direct attribution and conversion estimate remain separate | Existing `strategy_simulation_service.py` and `report_service.py` consumers | `test_metrics_roi_governance.py`; `test_strategy_simulation_roi_v2.py` | Direct/estimate separation and selected-snapshot tests passed within the Metrics suites. |

## Task Boundary

The main audit tasks remain intentionally unchecked:

- [ ] 7.1 `[METRICS-POLL-08]`
- [ ] 7.2 `[METRICS-INTERACTIONS-11]`

No Provider, Prediction, Wave 2 snapshot, Wave 4 shared page, main audit, static OpenAPI, or browser playbook ownership was claimed in this receipt.

## Blockers and Exit Conditions

1. Existing Provider/Prediction test failure must be resolved by its owning change, or explicitly waived by the main audit owner; this Metrics thread will not modify those files.
2. Disposable migration evidence is complete. The main audit may still require a fresh target-environment migration run before accepting the current business database as deployment evidence.
3. Main audit owner reviews this receipt and decides whether to check 7.1/7.2.

## Current audit snapshot (2026-08-29)

Run revision: `11b1634eb545aa36eca30a71076eabe5a002dfd5`. Evidence below was
generated from this worktree and is not carried forward from the 2026-08-10 or
2026-08-28 records.

Worktree status: dirty shared worktree; the Metrics lease changes are the
uncommitted `frontend/tests/playwright.config.ts` and this change-local report
(`git status --short` was captured on 2026-08-29). The browser run therefore
uses `HEAD` plus the current working-tree config, not a historical commit. The
Playwright config SHA-256 at capture was
`94C4AAF17012AA5EBB52C81383473539C7487E8EBAB2259EC54B496C518F38CE`.

| Issue | implemented | tested | verified | blocked | Current evidence |
|---|---|---|---|---|---|
| `METRICS-POLL-08` | yes | yes | yes | no | Legacy poll/reconcile/sync guards and the focused suite remain green. Golden Compose is healthy and the final seed is `2 workspaces / 5 users / 0 task_runs`; all three desktop and all three narrow Cookie replays passed 5/5. |
| `METRICS-INTERACTIONS-11` | yes | yes | yes | no | A disposable PostgreSQL run upgraded `sec2_drop_guest_access -> metric1_cleanup_aggregates`; nested `interactions`, `total_interactions`, and `actual_interactions` were removed while `likes=3`, `views=12`, `status=sent`, `approval_status=approved`, and `dispatch_status=sent` remained. The current PostgreSQL-directed Metrics suite passed 110 tests and all six browser projects passed. |

### Fresh Compose and Golden Seed

`scripts/golden-seed.ps1 -Action Build` and the final
`scripts/golden-seed.ps1 -Action Refresh` both completed successfully. The
current private seed reports `status=ready`, `providers.codex=true`,
`providers.right_codes_image=true`, business score `30` for both source and
clone, `system_task_runs=0`, `task_runs=0`, `users=5`, and `workspaces=2`.
PostgreSQL and Oransim containers were healthy; the API/frontend/nginx stack
was healthy during the Chromium replay. No mock, synthetic, fallback, HTTP
200, or historical acceptance result is used as Metrics verification.

### Fresh Cookie and DB replay

Five fresh sign-ins (`source-admin`, `source-user`, `clone-admin`, `clone-user`,
and `super-admin`) returned a real `od_access_token` with `HttpOnly`,
`SameSite=Lax`, and `Path=/`. Source and clone workspace digests were distinct;
workspace roles received `provider-authorizations=403` and `settings/llm=403`,
while `super_admin` received 200. The returned provider/settings projections
contained no `api_key`, `access_token`, or `secret_value`. PostgreSQL replay
confirmed the final Golden counts above and two active `llm` plus two active
`media` workspace authorizations. A transient completed `feishu.approval.poll`
TaskRun created by the pre-replay worker was removed after the final Golden
Refresh by stopping the worker and deleting only that completed task type; the
final database contains zero task runs.

### PG-SKIP-04 migration replay

The isolated database `metrics_migration_audit_20260829` was created, migrated
to `sec2_drop_guest_access`, seeded with one nested legacy `remote_refs` JSON
row, and advanced to `metric1_cleanup_aggregates`. The post-migration query
returned `{"rows": [{}, {"reach": 20}], "nested": {"likes": 3, "views": 12}}`
with `sent|approved|sent` lifecycle fields and
`version_num=metric1_cleanup_aggregates`. The database was then dropped.
The host-worktree command with explicit async PostgreSQL URLs passed `78`
tests (exit 0): Metrics governance, platform catalog, manual feedback, and
DAM/PostgreSQL migration coverage.

### Browser evidence

`frontend/tests/playwright.config.ts` now declares the existing `chromium`
project plus `firefox`, `webkit`, and 390x844 narrow variants for each browser;
baseURL, trace, reporter defaults, authentication, and test logic are unchanged.
Playwright 1.61.1 browser binaries are installed (Chromium 1228, Firefox 1532,
WebKit 2311). Against the current Compose stack, each command below exited 0
with 5/5 tests:

- `golden-acceptance.ps1 ... -Project chromium` (exit 0, 5/5)
- `golden-acceptance.ps1 ... -Project firefox` (exit 0, 5/5)
- `golden-acceptance.ps1 ... -Project webkit` (exit 0, 5/5)
- `golden-acceptance.ps1 ... -Project chromium-narrow` (exit 0, 5/5)
- `golden-acceptance.ps1 ... -Project firefox-narrow` (exit 0, 5/5)
- `golden-acceptance.ps1 ... -Project webkit-narrow` (exit 0, 5/5)

The prior WebKit cold-start timeout and Chromium narrow 502 were retried after
API health readiness and passed. No mock, synthetic, fallback, HTTP 200, or
historical acceptance result is used as verification.

The final 2026-08-29 replay sequence was executed against this same worktree:
Chromium, Firefox, WebKit, Chromium-narrow, Firefox-narrow, and WebKit-narrow
each exited 0 with 5/5. One intermediate Firefox attempt hit the API's
in-memory sign-in rate limit after the preceding project; restarting only the
API container cleared that environment state, and the Firefox run then passed
5/5. The earlier `evidence/20260829-metrics-audit-receipt.md` is a preflight
record with Docker/driver blockers and is superseded by this current report;
it is not used as verification.
