## Context

The dashboard sidebar already decides what to show from `content_access_enabled`, `content_role` (`super_admin` or `workspace_admin`), `is_global_admin`, and `dam_binding_enabled`. Those decisions only filtered the menu. Each page rendered inside the shared shell as soon as its URL was opened, and the account console's only gate was `content_access_enabled`. A domain chip used `?? false`, so a missing or refused grant rendered as "未售出".

## Goals / Non-Goals

**Goals:**

- One predicate pair decides whether a path may render, shared by the layout and any page that must also check.
- A refused path renders a full-page refusal that names the real cause, never the account console or an operable DAM shell.
- A settings visit lands on a tab the visitor can see.
- An unknown domain grant is shown as unknown.

**Non-Goals:**

- No new permission concept. The booleans already on `MeResponse` are the whole model, including the retired `content_enabled` column, which stays unused.
- Backend write-route enforcement belongs to `add-backend-write-authorization`, not this change.

## Decisions

### 1. Guard in the dashboard layout, before children

`guardedAreaForPath` maps `/admin`, `/dam`, `/settings`, and `/content` (including nested paths) to an area, and `canOpenArea` applies the sidebar predicate. The layout runs this after identity loads and before `children`, so one check covers all four areas.

### 2. The account console keeps its own check

`/admin/users` starts its account and workspace reads in hooks that run on mount. Next.js still mounts the page when the layout substitutes a refusal, so the page repeats `canOpenArea("admin", me)` and returns before its own chrome. A comment in the page records why the shared layer is not enough. Content-only refusal copy stays for the case where Content access itself is off.

### 3. The visible settings tab is derived

`activeTab` stays the stored choice. `visibleActiveTab` falls back to the first tab that survives the `canManageCredentials` filter whenever the stored choice is `credentials` or `scenes`. No effect writes it back.

Reachable trigger, stated precisely: the backend defines `is_global_admin` as `content_role == "super_admin"`
(`admin_service.py:158`, `deps.is_global_admin_user`), so once the settings guard exists the remaining way to reach
`/settings` while `canManageCredentials` is false is a super-admin whose account was deactivated mid-session
(`is_active` false). The fallback is kept because removing it would restore register D1 for exactly that visitor.

### 4. Unknown is not false

A domain chip reads the grant list's error and the presence of that domain's `enabled` boolean. Loading stays loading. Anything absent or failed renders "暂时无法确认" and is not a toggle.

### 5. Landing follows the session, not a fixed route

The login page pushed `/settings` for everyone. After the settings guard that would make a refusal the first screen for six of the seven seeded identities, so the landing path is derived from the same `MeResponse` the guard reads: `landingPathFor` returns the first area the account can open, and `/settings` stays the answer only for a global admin. The rule lives in `route-access.ts` so the guard, the refusal, and the landing share one predicate. An account that can open no area at all falls back to `/content`; it has no working surface in this product, so the refusal that explains why is the most informative landing available.

### 6. A refusal offers a reachable action

`/` is the public brand page, so a refusal whose only action is "返回首页" walks a signed-in visitor out of the console. The refusal takes the session and links to `firstOpenableArea(me)`, labelled with that area's name. The public landing page remains the fallback only for an account that can open nothing.

## Risks / Trade-offs

- [Risk] The layout shell (sidebar, header) still renders around a refusal. → The refusal replaces children, so the guarded area's controls do not. Hiding the whole chrome would also hide navigation out.
- [Risk] Page hooks still fire for a refused URL. → Only `/admin/users` both fetches privileged data and is reachable this way; it keeps the local gate. Other areas do not have that hook.
- [Risk] Changing the post-login landing could hide a pane someone expects. → Only non-global-admins change destination, and every settings pane those accounts could see was already backed by an endpoint that returns 403 (`require_global_admin_user`), so no working pane is lost.

## Migration Plan

1. Add the shared predicate and the refusal component.
2. Call it from the dashboard layout and from the account console.
3. Derive the settings tab and the domain-chip unknown state.
4. Derive the login landing and the refusal action from the same predicate.
5. Rollback is reverting the four call sites plus the login landing; no data changes.

## Open Questions

None.
