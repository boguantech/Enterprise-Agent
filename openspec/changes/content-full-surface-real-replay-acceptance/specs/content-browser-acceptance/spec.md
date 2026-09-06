## ADDED Requirements

### Requirement: 全量可达面必须有一对一真实回放条目

验收任务 SHALL 以 `acceptance-matrix.md` 为逐项清单，覆盖当前真实前端可达路由、可点击控件、可提交表单、可触发流式动作和可读写的业务 API；页面存在、HTTP 200、静态测试通过或历史测试数量不得替代单条回放结果。

#### Scenario: 新增可点击控件

- **WHEN** 当前代码新增或恢复一个用户可见的按钮、链接、Tab、筛选器、表单提交或可展开动作
- **THEN** 验收矩阵必须新增稳定 ID、角色、真实请求、预期状态、副作用和证据要求后，才能将该控件纳入通过统计

#### Scenario: 路由只有空态或退场说明

- **WHEN** 路由可访问但产品能力被排除或已退场
- **THEN** 验收必须验证空态/边界文案和导航行为；结果列填“通过”，备注标注“范围外/边界检查”，不得将页面存在判为能力完成

### Requirement: 真实认证和运行栈是验收前置条件

受保护 Content、设置和管理后台页面 SHALL 使用当前 worktree 的真实容器栈、同源 API rewrite 和真实 cookie 登录；不得用 localStorage mock token、其他 worktree 容器、默认 URL 回退或历史截图判定成功。

#### Scenario: API rewrite 指向错误栈

- **WHEN** 前端请求未指向当前 worktree 的 Nginx/API 或认证 cookie 不属于当前栈
- **THEN** 验收停止并标为阻塞，不继续点击写操作

#### Scenario: 真实登录失败

- **WHEN** 登录 API 返回错误、受保护页面被重定向或用户身份/Workspace 不符合预期
- **THEN** 该批次不得通过任何 Content 业务项，且必须保留真实错误证据

### Requirement: 所有 Content 写入必须安全、可清理、可复读

验收任务 SHALL 仅使用 `acceptance-` disposable 数据进行 Content 内部写入；每个写用例必须完成前置计数、真实 API 复读、刷新复读和清理。平台账号、真实草稿、外部发送和历史平台事实 SHALL 保持只读。

#### Scenario: Disposable 写入闭环

- **WHEN** 用例创建 Offer、Knowledge、Asset、BrandKit、Memory、Strategy Unit、Creation、内部 job/channel、KOL 数据、管理员临时账号或手工 metrics
- **THEN** 用例记录真实响应和持久化结果，随后删除/停用临时数据并确认无残留

#### Scenario: 真实平台写入动作出现

- **WHEN** 用例会创建新的真实平台草稿、启动平台写 TaskRun、点击平台最终发送或启动已退出的自动回传动作
- **THEN** 自动化必须停止，结果标为阻塞或禁止动作，不得用 fake/placeholder/mock 补齐成功

### Requirement: 企业/商品规范到生成链必须真实闭合

Offer、Knowledge、Asset、BrandKit、Memory、Strategy Unit 和 Coverage 相关页面 SHALL 通过既有 `contentApi`/`frontend/src/lib/api/*` helper 读取和写入真实数据，并在真实失败、空数据、404、缩略图不可用和模型不可用时展示业务化状态。

#### Scenario: Offer 上下文驱动工作室

- **WHEN** 用户从真实 Offer 选择策略并进入 Topic/Article/Script/Image 工作室
- **THEN** 页面展示真实商品/策略摘要，生成请求携带真实上下文，结果写入真实 Creation/ImageJob/TopicPlan 并可在刷新后读回

#### Scenario: 主链 API 失败

- **WHEN** Offer context、Knowledge、Asset、BrandKit 或 Coverage 请求失败
- **THEN** 页面展示真实错误/空态/重试入口，不能展示固定业务数据或把失败转为成功

### Requirement: 生成工作室必须验证慢链和失败链

Topic、Article、Script、Image 四类工作室 SHALL 分别覆盖输入、平台/参数选择、流式生成、历史、评分/删除、图片参考和 Script/Oransim 慢链；Script 页面必须可区分 `pending/running/completed/failed`。

#### Scenario: 流已开始但没有结果

- **WHEN** 流式接口建立连接但没有 Creation/TopicPlan 结果，或 Oransim 预测失败
- **THEN** 页面显示业务化失败状态，保留已有历史，不模拟生成完成或预测成功

#### Scenario: 图片处理中或缩略图不可用

