# Requirement / Scenario Traceability and Acceptance Evidence

Date: 2026-07-17

Runtime: current worktree Compose project `content_feat_submit_adapters`; API `127.0.0.1:18001`, Nginx/frontend `127.0.0.1:18081`, PostgreSQL `127.0.0.1:55443`, Oransim `127.0.0.1:18003`.

## Verification summary

- OpenAPI snapshot equals the current FastAPI schema: 215 paths / 273 schemas; canonical JSON SHA-256 matches (`b183983ec81c94ffd48e93a53a34996d8253a5235380c201558e079aaa9161fb`).
- Reproducible host backend run: `uv run --with-requirements requirements-test.txt python -m pytest -q` with this worktree's explicit asyncpg URL, 205 passed. Focused catalog/manual-feedback/confirmation suite: 69 passed.
- Frontend TypeScript passed; all repository `*.test.mjs` behavior/static tests passed, 137/137, including 4 rendered manual-metrics component/behavior cases.
- `openspec validate simplify-platform-draft-manual-feedback-loop --strict`: passed.
- Canonical specs strict validation: 2 passed.
- `git diff --check`: passed (line-ending warnings only).
- API/Next/Nginx were rebuilt from this worktree; API became healthy and the Next production build completed. Real browser used the authenticated acceptance-admin cookie. Existing historical jobs/accounts stayed read-only; no draft creation, account verification, platform send/publish/freepublish/broadcast, reconciliation, public poll, candidate binding, or metrics pull occurred.

## Traceability matrix

| Requirement | Scenario | Implementation | Automated evidence | Browser/runtime evidence |
|---|---|---|---|---|
| User-confirmed sending is an audited user assertion | User confirms a platform send | `publishing_service.py`, `publish.py`, `schemas/publishing_executor.py`, publish center | `test_phase_g2_confirmation_loop_regressions.py`; `publish-executors-static.test.mjs` | Functional state/copy verified, but the prompt inspection unintentionally accepted the confirmation; see incident below. |
| User-confirmed sending is an audited user assertion | Confirmation has no remote ID | Existing `remote_refs.external_execution.user_confirmation` overlay | Backend no-remote-ID and redaction regressions passed | Result displayed without remote ID/local key/artifact ref. |
| User-confirmed sending is an audited user assertion | Failed or ambiguous draft attempt | Confirmation eligibility guard in `PublishingService` | Focused backend regressions passed | Existing failed Xiaohongshu job did not show the confirmation action. |
| User-confirmed sending is an audited user assertion | Confirmation is retried | Idempotent confirmation service | First actor/time idempotency regression passed | Not repeated in browser to avoid another write. |
| User-confirmed sending is an audited user assertion | Historical platform completion is read | Historical projection compatibility | Historical compatibility regressions passed | Existing historical draft/observation facts remained readable and were not rewritten. |
| User confirmation preserves the underlying draft fact | Local draft becomes user-confirmed sent | Draft status/evidence overlay projection | Immutable draft evidence regression passed | Evidence drawer retained prior draft timing/status facts after the confirmation overlay. |
| Draft creation is once per publishing job | Any outcome after the first attempt | Existing TaskRun one-write guard | Draft-first and one-write suites passed | No create/retry action was invoked. |
| Draft confirmation is no-direct-publish | User sends a draft | Draft-only capabilities and UI | Backend capability/static no-direct-send regressions passed | No direct publish/freepublish/broadcast action was present. |
| Automatic recovery routes are outside the product contract | Queued legacy automation has not executed | Disabled route/scheduler boundary | Every actual HTTP route returns 410/`PLATFORM_AUTOMATION_DISABLED`; a fail-fast DB double proves no TaskRun query/write/commit; queued legacy task regression passed | No automatic action appeared or was invoked. |
| Confirmation evidence is sanitized and replayable | Ordinary DTO reads a user-confirmed job | Safe public projection/evidence drawer | API rejects URL/URI, localhost, IP, protocol-relative, filesystem-path and arbitrary-TLD source references; ordinary DTO drops unsafe legacy/top-level references | Drawer/page omitted actor ID, remote ID, local key, artifact ref, private URL and raw CLI. |
| Manual metrics are cumulative observed snapshots | User records a newer cumulative snapshot | Existing metrics PATCH and manual snapshot merge | Manual snapshot merge regressions passed | Authorized disposable job saved `reading_users=0`, `reading_count=12`, `cost=0`, and a manual cutoff through the real UI. |
| Manual metrics are cumulative observed snapshots | Older or conflicting snapshot is submitted | Monotonic/idempotent snapshot validation | Older/equal/conflict regressions passed | Not mutated in browser. |
| Manual metrics are cumulative observed snapshots | Job has no supported send fact | Metrics eligibility guard | Backend eligibility regressions passed | Failed Xiaohongshu job had no manual metrics action. |
| Visible catalog fields are answered explicitly | Dashboard omits a catalog field | Catalog-driven values plus unavailable reasons | Required/unavailable validation regressions passed | WeChat article dialog showed per-field `平台未提供`. |
| Visible catalog fields are answered explicitly | Field is not applicable to the content type | Content-type catalog filtering | Catalog separation regressions passed | Selected article fields only; no unrelated Story fields. |
| Organic performance does not require ROI eligibility | Zero-cost organic content | Optional non-negative cost and ROI gate | Zero/null/cost/learning regressions passed | Reports showed cost `¥0`, actual ROI `-`, `仅内容表现，不计算 ROI`, and the cumulative counters. |
| Manual evidence is auditable but screenshots are optional | User saves without screenshot | Existing Asset/evidence contract | Optional evidence regression passed | Dialog defaulted to `不附截图`; not saved. |
| Manual evidence is auditable but screenshots are optional | User attaches a screenshot | Authorized existing Asset reference | Evidence authorization/redaction regression passed | Existing Asset selector and safe source help verified; no upload/save. |
| Metrics map to the existing Content contract | Platform exposes only a field subset | Existing `actual_metrics.content_performance` | Unknown/non-applicable/null regressions plus DTO/service rejection of generic top-level counter bypass passed; compatibility counters derive only from explicit applicable mappings | Catalog subset rendered in the existing dialog; persisted WeChat snapshot contained no top-level impressions/interactions. |
| ROI consumers preserve current semantics | Performance exists without ROI inputs | Reports/strategy ROI eligibility gate | Report and strategy ROI suites passed | UI states zero/blank cost does not calculate ROI. |
| One catalog normalizes shipped platform aliases | WeChat Official Account alias is received | `platform_metrics_catalog.py` normalization | Alias regression passed | WeChat job resolved to canonical 公众号/article fields. |
| One catalog normalizes shipped platform aliases | WeChat Channels alias is received | Same backend catalog | Alias regression passed | No existing eligible Channels job; browser not applicable. |
| One catalog normalizes shipped platform aliases | Generated platform has no executor | Safe catalog `draft_supported` flag | 13-label/capability regression passed | Settings advertised account/draft only for Xiaohongshu and Official Account. |
| Catalog coverage matches the 13 shipped labels | Registry and catalog are compared | Backend-owned catalog over shipped registry | Direct parameterized calls to `list_catalog_definitions`, `normalize_platform_key`, and `applicable_metrics` prove exact 13-label coverage, unique aliases, content-type separation, provisional non-enforcement and Discord unsupported | Frontend consumed the live catalog endpoint after capabilities fix. |
| Metric definitions vary by platform and content type | Instagram carousel metrics are requested | Content-type field definitions | Field separation regression passed | No existing Instagram job; automated evidence only. |
| Metric definitions vary by platform and content type | Substack article metrics are requested | Content-type field definitions | Field separation/mapping regression passed | No existing Substack job; automated evidence only. |
| Unverified fields cannot become mandatory | Douyin creator-only field lacks reviewed evidence | Provisional confidence/requiredness | Provisional non-enforcement regression passed | No existing Douyin job; automated evidence only. |
| Unsupported per-content analytics are explicit | Discord server insights are selected | Explicit unsupported catalog entry | Discord unsupported regression passed | No existing Discord job; automated evidence only. |
| Canonical mappings preserve metric meaning | WeChat article readings are entered | Separate readers/read counts | Catalog mapping and metrics validation regressions passed | Browser showed separate 阅读人数/阅读次数 and original/share pairs. |
| Canonical mappings preserve metric meaning | X bookmarks are entered | Catalog mapping to saves/bookmarks | Catalog mapping regression passed | No existing X job; automated evidence only. |
| Safe catalog API drives the frontend | Publish center opens manual metrics | Existing `publishApi/contentApi` and SWR | Static request-layer regression passed | Live catalog rendered the WeChat article dialog. |
| Catalog metrics map only into existing ledgers | New optional watch-time field is saved | Existing nested performance DTO/ledger | DTO/storage regressions passed | No existing YouTube job; automated evidence only. |

