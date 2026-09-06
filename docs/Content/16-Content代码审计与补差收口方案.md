# Content 代码审计与补差收口方案

> 状态：审计基线文档
> 日期：2026-06-22
> 适用范围：历史隔离验收记录、当前分支中的 Content 主链真实接线、ROI 学习闭环、自动发布执行层候选审计
>
> Phase E 之后的多平台自动发布执行层、账号绑定、队列审计与内容表现层回传推进见 `docs/Content/17-多平台自动发布执行层代码审计与补差推进方案.md`。`16` 负责当前主仓事实与 ROI / 主链补差，`17` 负责执行层前置决策与后续 phase。
> `/content/script` 回放脚本漂移与脚本到 Oransim 预测慢链稳定性见 `docs/Content/18-回放脚本与Oransim慢链稳定性收口方案.md`；这是进入 Phase F 前需要先消除的前端验收稳定性 P0。
> 页面信息架构、用户可见命名和组件职责以后续 [2026-07-05-内容工坊与发布中心强分层和发布入口后置决策.md](../decisions/2026-07-05-内容工坊与发布中心强分层和发布入口后置决策.md) 与 `openspec/changes/restructure-content-workshop-and-publish-center/` 为准；本文件不再单独定义页面 IA。

## 0. 本轮文档修改内容

本轮先不改业务代码，只做代码级阅读、事实收束和文档落盘。

本轮文档动作：

| 文档 | 动作 | 目的 |
|---|---|---|
| `docs/Content/16-Content代码审计与补差收口方案.md` | 新增 | 作为当前 worktree 的代码事实审计基线 |
| `docs/Content/00-AGENT-HANDOVER.md` | 增补入口索引 | 明确后续实现前先读本审计文档 |
| `docs/Content/07-API契约.md` | 增补入口索引并收口 metrics 请求体 | 避免把尚未进入 schema/service 的字段写成当前契约 |
| `docs/Content/08-功能清单与覆盖核对.md` | 增补审计入口 | 把“当前代码事实”与“功能覆盖盘点”连起来 |
| `docs/Content/09-平台能力矩阵-生成分发回传.md` | 增补审计入口 | 让平台矩阵回链到代码事实审计 |
| `docs/Content/10-Oransim能力复用映射.md` | 增补审计入口 | 区分已复用能力与尚未真正生效的实现 gap |
| `docs/Content/12-策略仿真与学习闭环实现方案.md` | 增补审计入口并细化当前代码口径 | 保持方案文档不再越过当前代码事实 |
| `docs/decisions/2026-06-22-Content自动发布执行层与多平台改写总决策.md` | 增补审计入口 | 把决策文档与当前主仓真实落地状态绑定 |

## 0.1 worktree 迁移同步与 Phase A-G 提交路径核对

本节专门回答一个现实问题：当前实施分支中，哪些实现其实已经从 `reset` 工作区复制过来，哪些只是文档先行，哪些仍然停留在 `reset` 脏改动里尚未真正在 worktree 收口。

### 0.1.1 当前核对结论

- 当前 worktree 有大量文件与 `C:\Users\24965\Desktop\reset` 当前工作区内容一致，说明这次迁移不是“只带走文档”，而是已经同步了相当多前后端实现。
- 但 Phase A-G 并不是整段整段完整迁移；更接近于：
  - 一部分能力已经从 `reset` 的已提交内容或脏改动同步到 worktree
  - 一部分能力在 worktree 中继续分叉演进
  - 一部分能力只在 worktree 中补了新文档或新测试
- 因此后续不应再对 `reset` 做一次“全量覆盖式复制”；正确做法是按 phase 和文件热点逐项比对后合并。

### 0.1.2 来源标签说明

- `已从 reset 已提交内容同步`：该文件在 `reset` 分叉后的提交历史中已存在，且当前 worktree 内容已与 `reset` 对齐。
- `已从 reset 脏改动同步`：该文件在 `reset` 当前未提交改动中存在，且当前 worktree 已同步相同内容。
- `已分叉，不能直接覆盖`：两边都有该文件，但内容已经不同；后续必须人工合并。
- `worktree 独有`：当前只在 worktree 存在，后续应以 worktree 版本作为增量来源。

### 0.1.3 Phase A-G 完成度与提交路径矩阵

