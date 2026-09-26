## Context

The stack is one origin plus sidecars: the browser talks only to the frontend, and
the frontend rewrites `/api`, `/uploads` and `/mcp` to content-api. That is why the
public entry is a single TLS vhost in front of the frontend rather than a set of
published API ports — publishing the API directly would break the cookie's origin
and every same-origin rewrite at once.

## Goals / Non-Goals

**Goals:**

- A deployment can be reached over HTTPS by adding one profile and setting two
  variables.
- The first start can never be blocked by a certificate that has not been issued.
- The edge does not undo the streaming fix.
- Boot recovery runs, and interrupted work is reconciled rather than displayed as
  still running.

**Non-Goals:**

- Not an automated ACME client. The HTTP-01 challenge directory is served and the
  challenge root is mounted, which is the deployment's hook for whatever client the
  operator uses; issuing automatically is a separate decision.
- Not a change to the image pipeline's execution model. Generation stays
  synchronous; this only stops an interrupted run from looking alive forever.
- No new permission concept.

## Decisions

### 1. The edge proxies the frontend, not the API

`proxy_pass http://frontend:3000` for everything. Keeping one origin preserves the
session cookie's scope and the existing rewrites, and means the edge only has to
know about one upstream.

### 2. Certificate bootstrap is a one-shot service, not an entrypoint

`edge-certs` runs to completion before `edge` starts and leaves an existing
ACME-issued pair alone. It generates a self-signed pair only when the volume is
empty. The previous configuration's `ssl_certificate /etc/letsencrypt/live/$host/...`
made nginx refuse to start on a fresh host, which also meant the ACME challenge
could never be served — a deadlock. A deployment can now always come up, and
replacing the pair with a real one is a file swap plus a reload.

`openssl` is not in the base alpine image, so the one-shot installs it explicitly
rather than relying on it being there.

### 3. Buffering stays off at every proxied location

`proxy_buffering off` sits in `location /` rather than on a list of streaming
paths. The cost is negligible for JSON and the benefit is that a new streaming
endpoint cannot silently regress — which is exactly how the frontend defect
happened.

The redirect target is `${EDGE_PUBLIC_BASE_URL}` rather than `https://$host`,
because `$host` carries no port: an edge published anywhere other than 443 would
have redirected clients to a port nobody listens on. The template is rendered by
the image's envsubst, which only substitutes variables that exist in the
environment, so nginx's own `$host` / `$request_uri` are untouched.

### 4. The recovery predicate is fixed, not extended

Only the invalid operator is corrected: `is_not("dam")` becomes
`is_distinct_from("dam")`. An earlier revision extracted the predicate into a
helper, added a second helper for image jobs and a startup sweep that failed stale
`processing` rows; all of that was reverted on the operator's instruction. Async
work already has a recovery path (`requeue_stale_running_tasks`), the sync image
paths write their own terminal state in the same request, and the stuck rows seen
during acceptance were caused by interrupted client requests, not by a missing
mechanism.

### 5. The image pipeline is left alone

The cover failure is an environment precondition, not a defect: `content-worker`
runs as uid 10001 and must be able to write into the shared `content-uploads`
volume, while the root-owned API recreates nested directories as root. The
repository already ships the fix as a one-shot service, `content-storage-init`,
whose recursive `chown` is documented in `docker-compose.yml` for this exact path.
`deploy/` and the compose change therefore add the TLS entry only.

## Risks / Trade-offs

- [Risk] `compress: false` plus `proxy_buffering off` increases bytes on the wire.
  → Both are required for the streaming product; neither affects correctness.
- [Risk] The self-signed default could reach production unnoticed. → The bootstrap
  logs which mode it used, and the browser will not trust it, so it cannot pass as
  a real certificate silently.
- [Risk] A self-signed cert pair generated for `localhost` will not match a public
  hostname. → `EDGE_SELF_SIGNED_HOST` sets the CN/SAN; a real deployment should
  mount an issued pair instead, which the bootstrap detects and leaves alone.
- [Risk] A worker-owned write path can still be broken by root-created nested
  directories at any time. → Not solved in code, deliberately: the shipped
  `content-storage-init` service exists for it, and a deployment re-runs it
  whenever the API has created new directories. Making the API write as a
  non-root uid would be the structural fix, and is a separate decision.

## Migration Plan

1. Add `deploy/edge/*` and the two compose services.
2. Pass `APP_URL` through to content-api.
3. Fix the recovery operator.
4. Existing installations: nothing changes unless the `edge` profile is used, and
   `APP_URL` defaults to today's value.
5. Rollback: remove the two services and revert the one operator.

## Open Questions

None.
