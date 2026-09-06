## Purpose

定义小红书与公众号草稿的证据确认、只读公开核验和人工发送边界；事实核验矩阵必须关联 Requirement、Scenario、实现文件、测试文件和真实证据。
## Requirements
### Requirement: 双平台事实核验必须可追踪并串行收口
系统 MUST 为每个任务和 Requirement/Scenario 建立实现、测试和真实证据映射；缺失时不得归档。
#### Scenario: 事实核验矩阵不完整
- **WHEN** 任一映射或证据缺失
- **THEN** 审计结论为“不适合归档”，不得通过勾选 tasks.md 收口

### Requirement: Draft confirmation is evidence-backed
公众号 `draft_saved` MUST 由同一 `appmsgid` 的列表、详情、草稿状态和时间窗共同确认。
#### Scenario: 列表和详情确认同一 ID
- **WHEN** 列表发现候选且详情返回同一 `appmsgid` 的 draft 状态
- **THEN** 才允许写入 `draft_saved`

### Requirement: Draft creation is once per publishing job
The system MUST count preflight failure, execution failure, timeout, and ambiguity as the publishing job's single draft-write attempt; after any attempt, product callers may only read history, open an available existing draft, record a user send confirmation, or save a manual metric snapshot.

#### Scenario: Any outcome after the first attempt
- **WHEN** a draft-write TaskRun has been created for the publishing job, regardless of its outcome
- **THEN** the system MUST NOT invoke another draft creation command and MUST NOT start public polling, candidate attribution, reconciliation, or platform metrics scraping

### Requirement: Local draft handoff reuses the account browser session
小红书 `local_draft_saved` MUST 不要求 `remote_id`；`s:<uuid>` MUST 只存在服务端证据，不能进入公共 DTO。
#### Scenario: 同一 Profile 人工交接
- **WHEN** 本地草稿已确认且用户打开草稿
- **THEN** 使用同一 Profile，系统不执行发布

### Requirement: Local draft availability is independent from history
系统 MUST 在账号或 Profile 删除后保留历史成功，并将 availability 标为 `unavailable`。
#### Scenario: 删除账号
- **WHEN** 平台账号被删除
- **THEN** 历史 TaskRun/evidence 保留，手动交接禁用并记录原因时间

### Requirement: Local draft capacity is checked before writing
系统 MUST 在平台写入前检查小红书本地图文草稿容量，达到 100 条即拒绝。
#### Scenario: 容量已满
- **WHEN** 基线包含 100 条图文草稿
- **THEN** 不调用平台写入命令

### Requirement: Draft confirmation is no-direct-publish
WeChat Official Account and Xiaohongshu UI/API MUST NOT provide direct publish, freepublish, broadcast, or any system-controlled final-send action; the supported post-draft action is an audited user confirmation only.

#### Scenario: User sends a draft
- **WHEN** a draft needs to become public
- **THEN** only the user acts on the platform and later records `user_confirmed_sent`; the system does not verify or perform the send

### Requirement: Confirmation evidence is sanitized and replayable
The system MUST preserve sanitized draft responses, time window, TaskRun, evidence presence, and the user-confirmation actor/time audit while hiding cookie, token, local key, full remote ID, and artifact references from ordinary DTOs.

#### Scenario: Ordinary DTO reads a user-confirmed job
- **WHEN** an ordinary user reads a `user_confirmed_sent` publishing job
- **THEN** the response includes safe draft and user-confirmation status/timestamps but excludes remote ID, artifact refs, local draft key, cookie, and token

### Requirement: Official Account adapters must declare their evidence level
公众号浏览器 profile 路径 MUST 在缺少稳定 ID 或详情确认时保持未确认；API `media_id` 仅在 `/draft/get` 后可用。
#### Scenario: 只有列表标题和时间
- **WHEN** OpenCLI 列表没有可确认 ID 或详情
- **THEN** 不得写入 `draft_saved`

### Requirement: Official Account drafts are creation-type aware
系统 MUST 只支持 article；缺封面、plain_text、未知类型和 `save attempted` 均不得写入 `draft_saved`。
#### Scenario: 不支持的 payload
- **WHEN** 缺封面、类型为 plain_text/unknown 或状态为 save attempted
- **THEN** 在平台 I/O 前停止或返回 `manual_required`

### Requirement: User-confirmed sending is an audited user assertion
The system MUST allow an authenticated user to mark a draft-backed publishing job as `user_confirmed_sent` and MUST record the actor and confirmation time without requiring a remote ID or claiming platform verification.

#### Scenario: User confirms a platform send
- **WHEN** a user confirms that they sent a Xiaohongshu or WeChat Official Account draft
- **THEN** the system records `user_confirmed_sent`, actor, and confirmation time and displays `用户已发送（未由平台核验）`

#### Scenario: Confirmation has no remote ID
- **WHEN** the draft is `local_draft_saved` or otherwise has no public platform ID
- **THEN** user confirmation succeeds without synthesizing `remote_id`, public URL, or `completed`

#### Scenario: Failed or ambiguous draft attempt
- **WHEN** a publishing job has only `failed`, `manual_required`, or ambiguous execution evidence and no `local_draft_saved`/`draft_saved` fact
- **THEN** the system rejects user send confirmation and preserves the attempt history unchanged

#### Scenario: Confirmation is retried
- **WHEN** the same or another authorized caller repeats confirmation after `user_confirmed_sent` exists
- **THEN** the system returns the first confirmation result without changing its actor or time

#### Scenario: Historical platform completion is read
- **WHEN** a historical job already has platform-confirmed `completed`
- **THEN** the system preserves that platform fact and does not add or require a user-confirmation overlay

### Requirement: User confirmation preserves the underlying draft fact
The system MUST preserve the prior draft status, confirmation scope, TaskRun, evidence availability, and safe error history after recording `user_confirmed_sent`.

#### Scenario: Local draft becomes user-confirmed sent
- **WHEN** a `local_draft_saved` job receives user confirmation
- **THEN** the same-Profile local evidence remains auditable and is not relabeled as platform-confirmed `draft_saved`

### Requirement: Automatic recovery routes are outside the product contract
Ordinary public polling, candidate confirmation, reconciliation, and metrics-sync requests MUST return `410 PLATFORM_AUTOMATION_DISABLED`, MUST NOT create TaskRuns, and MUST leave completed historical records readable.

#### Scenario: Queued legacy automation has not executed
- **WHEN** an old public-observation or metrics TaskRun is still queued after rollout
- **THEN** the worker does not execute it and records the stable disabled-product reason without rewriting completed history
