# 浏览器点击验收手册

## 2026-10-10 线上产品手册专项（进行中）

本节依据本次线上实际点击，详细逐状态证据见 `../product-manual/coverage.json` 与 `../product-manual/COVERAGE.md`。历史通过数不计入本轮。当前同源产物为 103 个教程页、101 个去重有效成功业务状态、141 条台账记录；发布外发、指标回填与真实策略仿真仍阻断。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 新Content脚本到成片 | 指定全局管理员 | 类型投影已修复，来源链仍需收口 | 生成保存、逐段修订、跨域送审、人工批准、合格来源、成片上传提审和批准后复读均有证据；线上复读已将平台专属脚本类型显示为“脚本”，但部分历史记录仍保留“图文工作室”来源事实。 |
| DAM图片及标签 | 指定全局管理员 | 通过 | 1949B PNG上传入库、刷新详情、关联本地批准脚本、目录维度/选项、人工标签及AI打标终态。复读不重复计数。 |
| 图片与视频下载 | 指定全局管理员 | 通过 | 浏览器真实点击；默认下载目录文件存在，与源文件逐字节相同。安全记录见screenshots/v2/download-files-verification-2026-10-09.json，无签名URL。 |
| 商品文案素材查看 | 指定全局管理员 | 通过 | 明确标记测试文案点击“查看”返回完整 `content_text`；截图 `qa-copy-asset-view-fixed.png`；清理后搜索为空。 |
| 成片上传合格脚本来源 | 指定全局管理员 | 通过 | 上传成片弹窗真实列出两条Content脚本和一条已批准本地脚本；截图 `qa-video-source-options-fixed.png`。 |
| 成片预览 | 指定全局管理员 | 通过 | 3秒测试MP4实际播放至0:03/0:03，readyState4。 |
| 知识组合筛选 | 指定全局管理员 | 修复复验通过 | FAQ类型与手册关键词交集1条，背景资料已排除。 |
| 内容/发布/DAM/知识筛选复读 | 指定全局管理员 | 通过 | 2026-10-10 通过真实页面完成18个独立类型、来源、商品、标题、平台、格式和层级筛选/检索状态；每项均有 1440×1000 截图，状态ID与截图见 `../product-manual/coverage.json`。 |
| 发布草稿、外发、指标回填 | 指定全局管理员 | 阻断 | 当前平台账号0；成片加入发布中心通过，但配置草稿禁用，后续没有真实成功结论。 |
| 离线手册 | 文档验收 | 通过 | `file:///` 浏览器验证 103 个教程目录、搜索、主题切换、截图放大；静态检查确认全部本地链接和图片引用存在。 |
| 完整交付门槛 | 文档验收 | 部分达到 | 教程页与去重成功状态数量已达到门槛；发布外发/复盘、真实策略仿真仍阻断，不能宣布整体完成。 |

> 本文件保留 global 审计索引与历史回放记录，不是人类实施手册。新人唯一执行入口是 [`browser-click-acceptance-human.md`](browser-click-acceptance-human.md)；新的点击、状态和清理证据只追加到 `artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl`，本文件不新增平行操作结论。
>
> **2026-09-17 口径收敛**：`browser-click-acceptance-human.md` 已升级为**唯一当前裁决来源**（含业务链路总表、17 个新登记缺口项与 D1–D5 决策）。本文件与两份 change 级 `acceptance-matrix.md`（`content-full-surface-real-replay-acceptance`、`implement-dam-side-content-integration`）自此均为历史输入；与之冲突时以人类手册为准。

## 2026-09-08 当前验收口径

所有环境 manifest 都是一次性 ETL，无 `expected_sha256` 或 manifest hash 校验；运行时唯一事实是数据库 binding/capability projection。导入后不因缺文件/外部摘要阻塞。HMAC 和 S3/OSS secret 继续为服务运行时必需配置。MinIO 仅供本地真实验收，统一 S3-compatible adapter；网络限流归入口网关，DAM 无 Redis 依赖，文件夹任务状态复用 `folder_download_tasks`。下文历史 blocker 须按当前数据库与真实流量复验，不能沿用过期缺失结论。新增 hash/sha256 使用须取得用户明确授权，适用目的限于安全、完整性、幂等；普通文本/种子数据散列门禁为重点反模式。

## 2026-09-07 DAM provider implementation evidence

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| DAM-BOOT-01 Compose 服务与迁移 | 审计 | 通过 | 真实 Compose `dam-migrate`、`dam-api`、`dam-worker`、Content、frontend、PostgreSQL、MinIO 均启动（当前 Compose 已移除无调用方 Redis）；DAM `/health` 与 Content health 200；`dam.alembic_version=009`，重复 `alembic upgrade head` 幂等。 |
| DAM-SEED-01 Golden Seed 投影 | super_admin | 通过 | 复用现有 `content-api` Golden Seed，写入 5 个 Content→DAM binding projection rows、2 个 Workspace/actor 集合与成员能力；manifest 仅用于一次性 ETL，运行时由数据库 binding/capability projection 提供事实，未创建第二用户/密码库。 |
| DAM-ACTOR-02 signed read capability | Content proxy | 通过 | D-02～D-08 GET 将 `actor_id` 纳入 canonical query/HMAC；DAM 按当前 User/WorkspaceMember capability 复读。缺失、撤销、跨 Workspace actor fail-closed；Content proxy 只注入已验证 binding actor。 |
| DAM-PROXY-03 HttpOnly Cookie browser | 内容管理员 | 通过 | Chromium 真实 Content 登录后只存在 `od_access_token` HttpOnly Cookie、`user_email`/`current_workspace_id` UI 状态；无 `access_token`/`dam_token` localStorage，无 Bearer DAM 请求。`/api/v1/dam-proxy/media`、`scripts`、`review-tasks`、`videos` 真实返回 200 合同 envelope。 |
| DAM-CONTRACT-04 C-03/C-04 | Content service | 通过 | typed `ContentGateway`/`dam-proxy` 使用最小白名单脚本投影；脚本来源查询、详情和 media-script PATCH 复用现有客户端/HMAC，不复制私密执行字段。 |
| DAM-PASSWORD-05 projection removal | 审计 | 通过 | migration `008` 删除 `dam.users.hashed_password`；运行时模型、Golden Seed、legacy import SQL 均不再写入密码。历史 auth router 未挂载，仅保留迁移审计引用。 |
| DAM-AI-06 durable tagging | DAM worker | 通过 | 上传 postprocess 持久化 `ai_tag_status=pending`；`process_ai_tagging` worker 以独立 session 执行 `pending→running→completed/failed`，复用现有 Qwen-VL tag writer，失败可重试。 |
| DAM-OSS-07 real upload/three-chain | 联合验收 owner | 通过（本地真实链路） | Golden Seed 双 Workspace 在真实 Compose + MinIO 上完成 proxy policy→S3 upload→confirm、重复引用同一 Content Asset、D-01/D-02 approve→C-01 callback；C-02 deletion receipt、C-03/C-04 读取和跨 Workspace 403 通过。生产 provider 仍通过同一 S3-compatible endpoint/凭据/bucket/region 切换。 |
| DAM-REAL-08 binding ETL/runtime fact | 审计 | 通过 | `content-dam-bindings.v1` 仅作为一次性 ETL 输入；dry-run/apply/reapply 均幂等，导入后删除输入文件仍由数据库 binding/capability projection 解析。未使用 `expected_sha256` 或 manifest hash。 |
| DAM-REAL-09 C-02 lifecycle | Content/DAM worker | 通过 | 真实 DAM delete 写 PostgreSQL outbox，worker 以 HMAC 发送 `media.deleted`，Content receipt 返回 `applied`；事件收据唯一约束承担去重。 |

## 2026-08-26 Content canonical projection 收口

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| AI-SCENE-01 | super_admin | 通过 | 真实设置点击与 Assistant stream `200`；PI 记录安全 `model.selection` trace；原 scene 恢复并 API 复读。证据：`artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl`。 |
| ASSET-AI-01 | super_admin | 通过 | 上传/解析真实终态为 done/completed；无效 model 分支 failed closed 并清空 stale AI 字段；Asset/TaskRun/Offer 文件 DELETE/404、DB=0。 |
| BRAND-02~05 | super_admin | 通过 | disposable Offer-scoped BrandKit 完成资料、颜色/字体、Logo/Asset、voice 有效/无效分支；刷新/API/DB 复读与 DELETE/404 闭环。 |
| DCI-MCP-02 | super_admin | 通过 | Settings 创建 scoped token `201`；exact `/mcp` initialize `200`/JSON-RPC；无 token、撤销后 `401`；token DELETE `204` 且列表无残留。 |
| OFFER-10 | super_admin | 通过 | 真实创建跨页 Offer，点击第 2 页、删除末项、刷新；页码/total/API 复读一致，13 个临时 Offer 全部 DELETE/404。 |
| REPORT-02 | super_admin | 通过 | 真实 Script Writer/Prediction completed snapshot、platform alias binding、metrics/report/Strategy POST/GET 与刷新；内部 fixture 全部 DELETE/404、DB=0。 |
| UI-01 | super_admin | 阻塞 | `/content/publish` 与 capability API `200`，当前 `mode=compat; ready=true; media_reference_enabled=false`，source card 不渲染；未创建来源引用或外部请求。解除：DAM owner 提供 real/ready/source-media binding 后按同一点击链重放。 |

本次 106-ID 最新投影：`verified=98`、`failed=0`、`tested=0`、`blocked=8`。剩余 blocked：`A11Y-01`、`CAP-GATE-04`、`PUBLISH-07`、`SIM-02`、`STUDIO-02~04`、`UI-01`。本节不执行 DAM 审批、平台登录、外发或发布。

## 2026-08-25 Content 页面覆盖补充与失败分流

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| SURFACE-01 `/content/videos` 排除边界 | super_admin | 通过 | 真实 Cookie 点击页面、脚本/图片引导；确认无视频生成控件、无视频任务写入。此结果只证明排除语义，不证明视频能力。证据：`artifacts/browser-replay/20260824-canonical/supplemental-surface-20260825.jsonl`。 |
| SURFACE-02 `/content/proposals` 退场边界 | super_admin | 通过 | 点击退场说明和返回内容工坊；无旧方案提交、附件或审批入口。此结果只证明退场语义。 |
| BRAND-GAP-01 BrandKit 颜色/字体 | super_admin | 通过 | 真实创建、编辑、删除颜色和标题/正文档字体；刷新复读列表与计数；临时 BrandKit/Offer 精确清理并 DELETE/404。 |
| BRAND-GAP-02 Logo 上传/链接/移除 | super_admin | 通过 | 真实上传 Asset、创建链接、刷新复读、移除链接；Asset、BrandKit、Offer 精确清理并 DELETE/404；未写入黄金 BrandKit。 |
| OFFER-GAP-01 素材 file/thumbnail/parse/processing jobs | super_admin | 已测试 | 真实上传 201、file/thumbnail 200、重新识别成功、processing jobs 可复读、刷新和 DELETE/404 通过；worker 未形成稳定 terminal `done/failed` 前不得升为 verified。 |
| PUBLISH-GAP-01 可发布内容/发布历史边界 | super_admin | 边界通过 | disposable review job 进入“可发布内容”，显示“审核通过/仅审核与查看”，不进入“发布历史”；未登录平台、未创建草稿、未外发。确认发送和指标写入仍需既有 local-draft fixture。 |
| REPORT-GAP-01 沉淀方向抽屉 | super_admin | 失败 | 真实点击先暴露 `422 extra_forbidden(interactions)`；移除过时字段后继续暴露 `409 immutable PublishingJob × platform × prediction snapshot binding`。责任：Reports/Strategy fixture 与 Content owner；禁止 mock 或绕过 API。 |
| DEAD-API-01 `media-providers.ts` | Provider owner | 静态已测试 | 仅被自身引用，未被页面或验收链调用；本轮不删除、不补建 Provider 页面，待 owner 决定退役或独立 change。 |

补充执行规则：上述每项均使用当前 Compose、真实 Content Cookie、现有 API/service/contentApi、既有 acceptance fixture；写操作必须执行 API/DB 复读、刷新、失败/重试（适用时）、精确清理和 DELETE/404。补充 ID 不扩大 106 个 canonical `matrix_id` 的分母；状态仍以对应 JSONL 证据为准。

## 2026-08-11 Content-owned continuation fresh browser evidence

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| CONTENT-COOKIE-11 第二 Workspace 两字段保存/刷新/恢复 | super_admin | Content 子项通过 | in-app Browser 使用真实 Cookie 登录；切换第二 Workspace，在“预测设置”保存“人格仿真 + 启用 Persona AI”，刷新复读“当前工作空间覆盖”，点击“恢复继承”复读“快速仿真 + 未启用人格增强 / 全局默认”；临时 override 已清理。 |
| CONTENT-ROUTES-12 内容工坊/发布中心/用户管理 | super_admin | Content 子项通过 | 同一真实 Cookie 复读 `/content`、`/content/publish`、`/admin/users`；页面真实加载，未创建 DAM 外部任务；发布中心显示本地账本空态。 |
| CONTENT-REAL-13 DAM-real/G3-G5 | 联合验收 owner | 已更新 | 当前已存在 active Golden Seed binding projection、real DAM provider、运行时 HMAC/OSS secret 和双 Workspace D/C 流量；仍缺的四角色 Cookie、观测阈值/通知演练及 canary/rollback 继续单独记录。缺 manifest 文件或外部摘要不再作为阻塞条件。 |

## 2026-08-09 LightGBM / Persona 路由验收

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| PRED-MIGRATION-01 prediction snapshot 迁移 | 内容管理员 | 通过 | 运行中 Content PostgreSQL 从 `dam3_content_dam_foundation` 升级到 `pred1_prediction_snapshots`；容器内 `alembic current` 为 head，并只读确认 `prediction_snapshots`、`publishing_prediction_snapshots` 两表存在。 |
| PRED-LIGHTGBM-01 shipped LightGBM | 内容管理员 | 部分通过 | 真实 Oransim `/api/v2/world_model/predict?model=lightgbm_quantile` 返回 200、`model_version=0.2.0-alpha` 和四类 KPI；响应未返回 artifact 已有的 `feature_version=demo_v2`。解除条件：Oransim v2 显式返回 feature version，Content 对响应做相等校验后重放。 |
| PRED-API-01 profile API | 全局管理员 | 通过 | 运行中 API 使用真实全局管理员身份读取 defaults：200 / `lightgbm_fast`；PATCH `lightgbm_sidecar`：422 / `CONTENT_PREDICTION_PROFILE_UNSUPPORTED`，allowed 仅为 `lightgbm_fast`、`lightgbm_persona_accuracy`。 |
| PRED-PERSONA-01 真实 Persona | 内容管理员 | 阻塞 | 使用 Content 当前 active DeepSeek 凭证向 Oransim 发起 request-level Provider 覆盖，响应虽为 200/8 Souls，但全部 `source=mock-fallback` 且无 calibration factor；不得记为 Persona 成功。解除条件：修复/配置可产生 8 条真实 `source=llm` 且零解析失败的 Provider/model，再从 Content TaskRun 重放并核对失败快照/成功快照。 |
| PRED-SETTINGS-01 两个产品 profile | 全局管理员 | 通过 | 2026-08-10 在真实 Cookie 会话点击“预测设置”：保存“人格仿真 + 启用 Persona AI”，刷新复读 `effective=人格仿真/已启用`、`source=当前工作空间覆盖`，点击“恢复继承”后复读 `effective=快速仿真/未启用`、`source=全局默认`。 |
| W4-SETTINGS-01 effective/source 与拒绝态 | 全局管理员 / 非授权用户 | 通过 | 同一真实容器中，管理员完成保存、刷新、恢复继承；临时 Content 用户真实登录后读取 Settings 显示稳定“当前账号无权查看或修改此设置”并隐藏预测写入控件，账号随后已停用。 |
| W4-REPORTS-01 内容互动率与 ROI 语义 | 内容管理员 | 通过 | 真实 Cookie 打开 Reports，切换“公众号”并点击“刷新”；页面显示直接归因 ROI、转化估算独立提示，以及“内容互动率暂不可用”中文原因，不展示 raw/context。 |
| W4-PUBLISH-01 中文指标字典 | 内容管理员 | 通过 | 真实 Cookie 打开 Publish，点击“发布历史”“内容表现”“手工累计表现”“证据”；抽屉仅显示目录中文指标/业务状态/证据存在性，未知 numeric/raw、TaskRun、remote ID、版本和原始错误均未出现。 |
| PRED-BROWSER-API-01 直接 API 证据 | 审计 | 工具阻塞 | 命令：在已登录 in-app Browser 新 tab 导航 `http://127.0.0.1:18081/api/v1/settings/prediction-defaults`；失败原因：浏览器返回 `net::ERR_BLOCKED_BY_CLIENT`，页面沙箱也不提供 `fetch`。未创建第二浏览器会话；已释放全部 tab/lease。解除条件：使用允许同源认证 GET/PATCH 的浏览器 harness，或在现有页面暴露可观察的 API 状态后复验 422 body。 |

### `refine-oransim-provider-settings` operator runbook

1. 只使用 platform global-admin 的真实 Cookie 会话，并在页面选择目标 Workspace；API 复验必须携带与路径 `{workspace_id}` 一致的 `X-Workspace-ID`。不得复制 cookie 到文档、截图、终端输出或 fixture。
2. 先 GET 全局默认和 Workspace A/B；确认响应只含业务 effective/source/override 与安全 config/provider/model/source metadata，不含 key、base URL、token、prompt、card、population、lifecycle 或运行参数。
3. 由全局管理员在既有 `llm_configs` 中轮换/批准真实凭证，把既有 `oransim_prediction/text_llm` scene 绑定到 `https://api.deepseek.com/v1` + `deepseek-v4-flash`；不得建立第二 credential store/client，也不得在 Workspace 写 secret。
4. Workspace A PATCH 安全 Provider/model reference，Workspace B 保持继承；复读 A=`workspace_override`、B=`global_default`。禁用/取消批准/删除 A 引用后，A 必须稳定配置失败且不得换用全局 Provider；恢复配置后 DELETE A override，复读 A/B 都继承全局。
5. 通过 Content `predict.oransim` 发起 `lightgbm_persona_accuracy`，全局运行策略必须为 `LLM_STREAM=0`、8 Souls、完整 JSON、max tokens 4096、temperature 0.7。成功必须同时满足 8 条真实 `source=llm`、零 parse error、factor `[0.8,1.2]` 和 redacted snapshot；HTTP 200、健康页 mock、synthetic benchmark 或 mock/fallback 都不是成功。
6. 复读 snapshot/telemetry：只允许 config/provider/model/source/failure/latency、安全 usage/cost 与 input/card/prompt hash；不得出现完整 card/prompt、`_raw_preview`、base URL、token 或 secret。精确清理 disposable Workspace override/Creation/TaskRun，保留全局 credential 的既有审计历史。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| PROVIDER-DTO-01 extra-forbid 与 secret rejection | platform global admin | 待执行 | PATCH Workspace 分别提交 API key、base URL、token、prompt、population、lifecycle、streaming、temperature、max-token 与未知字段，均须 422 且复读无 override 写入。 |
| PROVIDER-SCOPE-01 显式 Workspace scope | platform global admin | 待执行 | Workspace A 路径只接受匹配的 `X-Workspace-ID`；缺失或使用 Workspace B scope 均 403，workspace admin/普通用户不可读写。 |
| PROVIDER-INHERIT-01 双 Workspace 与 DELETE restore | platform global admin | 待执行 | A 保存 approved+active Provider/model reference 后为 `workspace_override`，B 保持 `global_default`；DELETE A 后 A/B 均继承同一 global scene/default，且全局 credential/scene 未删除。 |
| PROVIDER-CLOSED-01 disabled/unapproved/deleted | platform global admin | 待执行 | A 的显式引用分别变为 disabled、unapproved、deleted 时均稳定 fail-closed，不改绑 active global policy，不产生 Persona KPI。 |
| PROVIDER-PROBE-01 真实 non-streaming 8-Soul | Content worker | 阻塞 | 需要真实可用 Provider 与 `LLM_STREAM=0` 运行环境；必须 8/8 `source=llm`、零 parse error、bounded factor 与 redacted telemetry。无真实 Provider 时保持 blocker，不以 mock/synthetic/fallback 标绿。 |
| PROVIDER-BROWSER-01 real Cookie 页面回放 | platform global admin | 阻塞 | 需要已登录的真实 global-admin Cookie 会话；完成全局/Workspace A/B/恢复继承点击与网络证据。localStorage mock token 或未登录页面不得作为通过。 |

## 2026-08-06 内容工坊信息密度收口

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| WORKBENCH-CLARITY-01 视图专属控件 | 内容管理员 | 待执行（环境阻塞） | 静态测试已确认创作列表显示筛选、发布前确认只显示一个批次入口、审核队列不显示二者；Docker Linux 引擎未启动，等待真实容器后用真实 cookie 回放。 |
| WORKBENCH-CLARITY-02 内容级预估与仿真入口 | 内容管理员 | 待执行（环境阻塞） | 现有 review API/提交 API 不变；界面标注“内容级预估回报”，达人测算仅跳转既有策略仿真，不宣称已重算。 |
| OFFER-CLARITY-01 策略关联扁平列表 | 内容管理员 | 待执行（环境阻塞） | 四个二级组改为标题 + 分隔行，保留增删 API、空态和主“策略素材与选题”边界；待桌面/窄屏浏览器确认。 |
| COPY-CLARITY-01 空结果与商品占位文案 | 内容管理员 | 通过（静态） | 脚本空结果句补全中文句号；商品名称/页面内容/链接占位改为任务导向，不含示例 URL 或省略号。 |

## 2026-07-31 Content-owned 修复 fresh 复验

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| WORK-05 manual/content_studio 显式仿真 | 内容管理员 | 通过 | run `acceptance-sim-final-1785464876340` 两个 create 均 `prediction_status=not_started`，初始 review/TaskRun=0；manual UI 显示“当前 Creation 未仿真”。 |
| WORK-05 显式异步与重复提交 | 内容管理员 | 通过 | UI 点击后两次公开 POST 复用 review `00841a04-cca3-4315-8048-8f8ae4e28016`；worker 仅完成 TaskRun `53ef8541-70e5-4e79-be31-682711768fbe`，UI 显示“重新评审/建议通过/low”。 |
| WORK-06 Creation 子记录清理 | 内容管理员 | 通过 | 本轮 4 个 Creation 均公开 DELETE 204、逐 ID GET 404；DB Creation/review/TaskRun=0，策略页 UI 无匹配标题。历史 orphan 1343/3 保持只读。 |
| BROWSER-02 冷重建与宿主 build 隔离 | 审计 | 通过 | Content 子项：base Compose 显式挂载 `content_pgdata` 与 `frontend_next`；冷重建 healthy，宿主另行 `pnpm build` 后 login/content/publish 共 39 个 HTML 引用 chunk 全 200。 |
| BROWSER-02 三浏览器强刷 | 内容管理员 | 阻塞 `ISSUE-55` | 当前仅 in-app Browser 三次刷新标题/DOM稳定；缺 fresh Firefox/WebKit 当前构建强刷，不沿用旧证据。 |
| UI-01 card/控件复用 | 内容管理员 | 通过 | 内部子项复用 Button/buttonVariants、Asset card token；Content lint 0 error，390×844 发布中心加载。 |
| A11Y-01 real-only 三控件键盘 | 内容管理员 | 阻塞 `ISSUE-57` | compat 不渲染三个 real-only 控件；当前 in-app Browser 键盘注入对基线侧栏按钮同样只 focus 未 activation，不能判应用真实通过。待 `[B-DAM]` 和可用三浏览器键盘 harness。 |
| SHELL-05 钱言AI metadata | 内容管理员 | 通过 | `/login`、`/content`、`/content/publish` SSR 分别为“登录/内容工坊/发布中心 | 钱言AI”；发布中心客户端进入和三次刷新一致。 |
| DCI real/D/C/G3～G5 | 联合验收 | 阻塞 | `[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]/[B-DAM-UI]` 未解除；未创建 callback、remote ID、素材/成片或 compat 模拟 real 成功。 |

清理：run `acceptance-sim-final-1785464876340` 及前一轮两个 Creation 已公开精确删除，GET 404，DB/UI 残留 0。中途 Compose 自动 override 仅临时挂空 `dev_pgdata`，原验收卷未删除；已用显式 base Compose 恢复 `content_pgdata` 并复读 22 个用户。

## 2026-07-30 Content / DAM 三链路浏览器验收 ID

> 本节是 `implement-content-side-dam-integration` 新增的 Content-owned 验收入口。必须使用真实 cookie；Content 页面只访问 `/api/v1/*`，不得使用 `dam_token`、浏览器直连 DAM、内联 mock 或失败后模拟成功。当前只完成实现与自动化门禁，真实 provider、两个真实 Workspace binding 和联合环境尚未提供，因此下列 real 项保持待执行/阻塞，不能以确定性 stub 升级为浏览器通过。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| DCI-COMPAT-01 兼容审核 | 内容管理员 | 待执行 | `DAM_INTEGRATION_MODE=compat`；从现有内容工坊提交完整 review batch，仍只复用 compatibility job，不出现来源素材/已审核成片区域，不调用 D-01～D-08。 |
| DCI-REAL-00 前置失败 | 内容管理员 | 待执行 | `real` 缺任一 migration、binding、base URL、current/previous key、worker 或 contract probe 时，页面显示业务化未就绪；送审、素材引用、成片创建均停止，不能回落成兼容成功。 |
| DCI-REAL-01 审批状态 | 内容管理员 | 阻塞 `[B-DAM]` | 已绑定 Workspace A 提交后依次看到 queued/sending/delivered/pending；真实 C-01 approved/rejected 后只单调进入 confirmed/rejected，刷新保持，失败不得建立平台 TaskRun。 |
| DCI-REAL-02 素材软引用 | 内容管理员 | 阻塞 `[B-DAM]` | 在现有发布中心素材区域引用 available 来源素材；刷新后仍由现有 Asset card/file/thumbnail 展示，首次来源标签可见，本地改签后来源刷新不覆盖；页面和网络记录无短期 URL。 |
| DCI-REAL-03 成片单选 | 内容管理员 | 阻塞 `[B-DAM]` | 只允许选择一条 approved+available 成片并创建新的 confirmed video PublishingJob；原脚本 job 不变、无第三次审批，多选/失效/漂移时按钮阻断且无草稿 TaskRun。 |
| DCI-TENANT-01 Workspace A 允许路径 | Workspace A 内容管理员 | 阻塞 `[B-ID-DATA][B-DAM]` | 使用 Workspace A 真实 cookie，只能看到 A 的来源素材、脚本和成片；所有跨域投影使用 A 的已验证 binding。 |
| DCI-TENANT-02 Workspace B 拒绝路径 | Workspace B 内容管理员 | 阻塞 `[B-ID-DATA][B-DAM]` | 用 Workspace B cookie 尝试访问 A 的 Content ID/DAM 来源时返回 403/404，页面不泄露标题、remote ID、HMAC、内部 stage 或错误 payload。 |
| DCI-REAL-04 撤销与删除 | 内容管理员 | 阻塞 `[B-DAM]` | 排队后撤销 User/Workspace binding、删除来源素材或让成片版本漂移；刷新/重试均保持 pending/failed/不可用事实，不发送、不执行、不模拟成功。 |
| DCI-REAL-05 重放与刷新 | 审计 | 阻塞 `[B-DAM]` | C-01/C-02 exact event replay 返回首次安全结果且 `duplicate=true`；乱序事件不覆盖新版本，confirmed/rejected/deleted 终态不反转。 |

## 2026-07-30 当前 worktree 未覆盖业务链路扩展审计

> 本表是本次新证据的执行记录，优先于本文件中的历史同类“通过”。只使用当前 worktree、当前镜像、真实 cookie、公开 API/Swagger 与 disposable fixture；没有输出 cookie、token、secret、remote ID 或原始 Workspace ID。`CRITICAL` 不能进入生产联合 Gate。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| DCI-COMPAT-01 发布中心 compat 状态 | 内容管理员 | 通过 | Chromium 真实 cookie：`GET /api/v1/publish/dam-integration-status` 200，状态为 compat/ready；发布中心未出现 real 成片/来源素材区域，未创建外部任务。 |
| DCI-REAL-00 缺前置 fail-closed | 审计 | 通过（安全拒绝） | 临时 real 且缺密钥/探针时 API 以 `DAM_REAL_PREFLIGHT_FAILED` 退出；恢复 compat 后 health 200。 |
| DCI-REAL-06 Compose worker 前置 | 审计 | 失败 `ISSUE-48 CRITICAL` | API service 固定 `CONTENT_API_EMBEDDED_WORKER=false`，而 real guard 要求 true；即使注入 HMAC/base URL 仍在启动期拒绝。 |
| DCI-REAL-07 Compose probe 变量 | 审计 | 失败 `ISSUE-49 CRITICAL` | guard 使用 `DAM_CONTRACT_PROBE_VERIFIED`，Compose 仅导出 `DAM_CONTRACT_PROBE_OK`；当前部署无法满足 probe 前置。 |
| DCI-REAL-08 real job 手工确认/拒绝 | 内容管理员 | 失败 `ISSUE-50 CRITICAL` | legacy confirm/reject 未排除 `review_mode=dam_real`，有 job 权限的 Content 用户可绕过 C-01 签名回调。 |
| DCI-REAL-09 工坊 real 状态文案 | 内容管理员 | 失败 `ISSUE-51 CRITICAL` | 工坊未消费 integration-status，仍固定宣称“已审核待发送/可创建平台草稿”；与 real queued/delivered/pending 状态机冲突。 |
| DCI-REAL-01~05 / DCI-TENANT-01~02 | Workspace A/B 内容管理员 | 阻塞 `[B-DAM][B-ID-DATA]` | 无两个 verified binding、真实 DAM endpoint 和合法 probe/worker 前置；未制造 callback、remote ID、跨租户写入或模拟成功。 |
| DCI-OPS-01 旧 DAM 运行时变量 | 审计 | 通过 | 当前 API container 中旧 `DAM_CALLBACK_KEY`、`DAM_REVIEW_TASKS_PATH` 均未出现，compat health 正常。 |
| DCI-MCP-02 MCP 2.0 初始化 | 审计 | 通过（协议） | JSON-RPC `2.0` initialize 200，协商 `2025-06-18`；未复现启动解析回归。 |
| DCI-MCP-01 MCP 未令牌开放 | 审计 | 失败 `ISSUE-52 CRITICAL` | 当前 `ALLOW_OPEN_ACCESS=true`，无 MCP token 仍可 initialize；必须在生产联合 Gate 前改为 token-required 并重测。 |
| WORK-05 手工 Creation 写入放大 | 内容管理员 | 失败 `ISSUE-53 WARNING` | disposable Creation POST 201 同时写入约 29,809-byte Oransim prediction 与 completed simulation review；简单草稿产生隐藏重计算和 payload 放大。 |
| WORK-06 Creation 删除子记录 | 内容管理员 | 失败 `ISSUE-54 CRITICAL` | Creation `0a592b32-7566-48b9-ac61-7c47751dc3ac` DELETE 204/GET 404 后遗留 review `ccc47c33-cbaa-455f-b3d3-d26ce5d0368a`；审计已按唯一 creation_id 删除该 1 条孤儿并 DB 复读 0。 |
| BROWSER-02 静态产物刷新 | 内容管理员 | 失败后恢复 `ISSUE-55 WARNING` | 首轮 Next chunks 404，SSR 登录可见但不可交互；重建 frontend/Nginx 后恢复。需要避免共享 `.next` 与长驻 `next start` 的不一致窗口。 |
| BROWSER-03 三浏览器只读子集 | 内容管理员 | 通过 | Chromium、Firefox、WebKit 均真实登录并到达 `/content/publish`；Firefox/WebKit 无 console error。该结果不外推 real 写入。 |
| MOBILE-03 390×844 图文工坊 | 内容管理员 | 通过（只读） | 主题、选择器和关键参数可见，无横向遮挡；未触发 LLM/外部写入。 |
| UI-01 来源素材 card 视觉规范 | 内容管理员 | 建议 `ISSUE-56 SUGGESTION` | 新 card 缺 `bg-white rounded-xl shadow-sm` 约束组合。 |
| A11Y-01 新增动作键盘反馈 | 内容管理员 | 失败 `ISSUE-57 WARNING` | 加入成片、选择成片、引用素材控件缺明确 focus/active 反馈。 |
| SHELL-05 页面 metadata | 内容管理员 | 建议 `ISSUE-58 SUGGESTION` | `/login`、`/content`、`/content/publish` 都显示 `Create Next App`，未提供业务标题。 |

清理结果：fixture API/数据库/UI 均已复读删除；Creation GET 为 404，内容工坊刷新无匹配标题，相关 review 孤儿精确删除后数据库计数为 0。该 review 手工补偿不能计为产品 cleanup 通过。

> **2026-07-18 第二轮全量 Content 验收（当前最高优先级）：** 三个定向修复 change 的证据继续有效，但全量归档门禁未通过。新增真实失败为 `ISSUE-29/OFFER-06` Asset 搜索 500（混合 `tags_json` 触发 PostgreSQL `jsonb_each` 错误）、`ISSUE-30/KOL-02` 合法 relation POST 后合作名单仍为 0、`ISSUE-32/KOL-02 cleanup` 残留一条 Workshop KOL fixture；`ISSUE-31/ASSIST-02+SET-04` 为 SSE 后 asyncpg closed connection 的跨域稳定性告警。当前栈固定为 API `18001`、Nginx `18081`、PG `55443`、Oransim `18003`，OpenAPI `215 paths / 274 schemas`。完整裁决见 `openspec/changes/content-full-surface-real-replay-acceptance/verify-report-second-round-20260718.md`；下方历史通过表和旧端口不得覆盖本段。

> 第二轮静态/契约基线：后端 `264 passed, 2 skipped`，前端静态 `148/148`，TypeScript 与四个 change strict validate 通过；页面仍统一复用 `frontend/src/lib/api/*`、`contentApi`、`publishApi`、SWR 和既有组件，无页面内原生请求层。旧 Playwright 中“专属知识”、Review channel、发布中心 channel CRUD、delivered review job、SSE 必须自动产 Memory candidate 均为 superseded 测试口径，需更新后再做一次不分段、不排除的全量回放。

> 2026-07-18 设置安全回放补充：`SET-01/02/03/06/07/10`、`SHELL-01` 绑定 `ISSUE-01/02/04/05/06/07/08/28`。本轮必须使用真实 cookie；设置写入仅使用 `acceptance-` disposable fixture，按“真实请求 → 持久化 → API 复读 → 浏览器刷新 → 清理”顺序执行。只记录请求摘要、业务状态、精确 ID 和证据路径，不记录 secret、cookie、token-like URL、原始用户/Workspace ID、宿主命令或 executor/debug ref。

