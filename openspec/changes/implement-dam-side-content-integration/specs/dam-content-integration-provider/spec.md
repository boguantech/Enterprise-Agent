## ADDED Requirements

### Requirement: DAM remains IAM authority for cross-domain access
DAM SHALL treat its User, Workspace and WorkspaceMember records as the authoritative cross-domain identity, SHALL authenticate service requests with `dam-content.v1` HMAC, and SHALL revalidate the signed Actor's current same-Workspace membership and required role before every command or read.

#### Scenario: Authorized Content service request
- **WHEN** Content sends a valid signed request whose Actor has the required active DAM Workspace role
- **THEN** DAM authorizes the exact operation and records both service identity and Actor audit without accepting a browser token as a service credential

#### Scenario: Actor permission changed after Content queued work
- **WHEN** the signed Actor is missing, disabled, cross-Workspace or no longer has the required role at DAM execution time
- **THEN** DAM rejects the request without revealing whether another Workspace's object exists

### Requirement: DAM provides one strict versioned service contract
DAM SHALL implement D-01 through D-08 on the existing `/api/v1/dam/{workspace_id}/*` routes with the exact 22号合同 DTO, envelope, error codes, stable pagination, RFC 8785 body hashing, current/previous HMAC keys, nonce replay protection and idempotency semantics.

#### Scenario: Contract-compliant request
- **WHEN** Content calls a D-01 through D-08 endpoint with a known contract version and valid signed request
- **THEN** DAM returns only the documented fields, state and safe error envelope and publishes the same shapes in DAM OpenAPI

#### Scenario: Unknown or replayed request
- **WHEN** the contract version, signature, timestamp, nonce, body hash, path Workspace or idempotency binding is invalid
- **THEN** DAM fails closed with the documented response and performs no business side effect

### Requirement: DAM review persists an immutable Content submission
DAM SHALL reuse `ReviewTask` as the only approval record and SHALL store the Content PublishingJob ID, sanitized immutable snapshot, snapshot version/hash, stable attachment references, service identity, signed Actor audit and monotonic task version.

#### Scenario: Content submits a new review
- **WHEN** D-01 receives a valid same-Workspace Content PublishingJob snapshot
- **THEN** DAM creates one pending ReviewTask keyed by Workspace, source submission ID and snapshot hash and renders future review detail only from that stored snapshot

#### Scenario: Submission is retried or changed
- **WHEN** an identical D-01 request is retried
- **THEN** DAM returns the original ReviewTask, while the same PublishingJob ID with a different hash returns `SNAPSHOT_HASH_CONFLICT` and creates nothing

### Requirement: DAM delivers terminal review results reliably
DAM SHALL commit an approved/rejected ReviewTask terminal transition and its C-01 outbox event in the same database transaction, SHALL retry delivery independently, and SHALL never roll back the DAM approval fact because Content is unavailable.

#### Scenario: Content callback is temporarily unavailable
- **WHEN** DAM commits a terminal review decision but C-01 times out or returns a retryable error
- **THEN** the ReviewTask remains terminal and the same event remains retryable with bounded backoff, dead-letter audit and idempotent replay

#### Scenario: Callback is delivered more than once
- **WHEN** retry or operator replay sends the same event again
- **THEN** DAM preserves one event identity, snapshot hash, task version and signed Actor assertion so Content can apply it exactly once

### Requirement: DAM media remains the binary and source-metadata authority
DAM SHALL reuse `MediaFile`, `MediaTag`, OSS client and existing media routes for D-03 through D-05, SHALL expose stable version/availability/tag projections, and SHALL return only short-lived access URLs without exposing durable storage keys.

#### Scenario: Content reads available media
- **WHEN** an authorized Content service lists, reads or resolves a same-Workspace available MediaFile
- **THEN** DAM returns the documented stable identity, source version/hash/availability/tags and an expiring access result without transferring binary ownership

#### Scenario: Media source changes
- **WHEN** MediaFile availability, deletion or source tags change
- **THEN** DAM writes a C-02 lifecycle event to the transport outbox and supports reconciliation by `updated_after` plus stable pagination

### Requirement: DAM stores one explicit Content script relation
DAM SHALL represent a MediaFile-to-Content-script association through one explicit Workspace-scoped relation model and SHALL validate referenced submissions through Content C-03/C-04 when those provider endpoints are available.

#### Scenario: Valid script relation is created
- **WHEN** a DAM user relates media to a Content submission that C-03 confirms is same-Workspace and confirmed
- **THEN** DAM persists one auditable relation using the Content PublishingJob identity and observed snapshot/version

#### Scenario: Content provider is unavailable or rejects the source
- **WHEN** C-03/C-04 is unavailable, cross-Workspace, unconfirmed or contract-invalid
- **THEN** DAM blocks creation or marks reconciliation retryable and does not accept an unchecked UUID or write parallel JSON and relational variants

### Requirement: FinishedVideo is bound to a verified approved script submission
DAM SHALL reuse `FinishedVideo` and its existing review flow, SHALL freeze one verified Content source PublishingJob plus observed snapshot/hash and ReviewTask, and SHALL expose only approved and available same-Workspace videos through D-06 through D-08.

#### Scenario: Finished video source is valid
- **WHEN** C-03/C-04 confirms a same-Workspace source script is approved and the DAM video review reaches approved
- **THEN** DAM exposes the video as selectable with its stable source, version/hash/etag and availability projection

#### Scenario: Source or video is invalid
- **WHEN** the script is missing, unconfirmed or cross-Workspace, or the video is rejected, unavailable or deleted
- **THEN** DAM blocks upload/binding or excludes the video from selectable results and emits the documented lifecycle fact where applicable

### Requirement: DAM frontend reuses current pages and damApi
DAM SHALL implement folders, media tags/scripts, immutable review detail and finished-video source selection through the existing `damApi`, DAM routes, upload/dialog/table components and `(dashboard)/dam/*` pages.

#### Scenario: DAM UI is wired to real APIs
- **WHEN** a user navigates media, review, proposal, script or video workflows
- **THEN** the UI provides loading, empty, denied, retry and terminal states without a second request client, duplicate page, inline mock, Unsplash data or failed-request simulated success

### Requirement: DAM evidence is independently auditable and jointly accepted
DAM SHALL produce its own migration, unit, integration, frontend, security, two-Workspace and production-runtime evidence; real cross-domain completion SHALL remain blocked until both domain changes pass their own audits and the umbrella joint Gate passes.

#### Scenario: DAM local verification passes before Content is ready
- **WHEN** deterministic Content stubs and all DAM-local checks pass but real Content C-01 through C-04 are unavailable
- **THEN** DAM reports provider readiness with explicit blocked joint tests and does not claim end-to-end or production completion

#### Scenario: Both domains are ready
- **WHEN** DAM and Content strict validations, OpenAPI/contract tests, real two-Workspace flows, failure/replay/reconciliation tests and canary preflight all pass
- **THEN** the umbrella change records unified acceptance while preserving each domain's separate evidence bundle
