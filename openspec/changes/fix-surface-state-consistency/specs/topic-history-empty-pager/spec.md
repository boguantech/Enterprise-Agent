## ADDED Requirements

### Requirement: Empty topic history shows no pager
The topic history MUST render its pager and its "（第 N 页）" heading only when the history total is greater than zero.

#### Scenario: Topic history is empty
- **WHEN** the topic history total is zero
- **THEN** neither the pager nor the page indicator heading is rendered

#### Scenario: Topic history has entries
- **WHEN** the topic history total is greater than zero
- **THEN** the pager and the page indicator heading are rendered
