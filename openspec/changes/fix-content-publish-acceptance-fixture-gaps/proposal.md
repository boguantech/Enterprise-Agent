## Why

发布、报告、策略仿真和助手的矩阵项不是单纯“没有点击”，而是缺少不污染真实历史的合法前置事实和独立持久化/清理证据（`ISSUE-23/24/25/26`，矩阵 `PUBLISH-02`、`PUBLISH-05~07`、`REPORT-02`、`SIM-02`、`ASSIST-01~04`）。需要一个实现型 change 统一 disposable fixture、内部状态验收和真实账号只读边界，避免用历史 job、mock channel、占位 remote ID 或伪造平台发送来填绿。

## What Changes

- 建立 `acceptance-` disposable Content fixture 工厂/清理协议，优先复用现有 API/服务；必要时只允许受审计的 seed 前置事实，不直接 SQL 注入成功状态。
- 支持无外部平台写入的 Content-only draft-backed fixture，用于确认门禁、`user_confirmed_sent` 幂等、手工累计 metrics、报告/ROI 和策略评审的内部语义验证；不伪造平台 remote ID、真实发送、Provider completed 或真实用户事实。
- 修正发布中心在无账号/无合法前置时的阻断提示、普通 DTO 私密投影和手工指标状态显示，继续隐藏 direct/freepublish/broadcast 和旧自动化入口。
- 为 Reports/Strategy Simulation/Assistant 建立可命名、可复读、可清理的 Creation/PublishingJob/Review/Thread/Memory fixture 与证据记录。
- 真实小红书/公众号账号在本 change 只做只读草稿/发送列表/后台统计核查；不创建新草稿、不代人工发送、不恢复 public poll/candidate/metrics 自动链。
- 只重跑绑定矩阵 ID，证据包含真实请求、状态变化、数据库/API 复读、刷新复读和精确清理，最后再做全量回归。

## Capabilities

### New Capabilities

- `content-acceptance-fixture-isolation`: 可清理内部 fixture、状态门禁、证据索引和真实外部事实隔离。

### Modified Capabilities

None. 当前手工发送/指标的产品语义沿用已归档的 `platform-draft-confirmation`、`platform-content-metrics` 和 `platform-metrics-catalog`；本 change 不创建第二套账本、TaskRun、metrics payload 或证据目录。

## Impact

- Backend：fixture 工厂/清理、publish/reports/strategy-simulation/assistant 的内部状态和安全 DTO 投影。
- Frontend：发布中心、报告、策略仿真、助手的状态/空态/失败/刷新复读；继续使用 `contentApi`、`publishApi`、SWR 和现有证据抽屉。
- Acceptance：内部 fixture 可写可清理；真实平台账号只读；真实 cookie 登录；browser playbook 固定列记录证据。
- Lifecycle：`add-platform-draft-confirmation-metrics-loop` 保持 superseded/blocked，不由本 change 恢复自动公开观察或指标抓取。
