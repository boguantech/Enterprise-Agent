## ADDED Requirements

### Requirement: Brand voice suggestion is a persistent asynchronous job
The system MUST persist an authorized BrandKit voice suggestion request before AI execution, return an exact job ID promptly, and execute the existing `brandkit_extract` adapter outside the browser request.

#### Scenario: Valid file is submitted
- **WHEN** an authorized user submits a supported brand file for a BrandKit
- **THEN** the API returns a persistent `pending` job without waiting for the suggestion and the worker transitions the same job through `running` to a terminal state

#### Scenario: Worker or Provider fails
- **WHEN** extraction or the selected adapter fails or times out
- **THEN** the same job becomes `failed` with stable business copy and no BrandKit mutation or simulated suggestion

#### Scenario: Worker restarts with stale work
- **WHEN** the process restarts while a job is non-terminal
- **THEN** existing recovery either requeues the exact job or marks it truthfully failed without creating a second submission

### Requirement: Suggestion results are safe and review-only
The system MUST expose only an owner-scoped safe job projection and MUST NOT automatically save a completed suggestion into the BrandKit.

#### Scenario: Completed suggestion is read
- **WHEN** the exact job completes and its authorized owner polls it
- **THEN** the response contains the reviewable suggestion and safe status/timestamps but omits source content, URL, credentials, raw Provider data, TaskRun params, artifact/debug refs, user ID, and workspace ID

#### Scenario: User accepts the suggestion
- **WHEN** the user reviews and saves the returned suggestion
- **THEN** the existing BrandKit update API persists the edited value and refresh reread returns the same value

#### Scenario: Unauthorized job read
- **WHEN** a user without BrandKit scope requests a job
- **THEN** the API returns the existing not-found/forbidden boundary without revealing job existence or content

### Requirement: Cancellation and cleanup are exact
The system MUST support cancellation and exact deletion of disposable suggestion jobs and their temporary source without affecting permanent Assets or unrelated jobs.

#### Scenario: Pending or running job is cancelled
- **WHEN** the owner cancels a non-terminal job
- **THEN** cancellation is recorded on the exact job, any late result is discarded, and the temporary source is removed

#### Scenario: Terminal job is deleted
- **WHEN** the owner deletes a completed, failed, or cancelled job
- **THEN** the exact job and temporary source are removed and a subsequent job GET returns 404

#### Scenario: Disposable BrandKit is cleaned
- **WHEN** an `acceptance-` BrandKit and Offer are deleted after replay
- **THEN** all bound suggestion jobs are absent while unrelated baseline counts and permanent Assets remain unchanged

### Requirement: Browser replay is current and bounded
The BrandKit UI MUST use the asynchronous job endpoints with condition-based bounded polling and MUST show truthful pending, failed, cancelled, and completed states.

#### Scenario: Valid and invalid BRAND-05 branches
- **WHEN** the current real-cookie browser replay submits an unsupported file and then a supported `acceptance-` file
- **THEN** the invalid branch does not mutate the BrandKit, the valid branch reaches a real terminal job, successful output can be saved/reread, and every fixture is deleted by exact ID

#### Scenario: Browser polling deadline expires
- **WHEN** the exact job remains non-terminal through the UI polling deadline
- **THEN** the page reports that processing has not completed, does not resubmit automatically, and does not display a fallback suggestion
