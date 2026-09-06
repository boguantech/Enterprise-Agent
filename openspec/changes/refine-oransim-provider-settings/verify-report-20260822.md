主审计需发送继续审计以唤醒

### 2026-08-31 final Provider run

Current code revision: `11b1634eb545aa36eca30a71076eabe5a002dfd5` (shared dirty
worktree). Oransim was rebuilt from the current configured source using the
existing `/golden-secrets/providers.env` volume, with `LLM_MODE=api` and
`LLM_STREAM=0`; `/api/llm/status` reported `available=true` and
`api_key_set=true`. No credential value was printed.

The existing global pool/binding/authorization read was successful before the
probe: one approved+active encrypted OpenAI-compatible Codex config
(`gpt-5.6-terra`), `oransim_prediction/text_llm` binding, and two active
non-revoked Workspace authorizations. The final database read after concurrent
activity was `8` Workspaces, `9` users, `19` task rows; this no longer matches
the Golden Seed 2/5/0 acceptance fixture. `golden_seed.py verify-network` exited
`1` at its seed-count guard (`workspaces=8, users=9`). No destructive reset was
performed.

Using the existing resolver/adapter and `persist_prediction_result()` (without
manual inserts), one valid Creation in each authorized Workspace yielded a
completed `lightgbm_persona_accuracy` snapshot with `persona_source=llm`, eight
provenance records, all `source=llm`, zero `parse_error_count`, provider/model/
config identity, latency/token counters, and 64-character prompt/card hashes.
The current snapshot table contains no `PublishingChannel` rows and zero
`publishing_prediction_snapshots` rows. Thus no legal PublishingJob × platform ×
prediction-snapshot binding can be shown; Creation-only snapshots remain tested
runtime evidence, not final closure evidence. This is why tasks `3.2` and `3.4`
are unchecked despite successful redacted Persona responses.

The six-project Playwright run with `--config=tests/playwright.config.ts`
exited `1`: all six global-admin Cookie login cases returned `401` (Firefox
retries `429`), and six unauthorized cases were skipped. No current
dual-Workspace Cookie/API/DB replay or three-engine browser verification exists.

Final command results: OpenSpec status exit `0`; strict validation exit `0`;
`git diff --check` exit `0`; focused prediction/provider tests `50 passed`, exit
`0`; `python -m compileall` exit `0`; container Alembic `heads` and `current`
both exit `0` at `prov1_workspace_authorizations (head)`. Provider closure is
therefore `implemented` for credential/binding/fail-closed code, `tested` for
contract tests and non-mock adapter/snapshot behavior, `verified` not claimed,
and `blocked` for the full gate. Tasks `1.3`, `2.3`, `3.2`, `3.3`, `3.4`, and
`4.1` remain `[ ]`.

### PublishingJob binding gate (2026-08-31)

The non-mock Codex probe used the existing resolver, adapter, and
`persist_prediction_result()` path; it did not hand-insert a snapshot. The
current database nevertheless contains no active `PublishingChannel` rows and
therefore no legal channel input for `PublishingService.create_job_for_creation()`.
The `publishing_prediction_snapshots` table currently has zero rows. The two
successful Creation-linked snapshots are consequently not admissible as final
evidence: the required immutable `PublishingJob × platform × prediction_snapshot`
binding cannot be demonstrated without a real channel/job flow. No job, channel,
binding, or cleanup row was manufactured to make the evidence green.

Tasks `3.2` and `3.4` are intentionally returned to `[ ]` despite their safe
provenance fields. The unique release condition is an authorized Golden Seed
replay that supplies real Workspace-owned PublishingChannels, creates a
PublishingJob through the existing publishing service, freezes the same
non-mock eight-Soul snapshot per platform, and re-reads the immutable binding;
then the disposable graph must be removed and the database restored to global
default. This is in addition to the existing Cookie/DB and browser blockers.

### Non-mock Codex recheck (2026-08-30, same code revision)

Using the existing private secret volume only in process memory, Oransim was
rebuilt from the configured source with `LLM_MODE=api`, `LLM_STREAM=0`, Codex
OpenAI-compatible provider, and no secret output. Health became `healthy`;
`GET /api/llm/status` returned `available=true`, `mode=api`,
`api_key_set=true`, model `gpt-5.6-terra`.

The existing `resolve_prediction_llm_config()` and `predict_creation()` paths
were then exercised for one valid `xiaohongshu` Creation in each currently
authorized Workspace, followed by the existing `persist_prediction_result()`.
Both persisted snapshots are `status=completed`, profile
`lightgbm_persona_accuracy`, `persona_source=llm`, with eight provenance records
each. Every record has `source=llm`, provider/model/config identity, latency and
token counters, `parse_error_count`, and 64-character prompt/card hashes; no
raw card, prompt, endpoint, token, or secret was stored or printed.

