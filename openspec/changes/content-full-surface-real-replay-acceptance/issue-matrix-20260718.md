# 2026-07-18 问题矩阵与决策项

本表只收录本轮真实回放发现的问题、证据缺口和需要产品确认的目标歧义。每一项绑定至少一个矩阵 ID；“失败”是实现或状态语义已经被真实操作证明不正确，“阻塞”是按安全边界不能继续执行，不代表业务通过。

| 编号 | 绑定矩阵 ID | 类型 | 真实复现与证据 | 影响 | 建议决策/解除条件 |
|---|---|---|---|---|---|
| ISSUE-01 | SET-01 | 私密字段泄漏 | 设置页真实读取时展示脱敏秘钥尾部，并保留固定 token-like 分享 URL 与复制按钮；见 `acceptance-run-20260718-001554.md` §设置补充。 | 普通用户可能看到不应出现的凭证/占位入口。 | 统一 DTO/DOM 私密投影；未接入协作能力只显示明确空态并移除复制动作。 |
| ISSUE-02 | SHELL-01 | 布局失败 | 390×800 真实浏览器下设置 Tab bounding box 延伸到视口外。 | 移动端设置不可完整操作。 | 修复 Tab 容器换行/滚动策略后复验桌面和移动视口。 |
| ISSUE-04 | SET-02 | 证据缺口 | 本 run 未形成可清理 API 凭证的编辑、激活、删除独立回放。 | 设置写入闭环未完成。 | 注入/使用可清理 `acceptance-` 配置，完成保存、复读、激活、删除；不记录密钥。 |
| ISSUE-05 | SET-03 | 错误语义 | 空密钥连接校验返回 400，页面直出 `Illegal header value b'Bearer '`。 | 用户看到技术异常，无法理解配置错误。 | 在 helper/UI 将空凭证、上游 4xx 和网络失败映射为业务化提示，并验证不写入。 |
| ISSUE-06 | SET-06 | 状态错写 | Feishu config 404、审批流/用户/部门 400 后仍保留可填写表单且没有明确失败提示。 | 用户可能继续提交一个未配置连接。 | 统一未配置/探针失败空态，阻断表单提交并显示解除条件。 |
| ISSUE-07 | SET-07 | 失败后成功 | channel check body `ok:false`，页面仍显示“正常启用”。 | 发布渠道 readiness 被错误地显示为可用。 | 以 body 业务结果驱动状态，check 失败必须显示失败且不改变 ready 状态。 |
| ISSUE-08 | SET-10 | 泄漏/退场边界 | 系统日志面板展示 cookie 名称、原始用户/Workspace 标识和旧 publishing-executor 路径；升级按钮无请求但仍展示宿主 SSH/pip 命令。 | 敏感信息暴露，且已停用动作仍被用户看到。 | 日志做服务端/前端投影并移除旧动作；升级按钮要么接真实检查并反馈，要么降为明确未接入态。 |
| ISSUE-09 | WORK-03 | 级联清理 | 删除 review Creation 返回成功但关联 job 残留，需额外 DELETE job；见 `evidence/20260718-review-01.md`。 | UI 删除成功不等于业务对象清理，可能遗留发布账本。 | 明确 Creation-job 生命周期；若应级联则修复后端级联，若不应级联则 UI 必须提示并提供安全清理。 |
| ISSUE-10 | OFFER-07 | API 断链 | Strategy Unit 写入成功，但 `/review-coverage`、`recommended-knowledge`、`recommended-assets` 真实 GET 404。 | 策略推荐与覆盖闭环不可用。 | 补齐运行 API 与 OpenAPI/前端 helper 的一致路径，真实 200/业务空态后复验。 |
| ISSUE-11 | BRAND-01/02/03 | 验收隔离违规 | 品牌规范读写操作了既有 BrandKit，不是 `acceptance-` disposable；虽复读成功，不能作为安全通过。 | 破坏本轮“可清理写入”审计可信度。 | 提供 BrandKit disposable fixture 或可回滚快照；禁止再次修改真实基线数据。 |
| ISSUE-12 | BRAND-04 | 上传失败 | Logo/资产上传真实返回 422。 | 主 Logo/品牌资产链路无法闭合。 | 明确上传字段/文件类型契约，验证 422 的业务文案与成功/清理路径。 |
| ISSUE-13 | KNOW-03 | 隔离与删除不一致 | 推断曾写入 18 条无 acceptance 名称知识；一条 DELETE 404 仍在列表，页面删除才清理。 | AI 推断可能写入不可追踪数据，API/UI 状态不一致。 | 推断写入必须带 run 可追踪来源；修复 DELETE 与列表一致性并复验失败/清理链。 |
| ISSUE-14 | KOL-02 | 输入校验缺口 | 匹配度输入 80 未发请求且无业务提示；改为 0.8 才 POST 201。 | 用户不知道允许范围，错误输入被静默吞掉。 | 前端/后端统一 0–1 校验并显示字段级错误。 |
| ISSUE-15 | STUDIO-01/STUDIO-02 | 错误本地化 | `extract-text` 对 `https://example.com` 返回 400，页面直出英文解析库原文。 | 业务失败不可理解，且底层实现泄漏到用户层。 | 将“页面需 JS/文本过少/服务异常”分类为稳定中文文案，保留输入并不创建对象。 |
| ISSUE-16 | STUDIO-01 | 目标不明确/上下文断链 | Studio context-preview 只携带 Offer/Strategy/Knowledge/Asset；BrandKit/Memory 未进入 preview 或生成 payload。request_user_input 已向用户询问，但在不中断窗口内未收到选择。 | 在未确认前不能把缺失当作非必需；当前按保守口径视为生成链断点。 | 默认按“必须传递”处理：补齐契约与回放；若产品确认非必需，再将矩阵备注改为范围外/边界检查。 |
| ISSUE-17 | STUDIO-01 | 重复呈现 | 新 Topic Plan 同时出现在“本次生成结果”和“选题历史”。 | 用户无法判断是否产生了两份事实。 | 明确两个区块的去重/时间窗口语义，确定唯一呈现规则后复验。 |
| ISSUE-18 | STUDIO-02 | 空态缺失 | cover suggest 200 但 `brief/tags/suggested_asset_ids` 为空，页面没有“暂无建议”空态。 | 空结果容易被理解为请求未执行或 UI 断裂。 | 为空建议建立业务空态和重试入口；不展示旧值。 |
| ISSUE-19 | STUDIO-02/STUDIO-05 | Provider 阻断 | Cover、brief、poster 真实返回 `IMAGE_PROVIDER_NOT_CONFIGURED`；当前无合法 ImageJob 可执行历史/refine/delete。 | 图片链路大部分动作无法真实验收。 | 注入真实 provider 或提供可审计、可清理的 completed/failed disposable ImageJob fixture；禁止 placeholder job。 |
| ISSUE-20 | STUDIO-03 | 失败语义 | Oransim TaskRun 因 `Unsupported Oransim platform: wechat_video` failed，页面虽未伪造完成但直出英文错误。 | 失败状态真实但用户不可理解。 | 将不支持平台映射为业务化阻断，保留 `failed`、Creation 和 TaskRun 审计事实。 |
| ISSUE-21 | STUDIO-05 | 临时上传无法闭环 | reference-upload 201 产生 supplemental/qr 临时文件；当前 API 无删除端点，移除 chip 只改页面，需卷内按 upload_id 清理。 | 失败/取消路径可能留下共享 uploads 残留。 | 增加按 upload_id 的临时引用删除/TTL 清理协议，并验证取消、失败、刷新路径。 |
| ISSUE-22 | STUDIO-05 | 状态残留 | 图片生成失败后切换 poster/brief、移除参考图，页面短暂保留旧“任务失败/二维码已加入”文案；reload 才清空。 | 当前表单状态与实际输入不一致。 | 模式切换/删除引用时清理相关状态并增加中间态复验。 |
| ISSUE-23 | PUBLISH-02 | 安全阻塞 | 无平台账号/可发布内容，配置草稿按钮 disabled；不能创建真实平台草稿或合成 `draft_saved`。 | 草稿配置表单无法在本轮安全范围内验证。 | 提供非外部写入、可清理的 disposable draft-backed job 与账号 fixture；否则保持阻塞。 |
| ISSUE-24 | PUBLISH-05/06/07 | 安全阻塞 | 当前历史 job 已是用户确认态；没有 fresh disposable draft-backed job，重复确认/改写指标/冲突快照都会改写历史。 | 无法安全验证确认幂等和 13 平台指标写入。 | 注入合法 disposable 前置事实后逐项回放；禁止修改既有真实历史。 |
| ISSUE-25 | REPORT-02/SIM-02 | 安全阻塞 | Reports 行无 Offer/有效 ROI，策略保存 disabled；仿真无 acceptance Creation，刷新评审会写真实 Creation。 | ROI 偏差沉淀和评审刷新未闭环。 | 提供带 Offer、有效 ROI 的 disposable job/Creation/Review fixture；不能借用真实内容。 |
| ISSUE-26 | ASSIST-01~04 | 证据缺口 | 当前 run 已读取 roles、threads、messages 和 candidate memories（真实 200），但未执行新线程/消息 SSE、归档删除和 memory candidate 写入清理。 | 不能按只读可达性宣称 Assistant 全量通过。 | 提供可命名/可清理的 acceptance 线程与 memory fixture，逐项保存 DOM、SSE、持久化和清理证据。 |
| ISSUE-27 | 文档基线 / STUDIO-05 | 文档冲突 | 既有手册历史段落称 image provider active/completed；本轮真实请求返回 `IMAGE_PROVIDER_NOT_CONFIGURED`。 | 读者可能误以为图片链路当前可用。 | 在手册标注历史 superseded，当前运行态以本轮记录为准；provider 恢复后再更新通过证据。 |
| ISSUE-28 | 文档基线 / 全量 | 口径冲突 | 旧手册保留不同端口、旧 API path 数量和旧自动化通过记录；本轮栈为 18001/18081，运行 OpenAPI 215 paths。 | 复播可能误用其他 worktree/旧栈。 | 在手册顶部固定本轮栈，旧段落统一加历史/已 superseded 标记，禁止用于通过判定。 |

