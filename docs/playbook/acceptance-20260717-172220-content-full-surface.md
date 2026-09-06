# Content 全量真实回放验收记录

## 本轮基线

- run-id：`acceptance-20260717-172220`
- worktree：`C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters`
- branch：`feat/submit-adapters`
- commit：`eb3cb2c8f5f38aa474d992c5b8d459203a11ba89`
- 运行栈：当前 worktree `docker/content/docker-compose.yml`
- API：`127.0.0.1:18001`；Nginx/同源前端：`127.0.0.1:18081`；PostgreSQL：`127.0.0.1:55443`；Oransim：`127.0.0.1:18003`
- 浏览器：Codex in-app Browser；视口沿用默认；时区：China Standard Time
- 认证：真实 cookie 登录 `acceptance-admin@example.com`；不读取 cookie/localStorage/token
- 容器：API、PostgreSQL、Nginx、content-worker、noVNC 静态 sidecar、Oransim 均在运行；`CONTENT_EXECUTOR_FAKE=false`
- 安全探针：宿主 `127.0.0.1:16080` 未监听；未认证 capabilities 请求返回 `401`
- 数据库前置计数：offers=3、knowledge_items=4、assets=2、brandkits=2、creations=3、publishing_jobs=3、task_runs=1028、platform_accounts=4、strategy_units=3、kol_profiles=0
- 契约：API 容器 `/openapi.json` 为 215 paths / 273 schemas；与 `docs/Content/api-contracts/openapi-schema.json` 的 paths 均为 215，集合差异为 0。Nginx `/openapi.json` 返回前端 404，记录为运行入口差异。

## 逐项结果

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| AUTH-01 真实 cookie 登录并进入设置页 | 管理员 | 通过 | in-app Browser 真实点击 Sign In 后进入 `/settings`；页面显示 `acceptance-admin` / 全局管理员。 |
| SHELL-01 侧栏与 Workspace 入口 | 内容管理员 | 通过 | 当前企业按钮为 disabled，显示真实 `My Workspace`，无伪造切换。 |
| SET-01 设置页全部 Tab 可达 | 管理员 | 通过 | API 凭证、单场景覆盖、Oransim、协作共享、发布配置、系统日志、版本、语言区域均可点击打开。 |
| SET-02 协作共享私密字段投影 | 管理员 | 失败 | 页面直接显示固定 token-like 分享 URL（敏感值已从本记录脱敏）；违反普通 UI 不暴露私密/演示字段。 |
| SET-03 系统日志私密字段投影 | 管理员 | 失败 | 系统日志页面显示 cookie 名称与原始用户/Workspace 标识（敏感标识已从本记录脱敏）；即使未显示 cookie 值，也不应出现在普通用户 UI。 |
| SET-04 Oransim Env 只读展示 | 管理员 | 通过 | 页面可读 Runtime Healthy、容器在线和 Env 投影；未执行保存。 |
| SET-05 发布配置账号 readiness | 管理员 | 阻塞 | 页面显示 4 个平台账号、OpenCLI/云端浏览器已配置；按安全规则不点击 login/verify/handoff，不创建新平台 TaskRun。 |
| ROUTE-01 Content 可达页面 | 内容管理员 | 通过 | offers、brands、knowledge、assistant、kols、reports、strategy-simulations、publish、content、topic、article、script、image 均可达；assistant 为嵌套 main，不计结构性双 main 为失败。 |
| BOUND-01 Proposal 退场页 | 内容管理员 | 通过 | 只显示退场说明与合法导航，无 CRUD。备注：范围外/边界检查。 |
| BOUND-02 Video 排除页 | 内容管理员 | 通过 | 只显示排除说明与脚本/图片导航，无视频生成表单。备注：范围外/边界检查。 |
| OFFER-01 商品库真实数据 | 内容管理员 | 通过 | 真实 Offer 列表和详情链接可读，未见 inline mock、`offer_1` 或模拟成功文案。 |
| OFFER-02 商品知识推断前置状态 | 内容管理员 | 失败 | 真实推断后没有可勾选建议，仅显示类别名且包含内部枚举 `pain_point`；“创建并写入知识库”仍可点击，点击后才提示至少保留一条建议。未创建 Offer。 |
| OFFER-03 内容工坊残留临时数据 | 内容管理员 | 失败 | `/content` 直接显示历史 `Disposable zero-cost metrics acceptance 2026-07-17`；不属于本 run，未删除，等待责任归属与清理决策。 |
| PUBLISH-01 设置与发布中心账号投影一致性 | 内容管理员 | 失败 | 设置页显示 4 个账号且 1 个小红书账号最近验证；发布中心显示“平台账号 0 个”，并提示无可用账号，跨页状态不一致。 |
| CONTRACT-01 Nginx OpenAPI 入口 | 审计 | 失败 | API 直连 `/openapi.json` 正常；同源 Nginx `/openapi.json` 被 Next 前端返回 404，需明确是否为预期。 |

