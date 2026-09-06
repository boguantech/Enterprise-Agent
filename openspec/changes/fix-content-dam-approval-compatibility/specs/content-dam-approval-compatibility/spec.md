## ADDED Requirements

### Requirement: DAM compatibility submission is explicit and channel-free
While the DAM implementation is unavailable, the system SHALL create an approved publishing job without calling DAM and without creating or selecting an internal review channel.

#### Scenario: Submit a review list without DAM
- **WHEN** an operator submits a complete review list during the compatibility period
- **THEN** the system creates each publishing job in one transaction with no review channel, `review_status=delivered`, `approval_status=confirmed`, and `dispatch_status=not_requested`

#### Scenario: Compatibility state is presented to the user
- **WHEN** a compatibility-approved job is returned to the Content workshop or publish center
- **THEN** the UI presents it as `已审核待发送` and does not claim DAM approval or external notification delivery

### Requirement: System self-review channels are forbidden
The system MUST NOT create, reactivate, select, or deliver through a publishing channel whose adapter type is `internal_self_review` or an equivalent hidden approval fallback.

#### Scenario: Workspace has no external review channel
- **WHEN** a workspace has no configured review or notification channel
- **THEN** review-list compatibility submission still creates the approved channel-free job and no publishing channel row is added

### Requirement: Future DAM integration does not silently fall back
When real DAM integration is enabled in a future change, the system SHALL map `pending_review`, `approved`, and `rejected` from real DAM review tasks and MUST NOT convert DAM failures into compatibility approval.

#### Scenario: DAM submission fails after integration is enabled
- **WHEN** the DAM review-task request times out, fails, or returns an invalid response
- **THEN** the publishing job remains pending or failed and is not confirmed or submitted to a platform executor

### Requirement: Compatibility jobs remain valid executor inputs
The existing publishing executor SHALL accept a channel-free compatibility job only when its approval status is confirmed and all platform account, runtime, draft attribution, remote id, and evidence gates pass.

#### Scenario: Verified Xiaohongshu account creates a draft
- **WHEN** a channel-free compatibility job is confirmed and a currently verified Xiaohongshu account passes the OpenCLI preflight
- **THEN** the existing executor may create a draft and SHALL still require the unique real platform draft id and platform evidence before recording success

### Requirement: Legacy self-review data is explicitly removable
The system SHALL provide a dry-run and explicit execution operation that deletes legacy `internal_self_review` channels and their associated review jobs and task records without deleting content, workspaces, or platform accounts.

#### Scenario: Cleanup preview
- **WHEN** an operator runs the cleanup without the execute flag
- **THEN** the system reports the exact channel, publishing job, and task counts and does not mutate data

#### Scenario: Cleanup execution
- **WHEN** an operator explicitly executes the cleanup after review
- **THEN** the matching channels and associated review jobs/tasks are deleted transactionally while creations and workspaces remain intact
