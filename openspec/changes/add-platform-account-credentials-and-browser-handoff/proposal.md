## Why

Platform accounts are visible in Settings, but operators cannot enter real WeChat Official Account API credentials and browser-profile login is currently reported as complete even when it only prepared a worker profile. This blocks real platform acceptance and can make publish-center actions look available before an account is verified.

## What Changes

- Add real credential entry semantics for platform accounts while continuing to redact secrets in API responses.
- Split platform account state into saved credentials/profile, browser login handoff prepared, verified account, and later execution result.
- Add a remote browser handoff provider contract using short-lived signed URLs for Xiaohongshu and WeChat Official Account browser-profile login.
- Make `last_verified_at` verify-only; login tasks may prepare a handoff but must not mark an account verified.
- Extend executor capabilities with runtime readiness for OpenCLI, Wechatsync, profile storage, direct publishing, and browser handoff.
- Gate publish-center external execution on verified accounts and show concrete disabled reasons instead of simulated success or ambiguous login-complete copy.
- Keep cookie self-service out of scope for this change while preserving backend compatibility with existing cookie accounts.

## Capabilities

### New Capabilities

- `platform-account-credentials-and-handoff`: covers platform account credential entry, redaction, login/verify task semantics, and remote browser handoff.
- `publishing-executor-account-readiness`: covers executor capability readiness and publish-center account gating before external execution.

### Modified Capabilities

None; this repo does not yet have canonical `openspec/specs/` entries for these active Content execution-layer contracts.

## Impact

- Docs: Content handover/API/platform matrix and a new ADR for account credential and remote browser handoff semantics.
- Backend: platform account schemas/service/API/task runner, publishing executor capabilities, publishing service external execution validation, docker env examples, and OpenAPI snapshot.
- Frontend: Settings platform account section, publish API helper types, publish-center account action gating, and related static/browser tests.
- Operations: remote browser provider is external and must share the worker profile storage; this change defines the contract and signed URL validation, not a bundled browser image.
