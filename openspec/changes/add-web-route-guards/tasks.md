## 1. Shared decision

- [x] 1.1 Add `guardedAreaForPath` and `canOpenArea` using `content_access_enabled`, `content_role`, `is_global_admin`, and `dam_binding_enabled`.
- [x] 1.2 Add a full-page refusal whose copy names Content access, DAM binding, or admin role, and never tells the reader to assign a role for a domain that was not granted.
- [x] 1.3 Keep the retired enablement column and the deprecated `is_admin` flag out of every guard, so the predicates match the sidebar exactly.

## 2. Call sites

- [x] 2.1 Refuse the four areas from the dashboard layout before children render.
- [x] 2.2 Keep the account-console check, now on role, with a comment explaining why the shared layer cannot own it.
- [x] 2.3 Derive the settings tab so a removed initial tab falls back to the first visible one.
- [x] 2.4 Render "暂时无法确认" when a domain grant is absent or the request failed.

## 3. Landing and refusal action

- [x] 3.1 Add `firstOpenableArea` and `landingPathFor` to `route-access.ts` so the guard, the refusal, and the landing share one predicate.
- [x] 3.2 Route sign-in by session instead of the fixed `/settings`, using the `MeResponse` the sign-in call already returns.
- [x] 3.3 Point the refusal action at the first area the visitor can open and label it with that area.

## 4. Verification

- [x] 4.1 `pnpm --dir frontend typecheck`: the worktree's own sources typecheck. The command exits 1 on one pre-existing error in `frontend/tests/round2-rest-capture.spec.ts` (`CSSStyleDeclaration.lineClamp`); the file is untouched by this change and the identical error reproduces at base `6f9087d`.
- [x] 4.2 `node --test frontend/tests/*.test.mjs`: 225 pass, 0 fail.
- [x] 4.3 Added `frontend/tests/route-access-guards-static.test.mjs` (9 tests) freezing the predicate/`layout.tsx` parity, the layout call site, the role gate on the account console, the refusal copy, the derived settings tab, the unconfirmed grant state, the session-based landing, and the absence of English login chrome.

## 5. Session facts this change relies on

Measured on the isolated acceptance stack with the seven stored identities
(`output/census/identities/*.json`, read-only `/api/v1/auth/me`):

| identity | `content_role` | `is_global_admin` | `content_access_enabled` | `dam_binding_enabled` |
|---|---|---|---|---|
| super-admin | super_admin | **true** | true | true |
| source-admin | workspace_admin | false | true | true |
| source-user | content_user | false | true | false |
| clone-admin | workspace_admin | false | true | true |
| clone-user | content_user | false | true | true |
| content-only | content_user | false | true | false |
| dam-only | none | false | **false** | true |

- Only `super-admin` is a global admin, so only it reaches `/settings`. Six of seven accounts land elsewhere, which is what `landingPathFor` exists for.
- Backend confirmation that `/settings` is global-admin-only: `apps/api/content/app/api/setting.py` puts `require_global_admin_user` on every route except `/mcp-tokens`, which uses `require_admin_user`.

## 6. Browser acceptance on the isolated stack (2026-09-24)

Stack `ru-accept`: frontend `127.0.0.1:3105`, content-api `127.0.0.1:8101`; both images rebuilt from this worktree
(`docker compose -p ru-accept ... build frontend content-api`, then `up -d --no-deps`). The database was not touched.
The Playwright acceptance fixture used for these readings was **reverted afterwards**, on the operator's instruction that
the added acceptance fixtures and probes be removed; the readings below are the recorded results of that run, and the
permanent guard is the static test `frontend/tests/route-access-guards-static.test.mjs`, which stays.

| case | DOM result |
|---|---|
| `dam-only` → `/content` | refusal 「当前账号未开通 Content 内容生产」, action 前往素材中台, lands `/dam`, 0 refusals, 0 denied controls |
| `content-only` → `/dam` | refusal 「当前账号没有 DAM 绑定」, action 前往内容工坊, lands `/content`, 0 denied controls |
| `source-user` → `/dam` | refusal 「当前账号没有 DAM 绑定」, action 前往内容工坊 |
| `content-only` / `source-user` → `/admin/users` | refusal 「当前账号不是管理员」, action 前往内容工坊 |
| `source-admin` / `clone-admin` / `source-user` → `/settings` | refusal 「当前账号不是全局管理员」, action 前往内容工坊 |
| `super-admin` → `/content`, `/dam`, `/admin/users` | rendered, 0 refusals |
| `source-admin` → `/admin/users` | rendered, 0 refusals (a `workspace_admin` keeps the console) |
| `content-only` / `source-user` → `/content` | rendered, 0 refusals |
| `super-admin` → `/settings` | tabs 「API 凭证」+「单场景覆盖」 visible, panel 279 chars — not the blank panel of register D1 |
| injected non-global-admin signs in | lands `/content`, 0 refusals |

The same fixture also covers the neighbouring changes on the same stack: `script-target-length` (script mode
`目标字数=180`, min 50 / max 5000, with 脚本版本 still rendered; article mode keeps 900 and has no 脚本版本),
`topic-history-empty-pager` (injected `total=0`: neither the page indicator nor the pager renders, and the empty copy
stays), `publish-filter-aware-totals`, `layout-admin-users-column-widths`, and `layout-r5-empty-state`. See
`docs/playbook/browser-click-acceptance.md` §2026-09-24 for the full table.

Not clicked, and not claimed as passing: the studio canvas after a section refine and the strategy-simulation
in-flight badge both need a real writing round (a refine, a simulation), so those two rest on source and static
checks only.

Injected-state note: the sign-in case stubs `POST /auth/signin` **and** `GET /auth/me`. Without the second stub the
layout's real `/auth/me` returns 401 and `lib/request/core.ts` bounces the browser to `/login`, which masks the landing
rule. This case proves the client-side landing decision only; it is not evidence about backend authentication.
