# workspace-safe-model-selection Specification

## Purpose
TBD - created by archiving change add-workspace-scoped-provider-capability-governance. Update Purpose after archive.
## Requirements
### Requirement: Scene and capability selection reuses existing Content settings
Content SHALL reuse existing `ModelSceneConfig`, capability preset/default records, Settings service, `contentApi`, SWR and shared components. A Workspace-scoped reference MAY override the global scene/profile only when its Provider authorization and enablement checks pass. No independent Workspace model-setting subsystem SHALL be created.

#### Scenario: Global administrator saves a Workspace reference
- **WHEN** a global administrator explicitly selects a safe scene/profile reference for Workspace A
- **THEN** Content persists only the existing reference shape and resolves it for Workspace A after authorization checks

#### Scenario: Invalid reference is resolved
- **WHEN** a selected Provider is unauthorized, revoked, disabled, incompatible or unavailable
- **THEN** Content returns unavailable with a stable business reason and does not silently select another Provider

### Requirement: Workspace users receive only safe availability
Workspace administrators and content users SHALL NOT manage Provider credentials or technical model settings. They MAY receive only the business capability available/unavailable state permitted by the existing product surface.

#### Scenario: User requests capability status
- **WHEN** a Workspace user opens a permitted Content surface
- **THEN** Content returns safe capability/profile metadata and available/unavailable state without key, endpoint, secret reference, raw config ID, price or quota

#### Scenario: Forbidden technical fields are submitted
- **WHEN** a non-global-admin request contains api_key, provider_config_id, endpoint, secret reference, price, quota or unknown technical fields
- **THEN** validation/authorization rejects the request and persists no change

### Requirement: Provider approval is not a Content workflow
Content SHALL NOT create a Provider application, approval queue, approver assignment or approval history. The transitional `is_approved` field, if retained for compatibility, SHALL NOT create a second approval system.

#### Scenario: Global administrator validates and enables a Provider
- **WHEN** a global administrator completes the existing validation and enablement operation
- **THEN** the Provider becomes eligible for resolution subject to authorization and availability checks

#### Scenario: Non-global user requests approval controls
- **WHEN** a Workspace user requests Provider approval or governance controls
- **THEN** Content returns 403 or unavailable without exposing internal governance metadata

### Requirement: Future content approval is external
Current Content SHALL route confirmed content to the pending-publication state and SHALL not present a local approval form or hidden self-review. Future DAM/workflow approval SHALL integrate through explicit submission, callback and status projection interfaces.

#### Scenario: User confirms content
- **WHEN** a user confirms a generated Content item
- **THEN** Content records the existing publishing ledger state as pending publication without claiming an external approval fact

#### Scenario: External approval integration is absent
- **WHEN** DAM/workflow approval is not configured
- **THEN** the Content flow remains user-confirmed/pending-publication and does not create a fake approval, fallback approval channel or successful external evidence

### Requirement: Persona closure is real-response and snapshot-bound

The Persona route SHALL not be considered verified from mock or synthetic output. A verified result requires the selected PublishingJob/platform snapshot binding, complete real provider evidence and redacted provenance; missing real evidence remains blocked.

#### Scenario: Mock or partial response is observed
- **WHEN** the provider returns mock-fallback, synthetic, timeout, parse error or fewer than eight valid Soul responses
- **THEN** the prediction snapshot is failed or blocked according to the external prerequisite, no Persona KPI is exposed, and no fallback profile is selected.

#### Scenario: Complete real response is observed
- **WHEN** eight valid `source=llm` Soul responses complete for the selected snapshot binding
- **THEN** the route persists profile/mode/model/input/provider provenance and bounded calibration, and reports consume that immutable snapshot without rebinding.
