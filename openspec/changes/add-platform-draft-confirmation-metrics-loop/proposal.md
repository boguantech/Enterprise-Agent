## Why

> **Superseded on 2026-07-17.** This change is not suitable for archive as a supported product capability. `simplify-platform-draft-manual-feedback-loop` replaces public observation, candidate attribution, reconciliation, delayed metrics pulls, and platform scraping with audited `user_confirmed_sent` plus manual cumulative snapshots. Existing completed work remains dormant recovery code and historical read compatibility only.

The current external draft executor can submit a real task, but a platform response that contains only an ambiguous list row does not prove that this task created a platform draft. Real browser acceptance on 2026-07-16 established that OpenCLI 1.8.4 Xiaohongshu `drafts` reads the current Chrome Profile's `draft-database-v1` IndexedDB rather than an account-cloud draft service: its `s:<uuid>` value is a local database-key encoding, not a platform remote ID, and the draft is not expected to appear on a phone or another browser Profile. The existing acceptance account also has no stable, auditable path from a confirmed public platform item to the marketing metrics already consumed by Content reports, Oransim learning, and ROI ranking. This change establishes a read-only, no-direct-publish loop for Xiaohongshu and WeChat Official Account while keeping local-browser drafts, platform drafts, and public content as distinct evidence levels.

## What Changes

- Add platform-specific draft confirmation after submission: discover candidates, automatically extract a platform ID from the existing browser page when available, read the platform detail/edit view, and require a confirmed draft state plus a parseable submission time window. A Xiaohongshu IndexedDB record may establish `local_draft_saved` for the same Profile but MUST NOT establish `platform_draft_confirmed`, `remote_id`, or cross-device visibility.
- Persist the raw response, normalized confirmation, baseline IDs, local submission/poll timestamps, TaskRun ID, platform remote ID, and evidence artifact references in the existing server-side publishing ledger. Ordinary-user responses expose only stable confirmation status, time, summary, and whether evidence exists; they do not expose the remote ID or artifact references.
- Treat ambiguous platform IDs, missing platform state/time, and title-only platform matches as non-success states. For accepted Xiaohongshu local drafts, require the unique locked baseline delta and in-window observation instead of a platform timestamp; never fabricate `remote_id` or `draft_saved`.
- Add read-only metrics collection for already-sent content on the current verified account, using the existing executor task and `actual_metrics.content_performance` DTOs: schedule one automatic snapshot 24 hours after public confirmation and retain the existing manual refresh/retry action. Preserve clicks as a nested performance field without changing ROI semantics.
- Attribute metrics to a publishing job only through a confirmed `remote_id`; keep unavailable metrics as `null`.
- Reuse the existing `PATCH /api/v1/publishing-jobs/{id}/metrics`, reports, Oransim prediction, strategy-learning, TaskRun polling, evidence drawer, and platform account runtime.
- Keep direct publishing unavailable in the UI and capability surface for this change; no platform direct-send path is introduced or exercised.
- Expose the human handoff boundary explicitly: Xiaohongshu local drafts are opened and manually published only from the same persisted noVNC Profile; WeChat Official Account drafts are opened in the account's `mp.weixin.qq.com` draft area and manually sent by a human.
- Adopt same-Profile Xiaohongshu local drafts as an accepted product capability. `local_draft_saved` is a successful human-handoff state, but it is not a platform-confirmed or metrics-ready state and never carries a platform `remote_id`.
- After `local_draft_saved`, reuse the existing read-only public-content poll for a 24-hour exponentially backed-off window and provide an explicit “已发布，重新核验” action that starts another read-only window without creating a draft.
- Automatically bind a public Xiaohongshu note only when account, exact normalized title, first-seen publication window, and uniqueness agree. When the human changes the title or candidates conflict, show public URLs as read-only candidates and let the original task submitter confirm one; a workspace administrator may take over when the submitter is unavailable. Raw note IDs remain hidden from the UI.
- Allow only one draft-creation submission per publishing job, including preflight failures. All later recovery actions are read-only; another write requires a new content version and publishing job.
- Keep local draft keys server-side only. Preserve `local_draft_saved` as an immutable historical fact if the draft/Profile later becomes unavailable, while exposing availability and reason separately. Platform-account deletion remains allowed and marks pending local handoffs unavailable.
- Block Xiaohongshu draft creation when the local draft store is at its 100-item capacity so the platform cannot silently evict older drafts.
- For real Official Account acceptance, Content may create exactly one explicitly authorized draft after a read-only baseline and idempotency check. The user publishes that draft manually in the platform backend; Content then performs read-only sent-content discovery and metrics collection. The system never invokes direct publish.

## Capabilities

### New Capabilities

- `platform-draft-confirmation`: Confirm and audit platform drafts for Xiaohongshu and WeChat Official Account without direct publishing.
- `platform-content-metrics`: Read existing public-content performance metrics and map them into the existing publishing metrics and ROI-learning contract.

### Modified Capabilities

None. The existing Content metrics contract is reused; this change adds adapters and orchestration around it rather than changing its required semantics.

## Impact

- Backend: publishing executor, platform adapters/runtime, publishing ledger, TaskRun parameters, evidence manifests, and metrics pull handling.
- Frontend: publish-center status/evidence presentation and a read-only manual metrics refresh action, reusing existing components and API modules.
- Contracts: OpenAPI schemas and DTO documentation for confirmation evidence and metrics source fields; no new ROI calculation semantics.
- Operations: Docker/OpenCLI or Wechatsync configuration must expose read-only list/detail/metrics commands for the verified accounts. Existing account sessions and historical content are read only.
- Acceptance: update the browser acceptance playbook with platform confirmation and metrics evidence checks; do not submit another draft merely to manufacture test data.

## 2026-07-18 Lifecycle Decision

This change remains an incomplete historical implementation record and is superseded for the supported product path by `simplify-platform-draft-manual-feedback-loop`. The current contract is account setup, verified login, one real draft fact, human platform sending, `user_confirmed_sent`, and manual cumulative metrics through the existing metrics PATCH. Public observation, candidate attribution, reconciliation, 24-hour metrics scheduling, and platform scraping are dormant recovery code only; they must not be restored by the new replay-gap changes.

The remaining external evidence is intentionally not converted into a fake pass: task 2.16 remains blocked because the legacy source manifest lacks `baseline_ids`; tasks 5.5, 5.6, and 5.10 remain open/blocked because this worktree is not authorized to create another platform draft or send content. New implementation work is split into domain changes and must cite the original issue IDs and matrix IDs rather than extending this superseded automatic loop.
