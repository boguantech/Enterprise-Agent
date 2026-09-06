# Verification Report: fix-content-workshop-studio-replay-gaps

## Summary

| Dimension | Status |
|---|---|
| Completeness | 25/25 tasks executed；6 requirements / 17 scenarios mapped |
| Correctness | KNOW-04 and STUDIO-05 pass；BRAND-05 and STUDIO-02 fail |
| Coherence | existing BrandKit/Knowledge/Creation/ImageProvider/ImageJob/Asset paths preserved |

## Completeness

- Final reopen created fresh disposable Offer/BrandKit/Knowledge/Creation/ImageJob facts through existing public APIs.
- BRAND-05 invalid/valid file branches, KNOW-04 JSON/SSE, STUDIO-02 Article cover and STUDIO-05 image/refine branches were all executed.
- Provider runtime was verified without recording secret or endpoint values: key/base present, model `gpt-image-2`, polling `30×2s`.
- Exact fixture cleanup was reread as 404 for every current Offer, BrandKit, Knowledge, Creation, ImageJob and Asset.

## Correctness

### BRAND-05 — failed

- Invalid file returned 400 and the persisted BrandKit voice remained unchanged.
- Valid TXT entered the real browser multipart endpoint, but three current replays each produced no HTTP response within 180 seconds.
- The same resolved `brandkit_extract` adapter succeeded in an isolated read-only call in 14.8 seconds and API health remained 200, so this is not classified as missing Provider.
- Latest exact Offer/BrandKit/Knowledge IDs were deleted and reread 404.
- User decision: propose a separate asynchronous brand-voice job/polling change; do not create it automatically in this run.

### KNOW-04 — passed

- Non-streaming QA returned 200 and referenced the exact disposable Knowledge fact.
- Browser SSE returned 200, displayed the exact reference, and refresh reread the Knowledge item.
- Knowledge and Offer were deleted by exact ID and reread 404.

### STUDIO-02 — failed

- Provider runtime was ready, but four authorized Article-cover submissions entered the real `/cover` request without producing an HTTP terminal response or a rereadable ImageJob/Asset.
- The final Creation and Offer were deleted through public APIs and reread 404.
- No fifth submission is permitted without a new user-approved solution.

### STUDIO-05 — passed

- Real brief submission returned 201; persisted ImageJob was `completed`, Asset GET returned 200 and ordinary DTO params did not expose Provider task or credentials.
- Browser history and current preview were visible.
- Refine returned a real bounded 504 failure branch.
- Main ImageJob, generated Asset and Offer were deleted through public APIs and reread 404.

## Coherence

- No placeholder completed job, fake Asset, inline mock, localStorage token or simulated-success fallback was used.
- Existing `ImageProvider`, `ImageGenerationJob`, `Asset`, `Creation`, BrandKit and Knowledge APIs remain the only implementation paths.
- No real platform account write, draft, send, polling, attribution or metrics scraping occurred.

## Gates

- Target frontend static: 25/25.
- TypeScript: passed.
- Target ESLint: 0 errors.
- Explicit SQLite timeout unit tests: 2/2 passed during diagnosis; this is not recorded as default/PostgreSQL coverage.
- `openspec validate fix-content-workshop-studio-replay-gaps --strict`: passed.
- `git diff --check`: passed.

## Findings

- CRITICAL: 2 — BRAND-05 and STUDIO-02 current implementation failures.
- WARNING: 1 — STUDIO-05 refine timed out, but the required true failure branch and cleanup were preserved.
- SUGGESTION: create the user-approved asynchronous brand-voice proposal; separately decide a bounded Article-cover execution model before any additional Provider submission.

## Assessment

This change does not meet archive conditions. No archive or commit was performed.

## 2026-07-19 Async Brand Voice And KNOW-04 Citation Continuation

### Completeness

- Tasks: 28/28 after the final citation-regression reopen.
- Existing requirements/scenarios remain mapped; the KNOW-04 exact-reference scenario now has a deterministic unit regression and a current JSON/SSE browser replay.
- `add-async-brand-voice-suggestion-job` owns ISSUE-34; this workshop change only records its current BRAND-05 outcome.

### Correctness

