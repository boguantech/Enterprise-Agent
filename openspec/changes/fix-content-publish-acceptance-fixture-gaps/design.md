## Context

The acceptance matrix deliberately forbids mutating real historical publishing jobs, real Offers, real BrandKits, or real platform accounts merely to obtain evidence. At the same time, read-only reachability cannot prove write/read-back/cleanup behavior. This change provides a narrow internal fixture boundary and keeps all external platform facts read-only.

## Goals / Non-Goals

**Goals:**

- Provide exact-ID disposable facts for publish, manual metrics, reports, simulation, and assistant lifecycle checks.
- Prove persistence, refresh, failure, idempotency, and cleanup without creating a second ledger.
- Keep current `user_confirmed_sent`/manual metrics semantics and no-direct-publish boundary visible.
- Preserve real platform account and historical job immutability.

**Non-Goals:**

- No new platform draft creation, platform send, public candidate binding, public polling, or metrics scraping.
- No mock/fake external platform response presented as platform truth.
- No production fixture endpoint, test-only bypass in ordinary user capabilities, or direct SQL status rewrite.
- No change to ROI formulas, Content API prefix, or existing evidence storage.

## Decisions

### 1. Fixture factory is a controlled test/acceptance seam

Normal API/service creation is preferred. If a valid prerequisite is not expressible through the public API, an explicit factory may create only the minimal rows, with `acceptance-` naming, actor/run metadata, exact IDs, and a paired cleanup operation. It must not set external `remote_id`, platform-confirmed `completed`, Provider `completed`, or evidence refs that did not come from a real source.

### 2. Content-only draft facts are distinct from external facts

For current manual-loop tests, a Content-only disposable job may represent a legal local draft/send-confirmation path described by the archived contract. It must not be used to claim a platform draft, remote identity, or actual platform send. The ordinary DTO exposes only safe state and the fixture is deleted after evidence.

### 3. Metrics use existing contract

Manual snapshots continue through `PATCH /api/v1/publishing-jobs/{id}/metrics`, existing catalog normalization, nested `content_performance`, Asset evidence if authorized, and existing ROI eligibility. No metrics TaskRun or parallel metrics table is introduced.

### 4. Evidence is an ordered lifecycle

For each fixture: create → read back → perform action → read back → browser refresh → cleanup → read back absent. The playbook records request/status summaries, DOM/SSE evidence, persistence IDs, and cleanup; secrets and raw platform IDs remain excluded from ordinary evidence.

### 5. Real accounts are observers only

The existing persistent Xiaohongshu and Official Account profiles are read-only sources. A failure to connect or an ambiguous result stays external blocked; it is not replaced with a fixture or a fake success.

## Risks / Trade-offs

- A fixture can accidentally become a production backdoor; keep it behind acceptance/test configuration and reject `acceptance-` creation in normal product capabilities.
- Internal `user_confirmed_sent` evidence can be mistaken for platform verification; UI copy must retain “用户已发送（未由平台核验）”.
- Cleanup can be partial after a browser failure; make cleanup retryable and record residual IDs as a blocking result.
- The manual metrics snapshot is user input; preserve actor/time/source/evidence audit and never promote it to platform truth.

## Migration Plan

1. Update handover, matrix, playbook and change docs with fixture/read-only boundaries.
2. Add factory/cleanup contracts and backend tests.
3. Add minimal publish/report/simulation/assistant UI state assertions.
4. Run targeted internal fixture replay; inspect current real profiles read-only only.
5. Run full backend/frontend/contract/static regression and archive only when all evidence is complete.

## External Preconditions

- Current Content stack and real cookie login are available for browser evidence.
- Existing real Xiaohongshu/Official Account profiles are available for read-only inspection; no platform write authorization is required for this change.
- The test/acceptance runtime can create and delete the approved `acceptance-` fixture scope.