This probe is not promoted to full verification because concurrent shared-tree
activity changed the database during the run: the final read-only count is `8`
Workspaces, `9` users, and `19` task rows (the earlier 2/5/0 snapshot is stale).
`golden_seed.py verify-network` consequently exited `1` with the real seed-model
count guard (`workspaces=8, users=9`). No cleanup or destructive reseed was
performed.

The six-project Settings browser run used `--config=tests/playwright.config.ts`
against this revision and exited `1`: all six global-admin cases failed at
server Cookie login (`401`; Firefox retry `429`), with six unauthorized cases
skipped. Therefore three-engine desktop/narrow Cookie/DB acceptance remains
unverified. The earlier Right Codes TLS `TLSV1_ALERT_INTERNAL_ERROR` remains a
separate recorded external failure.

Tasks `1.3`, `2.3`, `3.2`, `3.3`, `3.4`, and `4.1` remain unchecked. The direct
non-mock persisted snapshots establish tested runtime behavior, but the gate is
blocked until a stable 2-Workspace/5-user Golden Seed snapshot is restored by
the authorized infra owner, verify-network succeeds, four-role HttpOnly Cookie
API/DB replay and cleanup are completed, and all six browser projects pass on
one immutable revision.

### Authoritative fresh preflight (2026-08-30, current Compose)

The latest read-only PostgreSQL snapshot supersedes earlier shared-worktree
counts: exactly `2` Workspaces, `5` users, and `0` business `task_runs`. One
global encrypted/redacted config is approved and active (`provider=openai`,
`model=gpt-5.6-terra`, `secret_version=enc:v1`); its id is recorded only as a
reference (`b623af95-10ee-432d-b020-3dbc357b75af`). The
`oransim_prediction`/`text_llm` scene binding points to this config, and both
Golden Workspaces have active, non-revoked `provider_kind=llm` authorizations
with `capability_scope=["text_llm"]`. No secret value was read or printed.

The private `/golden-secrets/providers.env` volume is present with
`GOLDEN_SEED_CODEX_API_KEY`, `GOLDEN_SEED_CODEX_BASE_URL`, and
`GOLDEN_SEED_CODEX_MODEL` entries (presence only). This is an OpenAI-compatible
Codex contract, not the required DeepSeek `https://api.deepseek.com/v1` /
`deepseek-v4-flash` contract for task 2.3.

Fresh Compose health is green, but Oransim still reports `LLM_MODE=mock`,
`api_key_set=false`, and `/api/llm/status` `available=false`; HTTP 200 health
responses are not Provider success. Existing `golden_seed.py verify-network`
was run against this stack and exited `1` with Right Codes TLS
`TLSV1_ALERT_INTERNAL_ERROR` (`RIGHT_CODES_SUBMIT_FAILED`).

The existing resolver/adapter direct no-write probe against one valid Creation
per authorized Workspace returned exactly eight `source=llm` Souls, zero parse
errors, bounded calibration `0.8`, and safe provider/model/config/source/hash
telemetry. It created no persisted snapshot and therefore cannot close the
Provider gate. Cookie/DB replay (inherit, override, DELETE restore, cross-tenant
denial, cleanup) and desktop/narrow Chromium, Firefox, and WebKit evidence are
also absent for this same snapshot.

Release commands (Provider/infra owner only; no destructive seed is implied):

1. Build/restart Oransim from the current worktree with non-mock, non-fallback
   runtime and inject the existing approved credential through the global
   secret path.
2. Resolve the DeepSeek contract gap by provisioning/approving the requested
   `https://api.deepseek.com/v1` + `deepseek-v4-flash` credential, or record an
   explicit product decision changing task 2.3's contract.
3. Re-run `golden_seed.py verify-network` after fixing Right Codes TLS, then
   execute the persisted eight-Soul TaskService probe and dual-Workspace
   four-role Cookie/DB plus three-engine browser acceptance on one revision.

Until all three conditions produce redacted, same-revision evidence, tasks
`1.3`, `2.3`, `3.2`, `3.3`, `3.4`, and `4.1` remain unchecked.

2026-08-29 send attempt to `019ff6c2-5a9c-7b72-ab3b-887d385058fb` was rejected
because the session is archived (`codex unarchive ...` required); no unarchive
or cross-thread state mutation was performed.

## 2026-08-30 current run snapshot

首行门禁：主审计需发送继续审计以唤醒。主审计线程
`019ff6c2-5a9c-7b72-ab3b-887d385058fb` 当前为 archived；本次不执行 unarchive、发送、归档、提交或主审计 task 勾选。

### Freshness and scope

- Current revision: `11b1634eb545aa36eca30a71076eabe5a002dfd5`.
- Worktree is shared and dirty across unrelated domains. This run changed no Oransim source, OpenAPI, handover, browser playbook, acceptance matrix, Metrics, or LightGBM algorithm.
- Change-local additions only: `runbook-20260830.md` and this report section. Tasks `1.3`, `2.3`, `3.2`, `3.3`, `3.4`, `4.1` remain `[ ]`.
- No historical `2026-08-09`, `2026-08-24`, or prior acceptance output is used as current verification.