| Phase | 当前状态 | 已同步到 worktree 的主内容 | 当前提交路径判断 | 结论 |
|---|---|---|---|---|
| Phase A：ROI 预测入参真正生效 | 本轮补差已收口 | `prediction_service.py`、`task_service.py`、`strategy_simulation_service.py` 与 ROI 回归测试已在 worktree 收口；`Offer` 模型和公开 schema 均已有 ROI 字段 | `predict_creation()` 真实接收 `offer`，`OfferCreate / OfferUpdate / OfferResponse` 暴露 `conv_value_cny / platform_budget_json / learning_rate_gamma / platform_target_roi_json` | 以请求体级单测、Offer schema 测试和前端/OpenAPI 静态测试锁定 |
| Phase B：Metrics 契约与学习刷新 | 本轮补差已收口 | `publish.py`、`publishing_service.py`、`schemas/publish.py`、前端 publish API 与页面都已在 worktree | schema/service 对齐 ROI 主导契约；旧 PUT OpenAPI 修正为 410；PATCH/PUT 已补 ASGI 路由级回归；KOL 均值已从互动率代理纠偏到真实 ROI | 本轮不含 Reports 全量 ROI 化、自动发布或自动回传 |
| Phase C：ROI 学习与策略仿真 API | 本轮收口目标 | `strategy_simulation_service.py`、model/schema、API、前端页与 helper 已落到 worktree | 固定最终规则为 Offer 级总有效样本 `>=20` 激活；平台维度只用 `platform_sample_count / platform_learning_active / platform_multiplier` 解释，不删除旧字段；KOL `average_roi_p50` 只写真实 ROI 均值 | 本轮补齐 runtime review/task 测试、learning-status/ranked 口径、KOL 真实 ROI 与 OpenAPI metrics schema |
| Phase D：Content 主链前端收口 | 本轮收口目标 | `publish`、`strategy-simulations`、主链静态测试与页面骨架已在 worktree | `/content/publish` 只表示内部确认/通知编排 + 手工 ROI 回填；`/content/strategy-simulations` 只展示真实 review / learning / ranking 能力 | 主链不是缺文件，而是需要继续防止页面 copy 被误解成公域自动发布或自动回传能力已经落地 |
| Phase D 衍生 P0：脚本慢链验收稳定性 | 本轮新增收口目标 | `/content/script` 已有真实 batch stream、Creation 保存、`predict.oransim` TaskRun 和 `creationsApi.list/get` | 回放脚本必须用稳定锚点与 `prediction_status`，页面必须区分脚本已保存和 Oransim 预测完成 | 需要补 `data-testid`、业务化状态展示和 Playwright 抗漂移断言 |
| Phase E：执行层决策与审计文档 | 基本完成 | `09`、`16`、`17`、`2026-06-22 decision` 等文档都在 worktree | 这些文件当前均以 worktree 独有文档为主 | 本 phase 已完成“文档先行”目标，后续以 worktree 文档为唯一准线 |
| Phase F：发布主账本 / TaskRun / 账号模型复用锚点 | 已落地控制面 | `platform_accounts`、`publishing_jobs`、`TaskRun`、`remote_refs.external_execution`、`last_error`、`/api/v1/publishing-executors/*` 已在 worktree | 继续复用现有模型，不迁表、不改 ORM | 真实平台执行仍由 worker/runner 承接 |
| Phase G：草稿优先首批平台最小链路 | fake runner 闭环已落地，真实 profile 待验收 | `publish.external.execute`、`publish.external.publish.poll`、`publish.external.metrics.pull`、草稿/公开状态和内容表现写入已在后端有测试 | 继续复用 Phase F 控制面，不新增第二发布工作台 | 真实小红书/公众号草稿箱和公开轮询需带 browser profile 受控验收 |
| Phase G.1：真实 runner / payload / 证据补全 | 后端边界已落地，真实账号验收待执行 | `platform_payload`、OpenCLI runner、可选 Wechatsync bridge、公众号 api-token direct 候选、artifact manifest 脱敏引用、小红书 creator-notes 指标解析 | 只在 Content worker 内运行；direct 还需 `CONTENT_EXECUTOR_ALLOW_DIRECT=true` | 未提供真实 profile / 测试账号前，不能宣称真实平台回环已完成 |
| Phase G+：DAM 预留、账号登录/验证、capabilities、前端 spec | 本轮补齐 | `remote_refs.dam_review`、`platform.account.login/verify`、`GET /publishing-executors/capabilities`、OpenSpec frontend spec | DAM 只保留接口，不实现 DAM 后端；前端只写 spec，不改代码 | 后续前端同事按 spec 接线，真实 DAM 服务联调另行验收 |

### 0.1.4 现阶段的提交路径建议

按当前事实，后续提交与合并顺序应固定为：

1. 先以 worktree 文档为准，继续收口 `16`、`17`、`09`、`12` 和 handover。
2. 再在 worktree 内收 ROI 闭环热点文件：
   - `prediction_service.py`
   - `publishing_service.py`
   - `strategy_simulation_service.py`
   - `schemas/publish.py`
   - `schemas/strategy_simulation.py`
3. 然后收前端热点：
   - `frontend/src/lib/api/publish.ts`
   - `frontend/src/lib/api/strategy-simulations.ts`
   - `frontend/src/app/(dashboard)/content/publish/page.tsx`
   - `frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx`
   - `frontend/src/app/(dashboard)/content/offers/[id]/page.tsx`
4. 最后才处理执行层 Phase F/G 的真实代码接线。

换句话说，当前最合理的路径不是“等 reset 提交完再整批复制一次”，而是：

- 把 `reset` 视作历史来源与冲突对照源
- 把当前分支与本文相对路径引用视作真实实施准线，历史隔离 worktree 名只作为历史验收说明出现
- 后续所有补差都优先在 worktree 中完成，再择机把 worktree 合回主分支

## 1. 审计基线

### 1.1 当前事实基线

- 当前唯一审计准线是本分支已继承文件与本文相对路径引用；历史隔离验收记录只作为历史证据，后续目录或分支迁移时不再依赖旧 worktree 名或绝对路径。
- 原始 `C:\Users\24965\Desktop\reset` 只作为历史对照和复制来源，不作为当前实现事实来源。
- 本文对“已完成”的判定只接受以下证据之一：
  - 真实代码路径已存在且调用链闭合
  - 单测 / 静态测试已覆盖
  - OpenAPI / schema 已落地
  - 容器、API 或浏览器验收已有记录

### 1.2 审计目标

本轮不是继续扩展承诺，而是回答 4 个问题：

