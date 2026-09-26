## Why

Three separate things made a deployment harder to run than the product warrants.
They surfaced while testing the real generation chain on the acceptance stack.

1. **No public entry, and no TLS anywhere.** Every host-published port in
   `docker-compose.yml` binds `127.0.0.1`, so the stack as shipped cannot be
   reached from outside at all. The only TLS configuration in the tree
   (`docker/content/nginx.conf`) targets the retired single-service topology
   (`upstream openlucid { server app:8000; }`), points `ssl_certificate` at
   `/etc/letsencrypt/live/$host/...` — a path that cannot exist before the first
   successful issuance, so nginx refuses to start and cannot even serve the ACME
   challenge that would fix it — and, critically, buffers `/api/v1/` responses.
   Putting that in front of the current split topology would reintroduce the
   streaming defect fixed in `fix-sse-proxy-buffering`.
2. **A dead recovery step.** `_startup_recovery` filters stuck assets with
   `Asset.source_domain.is_not("dam")`, which renders `IS NOT $1`. Postgres rejects
   `IS NOT` against a value — it accepts only `IS [NOT] NULL/TRUE/FALSE/UNKNOWN` —
   so the step raised `PostgresSyntaxError` on **every boot**. The handler logs the
   exception and continues, so nothing surfaced: assets left half-parsed by a crash
   were never re-queued.
3. **A confusing image failure that was not a code defect.** The article-cover
   path failed with `INTERNAL: [Errno 13] Permission denied:
   'uploads/generated_images/article_cover'`. It is neither an upstream nor a
   protocol problem: poster/brief run inside the root-owned content-api container,
   while the cover path runs in `content-worker` as uid 10001, and directories the
   root-owned API had since re-created were root-owned again. `docker-compose.yml`
   already documents this exact failure and already ships the remedy — the
   `content-storage-init` one-shot service whose `chown -R` exists for precisely
   this nested directory. Running that existing service turned the failing path
   green with no code change. Recorded here because the investigation is the
   evidence that the image pipeline itself is sound.

## What Changes

- Add a public TLS edge for the split topology: `deploy/edge/nginx.conf.template`
  (rendered by the nginx image's envsubst), `deploy/edge/init-certs.sh`, and
  `edge` / `edge-certs` services behind an `edge` profile in `docker-compose.yml`.
- Pass `APP_URL` through the compose file so a deployment can make the session
  cookie `Secure`, which `apps/api/content/app/api/auth.py` derives from that one
  value.
- Fix the recovery predicate to `is_distinct_from`, and state why in the code.

## What Is Deliberately Not Changed

- **No new reaper for stuck image jobs.** An earlier revision of this change added
  a startup sweep that failed `processing` image rows older than 30 minutes. It was
  reverted on the operator's instruction: async image work already has a recovery
  path in `requeue_stale_running_tasks`, and the observed stuck rows came from
  interrupted client requests during acceptance, not from a missing mechanism.
- **No change to the image pipeline.** See the tasks file for the measured root
  cause of the cover failure: the `content-worker` container writes as uid 10001
  into a volume whose nested directories the root-owned API had re-created, and the
  repository already ships the remedy (`content-storage-init`). Running that
  existing service turned the failing path green with no code change.

## Capabilities

### New Capabilities

- `public-tls-edge`: one HTTPS origin in front of the split topology, with a
  certificate bootstrap that cannot block the first start and without re-buffering
  streams.
- `startup-recovery-integrity`: the boot recovery pass actually runs.

### Modified Capabilities

None.

## Impact

- New deployment files under `deploy/edge/`; two new compose services and two new
  named volumes, both inert unless the `edge` profile is requested.
- `apps/api/content/app/main.py` changes by one operator inside the existing
  recovery query.
- No API contract change, no schema change, no migration.
