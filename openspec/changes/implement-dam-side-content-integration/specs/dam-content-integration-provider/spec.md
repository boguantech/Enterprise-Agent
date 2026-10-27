## ADDED Requirements

### Requirement: Content IAM is authoritative and DAM consumes capability projection
In every environment, binding manifests SHALL be one-time ETL inputs and SHALL NOT require, compute or persist a manifest hash or accept `expected_sha256`. The database binding and capability projections SHALL be the sole runtime source of truth; removal of an imported manifest SHALL NOT block service requests. Directional HMAC keys and S3/OSS credentials SHALL remain required runtime configuration.

#### Scenario: ETL input has been removed after import
- **WHEN** a signed service request arrives with an active database binding and capability projection
- **THEN** DAM authorizes against that current projection without reading a manifest or requiring an external digest, and still requires valid service HMAC and configured storage credentials
Content SHALL remain authoritative for users, Workspace membership, login Cookie and RBAC. DAM SHALL not issue browser JWTs or maintain password/user/Workspace master records. DAM SHALL consume the six DAM resource-role capabilities (`dam_admin`, `dam_operator`, `dam_editor`, `dam_copywriter`, `dam_downloader`, `dam_pending`) from Content and SHALL validate the signed Actor, target Workspace and current projection before every command or read.

#### Scenario: Authorized Content service request
- **WHEN** Content sends a valid signed request whose Actor has the required active DAM Workspace role
- **THEN** DAM authorizes the exact operation and records both service identity and Actor audit without accepting a browser token as a service credential

#### Scenario: Actor permission changed after Content queued work
- **WHEN** the signed Actor is missing, disabled, cross-Workspace or no longer has the required role at DAM execution time
- **THEN** DAM rejects the request without revealing whether another Workspace's object exists

### Requirement: DAM provides one strict versioned service contract
DAM SHALL implement D-01 through D-08 on the existing `/api/v1/dam/{workspace_id}/*` routes with the exact 22号合同 DTO, envelope, error codes, stable pagination, RFC 8785 body hashing, current/previous HMAC keys, nonce replay protection and idempotency semantics. D-02 through D-08 GET requests SHALL require a signed `actor_id` query parameter; the value SHALL be included in canonical query/HMAC and DAM SHALL re-check the Actor's current Workspace capability projection for every read. Content proxy SHALL inject the verified binding Actor and SHALL NOT accept a browser-supplied override. Contract validation SHALL use one reusable fixture/contract-test layer and SHALL NOT create parallel audit or request stacks.

#### Scenario: Contract-compliant request
- **WHEN** Content calls a D-01 through D-08 endpoint with a known contract version and valid signed request
- **THEN** DAM returns only the documented fields, state and safe error envelope and publishes the same shapes in DAM OpenAPI

#### Scenario: Unknown or replayed request
- **WHEN** the contract version, signature, timestamp, nonce, body hash, path Workspace or idempotency binding is invalid
- **THEN** DAM fails closed with the documented response and performs no business side effect

### Requirement: DAM review persists source submissions with domain-specific immutability
DAM SHALL reuse `ReviewTask` as the approval record and SHALL store the source domain (`dam` or `content`), source submission ID, sanitized snapshot, snapshot version/hash, stable attachment references, service identity, signed Actor audit and monotonic task version. Content-originated PublishingJob submissions are immutable; DAM-local Script/Proposal submissions may overwrite the current approval-cycle snapshot when edited and resubmitted.

#### Scenario: Content submits a new review
- **WHEN** D-01 receives a valid same-Workspace DAM-local Script/Proposal or Content PublishingJob snapshot
- **THEN** DAM creates one pending ReviewTask keyed by Workspace, source domain, source submission ID and snapshot hash and renders future review detail only from that stored snapshot

#### Scenario: Submission is retried or changed
- **WHEN** an identical D-01 request is retried
- **THEN** DAM returns the original ReviewTask, while the same source ID with a different hash returns `SNAPSHOT_HASH_CONFLICT` and creates nothing

### Requirement: DAM local proposals remain independent business records

DAM SHALL store local Proposal title, summary, attachments, owner and editable business fields in an independent `DamProposal` model. `ReviewTask` SHALL reference the Proposal as the current approval-cycle fact and SHALL NOT serve as the Proposal master record. For DAM-local sources, editing and resubmitting MAY reuse and overwrite the current ReviewTask; historical cross-cycle immutability is not required. Content-originated submissions retain immutable snapshot/hash/version semantics.

