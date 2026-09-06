## Why

The previous platform-account handoff change added credentials and a signed remote-browser contract, but the real Settings page still exposes technical and unusable login choices: browser profile, cookie, manual maintenance, profile labels, and remote account IDs. In the current stack, Xiaohongshu cannot be used unless OpenCLI and a cloud browser runtime are actually present, while WeChat Official Account can be made self-service through AppID/AppSecret and official APIs.

This change closes that gap by removing ambiguous user-facing account paths and adding the runtime pieces needed for real Xiaohongshu login/publish and WeChat Official Account draft/direct publish.

## What Changes

- Add a corrective OpenSpec change instead of reopening completed Content workshop/publish-center or previous handoff changes.
- Make user-visible platform account setup platform-first instead of auth-type-first:
  - Xiaohongshu uses cloud browser login backed by OpenCLI and a persistent browser profile.
  - WeChat Official Account uses AppID/AppSecret and official API draft/direct execution.
- Hide technical fields from ordinary users: auth type, browser profile label, remote account ID, cookie, manual maintenance, and unsupported video-account paths.
- Add a deployable `content-worker-browser` runtime with Node 20, fixed OpenCLI, Chromium, Browser Bridge/noVNC, and persistent workspace profile storage.
- Keep signed browser handoff URLs as the only user-facing browser-login entry; the signed API entry validates the token first, then redirects to the in-stack noVNC cloud browser session.
- Extend WeChat Official Account official API execution to support draft creation, thumb media upload, body image upload, and direct publish without asking users for `thumb_media_id`.
- Keep backend enum/data compatibility for legacy accounts while removing confusing frontend creation/edit paths.

## Capabilities

### New Capabilities

- `platform-account-usable-login-runtime`: user-facing account configuration, cloud browser login readiness, hidden technical fields, and legacy-path display rules.
- `wechat-official-api-draft-direct`: AppID/AppSecret verification plus official API draft/direct execution with media upload.
- `xiaohongshu-cloud-browser-executor`: OpenCLI-backed cloud browser login, verify, draft, and direct execution readiness.

### Modified Capabilities

- `platform-account-credentials-and-handoff`: superseded where it kept the browser provider external; this change makes the default Content stack deploy a browser worker runtime.

## Impact

- Docs: Content handover, API contract, platform capability matrix, account/browser-runtime ADR, and docker/runtime notes.
- Backend: platform account service validation/errors, publishing executor capabilities, Xiaohongshu runtime readiness, WeChat API executor helpers, and docker browser-worker image/compose.
- Frontend: Settings platform account section and publish API types; publish center remains on verified-account gating.
- Tests: OpenSpec strict validation, backend executor/account tests, frontend static tests for redline UI text, and container/runtime smoke checks where available.
