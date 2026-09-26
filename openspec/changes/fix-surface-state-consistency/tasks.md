## 1. Publish Filter-Aware Totals

- [x] 1.1 Add `platform` and `content_type` filters to the publishing job repository, applied to both the row query and the count query, with a test proving the count shares them.
- [x] 1.2 Thread the filters through `PublishingService.list_jobs` and `GET /api/v1/publish/jobs`.
- [x] 1.3 Send the active platform and type filters from the publish page and stop re-filtering the page client-side.
- [x] 1.4 Regenerate `docs/Content/api-contracts/openapi-schema.json` for the new `platform` query parameter. Verified diff against the previous snapshot: 248 paths both sides, 305 schemas both sides, exactly one differing path entry (`/api/v1/publish/jobs`), and that entry differs only by the added parameter.

## 2. Studio Canvas And Script Length

- [x] 2.1 Make `getCreationText` return joined section text when sections exist, then fall back to content, script, and body.
- [x] 2.2 Render the 50–5000 target-length input in script mode while keeping its default at 180 and leaving article mode unchanged.

## 3. Status, Pager, And Language

- [x] 3.1 Make the strategy simulation badge follow the pending/running review status instead of a stored verdict while a review is in flight.
- [x] 3.2 Render the topic history pager and "（第 N 页）" heading only when the history total is greater than zero.
- [x] 3.3 Translate the login page chrome to Chinese and add exact-string mappings in the shared error mapper ahead of the generic fallback, without editing backend copy.
- [x] 3.4 Translate the login footer, which was the last English chrome string on an otherwise Chinese page.
- [x] 3.5 Update the acceptance spec that asserted the English login button text.

## 4. Verification

- [x] 4.1 `pnpm --dir frontend typecheck`: exits 1 on one pre-existing error in `frontend/tests/round2-rest-capture.spec.ts`, which this change does not touch and which reproduces identically at base `6f9087d`.
- [x] 4.2 `node --test frontend/tests/*.test.mjs`: 225 pass, 0 fail.
- [x] 4.3 `python -m pytest tests` in `apps/api/content`: 409 passed, 6 skipped, 2 failed. Both failures reproduce identically on a clean `6f9087d` checkout (`test_tts_synthesize_route_stays_withdrawn_while_the_application_function_survives` cannot import `app.main` because `StaticFiles(directory="frontend")` is absent outside the image, and `test_c02_receiver_verifies_hmac_and_replays_safe_receipt` fails with `SERVICE_KEY_EXPIRED`). Two further modules are uncollectable in a bare checkout for the same missing-`frontend` reason.
- [x] 4.4 Added `apps/api/content/tests/test_publish_job_filters.py` (6 tests): both filters reach the count query and the page query, absent filters leave the query untouched, blank values are not filters, the service forwards both filters, and the type clauses mirror the page's `getCreationType()` fallbacks.

## 5. Filter-parity evidence

The server filter must not hide a row whose own card shows the selected value. Checked against the full real population (main stack DB, read-only, 7 publishing jobs):

| job | `payload_snapshot.content_type` | `source_app` | `creation.content_type` | card label | server filter match |
|---|---|---|---|---|---|
| a1d77b87 | null | null | article | 图文 | `article` ✅ |
| a7afcfe5 | null | null | article | 图文 | `article` ✅ |
| 7325ce58 | null | null | article | 图文 | `article` ✅ |
| d2d8dd9a | null | null | article | 图文 | `article` ✅ |
| 13ef0dcd | null | null | article | 图文 | `article` ✅ |
| 13a72d03 | null | null | article | 图文 | `article` ✅ |
| 4dfb1e43 | script | demo_chain | script | 脚本 | `script` ✅ |

Platform: all seven rows carry a canonical `source_platform_id` and/or `external_execution.platform`, and the platform clause resolves to the same value the card renders. A row with no platform source anywhere would still render 小红书 by the page's default while the server filter would not match it; that combination does not exist in the population (0 of 7), and the clause is left strict rather than taught the display default.

## 6. Browser acceptance on the isolated stack (2026-09-24)

Same run as `add-web-route-guards` §6 (its Playwright fixture was **reverted afterwards** with the other added
fixtures; the readings below are that run's recorded results). Stack `ru-accept`,
frontend `127.0.0.1:3105`, content-api `127.0.0.1:8101`, both rebuilt from this worktree.

**Publish counts — the UI pager is compared against the API the page itself called**, so the two numbers are checked
against the same workspace and page size:

| filter | API `total` | pager 「共 M 条」 | 「可发布 N 条」 |
|---|---|---|---|
| none | 3 | 3 | 0 |
| 视频号 `wechat_channels` | 0 | **0** | 0 |
| 公众号 `wechat_official_account` | 1 | 1 | 0 |
| 小红书 `xiaohongshu` | 2 | 2 | 0 |

The 视频号 row is the regression: before the fix the pager showed the unfiltered server total while 「可发布」 showed the
filtered subset. Now the two platform filters partition the unfiltered total exactly (1 + 2 = 3). 「可发布」 stays 0 because
all three seeded jobs are execution history (`review_status=delivered`), which is a partition of the same population
rather than a second, contradictory count.

**Login chrome**: `englishChromeFound: []` — none of `Email Address`, `Password`, `Sign In`, `Signing In`,
`Powered by Next.js` remains in the rendered body, and the footer now reads 「基于 Next.js 与 Tailwind CSS 构建，登录会话受保护。」.

**Script target length**: script mode renders `目标字数` with `value=180`, `min=50`, `max=5000` and still renders
「脚本版本」; article mode renders `value=900` and no 「脚本版本」. Both read from `/content/script` and
`/content/article` as `super-admin` on 1440×900.

**Topic history pager**: injected state (`topic-plans` stubbed to `total=0`, because this Workspace holds 12 saved
topics and emptying it would be a write) — the `选题历史（第 N 页）` indicator and the Pager both disappear, and the
「暂无已保存选题」 empty copy stays.

**Not clicked**: the studio canvas after a section refine needs a real refine round (a write), so `studio-canvas-section-text`
rests on the source change and the node suite only.