- **WHEN** ImageJob 处于处理中/失败，或真实 thumbnail 返回 404
- **THEN** 页面显示处理中、失败或“预览待同步”等真实状态，不显示假图或底层超时原文

### Requirement: AI Provider 驱动的业务能力必须独立真实回放

验收任务 SHALL 将视觉打标、场景 Provider 实际生效和 Assistant 工具调用作为独立稳定 ID 回放；配置存在、场景保存成功、普通文本 SSE、静态调用点或其他 Provider 链路通过，均不得替代对应业务能力的真实请求、持久化、浏览器复读、失败分支和精确清理证据。

#### Scenario: ASSET-AI-01 图片素材视觉打标

- **WHEN** 用户向 disposable Offer 上传一张真实 `acceptance-` 图片并触发首次识别或重新识别
- **THEN** `asset_tagging/vision_llm` 必须读取原图，Asset 经 processing/tagging 到达真实终态，结构化 `tags_json` 和 confidence 可由数据库、API 与浏览器刷新复读；Provider 失败时不得沿用旧标签、生成幻觉标签或把空标签写成识别成功，最后按精确 Asset ID 删除对象和文件并复读缺失

#### Scenario: AI-SCENE-01 场景 Provider 选择实际生效

- **WHEN** 验收保存一个可恢复的场景 Provider/模型选择并执行该场景对应的安全业务动作
- **THEN** 服务端实际调用必须使用所选 scene/model；不得只以 `/settings/llm/scenes` 写入成功、active fallback 或运行环境变量存在判定通过，且验收结束后恢复原配置并脱敏记录复读结果

#### Scenario: ASSIST-05 Assistant 真实工具调用

- **WHEN** 用户在 disposable Assistant 线程中提出一个必须读取当前 Workspace `acceptance-` Offer、Knowledge 或已确认 Memory 才能回答的问题
- **THEN** SSE 与持久化消息必须包含真实 tool start/end 和可审计工具结果，最终回答只能基于该结果；Provider、工具或断流失败不得生成假答案，线程、消息和临时上下文随后按精确 ID 清理并复读缺失

### Requirement: 内容工坊、审核兼容态和发布中心必须分层

`/content` SHALL 只承担 Creation、发布前确认和审核队列；`/content/publish` SHALL 承担发布中心的内部账本、草稿配置、历史、证据和手工表现。DAM 未落地期间，提交结果 SHALL 明确为“已审核待发送”，不得调用 DAM 或创建隐藏自审通道。

#### Scenario: 提交 review list

- **WHEN** 用户从真实 Creation 打开 review detail 并提交确认
- **THEN** 兼容期创建 channel-free job，显示“已审核待发送”，不新增 `internal_self_review`，并可在发布中心读到同一 job

#### Scenario: 旧 Proposal/Video 入口

- **WHEN** 用户进入退场 Proposal 或排除 Video 路由
- **THEN** 页面只给出准确的退场/排除说明和合法导航，不提供会误导用户的 CRUD 或成功动作

### Requirement: 平台草稿后的当前支持路径必须是用户确认和手工累计表现

发布中心 SHALL 隐藏直发、freepublish、候选绑定、公开轮询、reconciliation 和自动 metrics pull；用户确认只写 `user_confirmed_sent`，保留原草稿事实，不要求 remote ID；指标只通过现有 metrics PATCH 和目录层录入。

#### Scenario: 用户确认发送

- **WHEN** 用户对拥有既有、合法、可审计 `local_draft_saved` 或 `draft_saved` 事实的 disposable job 点击“确认已发送”
- **THEN** 系统记录 actor/time 和 `user_confirmed_sent`，显示“用户已发送（未由平台核验）”，不生成 `completed`、remote ID 或公开 URL

#### Scenario: 没有合法草稿前置事实

- **WHEN** 环境没有可复用的 disposable draft-backed job，只能通过新增真实平台草稿或合成状态来验证确认按钮
- **THEN** 验收将该项标为阻塞，不创建平台草稿，不改写真实历史，不合成 local/platform draft fact

#### Scenario: 手工累计指标

- **WHEN** 用户按 13 平台目录录入必填字段、显式选择“平台未提供”或保存零成本样本
- **THEN** 系统执行目录校验并保存到既有指标结构；零/空成本可展示内容表现但不计算 ROI、不创建 TaskRun、不进入学习

#### Scenario: 已停用旧动作

- **WHEN** 客户端或只读探针访问 public poll、candidate、reconciliation 或 sync-metrics 旧动作
- **THEN** API 返回稳定 disabled/410，不创建新 TaskRun，历史事实继续只读可见