- BRAND-05 now passes through one persistent async job: invalid file failed without mutation; valid file returned 202, completed on the exact job, was explicitly saved/read back, refreshed, and cleaned. Exact related TaskRun count is 0.
- ISSUE-36/KNOW-04 root cause was a Provider citation echo that differed from the server-owned body only by terminal punctuation. Unique canonicalization now accepts only whitespace/quote/terminal-punctuation differences; near matches remain unbound.
- KNOW-04 current non-streaming response returned the exact fixture reference; browser SSE and refresh reread passed; Knowledge and Offer cleanup rereads were 404.
- STUDIO-02/ISSUE-35 remains failed and no additional Provider submission was made.

### Coherence

- Brand voice continues through BrandKit/TaskRun and Knowledge QA continues through the existing ContextService/adapter response; no fuzzy citation inference, second request layer, placeholder job or platform write was introduced.

### Findings / archive

- CRITICAL: 1 — ISSUE-35/STUDIO-02 remains a current implementation failure.
- WARNING: 1 — STUDIO-05 refine retains its truthful bounded 504 branch.
- SUGGESTION: complete the already-scoped Article-cover asynchronous worker change after explicit submission authorization.
- Assessment: this change still does not meet archive conditions. No archive or commit was performed.

## 2026-07-19 Article Cover Async Final Continuation

### Completeness

- Workshop tasks remain 28/28；`fix-article-cover-async-image-job-execution` now owns and completes ISSUE-35 with 10/10 tasks.
- STUDIO-02 has current real Provider failure and success branches, exact job/Asset persistence, browser refresh reread and exact cleanup evidence.

### Correctness

- Authorized submission 1/2 reached a truthful `RIGHT_CODES_TIMEOUT` failed/retryable ImageJob with no Asset and visible business failure state.
- Authorized submission 2/2 reached the same-job `completed` state, persisted an Asset, displayed the cover after browser refresh, and cleaned Offer/Creation/ImageJob/Asset/TaskRun to zero.
- No third submission, placeholder completion, platform write or direct database cleanup occurred.

### Coherence / Findings

- The asynchronous owning change preserves the workshop design's ImageProvider/ImageJob/Asset boundary and removes the last scoped CRITICAL without reopening the old synchronous chain.
- CRITICAL: 0.
- WARNING: 1 — STUDIO-05 refine retains its truthful bounded 504 failure branch; the main STUDIO-05 generation and cleanup remain passed.
- SUGGESTION: archive only after acceptance-change review; no archive or commit in this run.
- Assessment: scoped workshop change now meets archive conditions.

## 2026-07-20 ASSET-AI-01 / AI-SCENE-01 / ASSIST-05 Continuation

### Completeness

- Tasks: 31/31；7 requirements / 21 scenarios remain mapped.
- Task 9.2 is complete: exact Asset parse-task cleanup has a two-test service regression and a current PostgreSQL/API/browser replay.
- The parent acceptance change has current independent evidence for all three new stable IDs; no configuration-presence or historical response was substituted.

### Correctness

- ASSET-AI-01: a fresh generated PNG reached `done`, confidence `0.93`, non-empty structured tags and a completed `asset.parse` TaskRun. Browser refresh reread the image and tags. A real invalid-model reparse reached `failed`, cleared stale tags/confidence, and did not synthesize success.
- ISSUE-37: public Asset DELETE removes only the exact `asset.parse` TaskRun before the Asset. Current exact cleanup rereads Asset API 404, Asset row 0, TaskRun row 0 and missing file; the disposable Offer also rereads 404/0.
- AI-SCENE-01: browser scene writes and API reread succeeded for assistant/asset_tagging, the actual Assistant runtime call matched the selected scene/provider/model, and both original scene selections were restored.
- ASSIST-05: three tools emitted start/end events, three tool messages were persisted, the final answer was grounded in the disposable Knowledge fact and survived refresh. Invalid-model failure emitted an error without answer_done or a fake Assistant message. Both threads/messages and their Knowledge/Offer were deleted and reread missing.

### Coherence

- The change continues to use the existing AssetService/TaskRun, Settings scene API, Assistant SSE/tool persistence and public DELETE APIs. No direct database cleanup, second request layer, placeholder job, platform write, localStorage mock token or simulated-success fallback was introduced.
- Eleven unrelated historical orphan Asset TaskRuns remain visible in a whole-database read-only audit; they do not match this run's exact Asset ID and were not modified under the historical-data boundary.

### Findings / archive

- CRITICAL: 0 scoped.
- WARNING: 1 — historical orphan Asset TaskRuns exist outside this disposable run; they require a separately authorized cleanup/migration decision and do not invalidate exact current cleanup.
- SUGGESTION: retain the exact polymorphic TaskRun deletion regression and the invalid-model stale-tag regression.
- Assessment: task 9.3 gates/document synchronization are complete and this change meets scoped archive conditions; this run does not archive or commit.

