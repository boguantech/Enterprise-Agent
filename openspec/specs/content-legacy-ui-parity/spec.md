# content-legacy-ui-parity Specification

## Purpose

Canonical presentation-only parity requirements for Offer creation, extraction and Image Studio.

## Requirements

### Requirement: Legacy parity reuses current Content surfaces

Offer creation, file extraction and Image Studio parity SHALL reuse the existing Content components, API helpers and request paths; no new upload, image-generation, backend, ORM or authentication capability SHALL be introduced.

#### Scenario: Offer creation follows the existing command
- **WHEN** a user completes the Offer creation wizard
- **THEN** the flow uses the existing atomic Offer plus Knowledge command and preserves its payload and terminal behavior.

#### Scenario: Shared extraction dropzone is rendered
- **WHEN** a user opens Offer or Knowledge file extraction
- **THEN** both surfaces use one existing full-width dropzone component and the same extraction request path.

### Requirement: Image Studio parity is responsive and presentation-only

Image Studio parity SHALL consolidate the existing control rail and heading without exposing platform-owned advanced settings or changing generation semantics.

#### Scenario: Image Studio is opened on narrow viewport
- **WHEN** the page is rendered at a narrow width
- **THEN** the control rail remains reachable without horizontal overflow and generation uses the existing request path.
