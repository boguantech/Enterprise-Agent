# Debug Report

## Session 1

### Failure Signal

- Reproduction command: `pnpm exec node --test tests/*static*.test.mjs`
- Original text:

```text
not ok 56 - Assistant page uses controlled POST SSE helper and memory/thread APIs
AssertionError [ERR_ASSERTION]: stream helper should reuse content_token auth
```

- Stable reproduction: yes

### Pinpointing Process

| Which trick used | Result |
| --- | --- |
| Read stack | `frontend/tests/content-pages-static.test.mjs:75` asserts `content_token`; `frontend/src/lib/request/stream.ts` uses `credentials: "include"` and contains no token lookup |

### Hypothesis Record

| Round | Hypothesis | Verification method | Conclusion |
| --- | --- | --- | --- |
| 1 | The static assertion is stale because the Cookie-only contract removed browser token forwarding | Read root/frontend auth contract and current stream helper; current Chromium Cookie replay passed 5/5 | holds |

Excluded items:

- Restoring a browser token or Bearer fallback is excluded by the HttpOnly Cookie contract.

### Fix

- Root cause: test requires an obsolete `content_token` Bearer path.
- Change location: `frontend/tests/content-pages-static.test.mjs:75`.
- Re-run original failing command result: green; `pnpm exec node --test tests/*static.test.mjs` reports `195 passed, 0 failed`.

### Defensive Regression

- Can this bug happen again from elsewhere: yes; all static auth assertions must remain Cookie-only.
- Regression point: `frontend/tests/content-pages-static.test.mjs:75` now checks `credentials: "include"` and rejects token/Bearer usage.

### Exit Status

- [x] Green, return to implementation loop
- [ ] Rolled back, escalate
- [ ] Beyond 3 rounds, escalate

## Session 2026-09-13 lease contract and generated artifacts
- Failure: test_media_script_and_ai.py:123 expected completed=1, actual failed=1; line 168 expected failed, actual running. Stable reproduction with PYTHONPATH=apps/api-dam.
- Pinpoint: old Session double only returns a row on first execute, lacks Workspace/Actor, substitutes a synchronous provider and two-argument tag writer. It cannot represent the new persisted lease contract.
- Rejected changes: TypeError/hasattr compatibility and zero Actor branches were introduced during diagnosis and fully removed. They violate the selected contract. No runtime fallback remains.
- Fix: replace the two obsolete worker doubles with a real isolated SQLite database test: claim/skip active/expire/reclaim/stale-token refusal/atomic completion/tag deduplication. Original file rerun: 3 passed. PostgreSQL concurrency and Compose recovery remain pending.
- Other failures: Content full suite 530 passed, 8 skipped, one generated OpenAPI parity failure (new visual-tags path); frontend 198 passed, one obsolete credential-prefill assertion. Regenerate snapshot and assert empty login fields, then rerun the original suites.
