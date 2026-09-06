## ADDED Requirements

### Requirement: Account-scoped persistent browser profile
The system SHALL derive an internal persistent browser profile from `workspace_id`, `platform`, and `account_id`, and SHALL use that profile for account login, verification, handoff, and draft execution.

#### Scenario: Profile is reused across the account flow
- **WHEN** a user opens login, verifies the account, and creates a draft for the same platform account
- **THEN** all three operations use the same account-scoped Profile and no shared fallback Profile is used

#### Scenario: Profile survives worker restart
- **WHEN** the browser worker container restarts
- **THEN** the account Profile remains on the persistent volume and the next account task can reopen it

### Requirement: Authenticated gateway continuously binds the browser session
The system SHALL issue a single-use short-lived handoff bound to the authenticated user, workspace, platform account, TaskRun, platform, Profile reference, and expiration. noVNC HTTP and WebSocket traffic SHALL remain behind the same-origin authenticated gateway and SHALL NOT be published directly to the host.

#### Scenario: Valid handoff opens the account session
- **WHEN** a valid unexpired handoff is opened for the matching account and TaskRun
- **THEN** the account Chrome session is prepared with the bound Profile, a scoped HttpOnly session cookie is issued, and the user enters the authenticated same-origin browser session

#### Scenario: Invalid or mismatched handoff
- **WHEN** the token is expired, malformed, or belongs to another account/workspace/TaskRun
- **THEN** the API rejects it and does not open a browser session

#### Scenario: Token is reused or session binding changes
- **WHEN** a consumed token is reused, or the authenticated user/workspace/account/TaskRun does not match the active lease
- **THEN** the gateway rejects the request and does not proxy HTTP or WebSocket traffic

#### Scenario: Session expires
- **WHEN** the session is idle for 15 minutes or reaches its 30 minute absolute lifetime
- **THEN** the gateway closes the WebSocket and revokes the interactive lease

#### Scenario: Session binding is revoked while connected
- **WHEN** the account is disabled or deleted, the TaskRun is revoked or terminal, the browser session is replaced, or the account browser processes/DevTools die after the WebSocket connects
- **THEN** the gateway detects the change within 15 seconds and actively closes the connection

### Requirement: Account browser sessions are visually isolated
The system SHALL assign each active account an independent Display, Chrome process, x11vnc process, CDP endpoint, and persistent Profile. Chromium's OpenCLI endpoint SHALL remain on worker loopback; an account-slot-scoped Docker-internal CDP health relay SHALL be lifecycle-bound to the same session and SHALL NOT publish a host port. A worker SHALL admit no more than its configured slot limit, defaulting to four.

#### Scenario: Two accounts log in concurrently
- **WHEN** two accounts in any workspaces hold active login sessions
- **THEN** each user sees only the Display bound to that account and starting one account never replaces another account's screen

#### Scenario: Slot capacity is exhausted
- **WHEN** all worker slots have active leases
- **THEN** the next login receives a stable unavailable response and no existing session is switched or terminated

#### Scenario: Multiple processes allocate slots concurrently
- **WHEN** two worker processes prepare different account sessions at the same time
- **THEN** a cross-process allocation lock guarantees distinct Display, VNC and CDP ports

#### Scenario: Stored session processes are dead
- **WHEN** a session file exists but any account process is dead or its DevTools endpoint is unavailable
- **THEN** the runtime rejects and cleans the stale session instead of accepting a fresh global worker heartbeat

#### Scenario: Browser worker reaps idle sessions
- **WHEN** the browser worker runs longer than the configured idle interval
- **THEN** its deterministic worker identity causes periodic idle-session reaping to execute

### Requirement: Runtime readiness gates account operations
The system SHALL report OpenCLI, Chromium, Xvfb, x11vnc, noVNC static-asset service health, authenticated gateway enablement, Profile root configuration, Profile writeability, and available account-session capacity as runtime readiness, and SHALL reject new account login/verification/draft operations when required readiness is false. A public URL string or global worker heartbeat alone SHALL NOT satisfy readiness.

#### Scenario: Browser runtime is unavailable
- **WHEN** Chromium, OpenCLI, noVNC host, or the Profile root is unavailable
- **THEN** capabilities report an unavailable reason and the UI does not allow an account to enter a usable path

