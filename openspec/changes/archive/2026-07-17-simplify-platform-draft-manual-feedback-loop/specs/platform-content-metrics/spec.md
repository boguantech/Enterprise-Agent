## ADDED Requirements

### Requirement: Manual metrics are cumulative observed snapshots
The system MUST accept manual cumulative platform metrics on the existing publishing-job metrics contract and MUST record the normalized platform, content type, snapshot cutoff time, authenticated actor, server recorded time, and optional safe source/evidence reference.

#### Scenario: User records a newer cumulative snapshot
- **WHEN** a user enters the values currently shown in the platform dashboard and supplies the observed-at time
- **THEN** the system stores the newer snapshot in existing `actual_metrics` and preserves enough audit metadata to distinguish snapshot time from entry time

#### Scenario: Older or conflicting snapshot is submitted
- **WHEN** `snapshot_at` is older than the current manual snapshot, or equals it with different values
- **THEN** the system rejects the update; an equal timestamp with the same normalized payload is idempotent

#### Scenario: Job has no supported send fact
- **WHEN** the job is neither `user_confirmed_sent` nor historical platform `completed`
- **THEN** the system rejects the manual performance snapshot

### Requirement: Visible catalog fields are answered explicitly
For the selected platform and content type, every catalog field marked `required_when_visible` MUST have either a non-negative value or an explicit `not_available` reason; unsupported fields MUST be hidden.

#### Scenario: Dashboard omits a catalog field
- **WHEN** the account or content dashboard does not expose a normally supported field
- **THEN** the user may mark it `平台未提供` with a reason instead of entering a fabricated zero

#### Scenario: Field is not applicable to the content type
- **WHEN** a metric applies to Instagram Story but the job is an Instagram carousel
- **THEN** the field is not rendered and is not required

### Requirement: Organic performance does not require ROI eligibility
The system MUST save a valid performance snapshot when cost is zero or absent and MUST exclude it from ROI/Oransim learning unless existing ROI eligibility rules are also met.

#### Scenario: Zero-cost organic content
- **WHEN** a snapshot has platform performance but cost is zero and revenue/conversions are absent
- **THEN** reports may display the performance while ROI remains null and the sample is excluded from learning

### Requirement: Manual evidence is auditable but screenshots are optional
The system MUST record actor and snapshot time, MUST accept an optional server-validated sanitized source description or explicitly allowlisted controlled reference, MUST reject URL/URI input, MUST omit unsafe historical private-dashboard references from ordinary DTOs, and MAY attach an optional screenshot through an existing evidence or Asset store only.

#### Scenario: User saves without screenshot
- **WHEN** values, observed-at time, and required availability answers are present but no screenshot is supplied
- **THEN** the snapshot is accepted and remains identified as manually entered

#### Scenario: User attaches a screenshot
- **WHEN** the user supplies screenshot evidence
- **THEN** the request references an authorized existing user Asset and ordinary responses expose only safe evidence presence, not executor artifact refs or private dashboard URLs

#### Scenario: User submits a private dashboard URL
- **WHEN** `source_reference` contains an HTTP(S), scheme-based, or domain-like private dashboard location
- **THEN** the API rejects the write and ordinary DTO projection omits any equivalent unsafe value already present in historical data

## MODIFIED Requirements

### Requirement: Metrics map to the existing Content contract
The system MUST write manual outcome fields and platform/content-type performance fields into existing `actual_metrics` and `actual_metrics.content_performance`, preserve null/unavailable distinctions, and MUST NOT create a second performance or ROI contract.

#### Scenario: Platform exposes only a field subset
- **WHEN** the selected catalog entry exposes views, likes, and comments but no clicks or saves
- **THEN** the system writes only the applicable supplied fields and keeps non-applicable fields absent rather than zero

#### Scenario: Client supplies a generic top-level counter in catalog mode
- **WHEN** a catalog snapshot supplies top-level `impressions` or `interactions` instead of an applicable catalog field, or the selected platform/content type has no explicit mapping for that counter
- **THEN** the API rejects the request; compatibility counters are derived only from applicable catalog fields with an explicit lossless mapping

### Requirement: ROI consumers preserve current semantics
Reports, Oransim, ranking, and strategy learning MUST continue to require positive cost and revenue or conversions for ROI eligibility; content counters, zero-cost snapshots, and unavailable fields MUST NOT be used as proxy ROI inputs.

#### Scenario: Performance exists without ROI inputs
- **WHEN** a snapshot has valid platform counters but lacks positive cost or lacks both revenue and conversions
- **THEN** the counters remain displayable and the sample is excluded from ROI learning

## REMOVED Requirements

### Requirement: 双平台指标闭环必须以事实核验为前置
**Reason**: Automatic platform metrics retrieval is removed; manual snapshots no longer require platform-confirmed `completed` or a remote ID.
**Migration**: Historical automatic snapshots remain readable. New manual snapshots require an audited `user_confirmed_sent` job or an existing historical completed job, not remote-ID discovery.

### Requirement: Metrics pulls use confirmed remote IDs
**Reason**: The product no longer starts platform metrics pulls or scrapes post-send platform data.
**Migration**: Retain historical remote IDs server-side and preserve old TaskRuns read-only; new metric entry is user-supplied and does not require a remote ID.

### Requirement: Metrics are read-only and retryable
**Reason**: No product-facing metrics TaskRun is created after this change.
**Migration**: Replace retry/sync actions with correction or replacement of the current audited manual snapshot through the existing metrics PATCH.

### Requirement: 完成态自动与手工读取去重
**Reason**: The 24-hour automatic pull and manual platform refresh are both removed from the supported product path.
**Migration**: Cancel future scheduling, keep existing scheduled/completed TaskRuns readable, and use direct manual snapshot updates without a metrics TaskRun.
