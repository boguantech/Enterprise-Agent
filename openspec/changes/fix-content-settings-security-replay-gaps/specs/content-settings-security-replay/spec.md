## ADDED Requirements

### Requirement: Ordinary settings projections are safe
The system MUST project only the minimum business fields to ordinary users and MUST NOT expose secrets, token-like URLs, credential keys, raw account identifiers, host commands, executor debug refs, or copy actions that imply an available collaboration capability.

#### Scenario: Ordinary user opens API credentials
- **WHEN** a normal user reads the settings page
- **THEN** the response and DOM contain safe labels/status only, with no secret suffix, token-like share URL, raw credential key, or copy action

#### Scenario: Ordinary user opens logs or upgrade
- **WHEN** a user opens system logs or the upgrade panel
- **THEN** logs use a server/frontend safe projection and retired executor paths or host SSH/pip commands are absent; an unavailable capability is shown as an explicit empty state

### Requirement: Settings failures remain failures
The system MUST map empty credentials, upstream 4xx/404, network failures, and body-level `ok:false` results to stable business-facing failure or unavailable states and MUST NOT mutate readiness to success.

#### Scenario: Empty credential is validated
- **WHEN** the user submits a blank credential for a connection check
- **THEN** no upstream request with an invalid `Bearer ` header is sent, no configuration is persisted, and the UI explains the required credential

#### Scenario: Channel readiness body is false
- **WHEN** a channel check returns HTTP success with `ok=false`
- **THEN** the channel remains not-ready, the UI shows the check failure, and no submit action is enabled by the false transport success

#### Scenario: Optional Feishu capability is unavailable
- **WHEN** Feishu config, approval flow, user, or department probes return 400/404
- **THEN** the UI shows a stable not-configured/unavailable state, does not create a hidden self-review channel, and does not retain a misleading submit form

### Requirement: Settings layout remains operable on narrow viewports
The settings tab strip MUST remain fully reachable at the supported mobile viewport without horizontal clipping, while preserving the existing avatar-only entry route.

#### Scenario: Settings opens at 390x800
- **WHEN** a user opens every Settings tab at a 390x800 viewport
- **THEN** tab labels can be reached by wrapping or bounded scrolling, the active tab is visible, and no tab content extends outside the viewport

### Requirement: Acceptance writes are isolated and cleanable
Settings CRUD acceptance MUST use a disposable `acceptance-` fixture, preserve exact IDs and persisted read-back evidence, and delete the fixture after verification without logging secret values.

#### Scenario: Configuration save/activate/delete replay
- **WHEN** an authorized acceptance run edits, reads back, activates, and deletes a disposable configuration
- **THEN** each request and persisted state is captured, the final GET proves deletion, and no real baseline or secret value is modified or recorded
