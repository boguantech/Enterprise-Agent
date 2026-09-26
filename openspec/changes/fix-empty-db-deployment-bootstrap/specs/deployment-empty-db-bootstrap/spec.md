## ADDED Requirements

### Requirement: First-run setup sells Content for the Workspace it creates

`create_admin` MUST create an enabled `content` domain grant for the Workspace it
creates in the same transaction, so a fresh installation has a reachable console.

#### Scenario: A fresh database runs first-run setup
- **WHEN** `POST /api/v1/auth/setup` completes on an empty database
- **THEN** the new Workspace has an enabled `content` domain grant and the first
  administrator's `content_access_enabled` is true

#### Scenario: No seeded grants exist
- **WHEN** the workspace is inspected right after setup
- **THEN** its `content` grant is enabled and no `dam` grant row exists, because a
  DAM binding requires a verified projection

### Requirement: Every auth endpoint returns the domain-aware field

`POST /api/v1/auth/setup` and `POST /api/v1/auth/signin` MUST return the same
`content_access_enabled` value that `GET /api/v1/auth/me` computes, and MUST NOT
leave it at the schema default.

#### Scenario: A workspace administrator signs in
- **WHEN** an account whose Workspace sells Content signs in
- **THEN** the sign-in response carries `content_access_enabled: true`, and a
  non-global-admin therefore lands on a Content surface rather than the account
  console

### Requirement: A refused chrome read does not end the session

The dashboard MUST NOT treat a failure of the workspace-list read as an
unauthenticated session. Only a 401 may return the operator to the login page.

#### Scenario: The workspace list is refused
- **WHEN** a signed-in operator loads a dashboard route and
  `GET /api/v1/workspaces` answers with a non-401 error
- **THEN** the route still renders with the identity that loaded, the workspace
  switcher degrades to the current workspace, and the browser is not sent to
  `/login`

#### Scenario: The session is really gone
- **WHEN** any API answers 401
- **THEN** the request layer still returns the browser to `/login` as before
