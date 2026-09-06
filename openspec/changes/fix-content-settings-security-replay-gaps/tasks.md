## 1. Documentation And Contract

- [x] 1.1 Update the Content handover, API contract notes, and browser playbook with the safe projection, body-level failure, mobile layout, and disposable fixture rules; cite `ISSUE-01/02/04/05/06/07/08/28` and `SET-01/02/03/06/07/10`, `SHELL-01`.
- [x] 1.2 Inventory current settings/capabilities/channel DTOs and frontend consumers; record the exact fields to keep/remove without introducing a parallel request layer.

## 2. Backend Projection And Failure Semantics

- [x] 2.1 Add backend tests for secret/token/host-command redaction, safe not-configured states, blank-credential rejection, body `ok=false`, upstream 4xx/404, and no readiness mutation.
- [x] 2.2 Implement the minimum safe response projection and stable business-state/error mapping in the existing settings, publish, and capabilities services.
- [x] 2.3 Verify OpenAPI/static contract parity and preserve the current `/api/v1/*` paths and existing credentials storage semantics.

## 3. Frontend Replay Surface

- [x] 3.1 Update the existing settings page and helpers to render safe status/empty/error states and remove retired copy/actions without changing the avatar-only route.
- [x] 3.2 Fix the 390x800 tab strip with the existing design system and add static/type assertions for no token-like URL, no raw debug command, no false-ready state, and visible mobile navigation.

## 4. Disposable Acceptance

- [x] 4.1 Create a disposable `acceptance-` settings fixture through the existing API/service or approved test factory; never log its secret.
- [x] 4.2 Replay save, read-back, activate, failed validation, and delete; record request summaries, persisted state, exact cleanup IDs, and browser evidence in the fixed playbook columns.

## 5. Verification

- [x] 5.1 Run backend unit/contract tests, frontend static/type tests, OpenAPI comparison, `openspec validate fix-content-settings-security-replay-gaps --strict`, and `git diff --check`.
- [x] 5.2 Restart the current Content stack only after tests pass and rerun the affected IDs `SET-01/02/03/06/07/10` and `SHELL-01`; preserve real cookie evidence and prove cleanup.
- [x] 5.3 Run the full Content regression and update the issue matrix without converting unrelated blockers into passes.
