## MODIFIED Requirements

### Requirement: One catalog normalizes shipped platform aliases
The system MUST provide one backend-owned catalog that maps all 13 shipped generation labels to stable canonical platform keys, user-facing labels, default content types, existing executor aliases, raw platform field aliases, and one catalog version without migrating historical IDs. The frontend and consumers MUST NOT maintain a second alias table.

#### Scenario: WeChat Official Account alias is received
- **WHEN** a job, creation, raw metric field, or catalog request carries `wechat_gzh` or `wechat_official_account`
- **THEN** both normalize to canonical `wechat_official_account` and default content type `article`

#### Scenario: WeChat Channels alias is received
- **WHEN** a job, creation, raw metric field, or catalog request carries `wechat_video` or `wechat_channels`
- **THEN** both normalize to canonical `wechat_channels` and default content type `video`

#### Scenario: Metric field alias is submitted
- **WHEN** a catalog field declares aliases such as `impressionCount`, `int_page_read_user`, `saved`, or `bookmark_count`
- **THEN** the backend normalizes the alias to the declared canonical raw field and rejects two aliases that provide conflicting values for the same field

#### Scenario: Generated platform has no executor
- **WHEN** a shipped label such as `reddit` has metrics metadata but no account/draft adapter
- **THEN** the catalog exposes its label and metrics capability without advertising draft sending

### Requirement: Metric definitions vary by platform and content type
Each catalog metric MUST declare canonical field name, raw platform field aliases, Chinese label, numeric type/unit, applicable content types, requiredness, safe storage target, source URL/date, evidence confidence, currency applicability, and whether it may participate in a named rate rule. Raw platform aggregates MUST remain named raw fields and MUST NOT map to generic `interactions`, `total_interactions`, or `actual_interactions`.

#### Scenario: Instagram carousel metrics are requested
- **WHEN** canonical platform is `instagram` and content type is `carousel`
- **THEN** carousel fields include canonical raw `instagram_action_total` with platform alias `total_interactions` for the Instagram-specific rate rule, but no DTO or storage object exposes the legacy aggregate key

#### Scenario: Substack article metrics are requested
- **WHEN** canonical platform is `substack` and content type is `article`
- **THEN** recipients, opens/open rate, delivery rate, views, link clicks, engagement components, subscriptions, and attributed revenue definitions remain distinct and subscriptions are not ROI conversions

#### Scenario: Currency metric is declared
- **WHEN** a catalog field represents spend or attributed revenue
- **THEN** its value is paired with ISO-4217 currency, IANA timezone, and an exchange rate to CNY when the currency is not CNY; missing metadata is unavailable rather than guessed

### Requirement: Safe catalog API drives the frontend
The frontend MUST obtain safe catalog data through the existing Content request layer and MUST NOT maintain a divergent page-local platform, alias, raw-field, rate, currency, timezone, or attribution-window map. The catalog response MUST be a typed DTO with `extra=forbid` semantics and a version newer than the superseded `2026-07-17` contract.

#### Scenario: Publish center opens manual metrics
- **WHEN** the user opens the metrics dialog for a normalized platform/content type
- **THEN** the UI renders fields, Chinese labels, aliases, units, requiredness, rate availability, and unsupported reasons from the backend catalog using `publishApi`/`contentApi`

#### Scenario: Client invents catalog metadata
- **WHEN** a client submits an unknown raw field, rate key, rule version, currency field, or attribution window
- **THEN** the API returns 422 or a stable catalog validation error and does not persist it

## ADDED Requirements

### Requirement: Engagement-rate rules are explicit and versioned
Every catalog entry that can produce the report-level `engagement_rate` MUST declare exactly one primary rule and optional named native fallback rules. A rule MUST include `rate_key`, `rate_family` (`native_rate`, `exposure_action_rate`, `content_consumption_action_rate`, or `audience_action_rate`), ordered numerator fields, one denominator field, numerator/denominator Chinese semantics, `rule_version`, source reference/date, platform/content-type scope, and a stable unavailable reason. The rate MUST be stored as a decimal ratio in `[0, +∞)` and rendered as a percentage only by presentation code.

