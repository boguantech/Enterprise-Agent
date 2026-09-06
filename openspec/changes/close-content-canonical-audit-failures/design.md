## Context

`unified-audit-ledger-20260824.jsonl` is the current 106-ID audit universe: 58 `verified`, 31 `tested`, 10 `failed`, 7 `blocked`. Its failed subset mixes three different facts:

| Track | IDs | Current root cause | Responsible boundary |
| --- | --- | --- | --- |
| Evidence contract | `REPORT-02`, `BRAND-02~05`, `UI-01`, `AI-SCENE-01`, `ASSET-AI-01`, `DCI-MCP-01~02` | The canonical runner hard-codes several results, does not execute the declared action, and uses one unauthenticated request for incompatible MCP assertions. `REPORT-02` also used the retired “报告” text while the current page exposes “效果复盘 / 成效分析”. | Content acceptance owner; only existing test, fixture and evidence paths |
| Content implementation | `DCI-MCP-02`, `OFFER-10`, `ASSET-AI-01` | Nginx proxies `/mcp/` but not exact `/mcp`; Offer UI asks the existing paginated API for only `page=1&page_size=100`; Asset tagging can resolve an exception to `StubAIAdapter`, return with empty tags, then mark parsing done. | This change: existing Nginx, Offer page/helper, Asset/provider boundary and worker env projection |
| External gate | `A11Y-01`, `CAP-GATE-04`, `PUBLISH-07`, `SIM-02`, `STUDIO-02~04` | DAM real-only controls or authoritative Provider terminal outcomes are unavailable. | DAM integration owner or AI Provider owner; this change records but does not implement the dependency |
| Tested closure | `ADMIN-02`, `ASSIST-02/04/05`, `BOUND-04/05`, `BROWSER-01-FIREFOX/02`, `CONCUR-01`, `ENV-01`, `KNOW-04`, `KOL-03/04`, `MOBILE-02/03`, `OFFER-06/08`, `PUBLISH-05/06`, `RBAC-01`, `SET-02/03/04/06/09/10`, `SHELL-01`, `SIM-03`, `STUDIO-01/05`, `WORK-01` | Historical UI/GET/partial fixture evidence never completed the declared mutation, fresh readback and cleanup. | Content acceptance owner; Provider owner only for the 7 Provider-terminal operations |

The worktree is already materially dirty. The change may only edit leased files in the table below. Main-audit-owned handover, static OpenAPI, global matrix/playbook and the canonical projection are not edited until that lease is explicit.

## 2026-08-25 Failure triage decision

The current failed projection is split into three implementation angles, not one undifferentiated backlog:

| Angle | IDs | Boundary | First proof |
| --- | --- | --- | --- |
| Content implementation, data contract and page state | `BRAND-02~05`, `OFFER-10`, `REPORT-02`, `UI-01` | BrandKit disposable fixture/uniqueness, Offer pagination, immutable report snapshot binding and publish UI semantics | Existing API/service/component/DTO/state-machine replay with API/DB reread, refresh and DELETE/404 |
| Provider runtime and terminal state | `AI-SCENE-01`, `ASSET-AI-01` | Existing Provider readiness, scene binding, worker and AssetProcessingJob terminal truth | Read `has_key`/active config/binding/authorization first; only a real terminal trace can produce `verified` |
| Security wiring and MCP evidence | `DCI-MCP-02` | Exact `/mcp`, scoped disposable token, initialize negotiation and invalidation | Authenticated initialize success plus token deletion/invalidation; unauthenticated negative path remains separate |

The supplemental surface replay does not supersede these canonical IDs and does not expand the denominator. Historical tasks marked complete in earlier runs are evidence of an earlier snapshot only; they cannot change the latest canonical state without a new append-only record.

## Goals / Non-Goals

**Goals:**

