# 全量可达面逐项验收矩阵

> **2026-09-17 SUPERSEDED（历史文档）**：本文件自 2026-09-17 起**不再是当前裁决来源**。
> 唯一当前口径、业务链路总表与逐 ID 明细已收敛到 `docs/playbook/browser-click-acceptance-human.md`（第 0.2 节决策、第 4 节链路表、第 5 节 ID 明细）。
> 本文件只保留过程与追溯价值；其历史“通过/失败/阻塞”结论，尤其是基于“2 Workspace / 5 users”旧 Golden Seed 图、三引擎 `BROWSER-01` 与 real 三链路的裁决，均不得再作为当前通过依据。
> 与本文件冲突时，以 `browser-click-acceptance-human.md` 为准。

> 2026-09-14 补充：`fix-content-tenant-authz-and-dam-event-contract` 的真实容器验收结果见 `openspec/changes/fix-content-tenant-authz-and-dam-event-contract/verification-evidence.md`。同批实测本矩阵依赖的部分 UI 已退场（`Oransim`、`系统控制台日志`、`内核系统升级` Tab），相关验收规格已按"被测对象不存在"处理；图片工作室 lineage 断言待重新对齐。

执行时将本表中的“结果”写入现有 `docs/playbook/browser-click-acceptance.md` 的固定列：`检查项 / 角色 / 结果 / 备注`。本表增加稳定 ID、真实触发器、预期接口和副作用约束，便于逐条回放和复现。

## A. 登录、外壳与公共入口

| ID | 路由/组件 | 逐项动作 | 真实断言 | 副作用/证据 |
|---|---|---|---|---|
| AUTH-01 | `/login` | 打开页面、查看表单和初始状态 | 显示真实登录表单；`setup-status` 真实返回；不显示 mock 用户 | 截图 + GET/状态码 |
| AUTH-02 | `/login` | 输入真实验收账号并提交 | `signin` 成功、写入真实 cookie、进入受保护页 | 不用 localStorage mock token |
| AUTH-03 | `/login` | 使用错误密码提交 | 展示后端真实业务错误，不跳转、不模拟成功 | 截图 + 401 响应 |
| AUTH-04 | Dashboard | 点击头像“设置”、退出登录、侧栏退出 | 设置只能从头像进入；退出调用真实 signout 并回到 `/login` | 截图 + 请求 |
| SHELL-01 | Dashboard | 折叠/展开侧栏、移动端打开/关闭 | 导航可见性和当前路由激活态正确，无横向溢出 | 桌面/移动截图 |
| SHELL-02 | 工作空间切换 | 内容管理员查看不可用切换态；超级管理员在有真实多 Workspace 时切换 | 无多 Workspace 时按钮 disabled；有权限时真实切换并带 `X-Workspace-Id` | 前后数据隔离证据 |
| SHELL-03 | 顶部反馈 | 打开反馈、读取 enabled 状态、提交/禁用态 | `feedback/status` 决定可用性；发送走真实反馈 API；失败不提示成功 | 请求 + 清理/邮件 sink 结果 |
| SHELL-04 | 面包屑/侧栏 | 逐个点击 13 个 Content 入口 | 标题、面包屑、侧栏名称与当前矩阵一致，Knowledge 与 Assistant 分开 | 逐路由截图 |

## B. 设置页与系统管理

| ID | 路由/组件 | 逐项动作 | 真实断言 | 副作用/证据 |
|---|---|---|---|---|
| SET-01 | `/settings` | 逐个打开 API 凭证、单场景覆盖、Oransim、发布配置、日志、升级、共享、语言 Tab | 所有 Tab 真实加载或准确显示“未接入/不可达”；无静态假数据 | 每 Tab 请求和截图 |
| SET-02 | API 凭证 | 读取、编辑、激活、删除已有安全测试配置 | 走 `/settings/llm` 及 `{id}/activate` 等真实 API，保存后复读一致 | 只使用可清理配置，不记录密钥 |
| SET-03 | API 凭证 | “保存配置模型列表”“从上游拉取模型”“连接校验” | 已保存配置走 `{config_id}/models`；未保存配置才走 fetch-models；验证失败展示真实错误 | 请求路径断言 |
| SET-04 | 场景覆盖 | 切换场景 Provider 与模型 | 读取 `/settings/llm/scenes`，选择后真实持久化；不回落到隐式默认假模型 | 前后响应 |
| SET-05 | Oransim | 读取参数、环境变量投影、健康状态；在明确授权时保存 | `/settings/oransim`、`/env`、`/health/oransim` 真实反映可达/不可达；不可达不伪造在线 | 健康响应 + 截图 |
| SET-06 | 发布配置/飞书 | 读取/保存连接，加载审批流/用户/部门 | 空配置展示空态；探针失败不冒泡为成功；不创建隐藏自审通道 | 配置前后计数 |
| SET-07 | 发布渠道 | 新建、编辑、检查、删除一个 `acceptance-` 通道 | 真实 CRUD 与 check；失败 job 可持久化业务失败，不冒泡“500=成功” | 清理 channel/job |
| SET-08 | 平台账号 | 查看平台/账号名称/readiness/启停/删除文案 | 仅显示公众号/小红书和账号名称；不显示 Cookie、Token、Profile、remote ID；未 ready 时阻断保存 | 截图 + capabilities |
| SET-09 | 平台账号登录验证 | 检查 login/verify 按钮的 readiness、权限和阻断逻辑 | 真实账号与 TaskRun 只读；当前安全策略下不得新建平台 TaskRun；未 ready 必须禁用/阻断并说明原因 | 不触发外部写入 |
| SET-10 | 系统日志/升级 | 刷新日志、版本检查/导出（若页面可达） | 读取真实日志/版本；敏感 query 被脱敏；不宣称物理升级已完成 | 截图 + 脱敏响应 |
| ADMIN-01 | `/admin/users` | 列表、刷新、搜索、创建 `acceptance-` 用户、角色/Workspace 编辑 | 真实 admin API；权限变化刷新后可见 | 创建/清理临时账号 |
| ADMIN-02 | `/admin/users` | 启用/停用、重置密码、删除动作 | 显示真实结果；删除符合停用语义；不影响 Workspace/内容数据 | 前后计数 |

## C. 内容工坊与商品/企业规范

| ID | 路由/组件 | 逐项动作 | 真实断言 | 副作用/证据 |
|---|---|---|---|---|
| WORK-01 | `/content` | 加载创作列表、切换视图/筛选、打开内容详情 | 真实 `creations`/统计数据；空态和 404 真实；不出现 `offer_1` 等演示 ID | DOM + 请求 |
| WORK-02 | 内容卡片 | 打开编辑/详情、删除临时 Creation | 真实 Creation 详情/DELETE；刷新后消失；无模拟删除 | 创建/清理 `acceptance-` Creation |
| WORK-03 | 发布前确认 | 打开 review detail，勾选/提交 review list | 真实 review-list API；DAM 兼容期显示“已审核待发送”，不调用 DAM、不创建 `internal_self_review` | job 状态与 channel 计数 |
| WORK-04 | `/content` Creation Pager | 建立 11+ disposable Creation，点击下一页、搜索并刷新 | `page=1/page=2`、total、DOM、搜索后的页码重置和空态一致；不漏项、不重复；删除后精确复读 404 | run、每个 Creation ID、page 请求、API/DOM/DB、逐 ID DELETE/404 |
| OFFER-01 | `/content/offers` | 读取列表、Logo、完整度、搜索/筛选、打开详情 | 真实 offers/logos/completeness；无内联 mock、无失败成功 fallback | 截图 + 请求 |
| OFFER-02 | 新建商品 | 从 URL/文件提取、AI 推断、编辑建议、创建 Offer、批量写 Knowledge | 推断/创建/批量 upsert 真实闭合；模型失败时创建按钮阻断 | 仅 `acceptance-` 数据并清理 |
| OFFER-03 | 商品列表 | 删除临时 Offer | 真实 DELETE 后列表与关联清理符合 API；不能删除历史真实数据 | 删除证据 |
| OFFER-04 | Offer 详情总览 | 打开 context、coverage、consumption summary | 真实上下文、覆盖度、消费记录；404 使用真实空态并返回商品库 | 截图 + 请求 |
| OFFER-05 | Offer 知识 Tab | 新增/删除知识、读取推断结果 | 真实 knowledge API；知识类型按业务文案显示，`general` 显示背景资料 | 临时知识清理 |
| OFFER-06 | Offer 素材 Tab | 搜索、清除、加载更多、上传/解析/修正/重新识别、文案 copy、打开 slices、删除 | `assetsApi` 与 thumbnail/file/parse/slices 全部真实；404/失败只给空态/重试 | 临时 Asset 清理、缩略图证据 |
| OFFER-07 | Offer 策略 Tab | 新建/编辑/删除 Strategy Unit，绑定/移除 Knowledge/Asset，生成选题 | 真实 strategy/coverage/link API；生成失败不显示成功 | 临时策略与关联清理 |
| OFFER-08 | Offer 品牌 Tab | 查看 scoped/workspace BrandKit、颜色、字体、Logo，点击前往品牌中心 | 只读真实品牌资产；复杂编辑回品牌套件中心；无硬编码颜色/Logo | 截图 + 请求 |
| OFFER-09 | Offer 记忆 Tab | 新增、编辑、暂停、恢复、移除记忆 | 真实 memories API，刷新后状态一致，创作范围正确 | 临时 Memory 清理 |
| OFFER-10 | `/content/offers` Offer 列表边界 | 建立 101+ disposable Offer，读取首/末页、直接打开隐藏 ID、移动视口复读并清理 | UI 不得固定截断首 100 条；API total、可见 DOM、第二页/加载更多和单对象 GET 必须一致；删除后复读 404 | run、`#001/#101` 精确 ID、page 请求、390×800 DOM、DB/API/DELETE/404；记录即时读后不一致 |
| BRAND-01 | `/content/brands` | 读取企业/商品品牌规范，缺失时创建入口 | 真实 BrandKit 单例/Offer scope 语义；不出现独立假品牌套件 | 临时 BrandKit 清理 |
| BRAND-02 | BrandKit 详情 | 保存名称/描述/品牌语气/预设 | 真实 PATCH；保存后复读一致 | 临时更新回滚 |
| BRAND-03 | BrandKit 详情 | 新增/编辑/删除颜色和字体 | 真实子资源 CRUD；单色/多色展示数据驱动 | 临时颜色/字体清理 |
| BRAND-04 | BrandKit 详情 | 上传 Logo/资产、设主 Logo、删除主 Logo | 真实 upload/link/set-primary/delete；失败不显示成功 | 临时 Asset/Link 清理 |
| BRAND-05 | BrandKit 详情 | 从文件建议品牌语气 | 真实 suggest-voice；空/失败显示可解释业务态 | 文件不落仓库 |

