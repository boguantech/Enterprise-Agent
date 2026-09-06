---
linear_story_id:
linear_story_identifier:
linear_story_title:
linear_story_url:
linear_story_state:
linear_team:
linear_project:
---

## Why

当前 Content 指标链仍保留无稳定语义的 `interactions` 聚合、报告侧通用除法和 conversions-only ROI 混称，无法安全解释跨平台互动率或把实际 ROI 与估算值分开。Wave 3 需要一个独立 implementation owner，在不修改预测算法、prediction snapshot 文件或新增指标账本的前提下冻结并实现目录、手工累计快照、报告和 ROI 消费合同。

本 change 暂未绑定 Linear story：仓库没有 `openspec/linear.yaml`，当前会话也没有 Linear 连接器；不得据此虚构 team/project/story。

## What Changes

- 扩展唯一平台指标目录，冻结 shipped label/canonical/executor aliases、raw platform fields、字段别名、互动率 numerator/denominator、`rate_key`、`rate_family`、`rule_version`、币种/时区/汇率和归因窗口合同。
- 在既有 `remote_refs.actual_metrics.content_performance` 保存 `content_engagement_rate` 和同级 `engagement_rate_context`；字段缺失必须记录稳定 unavailable reason，禁止零填充或猜测分母。
- 普通报告只投影安全的 `engagement_rate`、中文语义和 unavailable reason；完整 raw/context 只由 `super_admin` 诊断 API 返回。
- **BREAKING**：一次性删除 `interactions`、`total_interactions`、`actual_interactions` 的请求、存储、报告、前端和 OpenAPI 合同；旧客户端提交稳定返回 422，历史 JSON 只删除旧键、不伪造分项。
- 报告、策略校准和 ROI 消费者只读取 PublishingJob 已选择的 prediction snapshot；ROI 只使用实际花费与直接归因净收入，`conversion_estimate` 只能带显式标签展示且不进入校准。
- 冻结 14 天成熟窗口、最新累计快照、同一 PublishingJob 去重、总样本阈值和平台最小样本规则；互动率不进入首版 ROI 学习。
- 在 Wave 3 OpenAPI 稳定后完成 Wave 4 `contentApi` 前端接线和中文产品语义清理；没有真实浏览器租约时不执行点击验收。

## Capabilities

### New Capabilities

<!-- None. This change deliberately reuses the existing metrics capabilities and ledger. -->

### Modified Capabilities

- `platform-metrics-catalog`: 冻结平台 aliases、raw fields、versioned rate rules 和财务/时间元数据。
- `platform-content-metrics`: 冻结唯一存储、普通/诊断投影、旧字段删除、selected snapshot、ROI attribution 与成熟去重规则。
- `content-browser-acceptance`: 收口 Reports/Publish 前端语义、错误态和无浏览器租约时的验收边界。

## Impact

- 后端：`platform_metrics_catalog.py`、既有 catalog/publish/report DTO 和 API、`publishing_service.py`、`report_service.py`、`strategy_simulation_service.py`、JSON cleanup migration 与定向测试。
- 前端：`frontend/src/lib/api/{settings,reports,publish}.ts`、Settings/Reports 页面及静态/typecheck/build/browser tests。
- 合同：更新 Content OpenAPI 快照；umbrella 11.4–11.6 只引用本 change 的完成状态，不再充当全部 metrics 实现 owner。
- 明确不修改：预测算法、LightGBM/Persona 公式、Wave 2 持有的 prediction snapshot model/schema/migration/service 文件、24 小时自动拉取和任何第二套 metrics payload/ledger。