#### Scenario: noVNC assets are unavailable
- **WHEN** the internal noVNC static-asset sidecar cannot serve its required module
- **THEN** capabilities report the gateway runtime unavailable and no login handoff is issued

### Requirement: Sensitive handoff tokens are not logged
The system SHALL ensure every development and production reverse-proxy access log format records the request path without query strings for handoff and browser-session requests.

#### Scenario: Handoff is opened through production Nginx
- **WHEN** a request contains a signed handoff token in its query string
- **THEN** no Nginx access log records the token value

### Requirement: Account task lock
The system SHALL serialize login, verification, and draft tasks per workspace/platform/account using the existing database TaskRun locking mechanism.

#### Scenario: Concurrent account tasks
- **WHEN** two workers receive tasks for the same account concurrently
- **THEN** only one owns the account lock and the other remains pending/retryable without switching Profiles

### Requirement: OpenCLI verification gates drafting
The system SHALL require a verification no older than 24 hours and a successful lightweight preflight immediately before creating a platform draft. Xiaohongshu verification SHALL use the existing OpenCLI login/whoami/creator-notes flow, and WeChat verification SHALL use the existing OpenCLI drafts/authenticated browser flow without inventing a new CLI command.

#### Scenario: Unverified account draft
- **WHEN** a draft is requested for an account without a successful current verification
- **THEN** the executor rejects the task with a Chinese business reason and does not invoke a publish command

#### Scenario: Xiaohongshu verification succeeds
- **WHEN** the persistent Profile is logged in and OpenCLI whoami plus creator-notes succeed
- **THEN** the account is marked verified and may enter the draft executor

#### Scenario: Session expired after verification
- **WHEN** the lightweight preflight fails or the stored verification is older than 24 hours
- **THEN** verification is cleared, draft creation is rejected, and the platform create command is not invoked

### Requirement: OpenCLI creates real drafts
The system SHALL use OpenCLI for MVP draft creation on supported platforms and SHALL attribute the result by comparing platform draft IDs before and after creation under the account lock. It SHALL persist the real platform remote_id, platform status, and sanitized platform evidence internally.

#### Scenario: Draft is confirmed by the platform
- **WHEN** polling finds exactly one new draft whose title, time window, and platform draft state match the current task
- **THEN** the TaskRun is marked draft_saved with that remote_id and evidence

#### Scenario: Draft confirmation is incomplete
- **WHEN** polling finds zero candidates, multiple candidates, or lacks platform confirmation evidence
- **THEN** the TaskRun is marked failed or manual_required and no success or placeholder remote_id is written

#### Scenario: A same-title row is outside the task window
- **WHEN** the only new row has a matching title but its platform creation/update time is missing or falls outside the current task window
- **THEN** the row is rejected as unverified and the TaskRun is not marked draft_saved

#### Scenario: A new row is not in the platform draft state
- **WHEN** the only new row has a matching title and ID but its platform status is missing or indicates a public, failed, deleted, or otherwise non-draft state
- **THEN** the row is rejected as unverified and the TaskRun is not marked draft_saved

#### Scenario: Legacy adapter mapping has no platform confirmation
- **WHEN** a compatibility adapter response contains an ID but no independently confirmed platform state and evidence
- **THEN** the adapter returns a non-success result and does not manufacture an `opencli://` or `wechatsync://` success reference

### Requirement: Production runtime has no fake success path
The system SHALL NOT expose or select a fake publishing runner in product runtime. A production process SHALL refuse startup when a legacy fake-success environment flag is enabled.

#### Scenario: Legacy fake flag is enabled in production
- **WHEN** the API or worker starts in production with `CONTENT_EXECUTOR_FAKE=true`
- **THEN** startup fails before serving requests or consuming tasks

### Requirement: MVP excludes Wechatsync and direct product paths
The system SHALL not invoke `WECHATSYNC_BRIDGE_BIN` or expose a Wechatsync configuration path in the MVP. The frontend SHALL expose draft creation only; legacy direct backend endpoints MAY remain for compatibility but SHALL not be represented as a product capability.

#### Scenario: Direct is requested from the product UI
- **WHEN** a user configures or submits a platform publication in the frontend
- **THEN** only draft mode is available and no direct action is rendered

#### Scenario: Legacy bridge setting is present
- **WHEN** `WECHATSYNC_BRIDGE_BIN` is configured in the environment
- **THEN** it is ignored for MVP readiness and execution rather than treated as a working bridge