#### Scenario: Proposal edit before review
- **WHEN** the Proposal owner edits a pending or rejected local Proposal
- **THEN** DAM updates the Proposal record and reuses the current ReviewTask for the new snapshot/status; this rule applies only to DAM-local sources

#### Scenario: Editing an approved local Proposal
- **WHEN** an authorized editor changes an approved DAM-local Proposal
- **THEN** DAM invalidates the current approval for the edited content and reuses the current ReviewTask in `pending_review`

### Requirement: DAM delivers terminal review results reliably
DAM SHALL commit an approved/rejected ReviewTask terminal transition and its C-01 outbox event in the same database transaction, SHALL retry delivery independently through one integration outbox, and SHALL never roll back the DAM approval fact because Content is unavailable. The outbox MAY retain terminal/dead delivery state, but SHALL NOT become a second domain ledger or require separate delivery-attempt, dead-letter, reconciliation-checkpoint or operator-replay business tables.

#### Scenario: Content callback is temporarily unavailable
- **WHEN** DAM commits a terminal review decision but C-01 times out or returns a retryable error
- **THEN** the ReviewTask remains terminal and the same event remains retryable with bounded backoff and the original event identity/payload

#### Scenario: Callback is delivered more than once
- **WHEN** the worker or an authorized operational retry sends the same event again
- **THEN** DAM preserves one event identity, snapshot hash, task version and signed Actor assertion so Content can apply it exactly once

#### Scenario: Outbox delivery is slow or returns an HTTP failure
- **WHEN** the outbox worker claims an event and Content is slow, unavailable, rate-limited, returns a 5xx, or returns a permanent 4xx
- **THEN** the claim transaction is committed before external I/O, the result is classified as retryable or terminal, and the final state is updated only while the original lease token is valid

### Requirement: DAM is the sole approval authority for dam-real Content submissions

For a Content PublishingJob marked `review_mode=dam_real`, Content SHALL freeze and submit one stable snapshot/hash to DAM, and DAM SHALL be the sole approval authority. Content SHALL apply the C-01 callback to `approval_status` and SHALL NOT run a second review-channel approval for the same PublishingJob. Non-dam-real Content publishing jobs retain their existing Content-owned approval flow.

#### Scenario: Single approval result
- **WHEN** a dam-real PublishingJob is submitted to DAM and DAM returns approved or rejected
- **THEN** Content applies that result as the only approval fact and does not create a second approval decision

### Requirement: DAM approval does not auto-dispatch Content publishing
For a `dam_real` PublishingJob, the C-01 callback SHALL update the approval fact only. Content SHALL keep dispatch separate and SHALL require an explicit user send action before queueing or executing an external platform dispatch.

#### Scenario: Approved job remains unsent
- **WHEN** Content applies an approved DAM callback
- **THEN** `approval_status` becomes `confirmed`, `dispatch_status` remains `not_requested` until an explicit send action, and no external platform adapter is invoked by the callback

### Requirement: DAM local Script approval status is review-driven
For a DAM-local Script, `approved`, `rejected` and `archived` SHALL be written only by the ReviewTask approval workflow. An editor PATCH SHALL update business content only; after a content edit, the current approval cycle SHALL return to `pending_review`. Capture progress SHALL use an independent `shoot_status` field.

#### Scenario: Editing an approved local Script
- **WHEN** an authorized editor changes the title, body or attachment of an approved DAM-local Script
- **THEN** the Script and current ReviewTask return to `pending_review`, and the editor cannot directly set an approval terminal status

### Requirement: DAM media remains the binary and source-metadata authority
DAM SHALL reuse `MediaFile`, `MediaTag`, existing media routes and one provider-neutral object-storage adapter for D-03 through D-05, SHALL expose stable version/availability/tag projections including `folder_name` and `relative_path`, and SHALL return only short-lived access URLs without exposing durable storage keys. D-05 SHALL distinguish a derived thumbnail representation from an explicitly requested original representation. Local verification SHALL use a real MinIO S3-compatible service; production SHALL select the provider by configuration without changing domain or router code. Provider-specific callbacks, signing extensions and media-processing features SHALL remain inside the adapter and SHALL NOT become domain fields or fake success paths.

#### Scenario: Content reads available media
- **WHEN** an authorized Content service lists, reads or resolves a same-Workspace available MediaFile
- **THEN** DAM returns the documented stable identity, source version/hash/availability/tags and an expiring access result without transferring binary ownership

