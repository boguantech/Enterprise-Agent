## Context

The register (`docs/playbook/web-surface-issue-register-20260921.md`) already de-duplicates the low-severity findings into five roots. The same Tailwind classes (`truncate`, `line-clamp-*`, missing empty copy, unconstrained table columns) are copied across pages. A per-page patch list would fix the pages named in the register and leave the next page with the same class broken.

Current source was re-read before any edit. The earlier attempt against stale code was discarded.

## Goals / Non-Goals

**Goals:**

- One rule per root, applied wherever the current source still matches that root.
- R2 titles are conditional: only when the rendered string is non-empty, and only on variable text that can overflow.
- #14 keeps a single table minimum width, and the column widths sum to 100% of it.
- R1 and R4 stay unimplemented, with the reason written down.

**Non-Goals:**

- No contrast change. R1 is raw `text-slate-400` / `text-slate-500`, not one token. The decision is to measure first, darken only what is below WCAG AA 4.5:1, and show before/after screenshots before editing.
- No equal-height change. R4 is vision-only and has no DOM measurement.
- No R3 work. It is a different root and was not in scope.
- No browser, screenshot, or DOM measurement claims.

## Decisions

### 1. Fixes are per root, not per page

A root is the shared mechanism. Applying the rule at every current call site of that mechanism fixes the registered pages and the copies the register did not name. A per-page list would have to be rediscovered on the next audit.

### 2. R2 fallback is a native `title`, not a custom tooltip

`title` is already used on the DAM file card and the audit summary. Reusing it avoids a new overlay component and matches the existing hover affordance. The attribute is omitted (`undefined`) when the source string is empty, so a placeholder such as 「暂无正文」 does not advertise a tooltip. Sites that already expose the full string on the element or an ancestor are not given a second title. Static labels that cannot overflow (the brand card's 「Workspace 统一视觉」, settings tab names rendered by `OverflowMarquee`, the settings model select) are not given one.

### 3. R5 empty copy is local to the two drawers

Both drawers already branch on `availableScripts.map` with no zero-length branch. Each gets the same dashed empty line, 「暂无关联的拍摄脚本」, and keeps the existing explanatory sentence above it. No shared empty-state component is introduced for two call sites.

### 4. #14 uses `table-fixed` plus widths that sum to the minimum

The account table had `min-w-[980px]` and no column widths, so the status and action columns collapsed and wrapped character by character. The table is now `table-fixed` at `min-w-[1280px]` with a `colgroup` of 22/12/13/8/11/14/20 (sums to 100). Status and action cells, and every header, are `whitespace-nowrap`. Email and id truncate with a title so the wider action column does not force the uuid to wrap mid-token. The minimum grew because nowrap on 「重置密码」 plus 「删除」 does not fit inside the old 980px budget; the new minimum is the table's own minimum, and the percentages are of that minimum.

## Risks / Trade-offs

- [Risk] A `title` on a short string still shows a tooltip. → Acceptable: the tooltip repeats visible text and only appears on hover. Empty sources are omitted.
- [Risk] `table-fixed` changes how the account email and workspace name share space. → Those two cells truncate with a title instead of wrapping the uuid; the table scrolls horizontally below 1280px, which it already did below 980px.
- [Risk] Raising the minimum width makes the horizontal scrollbar appear sooner. → That is the cost of keeping 「启用中」 and 「删除」 on one line. Widths still sum to the minimum, so there is no leftover or overflow inside the table.
- [Risk] R1 and R4 look unfinished. → They are explicitly blocked in their specs and in tasks.md, so a later reader does not treat silence as done.

## Migration Plan

1. Add the titles, the two empty states, and the column widths.
2. Run `pnpm --dir frontend typecheck` and `node --test frontend/tests/*.test.mjs`.
3. Rollback is a straight revert of the frontend files; there is no data migration.

## Open Questions

None for the implemented roots. R1 still needs a measured contrast pass with before/after screenshots. R4 still needs a DOM measurement before any layout change.
