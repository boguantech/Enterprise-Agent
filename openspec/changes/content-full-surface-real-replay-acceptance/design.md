# 设计：Content 全量可达面真实回放验收

## 1. 当前业务链路

当前支持的 Content 主链应被理解为：

```text
企业 / 商品规范
  ├─ Knowledge / Asset / BrandKit / Memory
  └─ Strategy Unit / Coverage
          │
          ▼
Topic / Article / Script / Image Studio
          │ 真实 Creation、流式响应、失败态、历史回读
          ▼
内容工坊：编辑 → 发布前确认 → 审核队列 → 已审核待发送
          │
          ▼
发布中心：内部发布账本 / 草稿配置 / 证据 / 历史
          │                    │
          │                    └─ 用户在平台侧人工发送后，Content 记录 user_confirmed_sent
          ▼                                     │
手工累计表现（13 平台目录） ◄──────────────────┘
          │ cost > 0 且 revenue/conversions 有效时
          ▼
Reports / Strategy Simulation / ROI Learning
```

平台账号链路是独立的前置条件，不等于公开发布链路：

```text
设置页：平台 + 账号名称
        ▼
真实 readiness → login TaskRun → 用户完成扫码 → verify TaskRun
        ▼
发布中心只读消费已验证账号
        ▼
创建草稿（当前安全策略下不再新增真实平台写入）
        ▼
同 Profile 人工交接 / 用户确认
```

必须把以下状态分开记录：`已审核待发送`、`草稿成功`、`本地草稿已保存`、`用户已发送（未由平台核验）`、历史 `completed`。其中用户确认不是平台核验，不生成 remote ID，不生成公开 URL，不把指标抓取重新启用。

## 2. 验收层次

### L0：静态与契约盘点

- 读取当前路由、组件、`frontend/src/lib/api/*`、OpenAPI 和后端路由，生成矩阵中的实际入口、处理器和 API 映射。
- 扫描 `mockOffers`、`mockKnowledge`、`mockAssets`、`mockGenerated*`、`offer_1`、硬编码业务样例、失败后成功 fallback、原生 `fetch` 绕过共享请求层和已停用动作。
- 静态结果只能证明“代码存在/没有红线”，不得单独判定业务通过。

### L1：运行栈与认证

- 只使用当前 worktree 的 `docker/content/docker-compose.yml` 及其 `.env` 端口映射。
- 本机 Next 必须显式将 `CONTENT_API_INTERNAL_URL` 指向同一栈的 Nginx/API；所有检查通过同源 `/api/*` rewrite。
- 登录和设置页验收必须使用真实 cookie；禁止以 localStorage token mock 作为成功依据。
- 记录运行栈版本、端口、commit/worktree、登录用户、Workspace、数据库基线计数和当前 capabilities。

### L2：逐项浏览器回放

每一个矩阵条目必须按“进入前状态 → 可见控件 → 点击/输入 → 真实请求 → 后端状态/数据变化 → 页面反馈 → 刷新后持久化 → 清理”记录。没有真实请求、没有持久化或失败后页面仍显示成功，均不得通过。

### L3：反向与边界回放

- 空列表、404、401/403、422、500/503、超时、流无结果、TaskRun failed/running、未配置 provider、未验证平台账号和 capabilities 不 ready 必须落到真实业务空态或阻断态。
- 任何已停用的 public poll、candidate、reconciliation、sync metrics API 必须验证不会新建 TaskRun，不把历史数据改写。
- 任何直发/最终发送文案、按钮、接口或 CLI 原文都要记录为红线。

### L4：证据收口

每个用例需保留最小证据集：

1. 页面截图或可回放 DOM 片段，包含操作前后业务文案。
2. 脱敏的请求方法、路径、状态码和关键字段；不保存 cookie、token、remote ID、local key、私有 URL 或 CLI 原文。
3. 对写入用例，记录对象 ID、前后计数、持久化复读和清理结果。
4. 对失败/阻塞用例，记录真实错误、阻断原因、解除条件和是否产生副作用。
5. 复跑命令、运行环境、角色和时间。

## 3. 角色与权限

| 角色 | 允许范围 | 必测重点 |
|---|---|---|
| 未登录访客 | `/login` | 登录表单、错误反馈、受保护路由被拦截 |
| 内容管理员 | Content 主链、反馈、设置中可见配置 | 真实 cookie、Workspace 隔离、内容生成/送审/发布中心 |
| 普通内容操作员 | 以实际权限为准 | 侧栏与写操作不可越权；不得因为前端隐藏而假定后端安全 |
| 超级管理员 | `/admin/users`、工作空间切换 | 账号/Workspace 生命周期、权限/启停/重置密码 |
| 平台账号所有者 | 仅在真实账号且用户明确操作时 | 登录、验证、同 Profile 交接；本轮只读，外部动作标阻塞 |

## 4. 数据与副作用策略

- 所有可安全写入的 Content 对象均使用 `acceptance-<run-id>-...` 命名：Offer、Knowledge、Asset、BrandKit 子资源、Memory、Strategy Unit、Creation、Review job、内部 channel、手工 metrics、KOL profile/relation、管理后台临时账号。
- 写入用例必须保存前置计数，操作后复读真实 API/数据库状态，最后删除或停用所有临时对象；清理失败是该用例失败，不得留到下一轮。
- Provider 密钥、真实用户密码、平台 cookie、Profile 路径和平台远端标识不进入截图、日志、仓库或验收文本。
- 平台账号的 login/verify、草稿创建、人工发送、公开内容确认和历史任务只读。若必须执行用户动作，停止自动化并请求用户亲自完成；系统不代点、不绕过安全验证。
- 任何 API 返回 410 的历史自动化动作不得被“重试”变成新 TaskRun。
- 若现有环境没有一个已预置、可审计且不需要再次创建平台草稿的 disposable `local_draft_saved`/`draft_saved` job，则不得为了验证“确认已发送”而合成状态或改写真实历史；该条只能记录为阻塞，并等待产品/测试夹具提供合法前置事实。

