## ADDED Requirements

### Requirement: Finished video references an approved script submission
DAM SHALL bind a FinishedVideo to a stable Content script PublishingJob submission and SHALL verify same-Workspace ownership and confirmed approval before accepting the relation.

#### Scenario: Valid finished video upload
- **WHEN** an authorized DAM user uploads a finished video for a confirmed script submission in the same Workspace
- **THEN** DAM creates or updates the FinishedVideo and its ReviewTask with the stable source submission reference

#### Scenario: Invalid script reference
- **WHEN** the script submission is missing, belongs to another Workspace, or is not approved
- **THEN** DAM rejects the relation without accepting an unchecked UUID

### Requirement: Only approved and available videos are selectable
Content SHALL list or resolve DAM FinishedVideo records through signed same-Workspace requests and SHALL expose only approved and available records for new video jobs.

#### Scenario: Publish center opens video selection
- **WHEN** an authorized user opens the DAM video selector
- **THEN** Content returns approved available videos for that Workspace with stable ID, source submission, version, hash or etag, and approval metadata

#### Scenario: Video is rejected or unavailable
- **WHEN** a DAM video is rejected, deleted, or permission-revoked
- **THEN** Content excludes it from new selection and marks any unsent dependent job blocked

### Requirement: Video selection creates a new single-source PublishingJob
Content SHALL reuse the existing PublishingJob creation service to create a new confirmed video job containing exactly one primary DAM FinishedVideo and SHALL NOT mutate the source script job or require a third approval.

#### Scenario: User selects approved video
- **WHEN** a user selects one approved available FinishedVideo whose source script job is confirmed
- **THEN** Content creates a new confirmed video PublishingJob with the video ID, source script job, DAM review task, source version/hash and observed approval metadata

#### Scenario: Multiple primary videos requested
- **WHEN** a request attempts to bind zero or more than one primary FinishedVideo
- **THEN** Content rejects the request and creates no video PublishingJob

### Requirement: Execution revalidates source video
Before creating a platform draft or execution task, Content SHALL revalidate that the frozen primary FinishedVideo remains same-Workspace, approved, available, and version-compatible.

#### Scenario: Source remains valid
- **WHEN** the source video still matches the frozen approved identity and version policy
- **THEN** Content reuses the existing TaskRun and draft-first executor flow

#### Scenario: Source changed after job creation
- **WHEN** the source video was deleted, replaced, rejected, or its allowed version no longer matches
- **THEN** Content blocks execution with a stable recoverable status while retaining the original snapshot for audit

