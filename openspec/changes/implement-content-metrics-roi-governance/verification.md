# Verification evidence

Date: 2026-08-10  
Change: `implement-content-metrics-roi-governance`

## Automated contract evidence

- Platform catalog contract: 7 passed; frontend metrics/strategy static contract tests: 16 passed; frontend TypeScript check and production build passed.
- Metrics/ROI governance: 9 passed, including old `interactions` rejection, direct/estimate separation, selected-snapshot consumption, maturity, minimum-sample gates, and cumulative dedup.
- Wave 1 and operational-diagnostic security regression: 15 passed; the in-process real-cookie case was intentionally deselected because the equivalent TCP/PostgreSQL evidence is recorded below.
- The checked-in OpenAPI object contains neither the retired aggregate request fields nor Guest routes.

## Real PostgreSQL migration evidence

A disposable PostgreSQL database was migrated from base to `metric1_cleanup_aggregates`. It was then downgraded to `sec2_drop_guest_access`, seeded with nested `interactions`, `total_interactions`, and `actual_interactions` keys, and upgraded to head again.

The resulting `actual_metrics` value retained `likes=3` and `views=12`, removed every retired aggregate key, and returned `has_legacy=false`. The disposable database was force-disconnected and deleted after verification.

## Maturity, selected snapshot, and dedup evidence

The real PostgreSQL fixture contained one PublishingJob sent 21 days ago, one sent 7 days ago, two older history rows, and a selected `PublishingPredictionSnapshot` binding for each job. `StrategyLearningService.refresh_for_scope` produced:

- mature sample count: 1;
- history rows counted: 0 of 2;
- immature 7-day job excluded: true;
- selected snapshot bindings: 2;
- learning active: false, because the total/platform minimum-sample gates were not met.

This proves the latest cumulative job/platform/content-type observation is counted once, maturity is based on 14 days, and a selected prediction snapshot is mandatory. The direct-attribution and conversion-estimate split remains covered by the focused governance tests; estimates do not enter ROI learning.

## Real-cookie and two-Workspace authorization evidence

A temporary TCP Uvicorn instance used the disposable PostgreSQL database and real HTTP sign-in cookies:

- `super_admin`: Workspace A report 200, Workspace B report 200, A/B diagnostic 200;
- Workspace A `content_user`: own report 200, Workspace B report 403, diagnostic 403;
- Workspace B `content_user`: own report 200, Workspace A report 403;
- `workspace_admin`: own and cross-Workspace diagnostic requests both 403;
- legacy `od_guest`: 401 and an expired clearing cookie in the response.

The two authenticated Workspace IDs were distinct. No cookie or raw Workspace ID is stored in this artifact.

## Production documentation probe

A separate TCP Uvicorn process started with `ENVIRONMENT=production` returned 404 for `/docs`, `/redoc`, and `/openapi.json`, while `/health` returned 200. The development Docker service returned 200 for all three documentation endpoints.

The Content API image was then rebuilt and recreated from the current worktree. Its health check returned 200, `alembic current` returned `metric1_cleanup_aggregates (head)`, development documentation remained available, and the operational `/health/oransim` diagnostic returned 401 without an authenticated super-admin cookie.

## Scope and cleanup

- No prediction algorithm or Wave 2 snapshot implementation file was modified by this verification.
- No second metrics payload, ledger, generic interactions formula, or 24-hour automatic pull was introduced.
- Temporary Uvicorn processes, upload overlays, SQLite debug data, and the disposable PostgreSQL database were removed.
- Browser click acceptance was not run because no real-browser lease was obtained; only static/typecheck/build browser test code is in scope for this gate.

## 2026-08-29 Metrics audit closure evidence

### Requirement/scenario to implementation and evidence mapping