1. 当前 Content 主链哪些能力已经真实可用？
2. ROI 学习闭环哪些地方文档先行、代码未对齐？
3. `/content/publish` 与“国内公域自动发布”边界是否写清楚了？
4. OpenCLI / Wechatsync / multi-platform-publisher 应该复用什么，不应该复用什么？

### 1.3 审计范围

- Content 主链：offers / knowledge / assets / brands / topic / article / script / image / assistant / reports / publish / strategy-simulations
- ROI 闭环：prediction、publish metrics、learning weights、ranked API、reports 口径
- 自动发布候选：OpenCLI、Wechatsync、multi-platform-publisher 的本地代码级事实

## 2. 已确认事实 / 目标口径 / 冲突点

### 2.1 ROI 闭环

| 主题 | 已确认事实 | 目标口径 | 当前差距 / 阻断 |
|---|---|---|---|
| Oransim 原始指标保留 | `normalize_prediction_result()` 已保留 `revenue / cost / per_platform` | Content 必须保留原始 ROI、CTR、CVR 与收入成本，不污染原值 | 这一项基本对齐 |
| Offer ROI 参数入参 | `build_prediction_payload()`、`predict_creation()`、`predict.oransim` TaskRun 均已传递 `offer`；`Offer` 模型与 schema 均已有 ROI 配置字段 | 预算、客单价应真实进入 predict payload，并能通过正式 Offer API 读写 | 已由请求体级单测、Offer schema 测试与前端/OpenAPI 静态测试证明 |
| Oransim 地址配置 | `prediction_service.py` 通过 `settings.ORANSIM_BASE_URL` 读取默认地址 | 应改为 `settings.ORANSIM_BASE_URL` / 环境变量注入，测试可覆盖 base URL | 已补配置项，显式 `base_url` 参数仍作为测试与特殊调用覆盖入口 |
| PATCH metrics 新路径 | `PATCH /api/v1/publishing-jobs/{id}/metrics` 已存在 | 统一作为 ROI 学习与未来自动回传入口 | 已对齐 |
| PUT metrics 旧路径 | `PUT /api/v1/publish/jobs/{id}/metrics` 代码返回 410 | 旧路径只保留废弃提示，OpenAPI 也必须只暴露 410 | 已修正 OpenAPI，不再暴露旧 200 成功契约 |
| metrics 输入口径 | `PublishJobMetricsUpdate` 已改为 `source / published_at / cost` 必填，`revenue / conversions` 至少一个，`impressions / interactions` 可选 | ROI 主导，曝光 / 互动仅兼容展示，不应继续成为学习必填核心 | 已对齐 Phase B；OpenAPI `PublishJobMetricsUpdate.required` 只保留 `published_at/source/cost` |
| metrics 扩展字段 | `update_job_metrics()` 已写入 `published_at / source / cost / revenue / conversions / recorded_at` 到 `actual_metrics`，且仅在实际传入时写 `impressions / interactions` | 本轮不新增第二套 metrics 结构；缺失的可选展示字段不应以假 0 写入 | `total_commission`、`per_platform_metrics` 仍保持后续补差，不进入 Phase B |
| 学习权重粒度 | `strategy_learning_weights` 已是 `workspace_id + offer_id` 单行 JSON 粒度 | 与当前 v0.2 文档方向一致 | 基本对齐 |
| 学习激活阈值 | 当前实现按 Offer 级总有效样本数 `>= 20` 激活 `learning_active` | 本轮固定为 Offer 级阈值，不实现分平台 5/20 阶梯 | 平台维度通过 `platform_sample_count / platform_learning_active / platform_multiplier` 解释，避免平台无样本时误写为已校准 |
| KOL 平均表现沉淀 | `_update_kol_avg_roi()` 已改为读取同 Workspace + 同 KOL confirmed jobs 的 `actual_metrics` | 本轮不新增字段，沿用 `average_roi_p50`，但写入值必须改为可计算 `actual_metrics` 的真实 ROI 均值 | 已复用 `compute_actual_roi_from_metrics()`，无法计算 ROI 的样本跳过 |
| Reports 预测/实际偏差 | `report_service.py` 已使用 `actual_roi` 与 `predicted_roi_p50` 做偏差，曝光/互动仅保留展示 | 应继续保持 ROI 同语义偏差，避免回退到互动率代理 | 已由 `test_report_item_compares_predicted_roi_with_actual_roi_not_interaction_rate` 锁定 |
| macro_cvr_lift | 当前没有回传 `macro_cvr_lift` | 本轮统一口径为“不改 Oransim、不回传” | 文档需保持未实现且本轮不做 |

### 2.2 Content 主链真实接线

| 主题 | 已确认事实 | 目标口径 | 当前差距 / 阻断 |
|---|---|---|---|
| `/content/offers` 与详情链 | worktree 中已有真实 API helper 和页面接线 | 不允许保留 `offer_1`、`mockOffers` 等演示路径 | 需要以后续浏览器回放和静态测试继续保真 |
| `/content/knowledge` 与 `/content/assistant` | 已拆成独立 helper 与页面 | 面包屑、侧边栏、语义必须分开 | 需继续以真实浏览器复验为准 |
| `/content/publish` | 已形成内部任务编排页，支持 job/channel 操作与 PATCH metrics | 页面“完成”只能表示内部编排与手工回填 | 不能把它误写成公域自动直发完成 |
| 策略仿真页 | 已有 `/strategy-simulations` 页面与 API helper | 只展示真实 review、ranked、learning-status 能力 | 需以后端正确性补差为先 |

### 2.3 自动发布执行层

