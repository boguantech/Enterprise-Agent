## ADDED Requirements

### Requirement: 双平台事实核验必须可追踪并串行收口
系统 MUST 为本变更的每个任务和每个 Requirement/Scenario 建立实现文件、测试文件和真实证据映射；checkbox 不能单独证明完成。真实验收 MUST 按公众号只读验证与用户手动发送、小红书只读 reconciliation、用户从同一 Profile 手动发布小红书草稿、只读确认真实 note ID、指标读取的顺序执行。任何任务、场景或真实证据缺失时，变更 MUST 保持“不适合归档”。

#### Scenario: 真实发送由用户完成
- **WHEN** 公众号或小红书草稿需要从草稿态变为公开内容
- **THEN** 系统只能提供同一账号会话、草稿入口和只读核验能力，用户必须亲自点击发送，系统不得调用 direct publish、freepublish、群发或代替用户点击发送

#### Scenario: 事实核验矩阵不完整
- **WHEN** 任一任务、Requirement、Scenario 缺少实现映射、测试映射或真实证据
- **THEN** 审计结论为“不适合归档”，并保留原始失败/歧义状态，不得通过勾选 tasks.md 收口

### Requirement: Draft confirmation is evidence-backed
The system MUST treat a platform draft as successful only after exactly one candidate is identified by account, content identity, baseline exclusion, and a bounded submission/poll time window, and a platform detail or edit response confirms the draft state.

#### Scenario: Unique draft is confirmed
- **WHEN** the adapter returns one candidate with a stable remote ID, parseable platform timestamp, matching content identity, and a detail response whose state is a draft
- **THEN** the TaskRun and `remote_refs.external_execution` are recorded as `draft_saved` with the remote ID, confirmation time, time window, and evidence references

#### Scenario: Same-title candidates are ambiguous
- **WHEN** the platform returns two or more candidates that cannot be separated by remote ID, content identity, or time window
- **THEN** the TaskRun is recorded as `manual_required` or `failed`, with candidates in sanitized evidence and without `remote_id` or `draft_saved`

#### Scenario: Candidate lacks platform confirmation
- **WHEN** a list row has an ID but the detail/edit response lacks a recognized draft state or parseable timestamp
- **THEN** the system MUST NOT report success and MUST preserve the raw response and parser failure reason

#### Scenario: Xiaohongshu returns a browser-local draft
- **WHEN** OpenCLI returns a Xiaohongshu `s:<uuid>` row sourced from the current Profile's IndexedDB
- **THEN** the system MUST report `local_draft_saved` after a unique baseline/time/content match, MUST explain that the item is visible only in the same browser Profile, and MUST NOT expose that key as a platform `remote_id`, `platform_draft_confirmed`, or metrics identity

#### Scenario: Local draft is accepted without platform remote ID
- **WHEN** a Xiaohongshu local draft has complete same-Profile evidence but no public note ID
- **THEN** the TaskRun and publishing ledger MUST treat `local_draft_saved` as a successful human-handoff state, MUST retain the local draft key only inside sanitized evidence, and MUST keep metrics and platform-completed actions disabled

#### Scenario: Human publishes an accepted local draft
- **WHEN** the human publishes the accepted local draft from the same persisted Profile
- **THEN** the system MUST use the existing read-only public-note discovery TaskRun to resolve a real platform note ID before changing the ledger to `completed` or enabling metrics

#### Scenario: Unique local delta has no intrinsic saved timestamp
- **WHEN** the locked pre/post baseline contains exactly one new local key with the expected normalized title and image count, observed after the write inside the TaskRun window, but OpenCLI omits the record's own saved timestamp
- **THEN** the system MUST accept `local_draft_saved`, record the observation time as local evidence, leave `platform_timestamp` null, and MUST NOT require a screenshot

### Requirement: Draft creation is once per publishing job
The system MUST permit at most one draft-creation TaskRun for a publishing job and platform account, regardless of whether that TaskRun succeeds or fails before or after platform I/O.

#### Scenario: First TaskRun failed before platform I/O
- **WHEN** a draft-creation TaskRun already exists for the publishing job, including a preflight, validation, or login failure
- **THEN** another create request MUST be rejected and the user MUST create a new content version and publishing job if another write is required

#### Scenario: Existing result is uncertain
- **WHEN** a create TaskRun timed out, failed, or returned ambiguous evidence
- **THEN** only read-only confirmation or reconciliation may run and no administrator override may enqueue another draft write

