# Content 统一浏览器业务验收总账（2026-08-24）

> 106-ID 全集/投影说明：`artifacts/browser-replay/20260824-canonical/unified-audit-ledger-20260824.jsonl`
> 
> 本文是 106-ID 全集与 projection 说明，供审计阅读；不承载新的运行证据。唯一人类实施手册：`docs/playbook/browser-click-acceptance-human.md`。
>
> **2026-09-17 SUPERSEDED（历史文档）**：唯一当前口径已收敛到 `docs/playbook/browser-click-acceptance-human.md`（第 0.2 节决策、第 4 节业务链路总表、第 5 节 ID 明细 + 17 个新登记缺口项）。本文件的 106-ID projection 与四态统计自此为历史输入；其中基于“2 Workspace / 5 users”旧 Golden Seed 图与三引擎 `BROWSER-01` 的结论不再有效。与之冲突时以人类手册为准。

## 0. 机器证据契约

- 唯一机器运行证据：`artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl`。
- 该 JSONL 为 append-only；每行只对应一个已执行的 `matrix_id` 操作，不修改、不删除历史行。
- 每行必须包含：`matrix_id`、`state`（`verified/tested/failed/blocked`）、HTTP、trace、evidence path、owner、failure reason 和 cleanup。
- `verified` 只能由完整点击/API/DB/刷新/清理事实导出；`failed` 必须是已执行操作的断言失败；`blocked` 必须记录外部前置、owner、解除条件和零禁止副作用；`tested` 只能是证据未闭合的中间态。
- 106-ID 总账只用于固定全集与最新 projection 说明；历史“通过”不构成当前运行证据。

## 1. 归档范围

- 记录数：106 个唯一 `matrix_id`。
- 2026-08-26 最新 canonical projection（106 个唯一 ID）：`blocked=8；failed=0；tested=0；verified=98`。该统计由原始 106 行总账叠加 `runs-20260825.jsonl` 每个 ID 的最新有效记录得到。
- 本文早期派生统计曾写为 `blocked=7；failed=11；tested=31；verified=57`，与 JSONL 不一致；该历史统计不再作为事实源。
- 每条记录统一包含：路由、角色、Workspace、真实动作、预期、实际、HTTP、canonical source、trace/evidence、清理、owner、blocker、历史状态与来源 run。
- `fresh_2026-08-24` 仅表示源记录存在明确的 2026-08-24 `completed_at`；其他记录保留为 `date_not_explicit_in_source`，不得据此推断最近两天 fresh 通过。
- `fresh_run=true` 仅表示来源 run 为 `20260824-canonical-real-1787573592620`；不改变四态结果。

### 1.1 2026-08-26 `close-content-canonical-audit-failures` 最新投影

| matrix_id | 最新状态 | owner | 最新断言与证据 | 解除/清理 |
|---|---|---|---|---|
| `AI-SCENE-01` | verified | Content Provider/Settings owner | 真实 scene 保存、Assistant stream `200`、PI `model.selection` trace、原 scene 恢复与 API 复读 | 保留既有 config；trace/evidence 脱敏 |
| `ASSET-AI-01` | verified | Content Asset/Provider owner | 上传 `201`、parse `200`、Asset/TaskRun completed；无效 model fail-closed 清空 stale AI 字段；DELETE/404 与 DB=0 | Asset、TaskRun、Offer、文件精确清理 |
| `BRAND-02~05` | verified | Content BrandKit/Asset/voice owner | disposable Offer-scoped BrandKit 的资料、颜色/字体、Logo/Asset、voice 成功/失败分支均真实点击、刷新/API/DB 复读 | BrandKit、Offer、Asset、job DELETE/404；DB=0 |
| `DCI-MCP-02` | verified | Content MCP/Settings owner | scoped token 创建 `201`；exact `/mcp` initialize `200`/JSON-RPC；无 token 与撤销后均 `401`；token DELETE `204`、列表无残留 | token 精确删除；无外部对象、无明文 token |
| `OFFER-10` | verified | Offer API/Page owner | 创建跨页 Offer，真实点击第 2 页、删除末项、刷新后 API/DOM 页码钳制与 total 复读 | 13/13 DELETE/404；DB=0 |
| `REPORT-02` | verified | Reports/Strategy Unit owner | Script Writer/Prediction 真实 completed snapshot；alias normalizer 保留绑定；metrics/report/Strategy POST/GET 与刷新通过 | Strategy、PublishingJob、Creation、Offer、channel DELETE/404；DB=0 |
| `UI-01` | blocked | DAM integration/UI owner | `/content/publish` 与 capability API `200`，但 `mode=compat; ready=true; media_reference_enabled=false`，source card 未渲染；未创建引用 | 提供真实 `real/ready/media_reference_enabled` binding 与 source-media fixture 后重放；只读清理 |

本次投影覆盖 31 个 tested 与 10 个 failed 的最新 run；其余 65 个 ID 沿用原始 106 行最新有效记录。当前 106-ID 剩余 blocked 为 `A11Y-01`、`CAP-GATE-04`、`PUBLISH-07`、`SIM-02`、`STUDIO-02~04`、`UI-01`。`runs-20260825.jsonl` 仍为 append-only 证据源；本段只记录 projection，不改写历史 run。

## 2. 当前签署边界

- 本总账证明验收记录已统一归档，不等于 106 项全部通过。
- `verified`、`tested`、`failed`、`blocked` 必须保持区分；历史通过结论不覆盖当前 canonical 结果。
- 真实外发、平台发布、DAM 审批等明确排除或外部阻塞项，继续按 blocker 记录。

## 3. 当前 failed 三角度责任分流

以下分流以 JSONL 最新唯一记录为准，共 10 项；不把历史“通过”或补充页面 ID 覆盖为 canonical 通过。

| 角度 | matrix_id | 根因/责任边界 | 修复断言 | 解除条件 | 清理条件 |
|---|---|---|---|---|---|
| Content 实现、数据契约与页面状态 | `BRAND-02~05`、`OFFER-10`、`REPORT-02`、`UI-01` | BrandKit acceptance fixture/唯一性前置、Offer 分页投影、报告不可变预测快照绑定/旧断言、发布页 UI/design-system 语义分别存在缺口；owner 为 BrandKit/Offer/Reports/Publish UI 与 Content acceptance | 必须通过真实点击、API/DB 复读、刷新、错误/重试（适用时）、精确清理和 DELETE/404；不以 GET 200 或静态通过代替 | 同一现有 API/service/组件/DTO/状态机修复后，定向与相关测试通过，真实 Cookie 回放记录 `verified` 或可解释 `failed` | 临时 Offer、BrandKit、Asset、Strategy Unit、PublishingJob/Creation 按 ID 删除并复读 404；黄金数据不改写 |
| Provider 运行时与终态 | `AI-SCENE-01`、`ASSET-AI-01` | scene/model 运行日志未命中；Asset 上传后长期 pending，Provider/worker 未形成 terminal；owner 为 Provider/Asset AI 与 Content acceptance | 读取既有 `has_key`、active config、scene binding、Workspace authorization；配置完整才执行真实调用；成功需 terminal 与 runtime trace，失败需 fail-closed、保留原因、可重试 | Provider owner 授权既有 adapter/fixture，运行时形成真实 terminal trace；不得新建 client/store/DTO、mock、fallback 或平行 Provider | 恢复原 scene/config；删除精确 Asset、TaskRun、Offer/Creation，API/DB/UI 均无残留；Provider secret 不写入证据 |
| 安全接线与 MCP 验收证据 | `DCI-MCP-02` | exact `/mcp`、scoped token、JSON-RPC initialize/协议协商和 token 失效必须拆为可审计的正向链路；owner 为 Content API/Nginx 与 acceptance | 现有 scoped disposable token 认证 `initialize` 成功，协议协商可复读；删除 token 后再次请求稳定失效；无 token 负向用例保持 401 | exact `/mcp` 与 `/mcp/` 均代理到同一 API，正向 200/协议证据和删除后 401/403/失效证据齐全 | token 精确删除并验证失效；无外部对象、无明文 token、无真实平台副作用 |

生产测试/部署准入：上述 10 项全部完成对应真实证据、相关测试、OpenSpec strict、build/lint/typecheck，且 `failed=0` 或每个剩余项被明确改判为 `blocked` 并记录 owner/解除条件后，才可进入生产测试评审。本文不授权部署、发布、真实平台外发或 DAM 审批。

## 3. 全量记录（历史明细；最新状态以 1.1 投影为准）

### A11Y-01 — blocked

- 路由：/content/publish
- 角色：super_admin
- Workspace：Golden Seed
- 动作：键盘 focus/active 检查
- 预期：互动控件有清晰 focus/active
- 实际：当前浏览器仅完成只读 DOM；real-only 控件未渲染
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/A11Y-01
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：需要三浏览器键盘 harness 且 DAM real 控件可达
- Owner：Content acceptance owner
- Blocker：Publish UI/design-system owner
- 完成时间：2026-08-24T12:13:36.885Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### ADMIN-01 — verified

- 路由：/admin/users
- 角色：super_admin
- Workspace：acceptance-browser-20260824-r2
- 动作：删除本轮临时用户并复读数据库
- 预期：临时用户不存在；Golden 用户保持 active
- 实际：DELETE 3；临时用户计数=0；5 个 Golden 用户 is_active=true
- HTTP：PostgreSQL readback=200
- Canonical source：`{"run":"20260824-acceptance-real-continuation","line":16}`
- Trace：PostgreSQL cleanup readback
- Evidence path：无
- 清理：3 个本轮 acceptance 用户已永久删除；acceptance-browser-20260824-r2 Workspace 按约定保留
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay, 20260824-acceptance-real-continuation

