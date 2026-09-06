## ADDED Requirements

### Requirement: Feishu bot endpoints are protected at rest

The system MUST persist newly created or updated `feishu_bot` channel webhook endpoints in an explicit encrypted representation, MUST decrypt them only inside the server send/health path, and MUST keep endpoint values out of ordinary channel DTOs and logs.

#### Scenario: New Feishu channel is stored encrypted

- **WHEN** an authorized service creates or updates a `feishu_bot` channel with a valid endpoint
- **THEN** the database value has the `enc:v1:` marker, the adapter can send using the decrypted value, and the API response exposes only `endpoint_configured`/safe health information

#### Scenario: Invalid ciphertext is not ready

- **WHEN** a `feishu_bot` channel contains malformed or undecryptable ciphertext
- **THEN** health and send paths return a stable failure, do not call an arbitrary endpoint, and do not mark the channel ready

### Requirement: Acceptance Feishu seed is idempotent and isolated

The acceptance tool MUST use a fixed channel ID and the `ACCEPTANCE_EMAIL` workspace, MUST require a non-empty runtime webhook environment value, MUST create at most one `acceptance-` channel, and MUST never modify a non-owned channel or historical job.

#### Scenario: Repeated seed reuses one fixture

- **WHEN** `seed` is run twice with the same acceptance workspace
- **THEN** both status reads report the same channel ID and one database row, with no duplicate channel and no secret in command output

#### Scenario: Exact cleanup removes the fixture

- **WHEN** `cleanup` is run after the acceptance replay
- **THEN** only the fixed acceptance channel is deleted and a subsequent status read reports zero rows; no external Feishu message deletion is attempted

### Requirement: Real probe uses the existing Feishu path

The acceptance probe MUST call the existing `feishu_bot` health check and send adapter, use an `acceptance-` title/text prefix, and treat HTTP 2xx as success only when the Feishu response body contains no non-zero error code.

#### Scenario: Feishu accepts the probe

- **WHEN** the configured webhook returns HTTP 2xx with a success body
- **THEN** the probe reports success with redacted method/status evidence, without creating a publishing job, TaskRun, remote ID or platform-send fact

#### Scenario: Feishu rejects or cannot be reached

- **WHEN** the webhook returns non-2xx, a body-level error, timeout or network failure
- **THEN** the probe reports a stable failure and the channel remains not-ready; no success state is written from transport status alone

### Requirement: Runtime environment provenance is explicit

The acceptance record MUST distinguish the real Oransim source directory, current worktree source mounts, default database driver environment and explicit test database baseline, and MUST NOT claim a full rebuild when only source-mounted containers were restarted.

#### Scenario: Source-mounted restart is recorded

- **WHEN** API, frontend and Nginx are restarted from the current worktree
- **THEN** the record names the mounted paths and `C:\Users\24965\Desktop\oransim` separately, records the Compose command/result, and keeps any full-build limitation visible
