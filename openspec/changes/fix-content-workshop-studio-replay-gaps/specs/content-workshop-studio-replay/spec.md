## ADDED Requirements

### Requirement: Generation preview reports layered context truthfully
The system MUST expose a safe context-preview summary for the selected Offer/Strategy/Knowledge/Asset context and separately report whether applicable BrandKit voice and Memory surfaces were resolved and injected; it MUST NOT expose raw private prompt content or claim a layer was injected when the generator did not receive it.

#### Scenario: Preview includes configured BrandKit and Memory
- **WHEN** a selected Offer has an applicable BrandKit and active Memory entries
- **THEN** the preview reports their safe counts/availability and injection status, while Topic/Script/Image generation continues to reuse the existing per-surface prompt injection path

#### Scenario: Layer is absent or not applicable
- **WHEN** no effective BrandKit voice or applicable Memory exists
- **THEN** the preview shows an explicit absent/empty state and the generator omits that layer without silently using stale data

### Requirement: Topic Plan is one persisted fact
The system MUST render a newly generated Topic Plan through its persisted ID and MUST NOT create or present a second complete fact merely because the same object is visible in the generation result and history sections.

#### Scenario: Generation result is added to history
- **WHEN** a new Topic Plan is persisted and the page refreshes or switches sections
- **THEN** the result card and history entry refer to one `topic_plan_id`, with one canonical full presentation and a secondary link/status entry at most

#### Scenario: Existing title is generated again
- **WHEN** the generator returns a title already represented by the same Offer/Strategy/language scope
- **THEN** persistence identity remains authoritative: the UI merges only equal `topic_plan_id` values and MUST NOT merge two distinct persisted facts merely because their titles match

### Requirement: Workbench API and deletion semantics are coherent
The system MUST expose the running paths declared by OpenAPI and MUST make UI success reflect the persisted lifecycle of the Creation and its related publishing job, knowledge item, asset, and strategy data.

#### Scenario: Offer wizard commits Offer and selected Knowledge atomically
- **WHEN** the user submits the existing “创建并写入知识库” action after reviewing inferred suggestions
- **THEN** one server-side application command reuses the existing Offer and Knowledge services in one transaction, returns the persisted Offer and Knowledge IDs together, and leaves neither a partial Offer nor partial Knowledge set after failure, disconnect, or safe retry

#### Scenario: Strategy recommendations are read after save
- **WHEN** a Strategy Unit is saved and the related coverage/recommendation endpoints are read
- **THEN** the declared Content path returns 200 with real data or a business empty state, not an undocumented 404

#### Scenario: Creation deletion has related publishing data
- **WHEN** an authorized user deletes a Creation with related publishing records
- **THEN** the service applies the documented cascade or clearly reports the remaining cleanup action; the UI never reports complete deletion while an orphaned job remains

#### Scenario: Knowledge deletion is replayed
- **WHEN** an acceptance knowledge item is deleted through API and UI
- **THEN** list and detail reads agree after refresh, and the exact disposable item is gone without affecting unrelated knowledge

#### Scenario: Asset deletion owns its parse task lifecycle
- **WHEN** an authorized user deletes an Asset that has a queued or terminal `asset.parse` TaskRun
- **THEN** the public delete removes the exact Asset's parse TaskRun before the Asset fact, while leaving unrelated TaskRuns unchanged

### Requirement: Studio failures are business-readable and state-safe
The system MUST map provider, parser, unsupported-platform, empty-result, and cleanup failures to stable business copy while preserving the underlying failed status and audit records; mode changes and removed references MUST clear stale transient UI state.

#### Scenario: Extract-text cannot parse a remote page
- **WHEN** extract-text returns a parser or unsupported-page error
- **THEN** the UI shows a stable localized explanation, preserves the input for retry, and does not create a fake successful object

#### Scenario: Oransim platform is unsupported
- **WHEN** a prediction TaskRun fails because the selected platform is unsupported
- **THEN** the Creation/TaskRun remain failed and the UI explains the unsupported platform without displaying raw English exception text as the only message

#### Scenario: Cover suggestion is empty
- **WHEN** cover suggestion returns 200 with empty brief/tags/assets
- **THEN** the UI shows an explicit no-suggestion state and retry action without reusing old values

#### Scenario: Mode or reference changes after failure
- **WHEN** the user changes poster/brief mode or removes a reference after a failed image operation
- **THEN** stale failure/QR/reference status is cleared immediately and reload is not required to make the form truthful

### Requirement: Right Codes reuses the existing asynchronous ImageProvider boundary
The image runtime MUST support Right Codes through the existing ImageProvider/ImageJob/Asset boundary using `POST /draw/v1/images/generations` with `async=true`, site-level `GET /v1/tasks/{task_id}` bounded polling, and a configurable model defaulting to `gpt-image-2`; it MUST not create a parallel frontend request path or write provider secrets to repository artifacts or `.env` files.

