## Why

The 2026-09-21 web-surface register shows that dozens of low-severity layout findings collapse into five roots (R1–R5), plus one measured table defect (#14). Fixing them page by page would re-implement the same rule everywhere and miss the next page that uses the same class. This change records one decision per root and implements only the roots whose current source still shows the bug.

## What Changes

- R2: every `truncate` / `line-clamp` on variable text (names, titles, filenames, previews) that has no `title` on itself or an ancestor now gets a conditional `title` of the full source string. Static labels that cannot overflow are left alone. Confirmed call sites include the sidebar workspace name, publish-card titles (summarize plus line-clamp), and the offers-drawer filename.
- R5: the `/dam` and `/dam/videos` drawers render an empty-state line on the 「关联的拍摄脚本」 tab when the script list is empty.
- #14: the `/admin/users` account table gets explicit column widths that sum to the table minimum, with nowrap on the status and action cells so 「启用中」 and 「删除」 stay on one line.
- R1 and R4 are recorded as blocked and are not implemented.

## Capabilities

### New Capabilities

- `layout-r1-contrast`: blocked contrast-token root.
- `layout-r2-truncation-fallback`: truncation tooltip fallback.
- `layout-r4-equal-height`: blocked equal-height root.
- `layout-r5-empty-state`: drawer empty state.
- `layout-admin-users-column-widths`: account-table column widths.

### Modified Capabilities

None.

## Impact

- Frontend only: dashboard layout, content pages, DAM drawers, admin users table.
- No API, schema, or persistence change.
- No browser or DOM measurement is claimed; verification is typecheck and the existing node test suite.