| Requirement/scenario | Code | Test | Real evidence |
|---|---|---|---|
| METRICS-POLL-08: legacy 24-hour poll/reconcile/sync remains disabled, with no new task or snapshot | `app/application/platform_automation.py:6`, `app/application/task_service.py:86`, `app/application/publishing_service.py:1322`, `app/application/publishing_executor_service.py:1241`, `app/api/publishing_executors.py:399` | `tests/test_metrics_roi_governance.py::test_legacy_automation_enqueue_guard_rejects_before_task_storage`; `tests/test_metrics_roi_governance.py::test_legacy_metrics_worker_entrypoint_fails_closed_without_snapshot_write`; `tests/test_manual_feedback_loop.py::test_every_disabled_http_route_returns_410_without_touching_task_storage`; `tests/test_phase_f_publish_executors.py::test_metrics_sync_rejects_draft_saved_and_accepts_completed`; `tests/test_phase_g_draft_first_executors.py::test_injected_runner_stops_after_draft_without_automatic_poll_or_metrics` | `110 passed` scoped backend suite; guard returns `PLATFORM_AUTOMATION_DISABLED`/410 before storage; source scan distinguishes unrelated DAM media reconcile from disabled platform metrics paths |
| METRICS-INTERACTIONS-11: Instagram provider alias normalizes before canonical projection | `app/application/platform_metrics_catalog.py:456`, `app/api/publishing_executors.py:300`, `app/application/publishing_service.py:1005`, `app/schemas/publishing_executor.py:222` | `tests/test_metrics_roi_governance.py::test_instagram_total_interactions_is_ingest_only_and_canonical_dto_forbids_it`; `tests/test_metrics_roi_governance.py::test_instagram_canonical_and_alias_conflict_is_rejected_at_ingest`; old aggregate HTTP 422 parametrization | live/static Metrics schema objects are identical; live recursive search has no `interactions`, `total_interactions`, or `actual_interactions` keys |
| Old aggregate cleanup preserves facts and approved/sent status | `alembic/versions/metric1_cleanup_ambiguous_aggregate_metrics.py:18` | `tests/test_metrics_roi_governance.py::test_cleanup_migration_is_recursive_and_irreversible`; `tests/test_dam_postgres_migration.py` | Fresh PostgreSQL: `sec2_drop_guest_access -> metric1_cleanup_aggregates`; nested old keys removed, `likes=3/views=12` retained, `status=sent`, `approval_status=approved`, `dispatch_status=sent`; `3 passed` |
| Direct ROI and catalog-governed rate semantics remain canonical | `app/application/report_service.py:132`, `app/application/strategy_simulation_service.py:297`, `app/application/platform_metrics_catalog.py:481` | `tests/test_metrics_roi_governance.py`, `tests/test_platform_metrics_catalog.py`, `tests/test_strategy_simulation_roi_v2.py`, `tests/test_manual_feedback_loop.py` | Backend Metrics/ROI/catalog/manual suite: `110 passed` (exit 0); frontend static contract: `3 passed` (exit 0); `pnpm --dir frontend typecheck`: exit 0; `NODE_OPTIONS=--max-old-space-size=4096 pnpm --dir frontend build -- --webpack`: exit 0 |

### Live/static OpenAPI recursive diff

The live document was generated from `app.fastapi_app.openapi()` with
`DATABASE_URL=sqlite+aiosqlite:///:memory:` and compared recursively by JSON
object/list/value, not by path counts. Live has `226` paths and `305` schemas;
static has `224` paths and `305` schemas. The only five differences are the
main-audit-owned `/health` and `/health/oransim` paths plus `/info/title`,
`/info/version`, and the live-only description metadata. The four Metrics
schemas are exact object matches: `PublishJobMetricsUpdate`,
`ContentPerformanceMetrics`, `PlatformMetricsCatalogEntry`, and
`PlatformMetricsCatalogResponse`. Recursive live-schema search returned no
matches for `interactions`, `total_interactions`, or `actual_interactions`.
The recursive comparison command exited 0 with `diff_count=5`; those five
differences are limited to the main-audit-owned health and document metadata
described above.

### Duplicate-capability scan and task state

The catalog has one backend definition source (`list_catalog_definitions`,
`engagement_rate_rule`, `normalize_raw_metric_fields`) and one existing
`actual_metrics` write path. No second Metrics client, DTO, store, ledger,
formula, or fallback was added. All change tasks are checked; 7.1 and 7.2 are
`implemented / tested / verified`, with no blocker. Browser click acceptance
remains outside this local gate because no real-browser lease was available.
