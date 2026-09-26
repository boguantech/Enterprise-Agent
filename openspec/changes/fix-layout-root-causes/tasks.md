## 1. R2 Truncation Fallback

- [x] 1.1 Re-read current `truncate` / `line-clamp` call sites and add a conditional `title` only where variable text can overflow and no ancestor already exposes the full string.
- [x] 1.2 Confirm the sidebar workspace name, publish-card title (summarize + line-clamp), and offers-drawer filename now expose the full source string.
- [x] 1.3 Applied the spec's "static labels MUST NOT gain a title" clause to three call sites that had picked one up: the four `OverviewCapabilityRow` labels and details on the offer overview (all call sites pass string literals), and the brand-kit colour role label, which resolves through a closed role map. The colour-value `<span title={value}>` next to it stays, because `value` is the saved hex string.

## 2. R5 Drawer Empty State

- [x] 2.1 Confirm `/dam` and `/dam/videos` render the scripts tab with no zero-item branch.
- [x] 2.2 Add 「暂无关联的拍摄脚本」 when `availableScripts` is empty.

## 3. #14 Account Table Columns

- [x] 3.1 Give the account table a `colgroup` whose widths sum to the table minimum, and keep status text and the delete action on one line.
- [x] 3.2 Found while reviewing the screenshots: the minimum was set too high. At 1440×900 the table's container measures **1118px** while the table was **1280px**, so 162px — the whole 操作 column — was clipped at the right edge and 「重置密码」/「删除」 needed a horizontal scroll. Lowered to `min-w-[1120px]` with the percentages rebalanced; the table now measures 1120px against the same 1118px container and the actions are on screen.

## 3b. R2 — An authored placeholder that does not fit

- [x] 3b.1 Measured on `/content/image`: the collapsed 「图片描述」 field had `rows=1`, `scrollHeight=76px` and `clientHeight=38px`, so only the first line of its placeholder was readable and the rest was cut by the bottom border. The field now rests at `rows=3`; re-measured `scrollHeight=76` vs `clientHeight=76`.
- [x] 3b.2 The first attempt shortened the placeholder to one line — and `frontend/tests/phase2-generation-static.test.mjs` correctly failed it, because the studio's placeholders must be **derived from context**, not hardcoded copy (`placeholder={imageBriefPlaceholder}`). The derived sentence needs three lines at this rail's width, so the field was resized instead of the copy: the product rule wins, the clipping still goes.
- [x] 3b.3 The audit that caught this is not kept as a fixture: the measurement spec was **reverted** with the other added fixtures. What it taught is recorded here — a field may scroll a long *value* the user typed, but never its own *placeholder*; the first version of the audit skipped anything with `overflow-y: auto` (exactly what a compact textarea has) and therefore reported 0 fields on all nine routes while the defect was on screen.

## 4. Blocked Roots

- [ ] 4.1 R1 contrast. **Measured, still not implemented.** The register's claim was vision-only; it is now backed by computed WCAG ratios. `text-slate-400` resolves to `lab(65.53 -2.25 -14.51)` and measures **2.51–2.63:1** on white, `text-amber-500` **2.13:1**, `text-slate-500` **4.35:1** — all under the 4.5:1 normal-text threshold, on 9–12px text. Sample volume is worst on `/content/image` (51 samples across 8 groups). No class was changed: darkening is a design-token decision that needs before/after screenshots, and the operator deferred it.
- [ ] 4.2 R4 equal-height stretch. **Measured, still not implemented.** Reproducible as a number on exactly one route: `/content` has **475px of trailing empty space inside a 1018px grid item**. Every other measured route reports 0 such items. No stretch class was changed, per the same deferral.

## 5. Verification

- [x] 5.1 Run `pnpm --dir frontend typecheck` and `node --test frontend/tests/*.test.mjs` from the worktree.
- [x] 5.2 Typecheck exits 1 on one pre-existing error in `frontend/tests/round2-rest-capture.spec.ts`; the file is untouched here and the identical error reproduces at base `6f9087d`.
- [x] 5.3 `node --test frontend/tests/*.test.mjs`: 225 pass, 0 fail.
- [x] 5.4 R2 and R5 are verified by the source diff plus the node suite. The column widths were also measured on the running stack before the measurement fixture was reverted: at 1440×900 the table container is 1118px, the table used to be 1280px and is now 1120px, every header cell and the 状态/删除 labels measured one line, and page-level horizontal overflow measured 0.
- [x] 5.5 Measured on 1440×900 against the isolated stack: `statusTextLines=1` (register D1 measured 3 rects at a 73px column), `deleteTextLines=1` (D2 measured 2 rects on a 43.4×50px button, now 50×34), every `thead th` at 1 line including 「CONTENT 权限」 (D3 measured 2), and `horizontalOverflow=0`.
- [x] 5.6 R1 and R4 were measured rather than merely deferred (the measurement fixture has since been reverted; the readings stand): WCAG contrast ratios and per-item trailing space on 9 routes at 1440×900, see §4. Both roots stay unimplemented by decision.
- [x] 5.7 The same run audited layout integrity: horizontal overflow 0, unintended clipping 0, and squeezed controls 0 on all 9 routes — which is what a screenshot review would have been used for, and this harness reads images one file at a time.
