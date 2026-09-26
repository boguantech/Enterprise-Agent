## ADDED Requirements

### Requirement: Every DAM lifecycle outbox event carries the full dam-content.v1 envelope on first delivery
DAM SHALL construct every persisted lifecycle event (`media.*`, `video.*`) with the same complete envelope required by the Content receiver: `contract_version`, `event_id`, `correlation_id`, `occurred_at`, `workspace_id`, `aggregate_type`, `aggregate_id`, `resource_version`, `data` and `actor`. `media.tags_changed` in particular SHALL emit `data.source_tags_snapshot` as structured tag objects (identity, value, dimension identity/name and source), never as bare strings. The first delivery of any lifecycle event SHALL be accepted by the receiver's strict schema; an event SHALL NOT reach `dead_letter` because its own envelope is malformed.

#### Scenario: Tag edit produces a conforming event
- **WHEN** an authorized editor changes media tags or metadata through the DAM write surface
- **THEN** the persisted outbox event is accepted by the Content `DamLifecycleEventRequest` schema on its first delivery attempt, with structured `source_tags_snapshot` and a populated `actor`

#### Scenario: Malformed envelope is caught before delivery
- **WHEN** a lifecycle event payload is constructed
- **THEN** its shape matches the same envelope fields used by `media.deleted`/`video.*`, so no event family can bypass validation with a reduced payload

### Requirement: Long-running DAM workers survive transient failures and container restarts
The DAM outbox/worker entrypoints SHALL wrap each polling iteration so that a single unhandled exception is logged with a stable error code and the loop continues; one failing iteration SHALL NOT terminate the process. Resident services SHALL declare a container restart policy so an external runtime restart does not leave the worker permanently stopped, while the database service and one-shot migration tasks SHALL keep a no-restart policy.

#### Scenario: Transient failure during a poll
- **WHEN** a database error or handler exception occurs inside a worker iteration
- **THEN** the error is logged with a stable code, the process stays alive, and the next iteration continues polling

#### Scenario: Container runtime restarts
- **WHEN** the container runtime restarts
- **THEN** the resident DAM workers come back up automatically and resume delivery, while migrations do not silently re-run
