## ADDED Requirements

### Requirement: Platform account credentials are entered and redacted
The system SHALL allow Settings operators to save WeChat Official Account API-token credentials through the existing platform account API, SHALL store them in the existing `credentials` field, and MUST NOT return credential values in platform account responses.

#### Scenario: WeChat API-token credentials are saved
- **WHEN** an operator creates or updates a WeChat Official Account platform account with `auth_type=api_token` and `credentials.appid/appsecret`
- **THEN** the backend persists the credentials, returns `has_credentials=true` with credential key names only, and does not return the secret values

#### Scenario: Empty credential fields preserve existing secrets
- **WHEN** an operator edits an existing API-token account and leaves secret input fields empty
- **THEN** the frontend omits `credentials` from the update payload and the backend keeps the existing credential values

#### Scenario: Cookie self-service is not exposed
- **WHEN** an operator opens the platform account form in Settings
- **THEN** the UI does not offer cookie credential input for new self-service setup, while existing cookie accounts remain visible as compatibility records

### Requirement: Login and verify have distinct account states
The system SHALL treat login as a browser/profile handoff preparation step and SHALL treat verify as the only step that marks an account verified.

#### Scenario: Login does not mark account verified
- **WHEN** a `platform.account.login` TaskRun completes successfully
- **THEN** `credential_meta` records login or handoff state and `last_verified_at` remains unchanged

#### Scenario: Verify marks account verified
- **WHEN** a `platform.account.verify` TaskRun completes successfully
- **THEN** `last_verified_at` is updated, `last_error` is cleared, and `credential_meta.browser_profile_status` reflects verified state when applicable

### Requirement: Browser-profile login exposes a signed handoff
The system SHALL generate a short-lived signed browser handoff URL for browser-profile login when a handoff provider is configured.

#### Scenario: Handoff provider is configured
- **WHEN** a Xiaohongshu or WeChat Official Account browser-profile login task is created and `CONTENT_BROWSER_HANDOFF_BASE_URL` is configured
- **THEN** the completed task response includes `credential_meta.browser_handoff.url`, expiry, provider, target URL, and the stable browser profile reference

#### Scenario: Handoff token is validated
- **WHEN** the remote browser provider calls the handoff token validation endpoint with a valid unexpired token
- **THEN** the API returns the platform, account, profile reference, target login URL, and expiry without returning account credentials

#### Scenario: Handoff token is invalid
- **WHEN** the validation endpoint receives an expired or tampered token
- **THEN** the API rejects the request and does not disclose profile or account details

#### Scenario: Handoff provider is missing
- **WHEN** browser-profile login is requested without a configured handoff provider
- **THEN** the task records a real not-configured state and the frontend shows that remote login is unavailable without simulating success
