## Why

The current frontend implementation covers the main Content IA split, but it still fails acceptance because the running stack is not aligned with the static OpenAPI contract, touched frontend files have blocking lint errors, and several publish-center states imply capabilities that are not actually available.

This change closes those gaps so Content operators can move through `效果分析 -> 提交审核 -> 平台发布` without seeing stale page names, raw technical state, or simulated success.

## What Changes

- Add a repo-local acceptance closure change for the Content workshop and publish center instead of modifying the already-complete restructure/executor changes.
- Rebuild and validate the current worktree Content stack so runtime OpenAPI exposes platform accounts, executor capabilities, executor jobs, and review submission endpoints.
- Make the publish center show only platform-publishable content and true external execution history; scripts stay review-only and never present platform publish configuration.
- Move user-facing review language away from `DAM`; Content workshop owns self-review submission and review confirmation while publish center owns platform draft/direct execution.
- Add scheduled executor submission as a minimal backend contract by accepting optional `scheduled_at` and reusing existing TaskRun scheduling.
- Normalize transient account/capability failures into short-lived messages and stable empty states instead of persistent raw error banners.
- Align Content-domain page headers to a consistent 24px title / 14px description pattern.
- Remove raw JSON/English technical state from publish evidence views and fix blocking lint errors in touched files.

## Capabilities

### New Capabilities
- `content-publish-acceptance-frontend`: covers Content workshop/publish-center UI semantics, header alignment, script review-only behavior, transient errors, history classification, and user-facing evidence summaries.
- `publishing-executor-scheduling`: covers optional scheduled external executor submission and runtime stack readiness for platform account/executor endpoints.

### Modified Capabilities

None; this repo does not yet have canonical `openspec/specs/` entries for these active Content changes.

## Impact

- Frontend: `frontend/src/app/(dashboard)/content/**`, dashboard layout, settings publishing section, publish API helper, and related frontend tests.
- Backend: Content publishing executor schemas/API/service and backend tests for scheduled task submission.
- Operations: current worktree `docker/content` stack must be rebuilt for browser acceptance so runtime OpenAPI matches this branch.
- Constraints: keep all frontend Content requests on `contentApi` and `/api/v1/*`; do not create another publish workspace, raw fetch path, fake success state, or user-visible `DAM` label.
