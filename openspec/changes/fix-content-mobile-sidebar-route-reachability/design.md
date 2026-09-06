## Context

The Dashboard accordion keeps sublinks mounted while collapsed and disables their ancestor with `pointer-events-none`. The 390×800 acceptance loop currently checks `link.count() === 0`; that condition is false for a hidden mounted link, so the harness omits the required accordion click. The resulting Playwright pointer-interception message was recorded as a product defect even though the interaction sequence did not match a user click path.

## Goals / Non-Goals

**Goals:**

- Make the replay decide from user-visible state and exercise both accordion group buttons.
- Preserve normal Playwright actionability checks and capture a product defect if one remains.
- Keep the evidence current, cookie-authenticated, and reproducible at 390×800.

**Non-Goals:**

- No `force` click, direct URL replacement, localStorage authentication, or fixed sleep used as a success mechanism.
- No Dashboard UI change unless the corrected replay still fails.
- No route, label, API, backend, DAM, publishing, or platform behavior changes.

## Decisions

### 1. Visibility is the branch condition

The harness will use `isVisible()` rather than DOM count. A collapsed link must cause a real click on its owning “企业资产” or “创作工具” button, followed by a visible-state assertion before the link click.

### 2. Product code changes are evidence-gated

The first replay changes only the test. If the ordinary click still fails after the group and target link are visibly expanded, the trace becomes evidence for a minimal `layout.tsx` fix. Otherwise ISSUE-33 is closed as a harness defect and product code remains untouched.

### 3. Route and layout assertions remain invariant

All 13 shipped labels and route paths, close-on-mobile behavior, application-error checks, and horizontal-overflow assertions remain in the replay.

## Risks / Trade-offs

- [Risk] CSS transition can make a link technically visible before it is stable. → Use Playwright's visible assertion and ordinary click actionability, without arbitrary sleeps or force.
- [Risk] A test-only correction could hide a real UI problem. → Preserve real group/link clicks and Playwright hit-testing; only the incorrect branch condition changes.
- [Risk] Old evidence rows remain contradictory. → Update the latest matrix records and mark stale rows as superseded rather than reusing them.

## Migration Plan

1. Correct the acceptance branch.
2. Run the focused 390×800 route test with a real cookie against the current Nginx stack.
3. If green, rerun SHELL-01/SHELL-04 and update evidence; if red, retain failure evidence and minimally patch the Dashboard shell.
4. Run static/type/lint/OpenSpec/diff gates and verify the change.

## Open Questions

None. The user authorized the test-first decision and conditional UI fallback.