#### Scenario: Media source changes
- **WHEN** MediaFile availability, deletion or source tags change
- **THEN** DAM writes a C-02 lifecycle event to the transport outbox and supports reconciliation by `updated_after` plus stable pagination

#### Scenario: Nested media paths remain navigable
- **WHEN** a media file has a folder root and a nested `relative_path`
- **THEN** D-03 exposes both values, folder summaries project every real prefix, and D-05 thumbnail/original selection remains explicit

### Requirement: DAM stores one explicit source relation
DAM SHALL represent MediaFile and FinishedVideo script associations through one explicit Workspace-scoped relation model with `source_domain=dam|content`, source ID and observed snapshot/version. DAM-local Script sources SHALL reuse local DAM validation; Content sources SHALL be validated through C-03/C-04 before persistence.

#### Scenario: Valid script relation is created
- **WHEN** a DAM user relates media to a DAM-local Script or a Content submission that C-03 confirms is same-Workspace and confirmed
- **THEN** DAM persists one auditable relation using the source identity and observed snapshot/version

#### Scenario: Content provider is unavailable or rejects the source
- **WHEN** a Content source is unavailable, cross-Workspace, unconfirmed or contract-invalid
- **THEN** DAM blocks creation or marks reconciliation retryable and does not accept an unchecked UUID or write parallel JSON and relational variants

### Requirement: AI tags are durable and idempotent

DAM SHALL execute AI tagging outside the request transaction by reusing the existing DAM worker and AI client, with an independent database session, persistent task state, bounded tag count and idempotent `MediaTag(source=qwen_vl)` replacement. A separate task platform is out of scope.

#### Scenario: AI tagging completes
- **WHEN** the vision provider returns tags for an available media file
- **THEN** the tags are persisted once and the task state is terminal

### Requirement: Vision tagging uses one governed provider capability

DAM visual tagging SHALL NOT hard-code a vendor, model or standalone API key as its runtime contract. The selected implementation SHALL reuse one existing provider/configuration authority and one provider-neutral adapter boundary, with an explicit capability for `asset_tagging`/vision input. Text LLM or image-generation configuration SHALL NOT implicitly prove that DAM visual tagging is configured. Provider credentials SHALL remain server-side, governed by the authoritative role/Workspace permission boundary, and SHALL never be exposed to the browser or stored in DAM task payloads.

The runtime and test code SHALL use provider-neutral capability/configuration identifiers and SHALL NOT contain concrete provider or model names. Concrete provider/model values MAY exist only in controlled private Seed/configuration inputs and runtime configuration, never as source-code defaults or test assertions.

#### Scenario: Vision provider is configured and authorized
- **WHEN** a confirmed DAM media task enters AI tagging and the configured vision capability is active, authorized for the Workspace and supports the media input
- **THEN** the existing worker invokes the selected provider through the governed adapter, records the provider/model/source metadata needed for diagnosis, and persists tags only after a valid response

#### Scenario: Vision provider is absent or unauthorized
- **WHEN** no active authorized vision capability exists, the capability is revoked, or the provider does not support the requested input
- **THEN** the task records a stable unavailable/retryable failure, no tag is fabricated, and the upload/media fact remains distinct from tagging success

#### Scenario: Provider configuration is changed
- **WHEN** an authorized operator changes or revokes the provider/model used by `asset_tagging`
- **THEN** new tasks resolve the current configuration, in-flight tasks finish only under their recorded lease/configuration rules, and old credentials are not copied into DAM or browser state

#### Scenario: Non-global-admin opens provider settings
- **WHEN** a Workspace administrator or content user directly opens the settings page
- **THEN** the page resolves the existing authenticated identity before rendering provider/API-key or scene mutation controls, shows only the scoped capability status or a denied state, and sends no sensitive settings request

### Requirement: FinishedVideo preserves explicit source domain
DAM SHALL reuse `FinishedVideo` and its existing review flow, SHALL freeze either a verified DAM-local Script source or a verified Content PublishingJob source with observed snapshot/hash and ReviewTask, and SHALL expose only approved and available same-Workspace videos through D-06 through D-08.

#### Scenario: Finished video source is valid
- **WHEN** the source is a valid DAM-local Script, or C-03/C-04 confirms a same-Workspace Content source script and the DAM video review reaches approved
- **THEN** DAM exposes the video as selectable with its stable source, version/hash/etag and availability projection

