## Context

Content 已有唯一平台目录、唯一手工 metrics PATCH、`PublishingJob.remote_refs.actual_metrics` JSON 账本、prediction snapshot binding、报告和策略校准服务。当前缺口是目录没有规则元数据，写入/报告仍保留 generic interactions，conversions estimate 会被实际 ROI 使用，strategy ranking 仍可能读取 Creation 最新 snapshot。Wave 2 仍持有 prediction snapshot 文件；本 Wave 只能消费既有 binding。

## Goals / Non-Goals

**Goals:**

- 以独立 change 作为 Wave 3 metrics/ROI implementation owner，umbrella 只保留依赖引用。
- 在唯一目录中冻结 aliases、raw fields、rate rules 和财务/时间元数据。
- 在既有 JSON 账本派生一次 engagement rate，并严格分离普通报告与 super-admin diagnostics。
- 一次性删除三个 interactions 兼容键，selected snapshot + direct attribution 驱动 ROI 和学习。
- 用 14 天最新累计去重、总样本 20、平台/内容类型最小 5 的规则稳定计数。
- Wave 3 OpenAPI 稳定后接 Wave 4 现有前端文件，不提前做浏览器点击。

**Non-Goals:**

- 不修改预测算法、LightGBM/Persona 公式、KOL 历史 `engagement_rate` 或 Wave 2 snapshot 文件。
- 不新建 metrics/ROI 表、payload family、outbox、TaskRun 或证据目录。
- 不生成 normalized engagement score，不让 engagement rate 进入首版 ROI 学习。
- 不恢复 24 小时自动拉取、public polling、candidate attribution 或 reconciliation。

## Decisions

### 1. 目录拥有规则，写入服务只执行规则

`platform_metrics_catalog.py` 的 immutable dataclasses 增加 `raw_field_aliases` 和 `EngagementRateRule`；目录 DTO 原样安全投影。报告和前端不实现公式。相较在 report service 按平台 if/else，这能保证写入时的 raw evidence、规则版本和结果一致。

### 2. 继续使用 actual_metrics JSON，不建第二账本

当前快照写到 `actual_metrics.content_performance`，其中保存 raw canonical fields、`content_engagement_rate`、`engagement_rate_context`、snapshot/time/financial metadata；既有 history array 保留先前累计快照。诊断使用写入时生成并保留的 `snapshot_id` 定位 JSON，不引入表。

### 3. DTO 物理删除旧字段并 extra-forbid

从 Pydantic、内部 executor DTO、前端类型和 OpenAPI 删除三个 aggregate fields。请求 DTO 使用 `extra="forbid"`，因此旧客户端得到框架稳定 422；不通过兼容 validator 静默丢弃。迁移递归清理 `publishing_jobs.remote_refs` 中同名 JSON key，不拆分或回填。

### 4. Engagement rate 是存储派生值，不是消费者计算值

写入时按 exact platform/content-type primary rule 校验完整 numerator 和 positive denominator。缺任一字段则保存 null + reason；explicit zero numerator 有效。native fallback 只能来自目录声明。普通报告投影四个安全字段，diagnostic 返回完整 context/raw。

### 5. 财务合同使用 canonical internal keys

请求继续在同一 payload 中接受现有 `cost/revenue/conversions` 以限制迁移面，但写入 canonical `actual_spend`、`direct_attributed_net_revenue`、CNY normalized values 和 `revenue_attribution`。只有 explicit revenue 是 `direct_attribution`；conversions×Offer value 是 `conversion_estimate`，单独展示且不进入 `compute_actual_roi_from_metrics`。

### 6. Consumers join selected snapshot, never latest Creation prediction

报告和学习继续 join `PublishingPredictionSnapshot -> PredictionSnapshot` 并校验 metrics snapshot ID/platform。Ranking 从 PublishingJob binding 选择可审计 snapshot，而不是调用 Creation latest helper。Wave 2 model/schema/migration/service 文件保持只读。

### 7. Latest cumulative dedup occurs at job tuple boundary

现有 API 拒绝 older/equal-conflicting cutoff 并将新值设为 current；学习只读取 current latest snapshot，每个 PublishingJob/platform/content-type 生成一个 sample key。成熟度从 supported send fact 到 snapshot cutoff 精确计算 14×24h。总阈值按 distinct job 20，平台/内容类型阈值按 distinct job 5。

### 8. Authorization reuses Wave 1 roles

普通报告继续按当前 Workspace 授权；diagnostic route 使用 `require_global_admin_user`，并先鉴权后查 snapshot，以避免存在性泄露。无 `include_context` 参数。

## Risks / Trade-offs

- **[Risk] JSON diagnostic lookup is a scan** → 使用 PostgreSQL JSON expression/受限查询先按 snapshot ID 过滤；该接口仅 super-admin 诊断且不作为批量报告。
- **[Risk] 旧客户端因 breaking 422 中断** → OpenAPI object diff、明确迁移说明和一次性清理；不延长 ambiguous compatibility。
- **[Risk] 目录规则证据后续变化** → 每条规则独立 version，历史 context 保留当时版本；不追溯重算历史。
- **[Risk] Existing histories contain incomplete metadata** → 保留 raw facts，标 unavailable/ROI-ineligible，不默认币种、汇率、时区或分母。
- **[Risk] Wave 2 concurrent edits** → 明确禁止修改 prediction snapshot model/schema/migration/service files，只在 report/strategy/publishing consumers 接线。

## Migration Plan

1. 先部署 catalog/DTO 和 consumer-compatible read path。
2. 部署 JSON cleanup migration，递归删除三个旧键；migration 不创建替代键。
3. 切写入 DTO 为 extra-forbid + 新 context，旧客户端立即 422。
4. 切报告/strategy/ROI consumers 和 diagnostic API，生成并审核 OpenAPI object diff。
5. Wave 4 更新现有前端 helper/page/tests，完成静态/typecheck/build；浏览器点击等待租约。

回滚只允许回滚代码读取新字段；migration downgrade 不恢复 ambiguous aggregate keys，避免重新制造不可解释数据。

## Open Questions

无。首版规则、14 天窗口、阈值、权限和删除范围均由本 change 冻结；后续新增平台规则必须通过新 rule version 和独立 change。