### ADMIN-02 — tested

- 路由：/admin/users
- 角色：super_admin
- Workspace：acceptance-browser-20260824-r2
- 动作：检查临时账号启停与重置密码控件
- 预期：真实启用/停用/重置动作可达，不影响 Workspace 内容
- 实际：临时账号行显示启用中、停用、重置密码控件；本轮未对黄金账号写入
- HTTP：GET admin list=200; no destructive request
- Canonical source：`{"run":"20260824-acceptance-real-continuation","line":3}`
- Trace：IAB DOM snapshot admin table
- Evidence path：无
- 清理：临时账号待精确停用/删除
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → tested
- 来源 runs：20260822-233002, 20260824-golden-real-replay, 20260824-acceptance-real-continuation

### AI-SCENE-01 — failed

- 路由：/settings -> AI business action
- 角色：super_admin
- Workspace：Golden Seed
- 动作：保存 scene、执行安全 AI 动作、恢复原配置
- 预期：调用必须命中所选 scene/model
- 实际：scene PUT 200 且恢复成功，但 runtime log_match=false
- HTTP：scene PUT 200 且恢复成功，但 runtime log_match=false
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/AI-SCENE-01
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：原配置已恢复
- Owner：Content acceptance owner
- Blocker：AI provider owner
- 完成时间：2026-08-24T12:13:38.323Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### ASSET-AI-01 — failed

- 路由：/content/offers/{id}?tab=assets
- 角色：super_admin
- Workspace：Golden Seed
- 动作：上传 acceptance 图片、刷新、视觉解析、失败重试、删除
- 预期：终态 tags_json/confidence 或可解释失败
- 实际：上传 201 后长期 pending，未到 terminal；清理已 404
- HTTP：Asset/Offer DELETE -> 404
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/ASSET-AI-01
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：Provider 任务未终态
- Owner：Content acceptance owner
- Blocker：Asset AI owner
- 完成时间：2026-08-24T12:13:38.323Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### ASSIST-01 — verified

- 路由：/content/assistant
- 角色：content_user
- Workspace：acceptance-browser-20260824-r2
- 动作：读取 Assistant 会话列表、消息与记忆入口
- 预期：非管理员不可进入 Assistant 写能力
- 实际：页面可达但明确显示 Assistant is restricted to Content administrators；发送 disabled，工具输入 disabled
- HTTP：GET assistant surface=200; protected assistant API 403
- Canonical source：`{"run":"20260824-acceptance-real-continuation","line":6}`
- Trace：IAB DOM snapshot assistant restricted
- Evidence path：无
- 清理：无新线程/消息
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay, 20260824-acceptance-real-continuation

### ASSIST-02 — tested

- 路由：/content/assistant
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：检查 SSE 回复、历史失败和停止入口
- 预期：增量显示、断流/Provider 失败业务化
- 实际：历史消息含真实回答、action_required、failed(TypeError/ValidationError)；未显示模拟成功；发送框为空 disabled
- HTTP：historical SSE/task evidence; no new send
- Canonical source：`{"run":"20260824-golden-real-replay","line":26}`
- Trace：assistant DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：本轮未新增 TaskRun，避免黄金数据污染
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified → tested
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### ASSIST-03 — verified

- 路由：/content/assistant
- 角色：super_admin
- Workspace：Golden Seed
- 动作：线程创建/刷新/DELETE/404
- 预期：线程状态一致
- 实际：POST 201; GET=200
- HTTP：POST 201; GET=200
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/ASSIST-03
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE 3e9e3a7b-08e8-458c-9dde-646e390e4ce8 -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.323Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### ASSIST-04 — tested

- 路由：/content/assistant
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：检查 memory 候选接受/拒绝状态
- 预期：真实 memory 状态可复读
- 实际：历史消息显示 candidate/action_required；当前商品临时 memory 已创建并可复读
- HTTP：POST memory=201; GET=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":28}`
- Trace：assistant/offer memory DOM snapshots
- Evidence path：无
- 清理：待用户确认后删除 memory 50e71c8a-81ad-433d-b8d0-1d4079d7fe12
- Owner：未记录
- Blocker：浏览器删除需动作时确认
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → tested
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### ASSIST-05 — tested

- 路由：/content/assistant
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：读取历史工具调用 start/end 与最终回答
- 预期：工具结果支撑回答，失败不造假
- 实际：历史消息展示真实 topic/content/image 工具 action_required、failed、executed 与未写入说明
- HTTP：historical tool/task evidence
- Canonical source：`{"run":"20260824-golden-real-replay","line":29}`
- Trace：assistant DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：未新增工具调用
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → tested
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### ASSIST-PI-01 — verified

- 路由：/content/assistant + /settings
- 角色：super_admin/content_user
- Workspace：My Workspace
- 动作：用当前契约创建临时 Content 用户，管理员与受限用户真实 Cookie 页面复放
- 预期：管理员 Assistant/MCP 可达；Content 用户发送禁用并显示管理员限制
- 实际：assistant-pi-memory-acceptance 1/1 通过；管理员可见“智能问答/记忆整理/MCP 接入”，受限用户显示管理员限制且发送 disabled
- HTTP：两次 signin 200；受限 API/UI 403/disabled
- Canonical source：`{"run":"20260822-233002","line":42}`
- Trace：frontend/test-results/assistant-pi-memory-acceptance*
- Evidence path：无
- 清理：临时账号 5200682e-7274-4cdc-b05e-42ab9fe56f4f DELETE 200 后停用
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002

### AUTH-01 — verified

- 路由：/login
- 角色：super_admin
- Workspace：My Workspace
- 动作：打开登录页并等待 setup-status
- 预期：真实登录表单与初始化状态可见
- 实际：表单可见；初始化文案为 DAM 素材资产域 + AI 内容生产与分发域
- HTTP：GET /login=200; setup-status=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":1}`
- Trace：auth-02-login.png
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### AUTH-02 — verified

- 路由：/login
- 角色：super_admin
- Workspace：My Workspace
- 动作：输入 Golden super-admin 并登录
- 预期：真实 signin 写入 HttpOnly Cookie 并进入受保护页
- 实际：pathname=/settings; Cookie HttpOnly=true; role=super_admin
- HTTP：POST /api/v1/auth/signin=200; GET /api/v1/auth/me=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":2}`
- Trace：auth-02-login.png
- Evidence path：无
- 清理：session retained for replay
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → blocked
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### AUTH-03 — verified

- 路由：/login
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：输入错误密码提交
- 预期：真实后端错误，不跳转、不模拟成功
- 实际：保持 /login，显示 Incorrect email or password
- HTTP：POST /api/v1/auth/signin=401
- Canonical source：`{"run":"20260824-golden-real-replay","line":12}`
- Trace：DOM snapshot: login alert
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### AUTH-04 — verified

- 路由：/content -> /login
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：点击退出系统并重新登录
- 预期：真实 signout 后回到登录页
- 实际：点击退出系统后 pathname=/login；随后黄金管理员重新登录成功
- HTTP：POST /api/v1/auth/signout=200; signin=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":13}`
- Trace：DOM snapshot
- Evidence path：无
- 清理：session restored
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → blocked
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### BOUND-01 — verified

- 路由：/content/proposals
- 角色：super_admin
- Workspace：source
- 动作：打开 /content/proposals
- 预期：退场页明确导航
- 实际：title=内容工坊 \| 钱言AI; text=统一内容中台 工作空间 My Workspace 素材资产域 素材中台 分镜脚本 成片库 质量管理 CONTENT 内容生产域 企业资产 产品服务 品牌资产 知识库 AI助手 达人合作 成效分析 策略仿真 发布中心 内容工坊 创作工具 选题工坊 内容创作 脚本创作 图片创作 系统管理 用户管理 退出系统 内容工坊 G golden.super-admin 全局管理员 旧页面说明 方案管理已退场  这个入口已不再作为日常工作页，内容创作与发布请回到内容工坊。  为什么不再展示方案列表  旧页面里的方案附件、提交人和流转状态并不来自当前内容系统，继续展示会误导日常使用。  创作方向会随着知识、素材和选题持续演进，不再单独维护一份方案列表。  最终内容请在内容工坊完成编辑，再进入发布中心流程。  下一步工作面  请从内容工坊查看内容，并在最终产物进入发布前完成确认。  前往内容工坊 查看内容确认
- HTTP：page GET 200
- Canonical source：`{"run":"20260824-golden-multitenant-final2","line":275}`
- Trace：无
- Evidence path：无
- 清理：只读，无新增对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2

### BOUND-02 — verified

- 路由：/content/videos
- 角色：super_admin
- Workspace：source
- 动作：打开 /content/videos
- 预期：范围外说明页
- 实际：title=内容工坊 \| 钱言AI; text=统一内容中台 工作空间 My Workspace 素材资产域 素材中台 分镜脚本 成片库 质量管理 CONTENT 内容生产域 企业资产 产品服务 品牌资产 知识库 AI助手 达人合作 成效分析 策略仿真 发布中心 内容工坊 创作工具 选题工坊 内容创作 脚本创作 图片创作 系统管理 用户管理 退出系统 内容工坊 G golden.super-admin 全局管理员 视频生成已排除  当前验收范围聚焦文本、图片、素材、知识、策略、发布和助手链路。  本期不开放视频链路  本轮只验收内容策划、文案生成、图片创作、素材打标、知识沉淀、策略复盘、发布中心和智能问答。 直达本页时仅展示范围说明，不提供生成表单，也不把视频能力计入当前完成项。  继续脚本创作  脚本工作室仍作为文本生成闭环的一部分验收，生成结果会保存为创作历史。  继续图片创作  图片工作室继续使用真实商品、品牌和参考素材生成视觉内容，不降级为视频链路。
- HTTP：page GET 200
- Canonical source：`{"run":"20260824-golden-multitenant-final2","line":276}`
- Trace：无
- Evidence path：无
- 清理：只读，无新增对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2