### Current Compose and database evidence

`golden_seed.py curate --apply` (the existing provisioning path) completed with exit `0` and returned `workspaces=2`, `users=5`, business `task_runs=0`, system task runs `0` at the completion boundary. It reused the sole global `llm_configs` pool, `channel_secrets`, scene resolver and provider authorizations. A subsequent safe DB read showed:

- one `approved=true`, `active=true`, encrypted/redacted LLM record (`openai`, `gpt-5.6-terra`), one `oransim_prediction/text_llm` binding, and two active non-revoked `text_llm` authorizations;
- both Workspace resolutions returned `source=global_scene_default` and the same config id; no key, endpoint, token, prompt or card was printed;
- business `task_runs=0`; the script's operational system rows are not business prediction evidence.

`golden_seed.py verify-network` exited `0` (`codex=passed`, image provider `passed`). This is provider connectivity/configuration evidence only, not an Oransim eight-Soul success.

### Real Provider probe

The current Content resolver and adapter were exercised against a valid structured Golden Creation in each authorized Workspace. The first probe against a malformed historical Creation failed locally with `ValueError` (`structured_content` was a string); no row was written. The corrected probe reached Oransim and exited `1`/failed closed with:

```json
{"failure_source":"persona_source_unsupported","persona_source":"mixed","sources":["llm","mock-fallback"]}
```

The response contained `mock-fallback` Soul records, so it is explicitly excluded from KPI/success evidence. Current Oransim health is HTTP `200` but reports `LLM_MODE=mock`, `api_key_set=false`; HTTP health is not verification. No successful snapshot was persisted by the probe.

### Cookie/DB and browser replay

- Chromium Golden Cookie/RBAC replay: first three role cases passed; clone-user login timed out at 30s and super-admin case did not run. The run is therefore not a complete five-account current replay.
- Settings acceptance on Chromium failed at the current test's `<option>` visibility assertion; Firefox and WebKit binaries were present and both executed, then failed at the current `切换工作空间` selector timeout. These are current DOM/route replay failures, not evidence of Provider success.
- Firefox/WebKit browser binaries are installed under the Playwright cache. `frontend/tests/playwright.config.ts` already declares `chromium`, `firefox`, `webkit` and narrow projects; no config change was necessary.
- Nginx briefly retained a stale API upstream after an API restart; restarting the existing nginx service restored `/api/v1/auth/setup-status` to HTTP `200`. This environment instability remains part of the browser blocker.

### Requirement -> code -> test -> current evidence

| Requirement/scenario | Existing code | Current test/evidence | State |
|---|---|---|---|
| Global credential pool; safe Workspace reference; secret/technical-field rejection | `setting_service.py` resolver/update path; `schemas/setting.py`; `api/setting.py` | Focused governance/persona suite: `50 passed`; DB projection has encrypted/redacted credential only | implemented / tested |
| Workspace override -> scene default -> approved active policy; disabled/unapproved/deleted fail closed | `get_llm_config_for_scene()` and `resolve_prediction_llm_config()` | Focused fail-closed tests pass; both Golden Workspace resolutions are global-scene sourced | implemented / tested |
| Real non-streaming eight-Soul, all `source=llm`, zero parse errors, bounded calibration | existing `prediction_service.py` validation and redacted snapshot path | Current probe reached Oransim but returned `mock-fallback`; `persona_source_unsupported`; no success KPI | implemented / tested / blocked |
| Provider/config/model/source/failure/hash safe telemetry | existing provenance/snapshot redaction allowlist | Unit redaction/telemetry assertions pass; current failed probe exposed only safe provider/model/config/source/latency | tested / blocked |
| Dual Workspace Cookie/DB inherit/override/DELETE restore and cross-tenant denial | existing settings API, explicit scope and authorization guard | Four-account subset partially passed; clone-user timeout; Settings three-browser replay incomplete | implemented / tested / blocked |
| PROVIDER-REAL-12 evidence gate | change spec scenario and task 4.1 | Missing same-revision real non-mock response plus complete Cookie/DB/browser closure | blocked |

### Commands and exit codes

| Command | Exit |
|---|---:|
| `docker compose ... golden_seed.py curate --apply` | 0 |
| `docker compose ... golden_seed.py verify-network` | 0 |
| `python -m pytest -q tests/test_prediction_settings_governance.py tests/test_prediction_lightgbm_persona_routes.py` | 0 (`50 passed`) |
| Settings Chromium acceptance | 1 |
| Settings Firefox acceptance | 1 |
| Settings WebKit acceptance | 1 |
| Golden Chromium Cookie/RBAC acceptance | 1 (3 passed, clone-user timeout; super-admin not run) |
| `openspec status --change refine-oransim-provider-settings --json` | 0 |
| `openspec validate refine-oransim-provider-settings --strict` | 0 |
| `git diff --check` | 0 |

### Blockers and release conditions

