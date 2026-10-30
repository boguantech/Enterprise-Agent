## ADDED Requirements

### Requirement: Bounded Content asset uploads
Content asset uploads SHALL accept valid files up to 25MiB and reject larger files clearly before persistence. The rewrite proxy SHALL allow 30MiB requests rather than truncate at 10MiB.

#### Scenario: Large valid image
- **WHEN** a valid image between 10MiB and 25MiB is uploaded
- **THEN** its complete bytes are stored and readable, with correct size and preview evidence

#### Scenario: Oversized file
- **WHEN** the file exceeds 25MiB
- **THEN** upload is explicitly rejected and no asset or file is persisted

### Requirement: Structured knowledge candidates
All seven inferred categories SHALL use objects with distinct title and content_raw fields through the shared production inference boundary. Malformed strings SHALL NOT be duplicated into title and body. Existing knowledge SHALL NOT be rewritten automatically.

#### Scenario: Malformed provider response
- **WHEN** a category contains a string rather than a knowledge object
- **THEN** the operation reports invalid inference output without persisting partial or duplicated knowledge

### Requirement: Complete knowledge viewing and editing
Knowledge library and offer knowledge SHALL share complete viewing and editing behavior using existing GET/PATCH authorization and pagination.

#### Scenario: Edit long content
- **WHEN** a user opens a truncated card and edits its content
- **THEN** the entire body is accessible, successful changes survive refresh, and cancellation does not persist changes

### Requirement: Formatted knowledge answers
Knowledge answers SHALL preserve Markdown and whitespace during streaming and final presentation using the existing safe Markdown renderer. The thinking panel SHALL remain collapsible.

#### Scenario: Structured response
- **WHEN** an answer contains paragraphs, lists and emphasis
- **THEN** these render as formatted content without executing raw HTML, with citations and collapsible thinking retained

### Requirement: Entity-addressed color updates
Both color picker and hex text editing SHALL update the selected color by ID, allowing multiple colors with the same role.

#### Scenario: Second custom color
- **WHEN** the second custom color is edited
- **THEN** only that color ID changes and the other colors retain their values after refresh

### Requirement: Discoverable offer deletion
Offer deletion SHALL remain accessible without hover, use existing authorized deletion, and explain associated data removal.

#### Scenario: Delete confirmation
- **WHEN** a user cancels the deletion confirmation
- **THEN** no deletion occurs

#### Scenario: Confirmed isolated offer deletion
- **WHEN** a disposable offer is deleted
- **THEN** it disappears after refresh and related data follows the existing deletion contract

### Requirement: Multiple material files
Content and DAM ordinary material uploads SHALL support multiple selection through their existing domain upload paths, execute serially, and expose per-file outcomes with failed-only retry.

#### Scenario: Partial failure
- **WHEN** one upload fails among multiple files
- **THEN** other files retain their own results and retry does not upload successful files again

### Requirement: Multiple source documents
The shared document extraction UI SHALL accept multiple files, expose source names and individual results, permit removal, and feed combined successful text into the existing single-offer confirmation flow and knowledge import flow.

#### Scenario: Multiple documents for one offer
- **WHEN** several documents are selected and one fails extraction
- **THEN** successful text remains available with provenance, the failure is visible, and no additional offer is automatically created
