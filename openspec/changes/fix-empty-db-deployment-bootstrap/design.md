## Context

Two facts decide the shape of this change:

1. `content_access_granted` is intentionally fail-closed per Workspace, "including
   its administrator" (`domain_grant_service.py`). That is the DOMAIN-05 contract
   and it is not weakened here.
2. The only route that can sell a domain, `PUT
   /admin/workspaces/{id}/domain-grants/{domain}`, sits behind
   `require_global_admin_user`, which calls `require_admin_user`, which calls
   `content_access_granted`.

Together they mean a Workspace with no grant can never acquire one through the
product, so the grant has to exist from the moment the Workspace does.

## Goals / Non-Goals

**Goals:**

- A fresh, empty database reaches a usable console through the documented
  migration + first-run path.
- The session model is identical on `/auth/setup`, `/auth/signin`, and `/auth/me`.
- A non-401 failure while loading dashboard chrome cannot sign the operator out.

**Non-Goals:**

- No change to the fail-closed rule, to any role, or to any capability.
- DAM is not auto-sold: `dam_access_granted` additionally requires
  `dam_actor_id` and `dam_binding_enabled`, which only a verified projection can
  set, so enabling the DAM grant at setup would not open the domain anyway.
- No change to how existing Workspaces are granted.

## Decisions

### 1. Setup sells Content for the Workspace it creates

`create_admin` creates the Workspace, the `super_admin`, and then one
`workspace_domain_grants` row for `content` with `enabled=true`, through the
existing `upsert_domain_grant` helper, before the single `commit()`. Reusing that
helper keeps the validation and the `role_overrides` default in one place instead
of adding a second writer for the same table.

This matches the steady state that every seeded Workspace is in: the acceptance
seed has `content` and `dam` enabled for both of its Workspaces.

### 2. The auth endpoints agree on the session model

`setup` and `signin` now compute `content_access_enabled` the same way `/auth/me`
does. The frontend comments in `lib/api/auth.ts` name this field as the one field
the UI may use for Content show/hide, and the landing rule reads it, so a
defaulted `false` was making the post-login destination wrong rather than merely
incomplete.

### 3. A refused chrome read degrades, it does not sign out

The identity effect's outer `.catch` means "we could not establish a session".
A workspace-list failure is not that. The fetch is now wrapped locally, and the
failure path keeps the identity that already loaded, falling back to
`me.workspace_id` for the current workspace so page scoping still works.

## Risks / Trade-offs

- [Risk] Automatically selling Content could hide a mis-provisioned Workspace. →
  Setup creates exactly one Workspace, for the operator who ran it; any Workspace
  created later still starts unsold and must be granted explicitly.
- [Risk] Swallowing the workspace-read error could hide a real outage. → The
  failure is not silent at the API level; it only stops the UI from treating an
  authorization or server error as an expired session. The switcher degrades to
  the current workspace instead of disappearing.

## Migration Plan

1. Add the grant in `create_admin`.
2. Add the field to the two auth responses.
3. Wrap the workspace read in the layout.
4. Existing installations are unaffected: they already have their grants, and the
   response field is additive.
5. Rollback is reverting the three edits; no schema change and no data migration.

## Open Questions

None.
