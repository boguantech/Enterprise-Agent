## ADDED Requirements

### Requirement: Web surfaces are enumerated by state, not only by route

The Web surface inventory SHALL enumerate every reachable page and, for each, every distinct interactive and data state, before any state is treated as verified. A route that renders its first screen without error SHALL NOT be reported as covering that page.

State entries SHALL be classified on five axes so that "every state" is countable rather than rhetorical: data state, permission state, interaction state, form state, and visual state.

#### Scenario: Inventory completeness is counted

- **WHEN** the inventory is published
- **THEN** it reports the number of `page.tsx` routes, the number of state entries, and the number of state entries with a screenshot, and the taken, untaken and unreachable counts sum to the total

#### Scenario: A route's first screen is mistaken for full coverage

- **WHEN** a page has only its default state captured
- **THEN** its tabs, drawers, dialogs, dropdowns, pagination, filters, view switches and form states are recorded as untaken rather than implied to be covered

### Requirement: Screenshot evidence is state-addressable

Each captured state SHALL be addressable by a stable state identifier, and the screenshot file name SHALL be that identifier. A sidecar record SHALL accompany every capture.

#### Scenario: A defect is reported against a state

- **WHEN** a visual or functional defect is found
- **THEN** the report names the state identifier, the screenshot file, the viewport, and the container revision under which the capture was taken

#### Scenario: Concurrent writers invalidate evidence

- **WHEN** any file that the running frontend or API serves has been modified after the captured container started
- **THEN** the capture SHALL NOT be reported as evidence, and the drift SHALL be recorded with the affected file and its fingerprint

### Requirement: Objective defects and subjective opinions are reported separately

A defect report SHALL separate objectively measurable defects from subjective design opinions, and SHALL NOT present a subjective opinion as a confirmed defect.

#### Scenario: Measurable defect

- **WHEN** an element overflows its container, text is truncated, elements overlap, contrast is insufficient, or an empty state is absent
- **THEN** the finding is classified objective and cites the pixel or DOM measurement that establishes it

#### Scenario: Design opinion

- **WHEN** the finding is about aesthetics, tidiness, or spacing harmony
- **THEN** the finding is classified subjective, states the basis, and is not counted as a defect

### Requirement: Acceptance-fixture artifacts are not reported as product defects

Artifacts produced by the capture harness itself SHALL be excluded from product findings.

#### Scenario: Framework prefetch is aborted by navigation

- **WHEN** the harness navigates away and Next.js aborts an in-flight prefetch request
- **THEN** that aborted request is recorded as a fixture artifact and is not reported as a failed product request

#### Scenario: Credential and environment conditions

- **WHEN** a signin attempt returns the rate limiter's 429, or a required service is unhealthy
- **THEN** the condition is recorded as an environment blocker with zero side effects, and is not recorded as a product failure

### Requirement: The inventory is scoped to the Web desktop presentation

The inventory SHALL cover the Web desktop presentation at a single 1440x900 viewport. App-client presentation, narrow viewports, and wider desktop viewports SHALL NOT be acceptance criteria for this capability.

#### Scenario: Narrow viewport is observed

- **WHEN** a narrow viewport is captured
- **THEN** it is recorded as optional observation only and does not contribute to any pass or fail conclusion

#### Scenario: A second desktop width is proposed

- **WHEN** a wider desktop viewport such as 1920x1080 is proposed
- **THEN** it is treated as an optional extra and does not become a required capture

### Requirement: Empty and failure states are produced without fabricating data

Empty and failure states SHALL be produced in an isolated acceptance stack rather than by mutating a shared environment, and SHALL NOT be produced by writing fabricated rows to the database.

#### Scenario: An empty state is needed

- **WHEN** a page's empty state cannot be reached with the seeded dataset
- **THEN** it is produced in the isolated stack, either through a naturally empty filter combination or through an isolated workspace, and the main stack stays read-only

#### Scenario: A failure state is needed

- **WHEN** a request failure must be captured
- **THEN** it is produced by aborting the request read-only, and the report marks it as injected rather than as a real fault

#### Scenario: The isolated stack is torn down

- **WHEN** a round finishes
- **THEN** the isolated stack is removed with its volumes and the main stack is confirmed unaffected

### Requirement: Permission states are captured across the full identity set

Permission states SHALL be captured across all seven seeded identities, and the signin rate limit SHALL be respected by reusing session state rather than repeating signins.

#### Scenario: An identity set is needed for permission states

- **WHEN** permission and read-only states are captured
- **THEN** all seven identities are covered, session state is reusable within a run, and any 429 is recorded as an environment condition rather than a product defect

### Requirement: Findings carry a matrix-mapping column

The inventory SHALL be delivered independently of the four-state matrix while leaving each state entry traceable to a matrix identifier where one exists.

#### Scenario: A state entry is reported

- **WHEN** a state entry is recorded
- **THEN** it carries a column naming the matrix identifier it could be folded into, or an explicit empty value when none applies
