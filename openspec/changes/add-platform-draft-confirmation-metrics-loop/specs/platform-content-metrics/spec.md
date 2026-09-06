## ADDED Requirements

> **Historical / superseded (2026-08-09)**: This change's automatic polling, candidate attribution, reconciliation and 24-hour metrics pull are not supported product scope. The current manual-feedback contract and Content handover take precedence. Its checked tasks remain historical evidence only and MUST NOT be used to reopen automatic collection or top-level `interactions`.

### Requirement: 双平台指标闭环必须以事实核验为前置
系统 MUST 只从 `completed` 且具有真实平台 remote ID 的发布任务启动公众号或小红书指标读取；`local_draft_saved`、`draft_saved`、标题候选、时间候选和人工未确认候选均不得启动指标任务。`completed` 后 MUST 复用现有 TaskRun 调度 24 小时自动读取，并与手工刷新通过同一唯一键去重，不能并发产生重复指标快照。

#### Scenario: 草稿态不得启动指标
- **WHEN** 任务状态为 `local_draft_saved` 或 `draft_saved`，或 remote ID 为空
- **THEN** 指标接口拒绝创建 TaskRun，已有草稿历史保持不变，指标字段保持 null

#### Scenario: 完成态自动与手工读取去重
- **WHEN** 任务首次进入 `completed`，同时存在 24 小时自动计划和用户手工刷新
- **THEN** 系统复用现有 metrics TaskRun 唯一键，最多保留一个等价执行，保留最新成功快照及 source/observed-at/evidence

### Requirement: Metrics pulls use confirmed remote IDs
The system MUST create a metrics pull only for a publishing job whose external execution ledger contains a confirmed non-empty platform remote ID and account context.

#### Scenario: Confirmed content is pulled
- **WHEN** a user manually requests a metrics refresh for a confirmed publishing job
- **THEN** the system creates a retryable metrics TaskRun keyed by platform account and remote ID and displays its status in the publish center

#### Scenario: Unconfirmed content is pulled
- **WHEN** a user requests metrics for a job with no confirmed remote ID
- **THEN** the system rejects the request or marks it manual-required and does not match content by title alone

### Requirement: Metrics map to the existing Content contract
The system MUST normalize platform responses into the existing `actual_metrics.content_performance` and publishing metrics fields without introducing a parallel ROI contract. The nested performance DTO MUST support `clicks` as an observed counter while retaining the existing fields.

#### Scenario: Platform supplies supported counters
- **WHEN** a read-only adapter returns supported impressions, interactions, conversions, revenue, cost, or published-at fields
- **THEN** the system stores the normalized values with source, observed-at, and evidence references through the existing publishing service

#### Scenario: Platform omits a counter
- **WHEN** a platform response does not contain one of the formal metrics fields
- **THEN** that field remains null and is not estimated from another counter or interaction rate

#### Scenario: Platform supplies clicks
- **WHEN** a platform response contains a numeric clicks counter
- **THEN** the system stores it as `content_performance.clicks` with source, observed-at, and evidence references, and MUST NOT copy it into top-level `interactions` or use it for ROI

### Requirement: Metrics are read-only and retryable
The system MUST read existing public content only, provide a manual trigger and retry path, and never invoke direct publishing while collecting metrics.

#### Scenario: Public content is confirmed
- **WHEN** an external execution advances to `completed` with a real remote ID
- **THEN** the system schedules one existing metrics-pull TaskRun for 24 hours later and keeps manual refresh available before and after that snapshot

#### Scenario: Metrics collection succeeds
- **WHEN** the adapter reads an existing public content detail successfully
- **THEN** the TaskRun completes, the normalized snapshot is visible to reports, and the evidence reference is retained

#### Scenario: Metrics collection fails transiently
- **WHEN** the adapter times out or returns a retryable error
- **THEN** the TaskRun is marked retryable with the last error and prior successful snapshot remains unchanged

#### Scenario: Automatic and manual pulls overlap
- **WHEN** a manual metrics pull is active when the 24-hour automatic pull becomes due
- **THEN** the existing TaskRun idempotency path MUST avoid concurrent duplicate reads for the same job, remote ID, and observation window, while retaining the latest successful snapshot

### Requirement: ROI consumers preserve current semantics
The system MUST leave Oransim predictions unchanged and allow reports/strategy learning to consume only the existing valid ROI sample rules.

#### Scenario: Metrics become a valid ROI sample
- **WHEN** a pulled snapshot has positive cost and revenue or conversions
- **THEN** existing report and strategy-learning services may use it under their current validity and sample-threshold rules

#### Scenario: Metrics are incomplete
- **WHEN** a snapshot lacks cost or lacks both revenue and conversions
- **THEN** reports may display available counters, but ROI learning excludes the snapshot as it does today
