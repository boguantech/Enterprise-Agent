## ADDED Requirements

### Requirement: Content surfaces expose actionable business state only
Content pages SHALL display business decisions and applicable actions rather than mechanical ratios, duplicated scope statements, internal enum keys, or read-only platform configuration.

#### Scenario: Strategy unit preparation is reviewed
- **WHEN** a user opens a Strategy Unit with real Coverage data
- **THEN** the page displays selected knowledge, selected assets, existing topics, and one localized next action without percentage ratios, total-inventory denominators, or a generated-ready slogan

#### Scenario: Image generation configuration is platform-owned
- **WHEN** image quality and provider details cannot be changed on the Image Studio page
- **THEN** the page does not render an advanced-settings summary that duplicates platform-owned configuration

### Requirement: Asset actions follow the actual media type
The Offer asset list SHALL expose slice navigation only for video assets and MUST describe the current backend capability as basic video segmentation rather than semantic video recognition.

#### Scenario: Image, copy, document, or audio asset is shown
- **WHEN** the asset type is not `video`
- **THEN** no slice-view action is rendered for that row

#### Scenario: Video asset is shown
- **WHEN** the asset type is `video`
- **THEN** the row may expose “查看视频分段” backed by the existing slices endpoint, while no transcript or semantic-scene capability is claimed

### Requirement: Internal fields never become user-visible labels
Reports and Strategy Simulation SHALL resolve metrics and content types through existing business dictionaries or the platform metrics catalog. Unknown technical keys MUST NOT be shown verbatim.

#### Scenario: Platform performance is rendered
- **WHEN** report content performance contains `reading_count` and `reading_users`
- **THEN** the UI displays “阅读次数”和“阅读人数” using the existing metrics catalog and does not display the raw keys

#### Scenario: Creation type is rendered
- **WHEN** a Creation has content type `article`
- **THEN** Strategy Simulation displays the canonical Chinese business label and retains `article` only in API/search state

### Requirement: Reports use one date-range control
Reports SHALL edit start and end dates within one reusable date-range field while retaining the existing two request parameters.

#### Scenario: Date range is changed
- **WHEN** the user changes either boundary in the grouped range control
- **THEN** the next report request carries the selected `start_date` and `end_date`, and the control remains usable at desktop and narrow widths

### Requirement: Content Workbench controls belong to one active view
The Content Workbench SHALL render creation filters only for the creation list, one review-batch selector only for pre-publish confirmation, and no duplicate recent-review summary beside the canonical review queue.

#### Scenario: User switches among Workbench views
- **WHEN** the user selects creation list, pre-publish confirmation, or review queue
- **THEN** the control rail shows only the controls that affect that active view and the pre-publish main area does not duplicate the batch selector

#### Scenario: Compatibility review is available
- **WHEN** the current integration mode is compatibility
- **THEN** submission retains the existing approved PublishingJob transition while the page omits explanatory copy that repeats the queue and publish-center outcome

### Requirement: KOL selection does not masquerade as KOL simulation
Pre-publish confirmation SHALL label its existing Oransim result as content-level prediction and SHALL NOT imply that changing the KOL selector recomputes that result.

#### Scenario: User selects a KOL before submission
- **WHEN** the selected KOL exists only in client state until the existing review submit request
- **THEN** the displayed prediction remains identified as content-level and the page offers the existing Strategy Simulation route without creating a new simulation API

### Requirement: Strategy association groups use flat list hierarchy
The four bound/recommended groups under Strategy material and topics SHALL use headings, whitespace and subtle dividers instead of nested group cards and item cards.

#### Scenario: Bound and recommended items are rendered
- **WHEN** the Strategy Unit has any combination of linked or recommended knowledge and assets
- **THEN** all existing add/remove actions remain available while group and row wrappers do not render rounded bordered card frames

### Requirement: Stable task-oriented copy replaces examples and incomplete errors
User-facing input hints and terminal generation errors SHALL use task-oriented Chinese copy with complete punctuation.

#### Scenario: Offer name is empty or script batch returns no result
- **WHEN** the relevant input or empty-result state is rendered
- **THEN** the Offer input asks for the product/service name without a literal example and the script failure uses the centralized complete business sentence
