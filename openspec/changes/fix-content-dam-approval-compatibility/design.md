## Context

`publishing_jobs` 同时承载审核状态和后续平台草稿执行门禁，历史模型要求 `review_channel_id` 非空。为让没有外部审批通道的工作区继续流转，当前分支新增了 `internal_self_review` 隐藏通道，并把它伪装为 review 已送达。该实现把“当前无需等待 DAM”的产品决策错误地编码成了一条通知通道，也让未来 DAM 正式接入和当前兼容期难以区分。

DAM 提供方给出的目标接口以 `/api/v1/dam/{workspace_id}/review-tasks` 为主，状态为 `pending_review / approved / rejected`。对方代码当前尚未落地，本轮只保证 Content 契约和状态能够兼容，不发送网络请求。

## Goals / Non-Goals

**Goals:**

- 删除系统自审通道及其所有运行时分支。
- 在不依赖 DAM、飞书或通知通道时，持久化“已审核待发送”的 publishing job。
- 让兼容期和未来 DAM 正式期互斥、可审计，禁止失败后静默通过。
- 保持发布中心和真实小红书草稿执行继续复用现有 publishing job/executor。
- 彻底清理历史系统自审通道及其关联审核 job。

**Non-Goals:**

- 不实现 DAM 后端、代理接口、上传任务或回调发送器。
- 不在兼容期生成 DAM review task id、remote ref 或外部证据。
- 不新增审批数据模型、第二套发布账本或前端请求层。
- 不放宽平台账号、真实草稿 remote_id 和证据门禁。

## Decisions

### 1. 使用可空 review_channel_id 表达“未经过通知通道”

`publishing_jobs.review_channel_id` 改为可空，`channel_id` 兼容字段同步允许为空。空值有且只有两类含义：DAM 兼容期直接确认的 job，或历史迁移中明确无通知通道的 job。普通 `POST /publish/jobs` 仍要求真实 `review_channel_id`，只有 review-list 的兼容提交路径可创建空值。

选择可空字段而不是另建内部 channel，是因为 channel 表必须只承载真实可配置的审批/通知通道。选择复用 publishing job 而不是把状态写进 Creation JSON，是因为 executor 已以 confirmed publishing job 为门禁和主账本。

### 2. 兼容提交在后端单事务完成

review-list 提交在创建 job 时直接写入：

- `review_status=delivered`
- `approval_status=confirmed`
- `dispatch_status=not_requested`
- `review_delivered_at=now`
- `confirmed_at=now`
- `payload_snapshot.review_mode=dam_compatibility_bypass`

该状态表示 Content 当前规则已确认、可以进入平台草稿配置，不表示外部 DAM 审核成功。前端不再为每条 job 二次调用 `confirm`，避免部分成功和多请求事务裂缝。

### 3. 未来 DAM 正式模式不得回退到兼容模式

未来启用 DAM 时，提交必须真实创建 `review_tasks` 并保持 `approval_status=pending`，随后由回调映射 `approved/rejected`。DAM 请求超时、失败或响应不完整时必须返回失败并保留待审核/失败状态，绝不能调用兼容确认路径。

本轮不新增运行时开关；当前 review-list 固定使用兼容模式，已有 `/dam-review` 与 `/publish/callback` 仅保留未来契约。后续启用 DAM 必须通过独立 change 明确切换。

### 4. 历史数据使用显式后台清理

清理脚本先统计，再在事务中删除 `adapter_type=internal_self_review` 的渠道及所有关联 publishing job、相关 publish TaskRun。creation、review batch、workspace、platform account 和外部 executor 记录不在删除范围。脚本不在 API 请求中自动执行。

## Risks / Trade-offs

- [可空 channel 影响旧序列化] -> 更新模型、响应 schema、OpenAPI 和前端类型，普通 channel 创建接口仍保持必填。
- [兼容状态被误解为 DAM 已通过] -> 使用明确 `review_mode`，页面只显示“已审核待发送”，不写 `remote_refs.dam_review`。
- [清理关联 job 可能丢失历史] -> 用户已确认彻底清理；脚本提供 dry-run 统计和显式 `--execute`。
- [未来 DAM 上线误用兼容路径] -> 规格要求两种模式互斥，真实 DAM 接入必须另开 change 并增加失败不通过测试。

## Migration Plan

1. 先部署可空列 migration 与兼容提交代码。
2. 验证新提交不创建 channel、单事务生成 confirmed job。
3. dry-run 统计历史系统自审 channel/job/task 数量。
4. 备份后显式执行清理。
5. 回滚代码时先停止新提交；数据库列可保持 nullable，避免回滚前清理数据时失败。

## Open Questions

无。已确认允许表结构调整、当前不调用 DAM、历史系统自审数据彻底清理。
## 2026-07-18 Blocker Overlay

The compatibility design is retained as the Content-side boundary, but verification is blocked because the real DAM domain code and callback runtime are not present. Do not implement a DAM adapter, do not call a guessed endpoint, and do not mark tasks 5.1–5.3 complete from static evidence. The only permitted follow-up in this state is documentation of the blocker and preservation of the channel-free compatibility contract.