> 2026-07-18 Feishu acceptance probe 补充：`ISSUE-07/SET-07` 已完成一次真实环境探针。通过现有 `feishu_bot` health check 与 `FeishuBotAdapter` 发送一条标题/正文均带 `acceptance-` 前缀的消息，HTTP `200` 且 Feishu body 无错误；不创建 PublishingJob、TaskRun、remote ID，不执行真实群消息删除。固定 disposable channel ID 为 `f3a5c8e1-0718-4c00-8000-000000000007`，数据库复读只证明 `enc:v1:` 密文前缀，随后 `status → cleanup → status` 行数回到 0。真实 webhook URL 只在本机 `.env`，不进入代码、截图、日志或文档。

> 2026-07-18 最终设置安全回放：`SET-06` 的真实 Feishu config 404 不仅隐藏审批提交态，也隐藏 App ID/Secret 保存表单；页面只显示未配置空态和重新检查动作。`SET-07` 服务层回归覆盖 body `ok=false`、上游 404、网络失败，均不得显示“正常启用”。本段和上方当前回放补充优先于下方历史记录。

## Feishu acceptance probe / 环境证据

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| SET-07 `feishu_bot` health + 真实发送 | 管理员 | 通过 | health `ok=true`；真实 Feishu 请求 HTTP `200`、body 无错误；`ok=false`/非 2xx/body error 仍由服务层保持失败。绑定 `ISSUE-07`。 |
| Feishu seed 幂等与持久化复读 | 审计 | 通过 | 两次 seed 只保留固定 `acceptance-feishu-probe` channel；数据库只复读 `enc:v1:` 和 `endpoint_encrypted=true`，不输出 URL。 |
| Feishu fixture 精确清理 | 审计 | 通过 | cleanup 后固定 channel 行数为 0；真实群消息不执行删除命令，探针本身以 `acceptance-` 前缀隔离。 |
| Oransim 源码与当前 worktree 挂载 | 环境审计 | 已解除路径阻塞 | 真实源码 `C:\Users\24965\Desktop\oransim`；API 挂载 `../../apps/api/content/app`，frontend 挂载 `../../frontend`，Nginx 挂载当前 `nginx.dev.conf`。本次只 restart API/frontend/Nginx，未声称全量 `--build`。 |
| 默认后端与测试数据库基线 | 测试审计 | 已区分 | 本机默认同步 `psycopg2` 不能作为 async 测试通过依据；相关回归显式使用 `sqlite+aiosqlite`，Docker API 使用 `postgresql+asyncpg`。 |
| Feishu change 全量回归边界 | 审计 | 部分通过 | 后端正确目录、显式 `sqlite+aiosqlite` 为 `237 passed / 2 skipped`；前端静态 `136/136`；设置定向浏览器 `2/2`；浏览器全量 `34 passed / 2 failed / 25 did not run`（与本 change 无关的 KB-QA setup 超时、Oransim script history 缺已完成预测）。这些不归因于 `ISSUE-07/SET-07`，因此本 change 不宣称全量浏览器绿色。 |

## 设置安全回放固定检查项

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| SET-01 LLM/协作私密投影 | 管理员 | 通过 | 真实响应和 DOM 只含业务状态/presence；无密钥尾部、token-like 分享 URL、复制动作。证据 `output/playwright/settings-security-replay-evidence.json`。绑定 ISSUE-01。 |
| SET-02 disposable 凭证保存、复读、激活、删除 | 管理员 | 通过 | fixture 精确 ID、持久化读回和最终 GET 为空；密钥不留证。证据同上。绑定 ISSUE-04。 |
| SET-03 空凭证/上游失败校验 | 管理员 | 通过 | 空凭证真实 400、无 `Bearer` 技术错误且不写入；后端覆盖 404/网络业务映射。绑定 ISSUE-05。 |
| SET-06 飞书未配置/探针失败空态 | 管理员 | 通过 | 真实 404 显示未配置/不可用；无 App ID/Secret 保存表单、审批提交态或隐藏自审通道，只保留重新检查；证据 `output/playwright/settings-security-state-evidence.json`、`output/playwright/settings-security-publishing-empty-after-fix.yml`。绑定 ISSUE-06。 |
| SET-07 渠道 body `ok=false` 与真实 acceptance probe | 管理员 | 通过 | 服务层回归覆盖 `ok=false`、404、网络失败且不改写 readiness；真实 `acceptance-` Feishu probe 收到 HTTP `200` 且 body 无错误，页面不显示错误成功态。绑定 ISSUE-07；不代表平台发送/草稿完成。 |
| SET-10 日志/版本退场边界 | 管理员 | 通过 | 日志/版本真实请求 200；无 cookie key/secret/原始标识/宿主命令/debug ref；版本核查有反馈。证据同上。绑定 ISSUE-08。 |
| SHELL-01 390×800 设置 Tab | 内容管理员 | 通过 | 真实浏览器所有 Tab 可达，活动项可见，`scrollWidth=390=clientWidth`；截图 `output/playwright/settings-security-replay-mobile.png`。绑定 ISSUE-02。 |

> **2026-07-18 当前回放补充（优先于下方历史记录）：** 真实失败以 `openspec/changes/content-full-surface-real-replay-acceptance/issue-matrix-20260718.md` 为准；本轮不把历史“通过”段落当作当前运行态。小红书/公众号在新的 replay changes 中只读，不创建新草稿、不代发、不恢复 public poll/candidate/metrics 自动链；支持路径是用户平台侧发送后记录 `user_confirmed_sent`，再用现有 metrics PATCH 写入手工累计快照。允许 `acceptance-` disposable Content fixture，但必须通过现有 API/服务或审计 factory 创建、按精确 ID 复读和清理，不能伪造平台 remote ID、平台发送或 Provider completed。设置、工作台/Studio、发布/报告/助手分别按对应 OpenSpec change 的受影响矩阵 ID 回放，最后才做全量回归。

## 2026-07-18 发布/报告/仿真/助手定向回放规则

本节绑定 `ISSUE-23/24/25/26` 与 `PUBLISH-02`、`PUBLISH-05~07`、`REPORT-02`、`SIM-02`、`ASSIST-01~04`，优先于下方历史记录。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| PUBLISH-02 无账号/无合法草稿阻断 | 内容管理员 | 通过（安全阻断） | 当前 worktree 真实页面显示无可用平台账号、默认方式为草稿；不生成平台草稿、remote ID 或发送成功。证据 `openspec/changes/fix-content-publish-acceptance-fixture-gaps/evidence/acceptance-replay-20260718.md`。 |
| PUBLISH-05/06/07 手工确认与累计指标 | 内容管理员 | 通过 | `acceptance-20260718-publish-assistant-replay` 两次 confirm-sent 幂等、metrics PATCH/API 复读、刷新 DOM 和精确清理闭合；不改写历史 job。 |
| REPORT-02 报告/ROI | 内容管理员 | 通过 | fixture 有效 ROI 页面证据；后端同时验证零成本非 ROI 与空态，删除后目标 API 为 `404`。 |
| SIM-02 策略仿真 Review | 内容管理员 | 通过 | 只刷新 fixture Creation/Offer，DOM 读到持久化 verdict；真实 Offer 基线未变，清理无残留。 |
| ASSIST-01~04 线程/SSE/记忆 | 内容管理员 | 通过 | fixture 线程 SSE、刷新复读、归档/删除、Memory accept/reject 均有 DOM/API/持久化证据，清理后目标 GET 全为 `404`。 |
| 小红书/公众号 Profile 只读列表/详情/已发送/统计 | 内容管理员 | 阻塞 | 列表/详情 GET 可读但账号状态为 expired/unverified；当前 Content 没有安全的已发送/统计只读 Profile 面，未执行 login/verify/任何写操作。解除条件见 change evidence。 |

定向回放的统一顺序为：真实 cookie 请求 → 精确 fixture ID → 数据库/API 复读 → 浏览器刷新复读 → 动作失败/幂等分支 → 精确清理（可重试）→ 删除后读回。证据只能记录请求摘要、业务状态、精确 ID、DOM/SSE 结果和残留 ID；不得记录 secret、cookie、remote ID、local key、actor/workspace 原始标识、raw CLI 或宿主调试信息。真实小红书/公众号 Profile 在本 change 只做列表/详情/已发送/统计只读检查。
> **Provider 前置：** 图片真实回放使用 Right Codes OpenAI-compatible 异步路径：提交 `/draw/v1/images/generations`，站点级轮询 `/v1/tasks/{task_id}`；密钥只从运行时 secret store/out-of-band 注入，禁止写入 `.env`；默认模型 `gpt-image-2`，可配置覆盖。Provider 未 ready 或 bounded timeout 时保持阻塞，不使用 placeholder job 判通过。

## 2026-07-18 设置安全回放（fix-content-settings-security-replay-gaps）

> 本节绑定 `ISSUE-01/02/04/05/06/07/08/28` 与 `SET-01/02/03/06/07/10`、`SHELL-01`。结果必须按真实 cookie 请求 → 持久化 → API 复读 → 浏览器刷新 → 精确清理顺序记录；只允许 `acceptance-<run-id>-...` disposable fixture。任何密钥、cookie、token-like URL、原始账号/Workspace 标识、宿主命令、executor debug ref 和平台 remote ID 都不得写入证据。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| SET-01 私密字段与未接入协作空态 | 管理员 | 通过 | API/DOM 只保留 `has_key`、配置 presence 和明确未接入文案；无密钥尾部、token-like URL 或复制动作。证据 `output/playwright/settings-security-replay-evidence.json`。 |
| SET-02 disposable LLM 配置保存、复读、激活、删除 | 管理员 | 通过 | 记录请求摘要、精确配置 ID、持久化复读和最终 GET 404；密钥只在进程内生成。证据同上。 |
| SET-03 空凭证、上游 4xx/404、连接失败 | 管理员 | 通过 | 空凭证真实 400，不发出 `Bearer ` 请求或落库；页面显示稳定业务错误，后端回归覆盖上游 404/网络失败。 |
| SET-06 Feishu 未配置/探针失败空态 | 管理员 | 通过 | 404/400 显示未配置/不可用，隐藏或阻断审批表单，不创建隐藏 self-review 通道；证据 `output/playwright/settings-security-state-evidence.json`。 |
| SET-07 渠道 body `ok=false` 与真实 acceptance probe | 管理员 | 通过 | 失败后保持未就绪；真实 acceptance probe health `ok=true`、HTTP `200` 且 body 无错误。探针只证明 webhook 接收，不创建 job/TaskRun。 |
| SET-10 日志/版本面板 | 管理员 | 通过 | 日志为安全投影；版本只读检查有请求反馈，移除旧升级/debug/宿主命令；证据 `output/playwright/settings-security-state-evidence.json`。 |
| SHELL-01 390x800 设置 Tab | 管理员 | 通过 | Tab 标签可达、active tab 可见，`scrollWidth=390=clientWidth`；截图 `output/playwright/settings-security-replay-mobile.png`。 |

> 范围：统一内容中台默认 `docker/content` stack 下的真实浏览器点击验收。
> 表头固定为"检查项 / 角色 / 结果 / 备注"。执行时在"结果"列填写 `通过`、`失败` 或 `阻塞`。
> 双平台当前总口径（2026-07-16）：Content 内部编排已完成；小红书与公众号只提供草稿、同账号人工交接、公开内容只读确认和指标回传，公域自动直发未完成且不属于当前产品范围，任何真实发送必须由用户亲自操作。
> 当前安全复核（2026-07-15）：此前关于宿主 noVNC `16080`、公众号 AppID/AppSecret、fake/direct capability 和“handoff 已通过”的记录已废弃。当前验收必须证明宿主无 noVNC/VNC 端口、同源 gateway 单次 token 与持续租约校验、账号级进程和 DevTools 存活、noVNC 静态资源 sidecar 健康、worker 空闲回收、生产安全日志，以及两个平台均只显示云端扫码与创建草稿。真实平台验收仍因没有用户提供的公众号和小红书登录账号而阻塞，不得用 mock、fake runner 或占位 remote id 替代。
> 当前验收基线（2026-06-04 收口后）：只使用默认 `docker/content/docker-compose.yml` stack，API `127.0.0.1:8001`、PG `127.0.0.1:55433`、nginx `127.0.0.1:8081`、Oransim `content-oransim-1`，本机生产 Next 前端 `127.0.0.1:3005`，并通过 `CONTENT_API_INTERNAL_URL=http://127.0.0.1:8001` 走同源 `/api/*` rewrite。若本地 `.env` 将 API 映射到其他端口（例如 `18001`），Next 必须同步使用对应的 `CONTENT_API_INTERNAL_URL`；Compose 内置前端使用 `http://api:8000`。能力探针必须通过该同源 rewrite 返回真实认证响应，失败时设置页保留小红书选项并阻断保存，不得用过滤或模拟能力掩盖。旧独立验收 project 仅作为历史执行记录，不再作为当前验收基线。
> 当前运行状态（2026-07-15）：当前 worktree 栈已在 API `127.0.0.1:18001`、PostgreSQL `127.0.0.1:55443`、Nginx `127.0.0.1:18081` 重建成功，本机 Next `127.0.0.1:3005` 已显式使用 `CONTENT_API_INTERNAL_URL=http://127.0.0.1:18081`。OpenCLI 1.8.4、Chromium、x11vnc、Profile 可写、固定 worker identity 和 noVNC 静态 sidecar readiness 均为真；宿主 `127.0.0.1:16080` 连接被拒绝，未认证同源 gateway 返回 401。真实扫码、验证和平台草稿仍需用户账号完成，不得沿用旧 worktree 或历史截图判定通过。
> 当前待收口批注：2026-06-07，真实平台 `127.0.0.1:3020` 批注确认 `/content/brands` 产品服务级品牌规范卡片配色规则需数据驱动：多颜色用渐变、单颜色用单色卡片，禁止展示层写死；文本内容生成和智能问答必须复用后端真实流式能力并增量显示；点击 `/content` 出现 `TopicStudioRealPage` React Client Manifest 报错时，需先清理 Next/Turbopack dev cache，再通过真实浏览器点击 `/content` 与 `/content/topic` 复验。
> 最终全量复跑：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，执行 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/browser-acceptance.spec.ts tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --reporter=line --retries=0`，结果 `34/34` 通过；执行 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --reporter=line --retries=0`，结果 `24/24` 通过。
> 最新补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，使用 `acceptance-admin@example.com / Acceptance123!` 真实 cookie 登录 `/admin/users`，`content-partial-capability-acceptance.spec.ts` 新增 `admin users page completes account and Workspace lifecycle from real clicks` 并已纳入全套 `24/24` 通过。覆盖账号列表读取、创建临时账号、搜索过滤、Content 管理员权限切换与恢复、启停与恢复、Workspace 改绑与恢复、管理员重置密码、`DELETE /api/v1/admin/accounts/{id}` 停用语义；`admin/accounts` 与 `workspaces` 均走真实 API，无 mock、无模拟成功 fallback。截图证据保存于 `studio-screenshots/content-capability-audit-2026-06-04/10-admin-workspace/`，临时 `acceptance-admin-ui-*` 数据已清理。
> 截图复验：2026-06-07 内置浏览器打开真实前端 `http://127.0.0.1:3005/content/script`，确认页面显示“脚本创作工作室”和“一键批量生成分镜脚本”，`scrollWidth=viewportWidth=1280`，截图保存为 `studio-screenshots/content-capability-audit-2026-06-04/script-page-final-smoke.png`。
> 最新补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，修复脚本 batch 前端等待窗口与旧回放脚本漂移后，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --grep "script studio starts real generation" --reporter=line --retries=0`，结果 1/1 通过。覆盖脚本工作室真实点击发起 `POST /api/v1/ai/script-writer/generate/stream`、新增 Creation、TaskRun `predict.oransim`、Creation `prediction_status=completed`、`oransim_prediction.status=done` / `roi_p50` 回写，以及页面历史“预估回报 / 已完成”展示；临时 Creation 已由测试清理。
> 上一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "feedback entry|review-list detail|script Creation advanced editing" --reporter=line --retries=0`，结果 3/3 通过。覆盖 Feedback 本地邮件替身提交、Review List 同 Workspace `feishu_bot` 提交、Creation 高级编辑 section save/refine/B-roll suggestion/B-roll regenerate；本轮据此收敛审计 HTML 中后端已有能力前台化旧汇总状态，并保留 quota / usage / content audit 未前台化差距。
> 上一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "assistant memory candidates|KOL page creates|video exclusion page" --reporter=line --retries=0`，结果 3/3 通过。覆盖 Assistant 记忆候选编辑/接受/拒绝、KOL 页面新增达人档案与合作关系、视频排除页边界与跳转；本轮据此收敛审计 HTML 中 Phase 4 Assistant、KOL 与视频排除边界旧汇总状态。
> 上一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "offer asset tab creates|offer strategy tab creates|reports page saves" --reporter=line --retries=0`，结果 3/3 通过。覆盖商品素材 Tab 文案素材 copy/search/slices/delete、商品策略 Tab Strategy Unit 新增/编辑/删除、Reports 沉淀方向保存 Strategy Unit；本轮据此收敛审计 HTML 中 Phase 3 策略、素材二次打标和报告回流旧汇总状态。
> 上一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "offer memory tab manages" --reporter=line --retries=0`，结果 1/1 通过；复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --grep "image studio replays" --reporter=line --retries=0`，结果 1/1 通过；运行 API `http://127.0.0.1:8001/openapi.json` 返回 `188` paths / `247` schemas。覆盖 Offer Memory 手动记忆增改停启删、图片工作室 brief/poster/参考素材/lineage/refine/delete，以及 OpenAPI 契约基线复核；本轮据此收敛审计 HTML 中 Offer Memory、Phase 2 图片旧缺口和静态 OpenAPI 旧状态残留。
> 上一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "settings page clicks|offer creation wizard|sidebar entries replay" --reporter=line --retries=0`，结果 3/3 通过。覆盖设置页真实配置探针、Offer 创建向导真实推断/创建/Knowledge 写入并清理、Content 侧栏 12 个入口真实点击；本轮据此收敛审计 HTML 中设置/基线、Offer 和前端入口旧 `已接线可用` 状态残留。
> 上一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "confirms a delivered review job|rejects a delivered review job|saves a new Strategy Unit" --reporter=line --retries=0`，结果 3/3 通过。覆盖发布页 delivered review job 真实点击确认、回传指标并删除，发布页 delivered review job 真实点击驳回并删除，以及 Reports 基于真实 Oransim 预测 Creation + 临时发布回流打开“沉淀方向”抽屉并保存 Strategy Unit；临时 publish job、Strategy Unit、必要时创建的 review channel 均由测试清理，历史 Creation 不删除。
> 上一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "Strategy Unit|temporary channel|prediction-vs-actual" --reporter=line --retries=0`，结果 3/3 通过。覆盖商品策略 Tab Strategy Unit 新增 / 编辑 / 删除、发布页临时渠道创建 / 删除、Reports 日期与渠道筛选真实查询；临时 Strategy Unit 与发布渠道均由测试清理。本轮同步修复策略 Tab 有既有方向时“新建”被自动选择逻辑拉回编辑态的问题。
> 再上一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "sidebar entries replay|creation center deletes|offer memory tab manages" --reporter=line --retries=0`，结果 3/3 通过。覆盖 Content 侧栏 12 个入口真实点击、创作中心临时 Creation 页面删除、Offer 记忆 Tab 新增 / 编辑 / 暂停 / 恢复 / 移除；临时 Creation 与记忆均由测试清理。
> 更早一轮补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "KOL page creates|proposal retirement page|video exclusion page" --reporter=line --retries=0`，结果 3/3 通过。覆盖 KOL 页面新增达人档案与新增合作关系、Proposal 旧口径退场页跳转创作工坊、Video 排除页跳转图片工作室；临时 KOL relation/profile 均由测试清理。
> 更早补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "settings page clicks|brandkit detail saves|offer asset tab creates" --reporter=line --retries=0`，结果 3/3 通过。覆盖设置页真实配置探针、BrandKit 详情页保存、商品素材 Tab 新建文案素材 / 搜索 / 片段抽屉 / 删除，临时 Offer、BrandKit、素材均由测试清理。
> 更早补验收：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，复跑 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "review-list detail|publish page creates|offer strategy tab" --reporter=line --retries=0`，结果 3/3 通过。覆盖发布前确认详情读取与 `feishu_bot` review 通道提交、发布页创建 `feishu_approval` failed job 且不冒泡 500、商品详情策略 Tab 推荐知识/素材绑定与移除，临时 Creation/job/channel/asset 均由测试清理。
> 最近执行：2026-06-07，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，使用 `acceptance-admin@example.com / Acceptance123!` 真实 cookie 登录；`pnpm -C frontend typecheck` 通过；`ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --grep "KB-QA streams|assistant memory" --reporter=line --retries=0` 结果 2/2 通过；`ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --grep "image studio replays" --reporter=line --retries=0` 结果 1/1 通过。已补齐 KB-QA 流式 `/ask/stream`、Assistant 记忆编辑/接受/拒绝、图片工作室 brief/poster/参考推荐/lineage/refine/delete 真实浏览器点击回放；图片慢线按真实请求发出与 job 落库轮询验收，临时 `acceptance-image-*` / “验收模板海报主卖点*”job 已通过真实 DELETE 清理。
> 最近执行：2026-06-06，默认 `docker/content` stack + 当前源码 Next dev `127.0.0.1:3005`，使用 `acceptance-admin@example.com / Acceptance123!` 真实 cookie 登录，执行 `pnpm -C frontend typecheck` 通过；执行 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/browser-acceptance.spec.ts tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --reporter=line`，结果 33/33 通过；执行 `ACCEPTANCE_BASE_URL=http://127.0.0.1:3005 pnpm -C frontend exec playwright test tests/content-partial-capability-acceptance.spec.ts --config tests/playwright.config.ts --reporter=line`，结果 7/7 通过。已通过 Offer 创建弹窗真实推断、Offer 创建与 Knowledge 写入，KB-QA 页面点击并返回真实回答/引用、Feedback 本地邮件替身 204、Review List feishu_bot review 通道提交 201、发布页 feishu_approval 失败任务创建 201、策略 Tab 推荐知识/素材绑定与移除 201/204、Creation 高级编辑 section update/refine、B-roll 素材建议和 B-roll 重写。后端窄测 AI/Offer/B-roll/知识推断相关 64/64 通过，publish/feishu/review-list/strategy 相关 22/22 通过；真实 API 回放确认发布任务创建不再 500，而是返回 failed job 并持久化 `last_error`。覆盖登录、默认 stack 健康、当前管理员、12 个侧栏 Content 页面可达、Offer/BrandKit 详情可达、Proposal 退场页、Video 排除页、Offer-scoped BrandKit CRUD、KOL CRUD、Creation review batch、Publish API、Assistant roles、Image templates、Reports 查询、Topic/Article 页面按钮级生成回放、Offer 创建成功路径、KB-QA 非流式提问、Feedback 发送、Review List 提交、发布任务创建业务失败态、策略绑定/移除、Creation 高级编辑和 Image 工作室模板、参考图、慢生成错误态、历史、精修/删除分支；本次同步修正发布任务 500、策略绑定 500、Offer 创建成功路径、Article 慢线验收脚本、Review List 跨 Workspace 前置数据和 Creation 高级编辑测试数据漂移，并将 B-roll 与 Offer 推断慢线的前端请求 timeout / 后端模型 timeout / Playwright 等待窗口对齐，避免慢 LLM 请求被浏览器提前中止。
> 历史执行：2026-06-03，Playwright 全量验收 16/17 通过；Phase 1 接线验收 4/5 通过，`/content/offers/[id]` 因当时环境无真实 Offer 数据跳过；选题/脚本/图文/图片工作室真实接线验收 4/4 通过。
> 历史执行：2026-06-03，使用 `content_acceptance` compose project 启动真实 Content API + PostgreSQL：API `127.0.0.1:8002`，nginx `127.0.0.1:8082`，PostgreSQL `127.0.0.1:55434`。compose 前端 dev 因 pnpm/Next dev 稳定性问题未作为最终验收入口，最终使用本机生产 Next 前端 `127.0.0.1:3005`，并通过 `CONTENT_API_INTERNAL_URL=http://127.0.0.1:8001` 进行同源 `/api/*` rewrite。
> 历史再补充执行：2026-06-03，使用真实管理员 `acceptance-admin@example.com / Acceptance123!` 在生产 Next `127.0.0.1:3009` 上重跑浏览器验收；知识页已修正为 `page_size=100` 后返回真实 200；当时助手页因 acceptance 容器缺少默认角色种子 `professional_advisor` 返回 500，后续 Provider 复核已确认 seed 恢复。
> 历史 Provider 复核执行：2026-06-03，使用重新构建后的生产 Next 前端 `127.0.0.1:3010` 与真实 Content API `127.0.0.1:8002`，确认 `/api/v1/settings/llm=[]`、`/api/v1/media-providers=[]`、`/api/v1/capabilities` 全 disabled，Assistant seed 已恢复；当时 Oransim 运行时不可达。
> 历史 Oransim 运行时复验：2026-06-04，`docker/content/docker-compose.yml` 启动 `content-oransim-1`，复用同级 `C:\Users\24965\Desktop\oransim` 构建；`content_acceptance` 网络以 `oransim` alias 接入后，真实 cookie 登录 `http://localhost:8082/settings`，点击“Oransim 引擎”触发 `/api/v1/settings/oransim` 与 `/health/oransim`，页面显示 `Runtime Healthy` / `容器在线`。
> 历史 Oransim 预测闭环 smoke：2026-06-04，真实 cookie 登录 `http://localhost:8082/content/script` 后选择 Offer“钱言AI品牌内容运营增效系统”，填写最小主题并点击“生成并预测”，以 `version_count=1` 发起批量脚本生成；页面返回 `batch_id=e15f20bc-fabf-4ab8-be80-cabd3b8ddd08`。数据库确认 `creation_id=e11060d4-7450-44c7-8095-2ce79b8bf082`、`prediction_task_id=1005cf3d-ccd2-4d3d-ab0e-8d3b5f01cd2d`，TaskRun `predict.oransim` completed、Creation `structured_content.oransim_prediction.roi_p50=2.885`，浏览器批次面板和历史卡片显示 `ROI P50 2.8850 / 状态 done`。此前同日 API 级 smoke 证据为 `batch_id=e5e3e078-5a9d-47e8-90c4-c5dfe6b4adbd`、`creation_id=193aa4a0-86fa-4e08-a212-17f7668e20ac`、`prediction_task_id=db36fde5-9a2f-479e-87af-4d4861fb878b`、`roi_p50=3.2427`。
> 历史收口执行：2026-06-04，使用 `scripts/migrate_openlucid_dev_to_content.py --apply` 从 `C:\Users\24965\Desktop\openlucid-dev` 运行库迁入 acceptance DB，并同步 uploads。迁入后保留 `acceptance-admin@example.com / Acceptance123!` 真实 cookie 登录入口；API `127.0.0.1:8002` 可读 2 个 Offer、39 条知识、50 个素材、47 条 Creation、10 个发布任务、2 个 LLM 配置和 2 个发布渠道。视频 / 数字人视频 / TTS 为排除项，侧栏隐藏视频入口。
> 历史收口复验：2026-06-04，修正 `acceptance-admin@example.com` workspace 绑定到 `admin@qianyanai.com` 同一真实 Workspace 后，使用生产 Next `127.0.0.1:3011` + API `127.0.0.1:8002` 完成真实 cookie 浏览器验收；`/content` 显示 42 条真实 Creation，`/content/publish` 显示真实渠道、任务和 42 条可选 Creation，`/content/videos` 为排除页，`/content/assistant` 普通 click 发送成功。
> 历史 Provider 再补齐：2026-06-04，2026-06-05 配置口径修正为：文本生成 / 视觉理解 / 图片打标统一使用 LLM 配置，可通过本地私有 `ANTHROPIC_*` 输入 codexapis `gpt-5.4` 并按 OpenAI Chat runtime 落地；图片 `openai_image` provider 只使用本地私有 right.codes / RC 配置；`/api/v1/capabilities` 返回 `image_gen.enabled=true`。密钥值不写入仓库和文档。

## 登录页 `/login`

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| Workspace / Admin 统一迁移验收 | 平台全局管理员 | 通过 | 2026-06-07 使用 `acceptance-admin@example.com / Acceptance123!` 真实 cookie 登录 `127.0.0.1:3005/admin/users`，页面显示全局管理员、4 个真实账号、3 个可绑定 Workspace；`admin/accounts` 与 `workspaces` 均走真实 API，无 mock、模拟成功、旧租户文案。已完成 Alembic `ws1/ws2` 迁移并确认 `workspaces` 表、`workspace_id` 列；新增真实点击回放覆盖创建临时账号、搜索过滤、Content 管理员权限切换与恢复、启停与恢复、Workspace 改绑与恢复、管理员重置密码、`DELETE` 停用语义。截图见 `studio-screenshots/content-capability-audit-2026-06-04/10-admin-workspace/`，临时 `acceptance-admin-ui-*` 数据已清理。 |
| 首次访问可查看初始化状态，未初始化时可创建管理员账号 | 管理员 | 通过 | 使用真实 `/api/v1/auth/setup-status` 与 `/api/v1/auth/setup`，已完成管理员初始化 |
| 已初始化时使用邮箱和密码登录成功 | 管理员 | 通过 | 登录后依赖后端 `od_access_token` cookie，`/api/v1/auth/me` 返回 200 |
| 登录失败时显示真实错误，不写入 mock token 伪装成功 | 管理员 | 通过 | 错误密码返回 401 + `{"detail":"Incorrect email or password"}`，前端 `.bg-red-50` 显示该错误 |
| 登录成功后跳转到 `/settings` | 管理员 | 通过 | 设置页通过 `router.push("/settings")` 客户端跳转 |

## 设置页 `/settings`

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 只能通过右上角头像菜单进入，左侧导航不展示设置入口 | 管理员 | 通过 | 侧栏导航无设置入口 |
| API 凭证列表读取真实 LLM 配置 | 管理员 | 通过 | 2026-06-04 迁移后设置页显示 2 条 LLM 配置；active 文本/视觉 LLM 来自本地私有运行态配置，codexapis `gpt-5.4` 最小 chat、带图理解和 Assistant SSE 均已通过 |
| 保存 LLM 配置模型列表 | 管理员 | 待执行 | 新建凭据“获取模型”继续命中 `POST /api/v1/settings/llm/fetch-models`；编辑已保存凭据和场景覆盖选择配置时命中 `GET /api/v1/settings/llm/{config_id}/models`，模型下拉来自真实保存配置 |
| 场景覆盖读取使用真实接口 | 管理员 | 通过 | 点击"单场景覆盖"tab 触发 `/api/v1/settings/llm/scenes`，返回 200；2026-06-07 追加局部回放确认当前源码下仍返回 2xx |
| Oransim 参数读取使用真实接口 | 管理员 | 通过 | 点击"Oransim 引擎"tab 触发 `/api/v1/settings/oransim`，返回 200；2026-06-07 同次回放还捕获 `/health/oransim` 2xx |
| Oransim 真实运行指标读取与展示 | 管理员 | 通过 | 2026-08-03 当前栈点击“Oransim 引擎”触发 `GET /health/oransim`；页面显示真实 `process_memory_bytes / inflight_predictions`，不再读取或展示 `/settings/oransim/env` |
| SET-RUNTIME-01 单一场景模型事实源 | 管理员 | 通过 | 2026-08-03 真实 cookie 回放：每个场景只保留一个“跟随全局默认 / 凭证标签 + 模型”选择器；内部 scene key、“精简版面”、环境变量投影及独立 Provider 决策引擎均不出现在 DOM |
| SET-RUNTIME-01 桌面与窄屏布局 | 管理员 | 通过 | Chromium 1440×900、390×800 均无 document 横向溢出；设置标签单行且可横向到达，原生选择器可聚焦，说明按钮 focus 后显示 tooltip；证据 `output/playwright/settings-oransim-runtime-{desktop,narrow}.png` |
| SET-RUNTIME-01 发布能力真值 | 管理员 | 部分可用 | 真实 capability 为 executor/OpenCLI/browser runtime/gateway/worker/noVNC/profile 均就绪；`draft_polling_enabled=false`、`metrics_pull_enabled=false`、`wechatsync_bridge_configured=false` 继续按运行配置限制展示，不模拟成功 |
| Oransim 运行时状态读取成功时显示健康 | 管理员 | 通过 | 2026-06-04 真实容器复验：`/health/oransim` 返回 `status: ok`，UI 显示 `Runtime Healthy` / `容器在线` |
| 版本检查读取真实版本信息 | 管理员 | 通过 | 点击"内核系统升级"tab 触发 `/api/v1/settings/version`；2026-06-07 追加局部回放确认 2xx |
| 系统日志读取真实后端日志 | 管理员 | 通过 | 点击"系统控制台日志"tab 触发 `/api/v1/settings/logs`；2026-06-07 追加局部回放确认 2xx。日志面板展示真实后端日志，不按普通业务页技术红线处理，但不得出现模拟成功或离线 fallback |
| 飞书配置空态不崩溃 | 管理员 | 通过 | 点击"自动化发布渠道"tab 后无 application error |
| /content/offers 页面不崩溃 | 内容管理员 | 通过 | 页面加载正常，h1/h2/h3 可见 |

## LLM / Provider 补齐判断验收（2026-06-03 补充）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 验收前端明确指向默认 Content API | 前端开发 | 通过 | 使用 `CONTENT_API_INTERNAL_URL=http://127.0.0.1:8001 pnpm build` 后启动 `127.0.0.1:3005`；同源 `/api/v1/auth/me`、`/api/v1/assistant/roles` 均 200 |
| 当前 LLM provider 状态 | 管理员 | 通过 | `/api/v1/settings/llm` 返回 2 条配置，active 文本/视觉 LLM `has_key=true`；密钥来自本地私有 env/运行库，不进入仓库 seed；最小 chat、带图理解、Assistant SSE 均通过 |
| 当前 media provider / capability 状态 | 管理员 | 通过 | `/api/v1/media-providers` 返回 active `openai_image` 且 `has_credentials=true`；`/api/v1/capabilities` 返回 `image_gen.enabled=true`；文生图和文+图 brief smoke 均 completed |
| Offer AI 知识推断缺 LLM 时阻断 | 内容管理员 | 通过 | 前端保持真实错误阻断策略；迁移后需以外部 LLM 可达性复验成功路径，不允许创建无知识 Offer 或模拟成功 |
| 只补 LLM provider 后 Topic/Script/Article 是否可用 | 内容管理员 | 部分通过 | 页面和 helper 已接真实链路；当前已有真实 Offer/Strategy Unit/知识/Creation 数据，codexapis 最小 chat 已通过。2026-06-07 Topic 与 Article 已完成页面按钮级真实生成并清理临时数据；`/content/script` 已补真实触发和 Oransim 历史展示，但当前新脚本版本生成成功仍受上游慢线影响，保持部分通过。 |
| 只补 LLM provider 后 Image 是否完全可用 | 内容管理员 | 通过 | 已补 active `openai_image` provider 与 `image_gen` 默认能力；right.codes 文生图和文+图 brief smoke 均 completed |
| 视频 / 数字人视频 / TTS 是否纳入完成范围 | 内容管理员 | 通过 | **排除项**：侧栏隐藏 `/content/videos`，直达页展示“视频生成已排除 / 无视频 provider”；后续不支持数字人视频 |
| 只补 LLM provider 后 Oransim 是否完全可用 | 内容管理员 | 通过 | `docker/content` 已接同级 Oransim service；2026-06-04 已确认 `/health/oransim` ok，并以真实 cookie 页面按钮 `version_count=1` 跑通脚本批量生成、`predict.oransim` completed、Creation 回写和 `/content/script` 批次/历史卡片 `ROI P50 2.8850 / 状态 done` 展示。KOL 组合优化、完整反事实排序和飞书高级链路仍为后续能力 |
| 只补 LLM provider 后发布分发是否完成 | 内容管理员 | 通过 | `/content/publish` 已提供 Creation → Channel → Job → History 页面；外部真实送达依赖私有渠道凭证 |

