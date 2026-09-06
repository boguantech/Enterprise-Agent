## Why

`ISSUE-34 / BRAND-05` proved that the synchronous BrandKit `suggest-voice` request can remain open for more than 180 seconds even though the selected `brandkit_extract` adapter can succeed independently. A fail-closed HTTP timeout makes the error truthful but cannot satisfy the product requirement to review, persist, reread, and clean up a valid suggestion.

## What Changes

- Add a persistent, workspace-scoped asynchronous brand-voice suggestion job for file and URL inputs.
- Make submission return promptly with an exact job ID; expose safe status polling, cancellation, and exact deletion without returning uploaded source contents, Provider credentials, raw responses, or debug references.
- Execute the existing `brandkit_extract` adapter outside the browser request, persist `pending/running/completed/failed/cancelled`, and keep the resulting suggestion review-only until the user explicitly saves the BrandKit.
- Update the existing BrandKit UI/API helper to poll the job with a bounded schedule, show truthful failure/cancellation states, and never simulate a suggestion.
- Preserve the current synchronous endpoint only as a compatibility boundary with a stable timeout; the current UI moves to the asynchronous path.
- Re-run only `BRAND-05` with a fresh `acceptance-` Offer/BrandKit fixture and exact job/BrandKit/Offer cleanup.

## Capabilities

### New Capabilities

- `content-async-brand-voice-suggestion`: Asynchronous BrandKit voice suggestion submission, safe polling, review-only completion, cancellation, and exact cleanup.

### Modified Capabilities

None.

## Impact

- Backend: BrandKit API/schema/model/service execution and existing AI adapter resolution.
- Frontend: existing `brandsApi` helper and BrandKit detail page only.
- Persistence: one Content-owned job record and migration; no Content core table rewrite and no DAM implementation.
- Acceptance: `ISSUE-34 / BRAND-05`, current browser evidence, issue/evidence/playbook/final verify documents.
