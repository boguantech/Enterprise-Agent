# Design

## Intent

The external executor layer should make a real platform handoff observable while reducing compliance and reliability risk. Draft-box write is the default business path. Direct publish is an exception that requires both an explicit request and account-level permission.

Phase G+ keeps the same intent and adds the missing coordination layer around it:

- DAM review is a reserved cross-domain interface. Content can submit the script/proposal snapshot to DAM and consume the review callback, but Content does not implement DAM's review list, permission model, or review execution.
- Platform account login and verification are worker tasks. API requests create `TaskRun` records; browser profile opening, session validation, and real platform checks stay inside the Content worker boundary.
- Capability discovery is explicit. The frontend should not infer whether draft/direct/login/metrics actions are available from copy or hardcoded platform lists.
- Frontend implementation is specified but not modified in Phase G+.

## Platform Reuse

### WeChat Official Account

Primary path follows the Wechatsync adapter shape:

`checkAuth -> HTML/image/external-link processing -> operate_appmsg -> appMsgId + draftUrl + draftOnly`

Content maps this to:

- `appMsgId` or equivalent stable id -> `remote_id`
- `draftUrl` -> `remote_url`
- `draftOnly=true` -> `status=draft_saved`

OpenCLI `weixin create-draft` and `weixin drafts` stay as fallback. If the fallback cannot recover a stable draft id, Content writes `last_error.error_code=REMOTE_ID_NOT_FOUND` instead of marking the job as `draft_saved`.

Phase G.1 adds WeChat Official Account `direct` only as an `api_token` official API candidate: the account must use `auth_type=api_token`, the worker must have `CONTENT_EXECUTOR_ALLOW_DIRECT=true`, and `allowed_modes` must contain `direct`. Browser-profile WeChat remains draft-first and does not auto-click public publish.

### Xiaohongshu

Default request mode is still explicit at API level, but the business default is `draft`. `direct` is allowed only when the request mode is `direct` and the platform account `permissions_json.allowed_modes` contains `direct`.

OpenCLI reuse target:

- `xiaohongshu publish --draft` for draft creation;
- `xiaohongshu drafts` and `draft-open` for evidence and stable draft id recovery;
- `xiaohongshu creator-notes` for public note id/URL recovery after a manual publish;
- content performance pull only after public completion.

### Platform Payload Renderer

Content renders a platform payload snapshot before enqueueing `publish.external.execute`. The renderer reuses the pure MMP-style text rules but stays inside Content so it can read the existing `Creation` snapshot, `structured_content.assets`, generated cover URL, and Asset/Storage references.

The worker receives:

- Xiaohongshu: title, description/body text, tags, cover, image group, renderer version, warnings.
- WeChat Official Account: title, HTML body, digest, author, cover, image refs, renderer version, warnings.

The renderer is not a new content-generation engine. It is only the last-mile adapter from an already reviewed Content creation to a platform-feedable payload.

### Real Worker And Evidence Boundary

`CONTENT_EXECUTOR_ENABLED=true` selects a real worker runner unless `CONTENT_EXECUTOR_FAKE=true` is set. The real runner may call OpenCLI, a configured Wechatsync bridge command, and the WeChat official API candidate. It never runs in the API request lifecycle.

Every real task writes `executor-artifacts/{task_run_id}/manifest.json` and stores only the manifest reference in `evidence_refs` or `debug_refs`. The manifest records command arguments, sanitized payload/result summaries, and raw command excerpts after redacting credential, cookie, token, secret, password, and appsecret-shaped fields.

## State Machine

`draft_saved` means the platform draft box write succeeded and produced an auditable draft id.

`completed` means the content is publicly available and Content has captured a public URL or equivalent public article/note id.

`manual_required` means the worker cannot finish automatically. For example, a draft was saved but was not made public inside the configured polling window.

`failed` means execution failed before producing a usable draft or public evidence.

Draft save does not start metrics pulling. A separate `publish.external.publish.poll` task checks the draft-to-public transition for up to 24 hours by default, with exponential backoff. Once a public id/URL is captured, it updates `remote_refs.external_execution` to `completed`; only then may `/sync-metrics` enqueue `publish.external.metrics.pull`.

## Public Interfaces

