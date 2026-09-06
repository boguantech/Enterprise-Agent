## ADDED Requirements

### Requirement: Global Provider credentials are the only secret source

The system SHALL store Provider credentials only in the global credential pool and SHALL NOT accept, persist, or return Provider API keys from Workspace prediction settings.

#### Scenario: Workspace references an approved Provider

- **WHEN** a Workspace saves an Oransim prediction Provider selection
- **THEN** the stored record contains only an approved Provider/configuration reference and safe model metadata, with no API key or secret material

#### Scenario: Workspace submits a secret field

- **WHEN** a Workspace prediction settings request contains an API key, base URL secret, or credential payload
- **THEN** the API rejects the request with a stable validation error and writes no override

#### Scenario: Workspace submits a technical runtime field

- **WHEN** a Workspace prediction request contains token, prompt, population, lifecycle, streaming, temperature, max-token, or other unknown technical fields
- **THEN** the extra-forbid DTO rejects the entire request and writes no override

### Requirement: Effective Provider resolution is deterministic and auditable

The system SHALL resolve the effective `oransim_prediction` text Provider as Workspace override, then global scene default, then approved active global policy; disabled, deleted, unauthorized, or invalid references SHALL fail closed.

#### Scenario: Workspace override is valid

- **WHEN** a Workspace has an active approved Provider/model reference
- **THEN** the effective response identifies `source=workspace_override` and the runtime uses that exact reference

#### Scenario: Workspace override is absent

- **WHEN** a Workspace has no Provider override
- **THEN** the effective response identifies `source=global_default` and the runtime uses `model_scene_configs(scene_key="oransim_prediction", model_type="text_llm")`

#### Scenario: No global scene binding exists

- **WHEN** no `oransim_prediction/text_llm` binding exists and one approved active global Provider policy exists
- **THEN** the existing scene resolver returns that active global policy and identifies it as the global effective source

#### Scenario: Referenced Provider becomes unavailable

- **WHEN** the selected Provider/configuration is disabled, deleted, or fails authorization checks
- **THEN** prediction fails with a stable configuration error and does not silently fall back to another Provider

#### Scenario: Workspace restores inheritance

- **WHEN** a scoped global admin deletes a Workspace prediction override
- **THEN** only that override is removed, the response returns `source=global_default`, and the global credential/scene binding remains unchanged

### Requirement: Provider settings enforce global-admin and explicit Workspace scope

The system SHALL restrict global credential/scene-default management to platform global admins and SHALL require an explicit target Workspace context for Workspace Provider/model reference changes. Workspace admins and ordinary users SHALL not see or access these settings.

#### Scenario: Global admin changes a Workspace reference

- **WHEN** a platform global admin supplies the matching Workspace scope header and updates an approved Provider/model reference
- **THEN** the change is accepted and audited against that Workspace

#### Scenario: Missing or mismatched Workspace scope

- **WHEN** a global admin attempts to edit a Workspace reference without an explicit matching scope
- **THEN** the API returns a scope error and does not change the reference

#### Scenario: Workspace admin or ordinary user attempts access

- **WHEN** a non-global user requests Provider credentials, global defaults, or Workspace Provider references
- **THEN** the API denies access without exposing Provider metadata or secrets

#### Scenario: Global Provider credentials and scene binding are managed

- **WHEN** an authenticated user lists, creates, rotates, approves, activates, deletes, or binds an LLM Provider used by prediction
- **THEN** the operation requires the platform global-admin guard

### Requirement: Workspace references are limited to approved active global Providers

The system SHALL allow a Workspace to reference only a global Provider/config marked both `approved` and `active`; the system SHALL NOT maintain a separate Workspace allowlist in this iteration.

#### Scenario: Workspace selects an approved active Provider

- **WHEN** a scoped global admin selects a Provider/config with `approved=true` and `active=true`
- **THEN** the reference is accepted and the effective runtime uses that Provider/model

#### Scenario: Workspace selects an unapproved or inactive Provider

- **WHEN** a Workspace reference points to a Provider/config that is unapproved or inactive
- **THEN** the API rejects it with a stable configuration error and leaves the previous reference unchanged

### Requirement: Real Persona uses one approved non-streaming Provider contract

The `lightgbm_persona_accuracy` route SHALL use the effective Provider reference, the verified OpenAI-compatible endpoint/model contract, eight Souls, and complete non-streaming JSON responses. The global service policy SHALL set `LLM_STREAM=0`, `SOUL_MAX_TOKENS=4096`, and `SOUL_TEMPERATURE=0.7`; Workspace settings SHALL NOT override these values.

