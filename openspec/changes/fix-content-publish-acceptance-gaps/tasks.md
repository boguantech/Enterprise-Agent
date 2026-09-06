## 1. Backend Contract And Runtime Readiness

- [x] 1.1 Add optional `scheduled_at` to publishing executor submit schemas and OpenAPI output.
- [x] 1.2 Validate scheduled executor submissions and pass future timestamps to `enqueue_task`.
- [x] 1.3 Add backend tests for immediate, future scheduled, and past scheduled executor submissions.
- [x] 1.4 Rebuild/check the current worktree Content runtime so required platform/executor routes appear in runtime OpenAPI.

## 2. Publish Flow Semantics

- [x] 2.1 Move user-facing review copy away from `DAM` and express the chain as `效果分析 / 提交审核 / 平台发布`.
- [x] 2.2 Make scripts review-only in publish center and remove platform publish configuration from script cards.
- [x] 2.3 Restrict publish history to external execution states and keep duplicate rows job-granular with timing/batch context.
- [x] 2.4 Replace raw review/error JSON evidence with localized summaries and safe references.

## 3. Frontend Interaction And Layout

- [x] 3.1 Add scheduled publish payload support to `publishApi` and the publish-center confirmation flow.
- [x] 3.2 Convert platform account/capability failures into 5-second messages plus stable empty states.
- [x] 3.3 Fix touched-file React hooks lint blockers in content workshop and dashboard layout.
- [x] 3.4 Align Content-domain page headers to the shared 24px/14px pattern.

## 4. Verification

- [x] 4.1 Update/add focused frontend static tests for script review-only behavior, execution-only history, transient errors, and scheduled payload.
- [x] 4.2 Run backend tests covering the scheduled executor contract and route availability.
- [x] 4.3 Run frontend typecheck, targeted lint, and related static tests.
- [x] 4.4 Run browser smoke/acceptance against the current worktree stack and document any real-account blocker.
- [x] 4.5 Run `openspec validate fix-content-publish-acceptance-gaps --strict`.

## 2026-08-28 审计问题 2 分摊收口

- [ ] [问题2][FE-CONTRACT-02] 修复 Publish/Reports 静态合同与拒绝态漂移，保持 `contentApi`、共享 DTO/helper 和既有发布状态机；独立验收：`node --test frontend/tests/content-metrics-wave4-static.test.mjs frontend/tests/publish-manual-metrics-behavior.test.mjs`、`pnpm --dir frontend typecheck`、`pnpm --dir frontend build`、真实 Cookie 桌面/窄屏回放。四态：implemented partial / tested blocked / verified blocked。