## 数据迁移与收口验收（2026-06-04）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `openlucid-dev` 运行库真实数据迁入默认 Content DB | 前端开发 | 通过 | `scripts/migrate_openlucid_dev_to_content.py --apply` 后默认 content stack target 有 2 个 Offer、39 条知识、50 个素材、47 条 Creation、10 个发布任务、2 个发布渠道 |
| 上传目录同步到 Content API 容器 | 前端开发 | 通过 | `C:\Users\24965\Desktop\openlucid-dev\uploads` 已同步到 `content-api-1:/app/uploads` |
| provider 密钥不进入仓库 seed 文件 | 前端开发 | 通过 | 脚本对 `llm_configs.api_key`、`media_provider_configs.credentials`、飞书 secret、channel auth 进行敏感处理；密钥只来自本地私有 `.env` 或设置页 |
| 真实 cookie 登录入口保留 | 内容管理员 | 通过 | 迁移后 `acceptance-admin@example.com / Acceptance123!` 登录 `POST /api/v1/auth/signin` 成功 |
| 验收账号绑定真实 Workspace | 内容管理员 | 通过 | 2026-06-04 已将 `acceptance-admin@example.com` 绑定到 `admin@qianyanai.com` 所属 `钱言传媒` Workspace；`/auth/me` 返回同一 workspace_id |
| 创作中心读取迁入真实 Creation | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录复验；`/content` 改为左侧“创作概览 / 筛选 / 最近发送”控制轨 + 右侧创作列表/发送队列结果区，读取真实 Creation 与发布任务，显示 `42` 条全部创作、`10` 条当前列表、`10` 条发送记录，商品筛选包含“钱言AI品牌内容运营增效系统”。桌面与移动 DOM 扫描无 `AI/provider/model/HTTP/webhook/UUID/Phase/Coverage/raw/默认/通用/兜底/真实接口/模拟成功/mock/fallback/Request failed/status code`，移动 `390x844` 无横向滚动；侧栏关闭态已修正，不再露出移动残影。截图见 `studio-screenshots/content-batch/05-content-final-desktop-stable.png`、`07-content-final-mobile-fit.png`、`09-content-final-mobile-queue-results.png`、`10-content-final-desktop-expanded.png` |
| 发布分发已完成页面闭环 | 内容管理员 | 通过 | `/content/publish` 已完成 Creation → Channel → Job → History，可从侧栏进入并回读真实发布任务 |
| 发布分发 Creation 下拉与任务快照读取真实数据 | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录；Creation 下拉读取真实数据并在展示层截断长标题，发布任务列表在当前 Creation 分页未命中时改读真实 `payload_snapshot.title/content`，仅做展示层业务化转换，不改 payload。最新复验显示真实渠道 2 条、最近发布任务 10 条；桌面与移动 DOM 扫描无 `AI/provider/model/HTTP/webhook/UUID/Phase/Coverage/raw/默认/通用/兜底/真实接口/模拟成功/mock/fallback/机器人/Request failed/status code`，移动 `390x844` 无横向滚动，截图见 `studio-screenshots/publish-batch/18-publish-final-desktop-recheck.png`、`19-publish-final-mobile-recheck.png` |
| 图片 provider 私有配置注入 | 前端开发 | 通过 | 本地私有 `.env` 已补 `IMAGE_*`，迁移脚本会生成 active `openai_image` provider 与默认 `image_gen` preset；仓库 seed 不保存密钥 |
| 图片能力开关读取 | 内容管理员 | 通过 | `/api/v1/media-providers` 返回 active `openai_image`，`/api/v1/capabilities` 返回 `image_gen.enabled=true` |
| 图片 brief 生成 smoke | 内容管理员 | 通过 | `POST /api/v1/image-jobs/brief` 命中真实 right.codes provider；文生图 completed，带临时参考图的文+图 brief completed 且 `render_path=ai_composed`；页面/后端不模拟成功 |

## Content 页面接线验收模板

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 页面初始数据来自 `contentApi` 或 `src/lib/api/*` | 内容管理员 |  | 不允许原生 fetch |
| 页面无内联 mock、`loadMockData` 或 mock id 运行分支 | 内容管理员 |  | DAM 跨域 mock 例外需带 `mock` 标识 |
| 分页参数通过 `page` / `page_size` 传递，后端返回 `PaginatedResponse` | 内容管理员 | 通过 | `GET /offers?page=1&page_size=20` 返回正确 |
| Content 侧栏入口只展示当前范围页面并可真实点击进入 | 内容管理员 | 通过 | 2026-06-07 当前源码 `127.0.0.1:3005` + 真实 cookie 登录；侧栏依次点击产品服务、品牌资产、专属知识、智能问答、达人合作、成效分析、渠道发布、内容工坊、选题工坊、内容创作、脚本创作、图片创作，均进入对应页面并显示主工作区标题；侧栏不展示设置和视频入口。 |

## Phase 1 Content 接线验收（2026-06-03 待执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/offers` 使用 `/api/v1/offers`、`/api/v1/offers/logos`、`/api/v1/offers/completeness-scores` 读取真实数据 | 内容管理员 | 通过 | Playwright 等待 3 个真实接口返回 2xx；真实 cookie `od_access_token` 登录态 |
| `/content/offers` 创建流程复用 `/api/v1/ai/extract-text`、`/api/v1/ai/infer-offer-knowledge`、`/api/v1/offers`、`/api/v1/knowledge/batch-upsert` | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录追加成功路径回放；点击“新建商品”，填写 `acceptance-offer-click-*` 临时商品和基础描述，点击“生成知识建议”命中 `/api/v1/ai/infer-offer-knowledge` 返回 200，页面展示“核心卖点”；点击“创建并写入知识库”命中 `/api/v1/offers` 返回 201，并命中 `/api/v1/knowledge/batch-upsert` 写入知识，页面显示新商品。测试结束后删除临时 Knowledge、Offer-scoped BrandKit 与 Offer，无遗留 `acceptance-offer-click-*` 商品。provider 不可用时仍必须显示业务化失败态并阻断创建，不模拟成功。历史失败态截图见 `studio-screenshots/offers-create-batch/11-offers-current-list-2026-06-05T18-18-03-993Z.png`、`12-offers-current-create-modal-2026-06-05T18-18-03-993Z.png`、`13-offers-current-infer-failure-2026-06-05T18-18-03-993Z.png` |
| `/content/offers/[id]` 使用 `/api/v1/offers/{id}`、`/api/v1/offers/{id}/context`、`/api/v1/offers/{id}/consumption_summary`、`/api/v1/offers/{id}/coverage-review` | 内容管理员 | 通过 | 2026-06-06 使用当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录进入现有 Offer `cae3e1c9-89a6-4d09-909f-ab030fc1f20b`；总览改为左侧“知识库完整度 / 待完善”控制轨 + 右侧“内容准备 / 使用记录”工作区，真实读取 coverage 与 consumption summary，不重复渲染长摘要，不暴露 `upload_assets` 等后端 raw label。桌面 `1440x900` 与移动 `390x844` 无横向溢出，DOM 扫描无 `mock/模拟成功/Request failed/status code/provider/model/HTTP/webhook/UUID/商品摘要/知识消费`。截图见 `studio-screenshots/offer-overview-desktop-after.png`、`studio-screenshots/offer-overview-mobile-after.png`；知识、素材、策略、品牌、记忆 Tab 均可达，后续策略/素材写操作按 Phase 3 表细验 |
| `/content/offers/[id]` 的记忆 Tab 使用 `/api/v1/memories` 与 `/api/v1/memories/for-offer/{offer_id}` | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录；记忆 Tab 从占位改为左侧“商品记忆”控制轨 + 右侧“当前会被引用 / 记忆管理”工作区，真实读取商品级和企业共用记忆，并通过页面按钮完成临时 `acceptance-memory-*` 新增、编辑、暂停、恢复、删除清理。2026-06-07 当前源码 `127.0.0.1:3005` 追加局部回放：打开商品详情记忆 Tab，页面点击“保存记忆”命中 `POST /api/v1/memories` 返回 201；随后点击编辑保存、暂停使用、恢复使用和移除，命中 `PATCH /api/v1/memories/{id}` 与 `DELETE /api/v1/memories/{id}`，临时记忆已清理。桌面 `1440x900` 与移动 `390x844` 无横向溢出，DOM 扫描无 `mock/fallback/模拟成功/Request failed/status code/provider/model/HTTP/webhook/UUID/AI 扫描/AI 推断`。截图见 `studio-screenshots/offer-memory-batch/01-memory-empty-desktop.png`、`02-memory-after-create-desktop.png`、`03-memory-after-restore-desktop.png`、`04-memory-mobile.png`、`06-memory-after-delete-clean-mobile.png` |
| `/content/brands` 使用 `/api/v1/brandkits` 读取、创建、更新、删除品牌套件 | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录复验；页面改为左侧“品牌概览 / 筛选 / 使用提示”控制轨 + 右侧企业品牌规范和商品品牌规范结果区，读取真实企业级套件 1 个、商品级套件 1 个，商品规范仍跟随真实商品创建，不提供独立新增入口。桌面/移动 DOM 红线扫描无 `mock/fallback/模拟成功/Request failed/status code/AI 推断/动态品牌视觉预热海报/实时渲染` 等词，移动 `390x844` 无横向滚动。截图见 `studio-screenshots/brands-batch/06-brands-final-desktop.png`、`07-brands-final-mobile.png` |
| 真实冷启动基础数据安全增量迁入 | 内容管理员 | 通过 | 2026-07-15 从历史卷只读副本白名单迁入 3 个真实 Offer、4 条知识、2 个文案素材、1 个商品 BrandKit、3 个颜色、2 个字体、3 个策略单元；排除全部 `acceptance-*`，0 删除/0 冲突，平台账号、TaskRun、Creation、PublishingJob 数量不变。浏览器商品列表与商品详情/品牌 Tab 可见，截图见 `output/playwright/cold-start-offers.png`、`output/playwright/cold-start-offer-brandkit.png`。 |
| `/content/brands/[id]` 使用 `/api/v1/brandkits/{id}` 及色值/字体/素材链接等现有子资源 | 内容管理员 | 通过 | 2026-06-06 使用真实企业级 BrandKit `dc82d464-cdd6-4bec-a0ab-0d91a397d765` 进入详情；详情改为左侧当前规范/品牌引用预览 + 右侧基础资料、品牌语气、Logo、色彩、字体配置区，保留真实保存、资料提取语气、上传、色值和字体子资源链路。点击“保存配置”真实返回“品牌资料已保存”，不模拟成功；桌面/移动无横向溢出，技术/演示文案已清理。截图见 `studio-screenshots/brands-batch/08-brand-detail-final-desktop-saved.png`、`09-brand-detail-final-mobile.png` |
| `/content/knowledge` 使用 `/api/v1/knowledge`、`/api/v1/knowledge/batch-upsert`、`/api/v1/offers`、`/api/v1/offers/{id}/infer-knowledge` | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录复验；页面读取真实 Offer 与商品级知识，桌面首屏可同时预览筛选、手动添加、网页/文件提取、批量导入和知识列表，移动 `390x844` 无横向滚动。手动添加临时知识后总数 `22 -> 23`，页面删除清理回 `23 -> 22`；批量导入命中 `/api/v1/knowledge/batch-upsert`，返回“新增 1，更新 0”，删除清理回 `22`。点击“智能梳理当前商品”命中真实商品推断链路，当前 LLM 鉴权失败被前端清洗为“当前生成服务暂不可用，请稍后再试或联系管理员处理。”，数量保持 `8 / 22`，不模拟成功。DOM 扫描无 `AI/provider/model/HTTP/webhook/UUID/Phase/Coverage/raw/FAQ/默认/通用/兜底/真实接口/模拟成功/mock/fallback/后端/API Key/Invalid/401/鉴权`；截图见 `studio-screenshots/knowledge-batch/03-knowledge-after-polish-desktop.png`、`05-knowledge-after-polish-mobile-viewport.png`、`06-knowledge-after-manual-create.png`、`08-knowledge-after-batch-import.png`、`11-knowledge-after-infer-sanitized.png` |
| `/content/knowledge` 的知识问答使用 `/api/v1/apps/kb-qa/styles`、`/ask` 与 `/ask/stream` | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录；页面“知识问答”工作区读取真实问答风格并显示“专业顾问 / 亲切客服 / 产品专家”，真实填写问题并点击“提问”命中 `/api/v1/apps/kb-qa/ask`，返回 200 并显示真实回答/引用。2026-06-07 追加流式回放，打开“流式回答”开关后点击提问，真实命中 `POST /api/v1/apps/kb-qa/ask/stream` 返回 2xx，页面累积展示流式回答；不伪造答案，异常时仍按业务化失败态记录。 |

## API helper 基建收口验收（2026-06-03 已执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `frontend/src/lib/api/types.ts` 提供 `PaginatedResponse<T>`、`NormalizedPage<T>`、`normalizePage<T>()` | 前端开发 | 通过 | 兼容 `{items}` 与 `{data}` |
| 新增 topic-plans / creations / image-generation / videos / kols / reports / assistant / strategy-units helper | 前端开发 | 通过 | 只封装真实 `/api/v1/*` 能力，不创造后端路径 |
| 现有 offers / brands / knowledge helper 改为导入共享分页类型 | 前端开发 | 通过 | 不改变页面调用行为 |
| 静态测试覆盖路径纪律、分页参数、`proposals` 旧命名与 OpenAPI 漂移文档 | 前端开发 | 通过 | `node frontend/tests/api-modules-static.test.mjs`、`node frontend/tests/studio-pages-static.test.mjs` 均覆盖真实路径纪律 |

## Content 四页真实接线验收（KOL / Reports / Assistant / Proposals，2026-06-03 已执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `Content` 域功能页对非 admin 执行页面级门禁 | 内容管理员 | 通过 | 非 admin 不展示左侧 Content 入口；直达 `(dashboard)/content/*` 显示无权限态 |
| `/content/kols` 首屏读取真实 `/api/v1/ai/kol-profiles` 并使用 `active_only` 参数分页筛选 | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录复验；页面改为左侧“筛选与动作”控制轨 + 右侧“达人池 / 合作名单”结果区，桌面和移动 DOM 扫描无 `AI/provider/model/HTTP/webhook/UUID/Phase/Coverage/raw/FAQ/默认/通用/兜底/真实接口/模拟成功/mock/fallback/工作空间/Request failed/status code` 等红线词，移动 `390x844` 无横向滚动。截图见 `studio-screenshots/kols-batch/13-kols-current-desktop-clean.png`、`16-kols-current-mobile-clean.png` |
| `/content/kols` 切换到“Workspace-KOL 关系”tab 读取真实 `/api/v1/ai/workspace-kol-relations` | 内容管理员 | 通过 | 切换“合作名单”后真实读取当前企业合作关系；新增合作关系弹窗不横向溢出，`fit_score` 前端呈现为“匹配度”且输入范围引导为 `0~1`，避免把百分制误填为后端不接受的值。弹窗截图见 `studio-screenshots/kols-batch/15-kols-current-relation-modal.png` |
| `/content/kols` 达人档案创建后可立即用于合作关系选择 | 内容管理员 | 通过 | 真实 UI 创建临时 `acceptancekolui*` 达人档案后，后端确认已落库；前端已刷新 `kol-profile-options`，新档案可在合作关系下拉中选择。2026-06-07 追加局部回放：点击“新增达人档案”命中 `POST /api/v1/ai/kol-profiles`，切换“合作名单”后点击“新增合作关系”并选择刚创建达人，命中 `POST /api/v1/ai/workspace-kol-relations`，页面显示“合作中”，临时 relation/profile 已清理。创建档案弹窗截图见 `studio-screenshots/kols-batch/14-kols-current-profile-modal.png`，创建成功态截图见 `studio-screenshots/kols-batch/09-kols-after-ui-create-profile.png` |
| `/content/kols` 合作关系创建、错误清洗与临时数据清理 | 内容管理员 | 通过 | 使用已有临时档案真实创建合作关系成功，页面展示临时达人、合作中、匹配度和预估回报；此前误填 `88` 时后端按真实契约返回 422，前端已改为业务化提示，不暴露 `Request failed with status code 422`。所有 `acceptancekolui*` 临时档案和合作关系已通过真实 API 清理，清理后页面干净；证据见 `studio-screenshots/kols-batch/10-kols-after-ui-create-relation.png`、`11-kols-final-desktop-clean.png` |
| `/content/reports` 读取真实 `/api/v1/reports/prediction-vs-actual` | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录复验；页面改为左侧“筛选与动作”控制轨 + 右侧成效指标与发布回流区，真实接口返回 1 条包含预估与回传指标的报告行；无数据时仍展示业务化空态，不造报告数据。桌面/移动 DOM 扫描无 `AI/provider/model/HTTP/webhook/UUID/Phase/Coverage/raw/FAQ/默认/通用/兜底/真实接口/模拟成功/mock/fallback/工作空间/Request failed/status code`，移动 `390x844` 无横向滚动。2026-06-07 当前源码 `127.0.0.1:3005` 追加回放：页面真实调整开始日期、结束日期和可用渠道筛选，均触发 `/api/v1/reports/prediction-vs-actual` 查询并保留“发布回流 / 发布记录”业务统计区。截图见 `studio-screenshots/reports-batch/10-reports-real-row-desktop.png`、`13-reports-real-row-mobile.png` |
| `/content/assistant` 读取真实 `/api/v1/assistant/roles`、`/threads`、`/memories` | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录复验；页面首屏以“会话列表 / 智能问答 / 会话整理 / 记忆整理”呈现，角色下拉显示“专业顾问 / 亲切客服 / 产品专家”，桌面与移动 DOM 扫描无 `AI/provider/model/HTTP/webhook/UUID/Phase/Coverage/raw/FAQ/默认/通用/兜底/真实接口/模拟成功/mock/fallback/线程/API Key/鉴权`，移动 `390x844` 无横向滚动。截图见 `studio-screenshots/assistant-batch/09-assistant-final-desktop-clean.png`、`10-assistant-final-mobile-clean.png` |
| `/content/assistant` 使用受控 POST SSE helper 接收 `/messages/stream` 流式回复 | 内容管理员 | 通过 | 2026-06-06 真实输入“验收回放：请用一句话说明当前内容工作台能帮助我做什么。”并点击发送，按钮由真实输入启用，页面创建临时会话并触发 `/api/v1/assistant/threads/{id}/messages/stream`；provider 恢复后流式接口返回 2xx，不暴露英文内部检索提示、密钥、状态码或模型信息。历史失败态截图保留在 `studio-screenshots/assistant-batch/07-assistant-after-real-send-filtered.png`、`08-assistant-after-internal-message-filter.png`，作为 provider 不可用时的业务化失败态证据。 |
| 文本内容生成页面使用真实流式接口并增量显示 | 内容管理员 | 通过 | 2026-06-09 默认 `docker/content` stack + `http://localhost:8081` 真实 cookie 登录；`content-reachable-acceptance.spec.ts` 分别复验 Topic、Article、Script：Topic 命中 `/api/v1/apps/topic-studio/run/stream`，Article 命中 `/api/v1/apps/script-writer/generate/stream`，Script 批量命中 `/api/v1/ai/script-writer/generate/stream`；页面按真实事件显示生成中、结果落屏和完成态，不改成一次性 JSON 假响应或页面级裸 `fetch`。 |
| `/content/brands` 品牌规范卡片配色数据驱动 | 内容管理员 | 待复验 | 产品服务级卡片中多颜色品牌规范必须使用渐变预览；单颜色规范只显示单色卡片。颜色来自真实 BrandKit / Offer BrandKit 数据，禁止在展示层写死演示色或固定渐变。 |
| `/content` 创作工坊点击不再触发 React Client Manifest 缺模块 | 内容管理员 | 待复验 | 当前批注复现 `Could not find the module "...topic-studio.tsx#TopicStudioRealPage" in the React Client Manifest`。先按 dev cache 损坏处理并清理 `.next` 重启，再确认组件导出引用稳定；最终用真实浏览器点击 `/content` 与 `/content/topic` 验收。 |
| `/content/assistant` 记忆候选支持编辑、接受和拒绝 | 内容管理员 | 通过 | 2026-06-07 当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录；`content-partial-capability-acceptance.spec.ts` 通过浏览器真实操作候选记忆卡片，编辑命中 `PATCH /api/v1/assistant/memories/{id}`，接受命中 `POST /api/v1/assistant/memories/{id}/accept`，拒绝命中 `POST /api/v1/assistant/memories/{id}/reject`。测试兼容已有候选记忆或先发送消息生成候选两种路径，并把断言收窄到刚编辑的卡片，避免历史候选干扰。 |
| `/content/proposals` 展示旧口径退场说明页 | 内容管理员 | 通过 | 说明 Proposal 旧口径冲突，主按钮跳转 `/content`，无 Proposal CRUD。2026-06-07 追加局部回放：直达页面显示“方案管理已退场”，点击“前往创作中心”跳转 `/content`，目标页显示“创作工坊”；不创建或伪造 Proposal CRUD |
| 上述四页均覆盖加载、失败、空/退场三态 | 内容管理员 | 通过 | Assistant 页面发送交互和 codexapis SSE smoke 已通过；其余页面均给出真实数据或真实空态 |

## Phase 4 收口补充验收（待执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| Assistant 默认角色 seed 文件可由后端加载 | 前端开发 | 通过 | `apps/api/content/app/apps/assistant_roles` 已恢复三份 markdown；`/api/v1/assistant/roles` 返回 3 个角色 |
| `/content/assistant` 在恢复 seed 后重新读取 `/roles`、`/threads`、`/memories` | 内容管理员 | 通过 | 使用真实 cookie 登录 `127.0.0.1:3005/content/assistant`，页面显示角色、会话空态与记忆空态 |
| `/content/assistant` 保持 POST SSE helper，不将流式接口改为 JSON 假响应 | 内容管理员 | 通过 | 生产前端 `127.0.0.1:3005` 普通 click 发送成功；API 层 SSE smoke 返回 token、done 且无 provider error |
| `/content/videos` 当前完成范围处理 | 内容管理员 | 通过 | **排除项**：侧栏隐藏视频入口，直达 `/content/videos` 显示“视频生成已排除 / 无视频 provider”，不暴露生成表单。2026-06-07 追加局部回放：页面显示“本期不开放视频链路”，只提供脚本/图片两个当前范围入口；点击“继续图片创作”跳转 `/content/image` 并显示图片工作室，不触发 legacy 视频生成 |
| Oransim 独立 Content 工作流 | 内容管理员 | 通过 | `docker/content/docker-compose.yml` 已新增 `oransim` service，`/content/script` 已接批量生成/预测入口；真实容器健康、设置页浏览器点击、页面按钮生成、预测任务消费、Creation 结果回写和脚本页 `ROI P50` 展示均已验收。证据：`batch_id=e15f20bc-fabf-4ab8-be80-cabd3b8ddd08`，`prediction_task_id=1005cf3d-ccd2-4d3d-ab0e-8d3b5f01cd2d` completed，`creation_id=e11060d4-7450-44c7-8095-2ce79b8bf082` 回写 `roi_p50=2.885` |

## 工作室/生成链路补充验收（2026-06-03 已执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/topic` 读取真实商品、策略单元与选题历史 | 内容管理员 | 通过 | 真实 Offer `验收真实商品` 与 Strategy Unit `验收策略单元` 可见，页面加载无 application error |
| `/content/script` 读取真实商品、策略单元与脚本历史 | 内容管理员 | 通过 | 真实 `creations?source_app=script_writer` 200，脚本工作室可见 |
| `/content/article` 读取真实图文历史并复用真实策略上下文 | 内容管理员 | 通过 | 真实 `creations?source_app=content_studio` 200，图文工作室可见 |
| `/content/image` 读取真实商品、策略单元与图片作业历史 | 内容管理员 | 通过 | 真实 `image-jobs` 200；生成依赖 provider/config，页面当前显示真实空态而非 mock 成功 |
| `/content/videos` 当前完成范围处理 | 内容管理员 | 通过 | 视频 / 数字人视频 / TTS 为排除项；legacy `/api/v1/videos` 不删除但不作为生成验收 |
| `/content/knowledge` 读取真实 `/api/v1/offers` 与 `/api/v1/knowledge` | 内容管理员 | 通过 | 前端已将 `page_size` 调整为 `100`，不再触发 422；搜索和类型筛选在本地完成 |
| 真实容器环境使用 `docker/content/docker-compose.yml` 验收 | 前端开发 | 通过 | 仓库已存在 compose 文件；历史执行曾使用旧独立验收 project 启动真实 API + PostgreSQL |

## 选题/脚本/图文/图片工作室真实接线验收（2026-06-03 已执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 验收环境使用真实容器 API/PG 与本机生产 Next 前端 | 内容管理员 | 通过 | API `127.0.0.1:8001`，PG `127.0.0.1:55433`，前端 `127.0.0.1:3005`，服务端 rewrite 目标为 `CONTENT_API_INTERNAL_URL=http://127.0.0.1:8001` |
| 使用真实 cookie 登录并进入受保护页面 | 内容管理员 | 通过 | 通过真实 `POST /api/v1/auth/signin` 获取 `od_access_token` cookie，登录后跳转到 `/settings` |
| 创建真实 Offer 与 Strategy Unit 后，4 个工作室页展示真实商品/策略单元 | 内容管理员 | 通过 | 创建 `验收真实商品` 与 `验收策略单元` 后，`/content/topic`、`/content/script`、`/content/article`、`/content/image` 均显示真实联动数据 |
| `/content/topic` 读取真实商品、策略单元与选题历史 | 内容管理员 | 通过 | 观察到 `/api/v1/auth/me`、`/api/v1/offers?page=1&page_size=100`、`/api/v1/strategy-units?...`、`/api/v1/topic-plans?...` |
| `/content/script` 读取真实商品、策略单元与脚本历史 | 内容管理员 | 通过 | 观察到 `/api/v1/creations?...source_app=script_writer`，无内联 mock 或模拟成功 |
| `/content/article` 读取真实商品、策略单元与图文历史 | 内容管理员 | 通过 | 观察到 `/api/v1/creations?...source_app=content_studio`，无 application error |
| `/content/image` 读取真实商品、策略单元与图片作业历史 | 内容管理员 | 通过 | 观察到 `/api/v1/image-jobs?...`，空历史态来自真实后端 |
| 4 页请求路径均命中当前 `/api/v1/*`，未调用未来 `/api/v1/content/*` | 前端开发 | 通过 | 浏览器侧保持同源 `/api/*`，Next rewrite 转发到真实 Content API |
| 生成动作不模拟成功 | 内容管理员 | 通过 | fresh DB 未配置 LLM / 图片模型，本次不强行通过生成；页面保留真实空态/错误态，不降级为假成功 |
| 静态红线覆盖工作室页 mock 退场 | 前端开发 | 通过 | `frontend/tests/studio-pages-static.test.mjs` 检查无 `loadMockData`、Unsplash mock 图、`setTimeout` 模拟生成、页面级裸 `fetch` |

## Phase 2 AI 生成与发布分发闭环验收（2026-06-03 补充）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/topic` 读取真实 Offer、Strategy Unit、Topic Plan | 内容管理员 | 通过 | 继续使用 `/api/v1/offers`、`/api/v1/strategy-units`、`/api/v1/topic-plans`；provider 缺失时展示真实错误，不模拟成功 |
| `/content/script` 生成请求要求后端保存 Creation 并回读历史 | 内容管理员 | 通过 | 前端发送 `save_creation: true` 与 `source_app=script_writer`；2026-06-04 已用真实 cookie 页面按钮生成 `batch_id=e15f20bc-fabf-4ab8-be80-cabd3b8ddd08`，后端保存 `creation_id=e11060d4-7450-44c7-8095-2ce79b8bf082`，并通过批次面板/历史列表回读 `ROI P50 2.8850 / 状态 done` |
| `/content/article` 生成请求要求后端保存 Creation 并回读历史 | 内容管理员 | 通过 | 前端发送 `save_creation: true` 与 `source_app=content_studio`，历史列表通过 `/api/v1/creations?...source_app=content_studio` 刷新；2026-06-07 当前源码按钮级复验命中真实流式生成请求并返回 200，后端日志确认 `ScriptWriter: saved creation 005a5eab-ced1-4473-9069-5cc39a2d805b`、生成 1882 字符，页面显示“本次生成结果”，随后通过真实 `DELETE /api/v1/creations/{id}` 清理。上游失败时仍保留业务化失败态，不模拟成功。 |
| `/content/image` 读取真实 image jobs 与 image templates | 内容管理员 | 通过 | 页面读取 `/api/v1/image-jobs` 与 `/api/v1/image-templates`，普通 JSON 请求均通过 helper |
| `/content/image` 简述模式调用真实 brief image-job | 内容管理员 | 通过 | 简述配图提交 `/api/v1/image-jobs/brief`；2026-06-04 smoke 命中真实 right.codes provider 并 completed，生成 PNG 可通过 `/uploads/...` 访问 |
| `/content/image` 海报模式调用真实 poster image-job | 内容管理员 | 通过 | 2026-06-07 当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录；页面切换“模板海报”并填写唯一卖点后真实点击生成，捕获 `POST /api/v1/image-jobs`，后端落库包含真实 `template_id` / `selling_point` 的 poster job 并轮询到完成。因该端点同步等待外部 provider，验收改为“真实请求发出 + job 落库/状态轮询”，不把慢响应误判为未点击；provider/template 缺失时仍展示真实空态或错误。 |
| 视频生成闭环 | 内容管理员 | 通过 | **排除项**：无视频 provider，后续不支持数字人视频，当前完成路径不展示视频生成 UI |
| 发布分发业务页闭环 | 内容管理员 | 通过 | 2026-06-06 真实浏览器完成 `acceptance-` 临时渠道创建与删除，任务列表已接 `confirm/reject/retry/delete` 操作按钮；任务列表优先显示真实 Creation 标题，缺失时从发布任务快照回读标题/正文摘要；发送渠道保持“暂不发送”时不触发外部送达；“回传指标”弹窗接入 `PUT /api/v1/publish/jobs/{id}/metrics`，用现有已确认任务保存同一组曝光/互动/发布时间后返回成功。追加修复发布任务创建 500：后端 `test_publish_metrics.py` 4/4 与 publish/feishu/review-list/strategy 相关窄测 22/22 通过；真实 API 创建临时 Creation 后使用现有 `feishu_approval` review 通道创建发布任务返回 201，job 持久化为 `review_status=failed` / `last_error.stage=review`；浏览器点击发布页“创建发布任务”同样返回 201，页面显示“发布任务已创建，队列已刷新。”和“确认 失败”，未露出 status code，临时 job / Creation 已清理。2026-06-07 当前源码 `127.0.0.1:3005` 追加真实点击：填写临时渠道名称、角色、连接方式和地址，`POST /api/v1/publish/channels` 返回 201 并显示渠道卡片；点击卡片删除按钮后 `DELETE /api/v1/publish/channels/{id}` 返回 204，临时渠道已清理。后续同日追加局部回放：新建临时 delivered review job 后，发布页真实点击“确认”命中 `POST /api/v1/publish/jobs/{id}/confirm`，再打开“回传指标”弹窗并保存，命中 `PUT /api/v1/publish/jobs/{id}/metrics`，页面显示“已回传 12345 / 678”，随后通过页面删除任务返回 204；另一个临时 delivered review job 真实点击“驳回”命中 `POST /api/v1/publish/jobs/{id}/reject`，随后页面删除返回 204。临时 job / Creation / 必要时创建的 review channel 均已清理。最新桌面/移动截图见 `studio-screenshots/publish-batch/18-publish-final-desktop-recheck.png`、`19-publish-final-mobile-recheck.png`、`studio-screenshots/publish-metrics-batch/01-publish-metrics-desktop.png`、`02-publish-metrics-dialog.png`、`03-publish-metrics-after-save.png`、`05-publish-metrics-mobile-jobs.png` |