## 2026-07-18 设置安全 change 定向回放结果

以下结果只更新本轮已执行的 `fix-content-settings-security-replay-gaps` 范围；其它 ISSUE 的历史复现、失败和阻塞不变。

| 矩阵 ID | ISSUE | 结果 | 代码/测试/真实证据 |
|---|---|---|---|
| SHELL-01 | ISSUE-02 | 通过 | 真实 390×800 浏览器点击 8 个 Tab；`scrollWidth=390`、`clientWidth=390`；`output/playwright/settings-security-replay-evidence.json` 与 `settings-security-replay-mobile.png`。 |
| SET-01 | ISSUE-01 | 通过 | LLM/协作投影仅返回安全字段，DOM 无密钥/URL token/复制动作；后端 12 passed，浏览器安全断言通过。 |
| SET-02 | ISSUE-04 | 通过 | `acceptance-settings-security-*` fixture 保存、API 复读、激活、删除，最终 ID 列表为空；`output/playwright/settings-security-replay-evidence.json`。 |
| SET-03 | ISSUE-05 | 通过 | 空凭证 POST 400，无 `Bearer` 技术错误且未创建 fixture；上游 404/保存模型目录失败语义由后端回归覆盖。 |
| SET-06 | ISSUE-06 | 通过 | 真实 `/api/v1/publish/feishu-config` 404 显示未配置/不可用；浏览器同时移除 Feishu App ID/Secret 保存表单、审批新建提交态和隐藏自审通道，只保留重新检查空态；`output/playwright/settings-security-state-evidence.json` 与 `output/playwright/settings-security-publishing-empty-after-fix.yml`。 |
| SET-07 | ISSUE-07 | 通过 | 服务层回归覆盖 body `ok=false`、上游 404、网络失败，均保持 `health.ok=false` 且不改写 `is_active`；真实 `acceptance-` Feishu probe 另以 HTTP 200/无 body 错误证明接收通路。 |
| SET-10 | ISSUE-08 | 通过 | 真实日志/版本请求 200；DOM 无 cookie key、原始标识、旧 executor/宿主命令，版本核查有请求反馈；`output/playwright/settings-security-state-evidence.json`。 |

## 总体判定

当前不是“全量业务通过”：69 个矩阵 ID 已有逐项结果，其中通过项仍受证据索引和清理审计约束；失败项包含真实断链/状态错写/隔离偏差，阻塞项包含外部账号、Provider、合法 fixture 或本轮未留独立证据。后续修复或补夹具后，应只重跑绑定 ID，不得把本表问题改写为历史通过。

## 2026-07-18 产品口径决策补充

以下决策覆盖本表中原先写作“待确认”的建议，不改变已经记录的真实复现事实：

- `ISSUE-16 / STUDIO-01`：按“分层契约”处理。原始 `openlucid-dev/app` 与当前 Content 实现均显示 BrandKit 通过独立的 `resolve_brand_voice()` 进入 Topic/Script 的生成调用，Memory 按 `surface` 进入 Script/Image prompt；它们并非全部缺失。当前真实缺口是统一 context-preview 只展示 Offer/Strategy/Knowledge/Asset，无法向用户和验收证据说明有效 BrandKit/Memory 是否已解析并注入。新 change 只补摘要、计数、解析/注入状态和各 Studio 的证据，不重写四套 prompt。
- `ISSUE-17 / STUDIO-01`：Topic Plan 是单一事实。生成结果区和选题历史不得创建或完整复制两份对象；结果区显示本次生成的主卡，历史区只复用同一 `topic_plan_id` 的历史入口/状态，刷新后仍只保留一条事实。
- `ISSUE-19 / STUDIO-02/STUDIO-05`：Provider 前置统一为 Right Codes 的 OpenAI Images-compatible 异步接口，环境变量只以占位符记录；提交路径为 `/draw/v1/images/generations`，固定 `async=true`，默认模型 `gpt-image-2` 且允许配置覆盖，结果使用站点级任务查询做有界轮询。文生图、带参考图生成和 refine 均复用现有 ImageProvider/ImageJob/Asset 链，前端不改；真实 Provider 未 ready 前仍不得用 placeholder job 判通过。
- `ISSUE-04/09/11/13/21/23/24/25/26`：允许内部 `acceptance-` disposable fixture，但必须优先通过现有 API/服务或测试工厂创建，按精确 ID 复读、记录持久化事实、失败/取消和清理结果后删除。fixture 可以验证 Content 内部状态，不得伪造外部平台 remote ID、发送事实、Provider completed 或真实用户数据。
- `PUBLISH-02/PUBLISH-05~07`：本轮真实小红书和公众号账号只做只读核查，不创建新草稿、不代人工发送、不恢复 public poll/candidate/metrics 自动链；既有历史 job 不得重写。手工发送确认和手工累计指标作为当前产品主链，使用 `user_confirmed_sent`、现有 metrics PATCH、catalog 和 ROI 门槛。
- `add-platform-draft-confirmation-metrics-loop`：保留历史实现和事实为只读兼容，但其 public observation、candidate attribution、reconciliation、24 小时自动指标抓取任务已被 2026-07-17 手工闭环 supersede，不恢复、不以其未完成项阻塞新域 change 的文档设计。
- `fix-content-dam-approval-compatibility`：DAM 真实域代码尚未上线，本轮标记 blocked；未执行的 5.1~5.3 不勾选、不伪造完成。兼容期的 Content channel-free 状态仍作为既有实现事实保留，待 DAM 上线后另开 change 验证真实回调状态机。

本补充只统一产品口径；实现完成与否仍须以各新 change 的代码、测试、真实容器、持久化复读、精确清理和浏览器证据为准。

## 2026-07-18 Feishu acceptance probe follow-up

