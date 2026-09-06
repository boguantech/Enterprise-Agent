## ADDED Requirements

### Requirement: Settings runtime routing must be accepted through public DOM and API boundaries
Settings acceptance SHALL verify the real Oransim health proxy and the user-visible `/settings` page at desktop and narrow widths. Static source presence, private React state, Docker inspection, or a historical screenshot MUST NOT substitute for the public API response and browser DOM/interaction evidence.

#### Scenario: Real health metrics are visible
- **WHEN** Oransim `GET /api/health` returns current process memory and in-flight prediction count through Content `GET /health/oransim`
- **THEN** `/settings` displays those values and does not display invented active-connection or environment-projection fields

#### Scenario: Settings is accepted at desktop and narrow widths
- **WHEN** an authenticated administrator opens `/settings` at desktop and narrow viewports and navigates through scene, Oransim, and publishing panels
- **THEN** the page has no document-level horizontal overflow, obsolete controls and internal keys are absent, scene selection remains keyboard/click operable, and publishing capability text reflects the real capabilities response

#### Scenario: External readiness remains unavailable
- **WHEN** a publishing provider, browser worker, account, or other external prerequisite is unavailable
- **THEN** acceptance records the stable blocking reason and leaves the affected action disabled without replacing the response with a hard-coded success state
