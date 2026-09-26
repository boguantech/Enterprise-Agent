## Context

The register listed this as its highest non-permission defect and located the fix
in the frontend, not the backend: the API already streams correctly and already
sets `X-Accel-Buffering: no`, but that header is an nginx instruction and the
split topology serves the frontend straight from `next start`, so nothing honoured
it. The buffering was introduced by the proxy layer that does exist: Next.js.

## Goals / Non-Goals

**Goals:**

- A stream reads through the frontend origin the same way it reads from the API:
  many small chunks, first byte in tens of milliseconds.
- The setting cannot silently regress: the studio must not keep streaming while
  the origin buffers.

**Non-Goals:**

- No change to the backend stream endpoints; they were already correct.
- No per-path compression allow-list. Next exposes one global flag, and a path
  list would need updating for every new stream.
- Not a claim about throughput. Disabling compression trades bandwidth for
  latency-to-first-byte; the product's surfaces are all interactive.

## Decisions

### 1. Disable compression at the origin

`compress: false` in `next.config.ts`. This is the register's own recommendation
and the only lever Next offers. Ordinary HTML/serialized payloads lose gzip;
streaming gains incrementality, which is the entire feature.

### 2. The evidence is measured, not asserted by a kept fixture

The chunk timings in the tasks file were taken with throwaway probes against the
running stack (the proxy before, the proxy after, and the TLS edge), because a live
streaming assertion needs a running stack and a real model call. Those probes were
removed after the readings were recorded, on the operator's instruction that the
added acceptance fixtures and probes be reverted. The permanent guard is the static
one: the studio still streams *and* the origin disables compression, so dropping
either half fails `node --test`.

## Risks / Trade-offs

- [Risk] Regression through a future reverse proxy. → The TLS edge added by
  `harden-deployment-and-recovery` sets `proxy_buffering off` for every proxied
  location, and its header comment states why.
- [Risk] Larger responses to cache/CDN layers. → The deployment publishes one
  origin; static assets are served by Next itself and were never the streaming
  path.

## Migration Plan

1. Set the flag.
2. Add the static guard.
3. Rebuild the frontend image; no data or API change, rollback is reverting the
   flag.

## Open Questions

None.
