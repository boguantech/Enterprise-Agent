## Context

The current change line built a browser-backed loop around `PublishingJob.remote_refs`, `TaskRun`, account-scoped Chrome Profiles, artifact manifests, public-content polling, candidate attribution, and delayed metrics pulls. Real acceptance showed that draft creation can be useful, but keeping browser sessions available in production to recognize a later human send and scrape statistics creates unacceptable memory and operational risk. It also makes platform truth dependent on unstable private DOMs.

The new product boundary is intentionally smaller:

```text
account setup -> draft TaskRun -> local/platform draft fact
                                      |
                                      v
                           human sends on platform
                                      |
                                      v
                    user_confirmed_sent (user assertion)
                                      |
                                      v
                  manual cumulative metric snapshot(s)
                                      |
                     +----------------+----------------+
                     |                                 |
             content performance              ROI eligibility gate
                                               cost > 0 and
                                               revenue or conversions
```

The repository already has the required storage and consumer boundaries: `PublishingJob.remote_refs`, `last_error`, `TaskRun`, `actual_metrics`, nested `content_performance`, reports, Oransim/strategy learning, `contentApi`/`publishApi`, SWR polling, and the evidence drawer. The design must reuse them and must preserve all unrelated user changes in the dirty worktree.

The platform-generation registry currently ships 13 labels, while executor IDs use different names for some platforms. The catalog therefore needs a deliberate alias layer instead of renaming historical data.

## Goals / Non-Goals

**Goals:**

- Preserve Xiaohongshu and WeChat Official Account account setup and draft creation without any system-controlled direct send.
- Make a user's manual send acknowledgement observable and auditable without claiming platform verification or requiring a remote ID.
- Disable production product paths that poll public content, attribute candidates, schedule platform metrics pulls, or scrape platform dashboards.
- Collect cumulative manual performance snapshots through the existing publishing metrics contract, with fields driven by canonical platform and content type.
- Keep organic performance useful when cost is zero or unknown while protecting ROI/Oransim learning from invalid samples.
- Establish one source-backed alias and metrics catalog for all 13 shipped platform labels, including explicit confidence and unsupported states.
- Make only minimal frontend changes by reusing existing dialogs, job cards, `publishApi`, SWR state, error handling, and evidence presentation.

**Non-Goals:**

- No direct publish, freepublish, broadcast, or system-controlled final-send action.
- No automatic recognition of public content, remote-ID recovery, public URL candidate binding, or post-send platform polling.
- No automatic, scheduled, or manual-triggered platform scraping for metrics.
- No account/login/draft adapters for the other 11 platform labels in this change.
- No second publishing status table, task system, browser runtime, evidence store, metrics payload family, or ROI formula.
- No claim that a user confirmation proves the platform accepted or publicly exposed the content.

## Decisions

### 1. Treat manual publication confirmation as an audited overlay

Add `user_confirmed_sent` to the existing external-execution business status and persist an adjacent `user_confirmation` object inside `remote_refs.external_execution`. The object contains `actor_user_id`, `confirmed_at`, and optional sanitized user note/source reference. It does not contain or require `remote_id`.

The existing draft fact remains immutable: `local_draft_saved` keeps its same-Profile meaning, `draft_saved` keeps its platform-ID meaning, and their evidence remains available after the derived public status becomes `user_confirmed_sent`. Public DTOs expose the state, confirmation time, and safe summary but not actor internals, local keys, remote IDs, artifact refs, cookies, or tokens.

Alternative considered: reuse `completed`. Rejected because the canonical spec currently requires a real platform ID for `completed`; overloading it would turn a user assertion into a false platform fact and would accidentally re-enable metrics paths gated by `completed`.

### 2. Keep legacy automatic code dormant, recoverable, and outside product capabilities

Do not delete the public-poll, candidate-confirmation, metrics-pull, reconciliation, or 24-hour scheduling implementations. Add a clear supersession comment at their shared capability/route boundary, return a stable unsupported response for ordinary product callers, stop advertising `draft_polling_enabled` and `metrics_pull_enabled`, and remove all frontend triggers. No new TaskRun of these types is scheduled after rollout.