## 证据与后续

- 页面 DOM 证据已在本次 in-app Browser 回放输出中采集；后续每个写入项必须补充对象 ID、刷新复读、清理结果和脱敏请求摘要。
- 本轮只允许 `acceptance-` disposable Content 数据写入；真实平台账号、草稿、发送、login/verify/handoff、旧自动化 TaskRun 均保持只读。
- 本记录只新增验收文档，不修改业务实现；本轮执行任务状态以 OpenSpec `tasks.md` 的已完成项为准。

## 本轮真实重建与回放（run-id：acceptance-20260717-225243-content-full-surface）

### 运行基线

- worktree：`C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters`；branch：`feat/submit-adapters`；commit：`eb3cb2c8f5f38aa474d992c5b8d459203a11ba89`
- Compose project：`content_feat_submit_adapters`；API `127.0.0.1:18001`；同源 Nginx/前端 `127.0.0.1:18081`；PostgreSQL `127.0.0.1:55443`；Oransim `127.0.0.1:18003`
- 浏览器：Codex in-app Browser；时区：China Standard Time；真实 cookie 登录 `acceptance-admin@example.com`；未读取 cookie、localStorage、token 或会话存储
- API、worker、noVNC 静态 sidecar、前端、Nginx、PostgreSQL、Oransim 均为当前 Compose project 运行态；API/worker 使用当前 worktree 重建，前端用当前源码重新 build
- 全量 Compose build 未能完成：Compose 的 Oransim 相对 build context 指向不存在的 `reset-worktrees\\oransim`；本轮复用该 project 已运行且健康的 Oransim 镜像，未引入其他 worktree 代码。该环境差异需在交付前明确。
- API `/health` 与同源 `/health`：`200`；运行时 OpenAPI `215 paths / 273 schemas`，契约同为 `215 / 273`，path 集合差异 `0`；同源 `/openapi.json` 为前端 `404`
- 数据库前置计数：offers=3、knowledge_items=22、assets=2、brandkits=2、creations=4、publishing_jobs=3、task_runs=1094、platform_accounts=4、strategy_units=3、kol_profiles=0
- 本 run disposable 命名空间已预留为 `acceptance-20260717-225243-*`；当前未创建本 run 写入对象。已有其他 run 的 disposable 内容不在本轮清理范围，保留并单独审计。

