## ADDED Requirements

### Requirement: DAM has a reproducible production deployment
DAM SHALL provide a reproducible build and deployment unit with an independent migration job, API and worker processes, dependency-aware readiness, liveness, resource limits, and portable configuration.

#### Scenario: Clean environment deployment
- **WHEN** operators deploy a tagged DAM version with only documented environment and secret inputs
- **THEN** migrations, API, worker and readiness start without developer-machine absolute paths or manual source edits

#### Scenario: Dependency is unavailable
- **WHEN** PostgreSQL, OSS, Redis, or a required integration is unavailable
- **THEN** readiness reports failure without exposing secrets while liveness reflects only process health

### Requirement: Production startup fails closed
DAM and Content SHALL reject production or staging startup when authentication is disabled, debug traceback responses are enabled, required secrets use defaults, HMAC service keys are missing, CORS is unsafe, or a forbidden fake integration is enabled.

#### Scenario: Default DAM JWT secret
- **WHEN** DAM starts in production with the default JWT secret or DEBUG enabled
- **THEN** startup fails before accepting traffic

#### Scenario: Runtime exception
- **WHEN** an unhandled error occurs in production
- **THEN** the client receives a stable safe error response and the detailed sanitized stack is retained only in server logs

### Requirement: Automated multi-tenant verification
Both repositories SHALL provide automated unit, contract, migration, integration and authorization tests for every new cross-domain requirement, including at least two Workspaces.

#### Scenario: Cross-Workspace access attempt
- **WHEN** a user or service command from Workspace A targets a MediaFile, ReviewTask, FinishedVideo, Asset or PublishingJob in Workspace B
- **THEN** the request fails without mutating data or disclosing target existence

#### Scenario: Release candidate verification
- **WHEN** a release candidate is proposed
- **THEN** Content and DAM tests, OpenSpec validation, OpenAPI contract diff, frontend typecheck/build, real PostgreSQL integration and browser acceptance all pass without mock success fallback

### Requirement: Observable and recoverable operations
Production SHALL expose metrics and alerts for upload failures, AI tagging backlog, review submission latency, callback retries, dead letters, reconciliation drift, unavailable sources and blocked execution, and operators SHALL prove backup restoration.

#### Scenario: Dead-letter threshold exceeded
- **WHEN** a callback or lifecycle event exhausts retries
- **THEN** an alert identifies the safe correlation and object IDs and operators can replay the event idempotently

#### Scenario: Restore drill
- **WHEN** the scheduled restore exercise is run
- **THEN** database, object metadata, integration outbox and immutable approval history are restored and verified against documented recovery objectives

### Requirement: Controlled compatibility removal
The system SHALL use a temporary global `compat` or `real` mode only during migration, SHALL never fall back in real mode, and SHALL remove the compatibility path after successful canary and full rollout.

#### Scenario: Real-mode preflight fails
- **WHEN** DAM readiness, HMAC, queue, contract or migration preflight fails before cutover
- **THEN** the deployment remains in compat mode and operators do not expose the real-mode build to production submissions

#### Scenario: Real-mode runtime fails
- **WHEN** a real-mode submission fails after cutover
- **THEN** the system preserves pending or failed state, stops or rolls back new traffic as operated, and never confirms the job through compatibility bypass

#### Scenario: Rollout is stable
- **WHEN** canary and full rollout meet the documented observation gates
- **THEN** the compatibility code, global switch, bypass metadata and compatibility UI copy are deleted and cannot be re-enabled

### Requirement: Content product governance is explicit and enforceable

Content SHALL expose only the approved business settings and auditable metric contracts required by the production product boundary; implementation presence, callable endpoints, or hidden UI controls SHALL NOT count as feature readiness.

#### Scenario: Workspace prediction settings inherit safely
- **WHEN** a `super_admin` reads a Workspace prediction configuration
- **THEN** the response contains only `persona_ai_enabled` and approved `prediction_profile`, includes `effective` and `source`, and a DELETE override restores the global default; Workspace admins and ordinary users are denied.

#### Scenario: Prediction profile is unknown
- **WHEN** a caller writes a `prediction_profile` other than `lightgbm_fast` or `lightgbm_persona_accuracy`
- **THEN** Content returns 422 with `CONTENT_PREDICTION_PROFILE_UNSUPPORTED` and does not mutate defaults or Workspace overrides.

#### Scenario: Legacy OransimConfig is retired in order
- **WHEN** prediction settings v1 has been expanded and legacy values are migrated
- **THEN** the current test-environment `oransim_legacy_hawkes` values are explicitly backfilled once to `lightgbm_fast`; runtime and frontend use v1 before old routes return 410, and the legacy schema/service/key is physically removed only after the agreed readback evidence passes.

#### Scenario: ROI calibration waits for real snapshots
- **WHEN** the calibration worker evaluates samples
- **THEN** it counts at most one latest cumulative snapshot per `PublishingJob × platform × content_type` after 14 days, requires complete real fields and at least 20 snapshots covering at least 5 distinct PublishingJobs for each platform × content type before engagement-rate aggregation, keeps ROI eligibility/source rules separate, and excludes `conversion_estimate` from calibration.

#### Scenario: Metric and legacy-field boundaries are enforced
- **WHEN** a report is generated or a client submits publish metrics
- **THEN** ordinary reports project `engagement_rate` with Chinese semantics, technical context is available only through `GET /api/v1/admin/diagnostics/content-metrics/{snapshot_id}` for `super_admin`, and a client submitting top-level `interactions` receives stable 422 with no pseudo-backfill.

#### Scenario: Guest and production documentation are unavailable
- **WHEN** a request uses a Guest token/cookie or probes production API documentation routes
- **THEN** Guest authorization is invalidated and the documentation routes/static artifacts are unavailable; development/test-only documentation does not enter the production image.