本节绑定 `ISSUE-07/SET-07`，由 `fix-content-feishu-acceptance-probe` 完成。它补充真实 Feishu `feishu_bot` 外部环境证据，不改变 `SET-06` 的未配置/审批流边界，也不把 webhook 2xx 解释为平台草稿、发送或指标完成。

| 检查项 | 结果 | 脱敏证据 |
|---|---|---|
| acceptance seed 幂等 | 通过 | 连续执行两次 `seed` 只保留固定 channel ID `f3a5c8e1-0718-4c00-8000-000000000007` 的 1 行；名称为 `acceptance-feishu-probe`，无 PublishingJob/TaskRun。 |
| 数据库密文复读 | 通过 | PostgreSQL 只复读 `enc:v1:` 密文前缀，不输出 URL；`status` 仅返回 `endpoint_encrypted=true/endpoint_configured=true/workspace_configured=true`，不返回原始 Workspace ID。 |
| 现有 health check + 发送通路 | 通过 | 复用 `PublishingService.check_channel_health` 与 `FeishuBotAdapter`；消息标题/正文均为 `acceptance-` 前缀，Feishu HTTP `200`、body 无错误，未创建 job/TaskRun/remote ID。 |
| 精确清理 | 通过 | `status → cleanup → status` 后固定 channel 行数为 `0`；未执行或声称执行真实群消息删除。 |
| Oransim / 容器环境 | 已解除路径阻塞，重建仍单独记录 | 真实源码为 `C:\Users\24965\Desktop\oransim`；当前 worktree API/frontend/Nginx 使用源码挂载并已 restart，API 另挂载当前 worktree `scripts/` 只读目录；Oransim 容器没有源码挂载，由该真实目录作为 Compose build context 构建。本次未执行全量 `--build`，保留现有健康 Oransim 镜像事实。 |
| 数据库测试基线 | 已区分 | 本机默认 `postgresql+psycopg2` 在 async 测试收集阶段明确失败；设置/Feishu/fixture 窄测显式使用 `sqlite+aiosqlite`，本轮 `33 passed, 2 skipped`；Docker API 运行环境为 `postgresql+asyncpg`。 |

本次真实 Feishu 探针只证明 acceptance webhook 的接收链路和 `SET-07` 的环境前置已具备；其他失败/阻塞矩阵 ID 不因本 probe 改写。证据不包含 webhook URL、secret、cookie、用户/Workspace 原始标识或 raw response。

## Feishu change final regression boundary

`fix-content-feishu-acceptance-probe` 的受影响验证已完成；本轮真实 seed/probe/cleanup 证据见 `output/playwright/feishu-acceptance-probe-evidence.json`。全量回归仍需以本次重新执行的后端/前端/浏览器结果为准；历史浏览器失败（KB-QA 登录 setup 超时、Oransim script history 缺少已完成预测）不改写为 Feishu/SET-07 缺口，也不作为本 change 的通过证据。

## `fix-content-publish-acceptance-fixture-gaps` traceability

以下映射把已证实的安全阻塞/证据缺口绑定到实现型 change；它们不再按“未确认点击”处理，也不改写原始真实复现。

| Issue | Matrix ID | OpenSpec task | 实现/验证关注点 |
|---|---|---|---|
| ISSUE-23 | PUBLISH-02 | 2.1/2.2/3.1/6.2 | 只建立无外部写入的 `acceptance-` draft-backed Content fixture；无账号/无合法草稿时稳定阻断，不伪造平台草稿。 |
| ISSUE-24 | PUBLISH-05/06/07 | 2.1/2.2/2.4/3.2/3.3/6.2 | 验证 `user_confirmed_sent` actor/time/幂等、保留底层 local draft、catalog metrics PATCH、单调 snapshot、零/未知成本非 ROI；禁止改写历史 job。 |
| ISSUE-25 | REPORT-02/SIM-02 | 2.1/2.2/4.1/4.2/6.2 | 建立带真实 Offer 关系的 disposable Creation/job/Review；报告只消费本 fixture，仿真 review 刷新/读回/清理不影响真实 Offer。 |
| ISSUE-26 | ASSIST-01~04 | 2.1/2.2/2.4/4.3/6.2 | 命名 Thread/Message/Memory candidate 的 SSE、刷新、归档/删除、accept/reject 和 actor/time 证据独立可清理。 |

本 change 共用既有 `PublishingJob`、`Creation`、`TaskRun`、metrics PATCH、catalog、SWR、Assistant SSE 与证据抽屉；不新增第二套账本、生产 fixture endpoint、public poll、candidate attribution、reconciliation 或自动 metrics scraping。真实小红书/公众号 Profile 只读，任何外部连接失败保持 blocker。

## `fix-content-workshop-studio-replay-gaps` traceability

以下映射是实现型 change 的工作边界，不把矩阵中的失败重新解释为“仅未确认”。

| Issue | Matrix ID | OpenSpec task | 实现/验证关注点 |
|---|---|---|---|
| ISSUE-09 | WORK-03 | 2.1/2.2/6.3 | Creation 删除与 publishing job 生命周期一致，删除后 API/持久化复读无 orphan。 |
| ISSUE-10 | OFFER-07 | 2.1/2.2/6.3 | Strategy recommendation declared paths 与 runtime/OpenAPI/frontend helper 一致。 |
| ISSUE-12 | BRAND-04 | 2.1/2.2/6.3 | BrandKit 上传字段契约、业务错误与 acceptance fixture 清理。 |
| ISSUE-13 | KNOW-03 | 2.1/2.2/6.3 | Knowledge list/detail/delete 一致，并追踪推断来源。 |
| ISSUE-14 | KOL-02 | 2.1/2.2/6.3 | 匹配度统一 0–1 校验，非法输入字段级提示且不发请求。 |
| ISSUE-15 | STUDIO-01/STUDIO-02 | 2.3/3.4/6.3 | extract-text/parser 错误业务化，保留输入和真实失败状态。 |
| ISSUE-16 | STUDIO-01 | 3.1/3.2/6.3 | 只补分层 context-preview 摘要、计数、resolved/injected 状态；不复制四套 BrandKit/Memory 生成能力。 |
| ISSUE-17 | STUDIO-01 | 3.3/6.3 | 结果/历史按同一 `topic_plan_id` 合并，一个 canonical full presentation。 |
| ISSUE-18 | STUDIO-02 | 3.4/6.3 | Cover suggestion 空态、重试与 mode/stale reference 清理。 |
| ISSUE-19 | STUDIO-02/STUDIO-05 | 4.1/4.2/4.3/4.4/5.2/6.2 | Right Codes async adapter、模型覆盖、有界轮询、URL/base64 与 Provider readiness 阻塞。 |
| ISSUE-20 | STUDIO-03 | 2.3/6.3 | Unsupported Oransim 保持 Creation/TaskRun failed，UI 不直出英文异常。 |
| ISSUE-21 | STUDIO-05 | 5.1/5.3/5.4 | `supplemental`/`qr` 精确 upload_id 删除或 TTL，保护永久 Asset。 |
| ISSUE-22 | STUDIO-05 | 3.4/5.1/6.3 | 失败后模式切换、移除参考图、刷新清理状态残留。 |
| ISSUE-27/28 | 文档基线/STUDIO-05/全量 | 1.1/1.2/6.1/6.3 | 统一当前端口、运行态、Provider 阻塞和 superseded 历史，不改写历史事实。 |

`ISSUE-16` 的验收断言固定为“层是否可安全观察、是否按适用 surface 注入”，不是“Topic/Article/Script/Image 都必须各自拥有 BrandKit 与 Memory”。

## 2026-07-18 第二轮全量 Content 新增问题

以下问题是在三个分 change 定向矩阵完成后，由第二轮全量回归新发现。它们不倒填修改第一轮复现，也不推翻不相关的定向通过项。

