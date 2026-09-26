## ADDED Requirements

### Requirement: Media tag writes are reachable from the authorized browser surface
The DAM tag capability SHALL be reachable through the existing signed service contract and the existing Content proxy, without a second data path: an authorized editor SHALL be able to write structured tags on a media file, maintain the workspace tag dimension/option catalog, read the AI tagging outcome of a media file, and request a fresh AI tagging run. Every such route SHALL enforce the actor's current role at the DAM boundary (tag write and dimension create require editor capability; dimension/option update and delete require admin capability), and SHALL return a business-readable failure instead of a fabricated success.

#### Scenario: Editor writes structured tags
- **WHEN** an authorized editor submits tag option ids (and an optional city value) for a media file through the browser surface
- **THEN** the DAM tags are replaced, the lifecycle event is emitted through the existing outbox, and the media projection returned to the browser reflects the persisted tags on re-read

#### Scenario: Catalog maintenance is role-bounded
- **WHEN** an actor without the required DAM role attempts to create, update or delete a tag dimension or option
- **THEN** the request is rejected with a business-readable authorization failure and no catalog row is written

#### Scenario: Unauthorized or unbound actor
- **WHEN** the signed actor is not an active member of the workspace
- **THEN** every tag write and AI-tagging route fails closed and no state changes

### Requirement: AI tagging outcome is observable and re-runnable
The AI visual tagging result of a media file SHALL be observable to the authorized operator, including its terminal state, attempt count and failure reason, and SHALL be re-runnable through the existing worker claim mechanism without creating a new queue or task type.

#### Scenario: Failed tagging is explainable
- **WHEN** AI tagging has failed for a media file
- **THEN** the operator can read a real terminal status together with the recorded attempt count and error, and no success is fabricated

#### Scenario: Operator re-runs tagging
- **WHEN** an authorized operator requests a fresh tagging run for a media file
- **THEN** the existing upload-task row returns to the pending state and the existing DAM worker claims it again, with no second queue or task type introduced

#### Scenario: Tagging state is honest while work is outstanding
- **WHEN** tagging has been requested but has not completed
- **THEN** the reported state reflects that outstanding work rather than a completed or fabricated value
