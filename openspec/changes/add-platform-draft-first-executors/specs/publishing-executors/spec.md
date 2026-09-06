# publishing-executors Delta Spec

## ADDED Requirements

### Requirement: Draft-First External Execution

The system SHALL treat draft save as the default first Phase G platform execution goal.

#### Scenario: Xiaohongshu draft succeeds

- GIVEN a confirmed publishing job and an active Xiaohongshu platform account
- AND the request mode is `draft`
- WHEN the worker captures a stable draft id and draft URL
- THEN it SHALL write `remote_refs.external_execution.status=draft_saved`
- AND it SHALL write the stable draft id to `remote_id`
- AND it SHALL enqueue `publish.external.publish.poll`
- AND it SHALL NOT enqueue metrics pulling.

#### Scenario: WeChat Official Account draft succeeds

- GIVEN a confirmed publishing job and an active WeChat Official Account platform account
- WHEN the worker receives a Wechatsync-style `appMsgId + draftUrl + draftOnly` result
- THEN it SHALL map `appMsgId` to `remote_id`
- AND it SHALL map `draftUrl` to `remote_url`
- AND it SHALL write `status=draft_saved`.

### Requirement: Direct Publish Requires Explicit Permission

The system SHALL allow direct publish only when the request mode is `direct` and the platform account explicitly allows `direct`.

#### Scenario: Account omits direct permission

- GIVEN an account with empty or draft-only `allowed_modes`
- WHEN a user requests `mode=direct`
- THEN the API SHALL reject the submission before creating an execution task.

### Requirement: Draft-To-Public Polling

The system SHALL use a separate polling task to detect whether a saved draft has become public.

#### Scenario: Poll captures public URL and id

- GIVEN `remote_refs.external_execution.status=draft_saved`
- WHEN `publish.external.publish.poll` captures a public URL or public article/note id
- THEN it SHALL update `remote_refs.external_execution.status=completed`
- AND it SHALL preserve evidence references.

#### Scenario: Poll window expires

- GIVEN a saved draft remains unpublished through the configured polling window
- WHEN the deadline is reached
- THEN the system SHALL write `status=manual_required`
- AND it SHALL NOT mark the job completed.

### Requirement: Metrics Pull After Public Completion Only

The system SHALL only enqueue `publish.external.metrics.pull` after a public completion has been recorded.

#### Scenario: Draft is not enough for metrics

- GIVEN `remote_refs.external_execution.status=draft_saved`
- WHEN `/sync-metrics` is requested
- THEN the API SHALL reject the request.

#### Scenario: Completed public execution can sync metrics

- GIVEN `remote_refs.external_execution.status=completed`
- AND a public `remote_id` exists
- WHEN `/sync-metrics` is requested
- THEN the API SHALL enqueue `publish.external.metrics.pull`.

### Requirement: DAM Review Reference Is Advisory Evidence

The system SHALL expose a Content-side interface for submitting a publishing job snapshot to DAM review and recording DAM review callbacks without implementing DAM backend behavior.

#### Scenario: DAM review submit succeeds

- GIVEN an existing `publishing_job`
- AND DAM review endpoint configuration is available
- WHEN `POST /api/v1/publish/jobs/{job_id}/dam-review` succeeds
- THEN the system SHALL write `remote_refs.dam_review.review_task_id`
- AND it SHALL write `remote_refs.dam_review.status=pending_review`
- AND it SHALL NOT change `publishing_job.approval_status`
- AND it SHALL NOT enqueue any platform executor task.

#### Scenario: DAM review is not configured or submit fails

- GIVEN an existing `publishing_job`
- AND the DAM review endpoint is unavailable or returns an error
- WHEN DAM review submit is requested
- THEN the system SHALL write `last_error.stage=submit`
- AND it SHALL NOT write a fake `remote_refs.dam_review.status=pending_review`.

#### Scenario: DAM callback is idempotent by review task id

- GIVEN a job with `remote_refs.dam_review.review_task_id`
- WHEN `POST /api/v1/publish/callback` receives an approved or rejected result for that review task
- THEN the system SHALL update `remote_refs.dam_review.status`
- AND repeated callbacks with the same `review_task_id` SHALL update the same review ref without creating another job or task
- AND the callback SHALL NOT confirm the job or trigger the executor.

### Requirement: Platform Account Login And Verification Use TaskRun

The system SHALL expose platform account login and verification as worker tasks backed by existing `platform_accounts` and `TaskRun`.

#### Scenario: Login task is created

- GIVEN an active platform account in the requester's workspace
- WHEN `POST /api/v1/platform-accounts/{id}/login` is requested
- THEN the API SHALL create or reuse a `TaskRun(task_type="platform.account.login")`
- AND the response SHALL include `task_run_id`, `task_status`, `last_error`, `last_verified_at`, and masked `credential_meta`.

#### Scenario: Verify task succeeds in fake runner mode

- GIVEN `CONTENT_EXECUTOR_FAKE=true`
- WHEN the worker handles `platform.account.verify`
- THEN it SHALL update `platform_accounts.last_verified_at`
- AND it SHALL store non-secret browser profile metadata under `credential_meta`
- AND it SHALL clear `last_error`.

