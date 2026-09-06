# Main integration audit evidence - 2026-08-30

This is a current-worktree audit record for tasks 5.4, 7.3, 7.4 and 7.5. It
does not promote historical acceptance output to a signing result.

## Baseline

- Worktree revision: `11b1634eb545aa36eca30a71076eabe5a002dfd5`.
- `openspec status --change close-content-canonical-audit-failures --json`:
  exit `0`; the change has 30/36 tasks complete and 5.4/7.3/7.4/7.5 remain
  unchecked (7.1/7.2 are owned by Wave 4/UI).
- `openspec validate close-content-canonical-audit-failures --strict`: exit
  `0`.
- `git diff --check`: exit `0` with repository line-ending warnings only.
- The shared worktree is dirty. No unrelated owner changes are reverted.

## Live/static OpenAPI preflight

The live API at `http://127.0.0.1:18001/openapi.json` currently exposes 226
paths and 305 schemas. The static contract has 224 paths and 305 schemas. A
recursive object comparison found exactly these seven JSON Pointer differences:

| JSON Pointer | Static | Live | Owner/action |
|---|---|---|---|
| `/components/schemas/PredictionResultProjection/properties/persona_provenance` | absent | nullable array of objects | LightGBM contract; add to static contract |
| `/components/schemas/PredictionResultProjection/properties/persona_source/anyOf` | `const=llm` string or null | unconstrained string or null | LightGBM runtime contract; mirror live shape |
| `/info/title` | `FastAPI` | `钱言AI` | main audit static snapshot |
| `/info/description` | absent | current app description | main audit static snapshot |
| `/info/version` | `0.1.0` | `1.6.4` | main audit static snapshot |
| `/paths/~1health` | absent | `GET` health operation | main audit static snapshot |
| `/paths/~1health~1oransim` | absent | `GET` super-admin diagnostic | main audit static snapshot |

No path-count-only comparison is accepted. The static file will be updated to
the live values and rechecked recursively after the change.

## Test-contract and duplicate preflight

- The application deliberately uses `create_async_engine`; a synchronous
  `postgresql+psycopg2://` URL must remain a negative failure for direct app
  imports. Positive PostgreSQL evidence must inject an explicit
  `postgresql+asyncpg://` URL; the Assistant wrapper provides an explicit
  SQLite async fixture for local contract tests when no async PostgreSQL URL is
  supplied.
- The cross-domain scan is read-only and classifies intentional test doubles,
  compatibility guards and adapter fallbacks separately from production
  success paths. It must report no second client, DTO, store, ledger, state
  machine, component or success fallback introduced by this change.
- Task 5.4 cannot be checked while the eight unauthenticated Playwright state
  screenshots remain undeleted and the current run projection lacks a complete
  cleanup proof. Destructive deletion is not attempted without an exact,
  validated target path.

## Current four-state decision

The implementation is partial and local tests are available, but the selected
tasks remain `verified=blocked` until the recursive diff is zero, all required
backend/migration/frontend gates are rerun on the same revision, and current
matrix/playbook evidence proves cleanup and revision ownership. No task is
checked in this record.

## Current rerun 2026-08-30 (frozen revision `11b1634eb545aa36eca30a71076eabe5a002dfd`)

Independent rerun results (exit codes are recorded, not inferred from agent
reports):

| Command | Exit | Result |
|---|---:|---|
| `openspec status --change close-content-canonical-audit-failures --json` | 0 | 30 checked / 6 unchecked; 5.4 and 7.1–7.5 remain unchecked |
| `openspec validate close-content-canonical-audit-failures --strict` | 0 | valid |
| UI parity strict validation (both changes) | 0 | valid after delta specs were added |
| `git diff --check` | 0 | no whitespace errors; line-ending warnings only |
| `pnpm --dir frontend typecheck` / `pnpm --dir frontend build` | 0 / 0 | TypeScript clean; Next generated 26 routes |
| `node --test frontend/tests/*.test.mjs` | 0 | 196 passed, 0 failed |
| `docker compose ... build frontend` | 0 | immutable `content-frontend:local` built |
| `/login` and first `/_next/static/*.js` | 0 | HTTP 200 / HTTP 200 |
| focused Assistant/Content SQLite async subset | 0 | 93 passed |
| Assistant/Content acceptance SQLite subset | 0 | 52 passed, 3 DAM-only skips |
| `tests/test_dam_postgres_migration.py` with explicit asyncpg/current Compose credentials | 0 | 3 passed, 0 skipped |
| `python -m alembic heads/current/upgrade head` with explicit asyncpg | 0 | `prov1_workspace_authorizations (head)`; upgrade no-op |
| direct import with `postgresql+psycopg2://` | 1 | expected `InvalidRequestError`; negative evidence, not tested |
| recursive live/static OpenAPI comparison | 0 | 226 paths / 305 schemas each; `diff_count=0` |
| `GET /health`, `/login`, `/mcp` | 0 | 200, 200, 401 |
| full backend `python -m pytest -q tests` from `apps/api/content` with sqlite async fixture | 0 | 522 passed, 8 skipped (DAM external-provider tests) |

