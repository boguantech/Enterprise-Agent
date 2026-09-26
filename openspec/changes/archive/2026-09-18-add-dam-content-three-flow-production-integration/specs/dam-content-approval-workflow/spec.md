## ADDED Requirements

### Requirement: Submission creates an immutable pending approval snapshot
Content SHALL reuse PublishingJob and its payload snapshot as the unique submission ledger, compute a canonical snapshot hash, set approval to pending, and enqueue DAM submission in the same transaction boundary.

#### Scenario: User confirms a review-list submission
- **WHEN** an authorized user confirms a script or article submission
- **THEN** Content creates a pending PublishingJob with immutable snapshot and hash plus one TaskRun or outbox command, without creating a second approval ledger

#### Scenario: Creation changes after submission
- **WHEN** the upstream Creation is edited after the PublishingJob was submitted
- **THEN** the pending and later approved workflow continues to display and execute the original snapshot

### Requirement: DAM persists the reviewed snapshot
DAM SHALL persist the sanitized JSON snapshot, snapshot version, hash, source PublishingJob ID, attachment references, Workspace, service identity, and Actor audit on the existing ReviewTask aggregate or its dedicated immutable extension.

#### Scenario: Reviewer opens a task
- **WHEN** a DAM reviewer opens a Content-origin ReviewTask
- **THEN** the UI displays the persisted submitted snapshot and does not fetch mutable Creation content as the approval fact

#### Scenario: Snapshot hash mismatch
- **WHEN** the received snapshot does not match its declared canonical hash
- **THEN** DAM rejects task creation and records no pending ReviewTask

### Requirement: Approval results reliably gate Content
DAM SHALL deliver approved or rejected results through the signed idempotent callback, and Content SHALL advance only the matching PublishingJob and snapshot hash.

#### Scenario: Approval callback
- **WHEN** DAM approves a pending ReviewTask and Content receives a valid callback for the same Workspace, task ID, submission ID, and snapshot hash
- **THEN** Content marks the PublishingJob approval confirmed exactly once and records reviewer audit metadata

#### Scenario: Rejection callback
- **WHEN** DAM rejects the ReviewTask
- **THEN** Content marks that PublishingJob rejected, exposes the safe reason, and keeps platform draft execution unavailable

#### Scenario: Duplicate or out-of-order callback
- **WHEN** Content receives a duplicate callback or an older transition after a terminal result
- **THEN** Content returns an idempotent result or rejects the stale transition without reversing terminal state

### Requirement: Failure never becomes approval
No DAM submission, signature, transport, timeout, callback, or unknown-state failure SHALL automatically confirm a PublishingJob or fall back to compatibility approval in real mode.

#### Scenario: DAM is unavailable
- **WHEN** Content cannot create a real ReviewTask
- **THEN** the job remains pending or records a retryable submission failure and cannot enter platform draft execution

#### Scenario: Callback authentication fails
- **WHEN** Content receives an unsigned, incorrectly signed, replayed, or cross-Workspace callback
- **THEN** Content rejects it and leaves the existing approval state unchanged

### Requirement: Script and non-script approval routing
Confirmed non-script jobs SHALL enter the existing Content publish center, while confirmed script jobs SHALL become eligible for DAM production and SHALL NOT directly enter platform draft execution.

#### Scenario: Article is approved
- **WHEN** an article PublishingJob becomes confirmed
- **THEN** the existing publish center allows its current draft-first configuration subject to existing platform gates

#### Scenario: Script is approved
- **WHEN** a script PublishingJob becomes confirmed
- **THEN** DAM can use that submission as a production source and Content does not offer direct script platform execution

