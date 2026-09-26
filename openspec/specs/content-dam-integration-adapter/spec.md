# Content DAM Integration Adapter

## Purpose

Define Content-owned DAM identity binding, contract adapter, approval/media/video integration, unified Content administration, platform settings authorization, and evidence boundaries while reusing existing Content aggregates and request layers.

## Requirements

### Requirement: Content owns minimal verified DAM identity bindings
Content SHALL preserve its existing cookie login and local User/Workspace primary keys, SHALL maintain unique nullable DAM Actor and Workspace UUID projections with enabled and verified-at state on those existing objects, and SHALL use DAM authoritative IDs only in cross-domain paths and signed payloads.

#### Scenario: Bound user performs a DAM action
- **WHEN** an authorized Content user and Workspace have active unique DAM IAM bindings
- **THEN** Content signs the request with the bound DAM Actor and Workspace IDs while retaining the local IDs for Content audit and business relations

#### Scenario: Binding is missing or ambiguous
- **WHEN** the User or Workspace binding is absent, duplicate, disabled, or unverified
- **THEN** Content rejects the real-mode DAM action before queuing or sending it and does not infer an ID from email or name

#### Scenario: Binding is revoked after queuing
- **WHEN** a DAM TaskRun reaches execution after its User or Workspace binding was disabled, changed, or no longer matches the local User Workspace
- **THEN** Content fails the task closed without sending the command, confirming the business action, or falling back to compatibility

### Requirement: Content writes DAM identity projections synchronously and keeps the manifest as an audited reconciliation path
Content SHALL treat the database binding/capability projection as the sole runtime source of truth and SHALL write DAM authorizations to it synchronously through the existing projection service when an account is created or changed in the Content domain — no offline import step SHALL be required for an account to become usable. The existing `content-dam-bindings.v1` management CLI and application service SHALL remain available as an audited one-time reconciliation path: it defaults to dry-run, requires explicit local User/Workspace and DAM Actor/Workspace UUIDs, authorizes an active global-admin actor before apply, and applies the batch atomically. Import SHALL NOT compute, require or persist a manifest hash or accept `expected_sha256`. Projection SHALL NOT introduce cross-schema foreign keys, and manifest availability SHALL NOT gate runtime requests. Directional HMAC keys and object-storage credentials SHALL remain required service runtime configuration.

#### Scenario: Valid binding manifest is applied
- **WHEN** every row is schema-valid, unique, verified, belongs to the stated active local Workspace, and has no database conflict
- **THEN** Content atomically applies all mappings and records a safe ContentAuditRecord containing actor, schema version, counts and result without email, names or full manifest data

#### Scenario: Manifest contains a guessed or conflicting mapping
- **WHEN** a manifest uses unknown fields, omits explicit UUIDs, repeats local or remote identities, mismatches User Workspace, or attempts to replace a different existing remote UUID
- **THEN** Content rejects the entire batch with zero binding writes and records a safe conflict audit without attempting email/name matching

#### Scenario: Exact manifest is replayed
- **WHEN** an operator reapplies the same mappings and verification state, including a differently formatted JSON manifest
- **THEN** Content returns an idempotent result, preserves the existing bindings and records no duplicate business effect

#### Scenario: Imported manifest is no longer present
- **WHEN** runtime authorization resolves an imported binding after the ETL input has been removed
- **THEN** Content reads the current enabled and verified database projection and requires no manifest file or external digest

### Requirement: Content uses one DAM contract adapter
All Content calls to DAM SHALL use one typed, injectable contract adapter that implements `dam-content.v1` envelopes, RFC 8785 hashing, HMAC signing, nonce, correlation, idempotency, timeout and safe error mapping.

#### Scenario: Application service calls DAM
- **WHEN** approval, media, video, identity administration or reconciliation code needs a DAM operation
- **THEN** it invokes the shared adapter method and does not construct independent HTTP headers, signatures, DTO aliases or retry rules

#### Scenario: Contract response is unknown
- **WHEN** DAM returns an unknown contract version, state, field shape or unsafe response
- **THEN** the adapter fails closed with a stable Content business error and does not synthesize a successful result

### Requirement: Incoming DAM events are authenticated and idempotent
Content SHALL upgrade the existing approval callback and add the lifecycle receiver required by contract 22, verifying DAM HMAC, timestamp, nonce, event ID, DAM Workspace binding, local object ownership and monotonic version before changing business state.

#### Scenario: Valid approval event
- **WHEN** DAM sends a valid signed callback whose job, ReviewTask, Workspace and snapshot hash match the stored pending PublishingJob
- **THEN** Content applies confirmed or rejected exactly once and records the safe signed Actor audit