- Make every state change evidence-derived: one ID, one executed operation, exact HTTP/trace/evidence path, refresh/DB reread where applicable, owner, failure reason, cleanup and four-state result.
- Repair the smallest Content-owned defects without adding a client, store, DTO, Provider implementation, table, mock or success fallback.
- Rerun all affected IDs against the current worktree and preserve unresolved external requirements as `blocked` with a concrete unblock condition.

**Non-Goals:**

- No DAM backend, real DAM approval, external publish/send, platform draft, automated metrics pull, external Provider control plane, approval system or historical-data rewrite.
- No global documentation edit without the main-audit lease; no claim that any of the other 96 IDs remain valid merely because they have a historical `verified` row.
- No full UI redesign: `UI-01` and `A11Y-01` are re-evidenced against the existing component tokens and real capability gate.

## Decisions

### 1. Canonical status is derived, never prefilled

The runner's operation helper accepts an observation object, never a `state` argument. It records an ID only after the declared action executes. It may mark `verified` only with the complete browser/API/DB/refresh/cleanup chain, `tested` only with the narrower evidence it actually has, `failed` only after an expected assertion is falsified, and `blocked` only with an external prerequisite plus its owner and release condition. The 31-row replay set is the only accepted matrix-id input; historical IDs and prefilled rows are not emitted.

The append-only run record carries `matrix_id`, `run_id`, HTTP, trace, evidence path, owner, failure reason and cleanup result. Each record is appended as soon as that ID completes, before the next ID begins. The 106-row canonical projection is regenerated from the latest valid record per `matrix_id`; this preserves the fixed audit universe while retaining immutable per-run evidence. Directly appending duplicate IDs to the projection was rejected because it would make the denominator ambiguous.

### 2. MCP negative and positive paths are separate operations

`DCI-MCP-01` sends no credential to exact `/mcp` and requires `401`. `DCI-MCP-02` creates an existing scoped disposable MCP token through the authorized Settings API, sends an `initialize` JSON-RPC request with that token, asserts the negotiated protocol, then deletes the exact token and verifies its invalidation. The production Nginx config receives an exact-path proxy beside its existing `/mcp/` proxy; the Compose-mounted development config receives that same exact and legacy pair to the same API upstream. No second MCP server or route is created.

Using `ALLOW_OPEN_ACCESS`, accepting 404 as a security result, or turning off token verification were rejected because production requires a scoped token.

### 3. Offer paging remains a page concern

The API already returns `items`, `total`, `page` and `page_size`. The Offer page owns a `page` state, requests that state through `offersApi.list`, resets to page one only for a changed result set, and clamps after deleting the final item on a page. Source inspection found no reusable pager: Knowledge, KOL and Publish each have an equivalent page-local presenter. Extract that identical stateless presenter once under the existing UI component namespace and migrate those four consumers. No list endpoint, client state store, DTO or backend query is introduced.

### 4. Provider resolution fails closed at the Asset boundary

Asset parsing may still complete metadata/thumbnail work, but visual recognition is not successful unless a non-Stub `asset_tagging/vision_llm` adapter returns structured tags and confidence. Secret decryption, Provider selection or invocation failure produces the existing failed TaskRun/Asset terminal path and clears stale AI output. A worker that resolves stored credentials receives the existing decrypt-key material; it does not fall back to a different Provider, active default, mock result or `done` state.

Changing the global adapter to throw for every consumer was rejected because non-AI surfaces legitimately use the existing Stub boundary. The minimal decision is to make the Asset AI call-site distinguish “no runnable adapter” from a successful parser result, with focused regression coverage.

### 5. Brand, Report and UI are replayed with semantic fixtures

