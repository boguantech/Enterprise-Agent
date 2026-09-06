# Tasks

## Documentation

- [x] Add OpenSpec proposal/design/tasks/spec for `add-platform-draft-first-executors`.
- [x] Update Content handover, API contract, capability matrix, code audit, executor audit, and automatic publishing decision docs to draft-first Phase G wording.
- [x] State the current status clearly: Phase F control plane is present; real platform send/write, draft-to-public polling, and performance return are still Phase G work until implemented and tested.

## Backend

- [x] Add schema for `publish.external.publish.poll`.
- [x] Enforce direct publish permission through explicit `allowed_modes`.
- [x] Prevent metrics sync while the external execution is only `draft_saved`.
- [x] Add a worker-side executor service with disabled and fake runner modes.
- [x] Map Wechatsync draft results to `draft_saved`.
- [x] Map OpenCLI WeChat fallback without stable id to `REMOTE_ID_NOT_FOUND`.
- [x] Add fake draft -> poll completed -> metrics pull loop for container and unit acceptance.

## Worker / Container

- [x] Add Content worker service to `docker/content/docker-compose.yml`.
- [x] Add executor environment knobs and browser profile volume boundary.

## Frontend / Contract

- [x] Keep frontend helper on `contentApi` and `/api/v1/*`.
- [x] Extend frontend types for `poll_publish`.
- [x] Regenerate OpenAPI JSON.

## Verification

- [x] Run Phase F and Phase G backend tests.
- [x] Run publish executor static frontend test.
- [x] Run existing ROI/content wiring static tests.
- [x] Record remaining real-profile acceptance gap separately from fake-runner acceptance.

## Phase G+ Documentation / Spec

- [x] Update OpenSpec proposal/design/tasks/spec for DAM review reservation, platform account login/verify tasks, executor capabilities, and frontend handoff.
- [x] Add the independent frontend spec document for settings platform-account components and `/content/publish` execution-state components.
- [x] Sync Content docs `00/07/09/16/17`, the automatic publishing decision, DAM `05/07`, and the browser-click acceptance playbook to the same Phase G+ wording.

## Phase G+ Backend

- [x] Add DAM review schemas and Content endpoints for DAM submit and callback.
- [x] Store DAM review state under `remote_refs.dam_review` without ORM or migration changes.
- [x] Add platform account login/verify schemas, endpoints, worker handlers, and fake-runner updates.
- [x] Add executor capabilities schema and endpoint.
- [x] Regenerate `docs/Content/api-contracts/openapi-schema.json`.

## Phase G+ Verification

- [x] Add backend tests for DAM submit/callback, platform account tasks, capabilities, and Phase G regression behavior.
- [x] Add static/contract checks for OpenAPI paths and forbidden `/api/v1/content/*` current-path drift.
- [x] Run focused backend tests and document container/browser acceptance status.

## Phase G.1 Documentation / Spec

- [x] Update OpenSpec proposal/design/spec/frontend handoff to cover platform payload snapshots, real worker runner boundaries, direct runtime gating, api-token WeChat direct, and artifact manifests.
- [x] Sync Content docs and the automatic publishing decision to distinguish Phase G+ control-plane completion from Phase G.1 real runner implementation and remaining real-profile acceptance.

## Phase G.1 Backend

- [x] Add platform payload summary schema and render Xiaohongshu / WeChat Official Account payload snapshots from Creation, structured assets, cover URL, and Asset/Storage refs.
- [x] Enforce `CONTENT_EXECUTOR_ALLOW_DIRECT` for direct mode and require WeChat Official Account direct accounts to use `auth_type=api_token`.
- [x] Add real worker runner selection for OpenCLI, optional Wechatsync bridge, WeChat Official Account API-token direct candidate, Xiaohongshu public poll, Xiaohongshu metrics pull, and sanitized artifact manifest refs.
- [x] Extend platform account real task runner for browser profile preparation/verification and WeChat api-token verification.
- [x] Update docker and env examples with direct switch, command timeout, profile root, Wechatsync bridge, and WeChat official API base.
- [x] Regenerate `docs/Content/api-contracts/openapi-schema.json`.

## Phase G.1 Verification

- [x] Add backend tests for platform payload rendering, direct gate, Xiaohongshu ID conflict handling, and artifact manifest redaction.
- [x] Run focused Phase F/G/G+/G.1 backend tests.
- [x] Record that real profile/browser acceptance remains gated on controlled account configuration and explicit direct switch.