#### Scenario: Replay, mismatch or stale event
- **WHEN** a nonce/event is replayed, a Workspace/hash/object does not match, or the event version is stale
- **THEN** Content rejects it or returns idempotent stale success as defined by contract without reversing or duplicating business state

### Requirement: Content approval submission reuses PublishingJob and TaskRun
In real mode Content SHALL create one immutable pending PublishingJob and one unique DAM review TaskRun in the same transaction, and SHALL never use compatibility approval after a real submission failure.

#### Scenario: User confirms a submission
- **WHEN** an authorized bound user confirms a script or non-script review-list item in real mode
- **THEN** Content stores the canonical payload snapshot/hash, sets review queued and approval pending, and queues one `dam.review.submit` TaskRun with the stable contract idempotency key

#### Scenario: DAM submission fails
- **WHEN** D-01 times out or returns a retryable failure
- **THEN** Content preserves pending/failed retry facts, prevents draft execution, and does not mark the job confirmed

#### Scenario: Same job has another hash
- **WHEN** any callback, retry or internal action presents a different hash for the same PublishingJob ID
- **THEN** Content returns a snapshot conflict and requires a new PublishingJob for resubmission

#### Scenario: Compatibility mode remains selected
- **WHEN** the temporary global mode is explicitly `compat`
- **THEN** Content reuses the existing channel-free compatibility approval behavior and does not call DAM, while real-mode tasks and failures never enter that branch

### Requirement: DAM media is represented by the existing Asset aggregate
Content SHALL create or return one existing `scope_type=workspace` Asset per local Workspace and DAM MediaFile, SHALL use `scope_id` as its local Workspace ownership fact, SHALL store only stable source identity/version/availability, SHALL NOT persist any copy of DAM tags or tag snapshots, and SHALL resolve short-lived access server-side. DAM tags remain DAM-owned; Content tags are produced by Content's own tagging pipeline.

#### Scenario: User references a DAM image
- **WHEN** D-04 confirms that an available MediaFile belongs to the bound DAM Workspace
- **THEN** Content idempotently creates or returns an Asset whose source metadata records identity/version/availability only, and produces Content tags through the existing Content tagging pipeline without copying DAM tags

#### Scenario: User previews a DAM Asset
- **WHEN** an authorized user requests preview or download
- **THEN** Content resolves D-05 server-side and does not persist the returned URL in durable Asset fields or logs

#### Scenario: Source availability changes
- **WHEN** a valid lifecycle event or reconciliation result reports a newer DAM resource version
- **THEN** Content updates the source identity/version/availability, leaves Content-owned tags untouched, blocks unavailable active use, and retains historical approved/sent facts

### Requirement: DAM video creates a new single-source PublishingJob
Content SHALL use the existing PublishingService to create a new confirmed video PublishingJob from exactly one approved available DAM FinishedVideo and SHALL preserve the original script PublishingJob unchanged.

#### Scenario: User selects a valid finished video
- **WHEN** D-07 confirms same Workspace, approved and available video state and a confirmed source script job
- **THEN** Content creates a new video job freezing the DAM video, source script, ReviewTask and source version/hash without a third approval

#### Scenario: Video is invalid or changes before execution
- **WHEN** a video is cross-Workspace, unapproved, unavailable, multiple, or fails execution preflight
- **THEN** Content rejects or blocks the new execution without modifying the script job or simulating draft success

### Requirement: Content frontend reuses existing API and components
Content SHALL add DAM media, review, video and unified administration interactions through `contentApi` or existing `frontend/src/lib/api/*` modules and existing Asset/review/publish/admin components.

#### Scenario: New Content DAM UI is implemented
- **WHEN** the media picker, DAM approval states, finished-video selector or unified account projection is rendered
- **THEN** no page-level native fetch, second axios client, duplicate asset/publish/admin page, inline mock or failed-request simulated success is introduced

#### Scenario: Independent DAM request client still exists
- **WHEN** the repository retains `damApi` for independent DAM-owned pages
- **THEN** no Content page or Content API helper imports it, and Content users see business terms rather than HMAC, remote IDs or the DAM acronym

### Requirement: Content verification remains evidence-scoped
Content SHALL provide local unit, migration, contract-consumer, authorization and frontend tests, while SHALL report real DAM provider and end-to-end verification separately until the DAM team supplies contract-compliant endpoints.

#### Scenario: Content local verification passes
- **WHEN** tests using deterministic contract stubs pass
- **THEN** the change records Content implementation readiness but does not claim real DAM integration or production completion

#### Scenario: Real provider is available
- **WHEN** DAM supplies its OpenAPI, HMAC vector, D-01 through D-08, IAM management provider and a two-Workspace environment
- **THEN** Content runs provider contract, real PostgreSQL/container and browser evidence before umbrella Gate can pass