| 编号 | 绑定矩阵 ID | 类型 | 真实复现与证据 | 影响 | 建议决策/解除条件 |
|---|---|---|---|---|---|
| ISSUE-29 | OFFER-06 | 真实实现失败 | Offer 素材 Tab 先通过真实 `POST /api/v1/assets/copy` 创建 disposable 文案 Asset；随后 `GET /api/v1/assets/search` 返回 500。API 堆栈为 `cannot call jsonb_each on a non-object`，`asset_repo.search` 对混合 `tags_json` 直接使用 `jsonb_each`。Playwright 失败目录为 `frontend/test-results/content-partial-capability-0c5df-copy-asset-from-real-clicks-chromium/`；临时 Asset 已在 finally 精确删除。 | 历史或新数据只要 tags 不是 object，Offer 素材搜索就会整体失败。 | 在 PostgreSQL 路径兼容 object/array/null/历史异常 tags；补真实 PostgreSQL 契约测试，并重跑创建→搜索→slices→删除→404。 |
| ISSUE-30 | KOL-02 | UI/持久化复读失败 | 合法 fit score `0.82` 的 KOL profile 与 relation POST 均成功；提交后合作名单仍显示 0 条，达人名称不可见。失败截图为 `frontend/test-results/content-partial-capability-7fea5-e-relation-from-real-clicks-chromium/test-failed-1.png`；finally 已删除本次 relation/profile。 | 定向回放只覆盖非法 `80` 不发请求，合法创建后的 SWR/API/DOM 闭环未被证明。 | 修复/等待 relation mutate 与 Workspace 查询一致性；验证 POST→列表 API→DOM→刷新→DELETE→404。 |
| ISSUE-31 | ASSIST-02 / SET-04 | 跨域运行时稳定性 | 重复 KB-QA SSE 回放后，API 日志出现 asyncpg `connection is closed` 与连接终止异常，后续 `/api/v1/settings/llm/scenes` 返回 500；API restart 后 Settings 窄回放恢复。 | 用户取消/断开流式请求可能污染连接池，并让不相关 Settings 请求失败。 | 验证 SSE cancel/finish 的 session rollback/close 与 pool invalidation/pre-ping；增加“取消流→普通 GET 仍 200”集成测试，再重跑 ASSIST-02/SET-04。 |
| ISSUE-32 | KOL-02 / cleanup | 清理失败 | 第二轮数据库严格前缀审计发现一条 `acceptance-workshop-studio-20260718-*` KOL profile，创建时间属于 Workshop/Studio 定向回放；relation 为 0。本轮文档审计未删除。 | `acceptance-` fixture 零残留承诺不成立，Workshop change 不能 archive。 | 由后续修复回放按精确 ID 删除并复读 404/计数 0；同时让 fixture owner 在成功、失败、超时分支都清理 profile。 |

第二轮另有非 CRITICAL 边界：`SHELL-03` 因 Feedback sink `enabled=false` 阻塞；Settings 的 Oransim `Mock` 是显式模式而非失败 fallback，是否允许生产可见仍待产品决策；真实平台账号与 DAM 保持既有 blocker。

## 2026-07-18 `fix-content-publish-acceptance-fixture-gaps` 定向回放结果

本节只更新本 change 绑定的安全阻塞/证据缺口，不改写初始真实复现。当前栈使用真实 cookie 和单一 `acceptance-20260718-publish-assistant-replay` Content-only fixture；完整脱敏证据见 `openspec/changes/fix-content-publish-acceptance-fixture-gaps/evidence/acceptance-replay-20260718.md`。

| 矩阵 ID | ISSUE | 当前结果 | 证据摘要 |
|---|---|---|---|
| `PUBLISH-02` | ISSUE-23 | 通过（安全阻断） | 无可用 verified 账号时发布中心显示稳定阻断；未创建平台草稿/remote ID。真实平台外部核验仍 blocker。 |
| `PUBLISH-05/06/07` | ISSUE-24 | 通过 | `user_confirmed_sent` 两次 `200` 且确认时间幂等；metrics PATCH/GET `200`，刷新 DOM 显示手工累计表现，清理后目标 GET `404`。 |
| `REPORT-02` | ISSUE-25 | 通过 | fixture 报告显示有效 ROI；后端回放覆盖零成本非 ROI和空态；删除后无目标记录。 |
| `SIM-02` | ISSUE-25 | 通过 | 仅刷新 fixture Creation/Offer，verdict 持久化并在页面刷新后可见；真实 Offer 基线未改变。 |
| `ASSIST-01~04` | ISSUE-26 | 通过 | SSE、刷新复读、归档、删除、Memory accept/reject 和 actor/time 审计均闭合；删除后 thread/message/memory GET `404`。 |

真实小红书/公众号 Profile 只做列表/详情 GET；账号状态为 expired/unverified，当前 Content 没有安全的已发送/统计只读面，因此该外部前置继续保持 blocker。禁止动作审计未发现本 change 发出 create-draft、direct/freepublish/broadcast、public-poll、candidate attribution、reconciliation 或 metrics-scrape 命令。前端全量 lint 的既有 DAM `no-explicit-any` 错误不归因于本 change，DAM 代码不在本 change 范围内。

## 2026-07-18 `fix-content-workshop-studio-replay-gaps` continuation

本节只追加当前修复结果，不覆盖上文原始失败事实。完整逐项说明见 `docs/playbook/browser-click-acceptance.md` 的同名 targeted replay 表。

| 矩阵 ID | ISSUE | 当前结果 | 证据摘要 |
|---|---|---|---|
| `STUDIO-01` | ISSUE-16/17 | 通过 | 成功态分层摘要 DOM 可见且无 raw prompt；一个 disposable Topic 使用唯一 `topic_plan_id`，刷新后单一 canonical 呈现，删除后缺失复读。 |
| `STUDIO-02` | ISSUE-18 | 通过 | disposable Creation 真实生成/GET；cover 空响应清 stale brief、显示 retry，删除后缺失复读。 |
| `STUDIO-05` | ISSUE-19/21/22/27/28 | 阻塞 | 官方站点级 `/v1/tasks/{task_id}` 契约已修；历史真实 `gpt-image-2` 30 次 bounded polling timeout，当前 runtime key presence 仍 `UNSET`，未伪造 completed。supplemental/qr API 与 CDP `setFiles` UI 已完成精确 upload_id 删除、状态清理和文件 404 复读，永久 Asset 误删被 400 拒绝；chip 截图仍超时，Provider 前置继续阻塞。 |
| `WORK-03` | ISSUE-09 | 通过 | `acceptance-workshop-codex-20260718` Creation/job 先 GET `200`，DELETE Creation `204` 后两者均 `404`；持久化复读无 Creation/job residual，factory 精确清理 `residual_ids={}` 且无关基线不变。 |
| `OFFER-07` | ISSUE-10 | 通过 | disposable Strategy Unit POST `201`；详情与三个 recommendation/coverage GET 均 `200`，推荐为空时 `total=0`；DELETE `204` 后 no-store GET `404`，factory 精确清理 `residual_ids={}`。 |
| `KNOW-03` | ISSUE-13 | 通过 | acceptance Knowledge POST `201`；detail/list `200` 且精确 ID 出现一次；DELETE `204` 后 detail `404`、list 精确 ID 为 0，未改写既有知识。 |
| `KOL-02` | ISSUE-14 | 通过 | 浏览器输入 `80` 显示字段级 0–1 业务错误、`aria-invalid=true`，fetch/XHR method+URL 记录为空；未发请求、未创建 relation。 |
| `BRAND-01~04` | ISSUE-11/12 | 通过 | acceptance Offer/BrandKit、颜色、字体、PNG Asset、Logo link 均通过公开 API 创建与复读；详情 DOM 图片真实加载；逆序精确清理均 `204`，Asset/BrandKit/Offer 复读 `404`，未改写既有 BrandKit。 |
| `STUDIO-03/STUDIO-04` | ISSUE-20 | 通过 | `acceptance-workshop-script-*` 经真实 batch API 创建 Script/TaskRun；worker 将 unsupported prediction 保持 `failed`，Creation GET 与刷新 DOM 复读一致并显示中文业务说明。真实浏览器完成 section PATCH、B-roll suggestion、rating 和 DELETE；清理后 Offer/Creation/TaskRun 均为 0。证据为 `output/playwright/workshop-studio-oransim-localized.png`、`workshop-studio-advanced-script.png` 与 `workshop-studio-blocker-evidence.json`。 |

