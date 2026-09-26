## MODIFIED Requirements

### Requirement: DAM media is represented by the existing Asset aggregate
Content SHALL create or return one existing `scope_type=workspace` Asset per local Workspace and DAM MediaFile, SHALL use `scope_id` as its local Workspace ownership fact, SHALL store only stable source identity/version/availability (never a copy of DAM tag facts), and SHALL resolve short-lived access server-side. Content tags for a DAM-referenced Asset SHALL be produced by Content's own tagging mechanism over the referenced source content; Content SHALL NOT initialize, mirror or otherwise maintain a second copy of DAM tag facts.

#### Scenario: User references a DAM image
- **WHEN** D-04 confirms that an available MediaFile belongs to the bound DAM Workspace
- **THEN** Content idempotently creates or returns an Asset with an empty local tag set and queues the existing asset parse/tag pipeline, without importing DAM dimension or custom tags

#### Scenario: User previews a DAM Asset
- **WHEN** an authorized user requests preview or download
- **THEN** Content resolves D-05 server-side and does not persist the returned URL in durable Asset fields or logs

#### Scenario: DAM tags change after the reference exists
- **WHEN** DAM tags change (manual edit or AI tagging) after Content created the reference
- **THEN** Content's local tags are unaffected by that change and remain the product of Content's own tagging, so no stale DAM tag snapshot is ever presented as a Content fact

#### Scenario: Source content or availability changes
- **WHEN** a valid lifecycle event or reconciliation result reports a newer DAM resource version
- **THEN** Content updates the source identity/version/availability, preserves user-reviewed Content tags, blocks unavailable active use, and retains historical approved/sent facts

#### Scenario: Content tags a DAM reference
- **WHEN** Content runs its own tagging for a DAM-referenced Asset
- **THEN** the pipeline fetches the source through the existing short-lived access into a transient workspace, performs the existing metadata/slice/tagging steps against that transient file only, and leaves no copy of the source bytes in Content storage