#### Scenario: Source or video is invalid
- **WHEN** the script is missing, unconfirmed or cross-Workspace, or the video is rejected, unavailable or deleted
- **THEN** DAM blocks upload/binding or excludes the video from selectable results and emits the documented lifecycle fact where applicable

### Requirement: DAM frontend reuses current pages and damApi
DAM SHALL implement folders, media tags/scripts, immutable review detail and finished-video source selection through the existing `damApi`, Content `dam-proxy`, DAM routes, upload/dialog/table components and `(dashboard)/dam/*` pages. Browser requests SHALL carry only the Content HttpOnly Cookie; service HMAC SHALL remain server-side.

For folder and tag operations, DAM SHALL reuse the existing `MediaFile`, `MediaTag`, `TagDimension`, `TagOption` and `FolderDownloadTask` aggregates. Folder listing/navigation and tag-dimension/options CRUD SHALL be Workspace-scoped and SHALL use the same signed Actor capability boundary as media reads/commands. Batch/folder download SHALL fail closed when real OSS configuration is unavailable; DAM SHALL never mint a JWT or return a fabricated URL in local storage mode.

#### Scenario: Folder and tag operations stay tenant-scoped
- **WHEN** an Actor lists folders, reads or mutates a tag dimension/option, or requests a batch/folder download
- **THEN** DAM validates the signed Actor's current Workspace capability and only returns or mutates rows in that Workspace; a missing or revoked capability is rejected without resource enumeration

#### Scenario: Storage provider is unavailable
- **WHEN** a folder or batch download requires object storage and `STORAGE_BACKEND` is not a configured real OSS provider
- **THEN** DAM returns a stable retryable storage-unavailable error and does not create a task, generate a JWT, expose a storage key, or claim download success

#### Scenario: DAM UI is wired to real APIs
- **WHEN** a user navigates media, review, proposal, script or video workflows
- **THEN** the UI provides loading, empty, denied, retry and terminal states without a second request client, duplicate page, inline mock, Unsplash data or failed-request simulated success

### Requirement: DAM evidence is independently auditable and jointly accepted
DAM SHALL produce its own migration, unit, integration, frontend, contract and two-Workspace evidence; real cross-domain completion SHALL remain blocked until both domain changes pass their own audits and the umbrella joint Gate passes. Production hardening in this change is limited to startup validation, safe errors, Docker/migration/readiness, request-body limits, CORS and log redaction. Network rate limiting belongs to the existing ingress gateway or reverse proxy; DAM SHALL NOT introduce Redis or a parallel rate-limit state. Metrics/SLO, backup drills and comprehensive security scanning are separate operational work.

#### Scenario: Local readiness is reported separately
- **WHEN** DAM-local checks pass but the Content provider or real Workspace binding is unavailable
- **THEN** DAM reports local readiness with the joint gate blocked and does not claim end-to-end completion

#### Scenario: DAM local verification passes before Content is ready
- **WHEN** deterministic Content stubs and all DAM-local checks pass but real Content C-01 through C-04 are unavailable
- **THEN** DAM reports provider readiness with explicit blocked joint tests and does not claim end-to-end or production completion

#### Scenario: Both domains are ready
- **WHEN** DAM and Content strict validations, OpenAPI/contract tests, real two-Workspace flows, failure/replay/reconciliation tests and canary preflight all pass
- **THEN** the umbrella change records unified acceptance while preserving each domain's separate evidence bundle

### Requirement: Runtime authorization has no compatibility elevation

Runtime authorization SHALL use the persisted Content role and current Workspace membership as the only role facts. Configured administrator emails, legacy super-admin compatibility promotion, zero UUID service principals and implicit owners SHALL NOT grant or restore a role during request processing. Any migration-only compatibility path SHALL be explicit, one-shot, audited and unavailable to normal HTTP dependencies.

#### Scenario: Revoked configured administrator remains revoked
- **WHEN** a user's email matches a legacy configured administrator value but the persisted role is not `super_admin`
- **THEN** normal authentication and authorization preserve the persisted role and deny super-admin operations without mutating the user

### Requirement: Every write declares one signed Actor transport

Each DAM write route SHALL declare exactly one canonical signed Actor transport in its contract: body Actor for body commands or query Actor for query commands. The Content adapter SHALL send the declared form and the DAM dependency SHALL validate the same value against the HMAC-covered request. A route SHALL not require a query Actor while its adapter only sends a body Actor.

