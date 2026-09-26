## Why

Hiding a sidebar entry is not a permission boundary. A direct URL still mounted the full page shell: `/admin/users` checked only `content_access_enabled` and so a `content_user` reached the account console, `/dam` had no `dam_binding_enabled` check, `/settings` opened a non-global-admin onto a tab that had been removed and rendered a blank panel, and a failed domain-grant read collapsed to `false` so a 403 looked like "not sold". The refusal copy then blamed role assignment. This change closes that missing boundary. It is not a UI defect.

## What Changes

- Add one shared route decision, `guardedAreaForPath` and `canOpenArea`, using the same booleans the sidebar already uses: `content_access_enabled`, `content_role`, `is_global_admin`, `dam_binding_enabled`.
- Refuse `/admin`, `/dam`, `/settings`, and `/content` from the dashboard layout before children render, with a full-page refusal that names the real trigger.
- Keep a page-level check on the account console only because its data hooks fire on mount even when the layout refuses the URL.
- When `/settings` would open on a tab the current user cannot see, derive the first visible tab during render.
- When a domain grant is absent or the request failed, show "暂时无法确认" instead of treating it as not sold.
- Send a signed-in visitor to an area their own session can open: login lands on the first openable area instead of a fixed `/settings`, and a refusal's action points there rather than at the public landing page.

## Capabilities

### New Capabilities

- `web-route-guards`: Direct URLs for admin, DAM, settings, and content obey the same predicates as the sidebar, and a missing grant is not rendered as a denial of sale.

### Modified Capabilities

None.

## Impact

- Frontend only: dashboard layout, login landing, settings tab selection, the account-console domain chips, and two refusal components.
- No new permission concept. Backend write-route enforcement is a separate change, `add-backend-write-authorization`, and is not part of this one.
- `/settings` is the only area whose data is global-admin-only: every settings read and write is behind `require_global_admin_user` except `mcp-tokens`, which is behind `require_admin_user`. A non-global-admin therefore has no working panel there, which is why the route is refused rather than reduced to a tab subset.
- The login page used to send every account to `/settings`. With the guard in place that would have shown most accounts a refusal as their first screen, so the landing decision moved into `landingPathFor` in the same module.