Existing historical TaskRuns, manifests, remote IDs, completed states, and successful metric snapshots remain readable. The dormant code may be restored only by a future OpenSpec change that revisits browser capacity and platform evidence.

Alternative considered: delete the code and schema types. Rejected because the user explicitly requires recovery potential and historical records must remain readable.

### 3. Extend the existing manual metrics PATCH rather than create another contract

Extend `PATCH /api/v1/publishing-jobs/{id}/metrics` and its existing TypeScript helper. The request remains the single manual outcome/performance update and gains:

- canonical `platform_key` and `content_type_key` resolved/validated against the catalog;
- `snapshot_at` for the cumulative platform values and server-side `recorded_at`/actor audit;
- the existing nested `content_performance` object, extended only with optional canonical fields needed by the catalog;
- optional server-validated `source_reference` and optional screenshot evidence reference using the existing evidence/artifact boundary; `source_reference` accepts only a sanitized human description or a future explicitly allowlisted controlled-reference format, rejects URL/URI input, and ordinary DTO projection drops unsafe legacy values;
- an explicit unavailable marker/reason for a catalog field that the selected account/dashboard does not expose.

The service merges a newer snapshot without deleting the previous latest-success audit metadata. A resubmission is an update to the same job's current manual snapshot, not a new metrics table or TaskRun.

### 4. Separate performance validity from ROI eligibility

A performance snapshot is valid when at least one applicable platform field is supplied and every catalog field marked visible for that account/content type has either a value or an explicit `not_available` reason. `cost` may be absent or zero. Such a snapshot is displayed in reports but is not an ROI learning sample.

ROI eligibility remains derived by existing consumers: `cost > 0` and either `revenue` or `conversions` is available; conversions-only still uses `Offer.conv_value_cny`. No interaction-rate proxy or inferred revenue is introduced. Platform content counters never automatically become top-level conversions, revenue, cost, impressions, or interactions unless the catalog declares a lossless mapping. Aggregate interaction counts are accepted only when the platform itself exposes that aggregate or when the UI clearly records a user-approved sum rule.

For catalog snapshots, clients cannot write generic top-level `impressions` or `interactions` directly. The service derives those compatibility fields only from a supplied applicable catalog metric whose `mapping_target` explicitly names that top-level field. Legacy ROI-only updates keep their existing top-level contract.

Alternative considered: keep positive cost mandatory. Rejected because it prevents organic content from contributing legitimate reach and engagement observations.

### 5. Use a canonical platform alias catalog without migrating IDs

The catalog is a versioned, code-owned configuration consumed by backend validation and frontend rendering. Historical IDs remain untouched.

| Shipped label | Canonical platform | Content-type default | Executor alias |
|---|---|---|---|
| `blog` | `blog` | `article` | none |
| `discord` | `discord` | `text_post` | none |
| `douyin` | `douyin` | `video` | none |
| `instagram_carousel` | `instagram` | `carousel` | none |
| `linkedin` | `linkedin` | `post` (explicit article override allowed) | none |
| `reddit` | `reddit` | `post` | none |
| `substack` | `substack` | `article` | none |
| `tiktok` | `tiktok` | `video` | none |
| `wechat_gzh` | `wechat_official_account` | `article` | `wechat_official_account` |
| `wechat_video` | `wechat_channels` | `video` | `wechat_channels` |
| `x_twitter` | `x` | `post` | none |
| `xiaohongshu` | `xiaohongshu` | `image_note` | `xiaohongshu` |
| `youtube_shorts` | `youtube` | `short` | none |

Aliases are normalized at API/service boundaries. UI labels come from the catalog, not scattered page-local maps. A future platform adapter may add executor capability to the same canonical entry without changing the metrics contract.

### 6. Make metric requirements platform- and content-type-specific

Each catalog field declares canonical name, platform label/synonyms, data type/unit, applicability, requiredness (`required_when_visible` or optional), mapping target, evidence confidence, and source URL/date. If the platform or content type has no verified per-content metric, the UI shows `unsupported` instead of inventing fields.

Initial source-backed baseline:

