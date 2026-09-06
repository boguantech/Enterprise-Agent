## ADDED Requirements

### Requirement: Versioned HMAC service authentication
DAM and Content SHALL authenticate every cross-domain request with a versioned HMAC signature that covers the HTTP method, path, canonical query, body hash, timestamp, and nonce.

#### Scenario: Valid signed request
- **WHEN** an allowed service sends a correctly signed request within the replay window using a current or previous active key
- **THEN** the receiving service accepts the service identity and continues to tenant and actor authorization

#### Scenario: Tampered or replayed request
- **WHEN** the signature is invalid, the timestamp is outside the allowed window, or the nonce has already been consumed
- **THEN** the receiving service rejects the request without executing or advancing any business state

### Requirement: Workspace and actor authorization
Every cross-domain command SHALL carry a signed Workspace and Actor identity, and the receiver SHALL revalidate that the Actor currently has the required role in that Workspace.

#### Scenario: Actor belongs to another Workspace
- **WHEN** the signed Actor does not have the required membership in the path and payload Workspace
- **THEN** the receiver rejects the command and does not reveal whether the target resource exists

#### Scenario: Actor role was revoked
- **WHEN** an Actor was authorized when a task was queued but no longer has the required role when the remote command executes
- **THEN** the remote service rejects the command and records a safe auditable authorization failure

### Requirement: Idempotent cross-domain commands
Every cross-domain command and event SHALL have a stable idempotency key or event ID, and the receiver SHALL return the previously established result for an exact replay without creating duplicate business records.

#### Scenario: Review submission retry
- **WHEN** Content retries the same `publishing_job_id:snapshot_hash` after a timeout
- **THEN** DAM returns the existing ReviewTask and does not create another active task

#### Scenario: Idempotency key payload conflict
- **WHEN** a caller reuses an idempotency key with a different body hash or Workspace
- **THEN** the receiver rejects the request as a conflict and preserves the original result

### Requirement: Reliable delivery and reconciliation
Content SHALL reuse TaskRun for outbound review submission, DAM SHALL persist outbound integration events transactionally, and both domains SHALL run reconciliation for missed or permanently failed delivery.

#### Scenario: Callback endpoint is temporarily unavailable
- **WHEN** DAM commits an approval but Content callback delivery fails
- **THEN** DAM retains the outbox event, retries with bounded backoff, exposes dead-letter state after exhaustion, and keeps the local approval fact

#### Scenario: Event was permanently missed
- **WHEN** reconciliation finds different source version, hash, or status for a stable cross-domain ID
- **THEN** it emits or applies an idempotent repair without duplicating the underlying Asset, ReviewTask, FinishedVideo, or PublishingJob

### Requirement: Safe cross-domain observability
Both services SHALL emit structured, correlated, secret-safe logs and metrics for every cross-domain transition.

#### Scenario: Operator investigates a failed review
- **WHEN** an operator searches by correlation ID, PublishingJob ID, or ReviewTask ID
- **THEN** logs expose the transition, retry and safe error code without credentials, signed headers, private URLs, raw tokens, or unsanitized payloads

