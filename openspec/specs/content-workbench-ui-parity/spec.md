# content-workbench-ui-parity Specification

## Purpose

Canonical presentation-only parity requirements for Content workbench surfaces.

## Requirements

### Requirement: Workbench parity preserves existing API boundaries

Workbench parity changes SHALL affect only presentation, existing component composition and user-facing copy; existing Content API paths, request payloads, generated content and prompt text SHALL remain unchanged.

#### Scenario: Existing workbench action is used
- **WHEN** a user changes a dropdown, opens Strategy Simulations, or navigates Brand Assets
- **THEN** the page uses the existing API/helper and preserves the existing request payload and result semantics.

#### Scenario: UI copy is normalized
- **WHEN** the page renders a user-facing label or placeholder
- **THEN** it uses the current business wording and does not alter user-entered text, generated content, stored presets or model prompts.

### Requirement: Workbench parity is verified at desktop and narrow widths

The affected Topic Studio, Script Studio, Strategy Simulations and Brand Assets surfaces SHALL remain usable without horizontal overflow at desktop and narrow widths, with focused static regressions for the changed presentation.

#### Scenario: Narrow workbench is rendered
- **WHEN** the page is opened at a narrow viewport
- **THEN** controls remain reachable, dropdowns remain associated with their triggers, and no horizontal overflow is introduced.
