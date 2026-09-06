## Context

The replay matrix contains both ordinary Content API failures and a product-clarified Studio context issue. The current implementation already has `ContextService.resolve_brand_voice()`, surface-aware Memory retrieval, existing ImageProvider/ImageJob persistence, and frontend API helpers. The design therefore closes observability and state gaps around those seams instead of recreating generators or prompt builders.

## Goals / Non-Goals

**Goals:**

- Make preview truthfully summarize layered context without leaking raw prompt material.
- Keep Topic Plan identity singular across generated-result/history views.
- Restore the declared Content API paths and cleanup semantics.
- Add one Right Codes adapter path inside the existing ImageProvider contract.
- Make empty/failed/cancelled Studio states replayable and cleanable.

**Non-Goals:**

- No rewrite of Topic/Article/Script/Image prompts or OpenLucid source.
- No frontend fetch, second image job table, second Asset store, or provider-specific UI.
- No real platform draft creation, send, public polling, candidate attribution, or metrics scraping.
- No storage of the user-provided API key in code, `.env`, fixtures, screenshots, logs, or OpenSpec.

## Decisions

### 1. Preview is a safe derived projection

The preview may expose layer names, counts, scope, `resolved`, `injected`, `absent`, and `not_applicable` states. It does not echo BrandKit voice, Memory text, or a full prompt. Each generator keeps its current injection boundary; tests assert that the preview status is derived from the same service result used by the generator.

### 2. Topic Plan identity comes from persistence

The server-created Topic Plan ID is the only fact identity. The frontend may render a generated card immediately, but history must merge by ID and use a secondary reference rather than append a duplicate object.

### 3. Right Codes is an adapter, not a new capability surface

The adapter normalizes the existing image request to Right Codes' OpenAI-compatible `POST /draw/v1/images/generations`, forces `async=true`, polls the site-level `GET /v1/tasks/{task_id}` endpoint (without `/draw`), accepts a configured model override with `gpt-image-2` as default, and stores the provider task ID only in server-side ImageJob params. Official Images completion responses may omit `status` and return a non-empty `data` collection directly. A completed provider response still passes through the current Asset/ImageJob persistence and cleanup path.

### 4. Provider readiness and fixture evidence are separate

Real Provider configuration is required to call the real image path. If it is unavailable, the run remains blocked. Backend tests may use dependency injection stubs; disposable completed/failed ImageJob fixtures may prove UI state and cleanup but cannot be presented as a real Provider execution.

### 5. One cleanup owner per temporary artifact

The existing upload ID is the cleanup key. Do not copy temporary files into a second directory or make page removal the only cleanup. Permanent Asset deletion remains governed by `assetsApi` and its ownership checks.

### 6. Final evidence uses isolated browser-owned facts

`BRAND-05` and `KNOW-04` must use a fresh Offer-scoped BrandKit/Knowledge set created for the current run. Invalid file input must not mutate BrandKit; valid extraction must be reviewed, saved, and reread. Knowledge QA must exercise both the ordinary JSON endpoint and the browser SSE path against the exact disposable knowledge fact. Provider replay remains separate from Content fixtures: only a real upstream outcome may prove STUDIO-02/05, with 30×2-second polling and no more than four submissions per matrix item.

### 7. Knowledge citations use deterministic canonicalization

Provider-returned `referenced_titles` may echo an exact server-owned title or body while changing only surrounding quotes, whitespace, or terminal punctuation. The API canonicalizes only those formatting differences and maps a reference only when the normalized server-owned value is unique. It does not use fuzzy similarity, answer-text inference, or a fallback to the first context item; unmatched or ambiguous values remain unbound.

### 8. KOL filtering has one server-owned result set

The existing `active_only=true/false` contract remains backward compatible for active-only and all-profile callers. The KOL list adds an explicit three-state activity filter for the UI; the server applies it to both the row and count statements before offset/limit. The frontend does not post-filter a paginated page.

### 9. KOL reentry is closed at both client and API boundaries

The Modal uses an immediate ref-backed in-flight lock plus disabled actions so a second click cannot race React rendering. Database uniqueness remains authoritative for cross-client races; profile and workspace-relation create/update paths translate `IntegrityError` into HTTP 409 after rolling back the failed transaction. No idempotency table or ORM migration is introduced.

### 10. Oransim triggering follows the Creation source intent

`manual` and `content_studio` creation means “save this content”, not “spend prediction capacity now”. Their public create path persists the Creation without creating a simulation review or prediction TaskRun, and the UI reports `not_started`/“未仿真”. The existing Strategy Simulation page remains the single explicit entry: its existing review POST creates one pending review and enqueues the existing `predict.oransim` TaskRun; existing GET endpoints reread `pending/running/completed/failed`.

`script_writer` batch generation already tells the user that prediction is queued and already enqueues `predict.oransim`. That source keeps automatic asynchronous prediction, but the create path and script service must not enqueue the same Creation twice. The existing `TaskRun.unique_key`, handler registry and review table are reused; no new queue, endpoint family, page or client is introduced.

