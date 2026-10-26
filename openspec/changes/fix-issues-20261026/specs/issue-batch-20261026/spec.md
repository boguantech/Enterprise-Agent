## ADDED Requirements

### Requirement: Review commands identify an approval cycle
Review commands SHALL carry the observed task version and SHALL scope stable idempotency to that cycle. DAM SHALL replay an identical successful command without changing task/resource versions or emitting another event. A stale version SHALL fail without changing the current cycle.

#### Scenario: Editing and approving a local script again
- **WHEN** an approved or rejected local Script is edited and resubmitted using its existing ReviewTask
- **THEN** the next review can complete independently of the previous cycle receipt and both review entry points display the same fact

### Requirement: Review and video surfaces display business facts
Existing review/video projections SHALL provide safe current business identities and times, associated script information and current rejection reason. UI columns SHALL correspond to their header and missing values SHALL remain explicit.

#### Scenario: Viewing a rejected script or finished video
- **WHEN** the user views a rejected script or a finished video
- **THEN** the saved current reason and actual uploader/reviewer information appear in their respective fields without substituting a script title for a person

### Requirement: Finished video upload preserves one task identity
Finished-video submission SHALL require an approved source script, SHALL prevent simultaneous repeat submission, and SHALL retain its task identity during recoverable failure. Retry SHALL read the existing task before deciding which step to resume.

#### Scenario: Repeated click and lost confirmation response
- **WHEN** a user repeats submission or retries after the confirmation response was lost
- **THEN** one task and one finished video are created and the list is refreshed from server facts

### Requirement: DAM upload has explicit capacity and errors
DAM SHALL accept files up to 500 MiB with a 520 MiB object request budget and SHALL reject larger files before persistence. HTTP 413 SHALL be reported as capacity rejection; expired credentials SHALL be distinguished and recovered using task facts. Upload and preview preparation SHALL avoid full-file duplication in memory.

#### Scenario: A large TIFF and an oversized file
- **WHEN** a valid TIFF below 500 MiB or a file above the limit is selected
- **THEN** the first follows the real storage path and the second is rejected clearly without creating upload resources

### Requirement: Visual lists use real derived previews
Both domains SHALL reuse existing thumbnail generation/storage. Generated Content images SHALL persist a derived preview rather than label the original as a thumbnail. Historical repair SHALL be Workspace-scoped, default to dry-run and preserve originals.

#### Scenario: Missing historical DAM cover and generated Content image
- **WHEN** approved scoped repair or current generation executes
- **THEN** a real smaller preview is stored and rendered and original byte sizes and downloads remain intact

### Requirement: Text rendering respects the approved scope
Review details SHALL reuse the existing safe Markdown renderer and available snapshot body. Assistant prompts SHALL instruct new output to use unambiguous emphasis delimiters; existing assistant messages and Markdown parsing SHALL remain unchanged.

#### Scenario: Historical proposal and new assistant response
- **WHEN** a proposal is read or a new assistant response is generated
- **THEN** the proposal renders available Markdown structure and the new-output instruction avoids punctuation-adjacent emphasis without rewriting old responses

### Requirement: Folder download state belongs to its target
The existing single folder download operation SHALL identify its target folder and Workspace. Only its target SHALL display packing and completion/failure SHALL release the state.

#### Scenario: Downloading folder A beside folder B
- **WHEN** A is being packed
- **THEN** B does not display packing and no extra B task is created
