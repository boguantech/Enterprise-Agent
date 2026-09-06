## 1. Documentation And Contract Baseline

> **2026-08-09 owner/coverage freeze**: `implement-content-lightgbm-persona-routes` uniquely owns prediction profile/runtime/snapshot/provenance tasks 1.1–3.4. This umbrella change owns only cross-domain and final Gate evidence. The 14-day `PublishingJob × platform × content_type` metrics snapshot, ROI eligibility and interaction/engagement contract are Wave 3 work and must not be implemented concurrently with Wave 2. The latest Content handover supersedes contradictory historical text; stale checked boxes below are reopened where their product contract changed. User-confirmed migration for the current test environment maps all `oransim_legacy_hawkes` values once to `lightgbm_fast`; missing `feature_version` is not a hard Gate in this environment and is recorded through the controlled fixed contract/git version. `conversion_estimate` is display-only and excluded from ROI calibration. The model 30-day real-data Gate remains a permanent external deployment blocker until real data/person usage exists; it must not be simulated or treated as a current code failure.

- [ ] 1.1 Update `docs/Content/00-AGENT-HANDOVER.md`, the API contract guide, capability matrix and browser playbook with the three-flow scope, current compatibility boundary and real-mode production Gates.
- [ ] 1.2 Add a cross-repository reuse map that binds each requirement to existing Content `Asset`/`PublishingJob`/`TaskRun`/API modules and DAM `MediaFile`/`ReviewTask`/`FinishedVideo`/`damApi`, explicitly forbidding parallel ledgers and duplicate request clients.
- [ ] 1.3 Define versioned request/response/error schemas for HMAC service calls, DAM media references, review submission/callback, lifecycle events, reconciliation cursors and video selection.
- [ ] 1.4 Generate and review both services' OpenAPI contract diff, retaining current `/api/v1/*` routes and documenting every intentional addition without migrating unrelated Content endpoints.
- [ ] 1.5 Add stable acceptance IDs and expected evidence for happy paths, failures, retries, replay, cross-Workspace denial, source deletion, rollback and compatibility removal.

## 2. DAM Test And Deployment Foundation

- [ ] 2.1 Create DAM unit/integration test configuration with isolated PostgreSQL schemas, two Workspace fixtures, authenticated user/service fixtures and deterministic OSS/HTTP fakes that never report mock success as production evidence.
- [ ] 2.2 Add DAM migration tests and make Alembic paths/config portable across developer machines, CI and containers.
- [ ] 2.3 Add DAM production runtime validation that rejects default JWT/HMAC secrets, DEBUG traceback mode, unsafe CORS, missing required storage/integration settings and forbidden fake runtimes.
- [ ] 2.4 Replace the unconditional DAM traceback response with stable safe error responses and sanitized server-side logging.
- [ ] 2.5 Add DAM Dockerfile and reproducible dependency installation with a non-root runtime user and immutable source image.
- [ ] 2.6 Add separate DAM migration, API and worker deployment commands plus liveness/readiness checks for PostgreSQL, OSS, Redis and required cross-domain configuration.
- [ ] 2.7 Add DAM frontend locked installation, typecheck, lint and production build commands to CI without changing the existing `damApi` request layer.

## 3. Shared HMAC, Tenant And Reliability Contract

- [ ] 3.1 Implement the same canonical request/signature test vectors in Content and DAM for method, path, canonical query, body SHA-256, timestamp and nonce.
- [ ] 3.2 Add current/previous HMAC key configuration, service allowlists, constant-time verification, five-minute replay window and nonce persistence/expiry in both services.
- [ ] 3.3 Add signed Actor and Workspace fields and revalidate current membership/role before every cross-domain command or read.
- [ ] 3.4 Add idempotency receipt persistence that returns the original result for identical retries and rejects key reuse with a different body hash or Workspace.
- [ ] 3.5 Reuse Content `TaskRun` for outbound DAM commands and add task kinds, safe params, retry state and correlation identifiers without creating a second Content job ledger.
- [ ] 3.6 Add a DAM integration outbox limited to transport events, with transactional writes, bounded exponential retry, dead-letter state and audited replay.
- [ ] 3.7 Add Content and DAM reconciliation workers using stable IDs, source version/hash and updated cursors to repair missed delivery idempotently.
- [ ] 3.8 Add structured correlation logging, sensitive-field redaction, transition metrics and alerts for HMAC rejection, retries, dead letters and reconciliation drift.

## 4. DAM Domain Gap Closure

