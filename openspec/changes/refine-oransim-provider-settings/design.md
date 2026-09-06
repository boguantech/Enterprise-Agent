## Context

Content now has two approved prediction profiles, but Provider governance is incomplete. The current implementation already has a global `llm_configs` credential pool, global `model_scene_configs` bindings, and Workspace prediction settings for business fields. Oransim accepts request-local Provider overrides, while its existing fallback behavior remains compatible with older callers. The real Persona benchmark in `C:\Users\24965\AppData\Local\Temp\oransim-synthetic-benchmark-20260807` used DeepSeek OpenAI-compatible endpoint `/v1`, model `deepseek-v4-flash`, eight Souls, and non-streaming responses. The authorized Golden Seed also provides a Codex OpenAI-compatible `openai` / `gpt-5.6-terra` credential; this is an allowed real non-mock source for acceptance when injected only through the global secret path.

This change owns documentation, contract, implementation, tests, and truthful acceptance evidence for tasks 1.1–3.4. It MUST NOT modify Oransim source or place credentials in Workspace settings.

`docs/Content/00-AGENT-HANDOVER.md` owns the current business adjudication. This design is its technical expansion; the delta spec is the executable behavior contract and `tasks.md` is the dependency-ordered delivery checklist. The existing `implement-content-lightgbm-persona-routes` change remains authoritative for LightGBM profile/snapshot mechanics except where this change explicitly tightens Provider governance and evidence.

## Goals / Non-Goals

**Goals:**

- Define one authoritative Provider source for global settings, Workspace effective settings, scene routing, and Content runtime calls.
- Keep credentials global and let Workspace settings reference only approved Provider/model identities.
- Define strict real Persona runtime requirements, including endpoint/model verification for the selected approved DeepSeek or Golden Seed Codex source, eight complete `source=llm` records, non-streaming response handling, bounded calibration, and fail-closed errors.
- Make global default, Workspace override, inheritance, restore-inheritance, authorization, and audit semantics explicit for API/OpenAPI and browser acceptance.

**Non-Goals:**

- Do not change Oransim's existing fallback implementation or legacy endpoints in this change.
- Do not expose API keys, provider secrets, token limits, population size, lifecycle, or streaming controls to Workspace users.
- Do not make synthetic benchmark results production accuracy evidence.
- Do not merge Legacy/Hawkes or sidecar values into LightGBM/Persona KPI or ROI.

## Decisions

1. **Credential ownership**: keep `llm_configs` global and global-admin-only. Workspace records reuse the existing Settings service and `prediction.workspace.v1:{workspace_id}` record, storing only `provider_config_id`, approved model reference, business fields, and normal setting timestamps. A Workspace MUST never submit or persist a key, base URL secret, token, prompt, population, lifecycle, streaming, temperature, or max-token value.
2. **Binding precedence**: resolve `Workspace override -> global scene default -> active global provider policy`. The active global policy is consulted only when no `oransim_prediction/text_llm` binding exists; an explicit Workspace or scene reference that is invalid, disabled, deleted, unapproved, or unauthorized fails closed rather than selecting another Provider.
3. **Reuse existing scene routing**: use `model_scene_configs(scene_key="oransim_prediction", model_type="text_llm")` as the global default and extend the existing Settings service resolution path for Workspace references. Do not add a second Provider selector or bypass `get_llm_config_for_scene()`.
4. **Persona runtime policy**: production accuracy uses one selected approved OpenAI-compatible source (Golden Seed Codex `openai` / `gpt-5.6-terra` or DeepSeek `/v1` + `deepseek-v4-flash`), eight Souls, non-streaming responses, `LLM_STREAM=0`, `SOUL_MAX_TOKENS=4096`, and `SOUL_TEMPERATURE=0.7`. These are global service policy, not Workspace fields.
5. **Failure boundary**: Content remains strict and rejects `mock`, `synthetic`, `fallback`, missing, malformed, timeout, and Provider-error evidence. Oransim's old fallback behavior remains untouched for compatibility callers, but its output can never satisfy Content Persona success.
6. **Audit/provenance**: use prediction snapshots and their redacted Persona provenance, not a second audit store. Record provider config id, provider/model identifiers, effective source, profile, mode, failure source, request latency, safe token/cost counters when upstream supplies them, and input/prompt/card SHA-256 hashes. Never persist endpoint secrets, keys, tokens, raw Provider bodies, `_raw_preview`, or full Persona cards/prompts. A failed attempt before a card/prompt exists records no fabricated card/prompt hash.
7. **Authorization**: only platform global admins may create/rotate global credentials or change the global scene default. A global admin must explicitly switch to the target Workspace before changing its safe Provider/model reference; Workspace admins and ordinary users cannot see or access Provider settings.
8. **Approval scope**: a Workspace may reference any global Provider/config that is both `approved` and `active`; a separate Workspace allowlist is intentionally out of scope to reuse the existing Provider pool and scene resolver.
9. **Safe response shape**: prediction settings responses return the existing `effective`, `source`, and `override` inheritance projection plus safe effective Provider metadata (`config_id`, provider identifier, model, Provider source). They never return an API key, token, credential payload, or base URL.
10. **Restore inheritance**: `DELETE /api/v1/workspaces/{workspace_id}/settings/prediction` deletes only the existing Workspace override record and immediately re-resolves the global scene/default policy. It never deletes or mutates the global credential or scene binding.

## Risks / Trade-offs

- [Risk] A global Provider credential can affect multiple Workspaces. → Restrict credential CRUD and scene defaults to global admins, require explicit Workspace references, and audit every effective-resolution change.
- [Risk] Workspace points to a provider that is later disabled. → Return a stable configuration failure and prevent prediction; do not rebind silently.
- [Risk] Non-streaming increases first-byte latency. → Prefer complete, auditable JSON and bounded retry semantics over partial streamed evidence.
- [Risk] Existing UI/API callers still send legacy technical fields. → Preserve read-only compatibility where safe, reject them from the new business DTO, and update OpenAPI before frontend wiring.
- [Risk] Provider endpoint/model changes without metadata. → Require an operator probe that verifies the selected endpoint/model, eight real `source=llm` Souls, zero parse errors, and bounded factor before marking the Provider usable.

## Migration Plan

1. Add/extend global Provider and scene-binding DTOs without deleting existing credential rows.
2. Add Workspace reference storage with no secret columns; backfill only approved global scene references, never keys.
3. Read effective settings through the single resolver and expose `source`/`effective` plus safe Provider metadata.
4. Configure the selected approved Golden Seed Codex or DeepSeek endpoint/model in the active global Provider record and run a real non-streaming eight-Soul probe.
5. Switch Content Persona calls to the effective reference; record failure snapshots for any non-LLM result.
6. After dual-Workspace read/replay evidence, deprecate duplicate Provider selectors and document rollback as restoring the prior global scene binding.

## Resolved Questions

- The existing platform global-admin guard owns global credential create/rotate/approve/activate and global scene-default changes; no lesser admin receives read-only access.
- No Workspace allowlist is introduced. `approved=true` and `active=true` on the global `llm_configs` row are the complete reference gate for this iteration.
- Probe and runtime evidence reuse the existing prediction snapshot retention policy. Only safe numeric telemetry and hashes are stored; raw cards, prompts, response previews, base URLs, tokens, and secrets are excluded.
