# Content域 — API契约文档

## 2026-08-23 Provider 与审批最小业务模型

- 当前定位是“Content 内容业务 + Provider 能力消费方”。过渡期保留本地 Provider 调用，但 Provider catalog、密钥生命周期、配额、价格、成本和未来审批主事实应迁移至平台 AI 能力服务或 DAM/工作流系统。
- 全局管理员继续维护全局 Provider 配置和场景/profile；新增最小 Provider–Workspace 授权关系。一个 API Key 可授权多个 Workspace，也可为单一 Workspace 使用独立 Key；授权可逐条撤销，不使用全局共享开关。
- Workspace 管理员和普通用户不可管理 Provider、凭证或技术模型，只能消费当前产品允许的安全 available/unavailable 状态。Workspace 场景/profile 引用只由全局管理员写入。
- Content 不建设 Provider 人工审批、审批单、审批人、审批历史或内容审批中心。验证并启用是全局管理员操作；用户确认内容后直接进入“待发布”。
- Content 仅保留未来 DAM/工作流的送审、回调、状态投影接口；未配置外部审批时不得创建隐藏自审、伪造 approved 或伪造外部证据。
- Provider 密钥必须迁移至既有 现有 channel_secrets Fernet 封装/部署密钥边界；普通 DTO、日志、浏览器、TaskRun 和证据不得出现密钥。Content 只记录业务调用状态、幂等引用和外部 usage_ref，不返回价格、原始配额或成本。
- 本节覆盖下方 2026-08-09 Provider 设置段落中关于“无 Workspace 授权关系”“Workspace 可写 Provider 引用”和“Provider approved 作为独立审批事实”的表述；其余场景/接口复用规则继续有效。

## 2026-08-09 仿真 Provider 设置最新口径

- Provider 凭证只允许由全局管理员维护在全局 `llm_configs`；Workspace prediction settings 不得接受或返回 API key、secret base URL 或凭证对象。
- 全局默认场景使用 `model_scene_configs(scene_key="oransim_prediction", model_type="text_llm")`；Workspace 只能引用全局 active/approved Provider 与 model。有效值必须返回 `effective` 和 `source`（`workspace_override` / `global_default`）。
- 有效解析顺序为 Workspace override → global scene default → active global policy。引用不存在、被禁用、越权或不完整时返回稳定配置失败，不得静默选择另一个 Provider。
- `lightgbm_persona_accuracy` 的 Provider policy 固定为真实 LLM、8 Souls、非流式完整 JSON；全局服务参数为 `LLM_STREAM=0`、`SOUL_MAX_TOKENS=4096`、`SOUL_TEMPERATURE=0.7`，不属于 Workspace DTO。Oransim fallback 不修改，但 Content 任何 `mock`、`synthetic`、`fallback`、解析失败或部分 Soul 必须 fail-closed。
- 真实 Provider 运行合同允许已授权 Golden Seed Codex OpenAI-compatible 配置（`openai` / `gpt-5.6-terra`）或 DeepSeek `https://api.deepseek.com/v1` + `deepseek-v4-flash`；具体 endpoint/key 只来自全局私有凭证池，选定配置必须通过非流式 8-Soul probe 后才能标记 Provider ready。
- 权限固定为：platform global admin 管理全局凭证/场景默认；global admin 显式切换目标 Workspace 后管理该 Workspace 的安全 Provider/model 引用；workspace admin 与普通用户不可见、不可读、不可写。
- Workspace 可引用范围固定为全局 Provider 池中同时满足 `approved=true`、`active=true` 的配置；不新增 Workspace allowlist，未满足条件的引用必须稳定失败。

## 2026-08-07 `interactions` 一次性删除裁决

- 内容级指标只接受平台目录定义的原始分项和 `content_performance.content_engagement_rate`；报告 API 投影为 `engagement_rate`，前端通过中文指标字典展示。
- 顶层 `interactions` 从写入 DTO、存储 JSON、发布服务、报告 DTO、前端类型和 OpenAPI 快照一次性删除。历史值不得伪造拆分为点赞/评论/收藏/分享。
- 旧客户端继续提交 `interactions` 时返回稳定 422；不得静默忽略，也不保留长期只读兼容。
- 本节覆盖本文后续旧段落中“旧 ROI-only 请求继续兼容顶层计数”的表述；ROI 兼容仅保留 `revenue/conversions` 语义，不保留 `interactions`。

### 2026-08-07 Guest 分享整体删除裁决

- Guest Token、Guest Portal、`od_guest` Cookie 授权、访客写入 allowlist、相关路由/服务/模型和前端入口一次性删除；迁移任务清理 Guest 凭证与访问记录，存量 Cookie 失效并返回 401/清除。
- 本文后续端点表中的 `GET/POST/DELETE /auth/guest`（当前行 132–134）属于历史冲突，必须在实现同步时删除，不能解释为保留兼容 API。

### 2026-08-07 预测配置继承契约

- 全局默认：`GET/PATCH /api/v1/settings/prediction-defaults`。
- Workspace 覆盖：`GET/PATCH/DELETE /api/v1/workspaces/{workspace_id}/settings/prediction`；GET 必须返回 `effective` 与 `source`，其中 `source` 只能是 `workspace_override` 或 `global_default`；DELETE 恢复继承。
- 本段经 `refine-oransim-provider-settings` 更新：Workspace 继续复用既有 settings 记录，可额外保存安全的 `provider_config_id` 与 model reference；不得保存 API key、base URL secret、token、prompt、population、lifecycle、streaming、temperature 或 max-token。未知字段由 extra-forbid DTO 整体拒绝。
- 响应除业务 `effective/source/override` 外，返回安全的有效 Provider config/provider/model/source metadata；不返回 API key、base URL、token 或 credential payload。Provider 解析固定复用 `get_llm_config_for_scene()`，顺序为 Workspace override → `oransim_prediction/text_llm` global scene default → 无 scene 绑定时的 active global policy；显式失效、disabled、unapproved、deleted 引用稳定 fail-closed。
- 全局凭证/scene default 和两个 prediction settings 资源的读写、`effective/source` 查询及恢复继承均只允许 platform global admin；修改 Workspace override 还必须提供与路径匹配的显式 Workspace scope。`workspace_admin` 与普通用户无只读旁路。
- `prediction_profile` 仅允许 `lightgbm_fast`（默认）与 `lightgbm_persona_accuracy`；其他值返回 422，`detail.code=CONTENT_PREDICTION_PROFILE_UNSUPPORTED`，不能自动改写为默认值。存量 Legacy 值只做一次性迁移为 `lightgbm_fast`，不得形成新结果或自动回退。
- 旧 `GET/PUT /settings/oransim` 和 `GET /settings/oransim/env` 在切换期返回 410，`detail.code=CONTENT_ORANSIM_CONFIG_DEPRECATED`；待新 API、运行任务和前端完成双 Workspace 验收后再物理删除旧 schema、service 和 `system_settings[oransim]`。

### 内容指标管理员诊断

- `GET /api/v1/admin/diagnostics/content-metrics/{snapshot_id}` 是完整 `engagement_rate_context` 的唯一业务 API；仅 `super_admin` 可访问，并返回原始平台字段、分子/分母、`rate_key`、`rate_family`、`rule_version`、来源、币种、时区、归因窗口及不可用原因。
- 普通报告 API、报告缓存和前端不得增加 `include_context` 或等价参数。

### 生产 API 文档暴露边界

- 生产运行时必须关闭 `/docs`、`/redoc`、`/openapi.json`，生产镜像同时不得包含静态 OpenAPI 契约文件；开发/测试镜像可保留用于内部联调。
- 当前 FastAPI 默认文档配置和仓库静态 `openapi-schema.json` 仅是开发资产，不能作为生产可访问接口或产品承诺。

### 内容互动率 context 的可见性