### Requirement: Real preflight recognizes the existing independent worker
Content SHALL keep the existing independent `content-worker` as the production TaskRun executor, SHALL validate fresh worker readiness rather than requiring the API process to embed a worker, and SHALL use only `DAM_CONTRACT_PROBE_VERIFIED` as the contract probe configuration fact.

#### Scenario: Independent worker is ready
- **WHEN** real configuration is otherwise complete and the shared readiness evidence has a fresh heartbeat and worker instance
- **THEN** API real preflight accepts the worker prerequisite while the API remains `CONTENT_API_EMBEDDED_WORKER=false`

#### Scenario: Worker readiness is missing or stale
- **WHEN** the independent worker is stopped, its heartbeat is stale, or only an old readiness file remains
- **THEN** Content rejects new real submissions without enabling an embedded fallback or switching to compat

#### Scenario: Contract probe configuration is rendered
- **WHEN** Docker, API and worker configuration are generated
- **THEN** they expose `DAM_CONTRACT_PROBE_VERIFIED` consistently and no `DAM_CONTRACT_PROBE_OK` alias is accepted

### Requirement: Real approval decisions cannot use legacy local actions
Content SHALL reject legacy confirm and reject actions for a PublishingJob whose immutable snapshot identifies `review_mode=dam_real`; only an authenticated, idempotent C-01 event may set the real approval terminal state.

#### Scenario: Content user confirms or rejects a real job
- **WHEN** an authorized Content user calls either legacy action for a `dam_real` job
- **THEN** Content returns HTTP 409 with stable business-readable detail, preserves the job state and does not enqueue platform execution

#### Scenario: Compatibility job uses the existing action
- **WHEN** an eligible delivered compat job is confirmed or rejected
- **THEN** the existing behavior remains available and does not call the DAM receiver

### Requirement: Production MCP reuses Content token authentication
Content SHALL require an existing revocable McpToken for both MCP transports in production, SHALL keep explicit open access limited to non-production bootstrap, and SHALL NOT introduce a second MCP credential store.

#### Scenario: MCP request has no valid token
- **WHEN** a production Streamable HTTP or SSE request omits the token, presents an invalid token, or presents a revoked token
- **THEN** Content returns 401 without initializing a session or leaking credential details

#### Scenario: MCP request has a valid token
- **WHEN** a valid existing McpToken initializes either transport
- **THEN** Content returns the normal protocol response and updates the existing token usage audit fact

### Requirement: Content security events are structured without claiming external alerts
Content SHALL emit safe structured events for DAM operations and security failures using stable operation, contract version, Workspace hash, result, latency, retry classification and event-type fields, while real alert rules and notifications SHALL remain externally blocked until a target monitoring stack exists.

#### Scenario: DAM operation succeeds or fails
- **WHEN** the adapter receives success, contract error, transport error, replay, signature, cross-tenant, drift or backlog facts
- **THEN** a testable structured event is emitted without raw UUID, secret, nonce, short-lived URL or full payload

#### Scenario: No monitoring stack is configured
- **WHEN** Content logs are available but alert thresholds, rules and notification routes have not been installed in the target platform
- **THEN** Content may claim structured event readiness but MUST report production alerting as `[B-OBS]` blocked

### Requirement: Content reuses its existing unified account and Workspace administration surface
Content SHALL extend the existing `/admin/users`, `adminApi`, account APIs and Workspace APIs for shared account/Workspace administration, SHALL keep the browser on `contentApi`, and SHALL consume DAM authoritative identity projections only through the existing single DAM contract adapter. Content SHALL expose only the fixed roles `super_admin`, `workspace_admin`, `content_user` and the explicit non-Content value `none`; effective Content access SHALL be derived from `content_role != 'none'` **and** an enabled Content domain grant for the Workspace, and an identity with `content_role='none'` or a Workspace whose Content domain is not sold SHALL be denied Content-domain access. Custom permission packages or Workspace-local role templates are outside this phase and SHALL NOT be introduced by this change.

#### Scenario: Platform global admin opens unified management
- **WHEN** a platform global administrator opens the existing account and Workspace management surface
- **THEN** Content returns local account/Workspace, verified binding, Content role (or the explicit `none`), safe DAM role, domain form, Workspace domain enablement and per-domain credential status without exposing secrets

#### Scenario: Workspace admin opens unified management
- **WHEN** a Content admin who is not a platform global administrator requests platform-wide account, Workspace, binding or DAM identity data
- **THEN** Content returns 403 and does not disclose another Workspace or remote identity existence

