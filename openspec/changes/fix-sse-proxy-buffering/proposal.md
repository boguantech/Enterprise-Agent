## Why

Every streaming surface in the product — 选题/图文/脚本生成, 知识问答, AI 助手 — is
server-sent events. Through the frontend origin those events never arrived
incrementally, so the "思考过程" panels and the progressive answer text never
painted: the user saw a spinner and then the whole result at once.

Measured on the acceptance stack, `POST /api/v1/apps/topic-studio/run/stream`:

| path | Content-Encoding | chunks | first chunk |
|---|---|---|---|
| through the frontend origin (`127.0.0.1:3105`) | `gzip` | 6 | **13 531 ms** of a 13 964 ms stream |
| straight to content-api (`127.0.0.1:8101`) | none | 746 | **32 ms** |

`next start` compresses responses by default (`compress: true`), and compression
has to buffer a whole body before it can emit the first byte. The backend's
`X-Accel-Buffering: no` headers were already in place and are irrelevant here:
that is an nginx directive and this topology has no nginx.

## What Changes

- `frontend/next.config.ts` sets `compress: false`, with the measurements and the
  reason in the comment.
- `frontend/tests/settings-wiring-static.test.mjs` gains a guard so the setting
  cannot be dropped again while the studio still streams.

## Capabilities

### New Capabilities

- `sse-proxy-passthrough`: a server-sent event stream reaches the browser
  incrementally through the same-origin frontend, not as one buffered body.

### Modified Capabilities

None.

## Impact

- Frontend only: one Next.js config flag. Transfer size for ordinary pages grows
  (text compresses well); streaming correctness is worth more, and the alternative
  — an allow-list of streaming paths — would rot as soon as a new stream appears.
- The public TLS edge added by `harden-deployment-and-recovery` must not
  reintroduce buffering; its config disables `proxy_buffering` for every proxied
  location for the same reason.