- 普通报告 API 仅返回 `engagement_rate`、中文指标名称/口径及 `unavailable_reason`；不得返回英文技术字段或完整 `engagement_rate_context`。
- 完整 `engagement_rate_context`（分子、分母、规则键/族、规则版本、来源等）只允许受控管理员诊断接口读取；该接口不属于普通终端用户业务界面。

> 版本: v0.6 | 状态: ROI 校准 + Content 主链真实接线 + Phase G+ 草稿优先执行层与 DAM 协作口径 | 日期: 2026-07-04
>
> 完整 OpenAPI JSON 文件: `docs/Content/api-contracts/openapi-schema.json`
> 可用 Swagger UI 导入查看: `/docs`
>
> 当前运行路径: `/api/v1/*`
> `/api/v1/content/*` 为后续收敛目标，本阶段不迁移现有端点。

## 2026-07-18 设置安全回放契约

本节绑定 `fix-content-settings-security-replay-gaps`，只覆盖已证实的 `ISSUE-01/02/04/05/06/07/08/28` 与矩阵 `SET-01/02/03/06/07/10`、`SHELL-01`。普通用户响应必须使用安全投影：LLM 列表不得返回 `api_key`、尾部/preview 或 token-like URL 参数；`/publish/feishu-config` 只返回 `app_id`、凭证是否存在和启用状态；渠道只返回配置 presence 与脱敏健康状态，不返回 endpoint、auth/routing 原值或 raw detail；日志/版本不得返回 cookie、secret、用户/Workspace 原始标识、宿主命令或 executor/debug ref。

连接检查的业务结果优先于 HTTP 传输结果：HTTP 2xx 但 JSON `ok=false` 仍为失败；空凭证必须在生成 `Bearer` 请求头或数据库变更前以稳定 400 拒绝；上游 400/404/网络错误分别映射为可理解的未配置、失败或可重试状态。设置页不得因 `is_active=true` 推导 channel ready，也不得在飞书 400/404/空审批定义后保留可误提交表单。

设置 CRUD 验收只能使用 `acceptance-<run-id>-...` disposable fixture，通过现有 API/服务创建，按精确 ID 做保存、持久化复读、激活、失败校验、删除和最终 GET 清理证明；密钥只在进程内生成，不能进入请求摘要、日志、截图、OpenAPI 示例或文档。相关证据按固定顺序记录：真实请求 → 持久化 → API 复读 → 浏览器刷新 → 精确清理。
> 2026-07-18 第二轮全量验收的唯一当前基线：Content API `127.0.0.1:18001`、Nginx/同源前端 `127.0.0.1:18081`、PostgreSQL `127.0.0.1:55443`、Oransim `127.0.0.1:18003`。运行时与仓库 OpenAPI 均为 `215 paths / 274 schemas`，路径集合双向一致。`8001/55433/3005/8081` 等端口及 273 schemas 仅是历史快照，不得用于本轮通过判定；API 契约继续以 `/api/v1/*` 为准。
> 当前代码事实、目标口径与补差顺序见 [16-Content代码审计与补差收口方案.md](16-Content代码审计与补差收口方案.md)。
> 自动发布执行层与多平台改写总口径见 [2026-06-22-Content自动发布执行层与多平台改写总决策.md](../decisions/2026-06-22-Content自动发布执行层与多平台改写总决策.md)；平台边界速查见 [09-平台能力矩阵-生成分发回传.md](09-平台能力矩阵-生成分发回传.md)。
> 页面信息架构、用户可见命名与组件职责见 [2026-07-05-内容工坊与发布中心强分层和发布入口后置决策.md](../decisions/2026-07-05-内容工坊与发布中心强分层和发布入口后置决策.md) 与 [restructure-content-workshop-and-publish-center/frontend-spec.md](../../openspec/changes/restructure-content-workshop-and-publish-center/frontend-spec.md)。

## 2026-07-18 工作台回放修复契约

本节对应 `fix-content-workshop-studio-replay-gaps`，绑定 `ISSUE-09/10/12/13/14/15/16/17/18/19/20/21/22/27/28` 与 `WORK-03`、`OFFER-07`、`BRAND-04`、`KNOW-03`、`KOL-02`、`STUDIO-01~05`。

- `GET /apps/topic-studio/context-preview` 仍使用当前 `/api/v1/*` 路径；响应只返回 Offer/Strategy/Knowledge/Asset 安全摘要，以及 BrandKit/Memory 的 `available`、`resolved`、`count`、`status` 和适用 surface 的 `injected` 摘要。不得返回 brand voice、memory 原文、prompt、Provider task id 或凭证。
- BrandKit 的生成语义继续由 `ContextService.resolve_brand_voice()` 负责；Memory 继续由 `list_memories_for_offer(..., surface="script"|"image")` 和现有 prompt renderer 负责。预览缺失层必须显式为 `absent` 或 `not_applicable`，不能从上一次请求的状态回填。
- Topic Plan 的生成结果和历史读取必须按持久化 `topic_plan_id` 合并；不能按 title 猜测同一事实，也不能在两个区域各复制一份完整卡片。
- `POST /image-jobs/reference-upload` 返回的 `upload_id` 是一次性临时引用；通过 `DELETE /image-jobs/reference-upload?offer_id={offer_id}&upload_id={upload_id}` 精确删除，终态失败/取消/模式切换由同一清理协议处理，刷新后的未引用文件由 TTL 清理。该端点不得删除永久 `/assets` 数据。
- Right Codes 只作为现有 ImageProvider adapter 配置接入，提交调用 `POST /draw/v1/images/generations` 且固定 `async=true`，任务查询调用站点级 `GET /v1/tasks/{task_id}`，默认模型 `gpt-image-2` 可配置覆盖。提交、`submitted/running/completed/failed/timeout/invalid-result` 轮询和 URL/base64 规范化最终都写入现有 ImageGenerationJob/Asset 路径；官方 Images 完成响应允许省略 `status` 并直接返回非空 `data`。Provider 未 ready 时返回稳定中文阻塞，不创建假完成任务。真实 key 只从运行时 `RIGHT_CODES_IMAGE_API_KEY` 注入，禁止写入 `.env` 或普通 DTO。
- `extract-text`、Oransim unsupported platform、cover 空建议和 image provider 失败均返回稳定业务语义，同时保留真实 `Creation`/`TaskRun`/ImageJob failed 状态；前端只通过既有 `contentApi`/`frontend/src/lib/api/*` 消费，不新增请求层。

## 2026-07-18 发布/报告/仿真/助手 acceptance fixture 契约

本节绑定 `fix-content-publish-acceptance-fixture-gaps`，只覆盖已证实的 `ISSUE-23/24/25/26` 与 `PUBLISH-02`、`PUBLISH-05~07`、`REPORT-02`、`SIM-02`、`ASSIST-01~04`。

- 本 change 不新增生产 fixture endpoint，也不改变 OpenAPI 的生产能力面。验收 fixture 由既有 service/API 或受审计的 test/acceptance factory 建立，名称必须以 `acceptance-` 开始，并记录 Creation/Offer/PublishingJob/Review/Thread/Memory 的精确 ID。
- 发布回放只允许 Content-only 的本地草稿事实：底层 `ExternalExecutionRef` 可为 `local_draft_saved`，确认后由既有 `POST /api/v1/publishing-jobs/{id}/confirm-sent` 记录 `user_confirmed_sent` 和 actor/time；不得写入 remote ID、平台 `completed`、Provider `completed` 或真实发送事实。
- 手工累计指标继续使用 `PATCH /api/v1/publishing-jobs/{id}/metrics` 与 catalog 定义。零/未知成本可展示内容表现，但不满足 ROI 学习条件；顶层 `impressions`/`interactions` 仍只由 catalog mapping 派生。不得创建并行 metrics endpoint、TaskRun 或 DTO。
- 报告、仿真和助手仍分别复用 `GET /api/v1/reports/prediction-vs-actual`、`/api/v1/strategy-simulations/reviews`、`/api/v1/assistant/*`。每次写入必须限定于本次 fixture，刷新后按精确 ID 复读，删除/归档后再验证不存在；无合法前置事实时返回稳定空态/阻断。
- OpenAPI/DTO 检查只验证上述既有路径、字段和私密投影；fixture 的创建/清理工具不进入普通用户 capabilities，不向普通 DTO 暴露内部 remote/local key、raw evidence、actor ID 或数据库调试信息。

