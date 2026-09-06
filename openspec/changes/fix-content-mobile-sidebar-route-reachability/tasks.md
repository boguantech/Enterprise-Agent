## 1. Acceptance Harness

- [x] 1.1 Change the 390×800 Content-route replay to branch on target-link visibility, click the owning accordion group, and assert visibility before a normal link click.
- [x] 1.2 Preserve all 13 route, application-error, close-on-mobile, and horizontal-overflow assertions without `force`, direct-navigation substitution, mock token, or fixed-delay success logic.

## 2. Targeted Replay

- [x] 2.1 Run the corrected `SHELL-04` real-cookie replay at 390×800; retain trace/screenshot/request evidence and classify whether any remaining failure is harness-side or product-side.
- [x] 2.2 Rerun `SHELL-01` desktop/mobile shell coverage and modify `layout.tsx` only if task 2.1 proves a product-side defect.

## 3. Evidence And Verification

- [x] 3.1 Update ISSUE-33, evidence index, browser playbook, and final regression report with the current verdict and supersession note.
- [x] 3.2 Run targeted static/type/lint checks, `openspec validate fix-content-mobile-sidebar-route-reachability --strict`, and `git diff --check`.
- [x] 3.3 Verify Completeness, Correctness, and Coherence and record whether the change meets archive conditions without archiving or committing.