Provider owner remains blocked until a fresh Oransim image/container, using the current worktree and the existing decrypted-per-request projection, produces a real non-streaming response with exactly eight Souls, every `source=llm`, zero parse errors, calibration in `[0.8,1.2]`, and a redacted success snapshot. The same revision must then pass two real HttpOnly Cookie sessions with API/DB replay (inherit, override, DELETE restore, cross-Workspace denial, cleanup) and complete desktop/narrow Chromium, Firefox and WebKit Settings replay. No mock, synthetic, fallback, HTTP `200`, or historical artifact can release these tasks.

### Duplicate capability scan

No second credential store, Provider client, selector, settings table, fallback, mock-success path, or Oransim source change was added. Existing `llm_configs`, `model_scene_configs`, `system_settings`, `channel_secrets`, resolver, authorization guard, adapter and snapshot redaction remain the only Provider paths.

Four-state result for this revision: credential/binding/resolution/fail-closed code `implemented`; focused contract/error-boundary suite `tested`; Provider closure `verified` **not claimed**; real runtime/browser closure `blocked`.

# refine-oransim-provider-settings verification report

日期：2026-08-29  
口径：2026-08-22 主审计四态 `implemented` / `tested` / `verified` / `blocked`。本报告只记录当前工作树快照，不使用历史通过结果提升状态。

## 主审计回执

已两次尝试向主审计线程 `019ff6c2-5a9c-7b72-ab3b-887d385058fb` 发送本报告同一回执；平台均拒绝 MCP 发送（需要 approval，当前策略为 `never`）。因此主审计需发送继续审计以唤醒；本文件保存完整回执内容、四态、命令结果、修改文件、未完成任务和解除条件。

## 结论

- Provider credential/binding/resolution/fail-closed 代码为 `implemented`。
- 本地契约、解析、Persona 错误边界和 Provider capability tests 为 `tested`。
- 真实 Provider closure 为 `blocked`：当前 Compose 的 Oransim 使用 `LLM_MODE=mock`，没有 fresh non-mock 8-Soul `source=llm` 响应、双 Workspace Cookie/DB replay 或三浏览器证据。
- 因此不把任何 mock、synthetic、fallback、HTTP 200、历史 `output/playwright` 文件标为 `verified`。

## Diff 摘要

本 change 的当前修改集中于：

- `apps/api/content/app/application/setting_service.py`：复用 `llm_configs`、`model_scene_configs`、`system_settings`、`channel_secrets`、`provider_access_service`；Workspace Provider 引用读取/写入均带显式 Workspace authorization；场景解析保持 `get_llm_config_for_scene()` 单一路径，失效引用 fail closed。
- `apps/api/content/tests/test_prediction_settings_governance.py`：补充 secret/technical-field rejection、global/Workspace 双 Workspace 投影、显式授权传递、空引用 fail-closed、OpenAPI extra-forbid 断言。
- `openspec/changes/refine-oransim-provider-settings/specs/oransim-provider-settings/spec.md`：增加 PROVIDER-REAL-12 evidence-gated requirement/scenarios。
- `openspec/changes/refine-oransim-provider-settings/tasks.md`：按当前证据回退未具备真实闭环的任务为 `[ ]`，保留 owner 与解除条件。
- `openspec/changes/refine-oransim-provider-settings/verify-report-20260822.md`：本报告。

未提交、未合并、未归档；未修改 Oransim 源码、主审计 handover、静态 OpenAPI、browser playbook 或全局 acceptance matrix。

## Requirement → code → test → evidence

| Requirement/scenario | Code | Tests | Current evidence/state |
|---|---|---|---|
| Global credential pool; Workspace stores only safe reference; secret/technical fields rejected | `setting_service.py:1695`, `:1764`; `schemas/setting.py`; `api/setting.py` | `test_prediction_settings_governance.py:47`, `:69`, `:424` | DTO and service rejection pass; no secret appears in response. `implemented/tested`; `verified` not claimed without real replay. |
| Workspace override → global scene default → active global policy; disabled/unapproved/deleted/invalid fail closed | `setting_service.py:810`, `:906`, `:942` | `test_prediction_settings_governance.py:95`, `:350`; Persona route provider-policy tests `test_prediction_lightgbm_persona_routes.py:115` | Local deterministic resolver and fail-closed tests pass. `implemented/tested`; real binding replay unavailable. |
| Explicit Workspace scope and authorization | `setting_service.py:906`, `:1695`, `:1764`; `api/setting.py:117`, `:138`, `:161` | `test_prediction_settings_governance.py:170`, `:247`; `test_provider_capability_governance.py` | Two in-memory Workspace projections and authorization propagation pass. Current DB has authorizations for two Workspaces, but no Cookie/DB replay. `implemented/tested/blocked`. |
| Persona only real, non-streaming, eight-Soul `source=llm`; mock/synthetic/fallback/timeout/parse/provider errors excluded | Existing Persona runtime plus fail-closed guards | `test_prediction_lightgbm_persona_routes.py:136`, `:162`, `:183`, `:318` | Unit/error-boundary tests pass. Compose is mock; no real 8-Soul response. `implemented/tested/blocked`. |
| Redacted provenance and safe telemetry | Existing prediction snapshot/provenance path | `test_prediction_lightgbm_persona_routes.py:204`, `:250`, `:278`, `:318` | Local redaction/telemetry assertions pass. No real-provider snapshot. `tested/blocked`. |
| PROVIDER-REAL-12 current evidence gate | `spec.md` PROVIDER-REAL-12; `tasks.md:4.1` | strict validation plus focused tests | Approved active credential and `oransim_prediction/text_llm` binding exist in current DB snapshot, but real response, dual Cookie/DB replay, and browser evidence are absent. `blocked`. |