- [ ] 4.1 Add the missing `resource_type="scheme"` finalize branch that stores the proposal attachment on the intended ReviewTask rather than creating a MediaFile.
- [ ] 4.2 Add idempotent tests for media, script, scheme and finished-video upload confirm/callback races and exact resource IDs.
- [ ] 4.3 Implement one explicit DAM media-to-Content-script relation model and migration, replacing `update_media_scripts()` pass logic without creating both JSON and table variants.
- [ ] 4.4 Validate related script submissions through the existing Content gateway for existence, same Workspace and confirmed approval, and add deletion/invalid-reference behavior.
- [ ] 4.5 Move AI tagging to the DAM worker with an independent DB session, persistent task state, idempotent `MediaTag(source=qwen_vl)` writes, visible failure and retry.
- [ ] 4.6 Complete the existing media tags/scripts routes, batch-download action and tag-dimension CRUD using current services, permissions and schemas.
- [ ] 4.7 Complete real folder list/navigation APIs required by the existing DAM page and remove hard-coded folder/file structures from production behavior.
- [ ] 4.8 Add DAM tests for upload authorization, tag isolation, script relation isolation, AI retry, batch download and folder pagination.

## 5. Immutable DAM Approval Workflow

- [ ] 5.1 Add canonical snapshot serialization and hash generation to the existing Content PublishingJob submission path.
- [ ] 5.2 Add Content schema/model migration fields or safe JSON projections needed for snapshot version/hash, review submission correlation and explicit queued/delivered/failed facts.
- [ ] 5.3 Replace review-list real-mode submission with one transaction that creates a pending PublishingJob and one DAM-submit TaskRun, while retaining compat behavior only behind the temporary global mode.
- [ ] 5.4 Update Content DAM submission to reuse `POST /api/v1/dam/{workspace_id}/review-tasks` with the unified DTO, HMAC, Actor audit and stable idempotency key.
- [ ] 5.5 Extend DAM ReviewTask storage with source PublishingJob ID, sanitized immutable snapshot, version/hash, stable attachment references, service identity and Actor audit.
- [ ] 5.6 Update the existing DAM review detail UI to render only the stored snapshot and safe attachments without rereading mutable Creation data.
- [ ] 5.7 Write the approval/rejection callback event to DAM outbox in the same transaction as the ReviewTask terminal transition.
- [ ] 5.8 Upgrade Content `/api/v1/publish/callback` to verify HMAC/replay/idempotency and advance only the matching Workspace, ReviewTask, PublishingJob and snapshot hash.
- [ ] 5.9 Enforce terminal and out-of-order transition rules so duplicate callbacks are idempotent and stale callbacks cannot reverse approved/rejected state.
- [ ] 5.10 Change platform executor input construction to consume only the approved PublishingJob snapshot and asset references, never the current mutable Creation.
- [ ] 5.11 Keep confirmed non-script jobs on the existing publish-center/draft-first path and expose confirmed scripts only to DAM production.
- [ ] 5.12 Add Content/DAM contract tests for submit timeout, 4xx/5xx, invalid signature, replay, duplicate submit, duplicate/late callback, rejection and failure-without-approval.

## 6. DAM Media Soft Reference In Content

- [ ] 6.1 Add a Content application action that reuses `AssetService` to create or return one Asset for a same-Workspace DAM MediaFile stable identity.
- [ ] 6.2 Store source identity, observed version/hash/etag, availability, source metadata and source tag snapshot using the existing Asset model/metadata extension and a database uniqueness constraint.
- [ ] 6.3 Reuse existing DAM media detail/download routes with service read authorization to resolve current metadata and short-lived preview/download access.
- [ ] 6.4 Add Content server-side preview resolution or proxy behavior that never persists or exposes a long-lived DAM presigned URL.
- [ ] 6.5 Initialize existing Content Asset tags from DAM source tags and preserve later Content edits unless a user explicitly re-imports.
- [ ] 6.6 Emit DAM media unavailable/deleted events through outbox and apply them idempotently to active Content Asset references.
- [ ] 6.7 Preserve approved/sent payload snapshots with a `source_deleted` fact while blocking new execution from unavailable active references.
- [ ] 6.8 Add reconciliation tests for duplicate reference, tag drift, expired URL, source deletion, lost event, restoration and cross-Workspace denial.
- [ ] 6.9 Add the DAM media picker to the existing Content asset/creation UI using `contentApi` or an existing `frontend/src/lib/api/*` wrapper and existing asset cards/tag controls.

## 7. Finished Video And Content PublishingJob Linkage