#### Scenario: Text-to-image submission
- **WHEN** a valid image job selects the Right Codes provider
- **THEN** the adapter submits the existing normalized prompt/model/size payload with `async=true`, stores the provider task reference server-side, and polls only within the configured bound

#### Scenario: Reference-image or refine submission
- **WHEN** the existing reference-image or refine path selects Right Codes
- **THEN** it reuses the same provider abstraction and ImageJob state machine, preserving reference/parent metadata and not requiring frontend changes

#### Scenario: Provider task completes
- **WHEN** the bounded poll observes `completed` with a usable URL or base64 result
- **THEN** the existing Asset/ImageJob persistence path stores the image and records completed evidence without exposing the provider credential

#### Scenario: Provider task times out or fails
- **WHEN** submission or polling times out, returns an invalid result, or reports failure
- **THEN** the ImageJob remains `failed`/retryable with stable business error copy and no placeholder completed artifact

### Requirement: Asset file availability is a derived business projection
The existing Asset API MUST derive file availability from the persisted source reference and the currently readable storage object without rewriting historical rows or fabricating replacement files. Local file-backed Assets expose `availability=available|unavailable`; DAM references preserve their source `available|unavailable|deleted` projection. Image Assets additionally expose `preview_availability=available|fallback|unavailable`.

#### Scenario: Original and thumbnail are available
- **WHEN** both the Asset `storage_uri` and `preview_uri` resolve to readable files
- **THEN** detail/list/search return `availability=available` and `preview_availability=available`, and existing preview, download and reuse actions remain enabled

#### Scenario: Only the thumbnail is missing
- **WHEN** the original file is readable but the configured thumbnail is absent or no thumbnail was generated
- **THEN** the Asset remains `availability=available`, reports `preview_availability=fallback`, and the existing thumbnail endpoint serves the original once without a client-side thumbnail-to-file retry chain

#### Scenario: The original file is missing
- **WHEN** the original file is absent, whether a thumbnail still exists or not
- **THEN** the Asset detail remains readable as historical metadata but reports `availability=unavailable`; the Image Studio labels it “历史文件不可用” and disables preview, download, reuse and refine actions that require the original bytes

#### Scenario: Both original and thumbnail are missing
- **WHEN** neither referenced object is readable
- **THEN** `preview_availability=unavailable`, the UI renders a stable non-image state, and refresh does not trigger repeated file requests or convert the failure into success

### Requirement: A generated Asset owns its persisted bytes
Once an ImageJob result is registered through the existing generated Asset path, the Asset lifecycle MUST own the persisted file. Deleting only the ImageJob history MUST preserve bytes referenced by the Asset; deleting the Asset through the public Asset API removes its files and metadata. A job without a generated Asset may continue to clean up its own temporary output.

#### Scenario: ImageJob is deleted before its generated Asset
- **WHEN** a completed job has a valid `generated_asset_id` and the job is deleted
- **THEN** the job and its owned TaskRuns are removed but the Asset file remains readable until the Asset itself is deleted

### Requirement: Temporary reference uploads are deletable
Temporary `supplemental`/`qr` reference uploads MUST have an exact-ID deletion or TTL cleanup path that covers cancel, failure, mode switch, and refresh, without deleting user-owned permanent Assets.

#### Scenario: Upload is removed before generation
- **WHEN** a user removes a temporary reference chip
- **THEN** the server cleanup records the exact upload ID as deleted/expired and a subsequent list does not return the temporary file

#### Scenario: Generation fails after upload
- **WHEN** a poster/cover job fails or is cancelled after temporary uploads are created
- **THEN** cleanup runs or the TTL path is recorded, and no shared upload residue is counted as a successful asset

### Requirement: Final workshop evidence is current and disposable
The acceptance replay MUST prove BrandKit file suggestion and Knowledge QA against fresh `acceptance-` Offer-scoped facts, and MUST prove image outcomes only through the currently configured real Provider; every local fixture MUST be reread and deleted by exact ID.

#### Scenario: Brand voice file suggestion has valid and invalid branches
- **WHEN** a disposable BrandKit receives one unsupported file and one valid brand text file through the browser
- **THEN** the invalid request returns a stable failure without mutation, the valid request returns a reviewable suggestion that can be saved and reread, and the exact BrandKit/Offer are removed

#### Scenario: Knowledge QA cites the disposable knowledge fact
- **WHEN** an Offer with an exact disposable Knowledge item is queried through the non-streaming API and browser SSE form
- **THEN** both paths return a real answer/reference or a truthful Provider failure, never a synthesized fallback, and the Knowledge item and Offer are removed and reread missing

#### Scenario: Current Provider replay is bounded
- **WHEN** Article cover or Image Studio submits to the injected image Provider
- **THEN** each matrix item uses at most four submissions and at most 30 polls per submission, records the real completed or failed state, and never creates a placeholder completed ImageJob or Asset