#### Scenario: DAM IAM provider is unavailable
- **WHEN** the unified surface cannot read or mutate DAM authoritative membership or credential state
- **THEN** Content shows an actionable unavailable/pending state, preserves local facts and does not fabricate a remote success or use `damApi` from the browser

### Requirement: Content keeps roles and credentials domain-specific
Content SHALL keep fixed Content roles `super_admin|workspace_admin|content_user` (plus the explicit non-Content value `none`), Workspace domain grants, platform global admin and DAM `dam_role` as separate authorization facts, SHALL NOT use `normal_user` or legacy DAM `content_role` to grant Content privileges, and SHALL keep Content and DAM credential invitation/reset lifecycles separate. Custom permission packages/templates are deferred and must not be inferred from existing `is_admin`.

#### Scenario: Legacy DAM role attempts Content elevation
- **WHEN** a DAM projection contains `content_role=content_admin` without an authorized Content role change
- **THEN** Content preserves the existing local role and denies any implicit admin or global-admin elevation

#### Scenario: Workspace admin assigns a fixed Content role
- **WHEN** a Workspace administrator assigns `content_user` or `workspace_admin` to an account in the same Workspace
- **THEN** Content applies only that fixed role, rejects `super_admin` assignment or cross-Workspace changes, and does not create a custom permission template

#### Scenario: Identity without Content domain access
- **WHEN** an authenticated identity whose `content_role='none'`, or any role in a Workspace whose Content domain grant is disabled, calls a Content business or management endpoint
- **THEN** Content returns 403 without listing Content data, users, settings or remote identity facts

#### Scenario: Administrator manages domain credentials
- **WHEN** a platform global administrator triggers invitation or reset from unified management
- **THEN** Content invokes only the selected domain's existing credential flow/provider, never copies plaintext password/hash/token, and returns only a safe activation state

### Requirement: Content platform settings require platform global admin
Content SHALL classify deployment secrets, platform settings and Workspace selections, SHALL require the existing platform global-admin guard for platform Provider/model, MCP token, logs, media capability and integration configuration, and SHALL expose no secret CRUD to Workspace administrators.

#### Scenario: Workspace admin reads or writes platform settings
- **WHEN** an active Content Workspace admin calls a platform-level settings endpoint
- **THEN** Content returns 403 without disclosing Provider endpoint credentials, model secrets, MCP tokens, logs or integration configuration

#### Scenario: Platform global admin manages platform settings
- **WHEN** a platform global administrator reads or updates a valid platform setting
- **THEN** Content reuses the existing setting/admin service, returns a redacted projection and records the existing safe audit facts

### Requirement: Workspace model settings are isolated and super-admin maintained
Content SHALL add a separate “模型设置” Tab inside the existing avatar-menu-only `/settings` page, reusing its SWR/request state and existing LLM/Oransim/scene-routing, capability preset and quota mechanisms where they express the required scope. Only a platform global administrator who has explicitly selected the current Workspace MAY read or write that Workspace's model/API Key, Agent, simulation, business-rule and data parameters, including quota read/allocation policy. Tenant API Keys SHALL be stored as application-encrypted ciphertext with version and redacted status in the existing Content persistence boundary, using a deployment master key supplied by the secret store; plaintext SHALL never appear in ordinary DTOs, logs, TaskRuns, browser DOM or DAM contracts. Workspace administrators and ordinary users SHALL not see the Tab and SHALL receive 403 without disclosure; the selected values and secret references SHALL never cross Workspace boundaries.

#### Scenario: Super admin manages selected Workspace model settings
- **WHEN** a platform global administrator selects Workspace A and opens the “模型设置” Tab in `/settings`
- **THEN** Content reads or updates only Workspace A's model/API Key, Agent, simulation, business-rule and data parameters through existing services, returning redacted projections and never exposing raw secret values

#### Scenario: Workspace admin or ordinary user accesses model settings
- **WHEN** a Workspace administrator or ordinary user reads or writes model settings, including after a stale or forged Workspace selector
- **THEN** Content returns 403 without disclosing settings, Provider endpoint, secret existence or another Workspace's data

#### Scenario: Existing models cannot prove Workspace scope
- **WHEN** an LLM, scene, capability preset or simulation parameter cannot be tied to the selected Workspace using existing facts
- **THEN** Content fails closed and requires a contract decision instead of creating a generic settings table or guessing from a global default

#### Scenario: Tenant API Key is protected
- **WHEN** a platform global administrator creates, rotates, validates or reads the redacted status of Workspace A's model API Key
- **THEN** Content encrypts it before persistence, decrypts only in the server-side runtime for Workspace A, returns only masked status, and rejects missing/old master-key versions or Workspace B access without disclosing the key
