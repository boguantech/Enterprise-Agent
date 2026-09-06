# Visual and interaction design

## Component hierarchy

- `offers/page.tsx`
  - `CreateWizardModal`
  - `FileExtractDropzone`
- `knowledge/page.tsx`
  - `FileExtractDropzone`
- `studio-real-pages.tsx`
  - one `StudioCard` control rail with aligned internal sections
  - `ReferenceAssetsPanel` in embedded mode

## Interaction and state

- Offer creation uses `基本信息 -> 智能填充 -> 确认创建`.
- The first step accepts additive text, URL extraction, and file extraction.
- Inference errors remain visible and block creation; no fallback success is introduced.
- The confirmation step writes through the existing idempotent `offersApi.createWithKnowledge` command.
- Provider streaming events remain implementation detail: users see a stable processing state and final selectable knowledge, never raw model logs.
- Knowledge types and coverage actions use one shared Chinese business-label map with safe fallbacks.
- File upload keeps the native input and existing callbacks; only the presentation is shared.
- Image refinement begins as one line, can expand vertically, and keeps the existing refine request and version lineage.
- Strategy creation restores the legacy modal transition. Audience and scenario options come from current offer knowledge; channel choices are detected from that same knowledge corpus.

## Visual system

- Corporate Clean tokens: white surfaces, slate borders, blue focus/active states, restrained violet-blue gradient only for the intelligent primary action.
- Modal: centered, `rounded-2xl`, strong but soft depth, dimmed backdrop, stable header/body/footer hierarchy.
- Upload: full-width 80px dashed rectangle matching the legacy interaction affordance.
- Image rail: one outer card with consistent 16px horizontal alignment and separators instead of stacked independent shadows.

## API boundary

No endpoint or request helper changes. Offer, Knowledge, Asset, and Image calls continue through existing `frontend/src/lib/api/*` modules and `contentApi`.
