## ADDED Requirements

### Requirement: Canonical evidence records derive their state from one executed operation

Each canonical audit record SHALL identify one `matrix_id`, one run, the exact declared operation, HTTP result, trace, evidence path, owner, failure reason when present, refresh/DB reread when applicable and cleanup result. The state SHALL be derived from those facts; a runner MUST NOT accept a caller-supplied `state`, prefill `verified`, `tested`, `failed` or `blocked`, or emit a row for an ID outside the declared replay set without executing the declared operation.

Every completed operation SHALL append its immutable run record immediately to the current run JSONL before the next operation starts. The fixed 106-row projection SHALL remain one row per `matrix_id` and SHALL be regenerated only from the latest valid run record after the main-audit projection lease is held.

#### Scenario: Replay contradicts a prior canonical state
- **WHEN** a fresh replay obtains evidence that differs from the current canonical row
- **THEN** it appends a unique run record with the supersession reason and regenerates the 106-ID canonical projection from the latest valid record for that ID; it does not silently retain the historical result

#### Scenario: An external prerequisite prevents the operation
- **WHEN** DAM real-only capability, an authorized Provider terminal outcome, a real browser harness or another external prerequisite is absent
- **THEN** the record is `blocked`, names the external owner and release condition, records zero prohibited side effects and does not manufacture a failed implementation result

### Requirement: MCP protocol acceptance separates authorization from negotiation

The exact public `/mcp` endpoint SHALL be reachable through the existing reverse proxy and the acceptance suite SHALL test authentication and JSON-RPC negotiation as two independent requests.

#### Scenario: Unauthenticated protocol request
- **WHEN** an acceptance client posts `initialize` to exact `/mcp` without a Bearer token
- **THEN** the existing MCP authentication boundary returns HTTP 401 and no protocol session, token usage or Content mutation is created

#### Scenario: Scoped authenticated protocol request
- **WHEN** an authorized acceptance fixture creates an existing scoped MCP token and posts `initialize` to exact `/mcp` with that token
- **THEN** the existing streamable HTTP server returns JSON-RPC 2.0 with the negotiated supported protocol, the token is deleted in `finally`, and a subsequent request with that token returns 401

### Requirement: Offer and Brand acceptance fixtures exercise the declared result set

Offer pagination and BrandKit acceptance SHALL use disposable facts that make their declared operation observable. A singleton Workspace BrandKit MUST NOT be used as a repeatable creation fixture.

#### Scenario: Offer list crosses a page boundary
- **WHEN** an acceptance Workspace has more Offers than the existing page size and the user selects next page, refreshes and deletes the final item on that page
- **THEN** the Offer page requests the selected API page, renders its returned `items` and `total`, and clamps back to a legal page after deletion without hard-coded 100-item truncation

#### Scenario: BrandKit CRUD and voice suggestion replay
- **WHEN** the acceptance run creates an `acceptance-` Offer and its Offer-scoped BrandKit
- **THEN** `BRAND-02~05` execute their individual base, color/font, asset/logo and voice-job actions, record their own HTTP and terminal state, and delete all created BrandKit, Asset, job and Offer IDs with DELETE/404 evidence

### Requirement: Semantic browser assertions do not encode retired presentation text

Browser acceptance SHALL target an accessible role, stable current business label or server state that expresses the requirement. A test MUST NOT fail a route merely because a historical generic text label no longer appears while the current product label is present.

#### Scenario: Reports route completes its current loading state
- **WHEN** the Reports page resolves its authorization and data requests
- **THEN** `REPORT-02` uses a disposable Creation whose completed `PredictionSnapshot` was produced by the existing Script Writer/Prediction task path, compares the job platform and bound prediction platform through the existing alias normalizer, selects that fixture's actual source platform after its date filter and reapplies the same live filters after refresh before reread, observes the current “效果复盘” or “成效分析” surface; it does not hand-write prediction values, require the retired generic label “报告”, or treat a compatibility-mode already-confirmed job as an unconfirmed transition