## 2026-07-19 final regression 裁决

本节只使用 2026-07-19 当前源码重建后的请求、PostgreSQL 持久化、浏览器和清理结果；上文 2026-07-18 记录仅作历史复现，不计本轮通过证据。

| 编号 | 绑定矩阵 ID | 当前结果 | 本轮事实 | 解除条件/后续动作 |
|---|---|---|---|---|
| ISSUE-29 | OFFER-06 | 已关闭 | fresh `acceptance-asset-copy-*` 真实 copy、混合 tags 搜索、slice、删除及刷新复读通过；本轮浏览器 1/1。 | 无；保留 PostgreSQL 回归。 |
| ISSUE-30 | KOL-02 | 已关闭 | fresh profile/relation POST 后 API、DOM 与刷新一致，finally 精确删除；本轮浏览器 1/1。 | 无；保留合法 0–1 relation 回归。 |
| ISSUE-31 | ASSIST-02 / SET-04 | 已关闭 | fresh Assistant fixture 先完整 SSE 并持久化/刷新，再取消第二条 SSE；随后清 cookie、真实 signin、`GET /api/v1/settings/llm/scenes` 200。factory 清理残留类型 0、无关基线不变。 | 无；`fix-content-publish-acceptance-fixture-gaps` task 6.4 已完成。 |
| ISSUE-32 | KOL-02 / cleanup | 已关闭 | 严格前缀复读 `kol_profiles=0`、`workspace_kol_relations=0`；历史残留已不在当前数据库。 | 无；继续保持 exact-ID finally。 |
| ISSUE-33 | SHELL-04（390×800） | 新增失败 | 真实 cookie、390×800 下企业资产 9 个入口均可点击；切换“创作工具”后，侧栏“选题工坊”链接持续被父级滚动容器/分组按钮拦截 pointer events，两次各等待 20 秒失败。桌面 13 入口仍通过；未使用 force click。 | 建议新建独立 change 修复移动侧栏分组切换/层叠命中并重跑 13 路由；本轮不自动创建。 |

外部阻塞保持：`SET-09/PUBLISH-02` 缺真实已验证平台账号与安全只读 sent/statistics 前置；`STUDIO-02/STUDIO-05` 缺真实图片 Provider；`SHELL-03` Feedback sink `enabled=false`；DAM `/health` 从 API 容器只读探针为 `ConnectError`。`fix-content-dam-approval-compatibility` 继续 blocked，`add-platform-draft-confirmation-metrics-loop` 继续 superseded/blocked。

## 2026-07-19 Provider 注入后最终续播

本节替代上段中 `ISSUE-33` 和图片 Provider 的旧状态；旧记录只保留为复现历史。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-33 | SHELL-04 | 已关闭 | 移动验收原先用 DOM `count()` 判断折叠链接，隐藏链接仍挂载，导致脚本跳过“创作工具”按钮并点击 `pointer-events-none` 容器。改为可见性/可交互性判断后，桌面和 390×800 各 1/1，移动 13 个入口普通点击全部可达、无横向溢出；未使用 `force`，未修改 Dashboard 产品代码。 | `fix-content-mobile-sidebar-route-reachability`；验收脚本缺陷，具备 verify 条件。 |
| ISSUE-34 | BRAND-05 | 新增失败 | fresh `acceptance-brand-knowledge-*` Offer/BrandKit/Knowledge 在浏览器完成初始 GET 与无效文件 400，BrandKit 未变更；有效 TXT 三次当前进程回放均在 180 秒内无 HTTP response。相同 `brandkit_extract` adapter 的隔离只读调用 14.8 秒成功，API health 全程 200，因此不是 Provider 未配置，也不能写成阻塞或通过。每次 finally 均按精确 ID 删除，最新 Offer/BrandKit/Knowledge 复读 404。 | `fix-content-workshop-studio-replay-gaps` 记录失败；用户决定建议后续新建“品牌语气异步 job + 轮询”独立 change，本轮不自动创建。 |
| ISSUE-35 | STUDIO-02 | 新增失败 | Right Codes runtime key/base/model 已注入，`gpt-image-2`、`30×2s` 生效。Article cover 在授权上限 4 次提交内均进入真实 `/cover` 请求但没有形成 HTTP 终态或可复读 ImageJob/Asset；最后一次 Creation/Offer 由公开 DELETE 精确清理并复读 404。 | `fix-content-workshop-studio-replay-gaps`；需要新方案前不得第 5 次提交。 |
| ISSUE-19 | STUDIO-05 | 已关闭 | 真实 brief 请求 201，ImageJob `completed`、Asset GET 200，普通 DTO 不含 Provider task/credential；浏览器历史/预览可见。refine 真实返回 504，作为有界失败分支保留；主 job、Asset、Offer 均公开 DELETE 后复读 404。 | `fix-content-workshop-studio-replay-gaps`；不再以 Provider 未 ready 阻塞。 |
| KNOW-04 | KNOW-04 | 通过 | fresh Offer/Knowledge：非流式 QA 200 且精确引用；浏览器 SSE 200、引用与刷新复读一致；Knowledge/Offer 精确删除后均 404。 | `fix-content-workshop-studio-replay-gaps`。 |

当前总裁决为 `64 通过 / 2 失败 / 3 阻塞`。阻塞只保留用户已确认的 `SHELL-03`、`SET-09`、`PUBLISH-02`；DAM change 仍是外部 change blocker，不伪造为矩阵通过条件。

## 2026-07-19 异步品牌语气与 KNOW-04 引用续播

本节替代上段 ISSUE-34 与 KNOW-04 的裁决；STUDIO-02 的四次既有上限不被重置。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-34 | BRAND-05 | 已关闭 | 用户授权后仅提交一个 fresh 异步 job：无效文件稳定失败且 BrandKit 未变；有效文件 202，同一 job `completed`，浏览器审阅后显式保存，API 与刷新复读一致。Offer/BrandKit/Knowledge 均精确删除并复读 404，关联 TaskRun 计数为 0。 | `add-async-brand-voice-suggestion-job`；10/10 tasks，scoped verify 无 CRITICAL。 |
| ISSUE-36 | KNOW-04 | 已关闭 | 当前组合回放发现模型把唯一知识正文作为引用但省略末尾标点，exact-only resolver 因此未绑定 ID。修复仅规范空白、包裹引号和末尾标点，且只接受唯一 server-owned 值；近似内容仍不绑定。独立 JSON/SSE 回放精确引用、刷新复读通过，Knowledge/Offer 删除后均 404。 | 回归归属 `fix-content-workshop-studio-replay-gaps`；未新增 change。 |
| ISSUE-35 | STUDIO-02 | 仍失败 | 既有 4 次真实 Provider 提交均无 HTTP 终态；本续播未发第 5 次。 | `fix-article-cover-async-image-job-execution` 已有 artifacts/部分代码，但真实提交需另行授权。 |

当前总裁决为 `65 通过 / 1 失败 / 3 阻塞`。阻塞仍只保留 `SHELL-03`、`SET-09`、`PUBLISH-02`；DAM change 继续 blocked，旧自动链继续 superseded/blocked。

## 2026-07-19 Article cover 异步 apply 门禁

本节更新 ISSUE-35 的实现进度，不替代其当前失败裁决，也不重置既有四次 Provider 提交上限。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-35 | STUDIO-02 | 仍失败 | 异步实现已完成本地与 source-mounted 容器门禁：POST 返回持久化 pending ImageJob，单一 TaskRun 执行同一 job，whole-operation deadline 保留最多 30 次 Provider poll；前端先显示 pending/processing，再按 exact ID 轮询，刷新通过 Creation 发现同一 job 后恢复观察且不自动重提。尚未新增真实 Provider 请求，因此不能判通过。 | `fix-article-cover-async-image-job-execution` 8/10；解除条件是用户授权最多两次新的真实提交后，完成真实终态、刷新复读、失败/幂等和公开 DELETE 精确清理。 |

