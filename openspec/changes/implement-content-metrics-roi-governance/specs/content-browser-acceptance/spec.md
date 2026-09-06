## MODIFIED Requirements

### Requirement: Reports 和 Strategy Simulation 必须保持 ROI 口径

Reports、Strategy Simulation 和学习状态 SHALL 只使用 PublishingJob 已选择的 prediction snapshot、直接归因净收入和实际花费计算真实 ROI；`conversion_estimate` 必须作为独立估算字段明确标记，互动率、点击和其他内容表现字段不得代替直接收入进入 ROI、ranking 或学习。Reports 普通页面只显示 `engagement_rate`、中文业务语义和 unavailable reason，不显示完整 context 或已删除的 interactions 字段。

#### Scenario: 预测偏差沉淀方向

- **WHEN** 用户从真实报告行打开策略调整抽屉并保存临时 Strategy Unit
- **THEN** 偏差只基于 selected prediction snapshot 与 direct-attribution actual ROI；conversion estimate 不能显示为真实偏差，保存后真实跳转 Offer 策略 Tab，临时数据可清理

#### Scenario: 状态感知的仿真动作

- **WHEN** 用户选择尚未仿真的 Creation、已有终态的 Creation 或正在执行的 Creation
- **THEN** 主动作分别显示“开始仿真”、“重新评审”或不可重入的“仿真进行中”；三种状态复用同一 review API，不修改预测算法或 snapshot 文件

#### Scenario: 无直接归因 ROI 样本

- **WHEN** 手工表现缺实际花费、缺直接归因净收入或只有 conversions estimate
- **THEN** 页面展示内容表现和明确“转化估算”标签，真实 ROI 为不可计算，不把样本送入 ranking/Oransim/strategy learning

#### Scenario: 互动率不可用

- **WHEN** 报告返回 null engagement rate 和 unavailable reason
- **THEN** 页面显示中文不可用原因，不显示 0%、不猜测 views/followers 分母，也不泄露 numerator/denominator/rule key

## ADDED Requirements

### Requirement: Wave 4 frontend consumes the frozen metrics contract
Wave 4 MUST update only the existing `contentApi` helpers and existing Settings/Reports/Publish pages after the Wave 3 OpenAPI object contract is stable. It MUST remove `interactions`/`total_interactions`/`actual_interactions` types and copy, use catalog Chinese labels, distinguish direct ROI from conversion estimates, and preserve loading/empty/error/denied states without inline mock or simulated success.

Settings 的 Workspace 预测读取 MUST 明确展示已生效值（`effective`）与来源（`source`），编辑草稿不得覆盖最近一次已保存的生效投影。401/403 MUST 显示稳定中文业务拒绝态并隐藏可写表单，不得直出后端错误、字段名或技术状态。Publish 的表现抽屉 MUST 只投影目录已知的中文指标与“内容互动率”，不得遍历展示未知 numeric/raw 字段；Reports 的内容互动率与 KOL 历史互动率保持不同业务语义，不共享公式或标签。

#### Scenario: Workspace 预测设置继承
- **WHEN** 全局管理员读取继承全局默认或已有 Workspace 覆盖的预测设置
- **THEN** 页面分别展示“继承全局默认”或“当前工作空间覆盖”，并以 `effective` 中的两项业务值初始化编辑草稿；恢复继承后重新展示服务端返回的 effective/source

#### Scenario: Workspace 设置权限被拒绝
- **WHEN** API 对设置读取、保存或恢复继承返回 401 或 403
- **THEN** 页面进入同一稳定中文无权限状态并隐藏全部写入控件，不继续保留可编辑草稿，不显示后端 detail、HTTP 状态、Provider/容器/CLI 或其他技术字段

#### Scenario: 发布表现包含内部字段
- **WHEN** 既有 JSON 同时含目录字段、`content_engagement_rate` 和其他 numeric/context 元数据
- **THEN** 页面只显示目录中文标签及百分比形式的“内容互动率”，未知字段和完整 context 保持隐藏

#### Scenario: Frontend contract tests run
- **WHEN** static tests, TypeScript checks, production build, and browser-test code run without a browser lease
- **THEN** they validate the frozen DTO and product copy but do not claim real click acceptance

#### Scenario: Browser lease is unavailable
- **WHEN** no explicit real-browser lease has been acquired
- **THEN** the agent records browser click acceptance as blocked/not-run and MUST NOT open, mutate, or claim a signed-in browser session
