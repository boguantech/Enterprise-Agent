## ADDED Requirements

### Requirement: Isolated reproducible execution

The benchmark SHALL execute outside the repository with one frozen input snapshot, fixed seed and complete model, feature, dependency and runtime provenance.

#### Scenario: Frozen run
- **WHEN** a run completes
- **THEN** metadata contains the input hash, source commits, model and feature versions, seed, population and Soul settings, provider/model settings and the temporary evidence directory.

### Requirement: Five-arm comparison

The benchmark SHALL evaluate `lightgbm`, `lightgbm_persona_real`, `legacy_hawkes`, `legacy_hawkes_persona_real` and `legacy_hawkes_lightgbm_sidecar` on the same scenarios; the sidecar SHALL remain independent of primary KPI and ROI.

#### Scenario: Real Persona arm
- **WHEN** a Persona arm is evaluated
- **THEN** every accepted scenario has real `source=llm` Soul records, parseable votes, bounded calibration and per-Soul provenance.

#### Scenario: Fail closed
- **WHEN** any required Soul is mock, synthetic, fallback, missing or malformed
- **THEN** the scenario fails and is excluded from Persona success; no imputed Persona success is emitted.

### Requirement: Quantitative evidence

The report SHALL include per-arm latency, throughput, failures, MAE/RMSE, Pinball, interval coverage, revenue ranking and Persona source/parse/factor/token evidence.

#### Scenario: Complete corrected run
- **WHEN** the approved corrected run is consumed
- **THEN** it contains 250 arm-level results, 0 failures, 50/50 valid Persona scenarios and 0 Persona parse errors.

### Requirement: Single route decision

The benchmark handoff SHALL record one current engineering decision: plain LightGBM for efficiency and LightGBM plus real Persona for the formal production accuracy route. Legacy/Hawkes is migration fallback only; sidecar values SHALL NOT be merged into ROI.

#### Scenario: Downstream implementation
- **WHEN** Content integrates the decision
- **THEN** it exposes `lightgbm_fast` and `lightgbm_persona_accuracy` as the approved profiles, preserves fail-closed Persona semantics and does not claim synthetic accuracy as business truth.

### Requirement: Real-data gate

The benchmark SHALL require a pre-registered real-data validation gate before external accuracy claims.

#### Scenario: Gate evidence
- **WHEN** production validation is run
- **THEN** it compares both LightGBM profiles on real impressions, clicks, conversions, net attributed revenue, point/interval/ranking quality, failure rate, latency and LLM cost over at least 10,000 scored items or 30 days.

### Requirement: Bounded LLM output and replay controls

The benchmark SHALL record the real-Soul output budget and replay controls, SHALL use a budget sufficient for the declared JSON contract, and SHALL bound timeout/retry behavior for stability probes.

#### Scenario: Output-budget regression
- **WHEN** the same frozen scenario is probed with `max_tokens=250` and `max_tokens=768`
- **THEN** both raw outcomes are retained and malformed/truncated JSON is classified as a contract failure, without attributing it to Persona accuracy

#### Scenario: Bounded stability replay
- **WHEN** a repeated Soul probe is executed
- **THEN** each batch has finite timeout/retry limits, writes incremental checkpoint evidence, and reports valid-run count, parse errors, vote-rate variation and factor-bound saturation separately

#### Scenario: Factor-bound saturation
- **WHEN** the bounded calibration factor reaches `[0.8, 1.2]`
- **THEN** the report includes raw factor, bounded factor and touch-bound rate, and labels the result as a bounded ablation rather than proof of Persona calibration gain