| 主题 | 已确认事实 | 目标口径 | 当前差距 / 阻断 |
|---|---|---|---|
| 主仓当前能力 | 后端已完成 Phase F 控制面、Phase G fake runner 草稿/轮询/内容表现闭环、Phase G+ DAM/账号/capabilities 契约 | `/content/publish` 未来仍是统一入口，本轮前端只交付 spec | 真实平台 profile、真实 DAM 服务和新增前端 UI 尚未完成验收 |
| OpenCLI | 本地代码已存在 `xiaohongshu/publish`、`creator-stats`、`wechat-channels/publish`、`douyin/publish`，小红书命令包含 draft 分支 | 作为小红书草稿 / 直发命令桥候选最合适 | 仍需补抓稳定 draft id / note id，缺 id 不能标记成功 |
| Wechatsync | 本地代码已存在 extension / CLI / MCP / core adapter，并坚持 draft-first；公众号 `weixin.ts` 已有 `operate_appmsg -> appMsgId + draftUrl + draftOnly` | Phase G 公众号首选草稿链路复用方向 | 不把 Wechatsync 接管 Content 领域模型，只复用适配器语义与桥接代码 |
| MMP | 本地代码更适合末端规则改写与适配器切分参考 | 不应替代 Content 领域模型 | 当前只适合作为规则与桥接参考 |

## 3. 文件级修改范围总表

下表记录**下一阶段补差**的精确文件范围；本轮只产出审计文档，不执行这些代码改动。