## Content 前端接线口径（2026-06-19）

- Content 主链继续复用本文件列出的现有 `/api/v1/*` 能力，不新增 `/api/v1/content/*`，不新增重复的 Offer 详情聚合 API。
- OpenAPI 漂移纪律：后端新增、废弃或调整端点后，必须同步 `docs/Content/api-contracts/openapi-schema.json`，再更新 `frontend/src/lib/api/*` 类型与页面接线；不得只改页面或只改服务实现。
- Offer 详情页以 `GET /offers/{id}/context` 为主数据源，按需并发调用 `GET /offers/{id}/coverage-review`、`GET /assets?scope_type=offer&scope_id={id}`、`GET /brandkits?scope_type=offer&scope_id={id}`、`GET /strategy-units?offer_id={id}`。
- `GET /assets/{id}/thumbnail` 是图片缩略图展示的统一入口；旧图片在后端会回退到原图，非图片无缩略图时返回 404，前端展示类型图标。
- `/content/knowledge` 只管理知识条目，使用 `knowledge` 与 `offers` 模块；`/content/assistant` 使用 `assistant` 模块。侧边栏与面包屑不得把二者混写。
- 页面可见命名固定为：`/content` = `内容工坊`，`/content/publish` = `发布中心`。相关前端实现不得再把当前页面口径写成 `发布管理`、`发布编排` 或 `发送队列`。
- `/api/v1/publish/*` 当前仅表示 Content 内部 review / dispatch 编排和通知渠道，不表示小红书 / 公众号 / 视频号等公域账号自动发布；这些平台的未来执行边界只在文档中预留，当前不在 OpenAPI 已实装端点内。
- `/api/v1/platform-accounts` 是 Workspace 平台账号独立资源；不得复用 `/api/v1/publish/channels` 或 `publishing_channels` 承载平台账号。
- `/api/v1/publishing-executors/*` 是后端控制面 API；前端产品入口仍是 `/content/publish`，不另起第二套发布工作台。
- `/api/v1/publish/jobs/{id}/dam-review` 与 `/api/v1/publish/callback` 保留未来 DAM 审核协作边界。当前兼容期不调用 DAM，内容工坊提交后在同一事务内显式进入“已审核待发送”；不得创建隐藏自审通道，也不得在 DAM 调用失败后静默转通过。未来启用 DAM 后，状态写入 `remote_refs.dam_review`，只有真实 `approved/rejected` 回调可更新审批状态。
- `/api/v1/platform-accounts/{id}/login`、`/api/v1/platform-accounts/{id}/verify` 只创建账号登录/验证 `TaskRun`；`login` 只准备远程浏览器入口或 browser profile 状态，`verify` 成功才更新 `last_verified_at`。
- `PATCH /api/v1/publishing-jobs/{id}/metrics` 是当前唯一真实 metrics 归一入口；未来自动回传也必须落到这一语义，不另起一套“平台实际表现”结构。
- 公域平台自动发布 Phase G 成功语义拆成两层：`draft_saved` 表示拿到稳定草稿 ID / 草稿 URL 并回写证据；`completed` 表示拿到公开 URL 或等价 article/note id。草稿保存不触发内容表现回传，只有公开完成后才允许 `sync-metrics`。
- reports、assistant、KOL 页面继续复用现有 `reports`、`assistant`、`kols` API helper，不新增平行请求层；无数据或上游不可用时展示业务空态。
- 图片/视频/素材二次打标能力继续按既有 `assets`、`image-jobs`、`videos` 接口边界记录；本轮只接真实已有能力，视频/数字人/TTS 不进入新增范围。
- 旧演示 ID（如 `offer_1`）不是合法 API 契约，不做后端别名或前端隐式映射；前端应展示 404 空态。
- 接口失败、空数据或上游 LLM 不可达时，前端只允许展示空态、错误说明和重试，不得写入前端假数据或模拟成功。

---

## 模块概览（运行端点以 OpenAPI 为准）

- 下表最后一列是**后续收敛目标路径**，只用于长期命名对照；当前运行与验收仍统一使用 `/api/v1/*`。

| # | 模块 | 端点数 | 后续收敛路径（未实施） |
|---|------|--------|-----------|
| 1 | auth | 11 | `/api/v1/content/auth/*` |
| 2 | merchants→workspaces | 4 | `/api/v1/content/workspaces/*` |
| 3 | offers | 12 | `/api/v1/content/offers/*` |
| 4 | brandkits | 20 | `/api/v1/content/brandkits/*` |
| 5 | knowledge | 7 | `/api/v1/content/knowledge/*` |
| 6 | strategy-units | 15 | `/api/v1/content/strategy-units/*` |
| 7 | topic-plans | 3 | `/api/v1/content/topic-plans/*` |
| 8 | creations | 15 | `/api/v1/content/creations/*` |
| 9 | ai | 8 | `/api/v1/content/ai/*` |
| 10 | apps | 14 | `/api/v1/content/apps/*` |
| 11 | assets | 15 | `/api/v1/content/assets/*` |
| 12 | image-jobs | 9 | `/api/v1/content/image-jobs/*` |
| 13 | videos | 3 | `/api/v1/content/videos/*` |
| 15 | publish | 12 | `/api/v1/content/publish/*` |
| 16 | media-providers | 12 | `/api/v1/content/media-providers/*` |
| 17 | memories | 5 | `/api/v1/content/memories/*` |
| 18 | settings | 19 | `/api/v1/content/settings/*` |
| 19 | admin | 13 | `/api/v1/content/admin/*` |
| 20 | capabilities | 1 | `/api/v1/content/capabilities/*` |
| 21 | image-templates | 1 | `/api/v1/content/image-templates/*` |
| 22 | feedback | 2 | `/api/v1/content/feedback/*` |
| 23 | coverage | 3 | `/api/v1/content/coverage/*` |
| 24 | health | 1 | `/api/v1/content/health` |
| 25 | strategy-unit-links | — | 合并至 strategy-units |
| 26 | platform-accounts | 9 | 本阶段不定义收敛路径 |
| 27 | publishing-executors | 5 | 本阶段不定义收敛路径 |

---

## 详细端点清单

### 1. auth — 认证（11 endpoints）

| 方法 | 路径 | 说明 | 迁移 |
|------|------|------|------|
| GET | `/auth/setup-status` | 检查是否已初始化 | `→ /content/auth/setup-status` |
| POST | `/auth/setup` | 初始化管理员账号 | `→ /content/auth/setup` |
| POST | `/auth/signin` | 登录 | `→ /content/auth/signin` |
| POST | `/auth/signout` | 登出 | `→ /content/auth/signout` |
| GET | `/auth/me` | 获取当前用户信息 | `→ /content/auth/me` |
| GET | `/auth/guest` | 查看访客状态 | `→ /content/auth/guest` |
| POST | `/auth/guest` | 启用访客模式 | `→ /content/auth/guest` |
| DELETE | `/auth/guest` | 禁用访客模式 | `→ /content/auth/guest` |
| POST | `/auth/forgot-password` | 忘记密码 | `→ /content/auth/forgot-password` |
| POST | `/auth/reset-password` | 重置密码 | `→ /content/auth/reset-password` |
| POST | `/auth/change-password` | 修改密码 | `→ /content/auth/change-password` |

### 2. merchants→workspaces — Workspace管理（4 endpoints）