## D. 知识库、助手、达人与生成工作室

| ID | 路由/组件 | 逐项动作 | 真实断言 | 副作用/证据 |
|---|---|---|---|---|
| KNOW-01 | `/content/knowledge` | 切换 Workspace/Offer scope、本地筛选、加载更多 | 真实 knowledge/offers；筛选不伪造后端结果 | 截图 + 请求 |
| KNOW-02 | Knowledge 管理 | 手工新增/删除、URL/文件提取、批量导入 | 真实 extract/batch-upsert/delete；失败保留输入，不假装写入 | 临时知识清理 |
| KNOW-03 | Knowledge 管理 | 为商品执行推断 | 真实 infer-knowledge；模型失败显示业务失败并保持数据不变 | 前后计数 |
| KNOW-04 | Knowledge QA | 非流式提问与 SSE 提问 | 真实回答/引用/流事件增量展示；断流/空结果不显示假回答 | 脱敏响应 |
| ASSIST-01 | `/content/assistant` | 读取角色/线程/消息/记忆，新建线程 | 真实 assistant API；Knowledge 与 Assistant 语义分离 | 线程清理 |
| ASSIST-02 | Assistant 对话 | 发送消息、流式回复、断流/错误态 | 真实 SSE token 增量显示；provider 失败使用业务文案 | 临时线程清理 |
| ASSIST-03 | Assistant 线程 | 归档、删除、重新读取 | 真实 PATCH/DELETE；刷新后状态一致 | 线程前后证据 |
| ASSIST-04 | Assistant memory | 编辑候选、接受、拒绝 | 真实 memory PATCH/accept/reject；状态变化可复读 | 临时 memory 清理 |
| ASSIST-05 | Assistant 工具调用 | 使用可审计问题触发真实上下文工具，检查 tool start/end、工具结果和最终回答 | 工具读取当前 Workspace 的真实 Offer/Knowledge/Memory；最终回答可由工具结果支撑，provider/tool 失败不生成假回答 | 临时线程、消息及 `acceptance-` 上下文精确清理 |
| KOL-01 | `/content/kols` | 列表、过滤、创建/编辑/删除档案 | 真实 KOL profile CRUD；工作空间隔离 | 临时 profile 清理 |
| KOL-02 | KOL 关系 | 创建/编辑/删除 Workspace-KOL relation | 真实 relation CRUD；不把档案和关系混为一体 | 临时 relation 清理 |
| KOL-03 | KOL 档案筛选与 Pager | 建立 20+ 启用和 1+ 停用档案，切换仅启用/仅停用/全部并逐页浏览、刷新 | 服务端先过滤后分页；API total、页数、DOM 行和空态一致，不出现第一页假空态 | `acceptance-` profile 精确 ID、page 1/2 请求、DB/API/DOM 与逐 ID 清理 |
| KOL-04 | KOL 档案/关系保存 | 在首个保存 in-flight 时普通双击，并重复相同唯一业务键 | 最多一个对象；第二次被禁用或稳定 409/业务错误，不返回未处理 500，错误对用户可见 | 两次请求、唯一键计数、刷新复读、精确 DELETE/404 |
| ASSET-AI-01 | Offer 素材视觉打标 | 上传真实 `acceptance-` 图片，等待解析/打标，刷新后修正并重新识别 | 真实 `asset_tagging/vision_llm` 看见原图并写入结构化 `tags_json`/confidence；失败清空旧 AI 标签且不以空标签冒充识别成功 | 精确 Asset ID、processing job、DB/API/浏览器复读及文件/对象删除后缺失 |
| AI-SCENE-01 | 设置场景 Provider → AI 业务入口 | 保存一个可恢复的场景 Provider/模型选择，执行对应安全业务动作，再恢复原配置 | 实际业务调用使用所选 scene/model；不得只以 `/settings/llm/scenes` 保存成功、active fallback 或环境变量存在判通过 | 脱敏选择/调用证据、原配置复读与恢复；不记录 key/base URL |
| STUDIO-01 | `/content/topic` | 选择 Offer/Strategy/平台，预览上下文，URL 提取、智能建议、生成、评分、删除历史 | 真实 topic stream/plan/rating/delete；生成结果保存/失败态准确 | 临时 Topic Plan 清理 |
| STUDIO-02 | `/content/article` | 选择上下文与平台参数，URL 提取、主题建议、生成、评分、删除、封面建议/生成 | 真实 Creation、image job 和历史回读；慢链不被过早中止 | 临时 Creation/job 清理 |
| STUDIO-03 | `/content/script` | 选择平台/人设/结构/目标，生成批次，轮询 Creation/Oransim | 展示 `pending/running/completed/failed`；无 Creation/预测失败不得伪造完成 | 临时 Creation/TaskRun 清理 |
| STUDIO-04 | 脚本高级编辑 | 保存 section、重写 section、B-roll 建议、B-roll 重生成、评分、删除 | 真实 creations API；慢服务失败有业务化说明 | 临时 Creation 清理 |
| STUDIO-05 | `/content/image` | brief/poster 生成、模板选择、参考建议、临时参考上传、历史选择、lineage、精修、删除 | 真实 image-job/assets API；处理中/失败/缩略图 404 语义准确 | 临时 ImageJob/Asset 清理 |

## E. 发布中心、报告与策略仿真

| ID | 路由/组件 | 逐项动作 | 真实断言 | 副作用/证据 |
|---|---|---|---|---|
| PUBLISH-01 | `/content/publish` | 切换“可发布内容/发布历史”、刷新、平台筛选 | 真实 jobs/accounts/capabilities/catalog；无账号/未 ready 展示阻断 | 截图 + 请求 |
| PUBLISH-02 | 发布中心 | 打开“配置草稿”、选择平台/账号/定时，查看只读内容 | 发送方式固定为“创建草稿”；不出现 direct/freepublish/Wechatsync/凭证配置 | 不提交真实平台写入 |
| PUBLISH-03 | 发布中心 | 检查提交按钮在无账号/未验证/能力未就绪/历史失败状态下的行为 | 阻断原因准确；不会创建新 TaskRun；历史失败只能查看/重试配置 | 请求计数为 0 |
| PUBLISH-04 | 发布历史 | 打开证据、任务状态和安全摘要 | 只展示业务状态/时间/证据存在性；隐藏 remote ID、local key、artifact、CLI 原文 | 截图 + 脱敏 DTO |
| PUBLISH-05 | 发布历史 | 仅在已有、合法、可审计且不需创建新平台草稿的 `acceptance-` disposable draft-backed job 上记录“确认已发送” | 写入 `user_confirmed_sent`、actor/time；保留原 draft fact；不生成 remote ID/`completed`；没有合法前置事实时必须阻塞，不合成状态 | 前后复读 + 清理 |
| PUBLISH-06 | 发布历史 | 打开手工累计表现，按目录录入、选择“平台未提供”、保存零成本/正成本 | 13 平台目录驱动；必填字段校验；零成本可保存但不计算 ROI；不创建 TaskRun | 指标前后复读 |
| PUBLISH-07 | 发布中心 | 重复确认/重复同 payload/旧 snapshot/冲突 snapshot | 幂等/单调/冲突拒绝；不降级历史事实 | API + DB 证据 |
| REPORT-01 | `/content/reports` | 日期范围、平台筛选、重新查询 | 真实 prediction-vs-actual query；筛选条件进入请求 | 请求 URL + 截图 |
| REPORT-02 | Reports 行 | 打开预测偏差/策略调整抽屉并保存 `acceptance-` Strategy Unit | 使用预测 ROI 与实际 ROI，不使用互动率代理；保存后跳转 Offer strategy | 临时策略清理 |
| REPORT-03 | Reports | 读取零/空成本手工样本 | 显示内容表现但 ROI 为 `-`，不进入学习/ranking | 对比 metrics/learning API |
| SIM-01 | `/content/strategy-simulations` | 选择 Offer/Creation/平台，读取 review/ranked/learning status | 真实 API；verdict 只建议，不阻断发布；offer 级与 platform 级学习文案分开 | 请求 + 截图 |
| SIM-02 | Strategy Simulation | 点击刷新仿真评审 | 创建/刷新真实 review；错误不模拟 verdict | 临时 review 清理 |
| SIM-03 | Strategy Simulation Creation chooser | 建立 31+ disposable Creation，搜索首条、翻页/加载全部、刷新并清理 | API 既有 Creation 不得因客户端 `.slice()` 显示空态；Offer/Creation/平台上下文、DOM、刷新和删除后 404 一致 | run、隐藏 Creation 精确 ID、API/DB/UI、刷新与逐 ID DELETE/404 |

## F. 退场、排除和跨域边界

| ID | 路由/组件 | 逐项动作 | 真实断言 | 副作用/证据 |
|---|---|---|---|---|
| BOUND-01 | `/content/proposals` | 打开退场页、点击回内容工坊 | 明确旧 Proposal 口径已退场，只提供真实导航，不保留 CRUD 假入口 | 截图 |
| BOUND-02 | `/content/videos` | 打开排除说明、点击图片工作室引导 | 明确视频/数字人视频不在当前完成范围；不出现生成成功假动作 | 截图 |
| BOUND-03 | DAM 路由 | 打开 DAM 骨架相关页面 | 只验证页面边界和不误称 Content 能力；不调用未落地 DAM 后端 | 标记范围外 |
| BOUND-04 | 已停用自动化 API | 对 public poll/candidate/reconciliation/sync-metrics 做只读探针 | 返回稳定 410/disabled；不创建 TaskRun；历史 completed/remote facts 可读 | API + TaskRun 计数 |
| BOUND-05 | 主链反 mock | 扫描页面、请求、DOM、错误态、刷新后数据 | 无内联 mock、演示 ID、失败后模拟成功、硬编码业务样例或第二套请求层 | 静态报告 + 浏览器证据 |

## G. 分页、并发、权限、历史数据与客户端组合

