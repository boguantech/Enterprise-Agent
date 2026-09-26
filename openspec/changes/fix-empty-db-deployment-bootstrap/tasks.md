## 1. Bootstrap Grant

- [x] 1.1 Sell the Content domain for the Workspace created by first-run setup, through the existing `upsert_domain_grant` helper, inside the same commit.
- [x] 1.2 Leave DAM unsold, because `dam_access_granted` also requires a verified binding.
- [x] 1.3 Added `apps/api/content/tests/test_first_run_bootstrap.py` (2 tests): the grant call carries the new workspace id and the new admin as actor, it happens before the commit, and no DAM grant is written.

## 2. Session Model

- [x] 2.1 `POST /auth/setup` returns `content_access_enabled` computed from the new grant.
- [x] 2.2 `POST /auth/signin` returns the same field, so the landing rule no longer reads a defaulted `false`.

## 3. Chrome Resilience

- [x] 3.1 Wrap the dashboard's workspace-list read so its failure degrades the switcher instead of reaching the identity catch that redirects to `/login`.
- [x] 3.2 Fall back to `me.workspace_id` for the current workspace when the list is unavailable, so per-workspace scoping still has a value.

## 4. Empty-Database Deployment Test

- [x] 4.1 Ran a second Compose project `ru-prodtest` on a **fresh Postgres volume**, separate ports, reusing the images built from this worktree.
- [x] 4.2 Proved the schema bootstraps from nothing: `alembic upgrade head` for Content on an empty database creates 47 tables and lands on the single head `dom1_domain_scoped_identity`; `dam-migrate` applies DAM revisions 001-012.
- [x] 4.3 Verified the pre-fix dead end before changing code: setup 200, then `GET /workspaces` 403, then a browser redirect to `/login` with `needs_setup` already false.
- [x] 4.4 Drove the real first-run form through the browser and recorded: `needs_setup` true, the create-admin copy, setup 200 with `content_access_enabled: true`, landing on `/content` with no refusal, the account console and settings panel rendering, and one Workspace listed. The Playwright fixture used for it was **reverted afterwards** with the other added fixtures; the readings below are that run's results.

### Reproducing the empty-DB run

Content migrations have **no Compose service** (only `dam-migrate` exists), so the
operator must run them explicitly. The run used a second Compose project
`ru-prodtest` on a fresh volume with an override that only re-pointed host ports and
reused the images built from this worktree (postgres `56545`, content-api `8105`,
frontend `3107`); the override and the fixture were both reverted afterwards, so the
steps below are the recorded procedure rather than a kept script.

```powershell
# 1. fresh volume
docker compose -p ru-prodtest -f docker-compose.yml -f <port-override>.yml down -v
docker compose -p ru-prodtest -f docker-compose.yml -f <port-override>.yml up -d postgres minio

# 2. schema, in order: Content first, then DAM
docker compose -p ru-prodtest -f docker-compose.yml -f <port-override>.yml run --rm --no-deps -T content-api alembic upgrade head
docker compose -p ru-prodtest -f docker-compose.yml -f <port-override>.yml run --rm --no-deps -T dam-migrate

# 3. the rest of the stack
docker compose -p ru-prodtest -f docker-compose.yml -f <port-override>.yml up -d

# 4. drive the first-run form on the acceptance frontend
$env:ACCEPTANCE_BASE_URL = "http://127.0.0.1:3107"
```

### Empty-DB run after the fix

| step | reading |
|---|---|
| fresh volume | 0 public tables, 0 workspaces, 0 grants, `{"needs_setup":true}` |
| Content migrations | 47 tables, head `dom1_domain_scoped_identity` |
| DAM migrations | 001 → 012 |
| `POST /api/v1/auth/setup` | 200, `content_role=super_admin`, `content_access_enabled=true`, `is_global_admin=true`, `workspace_id` set |
| landing after setup | `/content`, 0 refusals |
| `/admin/users` | renders, 428 chars |
| `/settings` | renders, 190 chars |
| `GET /api/v1/workspaces` | 200, total 1 |
| artifacts | `output/screenshots/2026-09-24-deploy/` |

### Public reachability, stated honestly

**Not tested, and deliberately not changed.** Every host-published port in
`docker-compose.yml` binds `127.0.0.1` (`frontend` `3005`, `content-api` `8001`,
`dam-api` `8002`, `oransim`, `pi-runtime`), so the stack is loopback-only as
shipped; only `postgres` is parameterised, via `LOCAL_BIND_ADDRESS`. Exposing it
publicly is an operator decision with external consequences, so this change only
records what it requires: rebind the frontend port (and only the frontend — the
API and DAM services are reached through the same-origin rewrite), set
`APP_URL` to the public https origin so the session cookie is issued `Secure`
(`auth.py` derives that flag from `APP_URL`), and terminate TLS in front of the
frontend. No host-header, CORS, or absolute-URL change was needed for the
same-origin proxy to work on a non-localhost host, but that was not exercised.

## 5. Verification

- [x] 5.1 `apps/api/content` pytest: `412 passed, 6 skipped, 1 failed`. The single failure (`test_c02_receiver_verifies_hmac_and_replays_safe_receipt`, `SERVICE_KEY_EXPIRED`) reproduces identically on a clean `6f9087d` checkout.
- [x] 5.2 `node --test frontend/tests/*.test.mjs`: 225 passed, 0 failed.
- [x] 5.3 `pnpm --dir frontend typecheck`: only the pre-existing `round2-rest-capture.spec.ts` error.
- [x] 5.4 Re-ran the browser suites that existed at the time against the refreshed acceptance stack: 26 passed, 0 failed. Those suites were later reverted with the other added fixtures.
- [x] 5.5 `ru-prodtest` was torn down with `down -v` after the run; its ports and volumes are released and the acceptance stack `ru-accept` keeps running on the new images.