| 方法 | 路径 | 说明 | 迁移 |
|------|------|------|------|
| POST | `/merchants` | 创建Workspace | `→ /content/workspaces` |
| GET | `/merchants` | 列表Workspace | `→ /content/workspaces` |
| GET | `/merchants/{id}` | 获取详情 | `→ /content/workspaces/{id}` |
| PATCH | `/merchants/{id}` | 更新Workspace | `→ /content/workspaces/{id}` |

### 3. offers — 产品/服务方案（13 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/offers/completeness-scores` | 获取完整度评分 |
| POST | `/offers` | 创建Offer |
| POST | `/offers/with-knowledge` | 以 `command_id` 原子创建 Offer 与所选知识；同请求安全重试不重复写入，载荷不一致返回 `409` |
| GET | `/offers` | 列表Offer |
| GET | `/offers/logos` | 获取Offer Logo列表 |
| GET | `/offers/{id}` | 获取详情 |
| PATCH | `/offers/{id}` | 更新 |
| DELETE | `/offers/{id}` | 删除 |
| GET | `/offers/{id}/context` | 获取上下文（含品牌/知识/素材） |
| POST | `/offers/{id}/clone` | 克隆Offer |
| POST | `/offers/ai-infer` | AI推断生成Offer信息 |
| GET | `/offers/{id}/analytics` | 获取分析数据 |
| POST | `/offers/batch-knowledge-generate` | 批量生成知识条目 |

Offer 创建向导必须调用 `POST /offers/with-knowledge`，不得拆成 `POST /offers` 与后续知识写入，也不得以客户端补偿删除冒充原子性。`knowledge_items[*].scope_type` 必须为 `offer`，且 `scope_id` 必须等于 `command_id`；成功响应同时返回 `offer`、`knowledge_items` 与 `duplicate`。

**核心请求体示例** (POST /offers):

```json
{
  "workspace_id": "uuid",
  "name": "智能写作助手Pro",
  "offer_type": "product",
  "offer_model": "digital_product",
  "description": "...",
  "target_audience_json": [{"segment": "自媒体创作者", "pain_points": ["..."]}],
  "core_selling_points_json": [{"point": "AI一键生成", "detail": "..."}],
  "primary_objective": "conversion",
  "conv_value_cny": 88.5,
  "platform_budget_json": {
    "douyin": 30000,
    "xiaohongshu": 20000
  },
  "learning_rate_gamma": 0.5,
  "platform_target_roi_json": {
    "douyin": 1.8
  }
}
```

Offer ROI 配置字段属于正式 Offer 契约，必须在 `POST /offers`、`PATCH /offers/{id}` 和 `GET /offers/{id}` 中保持一致。`conv_value_cny` 是 conversions-only 样本推算 revenue 的单次转化价值；`platform_budget_json` 用于 Oransim payload 的 `platform_alloc / total_budget`；`learning_rate_gamma` 是 Content 侧学习校准强度；`platform_target_roi_json` 本轮只作为后续展示/阈值扩展配置，不强塞进 Oransim。

### 4. brandkits — 品牌套件（20 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/brandkits` | 创建品牌套件 |
| GET | `/brandkits` | 列表 |
| GET | `/brandkits/for-merchant/{id}` | 按Workspace查询 |
| GET | `/brandkits/{id}` | 获取详情 |
| PATCH | `/brandkits/{id}` | 更新 |
| DELETE | `/brandkits/{id}` | 删除 |
| GET | `/brandkits/{id}/merged` | 获取合并后的品牌套件（含继承） |
| GET | `/brandkits/{id}/colors` | 列出色值 |
| POST | `/brandkits/{id}/colors` | 添加色值 |
| DELETE | `/brandkits/{id}/colors/{color_id}` | 删除色值 |
| GET | `/brandkits/{id}/fonts` | 列出字体 |
| POST | `/brandkits/{id}/fonts` | 添加字体 |
| DELETE | `/brandkits/{id}/fonts/{font_id}` | 删除字体 |
| GET | `/brandkits/{id}/assets` | 列出关联素材 |
| POST | `/brandkits/{id}/assets` | 关联素材 |
| DELETE | `/brandkits/{id}/assets/{link_id}` | 移除关联 |
| PATCH | `/brandkits/{id}` | 部分更新 |
| POST | `/brandkits/{id}/extract-style` | 提取风格（从参考图） |
| POST | `/brandkits/{id}/clone` | 克隆 |
| POST | `/brandkits/{id}/infer-voice` | 从现有内容推断品牌语调 |

### 5. knowledge — 知识库（7 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/knowledge` | 创建知识条目 |
| GET | `/knowledge` | 列表（支持分页+过滤） |
| POST | `/knowledge/batch` | 批量导入 |
| POST | `/knowledge/batch-upsert` | 批量upsert（按标题去重） |
| GET | `/knowledge/{id}` | 获取详情 |
| PATCH | `/knowledge/{id}` | 更新 |
| DELETE | `/knowledge/{id}` | 删除 |

**查询参数**: `scope_type`, `scope_id`, `knowledge_type`, `title`, `page`, `page_size`

### 6. strategy-units — 策略单元（15 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/strategy-units` | 创建 |
| GET | `/strategy-units` | 列表 |
| GET | `/strategy-units/{id}` | 详情 |
| PATCH | `/strategy-units/{id}` | 更新 |
| DELETE | `/strategy-units/{id}` | 删除 |
| POST | `/strategy-units/{id}/knowledge-links` | 添加知识链接 |
| GET | `/strategy-units/{id}/knowledge-links` | 列出知识链接 |
| DELETE | `/strategy-units/{id}/knowledge-links/{link_id}` | 删除知识链接 |
| POST | `/strategy-units/{id}/asset-links` | 添加素材链接 |
| GET | `/strategy-units/{id}/asset-links` | 列出素材链接 |
| DELETE | `/strategy-units/{id}/asset-links/{link_id}` | 删除素材链接 |
| POST | `/strategy-units/compute-coverage` | 计算覆盖度 |
| GET | `/strategy-units/{id}/coverage` | 获取覆盖度详情 |
| POST | `/strategy-units/{id}/auto-name` | AI自动命名 |
| GET | `/strategy-units/coverage-breakdown` | 覆盖度分解 |

### 7. topic-plans — 话题工坊（3 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/topic-plans` | 列表 |
| GET | `/topic-plans/{id}` | 详情 |
| PATCH | `/topic-plans/{id}/rating` | 用户评分（1/-1） |

### 8. creations — 创作内容（15 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/creations/offer-counts` | 各Offer下创建数量统计 |
| GET | `/creations/source-counts` | 各来源统计 |
| GET | `/creations` | 列表 |
| POST | `/creations` | 创建 |
| GET | `/creations/{id}` | 详情 |
| PATCH | `/creations/{id}` | 更新 |
| DELETE | `/creations/{id}` | 删除 |
| POST | `/creations/{id}/regenerate-broll-plan` | 重新生成B-roll规划 |
| POST | `/creations/{id}/cover` | 创建/更新封面 |
| GET | `/creations/{id}/cover` | 获取封面URL |
| POST | `/creations/{id}/cover/regenerate` | 重新生成封面 |
| POST | `/creations/batch` | 批量创建 |
| GET | `/creations/{id}/publish-status` | 发布状态 |
| POST | `/creations/{id}/clone` | 克隆 |
| DELETE | `/creations/batch` | 批量删除 |

### 9. ai — AI服务（8 endpoints）

