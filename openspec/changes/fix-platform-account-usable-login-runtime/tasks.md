## 1. Documentation and Contracts

- [x] 1.1 Add this corrective OpenSpec change and document the new user-visible account paths.
- [x] 1.2 Update Content handover/API/platform matrix/ADR with cloud browser runtime and WeChat official API draft/direct semantics.

## 2. Backend and Runtime

- [x] 2.1 Add browser-worker docker runtime configuration for OpenCLI, Chromium/noVNC, and persistent profiles.
- [x] 2.2 Extend executor capabilities/readiness to distinguish usable Xiaohongshu cloud-browser runtime.
- [x] 2.3 Add WeChat official API draft helper, thumb/body image upload, and direct reuse without user-supplied thumb media IDs.
- [x] 2.4 Add platform account duplicate-name business validation while preserving legacy enum compatibility.
- [x] 2.5 Add signed browser-handoff open endpoint, noVNC runtime redirect, and host-access compose defaults.
- [x] 2.6 Align Docker/Next API routing and executor defaults so the real capability probe reaches the active Content API.
- [x] 2.7 Allow the signed browser-handoff open route through auth middleware while retaining token validation and account binding.

## 3. Frontend

- [x] 3.1 Replace Settings platform-account auth-type form with platform-first Xiaohongshu/公众号 setup.
- [x] 3.2 Hide technical fields and legacy create/edit paths while keeping legacy account records readable.
- [x] 3.3 Add user-facing readiness/disabled states for Xiaohongshu runtime and duplicate account names.
- [x] 3.4 Keep the Xiaohongshu setup option visible when runtime readiness is unavailable, with a blocked-save state and actionable status copy.

## 4. Verification

- [x] 4.1 Add/update backend tests for WeChat draft/direct helpers, duplicate names, and Xiaohongshu readiness.
- [x] 4.2 Add/update frontend static tests for removed technical UI paths and platform-derived payloads.
- [x] 4.3 Run OpenSpec validation, targeted backend tests, frontend typecheck/lint/static tests, and available runtime smoke checks.
- [x] 4.4 Verify signed handoff OpenAPI contract and noVNC host access smoke.
- [x] 4.5 Add/update frontend static coverage for visible-but-unavailable Xiaohongshu setup.
- [x] 4.6 Verify the active frontend rewrite and authenticated capability response in the real runtime.
- [x] 4.7 Verify a valid signed handoff redirects to noVNC without an owner cookie, while invalid tokens remain rejected.
