## Why

`ISSUE-33 / SHELL-04` was reported as a 390×800 product failure, but the current replay locates collapsed links by DOM count. Because collapsed accordion links remain mounted under `pointer-events-none`, the harness skips the required “创作工具” click and then attempts to click a hidden link. The acceptance result must distinguish a harness visibility bug from a real Dashboard interaction defect before changing product UI.

## What Changes

- Make the mobile Content-route replay branch on link visibility, explicitly click the owning accordion group, and wait for the target link to become visible before a normal user click.
- Keep `force` clicks, direct route substitution, localStorage token setup, and timing-only workarounds forbidden.
- Rerun `SHELL-01` and `SHELL-04` with a real cookie at desktop and 390×800; modify the Dashboard shell only if the corrected replay still proves a product-side pointer interception.
- Update the acceptance issue/evidence/playbook/final verify records with the current replay and supersede the earlier misdiagnosis.

## Capabilities

### New Capabilities

- `content-mobile-sidebar-route-reachability`: Correctly proves that all 13 shipped Content routes are reachable by real sidebar clicks across accordion groups at 390×800 without horizontal overflow.

### Modified Capabilities

None.

## Impact

- Primary implementation: `frontend/tests/content-reachable-acceptance.spec.ts`.
- Conditional product scope only after a corrected replay failure: `frontend/src/app/(dashboard)/layout.tsx`.
- Acceptance records: `content-full-surface-real-replay-acceptance` issue/evidence/final verify documents and `docs/playbook/browser-click-acceptance.md`.
- No backend, API, ORM, DAM, platform-account, publishing, navigation-label, or request-layer changes.
