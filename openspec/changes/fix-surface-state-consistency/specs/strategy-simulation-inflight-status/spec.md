## ADDED Requirements

### Requirement: A simulation card shows one status
While a strategy simulation review is pending or running, the card badge MUST show the in-flight status and MUST NOT show a stored verdict from an earlier review.

#### Scenario: A review is in flight
- **WHEN** the latest review status is pending or running
- **THEN** the badge reads the in-flight status and the card does not also present a conflicting stored verdict

#### Scenario: A review has completed
- **WHEN** the latest review is no longer pending or running
- **THEN** the badge shows the stored verdict as before
