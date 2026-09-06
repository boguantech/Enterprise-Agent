# Wave 4 frontend closure evidence (2026-08-30)

## Scope

- Owner: `close-content-canonical-audit-failures` 7.1/7.2 frontend portion and `implement-content-lightgbm-persona-routes` 3.5.
- Production boundary: reuse `contentApi` and `frontend/src/lib/api/*`; Settings reads use SWR. No request-core, backend DTO, ORM, state-machine, page-local client/store/fallback or second build path changes.
- Product surface: Settings exposes only `快速仿真`, `人格仿真`, Persona switch, server `effective/source`, restore inheritance and stable 401/403 business states. Reports and Publish expose Chinese business metrics only.

## Pre-fix baseline

The 2026-08-29 independent audit is the current signing baseline until this file records a fresh rerun:

| Gate | State | Evidence / blocker |
| --- | --- | --- |
| `pnpm --dir frontend build` | `tested=blocked` | Turbopack inferred `frontend/src/app` as workspace root and could not resolve `next/package.json`. |
| Full frontend static contracts | `tested=blocked` | 178/193 passed; 15 failed. |
| Content browser entry | `verified=blocked` | Content Nginx was not running and host port 18081 was unreachable. |
| Settings business semantics | `implemented=partial` | Must be reread against current source and rerun for both allowed and stable 401/403 states. |
| LightGBM task 3.5 | `implemented=partial`, `verified=blocked` | Current Settings UI and real-cookie browser evidence have not yet been signed on this worktree. |

Tasks 7.1, 7.2 and 3.5 remain unchecked. Historical browser or build evidence is non-signing context.

## Required fresh run

1. Run the full 193 static-contract collection, typecheck, production build, target lint, both UI strict validations and `git diff --check`.
2. Build the existing Compose frontend image, start the existing frontend and Nginx path on port 18081, and require `/login` plus its first Next chunk to return HTTP 200.
3. Acquire the shared browser/runtime lease, then replay Settings, Reports and Publish with a real Cookie on desktop and narrow viewports. Record stable authorization-denied behavior separately.
4. Update the four-state table and task checkboxes only when the same worktree revision satisfies every applicable gate.

## Fresh rerun (2026-08-30, current worktree)

Run revision: `HEAD 11b1634eb545aa36eca30a71076eabe5a002dfd5` plus the current uncommitted worktree changes; all commands below ran against this same revision state.

| Gate | Result | Evidence / blocker |
| --- | --- | --- |
| Full frontend static collection | `tested=pass` | `node --test frontend/tests/*.test.mjs`: 196/196 passed. The count is above the historical 193 because the manual metrics behavior file now expands into four executable tests; no audit denominator was changed. |
| Frontend typecheck | `tested=pass` | `pnpm --dir frontend typecheck`: exit 0. |
| Production build | `tested=pass` | `pnpm --dir frontend build`: exit 0; Turbopack resolves the repository workspace root locally and the standalone frontend root in the immutable image. |
| Target lint | `tested=pass` | `pnpm --dir frontend lint -- src/app/(dashboard)/settings/page.tsx src/app/(dashboard)/content/reports/page.tsx src/app/(dashboard)/content/publish/page.tsx src/lib/api`: exit 0. |
| OpenSpec strict and diff check | `tested=pass` | `openspec validate close-content-canonical-audit-failures --strict`, `openspec validate implement-content-lightgbm-persona-routes --strict`, and `git diff --check`: exit 0. |
| Fresh Compose frontend/Nginx | `tested=pass` | Existing `content-frontend:local` image was built with `docker compose build frontend`; Nginx is mapped to `18081`; `/login` and first Next chunk both return HTTP 200 (chunk response 32,804 bytes). Recorded image digest: `sha256:ce18906a162847cbf328a38d95e3f441176a63198ef84669651355347b58b64d`. |
| Settings global-admin browser | `verified=pass` | Real HttpOnly Cookie via `golden.super-admin@golden.internal`; Chromium and WebKit replayed 1440x900 and 390x800. Verified two Workspace reads, sidebar switch, refresh reread, save, restore inheritance, `effective/source`, Chinese paths only, no technical labels. |
| Settings denied states | `verified=pass` | `golden.clone-user@golden.internal` browser replay: stable Chinese 403 state with save/restore controls hidden. Direct authenticated role probes: workspace admin 403, content user 403; anonymous request 401. |
| Reports browser | `verified=pass` | `content-surface-clarity-acceptance.spec.ts` Chromium real-cookie desktop/narrow replay passed; Chinese metrics and no document overflow. |
| Publish browser | `verified=blocked` | Blocker `PUBLISH-SNAPSHOT-01`: disposable Content-only fixture was created and cleaned with zero residual IDs, but manual metrics PATCH returned stable HTTP 409 `CONFLICT` because immutable `PublishingJob x platform x prediction snapshot` binding is absent in the fixture. No fallback or simulated success was used. |
| Firefox browser | `verified=blocked` | Blocker `UI-ENV-FIREFOX-01`: Playwright Firefox project failed before navigation with `browserContext.newPage: Cannot read properties of undefined (reading '_page')`; environment/browser runtime blocker. WebKit Settings replay passed. |