### Requirement: Reports 和 Strategy Simulation 必须保持 ROI 口径

Reports、Strategy Simulation 和学习状态 SHALL 使用真实预测/实际数据和当前 ROI 合同；互动率、点击等展示字段不得代替 revenue/conversions 进入 ROI 学习。

#### Scenario: 预测偏差沉淀方向

- **WHEN** 用户从真实报告行打开策略调整抽屉并保存临时 Strategy Unit
- **THEN** 计算基于预测 ROI 与实际 ROI，保存后真实跳转 Offer 策略 Tab，临时数据可清理

#### Scenario: 无 ROI 样本

- **WHEN** 手工表现 cost 为零/空或缺 revenue/conversions
- **THEN** 页面展示内容表现但 ROI 为不可计算，不把样本送入 ranking/Oransim/strategy learning

### Requirement: 设置、平台账号、反馈和管理后台必须真实可回放

设置页、平台账号配置、全局反馈和管理后台 SHALL 逐项验证读取、写入、启停、删除、探针、权限和错误态；普通 UI 不得暴露密钥、Profile、remote ID、artifact refs、CLI 原文或已废弃配置入口。

#### Scenario: 配置读取失败

- **WHEN** LLM、Oransim、飞书、平台能力、日志、版本或反馈 status API 失败
- **THEN** 页面显示业务化错误或空态，不使用静态配置冒充真实状态

#### Scenario: 平台 readiness 未就绪

- **WHEN** OpenCLI、Chromium、网关、noVNC 静态资源、Profile 或 worker readiness 任一项失败
- **THEN** 两个平台的新增/登录/验证动作均被阻断，并显示稳定原因；不创建平台 TaskRun

#### Scenario: 超级管理员生命周期

- **WHEN** 超级管理员对 `acceptance-` 临时账号执行创建、搜索、角色/Workspace 修改、启停、重置密码和删除
- **THEN** 每个动作走真实 admin API，刷新后状态一致，并按停用语义清理；不影响真实内容/Workspace

### Requirement: mock、fallback、泄漏和状态错写必须作为独立红线验收

验收任务 SHALL 结合静态源码、请求审计、DOM、错误态和刷新复读，证明主链没有内联 mock、演示数据、失败后模拟成功、第二套请求层、直发动作或私密信息泄漏。

#### Scenario: 失败后成功回放

- **WHEN** 后端返回 4xx/5xx、空流、超时、未配置或 TaskRun failed
- **THEN** 页面不得新增假 Creation/Job/Asset/指标，不得把按钮结果显示为成功，且错误可被用户理解

#### Scenario: 私密字段投影

- **WHEN** 用户读取平台账号、执行任务、证据抽屉或历史 job
- **THEN** 普通 DTO/DOM 不包含 token、cookie、Profile 路径、local key、完整 remote ID、artifact/debug refs 或 CLI 原文

### Requirement: 每个结果必须可以由证据独立复现

每个矩阵条目 SHALL 有稳定 ID、角色、前置数据、准确的操作序列、脱敏请求/响应、页面结果、持久化复读、清理结果和 `通过/失败/阻塞` 判定；明确排除项在备注中标注“范围外/边界检查”。

#### Scenario: 用例只有历史测试通过记录

- **WHEN** 某条能力只有旧 Playwright/静态测试名称或历史截图，没有当前 worktree 的真实回放证据
- **THEN** 该条保持待执行或阻塞，不得沿用旧结果写成当前通过

#### Scenario: 用例被外部条件阻断

- **WHEN** 缺平台账号、用户人工安全验证、Provider、Oransim、飞书权限或可清理数据
- **THEN** 记录阻断原因和解除条件，不改写为通过，不创建替身数据

### Requirement: 分页和筛选必须在完整结果集上保持一致

所有有分页、加载更多或筛选控件的 Content 列表 SHALL 在服务端完成适用过滤后分页，并保证 API total、当前页 DOM、空态、页码和刷新结果描述同一个结果集；单页 CRUD 通过不得替代多页回放。

#### Scenario: KOL-03 停用档案跨页

- **WHEN** 达人池同时存在至少 20 个启用档案和 1 个停用档案，用户选择“仅停用”并逐页浏览
- **THEN** 第一页直接显示停用结果或准确空态，total/页数只统计停用档案，不得先对全部档案分页后在当前页本地过滤

#### Scenario: PAGING-01 通用分页边界