当前总裁决保持 `65 通过 / 1 失败 / 3 阻塞`。

## 2026-07-19 Article cover 授权终局回放

本节替代上文 `ISSUE-35` 的失败裁决。用户明确授权异步修复后最多两次新 Provider 提交；本轮恰好使用两次，不再提交第三次。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-35 | STUDIO-02 | 已关闭 | 第一次提交真实返回 `202`，同一 ImageJob 在 `30×2s` 有界轮询后成为 `failed/retryable`，失败码为 `RIGHT_CODES_TIMEOUT`，无 Asset；页面显示稳定“封面生成未完成”业务态。修正验收脚本过窄的失败文案正则并确认 Offer/Creation/ImageJob/TaskRun 均清理为 0 后，第二次提交真实返回 `202`，同一 ImageJob `completed`、Asset GET `200`，浏览器刷新复读封面成功。最终 Offer `86ab3c43-6221-4a1f-8fba-f051657a9123`、Creation `5e23293e-6f5c-4505-a63d-cb0865a7ec95`、ImageJob `34257538-823c-4b01-8a9e-59956d76c302`、Asset `9d79e1db-7d45-40cf-ab74-f30afd6168c9` 均经公开 DELETE 清理；数据库缺失复读 Offer/Creation/ImageJob/Asset/TaskRun 全为 0。 | `fix-article-cover-async-image-job-execution`；10/10 tasks，当前 scoped verify 无 CRITICAL。 |

当前全量矩阵裁决为 `66 通过 / 0 失败 / 3 阻塞`。阻塞严格保留用户确认的 `SHELL-03`、`SET-09`、`PUBLISH-02`；`fix-content-dam-approval-compatibility` 在真实 DAM 上线前继续 blocked，`add-platform-draft-confirmation-metrics-loop` 继续 superseded/blocked。

## 2026-07-20 AI Provider 独立能力续播

本节新增三个稳定 ID 的当前裁决，并替代任何仅凭配置存在、普通文本 SSE 或历史截图作出的旧判断。回放使用当前 Nginx `18081`、真实登录会话和 `acceptance-ai-surfaces-1784517184291` disposable fixture；未创建平台草稿或修改平台历史。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-37 | ASSET-AI-01 | 已关闭 | 公共 Asset DELETE 原先未处理无外键的 `asset.parse` TaskRun，真实回放曾留下精确任务残留。最小修复先按 `task_type/entity_type/entity_id` 删除同一 Asset 的 TaskRun，再删除 Asset；定向服务回归 2/2。当前图片 Asset `7da7b784-43f4-43f2-8767-99d63b15adb8` 完成真实视觉打标，DB 为 `done / confidence 0.93 / tags nonempty`、TaskRun `completed/1`，浏览器刷新可见标签。重新识别注入无效模型后真实成为 `failed`，旧标签和 confidence 均清空；Asset/Offer 公开 DELETE 后 API 404、DB Asset/TaskRun 为 0、文件不存在。 | `fix-content-workshop-studio-replay-gaps`；保留 exact Asset TaskRun cleanup 回归。 |
| 无新增 ISSUE | AI-SCENE-01 | 通过 | 浏览器在设置页分别保存 `assistant/text_llm` 与 `asset_tagging/vision_llm`，PUT 均 200 并 API 复读。Assistant 实际调用日志匹配所选 scene/provider/model；回放结束后原 assistant/asset_tagging 配置均恢复并复读一致。 | `content-full-surface-real-replay-acceptance`；不记录 key/base URL。 |
| 无新增 ISSUE | ASSIST-05 | 通过 | fresh Offer `580a6631-5362-4294-9451-fb9ae3ef0e4f`、Knowledge `2ada624e-eb9f-42f0-bd1c-09a6d8387bb8` 与线程 `30b30ee2-352d-487c-a060-60381d30989e` 触发真实 SSE；`get_offer_context_summary`、`list_assistant_memories`、`search_knowledge` 均有 tool start/end，DB 持久化 `assistant=1/tool=3/user=1`，答案引用专属“三十七摄氏度”事实并可刷新复读。无效模型失败分支产生 SSE error、无 answer_done、无假 Assistant 消息。两线程、消息、Knowledge、Offer 删除后 API 404 且 DB 为 0。 | `content-full-surface-real-replay-acceptance`；保留真实工具调用与失败不产假答案回归。 |

加入三个新增稳定 ID 后，当前全量矩阵为 `69 通过 / 0 失败 / 3 阻塞`（共 72 ID）。阻塞仍仅为 `SHELL-03`、`SET-09`、`PUBLISH-02`；DAM change 的外部 blocker 与 superseded 自动链不计入这三个新增 ID。

## 2026-07-20 未覆盖面扩展重审计

本节替代上文 72 ID 的最终统计口径。矩阵现扩展为 80 ID；旧 `KOL-01` 只保留单次档案 CRUD，分页/筛选与重复提交分别拆为 `KOL-03/04`，不得再以单次 CRUD 结果覆盖两个失败。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-38 | KOL-03 | 失败 | 真实 cookie + 当前栈建立 20 active/1 inactive。`active_only=false&page=1&page_size=10` 返回 total 21，页面先对当前页本地过滤后显示 0 行与“暂无符合条件”，却显示 3 页；第 2 页才出现唯一 inactive。刷新复现一致。23 个成功创建 ID 最终均公开 DELETE 204/GET 404，PostgreSQL 前缀计数 0。 | 丰富 `fix-content-workshop-studio-replay-gaps`；修复前保持 CRITICAL。 |
| ISSUE-39 | KOL-04 | 失败 | 新增档案 Modal 普通快速双击保存发出两个相同 POST：首个 201 并关闭 Modal，第二个因 `uq_kol_profiles_platform_handle` 返回未处理 500；DB/API 仅一条，但用户看不到第二次失败。精确 ID 已 DELETE 204/GET 404。 | 丰富 `fix-content-workshop-studio-replay-gaps`；需要提交锁和稳定 409/业务错误。 |
| 无新增 ISSUE | PAGING-01 | 待执行 | 已建立矩阵、spec 与任务；尚未对七类列表建立 21+ disposable 多页、筛选、刷新、末页删除证据。 | 不计通过/失败/阻塞；完成 task 10.3 后裁决。 |
| 无新增 ISSUE | CONCUR-01 | 待执行 | KOL 已证明一个真实并发缺口，但尚不能外推到 Offer/Knowledge/BrandKit/Review/Assistant/Studio/Publish/Report/Simulation。 | 不计三态；完成 task 10.4 后裁决。 |
| 无新增 ISSUE | RBAC-01 | 待执行 | 原通过项主要使用 acceptance-admin；普通操作员/内容管理员/超级管理员同路由 UI/API/Workspace 组合没有当前独立证据。 | 不把管理员通过外推；完成 task 10.5 后裁决。 |
| 无新增 ISSUE | HIST-01 | 待执行 | ISSUE-29 只覆盖 Asset 混合 `tags_json`；其他 JSON scalar/null、孤儿、缺字段、过期状态与旧枚举没有系统回放。 | 不改写真实历史；完成 task 10.6 后裁决。 |
| 无新增 ISSUE | MOBILE-02 | 待执行 | 现有 390×800 当前证据覆盖 Shell、Settings、Publish 刷新；未覆盖六类主业务长表单/Modal/Drawer/Pager 完整写入。 | 完成 task 10.7 后裁决。 |

## 2026-07-20 KOL 实现修复 supersession

