# Targeted acceptance replay — 2026-07-18

This evidence only covers `fix-content-workshop-studio-replay-gaps` matrix IDs. All fixtures use the `acceptance-` prefix and Content-only services. No platform draft/send, remote ID, Provider completion, credential, or historical-data rewrite is included.

## Runtime

- Current worktree stack restarted successfully: API `18001`, Nginx `18081`, PostgreSQL `55443`, Oransim `18003`.
- API, PostgreSQL, Oransim and noVNC health checks were healthy after restart.
- `RIGHT_CODES_IMAGE_API_KEY` presence check returned `UNSET`; no value was read or recorded.

## WORK-03 / ISSUE-09

- Fixture: `acceptance-workshop-codex-20260718`, created by the audited `AcceptanceFixtureFactory`.
- Before delete: `GET /api/v1/creations/{creation_id}` returned `200`; `GET /api/v1/publish/jobs/{publishing_job_id}` returned `200` and referenced the same Creation.
- Action: `DELETE /api/v1/creations/{creation_id}` returned `204`.
- API reread: Creation and publishing job both returned `404`.
- Persistence reread: fixture status contained neither `creation` nor `publishing_job` residual IDs.
- Exact cleanup: one attempt, `residual_ids={}`, `unrelated_baseline_unchanged=true`.

## OFFER-07 / ISSUE-10

- Fixture: `acceptance-workshop-offer-20260718`; one disposable Strategy Unit was created through `POST /api/v1/strategy-units` (`201`).
- Read-back: Strategy Unit detail, `review-coverage`, `recommended-knowledge`, and `recommended-assets` all returned `200`; recommendation responses were truthful business empty states with `total=0`.
- Cleanup: Strategy Unit DELETE returned `204`; cache-busted `cache:no-store` detail reread returned `404`.
- Factory cleanup: one attempt, `residual_ids={}`, `unrelated_baseline_unchanged=true`.

## KNOW-03 / ISSUE-13

- Created `acceptance-workshop-knowledge-20260718` through `POST /api/v1/knowledge` (`201`).
- Detail reread returned `200`; workspace list returned `200` and contained the exact ID once.
- DELETE returned `204`; cache-busted detail reread returned `404`, and workspace list contained the exact ID zero times.
- No pre-existing Knowledge item was edited or deleted.

## KOL-02 / ISSUE-14

- Real browser relation form used the existing `acceptance-` KOL profile.
- With fit score `80`, the form rendered `匹配度必须在 0–1 之间` and `aria-invalid=true`.
- A temporary method/URL-only fetch/XHR recorder captured zero requests for the invalid submission; no relation was created.
- Screenshot: `output/playwright/workshop-kol-field-error-after-fix.png`.

## BRAND-01~04 / ISSUE-11 and ISSUE-12

- Created only `acceptance-workshop-brand-20260718-*` disposable Offer/BrandKit facts through public APIs.
- Offer, BrandKit, primary color, title font, PNG Asset upload, and Logo asset link all returned `201`.
- API rereads returned `200`; the Logo file response was `image/png`.
- Brand detail DOM displayed the acceptance voice, one color, one font, an associated Logo, and a loaded image with `naturalWidth=1`.
- Exact reverse cleanup deleted link/color/font/Asset/BrandKit/Offer with `204`; cache-busted Asset/BrandKit/Offer rereads returned `404`.
- Screenshot: `output/playwright/workshop-brand-acceptance.png`.

## STUDIO-01 / ISSUE-16

- Real-cookie browser DOM after restart displayed BrandKit `未配置 · 0` and Memory `当前环节不适用 · 0` for Topic surface.
- DOM contained no raw BrandKit voice, Memory text, or prompt.
- Screenshot: `output/playwright/workshop-studio-topic-after-restart.png`.

## STUDIO-05 / ISSUE-19 and ISSUE-22

- API container runtime presence check: Right Codes key `UNSET`; Provider readiness remains blocked.
- A real browser generation request displayed the stable Chinese `图片服务尚未配置` failure and did not create completed ImageJob/Asset evidence.
- Switching from brief mode to poster mode immediately removed the failure state without reload.
- Screenshot: `output/playwright/workshop-studio-provider-blocked-after-restart.png`.

### Temporary upload continuation / ISSUE-21 and ISSUE-22

- Public API replay created one disposable Offer, `supplemental` upload, `qr` upload, and one permanent Asset.
- Both temporary uploads returned `201` and their URLs returned `200`.
- Attempting temporary-upload deletion with the permanent Asset storage URI returned `400`; the Asset reread remained `200`.
- Exact temporary deletes returned `204`; both file URLs reread as `404`. Permanent Asset/Offer cleanup returned `204` and reread `404`.
- Real browser `setFiles` on a second disposable Offer displayed one upload chip and the accepted-state message. Clicking the chip emitted an exact DELETE containing that upload ID; the chip/message disappeared immediately and the file reread returned `404`.
- Screenshot capture for the chip timed out, but DOM and method/URL evidence were recorded; the earlier Provider-blocked screenshot remains available.

## STUDIO-03 and STUDIO-04 / ISSUE-20