| ID | 路由/组件 | 逐项动作 | 真实断言 | 副作用/证据 |
|---|---|---|---|---|
| PAGING-01 | Creation/Knowledge/Asset/KOL/Publish/Topic/Image 列表 | 建立 21+ disposable 数据，筛选、上一页/下一页、刷新，并删除末页最后一项 | 服务端过滤后分页；total/页码/DOM 一致；筛选重置页码；删除后回退合法页；不重不漏 | 每类精确 ID、page 请求、DB/API/DOM、逆序清理与 404 |
| CONCUR-01 | Content 写表单与慢链按钮 | 对 Offer/Knowledge/BrandKit/Review/Assistant/Studio/Publish/Report/Simulation 代表动作执行普通双击、重复 payload、stale response | 提交锁/幂等/稳定冲突；单一持久事实；无未处理 500、重复 Job/TaskRun 或状态降级 | 并发请求时序、对象/TaskRun 计数、刷新与 exact cleanup |
| RBAC-01 | Content/Settings/Admin + Workspace | 分别以未认证请求、content_user、workspace_admin、super_admin 访问同一路由/API并执行允许/禁止动作 | UI 可见性与后端 401/403 同时成立；Workspace header/数据隔离正确；管理员通过不外推 | 三种 Content 角色真实 cookie、未认证请求状态、前后 Workspace 计数；临时账号按公开语义清理 |
| HIST-01 | 列表/详情/筛选/历史账本 | 读取 JSON object/array/null/scalar、缺字段、孤儿关联、过期状态和旧枚举 | 稳定业务态或可解释失败；不 500、不泄漏、不改写真实历史、不模拟成功 | 可清理 fixture 或只读历史 ID、API/DB/DOM、精确清理 |
| MOBILE-02 | KOL/Offer/Knowledge/Studio/Publish/Report | 390×800 完成长表单、Modal、Drawer、Pager、文件上传和成功/失败态 | 关键控件可见可点；无溢出/遮挡；错误可读；刷新和清理一致 | 移动截图/DOM、请求与 fixture cleanup |
| BROWSER-01 | Chromium/Firefox/WebKit | 独立执行真实登录、列表、disposable 写入、SSE cancel、文件上传、Modal/Pager | 三浏览器各有独立证据；能力差异真实呈现，不沿用 Chromium 结论 | browser/project/version、请求/DOM/截图、逐浏览器清理 |

## H. 2026-07-21 当前裁决与证据层级

本节 supersede 2026-07-20 对以下 ID 的失败/阻塞结论。代码存在和测试覆盖不是通过证据；“当前真实结果”只引用本轮真实 cookie、当前容器、fresh `acceptance-` fixture、公开清理和删除后 404。

| ID | 代码存在 | 测试覆盖 | 当前真实结果 | 当前失败/外部阻塞 |
|---|---|---|---|---|
| PAGING-01 | KOL 合法页钳制、Knowledge 服务端过滤、Publish page/total Pager 已存在 | 后端 Knowledge count/rows 回归、前端静态 Pager 回归、三组浏览器回放 | 通过；三浏览器 KOL、9 条 Knowledge、101 Publish/Creation 与 25 Asset 均闭环 | 无 |
| CONCUR-01 | Assistant AbortController/generation stale guard 与既有表单锁已存在 | 静态 stale guard、Knowledge/KOL dblclick、三浏览器 Assistant cancel | 通过；停止后新流为独立 request，旧流不覆盖，刷新无 stale error | 无 |
| BROWSER-01 | Playwright 配置包含 Chromium/Firefox/WebKit | 三项目同一 fresh 用例 | 通过；3/3 真实 cookie、Pager、SSE cancel、上传、清理 | 无 |
| HIST-01 | opt-in acceptance factory/CLI 与安全投影已存在 | SQLite 隔离回归 + 当前 PostgreSQL integration + Chromium API/DOM/404 | 通过；旧枚举、孤儿、array/scalar 四形态均已清理 | 未启用 `CONTENT_ACCEPTANCE_FIXTURES=1` 时创建被拒绝，这是安全边界 |
| MOBILE-02 | 五类页面现有真实控件与响应式布局已存在 | 390×800 Publish、Offer、Knowledge、Studio、Report/Simulation 用例 | 通过；合法动作、失败/幂等、刷新、清理闭合 | 平台 login/verify/draft/send 继续不在此通过范围 |
| SHELL-03 | Feedback 未配置态已存在 | status 只读复读 | 阻塞 | 解除条件：用户授权且提供可清理、不会投递真实外部邮箱的 sink |
| SET-09 | 平台账号登录/验证入口已存在 | readiness 与账号安全投影只读复读 | 阻塞 | 解除条件：用户授权并亲自完成合法登录/验证前置；当前 3 unverified、1 expired |
| PUBLISH-02 | 草稿配置阻断与只读账号投影已存在 | 无账号/过期账号阻断回归 | 阻塞 | 解除条件：已有合法 verified 账号和可审计 draft 前置；禁止合成 remote ID/completed |

## I. 2026-07-23 未覆盖面扩展 fresh 回放

本节只记录本轮新增条目和 `BROWSER-01` 的 fresh 子集，不改写 `OFFER-01` 原行或其既有裁决；旧证据不作为本节通过依据。

| ID | 建议 ISSUE | 代码存在 | 测试覆盖 | 当前真实结果 | owning change / 后续 |
|---|---|---|---|---|---|
| WORK-04 | 建议 `ISSUE-46` | `/content` 已有 `PAGE_SIZE=10`、真实 Pager 和搜索页码重置 | 当前矩阵无内容工坊专属分页条目 | 通过；run `acceptance-work-paging-20260723-1784813000000` 建立 11 条 Creation，API `total=11`，页面 `1/2`，点击下一页出现 `30ee8a3f-70c3-4c2a-8305-6b3e2d82280b`，搜索重置到单条；11 条均 DELETE `204`/GET `404`，DB/API residual 为 0 | `content-full-surface-real-replay-acceptance`；保留为内容工坊分页独立条目 |
| OFFER-10 | 建议 `ISSUE-44` | `/content/offers` 固定 `page=1&page_size=100`，没有 Pager/加载更多 | `PAGING-01` 未覆盖 Offers；无本条稳定测试 | 失败；run `acceptance-offers-paging-20260723-1784811031593` 建立 101 条 Offer，列表 `200,total=104,items=100`，`#001` (`cc0a8289-9930-44f3-8d94-5e27d0665fde`) 与 `#101` (`4400e240-658a-4896-84b3-0bc5f9940219`) 单对象 GET 均 `200`，页面找不到 `#001`；390×800 无横向溢出但仍不可翻页。101 条最终 DELETE `204`，DB residual=0；其中 8 条首次读后未立即 `404`，延迟复读全部 `404` | `content-full-surface-real-replay-acceptance`；建议丰富 `fix-content-workshop-studio-replay-gaps` 的 Offer 列表边界任务 |
| SIM-03 | 建议 `ISSUE-45` | `/content/strategy-simulations` 首次取 `page_size=50`，chooser 再 `.slice(0,30)` | `PAGING-01` 未覆盖 Simulation chooser；无本条稳定测试 | 失败；run `acceptance-sim-20260723-1784798960579` 建立 55 条 Creation；页面仅 30 个按钮，隐藏 `e535bda9-7ff0-496d-85f1-abeb3e75f7f3` 的直接 GET 为 `200`，精确搜索却显示空态；55 条 Creation 与 Offer `0a831610-1059-4550-8733-7b4be5c780a3` 最终均 DELETE `204`/GET `404`，DB residual=0 | `content-full-surface-real-replay-acceptance`；建议丰富 `fix-content-publish-acceptance-fixture-gaps` 的 Simulation 边界任务 |
| BROWSER-01（fresh 子集） | 建议 `ISSUE-47` | Chromium/Firefox/WebKit 配置存在 | 本轮只形成 Chromium 新 fixture、Firefox 真实登录/列表读、WebKit 登录尝试证据；不沿用旧三浏览器结论 | 阻塞；Chromium 完成新 fixture 回放，Firefox 真实 cookie 进入 `/content/offers` 且 API `200`；WebKit 点击真实 Sign In 后未形成受保护页证据，后续诊断命令超时，未将其判为业务失败 | `content-full-surface-real-replay-acceptance`；补 fresh WebKit 登录前置后再执行写入、Pager、SSE、上传和逐浏览器清理 |

本节新增/补充统计：`1 通过 / 2 失败 / 1 阻塞`。所有本节写入均使用 `acceptance-` 前缀；最终公开 API 精确复读为 `404`，PostgreSQL 前缀计数为 `0`。

## J. 2026-07-30 当前 worktree Content/DAM 未覆盖链路扩展审计

> 本节只使用本次当前 worktree、当前镜像、真实 cookie、公开 `/api/v1/*` 与一个 disposable fixture 的新证据；不沿用上节的浏览器、fixture 或 provider 结论。真实联合 DAM/B-ID-DATA 环境仍未提供，故不能将 `real` 主链阻塞伪装成通过。矩阵新扩展 18 条：`6 通过 / 11 失败 / 1 阻塞`；该阻塞行折叠了 5 条 real 主链和 2 条 tenant 逻辑路径。`CRITICAL` 项阻断生产联合 Gate，`WARNING` 不得在未复测前降级，`SUGGESTION` 不阻断功能但应纳入现有 change 的收口。

