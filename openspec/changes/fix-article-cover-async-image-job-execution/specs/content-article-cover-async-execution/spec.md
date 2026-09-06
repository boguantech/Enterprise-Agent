## ADDED Requirements

### Requirement: Article cover submission returns a persistent ImageJob promptly
The system MUST create the existing Article-cover ImageJob before Provider execution, enqueue the exact job on the existing worker, and return a pending response without holding the browser request through generation.

#### Scenario: Valid cover request is submitted
- **WHEN** an authorized user submits a valid Article cover request
- **THEN** the API returns the exact `pending` ImageJob promptly and one TaskRun references that job without creating a second ImageJob

#### Scenario: Repeated page polling occurs
- **WHEN** the browser polls the returned job ID
- **THEN** every response describes the same persisted job as pending, processing, completed, or failed and polling does not resubmit Provider work

### Requirement: Worker execution preserves the current ImageJob and Asset contract
The worker MUST run the existing ImageProvider/Asset/Creation-cover persistence path against the pre-created ImageJob and MUST NOT create a placeholder completed fact.

#### Scenario: Provider completes
- **WHEN** the real Provider returns usable image bytes within the bound
- **THEN** the same ImageJob becomes completed, the existing Asset is persisted, the Creation cover URL is updated, and ordinary DTOs omit Provider task/credential details

#### Scenario: Provider fails or times out
- **WHEN** submission, polling, result download, or the whole-operation deadline fails
- **THEN** the same ImageJob becomes failed/retryable with stable business copy and no completed Asset or fake cover URL

#### Scenario: Worker restarts
- **WHEN** execution is interrupted with the TaskRun/ImageJob non-terminal
- **THEN** existing stale-task recovery resumes or truthfully fails the exact work without duplicating the job

### Requirement: Provider execution is bounded in polls and wall-clock time
The system MUST use at most 30 status polls per submission and MUST apply a whole-operation deadline so individual HTTP timeouts cannot multiply into an unbounded request.

#### Scenario: Upstream poll socket stalls
- **WHEN** a status request does not return inside its per-call timeout
- **THEN** execution reaches a stable failed state within the whole-operation deadline rather than holding the browser request

#### Scenario: Thirty polls remain non-terminal
- **WHEN** all permitted polls return pending/running
- **THEN** the ImageJob becomes failed/retryable with timeout copy and no placeholder result

### Requirement: STUDIO-02 replay is current, limited, and cleanable
The acceptance replay MUST use no more than two newly authorized real Provider submissions and MUST delete every disposable object by exact ID.

#### Scenario: Current real Provider replay
- **WHEN** STUDIO-02 is replayed after the async fix
- **THEN** the browser observes the exact ImageJob to a real terminal state, refresh rereads the same result, and the run records no more than two submissions and 30 polls per submission

#### Scenario: Fixture cleanup
- **WHEN** the replay finishes or fails
- **THEN** the exact ImageJob, generated Asset if any, Creation, Offer, and bound acceptance TaskRun are deleted through public APIs and reread missing without changing unrelated baseline facts
