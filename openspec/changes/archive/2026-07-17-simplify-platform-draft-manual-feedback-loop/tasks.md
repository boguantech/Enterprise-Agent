## 1. Documentation and supersession boundary

- [x] 1.1 Update `docs/Content/00-AGENT-HANDOVER.md`, the platform capability matrix, API contract notes, ROI/Oransim documentation, and browser acceptance playbook before code changes so Xiaohongshu and WeChat Official Account promise account setup plus draft creation only, followed by user confirmation and manual metrics.
- [x] 1.2 Mark `add-platform-draft-confirmation-metrics-loop` as superseded/not suitable for archive under the new product decision; identify public observation, candidate attribution, reconciliation, delayed metrics pulls, and platform scraping as dormant recovery code rather than supported capabilities.
- [x] 1.3 Add a source-audited 13-label platform alias and metrics matrix to Content documentation, including canonical IDs, content-type variants, field synonyms, units, mapping targets, source URLs/dates, evidence confidence, and unsupported/provisional fields.
- [x] 1.4 Capture reviewed primary or authenticated owner-dashboard evidence before promoting provisional Douyin, WeChat Channels, or Xiaohongshu creator-only fields to required; otherwise leave them optional/provisional and document the exact evidence blocker.
- [x] 1.5 Update OpenAPI documentation examples to distinguish `user_confirmed_sent`, manual cumulative performance, zero-cost non-ROI snapshots, unavailable fields, and historical platform-confirmed records.

## 2. Canonical platform and metrics catalog

- [x] 2.1 Reuse the shipped platform registry and add one backend-owned safe catalog for all 13 labels; do not create a parallel platform table or frontend-only constant source.
- [x] 2.2 Implement canonical alias normalization for generation IDs and existing executor IDs, including `wechat_gzh`/`wechat_official_account`, `wechat_video`/`wechat_channels`, `x_twitter`/`x`, `instagram_carousel`/`instagram`, and `youtube_shorts`/`youtube`.
- [x] 2.3 Define content-type-specific metric entries with canonical field, platform synonyms, number type/unit, required-when-visible policy, mapping target, source/date, confidence, and unsupported reasons.
- [x] 2.4 Expose the safe catalog through the existing publishing-executor/content API surface and request/auth stack without credentials, internal paths, remote IDs, or evidence refs.
- [x] 2.5 Add backend tests proving exact 13-label coverage, one canonical resolution per label, platform/content-type field separation, provisional-field non-enforcement, and explicit Discord per-content unsupported behavior.

## 3. User-confirmed send state and automatic-path disablement

- [x] 3.1 Extend existing executor/ledger DTOs with `user_confirmed_sent` and an internal `user_confirmation` actor/time audit overlay while preserving the underlying draft status, confirmation scope, TaskRun, evidence presence, and history.
- [x] 3.2 Add an idempotent authenticated user-confirmation service and endpoint on the existing publishing job/executor surface; it must not require or synthesize a remote ID, public URL, candidate, or platform timestamp.
- [x] 3.3 Ensure ordinary DTOs display safe user-confirmation status/time/summary and continue hiding actor internals, local draft keys, remote IDs, artifact refs, cookie, token, code, stage, and CLI output.
- [x] 3.4 Stop advertising public polling and metrics pulls in capabilities, stop scheduling 24-hour metrics TaskRuns, and return a stable unsupported result from ordinary product calls to poll restart, candidate confirmation, reconciliation, and platform metrics sync while retaining their implementation and explanatory supersession comments.
- [x] 3.5 Preserve read compatibility for historical `completed`, remote-ID, candidate, observation, reconciliation, scheduled metrics, and successful automatic-snapshot records without rewriting their facts.
- [x] 3.6 Add backend regressions for confirmation authorization, idempotency, no-remote-ID success, immutable draft evidence, one-write invariants, disabled automatic routes/schedulers, capability flags, redaction, and historical compatibility.

## 4. Manual cumulative performance and ROI separation