Running the same backend suite from repository root produced five path-relative
static-test failures (517 passed, 8 skipped); this is a command-entrypoint
issue, not a product regression. The canonical wrapper is the domain-directory
invocation above, and no test was weakened or converted to a skip.

The migration test was first attempted with an incorrect password and failed
with `InvalidPasswordError`; it was rerun with the declared container password
and passed 3/3. No schema or business data was changed by the failed attempt.
Compose API, PostgreSQL, frontend, Nginx, content-worker and Oransim are
healthy/running; PI runtime is exited 137 and is not live evidence.

### Duplicate-capability classification

`evidence/duplicate-scan-20260830.txt` is the read-only scan output. The
existing Axios `contentApi` and native-fetch SSE helper are an intentional
transport split; `ScopedMcpClient`, `DamContractClient`, and adapter classes are
the pre-existing unique implementations. `Stub*`, mock/synthetic data and
fallback hits are tests, DAM compatibility, or explicit fail-closed/no-provider
paths, not success fallbacks. Legacy interaction keys occur only in ingest
compatibility/negative guards and tests; public metrics DTOs reject them. No
new ledger, DTO, state machine, pager, component, or successful fallback was
introduced. Existing legacy profile read-through and no-provider Stub bridges
remain owner debt, so 7.3 cannot be verified.

### Migration and historical facts

The chain is expand (`assistant1_pi_memory_expand`), explicit cleanup/backfill
CLI, then contract (`assistant2_pi_memory_contract`), plus metrics JSON cleanup.
Metrics cleanup removes only ambiguous interaction keys from
`PublishingJob.remote_refs`; approved/sent status facts are untouched. Current
Compose does not contain the authorized 12 `assistant_memories` + 1 legacy
`memory_entries`; cleanup preflight exited 3 before DELETE. No destructive
cleanup, token re-sign, or contract deletion was performed.

### Browser/provider gate

Anonymous `/login` is reachable, but no valid HttpOnly Cookie sessions for the
required roles were supplied; the known acceptance login returned 401. Thus
double-Workspace, cross-tenant, refresh/DB reread and authenticated
Chromium/Firefox/WebKit replay remain unproven. Oransim inspection reports
`LLM_MODE=mock`, empty `LLM_API_KEY`, and `LLM_STREAM=0`; direct probes are
non-writing tested evidence only, not real-provider verification.

### Four-state disposition

* **5.4** — implemented partial / tested partial / verified blocked: canonical
  cleanup projection and safe screenshot cleanup are incomplete.
* **7.3** — implemented partial / tested partial / verified blocked: owner review
  of intentional versus production duplicate hits and legacy bridges remains.
* **7.4** — implemented partial / tested pass for explicit async fixtures and
  migration / verified blocked: default sync-URL collection still fails and a
  fresh all-domain disposable provenance fixture is absent.
* **7.5** — implemented partial / tested pass for status, strict, diff-check,
  build and OpenAPI / verified blocked: authenticated matrix/playbook replay is
  missing on this revision.

No task was changed to `[x]`; no change is archive-ready. Historical “通过”
rows remain non-signing context.解除条件：授权目标库 provenance plus real
four-role HttpOnly Cookie sessions, followed by rerunning the affected
matrix/playbook chains and the commands above.

Lease details are recorded in `evidence/owner-lease-20260830.md`; shared
handover, matrix, playbook and static OpenAPI files were intentionally not
edited without an explicit unique owner lease.

### Provider issue 12 fresh owner receipt

The Provider owner reports a disposable database with 2 Workspaces, 5 users,
zero business `task_runs`, one approved+active encrypted global
`openai/gpt-5.6-terra` configuration bound to
`oransim_prediction/text_llm`, and two active non-revoked Workspace
authorizations. The existing resolver/adapter direct no-write probe passed for
both authorized Workspaces with exactly 8 `source=llm` Souls, zero parse
errors, factor `0.8`, and redacted hashes. No Persona snapshot was persisted.
The available `/golden-secrets/providers.env` is Codex/OpenAI-compatible, not a
DeepSeek credential. Oransim remains `LLM_MODE=mock` with
`api_key_set=false`; the network verification exited 1 with
`TLSV1_ALERT_INTERNAL_ERROR`. Provider focused tests remain 50 passed and its
OpenSpec status/strict/diff checks are zero. Provider tasks 1.3, 2.3,
3.2–3.4 and 4.1 therefore remain unchecked and `verified=blocked` pending a
non-mock runtime, a frozen credential/provider decision, persisted snapshot,
dual-Workspace Cookie/DB replay and three-browser evidence.

### Assistant issue 17 Golden Seed provenance follow-up

