# Visual and interaction design

## Component hierarchy

- `components/ui/native-select.tsx`
  - shadcn default native-select surface shared by all existing `<select>` workflows
- `content/_components/studio-real-pages.tsx`
  - offer-name creative placeholder
  - shared select styling without changing controlled values
- `content/strategy-simulations/page.tsx`
  - simplified title block
  - existing filters and simulation actions retained
- `content/brands/page.tsx`
  - shared enterprise-asset page origin and spacing rhythm

## UI states

- GIVEN a selected offer, WHEN Topic or Script Studio renders its instruction field, THEN the placeholder names the offer and does not expose a clipped description.
- GIVEN Strategy Simulations, WHEN the page loads, THEN the title begins at the common content origin with no back affordance or redundant footer notice.
- GIVEN any migrated dropdown, WHEN focused, disabled, or invalid, THEN it uses the same shadcn border, ring, icon, height, and disabled treatment.
- GIVEN any single-value dropdown, WHEN its option picker opens in a supporting browser, THEN the popup uses the shared popover surface, rounded option rows, slate text, and restrained brand-blue selected state instead of the operating-system blue list.
- GIVEN a browser without customizable-select support, WHEN the same dropdown renders, THEN the existing native behavior remains functional with the shared closed-control styling.
- GIVEN a customizable dropdown near the viewport edge, WHEN it opens, THEN the picker remains anchored below the control instead of flipping above it.
- GIVEN a picker with several options, WHEN it renders, THEN each option uses a compact approximately 36px row with minimal inter-row spacing.
- GIVEN the picker content exceeds its maximum height, WHEN the user scrolls, THEN wheel, trackpad, touch, and keyboard scrolling remain available while the visual scrollbar is hidden.
- GIVEN a dropdown prompt such as “选择商品” or “请选择达人”, WHEN the option list opens, THEN the prompt remains a non-selectable initial state and is omitted from the available choices.
- GIVEN an empty value with real business meaning such as “全部商品”, “不限渠道”, or “未指定目标”, WHEN the option list opens, THEN it remains selectable so existing filtering and clearing behavior is preserved.
- GIVEN interface microcopy, WHEN rendered, THEN decorative terminal Chinese full stops are omitted; prompt payloads and authored content remain untouched.

## Aesthetics

- Corporate Clean: white surfaces, slate borders, restrained blue focus rings, `rounded-lg`/`rounded-xl` controls, and subtle `shadow-sm` depth.
- Page origin follows the same max-width container and minimal horizontal padding used by Product/Service and Knowledge pages.
- Motion remains functional: short color/ring transitions only, with no new decorative animation.
- The global picker uses `--popover`, `--border`, `--primary`, and `--accent` tokens so light and dark themes stay aligned without page-specific colors.
- The picker stays below its anchor, caps its height to protect the viewport, and uses dense rows to prioritize information density.

## API boundary

All existing `/api/v1/*` calls, SWR keys, controlled field values, and submit payloads remain unchanged.
Dropdown placeholder governance changes option affordances only; it does not change controlled defaults, empty-string values, or API serialization.
