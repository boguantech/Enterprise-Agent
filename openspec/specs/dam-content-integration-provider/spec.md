# DAM–Content Integration Provider

## Purpose

定义 DAM 作为素材、DAM 本地脚本/提案、审核和成片域的实现，与 Content 通过版本化 `dam-content.v1` 合同交互。Content 负责统一用户、Workspace、HttpOnly Cookie 和 RBAC；浏览器仅经 Content `dam-proxy` 访问 DAM，服务 HMAC、Workspace 隔离和跨域快照保持边界清晰。

## Requirements

### Requirement: Content IAM is authoritative and DAM consumes capability projection

In every environment, binding manifests SHALL be one-time ETL inputs and SHALL NOT require, compute or persist a manifest hash or accept `expected_sha256`. The database binding and capability projections SHALL be the sole runtime source of truth; removal of an imported manifest SHALL NOT block service requests. Directional HMAC keys and S3/OSS credentials SHALL remain required runtime configuration.

#### Scenario: ETL input has been removed after import
- **WHEN** a signed service request arrives with an active database binding and capability projection
- **THEN** DAM authorizes against that current projection without reading a manifest or requiring an external digest, and still requires valid service HMAC and configured storage credentials

Content SHALL remain authoritative for users, Workspace membership, login Cookie and RBAC. DAM SHALL not issue browser JWTs or maintain password/user/Workspace master records. DAM SHALL consume the six DAM resource-role capabilities (`dam_admin`, `dam_operator`, `dam_editor`, `dam_copywriter`, `dam_downloader`, `dam_pending`) from Content and SHALL validate the signed Actor, target Workspace and current projection before every command or read.

#### Scenario: Authorized Content service request
- **WHEN** Content sends a valid signed request whose Actor has the required active DAM capability projection
- **THEN** DAM authorizes the exact operation and records service identity and Actor audit without accepting a browser token as a service credential

#### Scenario: Actor permission changed after Content queued work
- **WHEN** the signed Actor is missing, disabled, cross-Workspace or no longer has the required role at DAM execution time
- **THEN** DAM rejects the request without revealing whether another Workspace's object exists

### Requirement: DAM provides one strict versioned service contract

DAM SHALL implement D-01 through D-08 on the existing `/api/v1/dam/{workspace_id}/*` routes with exact contract DTOs, safe error envelopes, stable pagination, RFC 8785 body hashing, current/previous HMAC keys, nonce replay protection and idempotency semantics. Contract validation SHALL use one reusable fixture/contract-test layer and SHALL NOT create parallel audit or request stacks.

#### Scenario: Contract-compliant request
- **WHEN** Content calls a D endpoint with a known contract version and valid signed request
- **THEN** DAM returns only documented fields, state and safe error data and publishes the same shapes in OpenAPI

#### Scenario: Unknown or replayed request
- **WHEN** contract version, signature, timestamp, nonce, body hash, path Workspace or idempotency binding is invalid
- **THEN** DAM fails closed and performs no business side effect

### Requirement: DAM persists source submissions with domain-specific immutability

DAM SHALL reuse `ReviewTask` as the approval record and store source domain (`dam` or `content`), source identity, snapshot hash, stable attachment references, Actor audit and monotonic task version. Content-originated PublishingJob submissions are immutable; DAM-local Script/Proposal submissions may overwrite the current approval-cycle snapshot when edited and resubmitted.

#### Scenario: Submission retry
- **WHEN** an identical review request is retried
- **THEN** DAM returns the original task; the same submission with a different snapshot hash returns a conflict without creating another task

### Requirement: DAM local proposals remain independent business records

DAM SHALL store local Proposal title, summary, attachments, owner and editable business fields in an independent `DamProposal` model. `ReviewTask` SHALL reference the Proposal as the current approval-cycle fact and SHALL NOT serve as the Proposal master record. For DAM-local sources, editing and resubmitting MAY reuse and overwrite the current ReviewTask; historical cross-cycle immutability is not required. Content-originated submissions retain immutable snapshot/hash/version semantics.

#### Scenario: Proposal edit before review
- **WHEN** the Proposal owner edits a pending or rejected local Proposal
- **THEN** DAM updates the Proposal record and reuses the current ReviewTask for the new snapshot/status; this rule applies only to DAM-local sources

#### Scenario: Editing an approved local Proposal
- **WHEN** an authorized editor changes an approved DAM-local Proposal
- **THEN** DAM invalidates the current approval for the edited content and reuses the current ReviewTask in `pending_review`

### Requirement: DAM delivers terminal review results reliably

DAM SHALL preserve an approved/rejected fact when Content is unavailable and SHALL deliver the canonical C-01 callback through one integration outbox with bounded retry, stable event identity, snapshot hash, task version and idempotency key. The outbox MAY retain terminal/dead delivery state, but SHALL NOT become a second domain ledger or require separate delivery-attempt, dead-letter, reconciliation-checkpoint or operator-replay business tables.