### Requirement: Local draft handoff reuses the account browser session
The system MUST open an accepted Xiaohongshu local draft through the existing persisted platform-account Profile and one-time authenticated handoff.

#### Scenario: User opens an available local draft
- **WHEN** an authorized user selects “打开本地草稿”
- **THEN** the system prepares the existing account login TaskRun and one-time noVNC handoff, opens the correct Profile and draft-box location, and does not perform a publish action

#### Scenario: Local draft identity is returned publicly
- **WHEN** an ordinary client reads the publishing job or TaskRun
- **THEN** it MUST NOT receive the local `s:<uuid>`, Profile path, handoff token, cookie, raw adapter output, or artifact reference

### Requirement: Public observation preserves draft facts
The system MUST track public-content observation independently from the established local or platform draft confirmation.

#### Scenario: Automatic public observation starts
- **WHEN** a Xiaohongshu local draft becomes `local_draft_saved`
- **THEN** the existing read-only public-note poll starts after five minutes, uses exponential backoff for up to 24 hours, and never passes the local key as a platform remote ID

#### Scenario: User restarts public observation
- **WHEN** the user selects “已发布，重新核验” after publication, timeout, or ambiguity
- **THEN** a new 24-hour read-only poll window is created, prior TaskRuns and evidence remain immutable, and no draft creation command runs

#### Scenario: Observation fails or times out
- **WHEN** public-note discovery fails, is ambiguous, or reaches its deadline
- **THEN** the established `local_draft_saved` or `draft_saved` fact remains recorded, observation becomes failed or manual-required with a stage-specific safe error, and metrics remain disabled

### Requirement: Public note attribution is exact or explicitly confirmed
The system MUST automatically bind a public Xiaohongshu note only through same-account, exact-normalized-title, first-seen publication-window, and uniqueness checks.

#### Scenario: One exact public note appears
- **WHEN** exactly one public note with the expected normalized title first appears inside the active observation window
- **THEN** the system stores its real note ID server-side, advances the job to `completed`, and retains the public URL as evidence

#### Scenario: Human changed the title or candidates conflict
- **WHEN** automatic attribution returns zero or multiple plausible public notes
- **THEN** the system presents read-only candidates with title, publication time, counters, and public URL but without a raw note ID, and MUST NOT bind automatically

#### Scenario: Original submitter confirms a candidate
- **WHEN** the original `requested_by_user_id` confirms a public candidate
- **THEN** the selection, actor, candidate evidence, and confirmation time are audited and the confirmed real note ID becomes the metrics identity

#### Scenario: Workspace administrator takes over
- **WHEN** the original submitter is unavailable and a workspace administrator confirms a candidate
- **THEN** the authority path and administrator identity are audited before binding

### Requirement: Local draft availability is independent from history
The system MUST preserve `local_draft_saved` as historical evidence while tracking whether the local draft can currently be opened.

#### Scenario: Draft, Profile, or account becomes unavailable
- **WHEN** the local draft is deleted, browser data is cleared, the Profile is missing, or the platform account is deleted
- **THEN** historical confirmation remains unchanged, availability becomes `unavailable` with reason and observation time, and the handoff action is disabled

#### Scenario: Account with pending local drafts is deleted
- **WHEN** an authorized user deletes the platform account
- **THEN** deletion is allowed, affected local handoffs become unavailable, and immutable TaskRun and evidence records remain readable

### Requirement: Local draft capacity is checked before writing
The system MUST prevent Xiaohongshu from evicting older local drafts implicitly.

#### Scenario: Local draft store is full
- **WHEN** the pre-write baseline contains 100 image drafts
- **THEN** creation is rejected before invoking the write command and the user is instructed to clear capacity manually

### Requirement: Draft confirmation is no-direct-publish
The system MUST support draft creation and read-only confirmation only; it MUST reject or hide direct publishing for the platforms covered by this change.

#### Scenario: Direct mode is requested
- **WHEN** a client requests a direct execution mode for Xiaohongshu or WeChat Official Account through the covered executor
- **THEN** the API or executor rejects the request as unsupported and does not invoke a platform publish command

#### Scenario: Draft mode is submitted
- **WHEN** a verified account submits a draft task
- **THEN** the system records the TaskRun immediately, polls confirmation through the existing executor path, and exposes status in the publish center

