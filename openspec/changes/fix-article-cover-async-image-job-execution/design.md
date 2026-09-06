## Context

Article cover currently creates and commits an ImageGenerationJob, then awaits Provider submission/polling and image persistence in the same HTTP request. Right Codes limits status checks to 30, but submission, each poll, and result download can each wait up to 60 seconds. Four real requests exceeded the browser's 180-second evidence window without an HTTP terminal response.

The system already has ImageGenerationJob as the business ledger and TaskRun as the durable execution queue. The Image Studio path proves the Provider can complete and persist through the existing ImageJob/Asset boundary.

## Goals / Non-Goals

**Goals:**

- Return the exact pending Article-cover ImageJob promptly.
- Execute Provider work in the existing TaskRun worker against that same job.
- Bound the whole Provider operation as well as poll count.
- Let the UI poll the exact job and render processing/completed/failed truthfully.
- Preserve existing Asset, Creation cover URL, lineage, cleanup, and safe DTO behavior.

**Non-Goals:**

- No new image table, external queue dependency, Provider-specific frontend, or placeholder completion.
- No change to Image Studio brief/refine semantics beyond shared timeout correctness.
- No platform draft/send or DAM work.

## Decisions

### 1. ImageGenerationJob remains the sole business fact

The request creates the normal `article_cover` ImageJob as `pending`. A TaskRun with type `image.article_cover.generate` points to that job and carries the normalized request parameters privately. The worker calls the existing cover generation implementation with the pre-created job; it must not create a second ImageJob.

### 2. TaskRun owns execution and restart recovery

The existing queue provides claim locking, stale-running recovery, and one-at-a-time worker execution. In-process `BackgroundTasks` was rejected because it is not durable across API restart and would compete with the existing worker ownership model.

### 3. Whole-operation deadline wraps the adapter

The adapter keeps at most 30 polls and two-second condition waits, but every upstream request also receives a small per-call timeout and the entire submit/poll/download coroutine has a configured wall-clock deadline. Timeout persists the existing ImageJob as failed/retryable with business copy.

### 4. The UI submits once and polls by ID

Article Studio accepts the 202/pending response, polls `/image-jobs/{id}`, and stops only at completed/failed or its own bounded observation deadline. It never calls `/cover` again automatically. A completed job updates the existing Creation cover URL and Asset as before.

### 5. Cleanup follows existing exact-ID APIs

Acceptance deletes the exact ImageJob (and generated Asset if any), Creation, and Offer through public APIs, then rereads them missing. TaskRun bound to a deleted disposable job is removed by the existing ImageJob cleanup owner or explicit exact cleanup path.

## Risks / Trade-offs

- [Risk] API compatibility changes from completed 201 to pending 202. → Keep the same response schema/status field and update the only shipped caller; document asynchronous behavior in OpenAPI.
- [Risk] Worker fails after Provider completion but before persistence. → The ImageJob remains non-completed and recovery is idempotent by exact job; no result is inferred from a Provider task alone.
- [Risk] A global deadline cancels an HTTP coroutine while upstream continues. → Persist failed/retryable locally and never synthesize an Asset; a later explicit user retry creates a new auditable job.
- [Risk] Existing direct service tests expect synchronous completion. → Retain the synchronous service entry for tests/internal callers and add a pre-created-job execution path for the worker.

## Migration Plan

1. Add failing service/API/frontend tests.
2. Add pending-job enqueue and worker handler, then exact-ID UI polling.
3. Restart API/worker/frontend/Nginx and validate no stale work.
4. After explicit user authorization, use at most two new real submissions for `STUDIO-02`.
5. Roll back the route/UI while leaving failed/pending jobs readable and cleanable; do not rewrite them completed.

## Open Questions

Resolved on 2026-07-19: the user authorized at most two post-fix real Provider submissions. Both were used; no third submission is permitted in this replay.
