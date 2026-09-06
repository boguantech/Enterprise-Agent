## 1. Contract and persistence

- [x] 1.1 Replace the old prediction profile enum with `lightgbm_fast` and `lightgbm_persona_accuracy`; reject unknown and sidecar profiles.
- [x] 1.2 Add immutable prediction snapshot and provenance storage keyed by PublishingJob × platform × snapshot.
- [x] 1.3 Add migrations, schemas and API tests for source, mode, versions and failure reasons.
- [x] 1.4 Add active/approved global Provider governance and safe Workspace provider/model references.

## 2. Runtime adapters

- [x] 2.1 Integrate shipped LightGBM inference with deterministic feature/version checks.
- [x] 2.2 Integrate real Soul voting and bounded calibration with fail-closed semantics.
- [x] 2.3 Keep Legacy/Hawkes only as controlled rollback and forbid sidecar KPI/ROI merges.

## 3. Consumers and rollout

- [x] 3.1 Update strategy/report consumers to use the selected snapshot and direct-attribution ROI.
- [x] 3.2 Add real-data shadow/backtest evidence gate for at least 10,000 items or 30 days before making external accuracy/effectiveness claims; do not use it to block basic route availability.
- [ ] 3.3 Run container, API and browser acceptance with no mock/synthetic production result. The authorized Golden Seed Codex OpenAI-compatible Provider is an accepted real source when injected through the global secret path; Oransim must run non-mock and the current revision must provide authenticated browser replay evidence.
- [x] 3.4 Update Content handover and simulation docs after each implementation milestone.
- [ ] 3.5 [Wave4 owner] Remove legacy prediction settings UI and expose only the Chinese “快速仿真/人格仿真” paths, effective/source inheritance and restore inheritance; this prediction owner supplies requirements/acceptance only and does not modify the Settings page.
  - 当前 run revision：`HEAD 11b1634eb545aa36eca30a71076eabe5a002dfd5` 加当前工作区改动；`implemented/tested` 已成立，Settings Chromium/WebKit 双 Workspace 真实 Cookie、桌面/窄屏、保存/刷新/恢复继承、effective/source 与稳定 401/403 已 `verified`。整体保持 `[ ]` / `verified=blocked`；Publish 缺合法不可变 snapshot fixture，Firefox runtime 在 `browserContext.newPage` 阶段阻断。解除条件：`PUBLISH-SNAPSHOT-01` 提供合法不可变 `PublishingJob × platform × prediction snapshot` fixture，`UI-ENV-FIREFOX-01` Firefox runtime 恢复后，在同一 revision 重放 Publish/Reports/Settings 并复读 DB、刷新和清理；详见 Wave4 change-local evidence。

## 4. 2026-08-28 选定审计问题局部收口

- [ ] 4.1 [问题12][PROVIDER-REAL-12] 补齐真实 `source=llm` Persona response、顶层/逐 Soul 零 parse-error 门禁、immutable snapshot binding、脱敏 provenance 与 fail-closed 证据；独立验收：定向 prediction/settings suite、真实 8-Soul probe、双 Workspace Cookie/DB 复读。2026-08-31 两 Workspace 的 API Cookie probe 已产生 `source=llm`、零 parse error、immutable snapshot；fresh Compose runtime 与 authenticated browser prediction replay 尚未形成，故四态为 implemented / tested / verified partial / blocked，保持 unchecked。
