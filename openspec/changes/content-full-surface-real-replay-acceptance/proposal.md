# Content 全量可达面真实回放验收

## 状态

扩展重审计已完成本轮裁决。原矩阵 72 个稳定 ID 已完成一轮裁决；2026-07-20 未覆盖面审计新增 `KOL-03`、`KOL-04`、`PAGING-01`、`CONCUR-01`、`RBAC-01`、`HIST-01`、`MOBILE-02`、`BROWSER-01`，矩阵扩展为 80 个稳定 ID。`KOL-03/04` 的旧失败已由 owning change 的 fresh PostgreSQL/API/浏览器证据 supersede 为通过；其余 6 个 ID 已完成本轮回放并裁决为 `RBAC-01` 通过、`PAGING-01/CONCUR-01/BROWSER-01` 失败、`HIST-01/MOBILE-02` 阻塞。

2026-07-20 显式续补 supersession：用户要求在当前 worktree 和本 owning change 内继续收口 `ISSUE-40~43`、`HIST-01` 与 `MOBILE-02`，且禁止自动新建 change。因此本变更允许对这些已由真实回放固定的缺口做测试先行、最小业务修复，并更新 OpenAPI、factory、浏览器证据和清理记录；不借此修复其他历史项，也不改变外部副作用边界。

2026-07-30 未覆盖链路再次重开：矩阵新增 18 条 fresh 审计结果和 `ISSUE-48~58`。已确认只增补现有 changes：DAM 内部问题归 `implement-content-side-dam-integration`，Creation/Oransim 生命周期归 `fix-content-workshop-studio-replay-gaps`，frontend 静态产物与 metadata 由本 change 追踪。DAM 域未完成，所以真实 callback、双 Workspace、D/C 流量和 G3～G5 继续阻塞，不以 stub/compat 替代。

## 为什么需要这份变更

当前 Content 已有多份按阶段编写的验收记录和 Playwright 用例，但证据分散在历史日期、不同端口和不同 worktree 中。页面存在、静态测试通过、API 可达，并不等于每个用户可点击动作都形成了真实闭环。当前仍需要一个统一的、可逐条回放的验收任务，回答以下问题：

1. 每个可达路由和每个可用交互是否都调用了当前真实 API，并把真实结果呈现给用户。
2. 业务链路是否从企业/商品规范、知识、素材、策略一路闭合到生成、送审、发布中心、人工确认、手工累计表现、报告和学习状态。
3. 失败、空态、慢链、未配置、权限不足和外部平台不可用时，是否准确阻断，是否存在“失败后模拟成功”、内联 mock、演示 ID 或模糊的“已完成”文案。
4. 当前已 supersede 的公域轮询、候选归因、reconciliation、自动指标抓取和直发路径是否已从可用产品动作中退出，同时历史事实仍只读可见。

现有验收手册只允许使用表头“检查项 / 角色 / 结果 / 备注”；本变更在不替换该手册的前提下，增加一份更细的执行矩阵和证据规则，作为后续逐项验收的唯一执行入口。

## 范围

按用户确认，本变更覆盖“全量可达面”：

- 未登录登录页、真实 cookie 登录、退出登录和受保护路由重定向。
- Dashboard 外壳、侧栏折叠/展开、工作空间语义、反馈入口、面包屑和权限可见性。
- Content 主链：`/content`、`offers`、Offer 详情、`brands`、`knowledge`、`assistant`、`kols`、`topic`、`article`、`script`、`image`、`reports`、`strategy-simulations`、`publish`。
- 可直接访问但已退场或排除的 `/content/proposals`、`/content/videos`，只验证边界和引导，不将它们误计为业务能力。
- 设置页全部用户可见 Tab，包括 LLM、场景覆盖、Oransim、发布配置、系统日志、版本、协作占位和语言/区域。
- 管理后台 `/admin/users`、全局反馈，以及这些入口对应的真实 API 行为。
- DAM 仅做“骨架/边界/无误导”检查；不实装 DAM 后端，不把 DAM 页面计入 Content 已完成链路。

## 不在本变更中

- 除 `ISSUE-40~43`、`HIST-01` 与 `MOBILE-02` 的最小收口外，不实现或修复其他业务代码；不迁移 API 前缀，不改 ORM，不新增数据库表。
- 不把 `apps/web`、旧 worktree、历史截图、localStorage mock token 或 fake runner 当作验收基线。
- 不创建新的真实小红书/公众号草稿，不代用户在平台侧发送，不点击 `publish`、`freepublish`、群发或任何最终发送动作。
- 不启动已退出产品能力的 public poll、candidate attribution、reconciliation、自动 metrics pull；历史记录只读复核。
- 不实现 DAM 后端、视频/数字人视频/TTS 产品链、不把 OpenCLI/Wechatsync/MMP 参考代码写成主仓已交付能力。

## 已锁定的安全决策

用户确认后，后续真实回放遵循：Content 内部写操作只允许使用带 `acceptance-` 前缀的 disposable 数据，并在同一用例完成清理；真实平台账号、草稿、TaskRun 和历史 job 只读，不再创建新平台草稿或代用户发送。任何需要新增外部账号或平台侧人工操作的项，结果只能是“阻塞”，不能用 mock/fake/占位 ID 替代。

2026-07-30 补充决策：`manual/content_studio` 只在现有策略仿真页显式异步运行 Oransim，`script_writer` 保留自动异步；StrategySimulationReview 随 Creation 原子删除。frontend 静态 chunk 一致性与新增控件键盘路径阻断联合 Gate，card/metadata 同批交付但不单独阻断。Content 结构化安全日志本轮补齐，真实告警规则和通知保持 `[B-OBS]`。

## 依赖与口径优先级

1. `docs/Content/00-AGENT-HANDOVER.md` 的最新 supersession 和当前 worktree 代码事实。
2. `docs/Content/api-contracts/openapi-schema.json` 与 `apps/api/content/app/` 当前运行实现。
3. `docs/Content/09-平台能力矩阵-生成分发回传.md`、`16`、`17`、`18`、`19` 和 `docs/playbook/browser-click-acceptance.md`。
4. `simplify-platform-draft-manual-feedback-loop` 的人工发送/手工累计表现口径；其后的旧自动回传 change 只能作为历史冲突说明。
5. 其他历史验收记录只作为证据线索，不能覆盖以上当前口径。

创建本变更时 `openspec list --json` 显示 `simplify-platform-draft-manual-feedback-loop`、`add-platform-draft-confirmation-metrics-loop` 和 `fix-content-dam-approval-compatibility` 仍有未完成任务。它们与当前 worktree 的未提交业务变更必须先完成一致性复核；本变更不会替它们勾选任务、不会把其历史验收记录合并成当前通过，也不会在活跃变更仍改变状态模型时启动全量浏览器回放。

## 完成定义

本变更只有在矩阵中的每个适用条目都具备独立的真实回放记录、请求/响应证据和可复现步骤后才可进入归档前验证。测试通过数量、页面 HTTP 200 或静态扫描通过均不能替代逐条结果。所有未执行、数据缺失、真实账号缺失、外部服务不可用、权限不足或需求冲突都必须显式标记为“阻塞/失败”，明确排除项在备注中标注“范围外/边界检查”，并写明解除条件。
