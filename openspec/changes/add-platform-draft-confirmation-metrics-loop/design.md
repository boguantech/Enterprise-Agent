## Context

Content already has a publishing job ledger, external executor TaskRuns, OpenCLI account runtime, `PublishMetricsPullTaskParams`, `actual_metrics.content_performance`, reports, Oransim prediction, and strategy-learning services. The previous real Xiaohongshu acceptance returned two same-title `s:` rows without usable timestamps or a confirmed state, so the system correctly could not attribute a remote draft. The new scope covers Xiaohongshu and WeChat Official Account, while direct publishing remains unavailable in the product surface.

The design must preserve the current DTO and ROI semantics:

```text
Creation/Offer + Oransim prediction
              │
              ▼
     publishing_jobs / TaskRun
              │  draft only
              ▼
 local/profile list or platform list → evidence-level confirmation
              │
              ├─ XHS IndexedDB key + local time → local_draft_saved only
              ├─ unique platform ID + state + time → platform_draft_confirmed
              └─ ambiguity/missing evidence         → failed/manual_required
              │
              ▼
 manual metrics pull for confirmed remote_id
              │
              ▼
 actual_metrics/content_performance
              │
              ▼
 reports + ROI learning/ranking
```

## Goals / Non-Goals

**Goals:**

- Make draft success an evidence-backed state, not a command-exit result.
- Use a pre-submit baseline and a bounded local/platform time window for attribution.
- Resolve platform candidates through a unique remote ID and a detail/edit read.
- Preserve sanitized raw responses and normalized fields for audit and replay.
- Pull already-sent public-content metrics manually and retryably through existing TaskRuns.
- Map only confirmed remote IDs to publishing jobs and leave unavailable metrics null.
- Reuse existing Content API, DTOs, reports, Oransim, strategy-learning, account runtime, and frontend evidence components.

**Non-Goals:**

- No direct publish, scheduled publish, or automatic public posting.
- No new ROI formula, interaction-rate proxy, or inferred metric values.
- No broad account crawler, cross-workspace account discovery, or historical data migration.
- No new platform SDK if existing OpenCLI/Wechatsync read commands can provide the data.
- No claim that a same-title list row is sufficient evidence.

## Decisions

### 1. Use existing platform runtimes as the adapter boundary

OpenCLI is the primary Xiaohongshu read path and the existing Wechatsync/OpenCLI capability is reused for WeChat Official Account. This avoids a second authentication/session model and keeps account secrets inside the existing runtime. Browser DOM reads are a diagnostic fallback only when the configured adapter exposes no detail operation; they are not a second source of truth.

### 2. Separate discovery from confirmation

The list command discovers candidate rows. A detail/edit command must confirm the candidate's platform-native ID, draft state, title/content identity, and a parseable timestamp. A candidate is successful only when exactly one row survives baseline, title/content, account, and time-window filters and the detail response confirms draft state. Otherwise the TaskRun is failed or manual-required with no success evidence.

Xiaohongshu is an explicit exception at the local-draft evidence level. OpenCLI 1.8.4 `xiaohongshu drafts` reads `draft-database-v1` from the current Chrome Profile. Its `s:<uuid>` is an encoded IndexedDB key and its record is deleted with that browser data; it is not a platform-native content ID. A unique locked baseline delta, matching normalized content identity, and in-window post-write observation confirm `local_draft_saved`; a creator-UI saved time is optional enhancement evidence. Only later read-only discovery of a public creator note with a real note ID can establish the remote identity required for metrics. The system must not relabel the local key as `remote_id` or claim phone/other-browser visibility.

### 3. Store evidence in the existing ledger and artifact manifest

`remote_refs.external_execution` remains the server-side normalized ledger. The artifact manifest stores sanitized raw command responses and parser context. The ledger stores TaskRun ID, platform, mode, status, remote ID, confirmation timestamp, submission/poll window, evidence refs, and a concise status summary. Ordinary-user DTOs and the publish center expose only stable business status, timestamps, summary, and evidence presence; remote IDs and evidence references remain server-side. Credentials, cookies, and tokens are redacted before persistence.

### 4. Keep metrics on the existing DTO contract