### Requirement: KOL filtering and writes are pagination- and reentry-safe
The KOL profile list MUST apply active, inactive, or all-state filtering before pagination and counting. KOL profile and workspace-relation forms MUST prevent in-flight reentry, while the API MUST map duplicate unique business keys to a stable conflict response instead of an unhandled server error.

#### Scenario: Inactive profiles span a later unfiltered page
- **WHEN** active profiles fill the first unfiltered page and an inactive profile would otherwise appear only on a later page
- **THEN** selecting inactive returns that profile on the first filtered page with an inactive-only total and no client-side false empty state

#### Scenario: Profile save is double-clicked
- **WHEN** a user clicks the KOL profile save action twice before the first request completes
- **THEN** the client sends at most one in-flight create request, keeps the action disabled until completion, and leaves any real failure visible in the open Modal

#### Scenario: Successful KOL write refreshes the visible dataset
- **WHEN** a profile or relation write succeeds and the row matches the current filters
- **THEN** the existing SWR mutate completes before the Modal is dismissed as successful, and total, visible rows, relation options, and a browser refresh all describe the same persisted object

#### Scenario: A duplicate profile or relation reaches the API
- **WHEN** concurrent or repeated requests use the same profile platform/handle or workspace/profile unique key
- **THEN** at most one object is persisted and the duplicate request returns HTTP 409 with stable business-readable detail

### Requirement: Oransim execution follows explicit source intent
The system MUST persist `manual` and `content_studio` Creations without synchronously or automatically running Oransim, MUST expose an explicit not-started state, and MUST reuse the existing Strategy Simulation review API and `predict.oransim` TaskRun for user-triggered asynchronous review. `script_writer` batch generation MUST retain its existing automatic asynchronous prediction without duplicate tasks.

#### Scenario: Manual or ordinary Studio Creation is saved
- **WHEN** an authorized user saves a `manual` or `content_studio` Creation
- **THEN** the create response returns without a StrategySimulationReview, prediction payload, or prediction TaskRun and the UI shows “未仿真” rather than “等待测算”

#### Scenario: Simulation action reflects current state
- **WHEN** a user selects a Creation with no review, an existing terminal review, or an in-flight review
- **THEN** the existing action is labelled “开始仿真”, “重新评审”, or “仿真进行中” respectively, and reuses the same review API without requiring the legacy fixed label “刷新评审”

#### Scenario: User explicitly starts a simulation
- **WHEN** the user selects an unreviewed Creation in the existing Strategy Simulation page and starts the review
- **THEN** the existing review API creates one pending review, enqueues one existing `predict.oransim` TaskRun, and existing GET endpoints expose `pending/running/completed/failed` through refresh and polling

#### Scenario: Acceptance fixture retries a terminal simulation
- **WHEN** SIM-02 selects its disposable Creation with the fixture's terminal retryable review and the user clicks “重新评审”
- **THEN** the public review API creates a new pending review with one `predict.oransim` TaskRun; the fixture MUST NOT pre-seed an orphan `pending` review that permanently disables the action, and only the new real runtime result may count as simulation success

#### Scenario: Script batch finishes generation
- **WHEN** `script_writer` persists a batch Creation
- **THEN** its existing automatic prediction task remains queued exactly once and the generic Creation create path does not synchronously run or duplicate the same prediction

### Requirement: Creation deletion removes simulation children atomically
The system MUST treat StrategySimulationReview and Creation-scoped prediction TaskRuns as child resources of the Creation and MUST remove them in the same public deletion lifecycle while retaining only safe existing Content audit facts.

#### Scenario: Creation with simulation data is deleted
- **WHEN** an authorized user deletes a Creation with pending or terminal reviews and prediction TaskRuns
- **THEN** the exact reviews and TaskRuns whose `entity_type` is `creation` are removed before the Creation, subsequent API reads return 404 or empty, and PostgreSQL contains no orphan requiring manual compensation

#### Scenario: Another entity uses the same UUID value
- **WHEN** an unrelated TaskRun has the same `entity_id` value but a different `entity_type`
- **THEN** Creation deletion leaves that unrelated task unchanged

## Traceability

`ISSUE-09→WORK-03`, `ISSUE-10→OFFER-07`, `ISSUE-12→BRAND-04`, `BRAND-05→最终独立文件 fixture`, `ISSUE-13→KNOW-03`, `KNOW-04→最终独立 QA fixture`, `ISSUE-14→KOL-02`, `ISSUE-38→KOL-03/PAGING-01`, `ISSUE-39→KOL-04/CONCUR-01`, `ISSUE-15→STUDIO-01`, `ISSUE-16/17→STUDIO-01`, `ISSUE-18/19→STUDIO-02/STUDIO-05`, `ISSUE-20→STUDIO-03`, `ISSUE-21/22→STUDIO-05`, `ISSUE-27/28→文档基线`, `ISSUE-37→ASSET-AI-01`, `ISSUE-53→WORK-05/SIM`, `ISSUE-54→WORK-06/Creation cleanup`, `ISSUE-65→STUDIO-05/BROWSER-01`.