| Platform/content type | Verified manual fields that the catalog can expose | Mapping notes |
|---|---|---|
| Blog/article with GA4 | views, active users, engaged sessions, key events, total revenue | views -> nested views; key events/revenue remain explicit outcome fields and are not inferred when analytics is absent |
| Discord/text post | no verified per-post performance baseline | server growth/activation/engagement are server-level and MUST NOT be attributed to one publishing job |
| Douyin/video | provisional until a creator-dashboard or current official API field list is captured | no field becomes required from community recollection alone |
| Instagram/carousel | views, reach, likes, comments, saves, shares, reposts, total interactions, profile visits | total interactions may map to interactions; reach remains distinct from repeated views |
| LinkedIn/post | impressions, members reached, reactions, comments, reshares, saves, sends; organization posts may also expose clicks | post/article variants remain separate; engagement rate is not stored as a raw count |
| Reddit/post | views, upvotes/upvote rate, comments, shares, reposts, awards | account followers are not attributed to a single post unless the platform explicitly does so |
| Substack/article | recipients, opens/open rate, delivery rate, views, link clicks, likes, comments, shares, free/paid subscriptions, attributed revenue | subscriptions remain typed; only an explicitly selected conversion goal maps them to conversions |
| TikTok/video | views, likes, comments, shares | creator-only fields not present in the verified source stay optional/provisional |
| WeChat Official Account/article | reading users/count, original-page users/count, share users/count, favorites | repeated reads and unique readers remain separate; favorites map to saves |
| WeChat Channels/video | provisional until the owner dashboard supplies field evidence | the public landing page proves data-query capability, not individual field semantics |
| X/post | impressions, likes, replies, reposts, quotes, bookmarks; authenticated analytics may expose profile/url clicks | bookmarks map to saves; quotes and reposts remain separately auditable |
| Xiaohongshu/image note | public likes, comments, collects are verified; creator-only views/shares/follows remain provisional until dashboard evidence | collects map to saves/collects; no local draft key or public-title match is needed |
| YouTube/Short | views, engaged views, likes, comments, shares, subscribers gained/lost, watch time, average view duration | subscriber deltas and watch time remain distinct; playlist saves are not Short saves |

Primary references captured during exploration:

- Google Analytics Data API schema: https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema
- Discord Server Insights FAQ: https://support.discord.com/hc/en-us/articles/360032807371-Server-Insights-FAQ
- Instagram media insights: https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media/insights
- LinkedIn organization share statistics: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/share-statistics
- LinkedIn member post statistics: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/members/post-statistics
- Reddit post/comment insights: https://support.reddithelp.com/hc/en-us/articles/35363096996500-Post-Comment-Insights
- Reddit Pro performance: https://support.reddithelp.com/hc/en-us/articles/47618462633364-Reddit-Pro-Feature-Performance
- Substack metrics guide: https://support.substack.com/hc/en-us/articles/5320347155860-A-guide-to-Substack-metrics
- TikTok Research API video fields: https://developers.tiktok.com/doc/research-api-specs-query-videos
- WeChat Official Account analytics: https://developers.weixin.qq.com/doc/offiaccount/Analytics/Graphic_Analysis_Data_Interface.html
- X API data dictionary: https://docs.x.com/x-api/fundamentals/data-dictionary
- Xiaohongshu creator platform landing page: https://creator.xiaohongshu.com
- WeChat Channels assistant landing page: https://channels.weixin.qq.com
- YouTube Analytics metrics: https://developers.google.com/youtube/analytics/metrics

The catalog MUST NOT upgrade provisional fields to enforced fields until a primary source or an authenticated owner-dashboard capture is reviewed. Such a capture documents labels and semantics only; the system still does not scrape it.

### 7. Keep the frontend adaptation intentionally small

Reuse the existing publish-center job card and metrics dialog:

- replace automatic-public-observation copy/actions with a single user-controlled `确认已发送` action after a draft fact exists;
- clearly label the result `用户已发送（未由平台核验）`;
- remove or disable `同步内容表现`, candidate confirmation, and polling restart actions;
- render metrics fields from the catalog for the job's normalized platform/content type;
- require each visible field to have a value or `平台未提供` marker;
- keep cumulative snapshot time, source reference, and optional screenshot/evidence controls in the same dialog;
- continue polling only the existing job/TaskRun needed for draft creation, not public content or metrics tasks.

