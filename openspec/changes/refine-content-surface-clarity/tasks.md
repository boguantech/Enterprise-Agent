## 1. Documentation and test seams

- [x] 1.1 Audit Coverage, Asset slices, metrics catalog, Creation types and Image settings against current code and docs.
- [x] 1.2 Confirm the actionable preparation-state design and public API/DOM/browser TDD seams.
- [x] 1.3 Update Content handover, feature inventory, user guide and browser acceptance wording before code.

## 2. Offer clarity

- [x] 2.1 RED: non-video asset rows expose no slice action and video rows expose the localized basic-segment action.
- [x] 2.2 GREEN: conditionally render the existing slices flow without adding backend capability or client paths.
- [x] 2.3 RED/GREEN: replace mechanical Coverage cards with the compact actionable preparation state.

## 3. Reports and semantic labels

- [x] 3.1 RED/GREEN: add the reusable grouped date-range field and preserve report request parameters.
- [x] 3.2 RED/GREEN: reuse the existing metrics catalog and prevent raw metric keys from rendering.
- [x] 3.3 RED/GREEN: centralize Creation content-type labels and use them in Strategy Simulation.

## 4. Image Studio and verification

- [x] 4.1 RED/GREEN: remove the read-only Image Studio advanced-settings section and obsolete assertions.
- [x] 4.2 Run frontend static/typecheck/build and any affected backend contract tests.
- [x] 4.3 Rebuild the current frontend/Nginx containers and replay all four routes at desktop and narrow widths with real cookie authentication.
- [x] 4.4 Update the browser acceptance table and change evidence, preserving the basic-video limitation.

## 5. Workbench redundancy and flat Strategy lists

- [x] 5.1 RED/GREEN: remove duplicate review-batch selection, scope the control rail to the active Workbench view, and delete compatibility-flow filler copy without changing submit APIs.
- [x] 5.2 RED/GREEN: label the existing review prediction as content-level and add only the existing Strategy Simulation navigation entry.
- [x] 5.3 RED/GREEN: flatten the four Strategy association groups and rows while preserving add/remove actions and empty states.
- [x] 5.4 RED/GREEN: fix the centralized script empty-result sentence and Offer name placeholder regression.
- [ ] 5.5 Run targeted/full frontend tests, typecheck and build; rebuild frontend/Nginx and replay Workbench plus Offer Strategy at desktop and narrow widths.
- [ ] 5.6 Update browser acceptance and verification evidence, then run strict OpenSpec validation.

## 2026-08-28 审计问题 2 分摊收口

- [ ] [问题2][FE-CONTRACT-02] 收口 Surface clarity 受影响静态合同与窄屏回放，复用现有组件/API；独立验收：`node --test frontend/tests/content-surface-clarity-static.test.mjs`、`pnpm --dir frontend typecheck`、`pnpm --dir frontend build`、桌面/窄屏 Offer/Workbench 回放。四态：implemented partial / tested blocked / verified blocked。