## Current environment evidence

- `docker compose -p content_feat_submit_adapters ps` showed healthy API, PostgreSQL, Oransim, frontend, worker, nginx and pi-runtime containers.
- Current known Oransim configuration is `LLM_MODE=mock`, `LLM_STREAM=0`, `SOUL_MAX_TOKENS=4096`; the mock mode alone blocks real Provider closure.
- Current DB snapshot has one approved/active `llm_configs` record (`openai`, model `gpt-5.6-terra`, encrypted credential, OpenAI-compatible endpoint) and an `oransim_prediction`/`text_llm` scene binding. This proves configured references only, not a real Provider response.
- Current `provider_workspace_authorizations` has two authorized Workspace records (`f66806cf-6f5f-4971-88a8-1a21f9455bb6`, `95fb7a3c-72e6-40b0-bdea-0a20d91e9e3d`). No fresh Cookie/DB replay was available.
- `curl.exe -sS -i http://127.0.0.1:18001/health` returned HTTP 200 and `{"status":"ok","version":"1.6.4","database":"connected"}`. Service health is not Provider evidence.
- Initial combined Docker inspection command hit a local named-pipe/quoting error; subsequent image labels and `docker compose exec -T oransim env` commands succeeded and provided the environment evidence below.

## Evidence freshness audit

- Current repository revision is `11b1634eb545aa36eca30a71076eabe5a002dfd5` (`chore: checkpoint content integration code`, committed 2026-07-29); the worktree has extensive uncommitted changes and no clean run revision.
- Existing `output/playwright/ai-provider-surface-acceptance-evidence.json` is dated 2026-08-26, has no commit/worktree revision, and covers asset/assistant/scene surfaces using the configured OpenAI-compatible provider. It does not contain an Oransim Persona eight-Soul result, so it is historical/unrelated evidence.
- Existing `output/playwright/settings-oransim-runtime.json` and its desktop/narrow screenshots are dated 2026-08-03 and contain runtime UI health/capability checks only. They have no real non-streaming eight-Soul or snapshot provenance evidence.
- Existing `output/playwright/topic-studio-provider-evidence.json` is dated 2026-08-25 and covers a Topic Studio stream, not the governed `oransim_prediction` Persona contract.
- Existing `artifacts/browser-replay/20260824-*` material is dated 2026-08-24 and has no current worktree revision binding. It cannot satisfy the requested current Chromium/Firefox/WebKit dual-Workspace replay.
- No current evidence file proves exactly eight `source=llm` Souls, zero parse errors, redacted snapshot hashes, two HttpOnly Cookie sessions with DB re-read, or the required three-browser matrix. These remain `blocked`.

## Fresh Compose / Oransim probe

- `docker compose -p content_feat_submit_adapters images` succeeded and reports Oransim image `content_feat_submit_adapters-oransim:latest`, image id `5eda716df467`, created 2026-08-23. `docker inspect` labels point to the current worktree compose file, but the image predates this current dirty worktree and was not freshly rebuilt for this run.
- `docker compose -p content_feat_submit_adapters exec -T oransim env` returned `LLM_MODE=mock`, `LLM_STREAM=0`, `SOUL_MAX_TOKENS=4096`, `LLM_PROVIDER=openai`, `LLM_MODEL=gpt-5.4`, and `LLM_API_KEY=` (unset). This fails the non-mock/non-fallback/non-synthetic precondition.
- `GET http://127.0.0.1:18003/api/llm/status` returned HTTP 200 with `available=false`, `mode=mock`, and `api_key_set=false`.
- A non-success `POST /api/predict` probe with `n_souls=8` returned HTTP 200, but the response reported `agent_count=8`, `llm_backed=0`, every Soul `source=mock`, and `world.source=fallback-mock`. It is explicit blocked evidence, not a successful Persona fact; no raw cards/prompts were persisted by this Content acceptance work.
- `GET /openapi.json` returned HTTP 200 for Oransim, but API availability and HTTP 200 do not establish a real Provider contract.

## Commands and exit codes