本节只 supersede `ISSUE-38/39` 的实现失败，不改变其他 78 个 ID 的既有裁决或待执行状态。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-38 | KOL-03 | 通过 | `activity` 三态在服务端 count/分页前过滤；21 active + 1 inactive 的 API/PostgreSQL/真实 cookie 浏览器结果均为 inactive total=1、第一页 1 行、1 页。22 个 profile 全部 DELETE 204/GET 404/DB 0。 | `fix-content-workshop-studio-replay-gaps` task 10.1~10.5 完成；旧失败保留为历史，不再是当前 CRITICAL。 |
| ISSUE-39 | KOL-04 | 通过 | Modal 普通 dblclick 只产生一个 POST 201/一个对象；重复唯一业务键为 409，Modal 不关闭并显示中文业务错误。并发与中文错误 fixture 均精确清理。 | 同一 owning change 已完成；跨页面 `CONCUR-01` 继续待执行。 |
| 无新增 ISSUE | PAGING-01 | 待执行 | KOL 多页/筛选子路径通过；其他六类列表未完成。 | 不计整项通过。 |
| 无新增 ISSUE | CONCUR-01 | 待执行 | KOL profile/relation 代码与回归子路径通过；其他写面/慢链未完成。 | 不计整项通过。 |
| 无新增 ISSUE | BROWSER-01 | 待执行 | `frontend/tests/playwright.config.ts` 当前只配置 Chromium；Firefox/WebKit 没有真实 cookie/写入/上传/SSE 证据。 | 完成 task 10.8 后裁决。 |

当前已裁决 74 ID：`69 通过 / 2 失败 / 3 阻塞`；另有 6 ID 待执行。原 69 个通过项进入证据新鲜度重审计，任何只剩代码存在、静态测试或旧截图的条目必须降级，不得为了保持旧通过率沿用。

## 2026-07-20 待执行项裁决 supersession

本节 supersede 上文“6 待执行”口径。当前 80 ID 为 `72 通过 / 3 失败 / 5 阻塞`。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-40 | PAGING-01 / BROWSER-01 | 失败 | Chromium/Firefox/WebKit 各用 11 个 fresh KOL 进入第 2 页，删除唯一行后 total=10，但 UI 均保留 page=2 并显示“第 2 / 1 页”。对象 DELETE 204/GET 404，最终前缀 0。 | 建议新建 `fix-content-list-pagination-boundaries`；本轮不自动创建。 |
| ISSUE-41 | PAGING-01 | 失败 | Knowledge API total=9、固定第一页 rows=8；页面只对 8 行本地搜索，精确搜索第 9 条显示“暂无匹配知识”。10 个 fresh ID 全部 DELETE 204/GET 404。 | 同一分页 change；服务端筛选并提供 Pager/合法页回退。 |
| ISSUE-42 | PAGING-01 | 失败 | 101 个 internal disposable Publish job 的 API 为 page1=100/page2=1，页面固定 page=1/page_size=100 且没有 Pager；所有 job/creation 精确清理。 | 同一分页 change；不得触碰真实平台历史或草稿。 |
| ISSUE-43 | CONCUR-01 / BROWSER-01 | 失败 | KOL、Knowledge、Assistant 普通双击均最多一个请求，但三浏览器 Assistant 均无 SSE cancel 控件，无法验证/控制 stale response。 | 建议新建 `add-content-stream-cancel-and-stale-response-guards`；本轮不自动创建。 |
| 无新增 ISSUE | RBAC-01 | 通过 | 四 cookie 与 Workspace 隔离状态码闭合；member/content-admin 角色由 `is_admin`、global-admin 由 allowlist 区分。 | 保留 WARNING：公开角色投影仍只有二值 `is_admin`。 |
| 无新增 ISSUE | HIST-01 | 阻塞 | object/null 可公开构造并清理；array/scalar 422，现库无合法异常样本。 | 增加公开 acceptance legacy-shape factory 后重放；禁止直接 SQL 造通过。 |
| 无新增 ISSUE | MOBILE-02 | 阻塞 | 六路由无横向溢出，KOL Modal 完整提交/错误/清理闭合；其余五类长表单未闭合。 | 丰富现有 acceptance change；无产品通过外推。 |

原 69 个通过 ID 的本轮重审计获得 `151 passed` 静态/契约映射、typecheck、OpenAPI 218/276 无名称漂移及本轮真实子集。它们保持既有裁决，但只有本轮实际回放的 ID 可表述为“本轮真实通过”。

## 2026-07-21 ISSUE-40~43、HIST-01、MOBILE-02 收口 supersession

本节替代上表对 `ISSUE-40~43` 的失败与 `HIST-01/MOBILE-02` 的阻塞裁决。当前 80 ID 为 `77 通过 / 0 失败 / 3 阻塞`；三项阻塞仅为 `SHELL-03`、`SET-09`、`PUBLISH-02`。

| 编号 | 绑定矩阵 ID | 当前结果 | 当前真实事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-40 | PAGING-01 / BROWSER-01 | 已关闭 | fresh Chromium/Firefox/WebKit 各建立 11 个 KOL，第 2 页删除唯一行后均回退为“共 10 条，第 1 / 1 页”；三组剩余精确 ID 均 DELETE 204/GET 404。 | `content-full-surface-real-replay-acceptance`；保留合法页钳制回归。 |
| ISSUE-41 | PAGING-01 | 已关闭 | run `acceptance-knowledge-paging-1784574515358` 建立 10 个 Knowledge；服务端 `q`/`knowledge_type` 同时约束 count/rows，精确第 9 条搜索与刷新均可见，普通双击只发一个 POST。10 ID 全部 DELETE 204/GET 404。 | 同一 change；OpenAPI 已声明 `q` 与重复 `knowledge_type`。 |
| ISSUE-42 | PAGING-01 | 已关闭 | run `acceptance-paging-1784574531267` 的 101 internal Publish jobs 在 UI 显示 `1/2`、`2/2` 并刷新复读第 2 页标题；101 job、101 Creation、25 Asset 均逐 ID DELETE 204/GET 404，`external_platform_writes=0`。 | 同一 change；不触碰真实平台账号、草稿或发送。 |
| ISSUE-43 | CONCUR-01 / BROWSER-01 | 已关闭 | 三浏览器停止控件计数均为 1；停止后立即发送产生独立 SSE request，stale error 在停止后与刷新后均为 0。代码使用每流独立 AbortController 与递增 generation 守卫。 | 同一 change；三项目用例 3/3。 |
| 无新增 ISSUE | HIST-01 | 通过 | run `acceptance-hist-20260721030545` 由公开 opt-in factory 创建旧枚举 job `8790919a-3887-434c-957d-e8fcf745dd90`、孤儿 job `45a03c06-df98-49f5-8238-22f6b599323e`、array Creation `2d4b6d9e-56da-45e5-a6d4-7fc6b9ff6500`、scalar Creation `7f7b19d5-fb9b-4c5a-a73e-6ac21b28f7f4`；API/发布历史安全读取，cleanup 后逐 ID GET 404。 | 同一 change；禁止直接 SQL 造数据，factory 未显式启用时拒绝创建。 |
| 无新增 ISSUE | MOBILE-02 | 通过 | run `acceptance-mobile02-20260721030409` 在 390×800 完成 Offer、Knowledge、Studio、Publish、Report/Simulation 的提交/失败或幂等/刷新/清理。主 fixture Offer `32ecd597-979d-43ad-9295-4e357439e01d`、Creation `792a2c71-3607-4f2c-bb86-e423862c7790`、PublishingJob `213a7cd2-dac6-4c59-8719-1dfac9414250`、Thread `fb891d51-d0ed-4cd9-aee3-3596975ff733` 清理后公开 GET 404。 | 同一 change；平台 login/verify/draft/send 仍保持禁止。 |
| 外部边界 | SHELL-03 / SET-09 / PUBLISH-02 | 阻塞 | Feedback `enabled=false`；账号为 3 unverified + 1 expired；当前审计窗口 `platform.account.*`、`publish.external.*` TaskRun 0，fresh run TaskRun/PublishingJob residual 0。 | 解除条件分别为安全本地 sink、用户授权并亲自完成合法验证、合法 verified 账号与 draft 前置。不得伪造通过。 |

## 2026-07-31 ISSUE-48～58 Content-owned supersession

