# Prediction Routes Specification

## Purpose

Define the approved Content prediction profiles, fail-closed Persona behavior,
immutable snapshot identity, provenance, provider inheritance and product-facing
settings contract.

## Requirements

### Requirement: Approved prediction profiles

The Content API SHALL accept `lightgbm_fast` and
`lightgbm_persona_accuracy` as product profiles and SHALL reject unknown or
sidecar-only profiles with `CONTENT_PREDICTION_PROFILE_UNSUPPORTED`.

#### Scenario: Fast route

- **WHEN** `lightgbm_fast` is selected
- **THEN** the service runs the shipped LightGBM model without Persona and persists complete model/feature/input provenance.

#### Scenario: Persona route

- **WHEN** `lightgbm_persona_accuracy` is selected
- **THEN** the service runs the same LightGBM baseline, validates real Soul responses, applies bounded calibration and marks the result Persona only when validation passes.

#### Scenario: Legacy and sidecar routes are rejected

- **WHEN** a caller submits Legacy/Hawkes, sidecar or another unapproved profile
- **THEN** the service returns `CONTENT_PREDICTION_PROFILE_UNSUPPORTED` and does not execute or persist a successful prediction under that profile; stored Legacy/Hawkes settings may only migrate once to `lightgbm_fast`.

### Requirement: Fail-closed Persona

The Persona route SHALL fail closed on mock, synthetic, fallback, timeout,
missing, malformed or incomplete Soul evidence.

#### Scenario: Soul failure

- **WHEN** a required Soul response is unavailable or invalid
- **THEN** the prediction is failed with a stable failure source and no fabricated Persona KPI is returned; top-level and per-Soul `parse_errors`/`parse_error_count` must be absent or zero.

### Requirement: Prediction provenance

Every prediction snapshot SHALL persist mode, profile, the returned model
version, a compatible feature-contract label when known, an input snapshot
reference, creation time and failure source. Persona snapshots SHALL also
persist provider/model/source metadata per Soul. A redacted snapshot MAY
include SHA-256 indexes for lookup, but hash or MD5 verification SHALL NOT be a
runtime success gate or a substitute for business evidence. If Oransim omits
`feature_version`, the route remains usable and the response records that
traceability limitation.

#### Scenario: Provenance response

- **WHEN** a prediction completes or fails
- **THEN** the API and stored snapshot expose the profile, mode, model/feature versions, input reference and either a result or stable failure source.

### Requirement: Immutable calibration pairing

Calibration and actual metrics SHALL resolve
`PublishingJob × platform × prediction snapshot`; Creation SHALL NOT be used as
the identity of a calibration sample.

#### Scenario: Snapshot lookup

- **WHEN** a platform metrics snapshot is saved
- **THEN** it references the exact PublishingJob, platform and prediction snapshot and cannot silently bind to a later prediction; an attempt to replace an existing binding fails closed.

### Requirement: ROI and interaction separation

Prediction and report services SHALL use actual spend and directly attributable
net paid revenue for ROI. Conversions-only estimates SHALL be labelled.
Exposure, likes, comments, saves, shares, clicks and conversions SHALL remain
separate fields; no top-level interaction total or sidecar merge may feed ROI.

#### Scenario: Report calculation

- **WHEN** a report calculates ROI or engagement
- **THEN** it uses the selected prediction snapshot plus eligible spend/revenue, labels estimates, and preserves each platform metric component without an aggregate interactions input.

### Requirement: Governed provider inheritance

The Content prediction settings SHALL use global `prediction.defaults.v1` and
Workspace override as the only business configuration sources. Provider
resolution SHALL use only the global `oransim_prediction` / `text_llm` scene
and a credential that is both active and approved. Workspace data SHALL contain
only a safe provider configuration reference and optional model name, never
secrets.

#### Scenario: Workspace provider reference

- **WHEN** a global administrator saves a Workspace provider reference
- **THEN** the API accepts only an active, approved global credential, stores no API key or base URL secret, and returns effective/source inheritance metadata.

#### Scenario: Invalid provider reference

- **WHEN** a provider is missing, inactive, unapproved, or outside the global credential pool
- **THEN** the API returns a stable configuration failure and does not switch to another provider or mock/fallback mode.

### Requirement: Settings business-language surface

The Settings page SHALL expose only the Chinese business choices “快速仿真” and
“人格仿真”, effective/source state, global default/Workspace override behavior,
and restore inheritance. It SHALL NOT expose Oransim, Legacy/Hawkes, mock,
population, lifecycle, token, container, or technical field labels.

#### Scenario: Prediction settings UI

- **WHEN** a global administrator opens prediction settings
- **THEN** the page shows the two Chinese paths and current effective/source values without technical English field names.

### Requirement: Persona closure is real-response and snapshot-bound

The Persona route SHALL not be considered verified from mock or synthetic
output. A verified result requires the selected PublishingJob/platform snapshot
binding, complete real provider evidence and redacted provenance; missing real
evidence remains blocked.

#### Scenario: Mock or partial response is observed

- **WHEN** the provider returns mock-fallback, synthetic, timeout, parse error or fewer than eight valid Soul responses
- **THEN** the prediction snapshot is failed or blocked according to the external prerequisite, no Persona KPI is exposed, no fallback profile is selected, and only redacted provider/model/source attempt evidence is retained.

#### Scenario: Complete real response is observed

- **WHEN** eight valid `source=llm` Soul responses complete for the selected snapshot binding
- **THEN** the route persists profile/mode/model/input/provider provenance and bounded calibration, and reports consume that immutable snapshot without rebinding.
