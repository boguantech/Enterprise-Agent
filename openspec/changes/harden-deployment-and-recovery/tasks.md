## 1. Public TLS Edge

- [x] 1.1 Add `deploy/edge/nginx.conf.template`: one HTTPS vhost proxying `frontend:3000`, `proxy_buffering off` on every proxied location, HSTS and the usual security headers, HTTP→HTTPS redirect to the configured public origin, and the ACME challenge root.
- [x] 1.2 Add `deploy/edge/init-certs.sh`: keep an existing ACME pair, otherwise mint a self-signed pair so the first start cannot be blocked.
- [x] 1.3 Add `edge-certs` (one-shot) and `edge` (profile-gated) services plus the two named volumes to `docker-compose.yml`.
- [x] 1.4 Pass `APP_URL` through to content-api so a public deployment can make the session cookie `Secure`.

## 2. Recovery: one operator, nothing new

- [x] 2.1 Fix `Asset.source_domain.is_not("dam")` → `is_distinct_from("dam")` inside the existing query, with the reason recorded inline.
- [x] 2.2 **Reverted on the operator's instruction**: an earlier revision extracted that predicate into a helper, added an image-job predicate and a startup sweep failing stale `processing` rows, plus a unit test for both. Removed: `main.py` now differs from base by that one operator and its comment. Async work already has a recovery path (`requeue_stale_running_tasks`), and the stuck rows observed during acceptance came from interrupted client requests.

## 3. Edge Verification (acceptance stack, 1440×900 host)

| check | reading |
|---|---|
| certificate bootstrap | `edge-certs` exited 0; self-signed pair written into the `edge-certs` volume |
| container health | `ru-accept-edge-1` healthy |
| HTTP → HTTPS | `301` to `https://127.0.0.1:8443/login` — the port survives, which `https://$host` would have dropped |
| HTTPS page | `GET /login` → **200** |
| HTTPS API through the edge | `GET /api/v1/auth/setup-status` → **200** `{"needs_setup":false}` |
| `/uploads` through the edge | missing file → **404** (reachable, not 502) |
| SSE through the edge | `POST /apps/topic-studio/run/stream` → no `Content-Encoding`, **2228 chunks**, first at **73 ms**, 2503 thinking events |
| Secure cookie | with `APP_URL=https://127.0.0.1:8443`: `Set-Cookie: od_access_token=…; HttpOnly; Max-Age=604800; Path=/; SameSite=lax; **Secure**`, and `/auth/me` with that cookie → 200 |

The Secure-cookie check used a disposable account created through
`POST /api/v1/admin/accounts` over the edge and deleted afterwards; the seven
seeded identities were not used. `APP_URL` was then reverted to its default on the
acceptance stack.

## 4. The Image Cover Failure: environment, not code

The operator asked directly whether the failure was upstream, the polling step, or
the protocol. All three were measured; none of them was the cause.

**Protocol, probed live against the configured upstream (`www.rightapi.ai`,
`gpt-image-2`):**

| step | reading |
|---|---|
| submit | `POST /draw/v1/images/generations` + `async:true` → **200**, top-level `task_id`, `status:"processing"` |
| correct poll path | `GET /v1/tasks/{task_id}` → **200**; `processing` → `in_progress` → terminal |
| wrong poll path | `GET /draw/v1/tasks/{id}` → **404**, so the adapter's default template is the right one |
| terminal payload | **no `status` field at all**: `{"created":…,"data":[{"url":"https://file4.aitohumanize.com/….png"}]}` |
| result fetch | 200, **1 854 824 bytes**, PNG magic `89504e470d0a1a0a` |

The existing adapter handles all of it, including inferring completion from a
non-empty `data` list when the payload omits `status`. Upstream healthy, protocol
matched, polling correct.

**Root cause, measured:** the image domain has two execution channels. poster/brief
run inside `content-api` (uid 0), so they can create `uploads/generated_images/…`;
`article_cover` runs in `content-worker` (uid 10001). Volume state at the time of
the failure:

```
/uploads                   10001:10001
/uploads/generated_images  root:root        ← re-created by the root-owned API
```

`docker-compose.yml` documents this exact failure and ships the remedy: the
`content-storage-init` one-shot service, whose recursive `chown` exists "because
the failure was on the nested `generated_images/article_cover`".

**Reusing that existing service, with no code change:**

| step | reading |
|---|---|
| `content-storage-init` | exits 0; `/uploads/generated_images` and its subdirectories return to `10001:10001` |
| cover job re-run | job `c370b7d5` → **completed**, `image_url=/uploads/generated_images/article_cover/…` |
| its task | `image.article_cover.generate` → **completed** |

Two historical `failed` rows are the same permission error, not upstream timeouts.

**Process note:** the failing probe had called
`POST /api/v1/creations/{id}/cover` — the async enqueue channel — while the product's
own cover panel uses the existing synchronous function. The environment finding
stands, but acceptance is to be driven through the product's existing entry points.