Metrics pulls use `PublishMetricsPullTaskParams` and merge into `actual_metrics.content_performance` through the existing publishing service. Raw platform fields are normalized to existing fields (`impressions`, `interactions`, `conversions`, `revenue`, `cost`, `published_at`) only when the platform supplies them. Missing values remain null; reports and ROI learning continue to enforce their current validity rules.

### 5. Require remote-ID attribution for metrics

Metrics collection is created only for a confirmed publishing job with a non-empty remote ID. Title-only or time-only matches are not accepted. The current verified account is the only account in the real acceptance path; workspace-wide crawling is out of scope.

### 6. One automatic 24-hour snapshot plus manual retry through TaskRun

After public identity is confirmed, the existing task scheduler creates one metrics-pull TaskRun for 24 hours later. The existing manual refresh/retry action remains available before and after it and records the latest TaskRun/status in the publish center. No recurring scheduler or second metrics contract is introduced.

### 7. Retry confirmation without re-running draft creation

A failed or manual-required draft TaskRun whose artifact contains the original baseline and submission window may be rechecked through a new read-only TaskRun linked to the same publishing job and source TaskRun. The handler reuses the existing account lock, OpenCLI runner, candidate normalization, detail confirmation, artifact manifest, public TaskRun DTO, and publish-center polling. It MUST run list/detail only and MUST NOT invoke `create-draft` or `publish --draft`. A unique candidate excluded from the stored baseline and confirmed by ID, title, platform time window, and detail state upgrades the existing ledger to `draft_saved`; ambiguity or incomplete evidence remains non-success and preserves both manifests.

### 8. Accept Xiaohongshu local drafts as a separate successful handoff state

The product owner accepted same-Profile Xiaohongshu local drafts on 2026-07-16. The normalized state is `local_draft_saved`, not `draft_saved`: it confirms that the persisted browser Profile can reopen the item for a human, while preserving the invariant that `draft_saved`/`platform_draft_confirmed` and `completed` require platform identity. The existing TaskRun, ledger, artifact manifest, account Profile, polling UI, and evidence drawer remain the integration points; no second task system, evidence store, browser runtime, or metrics contract is introduced.

`local_draft_saved` does not require or expose `remote_id`. After the human publishes from that same Profile, the existing read-only public-note discovery path must resolve a real Xiaohongshu note ID before advancing to `completed` or enabling metrics. If public-note attribution is ambiguous, the job remains in an observable manual-required/publication-pending state and the local draft evidence remains immutable.

### 9. Make Official Account draft payloads creation-type aware

`PublishExecutionPayloadSummary` carries both a normalized `creation_kind` (`article`, `plain_text`, or `unsupported`) and the original Content `creation_type`. The mapping is exact: `article` is the only supported Official Account article type; `plain_text` and the existing cross-platform alias `text_post` normalize to `plain_text`; every other free-form value remains `unsupported`. In particular, script/topic/image/general/blog values are not inferred as articles.

For `article`, the existing builder preserves title, HTML/text body, digest, author, and cover and keeps `metadata.format=official_account_article`. Before any baseline read or write command, the executor requires a cover with a usable local path because both installed OpenCLI `create-draft` and the official `/draft/add` path need an article thumbnail for an actually publishable draft. Missing cover is a non-retryable business failure and cannot produce a platform draft.

Installed OpenCLI 1.8.4 exposes only the article command `weixin create-draft`; the existing official API adapter exposes only `/draft/add` with `articles[]`. Therefore `plain_text` is `manual_required/unsupported` and never enters the article command. The OpenCLI create response is also a gate: only normalized `status=draft saved` proceeds to the existing list/detail confirmation loop. `save attempted, check browser to confirm` is preserved in sanitized evidence and returns `manual_required` without list/detail attribution. TaskRun, ledger, artifact, remote-ID, metrics, and ROI contracts remain unchanged.

### 10. Keep draft confirmation and public observation orthogonal

The publishing ledger keeps `status=local_draft_saved` or `draft_saved` as the established draft fact until a real public identity advances it to `completed`. Public observation reuses the existing poll TaskRuns and records an orthogonal observation status (`not_started`, `running`, `manual_required`, `failed`, or `completed`). A timeout or transient error updates the observation status and existing `last_error` with `stage=poll_publish`; it MUST NOT overwrite the established draft fact as `failed`.

