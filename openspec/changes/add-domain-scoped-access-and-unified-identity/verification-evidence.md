# Verification Evidence

Change: `add-domain-scoped-access-and-unified-identity`
Target deployment: `reset-unified` stack (single database `unified_platform`, schemas `public` + `dam`)
Executed: 2026-09-14

The `content_feat_submit_adapters` stack was deliberately **not** used: its
database has no `dam` schema, so no DAM assertion can succeed there.

## 1. Migration

Backup taken before the migration (destructive: drops a column):

```
D:/backups/unified_platform_pre_dom1.dump   232301 bytes   PGDMP magic verified
```

`alembic upgrade head` output:

```
INFO  [alembic.runtime.migration] Running upgrade prov1_workspace_authorizations
      -> dom1_domain_scoped_identity, Introduce domain grants and explicit
      non-Content identities.
domain-scoped migration: folding 1 content_enabled=false rows
```

Post-migration state:

| check | result |
| --- | --- |
| `public.alembic_version` | `dom1_domain_scoped_identity` |
| `alembic heads` | single head |
| `users.content_enabled` | column dropped |
| `users.content_role` CHECK | includes `'none'` |
| `workspace_domain_grants` rows | 8 (4 Workspaces × `content`/`dam`) |

## 2. Automated tests

| suite | command | result |
| --- | --- | --- |
| Content | `.venv/Scripts/python.exe -m pytest tests/ -q` | **542 passed, 8 skipped** |
| DAM | `python -m pytest tests/ -q` (in `reset-unified-dam-api-1`) | **66 passed, 2 skipped** |
| Frontend static | `node --test tests/*.test.mjs` | all pass |

New coverage introduced by this change:

- `apps/api/content/tests/test_domain_scoped_access.py` — 9 cases: default
  mapping, precedence (explicit > override > default), `dam_pending` rejection,
  `content_role='none'` denial, unsold-domain fail-closed for every role,
  disabled domain denying even the administrator, and an HTTP-level assertion
  that an unsold-domain request returns **403** (not 401).
- `frontend/tests/admin-domain-access-static.test.mjs` — 4 cases covering the
  three access forms, the conditional Content/DAM role selectors, the
  `dam_role` payload requirement, and the domain-form column.
- The DAM IAM write contract (`409 CONTENT_IAM_AUTHORITY`) is asserted by the
  pre-existing `apps/api-dam/tests/test_security_regressions.py:56-57`.

## 3. Golden Seed acceptance graph

`docker compose exec content-api python -m app.scripts.golden_seed build`,
then `provision`, then `verify` — all three returned:

```json
{"status": "ready", "workspaces": 2, "users": 7, "dam_users": 6,
 "providers": {"text": true, "vision": true, "image": true},
 "task_runs": 0, "system_task_runs": 0,
 "source_business_counts": {...}, "clone_business_counts": {...}}
```

Direct database verification:

```
content.users  = super_admin 1 | workspace_admin 2 | content_user 3 | none 1   (7 total)
dam.users      = 6 rows
dam.workspace_members = 6 rows, dam_pending = 0
distinct dam_role across the five content identities = 5
```

The five Content identities each received a distinct DAM role:

| identity | content_role | dam_role |
| --- | --- | --- |
| super-admin | `super_admin` | `dam_admin` |
| source-admin | `workspace_admin` | `dam_operator` |
| source-user | `content_user` | `dam_downloader` |
| clone-admin | `workspace_admin` | `dam_editor` |
| clone-user | `content_user` | `dam_copywriter` |

Pure-domain boundaries: `golden.content-only@` holds a Content role and has no
`dam.users` row; `golden.dam-only@` has `content_role='none'` and a DAM
projection.

## 4. Real HttpOnly Cookie acceptance

Performed against the live `content-api` on `127.0.0.1:8001` using the real
`/api/v1/auth/signin` endpoint (no token injection).