> 2026-09-20 收敛：`GET /ai/status` 已移除（无任何前端或后端调用方）。端点清单以运行中应用的 `/openapi.json` 为准。
> 注：KOL 相关 5 条路由挂在 `/ai/*` 前缀下（`app/api/ai.py`），在此一并列出。

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/ai/infer-offer-knowledge` | 从Offer信息推断知识 |
| POST | `/ai/infer-offer-knowledge-stream` | 流式推断（SSE） |
| POST | `/ai/extract-text` | 从素材提取文字 |
| GET | `/ai/kol-profiles` | 达人档案列表 |
| GET/PATCH/DELETE | `/ai/kol-profiles/{kol_profile_id}` | 达人档案详情/更新/删除 |
| GET/POST | `/ai/workspace-kol-relations` | Workspace 达人合作关系 |
| GET/PATCH/DELETE | `/ai/workspace-kol-relations/{relation_id}` | 合作关系详情/更新/删除 |
| POST | `/ai/script-writer/generate/stream` | 脚本批量生成流式（SSE，`ai` 前缀下的同义路径） |

### 10. apps — 应用（14 endpoints）

> 2026-09-20 收敛：`POST /apps/topic-studio/run`（非流式孪生）、`POST /apps/asset-tagging/content-forms`、`POST /apps/asset-tagging/campaign-types` 的 **HTTP 路由**已移除。前者的流式版仍保留；后两者的**应用层函数必须保留** —— `app/adapters/prompt_builder.py` 与 MCP `get_app_config("asset_tagging")` 直接 import 调用，不依赖 HTTP 暴露面。

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/apps/llm-options` | 获取LLM选项 |
| GET | `/apps/topic-studio/context-preview` | 话题工坊上下文预览 |
| POST | `/apps/topic-studio/run/stream` | 话题生成流式（SSE） |
| GET | `/apps/kb-qa/styles` | KB问答风格列表 |
| POST | `/apps/kb-qa/ask` | KB问答提问 |
| POST | `/apps/kb-qa/ask/stream` | KB问答流式（SSE） |
| GET | `/apps/script-writer/platforms` | 脚本工坊平台列表 |
| GET | `/apps/script-writer/personas` | 脚本工坊角色列表 |
| GET | `/apps/script-writer/structures` | 脚本结构列表 |
| GET | `/apps/script-writer/goals` | 脚本目标列表 |
| POST | `/apps/script-writer/suggest-topic` | 依据 Offer 推荐选题 |
| POST | `/apps/script-writer/generate/stream` | 脚本批量生成流式（SSE） |
| POST | `/apps/script-writer/generate-multi/stream` | 多脚本批量生成流式（SSE） |
| GET | `/apps/{app_id}` | 应用定义详情 |

### 11. assets — 素材管理（15 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/assets/upload` | 上传素材 |
| POST | `/assets/copy` | 创建文字类型素材 |
| GET | `/assets/check-duplicate` | 文件哈希去重检查 |
| GET | `/assets/search` | 搜索素材 |
| GET | `/assets/highlights` | 获取亮点素材 |
| GET | `/assets/tag-analytics` | 标签分析统计 |
| GET | `/assets` | 列表 |
| GET | `/assets/{id}/thumbnail` | 缩略图 |
| GET | `/assets/{id}` | 详情 |
| PATCH | `/assets/{id}` | 更新 |
| DELETE | `/assets/{id}` | 删除 |
| GET | `/assets/{id}/download` | 下载 |
| GET | `/assets/{id}/slices` | 素材切片列表 |
| POST | `/assets/{id}/reprocess` | 重新处理 |
| GET | `/assets/{id}/metrics` | 使用指标 |

### 12. image-jobs — 图片生成（9 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/image-jobs` | 创建海报生成任务 |
| GET | `/image-jobs` | 列表 |
| POST | `/image-jobs/brief` | 创建brief配图 |
| POST | `/image-jobs/reference-upload` | 上传参考图 |
| POST | `/image-jobs/suggest-references` | AI建议参考图 |
| GET | `/image-jobs/{id}` | 任务详情 |
| DELETE | `/image-jobs/{id}` | 删除 |
| POST | `/image-jobs/{id}/refine` | 精调图片 |
| POST | `/image-jobs/post-process` | 后处理（裁剪/调色/...） |

### 13. videos — 视频生成（3 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/videos` | 列表 |
| GET | `/videos/{id}` | 详情 |
| DELETE | `/videos/{id}` | 删除 |

### 14. tts — 语音合成（已退场，0 endpoint）

> 2026-09-20 收敛（`close-content-unwired-surface-gaps`，验收 `ORPHAN-03`）：`POST /tts/synthesize` 的 **HTTP 路由已移除**——该路由在全前端与后端均无调用方，而语音能力真实接线的实现是孪生链 `/brandkits/{kit_id}/voice-suggestion-jobs`（含 `/{job_id}`、`/{job_id}/cancel`、`DELETE /{job_id}`，前端调用方 `frontend/src/lib/api/brands.ts`）。按"只有一种实现"原则，非产品面的重复 HTTP 暴露面退场。
> `app/api/tts.py` 的**应用层函数必须保留**（不得删除 `synthesize_tts` 与 `app/adapters/tts/*`），与 `content-forms` / `campaign-types` 同处置：能力留在进程内可导入、可测试，只是不经 HTTP 暴露；重新暴露为一行注册改动。

| 方法 | 路径 | 说明 |
|------|------|------|
| — | ~~`/tts/synthesize`~~ | 已移除路由（2026-09-20，`ORPHAN-03`）；应用层函数保留，语音能力由 `brandkits` 的 `voice-suggestion-jobs` 承载 |

### 15. publish — 发布分发（11 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/publish/channels` | 发布渠道列表 |
| POST | `/publish/channels` | 创建渠道 |
| PATCH | `/publish/channels/{id}` | 更新渠道 |
| DELETE | `/publish/channels/{id}` | 删除渠道 |
| GET | `/publish/jobs` | 发布任务列表 |
| POST | `/publish/jobs` | 创建发布任务 |
| GET | `/publish/jobs/{id}` | 任务详情 |
| DELETE | `/publish/jobs/{id}` | 删除任务 |
| POST | `/publish/jobs/{id}/retry` | 重试 |
| GET | `/publish/jobs/review-failed` | 审核失败列表 |
| POST | `/publish/jobs/{id}/dam-review` | 提交 DAM 审核任务，成功引用写入 `remote_refs.dam_review` |
| POST | `/publish/callback` | **回调**（DAM审核完成回调） |

> 当前范围说明：
> 以上端点覆盖的是发布中心后端当前所复用的内部发布账本、通知渠道、审批通道和任务状态机。
> 它们不代表小红书 / 公众号 / 视频号公开账号自动直发，也不代表平台侧自动指标回传。

