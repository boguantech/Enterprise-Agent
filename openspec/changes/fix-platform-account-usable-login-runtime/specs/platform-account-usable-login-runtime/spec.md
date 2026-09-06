## ADDED Requirements

### Requirement: User-visible platform account paths are real product paths

Settings SHALL present platform account setup as platform-first account configuration rather than auth-type selection.

#### Scenario: Technical auth choices are hidden

- **GIVEN** an operator opens the platform account setup area
- **WHEN** they create a new account
- **THEN** the UI SHALL NOT show auth type, browser profile label, remote account ID, cookie, manual maintenance, or unsupported video-account choices.

#### Scenario: Legacy accounts remain readable

- **GIVEN** legacy cookie/manual/browser-profile/video accounts exist
- **WHEN** the operator views the account list
- **THEN** the UI SHALL display them as compatibility records
- **AND** SHALL NOT offer them as new account creation paths.

### Requirement: Xiaohongshu setup exposes a visible path gated by cloud browser runtime readiness

The system SHALL keep Xiaohongshu self-service setup visible, but SHALL only allow account creation when OpenCLI, cloud browser handoff, and persistent profile storage are ready.

#### Scenario: Runtime is not ready

- **GIVEN** OpenCLI, browser handoff, or profile storage is unavailable
- **WHEN** the operator opens platform account setup
- **THEN** the Xiaohongshu creation path SHALL remain visible as unavailable
- **AND** the UI SHALL explain which runtime prerequisite is missing
- **AND** the UI SHALL NOT create a knowingly unusable account.

#### Scenario: Runtime is ready

- **GIVEN** OpenCLI, browser handoff, and profile storage are available
- **WHEN** the operator creates a Xiaohongshu account
- **THEN** the account SHALL use a system-generated browser profile
- **AND** the operator SHALL be able to open a signed cloud browser login session.

### Requirement: Browser login uses a signed API entry before noVNC

The system SHALL expose browser login to users through a short-lived signed API entry, and SHALL keep the noVNC runtime URL as a deployment target behind that entry.

#### Scenario: Signed entry redirects to cloud browser runtime

- **GIVEN** a browser handoff token signed for an active platform account
- **WHEN** the operator opens the handoff URL
- **THEN** the API SHALL validate the token and account binding
- **AND** redirect to the configured noVNC runtime URL.

#### Scenario: Invalid handoff token is rejected before noVNC

- **GIVEN** an invalid, expired, or mismatched browser handoff token
- **WHEN** the operator opens the handoff URL
- **THEN** the API SHALL reject the request
- **AND** SHALL NOT redirect to noVNC.

### Requirement: Settings capability probe reaches the active Content API

The platform-account setup page SHALL read executor capabilities from the active authenticated Content API through the existing same-origin API rewrite.

#### Scenario: Same-origin capability probe is routed to the active API

- **GIVEN** the frontend is running behind the current Next or nginx deployment
- **WHEN** the settings page requests `/api/v1/publishing-executors/capabilities`
- **THEN** the request SHALL reach the active Content API service
- **AND** an authenticated runtime response SHALL drive the Xiaohongshu readiness state.

#### Scenario: Capability loading or failure does not remove Xiaohongshu

- **GIVEN** executor capabilities are loading, unavailable, or report a missing prerequisite
- **WHEN** the operator opens the platform-account setup form
- **THEN** the Xiaohongshu option SHALL remain visible
- **AND** the form SHALL show the current loading or missing-prerequisite state
- **AND** saving a Xiaohongshu account SHALL remain blocked until the real readiness response is ready.

### Requirement: WeChat Official Account uses AppID/AppSecret self-service

The system SHALL make WeChat Official Account self-service through AppID/AppSecret, redacted storage, verification, draft creation, and optional direct publish.

#### Scenario: WeChat account credentials are saved

- **GIVEN** the operator enters account name, AppID, and AppSecret
- **WHEN** the account is saved
- **THEN** the API SHALL store credentials
- **AND** responses SHALL expose only credential presence and keys, never secret values.

#### Scenario: WeChat draft is created through official API

- **GIVEN** a verified WeChat Official Account and approved publishing job
- **WHEN** the operator submits draft mode
- **THEN** the executor SHALL create a draft through official API
- **AND** SHALL record the returned media ID as external execution evidence.

#### Scenario: Direct publish remains opt-in

- **GIVEN** a verified WeChat Official Account
- **WHEN** direct mode is requested
- **THEN** the executor SHALL require account direct permission and the global direct flag
- **AND** SHALL fail with a business error when either gate is closed.
