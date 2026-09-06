# Oransim 能力复用映射

> 相关边界：
> - 当前代码事实、目标口径与补差顺序见 [16-Content代码审计与补差收口方案.md](16-Content代码审计与补差收口方案.md)
> - 自动发布执行层与多平台改写见 [2026-06-22-Content自动发布执行层与多平台改写总决策.md](../decisions/2026-06-22-Content自动发布执行层与多平台改写总决策.md)
> - 平台能力矩阵见 [09-平台能力矩阵-生成分发回传.md](09-平台能力矩阵-生成分发回传.md)

## 已复用能力

| 能力 | Content 承载 | 当前口径 |
|---|---|---|
| 预测任务 | `predict.oransim` TaskRun、`prediction_service.py`、正式 Offer API | 调用现有 Oransim `/api/predict`，保留 `roi/ctr/cvr/revenue/cost/per_platform`；Phase A 要求 Offer `platform_budget_json` 与 `conv_value_cny` 既能通过 `OfferCreate/Update/Response` 读写，也真实进入请求体 |
| 仿真评审 | `strategy_simulation_reviews`、`/api/v1/strategy-simulations/reviews*` | 根据 Oransim 原始 ROI 与 Content 侧平台 multiplier 给出建议制 verdict |
| 发布回填 | `PublishingJob.remote_refs.actual_metrics` | 2026-07-17 起平台表现采用手工累计快照；零/空成本可保存并展示，但只有 `cost > 0` 且存在 revenue 或 conversions 才是学习样本；conversions-only 仍依赖 Offer `conv_value_cny` |
| 学习权重 | `strategy_learning_weights` | `workspace + offer` 单行，平台校准 JSON；不污染 Oransim 原始预测 |
| 展示排序 | `/api/v1/strategy-simulations/ranked-creations` | 返回 `raw_score` 与 Content 侧 `adjusted_score` |
| LLM 场景路由 | `model_scene_configs`、`get_llm_config_for_scene()`、`predict.oransim` | `oransim_prediction + text_llm` 是唯一显式覆盖；未覆盖时跟随全局活动凭证。Provider 配置只在内部 `/api/predict` 请求生命周期内生效，不写入 TaskRun、Creation 或结果 |
| 运行时健康 | Oransim `/api/health`、Content `/health/oransim` | Oransim 提供人口、灵魂、KOL、进程 RSS 与处理中预测数；Content 只做代理，设置页消费同一真实合同 |

## Content 保留但不属于 Oransim 的能力

| 能力 | Content 承载 | 说明 |
|---|---|---|
| 企业/商品规范沉淀 | `offers`、`brandkits`、`knowledge`、`assets` | 这些是 Content 侧内容 grounding，不是 Oransim 提供能力 |
| 平台化内容改写 | `content_studio`、`topic`、`article`、`script` | 当前口径采用提示词模板主导的 Content 内化改写，不由 Oransim 负责 |
| 发布任务与审批 | `/api/v1/publish/*`、`/content/publish` | 当前只覆盖内部 review / dispatch 编排与手工回填，不等于公域平台自动发布 |
| 外部执行层 | 小红书/公众号 OpenCLI browser worker | 只负责账号登录验证与一次草稿创建；人工发送、`user_confirmed_sent` 和手工累计指标与 Oransim 解耦，不再承诺公开轮询或内容表现抓取 |

## 不复用/不实现范围

- 历史“不修改 Oransim 源码”边界在 2026-08-03 被本轮明确收窄：允许修改公开 `/api/health`、`/api/predict` 请求模型和请求级 Provider 上下文，以补齐真实指标与场景路由；仿真算法、`macro_cvr_lift` 和 ROI 结果合同仍不修改。
- 不在代码中固定 Oransim runtime 地址；Content 通过 `ORANSIM_BASE_URL` settings/env 配置访问现有 `/api/predict`。
- 不把设置页 `llm_config_id`、容器环境变量投影或 Docker 私有状态作为 Provider 运行时来源；不为 Oransim 新建 Provider 表或第二套请求层。
- 不实现或调度平台自动采集；公开轮询、候选归因、reconciliation、24 小时指标 TaskRun 和 dashboard 抓取均退出当前产品能力。
- 不使用互动率代理 ROI，不再将 `interactions / impressions` 作为学习目标；KOL `average_roi_p50` 也不得再写入互动率代理，只聚合可计算出的真实 ROI。
- 国内图文种草链自动发布与未来自动回传执行层不属于 Oransim 复用能力；后续应以 Content 外部执行器接入，不把 OpenCLI / `multi-platform-publisher` / `social-auto-upload` 误写为 Oransim 侧能力。
- 小红书 / 公众号的真实草稿箱写入不等于公开发送；`user_confirmed_sent` 只是用户声明，不得作为平台核验事实。13 平台手工表现可展示，但零/空成本或缺少 revenue/conversions 的样本不得进入 Oransim 学习。
