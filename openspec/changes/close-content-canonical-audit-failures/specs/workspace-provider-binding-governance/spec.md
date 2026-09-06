## MODIFIED Requirements

### Requirement: Provider secret material stays outside Content persistence
Real Provider secrets SHALL be stored and resolved through the existing channel_secrets Fernet envelope/deployment-key boundary. Content persistence MAY retain only an encrypted envelope value, its version and redacted status; plaintext SHALL NOT be persisted. Every API or worker process that resolves a stored Provider configuration SHALL receive the same existing decrypt-key material. A secret, scene or Provider-resolution failure SHALL fail closed and MUST NOT select a Stub, active default, mock result or successful Content fact.

#### Scenario: channel_secrets Fernet 封装 resolves a configured Provider
- **WHEN** an authorized call requires a Provider secret
- **THEN** the server resolves it through the channel_secrets Fernet 封装 and passes it only to the existing adapter

#### Scenario: channel_secrets Fernet 封装 is unavailable
- **WHEN** a Provider secret cannot be resolved
- **THEN** the call fails closed and no Provider request or successful usage fact is created

#### Scenario: Asset worker cannot resolve its selected visual Provider
- **WHEN** the worker processes `asset_tagging/vision_llm` and its selected scene, authorization or encrypted secret cannot be resolved
- **THEN** the existing Asset/TaskRun lifecycle reaches a failed terminal state, clears stale tags and confidence, exposes a retryable business failure, and never marks empty tags as successful recognition