All network calls remain in `publishApi`/`contentApi`; no page-local fetcher or parallel state store is introduced.

## Risks / Trade-offs

- [Risk] User confirmation can be inaccurate. -> Label it as a user assertion everywhere, record actor/time, preserve draft evidence, and never satisfy platform-confirmed `completed` semantics.
- [Risk] Manual metrics are susceptible to entry errors. -> Apply catalog-driven numeric validation, cumulative snapshot timestamps, actor audit, optional source/screenshot evidence, and explicit unavailable reasons.
- [Risk] Platform dashboards change labels or definitions. -> Version catalog entries, retain source/date/confidence, and require reviewed primary evidence before making a field mandatory.
- [Risk] Disabling automatic paths leaves dormant code to maintain. -> Centralize the disablement at capability/route/scheduler boundaries, add supersession comments and regression tests proving no product path reaches it.
- [Risk] Old jobs have `completed` and automatic snapshots. -> Preserve them as historical facts; do not rewrite or downgrade existing records.
- [Risk] Some content types have no verified per-post metrics. -> Show unsupported/provisional status and allow ROI outcome entry only when the existing business outcome rules are met; do not fabricate counters.
- [Risk] A single large catalog can drift between backend and frontend. -> Serve the safe catalog from the backend and generate/render the frontend from that response instead of duplicating constant maps.

## Migration Plan

1. Update Content handover, platform capability matrix, API contract notes, and the old change audit with the superseding product boundary before code changes.
2. Add the safe catalog response and extend the existing manual metrics DTO/service without migrations or new tables.
3. Add `user_confirmed_sent` and its audit overlay to existing schemas/service/public projection; preserve historical state compatibility.
4. Disable capability advertisement, scheduling, and ordinary product routes for public polling, candidate attribution, reconciliation, and metrics pulls while retaining readable historical code/data.
5. Make the minimal publish-center changes and reuse current SWR/API/evidence components.
6. Run backend/frontend/OpenAPI/OpenSpec/static regression tests, then verify read-only behavior with existing jobs. A write-path acceptance may use an explicitly authorized, disposable Content-only Creation/PublishingJob fixture that has no platform account, remote ID, TaskRun, or executor invocation; delete it after evidence is captured. Do not create another Xiaohongshu or WeChat draft and do not click any platform send button.

Rollback restores the previous capability advertisement and frontend actions without data migration. New `user_confirmed_sent` records remain readable as manual audit facts and MUST NOT be converted to `completed` during rollback.

## Resolved Questions (2026-07-17)

- Douyin, WeChat Channels, and Xiaohongshu creator-only fields remain provisional in this change. Promotion requires a later reviewed primary field specification or authenticated owner-dashboard capture that records label, scope, unit, semantics, account/content-type applicability, capture date, and reviewer; a landing page or community recollection is insufficient.
- Optional screenshots reuse an existing user-uploaded Asset reference. Executor artifact manifests remain server-side historical execution evidence and are not accepted as the ordinary manual-metrics screenshot input. Source references are sanitized descriptions or controlled references; private dashboard URLs are not exposed in ordinary DTOs.
- Confirmation is allowed only from `local_draft_saved` or `draft_saved`, is irreversible and idempotent, and never overlays historical `completed`. Manual snapshots require `user_confirmed_sent` or historical `completed`, use monotonic `snapshot_at`, keep cost in CNY, and treat zero/absent cost as non-ROI.
- Disabled automatic routes use stable `410 PLATFORM_AUTOMATION_DISABLED`. Queued-but-unexecuted automatic TaskRuns are prevented from running and receive a stable disabled-product result; completed history is read-only.
- Zero/blank-cost browser-save acceptance must never use a real operating platform account or production-like historical job. Use an explicitly authorized disposable Content-only job, prove that no TaskRun or platform identifier is created, verify report display, and delete the fixture by exact IDs.