| ID | 建议 ISSUE | 路由/组件 | 代码存在 | 测试覆盖 | 当前真实结果 | owning change / 后续 |
|---|---|---|---|---|---|---|
| DCI-COMPAT-01 | 无新增 ISSUE | `/content/publish` 兼容审核状态 | 有：`GET /publish/dam-integration-status` | 有定向 adapter/UI 测试；此前无本轮 cookie 证据 | **通过**：Chromium 真实 cookie 请求 `200`，返回 `mode=compat, ready=true, review_submission_enabled=true, media_reference_enabled=false, finished_video_enabled=false`；页面无 DAM 成片/来源素材区，也未创建外部任务。 | `implement-content-side-dam-integration`；保留 compat 回归。 |
| DCI-REAL-00 | 无新增 ISSUE | API `real` 缺前置启动 | 有：`main.lifespan` preflight | 有定向 config 测试 | **通过（安全拒绝）**：临时 `DAM_INTEGRATION_MODE=real` 且不提供密钥/探针时，API 启动以 `DAM_REAL_PREFLIGHT_FAILED` 退出；恢复 `compat` 后 health `200`。 | `implement-content-side-dam-integration`；保持 fail-closed。 |
| DCI-REAL-06 | 建议 `ISSUE-48` **CRITICAL** | `docker/content/docker-compose.yml` API real preflight | 部分：guard 存在，但 Compose API 固定 `CONTENT_API_EMBEDDED_WORKER=false` | 缺 Compose real-mode 启动矩阵 | **失败**：即使注入 base URL 与 current/previous HMAC 值，当前 Compose API 仍以 “A Content worker must be enabled” 拒绝启动；worker 服务为 `true`，API 服务为 `false`。联合 Gate 不可达。 | `implement-content-side-dam-integration`；修复/明确 API 与独立 worker 的前置语义后，重跑 DCI-REAL-00~05。 |
| DCI-REAL-07 | 建议 `ISSUE-49` **CRITICAL** | Compose contract probe 变量 | 有 guard：读取 `DAM_CONTRACT_PROBE_VERIFIED` | 缺 Compose env-name contract test | **失败**：代码读取 `DAM_CONTRACT_PROBE_VERIFIED`，API/worker Compose 只导出 `DAM_CONTRACT_PROBE_OK`；即使 worker 前置修复，文档化部署仍无法把 probe 传入 guard。 | `implement-content-side-dam-integration`；统一变量名并在 compose-config/容器启动测试中断言。 |
| DCI-REAL-08 | 建议 `ISSUE-50` **CRITICAL** | `POST /publish/jobs/{id}/confirm|reject` | 有 legacy endpoint，但未区分 `review_mode=dam_real` | callback/HMAC 有测试；缺 real job 的 legacy confirm/reject 拒绝测试 | **失败（静态可复现）**：`PublishingService.confirm_job/reject_job` 只检查 `review_status=delivered`；任何有该 job 访问权的 Content 用户可绕过签名 C-01 回调直接确认/拒绝。 | `implement-content-side-dam-integration`；拒绝 `dam_real` 的 legacy action，并增加两条 API/浏览器回归。 |
| DCI-REAL-09 | 建议 `ISSUE-51` **CRITICAL** | `/content` 发布前确认组件 | 有 real status API；工坊未消费其 mode/ready | 缺 real-mode 工坊浏览器分支 | **失败（静态可复现，真实环境未提供）**：工坊始终文案“提交后将进入已审核待发送”并在成功后显示“内容已审核待发送”；这与 real 的 queued/delivered/pending/C-01 状态机冲突，误导操作者。 | `implement-content-side-dam-integration`；以 integration-status 驱动文案、禁用态和刷新状态，联合环境重放。 |
| DCI-REAL-01~05 / DCI-TENANT-01~02 | 外部 blocker `[B-DAM][B-ID-DATA]` | 审批、素材、成片、租户、撤销、重放 | 有实现与定向测试 | 无本轮两 Workspace + DAM provider | **阻塞**：没有两个 verified binding、真实 DAM endpoint、合法 worker/probe 前置；未制造 remote ID、回调或跨租户写入。 | `implement-content-side-dam-integration`；先解除 ISSUE-48/49，再由联合环境提供 B-DAM/B-ID-DATA。 |
| DCI-OPS-01 | 无新增 ISSUE | API 运行时遗留 DAM 环境 | 有：新配置只使用 HMAC settings | 缺容器 env deny-list | **通过**：当前 API 运行时 `DAM_CALLBACK_KEY=false`、`DAM_REVIEW_TASKS_PATH=false`，`DAM_INTEGRATION_MODE=compat`；健康检查正常。 | `implement-content-side-dam-integration`；保留 image/env smoke。 |
| DCI-MCP-01 | 建议 `ISSUE-52` **CRITICAL** | `/mcp` Streamable HTTP | 有 MCP 2.0 dispatcher | 缺 production auth-negative test | **失败（部署配置）**：JSON-RPC 2.0 `initialize` 返回 `200`，但当前 API `ALLOW_OPEN_ACCESS=true` 且无 MCP token 仍接受请求。生产联合 Gate 不应在无 token 模式放行 MCP。 | `implement-content-side-dam-integration`；部署环境改为 token-required，加入无 token `401` 与有 token 2.0 初始化回归。 |
| DCI-MCP-02 | 无新增 ISSUE | `/mcp` JSON-RPC 2.0 初始化 | 有 streamable dispatcher/path normalization | 本轮公开协议探针 | **通过（仅协议）**：`initialize` 返回 JSON-RPC `2.0`、协商协议 `2025-06-18`、server version `1.6.4`；证明新镜像未复现 MCP 2.0 解析启动回归。该通过不抵消 ISSUE-52。 | `implement-content-side-dam-integration`；在 token-required 环境复跑。 |
| WORK-05 | 建议 `ISSUE-53` **WARNING** | `POST /api/v1/creations` 手工 Creation | 有公共 create/delete | 缺“手工小文不自动展开 Oransim”回归 | **失败**：仅提交 2 行 disposable 手工 Creation 即同步生成约 29,809 bytes `structured_content.oransim_prediction`，并创建 1 条 completed `strategy_simulation_reviews`；写入放大、延迟及模拟成本（返回 `cost=50000`）与简单草稿意图不匹配。 | `content-full-surface-real-replay-acceptance`；明确默认策略/异步化和 payload 上限，重跑 Creation CRUD。 |
| WORK-06 | 建议 `ISSUE-54` **CRITICAL** | Creation DELETE cleanup | 有 `DELETE /creations/{id}` | 缺 Creation 子资源级联清理回归 | **失败**：fixture `0a592b32-7566-48b9-ac61-7c47751dc3ac` POST `201`、API/DB/UI 复读后 DELETE `204`、GET `404`，但 DB 仍有 review `ccc47c33-cbaa-455f-b3d3-d26ce5d0368a`。本审计仅删除该已验证孤儿后 DB=0。 | `content-full-surface-real-replay-acceptance`；公共删除必须清理/约束 simulation review，增加 DELETE→DB=0 回归。 |
| BROWSER-02 | 建议 `ISSUE-55` **WARNING** | frontend Compose build/start 生命周期 | 有 `pnpm build && next start` | 缺“运行中 build/重启后静态 chunk”探针 | **失败后恢复**：首轮真实登录页静态 chunks 返回 `404`，表单 SSR 可见但点击不发 signin；重建 frontend/Nginx 后三浏览器登录、`/content/publish` 才恢复。共享 `/app/.next` 与长驻 `next start` 存在产物失配窗口。 | `content-full-surface-real-replay-acceptance`；隔离 build artifact 或原子重启，加入冷启动/刷新 smoke。 |
| BROWSER-03 | 无新增 ISSUE | Chromium / Firefox / WebKit 登录、发布中心 | 页面/API 均有 | 本轮三引擎独立真实 cookie 读路径 | **通过（只读子集）**：三浏览器均真实 Sign In→受保护页；Firefox/WebKit `/content/publish` 无 console error，Chrome 兼容状态 `200`。没有把该子集外推成 DCI real 写入通过。 | `content-full-surface-real-replay-acceptance`；后续 B-DAM 后补三引擎写入与清理。 |
| MOBILE-03 | 无新增 ISSUE | 390×844 `/content/article` | 有响应式 layout | 本轮实机截图/DOM | **通过（只读）**：标题、选择器、主题输入与分发参数可见可读，未见横向遮挡；没有触发 LLM/外部写入。 | `content-full-surface-real-replay-acceptance`；后续补提交/失败/刷新闭环。 |
| UI-01 | 建议 `ISSUE-56` **SUGGESTION** | `/content/publish` 来源素材 card | 部分：功能存在 | 缺视觉规范测试 | **失败（规范）**：来源素材 `<article>` 仅 `rounded-lg border p-3`，不符合前端约束的 `bg-white rounded-xl border border-slate-200 shadow-sm` card 组合。 | `implement-content-side-dam-integration`；补样式与截图回归。 |
| A11Y-01 | 建议 `ISSUE-57` **WARNING** | 成片加入、成片选择、素材引用控件 | 功能存在 | 缺键盘 focus/active 测试 | **失败（规范）**：三个新增互动控件只有 hover 或无 transition，未提供明确 focus/active 反馈，键盘操作者难以判断当前动作。 | `implement-content-side-dam-integration`；补 focus-visible/active 与键盘验收。 |
| SHELL-05 | 建议 `ISSUE-58` **SUGGESTION** | `/login`、`/content`、`/content/publish` document title | 功能存在 | 缺 metadata 浏览器回归 | **失败**：三条真实路径均显示浏览器标题 `Create Next App`，而非业务路由标题，影响多标签、书签与辅助技术定位。 | `content-full-surface-real-replay-acceptance`；补各路由 metadata 断言。 |

本节 fixture 清理：公开 API `DELETE 204` 后 exact Creation GET `404`，内容工坊刷新无该标题，Creation DB=0。DELETE 暴露的 review 孤儿由本审计以唯一 `creation_id` 精确删除 1 条后 DB=0；该人工补偿本身即为 `ISSUE-54` 证据，不能作为产品 cleanup 通过。

## K. 2026-07-30 生产联合 Gate 统一口径与待决顺序

本节仅增补既有 `implement-content-side-dam-integration` 与 `content-full-surface-real-replay-acceptance` 的执行口径，不创建新的 change 或 API 面。当前 Gate 保持**未放行**：`compat` 可继续作为明确的兼容审核流程，但不得把它表述、展示或回退为 `real` 成功；所有 `real` 写入、回调和跨租户验收均须在前置恢复后重放。

统一状态口径如下；严重级别与执行结果相互独立，不再用 `CRITICAL/WARNING/SUGGESTION` 代替“通过/失败/阻塞”：

- **通过**：当前 worktree 已有 fresh 真实证据满足该行预期；代码存在、静态检查或 stub 测试不能单独判通过。
- **失败**：已获得当前代码、容器、API、数据库或浏览器的可复现反例；修复代码存在但未 fresh 复测时仍记为“失败（待复测）”。
- **阻塞**：缺少本仓库无法自行合法制造的外部输入或授权；必须写明 owner、解除条件和解锁后的精确验收，不把内部缺陷记成外部阻塞。
- **待决**：证据已确定，但业务目标、部署拓扑或取舍尚未由责任人确认；不得提前写成实现要求。
- **已解决**：只有实现、定向回归、真实复读和清理全部闭合后才可使用；单次人工补偿、重启恢复或配置绕过不算解决。

逐项决策统一记录“业务目标 / 已确认原因 / 复用能力 / 推荐方案 / 备选与代价 / 决策 / owning change / 解锁验收”。访谈只询问仓库无法自行确定的决策；可由现有代码、合同或运行证据回答的内容直接写回，不重复向产品确认。

