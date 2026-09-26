## Why

Production starts from an empty database, so the deploy path that matters is
migrations -> first-run setup -> a working console. Measured against a fresh
Postgres volume (Compose project `ru-prodtest`), that path dead-ended:

1. `POST /auth/setup` created the first Workspace and its `super_admin`, but
   created **no** `workspace_domain_grants` row.
2. `domain_grant_service.content_access_granted` fails closed for a Workspace that
   does not sell Content -- deliberately including that Workspace's own
   administrator -- so every Content surface answered 403, including
   `PUT /admin/workspaces/{id}/domain-grants/{domain}`, the only route that can
   sell a domain.
3. The dashboard identity effect wrapped `workspacesApi.list()` in the same
   promise chain as `authApi.me()`, so that 403 reached
   `.catch(() => router.replace("/login"))`. The operator was bounced back to the
   login page with no product path forward: `needs_setup` was now false, so the
   create-admin form was gone too.

A second, smaller inconsistency surfaced on the same run: `/auth/setup` and
`/auth/signin` build their `MeResponse` without `content_access_enabled`, while
`/auth/me` computes it. The frontend session model documents that field as the
one every Content show/hide decision reads, so the post-login landing rule was
deciding from a defaulted `false`.

## What Changes

- First-run setup sells the Content domain for the Workspace it creates, using the
  existing `upsert_domain_grant` helper in the same transaction. DAM stays unsold:
  binding it requires a verified projection and remains a separate step.
- `/auth/setup` and `/auth/signin` return the same domain-aware
  `content_access_enabled` that `/auth/me` does.
- The dashboard treats a failed workspace read as a degraded workspace switcher,
  not as a signed-out session. Only 401 means "sign in again", and the request
  layer already handles that status.

## Capabilities

### New Capabilities

- `deployment-empty-db-bootstrap`: a fresh installation reaches a working console,
  and the session model is the same on every auth endpoint.

### Modified Capabilities

None.

## Impact

- Backend: `auth_service.create_admin`, the `setup` and `signin` handlers.
- Frontend: the dashboard layout's identity effect.
- No new permission concept and no relaxation of the fail-closed contract: a
  Workspace that does not sell Content still refuses every account in it,
  including its administrator. What changes is that a new installation starts by
  selling Content for its own first Workspace.
- Tests: `apps/api/content/tests/test_first_run_bootstrap.py` pins the grant call
  and its ordering. The browser fixture used to drive the first-run form was
  reverted with the other added fixtures; the readings it produced are recorded in
  the tasks file.
