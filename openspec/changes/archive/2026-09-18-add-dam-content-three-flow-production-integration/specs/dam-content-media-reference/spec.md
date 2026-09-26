## ADDED Requirements

### Requirement: DAM media remains the source of truth
Content SHALL represent a referenced DAM MediaFile using the existing Asset aggregate and SHALL NOT copy the source binary or persist a short-lived DAM presigned URL as permanent state.

#### Scenario: User references DAM image
- **WHEN** an authorized Content user selects an available DAM MediaFile in the same Workspace
- **THEN** Content creates or returns one idempotent Asset containing the stable DAM source identity, observed source version, availability, checksum or etag, and source metadata snapshot

#### Scenario: Duplicate reference
- **WHEN** the same Workspace references the same DAM MediaFile more than once
- **THEN** Content returns the existing Asset rather than creating a parallel or duplicate asset record

### Requirement: Controlled preview and download resolution
Content SHALL resolve DAM preview and download access through a server-side, Workspace-authorized DAM request and SHALL expose only short-lived access to the requesting user.

#### Scenario: Asset preview
- **WHEN** a user previews a Content Asset backed by DAM
- **THEN** Content verifies current Asset and Workspace access and obtains or proxies a short-lived DAM URL without storing it as durable Asset state

#### Scenario: Source access was revoked
- **WHEN** DAM no longer authorizes the Workspace or the MediaFile is unavailable
- **THEN** Content returns a stable unavailable response and does not reuse an expired cached URL

### Requirement: Source tags snapshot and independent Content tags
Content SHALL save DAM tags as a source snapshot on first reference, SHALL initialize the existing Content tag fields through current tag rules, and SHALL keep later Content edits independent from DAM.

#### Scenario: First tag import
- **WHEN** a DAM MediaFile is first referenced
- **THEN** its normalized source tags are saved in source metadata and the existing Content Asset tags are initialized without creating a shared cross-domain tag table

#### Scenario: Source tags later change
- **WHEN** DAM tags change after the Content user has edited Content tags
- **THEN** reconciliation updates the source snapshot but does not overwrite Content tags unless the user explicitly requests re-import

### Requirement: Source deletion and historical retention
DAM SHALL publish deletion or availability events through outbox and Content SHALL reconcile them, while approved or sent historical snapshots SHALL remain immutable and auditable.

#### Scenario: Active source is deleted
- **WHEN** DAM deletes or revokes a MediaFile referenced by an unsent Content workflow
- **THEN** Content marks the Asset unavailable or detached and blocks new execution that requires the source

#### Scenario: Historical source is deleted
- **WHEN** a referenced source is deleted after a PublishingJob was approved or sent
- **THEN** Content retains the historical snapshot, marks the source as deleted, and does not rewrite the approved or sent fact