For Xiaohongshu, poll params carry the source TaskRun, account, expected normalized title, local confirmation window, and server-only local draft key; they do not misuse `draft_remote_id`. The existing five-minute initial delay, exponential backoff, and 24-hour deadline are retained. “已发布，重新核验” creates another read-only window and preserves prior TaskRuns/manifests.

### 11. Confirm local drafts from unique baseline deltas

The accepted minimum evidence is an account advisory lock, pre-write IndexedDB baseline, exactly one new local key, exact normalized/truncated title agreement, expected image count, and a post-write observation inside the TaskRun window. The observation timestamp is local evidence, not `platform_timestamp`. A parseable saved time may be retained as enhancement; screenshots are optional diagnostics, not a prerequisite.

The `s:<uuid>` key stays in the server-side ledger/artifact evidence and is excluded from ordinary-user DTOs. The UI exposes only account, title, confirmation/observation time, availability, summary, and evidence presence.

### 12. Attribute public notes safely after human edits

The existing `creator-notes` adapter remains the source of real note IDs and public URLs. Automatic attribution requires the same account, exact normalized title, a first-seen publication time inside the active observation window, and exactly one candidate. The first row by time is never bound automatically.

If the title was edited or candidates conflict, the adapter result becomes a read-only candidate list. The authorized user sees title, publication time, counters, and public URL but not the raw note ID. The original `requested_by_user_id` confirms the candidate; a workspace administrator may take over if that user is unavailable. Actor, authority path, candidate evidence, and confirmation time are audited before the same job advances to `completed`.

### 13. Reuse the existing account handoff for local drafts

The publish center exposes “打开本地草稿” and reuses the existing account login TaskRun, authenticated one-time handoff URL, noVNC session, and persisted Profile. `platform_account_id` routes to the correct account; Profile paths, credentials, tokens, local keys, and artifact refs remain hidden. The handoff opens the correct creator draft box and never clicks publish.

### 14. Enforce one write attempt per publishing job

A publishing job may enqueue at most one draft-creation TaskRun, even if that attempt fails before platform I/O. Confirmation, reconciliation, public polling/restart, candidate binding, availability checks, and metrics pulls are read-only and retryable. Another draft write requires a new content version and publishing job; there is no administrator override.

### 15. Preserve historical success and track availability separately

Deleting a local draft, clearing its Profile, expiring login, or deleting the platform account does not rewrite `local_draft_saved`. The ledger records `availability=unavailable`, reason, and observed time, disables handoff, and leaves evidence intact. Account deletion remains allowed. Authentication expiry is distinguished from missing local data so re-login can restore access when the Profile remains.

Before a Xiaohongshu write, the existing baseline command counts image drafts. At the platform limit of 100, creation is rejected before invoking the write; the system never deletes or permits implicit eviction of older drafts.

### 16. Take one automatic metrics snapshot after 24 hours

After `completed` with a real remote ID, reuse `PublishMetricsPullTaskParams`, TaskRun `scheduled_at`, the platform metrics adapter, artifact manifest, and `merge_content_performance_metrics` to enqueue one snapshot 24 hours later. Manual refresh/retry remains available. Platform counters stay nested in `content_performance`; ROI semantics remain unchanged.

### 17. Reconcile the existing Xiaohongshu acceptance job read-only

After the state model is implemented, create a read-only reconciliation TaskRun for failed execution `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20`. It replays the stored window and current local evidence, records `local_draft_saved` if the accepted unique-delta rules hold, and preserves the original failure. Direct database edits and another draft write are forbidden.

## Risks / Trade-offs

- **[Risk] Platform adapters omit detail state or timestamps** → Keep the job non-success, preserve raw evidence, and expose a manual-required path; do not weaken attribution rules.
- **[Risk] Xiaohongshu local drafts are mistaken for account-cloud drafts** → Use a separate local state, show the same-Profile handoff, and never use an IndexedDB key for platform attribution or metrics.
- **[Risk] Human title edits break automatic attribution** → Require exact automatic matching; otherwise use authorized, audited public-URL candidate confirmation.
- **[Risk] Poll failures erase a confirmed draft fact** → Keep public observation state/error separate from immutable draft confirmation.
- **[Risk] Terminal TaskRuns can currently be resubmitted** → Enforce one write per publishing job in the publishing service, not only active-task deduplication.
- **[Risk] Local draft capacity evicts older work** → Count the baseline and fail before writing at 100 items.
- **[Risk] Existing public content has no remote ID in historical jobs** → Do not backfill by title; require an explicit remote-ID mapping or leave metrics unavailable.
- **[Risk] Platform counters change between pulls** → Store `observed_at` and source response per pull; treat the latest successful pull as the current snapshot without rewriting history.
- **[Risk] Adapter output differs between OpenCLI versions** → Record adapter/version metadata in artifacts and pin/upgrade only after a read-only compatibility test.
- **[Risk] New UI action accidentally enables direct send** → Keep capability filtering and API validation explicit; add static tests asserting no direct entry is rendered.

