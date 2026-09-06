## ADDED Requirements

### Requirement: Oransim scene selection drives the real prediction provider
The system SHALL resolve the `oransim_prediction` scene through the existing LLM scene configuration and SHALL pass the selected provider endpoint, credential, and model only across the internal Content-to-Oransim prediction request. The system MUST NOT persist the credential in TaskRun parameters, Creation content, prediction results, logs, or public responses.

#### Scenario: Explicit scene override
- **WHEN** an administrator selects a credential and model for the Oransim prediction scene and a `predict.oransim` task runs with LLM prediction enabled
- **THEN** Content sends that provider and model to Oransim for that request only, and the stored task and prediction result contain no API key

#### Scenario: No scene override
- **WHEN** the Oransim prediction scene follows the global default
- **THEN** Content reuses the existing active global LLM credential without creating another provider configuration source

#### Scenario: Concurrent predictions use different providers
- **WHEN** concurrent Oransim prediction requests carry different provider overrides
- **THEN** each request uses its own provider context without mutating process environment variables or leaking configuration into another request

### Requirement: Public health responses expose real process metrics
Oransim `GET /api/health` SHALL return current process resident memory in bytes and the number of predictions currently executing. Content `GET /health/oransim` SHALL proxy the same upstream health payload without reading Docker private interfaces or creating another monitoring service.

#### Scenario: Healthy Oransim process
- **WHEN** Oransim is reachable and no prediction is running
- **THEN** the health payload reports a positive `process_memory_bytes` value and `inflight_predictions` equal to zero, and Content preserves both values in its existing proxy response

#### Scenario: Prediction is executing
- **WHEN** a prediction enters the synchronous execution boundary
- **THEN** `inflight_predictions` increases for the duration of the request and returns to its previous value after success or failure

### Requirement: Settings presents one user-facing source for Oransim provider choice
The settings page SHALL expose Oransim provider selection only through the existing single-scene override control. It MUST NOT display the obsolete compact-mode switch, internal scene keys, an independent Provider decision engine, or the Oransim environment projection.

#### Scenario: Administrator opens scene overrides
- **WHEN** the settings page renders the single-scene override list
- **THEN** each scene has one user-facing selector containing either “跟随全局默认” or a credential-label/model choice, with no internal key in the visible DOM

#### Scenario: Administrator opens Oransim settings
- **WHEN** the Oransim settings panel is visible
- **THEN** it shows the real health metrics from `/health/oransim` and does not show environment variables or a second provider selector

### Requirement: Settings remains compact and operable at desktop and narrow widths
The settings page SHALL avoid horizontal page overflow at supported desktop and narrow widths. Navigation and scene labels MUST remain on one line, truncate with an ellipsis when constrained, and reveal overflowing text in place on pointer hover or keyboard focus. Explanatory terminology SHALL use the shared accessible information-tip component.

#### Scenario: Narrow settings viewport
- **WHEN** the settings page is rendered at a narrow viewport
- **THEN** navigation remains within its container, scene controls do not exceed their cards, labels remain single-line, and no document-level horizontal scrollbar appears

#### Scenario: Truncated label receives hover or focus
- **WHEN** a truncated navigation or scene label receives pointer hover or keyboard focus
- **THEN** its full content scrolls within the original label area without expanding the surrounding layout

#### Scenario: User requests KOL terminology help
- **WHEN** the information icon beside the real KOL network switch receives hover or keyboard focus
- **THEN** an accessible tooltip explains the switch without changing the setting