## Runtime defect fixed during acceptance

The live publish center initially showed capability-read failure because the new `/metrics-catalog` route had been inserted inside `get_publishing_executor_capabilities()`, leaving the capabilities response construction unreachable. A focused regression reproduced the `None` response, the route boundary was moved without changing the contract, and the live page then loaded `默认发送方式：草稿` with automatic polling/metrics disabled.

Docker rebuild also initially failed while packing unreadable container-owned `.pytest-*` directories. `.dockerignore` now excludes `.pytest*/`; the same full worktree rebuild then succeeded.

## Acceptance incident and archive decision

While inspecting the native confirmation prompt, the browser control call timed out but the prompt was accepted and the existing WeChat Official Account draft was irreversibly recorded as `user_confirmed_sent` at 2026-07-17 11:32:27 CST. No platform send occurred, but this violated the planned read-only acceptance boundary. The audit fact has not been rewritten or hidden.

The user subsequently authorized isolated disposable Content-only fixtures. The fresh final run used Creation `a11ce000-0717-4a00-8000-000000000002` and PublishingJob `b11ce000-0717-4b00-8000-000000000002`, with no platform account, remote ID, TaskRun, executor call, or platform evidence. The real UI saved `reading_users=0`, `reading_count=12`, `cost=0`, `snapshot_at=2026-07-17T09:16:00Z`, and a sanitized human source description. Database replay confirmed no top-level impressions/interactions and zero TaskRuns. Reports displayed the counters with cost `¥0`, actual ROI `-`, and `仅内容表现，不计算 ROI`. The exact job and Creation were each deleted once; both rows and their TaskRun count were then zero. Pre-existing unrelated disposable data was left untouched.

**Archive decision: SUITABLE FOR ARCHIVE after final OpenSpec verification and delta-spec sync.** The prior confirmation incident remains an immutable audit fact and is not counted as valid acceptance evidence. Its replacement evidence uses only the authorized disposable zero-cost path. Server-side source-reference safety, catalog applicability enforcement, backend and rendered frontend behavior regressions, route-level 410/no-TaskRun evidence, reproducible complete suites, container/browser replay, exact cleanup, and tracked/untracked scope review are now closed. No existing historical job may be used for another write-path acceptance.