#### Scenario: Media script relation uses body Actor
- **WHEN** Content calls the existing media-script PATCH through `dam-proxy`
- **THEN** the adapter sends `actor_id` in the signed body, the route uses the existing body Actor dependency, and a mismatched or missing Actor is rejected before resource mutation

### Requirement: All local Script writes replay through the existing receipt

Script create, update and delete SHALL reuse the existing `RequestReceipt` and safe-response mechanism. An identical completed idempotency request SHALL return the stored response without executing domain work; an incomplete receipt SHALL return the stable in-progress conflict; a payload conflict SHALL return the existing 409 contract. No second idempotency ledger or route-specific replay cache is allowed.

#### Scenario: Repeated Script command
- **WHEN** the same signed idempotency key is used to repeat a successful Script create, update or delete
- **THEN** the API returns the stored safe response, creates or changes no second resource and preserves the original status code

### Requirement: Storage failures preserve retry semantics and safe envelopes

The existing provider-neutral storage adapter SHALL map unavailable-client, signing and transient provider failures to one stable retryable storage error. Media/video preview and download routes SHALL return the documented 503 retryable envelope for that error. Every DAM error response, including unexpected exceptions, SHALL include `request_id`, `correlation_id` and `contract_version` metadata while omitting traceback, SQL, secrets, provider response text and storage keys.

#### Scenario: Presign is unavailable
- **WHEN** MinIO or the configured S3-compatible provider cannot create a preview or download URL
- **THEN** DAM returns a stable 503 retryable error with complete contract metadata and does not fabricate a URL or mark the resource successful

### Requirement: Worker external calls use recoverable task leases

AI tagging and folder download SHALL reuse their existing PostgreSQL task aggregates and SHALL claim work in a committed short transaction with a lease token and expiry. External provider or archive I/O SHALL execute outside the claim transaction. Completion and failure SHALL update only the active lease; expired work SHALL become eligible for one bounded recovery path. No Redis, new queue, duplicate task table or parallel worker state is allowed.

#### Scenario: Worker exits during provider I/O
- **WHEN** a worker claims AI tagging or folder download and exits before completion
- **THEN** another worker can reclaim only after lease expiry, the old worker cannot overwrite the recovered result, and the task remains observable with a stable retry/failure state

### Requirement: DAM logs never expose private object locations

Worker and request logs SHALL use the existing redaction helper for object references and SHALL record only stable error types/codes and correlation metadata. Raw storage keys, provider exception bodies and signed request payloads SHALL not be logged.

#### Scenario: Reconcile encounters a private object
- **WHEN** the upload reconcile worker logs a task or provider failure
- **THEN** the log contains a redacted object reference and stable error classification without the private storage key

### Requirement: DAM frontend distinguishes unavailable from empty and preserves server truth

Existing DAM pages SHALL retain explicit loading, empty, denied, unavailable and retry states. A failed media/video read SHALL not be converted to an empty array. A successful finished-video upload/confirm SHALL re-read the existing server list or use the documented response object, and shall not claim completion with a toast alone. Folder navigation SHALL preserve the real prefix hierarchy using existing API data; it shall not flatten every folder to a root node.

#### Scenario: Media read fails
- **WHEN** the DAM media or finished-video list returns 403, 5xx or a network failure
- **THEN** the page shows the corresponding unavailable/denied state and a retry action, while a real empty response remains the only source of an empty state

#### Scenario: Finished video is confirmed
- **WHEN** the existing upload and confirm commands succeed
- **THEN** the page reuses the existing list query and shows the server-persisted review status; it does not construct a parallel local record

### Requirement: Settings and provider configuration respect the existing role contract

The settings/provider configuration surface SHALL be rendered only for the existing `super_admin` role. Direct navigation by `workspace_admin` or `content_user` SHALL produce the existing denied state without rendering provider/API-key controls. Provider configuration SHALL use the existing Content API and model; `is_approved` SHALL not be presented as a second approval workflow unless the existing contract explicitly defines it as an availability flag.

#### Scenario: Non-super-admin opens settings directly
- **WHEN** a workspace admin or content user navigates directly to `/settings`
- **THEN** the page renders a denied state, does not expose API-key fields or provider mutation controls, and the backend remains fail-closed with 403

### Requirement: Acceptance credentials never ship in the login form

