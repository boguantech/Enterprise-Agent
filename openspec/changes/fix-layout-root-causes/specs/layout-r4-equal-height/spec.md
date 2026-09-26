## ADDED Requirements

### Requirement: Equal-height root stays blocked until it is measured

The system MUST NOT change grid or flex stretch behavior as part of this change. Register #26 is vision-only and has no DOM measurement of the stretched containers.

#### Scenario: No stretch edit lands

- **WHEN** this change is reviewed
- **THEN** no equal-height or content-driven stretch class is changed, and the recorded next step is a DOM measurement before any layout edit

#### Scenario: Measured on the acceptance stack at 1440×900

- **WHEN** each route's multi-column grid items are measured for trailing empty space (a one-off DOM measurement, since reverted with the other added fixtures)
- **THEN** the recorded readings are: `/content` **475px of empty space in a 1018px item**, and 0 such items on `/settings`, `/content/image`, `/content/knowledge`, `/content/offers`, `/content/publish`, `/dam`, `/dam/videos`, and `/admin/users`
- **THEN** `/content` is the only route where the register's "container stretched into a large blank area" is reproducible as a number