| Command | Exit code | Result |
|---|---:|---|
| `openspec status --change refine-oransim-provider-settings --json` | 0 | All proposal/design/spec/tasks artifacts present. |
| `openspec validate refine-oransim-provider-settings --strict` | 0 | Change valid. |
| `git diff --check` | 0 | No whitespace errors; shared-tree line-ending warnings only. |
| `apps/api/content: python -m pytest -q tests/test_prediction_settings_governance.py tests/test_prediction_lightgbm_persona_routes.py` | 0 | 44 passed. |
| `apps/api/content: python -m pytest -q tests/test_provider_capability_governance.py` | 0 | 5 passed; governance/unit probe only. |
| `apps/api/content: python -m compileall -q app tests/test_prediction_settings_governance.py tests/test_prediction_lightgbm_persona_routes.py` | 0 | Compile succeeded. |
| `curl.exe -sS -i http://127.0.0.1:18001/health` | 0 | API health 200; not real Provider evidence. |
| `docker compose -p content_feat_submit_adapters ps` | 0 | All expected services reported healthy. |
| `docker compose -p content_feat_submit_adapters images` | 0 | Oransim image exists but was created 2026-08-23, not a fresh current-worktree build. |
| `docker inspect content_feat_submit_adapters-oransim-1 --format labels` | 0 | Compose labels identify the current worktree compose file; no source mount and no current-build revision label. |
| `docker compose -p content_feat_submit_adapters exec -T oransim env` | 0 | Proved `LLM_MODE=mock` and empty API key. |
| `curl.exe -sS -i http://127.0.0.1:18003/api/llm/status` | 0 | HTTP 200 but `available=false`, `mode=mock`, `api_key_set=false`. |
| `POST http://127.0.0.1:18003/api/predict` (`n_souls=8`) | 0 | HTTP 200, but `agent_count=8`, `llm_backed=0`, Souls `source=mock`, world `fallback-mock`; blocked. |
| `curl.exe -sS -i http://127.0.0.1:18003/openapi.json` | 0 | Oransim API schema available; not Provider evidence. |

## Task state and blockers

Current `tasks.md` state:

- `[x]` 1.1, 1.2, 2.1, 2.2, 3.1: current artifacts/code/focused tests support implementation and testing.
- `[ ]` 1.3: browser acceptance rows/runbook and real probe evidence absent.
- `[ ]` 2.3: no fresh verified `https://api.deepseek.com/v1` + `deepseek-v4-flash` record/probe; current configured record is OpenAI-compatible and is not evidence of that contract.
- `[ ]` 3.2: no real eight-Soul `source=llm` response.
- `[ ]` 3.3: no dual-Workspace real Cookie API/DB replay or three-browser replay.
- `[ ]` 3.4: local redaction/telemetry tests pass, but no current real-provider snapshot proves closure.
- `[ ]` 4.1 PROVIDER-REAL-12: retained unchecked by design.

Release conditions: run fresh Compose with non-mock Oransim, use the existing approved active global credential and `oransim_prediction/text_llm` binding, prove two separately authorized Workspace Cookie sessions and DB re-read, capture eight complete non-streaming `source=llm` Souls with zero parse errors, run required three-browser acceptance, and attach redacted evidence from the same code snapshot. Any disabled/unapproved/deleted/unauthorized reference must continue to fail closed.

### Blocker register

- Fresh current-worktree Compose/non-mock image: owner `Content infra / Provider owner`; blocker is the 2026-08-23 image plus `LLM_MODE=mock` and empty key (inspection/exec exit codes 0); release by rebuilding from this worktree with non-mock, non-fallback, non-synthetic configuration.
- Approved active real credential and scene binding usable by Oransim: owner `platform global admin`; configured DB references are readable, but Oransim has no runtime key (LLM status exit 0 reports `available=false`); release by provisioning/approving the existing global credential and proving the scene binding in the same run without exposing secrets.
- Real eight-Soul response and redacted snapshot: owner `Provider runtime / Content QA`; probe exit 0 returned eight `source=mock`, `llm_backed=0`, and `fallback-mock`; release by obtaining exactly eight complete non-streaming `source=llm` Souls, zero parse errors, and redacted provenance hashes.
- Two Workspace HttpOnly Cookie/API/DB replay and cleanup: owner `Content QA`; no current run or exit code (N/A, not executed); release by using two real Cookie sessions, re-reading both API/DB projections, asserting cross-Workspace denial, and deleting temporary rows.
- Chromium/Firefox/WebKit desktop and narrow replay: owner `browser QA`; no current run or exit code (N/A, not executed); release by running all three engines at both required viewport classes against this same snapshot and attaching fresh evidence.

## Duplicate capability scan

No new credential store, Provider client, selector, settings table, fallback, synthetic success path, or Oransim source change was introduced. Resolution continues through the existing Settings service, `get_llm_config_for_scene()`, `channel_secrets`, and `provider_access_service`.

## Current preflight snapshot (2026-08-29)