The production login page SHALL initialize email and password fields empty. Golden Seed and acceptance credentials SHALL exist only in the controlled seed/test environment and SHALL NOT be embedded in page source, browser storage, public frontend environment variables or hidden fields.

#### Scenario: Login page opens
- **WHEN** any user opens `/login`
- **THEN** the email and password inputs are empty and no acceptance credential is present in the rendered page or browser storage

### Requirement: Product import preserves partial-failure truth

The existing product import flow SHALL not report complete success when the follow-up Brand Kit operation fails. It SHALL expose the partial state and reuse the existing retry or reload path; it SHALL not silently swallow the error, fabricate a Brand Kit or introduce a second product/approval store.

#### Scenario: Brand Kit creation fails after product creation
- **WHEN** the product row is committed but the existing Brand Kit request fails
- **THEN** the UI reports the incomplete state and offers a retry/reload action without claiming that the full import completed

### Requirement: Deployment and acceptance evidence reflect the running environment

The deployment documentation and acceptance matrix SHALL distinguish Compose declarations from the currently running container. The frontend production runner SHALL run as a non-root user. A MinIO console port declared for local operations SHALL be verified after container recreation; an old running container without that mapping SHALL be recorded as environment drift, not as a code pass. Golden Seed verification SHALL require a clean or explicitly reset acceptance projection; a contaminated shared database SHALL remain blocked.

#### Scenario: Current container differs from Compose
- **WHEN** the running container does not expose a declared local port or uses a different runtime user
- **THEN** evidence records the actual container state and the next deployment task recreates/rechecks it before acceptance; no static Compose claim is treated as runtime proof

### Requirement: Signed Actor is the only DAM business principal

Every Content-to-DAM business request SHALL authenticate the Content service with HMAC and SHALL separately resolve the signed Actor from the canonical request. DAM SHALL re-read the Actor and Workspace capability projection before each command, and SHALL use the Actor UUID for owner checks, reviewer identity, created/updated fields and outbox audit. A service principal SHALL NOT receive an implicit administrator role or become a domain owner.

#### Scenario: HMAC command has no valid signed Actor
- **WHEN** a business command has a valid service signature but omits the Actor, names a disabled Actor, changes the Actor after signing or uses an Actor outside the target Workspace
- **THEN** DAM rejects the command before resource lookup or mutation and persists no zero-UUID owner or audit fact

#### Scenario: Authorized Actor writes a local resource
- **WHEN** a currently authorized Actor creates or changes media, video, script, proposal, upload or review state
- **THEN** existing owner and role rules run against that Actor and all resulting audit/outbox facts identify the same Actor

### Requirement: Content remains the IAM projection authority

DAM SHALL NOT expose HTTP commands that create, modify or disable User, Workspace or membership projections. Existing IAM mutation paths SHALL return `CONTENT_IAM_AUTHORITY`. A DAM Actor read SHALL be HMAC authenticated, Workspace-scoped and limited to the current projection. Projection apply/revoke SHALL remain in the Content-owned audited and idempotent ETL/synchronization boundary.

#### Scenario: Service attempts to mutate IAM through DAM
- **WHEN** a caller invokes a DAM actor create, update or delete endpoint even with a valid service HMAC
- **THEN** DAM rejects it with `CONTENT_IAM_AUTHORITY` and creates no User, Workspace or membership row

#### Scenario: Service reads an Actor projection
- **WHEN** Content requests an Actor within the signed target Workspace
- **THEN** DAM returns only the matching minimal active capability projection and does not select a membership from another Workspace

### Requirement: DAM HTTP and storage edges fail closed

DAM SHALL expose only provider-neutral S3-compatible upload policy, direct object upload and confirm. Vendor callback endpoints and invariant-false callback verifiers SHALL be removed. Production-mode startup SHALL reject default database/object-storage credentials. Local Compose SHALL bind published ports to loopback and SHALL be documented as local-only. CORS SHALL use an environment allowlist plus fixed methods and headers. Request body limits SHALL cover streamed and chunked bodies. Unhandled exception logs SHALL omit traceback, request payload, secret, signature, object key and exception text.

#### Scenario: Chunked request exceeds the configured limit
- **WHEN** a request without a trusted Content-Length streams more than `REQUEST_BODY_MAX_BYTES`
- **THEN** DAM stops reading, returns stable 413 and does not invoke authentication or domain logic