| 优先级 | 已确认事实 | 必须复用的现有能力 | 待确认的业务/部署决定 | 解锁后验收 |
|---|---|---|---|---|
| 1 | `ISSUE-48`：API Compose 固定 `CONTENT_API_EMBEDDED_WORKER=false`，但 real preflight 要求 API 内嵌 worker。 | 现有 Compose `content-worker` service、`Settings.CONTENT_API_EMBEDDED_WORKER` 与 lifespan preflight；不得另建第三套 worker。 | real preflight 的“worker 已启用”应接受独立 service，还是生产拓扑改为 API 内嵌 worker。 | real 配置完整时 API/worker 均可启动；缺任一前置仍 fail-closed。 |
| 2 | `ISSUE-49`：配置读取 `DAM_CONTRACT_PROBE_VERIFIED`，Compose 注入 `DAM_CONTRACT_PROBE_OK`。 | 既有 `Settings`、Compose env 透传和 contract probe guard；只保留一个规范变量名。 | 采用以代码为准的 `...VERIFIED`，或以部署既有名称为准并同步代码/文档。 | `docker compose config`、API 与 worker 读取同一值；false 时拒绝、true 时进入下一前置。 |
| 3 | `ISSUE-52`：当前运行环境允许无 token MCP 初始化。 | 既有 auth settings、MCP streamable endpoint 与 JSON-RPC 2.0 handler；不另写 MCP server。 | 生产联合 Gate 是否一律 token-required，以及 token 的既有 secret 注入/轮换责任方。 | 无 token `401`；合法 token 的 JSON-RPC 2.0 initialize `200`。 |
| 4 | `ISSUE-50/51`：real job 仍可走 legacy confirm/reject，内容工坊也未按 integration status 呈现 real 状态机。 | 既有 `PublishingService`、C-01 callback、`publish/dam-integration-status`、`contentApi` 与发布中心/内容工坊组件。 | legacy endpoint 对 `dam_real` 应返回何种稳定业务码/文案；real 审批过程由哪些状态可见、哪些动作可用。 | signed C-01 是唯一 real 确认来源；刷新/失败/重复回调均与页面状态一致。 |
| 5 | `ISSUE-54`：Creation DELETE 未清理 simulation review；`ISSUE-53` 暴露手工短文触发昂贵 simulation。 | 既有 Creation delete service、simulation review 数据模型、TaskRun/Oransim 路径；不新建平行清理任务。 | review 的生命周期是否严格随 Creation 删除；手工 Creation 默认是否应触发 simulation、异步触发或需显式选择。 | DELETE 后所有子资源为 0；短文路径无非预期同步大 payload/成本。 |
| 6 | `ISSUE-55/56/57/58`：静态产物、card 规范、键盘反馈和 metadata 尚未收口。 | 既有 frontend Compose 生命周期、现有 card token/class、`contentApi` 页面与 Next metadata。 | 是否将视觉/metadata 作为本轮 Gate 前置，或随实现 change 的同一回归批次交付。 | 三浏览器刷新、移动端和键盘路径的真实复测。 |

后续提问按上表顺序逐项收敛；在答案未确认前，文档只记录“待决”，不把任一候选方向升级为需求或实现任务。

### K.1 已确认决策

| ISSUE | 业务目标 | 已确认原因 | 复用能力 | 决策与代价 | owning change | 解锁验收 |
|---|---|---|---|---|---|---|
| `ISSUE-48` | real 模式必须有可执行 TaskRun 的 worker，同时保持 API 请求服务与后台任务可独立扩缩容、重启和隔离故障。 | 当前 `content-worker` 已直接运行既有 `task_worker_loop`；API 与 worker 共享 `content_worker_profiles` readiness volume。`CONTENT_API_EMBEDDED_WORKER` 只能说明 API 进程是否内嵌 worker，不能代表部署中没有 worker。 | 现有 `content-worker` service、`task_worker_loop`、共享 readiness file、TaskRun claim/retry/stale recovery；不增加第三套 worker 或第二任务队列。 | **采用独立 Worker**：API 保持 embedded worker=false；real preflight/提交门禁改为识别独立 worker 的新鲜 readiness。代价是必须校验 heartbeat 时间、worker instance 与陈旧文件，且处理 API/worker 启动顺序；未就绪时拒绝 real 提交，不回退 compat。 | `implement-content-side-dam-integration` | Compose 仅启动 API 时 real 提交被稳定拒绝；独立 worker readiness 新鲜时 API/worker 可用且 real 进入下一前置；停止 worker 或制造陈旧 readiness 后再次拒绝；不得出现重复 TaskRun 执行。 |
| `ISSUE-49` | 部署、应用与测试只使用一个 contract probe 事实字段，false/缺失时 fail-closed。 | `Settings`、应用 `.env.example`、guard 和三组定向测试均使用 `DAM_CONTRACT_PROBE_VERIFIED`；仅 Docker `.env.example` 与 Compose 两处使用 `DAM_CONTRACT_PROBE_OK`。该差异是配置漂移，不是业务选择。 | 既有 Pydantic Settings、Compose env 透传、contract adapter preflight 和现有测试；不引入别名或双读兼容。 | **规范名固定为 `DAM_CONTRACT_PROBE_VERIFIED`**：同步 Docker 示例与 API/worker env；删除 `...OK`，避免宽松别名长期并存。 | `implement-content-side-dam-integration` | `docker compose config`、API 和 worker 只出现规范名；缺失/false 均拒绝 real，true 只解除 probe 这一项且仍继续检查 binding、HMAC、worker 等前置。 |
| `ISSUE-52` | 生产 MCP 只能由可撤销、可审计的调用方访问，同时保留明确的本地 bootstrap 能力。 | 现有 `_mcp_token_check` 已支持 MCP token 哈希校验、`401`、使用时间回写；管理员 Settings 已有 token 创建/列表/删除。Compose 默认 `ALLOW_OPEN_ACCESS=false`，当前无 token 可访问是运行环境偏离生产默认，不是缺少认证实现。 | 现有 `McpToken`、Settings MCP token 页面/API、Bearer 校验和 `last_used_at`；不新增静态 MCP secret、第二 token 表或第二认证中间件。 | **生产一律 token-required**：`ALLOW_OPEN_ACCESS=false` 且至少配置一个由现有管理员入口签发的 token；open-access 仅允许显式非生产 bootstrap。token 的签发、轮换和撤销归现有 Content 管理员流程。 | `implement-content-side-dam-integration` | 无 token/无效 token 的 Streamable HTTP 与 SSE 均 `401`；有效 token initialize `200` 并更新 `last_used_at`；撤销后旧 token 立即 `401`；响应与日志不泄露 token。 |
| `ISSUE-50` | real 审批必须只有一个可信终态来源，Content 用户不能绕过跨域签名回调改变结果；compat 继续保留原审核动作。 | `payload_snapshot.review_mode=dam_real` 已能稳定区分任务；C-01 receiver 已实现 HMAC/nonce/event receipt。缺口只在 legacy `confirm_job/reject_job` 未读取该事实。 | 现有 `PublishingService`、legacy endpoint、`ConflictError`→HTTP `409` 映射、C-01 receiver 与 immutable snapshot；不新增审批 endpoint 或第二状态机。 | **`dam_real` 的 legacy confirm/reject 固定拒绝 `409`**，返回用户可理解且不暴露内部合同的稳定业务 detail；`compat` 行为不变。signed C-01 是 real confirmed/rejected 的唯一入口。 | `implement-content-side-dam-integration` | real job 两个 legacy action 均 `409` 且数据库不变；compat delivered job 仍可确认/拒绝；有效、重复、乱序和无效签名 C-01 分别满足单调状态/replay/拒绝语义。 |
| `ISSUE-51` | 操作者必须知道内容当前处于提交、审核中、通过、驳回或失败，不得把 real 排队误报为“已审核待发送”。 | change 的 task 8.4 与 design 已明确展示 queued/sending/delivered/pending/confirmed/rejected/failed，并要求使用业务文案；工坊缺口是未消费已有 integration status，而不是缺少新状态模型。 | 现有 `publish/dam-integration-status`、`publishApi`/`contentApi`、审核队列和发布状态组件；不新增页面、client 或平行轮询层。 | **由 integration status 驱动工坊分支**：compat 保留现有兼容文案；real 未就绪时禁用新提交并说明阻塞，提交后只展示“已提交审核/审核中/已通过/已驳回/提交失败”等业务状态，隐藏本地 confirm/reject。 | `implement-content-side-dam-integration` | compat 文案和动作无回归；real 各状态 API/刷新/DOM 一致，未就绪与失败不模拟成功；页面请求仅经既有 API helper，且不泄露 acronym、remote ID、HMAC、nonce 或内部 stage。 |
| `ISSUE-53` | 普通内容保存应快速、成本可解释；需要自动预测的生成链仍能在结果产生后进入既有 ROI/排序流程。 | 公共 Creation POST 当前对 `manual/script_writer/content_studio` 同步运行仿真；但脚本批次服务已经单独 enqueue `predict.oransim`，策略仿真页也已有显式选择与评审入口。统一同步触发既放大响应，也可能让脚本链重复执行。 | 现有策略仿真页面、`strategySimulationsApi`、review POST/GET、`StrategySimulationReview`、`predict.oransim` TaskRun、内容页 prediction status；不新增页面、API client、队列或预测表。 | **按来源分流**：`manual/content_studio` 保存后状态为“未仿真”，仅由现有策略仿真页显式创建 pending review 并异步排队；`script_writer` 批次保留现有自动异步预测。现有同步 review 执行拆到 worker，页面复用 GET 轮询 `pending/running/completed/failed`。 | `content-full-surface-real-replay-acceptance`；实现任务应增补到最接近的现有 Content workshop/simulation change，不创建新 change。 | 手工/普通工坊保存不创建 review/TaskRun、不含大 prediction；点击“开始仿真”后只创建一组 review+TaskRun 并最终复读；脚本批次仍自动排队且无重复任务；失败可显式重试，刷新状态一致。 |

`ISSUE-53` 后续候选（**非本轮需求**）：所有 eligible Creation 保存后原子创建 review+TaskRun 的“全部自动异步”模式。只有在业务确认愿意为每条手工草稿承担自动仿真成本，并补齐容量、预算、幂等与删除策略后，才可在既有 change 中升级；当前不得据此修改手工/普通工坊的触发语义。

### K.2 已确认数据生命周期

