## Context

The previous frontend pass split the Content IA into `内容工坊` and `发布中心`, but browser acceptance still reveals runtime endpoint drift, blocking lint errors, and confusing publish-center semantics. The runtime API currently comes from an older worktree container, so it does not expose the platform account and executor routes present in the branch OpenAPI schema.

The implementation must keep the existing Content backend model and current `/api/v1/*` paths. Frontend requests continue through `contentApi`/existing API helpers. Platform account credentials are configured manually in settings by the operator; fake runner acceptance is not a substitute for real-account verification.

## Goals / Non-Goals

**Goals:**
- Make the current worktree runtime stack expose the expected platform account and executor endpoints.
- Fix touched-file lint blockers without expanding into unrelated DAM/legacy lint cleanup.
- Make `效果分析 -> 提交审核 -> 平台发布` the visible operator chain.
- Keep scripts review-capable but not platform-publishable.
- Add optional scheduled executor submission by reusing TaskRun scheduling.
- Remove persistent raw endpoint failures and raw JSON evidence from user-facing pages.
- Align Content-domain page header hierarchy.

**Non-Goals:**
- Implement a new publish workspace or second API layer.
- Implement DAM backend behavior or make DAM a user-facing label.
- Replace OpenCLI/Wechatsync command bridges.
- Seed or store real platform credentials outside the settings page.
- Make full-repo lint pass for unrelated DAM/legacy pages.

## Decisions

1. **Review terminology stays Content-facing.**
   - Use `提交审核`, `审核状态`, and `审核通过` in the UI.
   - The underlying dam-review endpoint may be reused later, but `DAM` is not front-stage copy.
   - Alternative considered: keep DAM labels for transparency. Rejected because the user-facing IA treats DAM as a downstream dependency, not the operator's current task.

2. **Self-review approval uses existing publish job confirmation.**
   - Content workshop review submission creates or locates the review job and then persists approval with existing confirm semantics.
   - Alternative considered: frontend-only approved state. Rejected because it would simulate success.
   - Alternative considered: add a new self-review endpoint. Rejected for this pass because existing confirmation semantics are already present.

3. **Scripts are review-only in publish center.**
   - Script cards can expose review status/action but cannot open platform publishing configuration.
   - Non-script reviewed content keeps platform draft/direct actions.

4. **Publish history is external-execution history.**
   - A job enters history only when external execution state exists.
   - Review-only pending/rejected/notification failures stay out of publish history.
   - Duplicate creation rows remain job-granular and show job timing/batch context.

5. **Scheduled executor submission is a minimal backend extension.**
   - Add `scheduled_at` to `PublishingExecutorSubmitRequest`.
   - Validate future timestamps in the executor API.
   - Pass `scheduled_at` through `PublishingService.submit_external_execution_task` into `enqueue_task`.
   - Do not change OpenCLI/Wechatsync command payloads.

6. **Account/capability failures become transient messages.**
   - Page-level persistent banners are replaced by short-lived messages and stable setup/empty states.
   - API helper still surfaces real failures; the UI chooses presentation.

7. **Content headers use one compact app pattern.**
   - H1: 24px/700.
   - Supporting copy: 14px.
   - Header left boundary aligns to the page's main content boundary.

## Risks / Trade-offs

- Runtime stack rebuild may conflict with existing ports → use current worktree compose/override and verify actual mapped ports before browser tests.
- Real-account acceptance can be blocked by missing platform credentials → report as external configuration blocked, not fake runner success.
- Auto-confirm review may alter existing review-list expectations → cover with focused tests and preserve existing confirm endpoint semantics.
- Scheduled tasks require worker availability → validate both TaskRun creation and worker-visible scheduled params.
- Header alignment across all Content pages touches many files → keep edits to shared components where possible and avoid redesigning page internals.

## Migration Plan

1. Create backend/API changes and tests for scheduled executor submission.
2. Update frontend helper/types and publish-center payload.
3. Refine Content workshop/publish-center states and labels.
4. Align Content page headers.
5. Rebuild the current worktree Content stack and verify runtime OpenAPI.
6. Run typecheck, focused lint, static tests, backend tests, and browser smoke/acceptance.
