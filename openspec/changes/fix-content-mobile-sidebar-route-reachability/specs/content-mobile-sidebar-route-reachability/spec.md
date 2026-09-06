## ADDED Requirements

### Requirement: Mobile Content routes are proven through visible sidebar interactions
The acceptance replay MUST verify all 13 shipped Content routes at 390×800 through ordinary user-visible sidebar and accordion clicks, and MUST NOT treat a hidden mounted link as an expanded interactive target.

#### Scenario: Target link is in the collapsed accordion group
- **WHEN** the next route link exists in the DOM but is not visible
- **THEN** the replay clicks the owning accordion group, waits for the link to be visible, and then performs a normal link click without `force`

#### Scenario: Route crosses from enterprise assets to creation tools
- **WHEN** the sequential replay moves from “内容工坊” to “选题工坊”
- **THEN** it visibly expands “创作工具”, reaches `/content/topic`, and continues through article, script, and image routes

#### Scenario: Every shipped route remains usable at mobile width
- **WHEN** each of the 13 labels is clicked at 390×800 with a real authenticated cookie
- **THEN** the browser reaches the declared route, shows no application error, and the document has no horizontal overflow

### Requirement: Product changes require a corrected replay failure
The implementation MUST preserve the current Dashboard shell unless a replay using the required visible interaction sequence still proves a pointer-interception or reachability defect.

#### Scenario: Corrected acceptance harness passes
- **WHEN** visibility-based expansion and ordinary clicks reach all 13 routes
- **THEN** ISSUE-33 is classified as an acceptance-harness defect and no Dashboard product code is changed

#### Scenario: Corrected acceptance harness still fails
- **WHEN** a visible target link cannot be clicked normally or the intended route is not reached
- **THEN** the failure remains bound to `ISSUE-33 / SHELL-04` and a minimal Dashboard-shell correction is permitted before rerunning only the affected IDs