| 文件路径 | 来源 | 当前状态 | 修改动作 | 目的 | 预计影响 | P0 |
|---|---|---|---|---|---|---|
| `apps/api/content/app/application/prediction_service.py` | worktree 现有 | 支持 offer 参数，但真实调用链未传入 | 修正 payload 组装与配置读取 | 让 Offer ROI 配置真实进入 Oransim 预测 | 影响 ROI 闭环起点 | 是 |
| `apps/api/content/app/application/strategy_simulation_service.py` | worktree 现有 | review / learning / ranked 已存在，但阈值与 KOL 沉淀仍偏旧口径 | 调整学习阈值、状态文案、KOL ROI 语义 | 让 ROI 学习闭环与文档一致 | 影响 review、ranked、status | 是 |
| `apps/api/content/app/application/publishing_service.py` | worktree 现有 | PATCH metrics 已接入，但扩展字段与 KOL ROI 口径未完全对齐 | 调整 metrics 落库与刷新逻辑 | 让 metrics 成为真实统一入口 | 影响 publish、reports、learning | 是 |
| `apps/api/content/app/api/strategy_simulations.py` | worktree 现有 | API 已存在 | 仅在后端逻辑收口后校准响应与错误边界 | 保证 API 行为与实现一致 | 影响前端 strategy-simulations 页 | 否 |
| `apps/api/content/app/api/publish.py` | worktree 现有 | PUT 410 / PATCH 存在 | 与 schema、OpenAPI、前端一致性复核 | 保持 publish metrics 契约唯一 | 影响发布页与外部回填入口 | 是 |
| `apps/api/content/app/models/offer.py` | worktree 现有 | ROI 配置字段已存在 | 本轮不新增字段，仅复用现有列 | 确保 Offer 是 ROI 配置承载体 | 影响预测与学习 | 否 |
| `apps/api/content/app/schemas/offer.py` | worktree 现有 | ROI 配置字段未公开 | 在 `OfferCreate / OfferUpdate / OfferResponse` 暴露现有模型字段 | 让正式 Offer API 可配置 ROI 预测入参 | 影响 Offer API、OpenAPI、前端类型 | 是 |
| `apps/api/content/app/models/strategy_simulation.py` | worktree 现有 | 表结构方向基本对齐 | 仅在需要时补字段语义说明 | 保持模型与文档一致 | 影响 Alembic / schema | 否 |
| `apps/api/content/app/schemas/publish.py` | worktree 现有 | metrics schema 已改为 ROI 主导 | 继续用测试锁住 `cost` 必填、`revenue/conversions` 至少一个、曝光互动可选 | 避免文档与请求体验错位 | 影响 API 与前端弹窗 | 是 |
| `docs/Content/api-contracts/openapi-schema.json` | worktree 现有 | 旧 PUT 仍可能残留 200 契约 | 修正旧 PUT 只暴露 410，新 PATCH 保持 200 | 让文档契约与真实运行一致 | 影响前端、外部调用者、审计可信度 | 是 |
| `apps/api/content/app/schemas/strategy_simulation.py` | worktree 现有 | 基本对齐 | 随服务调整补响应说明 | 保持学习状态与排序结构一致 | 影响前端 strategy-simulations | 否 |
| `apps/api/content/alembic/versions/st1_strategy_simulation_tables.py` | worktree 现有 | v0.2 结构已落 | 复核是否需要补迁移而非重写 | 保持 clean DB 可复现 | 影响容器迁移链 | 否 |
| `apps/api/content/tests/test_strategy_simulation_roi_v2.py` | worktree 现有 | 已覆盖部分闭环 | 补充真实差距回归用例 | 用测试锁定 ROI 口径 | 影响后端验收可信度 | 是 |
| `frontend/src/lib/api/publish.ts` | worktree 现有 | 已切 PATCH | 继续与真实 schema 同步 | 避免前端发出假字段 | 影响发布页指标回填 | 是 |
| `frontend/src/lib/api/strategy-simulations.ts` | worktree 现有 | 已接线 | 随后端响应收口类型 | 保持策略仿真页真实接线 | 影响排序 / 状态展示 | 否 |
| `frontend/src/app/(dashboard)/content/publish/page.tsx` | worktree 现有 | 页面已形成闭环，但必须只展示真实能力 | 收口 copy、字段与状态边界 | 不误导成公域自动发布完成 | 影响浏览器验收 | 是 |
| `frontend/src/app/(dashboard)/content/strategy-simulations/page.tsx` | worktree 现有 | 页面对后端依赖强 | 以后端口径修正后同步 UI 说明 | 让 raw / adjusted / learning status 语义清晰 | 影响策略仿真验收 | 否 |
| `frontend/src/app/(dashboard)/content/offers/[id]/page.tsx` | worktree 现有 | 真实接线页 | 只在 ROI 与素材联动必要处收口 | 保持 Offer 详情链真实与稳定 | 影响主链浏览器回放 | 否 |
| `frontend/src/app/(dashboard)/content/knowledge/page.tsx` | worktree 现有 | 真实接线页 | 继续确保语义与 breadcrumb 不混写 assistant | 维护主链语义一致 | 影响浏览器回放 | 否 |
| `frontend/src/app/(dashboard)/content/assistant/page.tsx` | 来自 reset 复用后落入 worktree | 已真实接线 | 仅做语义与入口一致性复核 | 保持 AI 助手不被误删或误并入知识库 | 影响主链体验 | 否 |
| `frontend/src/app/(dashboard)/content/topic/page.tsx` | worktree 现有 | 已接真实页 | 继续去除误导性完成文案 | 保持生成与执行能力分离 | 影响主链体验 | 否 |
| `frontend/src/app/(dashboard)/content/article/page.tsx` | worktree 现有 | 已接真实页 | 同上 | 维持生成能力与自动发布边界分离 | 影响主链体验 | 否 |
| `frontend/src/app/(dashboard)/content/script/page.tsx` | worktree 现有 | 已接真实页并承接 Oransim 展示 | 以后端 ROI 修正后再回收前端文案 | 保持脚本 + 预测路径一致 | 影响 smoke 与浏览器验收 | 否 |
| `frontend/src/app/(dashboard)/content/image/page.tsx` | worktree 现有 | 已接真实页 | 仅在素材联动与状态文案必要处收口 | 防止 mock 回流 | 影响主链体验 | 否 |
| `frontend/tests/content-real-wiring-static.test.mjs` | worktree 现有 | 已做主链反 mock 检查 | 补充新红线词和新页面断言 | 锁住主链不回退到 mock | 影响前端回归 | 是 |
| `frontend/tests/content-partial-capability-acceptance.spec.ts` | worktree 现有 | 已覆盖部分真实回放 | 随 ROI / publish 契约补回放 | 锁住浏览器与 API 闭环 | 影响真实验收 | 是 |
| `oss-audit/OpenCLI/clis/xiaohongshu/publish.js` | OSS 候选 | 已完成本地审计 | 不直接并入主仓；后续只抽执行桥接点 | 作为小红书草稿 / 直发命令候选参考 | 影响外部执行层设计 | 是 |
| `oss-audit/OpenCLI/clis/wechat-channels/publish.js` | OSS 候选 | 已完成本地审计 | 同上 | 作为视频号执行候选参考 | 影响外部执行层设计 | 是 |
| `oss-audit/OpenCLI/clis/xiaohongshu/creator-stats.js` 及相关 stats 命令 | OSS 候选 | 已完成本地审计 | 后续仅抽读数模式 | 作为未来内容表现层自动回传参考 | 影响外部执行层设计 | 否 |
| `oss-audit/Wechatsync/packages/core/src/adapters/platforms/weixin.ts` | OSS 候选 | 已完成本地审计 | 后续仅抽草稿 / 图片上传 / 适配经验 | 作为公众号兜底执行候选 | 影响外部执行层设计 | 是 |
| `oss-audit/Wechatsync/packages/core/src/adapters/registry.ts` 与 MCP 相关文件 | OSS 候选 | 已完成本地审计 | 后续仅借鉴适配器注册与状态语义 | 为执行层接口设计提供参考 | 影响外部执行层设计 | 否 |
| `oss-audit/multi-platform-publisher/utils/content_adapter.py` | OSS 候选 | 已完成本地审计 | 后续仅抽末端规则改写思路 | 作为平台末端格式化参考 | 影响外部执行层设计 | 否 |
| `oss-audit/multi-platform-publisher/adapters/wechat_adapter.py` | OSS 候选 | 已完成本地审计 | 后续仅借鉴草稿箱路径 | 作为公众号草稿经验参考 | 影响外部执行层设计 | 否 |
| `oss-audit/multi-platform-publisher/adapters/xiaohongshu_adapter.py` | OSS 候选 | 已完成本地审计 | 后续仅借鉴图文路径 | 作为小红书末端适配参考 | 影响外部执行层设计 | 否 |

## 4. 代码审计结论矩阵

### 4.1 后端 ROI 闭环

