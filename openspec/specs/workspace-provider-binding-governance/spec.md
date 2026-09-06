# workspace-provider-binding-governance Specification

## Purpose
TBD - created by archiving change add-workspace-scoped-provider-capability-governance. Update Purpose after archive.
## Requirements
### Requirement: Provider access uses explicit Workspace authorization
Each existing `LLMConfig` or `MediaProviderConfig` SHALL be usable by a Workspace only through an explicit active authorization relation. One Provider key MAY be authorized for multiple Workspaces, and a Workspace MAY use a distinct key. Authorization SHALL be created or revoked only by a global administrator and SHALL record capability scope, actor, reason and timestamps.

#### Scenario: Global administrator authorizes a Workspace
- **WHEN** a global administrator adds Workspace B to an existing Provider configuration
- **THEN** Content records an active authorization for Workspace B and the key is usable only for the authorized capability scope

#### Scenario: Workspace uses an independent key
- **WHEN** a global administrator authorizes a second Provider configuration for Workspace A
- **THEN** both configurations remain independently addressable and Content does not merge or overwrite their secret records

#### Scenario: Unauthorized or revoked use is attempted
- **WHEN** a Workspace calls with a configuration that has no active authorization or has been revoked
- **THEN** Content rejects before the Provider adapter and creates no successful business usage fact

### Requirement: Global administrators own transitional Provider configuration
During the transition, global administrators SHALL maintain Provider configuration, model, enablement, authorization and safe scene/profile references. Workspace administrators and ordinary users SHALL NOT receive API keys, secret references, endpoints, raw Provider config identifiers or credential operations.

#### Scenario: Global administrator updates a Provider
- **WHEN** a global administrator creates, validates, enables, disables or rotates an existing Provider configuration
- **THEN** Content uses the existing Settings/admin service and returns only a safe projection

#### Scenario: Workspace administrator requests credential operations
- **WHEN** a Workspace administrator calls a global credential, fetch-model, validate or Provider configuration endpoint
- **THEN** Content returns 403 without disclosing secret existence or internal metadata

### Requirement: Provider secret material stays outside Content persistence
Real Provider secrets SHALL be stored and resolved through the existing channel_secrets Fernet envelope/deployment-key boundary. Content persistence MAY retain only an encrypted envelope value, its version and redacted status; plaintext SHALL NOT be persisted.

#### Scenario: channel_secrets Fernet 封装 resolves a configured Provider
- **WHEN** an authorized call requires a Provider secret
- **THEN** the server resolves it through the channel_secrets Fernet 封装 and passes it only to the existing adapter

#### Scenario: channel_secrets Fernet 封装 is unavailable
- **WHEN** a Provider secret cannot be resolved
- **THEN** the call fails closed and no Provider request or successful usage fact is created

### Requirement: Real-provider closure requires two-Workspace evidence

Provider verification SHALL use the existing approved active credential, scene binding, adapter and Workspace authorization. Mock, compatibility fallback, or a single Workspace browser result SHALL not satisfy closure.

#### Scenario: Real provider is unavailable
- **WHEN** Compose runs with `LLM_MODE=mock`, DAM/Provider compatibility mode, missing binding, missing authorization, or a non-terminal provider response
- **THEN** the affected task remains `blocked`, records the owner and release condition, and creates no successful Persona fact.

#### Scenario: Two authorized Workspaces receive real responses
- **WHEN** two separate Workspaces use real Cookie sessions and the same governed provider reference
- **THEN** each response records effective/source/provider/model provenance, eight complete `source=llm` Soul results, zero parse errors, and no secret leakage; cross-Workspace access remains denied.