### 15.1 publishing-jobs — 发布后指标回填

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/publishing-jobs/{id}/confirm-sent` | 目标契约：对已有 `local_draft_saved`/`draft_saved` 记录幂等追加用户发送声明；不要求 remote ID |
| PATCH | `/publishing-jobs/{id}/metrics` | 当前唯一回填入口；目标契约扩展为目录校验的手工累计表现与可选 ROI 输入 |
| PUT | `/publish/jobs/{id}/metrics` | 已废弃，返回 410 |

2026-07-17 目标请求示例（代码与 OpenAPI schema 在实现阶段同步；本段不得解读为接口已落地）：

```json
{
  "platform_key": "wechat_gzh",
  "content_type_key": "article",
  "snapshot_at": "2026-07-17T08:00:00Z",
  "source": "manual",
  "source_reference": "公众号后台图文分析（脱敏说明）",
  "evidence_asset_id": null,
  "cost": 0,
  "content_performance": {
    "reading_users": 860,
    "reading_count": 1032,
    "favorites": 27
  },
  "unavailable_fields": {
    "share_users": "平台未提供"
  }
}
```

目标校验口径：仅 `user_confirmed_sent` 或历史平台 `completed` job 可写；`snapshot_at` 不得早于当前手工快照，同时间同 payload 幂等返回，同时间不同 payload 拒绝。每个目录 `required_when_visible` 字段必须是非负值或有 unavailable reason；unknown/non-applicable 字段拒绝。目录快照不得提交通用顶层 `impressions`/`interactions`，兼容字段只从当前平台/内容类型目录中声明了对应无损 mapping 的字段派生；旧 ROI-only 请求继续兼容顶层计数。`cost` 可为零或缺省，币种继续统一 CNY；此时表现可进入报告但 ROI 为 null，且不进入 Oransim、ranking 或策略学习。只有 `cost > 0` 且存在 revenue 或 conversions 才具备 ROI 资格；conversions-only 继续使用 Offer `conv_value_cny`。截图只引用既有用户 Asset；`source_reference` 仅允许服务端校验后的非 URL 脱敏文字，HTTP(S)、其他 URI 或域名式私有后台位置一律拒绝，普通 DTO 对历史不安全值直接省略。

`confirm-sent` 只允许底层草稿事实为 `local_draft_saved` 或 `draft_saved`；`failed`、`manual_required`、歧义任务不可确认。确认不可撤销；重复调用返回原 actor/time，历史 `completed` 保持原平台事实且不叠加用户确认。普通 DTO 只返回 `user_confirmed_sent`、确认时间和安全摘要，不返回 actor ID、remote ID、local draft key、artifact refs、私有 URL 或 CLI 原文。

### 15.5 publish/feishu/approvals — 飞书审批内部读面（书面归属，2026-09-20）

**归属结论（验收 `ORPHAN-05`）：本组端点是飞书审批的回调与审计内部读面，不是产品 UI 面。路由保留，不接线到前端。**

**owner：Publishing / Feishu owner。**

| 方法 | 路径 | 归属 | 说明 |
|------|------|------|------|
| GET | `/publish/feishu/approvals` | 内部读面 | 按 Workspace 列出已启用飞书审批定义（`approval_code` / 节点 / 状态） |
| GET | `/publish/feishu/approvals/{approval_code}` | 内部读面 | 按审批编码读取单条审批定义；回调链路与配置自检用它解析编码，**不是详情页** |

判定依据：

- **按设计无前端调用方，不构成缺陷。** 本组端点在浏览器、页面与 `frontend/src/lib/api/*` 中均无调用点（只有 `frontend/tests/*` 的验收探针按 HTTP 直连取证）。它服务的是服务端链路：飞书审批回调按 `approval_code` 反解审批定义、发布侧审计与配置自检。产品面上飞书审批配置走 `/publish/channels`（`adapter_type="feishu_approval"`），不读本组端点。
- **与同族端点的边界。** 同一 `publish` 前缀下的 `/publish/feishu/users`、`/publish/feishu/departments` 是**产品面**（`frontend/src/app/(dashboard)/settings/page.tsx` 经 `publishApi` 真实调用，用于选人/选部门）；`/publish/feishu/approvals` 与其"单条孪生"是**服务端内部读面**。不得因为后者无调用方就删除路由，也不得反过来把它接成第二个产品入口。
- **运行前置（前置条件，不是缺陷）。** 运行栈中 `FEISHU_BOT_VERIFICATION_TOKEN` **未配置**，且 Workspace 侧飞书连接检查未完成，故当前两个端点返回 `400 {"detail":"飞书连接检查未完成，请检查配置与权限。"}`（未带凭据时经认证中间件为 `401`）。这是**外部前置未授权**（§9.10 类，与 `FEISHU-01` 同源），解除条件为注入 `FEISHU_APP_ID` / `FEISHU_APP_SECRET` / `FEISHU_BOT_VERIFICATION_TOKEN` 并完成连接检查；在此之前不得把 `400` 记作产品失败。
- **投影纪律延续 15 节。** 本组响应只返回审批定义的业务字段，不返回 webhook、Bot Token、审批编码原值之外的内部 ID、人员/部门原始 ID 或原始 debug detail（见本节 15 与设置安全投影条目）。

### 15.3 platform-accounts — Workspace 平台账号（Phase F/G+）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/platform-accounts` | 按 Workspace / 平台 / 启用状态列出平台账号 |
| POST | `/platform-accounts` | 创建 Workspace 平台账号，credentials 写入但响应脱敏 |
| GET | `/platform-accounts/{id}` | 获取单个平台账号脱敏详情 |
| PATCH | `/platform-accounts/{id}` | 更新账号元数据、权限、credentials 或启停状态 |
| DELETE | `/platform-accounts/{id}` | 创建账号清理任务；先停用并撤销会话，再删除 Profile 和账号 |
| POST | `/platform-accounts/{id}/login` | 创建 `platform.account.login` TaskRun；真实浏览器登录只允许在 worker 边界执行 |
| POST | `/platform-accounts/{id}/verify` | 创建 `platform.account.verify` TaskRun；成功后更新 `last_verified_at` |
| GET | `/platform-accounts/tasks/{task_run_id}` | 查询账号登录/验证任务状态、`last_error`、`last_verified_at` 与 `credential_meta` |
| GET | `/platform-accounts/browser-handoff/open?token=...` | 普通用户打开的短期签名入口；单次消费后签发同源会话 Cookie，不跳转裸 noVNC |
| GET/WS | `/platform-accounts/browser-session/{task_run_id}` | 认证页面与 VNC WebSocket 网关；持续绑定用户、Workspace、账号、TaskRun 和账号浏览器 session |

`platform_accounts` 是 Workspace 级独立资源。公开创建请求严格只接收 `platform / account_name`，公开 PATCH 只接收 `account_name`，额外字段返回 422；启用、停用和删除使用独立动作。服务端固定 `browser_profile` 与草稿权限。公开响应只返回业务状态、验证时间、安全的平台身份摘要和历史只读标记，不返回 credentials、auth_type、credential metadata、permissions、Profile、remote id 或原始错误。当前公开新增平台只允许小红书与公众号；历史 cookie、manual、api_token 和旧 browser_profile 记录只读兼容。

登录/验证任务固定复用 `TaskRun`。handoff token 绑定当前用户、Workspace、账号、TaskRun、平台、Profile 与 nonce，只能消费一次；同源 WebSocket 每 15 秒内复核账号启用状态、TaskRun、session id 和租约，停用、删除、任务撤销、session 替换或进程/DevTools 死亡时主动断开。noVNC 静态资源与 VNC 端口只在 Docker 内网，宿主机不得发布通用入口。

### 15.4 publishing-executors — 外部执行层控制面（Phase F/G）

以下接口用于小红书/公众号账号与草稿控制面，实际运行路径带 `/api/v1` 前缀。2026-07-17 起公开核验与自动指标接口退出普通产品能力：

| 方法 | 路径 | 状态 | 说明 |
|------|------|------|------|
| POST | `/publishing-executors/jobs` | Phase F/G | 对 confirmed `publishing_job` + 已验证 `platform_account_id` 创建草稿 TaskRun；公开产品请求固定 draft |
| GET | `/publishing-executors/jobs/{id}` | Phase F/G | 查询 TaskRun、中文业务状态、证据是否存在和安全错误摘要，不返回远端 ID |
| GET | `/publishing-executors/metrics-catalog` | 目标契约 | 返回 13 shipped label 的安全 alias、内容类型、字段、单位、requiredness、mapping、source/date/confidence 和 unsupported reason |
| POST | `/publishing-executors/jobs/{id}/sync-metrics` | 目标 410 | 旧抓取代码保留但普通产品调用稳定返回 `410 PLATFORM_AUTOMATION_DISABLED`，不创建 TaskRun |
| POST | `/publishing-executors/jobs/{id}/restart-poll` | 目标 410 | 不再启动公开轮询 |
| POST | `/publishing-executors/jobs/{id}/confirm-public-candidate` | 目标 410 | 不再绑定公开候选 |
| POST | `/publishing-executors/jobs/{id}/confirm-draft` | 目标 410 | 不再通过 reconciliation 补写草稿事实；历史记录只读 |
| GET | `/publishing-executors/capabilities` | Phase G+ | 只广告账号/草稿 readiness；`draft_polling_enabled=false`、`metrics_pull_enabled=false`，不广告 direct 或自动抓取 |

这些接口是外部执行层的**控制面 API**：只负责账号 readiness、创建一次草稿、查询 TaskRun 与安全证据摘要。产品与运营侧统一入口仍是 `/content/publish`；草稿后的受支持动作只有用户确认已发送和手工累计指标。已排队但未执行的旧自动 TaskRun 必须停止并记录“产品能力已停用”，已完成历史只读保留。

当前技术决策为：Content 继续保有 Workspace、审批、任务和学习闭环语义；外部执行层负责账号级浏览器登录态、真实草稿和证据回传。小红书与公众号统一使用云端扫码、持久 Profile 和 OpenCLI 创建草稿。direct、公众号官方 API 和 Wechatsync 不属于当前产品能力。

Phase F/G+ 固定 Pydantic schema：

- `PublishExecutionTaskParams`：`schema_version / workspace_id / publishing_job_id / creation_id / platform_account_id / platform / mode / executor_key / creation_snapshot / assets / platform_payload / remote_id_required / requested_by_user_id`。`platform_payload` 是 Phase G.1 的平台投喂快照，小红书包含 title / description / tags / cover / images / warnings，公众号包含 title / body_html / digest / author / cover / images / warnings。
- `PublishExternalPollTaskParams`：`schema_version / workspace_id / publishing_job_id / platform_account_id / platform / mode / draft_remote_id / draft_remote_url / source_task_run_id / expected_title / platform_payload / poll_attempt / deadline_at`，用于 `publish.external.publish.poll`。
- `ExternalExecutionRef`：`platform / mode / remote_id / remote_url / task_id / task_run_id / status / status_summary / evidence_refs / executed_at`；`completed / draft_saved` 必须有 `remote_id`。
- `PublishLastError`：`error_code / stage / message / debug_refs / retryable / failed_at`。
- `ContentPerformanceMetrics`：`views / likes / comments / shares / saves / collects / follows / snapshot_at / source / recorded_at`；只写内容表现层，不覆盖 `cost / revenue / conversions`。
- `PublishingExecutorCapabilitiesResponse`：只公开真实 runner、草稿平台、账号任务和 browser runtime readiness；包括 worker、OpenCLI、Chromium、Xvfb、x11vnc、Profile、认证网关与 noVNC 静态资源状态，不包含 fake、direct、Wechatsync 或公网 URL 配置能力。
- `DamReviewRef`：`review_task_id / target_type / target_id / status / review_comment / reject_reason / reviewed_by / reviewed_at / submitted_at / updated_at / source / remote_url`。

执行 handler 未配置真实执行器时必须返回业务失败，禁止测试夹具或 fake 成功进入产品运行时。草稿保存成功只在平台前后差集确认唯一新增 ID、任务窗口时间和草稿状态后写 `draft_saved`；零新增失败，多项歧义进入 `manual_required`。

Phase G.1 当前真实 runner 边界：worker 只通过 `content-worker-browser` 内的 OpenCLI、Chromium、账号级 Profile 与认证浏览器网关执行小红书/公众号草稿；Wechatsync bridge 和公众号官方 API 不参与 MVP readiness 或执行。服务端 manifest 仅保存字符串级脱敏后的平台证据；API 不提供 artifact 下载，也不向普通用户返回 remote id、Profile、CLI stdout/stderr、stage、code 或 debug refs。生产/预发发现历史 `CONTENT_EXECUTOR_FAKE=true` 时必须拒绝启动。

Phase G+ 的 DAM 协作不替代 DAM 域实现。当前兼容期开关固定为“不调用 DAM”：review-list 提交直接创建 `review_channel_id=null` 的 publishing job，并在同一事务内写入 `review_status=delivered / approval_status=confirmed / dispatch_status=not_requested`；响应和页面统一解释为“已审核待发送”。该兼容状态不得写入 `remote_refs.dam_review`，不得生成外部审核 ID 或证据。未来启用真实 DAM 后，`POST /publish/jobs/{id}/dam-review` 才调用 DAM `review-tasks` endpoint并写 `pending_review`；`POST /publish/callback` 按 `review_task_id` 幂等映射 `approved/rejected`。DAM 调用失败必须保持失败/待审核，禁止自动确认。

### 15.2 strategy-simulations — 策略仿真与学习

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/strategy-simulations/reviews` | 按 `creation_id` 触发或刷新仿真评审 |
| GET | `/strategy-simulations/reviews/{review_id}` | 读取单次仿真评审详情 |
| GET | `/strategy-simulations/reviews?creation_id=...` | 按 Creation 查询评审记录 |
| GET | `/strategy-simulations/ranked-creations?offer_id=...&platform=...` | 返回 `raw_score / adjusted_score / platform_multiplier` |
| GET | `/strategy-simulations/learning-status?offer_id=...&platform=...` | 返回平台样本数、ROI 偏差与 multiplier |

学习权重粒度为 `workspace_id + offer_id` 单行，平台维度信息存入 JSON 字段。`adjusted_score` 只用于 Content 展示排序，不覆盖 Oransim 原始 `roi_p50 / ctr / cvr`。

### 16. media-providers — 媒体供应商（12 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/media-providers/catalog` | 供应商目录 |
| GET | `/media-providers` | 配置列表 |
| POST | `/media-providers` | 创建配置 |
| POST | `/media-providers/validate` | 验证配置 |
| PUT | `/media-providers/{id}` | 更新 |
| DELETE | `/media-providers/{id}` | 删除 |
| POST | `/media-providers/{id}/activate` | 激活 |
| GET | `/media-providers/{id}/avatars` | 数字人列表 |
| GET | `/media-providers/{id}/voices` | 语音列表 |
| GET | `/media-providers/{id}/models` | 模型列表 |
| POST | `/media-providers/{id}/sync` | 同步远程数据 |
| GET | `/media-providers/{id}/credits` | 剩余额度 |

### 17. memories — 上下文记忆（5 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/memories` | 创建记忆 |
| GET | `/memories` | 列表 |
| GET | `/memories/for-offer/{offer_id}` | 按Offer查询 |
| PATCH | `/memories/{id}` | 更新 |
| DELETE | `/memories/{id}` | 删除 |

### 18. settings — 系统设置（19 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/settings/llm` | LLM配置列表 |
| POST | `/settings/llm` | 创建LLM配置 |
| POST | `/settings/llm/fetch-models` | 拉取模型列表 |
| POST | `/settings/llm/validate` | 验证配置 |
| GET | `/settings/llm/{config_id}/models` | 获取模型列表 |
| GET | `/settings/llm/scenes` | 场景路由配置 |
| PUT | `/settings/llm/scenes` | 更新场景路由 |
| GET | `/settings/media-capabilities` | 媒体能力列表 |
| GET | `/settings/logo` | Logo设置 |
| PUT | `/settings/logo` | 更新Logo |
| DELETE | `/settings/logo` | 删除Logo |
| GET | `/settings/name` | 平台名称 |
| PUT | `/settings/name` | 更新平台名称 |
| GET | `/settings/locale` | 语言设置 |
| PUT | `/settings/locale` | 更新语言 |
| GET | `/settings/mirror` | 镜像配置 |
| PUT | `/settings/mirror` | 更新镜像 |
| GET | `/settings/custom-models` | 自定义模型 |
| POST | `/settings/custom-models` | 添加自定义模型 |

`POST /settings/llm/fetch-models` 仅用于未保存凭证的模型探测；`GET /settings/llm/{config_id}/models` 用于已保存配置的模型列表读取。`GET /settings/oransim/env` 仅保留为兼容诊断接口，不再由设置页展示，也不是 Oransim 运行时 Provider 的配置来源；文本 Provider 与模型统一由 API 凭证和 `GET/PUT /settings/llm/scenes` 的 `oransim_prediction` 场景选择解析。

#### 2026-08-06 多租户设置边界（实现前合同说明）

- 本节列出的 `/settings/*` 仍是现有运行 API；在 Content-owned task 11.3 完成前，后端权限和数据模型尚未完全达到新口径，不得把当前普通 `is_admin` 访问当作生产通过。
- 这些接口收敛为“系统设置”平台级入口，仅 platform global admin 可读写 Provider/模型目录、默认值、安全策略、MCP Token、日志、媒体能力和跨域集成。
- “模型设置”是待实现的 Workspace 级能力，不通过新增通用 `SystemSetting` key 猜测租户语义；实现必须复用现有 LLM/Oransim/scene/capability service，在超级管理员明确选择 Workspace 后按该 Workspace 读写，Workspace admin/普通 User 返回 403/no-disclosure。正式路径和 schema 需在 task 11.4 完成时同步 OpenAPI，未冻结前不得由前端自行发明接口。

#### 2026-08-03 Oransim 场景路由与真实健康指标

- `SystemSetting(key="oransim")` 不再以 `llm_config_id` 作为 Provider 事实源；历史字段即使仍存在于旧数据中，也不得进入新的 `predict.oransim` 执行链。
- `model_scene_configs(scene_key="oransim_prediction", model_type="text_llm")` 是 Oransim 显式覆盖的唯一来源；未设置时复用现有全局活动 LLM 凭证。Content 仅在调用内部 `/api/predict` 时传递请求级 Provider 配置，凭证不得进入 TaskRun params、Creation、review、日志或公开响应。
- Oransim `GET /api/health` 返回 `runtime.process_memory_bytes` 与 `runtime.inflight_predictions` 真实值；Content `GET /health/oransim` 继续原样代理，不读取 Docker 私有接口，也不新增监控服务。
- 本段与旧“环境变量投影页面完整可见”口径冲突时，以本段为准。

#### 2026-07-18 设置安全投影与失败语义（ISSUE-01/04/05/06/07/08/28）

- `GET/POST/PUT /settings/llm*` 的普通用户响应只允许 `id / label / provider / has_key / base_url / model_name / is_active`；`api_key`、密钥尾部和 token-like URL 参数不得出现在响应或 DOM 中。`base_url` 仅保留可用于识别服务的安全 endpoint，不保留 query、fragment、userinfo 或敏感 token。
- `GET/PUT /publish/feishu-config` 只返回 `app_id` 与 `has_app_secret / has_bot_verification_token / is_active`；`GET/PATCH /publish/channels` 只返回 endpoint/auth/routing 的 presence 和脱敏 health，不返回 webhook、Bot Token、审批编码、人员/部门 ID 或原始 debug detail。
- `POST /settings/llm/validate`、`POST /settings/llm/fetch-models` 遇到空凭证时在发起上游请求前返回 400 业务错误；任何 4xx/404/网络错误均保持失败或未配置语义，不创建/更新凭证。渠道检查以 body `ok` 为业务真值，HTTP 2xx + `ok=false` 仍返回失败并不得让前端显示“正常启用”。
- 以上是 `SET-01/02/03/06/07/10` 和 `SHELL-01` 的当前契约；`/api/v1/*` 路径、凭证存储模型与 Content ORM 边界不因本 change 改变。

### 19. admin — 管理操作（13 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/admin/accounts` | 账户列表 |
| POST | `/admin/accounts` | 创建账户 |
| GET | `/admin/providers` | 供应商列表 |
| POST | `/admin/providers` | 创建供应商 |
| PATCH | `/admin/providers/{id}` | 更新供应商 |
| GET | `/admin/capability-presets` | 预设列表 |
| POST | `/admin/capability-presets` | 创建预设 |
| PATCH | `/admin/capability-presets/{id}` | 更新预设 |
| DELETE | `/admin/capability-presets/{id}` | 删除预设 |
| GET | `/admin/quota-policies` | 配额策略列表 |
| POST | `/admin/quota-policies` | 创建配额策略 |
| PATCH | `/admin/quota-policies/{id}` | 更新配额策略 |
| POST | `/admin/reset-password` | 管理员重置密码 |

### 20-24. 其他端点（8 endpoints）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/capabilities` | 媒体能力声明 |
| GET | `/image-templates` | 图片模板列表 |
| GET | `/feedback/status` | 反馈功能状态 |
| POST | `/feedback` | 提交反馈 |
| GET | `/coverage/batch` | 批量覆盖度 |
| POST | `/coverage/strategy-units` | 策略单元覆盖度 |
| POST | `/coverage/offers` | Offer覆盖度 |
| GET | `/health` | 健康检查 |

---

## 跨域回调接口

### DAM 审核回调（POST /publish/callback）

Content域提供的回调接口，供DAM侧审核完成后调用。

**请求体**:
```json
{
  "review_task_id": "uuid",
  "approval_status": "approved",
  "review_comment": "脚本内容符合要求，通过",
  "reviewed_by": "uuid"
}
```

**响应**: `{"status": "ok", "publishing_job_id": "uuid", "dam_review": {...}}`

---

## 现有OpenAPI Schema位置

完整 OpenAPI JSON 文件: `docs/Content/api-contracts/openapi-schema.json`

可直接用 Swagger UI 导入: `/docs` 或使用 https://editor.swagger.io/ 导入 JSON 文件查看完整请求/响应格式。

## 2026-07-14 平台账号 OpenCLI 草稿闭环补充

- 新建平台账号的用户输入只有 `platform` 和 `account_name`；`auth_type`、credentials、Profile、远端 ID 和 bridge 配置仅作为后端历史兼容字段，普通用户接口不得要求或回显。
- 公众号和小红书新账号都使用内部 `browser_profile`，Profile 由服务端按 `workspace_id/platform/account_id` 生成并持久化。登录、验证、草稿使用同一 Profile；旧账号清理不影响内容和工作区。
- `PublishingExecutorCapabilitiesResponse` 的浏览器 readiness 必须覆盖 OpenCLI、Chromium、内部 x11vnc、同源认证网关、worker heartbeat、Profile root 和 Profile 可写状态；不得依赖公网 noVNC host 字符串判断可用。`wechatsync_bridge_configured` 不表示 MVP 可用能力。
- `/api/v1/publishing-executors/jobs` 的产品路径只提交 `mode=draft`；旧 direct 请求继续按兼容契约强校验，但前端和产品文档不提供直发入口。
- `draft_saved` 只有在账号锁内完成创建前后草稿 ID 差集、得到唯一标题匹配项，并具备真实稳定 `remote_id`、平台确认状态和证据后才能写入。普通用户响应不提供 artifact/debug、remote ID、原始错误、stage 或 code。
- `/browser-handoff/open` 必须登录后访问，token 一次性消费并绑定 user/workspace/account/TaskRun；后续 HTTP 与 WebSocket 通过 HttpOnly session ticket 持续校验。noVNC、VNC 和 CDP 端口不得发布到宿主机。
- 平台账号公开创建 DTO 只接受 `platform`、`account_name`，公开更新 DTO 只接受 `account_name`，额外字段返回 422；启用、停用、删除使用独立动作端点。
# 2026-08-11 Assistant PI / MCP / Memory 合同

- 浏览器仍只访问 `/api/v1/assistant/*` 与现有 `contentApi`；Python 入口先校验 Cookie、Content role、Workspace/Offer，再签发短期 delegation 给 Node PI。
- `super_admin|workspace_admin` 才能访问 Assistant、确认/取消动作及 Memory list/accept/reject/update/delete；`content_user`、未开通或跨 Workspace 固定 401/403 且零副作用。
- MCP token 必须绑定单一 Workspace 与服务端工具配置组；旧无 scope token 不推断权限，清理后需重新签发。MCP `list_tools` 与 `call_tool` 均执行同一默认拒绝策略。
- Memory API 底层统一 `memory_entries`，候选默认 inactive，只有 accepted+active 注入；duplicate 不新增，未声明 override 的 conflict 不可接受。
