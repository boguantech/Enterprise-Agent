## ADDED Requirements

### Requirement: User-confirmed sending is an audited user assertion
The system MUST allow an authenticated user to mark a draft-backed publishing job as `user_confirmed_sent` and MUST record the actor and confirmation time without requiring a remote ID or claiming platform verification.

#### Scenario: User confirms a platform send
- **WHEN** a user confirms that they sent a Xiaohongshu or WeChat Official Account draft
- **THEN** the system records `user_confirmed_sent`, actor, and confirmation time and displays `用户已发送（未由平台核验）`

#### Scenario: Confirmation has no remote ID
- **WHEN** the draft is `local_draft_saved` or otherwise has no public platform ID
- **THEN** user confirmation succeeds without synthesizing `remote_id`, public URL, or `completed`

#### Scenario: Failed or ambiguous draft attempt
- **WHEN** a publishing job has only `failed`, `manual_required`, or ambiguous execution evidence and no `local_draft_saved`/`draft_saved` fact
- **THEN** the system rejects user send confirmation and preserves the attempt history unchanged

#### Scenario: Confirmation is retried
- **WHEN** the same or another authorized caller repeats confirmation after `user_confirmed_sent` exists
- **THEN** the system returns the first confirmation result without changing its actor or time

#### Scenario: Historical platform completion is read
- **WHEN** a historical job already has platform-confirmed `completed`
- **THEN** the system preserves that platform fact and does not add or require a user-confirmation overlay

### Requirement: User confirmation preserves the underlying draft fact
The system MUST preserve the prior draft status, confirmation scope, TaskRun, evidence availability, and safe error history after recording `user_confirmed_sent`.

#### Scenario: Local draft becomes user-confirmed sent
- **WHEN** a `local_draft_saved` job receives user confirmation
- **THEN** the same-Profile local evidence remains auditable and is not relabeled as platform-confirmed `draft_saved`

### Requirement: Automatic recovery routes are outside the product contract
Ordinary public polling, candidate confirmation, reconciliation, and metrics-sync requests MUST return `410 PLATFORM_AUTOMATION_DISABLED`, MUST NOT create TaskRuns, and MUST leave completed historical records readable.

#### Scenario: Queued legacy automation has not executed
- **WHEN** an old public-observation or metrics TaskRun is still queued after rollout
- **THEN** the worker does not execute it and records the stable disabled-product reason without rewriting completed history

## MODIFIED Requirements

### Requirement: Draft creation is once per publishing job
The system MUST count preflight failure, execution failure, timeout, and ambiguity as the publishing job's single draft-write attempt; after any attempt, product callers may only read history, open an available existing draft, record a user send confirmation, or save a manual metric snapshot.

#### Scenario: Any outcome after the first attempt
- **WHEN** a draft-write TaskRun has been created for the publishing job, regardless of its outcome
- **THEN** the system MUST NOT invoke another draft creation command and MUST NOT start public polling, candidate attribution, reconciliation, or platform metrics scraping

### Requirement: Draft confirmation is no-direct-publish
WeChat Official Account and Xiaohongshu UI/API MUST NOT provide direct publish, freepublish, broadcast, or any system-controlled final-send action; the supported post-draft action is an audited user confirmation only.

#### Scenario: User sends a draft
- **WHEN** a draft needs to become public
- **THEN** only the user acts on the platform and later records `user_confirmed_sent`; the system does not verify or perform the send

### Requirement: Confirmation evidence is sanitized and replayable
The system MUST preserve sanitized draft responses, time window, TaskRun, evidence presence, and the user-confirmation actor/time audit while hiding cookie, token, local key, full remote ID, and artifact references from ordinary DTOs.

#### Scenario: Ordinary DTO reads a user-confirmed job
- **WHEN** an ordinary user reads a `user_confirmed_sent` publishing job
- **THEN** the response includes safe draft and user-confirmation status/timestamps but excludes remote ID, artifact refs, local draft key, cookie, and token

## REMOVED Requirements

### Requirement: Public observation preserves draft facts
**Reason**: Browser-backed recognition of later public sends is blocked for production capacity and is no longer part of the supported product contract.
**Migration**: Preserve all historical observation state and draft facts read-only; new jobs use `user_confirmed_sent` and never schedule public observation.

### Requirement: Public note attribution is exact or explicitly confirmed
**Reason**: The product no longer discovers or binds public candidates after a human send.
**Migration**: Keep historical candidate evidence and confirmation audits readable; remove candidate actions from ordinary API/UI and require no public URL for new user confirmations.
