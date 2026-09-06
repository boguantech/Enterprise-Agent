## Context

当前 `SystemSetting(key="oransim")` 保存 `llm_config_id`，`task_service._handle_oransim_predict` 将其复制到 `merged_params`，但 `prediction_service.build_prediction_payload` 不读取该字段，Oransim `PredictRequest` 也没有 Provider 配置字段。该配置因此从未影响真实请求。另一方面，现有 `model_scene_configs`、`get_llm_config_for_scene()` 和设置页“单场景覆盖”已经提供凭证与模型的唯一可复用解析能力。

Oransim `/api/health` 已返回人口、灵魂、KOL、LLM 和优化器真实状态，但没有进程内存或处理中请求数。Content `/health/oransim` 当前只是包装 `{"status":"ok","runtime":...}`，应继续保持代理职责。

## Conflicts And Resolution

1. `docs/Content/07-API契约.md` 旧口径要求 `/settings/oransim/env` 在页面完整展示。新结论明确该投影不是运行时配置源，设置页不得展示。本变更保留接口作为兼容诊断面，但移除前端消费并标记弃用。
2. `docs/Content/10-Oransim能力复用映射.md` 旧口径写明“不修改 Oransim 源码”。真实健康指标和请求级 Provider 无法由 Content 可靠推断，因此本轮显式授权只修改 Oransim 的公开健康合同、请求模型与请求级上下文；仿真算法、数据模型和结果合同不变。
3. Oransim 设置中的 `llm_config_id` 与单场景覆盖构成两个事实源。删除前者的 UI 和运行消费，单场景覆盖 `oransim_prediction + text_llm` 成为唯一来源；未覆盖时复用现有全局活动凭证。

## Decisions

### 1. Request-scoped Provider, never process-global mutation

Content 在任务执行时通过 `get_llm_config_for_scene(db, "oransim_prediction", "text_llm")` 解析显式场景覆盖；为空时复用现有全局活动凭证。只在向内部 Oransim `/api/predict` 发起请求时构造 Provider 信封。TaskRun params、Creation、review、日志和响应不得保存 API key。

Oransim 在同步预测线程内安装 `ContextVar` Provider 覆盖并在 `finally` 中恢复。Provider 实例按请求配置创建，不改 `os.environ`，避免并发请求互相污染。健康接口只报告是否存在请求覆盖，不返回凭证或 Endpoint。

### 2. Public health contract is the only runtime metric seam

Oransim `/api/health` 增加：

- `runtime.process_memory_bytes`：当前进程 RSS
- `runtime.inflight_predictions`：当前正在执行 `_predict_sync` 的请求数

Content `/health/oransim` 原样嵌套代理 Oransim JSON，不读取 Docker socket、不另起采集器。前端只显示这些真实字段以及既有 `population / souls / kols`，不再显示不存在的指标。

### 3. One scene selector, one external meaning

单场景卡片只保留一个组合选择器：`跟随全局默认` 或“凭证标签 / 模型”。选择后仍通过现有 `PUT /settings/llm/scenes` 保存 `config_id + model_name`。内部 `scene_key`、`model_type` 不进入用户可见 DOM。

复用全局 `OverflowMarquee` 处理单行省略与悬停原位滚动；复用 `NativeSelect` 的设计 token，不建立第二套下拉样式。

### 4. Settings information density

设置主面板保留单层容器。发布配置中的步骤使用分区标题、分隔线和必要的可交互行，不再为每层重复添加白底、圆角、边框和阴影。能力状态徽标保留，因为它来自 `/api/v1/publishing-executors/capabilities` 的 worker readiness、配置和网关真实判断，不是写死文案；只调整为紧凑状态摘要。

### 5. TDD seams

- Backend seam：Oransim `GET /api/health` → Content `GET /health/oransim`；Content `predict.oransim` → Oransim `POST /api/predict` 请求体和请求级 Provider 行为。
- Frontend seam：`/settings` 桌面与窄屏的用户可见 DOM、键盘/点击交互和网络请求；不测试 React 私有 state 或内部组件实现。

## Non-Goals

- 不新增监控服务、Docker socket 读取、Provider 存储表或第二套请求层。
- 不把 API key 写进公开 OpenAPI 响应、健康接口、浏览器或持久化任务参数。
- 不修改 Oransim 的预测算法、ROI 结果或 Content ORM。

