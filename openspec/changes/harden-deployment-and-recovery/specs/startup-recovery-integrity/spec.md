## ADDED Requirements

### Requirement: Startup recovery actually runs

Every step of the boot recovery pass MUST be executable against Postgres, so a
failure in one predicate cannot be silently absorbed by the pass's exception
handler.

#### Scenario: The stuck-asset predicate runs against Postgres

- **WHEN** the recovery pass selects assets left pending or processing by a
  previous run
- **THEN** the statement compiles to `source_domain IS DISTINCT FROM 'dam'`, the
  statement executes without a syntax error, and stuck non-DAM assets are
  re-queued

#### Scenario: Work left running by a crash

- **WHEN** a worker dies holding a task
- **THEN** the existing `requeue_stale_running_tasks` returns that task to the
  pending queue, which is the product's own recovery path for async work