The alternative “all eligible Creation automatically predicts after save” is explicitly deferred. It would improve prediction coverage but retain hidden cost for manual drafts and requires a separately confirmed capacity/budget policy.

### 11. Simulation review is a Creation-owned child resource

`StrategySimulationReview` has no independent user-facing identity after its Creation is deleted and is not the audit ledger; `ContentAuditRecord` already owns safe audit facts. `CreationService.delete` therefore removes reviews by exact `creation_id`, removes TaskRuns only by `entity_type="creation" + entity_id`, then deletes other owned resources and the Creation in the same transaction.

Database constraints may provide a final cascade guarantee after a read-only historical orphan scan, but the service remains the single cleanup owner. Retaining raw Oransim request/response as an anonymized orphan, adding soft delete, or creating a cleanup worker are out of scope.

### 12. Asset availability is projected, not repaired

`parse_status=done` and `status=ready` describe processing, not whether referenced bytes still exist. The Asset DTO therefore derives `availability` from the source-of-truth reference at read time and derives `preview_availability` separately. For local images, a readable original is required for file-dependent actions; a missing thumbnail may fall back to that original through the existing thumbnail endpoint. A surviving thumbnail does not make a missing original reusable. Historical rows and storage paths are not rewritten, deleted or backfilled with fake files.

The frontend consumes this projection through the existing `assetsApi`. It does not probe `/thumbnail` and then `/file` to discover state. An unavailable Asset renders “历史文件不可用”, omits a broken `<img>` when no preview can be served, and disables only actions that require bytes; metadata read and public deletion remain available.

### 13. Generated Asset ownership starts at persistence

The generated Asset and ImageJob remain independently deletable facts. After `_persist_generated_asset` records `generated_asset_id`, the Asset owns the shared storage object and `delete_image_job` must not remove it. If no generated Asset exists, the ImageJob may still clean up a job-owned `/uploads/` object. This prevents new orphan `ready/done` Assets without changing the two existing historical rows.

## Risks / Trade-offs

- Provider response variants may return URL or base64; normalize both and fail closed on missing/unsafe output.
- Preview fields can drift from actual injection; share a typed service result and assert it in generator tests.
- A history merge can hide a real duplicate if IDs are missing; treat missing IDs as an error, never deduplicate by title alone.
- Existing user changes in the dirty tree may overlap; implementation must inspect current files and make minimal patches.
- Availability checks add a filesystem stat to Asset list/search reads; keep the projection synchronous and local, and do not turn it into an object download or retry loop.

## Migration Plan

1. Update the handover, issue matrix, OpenAPI notes and Studio acceptance rows.
2. Add contract tests for preview, API paths, identity, error mapping, provider polling and cleanup.
3. Implement the minimal backend/provider/UI changes using existing modules.
4. Configure Right Codes only through an environment secret; run provider readiness and a bounded disposable image replay.
5. Rerun only `WORK-03`, `OFFER-07`, `BRAND-04/05`, `KNOW-03/04`, `KOL-02`, `STUDIO-01~05`, then run full regression.

## 2026-07-31 contract clarification

- Keep the current state-aware Strategy Simulation action names: “开始仿真 / 仿真进行中 / 重新评审”. The legacy fixed “刷新评审” assertion is test and documentation drift, not a missing product button.
- Align the approved SIM-02 fixture with the explicit asynchronous review contract: its seed review is terminal/retryable, never an orphan `pending` row without a TaskRun. The browser must click “重新评审” through the public API and may count success only after the newly created runtime review is read back; the seed state itself is not Oransim success evidence.
- Treat “创建并写入知识库” as one atomic business command. Reuse `OfferService`, `KnowledgeService`, the shared `contentApi`, and the current task enqueue primitive behind one server transaction; do not retain the current browser-orchestrated two-commit path as the success contract.
- Keep KOL list ownership in the existing SWR keys. Successful profile/relation writes await the existing mutate calls instead of adding optimistic shadow state or another cache.
- Preserve the canonical compat outcome “已审核待发送”. Tests should assert this business state and persisted job facts, not require an unrelated full toast sentence.
- Do not modify the Dashboard shell for the one unreproduced `/content` timeout. First capture the failing request/status and reproduce independently from slow AI and serial-suite load.
6. On final reopen, retain the existing implementation and add only current disposable/browser/Provider evidence for `BRAND-05`, `KNOW-04`, and `STUDIO-02/05`.
7. On the KOL reopen, add regression tests first, implement only the server filter/conflict mapping and Modal lock, then replay `KOL-03/04` with fresh disposable profiles and exact cleanup.
8. On the 2026-07-30 reopen, first add source-specific simulation and deletion RED tests, then reuse the existing review API/TaskRun worker and CreationService cleanup; finish with exact API/PostgreSQL/UI reread and no manual DB compensation.

## External Preconditions

- Right Codes endpoint and model configuration are available in the current Content runtime; secret values are injected out-of-band.
- Any fixture is `acceptance-` named, created through an existing API/service or approved factory, and deleted by exact ID.
- Real Xiaohongshu/Official Account accounts are read-only evidence sources in this change.