| 维度 | 结论 | 备注 |
|---|---|---|
| 预测结果保留 | 基本对齐 | 已保留 Oransim 原始 `revenue / cost / per_platform` |
| 预测入参真实生效 | 已对齐 | 内部调用链、正式 Offer schema、OpenAPI/前端类型均已补齐 |
| Metrics 新路径 | 已对齐 | PATCH 已存在，旧 PUT 代码与 OpenAPI 均为 410；ASGI 路由级证据已补齐 |
| Metrics 业务口径 | 已对齐 | ROI 字段是回填核心；展示兼容字段已改为可选 |
| 学习权重粒度 | 已对齐 | `workspace_id + offer_id` 单行 JSON |
| 学习生效规则 | 本轮收口目标 | Offer 级 `>=20` 总样本阈值保留；平台无有效样本时 ranked reason 必须说明使用 Oransim 原始 ROI |
| KOL ROI 沉淀 | 已对齐本轮口径 | 真实 ROI 均值已替代互动率近似 |
| Reports ROI 偏差 | 已对齐本轮口径 | `report_service.py` 已使用实际 ROI 与预测 ROI 做偏差；曝光/互动仅保留展示上下文，并由 `test_report_item_compares_predicted_roi_with_actual_roi_not_interaction_rate` 锁定 |

### 4.2 Content 主链前端接线

| 维度 | 结论 | 备注 |
|---|---|---|
| 主链页真实 helper 接线 | 基本完成 | 已有大量静态测试与浏览器验收脚本 |
| 详情链 remock 清扫 | 基本完成 | 需继续依赖静态测试锁住 |
| publish 页能力边界 | 本轮收口目标 | 页面真实可用，但必须明确“内部确认/通知 + 手工回填”，不能被误读为公域自动发布 |
| strategy-simulations 页 | 本轮收口目标 | 需明确 Offer 级学习激活与平台级校准生效的区别，避免平台无样本时误报 |

### 4.3 `/content/publish` 与自动发布边界

| 维度 | 结论 | 备注 |
|---|---|---|
| 内部发布账本 / 审批通知编排 | 已完成当前范围 | channel/job/confirm/reject/retry/delete/metrics 已在主仓存在 |
| 公域自动直发 | 未完成 | 当前只完成候选代码审计与决策文档 |
| 自动数据回传 | 未完成 | 当前统一入口仍是手工 PATCH metrics |
| 外部执行层接口语义 | 已规划 | 但未形成真实 Worker 接线 |

### 4.4 OpenCLI / Wechatsync / MMP 复用边界

| 候选 | 可复用 | 不应复用 |
|---|---|---|
| OpenCLI | 浏览器执行桥、平台命令映射、发布动作、读数模式 | 不替代 Workspace、任务、ROI 学习闭环 |
| Wechatsync | 公众号和长尾平台 draft-first、图片上传、适配器体系、状态语义 | 不接管 Content 核心领域模型 |
| MMP | 末端规则改写、adapter 切分、公众号草稿箱经验 | 不替代 Content 的提示词编排与任务模型 |

## 5. 下一阶段推进 checklist

下面的 phase 以“单能力闭环”为最小实施单位，每个 phase 均要求再次阅读对应的 OpenCLI / Wechatsync / MMP 文件，只在必要处复用，不整仓并入。

### Phase A：ROI 预测入参真正生效

- [x] 复读 `prediction_service.py`、`offer.py`、`task_service.py`、`strategy_simulation_service.py`、`test_strategy_simulation_roi_v2.py`
- [x] 确认 `predict_creation()` 调用链把 `offer` 传入 `build_prediction_payload()`
- [x] 确认 `predict.oransim` TaskRun 根据 Creation 的 `offer_id` 读取 Offer 并传入
- [x] 明确 `ORANSIM_BASE_URL` 的配置化落点为 `Settings.ORANSIM_BASE_URL`
- [x] 补 `predict_creation()` 请求体级单测，而不是只测 helper
- [x] 以 pytest 证明 `conv_value_cny`、`platform_budget_json` 已进入 Oransim 请求体
- [x] 在 `OfferCreate / OfferUpdate / OfferResponse` 暴露 ROI 配置字段
- [x] 补 Offer schema 与前端/OpenAPI 静态回归证据

验证证据：

- `python -m pytest tests/test_strategy_simulation_roi_v2.py -q`，结果 `17 passed`。
- `node --test frontend/tests/strategy-simulation-static.test.mjs`，结果 `7 passed`。
- `pnpm -C frontend typecheck`，结果通过。
- `pnpm -C frontend build`，结果通过。

前置阅读：

- `oss-audit/OpenCLI/clis/xiaohongshu/publish.js`
- `oss-audit/OpenCLI/clis/wechat-channels/publish.js`

### Phase B：Metrics 契约与学习刷新口径对齐

- [x] 复读 `publish.py`、`publishing_service.py`、`schemas/publish.py`
- [x] 收口 `PATCH /publishing-jobs/{id}/metrics` 当前真实字段：`source / published_at / cost` 必填，`revenue / conversions` 至少一个
- [x] 明确 `impressions / interactions` 是可选兼容展示字段，写入同一 `actual_metrics`，不参与 Phase B 必填校验
- [x] 补 `cost / revenue / conversions` 与可选曝光互动的验证、持久化回归测试
- [x] 保持旧 PUT 410 行为不回退
- [x] 修正 OpenAPI 中旧 PUT 的 200 契约漂移
- [x] 补 PATCH/PUT ASGI 路由级回归
- [x] 修正 `_update_kol_avg_roi()` 的互动率旧口径，改为真实 ROI 均值

完成后验证口径：

