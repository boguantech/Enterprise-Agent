## 1. Contract and documentation

- [x] 1.1 Update Content handover, platform capability matrix, platform-account ADR, API contract and browser acceptance playbook to make OpenCLI cloud-browser draft flow the single current MVP path, removing superseded fake, AppID/AppSecret, direct and public-noVNC guidance from the source-of-truth sections.
- [x] 1.2 Update OpenAPI/types to enforce strict public DTOs, restrict public platforms to the supported account paths, hide internal/error/evidence identifiers, expose authenticated gateway and noVNC-asset readiness, preserve direct compatibility as non-product capability, and require real draft evidence.

## 2. Account profile and browser handoff

- [x] 2.1 Centralize deterministic workspace/platform/account Profile resolution and store only an internal reference in existing account metadata.
- [x] 2.2 Make the handoff token authenticated and single-use, remove public validate/direct noVNC access, and continuously revalidate same-origin HTTP/WebSocket gateway traffic against the active user/workspace/account/TaskRun/session lease at most every 15 seconds.
- [x] 2.3 Replace the shared Display with up to four account-scoped Display/Chrome/x11vnc/CDP slots, atomic cross-process slot allocation, persistent-volume reuse, session passwords, idle/absolute expiry, per-session process and DevTools liveness checks, Profile writeability checks, and restart recovery.
- [x] 2.4 Replace public-host readiness with worker, OpenCLI, Chromium, x11vnc, Profile, authenticated gateway and noVNC static-asset readiness; remove legacy public URL/host-port configuration and ensure production logs never record handoff query tokens.
- [x] 2.5 Reuse database TaskRun locking to serialize login, verification, draft and the full interactive login lease per workspace/platform/account; ensure the browser worker has a deterministic worker identity so idle reaping runs.

## 3. OpenCLI account and draft execution

- [x] 3.1 Enforce strict name-only public create and rename-only update DTOs, supported public platform values only, internal browser/draft defaults, explicit enable/disable/delete actions, uniqueness, read-only platform identity, and legacy-read-only response semantics.
- [x] 3.2 Implement Xiaohongshu login/verification gates using the existing OpenCLI login, whoami, creator-notes, and persistent session options.
- [x] 3.3 Implement WeChat browser verification and draft creation using the existing OpenCLI drafts/create-draft command surface without invoking Wechatsync or custom bridge binaries.
- [x] 3.4 Enforce 24-hour verification expiry in both backend and frontend account selection, per-draft lightweight revalidation, runtime-readiness gates, and verification clearing on failure.
- [x] 3.5 Attribute drafts with locked before/after ID polling and require a single title/time/state-matched result plus platform evidence before writing draft_saved.
- [x] 3.7 Reject draft candidates without a parseable task-window timestamp or confirmed draft state; compatibility result mappers must not manufacture success evidence.
- [x] 3.6 Keep direct backend compatibility while removing direct product capability from frontend payloads, capabilities presentation, and user-facing copy.

## 4. Legacy cleanup and frontend wiring

- [x] 4.1 Add a previewable, explicit, transactional cleanup operation for legacy api_token/cookie/manual/old browser_profile accounts and their associated login/execution records.
- [x] 4.2 Remove technical credential fields and login-type choices from the settings UI while preserving stable business status, login, verify, and handoff actions.
- [x] 4.3 Restrict publish center configuration to currently verified, non-expired accounts and draft mode, and reuse existing contentApi/publishApi/SWR components without a parallel request layer.
- [x] 4.4 Render stable Chinese readiness/error states and remove public Profile paths, tokens, remote IDs, raw/English errors, stages, codes, debug refs and artifact access; legacy accounts remain visibly read-only.
- [x] 4.5 Keep technical review references and external IDs out of the evidence drawer; show only stable business status, time, and confirmation presence.

## 5. Verification and real runtime acceptance

- [x] 5.1 Add/update static tests for name-only settings, direct UI removal, OpenCLI-only runtime, Profile binding, readiness gates, and real-evidence requirements.
- [x] 5.2 Add backend tests for strict DTOs/platforms, single-use authenticated handoff, continuous WebSocket revocation checks, dead per-session process/CDP rejection, cross-process slot allocation, deterministic worker reaping, cross-account isolation, lease expiry, Profile mapping, locks, noVNC asset readiness failures, command construction, verification expiry, evidence attribution, redaction, safe production access logs, fake startup rejection, and cleanup scope.
- [x] 5.6 Add regression tests for task-window/state attribution, compatibility mapper non-success behavior, and evidence drawer technical-field removal.
- [x] 5.3 Perform a fresh-clone-equivalent tracked-file build, rebuild the current Docker stack, prove direct noVNC is unreachable, and verify gateway, noVNC assets, OpenCLI, Chromium, persistent Profile volume, per-session liveness and deterministic idle reaping.
- [x] 5.4 Run typecheck, targeted lint, related tests, OpenSpec strict validation, and browser DOM/click checks for settings, authenticated handoff revocation and publish center.
- [x] 5.5 Attempt real QR login, verification, and draft remote_id acceptance with user-provided accounts; if accounts are unavailable, record the external blocker and do not create mock success data.

> Historical Xiaohongshu evidence remains unresolved. On 2026-07-15 the real “小红书验收账号” completed QR login and verification, and a real draft task was submitted. The latest TaskRun `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20` failed after the platform returned no uniquely attributable new draft within the allowed window. A later read-only `opencli xiaohongshu drafts` check returned two exact-title candidates (`s:530a2858-ec94-4cc4-a6a7-53af5c734bb7` and `s:dd26a4b9-d5c0-4777-b822-b3bcca19a3d0`), but both have empty `updated_at`, `type=image`, and no confirmed draft state; official OpenCLI 1.8.6 returned the same shape. The stored historical artifact has no pre-create baseline that can attribute either candidate to this task; future artifacts now persist `baseline_ids` on success, ambiguity, and timeout. The publishing job truthfully records this TaskRun as `failed`, with no remote_id or evidence. Do not submit again for this XHS job.

> 5.5 closed through the separately authorized real Official Account path without weakening the unresolved Xiaohongshu evidence. The real WeChat TaskRun `5d8c79fa-7494-46b9-8fe8-07f18b776094` created the sole 14:28 draft but initially timed out because the local adapter override did not load. After fixing and container-validating the override, read-only TaskRun `0e658c97-46f7-4a44-928f-814c127638d2` reused the original empty baseline and 14:28:21–14:32:30 evidence window, confirmed `appmsgid=100000001`, platform timestamp `14:28:52`, the same title and detail state `draft`, and wrote `draft_saved` plus a sanitized manifest. No second draft was submitted. Xiaohongshu remains a truthful failed historical attempt and stays protected from duplicate submission.
