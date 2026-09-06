# Benchmark and select the Oransim prediction pipeline

## Why

Content needs one explicit prediction route for efficiency and one approved production route for accuracy. The completed corrected benchmark executes real Persona calls fail-closed and establishes a complete, auditable Persona route.

## Decision covered by this change

- `lightgbm_fast` is the efficiency route.
- `lightgbm_persona_accuracy` (LightGBM plus real Persona) is the approved production accuracy route; real-data validation remains a mandatory acceptance gate.
- Legacy/Hawkes remains only a controlled migration fallback; sidecar values never enter ROI.

## Scope

This change records and validates the isolated benchmark. It does not claim that Content runtime has already migrated. Runtime integration, prediction provenance, immutable snapshots and real-data acceptance are separate implementation work.

## Non-goals

- No modification to Oransim or Content business code.
- No synthetic-to-production accuracy claim.
- No combined model or merged ROI formula.

## Acceptance summary

The final temporary run has 250 arm-level results, zero failures, 50/50 valid Persona scenarios, source `llm` only, parse error count zero, complete redacted Judge material and a real-data gate. The selected routes are plain LightGBM for efficiency and LightGBM plus real Persona for formal production accuracy. Synthetic metrics remain non-extrapolating evidence, not a business accuracy claim.