#### Scenario: Callback failure
- **WHEN** Content callback times out or returns a retryable error
- **THEN** the terminal DAM fact remains durable and the original event remains retryable; it is never converted into a synthetic approval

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

### Requirement: DAM media remains the binary and metadata authority

DAM SHALL reuse `MediaFile`, `MediaTag` and one provider-neutral object-storage adapter for D-03 through D-05, expose Workspace-scoped stable media projections including `folder_name` and `relative_path`, and return only short-lived access URLs. D-05 SHALL distinguish a derived thumbnail representation from an explicitly requested original representation; list surfaces use the thumbnail and an opened image may request the original. Local verification SHALL use a real MinIO S3-compatible service; production SHALL select the provider by configuration without changing domain or router code. Provider-specific callbacks, signing extensions and media-processing features SHALL remain inside the adapter and SHALL NOT become domain fields or fake success paths.

#### Scenario: Media source changes
- **WHEN** media availability, deletion or source tags change
- **THEN** the change is represented by the DAM lifecycle fact and can be reconciled by stable pagination and update cursors

#### Scenario: Nested media paths remain navigable
- **WHEN** a media file has a folder root and a nested `relative_path`
- **THEN** D-03 exposes both values, folder summaries project every real prefix, and D-05 thumbnail/original selection remains explicit

### Requirement: DAM stores one explicit source relation

DAM SHALL represent MediaFile and FinishedVideo script associations through one Workspace-scoped relation model with `source_domain=dam|content`, source ID and observed snapshot/version. DAM-local Script sources SHALL reuse local DAM validation; Content sources SHALL be validated through C-03/C-04 before persistence.

#### Scenario: Valid relation
- **WHEN** a valid DAM-local Script or confirmed same-Workspace Content submission is linked to media
- **THEN** DAM stores one auditable relation with observed snapshot hash and update time

#### Scenario: Invalid relation
- **WHEN** the source is unavailable, cross-Workspace, unconfirmed or contract-invalid
- **THEN** DAM rejects the relation and does not persist an unchecked UUID or JSON parallel copy

### Requirement: AI tags are durable and idempotent

DAM SHALL execute AI tagging outside the request transaction with an independent database session, persistent task state, bounded tag count and idempotent `MediaTag(source=qwen_vl)` replacement.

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

### Requirement: DAM frontend reuses current pages and damApi

DAM SHALL implement media scripts, tags, review and download interactions through the existing `damApi`, Content `dam-proxy` and current pages without inline mock success or a second request client. Browser requests SHALL carry only the Content HttpOnly Cookie; service HMAC SHALL remain server-side.

#### Scenario: Real media interaction
- **WHEN** a user links a script, edits tags or downloads media
- **THEN** the UI calls the real DAM API and renders success, denied, unavailable and retry states from the response

### Requirement: DAM evidence remains independently auditable

DAM SHALL report local implementation and provider readiness separately from the joint Content/DAM production gate. Missing Content provider or real Workspace evidence MUST remain blocked rather than being replaced by mock success. Production hardening in this capability is limited to startup validation, safe errors, Docker/migration/readiness, request-body limits, CORS and log redaction. Network rate limiting belongs to the existing ingress gateway or reverse proxy; DAM SHALL NOT introduce Redis or a parallel rate-limit state. Metrics/SLO, backup drills and comprehensive security scanning are separate operational work.

#### Scenario: Local readiness is reported separately
- **WHEN** DAM-local checks pass but the Content provider or real Workspace binding is unavailable
- **THEN** DAM reports local readiness with the joint gate blocked and does not claim end-to-end completion

### Requirement: Runtime authorization has no compatibility elevation

Runtime authorization SHALL use the persisted Content role and current Workspace membership as the only role facts. Configured administrator emails, legacy super-admin compatibility promotion, zero UUID service principals and implicit owners SHALL NOT grant or restore a role during request processing. Migration-only compatibility SHALL be explicit, one-shot and audited.

#### Scenario: Revoked configured administrator remains revoked
- **WHEN** a user's email matches a legacy administrator configuration but the persisted role is not `super_admin`
- **THEN** normal authorization preserves the persisted role and denies super-admin operations without mutating the user

### Requirement: DAM writes use one signed Actor transport

Each DAM write route SHALL declare one HMAC-covered Actor transport. Body commands SHALL use the existing body Actor dependency and their Content adapter SHALL send the Actor in that body. Read contracts SHALL retain their signed query Actor. DAM SHALL reject missing, mismatched, disabled and cross-Workspace Actors before resource work.

