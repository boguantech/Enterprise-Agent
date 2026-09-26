## ADDED Requirements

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

### Requirement: Content imports bindings from one strict audited manifest
In every environment, Content SHALL treat `content-dam-bindings.v1` as one-time ETL through its existing management CLI and application service. The CLI SHALL default to dry-run, require explicit local User/Workspace and DAM Actor/Workspace UUIDs, authorize an active global-admin actor before apply, and apply the batch atomically. Import SHALL NOT compute, require or persist a manifest hash or accept `expected_sha256`. The database binding projection SHALL be the sole runtime source of truth; manifest availability SHALL NOT gate runtime requests after import. Directional HMAC keys and object-storage credentials SHALL remain required service runtime configuration.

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
- **WHEN** approval, media, video or reconciliation code needs a DAM operation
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
Content SHALL create or return one existing `scope_type=workspace` Asset per local Workspace and DAM MediaFile, SHALL use `scope_id` as its local Workspace ownership fact, SHALL store only stable source identity/version/availability/tag snapshot, and SHALL resolve short-lived access server-side.

#### Scenario: User references a DAM image
- **WHEN** D-04 confirms that an available MediaFile belongs to the bound DAM Workspace
- **THEN** Content idempotently creates or returns an Asset and initializes existing Content tags from the source snapshot

#### Scenario: User previews a DAM Asset
- **WHEN** an authorized user requests preview or download
- **THEN** Content resolves D-05 server-side and does not persist the returned URL in durable Asset fields or logs

#### Scenario: Source tags or availability change
- **WHEN** a valid lifecycle event or reconciliation result reports a newer DAM resource version
- **THEN** Content updates the source snapshot/availability, preserves user-edited Content tags, blocks unavailable active use, and retains historical approved/sent facts

### Requirement: DAM video creates a new single-source PublishingJob
Content SHALL use the existing PublishingService to create a new confirmed video PublishingJob from exactly one approved available DAM FinishedVideo and SHALL preserve the original script PublishingJob unchanged.

#### Scenario: User selects a valid finished video
- **WHEN** D-07 confirms same Workspace, approved and available video state and a confirmed source script job
- **THEN** Content creates a new video job freezing the DAM video, source script, ReviewTask and source version/hash without a third approval

#### Scenario: Video is invalid or changes before execution
- **WHEN** a video is cross-Workspace, unapproved, unavailable, multiple, or fails execution preflight
- **THEN** Content rejects or blocks the new execution without modifying the script job or simulating draft success

### Requirement: Content frontend reuses existing API and components
Content SHALL add DAM media, review and video interactions through `contentApi` or existing `frontend/src/lib/api/*` modules and existing Asset/review/publish components.

#### Scenario: New Content DAM UI is implemented
- **WHEN** the media picker, DAM approval states or finished-video selector is rendered
- **THEN** no page-level native fetch, second axios client, duplicate asset/publish page, inline mock or failed-request simulated success is introduced

#### Scenario: Independent DAM request client still exists
- **WHEN** the repository retains `damApi` for independent DAM-owned pages
- **THEN** no Content page or Content API helper imports it, and Content users see business terms rather than HMAC, remote IDs or the DAM acronym

### Requirement: Content verification remains evidence-scoped
Content SHALL provide local unit, migration, contract-consumer, authorization and frontend tests, while SHALL report real DAM provider and end-to-end verification separately until the DAM team supplies contract-compliant endpoints.

#### Scenario: Content local verification passes
- **WHEN** tests using deterministic contract stubs pass
- **THEN** the change records Content implementation readiness but does not claim real DAM integration or production completion

#### Scenario: Real provider is available
- **WHEN** DAM supplies its OpenAPI, HMAC vector, D-01 through D-08 and a two-Workspace environment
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
Content SHALL extend the existing `/admin/users`, `adminApi`, account APIs and Workspace APIs for shared account/Workspace administration, SHALL keep the browser on `contentApi`, and SHALL consume DAM authoritative identity projections only through the existing single DAM contract adapter. Content SHALL expose only the fixed roles `super_admin`, `workspace_admin`, and `content_user`; a `normal_user` or account with `content_enabled=false` SHALL be denied Content-domain access. Custom permission packages or Workspace-local role templates are outside this phase and SHALL NOT be introduced by this change.

#### Scenario: Platform global admin opens unified management
- **WHEN** a platform global administrator opens the existing account and Workspace management surface
- **THEN** Content returns local account/Workspace, verified binding, fixed Content role, `content_enabled`, safe DAM role, domain enablement and per-domain credential status without exposing secrets

#### Scenario: Workspace admin opens unified management
- **WHEN** a Content admin who is not a platform global administrator requests platform-wide account, Workspace, binding or DAM identity data
- **THEN** Content returns 403 and does not disclose another Workspace or remote identity existence

#### Scenario: DAM IAM provider is unavailable
- **WHEN** the unified surface cannot read or mutate DAM authoritative membership or credential state
- **THEN** Content shows an actionable unavailable/pending state, preserves local facts and does not fabricate a remote success or use `damApi` from the browser