| ISSUE | 业务目标 | 已确认原因 | 复用能力 | 决策与代价 | owning change | 解锁验收 |
|---|---|---|---|---|---|---|
| `ISSUE-54` | 用户删除 Creation 后，产品数据、后台任务和仿真子资源必须形成单一、可解释的生命周期，不留下可被误计入排序或学习的孤儿。 | `CreationService.delete` 已在同一事务删除 TaskRun、PublishingJob 与 Creation；`StrategySimulationReview` 未建立 FK，也未纳入该清理。系统已有 `ContentAuditRecord` 承担脱敏审计，review 中的完整 Oransim 请求/响应不是独立审计账本。 | 现有 `CreationService.delete`、`StrategySimulationReview`、TaskRun、ContentAuditRecord 与公开 DELETE；不引入软删除、第二清理任务或平行审计表。 | **review 作为 Creation 子资源删除**：服务事务先按 `creation_id` 删除 review，并按 `entity_type=creation + entity_id` 精确删除 TaskRun，再删除其余子资源与 Creation；数据库约束/迁移用于兜底并先扫描历史孤儿。只保留现有脱敏删除审计。 | `content-full-surface-real-replay-acceptance`；实现任务增补到现有 Creation lifecycle/acceptance change。 | 创建带 review/TaskRun 的 fixture 后 DELETE `204`；Creation、review、相关 TaskRun/API/UI 均为 0/404；不误删相同 UUID 但不同 entity_type 的任务；重复删除遵循现有 404；无需人工 DB 补偿。 |

### K.3 已确认前端 Gate 分级

| ISSUE | Gate 级别 | 已确认原因与复用方案 | owning change | 解锁验收 |
|---|---|---|---|---|
| `ISSUE-55` | **阻断生产联合 Gate** | 当前 bind mount 让宿主 `.next` 与长驻 `next start` 共享可变产物。复用现有 Node/PNPM/Compose 构建链，将 `/app/.next` 隔离为 Compose-scoped 产物边界，构建完成后才启动；frontend healthcheck 同时复读 HTML 引用的 `_next/static` chunk，Nginx 只依赖 healthy frontend。不新建第二前端服务。 | `content-full-surface-real-replay-acceptance` | 冷启动、重启、宿主另行 build、三浏览器强制刷新均无 chunk 404；HTML 与 build ID/chunk 一致，登录点击真实发出 signin。 |
| `ISSUE-57` | **阻断生产联合 Gate** | 新增动作优先复用现有 `Button`/`buttonVariants` 的 focus-visible、active、disabled 能力；选择卡必须使用原生 button 语义和可见选中态，不另写交互组件。 | `implement-content-side-dam-integration` | 仅键盘即可加入/选择成片和引用素材；Tab 顺序、focus-visible、Enter/Space、active、disabled、错误恢复均可见且三浏览器通过。 |
| `ISSUE-56` | 同批交付，**不单独阻断** real 联调 | 来源素材 card 直接复用仓库规定的 `bg-white rounded-xl border border-slate-200 shadow-sm` 与现有 Asset card/drawer，不建立 DAM 专属视觉体系。 | `implement-content-side-dam-integration` | desktop/mobile 截图与静态规范断言通过；功能、loading/empty/error/denied 状态无回归。 |
| `ISSUE-58` | 同批交付，**不单独阻断** real 联调 | 产品名由 API/OpenAPI/MCP 的现有品牌事实统一为“钱言AI”；复用 Next metadata，根模板为 `%s | 钱言AI`，登录、内容工坊和发布中心提供业务路由标题，不以 DOM effect 建第二套标题状态。 | `content-full-surface-real-replay-acceptance` | `/login`、`/content`、`/content/publish` 首次 SSR、刷新和客户端跳转标题正确，不再出现 `Create Next App`。 |

### K.4 外部阻塞的当前裁决

DAM 域当前未完成，因此不创建或导入假定存在的 DAM identity，不制造 remote ID、回调、成片、素材 availability 或跨租户成功。以下状态不是待产品选择，而是当前联合环境事实：

| Blocker / Gate | 当前结果 | 可继续完成的 Content 范围 | 禁止宣称 | 解除条件 |
|---|---|---|---|---|
| `[B-DAM]` | **阻塞** | ISSUE-48~58 的 Content-owned 修复；冻结 fixture、HMAC 向量、strict client/receiver/provider 单测；compat 真实浏览器回归。 | D-01～D-08/C-01～C-04 真实流量、真实 callback、真实素材/成片通过。 | DAM 域交付 strict OpenAPI、可访问 provider/base URL、D/C 双向实现和可清理测试租户。 |
| `[B-ID-DATA]` | **阻塞** | strict manifest parser、dry-run/apply、原子性、审计与确定性 fixture 测试。 | 两个 verified DAM Actor/Workspace binding、真实跨租户允许/拒绝。 | DAM identity source 可用后，由其 owner 提供两个真实 binding 行 与授权 global-admin actor；不得由 Content 猜 UUID。 |
| `[B-SECRET]` | **阻塞** | 本地固定向量、缺 key/错误 key/previous key 的确定性拒绝测试。 | 生产 secret-store 注入、真实轮换窗口或真实签名告警通过。 | 双域运维在目标环境注入不同 current/previous key，并完成轮换、过期 key 与脱敏告警复读。 |
| G3～G5 / `[J]` | **阻塞** | Content implementation readiness、compat 回归、real fail-closed 和 handoff 文档。 | real 三链路、双 Workspace 浏览器、canary、rollback 或生产签署。 | 上述外部 blocker 全部解除，两域独立 Gate 通过后，以真实 cookie 和 acceptance-disposable 联合数据 fresh 重放。 |

### K.5 可观测性交付边界

| 范围 | 当前决策 | 必须复用 | 本轮完成条件 | 阻塞条件 |
|---|---|---|---|---|
| Content-owned 安全事件 | **本轮补齐** | 现有 Python logger、DAM contract adapter、receipt/binding/TaskRun 状态和 Workspace hash helper；不新增指标数据库或第二审计表。 | D/C operation、contract version、Workspace hash、result、latency、retry classification，以及 replay/signature/cross-tenant/drift/backlog 事件使用统一结构化字段；测试验证字段、脱敏、级别和失败分支，不输出 UUID、secret、nonce 原文或 payload。 | 无；属于 Content 可独立完成能力。 |
| 真实告警规则与通知 | **阻塞** | 目标环境既有监控/日志平台；Content 只提供稳定事件，不在应用内自建阈值、通知或告警 UI。 | 配置 replay/signature/cross-tenant/drift/backlog 的规则、阈值、路由和通知接收方，并完成触发/恢复演练与脱敏复读。 | `[B-OBS]`：目标监控栈、owner、通知渠道和阈值尚未提供。 |

任务 8.8 的勾选口径必须拆分记录：Content-owned 结构化事件通过后只能标记该子项完成；`[B-OBS]` 未解除前，不得宣称生产告警或 observability Gate 已通过。

### K.6 前端 lint 所有权与 Gate 拆分

fresh `pnpm lint` 结果为 `9 errors / 18 warnings`：9 个 error 全部位于 `frontend/src/app/(dashboard)/dam/*`；Content 页面当前只有 warning。根据仓库域边界，Content 不修改 DAM-owned 页面，也不以忽略规则隐藏这些 error。

| Gate | 当前决策 | 通过条件 | 当前结果 |
|---|---|---|---|
| Content-owned frontend 子门禁 | **允许独立裁决** | 本 change 触及的 Content 页面/helper/static tests 为 0 error；全仓 typecheck 与 production build 通过；不存在第二 client、page-level fetch、inline mock、失败模拟成功或 ghost dependency。warning 必须逐条记录并按所属 change 收口。 | 待完成 9.3 的 fresh 定向 lint/typecheck/build 证据。 |
| 联合全仓 frontend Gate | **继续阻断** | `pnpm lint` 全仓 0 error，并完成 typecheck/build。 | `[B-DAM-UI]`：DAM audits/page/scripts/videos 共 9 个 `no-explicit-any` error；由 DAM frontend owner 解除。 |

9.3 应在既有 tasks 中拆成可独立勾选的 Content 子项和 `[B-DAM-UI]` 联合子项；Content 子项通过不得被表述为全仓 lint 通过，联合 Gate 也不得要求 Content 越界修 DAM 页面。

## L. 2026-07-31 Content-owned 修复 fresh supersession

本节只替代 J/K 对 ISSUE-48～58 的当前 Content-owned 结果；real DAM、真实 binding/secret、生产告警、DAM UI lint 和 G3～G5 仍按 K 节阻塞。当前子集统计为 `10 通过 / 0 失败 / 1 阻塞`；唯一阻塞项是 real-only 控件键盘联合证据，不是用 compat/stub 伪装的成功。

| ID / ISSUE | 代码存在 | 测试覆盖 | 当前真实结果 | 当前裁决 / owning change |
|---|---|---|---|---|
| DCI-REAL-06 / ISSUE-48 | 独立 `content-worker`、共享 freshness readiness、API embedded worker=false | readiness/real preflight 定向测试 | **通过**：fresh worker healthy，readiness 含唯一 worker instance；real 仍因缺外部前置 fail closed | `implement-content-side-dam-integration`；代码问题关闭，`[B-DAM]` 不变 |
| DCI-REAL-07 / ISSUE-49 | 仅 `DAM_CONTRACT_PROBE_VERIFIED` | 配置/Compose/static 回归 | **通过**：worker/API 环境存在规范变量，旧 `DAM_CONTRACT_PROBE_OK` 不存在 | 同上 |
| DCI-REAL-08/09 / ISSUE-50/51 | dam_real legacy confirm/reject=409；工坊复用 integration status | API/service/static 回归 | **通过**：compat 真实 cookie 显示兼容流程；real-only 状态未在无前置时伪造 | 同上；真实 C-01 仍 `[B-DAM]` |
| DCI-MCP-01 / ISSUE-52 | production 复用 McpToken/Bearer 并强制 token | `test_mcp_production_auth.py` | **通过（内部）**：无 token/撤销 token 401 回归通过 | 同上；不外推 DAM provider |
| WORK-05 / ISSUE-53 | manual/content_studio 显式异步，script_writer 单次自动异步 | 72 个 Creation/Strategy 定向用例 | **通过**：fresh create 均 `not_started` 且 review/TaskRun=0；失败尝试为 review `7fd6b0dd-1a9a-4598-bf68-9c6e2aa5cd13` / TaskRun `fc405491-c5e3-4e03-9b7b-9f63e69c3778`，显式重试为 review `7b741f81-7e37-4191-aefb-f891e711a4c0` / TaskRun `57f289e6-e2b0-4a00-8547-98a153e1dc86`；活动期重复 POST 返回同一重试 review，刷新为 completed | `fix-content-workshop-studio-replay-gaps` |
| WORK-06 / ISSUE-54 | CreationService 同事务精确删 review 与 `entity_type=creation` TaskRun | 删除、同 ID 异类型保护、历史 orphan 扫描 | **通过**：4 个公开 DELETE=204、GET=404，子记录 DB=0、UI 无标题；历史 1343/3 不变 | 同上；不安全的 DB cascade 未添加 |
| BROWSER-02 / ISSUE-55 | Compose-scoped `.next`、HTML→chunk health、Nginx healthy 依赖 | static/build/config + 当前容器 smoke | **通过**：冷启动/健康后重启/宿主 build 后 fresh Chromium 148、Firefox 150、WebKit 26.4 强刷；三引擎 login 13 个、受保护页 21 个当前 HTML 引用 chunk 全 200，signin 均 200，HTML ETag/build token 一致。显式 `compose restart` 在 frontend health 前出现短暂 502，healthy 后自行恢复且无 chunk 404，属于 readiness 窗口诊断而非产物不一致 | `content-full-surface-real-replay-acceptance`；ISSUE-55 关闭 |
| UI-01 / ISSUE-56 | 复用现有 card token、Button 与 Asset surface | 静态规范回归 | **通过（内部）**：Content 触及 lint 0 error，390×844 发布中心真实加载无功能回归 | `implement-content-side-dam-integration` |
| A11Y-01 / ISSUE-57 | 三控件复用 Button/buttonVariants，选择卡用原生 button 与 focus/active/selected/disabled | 静态语义回归 | **阻塞（真实键盘证据）**：compat 不渲染 real-only 控件；当前 in-app Browser 键盘注入对基线按钮也未派发 activation，不能据此判应用失败或通过 | 同上；`[B-DAM]` + 可用三浏览器键盘 harness 后重放 |
| SHELL-05 / ISSUE-58 | root `%s | 钱言AI`，Content 子 layout 继续传递模板，三路由 server metadata | static/type/build + HTML/browser | **通过**：SSR 为“登录/内容工坊/发布中心 | 钱言AI”；发布中心客户端进入及三次刷新一致，无 `Create Next App` | `content-full-surface-real-replay-acceptance` |

