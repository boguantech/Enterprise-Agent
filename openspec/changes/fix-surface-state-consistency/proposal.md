## Why

Several Content surfaces display a state that contradicts the data behind it: the publish center counts a page while paging an unfiltered total, the studio canvas ignores a section refine, the strategy simulation card shows two different statuses, script length cannot be adjusted, topic history pages an empty list, and the Chinese login surface renders English chrome and English backend details.

## What Changes

- Push the publish center platform and content-type filters to `GET /api/v1/publish/jobs`, so the returned total, the "可发布 N 条" count, and the pager "共 M 条" describe the same filtered population.
- Make the studio canvas read joined section text after a section refine, falling back to content/script/body only when no sections exist.
- Give script mode the same 50–5000 target-length input as article mode, keeping the script default at 180.
- Make the strategy simulation badge follow the in-flight review status instead of a stored verdict while a review is pending or running.
- Render the topic history pager and "（第 N 页）" heading only when the history total is greater than zero.
- Translate the login page chrome, including its footer, to Chinese and map the exact English backend details to Chinese in the existing frontend error mapper, without editing backend copy.

## Capabilities

### New Capabilities

- `publish-filter-aware-totals`: Platform and content-type filters are applied by the jobs endpoint, and the publish center counts and pager share that filtered total.
- `studio-canvas-section-text`: The studio canvas reflects refined section text.
- `script-target-length`: Script mode exposes an adjustable target length with the article range and its own default.
- `strategy-simulation-inflight-status`: A simulation card shows one status, and it follows the in-flight review while one is running.
- `topic-history-empty-pager`: Topic history hides its pager and page heading when there is nothing to page.
- `chinese-login-surface`: Login chrome and the mapped backend error details render in Chinese.

### Modified Capabilities

None.

## Impact

- Backend: publishing job list query, service, and route gain `platform` and `content_type` filters. No schema, migration, or copy change.
- Contract: `docs/Content/api-contracts/openapi-schema.json` is regenerated for the new query parameter; the diff is that one parameter and nothing else.
- Frontend: publish center page and `publishApi.listJobs`, studio page, strategy simulation page, login page, and the shared error mapper.
- Tests: a new backend filter test, a static guard test in the neighbouring change, and the acceptance spec that asserted the English login button.