### 逐项结果（本轮新增证据）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| AUTH-01 `/login` 初始状态与 setup-status | 未登录访客 | 通过 | 真实打开同源 `/login`；显示登录表单和真实 `GET /api/v1/auth/setup-status=200`，响应 `needs_setup=false`，未显示 mock 用户。 |
| AUTH-02 正确账号登录 | 管理员 | 通过 | 真实点击 Sign In；`POST /api/v1/auth/signin=200`，进入 `/settings`；随后 `/auth/me=200`，页面显示管理员身份。未依赖 localStorage mock token。 |
| AUTH-03 错误密码 | 未登录访客 | 通过 | 真实提交错误密码；`POST /api/v1/auth/signin=401`，页面显示“Incorrect email or password”，停留 `/login`，未模拟成功。 |
| SHELL-01 侧栏/Workspace/设置入口 | 内容管理员 | 通过 | 真实登录后侧栏可见，当前企业按钮 disabled，显示真实 `My Workspace`；头像显示管理员身份；设置页可达。 |
| SHELL-03 反馈入口禁用态 | 内容管理员 | 通过 | 真实点击“意见反馈”；`GET /api/v1/feedback/status=200`，页面明确“当前反馈入口暂未启用”，反馈类型/内容/发送控件 disabled，未提示发送成功。 |
| SET-01 设置 Tab 可达 | 管理员 | 通过 | API 凭证、单场景覆盖、Oransim、协作共享、发布配置、系统日志、内核升级、语言区域均逐个真实点击打开；各 Tab 读取请求可见。 |
| SET-02 协作共享私密字段投影 | 管理员 | 失败 | 页面显示固定 token-like 分享 URL；值已脱敏，复现入口为 `/settings → 协作共享`。 |
| SET-03 系统日志私密字段投影 | 管理员 | 失败 | `/settings → 系统控制台日志` 的真实 `GET /api/v1/settings/logs?n=100 → 200` 页面条目包含 cookie 名称和原始用户/Workspace 标识；值已脱敏。 |
| SET-04 场景覆盖真实读取 | 管理员 | 通过 | 点击“单场景覆盖”触发 `GET /api/v1/settings/llm/scenes=200`；场景下拉项来自真实 Provider 列表，无隐式假模型。 |
| SET-05 Oransim 只读环境展示 | 管理员 | 通过 | 点击 Oransim；`GET /api/v1/settings/oransim=200`、`GET /api/v1/settings/oransim/env=200`；页面显示“容器在线”和运行环境投影；本轮未保存配置。 |
| SET-06 飞书空态/探针错误呈现 | 管理员 | 失败 | 发布配置真实读取：`GET /publish/feishu-config=404`、加载审批选项触发 approvals/users/departments `400`；页面仍保留可填写的静态审批表单，没有明确错误/未配置空态，易误导为可用。未写入配置。 |
| SET-08 平台账号私密投影与 readiness | 管理员 | 通过 | 页面真实读取 `/platform-accounts=200`、capabilities=200、browser-gateway/probe=200；显示 4 个账号名称/平台/启停和草稿能力，不显示 Cookie/Token/Profile/remote ID；未 ready 账号显示“未验证/需要重新验证”。 |
| SET-09 平台登录/验证安全边界 | 平台账号所有者 | 阻塞 | 页面具备“准备登录入口/验证登录状态”控件，但本轮安全策略禁止启动新平台 TaskRun、扫码或外部验证；解除条件：用户明确授权并在平台侧亲自完成安全验证。 |
| SET-10 日志/版本/升级 | 管理员 | 失败 | 日志真实 `GET /settings/logs?n=100 → 200`；版本真实 `GET /settings/version → 200`。点击“在线核查最新发布”未产生新的真实 API 请求或可见反馈；页面仍显示宿主物理升级 CLI，需明确为人工运维入口，不能视为产品升级已完成。 |

### 本轮证据约束

- 本节只记录脱敏请求方法、路径、状态码和业务文案；不保存 cookie、token、用户/Workspace UUID、Provider 密钥、remote ID、Profile 路径或原始 CLI 输出。
- AUTH/SHELL/SET 的 Playwright DOM 快照已由本轮 in-app Browser 生成；涉及私密字段的原始快照不复制进仓库，审计仅保留脱敏结论。
- 本节未创建平台草稿、平台 TaskRun 或管理员账号；Content disposable Offer/BrandKit/Strategy/Knowledge/Asset/Memory/KOL 对象已创建并在后续清理清单中跟踪。

