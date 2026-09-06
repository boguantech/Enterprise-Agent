## 1. Contract And Failing Coverage

- [x] 1.1 Add safe async job schemas/OpenAPI paths and backend tests for submit, status transitions, review-only completion, unauthorized reads, cancellation, deletion, and source cleanup.
- [x] 1.2 Add frontend static/behavior tests proving the BrandKit page uses one async submission, exact-ID polling, truthful terminal states, and no simulated suggestion.

## 2. Persistent Worker Execution

- [x] 2.1 Register `brandkit.voice.suggest` on the existing TaskRun worker and persist only private opaque source metadata needed for execution.
- [x] 2.2 Add owner-scoped submit/read/cancel/delete endpoints that exclude sensitive fields and remove the exact temporary source at every terminal cleanup boundary.
- [x] 2.3 Ensure BrandKit/Offer disposable deletion removes bound suggestion tasks without affecting unrelated TaskRuns or permanent Assets.

## 3. Browser Wiring

- [x] 3.1 Add existing-request-layer helpers for async submit/status/cancel/delete and bounded condition polling.
- [x] 3.2 Update the BrandKit detail page to review/save only a completed real suggestion and render pending/failed/cancelled/deadline states.

## 4. Targeted Acceptance And Verification

- [x] 4.1 Run backend/frontend target tests, typecheck, target lint, OpenAPI live-vs-doc, strict OpenSpec validation, and `git diff --check`.
- [x] 4.2 Restart API/worker and replay only `BRAND-05` with a fresh real-cookie `acceptance-` file fixture, refresh reread, failure branch, exact cleanup, and deletion-after-404 evidence.
- [x] 4.3 Update ISSUE-34, evidence index, playbook, final regression, and change verify report with Completeness/Correctness/Coherence and archive readiness.
