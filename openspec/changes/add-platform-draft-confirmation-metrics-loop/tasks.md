## 1. Documentation and contract baseline

> Superseded 2026-07-17 by `simplify-platform-draft-manual-feedback-loop`. Tasks 5.5 and 5.6 intentionally remain incomplete; this change must not be archived as the active product contract. Public polling, candidate binding, reconciliation, delayed metrics pulls, and platform scraping are dormant recovery code only.

- [x] 1.1 Update Content handover, API contract notes, and browser acceptance playbook with the confirmed two-platform, no-direct-publish, evidence, time-window, and null-metric rules.
- [x] 1.2 Add or update OpenAPI/DTO documentation for draft confirmation evidence and metrics pull status without changing existing ROI field semantics.
- [x] 1.3 Record the acceptance account scope and the prohibition on duplicate draft submissions and title-only attribution.

## 2. Platform adapter and confirmation evidence

- [x] 2.1 Inventory the existing OpenCLI and Wechatsync list/detail/creator-notes commands in the acceptance containers and document their native ID, state, timestamp, and metric fields; record that Xiaohongshu `drafts` is same-Profile IndexedDB with local `s:<uuid>` keys, WeChat browser drafts require `appmsgid` list/detail evidence, `create-draft` exposes status/detail, and the worker has no configured Wechatsync bridge.
- [x] 2.2 Implement shared candidate normalization for Xiaohongshu and WeChat Official Account using the existing platform account runtime and command runner; accept API-token `media_id` only after `/draft/get`, and accept browser-profile `appmsgid` only after the read-only detail adapter confirms it.
- [x] 2.3 Implement detail/edit confirmation with baseline ID exclusion, content identity checks, account context, and bounded local/platform time windows; automatically extract Official Account `appmsgid`/edit-link IDs from the existing DOM when present and leave missing IDs unconfirmed.
- [x] 2.4 Persist sanitized create/list/detail responses, baseline IDs, adapter metadata, normalized confirmation, and evidence references in the existing artifact manifest and publishing ledger.
- [x] 2.5 Ensure ambiguous, missing-state, missing-time, and missing-ID outcomes remain failed/manual-required and never produce `draft_saved` or fabricated remote IDs.
- [x] 2.6 Add a read-only confirmation-retry TaskRun for an existing failed/manual-required draft attempt, reusing its stored baseline/window and never invoking platform draft creation.
- [x] 2.7 After a read-only confirmation retry recovers `draft_saved`, enqueue the existing public-content poll from that confirmation TaskRun; add a regression test proving the recovered path can reach sent-content observation without another create command.
- [x] 2.8 Split Xiaohongshu `local_draft_saved` from platform-confirmed draft/public states, keep IndexedDB keys out of `remote_id`, and expose a same-Profile human handoff without adding any direct-send path.
- [x] 2.9 Add typed `creation_kind`/`creation_type` to the existing payload summary; support exact Official Account articles only, reject missing covers and uncontracted types before platform I/O, and treat OpenCLI `save attempted` as manual-required without a second draft path.
- [x] 2.10 Extend the existing external-execution JSON ledger and DTO with local confirmation scope, server-only local draft identity, availability, and orthogonal public-observation state; preserve compatible reads of older jobs.
- [x] 2.11 Confirm Xiaohongshu local success from the existing account lock, pre/post baseline delta, normalized title, image count, and observation window without requiring record saved time or screenshots; keep `platform_timestamp` null.
- [x] 2.12 Enforce one draft-creation TaskRun per publishing job for every outcome, including preflight failure; keep confirmation, reconciliation, public polling, candidate binding, availability checks, and metrics pulls read-only and retryable.
- [x] 2.13 Reuse the existing five-minute/24-hour exponential public poll for local drafts and add a read-only restart path that does not require or fabricate a draft remote ID.
- [x] 2.14 Normalize ambiguous or edited-title `creator-notes` results into public-URL candidates; add audited confirmation by the original submitter with workspace-administrator takeover and keep raw note IDs hidden.
- [x] 2.15 Track local availability independently, allow account deletion while marking affected handoffs unavailable, and block new writes when the local image-draft baseline count is 100.
- [ ] 2.16 Reconcile existing failed TaskRun `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20` through a new read-only TaskRun, preserve the original failure, and prohibit direct database status edits or another draft write. Blocked: the now-readable legacy source manifest has no `baseline_ids`; do not synthesize one or enqueue another write.

## 3. Read-only metrics pull