#### Scenario: Unsupported storage enhancement is requested
- **WHEN** the configured S3-compatible provider lacks video snapshot processing
- **THEN** DAM reports the optional capability as unavailable and does not fabricate a snapshot, callback success or durable download URL

#### Scenario: Multipart upload completes
- **WHEN** a worker uploads an archive through the shared multipart adapter
- **THEN** the adapter returns provider-neutral object identity, ETag and size; a short-lived download URL is generated only by the dedicated resolve path

The following findings are implementation requirements for the active change. They are not release-gate work and must be proven with the existing real API, PostgreSQL, Compose, MinIO and Chromium paths.

### Requirement: DAM frontend operations are actionable and contract-shaped

Existing DAM pages SHALL call the existing `damService`/Content proxy for create, capture-state, review, delete, upload, download and status actions. A visible action SHALL either execute the documented API command or be removed/disabled with an explicit unsupported state. Media relations SHALL use `script_submission_ids`; finished-video views SHALL use `review_status` and `availability`, and downloads SHALL call the dedicated `/{video_id}/download` path without `as unknown` DTO bypasses.

#### Scenario: Real page action
- **WHEN** an authorized user creates, reviews, deletes or downloads a DAM resource
- **THEN** the page sends the corresponding real request and renders the response; a failed request never displays simulated success

#### Scenario: Unsupported page command is absent
- **WHEN** the current Content proxy and DAM contract do not define a folder-create or batch-download command
- **THEN** the DAM page does not render a clickable command or claim that the operation succeeded

### Requirement: Migration downgrade preserves source relations

Migration 011 downgrade SHALL either preserve DAM-local source relations without violating nullable legacy columns or fail closed before mutation with a documented, deterministic refusal. Upgrade, repeat upgrade and downgrade checks SHALL cover both Content and DAM source relations.

#### Scenario: DAM relation exists during downgrade
- **WHEN** a database contains a `source_domain=dam` media-script relation and downgrade to 010 is requested
- **THEN** the operation follows the documented protection policy and never partially rewrites or loses the relation

### Requirement: Outbox delivery does not hold a database transaction over HTTP

The existing integration outbox SHALL claim and commit a lease in a short transaction, perform Content HTTP delivery outside that transaction, and conditionally update the original row using its `lease_token`. HTTP 429/408/5xx/network failures SHALL remain retryable classifications; permanent 4xx SHALL become terminal/dead without collapsing to a boolean.

#### Scenario: Slow or failed Content delivery
- **WHEN** Content is slow, unavailable or returns a classified error
- **THEN** no database transaction remains open during the HTTP call, and only the worker holding the lease may write the resulting retry or terminal state

### Requirement: Worker health and OpenAPI parity are source-verifiable

`dam-worker` and `dam-folder-worker` SHALL expose a reproducible readiness/heartbeat health signal based on existing PostgreSQL task facts or readiness files. OpenAPI/provider parity evidence SHALL compare a fresh current-source runtime export with the live service at object level; a host-versus-stale-image diff SHALL remain historical and SHALL NOT be reported as current contract drift.

#### Scenario: Worker stops or source changes
- **WHEN** a worker stops, its readiness becomes stale, or the current source is rebuilt
- **THEN** Compose health/readiness reflects the worker state and parity evidence identifies the exact source/runtime pair used for comparison


### Requirement: Compose real-mode worker uses the target database and fresh readiness
The local real-mode deployment SHALL build the existing independent `content-worker` image from the repository, connect it to the same Compose PostgreSQL service and database as `content-api`, expose the existing shared readiness file with a fresh worker instance identity, and start `content-api` only after worker health/readiness succeeds. The API SHALL retain fail-closed real-mode preflight and SHALL NOT accept a stale file or compat fallback.

#### Scenario: Host database variables are present
- **WHEN** Compose starts `content-api` and `content-worker` while the host shell contains another `DATABASE_URL`
- **THEN** both services use the explicit Compose PostgreSQL URL and the worker writes fresh readiness before the API starts

#### Scenario: Worker is unavailable
- **WHEN** the independent worker is stopped or its readiness is stale
- **THEN** the API does not start real mode and no compatibility success is reported

### Requirement: Write Actor, receipt and tag responses are one contract
DAM write commands SHALL resolve the signed Actor from canonical HMAC-covered body/query data. D-01 and upload commands SHALL accept the body Actor assertion while the Content adapter includes the same Actor in the signed query during rollout. The existing RequestReceipt SHALL commit with the request transaction, return a stored safe response on identical replay, and map concurrent conflicts to stable 401/409 errors. Tag dimension and option detail/mutation responses SHALL use the existing `contract_ok` envelope.

