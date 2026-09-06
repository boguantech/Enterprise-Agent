## Context

Content already has `platform_accounts`, platform account login/verify TaskRuns, executor capabilities, and external publish TaskRuns. The gaps are product and contract semantics: Settings does not send real credentials, login tasks mark accounts as verified even when they only prepare a browser profile, and publish-center actions can look available before runner/account readiness is true.

Existing constraints remain in force: frontend calls go through `contentApi`/`publishApi`, public paths stay under `/api/v1/*`, Content keeps the publish ledger, external tools own browser/profile execution, and credentials must not be returned to the frontend.

## Goals / Non-Goals

**Goals:**

- Let operators enter WeChat Official Account API-token credentials in the existing Settings platform account form.
- Make browser-profile login a handoff flow: prepare/open a remote browser entry, then require verify before publish.
- Add a reusable browser handoff provider contract with short-lived signed URLs for Xiaohongshu and WeChat Official Account.
- Require verified accounts for external publishing and expose runtime readiness in capabilities.
- Keep profile login state persistent through the existing worker profile storage contract.

**Non-Goals:**

- No cookie self-service UI in this change.
- No KMS or encrypted-secret migration; existing JSONB `credentials` remains the storage boundary.
- No bundled Chromium/noVNC/browserless image in the Content worker.
- No second publish workspace, `/api/v1/content/*` migration, or fake-success fallback.

## Decisions

1. **Use existing platform account contracts.** `PlatformAccountCreate/Update.credentials` already exists, so WeChat API token input will send `appid/appsecret` through `publishApi` and responses will continue to expose only `has_credentials` and `credential_keys`.

2. **Make verification explicit.** `record_account_task_success` updates `last_verified_at` only for `action="verify"`. Login success only merges `credential_meta` such as `login_status`, `browser_profile_status`, `browser_profile`, and `browser_handoff`.

3. **Represent remote login as a provider contract.** The backend generates a signed handoff URL from `CONTENT_BROWSER_HANDOFF_BASE_URL`. The token payload binds workspace, account, task, platform, browser profile, target URL, and expiry. A validation endpoint lets the external browser provider resolve the profile and login target without receiving credentials.

4. **Keep provider deployment external.** The provider must mount or map the same worker profile root, but Content does not ship the browser runtime. This avoids coupling API/worker images to VNC or browserless choices while still giving Settings a productized "open login session" entry.

5. **Gate external publishing on verified account readiness.** The frontend disables actions with concrete reasons, and the backend rejects external execution when the account is inactive, unverified, not allowed for the mode, blocked by `CONTENT_EXECUTOR_ALLOW_DIRECT`, or incompatible with WeChat direct auth.

## Risks / Trade-offs

- [Remote provider not configured] -> Settings shows login handoff unavailable and publish actions remain blocked; no simulated success is used.
- [Profile storage not shared] -> Verification and later publish may fail; capabilities surface profile-root readiness and docs require shared persistent profile storage.
- [Existing unverified accounts stop publishing] -> This is intentional for real-stack correctness; operators must run verify after credential/profile setup.
- [JSONB secrets remain database-readable] -> Accepted for this change; responses remain redacted and docs record the storage boundary.
- [WeChat browser-profile behavior depends on bridge/OpenCLI support] -> Handoff is provided for both platforms, but verification and draft execution still use the configured worker commands and can fail with real errors.
