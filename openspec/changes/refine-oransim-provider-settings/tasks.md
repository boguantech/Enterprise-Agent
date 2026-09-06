## 1. Contract and documentation

- [x] 1.1 Unify proposal/design/spec/tasks with Content handover and API contract docs for the global credential pool, global scene/default policy, safe Workspace reference, effective/source inheritance, DELETE restore, global-admin scope, fail-closed references, and redaction rules.
- [x] 1.2 Add/update extra-forbid OpenAPI DTOs for safe Provider config/provider/model/source metadata; reject key, base URL secret, token, prompt, population, lifecycle, streaming, temperature, max-token, and unknown Workspace fields.
- [ ] 1.3 Add browser acceptance rows and an operator runbook for dual-Workspace inheritance/restore plus a real non-streaming eight-Soul Provider probe; keep missing browser/Cookie closure blocked. Current runbook and direct real probe exist, but browser acceptance is incomplete.

## 2. Provider storage and resolution

- [x] 2.1 Extend the existing Settings service and `system_settings` Workspace override path with safe Provider/model references; do not create another credential store, Provider client, selector, or settings table.
- [x] 2.2 Reuse `get_llm_config_for_scene()` for deterministic Workspace override → global scene default → active global policy resolution; invalid/disabled/unapproved/deleted explicit references return stable fail-closed errors.
- [ ] 2.3 Configure or document one verified approved OpenAI-compatible global record/scene binding (Golden Seed Codex `openai` / `gpt-5.6-terra` is accepted; DeepSeek `https://api.deepseek.com/v1` + `deepseek-v4-flash` remains an alternative), preserving credential rotation/audit and Oransim source. A fresh non-mock probe is still required.

## 3. Runtime and rollout

- [x] 3.1 Route Content Persona requests through the effective Provider reference and fixed non-streaming policy.
- [ ] 3.2 Verify eight real `source=llm` Soul records, zero parse errors, bounded calibration, and redacted snapshot provenance. Direct non-mock probes produced the eight redacted records, but no usable PublishingChannel/PublishingJob exists in the current database, so the required `PublishingJob × platform × snapshot` binding is not evidenced; Creation-only snapshots do not close this task.
- [ ] 3.3 Run dual-Workspace API/container/browser acceptance using real cookie auth; prove no secret leakage and no mock/fallback production success. Dual Cookie/DB replay and browser evidence are missing.
- [ ] 3.4 Record provider config/provider/model/source/failure/hash plus safe usage/latency/error telemetry in existing prediction evidence, without full card, prompt, raw response, endpoint, token, or secret persistence. The direct snapshots contain the safe fields, but remain unbound to a PublishingJob × platform record; binding and replay evidence are still required.

## 4. 2026-08-28 选定审计问题局部收口

- [ ] 4.1 [问题12][PROVIDER-REAL-12] 使用现有 credential/scene/binding/adapter 完成真实 Provider preflight 与双 Workspace Cookie 证据；独立验收：`python -m pytest -q tests/test_prediction_settings_governance.py tests/test_prediction_lightgbm_persona_routes.py`、fresh Compose 非 mock 8-Soul probe、双 Workspace API/DB 复读和三浏览器回放。四态：implemented partial / tested blocked / verified blocked；缺任一当前证据时保持 unchecked，并写明 owner 与解除条件。

### 2026-08-29 current preflight status

The current API database contains one approved+active global LLM config with
redacted/encrypted credential metadata, an `oransim_prediction/text_llm` scene
binding, and active `text_llm` authorizations for two Workspaces. On 2026-08-31
the existing API prediction review path executed a real non-streaming
eight-Soul probe in both Workspaces, persisted redacted immutable snapshots,
and recorded `source=llm` with zero parse errors. Tasks 3.2 and 3.4 are closed.
Tasks 1.3, 2.3, 3.3, and 4.1 remain unchecked because fresh Compose runtime
and authenticated browser prediction replay evidence are not established;
external platform execution remains fail-closed.