#### Scenario: Accepted draft is sent manually
- **WHEN** a confirmed Official Account draft must become public for real metrics acceptance
- **THEN** the user sends it manually in the platform backend and the system only performs read-only sent-content discovery and metrics collection

#### Scenario: Xiaohongshu local draft is handed to a human
- **WHEN** a Xiaohongshu item is confirmed only as `local_draft_saved`
- **THEN** the product opens the same persisted noVNC Profile and directs the human to `发布笔记` → `草稿箱` → `图文笔记`, while keeping all public-send actions human-controlled

### Requirement: Confirmation evidence is sanitized and replayable
The system MUST persist sanitized raw adapter responses, normalized confirmation fields, baseline IDs, local submission/poll timestamps, adapter/version metadata when available, and TaskRun/evidence references.

#### Scenario: Evidence is written
- **WHEN** a confirmation attempt completes successfully, ambiguously, or with a timeout
- **THEN** the artifact manifest contains the sanitized create/list/detail responses and the ledger contains a concise status summary without credentials or cookies

#### Scenario: Existing task is retried
- **WHEN** a user retries a failed confirmation task
- **THEN** the new read-only TaskRun is linked to the same publishing job, prior evidence remains immutable, and no second draft submission is permitted for that job

#### Scenario: Recovery confirmation starts sent-content observation
- **WHEN** a read-only confirmation retry recovers the existing draft as `draft_saved` or `local_draft_saved`
- **THEN** the system enqueues the existing read-only public-content poll from the confirmation TaskRun so a later user-controlled manual send can advance the same ledger to `completed`, without invoking draft creation again

#### Scenario: Ordinary user reads confirmation
- **WHEN** an ordinary user opens the publish center or reads the public executor DTO
- **THEN** the system exposes stable confirmation status, time, summary, and evidence presence without exposing the remote ID, artifact references, raw adapter output, credentials, or cookies

### Requirement: Official Account adapters must declare their evidence level
The system MUST distinguish the API-token Official Account path, which may use the returned `media_id`, from the browser-profile/OpenCLI path, whose current `drafts` output has no stable ID or native state. The browser-profile path MUST remain non-success until a detail adapter or explicit approved mapping supplies the missing evidence.

#### Scenario: API-token draft returns media_id
- **WHEN** the official API `/draft/add` response returns a non-empty `media_id`
- **THEN** the system records that ID as the external draft reference and retains the API response as evidence, subject to the same confirmation-state requirements

#### Scenario: Browser-profile list returns title and time only
- **WHEN** OpenCLI `weixin drafts` returns only `Index`, `Title`, and `Time`
- **THEN** the system records the observation as unconfirmed and MUST NOT derive a remote ID or draft success from the row

### Requirement: Official Account drafts are creation-type aware
The system MUST carry the normalized creation kind and original Content creation type in `PublishExecutionPayloadSummary`, MUST use the article adapter only for an explicitly supported article, and MUST reject unsupported types before platform draft creation.

#### Scenario: Article payload is submitted
- **WHEN** a Content Creation has exact `content_type=article`, a title/body/summary/author, and a usable local cover
- **THEN** the payload records `creation_kind=article` and `creation_type=article`, preserves the article fields, and reuses the existing OpenCLI or official API article-draft path

#### Scenario: Article has no usable cover
- **WHEN** an Official Account article payload has no cover or its cover has no usable local path
- **THEN** the executor fails before baseline discovery or `create-draft`, records a business-safe error, and does not report a draft

#### Scenario: Plain text has no platform adapter
- **WHEN** the original Content type is `plain_text` or `text_post`
- **THEN** the payload records `creation_kind=plain_text`, the executor returns unsupported/manual-required, and the article `create-draft` command is never invoked

#### Scenario: Uncontracted creation type is submitted
- **WHEN** the original Content type is script, topic, image, general, blog, or another unrecognized value
- **THEN** the payload records `creation_kind=unsupported`, the executor explains that no Official Account contract exists, and no platform command is invoked

#### Scenario: OpenCLI confirms save
- **WHEN** the article `create-draft` JSON response has normalized `status=draft saved`
- **THEN** the executor may continue into the existing baseline/list/detail confirmation loop while retaining the create response in the artifact manifest

#### Scenario: OpenCLI only attempted save
- **WHEN** the article `create-draft` JSON response has normalized `status=save attempted, check browser to confirm`
- **THEN** the executor returns `manual_required`, preserves sanitized evidence, and does not run list/detail attribution or write `draft_saved`
