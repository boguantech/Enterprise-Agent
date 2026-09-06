## Context

`ISSUE-01/02/05/06/07/08/28` are confirmed by the 2026-07-18 replay rather than inferred from static scans. The current worktree is dirty and already contains user changes, so this change must reuse existing `contentApi`, settings helpers, SWR state and safe DTO conventions. It must not introduce a second settings request layer or make the frontend infer readiness from HTTP status alone.

## Goals / Non-Goals

**Goals:**

- Make private-field projection and failure semantics consistent across settings, capabilities, channels, logs and upgrade panels.
- Preserve the avatar-only settings route and the current `/api/v1/*` contract.
- Establish a reversible, exact-ID disposable fixture and browser evidence loop.

**Non-Goals:**

- No credential storage redesign, auth redesign, DAM implementation, or host upgrade executor.
- No deletion of historical logs or legacy records outside the explicitly scoped fixture.
- No acceptance based solely on localStorage tokens or static text matches.

## Decisions

### 1. Server projection is the security boundary

DTOs and response helpers remove unsafe fields before the browser receives them. The UI must not receive a secret and then hide it with CSS. Existing public response types are extended only with safe status/reason fields.

The field inventory for this change is deliberately narrow:

| Surface | Keep in ordinary response | Remove/redact |
|---|---|---|
| LLM settings | `id`, `label`, `provider`, `has_key`, safe `base_url`, `model_name`, `is_active` | `api_key`, key suffix/preview, URL query/fragment/userinfo tokens |
| Feishu config | `id`, `workspace_id`, `app_id`, credential presence booleans, `is_active`, timestamps | `app_secret`, bot verification token and masked variants |
| Publish channel | `id`, display name, role/type, endpoint/auth/routing presence, safe health, `is_active`, timestamps | endpoint URL, auth/routing values, approval/person/department IDs, raw health/debug detail |
| Settings logs/version | safe log message, level/time, current/latest version, retryable business state | cookie/secret/user/workspace identifiers, host commands, executor paths, raw upstream diagnostics |

### 2. Business result outranks transport result

Each probe maps transport status, body `ok`, and configuration presence to one stable business state. A 2xx response with `ok=false` is failure; a 404 may be an explicit not-configured state; network errors remain retryable failure. No path changes `ready=true` without the service-level success predicate.

### 3. Reuse existing fixture paths

The fixture is created through the existing settings API/service or a test factory when the public API cannot express a safe prerequisite. It is named `acceptance-<run-id>-...`, stored by exact ID, read back after every mutation, and deleted in a finally/cleanup step. Secrets are generated only in process memory and redacted from evidence.

### 4. Browser evidence follows the fixed playbook

Evidence records use `检查项 / 角色 / 结果 / 备注`, real cookie login, request/response summaries without secrets, desktop and 390x800 screenshots, and exact cleanup results. Only `SET-*` and `SHELL-01` are rerun before the final full regression.

## Risks / Trade-offs

- Over-redaction can remove useful business status; keep stable reason codes/messages while excluding raw credentials and debug context.
- Some old UI tests may assert legacy copy; update them to the agreed business states rather than weakening runtime behavior.
- A disposable fixture can still leak if cleanup is skipped; make cleanup evidence a required task and fail the run when exact deletion is not proven.

## Migration Plan

1. Update contract notes and browser playbook wording.
2. Add/adjust safe DTO projection and business-state mapping.
3. Update the existing settings page and static/type tests.
4. Run targeted API/static checks, then replay only `SET-*`/`SHELL-01` with a disposable fixture.
5. Run the final full Content regression and retain the old issue matrix as historical evidence.

## Traceability

`ISSUE-01→SET-01`, `ISSUE-02→SHELL-01`, `ISSUE-04→SET-02`, `ISSUE-05→SET-03`, `ISSUE-06→SET-06`, `ISSUE-07→SET-07`, `ISSUE-08→SET-01/SET-10`, `ISSUE-28→全量文档基线`.

## Field and consumer inventory

The existing response and request surfaces are retained. The change only tightens their projection and consumers:

| Existing surface | Source / consumer | Keep | Remove or constrain |
|---|---|---|---|
| LLM settings | `app/schemas/setting.py`, `setting_service._to_response`, `frontend/src/lib/api/settings.ts`, settings page credentials tab | id, label, provider, has_key, safe base_url, model_name, is_active | api_key, key suffix/preview, URL query/fragment/userinfo |
| Feishu config | `app/schemas/publish.py`, `app/api/publish.py`, `publishApi.getFeishuConfig`, publishing tab | app_id, credential presence, is_active, timestamps | app_secret, bot verification token and masked variants |
| Channel list/check | `_channel_response`, `public_channel_*`, `publishApi.listChannels/checkChannel`, channel cards | name, role/type, configuration presence, safe health, is_active | endpoint/auth/routing values, raw health detail, approval/person/department IDs |
| Logs/version | `app/api/setting.py`, `safe_projection.py`, `settingsApi.getLogs/getVersion`, service/update tabs | safe message, level/time, current/latest version, retryable state | cookie/secret/IDs, host commands, executor/debug refs, fake upgrade actions |
| Narrow navigation | settings page `tabs` and existing avatar-only route | all eight labels, active-tab visibility, `/settings` route | horizontal clipping or a new navigation entry |

No parallel request layer is introduced: all consumers continue using `contentApi` through `settingsApi`, `publishApi`, and `capabilitiesApi`, with SWR controlling read/revalidation state.
