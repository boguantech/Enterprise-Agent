# Oransim synthetic benchmark: final engineering decision

> Decision status: final. This report contains only the current decision and its supporting corrected-run evidence.

## Decision

- Efficiency profile: `lightgbm_fast` (plain LightGBM).
- Production accuracy profile: `lightgbm_persona_accuracy` (plain LightGBM plus real Oransim LLM-backed Soul voting and bounded calibration).
- `legacy_hawkes` is retained only as a controlled migration fallback. `legacy_hawkes_lightgbm_sidecar` is not a product KPI route and never contributes to ROI.
- A Persona result succeeds only when all required Soul records are real `source=llm`, parseable and within the configured coverage rule. Mock, synthetic, fallback, timeout or malformed records fail closed.

The production Persona approval is a product and engineering route decision. Synthetic measurements are not a real-business accuracy claim; the real-data gate remains mandatory.

## Corrected-run evidence

Evidence directory: `C:\Users\24965\AppData\Local\Temp\oransim-synthetic-benchmark-20260807\round3-real-persona-fixed\`

The corrected run evaluated five arms over 50 scenarios and produced 250 arm-level rows, zero arm-level failures, 50/50 valid Persona scenarios and zero Persona parse errors. Persona used API mode, eight Souls, `SOUL_MAX_TOKENS=768`, non-streaming calls and fail-closed validation. The evidence bundle, redacted Judge request, raw response and hashes are stored in the directory above.

| Arm | Revenue MAE | Revenue RMSE | Revenue P35–P65 coverage | Spearman | P@10 | Arm failures |
|---|---:|---:|---:|---:|---:|---:|
| LightGBM | 6.6391 | 18.0675 | 0.24 | 0.8889 | 0.70 | 0 |
| LightGBM + real Persona | 7.0953 | 19.3933 | 0.18 | 0.8889 | 0.70 | 0 |
| Legacy/Hawkes | 4367.5204 | 4374.3636 | 0.00 | -0.2147 | 0.00 | 0 |
| Legacy/Hawkes + real Persona | 3491.5177 | 3497.0740 | 0.00 | -0.2147 | 0.00 | 0 |
| Legacy/Hawkes + LightGBM sidecar | 4367.5204 | 4374.3636 | 0.00 | 0.8889* | 0.70* | 0 |

`*` Sidecar ranking is independent LightGBM evidence; primary KPI and ROI remain Legacy/Hawkes and are not merged.

Plain LightGBM model latency was p50 `0.0203 ms` / p95 `0.0331 ms`. Real Soul scenario elapsed time had median about `4.10 s`, mean `4.70 s`, and p95 about `8.03 s`; these costs are excluded from local model columns and must be included in efficiency decisions.

Audit gap: several successful Soul records have `tokens: null`; exact provider token cost is not a complete benchmark measurement. Route approval is therefore not cost/SLO approval; production integration must add provider usage telemetry.

## Evidence index

- [metadata.json](C:/Users/24965/AppData/Local/Temp/oransim-synthetic-benchmark-20260807/round3-real-persona-fixed/metadata.json)
- [evidence.json](C:/Users/24965/AppData/Local/Temp/oransim-synthetic-benchmark-20260807/round3-real-persona-fixed/evidence.json)
- [soul_evidence.json](C:/Users/24965/AppData/Local/Temp/oransim-synthetic-benchmark-20260807/round3-real-persona-fixed/soul_evidence.json)
- [source_audit.json](C:/Users/24965/AppData/Local/Temp/oransim-synthetic-benchmark-20260807/round3-real-persona-fixed/source_audit.json)
- [judge_request_redacted.json](C:/Users/24965/AppData/Local/Temp/oransim-synthetic-benchmark-20260807/round3-real-persona-fixed/judge_request_redacted.json)
- [judge_result.json](C:/Users/24965/AppData/Local/Temp/oransim-synthetic-benchmark-20260807/round3-real-persona-fixed/judge_result.json)

## Required real-data gate

Before external business claims, collect at least 10,000 scored items or 30 days of real traffic with actual impressions, clicks, conversions and net attributed revenue. Compare both LightGBM profiles on point error, interval quality, ranking, failure rate, end-to-end latency and LLM cost. Re-run when traffic distribution changes. This gate validates the approved route; it does not silently change the route decision.

## Reusable implementation lessons

- Freeze input, model, feature and prompt provenance; persist every Soul source and failure reason.
- Keep model latency, provider latency and total request latency separate.
- Never combine platform KPIs or use sidecar values as ROI inputs.
- Treat the learning loop as bounded strategy calibration until a model artifact or parameter update is actually produced.
