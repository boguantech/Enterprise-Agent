## Why

`ISSUE-35 / STUDIO-02` proved that Article cover generation can hold the browser request past 180 seconds even when the same real image Provider completes Image Studio work. The adapter limits poll count but each upstream HTTP call can consume its own timeout, so a synchronous request is not a bounded user-visible execution model.

## What Changes

- Persist the existing Article-cover ImageJob before Provider work and return it promptly as `pending`.
- Enqueue the exact ImageJob on the existing TaskRun worker; execute the current cover generation, ImageProvider, Asset persistence, Creation update, and failure cleanup against that same job.
- Make the Article Studio poll the exact ImageJob ID to `completed` or `failed`, render true processing/failure state, and never resubmit implicitly.
- Preserve Provider limits at no more than 30 status polls per submission and add a whole-execution deadline so per-request socket timeouts cannot make the worker unbounded.
- Recover stale work through the existing queue and keep failed jobs retryable without placeholder completion.
- After tests pass, use at most two newly authorized real Provider submissions to rerun only `STUDIO-02`, with exact ImageJob/Asset/Creation/Offer cleanup.

## Capabilities

### New Capabilities

- `content-article-cover-async-execution`: Durable asynchronous Article-cover ImageJob execution, exact polling, bounded Provider time, and truthful cleanup.

### Modified Capabilities

None.

## Impact

- Backend: existing image-generation API/service, ImageGenerationJob, TaskRun worker, ImageProvider adapter timeout boundary.
- Frontend: existing `imageGenerationApi` and Article Studio cover panel.
- No new image table, Asset store, frontend request layer, DAM behavior, or platform write.
- Acceptance: `ISSUE-35 / STUDIO-02`, workshop and parent evidence/verify documents.
