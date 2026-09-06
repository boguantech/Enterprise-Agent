## 1. Documentation And Contract

- [x] 1.1 Update handover, API contract notes, browser playbook, and the issue matrix with the `acceptance-` fixture, manual-loop, and real-account-read-only rules.
- [x] 1.2 Add traceability for `ISSUE-23/24/25/26` and `PUBLISH-02`, `PUBLISH-05~07`, `REPORT-02`, `SIM-02`, `ASSIST-01~04`.

## 2. Fixture Factory And Cleanup

- [x] 2.1 Define the minimum legal Content-only fixture shape for Creation, Offer relationship, PublishingJob, manual confirmation, metrics, Review, Assistant Thread, and Memory candidate.
- [x] 2.2 Implement an acceptance/test-only factory through existing services where possible; reject external remote IDs, platform-completed claims, Provider-completed claims, and raw artifact fabrication.
- [x] 2.3 Implement exact-ID cleanup with retries and residual-ID reporting; prove no unrelated baseline row or file changed.
- [x] 2.4 Add backend tests for create/read-back/mutate/read-back/refresh/cleanup and partial-cleanup failure handling.

## 3. Publish And Manual Metrics

- [x] 3.1 Add publish-center tests for no-account/no-valid-draft blocking, safe state projection, hidden direct actions, and no old automatic poll/candidate/metrics triggers.
- [x] 3.2 Add tests for `user_confirmed_sent` actor/time/idempotency, preservation of the local draft fact, and rejection when no legal draft fact exists.
- [x] 3.3 Add tests for manual catalog metrics, monotonic snapshot time, zero/unknown cost display, and ROI exclusion; reuse the existing PATCH/API/types/components.

## 4. Reports, Simulation, And Assistant

- [x] 4.1 Replay Reports with a disposable Offer/job fixture and verify valid ROI, zero-cost non-ROI, empty state, and deletion/read-back behavior.
- [x] 4.2 Replay Strategy Simulation review refresh against only the disposable Creation/Offer; verify persisted verdict and cleanup.
- [x] 4.3 Replay Assistant thread/message SSE, reload, archive/delete, and memory candidate accept/reject with DOM, stream, persistence, and cleanup evidence.

## 5. Real Read-only Platform Evidence

- [x] 5.1 Inspect the existing Xiaohongshu and Official Account Profiles read-only; record list/detail/sent/statistics evidence or the exact external blocker.
- [x] 5.2 Prove no `create-draft`, direct/freepublish/broadcast, public-poll, candidate, reconciliation, or metrics-scrape command was issued by this change.

## 6. Verification

- [x] 6.1 Run backend tests, OpenAPI/DTO checks, frontend static/type tests, `openspec validate fix-content-publish-acceptance-fixture-gaps --strict`, and `git diff --check` before any browser replay.
- [x] 6.2 Rerun only `PUBLISH-02`, `PUBLISH-05~07`, `REPORT-02`, `SIM-02`, and `ASSIST-01~04` with real requests, read-back, refresh, and exact cleanup evidence.
- [x] 6.3 Run full Content regression and update the final audit; leave blocked external platform items explicitly blocked and do not archive with missing evidence.
- [x] 6.4 Reopen `ISSUE-31/ASSIST-02+SET-04`: make cancelled/finished SSE database cleanup cancellation-safe, then prove `SSE cancel/finish -> signin -> ordinary settings GET 200` on the source-mounted PostgreSQL stack and rerun the affected browser IDs.
