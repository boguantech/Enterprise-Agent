# OpenSpec Verify Report: `fix-content-publish-acceptance-fixture-gaps`

日期：2026-07-18。验证对象是当前 worktree 的实现、change artifacts、绑定问题矩阵和脱敏回放证据。

## Summary

| Dimension | Status |
|---|---|
| Completeness | 17/17 tasks complete; 5/5 delta requirements mapped to implementation and tests |
| Correctness | 5/5 requirements covered by backend/static/integration/browser evidence; external platform facts remain blocked by precondition |
| Coherence | Follows the design: existing services, Content-only audited factory, current manual loop, exact cleanup, real accounts read-only |

## Completeness

- All tasks in `tasks.md` are checked, including full Content regression and final audit update.
- The two opt-in integration tests were executed explicitly with an async PostgreSQL URL and acceptance flags: `2 passed`.
- Full backend regression with the same explicit acceptance flags completed with `240 passed`.
- OpenAPI/DTO, frontend static/type, strict validation, and diff checks completed before final evidence update.

## Correctness

### Disposable fixtures are legal internal facts

`apps/api/content/app/application/acceptance_fixture.py` creates the minimum Offer/Creation/PublishingJob/Review/Assistant/Memory graph through existing services plus audited internal rows. The factory enforces `acceptance-` run IDs, rejects external success fields, does not create PlatformAccount/TaskRun/remote IDs/provider completion, captures baseline IDs, retries cleanup, reports residual IDs, and checks unrelated baseline drift. Backend integration replay proved create, read-back, mutation, refresh, cleanup, and post-cleanup absence.

### Publish acceptance uses the manual loop

The fixture carries only `local_draft_saved`; existing `confirm_user_sent` records `user_confirmed_sent` with actor/time and idempotency while preserving the local draft fact. Existing metrics PATCH/catalog behavior covers manual snapshots, monotonic time, zero/unknown cost display, and ROI exclusion. The current publish page projects no-account/no-valid-draft blockers and does not restore direct send, public polling, candidate attribution, reconciliation, or automatic scraping.

### Reports and simulations are isolated

The fixture has a real Offer relationship. Backend replay covered valid ROI, zero-cost non-ROI, empty report state, review refresh persistence, refresh read-back, and exact cleanup. Browser Reports date/platform filtering completed `1/1`; fixture Reports and Simulation DOM evidence is indexed in the acceptance replay evidence without borrowing real content.

### Assistant lifecycle is independently cleanable

The existing Assistant service SSE path persisted the fixture message; reload returned the same thread/message IDs. Archive/delete removed the thread and messages, and Memory candidate accept/reject preserved actor/time audit and was read back after filtering. The browser fixture evidence is indexed under `output/playwright/acceptance-20260718-assistant-*.yml`.

### Real accounts are read-only

The recorded Profile checks were GET-only for existing Xiaohongshu and Official Account accounts. No login, verify, cleanup, create-draft, direct/freepublish/broadcast, send, public-poll, candidate attribution, reconciliation, or metrics-scrape action was issued. API container logs for the last 90 minutes contained no forbidden command marker.

## Coherence and known boundaries

- The implementation reuses `PublishingJob`, `Creation`, `TaskRun` cleanup inspection, metrics PATCH/catalog, SWR, Assistant SSE, and the existing evidence drawer; no second ledger, metrics payload, production fixture endpoint, mock channel, or hidden DAM approval path was introduced.
- The second-round live OpenAPI and checked-in contract both report `215 paths / 274 schemas`; `215/273` was the earlier replay snapshot.
- Full frontend lint remains blocked by nine pre-existing `no-explicit-any` errors in DAM pages. DAM backend/code is explicitly outside this change and was not modified to manufacture a green result.
- Two older browser scenarios were replayed and failed because their assumptions are superseded: one requires a legacy delivered-review job to appear in the manual-loop queue, and one requires SSE to auto-create a memory candidate. They are retained as stale regression evidence and are not relabeled as current `PUBLISH-05~07` or `ASSIST-04` fixture evidence.
- Real platform draft/sent/statistics verification remains externally blocked because existing accounts are not verified and the current Content API has no safe read-only sent/statistics Profile surface. This is an explicit acceptance boundary, not a fixture success claim.

## Final assessment

No implementation completeness, correctness, or design-coherence issue remains for the scoped Content-only fixture change. The change is verified for the bound internal matrix replay, but it must remain unarchived until the external platform read-only prerequisites are available and the audit can be completed without substituting fixture facts for platform facts.

## 2026-07-19 Final Regression Addendum

- Completeness：18/18 tasks；5/5 requirements 与 scenario coverage 保持完成。
- Correctness：PUBLISH-05/06/07、REPORT-02、SIM-02、ASSIST-01~04 的 Content-only disposable fixture 仍有当前持久化、刷新与清理证据；PUBLISH-02 继续缺真实 verified 账号与合法 sent/statistics 只读面，不以 fixture 替代。
- Coherence：manual confirmation/metrics loop、PublishingJob/Creation/Assistant/Memory 与 acceptance factory 边界不变；未恢复 create-draft、自动发送、平台轮询、归因或指标抓取。
- 当前门禁：默认同步 `postgresql`/psycopg2 在 pytest 收集阶段 `9 errors`，不计为通过；显式 SQLite `285 passed, 3 skipped`；Docker PostgreSQL+asyncpg `288 passed`；前端静态 `150/150`、TypeScript 通过、OpenAPI `218/276` 对象级一致、OpenSpec strict `19/19`、diff check 通过。
- CRITICAL：0 scoped implementation issue。WARNING：PUBLISH-02 外部前置仍 blocked；全局 DAM lint 历史错误单列。SUGGESTION：待真实账号只读前置解除后只补 PUBLISH-02，不创建真实草稿。
- Assessment：内部实现 verify 完成，但 change 尚不具备 archive 条件；本轮不 archive、不 commit。
