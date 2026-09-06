## Why

The browser-backed public-content observation and automatic metrics pull paths for Xiaohongshu and WeChat Official Account are too memory-intensive and operationally fragile for the intended production deployment. The product needs a smaller, auditable loop that keeps account setup and draft creation, lets the user declare that they sent the content, and collects only metrics the platform actually exposes and the existing marketing model can consume.

## What Changes

- **BREAKING** Remove automatic recognition of sent/public content, candidate attribution, public polling, delayed metrics pulls, and platform metrics scraping from the supported product contract for Xiaohongshu and WeChat Official Account. Keep the current implementation code dormant and recoverable, but disable its product capabilities and document it as superseded.
- Keep platform account setup, persistent account profiles, TaskRun-backed draft creation, one-write safeguards, existing draft evidence, and the no-direct-publish rule for Xiaohongshu and WeChat Official Account.
- Add a distinct `user_confirmed_sent` state. It records the authenticated actor and confirmation time as a user declaration, does not require a remote ID, and MUST NOT be represented as platform-confirmed `completed`.
- Replace automatic platform metrics sync with manual cumulative snapshots. The user selects or confirms the platform/content type, supplies the values visible in that platform's dashboard, and records an observed-at time; source-page reference and screenshot are optional audit evidence.
- Allow zero-cost or cost-unknown organic performance snapshots without making them ROI samples. Existing ROI learning remains eligible only when cost is positive and revenue or conversions is available.
- Introduce one canonical alias and metrics catalog for the repository's 13 shipped platform labels. Requirements vary by canonical platform and content type; fields visible for that combination are required, unsupported fields are hidden, and field synonyms map into the existing `actual_metrics` and nested content-performance contract.
- Keep all direct-publish UI hidden for Xiaohongshu and WeChat Official Account. Any real send remains a user action on the platform.

## Capabilities

### New Capabilities
- `platform-metrics-catalog`: Canonical platform aliases, content-type-specific metric definitions, source confidence, field visibility/requiredness, and mappings into the existing marketing and ROI model for the 13 shipped platform labels.

### Modified Capabilities
- `platform-draft-confirmation`: Replace automatic public observation and remote-ID attribution with an audited user-confirmed-sent state while preserving two-platform draft creation, one-write safety, local/platform draft facts, account handoff, and no-direct-publish boundaries.
- `platform-content-metrics`: Replace automatic/delayed platform pulls with manual cumulative snapshots, platform/content-type validation, and zero-cost performance handling without changing ROI eligibility semantics.

## Impact

- OpenSpec and Content handover/capability documentation will mark `add-platform-draft-confirmation-metrics-loop` public-observation and metrics-pull scope as superseded and blocked from production enablement.
- Backend capability responses and executor routes will keep legacy code recoverable but stop advertising or scheduling public polling and metrics pulls; existing `PublishingJob.remote_refs`, `TaskRun`, `actual_metrics`, evidence storage, and ROI services remain the only ledgers/contracts.
- The publish center will make minimal changes: remove automatic observation/sync actions, expose user confirmation, and render a catalog-driven manual metrics form using the existing `publishApi` and SWR job state.
- The change affects platform aliases spanning `blog`, `discord`, `douyin`, `instagram_carousel`, `linkedin`, `reddit`, `substack`, `tiktok`, `wechat_gzh`, `wechat_video`, `x_twitter`, `xiaohongshu`, and `youtube_shorts`, including explicit mappings to current executor IDs where they differ.
- No second task table, browser runtime, evidence store, metrics payload family, ROI formula, or direct-send path is introduced.

## Confirmed Product Decisions (2026-07-17)

- Only `local_draft_saved` and `draft_saved` jobs may receive `user_confirmed_sent`. Failed, ambiguous, and `manual_required` attempts cannot be confirmed. Confirmation is irreversible and idempotent; retries return the first actor/time, while historical `completed` stays a platform fact without a user-confirmation overlay.
- Manual snapshots are allowed only for `user_confirmed_sent` or historical `completed` jobs. `snapshot_at` is monotonic; the same timestamp and payload is idempotent, while a conflicting payload at the same timestamp is rejected.
- Cost stays CNY and may be zero or absent. Such snapshots are reportable but never ROI eligible. Screenshot evidence reuses a user Asset; source references are sanitized descriptions or controlled references, never executor artifact refs in the ordinary request.
- All 13 labels receive catalog-driven manual metrics, but only Xiaohongshu and WeChat Official Account receive account/draft capabilities. Verified core fields may be `required_when_visible`; other verified fields are optional, and Douyin, WeChat Channels, and Xiaohongshu creator-only fields remain provisional this round.
- Ordinary public-poll, candidate, reconciliation, and metrics-sync calls return stable `410 PLATFORM_AUTOMATION_DISABLED`; code and historical data remain readable. Queued-but-unexecuted automatic TaskRuns must not run and record the disabled-product reason; completed history is immutable.
