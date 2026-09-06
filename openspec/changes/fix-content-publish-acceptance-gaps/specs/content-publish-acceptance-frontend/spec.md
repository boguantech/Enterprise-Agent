## ADDED Requirements

### Requirement: Content publish flow exposes three user states
The Content frontend SHALL express the operator journey as `效果分析`, `提交审核`, and `平台发布`, without exposing `DAM` as user-facing product copy.

#### Scenario: Content workshop shows review readiness
- **WHEN** a Content operator views generated content in the content workshop
- **THEN** the page SHALL show whether effect analysis is available or complete
- **AND** the review action SHALL be labeled as submitting review rather than DAM review

#### Scenario: Publish center owns platform publishing only
- **WHEN** a Content operator views the publish center
- **THEN** the publish center SHALL only present platform draft/direct publishing actions for content that has passed review
- **AND** it SHALL NOT show DAM as a user-facing label or primary action

### Requirement: Script content remains review-only
The publish center SHALL NOT describe script content as configurable for platform publishing until the required downstream video/link capability is available.

#### Scenario: Script card in publish center
- **WHEN** a reviewed script job appears in the publish center
- **THEN** the card SHALL NOT show a platform publish configuration button
- **AND** the card MAY show review status or a review submission action using non-DAM copy

#### Scenario: Non-script card in publish center
- **WHEN** a reviewed non-script job appears in the publish center and platform accounts are available
- **THEN** the card SHALL allow the operator to configure platform publishing

### Requirement: Publish history contains only external execution history
The publish center SHALL classify publish history from external execution state rather than review or notification state.

#### Scenario: External execution history
- **WHEN** a job has external execution status `submitted`, `running`, `draft_saved`, `completed`, `failed`, or `manual_required`
- **THEN** the job SHALL appear in publish history

#### Scenario: Review-only jobs are excluded from publish history
- **WHEN** a job is unconfirmed, rejected, or only has review/notification failure state
- **THEN** it SHALL NOT appear in publish history unless it also has an external execution state

### Requirement: Platform account and capability failures are transient
The publish center SHALL handle platform account and executor capability read failures as short-lived operator messages plus stable empty states.

#### Scenario: Account read fails
- **WHEN** platform account retrieval fails
- **THEN** the page SHALL show a transient message for approximately five seconds
- **AND** the main content SHALL show an empty-state or setup-state explanation instead of a persistent raw error banner

#### Scenario: No platform accounts exist
- **WHEN** the platform account API succeeds but returns no active accounts
- **THEN** the publish center SHALL keep the content list visible
- **AND** platform publish actions SHALL be disabled with a settings-page setup prompt

### Requirement: Evidence views show user-facing summaries
Publish evidence and error views SHALL display localized summaries, timestamps, status labels, and reference identifiers instead of raw JSON or English debug payloads.

#### Scenario: Review reference is present
- **WHEN** a job has review reference metadata
- **THEN** the evidence view SHALL show a localized review status and reference ID
- **AND** it SHALL NOT render the raw review object with JSON formatting

#### Scenario: Last error is present
- **WHEN** a job has `last_error`
- **THEN** the evidence view SHALL show a localized failure summary and safe debug references
- **AND** it SHALL NOT expose raw JSON as the primary UI

### Requirement: Content domain headers are consistent
Content-domain pages SHALL use a consistent page header hierarchy of 24px bold title text and 14px supporting copy with aligned left boundaries.

#### Scenario: Content pages are scanned
- **WHEN** the content workshop, publish center, enterprise asset pages, creative workbench pages, report/strategy pages, and retired scope pages are loaded
- **THEN** each page SHALL present a consistent title and description scale
- **AND** the header left edge SHALL align with the page content boundary for that layout
