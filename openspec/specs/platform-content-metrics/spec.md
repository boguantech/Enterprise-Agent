## Purpose

> **2026-08-09 supersession**: The current Content handover and umbrella governance change delete the top-level `interactions` field in one migration. The historical lossless-mapping wording below is retained only as an audit record and is not an implementation contract; new code MUST persist named platform components and project only `engagement_rate` with versioned context.

定义双平台公开内容指标的只读来源、ROI 边界、事实核验前置条件以及自动/手工 TaskRun 去重规则。
## Requirements
### Requirement: Metrics map to the existing Content contract
The system MUST write manual outcome fields, raw platform fields, `content_engagement_rate`, and `engagement_rate_context` into the existing `PublishingJob.remote_refs.actual_metrics` and nested `content_performance`; it MUST NOT create a second performance table, job ledger, evidence store, or ROI payload. `interactions`, `total_interactions`, and `actual_interactions` MUST NOT exist in new requests, storage, responses, report DTOs, frontend types, or OpenAPI.

#### Scenario: Platform exposes only a field subset
- **WHEN** the selected catalog entry exposes views, likes, and comments but no clicks or saves
- **THEN** the system writes only the applicable supplied fields and keeps non-applicable fields absent rather than zero

#### Scenario: Old client supplies interactions
- **WHEN** any metrics request supplies `interactions`, `total_interactions`, or `actual_interactions` at any request level
- **THEN** Pydantic extra-forbid validation returns stable HTTP 422 and no old compatibility field is written

#### Scenario: Existing JSON contains old aggregate keys
- **WHEN** the one-time migration scans existing publishing metrics JSON
- **THEN** it recursively removes the three aggregate keys, preserves all other raw facts, does not synthesize components, and marks an otherwise uncomputable engagement rate unavailable

### Requirement: ROI consumers preserve current semantics
Reports, ranking, and strategy calibration MUST calculate actual ROI only from positive actual spend and directly attributed net revenue normalized to CNY. Conversions multiplied by an Offer conversion value MUST be labeled `conversion_estimate`, MAY be displayed in separate estimate fields, and MUST NOT populate actual ROI, deviation, ranking calibration, learning samples, or effect gates. Engagement rate and raw content counters MUST NOT enter ROI learning.

#### Scenario: Directly attributed net revenue exists
- **WHEN** a mature selected-snapshot metric has positive actual spend and directly attributed net revenue with complete currency metadata
- **THEN** actual ROI is `(direct_attributed_net_revenue_cny - actual_spend_cny) / actual_spend_cny`, revenue source is `direct_attribution`, and the sample may enter calibration if all other gates pass

#### Scenario: Only conversions exist
- **WHEN** conversions and Offer conversion value exist without directly attributed net revenue
- **THEN** the report exposes explicitly labeled `conversion_estimate` revenue/ROI fields while `actual_roi` and `roi_eligible` remain null/false and the sample is excluded from learning

#### Scenario: Spend or metadata is unavailable
- **WHEN** spend is zero/missing or required currency/exchange-rate/attribution metadata is unavailable
- **THEN** content performance remains reportable, ROI is unavailable, and missing values are not treated as zero

### Requirement: Manual metrics are cumulative observed snapshots
The system MUST accept manual cumulative platform metrics on the existing publishing-job metrics contract and MUST record a stable snapshot ID, normalized platform/content type, 14-day attribution window, UTC cutoff time, IANA timezone, authenticated actor, server recorded time, currency/exchange rate, source, safe evidence reference, raw platform fields, engagement-rate context, and selected prediction snapshot ID.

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

### Requirement: Automatic 24-hour metrics collection remains disabled

Wave 3 MUST use manual cumulative snapshots only and MUST NOT reactivate public polling, candidate attribution, reconciliation, delayed scraping, or a 24-hour automatic metrics pull.

#### Scenario: Legacy 24-hour executor configuration is present
- **WHEN** the runtime still exposes a legacy poll-window setting or queued poll task name
- **THEN** it is treated as a disabled compatibility guard, cannot enqueue a new TaskRun, cannot write a metrics snapshot, and has a negative regression test; manual cumulative snapshot remains the only write path.

#### Scenario: Legacy automatic task is requested
- **WHEN** a caller invokes a disabled poll/reconcile/sync-metrics route or a queued legacy task reaches a worker
- **THEN** the existing disabled-product behavior remains, no new TaskRun is created, and no metrics snapshot is written