清理：run `acceptance-sim-final-1785464876340` 及前一 run 的 4 个 Creation 已全部公开 DELETE，逐 ID GET 404；最新 fixture Creation `2418a8cf-2a7d-4086-8e7d-20e8a2b6d276` 也已公开 DELETE 204、GET 404，对应 DB Creation/review/TaskRun=0，策略页 UI 为“当前范围暂无创作内容”。中途 Compose override 挂载偏差只切换到空开发卷，原 `content_pgdata` 未删除，已恢复并复读。

## M. 2026-07-31 Capability gate 与 Content 可用性增补

本节只增补现有矩阵，不新增 SPEC。外部能力按 `review_submission_enabled`、`media_reference_enabled`、`finished_video_enabled` 和现有发送/草稿 readiness 分项验收。状态关闭或读取失败时，结果必须记录为“相关控件 disabled/hidden + 稳定原因 + 相关请求为 0”；不得把能力关闭显示成普通空态。相同批次必须复读一条未受影响的 Content 本地路由/写操作（含分页、刷新、删除），证明不存在全局锁。

| ID | 路由/组件 | 逐项动作 | 真实断言 | 结果/owner |
|---|---|---|---|---|
| CAP-GATE-01 | `/content` 发布前确认 | 分别注入/读取 compat、real 未就绪、状态读取失败和 granular review disabled；观察提交审核控件并继续操作 Creation/本地内容 | 仅审核提交控件禁用并显示原因；本地 Creation 列表、分页、刷新、删除仍真实工作；失败时无 review/job 写入 | Content-owned；与 `ISSUE-51`/`implement-content-side-dam-integration` 关联 |
| CAP-GATE-02 | `/content/publish` 成片/来源素材区 | `finished_video_enabled=false`、`media_reference_enabled=false` 或读取失败；观察成片/素材控件，再刷新发布历史和本地账本 | 仅对应区块隐藏或 disabled 并说明原因；不显示“暂无数据”冒充开启；jobs/history、筛选、分页、刷新仍可用 | Content-owned；与 `ISSUE-56`/`PUBLISH-01~04` 关联 |
| CAP-GATE-03 | Content 非 DAM 路由 | 在外部能力关闭时访问 Offer、品牌、知识、KOL、Creation CRUD、创作工具、策略仿真、报告 | 页面请求仍经 `contentApi`，输入/保存/分页/刷新/删除真实完成；不存在全局“DAM unavailable”拦截 | Content-owned；本地能力回归 |
| CAP-GATE-04 | 外部缺口裁决 | 缺 provider/identity/secret/真实流量/环境时复读日志、矩阵和报告 | 统一标记 `[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]` 或联合 Gate blocker；不写代码失败，不用 stub/compat/模拟成功替代 | 联合 Gate；owner/解除条件见 K.4/K.5 |

当前裁决：`3 通过（Content 内部） / 0 失败 / 1 阻塞（联合外部）`。

- `CAP-GATE-01`：前端 static 9/9 覆盖 `review_submission_enabled` 与状态读取失败；后端 status 定向回归证明 compat 仅开放审核、real preflight 失败时三个 operation gate 全部 fail-closed。当前 compat 真实 cookie 页面继续可操作 Creation，不将 compat 外推为 real。
- `CAP-GATE-02`：static 回归证明成片/来源素材分别消费 `finished_video_enabled`/`media_reference_enabled` 并显示稳定原因；当前 cookie 读取 status `200`（compat、review=true、media=false、finished=false），发布账本 `GET /publish/jobs` 为 `200`、发布历史可切换。real-only UI 仍随 `[B-DAM]` 阻塞，不伪造素材/成片。
- `CAP-GATE-03`：同一外部能力关闭环境中，`/content` 可用；策略仿真通过真实点击、API/DB/UI/刷新/删除闭环，证明未形成全局 DAM 锁。
- `CAP-GATE-04`：当前仍为联合阻塞；owner 与解除条件保持 K.4/K.5，不计 Content 代码失败。

## N. 2026-07-31 严苛真实用户 fresh 逐条复放

本节只记录本次 fresh 命令和新证据，不沿用此前通过结论，也不重算旧的 80 ID 总表。不同命令存在串行中断后的定向续跑，所以下表统计按命令逐条列出，禁止跨行相加。`跳过/未运行/worker 未退出` 均不计通过。

| 测试记录 | 路由 / 矩阵 ID | fresh 结果 | 精确事实、失败与清理 | owning change |
|---|---|---|---|---|
| R-20260731-01 | 13 个 Content 侧栏路由；SHELL-04 / BROWSER-01 / MOBILE-02 | **13 通过 / 0 失败** | Chromium 真实 cookie；逐页点击、390×800、退场页、BrandKit/KOL CRUD、Creation、Assistant/SSE 与 Topic/Article/Script/Image 慢链；本行只证明 Chromium 当前子集。 | `content-full-surface-real-replay-acceptance` |
| R-20260731-02 | BROWSER-01 / PAGING-01 / CONCUR-01 / RBAC-01 / HIST-01 / MOBILE-02 | **非终局** | Chromium 可裁决 7 通过/2 登录超时；Firefox 9 条均在 `browserContext.newPage` runtime 崩溃；WebKit 形成一条完整写入/清理证据后 worker 未在 300 秒退出。不得复用旧三浏览器 3/3。ISSUE-59。 | `content-full-surface-real-replay-acceptance`（harness/runtime） |
| R-20260731-03 | AUTH、设置、Offer/Brand/Knowledge/KOL/Reports/Assistant、退场页、PUBLISH 手工链 | **25 通过 / 1 fixture 前置失败 / 3 未运行** | 真实登录、错误密码、退出、设置 API/日志/版本与 Oransim/飞书不可用均按真实响应；发布手工链首次因缺 `ACCEPTANCE_FIXTURE_JOB_ID` 未执行，随后使用合法 factory 重放。 | `content-full-surface-real-replay-acceptance` |
| R-20260731-04 | PUBLISH-05/06/07、MOBILE-02、ASSIST-01 | **5 通过 / 0 失败** | factory run `acceptance-fresh-1785491700000`：Offer `85108a3b-6f05-4508-a9d9-36348a698bad`、Creation `fc558beb-0163-4efc-94ab-7717a9fa2430`、Job `76d47bb0-8149-4a8a-b9ae-03e472c27602`、Review `d4f40032-b66e-4ffa-9f38-9aca2534d319`、Thread `33d2da9e-dd58-4860-863b-ee17fd42d7de`、Memory `2b848859-03a3-4368-8595-8d11f770c521`；factory residual 7→0，公开 GET 全 404。 | `fix-content-publish-acceptance-fixture-gaps` |
| R-20260731-05a | REPORT-02 | **通过** | 组合用例在进入策略仿真页前已完成正成本 metrics、报告行复读、Strategy Unit POST 201、跳转 Offer 策略 Tab 和 DOM 复读；后续 SIM 定位失败不得反向覆盖本项。 | `fix-content-publish-acceptance-fixture-gaps` |
| R-20260731-05b | SIM-02 | **测试断言及夹具前置过期，产品动作存在** | 当前实现及 task 11.3 使用状态感知“开始仿真 / 仿真进行中 / 重新评审”；旧断言硬编码“刷新评审”，且 factory 仍预置无 TaskRun 的 `pending` review，导致正确 UI 永久显示并禁用“仿真进行中”。按用户确认保留产品命名，夹具改为终态可重试前置，并只把公开 API 新建 review/TaskRun 的运行结果计为成功。ISSUE-60。 | `fix-content-workshop-studio-replay-gaps` |
| R-20260731-06 | OFFER-02 | **产品原子性缺口** | “创建并写入知识库”当前由浏览器先 POST Offer、再 POST Knowledge batch；`POST /offers` 已独立 commit，客户端补偿无法覆盖断网/进程退出。一次 30 秒响应观察超时只作为症状，不单独证明根因。Offer `85f6d31b-5a12-40ba-ba5b-c42baae5c463` 已公开 DELETE 204、GET 404、DB=0。ISSUE-62。 | `fix-content-workshop-studio-replay-gaps` |
| R-20260731-07 | KOL-01/02 | **最终通过但 flaky** | 首次创建 `acceptancekolui-1785495678871` 后页面仍为“共 0 条”，15 秒内不见新行；同命令 retry 通过。首次失败必须保留，ISSUE-61。 | `fix-content-workshop-studio-replay-gaps` |
| R-20260731-08 | WORK-03 | **产品文案契约失败；测试需放宽整句耦合** | 两次 submit 均为 201，但 compat UI 显示“兼容审核已完成”而非 canonical “已审核待发送”。产品必须恢复目标状态；测试改为断言关键业务状态、channel-free job 与无 DAM 调用，不绑死无关整句。最新 batch/Creation/Job 已精确清理。ISSUE-63。 | `implement-content-side-dam-integration` + `content-full-surface-real-replay-acceptance` |
| R-20260731-09 | SHELL-04 | **问题未定因；暂不改产品** | 首轮连续导航回 `/content` 时伴随数据读取超时；13 路由整批 13/13 和随后独立用例 1/1 均通过。未取得失败请求/status 前只补诊断，不修改 Dashboard shell。ISSUE-64。 | `content-full-surface-real-replay-acceptance` |
| R-20260731-10 | Creation 删除、Offer Memory/Strategy、Settings Channel、Publish confirm/reject、Reports filter/save | **5 通过 / 3 前置跳过** | 显式 `ACCEPTANCE_BASE_URL=http://127.0.0.1:18081`；尾段 8 条逐一运行，5 通过，3 条因当前 seed/channel 前置不满足跳过；跳过不计通过。`178549` 前缀在 Offer/Knowledge/KOL/Creation/Job/Review/Assistant/Memory/Strategy/Channel/TaskRun 只读审计均为 0。 | 各既有 owning change |
| R-20260731-11 | CAP-GATE-01～04 | **3 Content 内部通过 / 1 联合阻塞** | Chromium 148、signin 200、status 200：`compat/ready=true/review=true/media=false/finished=false`；本地 jobs 200、发布历史和 `/content` 可用。compat 不渲染 real-only 素材/成片区，不记 real 成功；CAP-GATE-04 继续 `[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]`。 | `implement-content-side-dam-integration` |
| R-20260731-12 | REPORT-02、SIM-02、OFFER-02、WORK-03、KOL-01/02、SHELL-04 | **7 通过 / 0 失败 / 0 阻塞（本组）** | 真实 cookie 与当前容器：REPORT/SIM official fixture 2/2；SIM 新 review `ff0dfc1a-7552-4cc1-9e3e-698d29c09cf3`、TaskRun `4ed1cb4a-57d8-48fd-b284-28cd837521ef` completed，公开 DELETE Creation 204、GET 404、UI 1→0、DB Creation/review/TaskRun=0；OFFER 单请求 201、22 Knowledge、同 payload retry `duplicate=true` 且 1/22/1，清理后全 0；WORK 定向浏览器 1/1；KOL 保存后即时列表一致并清理；SHELL 三引擎 39/39 路由 200。 | `fix-content-workshop-studio-replay-gaps` + `implement-content-side-dam-integration` + `content-full-surface-real-replay-acceptance` |
| R-20260731-13 | STUDIO-05 / BROWSER-01 | **0 通过 / 1 失败** | 三引擎路由可达不等于资源完整：Asset `671f870f-d996-4f5d-be0b-692d059824e1`、`f6774e31-1c78-4415-a5c0-112e2864da47` detail 200，但 `/file` 与 `/thumbnail` 404；Chromium/WebKit console 共现，Firefox 公开 API 复读 404。ISSUE-65；本轮不删除历史对象、不修改产品。 | `fix-content-workshop-studio-replay-gaps`（Asset/file lifecycle） |

