## 1. Documentation And Contract

- [x] 1.1 Update handover, API contract notes, Studio docs, and browser playbook with the layered preview, single Topic fact, Right Codes async Provider, empty/error, and temporary-upload rules.
- [x] 1.2 Add traceability for `ISSUE-09/10/12/13/14/15/16/17/18/19/20/21/22/27/28` and matrix IDs `WORK-03`, `OFFER-07`, `BRAND-01~04`, `KNOW-03`, `KOL-02`, `STUDIO-01~05`.

## 2. Existing Workshop/API Gaps

- [x] 2.1 Add failing backend/API contract tests for Strategy Unit recommendation paths, Creation-job cleanup semantics, Knowledge list/delete consistency, BrandKit upload fields, and KOL 0–1 validation.
- [x] 2.2 Fix the declared runtime paths and service cleanup behavior using existing repositories and API helpers; do not add duplicate aggregators or direct SQL acceptance shortcuts.
- [x] 2.3 Add localized mappings for extract-text/parser failures and unsupported Oransim platforms while preserving real Creation/TaskRun failure state.

## 3. Layered Context And Presentation

- [x] 3.1 Add a safe context-preview response for Offer/Strategy/Knowledge/Asset plus BrandKit/Memory resolved/available/injected summaries; never expose raw voice, memory text, or prompt text.
- [x] 3.2 Add backend tests proving Topic/Script/Image use the existing BrandKit and Memory surface injection and that absent layers are not filled from stale state.
- [x] 3.3 Update Topic result/history merge to one `topic_plan_id`, add duplicate-title/ID regression coverage, and keep one canonical full presentation.
- [x] 3.4 Add cover-suggestion empty state, retry state, mode-switch cleanup, and stale-reference removal static/UI tests.

## 4. Right Codes ImageProvider

- [x] 4.1 Extend the existing ImageProvider factory/configuration for Right Codes OpenAI-compatible async generation with `async=true`, default `gpt-image-2`, and a model override.
- [x] 4.2 Reuse the ImageJob/Asset persistence path for text-to-image, reference-image, and refine; normalize URL/base64 results and redact provider task/credential details from ordinary DTOs.
- [x] 4.3 Implement bounded polling and stable timeout/failure mapping; verify no placeholder completed job is emitted.
- [x] 4.4 Add provider unit tests with injected stub responses for submitted/running/completed/failed/timeout/invalid-result branches.

## 5. Temporary Uploads And Acceptance

- [x] 5.1 Add exact upload-ID deletion or TTL cleanup for `supplemental`/`qr` temporary references across cancel, failure, mode switch, and refresh; protect permanent Assets.
- [x] 5.2 Configure a real Right Codes Provider in the acceptance runtime using an out-of-band secret and record readiness without recording the secret.
- [x] 5.3 Create only permitted `acceptance-` Content fixtures for non-platform image/UI and cleanup checks; do not fabricate platform or Provider facts.
- [x] 5.4 Rerun only the affected matrix IDs with real requests, persistence/read-back, failure/empty/cancel paths, cleanup, and browser evidence.

## 6. Verification

- [x] 6.1 Run backend tests, frontend static/type tests, OpenAPI comparison, `openspec validate fix-content-workshop-studio-replay-gaps --strict`, and `git diff --check`.
- [x] 6.2 Restart the current Content stack and verify Provider readiness, bounded polling, and browser interactions after targeted tests pass.
- [x] 6.3 Run full Content regression and update the matrix without using real platform account writes or historical data rewrites.

## 7. Final Regression Reopen

- [x] 7.1 Create fresh Offer/BrandKit fixtures and replay `BRAND-05` invalid/valid file suggestion, persisted save/read-back, browser refresh, and exact cleanup.
- [x] 7.2 Create fresh Offer/Knowledge fixtures and replay `KNOW-04` non-streaming plus SSE QA, references/failure truth, browser refresh, and exact cleanup.
- [x] 7.3 Replay `STUDIO-02` and `STUDIO-05` against the currently injected real Provider with at most four submissions per item and 30×2-second bounded polling.
- [x] 7.4 Confirm ImageJob/Asset/Offer/BrandKit/Knowledge cleanup by exact ID and absence reread; use the existing public DELETE APIs for exceptional cleanup.
- [x] 7.5 Update current evidence and verify report, then rerun targeted tests, typecheck/lint, strict OpenSpec validation, and `git diff --check`.

## 8. KNOW-04 Citation Regression Reopen

- [x] 8.1 Add a failing unit test for an exact disposable knowledge body returned without terminal punctuation, then implement deterministic unique canonicalization without fuzzy matching.
- [x] 8.2 Rerun only `KNOW-04` non-streaming and browser SSE against a fresh `acceptance-` fixture; verify exact canonical reference, refresh reread, cleanup, and deletion-after-404.
- [x] 8.3 Update ISSUE/evidence/playbook/final verify documents and rerun the affected backend/static/OpenSpec/diff gates.

## 9. ASSET-AI-01 Parse Task Cleanup Regression Reopen

