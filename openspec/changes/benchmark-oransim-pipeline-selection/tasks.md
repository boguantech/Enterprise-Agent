## 1. Benchmark baseline

- [x] 1.1 Freeze the OrancBench input snapshot, seed and model/feature provenance.
- [x] 1.2 Run all five candidate arms outside the repository without modifying business code.

## 2. Real Persona evidence

- [x] 2.1 Use API-backed Soul calls with `use_llm=True`, eight Souls and `SOUL_MAX_TOKENS=768`.
- [x] 2.2 Persist source, prompt/card hashes, parsed votes, latency, token evidence and failure metadata.
- [x] 2.3 Enforce fail-closed validation with no mock or fallback success.

## 3. Metrics and decision

- [x] 3.1 Produce 250 arm-level rows, 0 failures, 50/50 valid Persona scenarios and 0 parse errors.
- [x] 3.2 Report point, quantile, interval, ranking, latency and Persona evidence metrics.
- [x] 3.3 Write the unique route decision and synthetic non-extrapolation boundary.
- [x] 3.4 Save redacted Judge request, raw output, parsed result and hashes.

## 4. Handoff

- [x] 4.1 Update Content simulation and handover documents with the final decision.
- [x] 4.2 Record the runtime/spec gap and the required real-data gate.
- [x] 4.3 Validate all OpenSpec artifacts in strict mode.

## 5. Parser-budget regression and third-round rerun

- [x] 5.1 Reproduce the reported Persona parse/fallback failure with a red-capable A/B probe and rank falsifiable causes.
- [x] 5.2 Optimize only the temporary harness request budget/replay controls; preserve fail-closed Persona semantics and do not edit business code.
- [x] 5.3 Rerun all 50 scenarios across five arms with the corrected budget and persist a provenance/output manifest.
- [x] 5.4 Run bounded same-parameter repeat stability (10 single-batch repeats), record checkpoint/timeout/retry metadata, and report factor-bound saturation.
- [x] 5.5 Update the report/design/spec with root cause, corrected route decision and synthetic-only non-extrapolation; validate the change in strict mode.