Run revision: `11b1634eb545aa36eca30a71076eabe5a002dfd5`. The shared worktree is
dirty; no historical acceptance output is promoted to current verification.
The Provider lease changes are uncommitted and this report is change-local.

Safe PostgreSQL reads from the current Compose database (no secret values
printed) show one global `llm_configs` row with `provider=openai`,
`model_name=gpt-5.6-terra`, `is_active=true`, `is_approved=true`,
`secret_redacted=true`, `secret_version=enc:v1`, and a non-empty encrypted
credential field. `model_scene_configs` contains the
`oransim_prediction`/`text_llm` binding to that config. The two Golden
Workspaces each have an active, non-revoked `text_llm` authorization to the
same config. These rows prove reference/binding state only; plaintext secrets
were not read or persisted.

The running Oransim container remains a historical image (`created 2026-08-23`)
and reports `LLM_MODE=mock`, `LLM_STREAM=0`, `SOUL_MAX_TOKENS=4096`,
`available=false`, and `api_key_set=false`. This is an explicit fail-closed
blocker: no real non-streaming eight-Soul `source=llm` response, zero-parse-error
success snapshot, dual Workspace Provider replay, or Provider browser closure
can be claimed. The existing `/api/llm/status` HTTP 200 is health/configuration
evidence only, not a successful Provider result.

Current focused command results:

- `openspec status --change refine-oransim-provider-settings --json`: exit 0.
- `openspec validate refine-oransim-provider-settings --strict`: exit 0.
- `git diff --check`: exit 0.
- With `DATABASE_URL=postgresql+asyncpg://...` pointing at the Compose-mapped
  PostgreSQL port, `python -m pytest -q tests/test_prediction_settings_governance.py tests/test_prediction_lightgbm_persona_routes.py`:
  `50 passed`, exit 0.

Requirement/scenario → code → test → current evidence:

| Area | Code/tests | Current state |
|---|---|---|
| Global credential pool, secret rejection, safe DTO | `setting_service.py`, `schemas/setting.py`, `api/setting.py`; focused governance tests | implemented / tested; DB encrypted metadata confirmed; no plaintext disclosure |
| Deterministic scene resolution and disabled/unapproved/deleted fail-closed | existing Settings resolver and `get_llm_config_for_scene()`; governance/persona tests | implemented / tested; live real-provider replay unavailable |
| Explicit global-admin + Workspace authorization | existing provider access and Settings scope guards; governance tests | implemented / tested; two active DB authorizations confirmed; Cookie/DB Provider replay absent |
| Real non-streaming eight-Soul Persona and redacted success telemetry | existing prediction route/snapshot path; persona tests | implemented / tested locally; verified blocked because Oransim is mock and keyless |
| PROVIDER-REAL-12 evidence gate | change spec and task 4.1 | blocked: fresh non-mock image, approved runtime credential injection, real response, dual Cookie/DB replay, and Provider browser evidence are missing |

Blocker owner: Provider runtime/Content infra. Release conditions: rebuild
Oransim from the current worktree with non-mock/non-fallback configuration,
inject the existing approved credential through the global secret path, prove
the scene binding and two Workspace authorizations without secret leakage,
capture exactly eight complete non-streaming `source=llm` Souls with zero parse
errors and redacted hashes, then run dual Workspace Cookie/DB and three-browser
acceptance on the same revision. Tasks 1.3, 2.3, 3.2, 3.3, 3.4, and 4.1 stay
`[ ]`.

Four-state receipt: credential/binding/fail-closed code = implemented; focused
tests = tested; Provider closure = verified blocked. No duplicate client/store,
fallback, mock success, synthetic evidence, or Oransim source change was added.

## 2026-08-30 one-shot audit refresh

主审计需发送继续审计以唤醒。平台对线程 `019ff6c2-5a9c-7b72-ab3b-887d385058fb`
的发送仍返回 archived；未执行 unarchive 或真实外发。

- Revision remains `11b1634eb545aa36eca30a71076eabe5a002dfd5`; this is a shared dirty worktree.
- Non-destructive DB preflight now sees `6` Workspaces, `7` users, and `3` business `task_runs`, reflecting concurrent shared-worktree activity. No cleanup/seed/destructive action was run in this refresh. Only the two authorized Golden Workspaces resolve to the sole approved+active encrypted global config (`openai` / `gpt-5.6-terra`) through `oransim_prediction/text_llm`; other Workspaces fail closed.
- Oransim remains healthy but configured `LLM_MODE=mock`, `LLM_API_KEY` empty, `LLM_STREAM=0`, `SOUL_MAX_TOKENS=4096`; `/api/llm/status` reports `available=false`. This global mode is not treated as success evidence.
- Existing Content resolver and adapter were exercised without persistence against one valid structured Creation in each authorized Workspace. Both probes passed with exactly `8` Souls, all `source=llm`, `parse_error_total=0`, bounded calibration factor `0.8` in `[0.8,1.2]`, and safe provider/model/config/source fields. All card/prompt fields were represented only by 64-character hashes; no endpoint, token, secret, raw card or prompt was output or saved. This proves a current direct runtime response, but not the required persisted snapshot/TaskService closure.
- A malformed Creation was not retried as evidence; prior malformed-input `ValueError` remains an input-data blocker only.
- Required Cookie/DB replay is not complete on this current DB snapshot. Prior Chromium replay was partial; Settings Chromium/Firefox/WebKit replay failed at current DOM/Workspace selectors or login/API availability. Browser binaries and six projects remain installed/configured, but no three-browser verified artifact exists for this snapshot.

