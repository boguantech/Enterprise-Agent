# `fix-content-publish-acceptance-fixture-gaps` 定向回放证据

日期：2026-07-18。运行栈为当前 worktree 的 `docker/content`：API `18001`、Nginx `18081`、PostgreSQL `55443`。浏览器通过真实 cookie 登录；本证据不记录 secret、cookie、token-like URL、actor/workspace 原始标识、平台 remote ID、raw CLI 或宿主调试信息。

## Fixture 与清理

本轮只使用一个 `acceptance-20260718-publish-assistant-replay` fixture，创建路径为既有 `AcceptanceFixtureFactory`/`acceptance_content_fixture.py`，未创建 PlatformAccount、TaskRun、外部证据或 raw artifact。

| 事实 | 精确 ID | 创建/复读/清理结果 |
|---|---|---|
| Offer | `7e08333d-b0f9-4ceb-82e7-d8663f9f6ae3` | API/数据库创建与复读；cleanup 后 GET `404` |
| Creation | `0419df69-2326-412a-8451-4b5e2c83882a` | API/数据库创建与复读；cleanup 后 GET `404` |
| PublishingJob | `0a9259d9-41e3-4397-ac65-605851690af9` | API/数据库创建与复读；cleanup 后 GET `404` |
| Simulation Review | `4e0bab86-af44-4ad5-8a4a-e984b6a3454e` | refresh 后持久化复读；cleanup 后 GET `404` |
| Assistant Thread | `df65e5f7-ae38-412a-9f5d-f59c1a7f607f` | SSE/刷新/归档/删除；cleanup 后 GET `404` |
| Memory candidate | `4efc095a-7e0c-4bc5-81d9-981e6bdd770d` | accept → candidate → reject；cleanup 后 GET `404` |

Factory cleanup 结果：`attempts=1`、`residual_ids={}`、`unrelated_baseline_unchanged=true`。删除后对上述六类对象逐一 API 复读均为 `404`；未发现残留 TaskRun 或 fixture 文件。

## 绑定矩阵回放

| ISSUE / 矩阵 ID | 结果 | 真实请求、持久化、刷新与 DOM/SSE 证据 |
|---|---|---|
| ISSUE-23 / `PUBLISH-02` | 通过（安全阻断） | 发布中心刷新后显示“当前没有可用平台账号”和默认发送方式“草稿”；无 verified 账号时不生成平台草稿、remote ID 或发送成功。该结果只证明阻断语义，不代表外部平台可用。 |
| ISSUE-24 / `PUBLISH-05` | 通过 | `POST /api/v1/publishing-jobs/{id}/confirm-sent` 两次均 `200`，状态均为 `user_confirmed_sent`，两次 `confirmed_at` 相同，`confirmation_scope=same_profile_local`。刷新发布历史后 DOM 显示“用户已发送（未由平台核验）”。 |
| ISSUE-24 / `PUBLISH-06` | 通过 | `PATCH /api/v1/publishing-jobs/{id}/metrics` 与随后 GET 均 `200`；快照为 `2026-07-18T09:00:00Z`、cost `100`、revenue `300`、likes `2`、collects `3`、comments `1`、source `manual`。发布中心“内容表现”抽屉复读同一快照；截图见 `output/playwright/acceptance-20260718-publish-metrics-drawer.png`。 |
| ISSUE-24 / `PUBLISH-07` | 通过 | confirm 幂等、快照单调/持久化、无 TaskRun 外部链均由真实请求和后端回归覆盖；fixture 删除后所有目标 GET 为 `404`。 |
| ISSUE-25 / `REPORT-02` | 通过 | Reports 页面真实查询显示 fixture 标题、预估 ROI `2.000`、实际 ROI `2.000`、成本/营收 `¥100 / ¥300` 和内容表现；后端集成回放另验证零成本样本保留表现但 `actual_roi=null`/`roi_eligible=false`、无资格报告为空态。 |
| ISSUE-25 / `SIM-02` | 通过 | 策略仿真页面只选中 fixture Offer/Creation；点击“刷新评审”后真实 verdict 持久化，刷新 DOM 显示“不建议发布”、风险 `high`、原始预测分和平台 ROI；真实 Offer 基线未改变。截图/快照索引保留在 `output/playwright/acceptance-20260718-simulation-fixture.yml`（页面断言已在本文件归一化记录）。 |
| ISSUE-26 / `ASSIST-01/02` | 通过 | 既有 Assistant SSE 发送链返回 token/answer/done 事件，DOM 显示用户问题与助手回答；刷新后同一 thread/message 复读，不创建重复 thread。 |
| ISSUE-26 / `ASSIST-03` | 通过 | 会话整理 UI 归档当前 thread；随后删除 API `204`，thread 与 messages 删除后复读均 `404`。 |
| ISSUE-26 / `ASSIST-04` | 通过 | 真实 API 完成 accept `200`（actor/time 字段存在）→ reset candidate `200` → reject `200`（actor/time 字段存在）；刷新 Memory 整理并切换“已拒绝”后 DOM 显示该 fixture 为“已拒绝”。 |

