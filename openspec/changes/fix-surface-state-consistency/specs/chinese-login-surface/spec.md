## ADDED Requirements

### Requirement: Login chrome is Chinese
The login page MUST render its field labels, its submit button, its busy state, and its footer in Chinese.

#### Scenario: The login page is shown
- **WHEN** the user opens the login page
- **THEN** the email and password labels, the sign-in button, the in-flight button text, and the footer are Chinese and no English chrome string remains

### Requirement: Known English backend details render in Chinese
The shared frontend error mapper MUST translate the exact backend details "Incorrect email or password", "DAM access is not enabled", "Content access is not enabled", "Admin privileges required", and "Global admin privileges required" to Chinese before applying its generic fallback, and the backend copy MUST remain unchanged.

#### Scenario: A sign-in fails
- **WHEN** the backend responds with "Incorrect email or password"
- **THEN** the user sees the Chinese mapping rather than the English detail

#### Scenario: A domain read is refused
- **WHEN** the backend responds with "DAM access is not enabled"
- **THEN** the user sees the Chinese mapping rather than the English detail, and `apps/api/content/app/api/deps.py` and `account_context_service.py` still raise the original English detail