#### Scenario: Account task fails

- GIVEN a login or verify task cannot be completed
- WHEN the worker records failure
- THEN the system SHALL write `platform_accounts.last_error.stage=validate_account`
- AND it SHALL NOT expose raw credentials in the API response.

### Requirement: Executor Capabilities Are Discoverable

The system SHALL expose executor capabilities through `GET /api/v1/publishing-executors/capabilities`.

#### Scenario: Frontend reads backend capability surface

- WHEN the capabilities endpoint is requested
- THEN the response SHALL include enabled/fake/real flags
- AND supported platforms
- AND supported modes per platform
- AND default mode `draft`
- AND whether direct publish is enabled by runtime switch
- AND booleans for account login tasks, draft polling, and metrics pulling.

#### Scenario: Capabilities do not replace backend validation

- GIVEN the capabilities endpoint reports `direct` for a platform
- WHEN a submit request uses an account whose `allowed_modes` does not contain `direct`
- THEN the backend SHALL still reject the direct publish request before creating a task.

### Requirement: Platform Payload Snapshot Is Captured Before Execution

The system SHALL render a platform-specific payload summary before enqueueing `publish.external.execute`.

#### Scenario: Xiaohongshu task includes platform payload

- GIVEN a confirmed publishing job with a Creation title, body, tags, cover, and image asset refs
- WHEN the API creates `PublishExecutionTaskParams` for platform `xiaohongshu`
- THEN the params SHALL include `platform_payload.title`
- AND `platform_payload.description`
- AND `platform_payload.tags`
- AND image refs suitable for Xiaohongshu
- AND renderer warnings when platform limits truncate content.

#### Scenario: WeChat Official Account task includes HTML payload

- GIVEN a confirmed publishing job with a long-form Creation
- WHEN the API creates `PublishExecutionTaskParams` for platform `wechat_official_account`
- THEN the params SHALL include `platform_payload.body_html`
- AND `platform_payload.digest`
- AND cover/image refs when available.

### Requirement: Real Worker Runner Stays Outside API Lifecycle

The system SHALL select a real worker runner only through worker runtime configuration and SHALL keep fake runner mode available for deterministic acceptance.

#### Scenario: Real runner writes a sanitized manifest

- GIVEN `CONTENT_EXECUTOR_ENABLED=true`
- AND `CONTENT_EXECUTOR_FAKE=false`
- WHEN a worker executes or polls a platform task
- THEN it SHALL write an artifact manifest under the configured executor artifact directory
- AND it SHALL add the manifest URI to `evidence_refs` for success or `debug_refs` for failure
- AND it SHALL redact cookies, tokens, app secrets, passwords, and raw credentials from the manifest.

#### Scenario: Disabled runner fails closed

- GIVEN neither fake nor real executor mode is enabled
- WHEN a worker handles `publish.external.execute`
- THEN it SHALL fail with `EXECUTOR_NOT_CONFIGURED`
- AND it SHALL NOT call OpenCLI, Wechatsync, or platform APIs.

### Requirement: Direct Publish Requires Runtime Switch

The system SHALL require a runtime direct-publish switch in addition to account-level permission.

#### Scenario: Direct switch is disabled

- GIVEN an account whose `allowed_modes` contains `direct`
- AND `CONTENT_EXECUTOR_ALLOW_DIRECT=false`
- WHEN `mode=direct` is requested
- THEN the API SHALL reject the request before creating a TaskRun.

#### Scenario: WeChat direct requires api token account

- GIVEN a WeChat Official Account platform account using `auth_type=browser_profile`
- AND `CONTENT_EXECUTOR_ALLOW_DIRECT=true`
- WHEN `mode=direct` is requested
- THEN the API SHALL reject the request before creating a TaskRun
- AND browser-profile WeChat SHALL remain draft-first.

## MODIFIED Requirements

### Requirement: Execution Result Evidence

`completed` and `draft_saved` external execution results SHALL include a stable `remote_id`. `completed` SHOULD include a public URL or equivalent public article/note id. Draft results SHOULD include a draft URL.

#### Scenario: Successful evidence without stable id is rejected

- GIVEN a worker reports `status=completed` or `status=draft_saved`
- AND the worker result does not include a stable `remote_id`
- WHEN Content records the external execution result
- THEN the system SHALL write `last_error.error_code=REMOTE_ID_NOT_FOUND`
- AND it SHALL NOT write a successful `remote_refs.external_execution`.

### Requirement: API-Only Phase G

Phase G+ SHALL NOT modify frontend code. The frontend helper MAY later expose the executor control-plane methods, but this change only supplies the detailed frontend specification. `/content/publish` SHALL NOT claim that automatic direct publish, DAM-gated platform delivery, or automatic performance return is complete until the frontend implementation and real acceptance are done.

#### Scenario: Current publish page keeps the implementation boundary visible

- GIVEN Phase G+ backend contracts are implemented
- AND the frontend component work has not been completed in this phase
- WHEN a user or frontend developer reviews the current `/content/publish` behavior
- THEN the page SHALL continue to describe the current capability as internal publishing orchestration and manual ROI fallback
- AND it SHALL NOT present public-platform direct publish, DAM-gated delivery, or automatic performance return as completed.