#### Scenario: Existing publish source card satisfies the current token contract
- **WHEN** the real-only source card is rendered in an authorized capability environment
- **THEN** `UI-01` verifies the existing card/focus-visible/active behavior against the actual DOM and records either fresh evidence or a concrete missing token; it does not carry forward a stale static finding

### Requirement: Tested audit rows terminate from a fresh declared operation

The 31 canonical rows in `tested-closure-decision-table.md` SHALL each be replayed through their declared local operation or permitted Provider operation. A row SHALL terminate as `verified` only after its own assertions, refresh/readback and cleanup are evidenced; it SHALL terminate as `failed` when an expected implementation assertion is false; it SHALL terminate as `blocked` only when the table's named external precondition makes the operation unsafe or unavailable.

#### Scenario: A local operation replaces a prior tested row
- **WHEN** an `ADMIN-02`, `KOL-03`, `MOBILE-02`, `SET-03` or other local table operation executes on a fresh fixture
- **THEN** its canonical row records the observed `verified` or `failed` result with its HTTP, trace, evidence, owner and DELETE/404 cleanup; the old `tested` row is superseded and never reused as a pass

#### Scenario: A Provider operation cannot obtain an authorized terminal result
- **WHEN** an `ASSIST-*`, `CONCUR-01`, `KNOW-04`, `STUDIO-01` or `STUDIO-05` operation lacks an existing authorized Provider terminal outcome
- **THEN** its canonical row is `blocked` with the Provider owner, release condition and zero external send/publish evidence; it is not marked `failed` merely because the run was prohibited

### Requirement: Audit closure gates include build, contracts and duplicate-path review

Before a selected audit task can become `verified`, the current worktree SHALL pass the frontend production build, affected static contracts, targeted backend tests, and a duplicate-capability scan. A historical pass or a skipped migration test SHALL not satisfy the gate.

#### Scenario: Production build is unavailable
- **WHEN** the frontend build or fresh Compose chunk check fails
- **THEN** the task remains `blocked`, records the build owner and exact failure, and is not marked `[x]`.

#### Scenario: Static contract or backend test fails
- **WHEN** an affected static contract, collection phase, targeted test, or migration test fails or is skipped for a missing environment
- **THEN** the task records `tested=blocked`, names the failing command, and requires a rerun after the owner fixes the contract or environment.

#### Scenario: Duplicate capability is found
- **WHEN** review finds a second client, DTO, ledger, state machine, component, or success fallback for an existing capability
- **THEN** the owner removes or delegates to the existing implementation and adds a negative regression before closure.

### Requirement: Current acceptance documents are revisioned and non-ambiguous

The main audit handover, acceptance matrix and browser playbook SHALL distinguish current run evidence from historical evidence, use the four-state vocabulary, name owner and unblock condition, and require a rerun after any matrix/playbook modification.

#### Scenario: Historical pass conflicts with current blocker
- **WHEN** an older browser or provider record says passed but the current run lacks required evidence
- **THEN** the current row remains `blocked` or `tested`, the historical record is retained as non-signing context, and no task is checked.

#### Scenario: Acceptance matrix is modified
- **WHEN** a matrix or playbook assertion, denominator, or status is changed
- **THEN** the affected business chain is replayed and a new unique run record is linked before the current status is changed.

### Requirement: Live and static OpenAPI are object-level equal

The static OpenAPI owned by the main audit SHALL match the fresh runtime OpenAPI recursively for paths, methods, schemas, security, nullable fields, defaults and response objects; live-only health or compatibility paths SHALL be explicitly reconciled.

#### Scenario: Live/static diff exists
- **WHEN** a recursive diff reports any JSON Pointer difference
- **THEN** the owner records live/static values and either updates the static contract or removes the unintended runtime exposure before verification.