- [ ] 7.1 Extend DAM FinishedVideo with a stable approved Content script PublishingJob reference, source snapshot/hash and same-Workspace validation.
- [ ] 7.2 Update finished-video upload and edit flows to reject missing, cross-Workspace or non-confirmed script submissions instead of accepting unchecked UUIDs.
- [ ] 7.3 Reuse DAM video list/detail routes to expose only approved/available same-Workspace video selection DTOs to Content service reads.
- [ ] 7.4 Add a Content application action that validates one DAM FinishedVideo and reuses `PublishingService.create_job` to create a new confirmed video PublishingJob.
- [ ] 7.5 Freeze exactly one primary video ID, source script job, DAM ReviewTask, version/hash/etag and approval observation in the new video job snapshot.
- [ ] 7.6 Add executor preflight that revalidates the primary video before reusing the existing TaskRun/draft-first execution path.
- [ ] 7.7 Apply DAM video rejected/deleted/unavailable events to block unsent jobs while preserving historical approved/sent snapshots.
- [ ] 7.8 Add the approved DAM video selector to the existing Content publish center and reuse existing job status, draft configuration and manual confirmation components.
- [ ] 7.9 Add tests for one-primary-video enforcement, no third approval, source script immutability, source change, duplicate creation, cross-Workspace denial and historical retention.

## 8. Frontend Real Wiring And Semantic Cleanup

- [ ] 8.1 Remove DAM `initialFolders`, `childFoldersMockData`, `initialFiles`, Unsplash examples and any failure-to-simulated-success fallback from production pages.
- [ ] 8.2 Wire DAM folders, media tags, scripts, proposals, review snapshots and videos through the existing `damApi` modules and reusable upload/dialog/table components.
- [ ] 8.3 Update Content review-list UI to display queued, DAM pending, approved, rejected and retryable failure states through existing `contentApi`/publish modules.
- [ ] 8.4 Keep script jobs out of direct platform configuration and show the existing DAM production handoff state instead.
- [ ] 8.5 Add static tests proving no new native fetch/request client, duplicate asset/publish UI, inline mock or simulated-success fallback was introduced.
- [ ] 8.6 Add accessible loading, empty, unavailable, permission-denied, retry and terminal-state behavior for all three flows.

## 9. Database, Security And Operations

- [ ] 9.1 Implement expand migrations in both repositories for integration identities, snapshot/hash, idempotency, outbox, media relation and video source fields with Workspace-aware indexes/constraints.
- [ ] 9.2 Add audited backfill commands with dry-run, resumable batches and exact counts; do not mutate approved/sent historical snapshots.
- [ ] 9.3 Move schema migration execution out of concurrent application startup into an independent release migration job and document expand/backfill/contract ordering.
- [ ] 9.4 Configure production CORS, TLS proxying, body limits, rate limits, safe access logs, secret store inputs and key rotation for both services.
- [ ] 9.5 Add health dashboards and alerts for upload/AI/review/callback/reconciliation/video/executor queues and dead letters.
- [ ] 9.6 Document and execute database/object metadata/outbox backup and restore drills with recovery objectives and evidence.
- [ ] 9.7 Run dependency, container, secret, authorization and signed-request security checks and resolve every production-severity finding.

## 10. Verification, Canary And Compatibility Removal

- [ ] 10.0 Complete the identity/permission/settings tasks in both existing domain changes: DAM authoritative membership/roles/credentials/`content_enabled`; Content tasks 11.* system-settings global-admin guard, Workspace-isolated model settings maintained by selected super admin, dual-layer super-admin scope, fixed `super_admin|workspace_admin|content_user` roles with `normal_user` denial, lifecycle revocation, reconciliation, and two-Workspace evidence.
- [ ] 10.1 Run OpenSpec validation, both OpenAPI contract checks, Content tests, DAM tests, frontend typecheck/lint/build and migration tests with all results green or explicitly blocked by an external production input.
- [ ] 10.2 Build the real Content/DAM/PostgreSQL/OSS/worker/frontend stack and verify readiness without developer-machine paths or local source mounts.
- [ ] 10.3 Execute API-level two-Workspace acceptance for media reference, approval approve/reject, video linkage, retries, replay, deletion, reconciliation and rollback with stable evidence IDs.
- [ ] 10.4 Execute real-cookie/JWT browser acceptance from Content creation through DAM review and video publish-center selection without localStorage auth, inline mock or simulated success.
- [ ] 10.5 Verify existing platform draft-first, manual send confirmation and manual metrics remain functional and that no unsupported auto-send/auto-metrics claim appears.
- [ ] 10.6 Run real-mode preflight for DAM readiness, HMAC current/previous keys, queues, migrations, contract version, dead-letter alerts and rollback controls.
- [ ] 10.7 Deploy a canary instance with the temporary global mode set to `real`, limit traffic at the deployment/ingress layer and observe the agreed error, latency, queue and tenant-isolation gates.
- [ ] 10.8 On canary failure, stop new submissions, preserve pending facts and roll back without compatibility confirmation; record and close the incident before retrying.
- [ ] 10.9 After full stable rollout, delete `dam_compatibility_bypass`, the temporary global mode, compatibility copy and obsolete tests without removing nullable channel/history support required by existing data.
- [ ] 10.10 Run contract migrations and final regression, update handover/capability matrix/playbook, archive the old compatibility change when eligible, and record production sign-off.