- [x] 4.1 Extend the existing `ContentPerformanceMetrics`/`actual_metrics.content_performance` DTO with only the optional canonical fields required by verified catalog entries, preserving existing field names and null semantics.
- [x] 4.2 Extend `PATCH /api/v1/publishing-jobs/{id}/metrics` to accept canonical platform/content type, cumulative snapshot cutoff, catalog field values/unavailable reasons, and optional safe source/evidence references without introducing a second metrics endpoint or payload family.
- [x] 4.3 Validate that every required-when-visible field has a value or explicit unavailable reason, reject negative/unknown fields, reject unsafe source references and generic top-level counter bypasses, hide non-applicable fields, and distinguish absent from observed zero.
- [x] 4.4 Permit cost to be zero or absent when valid content performance exists; derive ROI eligibility only for positive cost plus revenue or conversions and keep conversions-only `Offer.conv_value_cny` behavior unchanged.
- [x] 4.5 Merge the latest manual cumulative snapshot into the existing publishing ledger with actor, `snapshot_at`, server `recorded_at`, source, and optional existing-store evidence while preserving prior automatic content-performance history when present.
- [x] 4.6 Verify reports can display zero-cost/non-ROI performance while reports, ranking, Oransim, and strategy learning exclude invalid ROI samples and never infer revenue, conversions, impressions, or interactions from unrelated counters.
- [x] 4.7 Add backend tests for platform/content-type validation, aliases, cumulative replacement, unavailable markers, zero versus null, zero-cost storage, ROI eligibility, conversion-value fallback, source/evidence redaction, generic top-level counter rejection, and no metrics TaskRun creation.

## 5. Minimal publish-center adaptation

- [x] 5.1 Reuse `publishApi`, `contentApi`, existing SWR job polling, TaskRun state, dialogs, and evidence drawer; add only the catalog query, user-confirmation call, and extended manual metrics types/helpers.
- [x] 5.2 Remove or disable ordinary UI actions and copy for public polling, candidate binding, reconciliation, automatic content-performance sync, and metrics TaskRun retry; keep draft creation and same-Profile draft handoff unchanged.
- [x] 5.3 Add a user-controlled `确认已发送` action after a draft fact exists, with explicit confirmation copy that the system does not verify the platform send, and render `用户已发送（未由平台核验）` from latest SWR state.
- [x] 5.4 Refactor the existing manual metrics dialog to render catalog-driven fields by normalized platform/content type, require value or `平台未提供`, record cumulative cutoff time, and accept optional source reference/screenshot through an existing evidence path.
- [x] 5.5 Allow organic performance submission with zero/blank cost, explain that it will not calculate ROI, and retain positive-cost revenue/conversion validation for ROI-eligible entries.
- [x] 5.6 Ensure the evidence/status drawer derives from the latest SWR job and TaskRun, preserves historical platform facts, and never displays local keys, remote IDs, private dashboard URLs, artifact refs, credentials, or raw CLI errors.
- [x] 5.7 Add frontend static/type/component regressions for all 13 labels, alias resolution, content-type field variation, unsupported/provisional fields, user-confirmed state, zero-cost manual metrics, unavailable markers, removal of automatic actions, no direct-send UI, and safe evidence display.

## 6. Contract, regression, and read-only acceptance

- [x] 6.1 Regenerate and review `docs/Content/api-contracts/openapi-schema.json`; verify backend and frontend types agree on catalog, user confirmation, manual snapshots, unavailable fields, and redaction.
- [x] 6.2 Run focused backend suites for publishing executors, draft-first behavior, account runtime, manual metrics, reports, and strategy ROI; run focused frontend tests, type checking, static acceptance, and component/behavior regressions.
- [x] 6.3 Run `openspec validate simplify-platform-draft-manual-feedback-loop --strict`, relevant canonical-spec validation, `git diff --check`, and inspect tracked plus untracked change files to ensure no user changes were overwritten or omitted from version-control scope.
- [x] 6.4 Restart the current worktree's real Docker/frontend stack; use existing jobs for read-only checks and an explicitly authorized disposable Content-only job for the zero/blank-cost write path; verify account settings, draft status/history, catalog-driven manual entry, zero-cost report display, disabled automatic/direct-send actions, zero executor TaskRuns, and exact fixture cleanup. Never exercise confirmation or any other write on an existing historical job.
- [x] 6.5 During acceptance, do not create another Xiaohongshu or WeChat Official Account draft, do not click any platform send/publish/freepublish/broadcast action, do not run public reconciliation, and do not start a platform metrics pull.
- [x] 6.6 Record the Requirement -> Scenario -> implementation -> test -> acceptance evidence matrix and leave the change not suitable for archive if any mapping, verified platform-field source, test, version-control scope, or read-only acceptance evidence is missing.
