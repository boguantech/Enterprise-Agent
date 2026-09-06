## ADDED Requirements

### Requirement: Executor capabilities expose runtime readiness
The system SHALL expose external executor runtime readiness through the existing capabilities endpoint so the frontend can explain unavailable account actions.

#### Scenario: Capabilities include runner readiness
- **WHEN** the frontend calls `GET /api/v1/publishing-executors/capabilities`
- **THEN** the response includes executor enabled/fake/real flags plus OpenCLI, Wechatsync bridge, profile root, direct publish, and browser handoff readiness

#### Scenario: Runtime dependency is missing
- **WHEN** a runner dependency or browser handoff provider is not configured
- **THEN** the response reports that dependency as unavailable and the frontend uses a stable disabled state rather than a long-lived raw error banner

### Requirement: External publishing requires verified accounts
The system SHALL require an active verified platform account before creating an external publish TaskRun.

#### Scenario: Account is unverified
- **WHEN** a user submits an external publishing job with a platform account whose `last_verified_at` is empty
- **THEN** the backend rejects the request and the frontend disables the action with a Chinese account-verification reason

#### Scenario: Direct publishing is not allowed
- **WHEN** direct mode is requested while the global direct switch is off, the account lacks direct permission, or WeChat Official Account uses non-API-token auth
- **THEN** the backend rejects the request and the frontend displays the matching disabled reason before submission

#### Scenario: Verified draft submission
- **WHEN** a confirmed publishing job uses an active verified account, supported platform, configured runner, and allowed mode
- **THEN** the backend creates a real external execution TaskRun and the publish center shows the task without simulating success

### Requirement: Settings and publish center share the same account truth
The system SHALL maintain platform account configuration only in Settings and SHALL make the publish center a read-only consumer of those accounts.

#### Scenario: Account needs setup
- **WHEN** the publish center has publishable content but no usable verified account
- **THEN** it keeps the content visible, disables platform publish actions, and points the operator to Settings without offering inline credential editing

#### Scenario: Existing account becomes ready
- **WHEN** an account is verified in Settings
- **THEN** the publish center reads the updated account through `publishApi` and enables only the modes supported by capabilities, account permissions, and platform rules