- `PublishJobMetricsUpdate` 接受只包含 `published_at / source / cost / revenue` 的 ROI 回填。
- `PublishJobMetricsUpdate` 拒绝缺 `cost`、同时缺 `revenue/conversions`、以及非法的负数或空 `source`。
- `remote_refs.actual_metrics` 只写入真实传入或业务必需字段；`impressions / interactions` 缺失时不写入假 0。
- `PATCH /api/v1/publishing-jobs/{id}/metrics` 保存成功后继续触发 `StrategyLearningService.refresh_for_job()`。
- `PUT /api/v1/publish/jobs/{id}/metrics` 继续返回 410，不回退到旧写入路径。
- 同 Workspace + 同 KOL 的 `average_roi_p50` 只聚合可由 `actual_metrics` 计算出的真实 ROI；无法计算 ROI 的样本跳过，不再使用 `interactions / impressions`。

验证证据：

- `python -m pytest tests/test_strategy_simulation_roi_v2.py -q`，结果 `17 passed`。
- `node --test frontend/tests/strategy-simulation-static.test.mjs`，结果 `7 passed`。
- `pnpm -C frontend typecheck`，结果通过。
- `pnpm -C frontend build`，结果通过。

前置阅读：

- `oss-audit/Wechatsync/packages/core/src/adapters/platforms/weixin.ts`
- `oss-audit/multi-platform-publisher/adapters/wechat_adapter.py`

### Phase C：ROI 学习与 KOL 沉淀口径纠偏

- [x] 复读 `strategy_simulation_service.py`、`publishing_service.py`
- [x] 决定学习阈值继续保留 Offer 级 `>= 20`，不补分平台 5/20 阶梯
- [x] 修正 `_update_kol_avg_roi()` 的互动率旧口径
- [x] 确认并补强 `StrategySimulationReviewService.create_review()` 运行时测试
- [x] 确认并补强 `predict.oransim` task handler 运行时测试
- [x] 确认 OpenAPI `PublishJobMetricsUpdate`：曝光/互动可选，去掉未接线 `total_commission`
- [x] 补强 learning-status、ranked-creations、KOL 平均值相关测试，锁住平台无样本不校准
- [x] 将 Reports 与前端展示统一为真实 ROI 偏差，曝光/互动仅保留展示
- [x] 回写文档与浏览器验收证据

完成后验证口径：

- `learning_active` 表示同 Workspace + 同 Offer 的有效 ROI 样本总数达到 20。
- `platform_learning_active` 表示 Offer 级已激活且请求平台有有效样本。
- `platform_sample_count=0` 时不声称该平台校准已生效，ranked reason 必须说明使用 Oransim 原始 ROI。
- `raw_score` 永远保留 Oransim 原始预测；`adjusted_score` 只由 `raw_score * platform_multiplier` 派生。
- `average_roi_p50` 字段名暂不迁移，但本轮后语义为真实 ROI 均值，不再是互动率。
- 不回传 `macro_cvr_lift`，不修改 Oransim 源码。

前置阅读：

- `oss-audit/OpenCLI/clis/xiaohongshu/creator-stats.js`
- `oss-audit/OpenCLI` 中相关读数命令

### Phase D：Content 主链前端与 ROI 页面收口

- [x] 复读 `publish.ts`、`strategy-simulations.ts`、publish/strategy-simulations 页面
- [x] 确认前端只展示真实后端已生效能力
- [x] 收口弹窗字段、状态 copy、错误说明与冷启动提示：`发送渠道` 改为通知语义，`回传指标` 改为手工 ROI 回填语义
- [x] `/content/publish` 必须可见说明：当前不代表小红书 / 公众号 / 视频号公域平台直发或自动回传完成
- [x] `/content/strategy-simulations` 必须可见说明：Offer 级样本阈值 20，平台无样本时使用 Oransim 原始 ROI
- [x] 扩展静态测试与浏览器回放
- [x] 复验 `/content/publish` 不被误读为公域自动发布

本轮验收证据（2026-06-23）：

- `python -m pytest tests/test_strategy_simulation_roi_v2.py -q`：25 passed。
- `node --test frontend/tests/strategy-simulation-static.test.mjs`：11 passed。
- `node --test frontend/tests/content-real-wiring-static.test.mjs`：6 passed，新增锁定 Next 生产预览静态 chunk 不被错误 root 配置破坏。
- `pnpm -C frontend typecheck`、`pnpm -C frontend build` 均通过；生产预览验收前使用 `CONTENT_API_INTERNAL_URL=http://127.0.0.1:18081` 重新构建，避免 Next rewrite 固化到默认 `localhost:8001`。
- 浏览器真实点击：`pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config=tests/playwright.config.ts --grep "publish page confirms a delivered review job"` 通过，覆盖登录、创建 delivered review job、页面确认、`PATCH /api/v1/publishing-jobs/{id}/metrics` 手工 ROI 回填和删除清理。

前置阅读：

- `oss-audit/multi-platform-publisher/utils/content_adapter.py`

### Phase E：自动发布执行层接入前阻断收口

- [x] 复读 3 个 OSS 候选仓库的已审计文件
- [x] 固定 Content -> Worker 的统一接口语义：submit publish job、query execution status、fetch artifact / evidence、pull metrics snapshot
- [x] 固定 remote id、状态摘要、错误/截图引用的数据模型：成功摘要进 `remote_refs.external_execution`，失败 / 调试摘要进 `last_error`
- [x] 固定“内容表现层自动回传 -> metrics 归一”的边界：内容表现层进入 `remote_refs.actual_metrics.content_performance`，ROI 层继续走现有 PATCH metrics 字段
- [x] Phase F 落地 `platform_accounts`、`PublishExecutionTaskParams`、`ExternalExecutionRef`、`PublishLastError`、`ContentPerformanceMetrics` 的 Pydantic schema 与控制面 API
- [x] 更新决策文档与执行层推进文档，仍不把主仓写成已接线