## Migration Plan

1. Update handover, API contract notes, and browser acceptance documentation.
2. Add adapter normalization and confirmation DTOs without changing existing metrics fields.
3. Implement confirmation and metrics TaskRun handling behind existing executor endpoints.
4. Add frontend evidence/status and manual metrics refresh wiring.
5. Run unit/static tests, strict OpenSpec validation, Docker health checks, and browser read-only acceptance.
6. Roll back by disabling the new read-only commands/actions; existing publishing ledger and manual metrics endpoint remain compatible.

## Resolved Findings and Remaining Blockers

The following facts were verified from the current source tree and the running worker container on 2026-07-15:

| Question | Verified source/fact | Consequence |
|---|---|---|
| Official Account detail command and native state | Bundled OpenCLI exposes `weixin drafts` (read) and `weixin create-draft` (write), but the repository now supplies account-session-local `drafts`, `draft-detail`, `sent`, and `stats` overrides. `drafts` extracts `appmsgid`/edit links and platform time from the draft page; `draft-detail` confirms the same ID on the edit route and only then returns `draft`. Authenticated empty `drafts`/`sent` pages return successful empty arrays rather than `EMPTY_RESULT`. The worker still has no `wechatsync-bridge` binary/configuration. | Browser-profile success requires the list timestamp plus same-ID detail confirmation. Missing ID, time, edit route, or draft state remains non-success. The API-token path requires `/draft/get` after `/draft/add`; `media_id` alone is insufficient. |
| Stable ID for sent content | The existing API-token draft path calls WeChat `/draft/add` and receives a stable `media_id`. The OpenCLI browser path does not. Xiaohongshu `creator-notes` returns an `id` field, but the real acceptance output used opaque `s:` IDs with no timestamp/state. | `media_id` is acceptable only for the API-token path. Other paths require a platform detail response or an explicit one-time mapping; title-only matching is forbidden. |
| Click/like/view/save mapping | `ContentPerformanceMetrics` currently models `views`, `likes`, `comments`, `shares`, `saves`, `collects`, and `follows`. The XHS pull maps platform counters into this nested DTO. Reports and ROI learning instead consume top-level `actual_metrics.published_at`, `cost`, `revenue`, `conversions`, `impressions`, and `interactions`. There is no formal `clicks` field. | Preserve platform counters under `content_performance`; do not map likes/views/saves to impressions/interactions or invent clicks. Only the existing top-level metrics contract can affect reports/ROI, and missing fields remain null. A separate contract change is required before any new click semantics can be used. |
| Official Account creation types | The Content model allows free-form `content_type`; current code can produce `article`, `text_post`, `topic`, `general`, `blog_post`, `script_article`, `script_video`, and `script_text_post`. The payload builder currently renders every value as `official_account_article`. Installed OpenCLI and the official API adapter expose article drafts only. | Add typed payload fields. Support only exact `article`; normalize `plain_text/text_post` as unsupported plain text; reject every uncontracted type before platform I/O. |

Additional real browser evidence was captured on 2026-07-16 without creating or publishing content:

- The persisted Xiaohongshu Profile verified successfully as account `咕咕咕Cooing`. `opencli xiaohongshu drafts` returned two local `s:<uuid>` rows with the same truncated title, one image each, and no parsed `updated_at`, `status`, content, or platform URL.
- In the same noVNC Profile, the creator UI showed `草稿箱(2)` and explicitly stated that drafts are stored in the current browser and are deleted when browser data is cleared. The two image drafts showed local saved times `2026-07-15 08:17:41` and `2026-07-15 07:08:57`; the former falls inside TaskRun `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20`'s `08:17:14–08:19:51` execution window and therefore confirms one same-Profile local draft, not a cloud draft or platform remote ID.
- `opencli xiaohongshu creator-notes` returned four existing public notes with real 24-character note IDs and view/like/collect/comment counters. This is the stable post-publication identity and metrics surface; neither local draft title matched those public notes.
- The persisted Official Account Profile opened the `mp.weixin.qq.com` home page and visibly showed the confirmed article under `近期草稿`, updated at `昨天 14:28`, consistent with the previously confirmed `appmsgid=100000001` detail evidence. This is a server-side account draft and is human-visible through the Official Account backend.

The discussion resolved the remaining choices as follows:

- The acceptance account is browser-profile only; the API-token path is documented as an available alternative but is not the real acceptance path.
- On 2026-07-15, the real account `公众号验收账号` (`486d560d-eba3-49bb-9024-b286f6db91de`) was queried through the rebuilt worker. Before the empty-list correction, `opencli weixin drafts`/`sent` returned `EMPTY_RESULT` while the authenticated page showed “暂无素材”. A later read-only verification found that the local `weixin/drafts.js` override contained an unescaped nested template literal and failed container-side parsing, so OpenCLI silently fell back to its bundled adapter and again exposed only `Index/Title/Time`. Adapter availability must therefore be proven with a container-side syntax/load check, not inferred from the file being mounted.
- The normal Content review compatibility flow subsequently created WeChat publishing job `cda118a4-8497-4819-a54b-f054e77582a9` and the one real draft TaskRun `5d8c79fa-7494-46b9-8fe8-07f18b776094`. Its baseline was empty and its final platform list contained one same-title card marked `更新于 14:28` and `图文内容不完整`, but the row had no confirmed `id`, state, or edit URL. The task correctly ended as `DRAFT_CONFIRMATION_TIMEOUT`; the draft remains visible and `weixin sent` is empty. No second WeChat draft may be submitted until this existing card is resolved to a stable platform ID and confirmed state or explicitly shown not to be attributable.
- After the local override syntax was fixed and loaded in the rebuilt worker, the existing card exposed `appmsgid=100000001`, platform time `2026-07-15T14:28:52Z`, and an edit route. Read-only confirmation TaskRun `0e658c97-46f7-4a44-928f-814c127638d2` reused the original empty baseline and 14:28:21–14:32:30 window, and `draft-detail` confirmed the same ID/title in native `draft` state. The original job now truthfully records `draft_saved` with a sanitized artifact and no second create command. `weixin sent` remains empty, so metrics acceptance still waits for the user-controlled manual send.
- A code-path audit after that recovery found that normal `publish.external.execute` success enqueues `publish.external.publish.poll`, but `publish.external.draft.confirm` only records `draft_saved`. Because this real job was recovered through the latter path, no read-only sent-content poll existed, the ledger could never advance to `completed` after the user manually sent the draft, and the existing metrics action remained correctly gated off. A successful recovery confirmation must therefore enqueue the same existing publish-poll task with the confirmation TaskRun as its source; it must not call the create command or introduce a second polling mechanism.
- The workspace currently has zero `publishing_channels`, and the compatibility `POST /api/v1/publish/jobs` contract still requires a real `review_channel_id`. The normal Content workflow does not depend on that endpoint: `POST /api/v1/review-list/submit` reuses `create_compatibility_approved_job` and, while DAM is unavailable, transactionally creates a real publishing job with `review_channel_id=null`, `review_status=delivered`, `approval_status=confirmed`, and `dispatch_status=not_requested`. Real acceptance must obtain its WeChat publishing-job payload through that existing workflow; mock channels, direct database inserts, and fabricated approval state remain forbidden.
- Verification TaskRun `675eb4c1-a11d-42ce-b147-142503986d32` failed after the worker rebuild because its browser handoff was stale; login preparation `8a057cdc-d37c-42a9-99c1-9924e7ad4db0` completed and OpenCLI daemon/extension connectivity was restored. This is account-state evidence, not draft evidence.
- No title+time automatic attribution and no user-facing one-time mapping will be used. The adapter will automatically extract `appmsgid`/edit-link identifiers from the existing page DOM when present; if absent, the result remains unconfirmed.
- Read-only detail adapters are allowed for both Official Account and Xiaohongshu, reusing the current account browser session and TaskRun runner.
- `clicks` will be added to the nested `ContentPerformanceMetrics`/`content_performance` structure. Views, likes, comments, shares, saves, collects, follows, and clicks remain nested performance observations; none are coerced into top-level impressions/interactions or used as ROI proxies.
- Raw platform responses remain in the existing sanitized artifact manifest; the publishing ledger stores normalized values, source, observed-at, and evidence refs.