Current states remain: credential/binding/resolution/fail-closed code `implemented`; focused contract/error tests `tested`; direct real two-Workspace probe `tested` (not closure `verified`); tasks `1.3/2.3/3.2/3.3/3.4/4.1` remain unchecked and Provider closure `blocked`.

Current release condition is unchanged: obtain a same-revision persisted non-mock eight-Soul snapshot plus dual Workspace four-role HttpOnly Cookie/API/DB replay (inherit, override, DELETE restore, cross-tenant denial, cleanup) and desktop/narrow Chromium, Firefox and WebKit acceptance. DeepSeek-specific `https://api.deepseek.com/v1` + `deepseek-v4-flash` evidence is also still absent for task `2.3`.

### Audit command refresh (2026-08-30)

- `PYTHONPATH=. DATABASE_URL=postgresql+asyncpg://... python -m pytest -q tests/test_prediction_settings_governance.py tests/test_prediction_lightgbm_persona_routes.py`: exit `0`, `50 passed`.
- `openspec status --change refine-oransim-provider-settings --json`: exit `0`; `openspec validate refine-oransim-provider-settings --strict`: exit `0`; `git diff --check`: exit `0`.
- The first container pytest attempt exited `1` because the production API image does not include the pytest executable; the host command above is the authoritative focused test run.
- Current full authorization read uses `provider_kind=llm` (not `text_llm`) with `capability_scope=["text_llm"]`: exactly two active, non-revoked Golden Workspace LLM authorizations point to config `66792f7d-9a26-4027-bf01-e2a8a39acc09`.
- Current direct probe summary (no DB writes): both authorized Workspaces passed with `soul_count=8`, `all_source_llm=true`, `parse_error_total=0`, calibration factor `0.8`, complete card/prompt hashes, and safe provider/model/config/source provenance. This is runtime evidence only; it does not satisfy persisted snapshot, Cookie/DB replay, or browser closure.

### Main-audit Provider recheck (2026-08-30)

- Private seed volume `/golden-secrets/providers.env` is present. `GOLDEN_SEED_CODEX_API_KEY`, `GOLDEN_SEED_CODEX_BASE_URL`, `GOLDEN_SEED_CODEX_MODEL`, and account-password entries are present; values were never printed. The configured contract is Codex/OpenAI-compatible (`openai` / `gpt-5.6-terra`), not the task `2.3` DeepSeek contract.
- `docker compose ... golden_seed.py verify-network` exited `1`. The existing Right Codes image adapter failed with TLS `[SSL: TLSV1_ALERT_INTERNAL_ERROR]`; this failure is recorded as real connectivity evidence and is not converted to success.
- Oransim HTTP health/status: `/api/health` and `/api/llm/status` returned HTTP `200`, but status is `available=false`, `mode=mock`, `api_key_set=false`; this remains blocked configuration evidence.
- Existing Content `resolve_prediction_llm_config()` plus `predict_creation()` direct no-write probe, with valid structured Golden Creations, passed for both authorized Workspaces: exactly 8 Souls, all `source=llm`, zero parse errors, bounded factor `0.8`, complete 64-char card/prompt hashes, and only safe provider/model/config/source telemetry. No persisted snapshot was created by the probe.
- Focused tests: `50 passed`, exit `0`; OpenSpec status/strict validation and `git diff --check` exit `0`.
- Final focused command (from `apps/api/content`): `PYTHONPATH=. python -m pytest -q tests/test_prediction_settings_governance.py tests/test_prediction_lightgbm_persona_routes.py` -> `50 passed`, exit `0`.

Four-state interpretation for the main audit: provider credential/binding/resolution/fail-closed implementation = `implemented`; focused governance/persona tests and direct probe = `tested`; full Provider-REAL-12 closure = `verified` not claimed; current closure = `blocked` because Oransim is mock/keyless, `2.3` DeepSeek evidence is absent, `verify-network` has a real TLS blocker, and dual Cookie/DB plus three-browser evidence is incomplete.解除条件：由 Provider/infra owner 在不改 Oransim 源码的前提下，以现有 global credential path 注入有效非 mock runtime，修复 Right Codes TLS，完成 DeepSeek 或明确获批口径，然后在同一 revision 取得持久化 8-Soul snapshot、双 Workspace 四角色 Cookie/DB replay 和三浏览器桌面/窄屏回放。

主审计需发送继续审计以唤醒