### Requirement: Content keeps roles and credentials domain-specific
Content SHALL keep fixed Content roles `super_admin|workspace_admin|content_user`, `content_enabled`, platform global admin and DAM `dam_role` as separate authorization facts, SHALL NOT use `normal_user` or legacy DAM `content_role` to grant Content privileges, and SHALL keep Content and DAM credential invitation/reset lifecycles separate. Custom permission packages/templates are deferred and must not be inferred from existing `is_admin`.

#### Scenario: Legacy DAM role attempts Content elevation
- **WHEN** a DAM projection contains `content_role=content_admin` without an authorized Content role change
- **THEN** Content preserves the existing local role and denies any implicit admin or global-admin elevation

#### Scenario: Workspace admin assigns a fixed Content role
- **WHEN** a Workspace administrator assigns `content_user` or `workspace_admin` to an account in the same Workspace
- **THEN** Content applies only that fixed role, rejects `super_admin` assignment or cross-Workspace changes, and does not create a custom permission template

#### Scenario: Normal user has no Content domain access
- **WHEN** an authenticated `normal_user` or account with `content_enabled=false` calls a Content business or management endpoint
- **THEN** Content returns 403 without listing Content data, users, settings or remote identity facts

#### Scenario: Administrator manages domain credentials
- **WHEN** a platform global administrator triggers invitation or reset from unified management
- **THEN** Content invokes only the selected domain's existing credential flow/provider, never copies plaintext password/hash/token, and returns only a safe activation state

### Requirement: Content platform settings require platform global admin
Content SHALL require the existing platform global-admin guard for the retained Settings product contract, SHALL expose only `persona_ai_enabled` and `prediction_profile` through global defaults and Workspace override DTOs, and SHALL expose no settings or secret metadata to Workspace administrators, content users or Content-disabled accounts.

#### Scenario: Workspace admin reads or writes platform settings
- **WHEN** an active Content Workspace admin calls a retained Settings endpoint
- **THEN** Content returns 403 without disclosing whether a setting, Provider or secret exists

#### Scenario: Platform global admin manages platform settings
- **WHEN** a platform global administrator reads or updates a valid prediction default or an explicitly selected Workspace override
- **THEN** Content returns only the two business fields plus effective/source metadata and records the existing safe audit facts

### Requirement: Workspace prediction overrides are frozen and super-admin maintained
Content SHALL keep the existing avatar-menu-only `/settings` page and SHALL allow only a `super_admin` who explicitly selected the current Workspace to read, write or delete that Workspace's `persona_ai_enabled` and `prediction_profile` override. The old Workspace model/API Key, Agent, simulation, business-rule, data-parameter and quota product contract is superseded and SHALL NOT be implemented, stored in this DTO or silently merged.

#### Scenario: Super admin manages selected Workspace prediction override
- **WHEN** a platform global administrator selects Workspace A and opens prediction settings in `/settings`
- **THEN** Content reads or updates only Workspace A's two business fields and returns `effective`, `source` and the safe override projection

#### Scenario: Workspace admin or ordinary user accesses prediction settings
- **WHEN** a Workspace administrator, ordinary user or Content-disabled account reads or writes prediction settings, including after a stale or forged Workspace selector
- **THEN** Content returns 403 without disclosing settings, Provider endpoint, secret existence or another Workspace's data

#### Scenario: Workspace selector does not match the path
- **WHEN** a super admin presents a stale, missing or forged Workspace selector
- **THEN** Content returns 403 and does not read, update or clear the target override

#### Scenario: Superseded fields are rejected
- **WHEN** any caller submits Provider/API Key, Agent, Oransim, business-rule, data-parameter, quota or unknown fields to a prediction settings endpoint
- **THEN** Content returns 422 for the whole request and persists no partial override

### Requirement: Guest access and production API documentation are removed
Content SHALL remove Guest routes, Portal, long-lived `od_guest` cookies, middleware allowlists, service, model/table and OpenAPI entries under `[W1-GUEST-CLEANUP]`. Content SHALL disable `/docs`, `/redoc` and `/openapi.json` in production and exclude static OpenAPI artifacts from production images under `[W1-PROD-DOCS]`, while development/test retain documentation capability.

#### Scenario: Stored Guest cookie is presented after cleanup
- **WHEN** a client presents any legacy `od_guest` cookie to an API or the former Guest Portal
- **THEN** Content returns 401, expires the Cookie and does not execute a downstream business handler

#### Scenario: Guest cleanup migration runs
- **WHEN** the cleanup migration upgrades a database containing Guest credentials or access facts
- **THEN** the Guest table/data is removed and a schema/data reread finds no remaining Guest authentication chain

#### Scenario: Production documentation endpoints are probed
- **WHEN** the application runs with `ENVIRONMENT=production`
- **THEN** `/docs`, `/redoc` and `/openapi.json` are unavailable and no static OpenAPI contract is present in the production image

#### Scenario: Development and test documentation endpoints are probed
- **WHEN** the application runs with `ENVIRONMENT=development` or `test`
- **THEN** `/docs`, `/redoc` and `/openapi.json` remain available for controlled engineering verification