### 主链数据回放（本轮新增）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| ROUTE-01 Content 主链路由可达 | 内容管理员 | 通过 | `/content`、`offers`、`brands`、`knowledge`、`assistant`、`kols` 已逐页真实打开并显示对应标题/面包屑；每页均通过同源 API 读取。 |
| WORK-01 内容工坊真实列表/筛选入口 | 内容管理员 | 失败 | `/content` 真实显示 4 条 Creation、待确认/审核队列和筛选控件，但列表保留其他 run 的 disposable 验收内容，且卡片可见内部 `topic_plan` 标识；不是 mock，但基线不干净且 UI 泄漏内部对象标识。 |
| OFFER-01 商品库列表、完整度、详情 | 内容管理员 | 通过 | `/content/offers` 读取 offers/completeness/logos 均为 `200`；真实列表 3 条，详情链接与脚本/图文入口可达，无 `offer_1` 或失败后模拟成功。 |
| OFFER-02 商品推断/创建知识 | 内容管理员 | 失败 | 用 `acceptance-20260717-225243-offer` 真实触发 `POST /ai/infer-offer-knowledge-stream=200`、`POST /offers=201`、`POST /knowledge/batch-upsert=200`；但生成 UI 显示内部类别 `pain_point` 和英文模型思考草稿，违反业务化投影。已创建对象后续清理。 |
| OFFER-03 临时商品删除入口 | 内容管理员 | 失败 | 商品卡“更多操作”真实点击无菜单、无请求、无删除控件；详情页也无删除入口。为防止残留，只能在浏览器同源上下文用已认证 `DELETE /api/v1/offers/{disposable_id}` 做安全清理，UI 删除能力仍失败。 |
| OFFER-04 Offer context/coverage/consumption | 内容管理员 | 通过 | 临时 Offer 详情读取自身、`/context`、`/consumption_summary`、`/coverage-review` 均为 `200`，展示真实知识/素材/策略计数；刷新后保持一致。 |
| OFFER-05 知识 Tab 新增/删除/类型文案 | 内容管理员 | 通过 | 临时 Offer 知识 Tab 显示 `general` 为“背景资料”；手工新增临时 Knowledge `201`，刷新复读后删除 `204`，页面无残留。 |
| OFFER-06 素材 Tab 文案素材/搜索/删除 | 内容管理员 | 通过 | 文案素材真实 `POST /assets/copy=201`，搜索请求 `200`，页面显示“文案素材已保存”；删除确认后 `DELETE /assets/{id}=204`，搜索结果为空。 |
| OFFER-07 Strategy Unit/绑定移除 | 内容管理员 | 通过 | 临时 Strategy Unit `POST=201`；真实加载 coverage/link/recommendation，绑定 Knowledge `201`、移除 `204`；策略页显示“生成就绪”随绑定状态变化。 |
| OFFER-08 商品 BrandKit 真实投影 | 内容管理员 | 通过 | Offer 创建自动创建 scoped BrandKit `201`；详情 Brand Tab 读取 colors/fonts/asset-links，页面只显示真实状态与“前往品牌套件”，未显示硬编码 Logo。 |
| OFFER-09 Memory 新增/暂停/恢复/移除 | 内容管理员 | 通过 | 临时记忆 `POST=201`；暂停/恢复两次 `PATCH=200`；移除 `DELETE=204`，刷新后当前商品计数回到 0。 |
| BRAND-01 企业/商品 BrandKit 单例与 scope | 内容管理员 | 通过 | `/content/brands` 显示公司级 1、商品级 2；临时商品 BrandKit 可配置，不提供独立假新增套件入口。 |
| BRAND-02 BrandKit 摘要/语气保存与复读 | 内容管理员 | 通过 | 临时 BrandKit 说明、品牌语气真实保存，`PATCH /brandkits/{id}=200`，刷新后摘要与预览一致。 |
| BRAND-03 色值/字体 CRUD | 内容管理员 | 失败 | 色值新增 `201`、修改 `PATCH=200`、删除 `204`；字体选择会创建两条字体记录 `201` 并可置空 `PATCH=200`，但 UI 没有删除字体按钮，需核对数据库残留后再清理。 |
| BRAND-04 Logo/资产边界 | 内容管理员 | 阻塞 | 页面真实显示上传 Logo 控件，但本轮没有批准的 disposable 图片文件 fixture；未上传、未触发外部/持久化副作用。解除条件：提供临时图片 fixture 后回放并清理。 |
| BRAND-05 文件提取品牌语气 | 内容管理员 | 阻塞 |“从资料提取语气”可点击，但本轮没有批准的 disposable 文件 fixture；未将仓库文档上传到业务数据。 |
| KNOW-01 Knowledge scope/筛选/空态 | 内容管理员 | 通过 | 页面自动选择本轮临时 Offer；商品级/企业级、商品下拉、本地搜索和类型筛选真实可用；搜索“验收”+“背景资料”显示 `0/14` 与“暂无匹配知识”，无后端结果伪造。 |
| KNOW-04 Knowledge QA SSE | 内容管理员 | 通过 | 真实提问触发 `/apps/kb-qa/ask/stream=200`，页面增量后显示业务回答、3 条引用和可用资料数；未生成假回答。 |
| ASSIST-01/02 Assistant 线程与流式对话 | 内容管理员 | 通过 | 角色/线程/消息/候选记忆读取均 `200`；新线程 `201`，消息流 `POST /assistant/threads/{id}/messages/stream=200`，页面显示真实回答。 |
| ASSIST-03 Assistant 线程归档/删除 | 内容管理员 | 通过 | 会话整理页真实提供归档/删除；当前 run 临时线程删除 `204`，列表刷新回到原有线程。 |
| ASSIST-04 Assistant memory 候选管理 | 内容管理员 | 通过 | 记忆整理页读取候选状态，真实空态“暂无该状态的记忆”；未合成候选或伪造接受/拒绝。 |
| KOL-01 达人档案 CRUD | 内容管理员 | 通过 | `POST /ai/kol-profiles=201` 创建临时档案，列表真实复读；删除确认后列表回到 0。 |
| KOL-02 Workspace-KOL relation CRUD | 内容管理员 | 通过 | 临时关系 `POST /ai/workspace-kol-relations=201`，真实编辑状态为“暂停”后删除，列表回到 0；档案与关系分层展示。 |