Assistant DOM/SSE 归一化证据：`output/playwright/acceptance-20260718-assistant-sse.yml`、`output/playwright/acceptance-20260718-assistant-reload.yml`、`output/playwright/acceptance-20260718-assistant-memory-rejected.yml`。这些文件只作为浏览器状态索引，不包含 cookie 或平台凭证。

## 真实平台只读审计与外部阻塞

只执行了现有 Profile 的 GET：小红书列表 `200`/2 条、详情 `200`/2 条（状态为 expired、unverified）；公众号列表 `200`/2 条、详情 `200`/2 条（均 unverified）；browser gateway probe 为 `200`/ready。未执行 login、verify、cleanup、create-draft、发送或任何平台写操作。

当前 Content API 没有可安全调用的现有“已发送/统计”只读 Profile 回放面，且账号状态未达到可核验条件，因此 `ISSUE-23` 的外部平台草稿/已发送/统计证据继续保持 blocker。解除条件是用户提供可只读核验的真实平台登录态与现有安全 Profile 读接口；不得用 fixture 代替平台事实。

## 禁止动作审计

- 当前 change 的 factory/script 源码扫描未发现 `create-draft`、`freepublish`、`broadcast`、direct、poll 或 reconciliation 调用。
- 当前 worktree API 容器最近 90 分钟日志未匹配 `opencli`、`create-draft`、`freepublish`、`broadcast`、poll、reconciliation、`sync-metrics` 或 `confirm-public-candidate`；`candidate` 命中仅为 Assistant memory 列表 GET，非 candidate attribution。
- 真实动作仅为 Content 内部的 confirm-sent、metrics PATCH、Simulation Review、Assistant SSE/Memory API 和页面 GET；未创建新的自动指标 TaskRun、public poll、reconciliation 或 metrics scraping 链。

## 基线边界

- 早期定向后端回归曾记录为 `102 passed, 2 skipped`；本轮最终以显式开启 acceptance integration 的全量结果为准，详见下方 Final regression and verification update。
- OpenAPI/DTO 现有断言、Python compileall、OpenSpec strict validate、`git diff --check`：通过。
- 早期目标静态测试曾记录为 `60 passed`；本轮最终以全部静态测试 `140 passed` 和 typecheck 通过为准，详见下方 Final regression and verification update。
- 前端全量 lint 仍有 9 个既有 DAM 页面 `no-explicit-any` 错误；该域本 change 明确不实装，未将其伪装为本 change 通过或修改 DAM 代码。

## Final regression and verification update

本次收口重新使用当前 worktree 的 `docker/content` stack 和真实 cookie；不打印凭证、不执行平台写操作。

| 检查面 | 结果 | 边界/证据 |
|---|---|---|
| 后端全量（显式启用 acceptance integration） | 通过 | `CONTENT_ACCEPTANCE_INTEGRATION=1 CONTENT_ACCEPTANCE_FIXTURES=1 python -m pytest -q`：`240 passed`；包含 2 个此前默认 opt-in 的 fixture 持久化/清理回放。 |
| DTO/OpenAPI | 通过 | 当前 API 与仓库契约均为 `215 paths / 273 schemas`；`PublishJobMetricsUpdate`、confirm-sent、metrics PATCH、Strategy Review、Assistant Thread 路径和指标 schema 均存在并对齐。 |
| 前端静态/type | 通过 | 全部静态测试 `140 passed`；`pnpm -C frontend typecheck` 通过。 |
| OpenSpec/diff | 通过 | `openspec validate fix-content-publish-acceptance-fixture-gaps --strict` 通过；`git diff --check` 无错误。 |
| 受影响浏览器回放 | 部分通过且边界明确 | Reports 日期/平台筛选 `1/1`；Assistant/Reports/Oransim reachability `1/1`。已有 disposable fixture 的 DOM/SSE/刷新/清理索引仍见本文件前文及 `output/playwright/acceptance-20260718-*`。 |
| 全量 frontend lint | 外部/既有阻塞 | `9 errors` 全部位于 `frontend/src/app/(dashboard)/dam/**` 的 `no-explicit-any`；DAM 本 change 不实装，未修改或转绿。 |
| 旧浏览器脚本 | superseded，不作为当前矩阵证据 | 旧脚本的“delivered review job”不再进入当前 manual-loop 发布中心；旧 Assistant 脚本期待 SSE 自动产生 memory candidate，而当前口径只验证 fixture 预置 candidate 的 accept/reject。失败已保留原始 Playwright trace，不恢复 public candidate/自动链。 |

OpenSpec 任务已完成 `17/17`。真实小红书/公众号 Profile 仍只读列表/详情，账号为 `expired/unverified` 或 `unverified`，Content 当前也没有安全的已发送/统计只读 Profile 面；因此平台草稿、平台已发送和平台统计证据继续保持外部 blocker。该 blocker 不由 disposable fixture 替代，change 暂不 archive。
