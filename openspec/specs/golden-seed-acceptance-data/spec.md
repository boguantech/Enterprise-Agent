# golden-seed-acceptance-data Specification

## Purpose
TBD - created by archiving change add-workspace-scoped-provider-capability-governance. Update Purpose after archive.
## Requirements
### Requirement: Golden Seed preserves a compact production-like tenancy graph

The local Golden Seed SHALL retain exactly two Workspaces and five users: one global `super_admin`, plus one `workspace_admin` and one `content_user` in each Workspace. It SHALL retain one curated high-quality Workspace and create a second Workspace by cloning and re-keying the complete supported Content business graph. Historical records whose mandatory reference no longer belongs to the curated graph SHALL be excluded rather than assigned to a different business object. `viewer` SHALL NOT be fabricated because it is not in the current role model. Historical business `TaskRun` records SHALL NOT be retained or cloned; explicitly identified runtime system scheduler tasks MAY be created after API startup and SHALL be reported separately.

#### Scenario: Golden Seed is refreshed

- **WHEN** an operator refreshes the local Golden Seed
- **THEN** the resulting database contains the two approved Workspace graphs, their business associations remain internally consistent, no discarded Workspace or user remains, and no historical `TaskRun` remains

#### Scenario: API startup sees a shared Golden Workspace

- **WHEN** the API starts with the Golden Workspace's `workspace_admin` and `content_user` members
- **THEN** it preserves their shared Workspace membership and does not apply a legacy single-account Workspace split

### Requirement: Golden Seed reuses governed real Providers

The Golden Seed SHALL configure the selected DeepSeek text and vision LLM and Right Codes image Provider through existing configuration, Fernet, authorization, scene/preset and adapter seams. The same governed DeepSeek config SHALL serve the existing text scenes and `asset_tagging/vision_llm`; it SHALL NOT create a second provider registry or fallback path. `right_codes_image` SHALL be an entry in the existing Provider Catalog, not a new Provider subsystem. Each Provider SHALL have explicit active authorization for both Golden Workspaces and the intended capability scope.

#### Scenario: One Workspace authorization is revoked

- **WHEN** an operator revokes one Golden Workspace's authorization for a Provider
- **THEN** that Workspace fails before the adapter, while the other Golden Workspace remains eligible for its own authorized call

### Requirement: Golden Seed secrets remain local and re-encrypted on refresh

Versioned Golden Seed artifacts SHALL NOT contain Provider keys, platform tokens, cookies, webhook URLs, acceptance-account passwords or other plaintext credentials. The local Docker credential volume MAY retain the operator-authorized private source material. The refresh ETL SHALL load it at runtime and persist only the existing Fernet envelope under the currently deployed encryption key.

#### Scenario: Golden Seed is restored after a database replacement

- **WHEN** the database is replaced from the local Golden Seed
- **THEN** configured secrets are decryptable only in the target runtime, safe DTOs remain redacted, and no plaintext credential appears in ETL logs or verification evidence

### Requirement: Full local refresh remains recoverable

Before replacing the local Content database, the refresh workflow SHALL create a local private backup volume. The workflow SHALL use the existing Compose PostgreSQL service and shall not mount a historical production volume as the active database.

#### Scenario: Refresh validation fails

- **WHEN** migration, relationship validation or provider readiness fails during refresh
- **THEN** the workflow stops before production acceptance and the operator can restore the preceding local database from the private backup volume

#### Scenario: Refresh is prepared for browser acceptance

- **WHEN** the operator starts a real browser acceptance run
- **THEN** Golden Seed verification, Compose service health, real HttpOnly Cookie login and role/workspace matrix checks have already passed; Provider network calls are executed only after these checks