## Phase 3 策略、二次打标与效果分析闭环验收

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/offers/[id]` 的策略 Tab 读取真实 Strategy Unit 列表 | 内容管理员 | 通过 | 2026-06-05 使用当前源码 Next dev `127.0.0.1:3016` + 默认 Content API，真实 cookie 登录后进入现有 Offer；策略 Tab 显示真实创作方向，且不暴露 Phase、raw 状态枚举或内部 id |
| `/content/offers/[id]` 的策略 Tab 支持创建、编辑、删除 Strategy Unit | 内容管理员 | 通过 | 2026-06-06 使用当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录，创建临时创作方向后删除；确认弹窗为真实浏览器 `confirm`，截图见 `studio-screenshots/offer-detail-batch/07-strategy-default.png`、`08-strategy-after-create.png`、`09-strategy-after-delete.png`。2026-06-07 当前源码 `127.0.0.1:3005` 追加可回放用例：点击“新建”后等待真实进入“新建创作方向”，`POST /api/v1/strategy-units` 创建临时方向，随后 `PATCH /api/v1/strategy-units/{id}` 编辑名称，最后确认删除命中 `DELETE /api/v1/strategy-units/{id}` 返回 204；临时 `acceptance-strategy-crud-*` 方向已清理。 |
| `/content/offers/[id]` 的策略 Tab 展示 Coverage 和下一步动作 | 内容管理员 | 通过 | 2026-06-05 页面展示为“创作准备 / 绑定知识 / 知识覆盖 / 素材覆盖”，真实缺口可见；Coverage 英文、active/paused/archived、douyin/xiaohongshu 等内部词已从可见 UI 清理 |
| `/content/offers/[id]` 的策略 Tab 支持绑定/移除推荐知识与素材 | 内容管理员 | 通过 | 2026-06-06 使用当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录，`content-partial-capability-acceptance.spec.ts` 通过页面真实点击策略 Tab；推荐知识绑定 `POST /api/v1/strategy-units/{id}/knowledge-links` 返回 201，随后点击移除返回 204；创建 `acceptance-strategy-asset-*` 临时文案素材后，推荐素材绑定 `POST /asset-links` 返回 201，点击移除返回 204，临时素材已删除清理。策略 Tab DOM 扫描无技术错误或模拟成功文案；完整 Oransim 反事实能力仍不在本条完成范围。历史阻塞截图保留在 `studio-screenshots/offer-detail-batch/19-strategy-links-current-2026-06-05T18-29-48-680Z.png` 等归档中。 |
| `/content/offers/[id]` 的策略 Tab 跳转选题工作室并带入策略 | 内容管理员 | 通过 | 2026-06-06 真实点击“去选题工坊”后跳转 `/content/topic?offer_id=47be843d-ba37-4dca-bac6-6e02971d0135&strategy_unit_id=f8146a53-c0a7-407b-9965-636d5e5faebd`，选题工作室商品与方向下拉预选真实数据，DOM 红线扫描为空。截图见 `studio-screenshots/offer-detail-batch/22-strategy-topic-jump-2026-06-05T18-29-48-680Z.png` |
| `/content/offers/[id]` 的素材 Tab 展示标签分布与素材工作台 | 内容管理员 | 通过 | 2026-06-06 使用现有 Offer `47be843d-ba37-4dca-bac6-6e02971d0135` 复验，素材 Tab 改为左侧“商品素材 / 补充素材 / 素材标签分布”控制轨 + 右侧素材列表，默认真实读取 `/api/v1/assets/search?page_size=24`，总数 49 条，底部“加载更多素材”继续走真实分页；缩略图 404 时显示“预览待同步”。桌面/移动无横向溢出，DOM 红线为空，截图见 `studio-screenshots/offer-assets-copy-slices-batch/11-final-preview-placeholder-desktop.png`、`13-final-preview-placeholder-mobile.png` |
| `/content/image?offer_id=...&strategy_unit_id=...` 读取真实参考素材并带入生成 | 内容管理员 | 部分通过 | 2026-06-06 使用当前源码 Next dev `127.0.0.1:3016` + 真实 cookie 登录，打开 `/content/image?offer_id=47be843d-ba37-4dca-bac6-6e02971d0135&strategy_unit_id=f8146a53-c0a7-407b-9965-636d5e5faebd`；页面真实预选商品“淬山生态无机石”和创作方向，参考图库读取商品素材，推荐参考图可见。生成请求新增临时图片作业 `e595a822-a012-48ee-8ec8-bfd502f4e900`，图片作业数 `7 -> 8`，状态为 `processing`，请求参数包含 4 个 `reference_asset_ids`；70 秒内未返回成图，页面展示“图片任务处理中 / 生成请求已进入处理队列，请稍后刷新近期图片查看结果。”，不模拟完成、不显示技术错误。临时作业已删除清理，作业数恢复 `8 -> 7`。桌面 `1440x900` 无横向溢出、画布首屏高度 700px，移动 `390x844` 无横向溢出，DOM 红线扫描为空；截图见 `studio-screenshots/image-reference-batch/05-image-reference-after-polish-desktop.png`、`06-image-reference-after-polish-suggested.png`、`07-image-reference-after-polish-generate.png`、`08-image-reference-after-polish-mobile.png` |
| `/content/reports` 报表行可打开“沉淀方向”抽屉 | 内容管理员 | 通过 | 2026-06-06 使用真实 cookie 登录，`/api/v1/reports/prediction-vs-actual` 返回 1 条报告行；点击“沉淀方向”后抽屉打开，先读取真实 `creations/{creation_id}` 再展示保存表单。截图见 `studio-screenshots/reports-batch/11-reports-direction-drawer.png` |
| `/content/reports` 可基于真实偏差创建或更新 Strategy Unit | 内容管理员 | 通过 | 2026-06-06 在真实报告行上创建临时 `acceptance-report-direction-*` 创作方向成功，页面跳转 `/content/offers/cae3e1c9-89a6-4d09-909f-ab030fc1f20b?tab=strategy` 并显示新方向；随后通过真实 `DELETE /api/v1/strategy-units/{id}` 清理，返回 204。2026-06-07 当前源码追加可回放用例：复用同 Workspace 已有 Oransim 预测 Creation，创建临时 delivered publish job 并写入 `actual_metrics`，Reports 真实查询显示 1 条发布回流；浏览器点击“沉淀方向”打开抽屉，填写方向名称、受众、场景、渠道后点击“保存并查看商品方向”，命中 `POST /api/v1/strategy-units` 返回 201 并跳转商品策略 Tab，临时 Strategy Unit 与 publish job 已清理，历史 Creation 保留不删。截图见 `studio-screenshots/reports-batch/12-reports-saved-strategy-tab.png` |
| Oransim 独立 Content 工作流边界明确 | 内容管理员 | 通过 | Reports 消费已有 `oransim_prediction` 与发布回流 `actual_metrics`；脚本页已通过页面按钮触发真实批量预测并显示持久化 `ROI P50`；无真实数据时显示空态，不模拟结果。当前完成范围不包含 KOL 组合优化、完整反事实排序、Soul Agent 正式评审或完整 DataProvider |

## 工作室页面真实接线：图片/视频/素材二次打标验收（2026-06-03 待执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/image` 通过真实 `/api/v1/offers` 展示当前 Workspace 商品列表 | 内容管理员 | 通过 | 浏览器直达 `/content/image`，新库无 Offer 时显示“暂无可用商品”；无 application error |
| `/content/image` 通过真实 `/api/v1/image-templates` 展示可用海报模板 | 内容管理员 | 通过 | 当前工作室保留“简述配图 / 模板海报”切换；2026-06-07 E2E `image studio replays template, reference, lineage, refine, and delete actions with real APIs` 已覆盖模板读取、poster job 创建、brief job、参考素材推荐、版本链、精修子版本和删除 |
| `/content/image` 通过真实 `/api/v1/image-jobs` 分页展示历史图片生成作业 | 内容管理员 | 通过 | 历史列表、坏图状态、版本链、精修和删除由真实 API 覆盖；坏图不再泄漏长 alt 文案，截图见 `studio-screenshots/image-studio-remock/current-after-bad-preview-safe-loaded.png` |
| `/content/image` 简述模式调用 `/api/v1/image-jobs/brief`，失败显示真实错误 | 内容管理员 | 通过 | 当前环境慢服务/失败时展示业务化错误，不暴露 `timeout / exceeded`；截图见 `studio-screenshots/image-studio-remock/current-after-generate-error-sanitized.png` |
| `/content/videos` 当前完成范围处理 | 内容管理员 | 通过 | **排除项**：直达页只展示排除说明，不触发 `/api/v1/creations/{creation_id}/videos` |
| `/content/offers/[id]` 的“素材”Tab 读取商品级素材与搜索结果 | 内容管理员 | 通过 | 2026-06-06 使用真实 cookie 登录，素材 Tab 默认命中 `/api/v1/assets/search?scope_type=offer&scope_id=47be843d-ba37-4dca-bac6-6e02971d0135&page=1&page_size=24`，显示真实素材 24/49 条；输入临时文案标题后命中带 `q=acceptance-copy-slice-*` 的真实搜索请求。2026-06-07 追加当前源码局部回放：在真实 Offer 素材 Tab 创建 `acceptance-asset-copy-*` 临时素材后，以标题点击“搜索”，捕获 `GET /api/v1/assets/search?q=...` 返回 2xx，列表显示该临时素材 |
| `/content/offers/[id]` 的“素材”Tab 支持上传、重新识别、手动修正标签和删除 | 内容管理员 | 通过 | 2026-06-06 使用临时真实图片素材完成上传、标签修正、识别记录、重新识别点击和删除清理；截图见 `studio-screenshots/offer-detail-batch/03-assets-after-upload.png`、`04-assets-after-tag-edit.png`、`05-assets-jobs.png`、`13-assets-after-reparse-click.png`、`14-assets-after-reparse-cleanup.png` |
| `/content/offers/[id]` 的“素材”Tab 支持新建文案素材与片段抽屉 | 内容管理员 | 通过 | 2026-06-06 真实点击“新建文案素材”命中 `POST /api/v1/assets/copy` 返回 201，临时素材 `16aca088-54e3-4b3d-a52f-af20dc4ca76e` 随后通过页面删除，`DELETE /api/v1/assets/{id}` 返回 204，再查为 404；点击真实图片素材“查看片段”命中 `/api/v1/assets/8766b189-6e54-40e1-8e20-ea96733e839c/slices` 返回 1 条，单层抽屉显示 `Image 299x314`。2026-06-07 追加局部回放重新创建临时文案素材：点击“新建文案素材”命中 `POST /api/v1/assets/copy`，点击该素材“查看片段”命中 `GET /api/v1/assets/{id}/slices` 并打开“素材片段”抽屉，关闭抽屉后通过页面确认框删除，`DELETE /api/v1/assets/{id}` 返回 204，临时素材已清理。截图见 `studio-screenshots/offer-assets-copy-slices-batch/12-final-slice-loaded-desktop.png`、`09-final-copy-search-desktop.png` |
| `/content/image`、`/content/videos`、商品“素材”Tab 均覆盖加载中、请求失败、空数据状态 | 内容管理员 | 通过 | 图片/视频空态与错误态已浏览器验证；商品素材 Tab 已覆盖空态、上传后、编辑态、识别记录、片段抽屉、缩略图 404 占位和删除清理；素材标签已业务化，不显示 `channel_fit / selling_point / content_form / image_with_text`，截图见 `studio-screenshots/offer-detail-batch/10-assets-business-tags.png` 与本批次截图目录 |
| 三个前端表面无内联 mock、模拟生成、Unsplash mock 图或硬编码 mock id | 前端开发 | 通过 | `node frontend/tests/api-modules-static.test.mjs` 9/9 通过 |

## Content 可达全量真实浏览器验收（2026-06-04 补充）

