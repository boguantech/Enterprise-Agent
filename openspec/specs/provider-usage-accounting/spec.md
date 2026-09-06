# provider-usage-accounting Specification

## Purpose
TBD - created by archiving change add-workspace-scoped-provider-capability-governance. Update Purpose after archive.
## Requirements
### Requirement: Content records provider usage references without owning settlement
Content SHALL record the business call result and correlate it with Workspace, capability, idempotency reference and an optional external `usage_ref`. Provider quota reservation, price, cost and settlement SHALL remain owned by the platform AI capability service.

#### Scenario: Provider call succeeds
- **WHEN** an authorized Content call completes through an existing Provider adapter
- **THEN** Content records one business usage observation with Workspace, capability, model summary, status, idempotency reference and any returned `usage_ref`

#### Scenario: Provider call fails or is retried
- **WHEN** an adapter fails, times out or receives the same idempotency reference again
- **THEN** Content records a stable failure/terminal observation or returns the original terminal result without creating a duplicate business fact

### Requirement: Content exposes availability, not provider billing
Content SHALL expose only safe capability/profile availability in the Content product. It SHALL NOT expose Provider price, quota policy, remaining quota or cost settlement fields.

#### Scenario: User requests capability status
- **WHEN** a Workspace user requests the status of a configured capability
- **THEN** Content returns available/unavailable and safe business metadata without price, quota or cost details

#### Scenario: Future platform usage reference is absent
- **WHEN** the external platform has not returned a `usage_ref`
- **THEN** Content preserves the business result and marks external usage correlation as unavailable; it does not calculate or invent cost