#### Scenario: Approved product-derived rule has all fields
- **WHEN** all numerator and denominator fields declared by the exact platform/content-type rule are explicitly supplied, including explicit zero values, and denominator is positive
- **THEN** the backend calculates `sum(numerator) / denominator` and records the exact rule metadata and raw values in `engagement_rate_context`

#### Scenario: Rule field is missing
- **WHEN** any declared numerator or denominator field is absent, the denominator is non-positive, or the catalog has no approved rule
- **THEN** `content_engagement_rate` remains null and the context records a stable unavailable reason; the backend MUST NOT fill zero, use partial fields, or choose views/followers as a default denominator

#### Scenario: Native fallback is declared
- **WHEN** the primary product-derived rule is unavailable and the catalog explicitly declares a complete named native-rate fallback with the submitted native fields
- **THEN** the backend may select that fallback and records its distinct `rate_key`, `rate_family=native_rate`, numerator, denominator, and rule version

#### Scenario: Rules from different families are summarized
- **WHEN** report samples have different rate families, numerator semantics, denominator semantics, or rule versions
- **THEN** the system MUST NOT average or merge them into one engagement rate; compatible rules aggregate only as `sum(numerator) / sum(denominator)`

### Requirement: Initial rate rules are frozen by platform evidence
The first catalog version MUST freeze only evidence-backed rules: GA4 blog `engaged_sessions / sessions`; LinkedIn post `(clicks + reactions + comments + reshares) / impressions`; Instagram carousel canonical raw `instagram_action_total / reach` (with `total_interactions` retained only as an ingest alias) as `product_defined`; WeChat Official Account article `(share_users + favorites) / reading_users` as `product_defined`; Substack article `opens / recipients` as a named native open rate; X post `(likes + replies + reposts + quotes + bookmarks) / impressions` as `product_defined`; and YouTube Short `(likes + comments + shares) / views` as `product_defined`. Other shipped platform/content-type pairs MUST return an explicit unsupported/unavailable rate until a later catalog version.

#### Scenario: Unlisted platform requests a rate
- **WHEN** Douyin, Discord, Reddit, TikTok, WeChat Channels, or Xiaohongshu submits raw metrics under the first catalog version
- **THEN** the raw fields may be saved when catalog-supported but `content_engagement_rate` is unavailable and no generic formula is invented

#### Scenario: Blog lacks sessions
- **WHEN** a GA4 blog snapshot contains engaged sessions but not sessions
- **THEN** the native GA4 engagement rate is unavailable and views are not substituted

### Requirement: Instagram aggregate aliases remain ingest-only

The catalog SHALL retain Instagram provider raw `total_interactions` only as an ingest alias for canonical `instagram_action_total`. The alias MUST be normalized before DTO, persistence, report, ROI, OpenAPI or frontend projection, and MUST NOT reactivate a generic interactions aggregate.

#### Scenario: Instagram raw alias is ingested
- **WHEN** an Instagram carousel payload contains `total_interactions`
- **THEN** the write path stores/returns only canonical `instagram_action_total` and its rate context; `total_interactions` is absent from canonical DTO, storage projection and frontend types.

#### Scenario: Legacy aggregate is submitted directly
- **WHEN** a client submits `interactions`, `total_interactions` or `actual_interactions` outside the declared provider alias normalization path
- **THEN** extra-forbid validation returns HTTP 422 and no aggregate key is written.

### Requirement: Financial and attribution metadata are catalog-governed
The catalog MUST freeze `currency`, `timezone`, `exchange_rate_to_cny`, `attribution_window_days=14`, `actual_spend`, `direct_attributed_net_revenue`, `conversions`, and conversion-value estimate semantics on the existing metrics payload. CNY uses exchange rate `1`; a non-CNY financial value requires a positive explicit exchange rate. Timezone MUST be an IANA identifier and all stored cutoff times MUST also be normalized to UTC.

#### Scenario: Non-CNY direct revenue is submitted
- **WHEN** actual spend and directly attributed net revenue use a non-CNY currency
- **THEN** the snapshot requires currency, timezone, and positive exchange rate, stores raw and CNY-normalized values, and never uses a server default rate

#### Scenario: Attribution window differs
- **WHEN** a client attempts to submit an attribution window other than 14 days for the first contract version
- **THEN** the API rejects it and does not create a Workspace-specific rule override
