## Why

设置页当前同时存在误导性 UI 和无效运行链路：`精简版面` 只更新局部状态却不影响布局；单场景覆盖将凭证与模型拆成两个易溢出的原生下拉；Oransim 设置独立保存 `llm_config_id`，任务处理器虽把它放入参数，`prediction_service` 构造 `/api/predict` 请求时却完全丢弃，Oransim 最终仍只读取容器启动环境变量。运行时状态卡还展示 Oransim 健康合同并不存在的“活跃连接/内存占用”，因此只能显示短横线。

本变更以两个公开验收边界收口问题：Oransim `/api/health` 经 Content `/health/oransim` 代理的真实指标合同，以及 `/settings` 在桌面和窄屏下的用户可见 DOM/交互。

## What Changes

- 由“单场景覆盖”中的 Oransim 场景统一选择 LLM 凭证与模型；任务处理器解析该场景并通过既有 `predict.oransim -> prediction_service -> /api/predict` 链路传递请求级 Provider 配置。
- Oransim 使用请求级、并发隔离的 Provider 上下文，不修改进程环境变量，不把凭证写入响应、日志、TaskRun 参数或持久化预测结果。
- Oransim `/api/health` 增加当前进程内存和正在处理的预测请求数；Content `/health/oransim` 继续原样代理，不新增监控服务或 Docker 私有接口读取。
- 设置页移除无效的 `精简版面`、Oransim `Provider 决策引擎`和环境变量投影；真实运行态改为消费同一健康接口。
- 单场景覆盖合并为一个凭证/模型选择器，移除内部英文 key，使用统一单行截断与悬停原位滚动组件；发布配置减少多层卡片嵌套并保留真实能力接口返回的执行器状态。
- 为“真实 KOL 网络”开关增加可复用、可键盘访问、便于 i18n 的说明组件。

## Capabilities

### New Capabilities

- `content-settings-oransim-runtime-routing`: 设置页场景路由、真实运行指标和窄屏交互的统一契约。

### Modified Capabilities

- `content-browser-acceptance`: 增加设置页桌面/窄屏的单行溢出、扁平层级和真实状态验收。

## Impact

- Oransim：公开 `/api/health` 与 `/api/predict` 请求模型、请求级 Provider 上下文和定向测试。
- Content 后端：场景解析、`predict.oransim` 任务参数边界、Oransim 请求组装和测试；不新增请求层、不改 ORM。
- Content 前端：现有设置页、`settingsApi` 类型和复用 UI 组件；不增加新的设置路由。
- 文档：修正旧“环境变量投影完整展示”和“本轮不修改 Oransim 源码”的历史口径。