#### Scenario: Real Persona succeeds

- **WHEN** the effective Provider returns eight complete responses with `source=llm`, valid click/intent fields, and no parse errors
- **THEN** the route applies bounded calibration in `[0.8, 1.2]`, marks mode `lightgbm_persona`, and records Provider/model provenance

#### Scenario: Provider endpoint or model is misconfigured

- **WHEN** the endpoint, model, or non-streaming response contract is invalid
- **THEN** the route fails closed, records the failure source, and produces no Persona numeric result

### Requirement: Persona evidence is fail-closed and redacted

The system SHALL reject mock, synthetic, fallback, missing, malformed, timed-out, or partial Soul evidence and SHALL persist only redacted provenance hashes and safe Provider identifiers.

#### Scenario: Oransim returns mock-fallback

- **WHEN** any required Soul response has `source=mock-fallback`
- **THEN** Content records a failed prediction snapshot and does not expose or merge Persona KPI/ROI

#### Scenario: Sensitive evidence is persisted

- **WHEN** a prediction or failure snapshot is saved
- **THEN** it contains source, Provider/model identifiers, card/prompt hashes, and failure reason but no API key or full Persona card/prompt

#### Scenario: Safe effective Provider metadata is read

- **WHEN** a global admin reads global or explicitly scoped Workspace prediction settings
- **THEN** the response includes effective Provider config id, provider identifier, model, and inheritance source without API key, token, credential payload, or base URL

### Requirement: Provider telemetry is safe and sufficient for operations

The system SHALL record safe Provider/config/model/source/failure/hash provenance plus bounded latency and upstream-supplied numeric usage counters, and SHALL NOT persist sensitive request or response content.

#### Scenario: A real Persona request completes

- **WHEN** eight valid `source=llm` Soul records are accepted
- **THEN** the snapshot records config/provider/model/source, request latency, eight redacted card/prompt hashes, zero parse errors, and safe numeric usage/cost counters when present

#### Scenario: A Provider request fails before cards exist

- **WHEN** a timeout, Provider error, or parse failure prevents complete Persona evidence
- **THEN** the failed snapshot records config/provider/model/source, latency and stable failure source without fabricating card/prompt hashes or saving raw response content

### Requirement: Real-provider closure requires two-Workspace evidence

Provider verification SHALL use the existing approved active credential, scene binding, adapter and Workspace authorization. Mock, compatibility fallback, or a single Workspace browser result SHALL not satisfy closure.

#### Scenario: Real provider is unavailable
- **WHEN** Compose runs with `LLM_MODE=mock`, DAM/Provider compatibility mode, missing binding, missing authorization, or a non-terminal provider response
- **THEN** the affected task remains `blocked`, records the owner and release condition, and creates no successful Persona fact.

#### Scenario: Two authorized Workspaces receive real responses
- **WHEN** two separate Workspaces use real Cookie sessions and the same governed provider reference
- **THEN** each response records effective/source/provider/model provenance, eight complete `source=llm` Soul results, zero parse errors, and no secret leakage; cross-Workspace access remains denied.

### Requirement: PROVIDER-REAL-12 closure is evidence-gated

The Provider credential, scene binding, Workspace authorization, and Persona evidence closure SHALL be assessed independently with the four states `implemented`, `tested`, `verified`, and `blocked`; historical acceptance output SHALL NOT promote a current state.

#### Scenario: Current evidence is incomplete
- **WHEN** the current snapshot lacks an approved active credential, the `oransim_prediction/text_llm` binding, a real non-mock eight-Soul response, dual Workspace Cookie/DB replay, or the required browser environment
- **THEN** the affected Provider task remains unchecked and `blocked`, with the missing evidence, owner, and release condition recorded in the change-local verification report; mock, synthetic, fallback, HTTP 200, or historical evidence cannot satisfy closure.

#### Scenario: Current Provider closure evidence is complete
- **WHEN** the current snapshot proves the existing credential pool, scene binding, adapter, two authorized Workspaces, real non-streaming eight-Soul responses, and fail-closed failure paths
- **THEN** the Provider task may be marked `verified` only after strict validation, focused tests, fresh Compose evidence, Cookie/DB replay, and browser evidence all map to the same code snapshot without secret leakage or a duplicate client/store/fallback.
