# Design: isolated Oransim pipeline benchmark

## Execution boundary

The harness runs outside the repository, freezes one OrancBench input snapshot and seed `42`, and writes metadata, evidence, Soul records and Judge material to the reported temporary directory. It does not mutate Content or Oransim source.

## Candidate composition

Five arms are evaluated on identical scenarios: plain LightGBM; LightGBM plus real Soul calibration; Legacy/Hawkes; Legacy/Hawkes plus real Soul calibration; and Legacy/Hawkes with an independent LightGBM sidecar. The sidecar never merges KPI or ROI.

## Persona evidence contract

Persona requires API mode, real `source=llm`, parseable responses, prompt/card hashes, provider/model, temperature, token limit, latency and calibration inputs. Missing, mock, synthetic, fallback or malformed records fail closed. The corrected run uses eight Souls, `SOUL_MAX_TOKENS=768`, Soul temperature `0.7`, non-streaming calls and explicit timeout/retry controls; the Judge temperature is `0`.

## Metrics

Each arm reports MAE, RMSE, Pinball, p35–p65 coverage, revenue Spearman, precision@10, latency p50/p95/mean, throughput and failures. Persona additionally reports Soul-level source, parse status, factor distribution, provider latency and token evidence. Synthetic metrics are engineering evidence only.

## Final selection rule

Product engineering freezes `lightgbm_fast` for efficiency and `lightgbm_persona_accuracy` as the formal production accuracy route. This is a route decision, not a claim that Persona wins every synthetic metric. Production integration must retain a real-data acceptance gate, provider usage telemetry and fail-closed behavior; it must not substitute a mock Persona proxy.

## Runtime gap to be implemented separately

The current Content prediction service still calls Legacy/Hawkes and the current profile contract accepts only the old profile. A follow-up change must add `lightgbm_fast` and the approved `lightgbm_persona_accuracy` profile, a real-Persona fail-closed adapter, prediction mode/model/feature/input provenance, immutable `PublishingJob × platform × prediction snapshot` storage, and report/ROI consumers that never merge sidecar or platform interaction totals. The route approval is recorded as a product decision; implementation and real-data acceptance remain separate gates.
