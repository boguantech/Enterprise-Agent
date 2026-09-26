## ADDED Requirements

### Requirement: A direct admin URL is refused for a non-admin
The dashboard MUST decide `/admin` and its nested paths with the same predicate the sidebar uses for 系统管理, which is `content_role` of `super_admin` or `workspace_admin`, and MUST render a full-page refusal instead of the account console when that predicate fails.

#### Scenario: content_user opens the account console
- **WHEN** a signed-in user whose `content_role` is `content_user` opens `/admin/users` directly
- **THEN** the page shows a full-page refusal naming the missing admin role and does not render the account console

#### Scenario: workspace admin opens the account console
- **WHEN** a signed-in user whose `content_role` is `workspace_admin` opens `/admin/users`
- **THEN** the account console renders

### Requirement: A direct DAM URL requires the DAM binding
The dashboard MUST refuse `/dam` and its nested paths unless `dam_binding_enabled` is true, and the refusal MUST replace the operable shell.

#### Scenario: DAM binding is off
- **WHEN** a signed-in user whose `dam_binding_enabled` is false opens `/dam`
- **THEN** the page shows a full-page refusal naming the missing DAM binding and does not render an operable DAM shell

#### Scenario: DAM binding is on
- **WHEN** a signed-in user whose `dam_binding_enabled` is true opens `/dam`
- **THEN** the DAM shell renders

### Requirement: Settings opens on a tab the visitor can see
The settings page MUST be reachable only when `is_global_admin` is true, and when the stored tab is one the current user cannot see it MUST show the first visible tab instead of an empty panel.

#### Scenario: global admin who cannot manage credentials opens settings
- **WHEN** a signed-in global admin whose credential-management tabs are hidden opens `/settings` while the initial tab is the credentials tab
- **THEN** the page selects the first tab still in the visible list and renders that tab's panel, never a blank panel

#### Scenario: non-global-admin opens settings
- **WHEN** a signed-in user whose `is_global_admin` is not true opens `/settings`
- **THEN** the page shows a full-page refusal and does not render the settings shell or a blank panel

### Requirement: Content URLs follow Content access
The dashboard MUST refuse `/content` and its nested paths unless `content_access_enabled` is true, and the refusal MUST say that Content access is off rather than telling the reader to assign a role.

#### Scenario: Content access is off
- **WHEN** a signed-in user whose `content_access_enabled` is false opens `/content`
- **THEN** the page shows a full-page refusal that says Content access is off and does not say to assign a role on the user-role page

### Requirement: An unknown domain grant is not shown as unsold
The account console MUST render an explicit unconfirmed state when a domain grant value is absent or the grant request failed, and MUST NOT present that state as the domain not being sold.

#### Scenario: grant request fails
- **WHEN** the domain-grant request for a workspace fails or returns no value for a domain
- **THEN** that domain's chip reads "暂时无法确认" and does not read "未售出"

### Requirement: Sign-in lands on an area the session can open

Sign-in MUST route the account to the first area its own `MeResponse` allows, and MUST NOT route every account to `/settings`, which is global-admin-only.

#### Scenario: a non-global-admin signs in
- **WHEN** a user whose `is_global_admin` is false signs in with Content access enabled
- **THEN** the browser lands on `/content` rather than rendering a refusal for `/settings`

#### Scenario: a global admin signs in
- **WHEN** a user whose `is_global_admin` is true signs in
- **THEN** the browser lands on `/settings` as before

### Requirement: A refusal offers a reachable action

The refusal MUST link to an area the refused visitor can open and MUST label the link with that area, keeping the public landing page only as the fallback for an account that can open no area.

#### Scenario: a DAM-only visitor is refused the Content area
- **WHEN** a visitor whose `dam_binding_enabled` is true and `content_access_enabled` is false opens `/content`
- **THEN** the refusal action links to `/dam`, not to `/`