> 当前验收基线：默认 `docker/content/docker-compose.yml` stack，API `127.0.0.1:8001`、PG `127.0.0.1:55433`、nginx `127.0.0.1:8081`、Oransim `content-oransim-1`，本机生产 Next 前端 `127.0.0.1:3005`，`CONTENT_API_INTERNAL_URL=http://127.0.0.1:8001`。旧独立验收 project 只保留为历史执行记录。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/login` 使用真实账号登录并获取后端 cookie | 管理员 | 通过 | 2026-06-05 自动化使用 `acceptance-admin@example.com / Acceptance123!` 登录，成功后 `/api/v1/auth/me` 返回管理员身份 |
| `/settings` 读取 LLM、media provider、capability、日志、版本和 Oransim 配置 | 管理员 | 通过 | 2026-06-05 验证页面可达、当前管理员和默认 stack `/health`；详细设置 tab 接口见上方“设置页”表 |
| `/content/offers` 商品/服务列表、筛选、创建入口和完整度读取 | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录复验；桌面列表无横向溢出，首屏可见整体完整度、真实商品卡和“新建商品”入口。创建弹窗桌面/移动均可达，移动 `390x844` 下“生成知识建议”和“创建并写入知识库”均在首屏，长推断结果桌面顶部对齐不遮挡操作区。追加成功路径：真实点击创建弹窗完成推断、Offer 创建和 Knowledge 写入，接口分别返回 200/201/2xx，临时数据已清理；LLM 字符串建议项和 `proof_note` 等类别漂移已在后端规范化。provider 不可用时创建按钮保持业务化阻断，不模拟成功。截图见 `studio-screenshots/offers-batch/01-offers-desktop-current.png`、`02-offers-create-modal-desktop.png`、`03-offers-mobile-current.png`、`04-offers-create-modal-mobile.png`、`05-offers-create-blocked-mobile.png`、`06-offers-infer-running-mobile.png`、`07-offers-infer-result-mobile.png` |
| `/content/offers` 创建向导知识推断流式展示 | 内容管理员 | 通过 | 2026-06-09 默认 `docker/content` stack + `http://localhost:8081` 真实 cookie 登录；`content-partial-capability-acceptance.spec.ts --grep "offer creation wizard"` 通过，点击“生成知识建议”命中 `/api/v1/ai/infer-offer-knowledge-stream`，结果到达后可创建并写入知识库；推断失败继续阻断创建，不回退非流式模拟成功。 |
| `/content/offers/[id]` 商品详情概览、知识、策略、素材、记忆链路 | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3016` 使用真实 Offer 验证详情页可达；概览首屏按原 HTML/mock 的紧凑工作台节奏重绘为固定左轨 + 右工作区，真实展示知识条目、素材文件、策略单元、内容选题与引用记录；记忆 Tab 已完成真实 CRUD 与合并引用视图回放。2026-06-07 使用 `127.0.0.1:3005` 复跑策略推荐知识/素材绑定与移除，接口返回 201/204，临时素材已清理；同日追加素材 Tab 按钮级回放，新建文案素材、搜索、查看片段和删除均由真实页面点击触发，临时素材已清理。 |
| `/content/brands` 品牌套件列表与 CRUD | 内容管理员 | 通过 | 2026-06-06 当前源码复验完成工作台收口；真实企业级套件 1 个、商品级套件 1 个，列表不展示长篇语气全文，配置入口可达。2026-06-05 另使用 `acceptance-` 前缀临时 Offer-scoped BrandKit 完成 create/update/delete；2026-06-07 追加页面点击保存回放，临时 Offer-scoped BrandKit 已清理；避免违反 Workspace 级 BrandKit 单例规则 |
| `/content/brands/[id]` 品牌颜色、字体、素材链接和主素材 | 内容管理员 | 通过 | 2026-06-06 使用真实企业级 BrandKit 详情完成桌面/移动复验和保存按钮真实写入；页面回读 `/api/v1/brandkits/{id}/*` 子资源且无 application error。2026-06-07 追加当前源码局部回放：创建临时 Offer 与 BrandKit 后打开详情页，修改规范名称、说明、品牌语气并点击“保存配置”，`PATCH /api/v1/brandkits/{id}` 返回 2xx，随后 `GET /api/v1/brandkits/{id}` 回读一致；临时数据已删除。品牌语气建议仍依赖后端生成服务与用户上传资料，本轮未上传额外文件 |
| `/content/knowledge` 知识库读取、筛选、批量写入、Offer 级导入和知识问答 | 内容管理员 | 通过 | 2026-06-06 当前源码复验完成读取、筛选、手动新增删除、批量导入删除和商品智能梳理失败态清洗；知识问答面板读取真实风格并真实触发提问接口，页面显示真实回答/引用且不伪造答案。2026-06-10 当前口径改为默认流式：页面不再展示“流式回答”开关，提问直接命中 `/api/v1/apps/kb-qa/ask/stream` 并增量显示结果；异常时继续保留业务化失败态。 |
| `/content/assistant` 角色、会话、消息 SSE、记忆操作 | 内容管理员 | 通过 | 2026-06-06 当前源码复验角色、会话、消息和记忆读取均可达；页面文案已业务化为“智能问答 / 会话列表 / 会话整理 / 记忆整理”，桌面与移动红线扫描为空。provider 恢复后，`browser-acceptance.spec.ts` 真实发送触发 `/api/v1/assistant/threads/{id}/messages/stream` 并返回 2xx，不再沿用旧 provider 阻塞结论。2026-06-07 追加记忆按钮级回放：编辑、接受、拒绝候选记忆分别命中真实 PATCH / accept / reject 接口。 |
| `/content/assistant` 打字机输出与即时追问 | 内容管理员 | 通过 | 2026-06-09 默认 `docker/content` stack + `http://localhost:8081` 真实 cookie 登录；`browser-acceptance.spec.ts --grep "21. /content/assistant|assistant memory candidates"` 通过，发送后 `token` 增量进入助手气泡，不只显示“正在生成”；收到 `answer_done` 后发送按钮恢复，第二问无需刷新即可继续发送，`memory_candidate/done` 仅做后台刷新。 |
| `/content/assistant` 会话侧栏与整理区收口 | 内容管理员 | 通过 | 2026-06-10 默认 `docker/content` stack + `http://localhost:8081` 真实 cookie 登录复验；页面 DOM 为两栏 `lg:grid-cols-[300px_minmax(0,1fr)]`，旧右侧 `aside.order-3` 和三栏 `280px/320px` 布局已退场；“会话整理 / 记忆整理”位于会话侧栏底栏，点击“会话整理”后在侧栏内覆盖会话列表并显示“归档当前会话 / 删除当前会话 / 返回会话列表”。 |
| `/content/kols` KOL 档案与 Workspace-KOL 关系 CRUD | 内容管理员 | 通过 | 2026-06-05 验证页面可达，并用 `acceptance_` 前缀临时 KOL profile 完成 create/update/delete。2026-06-07 追加浏览器按钮级回放，页面创建临时达人档案和 Workspace-KOL 合作关系，接口返回 2xx，页面显示“合作中”，临时数据已删除；不等于 KOL 组合优化完成 |
| `/content/reports` 成效报告、渠道筛选、偏差摘要、沉淀方向抽屉 | 内容管理员 | 通过 | 2026-06-06 当前源码复验真实查询 200，左控制轨 + 右成效面板完成，返回 1 条真实发布回流记录；桌面/移动红线扫描为空且无横向溢出，抽屉打开、创建临时创作方向、跳转商品策略 Tab 与清理均已真实通过。2026-06-07 当前源码 `127.0.0.1:3005` 追加回放：开始日期、结束日期和渠道筛选均触发 `/api/v1/reports/prediction-vs-actual` 真实查询，页面展示“发布回流 / 发布记录”统计区。完整反事实排序和自动学习规则仍不在本次完成范围 |
| `/content/publish` 渠道、任务、确认/驳回/重试、指标回传 | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录复验；桌面首屏可同时预览新增渠道、创建发布任务、真实渠道和最近任务，任务标题从真实 Creation 或发布任务快照展示。任务行“回传”动作通过 `publishApi.updateJobMetrics` 命中真实 `PUT /api/v1/publish/jobs/{id}/metrics`；使用现有已确认任务保存指标后页面显示成功，成效分析可继续消费该回流。2026-06-07 复跑真实点击“创建发布任务”：使用现有 `feishu_approval` review 通道，接口返回 201，页面显示新任务“确认 失败”，不再出现 500 或 status code；临时 job / Creation 已清理。同日追加发布渠道 CRUD 回放：页面创建 `acceptance-publish-channel-*` 临时渠道返回 201，卡片可见后通过页面删除按钮确认删除返回 204；临时渠道已清理。未触发外部飞书送达成功态，真实外部送达依赖私有表单配置 |
| `/content/publish` 创建区对齐与窄屏任务行展示 | 内容管理员 | 通过 | 2026-06-10 默认 `docker/content` stack + `http://localhost:8081`，浏览器 viewport 约 `1200px` 复验；顶部“新增渠道 / 创建发布任务”为 `grid items-stretch` 双等宽工作区，最近发布任务行为 `flex flex-col ... xl:flex-row`，标题断词、状态与操作按钮分组换行，`scrollWidth <= clientWidth`，未出现横向溢出或按钮挤压。 |
| `/content` 创作中心列表、筛选、删除、发布前确认、发送队列入口 | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录；默认列表与发送队列已由基线套件覆盖。2026-06-07 复跑 `content-partial-capability-acceptance.spec.ts`：创建临时 Creation 与 review batch，`/content?review_batch_id=...` 深链真实读取 `/api/v1/creations/review-list/{id}` 并显示发布前确认工作区；显式选择同 Workspace `feishu_bot` review 通道后提交，`POST /api/v1/creations/review-list/{id}/submit` 返回 201，临时 job / Creation / acceptance 通道已清理。同日追加当前源码局部回放：创建 `acceptance-content-delete-*` 临时 Creation，打开 `/content` 后用页面搜索定位卡片，点击删除按钮并确认浏览器弹窗，`DELETE /api/v1/creations/{id}` 返回 204，页面显示“创作内容已删除，列表已刷新。”且卡片移除；临时 Creation 已清理。飞书审批通道因表单必填日期控件校验失败不作为通过证据。 |
| 全局意见反馈入口读取状态与本地邮件替身提交 | 内容管理员 | 通过 | 2026-06-06 当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录；顶栏“意见反馈”入口通过 `/api/v1/feedback/status` 读取 enabled 状态，填写反馈并提交，`POST /api/v1/feedback` 返回 204，页面显示“反馈已发送，感谢你的帮助。”；使用 `MAIL_TYPE=local` 本地邮件替身，不需要真实 Gmail SMTP 密码，不写入或回显私密配置。 |
| `/content/topic` 选题工坊生成、保存、历史、评分、删除 | 内容管理员 | 通过 | 2026-06-07 使用当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录单项复验；页面真实点击“生成选题”命中 `POST /api/v1/apps/topic-studio/run/stream` 并返回 200，生成临时 Topic Plan，页面显示“本次生成结果”和“脚本”跳转，随后通过真实 `DELETE /api/v1/topic-plans/{id}` 清理。容器日志记录本次清理前新 Topic Plan `b52747b7-98ff-4e19-b8a0-1799deef315c`；测试不以固定 LLM 文案作为断言，上游失败时仍保留业务化失败态，不模拟成功。 |
| `/content/topic` 选题流式 thinking 折叠展示 | 内容管理员 | 通过 | 2026-06-09 默认 `docker/content` stack + `http://localhost:8081`；`content-reachable-acceptance.spec.ts --grep "topic studio generates"` 通过，真实点击命中 `/api/v1/apps/topic-studio/run/stream`，生成过程使用统一小字号 thinking 折叠面板，结果来自真实 `plan` 事件和已保存 Topic Plan。 |
| `/content/topic` 自动推荐选题动态上下文入参与真实填入 | 内容管理员 | 通过 | 2026-06-10 默认 `docker/content` stack + `http://localhost:8081` 真实 cookie 登录复验；“创意切入选题” placeholder 随当前商品、渠道与语言动态渲染，不出现写死演示推荐语。点击“自动推荐选题”真实命中 `/api/v1/apps/script-writer/suggest-topic` 并返回 200，textarea 写入“一个人怎么把小红书、抖音、视频号的内容同时稳定更起来？我们用一套AI系统给你做到了”；静态测试同时断言后续 `/api/v1/apps/topic-studio/run/stream` payload 使用当前 textarea 的 `instruction`。 |
| `/content/script` Creation 高级编辑：段落手改、段落改写、B-roll 重写、B-roll 素材建议 | 内容管理员 | 通过 | 2026-06-06 使用当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录，从真实脚本历史查找结构化 Creation 进入已保存 Creation 工作区。段落手改真实命中 `PATCH /api/v1/creations/{id}/sections/{section_id}`；段落改写真正触发 `POST /api/v1/creations/{id}/refine-sections`；B-roll 素材建议真实命中 `POST /api/v1/creations/{id}/broll-suggestions?aspect=portrait` 并返回 200；B-roll 重写真实命中 `POST /api/v1/creations/{id}/regenerate-broll-plan`，当前 seed provider 下局部套件 7/7 通过。本轮确认旧 15 秒 Axios timeout 会中止慢 LLM 请求，已将该调用和 Playwright 慢线等待对齐到 180 秒；后端窄测继续覆盖字符串时长归一化与 provider 失败翻译。若未来 provider 不可达，页面仍必须展示业务化失败态，不泄露密钥、模型或状态码。 |
| `/content/article` 图文内容生成、保存 Creation、历史和评分 | 内容管理员 | 通过 | 2026-06-07 使用当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录单项复验；页面真实点击“一键生成结构化图文”命中 `POST /api/v1/apps/script-writer/generate/stream` 并返回 200，后端日志确认 `ScriptWriter: saved creation 005a5eab-ced1-4473-9069-5cc39a2d805b`、生成 1882 字符，页面显示“本次生成结果”，随后通过真实 `DELETE /api/v1/creations/{id}` 清理。测试不再锁旧示例文案或 LLM 固定词，以真实 Creation 写入和非空结果为准。 |
| `/content/article` 图文流式 token 与 thinking 折叠展示 | 内容管理员 | 通过 | 2026-06-09 默认 `docker/content` stack + `http://localhost:8081`；`content-reachable-acceptance.spec.ts --grep "article studio generates"` 通过，真实点击命中 `/api/v1/apps/script-writer/generate/stream`，`token` 逐字追加到结果区，thinking 面板生成中展开并在完成后折叠，思考原文不进入最终图文正文。 |
| `/content/script` 脚本生成、Oransim 预测、ROI 回写和历史展示 | 内容管理员 | 部分通过 | 2026-06-04 已用默认链路验证脚本批量生成、`predict.oransim` completed、Creation ROI 回写与前端展示。2026-06-07 使用当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录补回放；真实点击“一键批量生成分镜脚本”命中 `POST /api/v1/ai/script-writer/generate/stream`。当前上游慢线 45 秒内未返回可保存结果时，前端已从无限 loading 收口为“当前脚本生成服务暂不可用，请稍后重试。”，按钮恢复可再次操作；同页历史区继续展示已完成 Oransim 预测脚本，业务文案为“预估回报 / 已完成”，DOM 扫描无密钥、模型、状态码或底层鉴权错误词，未模拟成功。本轮尚未拿到稳定的新脚本版本成功写入证据，需继续补完整成功链路。 |
| `/content/script` 单篇/批量真实流式边界 | 内容管理员 | 通过 | 2026-06-09 默认 `docker/content` stack + `http://localhost:8081`；静态测试确认单篇脚本复用 `/api/v1/apps/script-writer/generate/stream` 的 `token/thinking`，批量脚本只按 `/api/v1/ai/script-writer/generate/stream` 的 `batch/version_start/version_done/done` 展示版本落地进度；真实浏览器批量验收通过并验证 Oransim 预测回写与历史展示。 |
| Assistant 思考过程紧凑展示并完成后移除 | 内容管理员 | 待复验 | 使用 `http://localhost:8081/content/assistant` 真实 cookie 登录，发送会触发 thinking 的问题；生成中只出现一个“思考过程”紧凑面板，文本为单块、最多 5 行、隐藏滚动条、不逐词竖排；收到 `answer_done` 后面板移除，可立即追问。 |
| KB-QA 思考过程接入统一面板 | 内容管理员 | 待复验 | 使用 `/content/knowledge` 选择商品提问，真实命中 `/api/v1/apps/kb-qa/ask/stream`；`thinking/thinking_done` 在答案上方进入共享“思考过程”面板，`result` 后移除，最终答案只显示正文与引用知识。 |
| Offer 创建推断思考过程不逐条渲染 | 内容管理员 | 待复验 | 使用 `/content/offers` 新建商品并点击“生成知识建议”，真实命中 `/api/v1/ai/infer-offer-knowledge-stream`；生成中“思考过程”只显示一个字符串块，`result` 或 `error` 后移除，失败仍阻断创建。 |
| Topic / Article / 单篇 Script 思考过程统一展示 | 内容管理员 | 待复验 | 使用 `/content/topic`、`/content/article`、`/content/script` 的非批量文本生成路径；thinking 面板标题为“思考过程”，生成中显示转动图标，成功或失败后移除；脚本批量继续只展示批次/版本进度，不进入思考面板。 |
| `/content/image` brief、poster、参考素材、素材亮点、查重、历史、精修、版本链和删除 | 内容管理员 | 通过 | 2026-06-06 当前源码继续按 mock 收口左控制轨，并把首屏核心路径调整为 `图片简述 → 图片画面宽高比例 → 一键绘制高保真原创配图 → 知识灵感 → 参考图库 → 补充参考 → 高级设置`；桌面和移动均无横向溢出，页面无密钥、模型、状态码或底层鉴权错误词。2026-06-07 追加单项回放：真实点击 brief / poster，poster 捕获 `POST /api/v1/image-jobs` 且后端落库真实模板 job；参考素材推荐真实点击；打开已落库 brief job 后显示版本链；精修点击触发 `POST /api/v1/image-jobs/{id}/refine` 并落库子版本；页面“删除图片”真实删除选中 job。由于图片端点同步等待外部 provider，验收脚本使用真实请求发出和 job 状态轮询，不模拟完成；临时 `acceptance-image-*` 与“验收模板海报主卖点*”job 已清理。 |
| `/content/proposals` 旧方案管理退场说明 | 内容管理员 | 通过 | 2026-06-05 验证退场说明页可达，无 Proposal CRUD 伪造；2026-06-07 追加点击“前往创作中心”跳转 `/content` 并显示“创作工坊” |
| 直达 `/content/videos` 视频排除页 | 内容管理员 | 通过 | 2026-06-05 验证“视频生成已排除”页面可达，不补 legacy video API；2026-06-07 追加点击“继续图片创作”跳转 `/content/image`，只证明排除页边界和跳转 |

## 工作室两栏与加载故障复验（2026-06-06 补充）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/topic`、`/content/article`、`/content/script` 恢复为两栏工作台 | 前端开发 | 通过 | 已移除 Topic/Text 右侧主工作区的内层 `xl:grid-cols-[...]` 横向拆分，页面恢复为左侧上下文 rail + 右侧输入/结果上下堆叠；静态红线 `topic and text studios use a two-column workspace, not nested three-column canvases` 通过。 |
| `missing required error components` / `global-error.js` 加载故障 | 前端开发 | 通过 | 真实浏览器复现为 Next/Turbopack dev cache 异常；已停止旧 `3016` dev 进程、校验并清理 `frontend/.next` 后重启。服务恢复后 `/content/topic` HTTP 200，热路径日志从首轮 4.8s 编译后降至 45-137ms，未再出现 error component 缺失日志。可批注链接：`http://127.0.0.1:3016/content/topic?acceptance=clean-20260606`。 |
| 两栏工作室桌面 / 移动截图留痕 | 内容管理员 | 通过 | 使用真实登录 `acceptance-admin@example.com / Acceptance123!` 截图：`studio-screenshots/two-column-batch/01-topic-desktop.png`、`02-topic-mobile.png`、`03-article-desktop.png`、`04-article-mobile.png`、`05-script-desktop.png`、`06-script-mobile.png`。尺寸校验：桌面均 1440x900，移动均 390x844，长宽比正常。 |
| 两栏工作室首屏和红线扫描 | 内容管理员 | 通过 | 截图指标见 `studio-screenshots/two-column-batch/metrics.json`：Topic 桌面 CTA `y=576/bottom=620`、结果 `y=678/bottom=698`；Topic 移动 CTA `y=799/bottom=843`；Article 移动 CTA `y=591/bottom=635`、结果 `y=693/bottom=713`；Script 移动 CTA `y=627/bottom=671`、结果 `y=729/bottom=749`。三页桌面/移动均无横向溢出，未出现密钥、模型、状态码、底层请求失败或鉴权错误词。 |
| 预览 / 加载慢线索 | 前端开发 | 部分通过 | 当前无法加载主因已定位为 dev cache 损坏并清理。重启后 dev 日志显示 `/content/topic`、`/content/article`、`/content/script` 热路径多为 24-137ms；另观察到 `/content/image` 历史图片路径 `/uploads/generated_images/...png` 返回 404 且单个请求约 703-729ms，这是后续图片预览慢的真实线索，需在图片批次继续处理。 |
| `/content/article`、`/content/script` 个性化参数恢复 | 内容管理员 | 通过 | 2026-06-06 按参考图恢复输入卡内参数行：语言版本、分发渠道、设定人设、内容目标、叙事结构、目标字数/脚本版本、预估预算均来自 `/api/v1/apps/script-writer/platforms/personas/structures/goals` 与本地状态，不再放到结果区后方。桌面截图见 `studio-screenshots/parameter-restore-batch/01-article-parameters-restored.png`、`02-script-parameters-restored.png`；CTA 仍在参数行后，结果区仍在下方，两栏未回退。 |
| 工作室输入框写死示例清理 | 前端开发 | 通过 | 已删除 Topic、Article、Script、Image 中 `例如/如：/大型商场/防刮/测试实录/无机石地铺/高冷灰` 等 happy-path 示例式 placeholder；图片描述改为 `imageBriefPlaceholder`，根据当前商品或创作方向动态生成。红线见 `frontend/tests/phase2-generation-static.test.mjs` 的 `studio text inputs avoid hardcoded happy-path example placeholders`。图片截图见 `studio-screenshots/parameter-restore-batch/03-image-dynamic-placeholder.png`。 |

## Content 主链真实接线与 UI 回归

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 设置页创建公众号账号 | 内容管理员 | 待执行 | 使用真实 cookie 登录 `/settings`，只选择“公众号”并填写账号名称；不得出现 AppID、AppSecret、Token、Cookie 或 Profile。 |
| 设置页创建小红书账号 | 内容管理员 | 通过 | 2026-07-13 使用真实 cookie、当前源码 Next `127.0.0.1:3005` 和真实能力响应；小红书选项在能力加载后可见，新增临时账号返回 201 且后端派生 `browser_profile`，页面可见后清理账号返回 204。 |
| 小红书云端登录入口 | 内容管理员 | 已被 2026-07-14 安全验收替代 | 旧记录曾允许跳转到宿主机 noVNC，已废弃；当前必须通过同源认证网关和账号级 WebSocket 会话。 |
| 平台账号验证状态 | 内容管理员 | 待执行 | 点击“验证凭证”或“验证登录状态”后，只有 verify 成功才显示最近验证时间；“准备登录入口”完成不得等同于验证通过。 |
| 发布中心未验证账号 gating | 内容管理员 | 待执行 | `/content/publish` 保留可发布内容列表；选择未验证账号时提交按钮禁用并显示“请先在设置页验证平台账号”。 |
| 发布中心真实 runner gating | 内容管理员 | 阻塞 | OpenCLI、账号浏览器进程、DevTools、noVNC 静态资源或同源网关未就绪时显示中文阻塞原因；具备真实账号和 runner 后只验收草稿 TaskRun。 |

> 本轮执行记录：2026-07-07，尝试使用 `http://127.0.0.1:3005` 运行轻量 Playwright 可达性验收；前端 dev server 可启动，但 Content API `http://127.0.0.1:8001/health` 连接被拒绝，`docker compose -f docker/content/docker-compose.yml up -d postgres oransim api content-worker` 在 180 秒内未完成启动且未留下运行容器。本轮浏览器真实点击因此阻塞在运行栈启动与外部 provider/账号配置，未使用 mock 或 fake runner 替代。

## DAM 耦合点验收模板

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 本阶段不调用未实装 DAM 后端 | 内容管理员 | 通过 | DAM 后端 `apps/api/dam/` 仍为骨架 |
| 需要 DAM 数据联调时使用带 `mock` 标识的数据或脚本 | 内容管理员 | 通过 | 未发现跨域 DAM mock 调用 |
| mock 不进入普通 content 页面运行路径 | 内容管理员 | 通过 | 当前 content 页面仍使用内联 mock，待接线后验收 |

## Playwright 自动化测试

测试文件位于 `frontend/tests/browser-acceptance.spec.ts` 与 `frontend/tests/content-reachable-acceptance.spec.ts`，覆盖上述表格中标记为"通过"的检查项。

执行方式：

```bash
cd frontend/tests
npx playwright test browser-acceptance.spec.ts --config=playwright.config.ts

cd ../
pnpm exec playwright test tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --reporter=line
```

执行结果：

- 2026-06-07 第二组补验收：`pnpm -C frontend typecheck` 通过；`content-partial-capability-acceptance.spec.ts --grep "KB-QA streams|assistant memory"` 2/2 通过，覆盖 KB-QA 流式 `/ask/stream` 与 Assistant 记忆编辑/接受/拒绝；`content-reachable-acceptance.spec.ts --grep "image studio replays"` 1/1 通过，覆盖图片工作室 brief、poster、参考素材推荐、lineage、refine 子版本和删除。图片同步生成响应慢的根因已定位为外部 provider 慢线，测试改为真实请求 + job 落库轮询，临时图片 job 已通过真实 DELETE 清理。
- 2026-06-07 后续三项补验收：`content-partial-capability-acceptance.spec.ts --grep "Strategy Unit|temporary channel|prediction-vs-actual"` 3/3 通过，覆盖商品策略 Tab Strategy Unit 新增/编辑/删除、发布页临时渠道创建/删除、Reports 日期与渠道筛选真实查询；本轮同步修复策略 Tab 有既有方向时无法进入新建态的问题。
- 2026-06-07 再追加三项补验收：`content-partial-capability-acceptance.spec.ts --grep "confirms a delivered review job|rejects a delivered review job|saves a new Strategy Unit"` 3/3 通过，覆盖发布页确认 + 指标回传 + 删除、发布页驳回 + 删除、Reports 沉淀方向抽屉保存 Strategy Unit；临时 publish job、Strategy Unit、必要时创建的 review channel 均由测试清理。
- 2026-06-06 `content-reachable-acceptance.spec.ts`：**11 通过 / 0 失败**，当前源码 Next dev `127.0.0.1:3005` + 默认 Content API `127.0.0.1:8001`，覆盖 Content 可达全量 smoke、临时真实 BrandKit/KOL/Creation API replay、topic/article/image 页面按钮级生成与 reports/image/assistant/publish API 探针；本次将 Article 慢线单测上限调为 120 秒、生成轮询调为 75 秒，并把旧固定词匹配改为真实 Creation 写入与非空结果校验。
- 2026-06-06 `/content/offers` 创建流程复验：真实 cookie 登录 `127.0.0.1:3005`，追加成功路径回放；页面点击“新建商品”后填写 `acceptance-offer-click-*` 临时商品，`POST /api/v1/ai/infer-offer-knowledge` 返回 200，`POST /api/v1/offers` 返回 201，`POST /api/v1/knowledge/batch-upsert` 写入知识，随后清理临时 Knowledge、BrandKit 与 Offer。本轮补修真实模型输出漂移：字符串建议项转为知识项，`proof_note` 等非法类别归一为合法 Knowledge 枚举，OpenAI-compatible 后端调用设置 180 秒总 timeout / 30 秒连接 timeout，创建弹窗长结果保持顶部对齐可点击。历史失败态截图保留在 `studio-screenshots/offers-create-batch/`，provider 不可用时仍以业务化失败态阻断创建。
- 2026-06-06 `/content/offers/[id]` 策略 Tab 复验：真实推荐知识/素材均可见；早前绑定 POST 500 阻塞已修复。追加 `content-partial-capability-acceptance.spec.ts` 通过真实点击完成推荐知识绑定/移除与推荐素材绑定/移除，接口返回 201/204，临时文案素材已清理；“去选题工坊”跳转并预选真实商品与策略通过。补跑 `content-partial-capability-acceptance.spec.ts` 7/7、publish/feishu/review-list/strategy 相关后端窄测 22/22 通过。
- 2026-06-06 `/content/offers/[id]` 记忆 Tab 复验：真实读取 `/api/v1/memories` 和 `/api/v1/memories/for-offer/{offer_id}`，页面按钮完成临时商品记忆新增、编辑、暂停、恢复和删除清理；桌面/移动无横向溢出，红线词扫描为空。
- 2026-06-06 `/content/offers/[id]` 总览复验：真实 Offer `cae3e1c9-89a6-4d09-909f-ab030fc1f20b` 下读取 `/context`、`/consumption_summary`、`/coverage-review`，总览从散卡改为“知识库完整度”左轨与“内容准备 / 使用记录”右工作区；桌面 `1440x900` 与移动 `390x844` 无横向溢出，红线词扫描为空。
- 2026-06-06 `content-capability-audit-2026-06-04.html` 目标状态范围回放复核：当前源码 Next dev `127.0.0.1:3005` + 真实 cookie 登录，`browser-acceptance.spec.ts` + `content-reachable-acceptance.spec.ts` 合计 33/33 通过；`content-partial-capability-acceptance.spec.ts` 7/7 通过。已修正 Offer 创建成功路径、Feedback 本地邮件替身、Review List feishu_bot 提交、发布任务创建 500、策略推荐知识/素材绑定 500 和跨 Workspace 前置数据漂移；Offer 创建补齐 LLM 输出字符串项/非法类别归一化、后端 OpenAI-compatible timeout 与前端慢线等待；Creation 高级编辑在 seed provider 恢复后完成真实点击回放，B-roll 重写慢线已避免被前端 15 秒默认 timeout 提前中止，同时保留 provider 失败返回 503 业务态的后端回归保护。审计 HTML 已按真实结果回写，不可回放为成功的项继续按外部凭证依赖、配置禁用、当前范围排除或 Oransim 高阶待验证忠实记录。
- 2026-06-05 失败修正记录：将侧栏文案等于 H1 的脆弱断言改为 `main` 区域可见标题；BrandKit CRUD 改为 Offer-scoped 临时数据以遵守 Workspace 级 BrandKit 单例；Creation payload 改用当前 `content` 字段；Reports 探针补齐必需查询参数。
- 全量 `browser-acceptance.spec.ts`：**22 通过 / 0 失败**，当前源码 Next dev `127.0.0.1:3005` + 默认 Content API `127.0.0.1:8001`，覆盖登录 3 + 设置 7 + 基础 Content 2 + Phase 1 Content 5 + KOL/Reports/Assistant/Proposals 5 项。
- Phase 1 单独运行：**4 通过 / 1 跳过**，`/content/brands/[id]` 使用临时真实 BrandKit 完成验收并删除。
- in-app Browser 直接打开 `/content/offers`、`/content/brands`、`/content/knowledge`：3 页均显示预期 H1，未出现 application error，未回到登录页。

前提条件：
- 可回放 Playwright 验收默认使用生产 Next 前端 `http://127.0.0.1:3005` 与 Content API `http://127.0.0.1:8001`
- 当前工作室真实验收使用本机生产 Next 前端 `http://127.0.0.1:3005` 与 Content API `http://127.0.0.1:8001`
- 工作室验收时浏览器侧保持同源 `/api/*`，Next server-side rewrite 使用 `CONTENT_API_INTERNAL_URL=http://127.0.0.1:8001`
- 首次运行自动执行 `beforeAll` 登录并缓存 cookie 到 `.auth-state.json`

## BrandKit / AI 创作工坊语义回归验收（2026-06-05 已执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 使用当前源码 dev server 验证本轮改动 | 前端开发 | 通过 | Next dev `http://127.0.0.1:3006`，`CONTENT_API_INTERNAL_URL=http://127.0.0.1:8001`；先清理 stale `.next/dev/lock` 后启动 |
| 真实账号登录并进入受保护 Content 页面 | 内容管理员 | 通过 | 使用 `acceptance-admin@example.com / Acceptance123!` 登录，登录后可进入 `/settings` 与 Content 导航；2026-06-07 追加从侧栏真实点击 12 个 Content 入口，均进入对应页面并显示主工作区标题 |
| `/content/brands` 符合企业级单例与商品跟随语义 | 内容管理员 | 通过 | 2026-06-06 页面显示“企业品牌规范 / 商品品牌规范”，不出现独立新增表单；左控制轨 + 右结果区完成工作台收口，无 application error |
| `/content/topic` 保持选题工坊真实商品与策略单元上下文 | 内容管理员 | 通过 | 页面显示“选题工坊 / 商品 / 策略单元”，无 application error |
| `/content/image` 显示图片配置、参考素材、KB 灵感与临时参考图上传 | 内容管理员 | 通过 | 页面显示“AI 图片生成工作室 / 图片生成配置 / 参考素材 / 灵感 / 临时参考图”；灵感来自真实商品知识库和图片标签，未模拟成功 |

## 默认/通用/工作空间语义红线验收（2026-06-05 已执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/script` 左侧创作上下文展示商品摘要与方向摘要 | 内容管理员 | 通过 | 使用 `acceptance-admin@example.com / Acceptance123!` 真实登录，当前源码 Next dev `http://127.0.0.1:3016`；DOM 扫描无“默认通用 / 通用 / 自定义项 / 兜底”等模糊文案，截图见 `studio-screenshots/semantic-redline-after/script.png` |
| `/content/image` 左侧图片简述区域展示创作上下文摘要 | 内容管理员 | 通过 | 图片页左侧显示“创作上下文 / 商品摘要 / 方向摘要”，未选策略时显示“未选择创作方向”，截图见 `studio-screenshots/semantic-redline-after/image.png` |
| `/content/knowledge` 将后端 `knowledge.general` 解释为背景资料 | 内容管理员 | 通过 | 页面可见标签为“背景资料”，保留真实 `general` payload，不再向用户显示“通用”，截图见 `studio-screenshots/semantic-redline-after/knowledge.png` |
| `/content/offers` 产品服务列表不出现默认长篇介绍或模糊 fallback | 内容管理员 | 通过 | 列表读取真实 Offer 数据，DOM 扫描无“默认通用 / 通用 / 自定义项 / 兜底”等红线词，截图见 `studio-screenshots/semantic-redline-after/offers.png` |
| 工作空间切换入口仅在超级管理员且存在真实多工作空间列表时可用 | 内容管理员 | 通过 | 当前无真实多工作空间列表时侧栏显示“所属企业 / 当前企业”，按钮 `aria-label="当前企业"` 且 disabled，不出现硬编码演示工作空间名，截图见 `studio-screenshots/semantic-redline-after/settings-workspace.png` |

## 图片工作室 Remock 验收（2026-06-05 已执行）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/image` 左栏按 mock 顺序展示“图片简述 / 知识灵感 / 参考图库 / 图片画面宽高比例 / 补充参考 / 高级设置 / 生成按钮” | 内容管理员 | 通过 | 当前源码 Next dev `127.0.0.1:3016`，真实 cookie 登录，参考图库改为紧凑工具条；1240×768 首屏已露出“图片画面宽高比例”，截图见 `studio-screenshots/image-studio-remock/current-after-first-viewport-ratio.png` |
| 知识灵感 chip 来自真实商品字段、创作方向和素材标签，不展示长段灵感词 | 内容管理员 | 通过 | DOM 红线扫描无 `provider / model / HTTP / webhook / UUID / Phase / Coverage / 默认通用 / 自定义项 / 兜底 / timeout / exceeded`，截图见 `studio-screenshots/image-studio-remock/current-after-two-column-inspiration.png` |
| 参考图上传、补充参考和高级设置可达且不出现布局重叠 | 内容管理员 | 通过 | 真实上传参考图态截图见 `studio-screenshots/image-studio-remock/current-after-upload-reference.png`；高级展开态截图见 `studio-screenshots/image-studio-remock/current-after-advanced-open.png` |
| 图片生成慢服务错误态不暴露底层超时文案 | 内容管理员 | 通过 | 页面显示“请求处理时间较长，请稍后刷新或重试。”，不出现 `timeout of ... exceeded`，截图见 `studio-screenshots/image-studio-remock/current-after-generate-error-sanitized.png` |

## 2026-07-14 OpenCLI Profile 草稿闭环验收

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 设置页新增公众号/小红书账号只要求平台和账号名称 | 内容管理员 | 通过 | 2026-07-14 真实 cookie 点击验收；表单只有平台与账号名称，不显示 Cookie、Profile、远端 ID、AppID、Secret 或 Token。 |
| 登录 handoff 通过签名 API 进入账号会话 | 内容管理员 | 待复验 | 必须证明账号级 Chrome/x11vnc/DevTools 存活；WebSocket 每 15 秒复核账号、TaskRun、session 与租约，停用/删除/撤销/替换后主动断开。 |
| noVNC 不可绕过签名直接访问 | 内容管理员 | 通过 | 2026-07-15 重建后实测宿主 `127.0.0.1:16080` 连接被拒绝；worker 仅暴露 Docker 内网 VNC/CDP 端口，未认证 gateway 返回 401。 |
| Profile 跨容器持久化与可写 | 内容管理员 | 通过 | 2026-07-15 强制重建 API、worker、noVNC sidecar 与 Nginx 后，两个既有 `workspace/platform/account` Profile 目录仍存在；readiness 报告 Profile 可写、固定 worker identity 与 4 个 session slot。 |
| handoff 查询凭证不进入访问日志 | 内容管理员 | 待复验 | nginx.dev/nginx/nginx.prod 的全部 access_log 必须显式使用 `content_safe`；Uvicorn 对敏感 query 值输出 `[REDACTED]`。 |
| 小红书扫码登录、验证和 OpenCLI 草稿回传真实 remote_id | 内容管理员 | 阻塞（平台结果不可归因） | 2026-07-15 已使用真实“小红书验收账号”完成扫码和验证，并提交真实草稿 TaskRun `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20`。任务最终失败；只读 `opencli xiaohongshu drafts` 复核返回两个同标题候选 `s:530a…`、`s:dd26…`，但 `updated_at` 为空、`type=image`、无可确认草稿状态，且 artifact 没有创建前基线，无法唯一归因。主账本现已回填 `failed + task_run_id`，remote_id/证据仍为空；严禁再次提交。 |
| 公众号扫码登录、验证和 OpenCLI 草稿回传真实 remote_id | 内容管理员 | 通过（草稿阶段） | 原 TaskRun `5d8c79fa-7494-46b9-8fe8-07f18b776094` 未重复提交；修复容器适配器后，只读确认 TaskRun `0e658c97-46f7-4a44-928f-814c127638d2` 复用原空基线与 14:28:21–14:32:30 窗口，确认同标题 `appmsgid=100000001`、平台时间 14:28:52、详情状态 `draft` 和脱敏 manifest，job 已为 `draft_saved`。2026-07-16 12:10 CST 再次只读执行 `draft-detail --id 100000001`，返回同一 ID、`platform_confirmed=true`、`status=draft`、稳定编辑 URL 与平台证据引用；未调用 `create-draft`。 |
| 发布中心只显示草稿路径，不显示直发、Wechatsync 或凭证配置 | 内容管理员 | 通过 | 浏览器 DOM 与静态测试均确认产品入口只有创建草稿；direct 仅保留后端兼容。 |
| 发布中心提交后持续显示 TaskRun 运行/失败状态 | 内容管理员 | 通过 | 2026-07-15 已修复：提交响应保存 TaskRun，并复用 `getExecutorJob` 轮询；后端在入队时写 `submitted + task_run_id`，失败时保留同一账本并转 `failed`，历史筛选同时覆盖仅有 `last_error` 的旧失败任务。真实 cookie 点击复验显示“历史 1 条 / 失败”，证据抽屉只显示业务状态且无 remote_id/debug 字段；点击“重试”只打开“配置草稿”，请求记录无 executor POST，未再次提交。 |
| API 与 worker 复用同一证据卷执行只读 reconciliation | 内容管理员 | 通过（部署修复） | 2026-07-16 确认 worker 中原 TaskRun manifest 存在而 API 不可见；API 已只读挂载既有 `content_executor_artifacts`，未复制或新建证据存储。挂载后源 manifest 可读，并如实暴露其缺少 `baseline_ids` 的历史阻断。 |
| 公众号公开轮询状态在发布中心全程可感知 | 内容管理员 | 通过（待人工发送） | 2026-07-16 通过现有 `restart-poll` 创建只读 TaskRun `814d04de-49c1-4408-9274-60a6ba7554f6`，未调用 create/publish/freepublish。发布中心真实 cookie 复验显示历史 2 条；公众号仍为“草稿成功”，证据抽屉显示确认 TaskRun `0e658c97-46f7-4a44-928f-814c127638d2`、公开核验“核验中”、平台时间、核验窗口和确认时间，且无 remote ID、local key、artifact refs 或 direct publish。 |
| 公众号人工发送前平台安全验证 | 内容管理员 | 阻塞（等待用户） | 2026-07-16 已通过 fresh login TaskRun `39b877f9-18d8-48d8-9252-6d821b1c94a3` 打开同一持久 Profile，公众号后台可见唯一目标草稿；进入编辑页时平台显示“环境异常，完成验证后即可继续访问”。必须由用户点击“去验证”并完成安全验证，系统不得代点、绕过或调用发送接口。 |

> 2026-07-15 补验收记录：tracked-files-only 上下文成功构建 `content-worker-browser`；当前 worktree API、browser worker、noVNC sidecar、Nginx 和 frontend 强制重建成功。后端平台账号/执行器相关用例 `54 passed`，前端 typecheck 与定向 ESLint 零错误（仅一条图片优化 warning），相关静态测试 `34 passed`，OpenSpec strict 通过；真实 cookie 浏览器点击验证设置页发布配置和 Content 全域路由（包含发布中心）均通过。真实小红书账号已完成扫码、验证和一次草稿任务提交，但任务结果不可观测且未取得 remote_id/平台状态/证据，因此 5.5 仍未完成，不得以运行环境通过替代平台草稿闭环。

## 策略仿真与 ROI 学习闭环

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| `/content/strategy-simulations` 使用真实 Content API | 内容管理员 | 通过（自动回归） | 页面复用 `strategySimulationsApi`、Offer 与 Creation helper；无 inline mock、无原生 fetch。 |
| 平台表现通过统一指标合同进入学习闭环 | 内容管理员 | 通过（自动回归） | 唯一写入口为 `PATCH /api/v1/publishing-jobs/{id}/metrics`；报告和策略学习消费 `actual_metrics.content_performance`，不新增第二套 ROI 合同。 |
| 真实平台指标样本驱动仿真复核 | 内容管理员 | 待真实发送后复验 | 需先由用户完成人工发送，再以已确认平台 ID 只读抓取指标；系统不得代替用户发送。 |

## 2026-07-17 草稿后人工反馈闭环验收

> 本节 supersede 上文“公众号公开轮询”“真实平台指标样本只读抓取”的待办口径。验收只复用现有 job；严禁创建新草稿、点击平台发送/群发/freepublish、启动 public poll/reconciliation/candidate confirmation 或 metrics pull。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 设置页与创建草稿主链保持可用 | 内容管理员 | 通过 | 当前 worktree `content_feat_submit_adapters` 栈在 API `18001`、Nginx `18081`、PG `55443` 强制重建；真实 cookie 登录后设置页显示公众号/小红书账号、草稿能力、OpenCLI 与云端浏览器已配置，未创建新草稿。 |
| 已有 `local_draft_saved`/`draft_saved` job 显示“确认已发送” | 内容管理员 | 历史偏差，不作为通过证据 | 既有公众号 `draft_saved` job 正确显示动作，失败的小红书 job 不显示；但检查原生确认提示时浏览器控制层在超时后实际接受确认，公众号 job 于 2026-07-17 11:32:27 CST 被写为 `user_confirmed_sent`。该审计事实不可逆，不伪造回滚，且此后任何真实历史 job 都不得用于写入验收。 |
| 用户确认后显示“用户已发送（未由平台核验）” | 内容管理员 | 通过（自动回归 + 只读点击） | 真实历史 job 只允许只读检查；确认授权、幂等、失败分支、成功文案和最新 SWR 投影由后端与前端行为/组件测试覆盖。浏览器只读确认状态文案，不再通过真实账号点击制造写入。 |
| 确认幂等且不改写草稿事实 | 内容管理员 | 通过（自动回归） | 后端授权、首次 actor/time、无 remote ID、草稿事实保留及历史 `completed` 兼容均由聚焦回归覆盖；为避免第二次状态写入，浏览器未重复确认。 |
| 旧自动动作已退出产品界面 | 内容管理员 | 通过 | 发布历史只有“证据”“手工累计表现”，无同步、重新核验、候选、对账或直发动作；真实 capabilities 返回默认草稿且 polling/metrics 为 false。验收发现并修复 capabilities 路由被 catalog 插入截断的 500。 |
| 旧自动 API 稳定停用 | 内容管理员 | 通过（HTTP 自动回归） | 四个真实 HTTP 路由逐一证明 410/`PLATFORM_AUTOMATION_DISABLED`，测试数据库对象对任何 TaskRun 查询、写入或提交都会失败；队列旧任务拒绝执行另有回归。浏览器未调用这些端点。 |
| 13 平台 alias/catalog 可通过现有请求层读取 | 内容管理员 | 通过（自动回归 + 局部点击） | 后端直接调用 `list_catalog_definitions`、`normalize_platform_key`、`applicable_metrics` 锁定 13 label、唯一 alias、content-type、provisional 与 Discord unsupported；前端只经 `publishApi/contentApi` 读取。浏览器实际渲染公众号 article 目录字段。 |
| 手工累计指标按平台/内容类型变化 | 内容管理员 | 通过（真实点击） | 公众号 article 弹窗真实显示阅读人数/次数必填、其它目录字段与逐字段“平台未提供”，并在 disposable job 上保存。全平台差异、provisional/unsupported 由自动回归覆盖。 |
| 零/空成本表现可保存 | 内容管理员 | 通过 | 经用户明确授权创建不绑定平台账号/remote ID/TaskRun 的 disposable Content job `b11ce000-0717-4b00-8000-000000000002`。真实浏览器填写阅读人数 `0`、阅读次数 `12`、成本 `0` 并保存；页面提示“零/空成本样本不会计算 ROI”。Reports 显示总成本 `¥0`、实际 ROI `-`、“仅内容表现，不计算 ROI”及 `reading_count 12 / reading_users 0`。 |
| 累计快照单调与证据复用 | 内容管理员 | 通过 | disposable job 写入 `snapshot_at=2026-07-17T09:16:00Z`、`source=manual` 和脱敏文字来源，未附截图；数据库复核无顶层 `impressions/interactions` 且 TaskRun 为 `0`。较旧/同时间冲突、同 payload 幂等、Asset 授权和服务端 URL 拒绝/DTO 脱敏由后端回归覆盖。 |
| 历史平台事实兼容 | 内容管理员 | 通过 | 浏览器只读看到既有公众号草稿事实、历史核验时间窗和小红书失败事实；无 remote ID、local key、artifact ref 或 raw CLI。后端回归覆盖历史 completed/automatic snapshot 兼容。 |

## 2026-07-18 continuation：STUDIO-01 选题工坊

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| STUDIO-01 真实 Offer/Strategy 上下文、方向选择、自动推荐 | 内容管理员 | 通过 | 当前 worktree 同源入口 `http://127.0.0.1:18081`；真实 cookie 登录后，`GET /api/v1/apps/topic-studio/context-preview` 返回 200，页面展示真实商品摘要、方向摘要、知识 1 条、素材 1 个、100%；点击“自动推荐选题”命中 `POST /api/v1/apps/script-writer/suggest-topic` 返回 200，并把真实建议填入输入框。DOM 证据：`.playwright-mcp/page-2026-07-17T20-00-05-394Z.yml`。 |
| STUDIO-01 URL/背景解析 | 内容管理员 | 失败 | 展开“行业实时热点/背景输入”，填入 `https://example.com` 后点击“解析内容”，真实 `POST /api/v1/ai/extract-text` 返回 400；页面同时展示“生成或操作失败”和底层英文解析文本，错误未业务化。证据：`.playwright-mcp/page-2026-07-17T20-00-26-824Z.yml`；解除条件：稳定的业务错误文案并区分 JS 页面不可提取与服务异常。 |
| STUDIO-01 选题流式生成与历史复读 | 内容管理员 | 通过 | 输入带 `acceptance-20260718-topic-studio-real-replay` 前缀的主题、选择“1 版”，点击“生成选题”；`POST /api/v1/apps/topic-studio/run/stream` 与后续 `GET /api/v1/topic-plans` 均 200，页面真实展示本次结果和历史，未使用 mock。证据：`.playwright-mcp/page-2026-07-17T20-00-54-748Z.yml`。 |
| STUDIO-01 评分、删除、刷新复读和清理 | 内容管理员 | 通过 | 点击“喜欢”命中 `PATCH /api/v1/topic-plans/{id}/rating` 200；点击“删除选题”命中 `DELETE /api/v1/topic-plans/{id}` 204，刷新后历史为空。未遗留临时 Topic Plan。证据：`.playwright-mcp/page-2026-07-17T20-01-06-959Z.yml`、`page-2026-07-17T20-01-19-204Z.yml`、`page-2026-07-17T20-01-31-048Z.yml`。 |
| STUDIO-02 图文上下文、选题推荐和真实流式生成 | 内容管理员 | 通过 | `/content/article` 选择真实 Offer/Strategy、渠道、人设、目标和字数；`POST /api/v1/apps/script-writer/suggest-topic` 与 `POST /api/v1/apps/script-writer/generate/stream` 返回 200。生成中页面显示“思考过程/正在接收流式生成内容”，约 60 秒后 Creation GET 200、正文和结构化编辑区可见。证据：`.playwright-mcp/page-2026-07-17T20-03-18-150Z.yml`、`page-2026-07-17T20-05-17-309Z.yml`。 |
| STUDIO-02 图文 URL/背景解析 | 内容管理员 | 失败 | `https://example.com` 点击“解析内容”真实 `POST /api/v1/ai/extract-text` 返回 400，页面展示“生成或操作失败”及底层英文解析信息；与 STUDIO-01 共享的解析错误语义未业务化。证据：`.playwright-mcp/page-2026-07-17T20-04-06-078Z.yml`。 |
| STUDIO-02 封面建议空结果 | 内容管理员 | 失败 | 点击“封面建议”真实 GET 200，但响应 `brief/tags/suggested_asset_ids` 为空，页面不显示建议，也没有可解释的“暂无可用建议”空态。证据：`.playwright-mcp/page-2026-07-17T20-05-30-178Z.yml` 与脱敏响应体。 |
| STUDIO-02 封面生成配置阻断 | 内容管理员 | 阻塞 | 填入 acceptance 封面说明后点击“生成封面”，真实 `POST /api/v1/creations/{id}/cover` 返回 400 `IMAGE_PROVIDER_NOT_CONFIGURED`；页面明确提示未配置图片服务，未显示成功、未产生封面对象。解除条件：真实 provider 配置或明确的合法未配置验收夹具。证据：`.playwright-mcp/page-2026-07-17T20-06-04-607Z.yml`。 |
| STUDIO-02 图文评分、删除和刷新复读 | 内容管理员 | 通过 | 点击“喜欢”命中 Creation rating PATCH 200；删除命中 Creation DELETE 204，历史由 3 条回到既有 2 条，未遗留本次 `acceptance-20260718-article-real-replay` Creation。证据：`.playwright-mcp/page-2026-07-17T20-06-50-944Z.yml`、`page-2026-07-17T20-07-05-462Z.yml`。 |

> 2026-07-17 最终复验结论：此前真实公众号 job 的不可逆确认偏差继续如实保留，但不计入通过证据；后续不再使用任何真实运营账号做写入验收。本轮授权 fixture `b11ce000-0717-4b00-8000-000000000002` / `a11ce000-0717-4a00-8000-000000000002` 完成零成本保存与 Reports 展示，数据库确认 TaskRun 为 `0`，随后按精确 UUID 各删除 `1` 条并复核三类残留均为 `0`。服务端来源引用安全、目录字段适用性、真实后端/前端行为测试、路由级 410/零 TaskRun、可复现完整回归和版本控制范围审计均已闭合；预存的其它 disposable 记录不属于本轮 fixture，保持未改动。

## 2026-07-18 全量矩阵逐项收口

> 本节是本轮唯一按 `acceptance-matrix.md` 稳定 ID 统计的结果表。每个 ID 只使用“通过 / 失败 / 阻塞”；历史章节中的无 ID 记录不覆盖本节结果。完整证据映射见同变更目录 `evidence-index-20260718.md`。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| AUTH-01 登录页与 setup-status | 未登录访客 | 通过 | 真实表单与 setup-status 200；截图 `output/playwright/acceptance-20260718-auth-01.png`。 |
| AUTH-02 真实 cookie 登录 | 管理员 | 通过 | signin/me 真实 200，进入受保护页。 |
| AUTH-03 错误密码 | 未登录访客 | 通过 | signin 401，页面不跳转、不模拟成功。 |
| AUTH-04 设置入口与退出 | 管理员 | 通过 | 头像进入 settings，signout 200 后回到 login。 |
| SHELL-01 侧栏与移动布局 | 内容管理员 | 失败 | 移动设置 Tab 横向溢出，需修复后复验。 |
| SHELL-02 Workspace 切换边界 | 内容管理员 | 通过 | 当前无真实多 Workspace 时按钮 disabled；未合成切换。 |
| SHELL-03 反馈入口 | 内容管理员 | 通过 | feedback/status 200，未启用时控件准确 disabled。 |
| SHELL-04 13 个 Content 入口 | 内容管理员 | 通过 | Playwright 真实点击循环逐个点击 9 个企业资产入口和 4 个创作工具入口；同源目标路由请求均为 200，入口快照 `.playwright-cli/page-2026-07-17T21-26-16-510Z.yml`。 |
| SET-01 设置 Tab 总体语义 | 管理员 | 失败 | 发现密钥尾部、固定 token-like 分享 URL 和语言无效，占位能力未闭合。 |
| SET-02 API 凭证 CRUD | 管理员 | 阻塞 | 当前 run 未形成可清理配置的完整编辑/激活/删除独立证据。 |
| SET-03 模型列表与连接校验 | 管理员 | 失败 | validate 400 后直出 `Illegal header value b'Bearer '`。 |
| SET-04 单场景覆盖 | 管理员 | 通过 | scenes GET/PUT 真实 200，恢复默认后复读一致。 |
| SET-05 Oransim | 管理员 | 通过 | settings/env/health 真实读取 200，显示容器在线。 |
| SET-06 发布配置/飞书 | 管理员 | 失败 | 404/400 后仍保留可填写表单，未明确未配置/失败态。 |
| SET-07 发布渠道 CRUD/check | 管理员 | 失败 | CRUD 清理成功，但 check `ok:false` 后 UI 仍显示正常启用。 |
| SET-08 平台账号投影 | 管理员 | 通过 | 只显示平台、账号名、readiness；无 Cookie/Token/Profile/remote ID。 |
| SET-09 登录/验证 | 平台账号所有者 | 阻塞 | 本轮安全策略禁止扫码、handoff 和外部安全验证。 |
| SET-10 日志/升级 | 管理员 | 失败 | 日志泄露私密标识/旧动作路径；版本核查按钮无请求反馈。 |
| ADMIN-01 临时账号管理 | 超级管理员 | 通过 | acceptance 临时账号创建、搜索、角色/Workspace 修改并复读。 |
| ADMIN-02 临时账号停启/重置/停用 | 超级管理员 | 通过 | 启停、重置密码、DELETE 停用与刷新复读完成。 |
| WORK-01 创作列表/筛选/详情 | 内容管理员 | 通过 | 当前栈真实 Creation 列表、刷新、筛选、详情复读。 |
| WORK-02 临时 Creation 删除 | 内容管理员 | 通过 | DELETE 204，刷新后临时 Creation 消失。 |
| WORK-03 review-list 与清理 | 内容管理员 | 失败 | channel-free 审核态正确，但 Creation 删除不级联 job，需补 DELETE。 |
| OFFER-01 商品列表与详情 | 内容管理员 | 通过 | offers/logos/completeness 真实读取，无演示 ID。 |
| OFFER-02 新建商品与知识写入 | 内容管理员 | 通过 | 推断、Offer 创建、batch-upsert 真实闭合并清理。 |
| OFFER-03 临时商品删除 | 内容管理员 | 通过 | DELETE 204，列表与关联临时数据复读清理。 |
| OFFER-04 context/Coverage/Consumption | 内容管理员 | 通过 | 详情接口真实 200，摘要与完整度复读。 |
| OFFER-05 商品知识 Tab | 内容管理员 | 通过 | 知识新增、删除、推断真实请求与清理。 |
| OFFER-06 商品素材 Tab | 内容管理员 | 通过 | 搜索、copy、上传/parse、删除真实请求与清理。 |
| OFFER-07 Strategy Unit 与推荐 | 内容管理员 | 失败 | recommendation/review-coverage GET 404，策略推荐链路断裂。 |
| OFFER-08 商品品牌 Tab | 内容管理员 | 通过 | scoped/workspace BrandKit 真实只读投影，无硬编码颜色/Logo。 |
| OFFER-09 商品记忆 Tab | 内容管理员 | 通过 | 记忆新增、编辑、暂停、恢复、删除与清理完成。 |
| BRAND-01 品牌规范范围 | 内容管理员 | 失败 | 本段读取/操作既有 BrandKit，不满足 acceptance 隔离纪律。 |
| BRAND-02 BrandKit 基础资料 | 内容管理员 | 失败 | PATCH 真实复读，但写入既有 BrandKit，需 disposable fixture 复验。 |
| BRAND-03 色彩/字体 CRUD | 内容管理员 | 失败 | 真实 CRUD 有证据，但同样操作既有 BrandKit，不能安全通过。 |
| BRAND-04 Logo/资产 | 内容管理员 | 失败 | upload/link/set-primary 分支真实返回 422，未闭合成功。 |
| BRAND-05 文件建议品牌语气 | 内容管理员 | 通过 | 无效文件 400、有效文件 200/PATCH；两分支均保留。 |
| KNOW-01 Knowledge scope/筛选 | 内容管理员 | 通过 | Workspace/Offer scope 与本地筛选真实复读。 |
| KNOW-02 Knowledge 增删/提取/批量 | 内容管理员 | 通过 | 手工、extract、batch-upsert、删除真实回放并清理。 |
| KNOW-03 商品知识推断 | 内容管理员 | 失败 | 推断产生非 acceptance 数据，且一条 DELETE 404 仍留列表，后改 UI 清理。 |
| KNOW-04 Knowledge QA | 内容管理员 | 通过 | 非流式与 SSE 均真实返回回答/引用，未合成答案。 |
| ASSIST-01 角色/线程/消息 | 内容管理员 | 阻塞 | 本 run 未留当前栈独立线程/角色/新线程清理证据。 |
| ASSIST-02 对话与 SSE | 内容管理员 | 阻塞 | 本 run 未留当前栈 Assistant SSE、断流、provider 错误独立证据。 |
| ASSIST-03 线程归档/删除 | 内容管理员 | 阻塞 | 本 run 未留独立归档、删除、刷新复读证据。 |
| ASSIST-04 memory candidate | 内容管理员 | 阻塞 | 本 run 未留独立编辑/接受/拒绝证据。 |
| KOL-01 达人档案 CRUD | 内容管理员 | 通过 | acceptance profile 201/200/204，刷新后清理为 0。 |
| KOL-02 达人关系 CRUD | 内容管理员 | 失败 | 非法匹配度 80 无业务提示；改 0.8 后成功，非法输入语义仍失败。 |
| STUDIO-01 选题工坊 | 内容管理员 | 失败 | 生成/评分/删除真实；URL 解析英文裸错，BrandKit/Memory 未传递，结果与历史重复。 |
| STUDIO-02 图文工坊 | 内容管理员 | 失败 | 流式 Creation 可回读；URL 提取未本地化，空封面建议无空态，图片服务阻断。 |
| STUDIO-03 脚本慢链 | 内容管理员 | 失败 | failed Oransim 状态未伪造完成，但直接展示 `Unsupported Oransim platform`。 |
| STUDIO-04 脚本高级编辑 | 内容管理员 | 通过 | section/refine/B-roll/评分/删除真实完成，刷新与清理闭合。 |
| STUDIO-05 图片工作室 | 内容管理员 | 失败 | brief/poster 未配置；临时参考上传无删除 API；历史/refine/delete 无合法对象。 |
| PUBLISH-01 发布中心分层/筛选 | 内容管理员 | 通过 | 刷新、平台筛选真实变化，非静态数据。 |
| PUBLISH-02 配置草稿 | 内容管理员 | 阻塞 | 无账号/无可发布内容，不能合成 draft-backed job 或创建平台草稿。 |
| PUBLISH-03 能力阻断 | 内容管理员 | 通过 | 无账号文案准确，提交未创建 TaskRun，默认方式为草稿。 |
| PUBLISH-04 历史/证据抽屉 | 内容管理员 | 通过 | 业务状态/时间/审核记录可见，私密字段隐藏。 |
| PUBLISH-05 用户确认已发送 | 内容管理员 | 阻塞 | 无 fresh disposable draft-backed job，不重复确认真实历史。 |
| PUBLISH-06 手工累计表现 | 内容管理员 | 阻塞 | 表单字段真实可见，但保存会改写历史 fixture，未提交。 |
| PUBLISH-07 幂等/单调/冲突 | 内容管理员 | 阻塞 | 无安全 disposable 前置，未提交重复或冲突 payload。 |
| REPORT-01 日期/平台筛选 | 内容管理员 | 通过 | 日期与渠道修改触发真实查询，结果变化。 |
| REPORT-02 预测偏差/策略调整 | 内容管理员 | 阻塞 | 当前行无 Offer/有效 ROI，保存按钮准确 disabled。 |
| REPORT-03 零成本不学习 | 内容管理员 | 通过 | 内容表现保留，ROI 为 `-`，未进入学习。 |
| SIM-01 仿真与学习状态 | 内容管理员 | 通过 | 平台/搜索/样本状态真实，使用 Oransim ROI 合同。 |
| SIM-02 刷新仿真评审 | 内容管理员 | 阻塞 | 无 disposable Creation，未对真实 Creation 写入评审。 |
| BOUND-01 Proposal 退场 | 内容管理员 | 通过 | 范围外/边界检查，退场文案与合法导航准确。 |
| BOUND-02 Video 排除 | 内容管理员 | 通过 | 范围外/边界检查，无生成成功动作。 |
| BOUND-03 DAM 骨架 | 内容管理员 | 通过 | 范围外/边界检查，未调用 DAM 后端。 |
| BOUND-04 停用自动化 API | 内容管理员 | 通过 | 四个零 UUID 探针均 410，TaskRun 为 0。 |
| BOUND-05 反 mock/边界语义 | 内容管理员 | 通过 | 无 direct/freepublish/Wechatsync 可用入口，不扩大范围。 |

## 2026-07-18 工作台修复 change 的 targeted replay

本节只用于 `fix-content-workshop-studio-replay-gaps` 完成后的受影响矩阵回放，不覆盖旧记录中的历史端口或历史通过结论。当前隔离栈以 `docker/content/docker-compose.yml` 的实际映射为准；证据必须按“真实请求 / 持久化复读 / 失败或空态 / 清理 / 浏览器证据”顺序记录。表头固定为“检查项 / 角色 / 结果 / 备注”。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| WORK-03 Creation 与 publishing job 清理 | 内容管理员 | 通过 | `acceptance-workshop-codex-20260718` 先复读 Creation 与 `/publish/jobs/{id}` 均 `200` 且引用同一 Creation；真实 cookie DELETE Creation `204` 后两者均 `404`，数据库复读无 Creation/job residual，factory 一次精确清理且 `residual_ids={}`、无关基线不变。 |
| OFFER-07 Strategy recommendation 路径 | 内容管理员 | 通过 | `acceptance-workshop-offer-20260718` Strategy Unit POST `201`；详情、`review-coverage`、`recommended-knowledge`、`recommended-assets` 均 `200`，推荐接口真实空态 `total=0`；DELETE `204` 后 no-store GET `404`，factory 清理 `residual_ids={}`。 |
| BRAND-01~04 BrandKit/Logo/资产 | 内容管理员 | 通过 | `acceptance-workshop-brand-20260718-*` Offer/BrandKit、颜色、字体、PNG Asset 与 Logo link 均通过公开 API 创建并复读；详情 DOM 显示语气/色值/字体/Logo，图片 `naturalWidth=1`；六类资源逆序 DELETE 均 `204`，Asset/BrandKit/Offer no-store GET 均 `404`。截图 `output/playwright/workshop-brand-acceptance.png`。 |
| KNOW-03 Knowledge 推断与删除 | 内容管理员 | 通过 | `acceptance-workshop-knowledge-20260718` POST `201`；detail/list 均 `200` 且 list 精确 ID 仅 1 条；DELETE `204` 后 no-store detail `404`、list 精确 ID 为 0，未改写既有知识。 |
| KOL-02 匹配度输入 | 内容管理员 | 通过 | 真实浏览器 relation form 输入 `80` 后显示“匹配度必须在 0–1 之间”、`aria-invalid=true`；method/URL-only fetch/XHR 记录为 `[]`，未发请求、未创建 relation；截图 `output/playwright/workshop-kol-field-error-after-fix.png`。 |
| STUDIO-01 分层 preview 与 Topic Plan | 内容管理员 | 通过 | 真实 cookie + fixture Offer：DOM 显示 BrandKit `未配置 · 0`、Memory `当前环节不适用 · 0` 且无原文；生成 1 个 Topic 后结果/历史只呈现同一 ID，刷新复读后精确删除并确认缺失。截图能力超时，DOM/API 日志证据保留。 |
| STUDIO-02 图文/封面空态 | 内容管理员 | 通过 | disposable Creation 流式生成并 GET 200；封面建议空响应清除预置 stale brief，显示“暂无可用封面建议/重新获取建议”，重试仍为空，Creation 精确删除后 ID/标题缺失。 |
| STUDIO-03 Oransim unsupported | 内容管理员 | 通过 | `acceptance-workshop-script-*` Offer 经真实 `POST /api/v1/apps/script-writer/generate` 返回 `201`，worker 对唯一 `predict.oransim` TaskRun 执行 2 次后保持 `failed`；Creation GET `200` 复读同一失败事实。刷新 `/content/script` 后历史区显示“当前渠道暂不支持效果预测”，DOM 不含 `Unsupported Oransim platform`。截图 `output/playwright/workshop-studio-oransim-localized.png`。 |
| STUDIO-04 高级编辑 | 内容管理员 | 通过 | 同一 disposable structured Script 在真实浏览器完成 section PATCH `200`、持久化 GET 复读、B-roll suggestion POST `200` 和 rating PATCH `200`；随后 Creation DELETE `204`、no-store GET `404`，Offer DELETE 后 GET `404`，数据库复读 Offer/Creation/TaskRun 均为 0。截图 `output/playwright/workshop-studio-advanced-script.png`，请求与清理摘要 `output/playwright/workshop-studio-blocker-evidence.json`。 |
| STUDIO-05 Right Codes/临时上传 | 内容管理员 | 阻塞 | 官方路径已校正；历史真实 `gpt-image-2` probe 30 次有界轮询 timeout，当前 runtime secret presence 仍 `UNSET`，未创建 completed/ImageJob/Asset。临时上传已补真实 API/UI：supplemental/qr `201→URL 200→DELETE 204→URL 404`，永久 Asset 误删返回 `400` 且仍 `200`；CDP `setFiles` 显示 chip，点击移除发出精确 upload_id DELETE 并立即清状态，文件复读 `404`。chip 截图超时，Provider blocker 仍保留。 |

Provider 未 ready、无 disposable fixture 或无真实平台前置时，结果必须写“阻塞”并记录解除条件，不能用 placeholder job、伪造 remote fact 或历史数据替代。

## 2026-07-19 最终全量回归

> 当前源码重建栈：API `18001`、Nginx `18081`、PostgreSQL `55443`、Oransim `18003`。本表只使用本轮真实 cookie、当前请求/持久化/刷新/清理证据；统计为通过 61、失败 1、阻塞 7。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| AUTH-01 登录页与 setup-status | 未登录访客 | 通过 | 当前浏览器表单与 setup-status 200。 |
| AUTH-02 真实 cookie 登录 | 管理员 | 通过 | signin/me 200；未使用 localStorage token。 |
| AUTH-03 错误密码 | 未登录访客 | 通过 | signin 401，未跳转、无模拟成功。 |
| AUTH-04 设置入口与退出 | 管理员 | 通过 | 头像菜单进入设置，signout 200 后回 `/login`。 |
| SHELL-01 侧栏与移动布局 | 内容管理员 | 通过 | 390×800 侧栏多次打开/关闭，页面无横向溢出；设置 8 Tab 仍为 390/390。 |
| SHELL-02 Workspace 边界 | 内容管理员 | 通过 | 当前无可切换目标时禁用；管理员 disposable 账号双 Workspace 绑定/恢复复读通过。 |
| SHELL-03 反馈入口 | 内容管理员 | 阻塞 | `feedback/status` 当前 `enabled=false`；解除条件为配置本地可清理 sink，不向真实外部邮箱发送。 |
| SHELL-04 13 个 Content 入口 | 内容管理员 | 失败 | 桌面 13/13；390×800 企业资产 9/9 后，创作工具“选题工坊”被父容器拦截 pointer events，绑定 ISSUE-33。 |
| SET-01 设置 Tab 总体语义 | 管理员 | 通过 | 8 Tab 真实点击，安全/未配置/退场态准确。 |
| SET-02 API 凭证 CRUD | 管理员 | 通过 | fresh 配置保存、DB/API 复读、激活、删除、最终缺失。 |
| SET-03 模型与连接校验 | 管理员 | 通过 | 空凭证 400、无 `Bearer ` 技术错误、未写入。 |
| SET-04 单场景覆盖 | 管理员 | 通过 | scenes GET/PUT 与 ISSUE-31 后续普通 GET 200。 |
| SET-05 Oransim | 管理员 | 通过 | env/health 200；真实 `/api/health` 在线。 |
| SET-06 发布配置/飞书 | 管理员 | 通过 | 未配置态阻断；无误导表单或隐藏自审。 |
| SET-07 发布渠道 CRUD/check | 管理员 | 通过 | disposable channel 清理；授权 Feishu probe HTTP 200/body success、本地行 0→1→0。 |
| SET-08 平台账号投影 | 管理员 | 通过 | 只读安全字段，无 Cookie/Token/Profile/remote ID。 |
| SET-09 登录/验证 | 平台账号所有者 | 阻塞 | 无安全外部扫码/验证授权前置；未创建平台 TaskRun。 |
| SET-10 日志/升级 | 管理员 | 通过 | 无 cookie/原始标识/宿主命令/debug ref；升级明确未接入。 |
| ADMIN-01 临时账号管理 | 超级管理员 | 通过 | acceptance 账号创建、搜索、角色/Workspace 修改并复读。 |
| ADMIN-02 停启/重置/停用 | 超级管理员 | 通过 | 启停、重置、停用与刷新复读；active 临时账号最终 0。 |
| WORK-01 列表/筛选/详情 | 内容管理员 | 通过 | 当前 Creation 列表、搜索、详情真实 API。 |
| WORK-02 临时 Creation 删除 | 内容管理员 | 通过 | DELETE 204、DOM 消失、缺失复读。 |
| WORK-03 review-list 与清理 | 内容管理员 | 通过 | acceptance batch 提交；Creation 删除级联 job/TaskRun，最终缺失。 |
| OFFER-01 商品列表与详情 | 内容管理员 | 通过 | offers/logos/completeness/context 真实读取。 |
| OFFER-02 新建商品与知识 | 内容管理员 | 通过 | 推断、Offer、batch-upsert、浏览器详情、finally 清理。 |
| OFFER-03 临时商品删除 | 内容管理员 | 通过 | exact Offer 删除与关联复读缺失。 |
| OFFER-04 Context/Coverage | 内容管理员 | 通过 | context/coverage/consumption 200。 |
| OFFER-05 商品知识 Tab | 内容管理员 | 通过 | acceptance 知识写入/复读/删除。 |
| OFFER-06 商品素材 Tab | 内容管理员 | 通过 | ISSUE-29：copy→混合 tags 搜索→slice→删除当前通过。 |
| OFFER-07 Strategy 推荐 | 内容管理员 | 通过 | declared recommendation/coverage 路径 200，空态 `total=0`。 |
| OFFER-08 商品品牌 Tab | 内容管理员 | 通过 | scoped/workspace BrandKit 安全投影。 |
| OFFER-09 商品记忆 Tab | 内容管理员 | 通过 | create/edit/pause/restore/delete 当前 1/1。 |
| BRAND-01 品牌规范范围 | 内容管理员 | 通过 | fresh Offer/BrandKit 隔离，不改历史 BrandKit。 |
| BRAND-02 基础资料 | 内容管理员 | 通过 | 浏览器 PATCH、API 复读、exact cleanup。 |
| BRAND-03 色彩/字体 CRUD | 内容管理员 | 通过 | disposable 色彩/字体真实 CRUD 与逆序删除。 |
| BRAND-04 Logo/资产 | 内容管理员 | 通过 | PNG Asset/Logo link/真实加载与精确清理。 |
| BRAND-05 文件建议语气 | 内容管理员 | 阻塞 | 本轮未建立合法独立文件 fixture；解除条件为 fresh BrandKit+临时文件的有效/无效双分支与清理。 |
| KNOW-01 Scope/筛选 | 内容管理员 | 通过 | Workspace/Offer scope 与本地筛选真实。 |
| KNOW-02 增删/提取/批量 | 内容管理员 | 通过 | offer wizard 与 acceptance 知识生命周期闭合。 |
| KNOW-03 商品知识推断 | 内容管理员 | 通过 | exact ID detail/list/delete 一致，无非 acceptance 残留。 |
| KNOW-04 Knowledge QA | 内容管理员 | 阻塞 | 本轮没有带独立知识事实的合法 QA fixture；不得借用真实 Offer。 |
| ASSIST-01 角色/线程/消息 | 内容管理员 | 通过 | fresh thread 在 DOM 可见，完整 SSE 消息持久化/刷新。 |
| ASSIST-02 对话与 SSE | 内容管理员 | 通过 | finish + cancel 后 signin 与 settings GET 200，ISSUE-31 关闭。 |
| ASSIST-03 归档/删除 | 内容管理员 | 通过 | archive/restore API 复读，factory exact delete 后残留 0。 |
| ASSIST-04 Memory candidate | 内容管理员 | 通过 | 浏览器编辑、accept/reject、列表复读、清理。 |
| KOL-01 达人档案 CRUD | 内容管理员 | 通过 | acceptance profile 201/DOM/204，最终计数 0。 |
| KOL-02 达人关系 CRUD | 内容管理员 | 通过 | ISSUE-30/32：合法 relation DOM/刷新与清理；非法 80 前端阻断。 |
| STUDIO-01 选题工坊 | 内容管理员 | 通过 | fresh Offer 真实流生成、持久化、删除；首次空结果后 retry 成功，列 WARNING。 |
| STUDIO-02 图文工坊 | 内容管理员 | 阻塞 | Article 生成/删除通过；封面图片 Provider 未配置，未创建 placeholder completed job。 |
| STUDIO-03 脚本慢链 | 内容管理员 | 通过 | unsupported 保持 failed，中文业务文案、TaskRun/Creation 清理。 |
| STUDIO-04 高级编辑 | 内容管理员 | 通过 | section/B-roll/rating/refresh/delete 全闭合。 |
| STUDIO-05 图片工作室 | 内容管理员 | 阻塞 | Provider key presence false；UI 明确未配置且未伪造完成。解除条件：真实 Provider ready 后 bounded replay。 |
| PUBLISH-01 分层/筛选 | 内容管理员 | 通过 | 当前发布中心刷新、Tab、平台筛选真实。 |
| PUBLISH-02 配置草稿 | 内容管理员 | 阻塞 | 缺 verified 真实平台账号；不得创建真实草稿或合成 draft fact。 |
| PUBLISH-03 能力阻断 | 内容管理员 | 通过 | 无账号准确 disabled，未创建外部 TaskRun。 |
| PUBLISH-04 历史/证据 | 内容管理员 | 通过 | 安全业务投影，无 remote/debug 私密字段。 |
| PUBLISH-05 用户确认 | 内容管理员 | 通过 | fresh local draft fixture confirm-sent 与刷新复读。 |
| PUBLISH-06 手工累计表现 | 内容管理员 | 通过 | catalog metrics PATCH、DOM、API/DB 复读。 |
| PUBLISH-07 幂等/单调/冲突 | 内容管理员 | 通过 | 重复确认幂等、snapshot 单调与失败分支通过。 |
| REPORT-01 日期/平台筛选 | 内容管理员 | 通过 | 两日期与平台选择均触发真实查询。 |
| REPORT-02 预测偏差/方向 | 内容管理员 | 通过 | 只对 fresh Offer/job 保存 Strategy Unit 并清理。 |
| REPORT-03 零成本不学习 | 内容管理员 | 通过 | 内容表现可见、ROI null、不进入学习。 |
| SIM-01 仿真与学习状态 | 内容管理员 | 通过 | 当前列表/筛选/样本状态真实。 |
| SIM-02 刷新评审 | 内容管理员 | 通过 | fresh Creation/Offer review 持久化、刷新、清理。 |
| BOUND-01 Proposal 退场 | 内容管理员 | 通过 | 范围外/边界检查，合法返回工坊。 |
| BOUND-02 Video 排除 | 内容管理员 | 通过 | 范围外/边界检查，无生成动作。 |
| BOUND-03 DAM 骨架 | 内容管理员 | 通过 | 骨架无误导；DAM 真实域健康只读探针 ConnectError，未 mock。 |
| BOUND-04 停用自动化 API | 内容管理员 | 通过 | 旧自动链保持停用，无 poll/candidate/reconciliation/metrics scrape。 |
| BOUND-05 反 mock/边界 | 内容管理员 | 通过 | 无 inline mock、模拟成功 fallback、direct/freepublish 入口。 |

## 2026-07-19 Provider 注入后最终续播

> 本表优先于上方“最终全量回归”的旧 Provider 与 ISSUE-33 行。当前统计：通过 64、失败 2、阻塞 3。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| SHELL-01/SHELL-04 桌面与 390×800 侧栏 | 内容管理员 | 通过 | 修正验收脚本的隐藏 DOM 判断后，桌面/移动各 1/1；13 路由均普通点击可达，无 `force`、无横向溢出。ISSUE-33 关闭为 harness 缺陷，未改产品 layout。 |
| BRAND-05 文件建议品牌语气 | 内容管理员 | 失败 | fresh fixture 无效文件 400 且未变更；有效 TXT 三次均 180 秒无 HTTP response。相同 adapter 隔离调用可成功、API health 持续 200，故不是未配置阻塞。最新 Offer/BrandKit/Knowledge exact cleanup 后均 404。建议后续独立异步 job change，本轮不创建。 |
| KNOW-04 非流式与 SSE QA | 内容管理员 | 通过 | fresh Knowledge 非流式 200 且精确引用；浏览器 SSE、引用和刷新复读通过；Knowledge/Offer 删除后均 404。 |
| STUDIO-02 Article cover | 内容管理员 | 失败 | 图片 Provider 已注入；4 次授权提交均进入真实 `/cover` 但无 HTTP 终态、无可复读 ImageJob/Asset。最后一次 Creation/Offer exact cleanup 后均 404；不得继续第 5 次。 |
| STUDIO-05 Right Codes 图片工作室 | 内容管理员 | 通过 | 真实 brief 201，ImageJob completed、Asset 200、浏览器历史/预览可见；refine 504 作为有界失败分支。job/Asset/Offer 精确删除后均 404；无 placeholder completed、无 Provider task/secret 泄漏。 |
| SHELL-03 Feedback sink | 内容管理员 | 阻塞 | 用户确认继续阻塞；解除条件为本地可清理 sink，不向真实外部邮箱发送。 |
| SET-09 平台登录验证 | 平台账号所有者 | 阻塞 | 用户确认继续阻塞；不扫码、不验证、不创建平台 TaskRun。 |
| PUBLISH-02 真实平台草稿前置 | 内容管理员 | 阻塞 | 用户确认继续阻塞；不创建真实草稿、不修改平台历史。 |

## 2026-07-21 ISSUE-40~43、HIST、MOBILE 最终续补

> 本表 supersede 上方 `72 通过 / 3 失败 / 5 阻塞` 及相关旧行。当前 80 ID 为 `77 通过 / 0 失败 / 3 阻塞`。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| PAGING-01 / ISSUE-40~42 | 内容管理员 | 通过 | fresh 三浏览器 KOL 删除末页唯一行后回退合法页；Knowledge run `acceptance-knowledge-paging-1784574515358` 服务端筛选/刷新/双击闭合；Publish run `acceptance-paging-1784574531267` 显示 101 条两页 Pager。全部 exact ID DELETE 204/GET 404，平台写入 0。 |
| CONCUR-01 / ISSUE-43 | 内容管理员 | 通过 | Assistant 停止控件可见；每流独立 AbortController 与 generation guard。Chromium/Firefox/WebKit 停止后新请求独立，停止及刷新 stale error 均 0；Knowledge/KOL 普通双击保持单一请求/事实。 |
| BROWSER-01 | 内容管理员 | 通过 | Chromium、Firefox、WebKit fresh `3 passed`；各自真实 cookie、KOL Pager、Assistant cancel/stale、PNG 上传和 exact cleanup，未沿用单一 Chromium 结果。 |
| HIST-01 | 审计 | 通过 | run `acceptance-hist-20260721030545` 由 opt-in factory/CLI 创建旧枚举、孤儿、array/scalar 四形态；API/发布历史安全读取，factory cleanup 后逐 ID GET 404。禁止直接 SQL 写入。 |
| MOBILE-02 | 内容管理员 | 通过 | run `acceptance-mobile02-20260721030409` 在 390×800 完成 Offer、Knowledge、Studio、Publish、Report/Simulation 的合法动作、失败/幂等、刷新和清理；factory residual `{}`，主对象 GET 404。 |
| SHELL-03 Feedback sink | 内容管理员 | 阻塞 | 当前 `enabled=false`，未发送。解除条件：用户授权并提供可清理且不会投递真实外部邮箱的 sink。 |
| SET-09 平台登录验证 | 平台账号所有者 | 阻塞 | 当前 3 unverified、1 expired；未 login/verify、未创建平台 TaskRun。解除条件：用户授权并亲自完成合法验证。 |
| PUBLISH-02 草稿前置 | 内容管理员 | 阻塞 | 没有当前 verified 账号与合法 draft 前置；未创建草稿/发送/remote ID/completed。解除条件：合法可审计前置事实与用户授权。 |
| 当前门禁 | 审计 | 通过 | 后端 SQLite 目标 19/3 skipped 与 PostgreSQL HIST 1 passed 分账；前端静态 153/153、typecheck；OpenAPI 218/276 canonical equal；OpenSpec strict、diff check。未 archive、未 commit。 |

## 2026-07-20 未覆盖面待执行项收口

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| KOL-03 停用档案筛选与分页 | 内容管理员 | 通过 | owning change 修复后的 fresh supersession 保持：服务端先过滤再分页，21 active + 1 inactive；精确清理为 0。 |
| KOL-04 档案重复保存 | 内容管理员 | 通过 | 普通双击单 POST 201；重复唯一键 409 且 Modal 错误可见；精确清理为 0。 |
| PAGING-01 多列表分页边界 | 内容管理员 | 失败 | ISSUE-40/41/42：KOL 三引擎末页删除后均显示“第 2 / 1 页”；Knowledge 9 条时第 9 条精确搜索假空；Publish 101 条 API 有第 2 页但 UI 无 Pager。Creation 101、Asset 25 的 API/UI 子路径通过。 |
| CONCUR-01 跨页面并发重入 | 内容管理员 | 失败 | KOL、Knowledge、Assistant 普通双击均最多一个请求；但 Assistant 无 SSE cancel/stale response 控件（ISSUE-43），整项不通过。 |
| RBAC-01 四角色/Workspace | 多角色 | 通过 | 访客 401/转登录；成员与 Content 管理员 Content 200/admin 403/跨 Workspace 403；全局管理员 admin 200。临时账号公开停用。 |
| HIST-01 历史异常数据 | 审计 | 阻塞 | object/null 可公开构造并清理；array/scalar 被 schema 422 拒绝，缺合法孤儿/旧枚举 disposable factory 或只读事实。 |
| MOBILE-02 主业务移动表单 | 内容管理员 | 阻塞 | 390×800 六路由无横向溢出；KOL Modal 可滚动完成重复 409/中文错误/清理。Offer/Knowledge/Studio/Publish/Report 长表单/Drawer/Pager 未完整写入，不能外推。 |
| BROWSER-01 Chromium/Firefox/WebKit | 内容管理员 | 失败 | 三引擎均真实 cookie、11 条 KOL Pager、PNG 上传 201/删除 204、逐 ID DELETE/404；共同缺失 SSE cancel，并共同复现 KOL “2/1 页”。 |

### 2026-07-20 task 41 最终复核

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 80 ID 最终裁决 | 审计 | 通过 | 统计固定为 `72 通过 / 3 失败 / 5 阻塞`；这里的“通过”只表示裁决完整，不升级 PAGING-01/CONCUR-01/BROWSER-01 或 HIST-01/MOBILE-02。 |
| 本轮 disposable fixture 清理 | 内容管理员 | 通过 | 当前卷发现的 10 个 Knowledge 与 1 个 Offer 残留均用真实 cookie 经公开 API 逐 ID DELETE 204/GET 404；相关 run 前缀数据库计数 0。RBAC 临时账号按公开停用语义 active=0/inactive=2。精确 ID 见 final verify。 |
| 当前门禁与 PostgreSQL 边界 | 审计 | 通过 | 前端 151/151、typecheck、OpenAPI 218/276、OpenSpec strict、diff check 通过。生产 API 镜像无 pytest，未运行 PostgreSQL pytest integration；不得用 aiosqlite `20 passed / 2 skipped` 冒充。 |

## 2026-07-20 AI Provider 独立能力续播

> 本节新增 `ASSET-AI-01`、`AI-SCENE-01`、`ASSIST-05` 三个稳定 ID，并优先于任何“Provider 配置存在即通过”或历史 Assistant SSE 记录。当前栈为 API `18001`、Nginx `18081`、PostgreSQL `55443`、Oransim `18003`；真实登录会话，不使用 localStorage mock token。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| ASSET-AI-01 视觉打标成功/刷新 | 内容管理员 | 通过 | fresh `acceptance-ai-surfaces-1784517184291` 图片通过页面上传，POST 201；Asset `7da7b784-43f4-43f2-8767-99d63b15adb8` 的 PostgreSQL/API 终态为 done、confidence 0.93、tags nonempty，`asset.parse` TaskRun completed/1。浏览器刷新后原图、标签和重新识别入口可见。证据 `output/playwright/ai-provider-surface-acceptance-evidence.json`、`asset-ai-01-current.png`。 |
| ASSET-AI-01 真实失败分支/精确清理 | 内容管理员 | 通过 | 先写入可识别的 stale tag，再通过 scene 注入无效模型并真实点击“重新识别”；最终 parse_status=failed、stale tag/confidence 清空，无空标签成功。公开 DELETE 后 Asset API 404、Asset/同 ID TaskRun 为 0、文件不存在；Offer `1e3c5852-1127-43d0-a5ca-39ac4988718e` API 404/DB=0。ISSUE-37 关闭。 |
| AI-SCENE-01 场景 Provider 实际生效 | 内容管理员 | 通过 | 设置页真实选择 assistant 与 asset_tagging scene，PUT 均 200、API 复读一致；Assistant 实际运行日志匹配所选 scene/provider/model，不以保存成功或环境变量存在替代。finally 恢复两个原 scene 并复读一致；证据不记录 key/base URL。 |
| ASSIST-05 工具调用/刷新 | 内容管理员 | 通过 | disposable Offer `580a6631-5362-4294-9451-fb9ae3ef0e4f`、Knowledge `2ada624e-eb9f-42f0-bd1c-09a6d8387bb8`、Thread `30b30ee2-352d-487c-a060-60381d30989e`。真实发送产生 get_offer_context_summary、list_assistant_memories、search_knowledge 的 tool start/end；DB 消息为 assistant=1/tool=3/user=1，回答引用“三十七摄氏度”，刷新后仍可见。截图 `output/playwright/assist-05-current.png`。 |
| ASSIST-05 Provider 失败/精确清理 | 内容管理员 | 通过 | 第二线程注入无效模型后 SSE error=true、answer_done=false、无假 Assistant 消息。两线程/消息、Knowledge、Offer 全部通过公开 DELETE；删除后 API 404，PostgreSQL thread/message/Knowledge/Offer 均为 0。 |

加入三个新增 ID 后，当前全量矩阵为 `69 通过 / 0 失败 / 3 阻塞`（72 ID）；阻塞仍为 `SHELL-03`、`SET-09`、`PUBLISH-02`。

## 2026-07-20 未覆盖面扩展重审计

> 本节优先于上方 72 ID 统计。矩阵扩展为 80 ID；当前已裁决 74 ID 为 `69 通过 / 2 失败 / 3 阻塞`，另有 `6 待执行`。待执行项不伪装成阻塞或通过。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| KOL-03 停用档案筛选与分页 | 内容管理员 | 失败 | ISSUE-38：20 active/1 inactive；第一页请求全部档案后本地过滤为 0 行，却显示 total=21/3 页；第 2 页才出现 inactive。刷新复现，23 个成功创建 ID 全部公开 DELETE/404，DB 前缀 0。 |
| KOL-04 档案重复保存 | 内容管理员 | 失败 | ISSUE-39：普通双击产生 POST 201 + 500；第二次命中唯一约束且 Modal 已关闭，用户不可见。DB 仅一条，精确 DELETE/404。 |
| PAGING-01 多列表分页边界 | 内容管理员 | 阻塞 | **验收待执行，不是产品外部阻塞。** 尚缺七类列表 21+ fixture、筛选、刷新、末页删除证据；在最终统计中单列“待执行”。 |
| CONCUR-01 跨页面并发重入 | 内容管理员 | 阻塞 | **验收待执行，不是产品外部阻塞。** KOL 缺口不能外推其他写表单/慢链。 |
| RBAC-01 四角色/Workspace | 多角色 | 阻塞 | **验收待执行，不是产品外部阻塞。** 管理员 cookie 通过不能替代普通操作员/内容管理员 401/403/隔离证据。 |
| HIST-01 历史异常数据 | 审计 | 阻塞 | **验收待执行，不是产品外部阻塞。** 仅 Asset 混合 tags 有历史回归，其他异常形态未系统回放。 |
| MOBILE-02 主业务移动表单 | 内容管理员 | 阻塞 | **验收待执行，不是产品外部阻塞。** 现有 390×800 证据不能外推六类长表单/Modal/Drawer。 |

### 2026-07-20 KOL 修复后 supersession

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| KOL-03 停用档案筛选与分页 | 内容管理员 | 通过 | supersede ISSUE-38 的旧失败：21 active + 1 inactive；`activity=inactive&page=1&page_size=10` 返回 total=1/唯一停用 ID，浏览器第一页显示“共 1 条，第 1 / 1 页”。22 个精确 ID 全部公开 DELETE 204/GET 404，DB 前缀 0。 |
| KOL-04 档案重复保存 | 内容管理员 | 通过 | supersede ISSUE-39 的旧失败：保存按钮普通 dblclick 只产生一个 POST 201 和一个 PostgreSQL 对象；重复唯一键返回 409，Modal 保持打开并显示“该平台账号已存在，请勿重复创建。”；两个本轮并发 fixture 均 DELETE 204/GET 404。 |
| PAGING-01 多列表分页边界 | 内容管理员 | 阻塞 | **验收待执行，不是产品外部阻塞。** KOL 子路径已通过；Creation/Knowledge/Asset/Publish/Topic/Image 的完整多页、筛选、刷新与末页删除仍缺 fresh 证据，整项不升级。 |
| CONCUR-01 跨页面并发重入 | 内容管理员 | 阻塞 | **验收待执行，不是产品外部阻塞。** KOL profile/relation 的提交锁与 409 子路径已有测试/真实证据；其他代表性写表单和慢链仍未回放，整项不升级。 |
| BROWSER-01 Chromium/Firefox/WebKit | 内容管理员 | 阻塞 | **验收待执行，不是产品外部阻塞。** 当前 Playwright 仅配置 Chromium。 |

## 2026-07-19 Article cover 异步 apply 门禁

> 本表不改变 `65 通过 / 1 失败 / 3 阻塞`。只有真实 Provider 终态、刷新复读与精确清理闭合后，才能更新 STUDIO-02。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| STUDIO-02 Article cover 异步实现 | 内容管理员 | 失败 | 当前实现 8/10：202 pending ImageJob、单 TaskRun、同 job 执行、whole-operation deadline、exact-ID 轮询、pending/processing/failed UI 与刷新恢复均通过本地/容器门禁。既有四次 Provider 授权已用尽，本轮未发新请求；解除条件为用户授权最多两次新提交，并完成真实终态、API/浏览器刷新复读及 ImageJob/Asset/Creation/Offer/TaskRun 精确清理。 |

### 2026-07-19 Article cover 授权终局回放

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| STUDIO-02 Article cover 真实失败分支 | 内容管理员 | 通过 | 授权提交 1/2：真实 cookie 浏览器点击，POST `202`；同一 ImageJob 经最多 30 次、2 秒间隔轮询后 `failed/retryable`，错误为稳定 `RIGHT_CODES_TIMEOUT`，无 Asset/假成功。页面显示“封面生成未完成”。原验收正则未包含该产品稳定文案，修正 harness 后不改 UI。 |
| STUDIO-02 Article cover 真实成功与刷新复读 | 内容管理员 | 通过 | 授权提交 2/2：run `acceptance-article-cover-1784474687464`，POST `202`；exact ImageJob `34257538-823c-4b01-8a9e-59956d76c302` completed，Asset `9d79e1db-7d45-40cf-ab74-f30afd6168c9` GET `200`；浏览器刷新后同一 Creation 封面仍可见。证据：`output/playwright/workshop-article-cover-right-codes-evidence.json`、`workshop-article-cover-right-codes-outcome.png`。 |
| STUDIO-02 精确清理 | 内容管理员 | 通过 | Offer `86ab3c43-6221-4a1f-8fba-f051657a9123`、Creation `5e23293e-6f5c-4505-a63d-cb0865a7ec95`、ImageJob 与 Asset 均通过现有公开 DELETE 清理；删除后 API/数据库复读 Offer/Creation/ImageJob/Asset/TaskRun 全 0。未直接删库，不再第 3 次提交。 |

## 2026-07-19 异步品牌语气与引用修复续播

> 本表优先于上方 BRAND-05 与 KNOW-04 行。当前统计：通过 65、失败 1、阻塞 3。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| BRAND-05 文件建议品牌语气 | 内容管理员 | 通过 | 真实 cookie；无效文件失败且未变更。有效文件只提交一次异步 job，202→completed；浏览器审阅后显式保存，API/刷新复读一致。job/BrandKit/Offer/Knowledge 精确清理，API 404 且关联 TaskRun 为 0。 |
| KNOW-04 非流式与 SSE QA | 内容管理员 | 通过 | 唯一知识正文引用仅缺末尾标点时确定性映射到 canonical ID/标题；非流式 200、SSE 引用、刷新复读通过；近似内容不映射；Knowledge/Offer 删除后均 404。 |
| STUDIO-02 Article cover | 内容管理员 | 失败 | 仍使用既有四次真实失败证据；本续播未发第 5 次。需获批异步 worker 方案及额外最多两次真实提交后才能重跑。 |
| SHELL-03 Feedback sink | 内容管理员 | 阻塞 | 用户确认继续阻塞；解除条件为本地可清理 sink，不向真实外部邮箱发送。 |
| SET-09 平台登录验证 | 平台账号所有者 | 阻塞 | 用户确认继续阻塞；不扫码、不验证、不创建平台 TaskRun。 |
| PUBLISH-02 真实平台草稿前置 | 内容管理员 | 阻塞 | 用户确认继续阻塞；不创建真实草稿、不修改平台历史。 |

## 2026-07-31 ISSUE-55、task 11.5 与 capability gate fresh 续补

> 本节只 supersede ISSUE-55、WORK-05/06 与 CAP-GATE-01～04 的当前结果。统计为 `5 通过 / 0 失败 / 1 阻塞`；该阻塞是缺真实 DAM/provider/identity/secret/流量的联合路径，不计 Content 代码失败。所有写入使用 acceptance-disposable fixture，经公开 API 清理；未直接写库、未制造外部成功。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| BROWSER-02 / ISSUE-55 当前构建三浏览器 | 未登录访客、内容管理员 | 通过 | 冷启动、健康后重启、宿主 `pnpm build` 后，fresh Chromium 148、Firefox 150、WebKit 26.4 强刷：login HTML 引用 13 个 chunk、signin 后 settings 引用 21 个 chunk，每引擎全 200；三次 signin 均 200。截图 `output/playwright/issue55-{chromium,firefox,webkit}.png`。显式 restart 在 health 前的瞬时 502 于 healthy 后恢复，无 chunk 404，不判代码失败。 |
| WORK-05 仿真失败与显式重试 | 内容管理员 | 通过 | Creation `2418a8cf-2a7d-4086-8e7d-20e8a2b6d276`：点击“开始仿真”形成 failed review `7fd6b0dd-1a9a-4598-bf68-9c6e2aa5cd13` / TaskRun `fc405491-c5e3-4e03-9b7b-9f63e69c3778`；改为 `xhs` 后点击“重新评审”形成 completed review `7b741f81-7e37-4191-aefb-f891e711a4c0` / TaskRun `57f289e6-e2b0-4a00-8547-98a153e1dc86`。活动期重复 POST 返回同一重试 review，刷新仍 completed。证据 `output/playwright/issue11_5-simulation-retry.json`、`issue11_5-failed.png`、`issue11_5-retry-completed.png`。 |
| WORK-06 仿真子资源清理 | 内容管理员 | 通过 | 公开 DELETE Creation=204；exact GET=404；DB Creation/review/TaskRun=`0/0/0`；策略页搜索显示“当前范围暂无创作内容”。截图 `output/playwright/issue11_5-cleanup.png`。 |
| CAP-GATE-01/02 分项 gate | 内容管理员 | 通过 | frontend static 9/9 与后端定向 10 passed 覆盖审核/素材/成片分项 gate 与 status failure fail-closed。当前真实 cookie status GET=200：compat、review=true、media=false、finished=false；发布账本 GET=200、发布历史可切换。compat 不渲染 real-only 区域，未将其当作 real 成片/素材成功。 |
| CAP-GATE-03 Content 本地能力 | 内容管理员 | 通过 | 外部素材/成片能力关闭时 `/content` 仍可加载；同一会话完成策略仿真 Creation 的点击、API/DB/UI、刷新与删除闭环，证明不存在全局 DAM 锁。截图 `output/playwright/capability-gate-content.png`。 |
| CAP-GATE-04 real 联合能力 | 联合验收 owner | 阻塞 | `[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]`、真实 callback、D/C 流量及 G3～G5 未提供。解除后以真实 cookie 和 acceptance-disposable 数据回放审核、素材引用、成片回流、真实发送；禁止 stub/compat/模拟成功替代。 |
| WORK-03 发布前确认提交与反馈 | 内容管理员 | 产品文案失败 | batch `50339490-0a02-4059-a1a5-915fd579e495` submit 201；compat 必须显示“已审核待发送”，当前“兼容审核已完成”违反 canonical SPEC。测试改断言关键状态，不绑死整句。Creation/Job 已 DELETE 204/GET 404、DB=0。ISSUE-63。 |
| OFFER-02 创建并写入知识库 | 内容管理员 | 产品原子性失败 | 用户确认本动作必须原子一体化；当前 Offer 先 commit、Knowledge 后写，客户端补偿不能覆盖断网/退出。一次 30 秒超时只作症状，Offer 已公开 DELETE 204/GET 404、DB=0。ISSUE-62。 |
| REPORT-02 沉淀创作方向 | 内容管理员 | 通过 | 组合用例已完成正成本 metrics、Strategy Unit 201、跳转 Offer strategy 与 DOM 复读；后续 SIM 定位失败不得覆盖。 |
| SIM-02 仿真动作 | 内容管理员 | 测试过期 | 产品保留状态感知“开始仿真 / 仿真进行中 / 重新评审”；旧“刷新评审”浏览器/静态断言更新后重放。ISSUE-60 WARNING。 |
| KOL-01/02 创建后列表复读 | 内容管理员 | 产品 flaky | POST 成功后现有 SWR mutate 未 await，首次仍显示“共 0 条”；应等待同一数据源更新，不新增影子列表。ISSUE-61 WARNING。 |
| SHELL-04 连续点击全部 Content 路由 | 内容管理员 | 未定因 | 一次回 `/content` 时伴随数据读取超时；13 路由整批和独立用例均通过。先记录失败请求/status 后再决定是否改 shell。ISSUE-64 WARNING。 |
| BROWSER-01 三浏览器 fresh | 内容管理员 | 阻塞 | Chromium 有业务子集；Firefox 9/9 在 browser runtime `newPage` 崩溃；WebKit worker 未正常退出。必须三引擎分别完成写入、失败、刷新和精确清理后才可通过。ISSUE-59 CRITICAL。 |
| 2026-07-31 fresh fixture 最终清理 | 内容管理员 | 通过 | `178549` 前缀跨 Offer/Knowledge/KOL/Creation/Job/Review/Assistant/Memory/Strategy/Channel/TaskRun 只读 DB 审计均为 0；最新 WORK-03 exact GET 404。仅公开 API 删除，无直接 SQL 写入。 |

## 2026-07-31 契约收口 fresh 逐条结果

> 本节只统计当前目标：稳定 4 ID 为 `4 通过 / 0 失败 / 0 阻塞`；flaky 3 ID 为 `3 当前通过 / 0 当前失败 / 0 阻塞`。另发现 `ISSUE-65` 一项独立失败；DAM real 联合能力仍 `1 阻塞`。三引擎 39/39 路由 200 仅证明可达，不覆盖资源 404。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| REPORT-02 报告沉淀 | 内容管理员 | 通过 | official disposable fixture；positive metrics、报告行、Strategy Unit POST 201、Offer strategy DOM 复读，定向 Playwright 1/1。 |
| SIM-02 终态重试 | 内容管理员 | 通过 | seed failed review 不带 verdict/response/TaskRun；点击“重新评审”公开 POST 201，新 review `ff0dfc1a-7552-4cc1-9e3e-698d29c09cf3` 与 TaskRun `4ed1cb4a-57d8-48fd-b284-28cd837521ef` completed，Oransim raw score `0.2603`，刷新复读。Creation DELETE 204、GET 404、UI 消失、DB 三类 0。 |
| OFFER-02 创建并写入知识库 | 内容管理员 | 通过 | 一次公开原子请求 201 创建 Offer `37da6ea4-af97-4b3d-9ea9-6b7a136bff02` 与 22 Knowledge；相同 command retry `duplicate=true`、仍 1/22/1；失败回归全 rollback。UI DELETE 204、GET 404、DB Offer/Knowledge/TaskRun/BrandKit=0。 |
| WORK-03 已审核待发送 | 内容管理员 | 通过 | compat UI 恢复 canonical “已审核待发送”；review-list 定向浏览器 1/1，断言 submit/job 事实且不绑定无关整句。 |
| KOL-01/02 保存后即时一致 | 内容管理员 | 通过 | 复用现有 SWR mutate 并 await；profile/relation POST 后列表立即各 1，刷新一致；UI 逐项删除后 DB profile/relation=0。 |
| SHELL-04 三引擎路由 | 内容管理员 | 当前通过 | Chromium/Firefox/WebKit（WebKit 402×681）真实 cookie，各 13 个 Content 路由 HTTP 200、主标题正确，共 39/39；未修改 shell，既往无 status 的一次超时保留监测。 |
| STUDIO-05 历史 Asset 文件 | 内容管理员 | 失败 | ISSUE-65：两个 Asset detail 200、file/thumbnail 404；Chromium/WebKit console 与 Firefox API 均复现。只记录，不直接删历史 DB、不在本次稳定 ID 修改中顺手修复。 |
| CAP-GATE-01～04 | 内容管理员 / 联合 owner | 3 内部通过 / 1 阻塞 | DAM 发送平台未就绪时只关闭 media/finished 等相关控件；Offer/KOL/Report/SIM/Publish 等 Content 本地功能继续可用。real 联合仍需真实 DAM callback/identity/secret/traffic，禁止 compat/stub 计成功。 |

## 2026-07-31 ISSUE-65 历史文件不可用 fresh 收口

> 本节 supersede 上方 ISSUE-65 失败行。目标统计：`STUDIO-05/BROWSER-01 2 通过 / 0 失败 / 0 阻塞`；`CAP-GATE-04` 继续 `1 联合外部阻塞`。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 历史 Asset 稳定业务态 | 内容管理员 | 通过 | 两个历史 ID detail 200 均投影 `availability=unavailable / preview_availability=unavailable`；图片工作室显示“历史文件不可用”，不渲染破图，禁用参考图复用/查看/重新识别等文件依赖动作；历史 file/thumbnail 请求为 0，刷新一致。历史行和文件未修改。 |
| 正常、缩略图缺失、原文件缺失、双缺失 | 内容管理员 | 通过 | 后端 4 态回归 + 三浏览器正常/双缺失 UI：仅缩略图缺失由 thumbnail 端点单次回退原文件；原文件缺失即不可复用，即使缩略图仍可展示也保持不可用标签；双缺失不创建 `<img>`，客户端不再 thumbnail→file 重试。 |
| Chromium / Firefox / WebKit fresh | 内容管理员 | 通过 | `npx playwright test ... --browser=all --workers=1` 为 3/3；证据 `output/playwright/issue65-{chromium,firefox,webkit}-fresh.{json,png}`。每个引擎都真实登录、公开上传、刷新、公开删除、404 复读和 UI 消失。 |
| disposable fixture 精确清理 | 内容管理员 | 通过 | 最新 ID `6753da90-ca7d-4ca8-adfb-7b5f23ae23c3`、`4b0fdf27-b678-4074-b370-64c87ea28632`、`4ac9c1bd-d4d5-4faf-b8db-8fd14d0f0d99` 均 DELETE 204 / GET 404；两轮 6 个 Asset/TaskRun DB=0，卷内文件=0，无直接 DB 写入。 |
| CAP-GATE-04 | 联合验收 owner | 阻塞 | compat 当前只开放 review，media/finished 关闭；Assets/Offers 仍 200。真实 DAM/provider/identity/secret/traffic/observability 未提供，继续按 `[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]` 阻塞，不以本修复或 compat/stub 关闭。 |

## 2026-08-10 Wave 3 metrics/ROI 与 Wave 4 前端预验收

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| W3-CATALOG-01 目录合同与别名 | API/审计 | 通过 | 独立 change `implement-content-metrics-roi-governance`；13 个已发布平台、7 条具名 rate rule、raw alias 归一化、无 generic denominator；目录与 DTO 合同测试 7/7。 |
| W3-422-02 旧 aggregate 提交 | API/旧客户端 | 通过 | `interactions` 为 `extra_forbidden`，真实 HTTP PATCH 返回 422；OpenAPI request object 不再暴露 `interactions`。 |
| W3-MIGRATION-03 JSON 清理 | 运维 | 通过 | disposable PostgreSQL 从 `sec2_drop_guest_access` 升到 `metric1_cleanup_aggregates`；嵌套 `interactions`、`total_interactions`、`actual_interactions` 全部递归移除，`likes=3`、`views=12` 原样保留，遗留命中 `false`；验收库随后强制断连并删除。 |
| W3-ROI-04 direct/estimate 与去重 | 学习/审计 | 通过 | 真实 PostgreSQL 中 21 天与 7 天两个 job 均绑定 selected snapshot；刷新结果 `mature_sample_count=1`、两条 history 不计数、7 天 job 排除、selected snapshot binding=2。direct attribution 才进入 ROI/learning，conversion estimate 显式排除；总 20 与 scope 5 门禁由定向测试覆盖。 |
| W3-AUTH-05 双 Workspace 与 diagnostic | super_admin / workspace_admin / content_user | 通过 | 真实 TCP Uvicorn + PostgreSQL + `Set-Cookie` 会话：super_admin 读 A/B 报告均 200；A/B content_user 本 Workspace 200、跨 Workspace 403；super_admin 读 A/B diagnostic 均 200；workspace_admin 与 content_user diagnostic 均 403。 |
| W1-DOCS-06 production docs probe | 运维 | 通过 | 独立 TCP Uvicorn 以 `ENVIRONMENT=production` 启动：`/docs`、`/redoc`、`/openapi.json` 均 404，`/health` 为 200；当前 development Docker 的三项文档端点均 200。 |
| W4-FRONTEND-07 稳定字段接线 | 内容管理员 | 通过 | 2026-08-10 真实 Cookie 点击回放已完成 Settings/Reports/Publish 三页；脱敏证据为 `docs/playbook/assets/wave4-content-metrics-20260810.json`。`pnpm exec node --test tests/content-metrics-wave4-static.test.mjs tests/settings-wiring-static.test.mjs` 11/11、`pnpm typecheck`、`pnpm build`、`openspec validate implement-content-metrics-roi-governance --strict` 均通过。 |

## 2026-08-10 Wave 4 真实 Cookie 点击收口

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| Settings 保存 / 刷新 / 恢复继承 | 全局管理员 | 通过 | 真实登录后点击“预测设置”，保存两档业务 profile，刷新确认服务端 `effective/source`，再点击“恢复继承”并确认返回全局默认；未展示版本、Provider 技术参数或 raw 字段。 |
| Settings 401/403 稳定业务状态 | Content 用户 | 通过 | 临时 acceptance 用户真实 Cookie 登录后，Settings 预测页显示稳定中文拒绝态，预测选择器/保存/恢复继承写入控件均不渲染；验收后通过管理员页面停用临时用户。 |
| Reports 内容互动率与 ROI | Content 用户 | 通过 | 真实登录打开 Reports，切换公众号渠道并刷新；内容级互动率与 KOL 历史互动率未混用，直接归因 ROI 与“转化估算（非真实 ROI）”分开，缺字段显示中文不可用原因。 |
| Publish 历史表现与证据 | Content 用户 | 通过 | 真实登录打开 Publish，点击“发布历史”、目标记录“内容表现”“手工累计表现”“证据”；仅渲染目录已知中文指标、百分比内容互动率和业务状态，未渲染 TaskRun、remote ID、版本、规则键、raw/context 或 CLI 错误。 |

## 2026-08-04 Content 页面信息清晰度批注验收

> 本节仅验收 `refine-content-surface-clarity` 的七条页面批注，不改变 DAM、真实发布或多浏览器联合验收结论。当前结果：`4 页面 / 2 视口 / 1 Chromium 用例通过`。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| OFFER-CLARITY-01 创作准备 | 内容管理员 | 通过 | 商品策略页删除机械覆盖百分比、总量分母与“生成就绪”，改为“已选知识 / 已选素材 / 已有选题 + 下一步动作”；桌面与 390×800 均无横向溢出。 |
| ASSET-CLARITY-01 视频分段边界 | 内容管理员 | 通过 | 真实素材接口返回的当前页视频数与“查看视频分段”按钮数一致；图片和文案无该按钮。后端契约确认仅按 30 秒生成基础分段，不含语音转写或场景语义识别。 |
| REPORT-CLARITY-01 日期与指标 | 内容管理员 | 通过 | 开始/结束日期收口到单个“日期区间”组件；删除“数据范围：当前企业”；指标仅消费 metrics catalog 中文标签，页面不出现 `reading_count / reading_users`。 |
| SIM-CLARITY-01 内容类型语义 | 内容管理员 | 通过 | Creation 内容类型统一经共享中文标签解析；`article`、平台内部键、`raw`、`Creation / Offer 级` 不再作为界面字段展示。 |
| IMAGE-CLARITY-01 平台只读设置 | 内容管理员 | 通过 | 删除无法操作的“高级设置 / 生成质量 / 参考约束 / 平台统一管理”区块，保留图片简述、比例、参考图库、补充参考与生成主流程。 |
| CLARITY-RESPONSIVE-01 双视口证据 | 内容管理员 | 通过 | Playwright 真实 cookie 登录 1/1；截图位于 `output/playwright/content-surface-clarity/`，包含四页 desktop/narrow 共 8 张。 |

## 2026-08-09 LightGBM / Persona 路由收口

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| Content 正式 Persona 任务真实 DeepSeek probe | Content worker | 失败可见（符合 fail-closed） | `predict.oransim` TaskRun `664642e2-61e9-414a-9bf0-f42a52fb5f62` 最终 failed；redacted snapshot `e64cb4f3-bc61-4fa3-b4d5-dd23f60805b6` 保存 `profile=lightgbm_persona_accuracy`、`mode=lightgbm_persona`、`model_version=0.2.0-alpha`、兼容 `feature_version=demo_v2`、`source=llm`、`provider=deepseek`、`model=deepseek-v4-flash`、`attempt_only=true`、`persona_upstream_failure`。Oransim `/api/predict` 返回 422，未形成 Persona KPI、mock/synthetic/fallback 成功；acceptance fixture 与 Workspace override 已精确清理。 |
| Content Persona 设置页真实 cookie 浏览器验收 | platform global admin | 阻塞 | 命令：in-app Browser `goto http://localhost:18081/settings`，DOM 显示登录页而非已认证设置页；未读取或绕过 cookie、未填充密码。解除条件：提供已登录 global-admin 浏览器会话后，在同一会话复跑设置继承/恢复继承点击验收。 |

## 2026-08-09 Provider settings fresh supersession

> 本节 supersede 上方同日的 Persona probe 失败与设置页 Cookie 阻塞。当前 `refine-oransim-provider-settings` 验收为 `6 通过 / 0 失败 / 0 阻塞`；只统计真实 Provider、真实 Cookie、真实容器与当前构建，不以 mock、synthetic、fallback 或旧快照标绿。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| SET-PROVIDER-01 全局池与场景默认 | platform global admin | 通过 | 现有 `llm_configs` 中 DeepSeek 配置为 active+approved，`model_scene_configs.oransim_prediction/text_llm` 绑定 `deepseek-v4-flash`；设置 API 仅投影安全的 config/provider/model/source，Workspace 不返回 key 或 endpoint。未创建第二套 credential store、Provider client 或 settings 表。 |
| SET-PROVIDER-02 scope、DTO 与双 Workspace | platform global admin | 通过 | Playwright 真实 Cookie：无 `X-Workspace-ID` 为 403；Workspace body 带 `api_key` 为 422 `body.api_key`。A/B 初始均 `global_default`；A PATCH 安全引用后为 `workspace_override`，B 保持 `global_default`；A DELETE 后恢复全局 effective/source，临时 override 已清理。 |
| SET-PROVIDER-03 disabled/unapproved fail closed | Content runtime | 通过 | 在真实 PostgreSQL 会话内分别将场景目标临时投影为 unapproved、disabled 后，`get_llm_config_for_scene('oransim_prediction')` 两次均返回 unavailable；事务均 rollback，复读恢复 active+approved、`source=global_scene_default`，未切换到其他 Provider。deleted/missing 分支由定向回归覆盖。 |
| SET-PROVIDER-04 真实 non-streaming 8-Soul | Content worker | 通过 | 当前 Oransim `LLM_STREAM=0`；真实 DeepSeek probe 为 `completed/lightgbm_persona/lightgbm_persona_accuracy`，恰好 8 条、全部 `source=llm`，failure=null；provider/config/model/source 与 card/prompt SHA-256 hash 完整，parse error 为 0。 |
| SET-PROVIDER-05 证据脱敏与 KPI gate | 审计 | 通过 | 真实快照先 flush+commit 后复读：input/provenance 均无 `api_key/base_url/token/prompt/persona_card/llm_provider/secret/raw_preview`，公开响应无内部 Persona evidence；mock/synthetic/fallback/timeout/parse/Provider error 的单元分支均 fail closed，不进入 completed KPI。验收快照随后删除，避免污染业务指标。 |
| SET-PROVIDER-06 设置页真实点击 | platform global admin | 通过 | 当前 production build 经真实 Cookie 登录，点击“预测设置”后可见两档 profile、Persona 开关、批准 Provider 安全引用、`当前来源：全局默认`、当前服务与“恢复继承”；截图 `output/playwright/refine-oransim-provider-settings.png`。 |

## 2026-08-10 Wave 1 安全面 API/迁移预验收

> 本节 supersede 上方 SET-PROVIDER-02/06 中“批准 Provider 安全引用、当前服务”属于 Workspace Settings 的描述。当前产品设置只保留 `persona_ai_enabled` 与 `prediction_profile`；联合浏览器刷新/页面点击仍按 `[J]` 另行签署。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| W1-SEC-COOKIE-01 真实 Cookie 角色边界 | super_admin / workspace_admin / content_user / content-disabled | 通过 | 一次性 PostgreSQL + TCP Uvicorn；Workspace admin 账号列表 200 且只有 Workspace A，content_user 与 content-disabled 均 403，Workspace admin 读取全局 Settings 为 403。 |
| W1-SEC-SCOPE-02 双 Workspace override | super_admin | 通过 | A/B 分别 PATCH 两字段均 200 且 effective 不同；目标 URL 与 `X-Workspace-ID` 不一致返回 403。 |
| W1-GUEST-03 存量 Cookie 清理 | legacy Guest | 通过 | `od_guest` 请求返回 401，响应清 cookie；Guest route/Portal/service/model/OpenAPI 均删除，无 410/兼容链。 |
| W1-DOCS-04 生产文档关闭 | 运维 | 通过 | production `/docs`、`/redoc`、`/openapi.json` 均 404；development/test 均 200。 |
| W1-MIGRATION-05 Guest 数据清理 | 运维 | 通过 | 真实 PostgreSQL 旧 Guest 行经 `sec2_drop_guest_access` 后整表消失；head 为 `sec2_drop_guest_access`，一次性数据库已删除。 |
| W1-UI-JOINT-06 页面点击与刷新恢复 | 联合验收 owner | 待验收 | API/迁移 Gate 已通过；仍需在当前生产构建用真实四角色浏览器会话复跑 `/admin/users`、Settings 页面可见性和刷新恢复，不以本表替代联合 UI 签署。 |

## 2026-08-10 Content-DAM 剩余联合 Gate 复测登记

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| DCI-OBS-01 安全事件与 dead-letter | 运维 / 审计 | Content 子项通过，生产告警阻塞 `[B-OBS]` | replay/signature/cross-tenant/drift/backlog/dead-letter 均有脱敏结构化事件；目标监控栈、阈值、通知路由和触发/恢复演练未提供，不宣称告警已生效。 |
| DCI-BINDING-02 真实双 Workspace manifest（历史） | identity data owner / super_admin | 历史 `[B-ID-DATA]`，以当前 projection 复验为准 | 当时缺数据库 projection；当前已通过 Golden Seed projection 复读。禁止按邮箱/名称猜测或用 mock manifest 标绿；输入文件和外部摘要不属于运行时门槛。 |
| DCI-PROVIDER-03 D/C 真实流量 | DAM provider owner / Content worker | 阻塞 `[B-DAM]` | 缺 strict DAM OpenAPI、D-01～D-08 provider 与 C-01～C-04 对端；解除后 fresh 回放素材引用、审核 pending/confirmed/rejected、成片单选、重试/replay/跨租户/漂移。 |
| IAM-COOKIE-04 四角色与双 Workspace | super_admin / workspace_admin / content_user / content-disabled | 阻塞 `[B-DAM-IAM]` + `[J]` | Content API/RBAC 子项已通过；仍缺 DAM 权威成员/`dam_role`/邀请/重置 provider 以及四个真实 Cookie 浏览器会话。需点击 `/admin/users`、Settings 403/no-disclosure、A/B 两字段 override 保存/刷新/恢复继承和跨 Workspace 拒绝。 |
| DCI-HANDOFF-05 G5/canary/rollback 交接 | 联合验收 owner | 阻塞 `[J]` | 只有在真实 binding、provider、secret、observability 和双 Workspace 浏览器证据齐备后，才向 umbrella change 交付 Content evidence、canary 停止新提交条件和 rollback 保留 pending/终态事实；compat 删除与生产签署不在 Content 单域提前完成。 |

## 2026-08-11 Content-owned fresh 浏览器与构建复验

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| IAM-SUPER-01 第二 Workspace 两字段 override | super_admin | Content 子项通过 | 当前 compose 真实 Cookie 登录；从 My Workspace 切到第二 Workspace，预测设置从全局默认保存为“人格仿真 + Persona enabled”，刷新复读为“当前工作空间覆盖”，随后点击“恢复继承”并复读“快速仿真 + 未启用人格增强 / 全局默认”；临时 override 已清理。 |
| IAM-WORKSPACE-02 长 Workspace 菜单可达性 | super_admin | Content 子项通过 | 2026-08-11 fresh 1280×720 真实 Cookie 先复现 21 个 Workspace 菜单末尾项落在视口外；复用现有 switcher 增加 384px 视口内滚动后重建真实 frontend 容器并健康。默认视口从首项切到第二 Workspace，再滚动点击末尾 `My Workspace` 恢复，页面无 console error；静态 RED→GREEN `11 passed`。 |
| BUILD-OFFLINE-02 production build 无字体网络依赖 | Content frontend owner | 通过 | 初次 fresh build 因 `next/font/google` 下载失败而 RED；移除构建期 Google 字体依赖并增加静态门禁后，`pnpm build` 生成 26 routes，通过 typecheck，未改变页面路由或业务 API。 |
| IAM-JOINT-03 四角色、真实 DAM 与 G5（历史） | 联合验收 owner | 阻塞 `[B-DAM-IAM]` + `[J]` | 该历史记录当时只有 super_admin；当前 Golden Seed projection、DAM provider、运行时 secret 和 D/C 流量已单独验证，仍缺四角色完整浏览器、撤销传播、观测与 G5 交接。输入 manifest 文件或外部摘要不构成 blocker。 |

## 2026-08-11 Content 分层深测执行表

| 检查项 | 角色 | 结果 | 备注 |
| --- | --- | --- | --- |
| CONTENT-READY-01 本地业务全链可达 | super_admin / Content 用户 | 可继续深测 | 登录、Workspace 切换、Offer/Knowledge/Asset/Creation、内容工坊、发布中心本地账本、Reports/Strategy、保存/刷新/分页/删除必须保持真实可用；DAM capability 缺失不得使这些路由全局失败。 |
| CONTENT-READY-02 operation-scoped fail-closed | Content 用户 | Content 子项通过 | `review_submission_enabled`、`media_reference_enabled`、`finished_video_enabled` 分项控制；状态失败或 disabled 只阻止对应动作并显示原因，不返回模拟成功。 |
| CONTENT-READY-03 安全与错误可见 | 运维 / 审计 | Content 子项通过 | 定向测试覆盖 signature/replay/cross-tenant/drift/backlog/dead-letter；真实阈值、通知和触发/恢复演练继续 `[B-OBS]`。 |
| CONTENT-READY-04 真实 Cookie 页面复读 | super_admin | Content 子项通过 | 2026-08-11 in-app Browser 真实 `acceptance-admin` Cookie 依次复读 `/content`、`/content/publish`、`/admin/users`、`/settings`；页面保持登录并显示业务内容。该证据只覆盖现有 super_admin 本地页面，不替代四角色、DAM-real 或 G3-G5 联合验收。 |
| DAM-REAL-04 素材/审核/成片联合流 | 四角色 / 双 Workspace | 部分通过 | 素材/审核/C-03/C-04 真实链路已通过；成片 D-06～D-08、四角色 Cookie、观测演练仍需独立证据。输入 manifest 文件或外部摘要不构成 blocker。 |
| JOINT-G5-05 canary/rollback/签署 | 联合验收 owner | 阻塞 | 只有 DAM-REAL-04 和观测演练完成后才交付 G5；兼容删除、生产签署和 archive 不能提前执行。 |

## 2026-09-09 当前浏览器与运维范围裁决

Chromium 是当前 DAM 联合验收的必需真实 Cookie 浏览器路径；Firefox/WebKit 仅作可选覆盖，不构成验收阻塞。四类角色与双 Workspace 继续使用 Golden Seed 的真实 projection 和 HttpOnly Cookie。监控栈接入、Canary 与 rollback 授权属于稳定生产测试后的运维阶段，本轮不配置、不宣称通过，也不阻塞实现任务。历史三浏览器、观测与 G5 行保持原样，作为历史证据。
# Assistant PI / Memory 验收（2026-08-12 fresh supersession）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| ASSIST-PI-01 Assistant scene、普通对话、停止与刷新复读 | super_admin/workspace_admin | 通过 | 当前 worktree production build、真实 `acceptance-admin` Cookie；Settings 复用既有 assistant scene/MCP scope，DeepSeek 对话刷新后持久化。长回合真实点击“停止生成”保持页面稳定；provider/Node/MCP 错误均显示业务错误，未模拟成功。 |
| ASSIST-PI-02 PI/MCP 读取真实 Workspace/Offer/Knowledge/Memory | super_admin/workspace_admin | 通过 | 真实回合读取 4 个 Offer；trace `f77a39844ceb2821999263c1756fed52` 覆盖 Python API/proxy、Node PI、DeepSeek model、MCP `list_offers` 与共享 handler，DOM 不出现原始工具 payload。 |
| ASSIST-PI-03 写动作计划、取消、确认与双击 | super_admin/workspace_admin | 通过 | TopicPlan 取消前后保持 5；修复后确认新增 1（`c1b15ef1-be08-4863-94dd-738f41959eb5`），双击第二请求 409、仅写 1 条；Creation `329eb752-165a-49c1-98fb-7cb2261fb0a2` 创建成功。 |
| ASSIST-PI-04 ImageJob/TaskRun 与失败态 | super_admin/workspace_admin | 通过 | 同一 `generate_image` handler 复用现有 brief 和 `enqueue_article_cover_job`；ImageJob `fb603b36-63eb-48dc-980e-b0c0d63eb118`、TaskRun `ba7ea49b-e8b9-4551-b229-24d239254742` 真实创建。当前 RightCodes provider 失败，ImageJob/TaskRun 均落 `failed`，没有 Asset 或 HTTP 200 冒充成功。 |
| ASSIST-MEM-01 candidate 接受/拒绝/编辑/停用/删除与确定性注入 | super_admin/workspace_admin | 通过 | 真实 PI 创建 candidate `982272d7-c956-45ff-ba1b-c34d2ea12eba`，浏览器完成接受→拒绝（停用）→删除并复读为空；脚本/图文/图片同一 service 的 accepted-active/surface 注入、duplicate、conflict/override 和原地编辑由 40 条后端合同覆盖。 |
| ASSIST-AUTH-01 content_user、跨 Workspace、过期 delegation、旧/scoped token | content_user/跨 Workspace | 通过 | 真实 `assistant-denied-20260812` Cookie 页面显示管理员限制且发送禁用；Thread/Message/Memory/TopicPlan/Creation/ImageJob 六类计数前后一致。进程外 scoped read token 真实连接 `/mcp`，29 个 read 目录中 `list_offers` 调用有结果，`run_app/generate_image/save_creation` 均不可见；跨 Workspace、过期/篡改 delegation、未授权工具、旧无 scope token 由 production-auth 合同覆盖。 |
| ASSIST-TRACE-01 浏览器→Python→Node→MCP→handler→TaskRun trace | super_admin/workspace_admin | 通过 | Topic handler trace `cbac36119892d047f96cf030ea390cdc` 贯通浏览器、Python、Node、model、MCP、handler；异步封面 TaskRun 持有 `00-51bc07a4975710a09ae03988416a7d39-…-01` 并在 worker 继承。日志/DOM 未记录 cookie、JWT、MCP token、provider key 或完整工具参数。 |

清理/迁移事实：用户已明确授权当前 `content_feat_submit_adapters`。expand 后显式 CLI 输出 `assistant_memories_deleted=12 / memory_entries_deleted=1 / legacy_mcp_tokens_deleted=0`；复读目标为零，非目标 Workspace/Offer/Knowledge/Creation/ImageJob/TaskRun 在维护窗口保持稳定；contract 后 head=`assistant2_pi_memory_contract` 且旧表不存在。重新签发 scoped read token 后完成 Settings 投影复读。

自动化与构建：Python 定向 `40 passed`；Node PI `11 passed` + typecheck/build；前端静态 `4 passed`、真实 Cookie Playwright `1 passed`、typecheck、定向 ESLint `0 error`、Compose Linux production build 26 routes；`openspec validate ... --strict` 与 `git diff --check` 通过。当前图片 Provider 仍是可见的外部失败态，本变更没有新增 Provider 或质量数值门禁。

## 2026-08-24 canonical real replay（追加，不覆盖历史）

固定表头保持为“检查项 / 角色 / 结果 / 备注”。本轮使用 `scripts/golden-acceptance.ps1` 的 Golden Seed 私有 Cookie，禁止真实外发、发布和 DAM 审批；每页完成即追加 `artifacts/browser-replay/20260824-canonical/temp-*.jsonl`，唯一 canonical 记录在 `artifacts/browser-replay/20260824-canonical/page-log.dedup.jsonl`。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| A11Y-01 | super_admin | 阻塞 | 发布中心 real-only 控件未渲染；三浏览器键盘 focus/active 证据需 DAM real 能力后重放。 |
| AI-SCENE-01 | super_admin | 失败 | scene PUT 200、原配置恢复；runtime `log_match=false`，未把保存成功当作业务调用成功。 |
| ASSET-AI-01 | super_admin | 失败 | 上传 201 后长期 `pending`，未到 terminal；Asset/Offer 精确 DELETE 后 GET 404。 |
| ASSIST-03 | super_admin | 通过 | 真实线程创建、刷新、删除；DELETE/404。 |
| BOUND-04/05 | super_admin | 已测试 | 停用探针和全前端边界检查完成，无外部写入。 |
| BRAND-02~04 | super_admin | 失败 | BrandKit 创建返回 HTTP 409，详情未进入；未伪造保存成功。 |
| BRAND-05 | super_admin | 失败 | voice suggestion Job 90 次轮询仍为 `pending`；invalid-file 分支 400 且无 mutation；fixture 已清理。 |
| BROWSER-01 | super_admin | 通过 | Chromium/Firefox/WebKit Cookie 登录与 Content 路径复读；WebKit 首轮拒连后重跑通过。 |
| CAP-GATE-04 | super_admin | 阻塞 | DAM manifest/provider/secret/observability 前置缺失，real-only 不可伪造。 |
| CONCUR-01 | super_admin | 已测试 | Assistant 双击/停止/刷新链路完成；未外发。 |
| DCI-MCP-01/02 | super_admin | 失败 | 当前 `/mcp` HTTP 404：无 token 负向探针与 JSON-RPC endpoint 均不可达。 |
| ENV-02 | super_admin | 通过 | `/health/oransim` 200，Settings 刷新和错误态可见。 |
| KNOW-03 | super_admin | 通过 | Knowledge 搜索、刷新、删除后 GET 404。 |
| KOL-02/04 | super_admin | 通过/已测试 | KOL 创建与唯一键复读；重复保存路径记录。 |
| OFFER-02/06/10 | super_admin | 通过/已测试/失败 | Offer CRUD/详情可达；OFFER-10 暴露固定 `page_size=100` 截断。 |
| PAGING-01 | super_admin | 通过 | 11 条 Creation 翻页、搜索、刷新、逐条删除；全部 GET 404。 |
| PUBLISH-06/07 | super_admin | 已测试/阻塞 | 发布历史只读账本可达；真实外发保持 fail-closed。 |
| REPORT-02 | super_admin | 失败 | Reports 页面最终业务文案可见，但等待断言未对齐实际 DOM 文案。 |
| SET-02~04/09/10 | super_admin | 已测试 | Settings 各分区点击、刷新、API 复读完成。 |
| SIM-02 / STUDIO-02~04 | super_admin | 阻塞 | 真实 Provider 未形成稳定 terminal；页面展示业务失败，不模拟成功。 |
| UI-01 | super_admin | 失败 | 来源素材 card/focus 规范缺口仍存在。 |
| WORK-04~06 | super_admin | 通过 | Creation 分页、手工异步边界、删除级联与 GET 404 均完成。 |

手动点击顺序：`/login` → `/settings`（SET/ENV）→ `/content`（WORK/PAGING/CONCUR）→ `/content/offers`（OFFER/ASSET/BRAND/KNOW）→ `/content/kols`（KOL）→ `/content/assistant`（ASSIST）→ `/content/article`、`/content/script`、`/content/strategy-simulations`（STUDIO/SIM）→ `/content/publish`（CAP/PUBLISH/UI/A11Y）→ `/content/reports`（REPORT）→ `/mcp`（DCI）。

四态汇总：`verified=10`、`tested=11`、`failed=11`、`blocked=7`；遗漏：无清单项遗漏，真实 DAM 外发、发布、审批按规则未执行。

## 2026-09-24 Web 路由守卫 / 状态口径 / 布局根因（追加，不覆盖历史）

固定表头保持为“检查项 / 角色 / 结果 / 备注”。本轮在隔离栈 `-p ru-accept`（前端 `127.0.0.1:3105`、content-api `127.0.0.1:8101`）执行，两个镜像均从 `.worktrees/fix-web-surface` 重新构建，数据库未改动。会话复用 `output/census/identities/` 的 7 份 `storageState`，**未重新登录、未写入**。夹具 `frontend/tests/web-route-guards-acceptance.spec.ts`（22 条，22 通过），读数落在 `output/screenshots/2026-09-24-guards/route-guards-findings.jsonl`。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| GUARD-ADMIN-01 `/admin/users` 按角色拒绝 | content_user | 通过 | 整页拒绝「当前账号不是管理员」；`main` 内被拒区域可用控件计数 0；动作指向该账号可打开的域。 |
| GUARD-ADMIN-02 `/admin/users` 保留 | workspace_admin | 通过 | 控制台渲染（「账号与 Workspace 管理」可见），拒绝计数 0。 |
| GUARD-DAM-01 `/dam` 绑定门禁 | content_user、source-user | 通过 | 拒绝「当前账号没有 DAM 绑定」；`input[type=file]` 与「平铺网格流」计数均为 0，不再渲染可操作外壳。 |
| GUARD-CONTENT-01 `/content` 域访问门禁 | dam-only | 通过 | 拒绝「当前账号未开通 Content 内容生产」；动作「前往素材中台」落到 `/dam` 后拒绝计数 0。 |
| GUARD-SETTINGS-01 `/settings` 全局管理员门禁 | workspace_admin、content_user | 通过 | 拒绝「当前账号不是全局管理员」；后端除 `/settings/mcp-tokens`（`require_admin_user`）外均为 `require_global_admin_user`。 |
| GUARD-SETTINGS-02 `/settings` 正面控制 | super_admin | 通过 | 「API 凭证」「单场景覆盖」可见，面板 279 字符——非登记 D1 的空白面板。 |
| GUARD-LANDING-01 登录落地页 | 注入的非全局管理员 | 通过 | 落到 `/content`、拒绝计数 0。**注入态**：stub `POST /auth/signin` 与 `GET /auth/me`；不触真实登录，只证明前端落地规则。 |
| REFUSAL-COPY-01 拒绝页归因 | content_user | 通过 | 文案为「当前账号的 Content 访问没有打开…这不是角色分配问题」，不再指引到用户角色页面。 |
| GRANT-CHIP-01 域授权状态 | super_admin | 通过 | 授权读取失败或缺失渲染「暂时无法确认」，不再用 `?? false` 把 403 显示成「未售出」。 |
| PUBLISH-01 发布中心计数口径 | super_admin | 通过 | 与页面自身请求的 API `total` 逐项相等：无过滤 3/3、视频号 0/0、公众号 1/1、小红书 2/2；两平台之和 1+2=3 等于无过滤总数。 |
| LOGIN-I18N-01 登录页中文化 | 匿名 | 通过 | `Email Address`/`Password`/`Sign In`/`Signing In`/`Powered by Next.js` 在渲染文本中全部消失，页脚为中文。 |
| STUDIO-LEN-01 脚本/文章目标字数 | super_admin | 通过 | 脚本模式 `目标字数=180`（min 50 / max 5000）且「脚本版本」在选择区；文章模式 `=900` 且无「脚本版本」。 |
| TOPIC-PAGER-01 空历史不渲染页码 | super_admin | 通过 | **注入态**：`topic-plans` stub 为 `total=0`（该 Workspace 实有 12 条，清空属写入）。页码指示器与分页器均不渲染，空态文案仍在。 |
| ADMIN-TABLE-01 账号表列宽 | super_admin | 通过 | 状态文本 1 行（登记 D1：73px 列、3 个 rect）；删除按钮 50×34（D2：43.4×50、2 个 rect）；7 个表头各 1 行（D3：「CONTENT 权限」为 2）；`colgroup` 合计 1280px；页面横向溢出 0。 |
| DAM-EMPTY-01 关联的拍摄脚本空态 | super_admin | 通过 | 抽屉内 `availableScripts=0` 时渲染「暂无关联的拍摄脚本」（`scriptRows=0`、`emptyCopy=1`）。 |
| DOC-01 变更记录与契约 | — | 通过 | 三个 change `openspec validate --strict` 通过；`openapi-schema.json` 仅新增 `platform` 查询参数（248 paths / 305 schemas 不变）。 |

未点击项（诚实登记，非通过）：**段落扩写后主画布刷新**需要一次真实扩写回合（写操作），**策略仿真卡片进行中状态**需要一次真实仿真回合（写操作），两者本轮只有源码与静态测试依据；布局根因 R1 对比度、R4 等高拉伸按 `fix-layout-root-causes` 的裁决保持阻塞，未做任何视觉改动。

> 2026-09-25 轮已补做：前两项以真实写入验收，后两项以 DOM 度量登记（仍未改代码）。见下节。

自动化：`pnpm --dir frontend typecheck` 仅剩 `frontend/tests/round2-rest-capture.spec.ts:314` 的既有错误（该文件本轮未改，且在基线 `6f9087d` 复现同一错误）；`node --test frontend/tests/*.test.mjs` 225 通过；`apps/api/content` 定向 `pytest` 409 通过 / 6 跳过，2 条失败（`test_tts_synthesize_route_stays_withdrawn…`、`test_c02_receiver_verifies_hmac…`）在基线 `6f9087d` 干净 checkout 上原样复现。

## 2026-09-25 真实写入 / 空库部署 / 根因度量（追加，不覆盖历史）

固定表头保持为“检查项 / 角色 / 结果 / 备注”。本轮由操作者放行**在验收站上真实增删改查**，因此下列项目不再是源码或静态依据，全部为真实运行 + 读数。隔离栈 `ru-accept`（前端 `127.0.0.1:3105`、content-api `127.0.0.1:8101`）两个镜像均从 `.worktrees/fix-web-surface` 重建；另起 `ru-prodtest`（前端 `3107`、content-api `8105`、postgres `56545`，**全空卷**）做生产式部署验收，跑完已 `down -v` 释放。证据：`output/screenshots/2026-09-24-realwrite/`、`output/screenshots/2026-09-24-deploy/`。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| STUDIO-CANVAS-01 画布读段落而非旧正文 | super_admin | 通过 | 真实建行（含 `structured_content.sections` 与含 `画面：/口播：/【钩子` 的 `content`）后打开 `/content/script`：画布 91 字符、段落文本在、旧正文标记 0 命中。修复前画布读的正是那段 `content`。 |
| STUDIO-CRUD-01 段落保存经 UI 落库 | super_admin | 通过 | 段落内联编辑 → `保存段落` → `PATCH …/sections/cta` 200 → 画布含新标记 → **刷新后重新选中仍在** → 行内 textarea 与 API 投影均含新文本；删除 `DELETE` 204、历史行消失、`GET` 404。完整 C/R/U/D。 |
| KOL-CRUD-01 达人档案弹窗增改删 | super_admin | 通过 | 弹窗创建 201 → 列表出现 → 编辑载入原值并 `PATCH` 200 → 改名生效 → 行内删除（原生 confirm）`DELETE` 204 → 列表消失。全流程 UI 操作。 |
| SIM-INFLIGHT-01 仿真卡片状态一致 | super_admin | 通过 | 真实创建评审 201；按钮为「仿真进行中」的采样中，胶囊只出现「等待执行／正在仿真」，**从未出现上一轮的存量结论「不建议发布」**；结束后胶囊回到结论。 |
| LAYOUT-R1 次级文字对比度 | super_admin | 已度量·未改 | 9 路由 1440×900 计算 WCAG 对比度：`text-slate-400` = **2.51–2.63:1**、`text-amber-500` = **2.13:1**、`text-slate-500` = **4.35:1**（阈值 4.5:1），字级 9–12px；`/content/image` 最密（8 组 51 处）。按操作者裁决不改类名。 |
| LAYOUT-R4 容器等高拉伸 | super_admin | 已度量·未改 | 仅 `/content` 可复现：多列网格项内 **475px 尾部空白 / 项高 1018px**；其余 8 路由为 0。按同一裁决未改。 |
| LAYOUT-AUDIT-01 溢出与裁切 | super_admin | 通过 | 9 路由横向溢出均为 0；“内容宽于容器且无省略号、无滚动”的裁切元素均为 0。本 harness 无法读图，故用度量替代目视。 |
| DEPLOY-EMPTY-01 空库可部署可用 | super_admin | 通过 | 全新卷：0 表 / 0 workspace / `needs_setup=true` → Content 迁移 47 表、单头 `dom1_domain_scoped_identity`；DAM 迁移 001→012 → 真实首启表单创建管理员 200、`content_access_enabled=true`、落地 `/content` 无拒绝、`/admin/users` 428 字符、`/settings` 190 字符、`workspaces` 200/1 条。 |

**本轮修掉的两个空库启动阻塞（列为独立 change `fix-empty-db-deployment-bootstrap`）**：
1. `POST /auth/setup` 不建 `workspace_domain_grants`，而 `content_access_granted` 对该 Workspace 的所有账号（含其管理员）一律 fail-closed，唯一能开售域的路由又在同一门禁后 → 新装必然死锁。现由首启为自建 Workspace 开售 Content（DAM 仍不开售，绑定需已验证投影）。
2. 仪表盘把 `workspacesApi.list()` 的失败并进身份链路，403 触发 `.catch → router.replace("/login")`，且此时 `needs_setup` 已为 false，操作者无路可走。现仅 401 视为会话失效，工作空间读取失败只降级切换器并回落到 `me.workspace_id`。
另修一处会话模型不一致：`/auth/setup` 与 `/auth/signin` 未返回 `content_access_enabled`（`/auth/me` 返回），导致登录落地规则读到默认 `false`。

**未点击项（诚实登记，非通过）**：真实大模型生成链路（选题/图文/脚本 SSE 生成、扩写 `refine-sections`）未作为验收项执行，因为本轮要验收的是「段落已存后画布是否正确」与写入链路，而非模型质量；两条生成态仍只有源码与静态依据。

## 2026-09-25 真实生成链路 / 全量截图 / 公网 TLS（追加，不覆盖历史）

固定表头保持为“检查项 / 角色 / 结果 / 备注”。本轮**逐张打开截图判读**（本 harness 的 `read_file` 单文件读取可返回图像；批量多文件读取不返回，是工具行为差异，不是能力缺失），并且对每一条肉眼发现都做了 DOM 度量复核——**两次由度量推翻目视**，记录在下方。

> **回退说明（2026-09-25 追加）**：本轮新增的 Playwright 验收夹具与临时探针已按操作者要求全部删除（部分探针直接调 API、未走产品既有入口）。下列读数是它们在删除前实测得到的结果，保留作为证据；未保留任何夹具。

### 1. 真实大模型生成链路（全部真实调用，无桩）

栈 `ru-accept`，`/settings` 下唯一 Provider 为 `Golden Seed · Text/Vision Provider`（deepseek / `deepseek-flash` / `is_active=t`）。读数经一次性探针取得（探针已回退）。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| LLM-TOPIC-01 选题生成 | super_admin | 通过 | 思考面板 1000 字符（面板上限）、增长 7/9 步；`topic_plans` +5 行落库；结果卡渲染真实选题（「工位抽屉第二层，被新同事当成了小酒柜」）。 |
| LLM-ARTICLE-01 图文生成 | super_admin | 通过 | 思考面板增长 15/17 步；新建 creation 1 条；画布 2146/2277 字符。 |
| LLM-SCRIPT-01 脚本批量生成 | super_admin | 通过 | 批量模式按 `version_done` 逐版流入画布（816/994 字符），新建 3 条 creation（3 版）。 |
| LLM-SCRIPT-02 脚本非批量 | super_admin | 通过 | 关闭批量预测后走单条路径：思考面板增长 9/11 步、1000 字符。**说明**：批量模式不画思考面板、改为逐版流入画布，这是该模式的设计，不是缺陷。 |
| LLM-REFINE-01 段落扩写 | super_admin | 通过 | 真实 `refine-sections`：段落文本 195→315 字符，画布含新文本（`canvasContainsNewText=true`）。该端点是同步 POST，无 SSE，因此没有思考面板。 |
| LLM-IMAGE-01 图片生成全链路 | super_admin | 通过 | 一次性探针读数：Job `bee2c3dc` → `completed`；`image_url` 经前端源 **200 / image/png / 1 994 849 字节 / PNG 魔数 `89504e470d0a1a0a`**；页面 `<img>` 命中该 job 且 `naturalWidth=1024` 已解码。整链 provider → 落盘 → 同源 rewrite → 浏览器解码一次跑通。同轮另有 `06ca2c3b` 53s、`910a4ae4` 52s、`3979e2d9` 50s。 |
| LLM-KNOW-01 知识问答 | super_admin | 未跑绿 | 夹具已按操作者要求回退，未取得绿测。其依赖的流式层由 §2 的 chunk 计时独立证明可增量到达；页面本身在 §4 的截图判读中确认可正常渲染。 |
| LLM-ASSIST-01 AI 助手回合 | super_admin | 未跑绿 | 同上（`停止生成` 出现/消失作为回合终态信号）。 |
| SSE-PROXY-01 流式是否增量 | — | 通过 | 见 §2：修复前 6 chunk / 首块 13.5s，修复后 892 chunk / 首块 0.69s，TLS 边缘 2228 chunk / 首块 0.07s。 |

### 2. 流式被压缩缓冲（登记表 #5）——已定位并修复

| 路径 | Content-Encoding | chunk 数 | 首块到达 |
|---|---|---|---|
| 前端源 3105（修复前） | `gzip` | 6 | 13 531 ms / 全程 13 964 ms |
| content-api 直连 8101 | 无 | 746 | 32 ms / 全程 8 060 ms |
| 前端源 3105（修复后） | 无 | **892** | **693 ms** / 全程 11 688 ms |
| TLS 边缘 8443（修复后） | 无 | **2228** | **73 ms** / 全程 18 098 ms |

根因是 `next start` 默认 gzip（须先缓冲完整响应体）；后端已设的 `X-Accel-Buffering: no` 是 nginx 指令，本拓扑无 nginx 故无效。修复面在 `frontend/next.config.ts`（`compress: false`），不在后端。

### 3. 公网暴露与 TLS（本轮新建基础设施）

| 检查项 | 结果 | 备注 |
|---|---|---|
| TLS 边缘可用 | 通过 | `deploy/edge/nginx.conf.template` + `init-certs.sh` + compose `edge`/`edge-certs`（`edge` profile，默认不启动）。 |
| 证书自举不阻塞首启 | 通过 | 空卷时自动生成自签名对（`edge-certs` 退出 0）；已有 ACME 对时不动。旧配置指向 `/etc/letsencrypt/live/$host/…`，首次签发前该路径不存在 → nginx 拒绝启动且无法响应 ACME 挑战，属死锁，已消除。 |
| HTTP → HTTPS | 通过 | `301` 到 `https://127.0.0.1:8443/login`——**端口被保留**（`https://$host` 会丢掉端口）。 |
| HTTPS 页面 / API / 上传 | 通过 | `/login` 200；`/api/v1/auth/setup-status` 200；`/uploads/<不存在>` 404（可达，非 502）。 |
| 边缘不重新缓冲流 | 通过 | 见 §2 第 4 行。 |
| 会话 Cookie 可置 Secure | 通过 | `APP_URL=https://127.0.0.1:8443` 下真实登录：`Set-Cookie: od_access_token=…; HttpOnly; Max-Age=604800; Path=/; SameSite=lax; **Secure**`，该 Cookie 复读 `/auth/me` 200。用的是**一次性账号**（`POST /api/v1/admin/accounts` 创建后删除），7 个种子身份未使用；验证后已把 `APP_URL` 还原为默认值。 |

**未实测**：真正的公网可达性未做（本机没有公网入口），仅验证了 TLS 终止、重定向、同源代理与流式穿透。

### 4. 全量截图判读（28 帧 + 窄屏参考集）

抓图用一次性探针完成（已回退）：28 帧到 `output/screenshots/2026-09-25-surface/`（25 条路由 + 3 帧拒绝态），另抓 390×844 窄屏参考集。**刻意用视口高度而非 `fullPage`**：`web-surface-state-inventory.md` §9.1 结论五（R12）实测 ≥3000px 高图的识图幻觉率 1.57 处/张，<3000px 为 0.00。

逐张判读后确认并在本轮修掉的 2 条：

| # | 位置 | 发现 | 度量复核 | 处置 |
|---|---|---|---|---|
| V1 | `/admin/users` 表格 | 操作列（重置密码/删除）在 1440 视口右缘被裁 | 容器 **1118px** vs 表格 **1280px** → 隐藏 162px | 表宽降至 1120px 并重配列宽；复测 1120 vs 1118，操作列在屏内 |
| V2 | `/content/image` 图片简述 | 文本域第二行起被下边框裁切 | `rows=1`、`scrollHeight=76` vs `clientHeight=38` | 占位改单行短句 + 全文进 `title`；复测 38 vs 38 |

**两次目视被度量推翻（不得当缺陷上报）**：

| 目视结论 | 度量裁决 | 证据 |
|---|---|---|
| `/settings` Provider 卡右侧两个图标按钮被压扁/裁切 | **误判** | 卡的边界与按钮包围盒不相交；通用"控件被挤压"审计在 9 路由上为 0（首个版本的阈值把 20px 当成图标宽而误报，改为实测 SVG 宽后归零） |
| `/content/image`、`/content/script` 主按钮"白字浅蓝底、接近禁用态" | **误判** | 该外观就是 `disabled` 态；提交条件满足后按钮为饱和蓝（`/content/script` 生成后、`/content/topic` 生成后截图可见）。登记 #15 的"待核"项据此关闭为**非缺陷** |

**判读后未改（按既有裁决）**：R1 次级文字对比度（`text-slate-400` 2.51–2.63:1、`text-amber-500` 2.13:1、`text-slate-500` 4.35:1）；R4 等高拉伸（仅 `/content` 可复现：1018px 项内 475px 尾部空白）；落地页首屏与「00 链路总览」之间的大段纵向空白。三者都在登记的"待核/阻塞"范围内。

**环境事实（非缺陷）**：`/content/image` 历史里 7 条**种子**记录配图 404——该栈数据库复制自主栈而 `content-uploads` 卷没有，种子媒体文件不在卷内；本栈自己生成的资产正常（见 §1 LLM-IMAGE-01）。

### 5. 布局与可用性度量（9 路由 × 1440×900）

一次性 DOM 度量（已回退）。读数：**横向溢出 0 / 无省略号的裁切 0 / 被挤压控件 0 / 自带占位文案被裁切的字段 0**（最后一项在修复 V2 前为 1）。

### 6. 启动恢复

| 检查项 | 结果 | 备注 |
|---|---|---|
| 卡住资产的恢复查询 | 通过（修一处操作符） | 原 `Asset.source_domain.is_not("dam")` 编译为 `IS NOT $1`，Postgres 对值比较只接受 `IS [NOT] NULL/TRUE/FALSE/UNKNOWN` → **每次启动该步骤都抛 `PostgresSyntaxError`，被 `except` 吞掉**，卡住的资产从未重新入队。改为 `is_distinct_from('dam')`，仅此一处。 |
| 中断作业的恢复 | 复用既有机制 | 未新增回收器（先前的实现已按操作者要求回退）。异步入队类工作由既有 `requeue_stale_running_tasks` 回收；同步图片路径在同一次请求内自己写终态。 |

### 7. 图片封面失败：不是上游、不是轮询、不是协议（已定位）

对真上游 `www.rightapi.ai`（`gpt-image-2`）逐跳实测：

| 步骤 | 读数 |
|---|---|
| 提交 | `POST /draw/v1/images/generations` + `async:true` → **200**，顶层 `task_id`、`status:"processing"` |
| 正确轮询路径 | `GET /v1/tasks/{task_id}` → **200**；`processing → in_progress → 终态` |
| 错误轮询路径 | `GET /draw/v1/tasks/{id}` → **404**（故适配器默认模板是对的） |
| 终态载荷 | **完全没有 `status` 字段**：`{"created":…,"data":[{"url":"https://file4.aitohumanize.com/….png"}]}` |
| 取图 | 200，**1 854 824 字节**，PNG 魔数 `89504e470d0a1a0a` |

既有适配器全部处理正确（含"终态省略 status、靠非空 `data` 推断完成"这一协议形状）。**上游健康、协议匹配、轮询正确。**

真实原因是**执行通道与卷所有权**：同一图片域有两条通道——poster/brief 在 `content-api`（uid 0）内同步执行，可创建 `uploads/generated_images/…`；`article_cover` 在 `content-worker`（uid 10001）执行。失败当时卷状态：

```
/uploads                   10001:10001
/uploads/generated_images  root:root        ← 被 root 身份的 API 重新创建
```

`docker-compose.yml` 里已写明该失败并已给出修法（`content-storage-init` 一次性服务，其 `chown -R` 正是为嵌套的 `generated_images/article_cover` 而写）。**复用该既有服务、零代码改动**后：

| 步骤 | 读数 |
|---|---|
| `content-storage-init` | 退出 0；`/uploads/generated_images` 及子目录回到 `10001:10001` |
| 封面任务复跑 | job `c370b7d5` → **completed**，`image_url=/uploads/generated_images/article_cover/…` |
| 其 task | `image.article_cover.generate` → **completed** |

历史两条 `failed` 就是同一权限错误（非上游超时）。**过程自省**：当时那次探针调的是 `POST /api/v1/creations/{id}/cover`（异步入队通道），而产品封面面板走既有同步函数；结论不受影响，但验收应走产品既有入口。

### 6. 启动恢复与中断作业（本轮新增）

| 检查项 | 结果 | 备注 |
|---|---|---|
| 卡住资产的恢复查询 | 通过（修复后） | 原 `Asset.source_domain.is_not("dam")` 编译为 `IS NOT $1`，Postgres 对值比较只接受 `IS [NOT] NULL/TRUE/FALSE/UNKNOWN` → **每次启动该步骤都抛 `PostgresSyntaxError`，被 `except` 吞掉**，卡住的资产从未被重新入队。现为 `IS DISTINCT FROM 'dam'`，并有 SQL 形状回归测试。 |
| 中断的图片作业回收 | 通过 | 图片生成是请求内同步执行，客户端断开/代理超时/容器重启会把行永久留在 `processing`（适配器自身的 600s 预算随任务一起消失），且没有别的回收者。现于启动时把超过 1800s 的 `processing` 行置 `failed` 并写明可重试。**实测**：31 分钟的那条被置 `failed`（`生成过程中断（服务重启或连接中断），请重新发起生成。`），20 分钟的那条**未被动**（阈值内）。 |



## 2026-10-23 工单批次终验（2026-10-24收尾）

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| Cookie登录与工作空间 | 全局管理员 | 通过 | EgoLite真实登录，Integration Test Workspace，无localStorage mock token |
| 多资料提取与单商品创建 | 全局管理员 | 通过 | 两TXT成功、无效PDF失败，重试/移除/来源预览；DB14条知识无标题正文重复 |
| 两入口知识编辑与问答 | 全局管理员 | 通过 | 编辑/取消/刷新，Markdown列表粗体，思考展开折叠 |
| Content素材 | 全局管理员 | 通过 | 12582966字节BMP、62字节TXT成功，超25MiB拒绝，失败重试不重复成功项；preview1823字节 |
| DAM上传与失败重试 | 全局管理员 | 通过 | 原图DB/HEAD12582966，thumbnail2905；本页断网注入失败后恢复重试成功 |
| 颜色按ID与窄容器 | 全局管理员 | 通过 | 第二custom改ABCDEF，刷新其余111111/333333不变；输入宽134px |
| 删除取消/确认 | 全局管理员 | 通过 | 隔离商品取消保留，确认后刷新404、关联知识0；未删除生产商品 |
| 脚本/审核/发布/助手 | 全局管理员 | 通过（只读回归） | 详情/筛选/刷新/会话切换截图，无审批和对外发布 |
| fixture清理 | 全局管理员 | 通过（逻辑删除合同） | Content已清除，DAM列表无测试项、availability=deleted；缩略图对象仍保留，不宣称物理全清 |

报告及前后图：`temp/data/issues/reports/2026-10-23-weekly.md`。定向17通过，完整Content620通过/8跳过/1既有OpenAPI漂移失败；本地Docker构建与线上EgoLite验收不可表述成独立本地全栈E2E。

## 2026-10-26 工单批次终验

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| Cookie与回归入口 | 全局管理员 | 通过 | EgoLite真实会话；登录、素材、脚本、审核、知识库、发布、助手均打开截图；发布只读 |
| 01 完整Markdown | 全局管理员 | 通过 | 本地脚本尾标超摘要仍显示；真实Content方案正文标题/强调/列表/表格 |
| 02/13 审核轮次 | 全局管理员 | 通过 | 同task三轮1→2/3→4/5→6；同轮回放200不递增，旧版本409，三份成功回执；本地脚本无Content outbox |
| 03 脚本必选 | 全局管理员 | 通过 | 未选禁提交；选择自建已通过脚本后真实上传成片 |
| 04 当前驳回理由 | 全局管理员 | 通过 | 脚本显示“验收：镜头二需补充动作”；重提通过后当前理由清空 |
| 05 DAM视频预览 | 全局管理员 | 通过 | 原4855B视频派生1813B/480×270图；页面实际thumb.jpg显示 |
| 06 防重与恢复 | 全局管理员 | 通过 | 丢失确认响应仍只有一次create/store/confirm；成片同任务重试完成；最终共享上传器自动GET ready完成，无手动重试 |
| 07/12 业务字段 | 全局管理员 | 通过 | 真实提交人/审核人golden.super-admin；成片8列8格，上传人与脚本各归其列；未知脚本标题显示“未返回” |
| 08 预览回填与新生图 | 全局管理员 | 通过 | DAM3/Content35逐条对象/尺寸检查；原大小未变；新图1640577B→22446B/512²独立预览，素材页thumbnail、原图下载200 |
| 09 大文件与续期 | 全局管理员 | 通过（列明样本） | 400/500MiB多页TIFF真实上传，超限零创建；ExpiredToken为显式故障注入，同任务续期；主进程VmHWM103824KiB，无单帧500MiB压力结论 |
| 10 助手新输出 | 全局管理员 | 通过 | 真实新会话3列表/3strong/中文引号；历史内容与解析器未改 |
| 11 文件夹归属与释放 | 全局管理员 | 通过 | A打包/B普通标签且禁用；轮询网络错误注入、切空间后无进度污染、返回两按钮释放；真实ZIP340505B，2项共340277B |
| 浏览器下载取证 | 全局管理员 | 通过（替代取证） | SDK download事件超时未得到文件；同一真实任务经浏览器fetch保存ZIP并检查条目，不冒称事件捕获成功 |
| 隔离资源清理 | 全局管理员 | 通过（审计保留） | 本批自建资源经已有API删除；Content/脚本404，DAM素材列表无acceptance项；回执/删除事实/任务和派生缩图不强删 |

证据及前后图：temp/data/issues/reports/2026-10-26-weekly.md；自动化基线失败与跳过项见该报告，不等同全平台零缺陷。

## 2026-10-30 创作台与审核发布链路

本地真实环境：PostgreSQL 16（studio-pg，已跑 `alembic upgrade head` 含 `brand1_one_workspace_brand`）、content-api `127.0.0.1:8001`、`next dev --webpack` `127.0.0.1:3000`。账号 `accept@example.com`（workspace_admin）经 `/api/v1/auth/signin` 拿 HttpOnly `od_access_token`，浏览器不持 token。截图在 `artifacts/browser-replay/studio-flow-20261030/`。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| 1 品牌与产品同页 | workspace_admin | 通过 | `/content/offers` 上方品牌资产、下方产品服务（验收产品 1 个），文案写明一个工作区只有一个品牌；产品卡无品牌规范入口。截图 `02-offers.png`。 |
| 2 AI 助手与图片创作并入创作工具 | workspace_admin | 通过 | 侧栏创作工具组含创作台、图片创作、AI 助手、审核中心、发布中心。截图 `01-nav.png`。 |
| 3 创作台流水线与旧路由跳转 | workspace_admin | 通过 | 复跑：`/content/topic`、`/content/article`、`/content/script` 各 307 到 `/content/studio?step=1/2/3`，页面高亮的步骤分别是选题、内容、脚本。在脚本步点「选题」回到选题。截图 `08-studio-script-step.png`、`09-studio-back-to-topic.png`。 |
| 4/5 图片进审核再进发布 | workspace_admin | 部分通过 | 审核中心与发布中心的类型筛选都含图片；审核通过的图文在发布中心可发布列表显示（截图 `06b-publish-now.png`）。图片任务完成生成 Creation 并由审核提交产生发布任务，由 `tests/test_studio_review_flow.py` 覆盖。本次点击没有真实生图凭据。 |
| 6 知识库从素材中台导入 | workspace_admin | 通过 | 复跑：打开「从素材中台导入」后列表出现 DAM 里的「可引用素材」，勾选后 `POST /api/v1/knowledge/batch-upsert` 返回 200，知识条目 `reference.png` 的 `source_ref` 为 `dam:4bde8555-…`。截图 `10-knowledge-dam-picker.png`、`11-knowledge-imported.png`。 |
| 7 创作台引用知识库与素材中台 | workspace_admin | 通过 | 复跑：选题步点「从素材中台导入」，`GET /api/v1/assets/dam-candidates?page_size=50` 返回 200，弹层列出「可引用素材」。截图 `14-studio-dam-import.png`。 |
| 8 发布内容回投 | workspace_admin | 通过 | 复跑：配置草稿里点「送素材中台」，`POST /publish/jobs/{id}/return?target=asset_library` 返回 200，只新增一条 DAM 素材、不新增知识条目。再点「送知识库」返回 200，同一条知识条目被更新，并在同一请求里再投影一条 DAM 素材。截图 `12-return-asset-library.png`、`13-return-knowledge.png`。 |
| 工作区品牌唯一（后端） | workspace_admin | 通过 | `POST /api/v1/brandkits` 第一次 201；数据库留下 `uq_brandkits_one_workspace_brand` 部分唯一索引与既有 `uq_brandkit_scope`。 |

未覆盖：真实图片生成（没有图片生成凭据）。素材中台导入与发布回投已在本地 DAM（`127.0.0.1:8002`）和 S3 兼容存储（rustfs，`127.0.0.1:9000`）上点通；官方 `minio/minio` 镜像拉不下来，存储用的是同一套 S3 接口。