## Four-state decision

- `close-content-canonical-audit-failures` 7.1: `implemented/tested`; `verified=blocked` because the required browser closure is not fully green (Firefox runtime blocker and Publish snapshot prerequisite).
- `close-content-canonical-audit-failures` 7.2: `implemented/tested`; `verified=blocked` for the same affected-chain blockers. Static contracts, typecheck, build and Settings/Reports browser semantics are green.
- `implement-content-lightgbm-persona-routes` 3.5: `implemented/tested`; `verified=blocked` pending the required complete real-cookie browser chain and its Publish snapshot prerequisite.

Tasks 7.1, 7.2 and LightGBM 3.5 remain unchecked. No acceptance matrix/playbook or main-audit-owned document was modified, so no additional matrix replay was introduced.

## Latest independent browser rerun (2026-08-30)

本轮继续仅验证 Settings/Reports/Publish 自属前端链路；不调整 DTO、状态机或 Provider。Firefox 只允许在当前环境单次重跑，若仍在浏览器上下文初始化阶段失败则维持 `UI-ENV-FIREFOX-01`，不以其它浏览器结果替代。

- Fixed only the acceptance hydration race and workspace-menu ambiguity: the Settings and Publish sign-in helpers now wait for the hydrated `Sign In` state/network idle and assert controlled input values; the sidebar workspace item has a stable `data-workspace-id` selector. No API, DTO, fallback or business behavior changed.
- Rebuilt and recreated the existing image path: `docker compose -f docker/content/docker-compose.yml build frontend` and `docker compose -f docker/content/docker-compose.yml up -d --force-recreate frontend nginx` both exited 0. Build output image digest: `sha256:2986ea4b0d7e1c5e4d18f60ebb449f27212b6718237d1fad6eb2c32...`; independent container inspection identified image `04f8b32ba54e`. Frontend/nginx health remained green on port 18081.
- Chromium Settings command (Golden super-admin, real HttpOnly Cookie, `--workers=1 --retries=0`) passed 1 test in 7.3s. It covered workspace IDs `13185882-82be-47b0-abb9-1d330d638940` and `b83f9ccf-e585-4c61-993a-70b2b54eac63`, 1440x900 and 390x800, switch, save, refresh reread and restore inheritance. Denied Chromium replay with `golden.clone-user@golden.internal` passed stable Chinese 403 and hidden write controls.
- WebKit Settings replay after one rate-limit window passed 1 test in 43.3s with the same real Cookie flow. Firefox was attempted once and remains `verified=blocked`: `browserContext.newPage: Cannot read properties of undefined (reading '_page')` before navigation (`UI-ENV-FIREFOX-01`).
- Firefox unblock/recheck command: from `frontend`, run `node_modules/.bin/playwright.CMD install firefox` (or restore the managed Playwright Firefox runtime), then rerun the exact Firefox command with `--project=firefox --workers=1 --retries=0`; no browser result was inferred from another engine.
- Latest Firefox single rerun (same revision, Golden credentials, `--retries=0`) failed after 785ms before navigation with `TypeError: browserContext.newPage: Cannot read properties of undefined (reading '_page')`; this confirms `UI-ENV-FIREFOX-01` remains an environment blocker.
- Reports Chromium replay (`content-surface-clarity-acceptance.spec.ts`) passed 1 test in 12.2s. Publish replay cannot be signed: the disposable fixture is no longer present after cleanup, and the prior run reached the real metrics PATCH but correctly returned HTTP 409 because the immutable PublishingJob × platform × prediction snapshot binding was absent (`PUBLISH-SNAPSHOT-01`).
- Latest gates: `node --test frontend/tests/*.test.mjs` 196/196; `pnpm --dir frontend typecheck` 0; `pnpm --dir frontend build` 0; target lint 0. Tasks 7.1, 7.2 and LightGBM 3.5 remain `[ ]`, `implemented/tested`, `verified=blocked` until Firefox runtime and a legal Publish snapshot fixture are available.