### BOUND-03 — verified

- 路由：/dam
- 角色：super_admin
- Workspace：source
- 动作：打开 /dam
- 预期：DAM 边界页
- 实际：title=钱言AI; text=统一内容中台 工作空间 My Workspace 素材资产域 素材中台 分镜脚本 成片库 质量管理 CONTENT 内容生产域 企业资产 产品服务 品牌资产 知识库 AI助手 达人合作 成效分析 策略仿真 发布中心 内容工坊 创作工具 选题工坊 内容创作 脚本创作 图片创作 系统管理 用户管理 退出系统 素材中台 G golden.super-admin 全局管理员 素材库  上传并归档原始拍摄照片和视频。首屏仅加载一级文件夹，支持大文件直传云端与脚本多对多 Tab 关联。  新建文件夹 上传素材 所有格式 图片 视频 文档 全部素材 素材打包 3 个文件 • 共 1.3 MB 打包下载 2605南京仙林华曦府项目 194 个文件 • 共 12.0 GB 打包下载 26年4月南通工厂生产线 92 个文件 • 共 682.1 MB 打包下载
- HTTP：page GET 200
- Canonical source：`{"run":"20260824-golden-multitenant-final2","line":277}`
- Trace：无
- Evidence path：无
- 清理：只读，无新增对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2

### BOUND-04 — tested

- 路由：/api/v1/{public/poll,candidates,reconciliation,sync-metrics}
- 角色：super_admin
- Workspace：Golden Seed
- 动作：只读探针
- 预期：410/disabled 且无 TaskRun
- 实际：探针已执行并记录真实 HTTP
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/BOUND-04
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.324Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested → verified
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### BOUND-05 — tested

- 路由：全前端主链
- 角色：super_admin
- Workspace：Golden Seed
- 动作：扫描页面、请求、DOM、失败态、刷新数据
- 预期：无内联 mock/fallback
- 实际：本轮浏览器未观察到模拟成功；静态扫描由现有门禁提供
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/BOUND-05
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:37.071Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### BRAND-01 — verified

- 路由：/content/brands
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：刷新、筛选、打开企业品牌规范
- 预期：真实 BrandKit 列表与详情
- 实际：品牌套件中心显示 3 套规范；筛选超冷并打开配置页成功
- HTTP：GET /api/v1/brandkits=200; detail=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":17}`
- Trace：brands DOM snapshot
- Evidence path：无
- 清理：未修改黄金 BrandKit
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → blocked
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### BRAND-02 — failed

- 路由：/content/brands/
- 角色：super_admin
- Workspace：Golden Seed
- 动作：点击详情、保存名称/颜色/字体/Logo/语气建议并刷新
- 预期：真实 PATCH/子资源 CRUD，失败不显示成功
- 实际：BrandKit POST 409; detail=0
- HTTP：BrandKit POST 409; detail=0
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/BRAND-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：No BrandKit created; DELETE/GET 404
- Owner：BrandKit owner
- Blocker：BrandKit POST 409 unique workspace precondition
- 完成时间：2026-08-24T12:13:37.546Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### BRAND-03 — failed

- 路由：/content/brands/
- 角色：super_admin
- Workspace：Golden Seed
- 动作：点击详情、保存名称/颜色/字体/Logo/语气建议并刷新
- 预期：真实 PATCH/子资源 CRUD，失败不显示成功
- 实际：BrandKit POST 409; detail=0
- HTTP：BrandKit POST 409; detail=0
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/BRAND-03
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：No BrandKit created; DELETE/GET 404
- Owner：BrandKit owner
- Blocker：BrandKit POST 409 unique workspace precondition
- 完成时间：2026-08-24T12:13:37.547Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：tested → blocked → failed → verified
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### BRAND-04 — failed

- 路由：/content/brands/
- 角色：super_admin
- Workspace：Golden Seed
- 动作：点击详情、保存名称/颜色/字体/Logo/语气建议并刷新
- 预期：真实 PATCH/子资源 CRUD，失败不显示成功
- 实际：BrandKit POST 409; detail=0
- HTTP：BrandKit POST 409; detail=0
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/BRAND-04
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：No BrandKit created; DELETE/GET 404
- Owner：BrandKit owner
- Blocker：BrandKit POST 409 unique workspace precondition
- 完成时间：2026-08-24T12:13:37.547Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：tested → blocked → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### BRAND-05 — failed

- 路由：/content/brands/
- 角色：super_admin
- Workspace：Golden Seed
- 动作：点击详情、保存名称/颜色/字体/Logo/语气建议并刷新
- 预期：真实 PATCH/子资源 CRUD，失败不显示成功
- 实际：voice suggestion job remained pending after 90 polls; invalid-file branch returned 400 without mutation
- HTTP：POST invalid_file=400; job polling=90
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：frontend/test-results/workshop-brand-knowledge-a-8ec07-nd-QA-then-cleans-exact-IDs-chromium/trace.zip
- Evidence path：output/playwright/workshop-brand-knowledge-evidence.json
- 清理：BrandKit/Offer/Knowledge DELETE/404; DB residual=0
- Owner：Brand voice provider owner
- Blocker：Brand voice provider/job did not reach terminal
- 完成时间：2026-08-24T12:13:37.548Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### BROWSER-01 — verified

- 路由：/login + Content routes
- 角色：super_admin
- Workspace：Golden Seed
- 动作：当前浏览器真实登录、列表、CRUD、刷新、清理
- 预期：浏览器能力独立记录
- 实际：chromium real cookie replay completed
- HTTP：signin=200; routes=200
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/BROWSER-01
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：所有 disposable IDs -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.324Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### BROWSER-01-FIREFOX — tested

- 路由：Firefox fresh browser smoke
- 角色：super_admin
- Workspace：My Workspace
- 动作：Firefox 真实 Cookie 登录并读取 auth/me
- 预期：Firefox 独立登录进入受保护页
- 实际：独立 content-reachable smoke 通过；BROWSER-01 专项 harness 因自身 waitForURL race 超时
- HTTP：setup-status/auth/me 2xx；专项未发业务写入
- Canonical source：`{"run":"20260822-233002","line":98}`
- Trace：content-reachable uncovered smoke + BROWSER-01 Firefox trace
- Evidence path：无
- 清理：无业务 fixture
- Owner：未记录
- Blocker：专项 harness login helper 需增加 setup-status 等待
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → tested
- 来源 runs：20260822-233002

### BROWSER-01-WEBKIT — verified

- 路由：WebKit fresh browser closure
- 角色：super_admin
- Workspace：My Workspace
- 动作：WebKit 真实 Cookie、KOL Pager、临时上传、Assistant SSE stop、精确清理
- 预期：WebKit 独立完成 BROWSER-01 全链路
- 实际：BROWSER-01 WebKit 1/1 通过；独立 auth smoke 复跑 1/1 通过
- HTTP：登录、KOL、upload、SSE、DELETE/404 2xx
- Canonical source：`{"run":"20260822-233002","line":99}`
- Trace：content-uncovered-browser-closure WebKit；18081
- Evidence path：无
- 清理：临时 KOL/upload/thread finally 精确清理
- Owner：未记录
- Blocker：Chromium/Firefox 专项 harness 仍需修复后复跑
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### BROWSER-02 — tested

- 路由：Compose frontend -> Nginx -> /login
- 角色：environment
- Workspace：N/A
- 动作：在同一 node:22-alpine、worktree bind、依赖/next 卷中直接 next build --webpack，重启前端并重启 Nginx
- 预期：当前 worktree build 成功、静态 chunk 可读、入口 200
- 实际：Next build --webpack 成功；手工恢复的同镜像前端 Ready；Nginx 重启后 /login 200；绕过失败的 Corepack install 命令，非标准 Compose command
- HTTP：Build exit 0；GET /login 200
- Canonical source：`{"run":"20260822-233002","line":96}`
- Trace：docker compose run frontend build 输出；docker logs frontend；GET 18081/login 200
- Evidence path：无
- 清理：未改 compose/source；保留同一 frontend_next/node_modules 卷和手工前端容器
- Owner：未记录
- Blocker：标准 Compose 原命令仍会 Corepack 循环；需把本次运行态修复回标准 Compose 后再升级 verified
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → tested
- 来源 runs：20260822-233002

### BROWSER-03 — verified

- 路由：Chromium/Firefox/WebKit protected read-only subset
- 角色：super_admin
- Workspace：My Workspace
- 动作：三浏览器真实 Sign In 后读取 protected Content/Publish 与 compat status，不沿用 Chromium 写入结论
- 预期：三引擎均可登录并读取受保护页面，能力差异真实呈现
- 实际：Chromium、Firefox、WebKit 独立 smoke 均进入受保护页；Publish/compat 只读请求成功；未外推为 DAM real 写入通过
- HTTP：三引擎 signin/auth/me、Content/Publish 读取 2xx
- Canonical source：`{"run":"20260822-233002","line":122}`
- Trace：content-reachable uncovered smoke + BROWSER-01 full traces；18081
- Evidence path：无
- 清理：无业务 fixture
- Owner：未记录
- Blocker：未执行外部 DAM/平台写入
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### CAP-GATE-01 — verified

