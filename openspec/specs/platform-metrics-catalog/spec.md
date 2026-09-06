# platform-metrics-catalog Specification

## Purpose
TBD - created by archiving change simplify-platform-draft-manual-feedback-loop. Update Purpose after archive.
## Requirements
### Requirement: One catalog normalizes shipped platform aliases
The system MUST provide one backend-owned catalog that maps all 13 shipped generation labels to stable canonical platform keys, user-facing labels, default content types, and existing executor aliases without migrating historical IDs.

#### Scenario: WeChat Official Account alias is received
- **WHEN** a job or creation carries `wechat_gzh` or `wechat_official_account`
- **THEN** both normalize to canonical `wechat_official_account` and default content type `article`

#### Scenario: WeChat Channels alias is received
- **WHEN** a job or creation carries `wechat_video` or `wechat_channels`
- **THEN** both normalize to canonical `wechat_channels` and default content type `video`

#### Scenario: Generated platform has no executor
- **WHEN** a shipped label such as `reddit` has metrics metadata but no account/draft adapter
- **THEN** the catalog exposes its label and metrics capability without advertising draft sending

### Requirement: Catalog coverage matches the 13 shipped labels
The catalog MUST cover `blog`, `discord`, `douyin`, `instagram_carousel`, `linkedin`, `reddit`, `substack`, `tiktok`, `wechat_gzh`, `wechat_video`, `x_twitter`, `xiaohongshu`, and `youtube_shorts`.

#### Scenario: Registry and catalog are compared
- **WHEN** tests enumerate shipped platform definition files
- **THEN** every shipped label resolves to exactly one canonical catalog entry and no required label is silently dropped

### Requirement: Metric definitions vary by platform and content type
Each catalog metric MUST declare canonical field name, raw platform field aliases, Chinese label, numeric type/unit, applicable content types, requiredness, safe storage target, source URL/date, evidence confidence, currency applicability, and whether it may participate in a named rate rule. Raw platform aggregates MUST remain named raw fields and MUST NOT map to generic `interactions`, `total_interactions`, or `actual_interactions`.

#### Scenario: Instagram carousel metrics are requested
- **WHEN** canonical platform is `instagram` and content type is `carousel`
- **THEN** carousel-applicable fields are returned and Story-only link/reply/navigation fields are excluded

#### Scenario: Substack article metrics are requested
- **WHEN** canonical platform is `substack` and content type is `article`
- **THEN** recipients, opens/open rate, delivery rate, views, link clicks, engagement, subscriptions, and attributed revenue definitions are available without treating every subscription as an ROI conversion

### Requirement: Unverified fields cannot become mandatory
A metric with provisional or community-only evidence MUST NOT be marked required or used in a canonical model mapping until a primary source or reviewed authenticated owner-dashboard capture establishes its label and semantics.

#### Scenario: Douyin creator-only field lacks reviewed evidence
- **WHEN** the proposed field is recalled from community usage but the catalog has no reviewed primary or owner-dashboard source
- **THEN** the field remains provisional/optional and cannot block a manual snapshot

### Requirement: Unsupported per-content analytics are explicit
The catalog MUST distinguish content-level metrics from account, server, or channel aggregates and MUST return `unsupported` when no verified per-content metric exists.

#### Scenario: Discord server insights are selected
- **WHEN** a Discord text-post job requests content performance fields
- **THEN** server growth, activation, retention, and channel activity are not attributed to the post and the per-content catalog reports unsupported

### Requirement: Canonical mappings preserve metric meaning
The catalog MUST keep unique reach separate from repeated views, platform aggregates separate from component counters, and follows/subscriptions/watch time separate from generic interactions unless the platform explicitly defines an aggregate.

#### Scenario: WeChat article readings are entered
- **WHEN** the user enters reading users and reading count
- **THEN** the system stores unique readers separately from repeated reads and does not collapse both into one ambiguous value

#### Scenario: X bookmarks are entered
- **WHEN** an X post exposes bookmark count
- **THEN** the value maps to canonical saves/bookmarks and is not added to likes or replies

### Requirement: Safe catalog API drives the frontend
The frontend MUST obtain safe catalog data through the existing Content request layer and MUST NOT maintain a divergent page-local platform/metric map.

#### Scenario: Publish center opens manual metrics
- **WHEN** the user opens the metrics dialog for a normalized platform/content type
- **THEN** the UI renders fields, labels, units, requiredness, and unsupported reasons from the backend catalog using `publishApi`/`contentApi`

#### Scenario: Client invents catalog metadata
- **WHEN** a client submits an unknown raw field, rate key, rule version, currency field, or attribution window
- **THEN** the API returns 422 or a stable catalog validation error and does not persist it

### Requirement: Catalog metrics map only into existing ledgers
Catalog values MUST be stored in `PublishingJob.remote_refs.actual_metrics` and its nested `content_performance`; the catalog MUST NOT create a new table, job ledger, evidence store, or ROI payload family.

#### Scenario: New optional watch-time field is saved
- **WHEN** YouTube Short watch time is entered
- **THEN** the existing nested performance snapshot stores the optional canonical field and existing report/ROI consumers ignore it unless they explicitly support it

### Requirement: Instagram aggregate aliases remain ingest-only

The catalog SHALL retain Instagram provider raw `total_interactions` only as an ingest alias for canonical `instagram_action_total`. The alias MUST be normalized before DTO, persistence, report, ROI, OpenAPI or frontend projection, and MUST NOT reactivate a generic interactions aggregate.

#### Scenario: Instagram raw alias is ingested
- **WHEN** an Instagram carousel payload contains `total_interactions`
- **THEN** the write path stores/returns only canonical `instagram_action_total` and its rate context; `total_interactions` is absent from canonical DTO, storage projection and frontend types.

#### Scenario: Legacy aggregate is submitted directly
- **WHEN** a client submits `interactions`, `total_interactions` or `actual_interactions` outside the declared provider alias normalization path
- **THEN** extra-forbid validation returns HTTP 422 and no aggregate key is written.

### Requirement: Financial and attribution metadata are catalog-governed
The catalog MUST freeze `currency`, `timezone`, `exchange_rate_to_cny`, `attribution_window_days=14`, actual spend, directly attributed net revenue, conversions, and conversion-value estimate semantics on the existing metrics payload. CNY uses exchange rate `1`; a non-CNY financial value requires a positive explicit exchange rate and all stored cutoff times are normalized to UTC.

#### Scenario: Non-CNY direct revenue is submitted
- **WHEN** actual spend and directly attributed net revenue use a non-CNY currency
- **THEN** the snapshot requires currency, timezone, and positive exchange rate, stores raw and CNY-normalized values, and never uses a server default rate

#### Scenario: Attribution window differs
- **WHEN** a client attempts to submit an attribution window other than 14 days for the first contract version
- **THEN** the API rejects it and does not create a Workspace-specific rule override