| step | result |
| --- | --- |
| sign in as `golden.super-admin@golden.internal` | **200**, `od_access_token` HttpOnly cookie issued |
| list accounts with that cookie | **200** |
| create `access=dam` account with `dam_role=dam_editor` | **201** — response `content_role:"none"`, `access:"dam"`, `dam_binding_status:"verified"` |
| Content-side row | `none \| accept.dam-only@acme-corp.com` |
| DAM-side projection (no ETL run) | `dam_editor \| accept.dam-only@acme-corp.com` |
| **sign in as the pure-DAM identity** | **200** — `content_role:"none"`, `dam_actor_id` bound, `dam_binding_enabled:true` |
| pure-DAM identity reading a Content route | **403** (fail-closed, not 401) |
| cross-domain identity reading the same route | **200** |

## 5. Defects found and fixed during verification

1. `dom1_domain_scoped_identity` had `down_revision = "sec2_drop_guest_access"`,
   branching off the middle of the graph instead of extending the deployed head
   `prov1_workspace_authorizations`. Two heads resulted and the deployed
   database could not reach the revision. Fixed by re-pointing `down_revision`.
2. The migration folded `content_enabled=false` rows onto `'none'` **before**
   widening the CHECK constraint, so it failed with a `CheckViolationError`.
   Fixed by reordering.
3. The migration created `workspace_domain_grants` without backfilling existing
   Workspaces. Because the domain gate fails closed, every existing account
   would have been locked out. Fixed by backfilling `content` (enabled) for all
   Workspaces and `dam` from each Workspace's existing DAM binding state.
4. `access='dam'` had no way to carry a DAM role (`default_dam_role('none')`
   returns `None`), so a pure-DAM account silently produced **no** projection.
   Fixed by adding a required `dam_role` to `AccountCreateRequest` plus a
   frontend selector.
5. `authenticate()` still refused a `content_role='none'` identity, so the
   pure-DAM account could not obtain a session at all — contradicting the
   unified-login requirement. Fixed by making authentication domain-neutral and
   leaving Content authorization to the domain gate.
6. `WorkspaceSplitCandidate` still exposed `content_enabled` after the service
   switched to `content_role`, breaking two tests.
7. The seed's per-Workspace "exactly one `content_user`" rule counted the
   pure-Content boundary identity, so `build` failed.
8. `design.md` D7 assigned `dam_admin` to both #1 and #4, which cannot satisfy
   the "five distinct DAM roles" requirement; corrected to three overrides.

## 6. Real browser click-through acceptance

Executed with Playwright 1.60 driving the installed Microsoft Edge
(`channel: 'msedge'`, no browser download) against `http://127.0.0.1:3005`, on
the rebuilt `reset-unified-frontend` image. The Tabbit back end was not used: it
returned exit code `69` (unavailable or ambiguous routing) in compatibility,
persistent, and sandbox-disabled modes, both before and after relaunching the
Browser and confirming its LocalAgent `endpoint.json` existed.

| step | observation |
| --- | --- |
| sign in through the real `/login` form | redirected to `/settings` |
| `/admin/users` renders | 「域形态」column present |
| create modal, set 域访问 = 纯 DAM | Content role selector **hidden**, DAM role selector **shown** |
| fill + submit (DAM 角色 = DAM 编辑) | account appears in the list |
| created row | `browser.dam-only2@acme-corp.com` … `未开通` … `纯 DAM` … `DAM 绑定：verified` |
| create modal, set 域访问 = 纯 Content | Content role selector **back**, DAM role selector **hidden** |

Screenshots (temp): `acc-01-list.png`, `acc-02-dam.png`, `acc-03-filled.png`,
`acc-04-created.png`, `acc-05-content.png`.

The full account list renders the model correctly: pure-DAM identities show
`未开通` / `纯 DAM`, the pure-Content identity shows `Content 用户` /
`纯 Content`, and cross-domain identities show their Content role plus `跨域`
and their DAM binding status.

### Defect found by the browser acceptance and fixed

The first browser run showed `golden.dam-only@` and `accept.dam-only@` as
**`Content 用户`** in the Content 权限 column. Their `content_role` is `none`,
which is not an option of the inline role `<select>`, so the browser silently
fell back to the first entry and **misrepresented a pure-DAM account as a
Content account**. Fixed in `admin/users/page.tsx` by rendering `none` as a
non-interactive `未开通` badge instead of a select, plus a guard explanation.
Covered by a new frontend static assertion, re-verified in the browser (second
run above shows `未开通`), and the frontend image rebuilt.