- 路由：/content 发布前确认
- 角色：super_admin
- Workspace：My Workspace
- 动作：读取 compat 能力状态并观察审核提交 gate；继续读取本地 Creation/内容列表
- 预期：review gate 可用性与原因真实；外部 real 未就绪不阻断本地 Content CRUD
- 实际：真实 cookie compat status 200：review_submission_enabled=true、ready=true；media/finished false；Content 页面与本地 Creation/Offer 仍可读写，未创建外部任务
- HTTP：GET /api/v1/publish/dam-integration-status 200；Content CRUD 2xx
- Canonical source：`{"run":"20260822-233002","line":127}`
- Trace：tmp-capability-probes + content-reachable traces；18081
- Evidence path：无
- 清理：只读/临时对象已清理
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### CAP-GATE-02 — verified

- 路由：/content/publish 成片/来源素材区
- 角色：super_admin
- Workspace：My Workspace
- 动作：读取 finished_video_enabled/media_reference_enabled=false 状态，刷新发布历史并检查 real-only 区块
- 预期：对应区块隐藏/disabled 并显示原因；jobs/history 仍可用
- 实际：compat status 200 且 media_reference_enabled=false、finished_video_enabled=false；发布历史/本地账本仍可读；未显示或提交 real-only 外部任务
- HTTP：GET /api/v1/publish/dam-integration-status 200；GET /api/v1/publish/jobs 2xx
- Canonical source：`{"run":"20260822-233002","line":128}`
- Trace：tmp-capability-probes + content-reachable publish traces；18081
- Evidence path：无
- 清理：只读，无外部对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### CAP-GATE-03 — verified

- 路由：Content 非 DAM 路由
- 角色：super_admin
- Workspace：My Workspace
- 动作：在外部能力关闭时访问 Offer、Brand、Knowledge、KOL、Creation、Topic/Article/Script/Image、Reports/Simulation
- 预期：Content API 与本地 CRUD 仍可用，不出现全局 DAM unavailable 锁
- 实际：本轮已有真实 Chromium route/CRUD/生成/报告证据；各页面继续使用 contentApi，外部 compat gate 未阻断本地链路
- HTTP：代表 Content API 2xx；临时对象 DELETE 204/GET 404
- Canonical source：`{"run":"20260822-233002","line":129}`
- Trace：content-reachable + partial capability + uncovered traces；18081
- Evidence path：无
- 清理：本地临时对象均精确清理
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### CAP-GATE-04 — blocked

- 路由：/content/publish
- 角色：super_admin
- Workspace：Golden Seed
- 动作：点击发布中心并读取 capability，再刷新
- 预期：DAM real-only 控件仅在 capability ready 时启用
- 实际：capabilities=200, real_only=1
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/CAP-GATE-04
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：真实 DAM manifest/provider/secret/observability 缺失
- Owner：Content acceptance owner
- Blocker：DAM integration owner
- 完成时间：2026-08-24T12:13:36.884Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### CONCUR-01 — tested

- 路由：/content/assistant
- 角色：super_admin
- Workspace：Golden Seed
- 动作：普通双击发送、停止、刷新
- 预期：最多一个真实流请求，旧流不覆盖
- 实际：本轮只读回放未产生外发；页面请求链保持可见
- HTTP：本轮只读回放未产生外发；页面请求链保持可见
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/CONCUR-01
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE 3e9e3a7b-08e8-458c-9dde-646e390e4ce8 -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:37.931Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### DCI-COMPAT-01 — verified

- 路由：/content/publish + /api/v1/publish/dam-integration-status
- 角色：super_admin
- Workspace：My Workspace
- 动作：真实浏览器 cookie 读取兼容审核状态并检查页面不渲染 real-only 素材/成片控件
- 预期：compat/ready/review 状态真实返回，real-only 能力关闭且不假称成功
- 实际：Chromium 真实 cookie GET 200，mode=compat、ready=true、review_submission_enabled=true、media_reference_enabled=false、finished_video_enabled=false；页面未创建外部任务
- HTTP：GET /api/v1/publish/dam-integration-status 200
- Canonical source：`{"run":"20260822-233002","line":123}`
- Trace：tmp-capability-probes Chromium；18081
- Evidence path：无
- 清理：只读，无外部对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### DCI-MCP-01 — failed

- 路由：/mcp
- 角色：super_admin
- Workspace：Golden Seed
- 动作：无 token 认证负向探针
- 预期：生产无 token 必须 401
- 实际：HTTP 404; no token endpoint unavailable
- HTTP：HTTP 404（当前 ALLOW_OPEN_ACCESS 放行）
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/DCI-MCP-01
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象
- Owner：MCP integration owner
- Blocker：MCP route not exposed at 18081
- 完成时间：2026-08-24T12:13:36.968Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### DCI-MCP-02 — failed

- 路由：/mcp
- 角色：super_admin
- Workspace：Golden Seed
- 动作：JSON-RPC initialize
- 预期：返回 JSON-RPC 2.0 与协商协议
- 实际：HTTP 404; JSON-RPC initialize unavailable
- HTTP：HTTP 404
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/DCI-MCP-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象
- Owner：MCP integration owner
- Blocker：MCP route not exposed at 18081
- 完成时间：2026-08-24T12:13:36.967Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### DCI-OPS-01 — verified

- 路由：Docker API runtime DAM env
- 角色：environment
- Workspace：N/A
- 动作：读取 fresh API 容器 DAM 相关环境投影并检查 deny-list
- 预期：不注入旧 callback key/path；compat 模式健康运行
- 实际：fresh API env：DAM_INTEGRATION_MODE=compat、DAM_CONTRACT_PROBE_VERIFIED=false；未发现 DAM_CALLBACK_KEY/DAM_REVIEW_TASKS_PATH；health 200
- HTTP：docker exec env read-only；GET /health 200
- Canonical source：`{"run":"20260822-233002","line":134}`
- Trace：docker exec content_feat_submit_adapters-api-1 env；18001
- Evidence path：无
- 清理：只读，无容器配置写入
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### DCI-REAL-00 — verified

- 路由：API real-mode preflight
- 角色：environment
- Workspace：N/A
- 动作：使用当前 API 镜像直接启动临时 real-mode 容器，不提供 DAM secret/probe/worker 前置
- 预期：real 模式前置不满足时启动 fail-closed，不进入业务服务
- 实际：临时容器启动在 lifespan 以 DAM_REAL_PREFLIGHT_FAILED 退出；未修改现有容器、数据库或外部系统
- HTTP：container exit 1；DamContractError DAM_REAL_PREFLIGHT_FAILED
- Canonical source：`{"run":"20260822-233002","line":135}`
- Trace：docker run content_feat_submit_adapters-api:latest logs
- Evidence path：无
- 清理：临时容器自动删除；现有服务未受影响
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### ENV-01 — tested

- 路由：compose://content_feat_submit_adapters
- 角色：audit
- Workspace：Golden source + Golden clone + acceptance temp scope
- 动作：执行指定 Golden acceptance 脚本并观察 Docker/私有卷健康
- 预期：Docker API、API/frontend/Nginx 健康；脚本能读取 /golden-secrets/providers.env
- 实际：首次因 Docker Desktop/WSL engine 不可用失败；启动 Docker Desktop 后恢复，Golden Chromium 5/5 passed；中途 Nginx/API 曾短暂重启
- HTTP：docker API unavailable→restored; Golden tests 5 passed
- Canonical source：`{"run":"20260824-acceptance-real-continuation","line":17}`
- Trace：golden-acceptance.ps1 output; Docker status/logs
- Evidence path：无
- 清理：未修改 Golden；本轮 acceptance temp 账号停用，Offer/KOL 已删除
- Owner：未记录
- Blocker：环境曾发生 Docker Desktop/WSL 重启，后续已恢复
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → tested
- 来源 runs：20260822-233002, 20260824-golden-continuation, 20260824-acceptance-real-continuation

### ENV-02 — verified

- 路由：/health/oransim + /settings
- 角色：super_admin
- Workspace：Golden Seed
- 动作：健康检查、页面刷新与失败提示
- 预期：真实健康状态和稳定业务错误
- 实际：health=200；页面可达
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/ENV-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.324Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### HIST-01 — verified

- 路由：/content/offers/00000000-0000-0000-0000-000000000000
- 角色：super_admin
- Workspace：source
- 动作：读取不存在商品并检查真实 404 空态
- 预期：稳定 404/业务空态，不 500、不伪造成功
- 实际：status=404
- HTTP：GET /api/v1/offers/{missing}=404
- Canonical source：`{"run":"20260824-golden-multitenant-final2","line":252}`
- Trace：无
- Evidence path：无
- 清理：只读，无新增对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2

### KNOW-01 — verified

- 路由：/content/knowledge
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：切换商品级/企业级、筛选、搜索、分页控件
- 预期：真实 scope/filter/page
- 实际：商品/企业级下拉、类型筛选、搜索框和分页状态均可达；当前显示 1 条真实知识
- HTTP：GET /api/v1/knowledge=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":22}`
- Trace：knowledge DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### KNOW-02 — verified

- 路由：/content/offers/bd92d9c0-f794-451d-bc0a-e381b5236879?tab=knowledge
- 角色：workspace_admin
- Workspace：acceptance-browser-20260824-r2
- 动作：手工新增临时知识、刷新读取、删除
- 预期：真实 knowledge CRUD；删除后 API/DB 不残留
- 实际：新增 Acceptance 临时知识可见；删除后页面消失，DB count=0
- HTTP：POST knowledge=201; DELETE=204; GET after=404
- Canonical source：`{"run":"20260824-golden-real-replay","line":9}`
- Trace：offer-created.png
- Evidence path：无
- 清理：临时知识已精确删除
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### KNOW-03 — verified