#### Scenario: Media relation write uses its declared body Actor
- **WHEN** Content calls the media-script PATCH through the existing proxy
- **THEN** Content and DAM use the same body Actor contract and the route does not fail because of an undeclared query Actor

### Requirement: Script commands reuse RequestReceipt replay

Script create, update and delete SHALL reuse the existing `RequestReceipt` safe-response mechanism. Identical completed requests SHALL return the original response without another domain write; incomplete and payload-conflict requests SHALL return the existing stable 409 errors. DAM SHALL NOT add another idempotency table, cache or route-specific ledger.

#### Scenario: Completed Script command is repeated
- **WHEN** an identical signed idempotency key repeats a successful Script command
- **THEN** DAM returns the stored response and preserves exactly one domain effect

### Requirement: Storage and unexpected failures retain the contract envelope

The provider-neutral storage adapter SHALL map unavailable client, signing and transient provider failures to a stable retryable storage error. Preview/download routes SHALL return 503 for that error. Every DAM error response SHALL include `request_id`, `correlation_id` and `contract_version` metadata while omitting traceback, SQL, secret, provider response text and storage keys.

#### Scenario: Presign provider is unavailable
- **WHEN** the configured S3-compatible provider cannot create a preview or download URL
- **THEN** DAM returns a complete retryable 503 envelope and does not fabricate a URL or success state

### Requirement: AI and folder workers use recoverable leases

AI tagging and folder download SHALL reuse their existing PostgreSQL tasks, claim in a committed short transaction with lease token/expiry, execute provider/archive I/O outside the claim transaction, and update completion/failure only for the active lease. Only expired work may be reclaimed. No Redis, second queue, duplicate task table or parallel state is allowed.

#### Scenario: Worker exits after claim
- **WHEN** a worker exits during provider, download, archive or upload I/O
- **THEN** the task becomes reclaimable after lease expiry and a late old worker cannot overwrite the recovered result

### Requirement: Private object locations are redacted in logs

Workers and HTTP paths SHALL reuse the existing redaction helper for object references. Logs SHALL contain stable error types/codes and correlation metadata, not raw storage keys, signed payloads, provider exception bodies or traceback.

#### Scenario: Reconcile reports a provider failure
- **WHEN** upload reconciliation logs the affected task
- **THEN** the object reference is redacted and no private storage key appears

### Requirement: Frontend states preserve server truth

Existing DAM pages SHALL distinguish loading, real empty, denied, unavailable and retry states. Failed media/video reads SHALL NOT become empty arrays. Finished-video confirmation SHALL re-read the existing server list or use its documented response. Folder navigation SHALL preserve the existing prefix hierarchy and SHALL NOT maintain a parallel directory tree.

#### Scenario: Media list request fails
- **WHEN** a media or video request returns 403, 5xx or a network failure
- **THEN** the page shows the corresponding error and retry state rather than an empty result

### Requirement: Settings are super-admin only

The existing settings/provider surface SHALL render Provider and API-key controls only for `super_admin`. Direct navigation by other roles SHALL render the existing denied state before sensitive controls. Provider configuration SHALL reuse the existing Content API/model; `is_approved` SHALL NOT become a second approval workflow.

#### Scenario: Workspace admin opens settings directly
- **WHEN** a workspace admin navigates to `/settings`
- **THEN** no Provider/API-key mutation control is rendered and the backend remains fail-closed with 403

### Requirement: Acceptance credentials are not part of frontend runtime

The production login page SHALL initialize email and password fields empty. Golden Seed and acceptance credentials SHALL remain confined to controlled seed/test execution and SHALL NOT appear in page source, browser storage, public frontend environment variables or hidden fields.

#### Scenario: Login page opens
- **WHEN** a user opens `/login`
- **THEN** both inputs are empty and no acceptance credential is rendered or stored by the frontend

### Requirement: Product import exposes Brand Kit partial failure

When the existing product write succeeds and its existing Brand Kit request fails, the UI SHALL preserve the committed product fact, show the incomplete state and expose the existing retry/reload path. It SHALL NOT swallow the error, fabricate a Brand Kit or add a parallel product/approval store.

#### Scenario: Brand Kit follow-up fails
- **WHEN** product creation commits but Brand Kit creation fails
- **THEN** the UI reports partial completion and does not claim the complete import succeeded

### Requirement: Deployment evidence reflects the running container

The frontend production runner SHALL use a non-root user. Compose declarations and running-container facts SHALL be recorded separately; a declared MinIO local console port SHALL be verified after recreation. Golden Seed acceptance SHALL use a clean or explicitly reset projection, and a contaminated shared database SHALL remain blocked instead of changing the verifier.

#### Scenario: Runtime differs from Compose declaration
- **WHEN** a running container lacks a declared local port or runs with excess privileges
- **THEN** acceptance records the runtime drift and requires recreation/recheck before marking the item passed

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
