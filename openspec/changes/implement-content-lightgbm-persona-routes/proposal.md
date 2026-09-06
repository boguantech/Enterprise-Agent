# Implement Content LightGBM and real Persona prediction routes

## Why

The benchmark decision is frozen, but Content still routes predictions through Legacy/Hawkes and cannot expose the approved profiles or provenance. The product therefore has a documented route choice without an executable main chain.

## What changes

- Add `lightgbm_fast` and `lightgbm_persona_accuracy` as the only product prediction profiles.
- Integrate the shipped LightGBM model as the fast route.
- Integrate real Oransim Soul voting as a fail-closed bounded calibration layer.
- Persist prediction mode, model/feature versions, input snapshot, Persona source and failure source.
- Persist immutable calibration identity as `PublishingJob × platform × prediction snapshot`.
- Keep Legacy/Hawkes only as an explicitly labelled migration fallback; never merge sidecar or platform metrics into ROI.

## Scope boundary

This change covers Content prediction orchestration, contracts, persistence and tests. It does not add automatic platform metric pulling, change ROI attribution rules, or expose model internals in the user settings page.

## Acceptance

The two profiles are selectable only through the controlled global-default/Workspace-override contract, Persona failures are visible and fail closed, every result is reproducible from its snapshot and versions, and real-data shadow/backtest evidence is required before external accuracy claims.