The Assistant owner restored `golden.dump` and five backup-volume dumps into a
disposable PostgreSQL database. `pg_restore` and provenance queries exited 0;
every dump has no `assistant_memories` table, `memory_entries=0` (legacy=0),
and `mcp_tokens=0` (unscoped=0). The dumps contain 2 Workspaces, 5 users and 0
business task runs. `git log -S'assistant_memories'` finds code commits only,
not 12+1 row-level data or an authorization receipt. The target Compose cleanup
CLI with expected 12/1 preflight still exits 3 on actual 0/0 and emits no
DELETE. No backup restore, fixture construction, target cleanup, token
re-sign, or contract deletion is authorized or performed in this run.
Assistant 11.8/12.1 remain `[ ]`: implemented partial / tested pass for
SQLite+asyncpg wrappers / verified blocked by missing historical provenance,
authorization and authenticated Cookie replay.

### Integration provenance follow-up

The Golden Seed Codex policy is now documented as eligible for a real
non-mock-provider path, but this does not change the running Oransim
environment: it remains `LLM_MODE=mock` with an empty API key. Current browser
evidence is limited to Chromium Settings Golden Cookie success and a successful
WebKit retry; Firefox remains blocked. The Settings locator/hydration issue was
fixed and the frontend image rebuilt, but this is not three-browser verification.

The shared PostgreSQL state has drifted from the previously observed Golden
Seed baseline of 2 Workspaces / 5 users / 0 task runs to 4 Workspaces / 6 users /
9 task runs. The source, foreign-key ancestry, creator and test provenance of
the additional rows are not established. No curation, blind deletion, merge,
cleanup or archive action is permitted. The database must be treated as
provenance-blocked until each added object is traced and an explicit owner
authorizes a disposable isolation or rollback plan. Assistant 11.8/12.1,
Provider real verification, Firefox/full-route frozen-matrix replay and all
tasks depending on this database remain `verified=blocked`.

### Provider issue 12 final recheck

At the same HEAD, Oransim was rebuilt from the existing private Golden Seed
volume with `LLM_MODE=api` and `LLM_STREAM=0`. `/api/llm/status` reported
`available=true`, `api_key_set=true`, model `gpt-5.6-terra`, with no key value
exposed. Existing resolver + `predict_creation` + persistence produced
completed `lightgbm_persona_accuracy` snapshots for both currently authorized
Workspaces: `persona_source=llm`, 8 provenance records per Workspace, all
`source=llm`, zero parse errors, and only provider/model/config,
latency/tokens and 64-character prompt/card hashes.

This is runtime/tested evidence only. During the run the shared database drifted
again to 8 Workspaces / 9 users / 19 task rows; Golden Seed verify-network
exited 1 on its seed-count guard, so the 2/5 Golden Seed baseline and cleanup
gate are not stable. A six-project Playwright Settings run exited 1: all
global-admin Cookie logins returned 401 (Firefox retries 429), and no browser
project was authorized. Focused Provider tests remained 50 passed; compileall,
status, strict and diff checks exited 0. Provider tasks 1.3, 2.3, 3.2–3.4 and
4.1 remain unchecked and `verified=blocked` pending authorized restoration of a
stable Golden Seed, successful verify-network, four-role Cookie/DB evidence and
all six browser projects on the same revision.

### Provider issue 12 final receipt correction (2026-08-31)

The provider owner confirms Oransim was rebuilt from the existing
`golden-secrets` volume with `LLM_MODE=api` and `LLM_STREAM=0`. Its status
reported `available=true`, `api_key_set=true`, model `gpt-5.6-terra`, with no
secret output. Reusing the existing resolver, adapter and
`persist_prediction_result` produced completed Persona snapshots for two
authorized Workspaces: each had `persona_source=llm`, 8 provenance records, all
`source=llm`, zero parse errors, safe provider/model/config and latency/token
counters, and only 64-character prompt/card hashes.

This is runtime/tested evidence only. The shared database drifted to 8
Workspaces / 9 users / 19 task rows; `verify-network` exited 1 on its seed-count
guard, and no destructive reset was performed. With no `PublishingChannel` rows
and `publishing_prediction_snapshots=0`, Creation-only snapshots do not satisfy
the required PublishingJob/platform/snapshot binding; Provider tasks 3.2 and
3.4 remain unchecked. Six-project Playwright Settings exited 1: global-admin
Cookie logins returned 401 and Firefox retries 429, so no browser was verified.
Focused Provider tests remained 50 passed; compileall/status/strict/diff and
Alembic heads/current exited 0. Tasks 1.3, 2.3, 3.2, 3.3, 3.4 and 4.1 remain
`[ ]`; four-state is `implemented / tested / verified blocked` pending stable
authorized Golden Seed restoration, verify-network success, publish binding,
four-role Cookie/DB replay and all browser projects on this revision.