契约确认并完成最小修改后的 fresh 裁决：稳定组 `REPORT-02/SIM-02/OFFER-02/WORK-03` 为 4/4 通过，flaky 复放组 `KOL-01/02/SHELL-04` 为 3/3 当前通过；`SIM-02` 的产品动作从未缺失，修正的是旧断言与孤儿 pending fixture；`OFFER-02`、`WORK-03`、`KOL-01/02` 已按既有能力最小收口，Dashboard shell 未因未定因症状修改。另有本轮新发现 `ISSUE-65` 一项失败和 `CAP-GATE-04` real DAM 联合阻塞；未运行与外部前置仍不计通过。

## O. 2026-07-31 ISSUE-65 Asset 文件可用性 supersession

本节只 supersede `R-20260731-13 / ISSUE-65` 的当前失败，不删除旧复现。当前目标统计为 `STUDIO-05/BROWSER-01：2 通过 / 0 失败 / 0 阻塞`；DAM capability gate 仍为 `3 Content 内部通过 / 0 失败 / 1 联合外部阻塞`。

| 测试记录 | 路由 / 矩阵 ID | fresh 结果 | 精确事实、失败与清理 | owning change |
|---|---|---|---|---|
| R-20260731-14 | `/content/image`；STUDIO-05 / BROWSER-01 / ISSUE-65 | **三浏览器 3/3 通过** | 根因为 `delete_image_job` 删除 shared `/uploads/` 文件但保留 generated Asset 元数据，形成 `done/ready → missing storage`。当前 Asset detail 对两个只读历史 ID 均为 200 + `availability=unavailable` + `preview_availability=unavailable`；Chromium/Firefox/WebKit 页面显示“历史文件不可用”，相关按钮 disabled，刷新一致，两个历史 ID 的 file/thumbnail 请求为 0。 | `fix-content-workshop-studio-replay-gaps`；Asset 读取投影 + 文件所有权最小修复 |
| R-20260731-14-regression | Asset 四态 / refresh | **6/6 通过** | 正常=`available/available`，仅缩略图缺失=`available/fallback` 且 thumbnail 端点单次回退原文件，原文件缺失=`unavailable`，双缺失=`unavailable/unavailable`；ImageJob 删除分别覆盖 Asset-owned 保留与 job-owned 清理。没有迁表、回填、假文件或历史数据修改。 | 同上 |
| R-20260731-14-cleanup | acceptance-disposable fixture | **通过** | 最新三引擎 Asset `6753da90-ca7d-4ca8-adfb-7b5f23ae23c3`、`4b0fdf27-b678-4074-b370-64c87ea28632`、`4ac9c1bd-d4d5-4faf-b8db-8fd14d0f0d99` 均公开 upload 201、DELETE 204、GET 404、UI 消失；连同首轮三 ID 的 PostgreSQL Asset/TaskRun 为 `0/0`，卷内无 `acceptance-issue65` 文件。 | `content-full-surface-real-replay-acceptance` |
| CAP-GATE-04 | real DAM 联合能力 | **阻塞不变** | 当前真实 cookie 为 compat：review=true、media=false、finished=false；Assets/Offers 仍 200，外部 gate 只关闭相关控件。`[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]` 未解除，不以本次 Asset 修复或 compat/stub 冒充 real。 | 联合 Gate |

## P. 2026-08-24 canonical real replay supersession

本节只新增本轮真实浏览器重放，不覆盖历史结论。登录使用 `scripts/golden-acceptance.ps1` 注入的 Golden Seed Cookie；禁止真实外发、发布和 DAM 审批。每项按“真实点击/输入 → API/DB 复读 → 刷新 → 失败/重试 → 精确 DELETE → GET 404”执行。三浏览器逐页即时证据在 `artifacts/browser-replay/20260824-canonical/temp-*.jsonl`，每项唯一 canonical 记录在 `artifacts/browser-replay/20260824-canonical/page-log.dedup.jsonl`。

| 检查项 | 真实动作 | 断言与清理 | 本轮结果 |
| --- | --- | --- | --- |
| A11Y-01 / UI-01 | 发布中心点击来源素材、成片、素材引用控件，检查 focus/active 与 card token | real-only 不可达时不得伪造成功；无外部对象 | A11Y 阻塞；UI 失败 |
| AI-SCENE-01 / ASSET-AI-01 | Settings 保存 scene 后执行 AI 动作；Offer 素材上传、刷新、失败重试 | scene 命中所选模型；Asset 到 terminal 或可解释失败；原配置/Offer/Asset/TaskRun DELETE/404 | AI-SCENE 失败（runtime log_match=false）；ASSET-AI 失败（长期 pending） |
| ASSIST-03 / CONCUR-01 | Assistant 线程点击、双击发送、停止、刷新、删除 | 至多一个流；线程/消息 DELETE/404 | ASSIST verified；CONCUR tested |
| BOUND-04 / BOUND-05 / CAP-GATE-04 | 停用探针、能力门禁、发布页 real-only 控件 | disabled/hidden + 稳定原因；不写外部对象 | BOUND tested；CAP-GATE blocked |
| BRAND-02~05 | BrandKit 详情点击、保存、刷新、失败重试 | 版本/颜色/字体/Logo/语气建议读回；BrandKit DELETE/404 | BRAND-02~04 failed（BrandKit POST 409，详情未进入）；BRAND-05 failed（voice suggestion 90 polls 仍 pending） |
| BROWSER-01 / ENV-02 | Chromium、Firefox、WebKit 登录，依次点击 Content/Publish/Settings/Reports/Strategy/Studio | Cookie、健康、刷新和错误态一致；disposable IDs DELETE/404 | verified；WebKit 首轮拒连后重跑通过 |
| DCI-MCP-01/02 | `/mcp` 无 token 负向探针与 JSON-RPC initialize | 无 token 应 401；initialize 应 2.0；无外部对象 | 当前 HTTP 404：两项均 failed（MCP route 未在 18081 暴露） |
| KNOW-03 / KOL-02/04 | Knowledge 搜索/刷新/删除；KOL 创建、分页、重复保存 | 服务端过滤、唯一约束、DELETE/404 | KNOW/KOL-02 verified；KOL-04 tested |
| OFFER-02/06/10 | Offer 新建、详情、关联、翻页、刷新、删除 | CRUD 读回；不得固定截断；Offer DELETE/404 | OFFER-02 verified；OFFER-06 tested；OFFER-10 failed（page_size=100） |
| PAGING-01 / WORK-04~06 | 创建 11 条 Creation，翻页/搜索/刷新，逐条删除 | total/page/DOM 一致；子资源清零、GET 404 | 全部 verified |
| PUBLISH-06/07 | 发布历史/表现/证据抽屉点击、刷新；发布前失败重试 | 只读账本可复读；禁止外发 | PUBLISH-06 tested；PUBLISH-07 blocked |
| REPORT-02 / SET-02~04/09/10 | Reports、Settings 各分区点击、刷新、错误态复读 | 页面/API 状态一致、无敏感字段 | REPORT failed（等待文案缺口）；Settings tested |
| SIM-02 / STUDIO-02~04 | 选上下文、输入、点击生成/评分/重试/删除 | 真实终态或明确失败；Creation/Review/TaskRun/ImageJob DELETE/404 | 外部 Provider blocked |

四态汇总（39 项）：`verified=10`、`tested=11`、`failed=11`、`blocked=7`。
