## 1. Documentation and Contracts

- [x] 1.1 Update Content handover, API contract, platform capability matrix, and add an ADR for credential/login/verification semantics.
- [x] 1.2 Update docker/env documentation for browser handoff provider and persistent profile requirements.
- [x] 1.3 Regenerate or update OpenAPI snapshot after backend schema changes.

## 2. Backend Implementation

- [x] 2.1 Add browser handoff settings, signed token generation, validation endpoint, and task metadata wiring.
- [x] 2.2 Make platform account login verify-only for `last_verified_at`, preserve credential redaction, and validate WeChat API-token credentials.
- [x] 2.3 Extend executor capabilities with runtime readiness and require verified accounts before external execution.
- [x] 2.4 Add backend tests for credentials redaction, login/verify semantics, handoff token validation, capabilities, and publish gating.

## 3. Frontend Implementation

- [x] 3.1 Extend publish API types for runtime readiness and browser handoff metadata.
- [x] 3.2 Update Settings platform account form for WeChat API-token credentials, cookie compatibility display, handoff actions, and accurate login copy.
- [x] 3.3 Update Publish Center account gating and disabled reasons for unverified accounts and runtime readiness.
- [x] 3.4 Add or update frontend static/browser tests for no raw fetch, no cookie input, credential wiring, handoff copy, and publish gating.

## 4. Verification

- [x] 4.1 Run OpenSpec strict validation for this change.
- [x] 4.2 Run targeted backend tests.
- [x] 4.3 Run frontend typecheck, targeted eslint, and relevant static tests.
- [x] 4.4 Run browser acceptance checks where the local stack and external provider configuration allow it, and document any real-account/provider blockers.