- 路由：/content/knowledge
- 角色：super_admin
- Workspace：Golden Seed
- 动作：搜索、刷新、失败/重试后精确删除
- 预期：服务端过滤与刷新一致
- 实际：POST 201; GET list=200
- HTTP：POST 201; GET list=200
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/KNOW-03
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE 4f81ebbe-97cc-4bd1-baa6-6ddbab8a946e -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:37.242Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### KNOW-04 — tested

- 路由：/content/knowledge
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：检查非流式/SSE 知识问答输入
- 预期：真实回答/流事件或准确失败
- 实际：提问按钮在空输入时 disabled；未发送外部 Provider 请求
- HTTP：no question request
- Canonical source：`{"run":"20260824-golden-real-replay","line":24}`
- Trace：knowledge DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：需隔离问答 fixture 才能发送真实问题
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### KOL-01 — verified

- 路由：/content/kols
- 角色：super_admin
- Workspace：acceptance-browser-20260824-r2
- 动作：创建 acceptance-达人档案、列表复读后精确清理
- 预期：真实 profile CRUD 与 Workspace 隔离
- 实际：创建后列表 1 条；服务重启前未完成 UI DELETE，随后 DB 精确删除并复查 0 条
- HTTP：POST=201; GET=200; DB DELETE committed; post-clean count=0
- Canonical source：`{"run":"20260824-acceptance-real-continuation","line":13}`
- Trace：IAB KOL DOM + PostgreSQL cleanup readback
- Evidence path：无
- 清理：profile 59e0a2fb-9a20-411e-bc77-5a7338d6b5c2 已删除
- Owner：未记录
- Blocker：删除后 API 404 未能在服务重启窗口内复读
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → tested → blocked
- 来源 runs：20260822-233002, 20260824-acceptance-write-replay, 20260824-golden-real-replay, 20260824-acceptance-real-continuation

### KOL-02 — verified

- 路由：/content/kols
- 角色：super_admin
- Workspace：Golden Seed
- 动作：点击达人管理并创建/刷新档案
- 预期：保存后可复读
- 实际：POST 201; GET list=200
- HTTP：POST 201; GET list=200
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/KOL-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE 14730b74-c818-4bfc-a5d4-fd2334747027 -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:37.153Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### KOL-03 — tested

- 路由：/content/kols
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：切换仅启用/仅停用/全部与分页
- 预期：服务端过滤后分页
- 实际：筛选与分页控件可达；Golden workspace 无可见已绑定档案
- HTTP：GET profiles=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":32}`
- Trace：kols DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无 relation 导致 fixture 为空
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → blocked
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### KOL-04 — tested

- 路由：/content/kols
- 角色：super_admin
- Workspace：Golden Seed
- 动作：保存动作重复点击/唯一键检查
- 预期：最多一个对象且错误可见
- 实际：本轮唯一键已创建；重复约束由 API 返回
- HTTP：本轮唯一键已创建；重复约束由 API 返回
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/KOL-04
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE ${kolId} -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:37.153Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### MOBILE-02 — tested

- 路由：/content/offer/knowledge/studio/publish/report
- 角色：content_user
- Workspace：My Workspace · 多租户复验
- 动作：390x800 检查长表单、drawer、pager、错误态
- 预期：无溢出、关键控件可点
- 实际：bodyScroll=375<390；表单/错误态可读；侧栏关闭语义需复验
- HTTP：GET routes=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":51}`
- Trace：mobile DOM snapshot
- Evidence path：无
- 清理：viewport reset to 1280x900
- Owner：未记录
- Blocker：Close sidebar action did not remove nodes from accessibility tree
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → blocked → tested
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### MOBILE-03 — tested

