## 1. Contract And Failing Tests

- [x] 1.1 Add backend tests for pending ImageJob enqueue, one bound TaskRun, same-job completion/failure, restart-safe idempotency, and whole-operation timeout.
- [x] 1.2 Add frontend tests for one cover submission, exact-ID polling, refresh reread, truthful failure/deadline state, and no implicit resubmission.

## 2. Durable Cover Execution

- [x] 2.1 Add a pre-created Article-cover ImageJob enqueue path and register `image.article_cover.generate` on the existing TaskRun worker.
- [x] 2.2 Execute the existing provider/image persistence logic against the exact pre-created job and retain safe failure/Asset/Creation cleanup semantics.
- [x] 2.3 Add a whole-operation Provider deadline while retaining at most 30 status polls and stable retryable timeout copy.

## 3. Browser Wiring

- [x] 3.1 Change the `/creations/{id}/cover` route to return the pending job promptly without finalizing a fake success.
- [x] 3.2 Update `imageGenerationApi` and Article Studio to poll the exact job, render pending/completed/failed, and never resubmit automatically.

## 4. Targeted Acceptance And Verification

- [x] 4.1 Run target backend/frontend tests, typecheck, lint, OpenAPI live-vs-doc, strict OpenSpec validation, and `git diff --check`.
- [x] 4.2 Restart API/worker/frontend/Nginx and replay only `STUDIO-02` with at most two real Provider submissions and at most 30 polls each.
- [x] 4.3 Prove exact ImageJob/Asset/Creation/Offer/TaskRun cleanup and update ISSUE-35, evidence, playbook, final regression, and three-dimensional verify.