Phase G extends the meaning of existing interfaces:

- `POST /api/v1/publishing-executors/jobs`
- `GET /api/v1/publishing-executors/jobs/{task_run_id}`
- `GET /api/v1/publishing-executors/jobs/{task_run_id}/artifacts`
- `POST /api/v1/publishing-executors/jobs/{task_run_id}/sync-metrics`
- `GET/POST/PATCH /api/v1/platform-accounts`

Phase G+ adds the following Content-side public contracts:

- `POST /api/v1/publish/jobs/{job_id}/dam-review`
- `POST /api/v1/publish/callback`
- `POST /api/v1/platform-accounts/{id}/login`
- `POST /api/v1/platform-accounts/{id}/verify`
- `GET /api/v1/platform-accounts/tasks/{task_run_id}`
- `GET /api/v1/publishing-executors/capabilities`

Task types:

- `publish.external.execute`
- `publish.external.publish.poll`
- `publish.external.metrics.pull`
- `platform.account.login`
- `platform.account.verify`

The executor runs in the Content worker container. It must not execute browser automation inside the API request lifecycle.

Phase G.1 adds runtime knobs:

- `CONTENT_EXECUTOR_ALLOW_DIRECT`, default `false`;
- `CONTENT_EXECUTOR_COMMAND_TIMEOUT_SECONDS`, default `180`;
- `CONTENT_EXECUTOR_PROFILE_ROOT`, mounted to `/profiles` in the worker container;
- `WECHATSYNC_BRIDGE_BIN`, optional primary WeChat draft bridge;
- `WECHAT_OFFICIAL_API_BASE`, default `https://api.weixin.qq.com/cgi-bin`.

## DAM Review Boundary

Content submits a review task to the configured DAM `review-tasks` endpoint using a payload derived from the existing `publishing_job.payload_snapshot`. A successful response is normalized to `DamReviewRef` and stored under `remote_refs.dam_review`.

`remote_refs.dam_review` is the only persistence target in Phase G+. There is no migration, no ORM field addition, and no Content-side implementation of DAM lists, DAM roles, or reviewer actions.

DAM callbacks are idempotent by `review_task_id`. The callback updates only the `remote_refs.dam_review` status and review metadata. It does not:

- change `publishing_jobs.approval_status`;
- call `/confirm`;
- enqueue `publish.external.execute`;
- mark platform execution successful.

If DAM is not configured or the DAM call fails, Content writes `last_error.stage=submit` with a DAM-specific error code and does not fabricate a `pending_review` record.

## Platform Account Task Boundary

Account login and verification reuse `platform_accounts`:

- `credential_meta` stores non-secret browser profile references and latest task summaries.
- `last_verified_at` is updated by successful login or verify tasks.
- `last_error` stores `PublishLastError` with `stage=validate_account` on task failure.

The API creates `TaskRun` records with task types `platform.account.login` and `platform.account.verify`. Fake runner mode can mark the account as verified for container acceptance. Real runners are later worker-only adapters that open or validate browser profiles; they must not run in request handlers.

## Executor Capabilities

`GET /api/v1/publishing-executors/capabilities` returns the backend's current action surface:

- executor enabled state;
- fake vs real runner flags;
- supported platforms and supported modes per platform;
- default mode `draft`;
- whether account login tasks, draft polling, and metrics pull are available.

The frontend uses this endpoint for button visibility and disabled reasons, but the backend still performs strong validation on submission.

## Credential Boundary

The first pass uses `browser_profile` account state. `platform_accounts.credential_meta` stores profile references and other non-secret metadata. API responses continue to hide raw credentials.

## Frontend Boundary

Phase G+ does not modify frontend code. The change adds a dedicated frontend specification document, "发布页与平台账号组件对齐后端能力拓展 Spec", that the frontend implementer can use later.

The future UI remains within existing surfaces:

- settings page: platform account list, login/verify task actions, credential metadata, and last verification status;
- `/content/publish`: DAM badge, external execution state, draft/direct actions, evidence drawer, and content-performance drawer.

All future requests must go through `contentApi` and `frontend/src/lib/api/publish.ts` or adjacent existing API helpers. No raw `fetch`, no `/api/v1/content/*` paths, and no second publish workspace are allowed.