- [x] 3.1 Reuse `PublishMetricsPullTaskParams` and add platform-specific read-only detail/statistics normalization for confirmed remote IDs only.
- [x] 3.2 Extend the existing nested performance DTO with `clicks`; map supported counters into `actual_metrics.content_performance`, preserve source/observed-at/evidence, and never coerce views/likes/clicks/saves into top-level impressions/interactions.
- [x] 3.3 Keep unsupported counters null and reject title-only or unconfirmed metrics attribution.
- [x] 3.4 Add manual trigger, retry, and TaskRun status handling through existing publishing executor APIs.
- [x] 3.5 Verify reports, Oransim/strategy-learning consumers, and ROI validity rules consume the normalized snapshot without a second contract or proxy interaction rate.
- [x] 3.6 Schedule one existing metrics-pull TaskRun 24 hours after `completed`, preserve manual refresh/retry, deduplicate overlapping pulls, and retain the latest successful snapshot.

## 4. Frontend wiring

- [x] 4.1 Extend the publish-center status/evidence view to show confirmation state, platform timestamp, bounded time window, status summary, and evidence presence; keep the full remote ID and evidence refs server-side.
- [x] 4.2 Add a read-only “刷新平台数据” action for confirmed jobs and show running/failed/retryable metrics TaskRuns.
- [x] 4.3 Keep direct mode hidden/disabled in capabilities, dialogs, and actions for the covered platforms.
- [x] 4.4 Reuse existing `contentApi`, `publishApi`, SWR/TaskRun polling, and evidence drawer components; remove no existing manual metrics path.
- [x] 4.5 Add `local_draft_saved`, availability, and public-observation states to the existing TypeScript DTO/status mapping with explicit same-Profile copy and no platform-confirmed claim.
- [x] 4.6 Reuse the settings account TaskRun and one-time noVNC handoff from a publish-center “打开本地草稿” action, exposing only the associated account ID required for routing.
- [x] 4.7 Add “已发布，重新核验” and authorized public-candidate confirmation using public URLs; require the original submitter or workspace-administrator takeover and keep raw IDs hidden.
- [x] 4.8 Make the evidence drawer derive from the latest SWR job and TaskRun instead of a stale object snapshot; show TaskRun ID and safe stage-specific errors, distinguish local observation time from platform time, and rename scheduled-send copy to scheduled-draft copy.

## 5. Tests and acceptance

- [x] 5.1 Add backend unit tests for unique confirmation, ambiguity, missing state/time, baseline filtering, evidence redaction, and no-direct-publish rejection.
- [x] 5.2 Add backend tests for confirmed remote-ID metrics pulls, null missing fields, retry preservation, and ROI sample eligibility.
- [x] 5.3 Add frontend static/type tests for confirmation evidence, metrics refresh polling, failure visibility, and absence of direct-send UI.
- [x] 5.4 Run backend/frontend suites, OpenAPI validation, OpenSpec strict validation, and `git diff --check`.
- [ ] 5.5 Restart the real Docker stack and perform browser acceptance using the single user-provided accounts: for Xiaohongshu require a unique same-Profile baseline delta, normalized title/image count, in-window observation, and human handoff; for Official Account require server-side create/baseline/detail/time evidence; wait for the user to publish/send manually, then resolve the real public identity, read matching metrics, and capture evidence in the playbook without another draft creation.
- [ ] 5.6 Only after evidence is complete, mark this change ready for archive; if platform output remains ambiguous, leave the task open with the exact external blocker.
- [x] 5.7 Product owner accepted the same-Profile Xiaohongshu local draft definition on 2026-07-16. Keep `local_draft_saved` distinct from platform-confirmed/public states, never expose `s:<uuid>` as `remote_id`, and do not submit another draft for the existing job.
- [x] 5.8 Add backend regressions for article payload propagation, plain-text/unknown-type rejection, missing-cover rejection, OpenCLI `draft saved` versus `save attempted`, and unchanged remote-ID/TaskRun/metrics/ROI semantics; validate only with read-only `appmsgid=100000001` in the real account.
- [x] 5.9 Add backend/frontend regressions for one-write invariants, unique local delta without saved time/screenshot, capacity 100, same-Profile handoff, poll timeout preservation/restart, candidate permissions and takeover, account-deletion availability, historical reconciliation, 24-hour metrics scheduling, safe errors, stale-drawer refresh, and local/remote ID redaction.
- [ ] 5.10 Complete the real Xiaohongshu flow without another create command: read-only reconcile the known local draft, open it through the same Profile, wait for the user-controlled publish, run automatic/exact or authorized candidate attribution, verify `completed` with a real note ID server-side, then verify the delayed/manual metrics path.
