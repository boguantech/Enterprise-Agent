## Context

Content already has platform accounts, account login/verify TaskRuns, signed browser-handoff metadata, executor capabilities, and external publish jobs. The remaining issue is that users are still asked to choose technical auth paths that are not all real product paths. The running stack also keeps OpenCLI and remote browser runtime optional, which makes Xiaohongshu appear configurable while it cannot actually be logged in or published from the platform.

Local source audits constrain the implementation:

- OpenCLI `clis/xiaohongshu/auth.js` provides real login/identity verification against the creator site, but it needs a browser session with Browser Bridge.
- OpenCLI `clis/xiaohongshu/publish.js` provides image-note publish and draft mode with `--draft`.
- OpenCLI `clis/weixin/create-draft.js` can create browser-based WeChat drafts, but the selected product path for Official Account is AppID/AppSecret official API.
- `multi-platform-publisher/adapters/wechat_adapter.py` already demonstrates official API token caching, draft/add, permanent thumb upload, and body image upload semantics that should be reused as implementation guidance.

## Goals / Non-Goals

**Goals:**

- Make Xiaohongshu a real cloud-browser-backed account path in the default docker stack.
- Make WeChat Official Account AppID/AppSecret support both draft and direct execution through official APIs.
- Hide auth type, profile label, remote account ID, cookie, manual, and unsupported video-account creation from ordinary users.
- Keep all Content frontend calls on `contentApi` / `publishApi` and `/api/v1/*`.
- Keep verified-account gating and never simulate successful publish.

**Non-Goals:**

- No KMS or secret-store migration; existing JSONB `credentials` remains the storage boundary.
- No deletion/migration of legacy account rows or backend enum values.
- No live real-account acceptance in this implementation session; real credentials are configured manually later.
- No `/api/v1/content/*` migration or second publishing workspace.

## Decisions

1. **Platform-first account setup.** The frontend no longer exposes auth-type selection. It derives `auth_type` from platform: `wechat_official_account -> api_token`, `xiaohongshu -> browser_profile`.

2. **Cloud browser runtime is bundled for executor use.** Add a dedicated browser worker image/service rather than making the API image heavy. It installs Node 20, a fixed OpenCLI version, Chromium, Browser Bridge/noVNC plumbing, and shares persistent profile storage. Host noVNC access is published by a small sidecar that reuses the same browser worker image and proxies to the worker VNC port.

3. **Signed handoff remains the browser entry contract.** The Settings page starts an account login task and opens a short-lived signed API URL (`/api/v1/platform-accounts/browser-handoff/open`). The API validates workspace/account/task/platform binding before redirecting to the configured noVNC runtime URL. Profile paths, noVNC host details, and daemon details are never shown to ordinary users.

4. **Xiaohongshu readiness gates account creation.** The Xiaohongshu account creation UI appears only when executor capabilities confirm OpenCLI, cloud browser handoff, and profile storage are ready. Backend login/verify still fails truthfully if runtime readiness drifts.

5. **WeChat Official Account uses official APIs.** AppID/AppSecret verification calls access_token. Draft mode calls official draft/add and returns the draft media ID. Direct mode submits the created draft via freepublish/submit. Local cover/body images are uploaded using official media/material endpoints so users do not provide thumb media IDs.

6. **Legacy data stays readable.** Existing cookie/manual/browser-profile/video accounts remain listable as compatibility records, but they are not create/edit paths in Settings. Backend enum compatibility is preserved.

7. **Direct publish remains opt-in.** New accounts default to draft-only. Direct requires account permission, global `CONTENT_EXECUTOR_ALLOW_DIRECT=true`, verified account, and platform support.

## Risks / Trade-offs

- [Browser worker image size] -> The API image stays unchanged; browser tooling is isolated in a dedicated worker image.
- [Browser Bridge extension packaging] -> The browser worker must use a pinned OpenCLI/extension release or an explicitly configured build asset; the build must fail loudly if the extension is unavailable.
- [Cloud profile security] -> Profiles live in persistent workspace volumes and are reachable only through signed, short-lived handoff URLs.
- [noVNC host exposure] -> User links must go through the signed API entry. The noVNC runtime URL remains a deployment endpoint protected by bind address, firewall/security group, or reverse proxy policy; it is not the product account-login URL.
- [WeChat API permissions] -> Official Account draft/direct still requires valid account permissions, IP whitelist, and accepted media format. Failures surface as business errors.
- [Xiaohongshu UI drift] -> OpenCLI may fail if creator center DOM changes; the failure is stored in `last_error` and evidence, not hidden.