## 11. Content Product Boundary And Governance Closure

- [x] 11.1 Add a versioned, Workspace-aware prediction settings resource: global `GET/PATCH /api/v1/settings/prediction-defaults` and Workspace `GET/PATCH/DELETE /api/v1/workspaces/{workspace_id}/settings/prediction`; return `effective` plus `source`, and make DELETE restore inheritance.
- [ ] 11.2 Restrict the inheritance DTO to `persona_ai_enabled` and `prediction_profile` in the approved set `{lightgbm_fast, lightgbm_persona_accuracy}`; reject unknown, Legacy/Hawkes and sidecar values with 422 `CONTENT_PREDICTION_PROFILE_UNSUPPORTED`, remove Oransim/Provider/container parameters from user settings, migrate legacy `use_llm` semantics explicitly, and enforce `super_admin`-only read/write with current Workspace scope. Historical implementation evidence is retained, but the old Legacy contract is reopened until the new profile and migration readback are verified.
- [ ] 11.11 Execute the OransimConfig contract sequence: expand v1 keys/APIs, backfill `use_llm_per_workspace`, cut runtime/frontend to v1, return 410 `CONTENT_ORANSIM_CONFIG_DEPRECATED` on old routes, prove two-Workspace readback, then delete legacy schemas/services/frontend residue and `system_settings[oransim]`.
- [ ] 11.3 **Joint Gate only**: verify Wave 2's immutable prediction-snapshot storage/provenance and separately verify the Wave 3 latest cumulative metrics snapshot keyed by `PublishingJob × platform × content_type` at send-plus-14-days; prevent duplicate sample counting and retain model/feature/version references. Do not duplicate either implementation owner here.
- [ ] 11.4 Enforce ROI calibration activation gates of at least 20 valid samples per `workspace × offer` and at least 5 valid samples for the target platform; require confirmed send, positive cost and revenue/conversion evidence, preserve source labels, and never label conversion-value estimates as directly attributable revenue.
- [ ] 11.5 Reuse the platform metric catalog to persist raw platform fields, currency, timezone, attribution window and mapping/rule evidence; add explicit numerator/denominator/rate-key metadata; store numeric `content_engagement_rate` with `engagement_rate_context`, project only `engagement_rate` plus Chinese semantics to ordinary reports, and expose full context only through a controlled admin diagnostic surface. Compute only when the catalog-approved rule has real required fields; otherwise mark unavailable and remove generic `interactions / impressions` calculation. For aggregation, require at least 20 complete real snapshots after 14 days per platform × content type and at least 5 distinct PublishingJobs.
- [ ] 11.10 Add `GET /api/v1/admin/diagnostics/content-metrics/{snapshot_id}` for full context reads by `super_admin`; keep ordinary report DTOs/caches free of `include_context` or equivalent technical projections.
- [ ] 11.6 Remove top-level `interactions` in one migration from publish/report schemas, persistence, services, frontend types and OpenAPI; do not pseudo-split history, and return a stable 422 for old submissions.
- [ ] 11.7 Delete the Guest Token/Portal/long-lived-cookie/write chain, including routes, middleware allowlists, services and persistence; run an explicit cleanup migration for Guest credentials/access records and invalidate existing `od_guest` cookies.
- [ ] 11.8 Disable FastAPI `/docs`, `/redoc` and `/openapi.json` in production and exclude static OpenAPI artifacts from production images while retaining them for development/test contract checks.
- [ ] 11.9 Add two-Workspace acceptance evidence for inheritance/source reporting, role denial, snapshot thresholding, metric provenance, 422 compatibility rejection, Guest invalidation and production documentation non-exposure; update the handover, API contract and capability matrix with every intentional conflict closure.