## 2026-07-31 task 11.5 failure/retry supersession

### Completeness / correctness

- Fresh Chromium 148、真实 cookie、公开 API 与 acceptance-disposable Creation `2418a8cf-2a7d-4086-8e7d-20e8a2b6d276` 完成了此前缺失的失败/重试浏览器子路径。
- UI 点击“开始仿真”后，review `7fd6b0dd-1a9a-4598-bf68-9c6e2aa5cd13` 与 TaskRun `fc405491-c5e3-4e03-9b7b-9f63e69c3778` 唯一绑定，2/2 次后均为 failed，UI 显示“仿真失败”。
- Creation 平台改为受支持的 `xhs` 后，UI 点击“重新评审”生成 review `7b741f81-7e37-4191-aefb-f891e711a4c0`；活动期重复 `refresh=true` POST 返回同一 review ID，没有第三条 review/TaskRun。对应 TaskRun `57f289e6-e2b0-4a00-8547-98a153e1dc86` 1/2 次完成，刷新后 latest review 仍为同一 completed ID。
- 历史计数为两次显式尝试对应 `2 reviews / 2 TaskRuns`，不是把首轮失败误删或误判为重复；每次尝试保持一对一绑定。
- 公开 DELETE Creation 返回 204，随后 exact GET 404；PostgreSQL 中 Creation/review/TaskRun 为 `0/0/0`，策略页 UI 显示“当前范围暂无创作内容”。未直接写库或手工补偿。

证据：`output/playwright/issue11_5-simulation-retry.json`、`issue11_5-failed.png`、`issue11_5-retry-completed.png`、`issue11_5-cleanup.png`。task 11.5 现已完成；未创建新 change、未归档、未提交。

## 2026-07-31 ISSUE-65 Asset File Availability Continuation

### Completeness / correctness

- Root cause is confirmed across persistence and storage: historical generated Assets retained `done/ready` metadata after their ImageJobs had been deleted, while the old ImageJob delete path removed the shared `/uploads/` bytes. The two historical rows and missing paths were only read, never rewritten, deleted or replaced.
- Asset DTOs now derive `availability` and `preview_availability` from the actual source object. The thumbnail endpoint falls back to a readable original when only the thumbnail is missing. Missing originals remain `unavailable`; double-missing Assets render no image request.
- Generated Asset bytes are now Asset-owned. Deleting an ImageJob preserves a storage object referenced by an Asset; a job with no Asset can still clean up its own output.
- The existing `assetsApi`, Image Studio reference cards and Offer Asset UI are reused. “历史文件不可用” is stable across refresh, the client no longer issues thumbnail→file retries, and only file-dependent actions are disabled; metadata deletion remains available.

### Verification / cleanup

- Backend targeted: `33 passed, 1 skipped`, including 6/6 normal/thumbnail-only/original-only/double-missing and ownership regressions.
- Frontend target: Image Studio static 6/6, TypeScript pass, targeted ESLint 0 errors. The unrelated full static baseline remains `158 passed / 4 failed`; those four failures belong to existing creation/admin/publish/report assertions and were not changed for ISSUE-65.
- Fresh real-cookie Playwright: Chromium/Firefox/WebKit `3/3`. Evidence is `output/playwright/issue65-{chromium,firefox,webkit}-fresh.{json,png}`; exact latest fixture IDs are `6753da90-ca7d-4ca8-adfb-7b5f23ae23c3`, `4b0fdf27-b678-4074-b370-64c87ea28632`, and `4ac9c1bd-d4d5-4faf-b8db-8fd14d0f0d99`.
- All latest fixtures returned public DELETE 204 and GET 404 and disappeared after UI refresh. Both runs' six Asset rows and exact Asset TaskRuns are 0; no matching volume file remains. No direct database write or hidden endpoint was used.
- OpenAPI live/doc: `226 paths / 298 schemas`, canonical equal. CAP-GATE-04 remains externally blocked; compat reports review=true/media=false/finished=false while Assets and Offers stay 200.

### Findings

- CRITICAL: 0 scoped.
- WARNING: 0 scoped; ISSUE-65 is closed with regression coverage.
- BLOCKED: CAP-GATE-04 remains the existing real DAM joint blocker and is not counted as Content code success.
