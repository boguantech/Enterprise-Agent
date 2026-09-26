## Context

The publish center filters platform and content type in the browser over one page of jobs, then shows `availableJobs.length` next to a pager whose total ignores those filters, so the two numbers describe different populations. The studio canvas reads `content || script || body` while section refine writes `structured_content.sections`. Script mode hard-codes its length at 180 behind a version selector, while article mode exposes a 50–5000 input. The simulation card renders an action label and a verdict badge from independent sources. Topic history always renders a pager and a page heading. The login page and several backend `detail` strings are English inside a Chinese product.

## Goals / Non-Goals

**Goals:**

- One filtered population for the publish count and the pager total.
- A canvas that shows the text a section refine just wrote.
- An adjustable script target length that still defaults to 180.
- One status on a simulation card.
- No pager or page heading over an empty topic history.
- Chinese login chrome and Chinese renderings of the known English backend details.

**Non-Goals:**

- No change to backend copy, including the English `detail` strings.
- No change to article mode behavior.
- No new issue for the already-tracked ISSUE-20260920-050.

## Decisions

### 1. Publish counts use server-side filter-aware totals

**Chosen:** add `platform` and `content_type` query parameters to `GET /api/v1/publish/jobs` and apply both to the row query and the count query in `PublishingJobRepository.list_by_workspace`. The publish page sends the active filters and reads `total` back, so "可发布 N 条" and "共 M 条" describe the same filtered population.

**Rejected:** relabeling the count as page-local, which leaves the contradiction in place, and fetching every job to count client-side, which does not scale and was explicitly ruled out.

**Consequence:** the count and the pager can no longer disagree about which jobs exist. The available/history split remains a client partition of the filtered population, so on a single page the two tab counts add up to the filtered total. The platform predicate mirrors `inferPlatform` (execution platform, then `source_platform_id`, then the snapshot platform) and the type predicate mirrors `getCreationType` (snapshot `content_type`, with a missing type plus `source_app=script_writer` counting as `script`).

### 2. Script target length reuses the article input

**Chosen:** script mode renders the same numeric input as article mode, bounded to 50–5000, and its state still initializes at 180. Article mode is untouched.

**Rejected:** a 0 sentinel meaning "model default", and lowering the schema floor from 50 to 0. Both would change the contract for every caller to express one mode's default.

**Consequence:** `ScriptWriterRequest.word_count` and `ScriptWriterBatchRequest.word_count` stay `ge=50, le=5000`, and both script submissions already send `word_count`, so no API change is required. The script version selector remains a separate control.

## Risks / Trade-offs

- [Risk] Jobs created before `source_platform_id` was snapshotted have no platform signal and fall out of every platform filter. → Same behavior as the previous client filter, which also defaulted those jobs to one platform only when nothing matched; the server now excludes them instead of guessing.
- [Risk] The available/history partition is still client-side, so past the first page a tab count reflects the current page while the pager total reflects every filtered page. → The filtered total and the pager agree, which is the requirement; both tabs are drawn from the same filtered response.
- [Risk] An exact-string error mapping misses a backend detail that gains punctuation. → Mappings are exact and sit before the generic fallback, so an unmatched string still renders as before.

## Migration Plan

1. Add the two query parameters and the shared row/count predicates, with a repository test.
2. Point the publish page at them and drop the client-side re-filter.
3. Apply the canvas, length, badge, pager, and Chinese-surface fixes.
4. Run the frontend typecheck and the `frontend/tests/*.test.mjs` suite.

Rollback is a straight revert; no migration or data rewrite is involved.

## Open Questions

None. Both product decisions above were made before implementation.
