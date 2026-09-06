## ADDED Requirements

### Requirement: User-facing account setup is name-only
The system SHALL let ordinary users create a new platform account using only a platform-specific entry and a readable account name. The public DTO SHALL reject extra fields, derive workspace from authenticated context, and assign browser Profile, draft-only permissions, enabled state, and authentication mode internally.

#### Scenario: Create a new account
- **WHEN** the user enters a unique account name and submits the platform account form
- **THEN** the account is created with the platform's internal OpenCLI/browser mode and no credential or technical field is requested

#### Scenario: Client attempts to set an internal field
- **WHEN** a client includes workspace_id, auth_type, credentials, credential metadata, permissions, active state, remote account ID, or last_error
- **THEN** the API rejects the request and no internal field is changed

#### Scenario: Duplicate account name
- **WHEN** the user enters an account name already used on the same platform in the workspace
- **THEN** the frontend blocks submission and the backend returns a Chinese conflict error

### Requirement: Technical credentials are hidden
The frontend and public account responses SHALL not expose Cookie, Token, AppID, AppSecret, Profile path, remote ID, Wechatsync token, authentication type, permission JSON, credential keys, raw error code/stage/message, or debug references.

#### Scenario: Settings form is rendered
- **WHEN** an ordinary user opens platform account settings
- **THEN** the form contains only platform, account name, login, verification, and stable business status controls

### Requirement: Account lifecycle uses explicit business actions
The public PATCH contract SHALL only rename an account. Enable, disable, and delete SHALL use explicit actions. Delete SHALL first disable and revoke the account, terminate its browser lease, and remove its Profile asynchronously.

#### Scenario: Cleanup fails after delete request
- **WHEN** browser or Profile cleanup cannot complete
- **THEN** the account remains disabled and is reported as pending cleanup without becoming usable again

### Requirement: Platform identity is read-only after verification
The system SHALL preserve the user-provided account name and MAY display a platform-returned nickname or subject summary as read-only identity information after successful verification.

#### Scenario: Platform identity is returned
- **WHEN** OpenCLI verification returns a platform nickname or subject summary
- **THEN** the service stores and displays it as read-only metadata without exposing credentials or Profile details

### Requirement: Legacy accounts can be explicitly cleaned
The system SHALL provide a one-time explicit cleanup operation for legacy account records and their associated login/execution records, without deleting content or workspace data.

#### Scenario: Cleanup preview
- **WHEN** an administrator runs the cleanup in preview mode
- **THEN** the service reports the exact legacy account and associated record counts without deleting data

#### Scenario: Cleanup execution
- **WHEN** an administrator confirms the cleanup
- **THEN** only matched legacy account records and their associated login/execution records are deleted transactionally
