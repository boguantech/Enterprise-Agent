# Design: Content prediction route integration

## Route contract

`lightgbm_fast` executes deterministic shipped LightGBM inference. `lightgbm_persona_accuracy` executes the same baseline, calls the configured real Soul pool, validates every response, applies bounded calibration, and returns a Persona result only when all required records pass. Legacy/Hawkes may remain only as a stored-value migration and rejection guard; it is never an executable success route or runtime fallback after cutover. `lightgbm_sidecar` is never a main KPI profile.

## Provenance

The prediction response and persisted snapshot include `mode`, `profile`, the Oransim-returned `model_version`, the compatible feature-contract label when known, an input snapshot reference, prediction snapshot id, created-at, and per-Persona provider/model/source metadata. Snapshot hashes may be retained as redacted audit indexes, but are not runtime gates; no MD5 or repeated hash verification is required. A failed route stores a stable failure source and does not fabricate numeric output. Missing upstream `feature_version` is a documented traceability limitation, not a functional route blocker.

## Immutable calibration identity

Calibration rows are keyed by `PublishingJob × platform × prediction snapshot`. Creation is a UI aggregation key only. A later metrics callback must resolve the exact snapshot and must not silently pair a new result with an old job.

## Settings boundary

Only the business profile and Persona enabled flag may be inherited/overridden by the approved global-default/Workspace contract. Technical Soul pool, provider, token limit, mock mode, lifecycle and population settings remain server policy and are not exposed in `/settings`.

## Provider governance extension

The global `oransim_prediction` / `text_llm` scene remains the sole provider resolution path. A global LLM credential is eligible only when it is both active and approved. Workspace prediction overrides may store only a safe global configuration reference and optional model name; they never store an API key, base URL secret, or credential material. Invalid, disabled, unapproved, or cross-scope references fail closed. The Settings UI exposes only the Chinese business paths “快速仿真” and “人格仿真”, effective/source inheritance state, and restore-inheritance behavior.

## Reports and learning

Reports consume the selected prediction snapshot and direct-attribution metrics. ROI uses actual spend and directly attributable net paid revenue, with conversions-only estimate labelled as compatibility data. Platform interaction components remain separate and are never a model or ROI input aggregate.

## Rollout

Implement contract and storage first, then adapters, then report/strategy consumers, then security and audit evidence. Real shadow/backtest data controls external accuracy/effectiveness claims; it does not block basic route availability. Keep the existing runtime available as a controlled rollback until real-data claims are approved.