## 5. 结果判定

- `通过`：真实点击/输入和真实后端响应闭合，页面语义准确，刷新后数据一致，无不允许的副作用。
- `失败`：实现存在但结果错误、断链、错误提示不真实、泄漏技术/私密信息、mock/fallback、状态错写或清理不完整。
- `阻塞`：缺真实账号/权限/provider/外部服务/用户人工动作，或安全策略禁止执行；必须附解除条件，不得用替身补齐。
- `范围外`不是 playbook 的独立结果枚举。对明确排除项，结果列填“通过”，备注写“范围外/边界检查”；只有页面误导、错误开放动作或边界失守时才填“失败”。

## 6. 与现有变更的关系

- 依赖并服从 `simplify-platform-draft-manual-feedback-loop` 的 `user_confirmed_sent` 与手工累计指标；不执行其 superseded 的自动公开核验与 metrics pull。
- 复用 `fix-content-dam-approval-compatibility` 的 channel-free `已审核待发送` 兼容态；不创建 `internal_self_review`。
- 复用 `fix-platform-account-opencli-profile-draft-runtime` 和 `fix-platform-account-usable-login-runtime` 的 readiness、同源 handoff、账号级 Profile 和安全日志验收边界。
- `add-platform-draft-confirmation-metrics-loop` 的旧自动确认/回传设计只作为冲突历史，不作为当前验收目标；其未完成任务不能被本变更自动宣称完成。
- 在执行前必须重新运行 `openspec list --json` 和 `git status`；任何活跃变更未完成、状态模型仍漂移或关键文件有未解释的重叠改动，都属于验收前置阻塞。

## 7. 未覆盖面扩展维度

页面级 CRUD 通过不能再外推到以下条件分支。扩展矩阵必须沿用“路由 → 页面 → 组件 → 控件 → API → 持久化 → 刷新 → 失败态 → 清理”证据链，并把代码存在、测试覆盖、当前真实通过、当前真实失败、外部阻塞和待执行分开记录。

- 分页与筛选：至少建立 21 条以上混合 fixture，验证服务端先过滤后分页、页码/total/空态一致、筛选重置页码以及删除末页最后一项后的回退。
- 并发与重复提交：对表单保存、慢链生成、刷新动作执行普通双击和 in-flight 重入；验证提交锁、幂等/冲突状态码、最多一个持久对象、错误可见和精确清理。
- 权限组合：分别使用未登录访客、普通内容操作员、内容管理员和超级管理员的真实 cookie；同时验证 UI 可见性、API 401/403 与 Workspace 隔离，不能只用管理员会话推断权限正确。
- 历史异常数据：只使用可清理的 `acceptance-` 历史形态 fixture 或只读历史事实，覆盖 JSON object/array/null/scalar、缺字段、孤儿关联、过期状态和旧枚举；不得直接修改真实历史或数据库造通过。
- 移动与跨浏览器：390×800 需要覆盖 Content 主业务表单、Modal、Drawer、Pager、SSE 和文件上传；Chromium、Firefox、WebKit 至少执行最小登录/读写/失败态烟测。浏览器未安装或没有真实 cookie harness 是待执行前置，不自动写成产品阻塞。

扩展后的统计采用两层口径：已裁决 ID 只允许“通过/失败/阻塞”，尚未执行的新增 ID 单列为“待执行”且不进入三态分母；不得为了保持旧通过率把待执行项写成阻塞。

## 8. ISSUE-40~43 与 HIST/MOBILE 最小收口设计

- KOL Pager 在公开 DELETE 成功后，若当前页删除的是该页最后一行且服务端 total 将落到更小页数，前端立即回退到合法页，再由 SWR 复读；通用 Pager 同时钳制展示页，禁止出现 `2 / 1`。
- Knowledge 列表把标题/正文搜索与知识类型过滤传给 `GET /api/v1/knowledge`，服务端在 count 和 offset/limit 前应用相同条件；页面使用服务端 total 与 8 条 Pager，不再对单页结果做本地假筛选。
- Publish 页面读取 `GET /api/v1/publish/jobs` 的真实 page/total，提供 101+ Pager；搜索进入服务端 `q`，切换 Tab/筛选时回到第一页。页面只对当前服务端页做展示映射，不把第一页 100 条冒充全集。
- Assistant 每个 SSE 请求创建独立 `AbortController` 与递增 stream generation。停止、切换或卸载时 abort；事件、catch 和 finally 只有在 generation 仍为当前值时才能更新 UI，防止旧流覆盖新消息。停止按钮必须为三浏览器可见、可点。
- HIST-01 通过仅在 `CONTENT_ACCEPTANCE_FIXTURES=1` 时可用的公开 acceptance factory/CLI 建立三类可清理事实：旧枚举发布账本、缺失 Creation 的孤儿发布关联、JSONB array/scalar 历史 Creation。普通 API 只读投影必须不 500、不启用危险写动作；清理走公开 DELETE 或 factory cleanup，并逐 ID 复读 404。
- MOBILE-02 复用同一 fresh `acceptance-` fixture，在 390×800 对 Offer、Knowledge、Studio、Publish、Report 分别形成可点击控件、一次合法动作、一次失败/阻断、刷新和精确清理；真实平台登录、验证、草稿或发送仍不得触发。