- Created one `acceptance-workshop-script-*` Offer through `POST /api/v1/offers` (`201`) and one structured Script Creation through the existing `POST /api/v1/apps/script-writer/generate` batch path (`201`).
- The existing worker executed the resulting `predict.oransim` TaskRun twice. The unsupported acceptance platform remained a real persisted `failed` TaskRun, and `GET /api/v1/creations/{id}` returned `200` with `prediction_status=failed`.
- After a production frontend rebuild, `/content/script` reread the Creation from the API and displayed `当前渠道暂不支持效果预测`; the DOM did not expose the underlying `Unsupported Oransim platform` text. Screenshot: `output/playwright/workshop-studio-oransim-localized.png`.
- The same disposable Script completed a real browser section PATCH (`200`), API persistence reread, B-roll suggestion POST (`200`), and rating PATCH (`200`). Screenshot: `output/playwright/workshop-studio-advanced-script.png`.
- Browser DELETE returned `204`; cache-busted Creation and Offer rereads returned `404`. Persistence reread reported `offers=0, creations=0, tasks=0` for the run prefix. The Creation lifecycle service now removes entity-owned TaskRuns in the same transaction as publishing jobs before deleting the Creation.
- Sanitized request/ID/cleanup summary: `output/playwright/workshop-studio-blocker-evidence.json`. No cookie, credential, prompt, platform fact, Provider completion, or real-user data is recorded.

## Blockers

- Real Right Codes readiness/completed evidence requires an out-of-band runtime secret; repository `.env` files remain secret-free.
- IDs without a complete disposable request/read-back/browser/cleanup loop remain blocked and are not marked passed.

## Right Codes continuation after out-of-band injection

- The API container reported the runtime key as present without reading or recording its value. The configured model was `gpt-image-2`, the site base was `https://www.right.codes/draw`, and the configured polling bound was 30 attempts at 2-second intervals.
- A read-only nonexistent-task probe reached the site-level task endpoint and was not rejected as unauthorized. This probe did not submit a generation or claim completion.
- Targeted Provider tests passed: `25 passed` across `test_right_codes_image_provider.py` and `test_workshop_studio_replay.py` with the isolated async SQLite test configuration.
- Real STUDIO-05 replay created only an `acceptance-right-codes-*` Offer and submitted through `POST /api/v1/image-jobs/brief`. Right Codes accepted the upstream generation request and returned successful task-query responses throughout the configured bounded polling window.
- The bounded window ended without a completed image. The public API returned `504`; persistence reread returned the same ImageJob as `provider=right_codes_image`, `status=failed`, `retryable=true`, and `RIGHT_CODES_TIMEOUT`. No generated Asset or placeholder completed artifact existed, and ordinary DTO params exposed neither Provider task reference nor credential data.
- Browser DOM displayed the persisted `任务状态：生成失败` state and stable retry copy. Screenshot: `output/playwright/workshop-studio-right-codes-outcome.png`.
- Exact cleanup deleted the disposable ImageJob and Offer; cache-busted rereads returned `404`. Sanitized request/persistence/cleanup evidence: `output/playwright/workshop-studio-right-codes-evidence.json`.
- The earlier `UNSET` and Provider-blocked observations above remain the original pre-injection replay facts. The runtime-secret and STUDIO-05 blockers were resolved by this continuation; Provider completion was not claimed.

## Final regression

- Final current-worktree stack restart completed; API, PostgreSQL, Oransim and noVNC were healthy, and Nginx served the authenticated KOL page with HTTP `200`.
- Content backend: `264 passed, 2 skipped` with the repository's isolated async SQLite test configuration.
- Frontend static suite: `148 passed`; `pnpm -C frontend typecheck` passed.
- Targeted Content lint had zero errors. Full frontend lint remained blocked only by nine pre-existing DAM `no-explicit-any` errors outside this change boundary.
- Host production build reached Next compilation but could not fetch Google Fonts in the restricted network; the restarted Content frontend container completed its production build and served the current pages.

## Post-injection restart verification

- The current worktree compose project was restarted after targeted Provider tests passed. API, PostgreSQL, Oransim, and noVNC returned healthy; Nginx and the production frontend returned to service.
- After restart, the API container still reported the out-of-band Right Codes key as present without exposing its value. Model `gpt-image-2` and the 30-attempt/2-second polling bound remained active.
- One post-restart real replay completed through Right Codes and persisted an existing-path ImageJob plus generated Asset; API rereads returned ImageJob `completed` and Asset `200`. A refine request reused the same Provider/ImageJob lineage and ended at the configured bounded timeout rather than creating a placeholder completion.
- The completion replay exposed no Provider task reference or credential in ordinary DTOs. Its disposable Offer, parent/child ImageJobs, and Asset were removed by exact IDs in teardown.
- After rebuilding the production frontend with the current source, a final single-attempt replay passed in `1.6m`: the real task reached the bounded timeout, persisted `failed/retryable` with no Asset, rendered the browser `任务状态：生成失败` branch, and deleted the exact ImageJob and Offer. Cache-busted rereads returned `404`.
- Final sanitized evidence is `output/playwright/workshop-studio-right-codes-evidence.json`; final browser screenshot is `output/playwright/workshop-studio-right-codes-outcome.png`. Provider completion, timeout, and cleanup are recorded as separate truthful outcomes; no stub or disposable fixture was presented as Provider readiness.
- Post-change checks passed: Provider/backend targeted tests `25 passed`, Studio static tests `8 passed`, frontend typecheck, production frontend build, strict OpenSpec validation, and scoped `git diff --check`.
