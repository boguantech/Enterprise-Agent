# publishing-frontend Delta Spec

> 页面 IA、用户可见命名、组件位置与交互主链路以后续 `restructure-content-workshop-and-publish-center` 变更为准；本 spec 只定义执行层相关前端约束。

## ADDED Requirements

### Requirement: Frontend Implementation Handoff Exists Without Code Changes

The change SHALL provide a frontend implementation specification for settings and `/content/publish` without modifying frontend source code in Phase G+.

#### Scenario: Frontend developer can implement from spec

- GIVEN a frontend developer opens the OpenSpec change
- WHEN they read `frontend-spec.md`
- THEN it SHALL identify component locations, endpoints, request parameters, response fields, disabled states, polling rules, drawer layouts, and acceptance checks.

### Requirement: Future Frontend Uses Existing API Helpers

The future frontend implementation SHALL use existing Content API helper discipline.

#### Scenario: API paths remain current `/api/v1/*`

- GIVEN the frontend spec describes platform accounts or publishing executors
- THEN it SHALL reference `/api/v1/platform-accounts` and `/api/v1/publishing-executors/*`
- AND it SHALL NOT use `/api/v1/content/*` as the current runtime path.

#### Scenario: No second publishing workspace

- GIVEN the future UI exposes DAM review, draft save, direct publish, evidence, or content performance
- THEN the spec SHALL place those controls in existing settings and `/content/publish` surfaces
- AND it SHALL NOT introduce a second publishing workbench.

### Requirement: Frontend Respects Draft-First State Semantics

The future frontend SHALL enforce the draft-first business semantics in visible actions.

#### Scenario: Draft cannot sync metrics

- GIVEN external execution status is `draft_saved`
- THEN the spec SHALL hide or disable content-performance sync
- AND it SHALL present the state as waiting for manual/public publish.

#### Scenario: Direct is explicit and permission-gated

- GIVEN a platform account does not allow `direct`
- THEN the spec SHALL not show direct publish as an available primary action.

#### Scenario: WeChat direct is api-token gated

- GIVEN a WeChat Official Account account uses `auth_type=browser_profile`
- THEN the spec SHALL keep that account on the draft-first path
- AND it SHALL NOT show WeChat direct publish for that account even if the platform supports direct in capabilities.

#### Scenario: DAM review is advisory

- GIVEN DAM review status is approved or rejected
- THEN the spec SHALL present the status as review evidence
- AND it SHALL NOT describe DAM approval as automatically confirming the Content publishing job or triggering the external executor.