`BRAND-02~05` use an `acceptance-` Offer-scoped BrandKit rather than trying to create a second singleton Workspace BrandKit. The replay performs the specific base/color/font/logo/voice operation before recording each result and deletes every created BrandKit, Asset, job and Offer. `REPORT-02` creates its disposable Creation through the existing Script Writer/Prediction task path and allows its one real Provider request a bounded 90 seconds before it polls for a real completed immutable prediction snapshot; it never hand-writes ROI values or inserts snapshot rows. A bounded request timeout remains a failed evidence record with a zero-residual reread. Reports compare the job's Content platform and immutable prediction platform through the existing prediction normalizer, so aliases such as `xiaohongshu` and `xhs` do not discard a valid binding. Compatibility review may already be `confirmed`, so the runner rereads that terminal state before metrics instead of treating a repeated confirm as a new transition. Reports use role/heading or current business labels rather than the retired generic “报告” substring. `UI-01` reads the actual source card and focus tokens; if the current source remains compliant, it changes only by fresh evidence.

### 6. External gates remain explicit

`A11Y-01` waits for real-only DAM controls plus a usable three-browser keyboard harness. `CAP-GATE-04` and `PUBLISH-07` wait for real manifest/provider/identity/secret/observability without external delivery. `SIM-02` and `STUDIO-02~04` require a permitted Provider terminal run; no fake success or altered external configuration is acceptable.

### 7. Tested rows use two fixture classes, not a third implementation

The 25 local rows use existing APIs and a disposable `acceptance-` fact when a mutation is required; all are expected to resolve to `verified` or `failed`. Six Provider-terminal rows first read the existing redacted readiness and only call the existing adapter when it is authorized; otherwise they resolve to explicit `blocked`. `PUBLISH-05/06` never manufacture a user-external-send fact to create a fixture. The per-ID owner, assertion, cleanup and release conditions are maintained in `tested-closure-decision-table.md`.

### 7a. Provider-terminal unblock reuses the active Codex-compatible configuration

The follow-up preflight reads the existing active LLM projection, encrypted-key availability, approved flag, scene rows and per-Workspace authorization scopes. The current active configuration already points to the Codex-compatible endpoint and `gpt-5.6-terra`; the observed gap is that `asset_tagging/vision_llm` is unbound and the existing LLM authorizations expose only `text_llm`. A non-persisting validation with the supplied credential returned HTTP `200`, while the first real fixture run failed with the previously stored credential. The minimal repair is to replace the credential on that same existing config through its current Settings API, update the scene binding and authorization rows through current Settings/Admin APIs, then run `ai-provider-surface-acceptance.spec.ts` and the existing Studio/Knowledge/Assistant fixtures. Provider-terminal evidence must retain the real HTTP status and a safe error code when the SSE stream fails; raw provider payloads, credentials and tokens remain excluded. No raw key is written to source, evidence or logs, and no second Provider row is created.

The first post-repair Assistant replay reached the real Provider terminal path (`HTTP 200`, `thinking`, `tool_start`, `tool_end`, `token`, `answer_done`, `done`) and persisted two tool rows plus the final answer. It was incorrectly reported as a fixture failure because the assertion required the Chinese numeral `三十七摄氏度`, while the Provider returned the semantically equivalent `37 摄氏度`, and because the fixture only accepted the retired `search_knowledge` label while the existing MCP surface emitted `ask_kb`. A subsequent replay selected the other existing read-only knowledge path (`list_knowledge`) together with offer context and brand/memory reads. The fixture therefore asserts the invariant—an existing offer-context tool plus at least one existing knowledge-read tool, successful tool ends, and a fact-grounded final answer—not a single nondeterministic planning sequence. It must not weaken the business assertion to mere page text or change runtime behavior. `runtimeLogMatch` remains diagnostic evidence, but API/DB/SSE terminal evidence is the state decision when the log collector misses a container line.

### 8. Compose login uses a deterministic package-manager runtime

The frontend container uses the repository's existing pnpm `10.12.0`, declared in the mounted `frontend/package.json` (and root workspace metadata); `node:22.19-alpine` is used instead of a floating Node tag. Compose sets `COREPACK_DEFAULT_TO_LATEST=0`, `CI=true`, and persists Corepack's cache in a named volume. The existing `frontend_node_modules` volume and single frontend command remain the dependency/build/start path. No npm/yarn path, second package manager, or application fallback is introduced.