#### Scenario: D-01 body Actor is accepted
- **WHEN** Content submits a signed D-01 request with a body Actor and matching canonical actor query
- **THEN** DAM rechecks the Actor capability and creates the ReviewTask with that Actor audit identity

#### Scenario: Receipt replay is bounded
- **WHEN** the same nonce or idempotency key is received again
- **THEN** DAM rejects nonce replay, returns the stored safe response for an identical completed command, and returns a stable conflict for an incomplete receipt without repeating domain work

#### Scenario: Tag responses remain serializable
- **WHEN** a tag dimension or option is read or changed
- **THEN** the response uses `data` plus `meta.contract_version=dam-content.v1`, and committed values match the response

### Requirement: Content projection compatibility

Historical Content prediction projections MAY contain legacy status values. The public Creation response MUST normalize unknown values to the stable `failed` projection and retain a safe error message; one malformed historical row MUST NOT make a paginated collection return 500.

#### Scenario: Legacy prediction row is listed
- **WHEN** a paginated Creation list includes a historical prediction with an unknown status
- **THEN** the API returns 200 and projects that prediction as `failed` without changing the stored row

### Requirement: Resource authorization before provider work

Knowledge, topic, DAM proxy, and provider-backed commands MUST verify offer/workspace access before loading context, invoking a provider, or persisting output. Cross-workspace requests MUST return the existing 403 contract with zero provider calls and zero domain writes.

#### Scenario: Cross-workspace provider request
- **WHEN** an authenticated account submits KB QA or Topic Studio data for an offer outside its Workspace
- **THEN** the API returns 403 before context/provider access and persists no result
### Requirement: 13.8 current-source debt closure

The DAM browser surface SHALL use the existing Content proxy and DAM service for local script commands, media deletion, script-submission relations, finished-video review/availability and dedicated downloads. Migration 011 SHALL refuse downgrade before mutation when DAM-local source relations exist. Outbox delivery SHALL claim in a committed short transaction, call Content outside the transaction, and conditionally update by lease token with retryable 429/408/5xx/network and terminal permanent 4xx classes. Both DAM workers SHALL expose a readiness heartbeat consumed by Compose healthchecks. Current-source live and static OpenAPI objects SHALL be compared after fresh runtime startup; stale-image metadata differences are historical evidence only.

#### Scenario: Current-source debt is verified
- **WHEN** the DAM change is validated against current source, migration, worker, OpenAPI and Compose evidence
- **THEN** each listed behavior is either backed by real evidence or remains explicitly incomplete, with no static or mock result promoted to runtime acceptance

### Requirement: Governed DAM visual execution and leased tasks
Content SHALL execute DAM visual tagging only through its existing HMAC integration route and a single explicit active asset_tagging/vision_llm scene. Workspace and Actor binding and an active Workspace provider grant SHALL be checked before provider I/O; no implicit default or text fallback is permitted. DAM SHALL retain UploadTask, MediaTag and its worker, and SHALL send a bounded JPEG input through ContentGateway without a provider secret. Source video frames SHALL use the existing generic media toolchain. Free visual tags SHALL remain observable in media projections with nullable taxonomy dimensions and folder_name SHALL preserve the folder path.

#### Scenario: Scene or authorization is unavailable
- **WHEN** a bound DAM Actor requests visual tagging without an active scene or Workspace grant
- **THEN** Content rejects the request before any provider call and DAM retains an observable failed task

#### Scenario: A worker returns after its lease expired
- **WHEN** another worker claims an expired UploadTask or FolderDownloadTask
- **THEN** the old token cannot write tags or terminal state; only the unexpired owner can commit

#### Scenario: Folder I/O is slow
- **WHEN** a folder worker downloads, archives or uploads objects
- **THEN** it holds no database transaction and renews only the existing task lease in short transactions

#### Scenario: Partial product creation
- **WHEN** the product and knowledge are committed but Brand Kit creation fails
- **THEN** the page reports partial completion and retries Brand Kit using the saved product identifier

#### Scenario: Sensitive settings or list failures
- **WHEN** a non-super-admin opens settings or a DAM collection request fails
- **THEN** sensitive configuration forms are absent and global configuration is not requested; failed collections show error/retry instead of empty success
