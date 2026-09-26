## ADDED Requirements

### Requirement: Content write routes enforce object-level Workspace authorization
Every Content write route SHALL authorize the authenticated account against the target resource's own Workspace before performing any read, mutation or delete. Routes SHALL NOT rely on the global authentication middleware alone for tenant isolation. A non-global-admin account SHALL only act on resources belonging to its bound Workspace; a global admin MAY act cross-Workspace only through an explicit `X-Workspace-Id` selection. Authorization SHALL reuse the existing `account_context_service` primitives (`ensure_scope_access`, `enforce_request_workspace_id`) and SHALL NOT introduce a parallel authorization path, middleware or request layer.

#### Scenario: Account writes inside its own Workspace
- **WHEN** an authenticated account whose bound Workspace owns the target offer/resource submits a write
- **THEN** the route authorizes the request and the resource is created, mutated or deleted exactly once under that Workspace

#### Scenario: Account targets another Workspace resource
- **WHEN** an authenticated non-global-admin account submits a write whose body Workspace or target resource belongs to a different Workspace
- **THEN** the route fails closed with the existing forbidden response and performs no mutation, matching the response the repo already returns from `ensure_scope_access` for foreign scopes

#### Scenario: Global admin switches Workspace explicitly
- **WHEN** a global admin supplies an explicit `X-Workspace-Id` header
- **THEN** the route authorizes the request against that selected Workspace, and without the header the pre-existing admin-wide read semantics are preserved

### Requirement: Workspace authorization covers strategy, topic and script-writer writes
The strategy-unit, strategy-unit-link, topic-plan and script-writer write surfaces SHALL each resolve their target Workspace from the resource itself (offer, strategy unit, or topic plan) rather than trusting a client-supplied field, and SHALL apply the same fail-closed rule to create, update and delete.

#### Scenario: Cross-Workspace strategy unit creation
- **WHEN** a workspace-bound account creates a strategy unit whose `offer_id` or `workspace_id` belongs to another Workspace
- **THEN** the creation is rejected and no row is inserted into any other Workspace

#### Scenario: Cross-Workspace link or rating mutation
- **WHEN** an account attempts to add/remove a knowledge or asset link, or to rate/delete a topic plan, whose owning strategy unit or topic plan belongs to another Workspace
- **THEN** the route rejects the request and leaves the foreign resource unchanged
