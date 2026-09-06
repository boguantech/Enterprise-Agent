## Context

The current `POST /brandkits/{id}/suggest-voice` extracts input and awaits the selected `brandkit_extract` adapter in the browser request. Current replay reached the endpoint but produced no HTTP terminal response within 180 seconds. A later endpoint timeout can fail closed, but it cannot make a successful suggestion durable or observable.

The Content backend already has a persistent `TaskRun` queue, a worker loop, workspace/entity ownership, status transitions, and startup recovery. Reusing it avoids a second generic job engine. Uploaded source material must remain temporary and private.

## Goals / Non-Goals

**Goals:**

- Return an exact persistent job ID promptly.
- Run extraction and the existing AI adapter in the current task worker.
- Expose only a safe status/result projection and support cancel/delete cleanup.
- Keep the suggestion review-only until the existing BrandKit PATCH saves it.
- Make restart, failure, cancellation, and fixture cleanup truthful.

**Non-Goals:**

- No DAM implementation, prompt rewrite, new LLM provider, or storage of credentials.
- No automatic BrandKit mutation on job completion.
- No raw uploaded text, URL, Provider response, TaskRun params, artifact/debug refs, user ID, or workspace ID in ordinary responses.

## Decisions

### 1. Reuse TaskRun as the persistent job

Use a dedicated `brandkit.voice.suggest` task type with `entity_type=brandkit` and `entity_id=<kit>`. The existing worker owns execution and recovery. A new generic job table would duplicate queue semantics; in-process-only `BackgroundTasks` would lose work and cancellation state on restart.

### 2. Temporary source is stored by an opaque upload ID

Submission validates the file/URL input and saves file bytes or a small normalized source descriptor under an `acceptance`-safe temporary storage path. TaskRun params contain only the opaque private storage key and source kind. The public DTO omits params and source values. Completion, failure, cancellation, exact deletion, or TTL recovery removes the temporary source.

### 3. Completion is review-only

The worker stores the generated suggestion in the task result/artifact boundary, and the safe GET projection returns only the suggestion for an authorized owner when status is `completed`. It does not write `BrandKit.brand_voice`. The existing save API remains the only mutation point.

### 4. Cancellation and deletion are state-aware

Pending work can be cancelled before execution. Running work records cancellation requested and discards any late result. Deletion is allowed only after a terminal state, removes the exact task/source, and a subsequent GET returns 404. BrandKit/Offer cleanup also removes bound disposable tasks.

### 5. Browser polling is bounded and condition-based

The page submits once, polls the exact job ID until a terminal state or the configured UI deadline, and displays truthful status. It never retries submission implicitly or synthesizes a suggestion.

## Risks / Trade-offs

- [Risk] A worker crash occurs after the Provider call but before completion persistence. → Recovery requeues only stale non-terminal work and completion remains idempotent by exact task ID.
- [Risk] Cancellation cannot interrupt a third-party socket immediately. → Record cancellation request, suppress late success, and clean the temporary source at the terminal boundary.
- [Risk] Suggestion text is sensitive derived content. → Scope every read to the BrandKit owner and exclude it from list/log/evidence projections.
- [Risk] Existing synchronous callers remain. → Keep the old endpoint as a compatibility path with a stable timeout; only the shipped UI uses the new asynchronous endpoints.

## Migration Plan

1. Add task registration, safe schemas, endpoints, source cleanup, and tests.
2. Update the UI helper/page to submit and poll.
3. Restart API/worker and verify readiness.
4. Replay `BRAND-05` with one fresh fixture and exact deletion/404 reread.
5. Rollback by reverting the UI to the bounded compatibility endpoint; pending new task type remains failed/disabled rather than fabricated complete.

## Open Questions

None. The user authorized a separate asynchronous change and current replay only.