- **WHEN** Creation、Knowledge、Asset、KOL、Publish、Topic 或 Image 列表超过一页，用户筛选、前后翻页、刷新并删除末页最后一项
- **THEN** 请求页码、服务端 total、DOM 行、筛选后的页码重置和删除后的合法页回退保持一致，不重复、不漏项、不出现假空态

### Requirement: 写操作必须抵抗并发重入和重复提交

所有可写表单、确认按钮和慢链生成控件 SHALL 在请求进行中阻止相同用户动作重入，或由服务端以稳定幂等/业务冲突响应收敛；不得产生未处理 500、重复对象、状态降级或关闭容器后不可见的错误。

#### Scenario: KOL-04 档案或关系重复保存

- **WHEN** 用户在首个 KOL profile/relation 保存请求完成前普通双击保存，或连续提交相同唯一业务键
- **THEN** 最多持久化一个对象，第二次动作被禁用或返回稳定 409/业务错误，页面保持可理解反馈，所有精确 ID 可公开清理并复读 404

#### Scenario: CONCUR-01 跨页面写操作重入

- **WHEN** 用户对 Offer、Knowledge、BrandKit、Review、Assistant、Studio、Publish、Report 或 Simulation 写操作执行双击、重复 payload 或 stale response 竞态
- **THEN** 系统以提交锁、幂等键、单调版本或稳定冲突拒绝保持单一事实，刷新后与持久化一致且没有额外 TaskRun/Job

### Requirement: 权限组合和历史异常数据必须独立验收

验收任务 SHALL 使用真实角色 cookie 验证前端可见性和后端授权，并 SHALL 验证可清理或只读历史异常形态不会导致 500、越权、数据泄漏或模拟成功；超级管理员通过不得外推到普通操作员。

#### Scenario: RBAC-01 角色与 Workspace 组合

- **WHEN** 未登录访客、普通内容操作员、内容管理员和超级管理员访问相同 Content/Settings/Admin 路由与 API，并在允许时切换 Workspace
- **THEN** UI 可见性、401/403、允许动作和 `X-Workspace-Id` 数据隔离符合角色合同，前端隐藏不能替代后端拒绝证据

#### Scenario: HIST-01 历史异常数据安全读取

- **WHEN** 列表或详情读取 JSON object/array/null/scalar、缺字段、孤儿关联、过期状态或旧枚举的可清理 fixture/只读历史事实
- **THEN** API 和页面返回稳定业务态或可解释失败，不 500、不泄漏私密字段、不改写真实历史，并精确清理本轮 fixture

### Requirement: 移动端和多浏览器不得由单一 Chromium 桌面证据外推

Content 主业务表单、Modal、Drawer、Pager、SSE 和文件上传 SHALL 在 390×800 与 Chromium、Firefox、WebKit 的明确最小集合中独立回放；静态响应式类、单一路由截图或 Chromium 通过不得代表其他视口和浏览器通过。

#### Scenario: MOBILE-02 Content 主业务移动回放

- **WHEN** 用户在 390×800 进入 KOL、Offer、Knowledge、Studio、Publish、Report 等长表单或抽屉并提交成功/失败动作
- **THEN** 所有关键控件可见可点、无横向溢出或遮挡，错误和完成态可读，刷新与清理链保持一致

#### Scenario: BROWSER-01 三浏览器最小烟测

- **WHEN** 同一真实认证、列表读取、可清理写入、SSE cancel、文件上传和 Modal/Pager 路径分别在 Chromium、Firefox、WebKit 执行
- **THEN** 三个浏览器均形成独立请求/DOM/清理证据；未安装、无 cookie harness 或能力差异必须单列待执行或真实失败，不得沿用 Chromium 结果

#### Scenario: Assistant 停止旧流后立即发送新消息

- **WHEN** 用户停止当前 Assistant SSE，并在旧请求退出期间发送新消息或切换会话
- **THEN** 当前请求的 AbortSignal 被触发，旧 generation 的 token、error、answer_done 和 finally 不得覆盖新会话/新消息状态；刷新后只显示服务端已持久化事实

#### Scenario: HIST-01 acceptance factory 建立合法历史形态

- **WHEN** 显式启用的 acceptance factory 创建旧枚举发布账本、孤儿 Creation 关联或 JSONB array/scalar 历史 Creation
- **THEN** factory manifest 记录精确 ID 和类型，普通列表/详情 API 与页面安全读取且不开放危险动作；公开清理或 factory cleanup 后逐 ID GET 为 404，未启用 factory 时创建请求被拒绝