- 路由：/content/* shipped routes
- 角色：super_admin
- Workspace：My Workspace
- 动作：390x800 逐个点击 Content 侧栏入口，刷新并检查横向溢出
- 预期：Topic/Article/Script/Image/Offer/Brand/Knowledge/KOL/Assistant/Reports/Simulation/Publish/Creation 均可达且无横溢出
- 实际：content-reachable 390x800 sidebar clicks every shipped Content route 1/1 通过
- HTTP：路由与读取 API 2xx；无业务写入
- Canonical source：`{"run":"20260822-233002","line":57}`
- Trace：frontend/test-results/content-reachable-acceptance* 390x800 sidebar
- Evidence path：无
- 清理：只读，无持久化残留
- Owner：未记录
- Blocker：仅可达性/布局；未将每一路由的保存、失败、重试闭环外推为通过
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested
- 来源 runs：20260822-233002

### OFFER-01 — verified

- 路由：/content/offers
- 角色：workspace_admin
- Workspace：acceptance-browser-20260824-r2
- 动作：读取空商品态、点击新建商品并复读列表
- 预期：真实 offers 列表与空态，无演示数据
- 实际：初始空态；创建后出现 Acceptance R2 智能内容服务，完整度 45
- HTTP：GET /api/v1/offers=200; GET detail=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":6}`
- Trace：offer-created.png
- Evidence path：无
- 清理：Offer bd92d9c0-f794-451d-bc0a-e381b5236879 待删除
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### OFFER-02 — verified

- 路由：/content/offers
- 角色：super_admin
- Workspace：Golden Seed
- 动作：点击新建商品并复读列表/详情
- 预期：真实 Offer CRUD 闭合且失败不模拟成功
- 实际：POST 201; GET list=200
- HTTP：POST 201; GET list=200
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/OFFER-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE bf11d20e-e7c6-437e-b4ba-ff4eb7571a5e -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:37.523Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### OFFER-03 — verified

- 路由：/content/offers
- 角色：super_admin
- Workspace：acceptance-browser-20260824
- 动作：删除临时 Offer→GET 404
- 预期：父对象精确清理
- 实际：delete=204; after=404
- HTTP：DELETE=204; GET=404
- Canonical source：`{"run":"20260824-acceptance-write-replay","line":31}`
- Trace：无
- Evidence path：无
- 清理：acceptance disposable only
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-acceptance-write-replay

### OFFER-04 — verified

- 路由：/content/offers/bd92d9c0-f794-451d-bc0a-e381b5236879
- 角色：workspace_admin
- Workspace：acceptance-browser-20260824-r2
- 动作：点击总览/知识/素材/策略/品牌/记忆并编辑摘要
- 预期：详情 Tab 可达；保存后 API/刷新复读一致
- 实际：6 个 Tab 均可达；摘要保存并刷新后显示“已完成真实回放摘要”
- HTTP：PATCH /api/v1/offers/{id}=200; GET=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":8}`
- Trace：offer-created.png
- Evidence path：无
- 清理：Offer 及关联 Knowledge 待精确删除
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### OFFER-05 — verified

- 路由：/content/offers/82a2b948-238c-4aa4-a143-e69b4efb9722
- 角色：super_admin
- Workspace：acceptance-browser-20260824
- 动作：知识 Tab 新增→API 复读→刷新
- 预期：手工知识真实保存
- 实际：status=200; id=7428c024-56a0-43b0-9198-ab323965cca1; found=true
- HTTP：GET knowledge=200
- Canonical source：`{"run":"20260824-acceptance-write-replay","line":10}`
- Trace：无
- Evidence path：无
- 清理：acceptance disposable only
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-acceptance-write-replay

### OFFER-06 — tested

- 路由：/content/offers
- 角色：super_admin
- Workspace：Golden Seed
- 动作：打开详情、刷新、读取知识/素材关联
- 预期：详情与关联 API 可达
- 实际：GET /offers/bf11d20e-e7c6-437e-b4ba-ff4eb7571a5e=200
- HTTP：GET /offers/bf11d20e-e7c6-437e-b4ba-ff4eb7571a5e=200
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/OFFER-06
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE bf11d20e-e7c6-437e-b4ba-ff4eb7571a5e -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:37.524Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### OFFER-07 — verified

- 路由：/content/offers/{id}?tab=strategy
- 角色：super_admin
- Workspace：My Workspace
- 动作：focused browser test 真实绑定/移除 recommended Knowledge 与 Asset
- 预期：strategy link API 真实持久化、刷新一致、删除后关联消失
- 实际：offer strategy tab binds and removes recommended knowledge and asset 1/1 通过
- HTTP：POST/DELETE strategy-unit knowledge-links/asset-links 2xx
- Canonical source：`{"run":"20260822-233002","line":75}`
- Trace：frontend/test-results/content-partial-capability-acceptance* offer strategy tab binds
- Evidence path：无
- 清理：临时 Offer/Strategy/Knowledge/Asset finally 清理
- Owner：未记录
- Blocker：新建 Strategy Unit drawer 字段漂移仍单独阻断
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → blocked → verified
- 来源 runs：20260822-233002

### OFFER-08 — tested

- 路由：/content/offers/{id}?tab=brand
- 角色：super_admin
- Workspace：My Workspace
- 动作：真实点击品牌 Tab，读取商品 scoped BrandKit 空态并点击前往品牌套件
- 预期：只读真实品牌资产；未配置显示解释态，不硬编码颜色/Logo
- 实际：显示“未配置品牌套件”和真实导航“前往品牌套件”
- HTTP：BrandKit read 2xx/empty
- Canonical source：`{"run":"20260822-233002","line":68}`
- Trace：.playwright-cli/page-2026-08-23T11-32-43-043Z.yml
- Evidence path：无
- 清理：Offer finally 删除；无 BrandKit 残留
- Owner：未记录
- Blocker：BrandKit CRUD 已由 BRAND-01/02/05 独立记录
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested
- 来源 runs：20260822-233002

### OFFER-09 — verified

- 路由：/content/offers/{id}?tab=memory
- 角色：super_admin
- Workspace：My Workspace
- 动作：真实创建 acceptance Memory，编辑、暂停、恢复、移除，刷新后观察计数/文案
- 预期：memories API 状态完整复读；范围为当前商品；移除后不再引用
- 实际：保存、更新、暂停、恢复、移除均真实点击成功；页面分别显示对应业务提示，最终共0条
- HTTP：POST/PATCH 状态变更/DELETE 2xx；刷新读回 0
- Canonical source：`{"run":"20260822-233002","line":69}`
- Trace：.playwright-cli/page-2026-08-23T11-33-37-286Z.yml; page-2026-08-23T11-34-28-440Z.yml; page-2026-08-23T11-34-48-904Z.yml; page-2026-08-23T11-35-13-376Z.yml; page-2026-08-23T11-35-37-647Z.yml
- Evidence path：无
- 清理：Memory 删除；Offer 024cde3f-05cc-4e2e-a62c-2e30706c3211 DELETE 204/GET 404
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### OFFER-10 — failed

- 路由：/content/offers
- 角色：super_admin
- Workspace：Golden Seed
- 动作：建立边界列表并翻页
- 预期：不得固定截断首 100 条
- 实际：当前页面仍固定 page_size=100，未提供 Pager
- HTTP：当前页面仍固定 page_size=100，未提供 Pager
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/OFFER-10
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE ${offerId} -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:37.524Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### PAGING-01 — verified

- 路由：/content\|/content/publish
- 角色：super_admin
- Workspace：Golden Seed
- 动作：Pager、刷新、删除闭环
- 预期：列表 total/页码/DOM 一致
- 实际：created=11
- HTTP：逐条 DELETE/404
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/PAGING-01
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.32Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### PUBLISH-01 — verified

- 路由：/content/publish
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：切换可发布内容/发布历史并刷新
- 预期：真实 jobs/accounts/capabilities 与阻断态
- 实际：可发布 0、历史 3、平台账号 0；默认发送方式=草稿
- HTTP：GET publish data=200; latest draft status business error
- Canonical source：`{"run":"20260824-golden-real-replay","line":39}`
- Trace：publish DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：平台账号与最新草稿状态不可用
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### PUBLISH-02 — verified

- 路由：/content/publish
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：打开配置草稿入口与平台筛选
- 预期：固定草稿方式，不出现 direct/freepublish
- 实际：历史页显示发送方式=草稿；无平台账号时明确引导设置
- HTTP：GET publish=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":40}`
- Trace：publish DOM snapshot
- Evidence path：无
- 清理：未创建外部草稿
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### PUBLISH-03 — verified

- 路由：/content/publish
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：检查无账号/未 ready 提交按钮
- 预期：准确阻断且不新建 TaskRun
- 实际：平台账号 0，页面显示当前没有可用平台账号；未出现提交按钮/未新建 TaskRun
- HTTP：no submit request
- Canonical source：`{"run":"20260824-golden-real-replay","line":41}`
- Trace：publish empty-state DOM
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：外部账号未配置
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### PUBLISH-04 — verified

- 路由：/content/publish
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：打开历史证据与任务状态
- 预期：隐藏 remote ID/key/raw error
- 实际：证据抽屉仅显示平台/草稿/状态/时间/审核记录；无 remote ID 或密钥
- HTTP：GET evidence=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":42}`
- Trace：publish evidence drawer DOM
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### PUBLISH-05 — tested

- 路由：/content/publish
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：读取已有 user_confirmed_sent 历史，不重复发送
- 预期：保留原 draft fact，不合成 remote ID
- 实际：历史卡片显示用户已发送（未由平台核验）；本轮未点击确认/发送
- HTTP：GET history=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":43}`
- Trace：publish history DOM
- Evidence path：无
- 清理：未新建外部任务
- Owner：未记录
- Blocker：缺可安全新增的 disposable draft-backed job
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → tested
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### PUBLISH-06 — tested

- 路由：/content/publish
- 角色：super_admin
- Workspace：Golden Seed
- 动作：打开发布历史、表现、证据抽屉并刷新
- 预期：仅显示业务字段，不显示 TaskRun/raw/remote ID
- 实际：页面可达；未执行外部发送
- HTTP：Creation cleanup
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/PUBLISH-06
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.321Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### PUBLISH-07 — blocked

- 路由：/content/publish
- 角色：super_admin
- Workspace：Golden Seed
- 动作：尝试发布前确认/失败重试
- 预期：真实发布需 DAM provider，禁止外发
- 实际：只读兼容路径；未发送外部平台
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/PUBLISH-07
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DAM provider/secret 缺失
- Owner：Content acceptance owner
- Blocker：DAM integration owner
- 完成时间：2026-08-24T12:13:38.321Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### RBAC-01 — tested

- 路由：/login -> /settings -> /content/offers
- 角色：golden.super_admin / golden.source-admin / golden.source-user / golden.clone-admin / golden.clone-user
- Workspace：Golden source + Golden clone
- 动作：按 scripts/golden-acceptance.ps1 读取私有卷密码，执行 Golden Seed Chromium 套件
- 预期：未认证请求与三种 Content 角色的 Workspace 读取隔离；Provider 控制面拒绝；super_admin 可读取双 Workspace 安全管理面
- 实际：既有 Golden 套件 5/5 通过，覆盖三种 Content 角色 auth/me、offers、capabilities 作用域复读；本轮尚未按更新后的 RBAC-01 单独重放未认证请求
- HTTP：signin/auth/me/offers/capabilities/provider/settings=既有预期 2xx/403；未认证重放待执行
- Canonical source：`{"run":"20260824-acceptance-real-continuation","line":9}`
- Trace：frontend/tests/golden-seed-multitenant-acceptance.spec.ts Chromium output
- Evidence path：无
- 清理：只读，无 Golden 数据写入
- Owner：未记录
- Blocker：RBAC 矩阵已删除 viewer 并显式加入未认证请求；需 fresh 三角色 + 未认证回放；owner=browser acceptance
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → blocked → tested
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay, 20260824-golden-continuation, 20260824-acceptance-real-continuation

### RBAC-03 — verified

- 路由：/api/v1/admin/accounts
- 角色：super_admin
- Workspace：My Workspace
- 动作：旧字段 is_admin 与当前 AccountCreate DTO 对比
- 预期：当前契约只接受 content_role/content_enabled
- 实际：发送 is_admin=false 返回 422 extra_forbidden；当前 DTO 正确拒绝旧字段，但前端旧套件仍发送
- HTTP：POST /api/v1/admin/accounts 422
- Canonical source：`{"run":"20260822-233002","line":37}`
- Trace：frontend/test-results/content-uncovered-browser--2fa5d-Workspace-decisions-aligned-chromium
- Evidence path：无
- 清理：未创建旧字段账号
- Owner：未记录
- Blocker：前端/测试需迁移 DTO，不应将 422 记作 API 失败
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### REPORT-01 — verified

- 路由：/content/reports
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：刷新、日期范围、渠道筛选
- 预期：真实查询请求与空态
- 实际：日期字段、渠道下拉、刷新均可达；显示 0 发布记录
- HTTP：GET reports=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":34}`
- Trace：reports DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### REPORT-02 — failed

- 路由：/content/reports
- 角色：super_admin
- Workspace：Golden Seed
- 动作：真实点击进入页面
- 预期：页面可达
- 实际：Error: [2mexpect([22m[31mlocator[39m[2m).[22mtoContainText[2m([22m[32mexpected[39m[2m)[22m failed  Locator: locator('body') Expected substring: [32m"报告"[39m Received string:    [31m"统一内容中台工作空间My Workspace素材资产域素材中台分镜脚本成片库质量管理Content 内容生产域企业资产产品服务品牌资产知识库AI助手达人合作成效分析策略仿真发布中心内容工坊创作工具选题工坊内容创作脚本创作图片创作系统管理用户管理退出系统成效分析Ggolden.super-admin全局管理员效果复盘成效分析对比发布前预估 ROI 与发布后的直接归因 ROI；转化估算始终单独标记。筛选与动作当前企业按时间和渠道查看回流表现。日期区间开始至结束渠道全部渠道发布记录0实际花费¥0直接归因净收入¥0平均直接归因 ROI-平均偏差-预估偏高0预估偏低0基本匹配0发布回流展示已录入的发布后表现；零/空成本记录保留表现，但不参与 ROI 学习。共 0 条暂无可复盘的发布记录当前日期范围内暂无手工累计表现或可复盘 ROI 记录。用户确认发送并录入平台后台读数后，这里会显示真实表现。需要满足发布任务完成手工累计表现已保存发布前预估已保存"[39m Timeout: 20000ms  Call log: [2m  - Expect "toContainText" with timeout 20000ms[22m [2m  - waiting for locator('body')[22m [2m    - locator resolved to <body class="min-h-full flex flex-col">…</body>[22m [2m    - unexpected value "Loading..."[22m [2m    4 × locator resolved to <body class="min-h-full flex flex-col">…</body>[22m [2m      - unexpected value "统一内容中台工作空间My Workspace素材资产域素材中台分镜脚本成片库质量管理Content 内容生产域企业资产产品服务品牌资产知识库AI助手达人合作成效分析策略仿真发布中心内容工坊创作工具选题工坊内容创作脚本创作图片创作系统管理用户管理退出系统成效分析Ggolden.super-admin全局管理员正在验证 Content 管理员权限..."[22m [2m    - locator resolved to <body class="min-h-full flex flex-col">…</body>[22m [2m    - unexpected value "统一内容中台工作空间My Workspace素材资产域素材中台分镜脚本成片库质量管理Content 内容生产域企业资产产品服务品牌资产知识库AI助手达人合作成效分析策略仿真发布中心内容工坊创作工具选题工坊内容创作脚本创作图片创作系统管理用户管理退出系统成效分析Ggolden.super-admin全局管理员效果复盘成效分析对比发布前预估 ROI 与发布后的直接归因 ROI；转化估算始终单独标记。筛选与动作当前企业按时间和渠道查看回流表现。日期区间开始至结束渠道全部渠道"[22m [2m    37 × locator resolved to <body class="min-h-full flex flex-col">…</body>[22m [2m       - unexpected value "统一内容中台工作空间My Workspace素材资产域素材中台分镜脚本成片库质量管理Content 内容生产域企业资产产品服务品牌资产知识库AI助手达人合作成效分析策略仿真发布中心内容工坊创作工具选题工坊内容创作脚本创作图片创作系统管理用户管理退出系统成效分析Ggolden.super-admin全局管理员效果复盘成效分析对比发布前预估 ROI 与发布后的直接归因 ROI；转化估算始终单独标记。筛选与动作当前企业按时间和渠道查看回流表现。日期区间开始至结束渠道全部渠道发布记录0实际花费¥0直接归因净收入¥0平均直接归因 ROI-平均偏差-预估偏高0预估偏低0基本匹配0发布回流展示已录入的发布后表现；零/空成本记录保留表现，但不参与 ROI 学习。共 0 条暂无可复盘的发布记录当前日期范围内暂无手工累计表现或可复盘 ROI 记录。用户确认发送并录入平台后台读数后，这里会显示真实表现。需要满足发布任务完成手工累计表现已保存发布前预估已保存"[22m
- HTTP：navigation/error
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/REPORT-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象
- Owner：Content acceptance owner
- Blocker：前端页面或运行时错误
- 完成时间：2026-08-24T12:13:35.392Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### REPORT-03 — verified

- 路由：/content/reports
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：读取零/空成本样本
- 预期：表现保留、ROI 显示 -、不进入学习
- 实际：当前无可复盘记录，显示 ROI=- 与空态说明
- HTTP：GET reports=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":35}`
- Trace：reports DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### SET-01 — verified

- 路由：/settings
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：真实登录后逐个点击 API 凭证、单场景覆盖、MCP 接入、预测设置、发布配置、语言与区域 Tab
- 预期：每个 Tab 真实加载或准确显示不可达；无静态假数据
- 实际：6/6 Tab 可达；API 凭证、场景、MCP、预测真实表单；发布配置显示飞书/平台账号不可用业务态；语言区域可达
- HTTP：GET /settings 200；各 Tab API 2xx/业务不可用态
- Canonical source：`{"run":"20260824-acceptance-real-continuation","line":1}`
- Trace：IAB DOM snapshot each Tab
- Evidence path：无
- 清理：只读，无持久化残留
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → tested → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay, 20260824-acceptance-real-continuation

### SET-02 — tested

- 路由：/settings
- 角色：super_admin
- Workspace：Golden Seed
- 动作：真实点击进入页面并刷新；复读页面状态
- 预期：页面可达且状态可见
- 实际：/settings=200
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/SET-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:14.542Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### SET-03 — tested

- 路由：/settings
- 角色：super_admin
- Workspace：Golden Seed
- 动作：真实点击进入页面并刷新；复读页面状态
- 预期：页面可达且状态可见
- 实际：/settings=200
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/SET-03
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:14.665Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### SET-04 — tested

- 路由：/settings
- 角色：super_admin
- Workspace：Golden Seed
- 动作：真实点击进入页面并刷新；复读页面状态
- 预期：页面可达且状态可见
- 实际：/settings=200
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/SET-04
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:14.806Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### SET-05 — verified

- 路由：/api/v1/settings/llm/scenes
- 角色：super_admin
- Workspace：source
- 动作：补充探针 Oransim/预测设置
- 预期：真实端点可达或明确业务不可达
- 实际：status=200; body={"sections":[{"scene_key":"knowledge","label":"知识库建设","icon":"📚","scene_type":"system","model_configs":[{"model_type":"text_llm","model_type_label":"文本 LLM","config_id":"f10a5b46-3485-4472-a93e-4e18d79264e1","config_label":"Golden Seed · Codex APIs","model_name":"gpt-5.6-terra"}]},{"scene_key":"brandkit_extract","label":"品牌规范提取","icon":"🎨","scene_type":"system","model_configs":[{"model_type":"text_llm","model_type_label":"文本 LLM","config_id":"f10a5b46-3485-4472-a93e-4e18d79264e1","config_label
- HTTP：GET /api/v1/settings/llm/scenes=200
- Canonical source：`{"run":"20260824-golden-multitenant-final2","line":292}`
- Trace：无
- Evidence path：无
- 清理：只读，无新增对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2

### SET-06 — tested

- 路由：/settings -> 发布配置
- 角色：super_admin
- Workspace：My Workspace
- 动作：真实打开发布配置，读取 Feishu 连接、平台账号、审批/通知渠道和检查按钮
- 预期：空配置真实显示阻断；探针失败不提示成功，不创建隐藏自审通道
- 实际：页面显示 Feishu 尚未配置、审批渠道为空；平台账号只读投影含未验证/过期态；检查按钮可达
- HTTP：读取配置/账号/capabilities 2xx；无外部写入
- Canonical source：`{"run":"20260822-233002","line":60}`
- Trace：.playwright-cli/page-2026-08-23T11-24-59-976Z.yml
- Evidence path：无
- 清理：只读，无 channel/job 创建
- Owner：未记录
- Blocker：无合法 verified Feishu/平台账号，未点击会触发外部登录/验证的动作
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested
- 来源 runs：20260822-233002

### SET-07 — verified

- 路由：/settings
- 角色：super_admin
- Workspace：acceptance-browser-20260824
- 动作：删除临时 Channel
- 预期：删除后不存在
- 实际：delete=204
- HTTP：DELETE channel=204
- Canonical source：`{"run":"20260824-acceptance-write-replay","line":27}`
- Trace：无
- Evidence path：无
- 清理：acceptance disposable only
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-acceptance-write-replay

### SET-08 — verified

- 路由：/settings
- 角色：content_user
- Workspace：clone
- 动作：点击系统设置并读取权限态
- 预期：非全局管理员显示明确禁止态，API 403
- 实际：settings=403; provider-auth=403
- HTTP：settings=403; provider-auth=403
- Canonical source：`{"run":"20260824-golden-multitenant-final2","line":151}`
- Trace：无
- Evidence path：无
- 清理：只读，无新增对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2

### SET-09 — tested

- 路由：/settings
- 角色：super_admin
- Workspace：Golden Seed
- 动作：真实点击进入页面并刷新；复读页面状态
- 预期：页面可达且状态可见
- 实际：/settings=200
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/SET-09
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:14.935Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### SET-10 — tested

- 路由：/settings
- 角色：super_admin
- Workspace：Golden Seed
- 动作：真实点击进入页面并刷新；复读页面状态
- 预期：页面可达且状态可见
- 实际：/settings=200
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/SET-10
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：无外部对象或精确 DELETE/404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:15.043Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### SHELL-01 — tested

- 路由：/content
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：折叠/展开侧栏并切换 390x800
- 预期：导航可达、移动端无横向溢出
- 实际：Toggle sidebar 可达；390x800 bodyScroll=375<390；移动端出现 Close sidebar 控件
- HTTP：GET /content=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":14}`
- Trace：DOM snapshot + viewport dimensions
- Evidence path：无
- 清理：viewport later reset to 1280x900
- Owner：未记录
- Blocker：移动端点击 Close sidebar 后可见树仍保留侧栏节点，需复验交互视觉态
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### SHELL-02 — verified

- 路由：/admin/users
- 角色：super_admin
- Workspace：My Workspace→acceptance-browser-20260824-r2
- 动作：点击 Workspace 切换器并切换到 disposable Workspace
- 预期：真实切换并携带 X-Workspace-Id，页面显示新 Workspace
- 实际：切换器列出 3 Workspace；顶部显示 acceptance-browser-20260824-r2
- HTTP：GET /api/v1/auth/workspaces=200; subsequent requests carry workspace scope
- Canonical source：`{"run":"20260824-golden-real-replay","line":5}`
- Trace：workspace-switch.png
- Evidence path：无
- 清理：待本轮结束恢复 Golden session并删除 disposable Workspace
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### SHELL-03 — verified

- 路由：/api/v1/feedback/status
- 角色：super_admin
- Workspace：source
- 动作：GET /api/v1/feedback/status
- 预期：feedback status 真实返回
- 实际：status=200; body={"enabled":false,"fallback_url":""}
- HTTP：GET /api/v1/feedback/status=200
- Canonical source：`{"run":"20260824-golden-multitenant-final2","line":271}`
- Trace：无
- Evidence path：无
- 清理：只读，无新增对象
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2

### SHELL-04 — verified

- 路由：13 Content routes
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：逐路由导航并读取标题
- 预期：13 个入口均真实可达，标题与矩阵一致
- 实际：offers/brands/knowledge/assistant/kols/reports/strategy/publish/content/topic/article/script/image 全部 GET=200 且 h1 可读
- HTTP：GET x13=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":15}`
- Trace：routeSummary2 DOM snapshots
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → tested
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### SHELL-05 — verified

- 路由：/login、/content、/content/publish document.title
- 角色：super_admin
- Workspace：My Workspace
- 动作：Chromium 真实打开三路径读取 title，并执行一次 Tab 键焦点 smoke
- 预期：业务路由有业务 title，不显示 Create Next App；键盘可取得 activeElement
- 实际：三路径 title 均非 Create Next App（login 当前为“登录 \| 钱言AI”）；Tab 后 activeElement 存在
- HTTP：页面加载 200
- Canonical source：`{"run":"20260822-233002","line":131}`
- Trace：tmp-metadata-a11y Chromium；18081
- Evidence path：无
- 清理：只读，无持久化残留
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002

### SIM-01 — verified

- 路由：/content/strategy-simulations
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：选择商品/平台/创作并读取学习状态
- 预期：真实 chooser 与冷启动提示
- 实际：8 个创作可选；样本数 0、阈值 20、使用 Oransim 原始 ROI
- HTTP：GET simulations=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":36}`
- Trace：strategy DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay, 20260824-golden-real-replay

### SIM-02 — blocked

- 路由：/content/strategy-simulations
- 角色：super_admin
- Workspace：Golden Seed
- 动作：打开仿真、刷新、失败重试
- 预期：真实 TaskRun/review 或明确失败
- 实际：上游 Oransim/Provider 依赖未形成稳定终态
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/SIM-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：上游 Provider 外部阻塞
- Owner：Content acceptance owner
- Blocker：AI provider owner
- 完成时间：2026-08-24T12:13:38.322Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### SIM-03 — tested

- 路由：/content/strategy-simulations
- 角色：super_admin
- Workspace：My Workspace · 多租户复验
- 动作：搜索/选择 Creation、刷新
- 预期：chooser 不因客户端 slice 造假空态
- 实际：现有 8 条 Creation 全部可见；未建立 31+ 新 fixture
- HTTP：GET creations=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":38}`
- Trace：strategy DOM snapshot
- Evidence path：无
- 清理：none
- Owner：未记录
- Blocker：未扩建大批量 fixture
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：blocked → tested
- 来源 runs：20260822-233002, 20260824-golden-real-replay

### STUDIO-01 — tested

- 路由：/content/topic
- 角色：content_user
- Workspace：My Workspace · 多租户复验
- 动作：输入 acceptance- 主题、数量 1、生成并评分
- 预期：真实 topic stream/plan/rating
- 实际：生成成功，topic_plan_id=2cf72a06-0a67-4b74-a2f2-d0e28ca983e5；喜欢/不喜欢均可点击；未显示假成功
- HTTP：POST topic generate=200; rating=200
- Canonical source：`{"run":"20260824-golden-real-replay","line":45}`
- Trace：topic DOM snapshot
- Evidence path：无
- 清理：待确认后删除 topic plan/关联 creation
- Owner：未记录
- Blocker：浏览器删除需动作时确认
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified → blocked → tested
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### STUDIO-02 — blocked

- 路由：/content/article
- 角色：super_admin
- Workspace：Golden Seed
- 动作：输入主题并点击生成/刷新
- 预期：真实 Creation/image job 或可见失败，不得模拟成功
- 实际：Provider 慢链/失败态，本轮未外发
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/STUDIO-02
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：真实生成 Provider 不稳定
- Owner：Content acceptance owner
- Blocker：AI provider owner
- 完成时间：2026-08-24T12:13:38.321Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked → tested → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### STUDIO-03 — blocked

- 路由：/content/script
- 角色：super_admin
- Workspace：Golden Seed
- 动作：输入主题并点击生成/轮询
- 预期：pending/running/completed/failed 真实可见
- 实际：Provider 依赖未形成稳定终态
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/STUDIO-03
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：真实生成 Provider 不稳定
- Owner：Content acceptance owner
- Blocker：AI provider owner
- 完成时间：2026-08-24T12:13:38.322Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：tested → verified → blocked
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### STUDIO-04 — blocked

- 路由：/content/script
- 角色：super_admin
- Workspace：Golden Seed
- 动作：高级编辑保存/重写/B-roll/评分/删除
- 预期：真实 creations API 与失败业务提示
- 实际：未进入外部生成链
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/STUDIO-04
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：真实生成 Provider 不稳定
- Owner：Content acceptance owner
- Blocker：AI provider owner
- 完成时间：2026-08-24T12:13:38.322Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：verified → blocked → tested
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### STUDIO-05 — tested

- 路由：/content/image
- 角色：content_user
- Workspace：My Workspace · 多租户复验
- 动作：输入 acceptance- brief、切换比例/灵感、生成、选择、精修
- 预期：真实 image job/assets/lineage/refine
- 实际：image job efbc1f13-e255-481e-8cb2-e05e6d027be1 completed；选择详情/版本链可见；精修 job aa41a149-b9bf-4306-80e4-268074878be7 failed，界面回到可重试
- HTTP：POST image=202; GET job=completed; refine=failed
- Canonical source：`{"run":"20260824-golden-real-replay","line":49}`
- Trace：image DOM snapshots
- Evidence path：无
- 清理：待确认后删除 jobs/assets
- Owner：未记录
- Blocker：精修 Provider fail，未伪造成功
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified → blocked
- 来源 runs：20260822-233002, 20260824-golden-multitenant, 20260824-golden-multitenant-rerun, 20260824-golden-multitenant-final, 20260824-golden-multitenant-final2, 20260824-golden-real-replay

### UI-01 — failed

- 路由：/content/publish
- 角色：super_admin
- Workspace：Golden Seed
- 动作：检查来源素材卡及互动控件样式/键盘反馈
- 预期：符合 card token 与 focus/active 规范
- 实际：real_only=1;静态规范缺口沿用当前实现
- HTTP：无外部对象
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/UI-01
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：前端规范缺口
- Owner：Content acceptance owner
- Blocker：Publish UI/design-system owner
- 完成时间：2026-08-24T12:13:36.885Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → failed
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### WORK-01 — tested

- 路由：/content
- 角色：super_admin
- Workspace：acceptance-browser-20260824
- 动作：点击内容工坊并读取新 Creation
- 预期：卡片/分页真实可达
- 实际：visible=true
- HTTP：page GET 200
- Canonical source：`{"run":"20260824-acceptance-write-replay","line":20}`
- Trace：无
- Evidence path：无
- 清理：acceptance disposable only
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-golden-multitenant-final2, 20260824-acceptance-write-replay

### WORK-02 — verified

- 路由：/content
- 角色：super_admin
- Workspace：acceptance-browser-20260824
- 动作：删除临时 Creation→GET 404
- 预期：子资源与页面精确清理
- 实际：delete=204; after=404
- HTTP：DELETE=204; GET=404
- Canonical source：`{"run":"20260824-acceptance-write-replay","line":30}`
- Trace：无
- Evidence path：无
- 清理：acceptance disposable only
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：verified
- 来源 runs：20260822-233002, 20260824-acceptance-write-replay

### WORK-03 — verified

- 路由：/content
- 角色：super_admin
- Workspace：acceptance-browser-20260824
- 动作：创建 Review Batch 并复读 Creation
- 预期：review-list 真实建立
- 实际：creation=200; review_batch=201; batch_id=8bee8db3-08fc-43cc-9134-6afc0710e4e0
- HTTP：GET creation=200; POST review-batch=201
- Canonical source：`{"run":"20260824-acceptance-write-replay","line":19}`
- Trace：无
- Evidence path：无
- 清理：acceptance disposable only
- Owner：未记录
- Blocker：无
- 完成时间：源记录未提供
- 新鲜度证据：date_not_explicit_in_source
- Fresh run：否
- 历史状态：tested → verified
- 来源 runs：20260822-233002, 20260824-acceptance-write-replay

### WORK-04 — verified

- 路由：/content
- 角色：super_admin
- Workspace：Golden Seed
- 动作：创建 11 条、点击下一页、搜索、刷新、逐条 DELETE/404
- 预期：page=1/page=2/total/搜索空态一致
- 实际：created=11; GET list=200
- HTTP：created=11; GET list=200
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/WORK-04
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE 11 creations -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.319Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### WORK-05 — verified

- 路由：/content
- 角色：super_admin
- Workspace：Golden Seed
- 动作：手工 Creation 创建并复读，不触发外部发布
- 预期：不自动展开外部预测/发布
- 实际：source_app=manual，未调用外部发布
- HTTP：POST 201
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/WORK-05
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：逐条删除
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.32Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

### WORK-06 — verified

- 路由：/content
- 角色：super_admin
- Workspace：Golden Seed
- 动作：DELETE Creation 后复读 API/DB/UI
- 预期：子资源清零且 GET 404
- 实际：本轮逐条 DELETE 后复读
- HTTP：本轮逐条 DELETE 后复读
- Canonical source：`{"run":"20260824-canonical-real-1787573592620","browser":"chromium"}`
- Trace：playwright/20260824-canonical-real-1787573592620/chromium/WORK-06
- Evidence path：C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\artifacts\browser-replay\20260824-canonical\temp-chromium-20260824-canonical-real-1787573592620.jsonl
- 清理：DELETE -> 404
- Owner：Content acceptance owner
- Blocker：无
- 完成时间：2026-08-24T12:13:38.32Z
- 新鲜度证据：fresh_2026-08-24
- Fresh run：是
- 历史状态：blocked → verified
- 来源 runs：20260824-canonical-real-1787572863654, 20260824-canonical-real-1787573592620