The real acceptance procedure is now fixed. For Xiaohongshu, the system performs a read-only local baseline, creates at most the explicitly authorized local draft, confirms a unique IndexedDB delta with normalized title/image count and in-window observation as `local_draft_saved`, then hands the same Profile to the human. After the human publishes, Content discovers or obtains authorized confirmation of the public note's real ID and only then enables metrics. For Official Account, the system performs read-only discovery first, creates the one explicitly authorized server-side draft from an approved publishing-job payload, confirms it through list/detail evidence, and waits for the user to send it manually. Content never publishes directly. Missing evidence remains observable and is never converted into fabricated platform identity.

The 2026-07-16 closure audit found one deployment-level break in the read-only recovery path: the existing `content_executor_artifacts` volume was mounted into `content-worker` but not `api`. The source manifest for TaskRun `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20` remained intact in the worker volume, while `POST /publishing-executors/jobs/{id}/confirm-draft` checked the same configured path inside the API container and returned `source draft evidence manifest is unavailable`. The fix is to mount that existing evidence volume read-only into the API at `/app/executor-artifacts`; this reuses the single artifact store, allows the control plane to validate stored baseline/window evidence, and does not permit the API to mutate worker manifests.

After that mount was corrected, the source manifest proved to contain only `raw.last_platform_response` with two same-title local keys and no `baseline_ids` or equivalent pre-write snapshot. The generic reconciliation endpoint therefore correctly continues to reject this legacy source as `source draft evidence has no baseline_ids`. Task 2.16 remains open unless the product owner explicitly authorizes a narrowly scoped, actor-audited legacy local confirmation based on the already observed same-Profile UI saved time inside the original TaskRun window; absent that decision, no baseline may be synthesized and the job must remain failed/manual-required.

The same live UI audit found that an Official Account job with an active pending `publish.external.publish.poll` chain still displayed `public_observation_status=not_started`. The platform-draft poll path enqueued retries but only wrote observation state on completion/manual-required, while the local-draft branch wrote running state. The fixed invariant is that every successful read-only poll enqueue records `public_observation_status=running` through the existing publishing ledger, without changing `draft_saved`/`local_draft_saved`, remote identity, or evidence history.

The live refresh also exposed a compatibility projection omission: the ordinary PublishingJob DTO allowlist retained legacy confirmation timestamps but dropped `confirmation_scope`, availability, and `public_observation_status`. These safe business fields must pass through `_public_remote_refs`; remote/local IDs, URLs containing private edit context, artifact references, raw adapter output, and detailed errors remain redacted.

Preparing the human Official Account handoff exposed a stale-link race: a newly submitted login TaskRun response read the account-level previous `browser_handoff` before the worker replaced it, returning a consumed token bound to another TaskRun. `_task_response` must expose a handoff only when `credential_meta.last_task_run_id` equals the requested TaskRun, that TaskRun has not recorded `handoff_consumed_at`, and the handoff expiry is still in the future. Pending work therefore returns no stale link; polling the same TaskRun after completion returns only its own fresh link, and consumption removes it from later responses.
## 2026-07-18 Supersession Overlay

The design below records the historical automatic confirmation/metrics implementation. It is not the current supported product contract. The supported replacement is the archived manual-feedback loop: preserve local/platform draft facts, let the user send on the platform, record `user_confirmed_sent`, and accept manual cumulative metrics through the existing publishing-job metrics contract. Public polling, candidate attribution, reconciliation, and delayed platform scraping remain readable but disabled. New fixes must not reopen those paths or create a second evidence/metrics ledger.

The unresolved legacy TaskRun `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20` remains read-only blocked because its source manifest has no pre-write `baseline_ids`; no baseline may be synthesized and no second draft write is authorized.
