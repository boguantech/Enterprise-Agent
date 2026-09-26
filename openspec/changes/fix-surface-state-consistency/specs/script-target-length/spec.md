## ADDED Requirements

### Requirement: Script mode exposes an adjustable target length
Script mode MUST offer the same target-length input as article mode, bounded from 50 to 5000, and MUST default that value to 180. Article mode MUST keep its existing input and default.

#### Scenario: Script mode opens
- **WHEN** the user opens script mode
- **THEN** the target length shows 180 and can be changed to any value from 50 to 5000

#### Scenario: A script is generated
- **WHEN** the user generates a script after setting a target length
- **THEN** the submitted request carries that target length

#### Scenario: Article mode is used
- **WHEN** the user opens article mode
- **THEN** the target-length input and its default behave exactly as before