| 编号 | 绑定矩阵 ID | 当前结果 | 当前 fresh 事实 | owning change / 后续 |
|---|---|---|---|---|
| ISSUE-48/49 | DCI-REAL-06/07 | 已关闭（内部） | fresh 独立 worker readiness healthy；API embedded worker=false；只使用 `DAM_CONTRACT_PROBE_VERIFIED`，旧 probe 别名不存在。 | `implement-content-side-dam-integration`；real 联合路径仍 `[B-DAM]`。 |
| ISSUE-50/51/52 | DCI-REAL-08/09、DCI-MCP-01 | 已关闭（内部） | dam_real legacy confirm/reject 409、工坊按 integration status 分支、production MCP token-required 定向回归通过；compat cookie 只显示兼容流程。 | 同上；不把 compat/stub 升级为 real。 |
| ISSUE-53 | WORK-05 | 已关闭 | fresh manual/content_studio create 均 `prediction_status=not_started`、review/TaskRun=0；真实点击首轮进入 failed，修正为 `xhs` 后点击“重新评审”，活动期重复 POST 返回同一 review，最终 completed 且刷新一致；两次显式尝试各自恰好一条 review/TaskRun。 | `fix-content-workshop-studio-replay-gaps`；证据 `output/playwright/issue11_5-simulation-retry.json`。 |
| ISSUE-54 | WORK-06 | 已关闭 | 4 个 Creation 公开 DELETE 204/GET 404，精确 review/creation TaskRun DB=0，UI 无匹配标题；历史 orphan 1343/3 未扩大。 | 同上；保留 service-level 同事务 cleanup。 |
| ISSUE-55 | BROWSER-02 | 已关闭 | `.next` 命名卷、HTML→chunk health、冷启动、健康后重启、宿主 build 后 fresh Chromium/Firefox/WebKit 强刷均无 chunk 404；每引擎 login 13 个、settings 21 个引用资产全 200，真实 signin 200。restart 返回早于 health 的瞬时 502 在 healthy 后恢复，不是 chunk 混装。 | `content-full-surface-real-replay-acceptance`；证据 `output/playwright/issue55-fresh-browser.cjs` 与三张截图。 |
| ISSUE-56 | UI-01 | 已关闭（内部） | 复用既有 card/Button 规范，Content lint 0 error，390×844 页面可读。 | `implement-content-side-dam-integration`。 |
| ISSUE-57 | A11Y-01 | 阻塞（真实键盘复测） | 代码/静态 focus/active/selected/disabled 语义通过；compat 不渲染 real-only 控件，当前 in-app Browser 键盘注入连基线按钮也未激活。 | `[B-DAM]` 与可用三浏览器键盘 harness 就绪后重放。 |
| ISSUE-58 | SHELL-05 | 已关闭 | `/login`、`/content`、`/content/publish` SSR 标题分别为“登录/内容工坊/发布中心 | 钱言AI”；客户端进入和三次刷新一致。 | `content-full-surface-real-replay-acceptance`。 |

## 2026-07-31 ISSUE-59～64 严苛用户 fresh 增补

| ISSUE | 矩阵 ID / 严重级别 | 路由、组件与 fresh 事实 | 当前裁决 | owning change / 解除条件 |
|---|---|---|---|---|
| ISSUE-59 | BROWSER-01 / **CRITICAL** | Chromium 子集可执行但两次登录超时；Firefox 9/9 在 `browserContext.newPage` runtime 崩溃；WebKit 完成首条证据后 worker 退出超时。 | **阻塞**；不是产品三浏览器通过，也不把 runtime 崩溃写成业务失败。 | `content-full-surface-real-replay-acceptance`；固定 Firefox page fixture 与 WebKit teardown，三引擎各自 fresh 终局、逐对象清理。 |
| ISSUE-60 | SIM-02 / **WARNING** | 页面保持“开始仿真 / 仿真进行中 / 重新评审”；旧断言与无 TaskRun 的 pending fixture 已修正。fresh factory 从明确 failed 前置点击“重新评审”，公开 POST 201 创建 review `ff0dfc1a-7552-4cc1-9e3e-698d29c09cf3` 与 TaskRun `4ed1cb4a-57d8-48fd-b284-28cd837521ef`，均 completed 并刷新复读。 | **已关闭：测试/夹具过期，不是产品缺失**。 | `fix-content-workshop-studio-replay-gaps`；保留 terminal seed 无 verdict/response/task 与 runtime review terminal 回归。 |
| ISSUE-61 | KOL-01/02 / **WARNING** | profile/relation 写入现在 await 既有 SWR mutate 后再关闭 Modal；真实 cookie POST 后列表立即分别显示 1 条，刷新一致，relation/profile 精确删除后 UI/DB 均 0。 | **已关闭：产品一致性 flaky 已收口**；旧首次失败仍保留。 | `fix-content-workshop-studio-replay-gaps`；未增加影子状态或第二缓存。 |
| ISSUE-62 | OFFER-02 / **CRITICAL** | 新增公开原子命令 `/api/v1/offers/with-knowledge`，同一事务复用 Offer/Knowledge/TaskRun；真实 UI 201 创建 Offer `37da6ea4-af97-4b3d-9ea9-6b7a136bff02` + 22 Knowledge，同 payload retry 返回同 ID/`duplicate=true`，DB 1/22/1；失败注入回归证明三类对象全 0。 | **已关闭：原子性与安全重试通过**。 | `fix-content-workshop-studio-replay-gaps`；无迁表、无客户端补偿、无隐藏接口。 |
| ISSUE-63 | WORK-03 / **CRITICAL** | compat canonical 文案恢复“已审核待发送”；浏览器定向回放 submit 201、job 事实与关键状态断言 1/1，通过后 fixture 清理。 | **已关闭：产品文案与测试粒度均对齐**。 | `implement-content-side-dam-integration` + `content-full-surface-real-replay-acceptance`。 |
| ISSUE-64 | SHELL-04 / **WARNING** | 未修改 Dashboard shell；当前真实 cookie Chromium/Firefox/WebKit 各 13 路由均 200、主标题正确，共 39/39，未复现原数据读取超时。 | **当前通过、保留监测**；既往一次失败因无请求/status 仍不宣称已定位根因。 | `content-full-surface-real-replay-acceptance`；若重现必须先绑定失败请求与组件。 |
| ISSUE-65 | STUDIO-05 / BROWSER-01 / **WARNING** | `/content/image` 的历史 Asset `671f870f-d996-4f5d-be0b-692d059824e1` 与 `f6774e31-1c78-4415-a5c0-112e2864da47` detail 200，但 file/thumbnail 均 404；Chromium/WebKit console 复现，Firefox API 复读相同。组件为图片工作室历史 Asset 预览，路由仍 200。 | **新增真实失败：元数据/文件生命周期不一致**；不能把 39/39 路由可达写成三浏览器全绿。 | `fix-content-workshop-studio-replay-gaps`；先查存储保留/清理边界，提供缺文件业务空态或恢复合法文件；不得直接删历史 DB 行。 |

## 2026-07-31 ISSUE-65 当前修复 supersession

| ISSUE | 矩阵 ID / 严重级别 | 当前根因与 fresh 事实 | 当前裁决 | owning change / 保留边界 |
|---|---|---|---|---|
| ISSUE-65 | STUDIO-05 / BROWSER-01 / **WARNING** | `delete_image_job` 曾无条件删除 `job.image_url` 文件，却不删除同一路径的 generated Asset，两个历史 Asset 因而保留 `done/ready` 元数据与已失效 storage 引用。当前读取按实际对象投影 availability，不修改历史行；图片工作室不再用 thumbnail→file 双请求猜状态。三浏览器均显示“历史文件不可用”、控件 disabled、刷新一致、历史资源请求 0。 | **已关闭：产品可用性投影与未来所有权均收口**。历史 `/file`、`/thumbnail` 继续如实 404；detail 200 只表示元数据可读，不再表示文件可用。 | `fix-content-workshop-studio-replay-gaps`；保留四态、无重试链与 generated Asset owns bytes 回归。CAP-GATE-04 仍为外部阻塞。 |