- [x] 9.1 Add a failing service regression proving public Asset deletion removes only the exact Asset's `asset.parse` TaskRun.
- [x] 9.2 Implement the minimal service cleanup, rerun the regression, and replay `ASSET-AI-01` with a fresh image through request, PostgreSQL/API/browser reread, real failure branch, and exact cleanup.
- [x] 9.3 Update ISSUE/evidence/playbook/final verify artifacts and rerun the affected OpenSpec/type/lint/diff gates together with `AI-SCENE-01` and `ASSIST-05`.

## 10. KOL Pagination And Submit Reentry Reopen

- [x] 10.1 Add backend and frontend regressions for server-side inactive filtering, correct filtered total, immediate Modal submit locking, and stable duplicate 409 responses.
- [x] 10.2 Implement the minimal KOL API/helper/page changes without a new request layer, table, ORM migration, or mock success path.
- [x] 10.3 Regenerate the documented OpenAPI snapshot and run targeted backend/static/type/OpenSpec/diff gates without claiming SQLite as PostgreSQL integration.
- [x] 10.4 Replay `KOL-03/04` with fresh `acceptance-` fixtures through the current PostgreSQL/API/real-cookie browser stack, then delete every exact ID and prove API/DB absence.
- [x] 10.5 Update the main acceptance matrix, issue/evidence index, playbook, handover, and current verify report while preserving unrelated pass/fail/block decisions.

## 11. Creation Simulation Intent And Cleanup Reopen

- [x] 11.1 Add RED API/service/frontend regressions proving `manual/content_studio` save returns `not_started` with no review/TaskRun, while `script_writer` retains exactly one automatic prediction TaskRun.
- [x] 11.2 Refactor the existing Strategy Simulation review POST to create a pending review and reuse `predict.oransim`; update the existing worker to advance that review through running/completed/failed and keep retries idempotent.
- [x] 11.3 Reuse the current Strategy Simulation page/helper to show “开始仿真/重新评审”, `not_started/pending/running/completed/failed`, refresh and retry without a new page, API client or polling subsystem.

## 12. 2026-07-31 contract-aligned closure

- [x] 12.1 Replace the OFFER-02 browser-orchestrated Offer then Knowledge commits with one server-side transactional command that reuses `OfferService`, `KnowledgeService`, and the existing task enqueue path; return exact Offer/Knowledge IDs and prove rollback/idempotent retry.
- [x] 12.2 Restore WORK-03 compat copy to the canonical “已审核待发送” state while retaining the existing real-mode state machine and operation-scoped capability gate.
- [x] 12.3 Await the existing KOL profile/relation SWR mutate calls before closing successful forms; do not add a second cache or optimistic shadow list.
- [x] 12.4 Update Strategy Simulation static/browser tests and old operator instructions to assert “开始仿真 / 仿真进行中 / 重新评审”; record REPORT-02 separately from SIM-02.
- [x] 12.5 Add backend atomic rollback/safe-retry coverage, frontend/static assertions, and fresh real-cookie browser replay for OFFER-02, WORK-03, KOL-01/02, SIM-02, and SHELL-04 diagnostics with exact cleanup.
- [x] 11.4 Extend `CreationService.delete` to remove exact StrategySimulationReview rows and only `entity_type=creation` TaskRuns in the same transaction; add a historical orphan scan and database constraint/cascade only if it preserves existing data safely.
- [x] 11.5 Replay `WORK-05/06` with fresh API/PostgreSQL/real-cookie browser evidence: source trigger、重复防护、失败终态、显式重试、活动期重复 POST 复用同一 review、刷新终态、DELETE 204、child DB=0、UI absence 和 exact GET 404 全部通过；没有手工 DB cleanup。
- [x] 11.6 Update the existing issue/evidence/playbook/verify artifacts and run targeted backend/frontend tests, OpenAPI parity, typecheck/build, strict OpenSpec validation and diff check; do not implement the deferred all-eligible auto mode.

## 13. ISSUE-65 Asset Availability Reopen

- [x] 13.1 Read the current contracts and reproduce both historical Asset IDs with real cookie, public detail/file/thumbnail requests, read-only PostgreSQL metadata and exact storage-path checks; do not modify historical rows or files.
- [x] 13.2 Add the read-time `availability` / `preview_availability` projection and thumbnail fallback through the existing Asset API without an ORM migration, backfill, fake file or hidden endpoint.
- [x] 13.3 Make generated Asset bytes Asset-owned after persistence so deleting only an ImageJob cannot create a new missing-file Asset; preserve job-owned cleanup when no generated Asset exists.
- [x] 13.4 Update the existing Image Studio and Asset UI to show “历史文件不可用”, avoid thumbnail/file retry chains and disable only file-dependent actions.
- [x] 13.5 Add normal, thumbnail-only missing, original-only missing, double-missing and refresh regressions, then verify a public-API disposable fixture cleanup with DELETE 204, GET 404, DB=0 and UI absence.
- [x] 13.6 Complete fresh Chromium/Firefox/WebKit replay, update only the existing acceptance matrix, ISSUE-65/evidence index/playbook/verify report, retain CAP-GATE-04 as external blocked, and run backend/frontend/OpenAPI/OpenSpec/diff gates.
