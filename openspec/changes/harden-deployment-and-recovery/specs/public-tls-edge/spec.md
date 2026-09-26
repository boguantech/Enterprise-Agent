## ADDED Requirements

### Requirement: One HTTPS origin can be published for the split topology

The deployment MUST be able to publish a single TLS entry in front of the frontend,
and that entry MUST NOT buffer proxied responses.

#### Scenario: An operator exposes the stack

- **WHEN** the operator runs the stack with the `edge` profile and points
  `EDGE_BIND_ADDRESS` at a public interface
- **THEN** HTTPS serves the product from one origin, plain HTTP redirects to it on
  the same port, and the API, `/uploads` and `/mcp` are reachable through it
  without publishing any API container port

#### Scenario: A stream through the edge

- **WHEN** a streaming endpoint is called through the TLS edge
- **THEN** the response carries no `Content-Encoding` and its body arrives in many
  chunks with the first well before the end

### Requirement: A missing certificate cannot block the first start

The edge MUST start with no pre-existing certificate, and MUST leave an
ACME-issued pair untouched when one is present.

#### Scenario: First start on an empty certificate volume

- **WHEN** the edge starts with an empty `edge-certs` volume
- **THEN** a self-signed pair is generated for `EDGE_SELF_SIGNED_HOST`, the edge
  serves HTTPS, and the HTTP listener can still answer ACME challenges

#### Scenario: An issued pair is already mounted

- **WHEN** `fullchain.pem` and `privkey.pem` already exist
- **THEN** the bootstrap leaves them unchanged

### Requirement: The session cookie can be secure behind the edge

The deployment MUST expose the setting that makes the session cookie `Secure`, and
the cookie MUST carry the flag when it is set to an https origin.

#### Scenario: APP_URL is an https origin

- **WHEN** `APP_URL` is set to the public https origin and a user signs in over
  HTTPS
- **THEN** the session cookie is issued with `Secure` (and stays `HttpOnly` and
  `SameSite=lax`)
