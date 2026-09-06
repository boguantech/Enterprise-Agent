## Context

`fix-content-settings-security-replay-gaps` 已完成 `ISSUE-07/SET-07` 的失败状态投影，但其 design 明确不做 credential storage redesign。真实 Feishu webhook URL 本身包含 bot token，不能为了清除环境阻塞而写入 `PublishingChannel.endpoint_url` 明文。现有 `feishu_bot` adapter 已负责 POST、HTTP 状态码和 Feishu body 错误判断，故本 change 只补密文边界和可审计 fixture。

## Goals / Non-Goals

**Goals:**

- 新写入的 Feishu bot endpoint 在数据库中为密文，API/浏览器仍只返回配置 presence 和安全 health 投影。
- API/seed/adapter 对密文 endpoint 统一运行时解密；历史明文 channel 可以继续读取，避免迁移或重写真实历史。
- 用固定 acceptance channel ID 实现 create-or-verify、status、probe 和 exact cleanup；重复 seed 不产生第二个 channel。
- 真实 probe 只发送一条带 `acceptance-` 前缀的消息；不生成 PublishingJob、TaskRun、remote ID 或平台发送事实。
- 记录 `C:\Users\24965\Desktop\oransim` 为真实源码，API/frontend/Nginx 继续使用当前 worktree 源码挂载；测试数据库基线保持显式 `sqlite+aiosqlite`，默认 API 数据库仍按环境使用同步 `psycopg2` 的既有约束记录。

**Non-Goals:**

- 不新增 Feishu approval API、签名校验、审批轮询、消息删除或前端请求层。
- 不迁移或批量重加密历史 channel，不修改真实平台账号、历史 job 或旧自动指标任务。
- 不把 Feishu HTTP 2xx 解释为平台草稿/发送完成；它只证明 acceptance probe 的 webhook 接收成功。

## Decisions

### 1. At-rest encryption is a narrow runtime helper

Use the existing `cryptography` dependency already brought by `python-jose[cryptography]` and a Fernet key derived from `CONTENT_CHANNEL_ENCRYPTION_KEY`, falling back to the existing `SECRET_KEY` for local compatibility. Persist values with an explicit `enc:v1:` prefix. Decryption accepts legacy non-prefixed values as read-only compatibility; all new Feishu channel writes use the encrypted representation.

The helper must never expose plaintext in error messages, logs, seed output, response DTOs or browser evidence. Invalid ciphertext is treated as an unavailable channel, not as a ready channel.

### 2. Reuse the existing send path

`FeishuBotAdapter` obtains the runtime endpoint through the helper. `PublishingService.check_channel_health` uses the same endpoint availability predicate and stores only the existing safe health projection. The seed `probe` action calls health check first, then calls the existing adapter with a small `DeliveryPackage`; it does not create a publishing job.

The probe message title and text both start with `acceptance-`. Any HTTP 2xx response is accepted only when the existing Feishu body parser reports no non-zero `code`/`StatusCode`. No external delete is attempted because Feishu bot messages do not provide a safe generic delete contract here.

### 3. Fixed-ID disposable fixture

The script finds the acceptance user by `ACCEPTANCE_EMAIL`, uses that user’s workspace, and owns one fixed UUID. `seed` creates it if absent, verifies adapter/role/name/workspace if present, and updates only its encrypted endpoint/preset when the same owned row is found. `status` reports IDs, encrypted-at-rest state and configuration presence, never the URL. `cleanup` deletes only the fixed row and proves a subsequent status has zero rows.

### 4. Environment and Compose evidence

The real URL is supplied through ignored `docker/content/.env` as `ACCEPTANCE_FEISHU_WEBHOOK_URL`; tracked examples contain only placeholders. `ORANSIM_SOURCE_DIR` is configurable, with the local value pointing to `C:/Users/24965/Desktop/oransim`; the worktree override remains explicit. Evidence records the source directory separately from container mounts and records the restart command without claiming a full rebuild.

## Risks / Trade-offs

- Existing plaintext channel rows remain plaintext until explicitly updated; this preserves historical behavior but is not a bulk migration. The seed path and new API writes are encrypted.
- Fernet ciphertext is randomized, so idempotence is defined by fixed row identity and decrypted semantic value, not ciphertext equality.
- A real message is an external side effect. The script requires an explicit `probe` action and a non-empty `acceptance-` label; tests use a local HTTP stub and never call Feishu.

## Migration Plan

1. Add the helper, settings, Compose variables and runtime call sites.
2. Add backend regression tests and the disposable seed tool.
3. Validate OpenAPI/static contracts and restart API/frontend/Nginx using current source mounts; do not rebuild through a missing Oransim path.
4. Run `seed`, `status`, `probe`, `status`, `cleanup`, `status` with the real webhook only after local tests pass; preserve redacted evidence.
5. Update SET-07 in the matrix/playbook and run the final full regression and OpenSpec verify.

## Traceability

- `ISSUE-07` → `SET-07` → encrypted acceptance channel, health check and real webhook probe.
- `ISSUE-01/08` → no endpoint/secret in ordinary DTOs, logs or evidence.
- `ISSUE-04/11/13/21/23/24/25/26` → fixed `acceptance-` ownership and exact cleanup discipline; this change does not claim those other IDs pass.
- Environment blocker → real Oransim source `C:\Users\24965\Desktop\oransim`; source-mounted API/frontend/Nginx restart is distinct from a full Compose `--build`.