The login unblock is proven only when the standard Compose command serves `/login` and its first Next chunk, followed by Golden Cookie sign-in and `/api/v1/auth/me`. A registry interruption remains a runtime `failed` result; it is not converted to a browser `verified` result.

### 9. Canonical browser navigation follows the existing component state

The dashboard renders Content links inside the existing `企业资产` accordion and studio links inside `创作工具`; a direct locator lookup before expanding either group is not an executed browser operation. The runner therefore opens `/content`, clicks the appropriate existing accordion button when the target link is not rendered, waits for the target link, clicks it, reads the navigation response and reloads the destination. It does not add test-only navigation links or call `page.goto` as a substitute for the click.

The API health assertion uses the existing `/health` route, which is the Compose/Nginx health contract; `/api/v1/health` is not a Content endpoint. A browser document response of `200` or `304` is accepted only when its semantic page surface remains present after refresh; the login shell additionally requires the first referenced Next chunk to be fetched successfully. This keeps cache semantics separate from an actual 502/5xx failure.

Settings operations follow the existing user-menu and settings-tab controls. The MCP fixture uses the existing allowed `read` tool profile, then deletes the returned token and rereads the existing token list; `assistant-v1` is an internal delegation profile and is rejected by the existing HTTP contract. The token API has no detail GET route, so cleanup asserts `DELETE=204` plus list absence rather than inventing a 404 endpoint. The platform-account row clicks the existing `发布配置` tab, rereads the same tab after the page's normal refresh reset, and only reads its readiness/login-entry boundary; it does not create an account or start an external login.

## Risks / Trade-offs

- [A new run contradicts an existing ledger row] → Append its immutable evidence first, regenerate the 106-row projection deterministically, and state the supersession reason.
- [Scoped MCP-token fixture leaks a secret] → Generate it only in process, record only token ID/HTTP/trace, delete it in `finally`, and verify 401 after deletion.
- [Asset terminal failure makes an otherwise usable file appear unavailable] → Preserve the file and metadata; expose a business retry state, but never call empty tags a completed recognition.
- [Pagination patch overlaps existing dirty frontend work] → Obtain lease and use the existing helper/component only; stop if the file's active owner cannot release it.
- [Provider/DAM environment stays unavailable] → Keep the specific IDs `blocked`, retain current evidence and do not broaden implementation scope.

## Migration Plan

1. Obtain leases for the affected test, Nginx, Offer and Asset files; preserve unrelated dirty changes.
2. Add focused red tests for exact `/mcp`, Offer page two-page navigation, non-Stub Asset tagging and canonical evidence derivation.
3. Apply the three minimal Content changes, then run targeted and affected full tests, strict validation, build, lint and typecheck.
4. Run permitted real-container/Golden-Cookie browser evidence. Create no platform draft, external send or DAM approval. Append the per-run evidence and regenerate the canonical 106-ID projection after each completed ID.
5. Delete fixture objects, files, tokens and authentication state; verify DELETE/404 and DB readback before changing an ID's state.

Rollback is file-local: revert the Nginx exact location, Offer page pagination binding or Asset boundary only if its focused regression proves a regression. Evidence records are not deleted; a rollback run appends a new result.

## Open Questions

- Which active owner holds the currently untracked `frontend/tests/canonical-real-rerun-20260824.spec.ts` and the dirty Offer/Asset files, and can it release a lease for the focused patch?
- Does the current Golden worker receive the same configured `CONTENT_CHANNEL_ENCRYPTION_KEY` used to encrypt its selected Provider row? The answer must be read from the running container without exposing the value before the Provider IDs are reclassified.
- Is the existing shared pager component already suitable for Offers, or does its current public interface need a narrow extension? This is decided by source inspection before code is changed.
