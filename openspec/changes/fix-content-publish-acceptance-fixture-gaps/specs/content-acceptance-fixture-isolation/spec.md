## ADDED Requirements

### Requirement: Disposable fixtures are legal internal facts
Acceptance fixtures MUST be named with `acceptance-`, created through existing API/service or an explicitly audited factory, carry exact cleanup IDs, and MUST NOT fabricate an external platform ID, platform send, Provider completion, or real user history.

#### Scenario: Fixture is created for a publish gate
- **WHEN** an acceptance run needs a draft-backed Content fact without a real platform write
- **THEN** it creates a legal Content-only Creation/PublishingJob through the approved path, records the actor/run ID, and leaves platform account, remote ID, executor TaskRun, and external evidence absent unless the contract explicitly requires them

#### Scenario: Fixture is replayed and deleted
- **WHEN** the run reads, refreshes, mutates, and finally deletes the fixture
- **THEN** each state is read back by exact ID, unrelated baseline data is unchanged, and cleanup proves every created row/file is gone

### Requirement: Publish acceptance respects the current manual loop
The publish center MUST distinguish no-account/no-draft blockers, local draft facts, `user_confirmed_sent`, historical platform `completed`, and manual metric snapshots; it MUST not expose direct send or dormant automatic public-observation actions.

#### Scenario: No real platform account is available
- **WHEN** a user opens draft configuration without a verified platform account or valid draft-backed job
- **THEN** the action is disabled with a stable reason and the UI does not synthesize `draft_saved`, `remote_id`, platform send, or success

#### Scenario: Disposable local draft is user-confirmed
- **WHEN** an authorized fixture has a legal `local_draft_saved` fact and the user confirms the platform send for acceptance purposes
- **THEN** the existing API records `user_confirmed_sent` with actor/time, keeps the underlying draft fact, requires no remote ID, and repeats idempotently

#### Scenario: Manual cumulative metrics are entered
- **WHEN** a `user_confirmed_sent` or historical `completed` job receives a catalog-valid manual snapshot
- **THEN** the existing metrics PATCH stores the snapshot and audit metadata; zero/unknown cost remains reportable but is excluded from ROI learning

### Requirement: Reports and simulations use isolated prerequisite data
Reports and strategy simulations MUST use a fixture with a real Offer relationship and valid internal ROI/review prerequisites, or display an explicit empty/blocking state; they MUST not refresh or save against unrelated real content.

#### Scenario: Report has no eligible ROI sample
- **WHEN** a report row has no Offer or lacks positive cost plus revenue/conversions
- **THEN** the UI leaves ROI/learning state null or blocked and does not infer ROI from reach/interactions or save a fabricated learning sample

#### Scenario: Simulation review is refreshed for acceptance
- **WHEN** the acceptance fixture has a named Creation/Offer and the user refreshes a simulation review
- **THEN** the request targets only that fixture, the verdict is persisted/read back, and cleanup removes the review/creation without affecting the real Offer baseline

### Requirement: Assistant lifecycle evidence is independently cleanable
Assistant thread/message/SSE and memory-candidate acceptance MUST use a named disposable thread/memory fixture and prove persistence, refresh, archive/delete, and cleanup independently from read-only reachability.

#### Scenario: Thread and SSE message are replayed
- **WHEN** an authenticated user creates a disposable thread and sends a message through the existing SSE path
- **THEN** the stream and persisted message are both observed, refresh returns the same thread/message IDs, and no duplicate thread is created by reload

#### Scenario: SSE request is cancelled or finishes
- **WHEN** an Assistant SSE request finishes or the browser cancels the stream
- **THEN** its database session is rolled back or committed and closed without returning a failed connection to the pool, and a following signin and ordinary settings read still succeed

#### Scenario: Memory candidate is accepted or rejected
- **WHEN** a disposable assistant memory candidate is accepted or rejected
- **THEN** the status, actor/time audit, list projection, and cleanup are read back, and unrelated user memories remain unchanged

### Requirement: Real platform accounts are read-only in this change
Real Xiaohongshu and WeChat Official Account accounts MAY provide list/detail/sent/statistics evidence, but this change MUST NOT create a new draft, invoke direct/freepublish/broadcast, send on behalf of the user, or restore public polling/candidate/metrics automation.

#### Scenario: Existing account is inspected
- **WHEN** the acceptance operator opens the existing persistent Profile and reads draft/sent/statistics data
- **THEN** the run records read-only evidence and preserves the existing publishing job/task/artifact history without a write command

## Traceability

`ISSUE-23→PUBLISH-02`, `ISSUE-24→PUBLISH-05/06/07`, `ISSUE-25→REPORT-02/SIM-02`, `ISSUE-26→ASSIST-01~04`; manual-loop boundary follows the 2026-07-17 superseding decision and the latest Content handover.