### Requirement: Engagement-rate storage is derived once at write time
The publishing service MUST derive `content_engagement_rate` and `engagement_rate_context` from the selected catalog rule during the existing metrics write. Report, frontend, strategy, and ROI consumers MUST NOT recompute a formula or choose another denominator.

#### Scenario: Complete approved rule is written
- **WHEN** the request contains all exact raw fields for the selected rule
- **THEN** the existing nested performance snapshot records the computed decimal and exact numerator/denominator semantics, rule key/family/version, source, platform/content type, and financial/time metadata

#### Scenario: Incomplete rule is written
- **WHEN** the request is valid for raw performance but cannot calculate the selected rate
- **THEN** the snapshot is saved with null `content_engagement_rate` and a stable unavailable reason, without zero estimates

### Requirement: Ordinary reports expose only safe engagement semantics
The ordinary prediction-versus-actual report MUST expose `engagement_rate`, a Chinese metric label, a Chinese rate-semantics label, and `unavailable_reason`; it MUST NOT expose raw `engagement_rate_context`, raw platform aliases, rule internals, or removed aggregate fields.

#### Scenario: Engagement rate is available
- **WHEN** a stored snapshot has a computed content engagement rate
- **THEN** the report returns the decimal rate and Chinese business semantics without numerator/denominator internals or source URLs

#### Scenario: Engagement rate is unavailable
- **WHEN** the selected rule lacks a required field or the platform has no approved rule
- **THEN** the report returns null rate plus the stable Chinese unavailable reason and does not display zero

### Requirement: Super-admin diagnostics expose full context without tenant bypass
`GET /api/v1/admin/diagnostics/content-metrics/{snapshot_id}` MUST be the only API that returns full raw platform fields and engagement-rate context. It MUST require an active `super_admin`; workspace admins, content users, disabled users, anonymous callers, and forged Workspace headers receive 403/401 without disclosure.

#### Scenario: Super admin reads a snapshot diagnostic
- **WHEN** an active super admin requests an existing manual snapshot ID
- **THEN** the response returns snapshot/job/workspace identity, raw platform fields, rate metadata, currency/timezone/exchange rate, attribution window, source, and unavailable reason without secrets or private URLs

#### Scenario: Non-super user reads a diagnostic
- **WHEN** a workspace admin or content user requests any snapshot ID, including one in their own Workspace
- **THEN** the API returns 403 and does not reveal whether the snapshot exists

### Requirement: Metrics consumers use the selected prediction snapshot
Report, strategy ranking, and ROI calibration MUST use the immutable `PublishingPredictionSnapshot` selected for the exact PublishingJob and normalized platform. They MUST NOT read a Creation's latest prediction, legacy structured prediction, or a mismatched snapshot ID.

#### Scenario: Latest Creation prediction differs from selected snapshot
- **WHEN** a newer prediction exists after the PublishingJob selected an older snapshot
- **THEN** reports, ranking evidence, and calibration continue using the selected snapshot and do not silently rebind

#### Scenario: Metrics snapshot ID mismatches binding
- **WHEN** stored metrics reference a prediction snapshot other than the job/platform binding
- **THEN** the sample is excluded from report deviation and learning, and the mismatch is visible only in the super-admin diagnostic

### Requirement: Mature cumulative samples are counted once
A calibration sample MUST be the latest cumulative snapshot for one distinct PublishingJob/platform/content-type tuple, observed at least 14×24 hours after the supported send fact, with complete selected-snapshot binding, direct-attribution ROI inputs, and non-synthetic source. Older history rows, equal idempotent retries, mock/synthetic/fallback data, conversion estimates, and incomplete rates MUST NOT add sample counts.

#### Scenario: Multiple cumulative snapshots exist for one job
- **WHEN** one PublishingJob has 1-day, 14-day, and 21-day cumulative snapshots
- **THEN** only the latest 21-day snapshot is counted once; earlier samples are immature or superseded

#### Scenario: Total and platform thresholds are evaluated
- **WHEN** calibration evaluates a Workspace/Offer scope
- **THEN** learning activates only after at least 20 distinct mature PublishingJobs overall and a platform/content-type multiplier activates only after at least 5 distinct mature PublishingJobs in that scope

#### Scenario: Same job is replayed
- **WHEN** the same snapshot payload is retried or appears in history and current values
- **THEN** it contributes one distinct PublishingJob sample and never increments thresholds twice
