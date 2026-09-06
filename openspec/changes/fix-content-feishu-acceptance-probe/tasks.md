## 1. Contract And Runtime Boundary

- [x] 1.1 Add the Feishu acceptance probe proposal/design/spec traceability for `ISSUE-07` and `SET-07`, preserving the existing settings security non-goal and current `/api/v1/*` paths.
- [x] 1.2 Add environment settings and Compose wiring for the channel encryption key, acceptance webhook URL, and configurable Oransim source path; keep tracked examples secret-free.
- [x] 1.3 Implement the `enc:v1:` channel secret helper with runtime decrypt, legacy read compatibility, and safe failure semantics.

## 2. Existing Feishu Path And Seed

- [x] 2.1 Encrypt new/updated `feishu_bot` endpoint values in the existing publishing service and use runtime decryption in channel health and `FeishuBotAdapter` send paths.
- [x] 2.2 Add an idempotent fixed-ID acceptance Feishu seed/status/probe/cleanup script using the acceptance user workspace and no publishing job or TaskRun.
- [x] 2.3 Add backend tests for ciphertext storage, decrypt compatibility, malformed ciphertext, duplicate seed prevention, local HTTP 2xx/body-error probe behavior, and secret redaction.

## 3. Environment And Evidence

- [x] 3.1 Correct/parameterize the Oransim Compose source context and document `C:\Users\24965\Desktop\oransim` versus current worktree API/frontend/Nginx source mounts.
- [x] 3.2 Run backend tests, OpenAPI/contract checks, frontend static/type checks, `openspec validate fix-content-feishu-acceptance-probe --strict`, and `git diff --check` before external probe.
- [x] 3.3 Restart only the source-mounted API/frontend/Nginx containers; record that this is not a full `--build` and preserve default `psycopg2` versus explicit `sqlite+aiosqlite` evidence.
- [x] 3.4 With the real local env URL, run seed/status/probe/status/cleanup/status; retain redacted request, Feishu HTTP/body summary, encrypted DB read-back and exact cleanup evidence.
- [x] 3.5 Update the issue matrix and browser playbook: SET-07 may move from environment-blocked to verified only after the real probe evidence; unrelated failures/blockers remain unchanged.

## 4. Verification

- [x] 4.1 Run affected SET-07 replay and the final full Content regression without altering historical platform facts. The affected replay passed; the final baseline retains one backend failure and two browser failures documented in the matrix/playbook.
- [x] 4.2 Run OpenSpec verify for this change and archive only after task/spec/test/container/evidence completeness is independently audited.