Phase F/G+/G.1 实施纪律：执行账本、Workspace 平台账号、DAM 审核引用、capabilities、平台 payload 和真实 runner 均复用 Content 现有模型与 `TaskRun`。`/api/v1/publishing-executors/*` 是后端控制面，不新增前端第二入口，不把平台账号塞回 `publishing_channels`；DAM 审核引用只写 `remote_refs.dam_review`，不替代 DAM 域实现。真实 runner 只在 worker 内调用 OpenCLI / Wechatsync bridge / 官方 API 候选，证据只以脱敏 manifest 引用进入 `remote_refs.external_execution.evidence_refs` 或 `last_error.debug_refs`。

本轮验证证据（2026-06-23）：

- `node --test frontend/tests/phase2-generation-static.test.mjs`：20 passed，锁定 `/content/publish` 只表达内部编排与手工 ROI 回填。
- `node --test frontend/tests/strategy-simulation-static.test.mjs`：12 passed，锁定策略仿真页面使用规范化平台学习字段。
- `node --test frontend/tests/content-real-wiring-static.test.mjs`：6 passed，锁定主链真实接线与自动发布红线 copy。
- `pnpm -C frontend typecheck`：通过。
- `pnpm -C frontend build`：通过。
- `ACCEPTANCE_BASE_URL=http://127.0.0.1:18081 pnpm -C frontend exec playwright test tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --grep "sidebar reachable Content pages" --reporter=line --retries=0`：1 passed。首次失败根因为 frontend 容器重启前 `/login` HTML 与 `_next/static/chunks` 构建产物不一致，重建并重启 frontend 后 chunk 恢复 200，复跑通过。

前置阅读：

- `oss-audit/OpenCLI/clis/xiaohongshu/publish.js`
- `oss-audit/OpenCLI/clis/wechat-channels/publish.js`
- `oss-audit/Wechatsync/packages/core/src/adapters/registry.ts`
- `oss-audit/Wechatsync/packages/core/src/adapters/platforms/weixin.ts`
- `oss-audit/multi-platform-publisher/utils/content_adapter.py`

## 6. 实施前阅读清单

### 6.1 Content 代码

- `apps/api/content/app/application/prediction_service.py`
- `apps/api/content/app/application/strategy_simulation_service.py`
- `apps/api/content/app/application/publishing_service.py`
- `apps/api/content/app/api/strategy_simulations.py`
- `apps/api/content/app/api/publish.py`
- `apps/api/content/app/schemas/publish.py`
- `apps/api/content/tests/test_strategy_simulation_roi_v2.py`

### 6.2 Content 文档

- `docs/Content/00-AGENT-HANDOVER.md`
- `docs/Content/07-API契约.md`
- `docs/Content/08-功能清单与覆盖核对.md`
- `docs/Content/09-平台能力矩阵-生成分发回传.md`
- `docs/Content/10-Oransim能力复用映射.md`
- `docs/Content/12-策略仿真与学习闭环实现方案.md`
- `docs/decisions/2026-06-22-Content自动发布执行层与多平台改写总决策.md`

### 6.3 OSS 候选代码

- `oss-audit/OpenCLI/clis/xiaohongshu/publish.js`
- `oss-audit/OpenCLI/clis/xiaohongshu/creator-stats.js`
- `oss-audit/OpenCLI/clis/wechat-channels/publish.js`
- `oss-audit/OpenCLI/clis/douyin/publish.js`
- `oss-audit/Wechatsync/packages/core/src/adapters/platforms/weixin.ts`
- `oss-audit/Wechatsync/packages/core/src/adapters/registry.ts`
- `oss-audit/multi-platform-publisher/utils/content_adapter.py`
- `oss-audit/multi-platform-publisher/adapters/wechat_adapter.py`
- `oss-audit/multi-platform-publisher/adapters/xiaohongshu_adapter.py`

## 7. 当前收口结论

- 当前 worktree 的 Phase A-D 已收口到可判定基线：Offer ROI 入参进入 Oransim payload、PATCH metrics 契约与 OpenAPI 对齐、学习阈值与 KOL ROI 语义由测试锁定，前端发布页与策略仿真页不再把内部编排误写成公域自动发布。
- 下一阶段最优先的补差不再是 Phase A-D，而是 Phase G.1 的真实账号验收与后续前端接线：小红书与公众号先完成真实 browser profile 草稿箱写入，公众号 direct 仅走 api-token 官方 API 候选，小红书 direct 仅作为显式授权路径，草稿转公开由 `publish.external.publish.poll` 轮询确认，公开完成后才拉取内容表现；DAM 审核只作为接口协作与展示引用，不自动驱动发布。
- `/content/publish` 当前可以继续作为统一入口，但所有文档和页面都必须保持“内部确认/通知编排 + 手工 ROI 回填已完成，公域自动发布与自动回传未完成”的边界。
- OpenCLI / Wechatsync / multi-platform-publisher 的代码阅读已经足够支撑下一阶段的接入设计，但还不构成主仓当前已交付能力。
- 从本轮开始，自动发布执行层的进一步推进采用两层文档分工：
  - `16`：当前主仓事实、ROI 闭环、主链接线、当前差距
  - `17`：Phase F / G / H 的执行层复用、账号模型、TaskRun 队列、remote id 补抓与内容表现层回传
