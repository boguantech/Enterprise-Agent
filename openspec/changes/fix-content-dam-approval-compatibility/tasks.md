## 1. Documentation And Contract

- [x] 1.1 Add the DAM compatibility change and align Content handover, API contract, platform matrix, and platform runtime design.
- [x] 1.2 Update OpenAPI and public frontend/backend types for nullable review channel and explicit compatibility status.

## 2. Backend State Transition

- [x] 2.1 Add failing backend tests proving channel-free transactional approval and forbidding `internal_self_review` creation/use.
- [x] 2.2 Make publishing job review/channel compatibility fields nullable and add an Alembic migration.
- [x] 2.3 Implement the review-list compatibility submit path as a single backend transaction and remove frontend per-job confirm calls.
- [x] 2.4 Remove the `internal_self_review` service branch and reject hidden fallback adapters from normal channel APIs.

## 3. Legacy Data Cleanup

- [x] 3.1 Add failing tests for dry-run and explicit cleanup scope.
- [x] 3.2 Add a background cleanup command that deletes legacy self-review channels and associated jobs/tasks while preserving creations/workspaces/accounts.

## 4. Frontend Semantics

- [x] 4.1 Update static tests and Content workshop copy to show `已审核待发送` without DAM success, external delivery, or self-review claims.
- [x] 4.2 Verify the publish center still accepts only confirmed non-script jobs and keeps Xiaohongshu draft runtime/evidence gates unchanged.

## 5. Verification

> **Blocked on 2026-07-18:** DAM domain code/callback runtime is not available. Keep 5.1–5.3 unchecked. Do not substitute mock DAM responses, guessed endpoints, or the Content compatibility path for real DAM verification. Once DAM is actually present, run local checks first, then container/browser checks, and record the external platform-account blocker separately.

- [ ] 5.1 Run OpenSpec strict validation, backend tests, OpenAPI checks, frontend typecheck, targeted lint, and related static tests.
- [ ] 5.2 Rebuild the Content stack, run migration/cleanup dry-run, and verify browser clicks from review submission to Xiaohongshu draft configuration.
- [ ] 5.3 Attempt real Xiaohongshu QR login, verification, and draft creation; record missing real account as an external blocker without mock success.
