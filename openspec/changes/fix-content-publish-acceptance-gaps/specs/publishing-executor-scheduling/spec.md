## ADDED Requirements

### Requirement: External executor submission can be scheduled
The publishing executor submit API SHALL accept an optional `scheduled_at` timestamp and use existing TaskRun scheduling to delay execution.

#### Scenario: Immediate executor submission remains compatible
- **WHEN** a client submits an executor job without `scheduled_at`
- **THEN** the API SHALL preserve the existing immediate execution behavior
- **AND** existing clients SHALL NOT need to send a new field

#### Scenario: Future scheduled executor submission
- **WHEN** a client submits an executor job with a future `scheduled_at`
- **THEN** the API SHALL create a `publish.external.execute` TaskRun with the same scheduled timestamp
- **AND** the external platform adapter command payload SHALL NOT need to change

#### Scenario: Past scheduled executor submission is rejected
- **WHEN** a client submits an executor job with a past `scheduled_at`
- **THEN** the API SHALL reject the request with a validation error
- **AND** it SHALL NOT create an execution TaskRun

### Requirement: Runtime stack exposes platform publishing endpoints
The current worktree Content stack SHALL expose the platform account and publishing executor endpoints required by the publish center before browser acceptance is considered complete.

#### Scenario: Runtime OpenAPI is checked
- **WHEN** the current worktree stack is rebuilt for acceptance
- **THEN** runtime `/openapi.json` SHALL include `/api/v1/platform-accounts`, `/api/v1/publishing-executors/capabilities`, `/api/v1/publishing-executors/jobs`, and `/api/v1/publish/jobs/{job_id}/dam-review`

#### Scenario: Browser uses real account configuration
- **WHEN** browser acceptance validates platform publishing
- **THEN** the platform account SHALL be configured through the settings page
- **AND** fake runner acceptance SHALL NOT substitute for real-account verification
