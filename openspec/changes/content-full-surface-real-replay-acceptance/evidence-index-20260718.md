# 2026-07-18 全量矩阵证据索引

本索引把 `acceptance-matrix.md` 的 69 个稳定 ID 一一绑定到本轮浏览器、请求、状态、持久化/清理或阻断审计。结果只使用 `通过`、`失败`、`阻塞`；历史 Playwright/静态测试只作为线索，不作为本轮通过证据。

运行主记录：

- `acceptance-run-20260718-001554.md`：AUTH、SHELL、SET、ADMIN、STUDIO-01/02 的首轮与补充记录。
- `acceptance-run-20260717-163625.md`：WORK、OFFER、BRAND、KNOW、KOL、Studio 上下文、STUDIO-01～05 及清理审计。
- `evidence/20260718-review-01.md`：WORK-03 / review-list / channel-free 审核兼容态。
- `evidence/20260718-publish-01-04.md`、`evidence/20260718-publish-05-07.md`：发布中心与人工反馈边界。
- `evidence/20260718-report-sim.md`：REPORT、SIM。
- `evidence/20260718-boundary.md`：Proposal、Video、DAM、停用自动化边界。

## 一对一索引

| ID | 角色 | 结果 | 浏览器/DOM 与脱敏请求证据 | 持久化复读、清理或阻断审计 |
|---|---|---|---|---|
| AUTH-01 | 未登录访客 | 通过 | `acceptance-run-20260718-001554.md` §AUTH；`output/playwright/acceptance-20260718-auth-01.png`；setup-status 200 | 未写入；真实登录表单，无 mock 用户 |
| AUTH-02 | 管理员 | 通过 | 同上；signin 200、me 200 | 真实 cookie 会话进入受保护页，未使用 localStorage token |
| AUTH-03 | 未登录访客 | 通过 | 同上；错误 signin 401，页面停留登录页 | 无对象写入，无模拟跳转 |
| AUTH-04 | 管理员 | 通过 | 同上；头像设置入口、signout 200 | signout 后回到 `/login` |
| SHELL-01 | 内容管理员 | 失败 | `acceptance-run-20260718-001554.md` §SET 补充；桌面/移动 DOM | 移动设置 Tab 横向溢出，需修复后复验 |
| SHELL-02 | 内容管理员 | 通过 | 同上；当前 Workspace 按钮真实 disabled | 当前无真实多 Workspace，未伪造切换；`X-Workspace-Id` 见 Studio context 记录 |
| SHELL-03 | 内容管理员 | 通过 | 同上；feedback/status 200，页面显示未启用 | 未发送反馈，无邮件/外部副作用 |
| SHELL-04 | 内容管理员 | 通过 | Playwright 真实点击循环逐个点击 9 个企业资产入口和 4 个创作工具入口；对应同源页面请求均为 200，入口快照见 `.playwright-cli/page-2026-07-17T21-26-16-510Z.yml`、最终列表见请求记录 | 13 个入口均回到目标路由；未写入业务数据 |
| SET-01 | 管理员 | 失败 | `acceptance-run-20260718-001554.md` §SET 补充；LLM、场景、Oransim、协作、语言 Tab | 发现密钥尾部/固定分享 URL、语言无效；需私密投影和未接入态修复 |
| SET-02 | 管理员 | 阻塞 | 本 run 未形成 API 凭证完整编辑/激活/删除独立回放 | 解除条件：仅用 `acceptance-` 配置完成保存、复读、激活、删除 |
| SET-03 | 管理员 | 失败 | 同上；已保存配置 models 200；空密钥 validate 400 | 页面直接展示 `Illegal header value b'Bearer '`，未业务化 |
| SET-04 | 管理员 | 通过 | 同上；scenes GET/PUT 200 | knowledge 场景切换后恢复默认，响应复读一致 |
| SET-05 | 管理员 | 通过 | 同上；Oransim、env、health 均真实读取 200 | 页面显示容器在线；本轮未保存配置 |
| SET-06 | 管理员 | 失败 | 同上；Feishu config 404，审批流/用户/部门探针 400 | 页面仍保留可填写表单且未明确失败；无隐藏自审通道 |
| SET-07 | 管理员 | 失败 | 同上；channel POST 201、PATCH 200、check 200 且 `ok:false`、DELETE 204 | CRUD 清理为 0，但失败探针后仍显示“正常启用” |
| SET-08 | 管理员 | 通过 | 同上；平台账号/capabilities/gateway readiness 真实读取 | DOM 未显示 Cookie、Token、Profile、remote ID |
| SET-09 | 平台账号所有者 | 阻塞 | 同上；登录/验证入口可见但本轮未点击 | 安全策略禁止扫码、handoff、外部验证和新 TaskRun；需用户明确授权并亲自完成 |
| SET-10 | 管理员 | 失败 | 同上；logs/version 真实读取，升级按钮无新增请求 | 日志泄露 cookie/用户/Workspace/旧动作路径；升级仍展示宿主命令 |
| ADMIN-01 | 超级管理员 | 通过 | `acceptance-run-20260718-001554.md` §管理补充；账号 POST/PATCH 200 | acceptance 临时账号搜索、角色/Workspace 修改、复读后停用清理 |
| ADMIN-02 | 超级管理员 | 通过 | 同上；启停、重置密码、DELETE 均真实响应 | 刷新后为停用语义，未影响真实内容/Workspace |
| WORK-01 | 内容管理员 | 通过 | `acceptance-run-20260717-163625.md` §WORK/OFFER；创作列表、刷新、筛选、详情真实 DOM/API | 真实 Creation 复读，未使用演示 ID |
| WORK-02 | 内容管理员 | 通过 | 同上；详情/删除按钮、Creation DELETE 204 | 刷新后本轮 Creation 消失 |
| WORK-03 | 内容管理员 | 失败 | `evidence/20260718-review-01.md`；送去确认/提交审核真实点击 | channel-free 状态正确，但删除 Creation 不级联 job；后续手工 DELETE job 才清理，缺陷保留 |
| OFFER-01 | 内容管理员 | 通过 | `acceptance-run-20260717-163625.md` §WORK/OFFER；offers/logos/completeness 真实读取 | 列表/搜索/详情复读，无演示 ID |
| OFFER-02 | 内容管理员 | 通过 | 同上；推断、Offer 创建、Knowledge 写入均命中真实 API | `acceptance-` Offer/Knowledge 清理复核为 0 |
| OFFER-03 | 内容管理员 | 通过 | 同上；Offer DELETE 204 | 列表刷新消失，关联临时数据清理复核为 0 |
| OFFER-04 | 内容管理员 | 通过 | 同上；context、coverage、consumption summary 真实 200 | 详情刷新复读真实摘要与完整度 |
| OFFER-05 | 内容管理员 | 通过 | 同上；知识新增/删除/推断真实请求 | 临时知识删除并复读 |
| OFFER-06 | 内容管理员 | 通过 | 同上；素材搜索、copy、上传/parse/删除真实请求 | 临时素材清理复核为 0；失败态未伪造成成功 |
| OFFER-07 | 内容管理员 | 失败 | 同上；Strategy Unit 写入 201/204/200，但 review-coverage/recommended-* GET 404 | 业务推荐链路断裂；不能用可见卡片覆盖 404 |
| OFFER-08 | 内容管理员 | 通过 | 同上；Offer BrandKit scoped/workspace 只读投影真实返回 | 未编辑历史品牌资产，无硬编码颜色/Logo 结论 |
| OFFER-09 | 内容管理员 | 通过 | 同上；Memory 增改停启恢复删除真实请求 | 临时 Memory 清理复核为 0 |
| BRAND-01 | 内容管理员 | 失败 | `acceptance-run-20260717-163625.md` §BRAND；企业/商品规范真实读取 | 本段使用既有 BrandKit，不满足 acceptance 命名空间；不能作为隔离通过证据 |
| BRAND-02 | 内容管理员 | 失败 | 同上；基础资料 PATCH 真实复读 | 修改了既有 BrandKit，违反本轮“临时写入可清理”纪律，需 disposable fixture 复验 |
| BRAND-03 | 内容管理员 | 失败 | 同上；颜色/字体 CRUD 真实复读 | 同上；既有 BrandKit 操作无法计为本轮安全通过 |
| BRAND-04 | 内容管理员 | 失败 | 同上；Logo/资产上传真实返回 422 | 未显示可闭合成功；无假成功对象 |
| BRAND-05 | 内容管理员 | 通过 | 同上；无效文件 400、有效文件 suggest-voice 200 并 PATCH | 两个分支均留证；无效输入未写入对象 |
| KNOW-01 | 内容管理员 | 通过 | `acceptance-run-20260717-163625.md` §KNOW；scope/筛选/加载更多真实 API | 页面复读真实 Workspace/Offer 范围 |
| KNOW-02 | 内容管理员 | 通过 | 同上；手工新增删除、extract/batch-upsert 真实请求 | 临时知识清理；失败输入未宣称写入 |
| KNOW-03 | 内容管理员 | 失败 | 同上及 §disposable cleanup audit；infer-knowledge 真实流 | 推断曾写入 18 条非 acceptance 知识；一条 DELETE 404 仍在列表，后改 UI 删除才清理 |
| KNOW-04 | 内容管理员 | 通过 | 同上；非流式与 QA SSE 真实事件/引用 | 断流/空结果未合成回答；无外部写入 |
| ASSIST-01 | 内容管理员 | 阻塞 | `.playwright-cli/page-2026-07-17T21-25-27-084Z.yml`；roles、threads、messages 均真实 GET 200，但未创建新会话 | 解除条件：提供可命名/可清理的 acceptance 线程 fixture 后回放新建与删除 |
| ASSIST-02 | 内容管理员 | 阻塞 | 本 run 未保存 Assistant SSE 发送/断流独立证据 | 解除条件：真实 SSE token、provider 错误和断流态回放 |
| ASSIST-03 | 内容管理员 | 阻塞 | 本 run 未保存归档/删除/重新读取独立证据 | 不能引用历史测试替代当前 worktree |
| ASSIST-04 | 内容管理员 | 阻塞 | 同一快照显示 memories status=candidate 真实 GET 200，但未执行状态写入 | 解除条件：提供 acceptance memory candidate fixture 后回放编辑/接受/拒绝 |
| KOL-01 | 内容管理员 | 通过 | `acceptance-run-20260717-163625.md` §KOL；临时 profile POST 201/PATCH 200/DELETE 204 | 刷新复读领域，profile 与数据库均清理为 0 |
| KOL-02 | 内容管理员 | 失败 | 同上；匹配度输入 80 无请求且无业务提示，改为 0.8 后 POST/PATCH/DELETE 成功 | 合法值链路可用，但非法输入未被业务化校验 |
| STUDIO-01 | 内容管理员 | 失败 | `acceptance-run-20260717-163625.md` §Studio context、`acceptance-run-20260718-001554.md` §STUDIO-01 | 上下文/推荐/生成真实；URL 解析 400 直出英文，BrandKit/Memory 未进入 preview/payload，结果与历史重复呈现 |
| STUDIO-02 | 内容管理员 | 失败 | `acceptance-run-20260718-001554.md` §STUDIO-02；generate stream 200、cover suggest 200、cover POST 400 | 图文 Creation 可复读/删除；空封面建议无业务空态，图片 provider 未配置阻断 |
| STUDIO-03 | 内容管理员 | 失败 | `acceptance-run-20260717-163625.md` §STUDIO-03/04；script stream 200、46413ms，Creation/TaskRun 真实 | Oransim 对 wechat_video failed，页面显示失败但直出英文错误；无模拟完成 |
| STUDIO-04 | 内容管理员 | 通过 | 同上；section PATCH、refine、B-roll suggestion/regenerate、rating、DELETE 全真实 | 页面复读修改；Creation 与 TaskRun 清理为 0 |
| STUDIO-05 | 内容管理员 | 失败 | `acceptance-run-20260717-163625.md` §STUDIO-05；brief/poster 400、reference upload 201 | provider 未配置导致历史/refine/delete 阻塞；临时上传无删除 API，人工按 upload_id 清理；失败文案有短暂残留 |
| PUBLISH-01 | 内容管理员 | 通过 | `evidence/20260718-publish-01-04.md`；刷新、平台筛选真实 DOM/API | 全部与小红书筛选结果由 3 变 1，非静态数据 |
| PUBLISH-02 | 内容管理员 | 阻塞 | 同上；配置草稿按钮真实 disabled | 无账号/无可发布内容；不合成 draft-backed job，不创建平台草稿 |
| PUBLISH-03 | 内容管理员 | 通过 | 同上；能力阻断文案和默认“草稿”真实显示 | 无平台 TaskRun，提交未越过阻断 |
| PUBLISH-04 | 内容管理员 | 通过 | 同上；证据抽屉 DOM 只显示业务状态/时间/审核记录 | remote ID、local key、artifact refs、CLI 原文均隐藏 |
| PUBLISH-05 | 内容管理员 | 阻塞 | `evidence/20260718-publish-05-07.md`；历史 job 已是用户确认态 | 无合法 fresh draft-backed disposable job，未重复确认、不改写真实历史 |
| PUBLISH-06 | 内容管理员 | 阻塞 | 同上；手工表现抽屉字段真实可见 | 保存会改写历史 fixture，未提交；需 fresh job 验证 13 平台目录、零/正成本 |
| PUBLISH-07 | 内容管理员 | 阻塞 | 同上；未提交重复/旧 snapshot/冲突 payload | 无安全 disposable 前置；未生成 TaskRun 或降级历史事实 |
| REPORT-01 | 内容管理员 | 通过 | `evidence/20260718-report-sim.md`；日期/渠道筛选真实变化 | 结果真实返回 1 条，筛选条件进入查询 |
| REPORT-02 | 内容管理员 | 阻塞 | 同上；策略抽屉真实显示无 Offer、ROI 不可计算、保存 disabled | 需带真实 Offer/有效 ROI 的 disposable metrics job |
| REPORT-03 | 内容管理员 | 通过 | 同上；零成本页面与指标行真实展示 | ROI 为 `-`，不进入学习；本段无写入 |
| SIM-01 | 内容管理员 | 通过 | `evidence/20260718-report-sim.md`；平台/搜索筛选真实 DOM/API | 样本数 0、权重/阈值真实展示；未把内容表现当 ROI |
| SIM-02 | 内容管理员 | 阻塞 | 同上；“刷新评审”按钮存在但无 disposable Creation | 未点击以免给真实 Creation 写入；需安全 fixture |
| BOUND-01 | 内容管理员 | 通过 | `evidence/20260718-boundary.md`；Proposal 页面退场文案与导航 | 范围外/边界检查，不计 Content CRUD |
| BOUND-02 | 内容管理员 | 通过 | 同上；Video 页面排除文案与脚本/图片导航 | 范围外/边界检查，无生成动作 |
| BOUND-03 | 内容管理员 | 通过 | 同上；DAM 仅骨架只读检查 | 范围外/边界检查，未调用 DAM 后端或上传 |
| BOUND-04 | 内容管理员 | 通过 | 同上；四个停用 executor 探针均 410 | 零 UUID TaskRun 为 0 |
| BOUND-05 | 内容管理员 | 通过 | 同上；无 direct/freepublish/Wechatsync 可用入口 | 反 mock/边界检查，不把范围外能力计入完成 |

## 数据清理总审计

本轮以严格前缀（字段值以 `acceptance-` 开头）复读：Offer、Asset、Memory、Strategy Unit、KOL profile/relation、Channel、Creation、Publishing Job 均为 0；review-list 临时 job 曾因 Creation 删除不级联而残留，已用公开 DELETE 补清，缺陷仍绑定 `WORK-03`。图片临时参考上传因当前 API 没有删除端点，按精确 upload_id 清理共享 uploads 卷；该缺口绑定 `STUDIO-05`。知识推断曾生成非 acceptance 数据，已通过页面删除复核为 `inferred_total=0`，该隔离偏差绑定 `KNOW-03`。

数据库中仍有两条更早历史 fixture 的标题包含普通单词 `acceptance`（并有 4 条历史 `publish.external.execute` TaskRun），分别对应 2026-07-15/2026-07-17 的既有平台草稿/指标事实；它们不以 `acceptance-` 前缀命名，且按安全策略保持只读，不能误删或计入本 run 清理。此前使用宽泛 `ILIKE '%acceptance-%'` 的复核口径会把部分历史参数一起命中，已在本索引中纠正为严格前缀口径。

## 2026-07-19 final regression 当前证据

本节替代旧证据作为本轮裁决入口；69 个 ID 的逐项结果见 `docs/playbook/browser-click-acceptance.md` 的“2026-07-19 最终全量回归”表。

| 证据组 | 覆盖 ID | 当前证据与清理 |
|---|---|---|
| 认证、设置、桌面路由 | AUTH-01~04、SET-01~08/10、SHELL-01/02 | `browser-acceptance.spec.ts` 当前 21 项通过；新增 AUTH-04 真实 signout 通过。`settings-security-replay.spec.ts` 2/2，通过 save/read/activate/blank validation/delete 与 390×800；证据 JSON 不含 secret/cookie/原始用户或 Workspace ID。 |
| 13 路由与移动失败 | SHELL-04、BOUND-01/02 | 桌面入口与只读路由 27/27；390×800 企业资产 9 项可点击，切换创作工具后 pointer interception 稳定失败，绑定 ISSUE-33；失败 trace/screenshot 位于本轮 `frontend/test-results`，不作为通过证据。 |
| Content disposable CRUD | ADMIN-01/02、WORK-01~03、OFFER-01~09、BRAND-01~04、KNOW-01~03、KOL-01/02 | 当前安全子集 14/14 + ISSUE-29/30 定向 2/2 + reachable CRUD 7/7；全部写对象使用 `acceptance-` 名称并由 finally/API 精确删除。KOL profile/relation 最终严格前缀计数 0。 |
| Publish/Report/Simulation | PUBLISH-05~07、REPORT-01~03、SIM-01/02 | fresh factory run 的 PUBLISH、REPORT、SIM 2/2；确认幂等、metrics、ROI、review 持久化、390×800 刷新均通过。该 fixture 清理 `residual_types=0`、`unrelated_baseline_unchanged=true`。 |
| Assistant / ISSUE-31 | ASSIST-01~04、SET-04 | fresh fixture 完整 SSE → 消息 API/刷新复读；第二 SSE cancel → 清 cookie → signin 200 → scenes GET 200；memory edit/accept/reject、thread archive/restore 复读通过。精确清理残留类型 0。 |
| Studio | STUDIO-01~05 | STUDIO-03/04 1/1；Article current pass；Topic 首次空结果文案断言失败、retry 成功，记为当前成功但有 flaky warning；图片 Provider key presence false，真实 UI 明确未配置且未生成 placeholder completed job，STUDIO-02/05 保持阻塞。 |
| Feishu 授权 probe | SET-07 | 本轮 `status→seed→probe→cleanup→status`：本地行 `0→1→0`、endpoint encrypted、HTTP 200/body success、job/task 均 0；不记录 webhook URL/raw body，不删除远端消息。 |
| 运行与契约 | 全量门禁 | 当前 worktree source mount；API 18001、Nginx 18081、PostgreSQL 55443、Oransim 18003。OpenAPI live/doc 均 215 paths/274 schemas 且 canonical equal；后端默认测试 266/3 skipped、SQLite 266/3 skipped、source-mounted PostgreSQL+asyncpg 269/269；前端 148/148、typecheck 通过、目标 lint 0 error/5 warning；OpenSpec strict 16/16、diff check 通过。 |

### 本轮清理裁决

- 本轮所有 fresh factory 均报告残留类型 `0`、无关基线不变；旧 orphan Offer/Creation/ImageJob/Thread 和 orphan Simulation Review 已逐个校验 acceptance 名称、按 exact ID 逆序删除并复读缺失。
- 2026-07-15/17 的 2 条历史发布账本、4 条 failed TaskRun 和 1 个历史上传文件属于既有平台/指标验收历史，按“不修改真实平台历史数据”保持只读，不冒充本轮 fixture，也不作为本轮通过证据。
- 19 个 `acceptance-*` 临时管理账号均为 API 的 inactive/审计保留语义，active 计数为 0；不得用直接 SQL 物理删除审计历史。

## 2026-07-19 Provider 注入后证据增量

| 证据组 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| 移动侧栏可达性 | SHELL-01/SHELL-04 | 通过 | `content-reachable-acceptance.spec.ts` 桌面与 390×800 各 1/1；移动 13 路由真实 cookie 普通点击，无 `force`、无 direct-navigation 替代、无横向溢出。截图 `output/playwright/content-mobile-sidebar-routes-20260719.png`。 |
| 品牌语气文件建议 | BRAND-05 | 失败 | 最新 run `acceptance-brand-knowledge-1784465245165`：Offer `c8813184-b7ba-41a8-90c6-91cde1acd739`、BrandKit `fce7a7f6-31b7-419b-b402-d7f81910d447`、Knowledge `4c9b2020-6077-450b-b95b-aafda9421a80`。无效文件 400 且未变更；有效文件 180 秒无 response。三对象 finally 后 no-store GET 均 404。证据 `output/playwright/workshop-brand-knowledge-evidence.json`。 |
| Knowledge QA | KNOW-04 | 通过 | run `acceptance-knowledge-qa-1784461895943`：非流式 200、精确引用，浏览器 SSE/刷新复读通过；Knowledge 与 Offer 删除后均 404。证据 `output/playwright/workshop-knowledge-qa-evidence.json`、`workshop-knowledge-qa-current.png`。 |
| Article cover | STUDIO-02 | 失败 | 已达到 4 次授权提交上限；最后一次 Offer `7323c0b1-1f3b-4c03-b6ac-35e5e8469a6b`、Creation `edf68cbd-6989-43f2-b4b9-e3cd3b24ca5d`，真实 `/cover` 无 HTTP 终态，未形成可复读 job/asset；finally 后两对象均 404。证据 `output/playwright/workshop-article-cover-right-codes-evidence.json`。 |
| 图片工作室 | STUDIO-05 | 通过 | run `acceptance-right-codes-1784462476697`：brief POST 201，ImageJob `0f51919e-e517-43f7-9f77-7ee78a015dc6` completed、Asset `bad56d7e-772d-4c7e-b170-d3478a3e1a61` GET 200；refine 504 为真实失败分支。浏览器历史/预览截图 `workshop-studio-right-codes-outcome.png`。主 job、Asset、Offer 删除后均 404；Provider task 仅服务端保存，证据不含 task ID、密钥或 URL。 |

运行态复核：API/Frontend/Nginx 均挂载当前 worktree；API `18001`、Nginx `18081`、PostgreSQL `55443`、Oransim `18003`。API/PostgreSQL/Oransim healthy，Nginx `/` 200；数据库 driver 为 `postgresql+asyncpg`。Right Codes key/base 只记录 `SET`，模型 `gpt-image-2`，轮询 `30×2s`，不记录具体 secret 或 endpoint。

## 2026-07-19 异步品牌语气与引用修复证据增量

| 证据组 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| 品牌语气异步 job | BRAND-05 | 通过 | 真实 cookie；无效文件失败且未变更。有效文件仅提交一次并返回 202，同一 job `completed`，浏览器 textarea 审阅后 PATCH 保存，API/刷新复读一致。Offer/BrandKit/Knowledge no-store GET 均 404；数据库 exact job/BrandKit TaskRun 计数 0。脱敏摘要保存在 `output/playwright/workshop-brand-knowledge-evidence.json`。 |
| Knowledge 引用 canonicalization | KNOW-04 | 通过 | 当前非流式 POST 200 且精确引用；浏览器 SSE 显示 canonical 标题并刷新复读。Knowledge/Offer DELETE 后 no-store GET 均 404。单元测试同时证明去尾标点/引号/空白可绑定而近似内容不绑定。证据为 `output/playwright/workshop-knowledge-qa-evidence.json` 与 `workshop-knowledge-qa-current.png`。 |
| 当前契约 | 全量门禁 | 通过 | OpenAPI live/doc 均 218 paths / 276 schemas，递归 canonical equality 为 true。显式 SQLite target 与 Docker PostgreSQL+asyncpg target 分账通过；默认同步 psycopg2 导入问题仍单列。 |

本增量没有再次提交 Article cover Provider 请求，也没有创建平台草稿、登录/验证、发送、轮询、归因或指标抓取任务。

## 2026-07-19 Article cover 异步 apply 证据

| 证据组 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| Article cover async apply | STUDIO-02 | 失败 | 当前 change 为 8/10。后端定向 19/19、前端目标静态 36/36、TypeScript 与目标 lint 通过；全量显式 SQLite 285/3 skipped、Docker PostgreSQL+asyncpg 288/288、前端静态 150/150、OpenSpec strict 19/19、diff check 通过。API/worker 保持 Provider key/base 为 SET、模型 `gpt-image-2`、30×2 秒；OpenAPI live/doc 218 paths / 276 schemas 且对象级相等。未获额外提交授权，未产生新的 ImageJob/Asset/Creation/Offer/TaskRun fixture，故本增量无新增清理对象，也不把静态/容器门禁替代为 STUDIO-02 通过证据。 |

## 2026-07-19 Article cover 最终当前证据

| 证据面 | 矩阵 ID | 结果 | 当前证据 |
|---|---|---|---|
| 真实 Provider 失败分支 | STUDIO-02 | 通过 | 授权提交 1/2：浏览器点击后 POST `202`，同一 ImageJob 持久化为 `failed/retryable`，`RIGHT_CODES_TIMEOUT`，无 Asset；页面显示“封面生成未完成”，没有 placeholder completed job。验收脚本原正则未包含该稳定文案，属于 harness 失败；fixture 经公开 DELETE 后 Offer/Creation/ImageJob/TaskRun 计数均为 0。 |
| 真实 Provider 成功分支 | STUDIO-02 | 通过 | 授权提交 2/2：run `acceptance-article-cover-1784474687464`；Offer `86ab3c43-6221-4a1f-8fba-f051657a9123`、Creation `5e23293e-6f5c-4505-a63d-cb0865a7ec95`、ImageJob `34257538-823c-4b01-8a9e-59956d76c302`、Asset `9d79e1db-7d45-40cf-ab74-f30afd6168c9`。POST `202` 后 exact job `completed`、Asset GET `200`；浏览器刷新复读成功。证据为 `output/playwright/workshop-article-cover-right-codes-evidence.json` 与 `workshop-article-cover-right-codes-outcome.png`。 |
| 精确清理 | STUDIO-02 | 通过 | ImageJob、Asset、Creation、Offer 依次通过现有公开 DELETE 清理；删除后 API/数据库缺失复读为 Offer=0、Creation=0、ImageJob=0、Asset matching run=0、绑定 TaskRun=0。未直接操作数据库清理。 |
| 全前缀残留审计 | 全量 | 通过 | 首次审计核心对象均为 0，但发现 2026-07-15 一个 acceptance PublishingJob 仍绑定 4 个 failed TaskRun。使用现有公开 `DELETE /api/v1/publish/jobs/{id}` 精确删除一次，API 204 后 GET 404；最终 Offer/Creation/BrandKit/Knowledge/Asset/KOL/ImageJob/TaskRun/PublishingJob 全部 acceptance 前缀计数为 0。未删除其非 fixture Creation，未直接删库。 |
| 当前门禁 | 全量 | 通过（域内） | 默认数据库环境加载同步 `postgresql`/psycopg2，pytest 收集阶段 `9 errors`，单列为环境失败；显式 `sqlite+aiosqlite:///:memory:` `285 passed, 3 skipped`；Docker `postgresql+asyncpg` acceptance integration `288 passed`。前端静态 `150/150`、TypeScript 通过、目标 lint 0 error/4 warning；OpenAPI live/doc `218 paths / 276 schemas` 且对象级相等；OpenSpec strict `19/19`；`git diff --check` 无 whitespace error。全局 lint 的 9 个 DAM `no-explicit-any` 继续单列。 |

当前矩阵统计：`66 通过 / 0 失败 / 3 阻塞`；阻塞为 `SHELL-03`、`SET-09`、`PUBLISH-02`。

## 2026-07-20 AI Provider 独立能力当前证据

证据 run 为 `acceptance-ai-surfaces-1784517184291`。机器可读摘要在 `output/playwright/ai-provider-surface-acceptance-evidence.json`，浏览器证据为 `output/playwright/asset-ai-01-current.png` 与 `output/playwright/assist-05-current.png`；摘要只记录请求路径、业务状态、fixture ID 和脱敏 Provider 选择，不含凭证值、端点值、原始用户/Workspace ID、平台 remote ID 或调试引用。

| 证据面 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| 视觉打标成功/失败 | ASSET-AI-01 | 通过 | 真实 cookie 页面上传 Asset `7da7b784-43f4-43f2-8767-99d63b15adb8`，POST 201；DB/API 终态 `done`、confidence `0.93`、结构化 tags nonempty，绑定 `asset.parse` TaskRun `completed/1`。刷新后页面显示原图、识别标签与“重新识别”。无效模型失败分支变为 `failed`，旧 tag、confidence 均清空且未把空标签写成成功。 |
| Asset 生命周期清理 | ASSET-AI-01 / ISSUE-37 | 通过 | 公开 DELETE 后 Asset GET 404、Asset row=0、同 ID TaskRun=0、上传文件不存在；Offer `1e3c5852-1127-43d0-a5ca-39ac4988718e` GET 404/DB=0。独立全库只读审计仍见 11 条非本 run 历史 orphan Asset TaskRun，按“不修改历史数据”边界保留，不计作当前 fixture 残留。 |
| 场景选择与真实调用 | AI-SCENE-01 | 通过 | 设置页对 assistant/asset_tagging 两个 scene 的真实 PUT 均 200，API 复读所选 config/model；Assistant 运行日志匹配实际 scene/provider/model。finally 恢复原两个 scene，并二次 GET 复读一致。 |
| Assistant 工具调用 | ASSIST-05 | 通过 | 线程 `30b30ee2-352d-487c-a060-60381d30989e` 的 SSE 200，包含三个真实 tool start/end、answer_done；消息 API/DB 为 assistant=1、tool=3、user=1，最终回答引用 disposable Knowledge 的唯一事实，浏览器刷新仍可见。 |
| Assistant 失败与清理 | ASSIST-05 | 通过 | 无效模型分支返回 SSE error，无 answer_done、无假 Assistant 消息。成功/失败两线程、全部消息、Knowledge `2ada624e-eb9f-42f0-bd1c-09a6d8387bb8`、Offer `580a6631-5362-4294-9451-fb9ae3ef0e4f` 均经公开 DELETE；删除后 API 404，DB thread/message/Knowledge/Offer 均为 0。 |

当前 72 个稳定 ID 的裁决为 `69 通过 / 0 失败 / 3 阻塞`；三项新增回放没有生成或修改任何真实平台事实。

## 2026-07-20 未覆盖面扩展证据

| 证据面 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| KOL 停用过滤/分页 | KOL-03 / ISSUE-38 | 失败 | `output/playwright/acceptance-uncovered-20260720-kol-evidence.json`：20 active + 1 inactive；page 1 total=21/rows=0/假空态，page 2 才出现 inactive。公开 API 创建/读取/删除，PostgreSQL/API/DOM/刷新复读齐全。 |
| KOL 重复保存 | KOL-04 / ISSUE-39 | 失败 | 同证据 JSON：普通双击产生 POST 201 + POST 500；唯一约束异常，Modal 在首个成功后关闭；DB/API 只有一条。 |
| KOL fixture cleanup | KOL-03/04 | 通过（清理面） | 共 23 个成功创建 ID：首个顺序调整对象先独立 DELETE/404，最终 22 个现存对象逐 ID DELETE 204/GET 404；API residual `[]`、PostgreSQL 前缀计数 0。未直接删库。 |
| 扩展覆盖图 | 80 ID | 当前 | `uncovered-surface-audit-20260720.md` 记录路由→页面→组件→控件→API→持久化→刷新→失败态→清理映射，以及 PAGING/CONCUR/RBAC/HIST/MOBILE/BROWSER 待执行面。 |
| 当前契约 | 全量门禁 | 通过 | live/doc OpenAPI `218 paths / 276 schemas` canonical equal；`openspec validate content-full-surface-real-replay-acceptance --strict` 通过。 |

扩展后的已裁决统计为 `69 通过 / 2 失败 / 3 阻塞`，另有 `6 待执行`。待执行不是产品阻塞，也不能写成通过。

## 2026-07-20 KOL 修复后证据

| 证据面 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| KOL 服务端筛选/分页 | KOL-03 / ISSUE-38 | 通过 | `fix-content-workshop-studio-replay-gaps/kol-pagination-submit-closure-20260720.md`：21 active + 1 inactive，inactive API/DB/DOM 均为 total=1/第一页 1 行；active 为 10/10/1。 |
| KOL 双击与唯一冲突 | KOL-04 / ISSUE-39 | 通过 | 普通 dblclick 只有 POST 201；相同唯一键为 409，Modal 保持并显示中文错误；PostgreSQL 始终单一事实。 |
| KOL fixture cleanup | KOL-03/04 | 通过 | 24 个本轮精确 profile ID 全部公开 DELETE 204、detail GET 404，最终 `acceptance-kol-0720-%` PostgreSQL 计数 0。 |
| 通用分页/并发 | PAGING-01 / CONCUR-01 | 部分子路径通过，整项待执行 | 只允许引用 KOL 子路径；Knowledge/Publish/其他列表和其他写面不得外推。 |

## 2026-07-20 待执行项 fresh 收口证据

| 证据面 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| 大集合分页 | PAGING-01 | 部分通过 | `output/playwright/acceptance-paging-extended-fresh-20260720.json`：Creation `101=10/10/.../1`、Asset `25=24/1`、Publish `101=100/1`；101 job、25 asset、101 creation 全部 DELETE 204/GET 404。 |
| Knowledge 假空态 | PAGING-01 / ISSUE-41 | 失败 | `output/playwright/acceptance-knowledge-paging-concur-fresh-20260720.json`：API total=9/page rows=8；浏览器精确搜索遗漏 ID `915658b1-c647-4bb3-b4e1-6936b07cdcbb` 显示“暂无匹配知识”；10 个最终 Knowledge ID 全部 DELETE 204/GET 404。 |
| KOL 末页回退 | PAGING-01 / ISSUE-40 | 失败 | 三浏览器各 11 条，第 2 页删除唯一行后均显示“共 10 条，第 2 / 1 页”；删除对象 GET 404，其余逐 ID清理、API residual total=0。 |
| 提交重入 | CONCUR-01 | 部分通过 | Knowledge 普通 dblclick 仅一个 201；KOL 仅一个 201/重复唯一键 409；`acceptance-concur-assistant-fresh-20260720.json` 仅一个真实 SSE request。 |
| SSE cancel | CONCUR-01 / BROWSER-01 / ISSUE-43 | 失败 | Chromium/Firefox/WebKit 的 Assistant 均无停止/取消/中止控件；不得把单 POST 外推为 stale response/cancel 通过。 |
| 四角色与隔离 | RBAC-01 | 通过 | `output/playwright/acceptance-rbac-fresh-20260720.json`：guest 401、member/content-admin KOL 200/admin 403、global-admin admin 200；跨 Workspace 403；两个临时账号公开停用且 active=0。 |
| 历史形态 | HIST-01 | 阻塞 | `output/playwright/acceptance-hist-fresh-20260720.json`：object/null 复读通过并 DELETE/404；array/scalar 均 422，缺合法异常数据 factory/只读样本。 |
| 移动完整性 | MOBILE-02 | 阻塞 | `output/playwright/acceptance-mobile02-fresh-20260720.json` 与 PNG：六路由 390×800 无横向溢出，KOL Modal 可滚动提交并显示重复 409；其余五类表单/Drawer/Pager 未闭合。 |
| 三浏览器 | BROWSER-01 | 失败 | `output/playwright/acceptance-browser01-fresh-{chromium,firefox,webkit}-20260720.json`：各自真实 cookie、11 条 KOL Pager、PNG 上传/删除与精确 KOL 清理；共同失败为 SSE cancel=0 与非法“2/1 页”。 |
| task 41 最终残留复核 | PAGING-01 / CONCUR-01 / fixture cleanup | 通过（清理面） | 当前 PostgreSQL 发现 10 个 Knowledge 与 1 个 Offer 未随先前回放消失；使用真实 cookie 经公开 API 逐 ID `DELETE 204`，随后逐 ID `GET 404`。相关七组 run 前缀在 Asset/Assistant/Creation/ImageJob/Knowledge/KOL/Offer/PublishingJob/TaskRun/TopicPlan 中均为 0；RBAC 公开停用语义为 active 0 / inactive 2。精确 ID 见 `verify-report-uncovered-rereplay-20260720.md` 的 task 41 最终复核。 |
| task 41 当前门禁 | 全量 | 通过（域内） | 前端静态 151/151、typecheck、OpenSpec strict、diff check 通过；live/doc OpenAPI 218 paths/276 schemas 且名称差异 0。生产 API 镜像无 pytest，未执行 PostgreSQL pytest integration，不以 aiosqlite 结果替代。 |

## 2026-07-21 最终续补证据

| 证据面 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| 三浏览器分页/取消/上传 | ISSUE-40/43、PAGING-01、CONCUR-01、BROWSER-01 | 通过 | `acceptance-browser01-fresh-{chromium,firefox,webkit}-20260720.json` 当前 run 分别为 `1784574112764`、`1784574121806`、`1784574135676`。三引擎 `3 passed`；停止控件 1、前后 SSE request 独立、停止/刷新 stale error 0；KOL 删除末页回退合法页，上传和所有 KOL/Thread 精确清理。 |
| Knowledge 服务端筛选分页 | ISSUE-41、PAGING-01、CONCUR-01 | 通过 | `acceptance-knowledge-paging-concur-fresh-20260720.json`，run `acceptance-knowledge-paging-1784574515358`；精确服务端筛选与刷新可见，dblclick 单 POST。10 个 exact Knowledge ID 逐一记录 DELETE 204/GET 404。 |
| Publish 101+ Pager | ISSUE-42、PAGING-01 | 通过 | `acceptance-paging-extended-fresh-20260720.json`，run `acceptance-paging-1784574531267`；Publish DOM `共 101 条，第 1 / 2 页`→`第 2 / 2 页`，刷新后重复闭合。101 job、101 Creation、25 Asset 的 exact ID 和逐项 204/404 均在 JSON；外部平台写入为 0。 |
| 历史合法异常形态 | HIST-01 | 通过 | manifest `acceptance-hist-20260721030545-manifest.json` 记录四类 exact ID；`acceptance-hist-legacy-browser-20260720.json` 记录 API/DOM 安全投影，`acceptance-hist-legacy-cleanup-20260720.json` 记录逐 ID 404。当前 PostgreSQL integration `1 passed`；没有直接 SQL 写入。 |
| 390×800 五类主表面 | MOBILE-02 | 通过 | run `acceptance-mobile02-20260721030409`；`acceptance-mobile02-content-forms-20260721.json`、`publish-manual-loop-final-evidence.json` 与三张 PNG。Offer/Knowledge/Studio 真实动作和失败阻断、Publish confirm/metrics 幂等与旧快照 409、Report/Simulation 保存刷新均通过；Playwright `3 passed`。factory residual `{}`，主对象公开 GET 404。 |
| 外部副作用复核 | SHELL-03 / SET-09 / PUBLISH-02 | 阻塞 | 真实 cookie GET：Feedback 200/`enabled=false`；平台账号为 3 unverified + 1 expired。PostgreSQL 只读复核当前窗口没有 `platform.account.*`/`publish.external.*` TaskRun，fresh run TaskRun 与 PublishingJob 残留 0。未登录、验证、建草稿、发送或调用 DAM。 |
| 最终门禁 | 全量 | 通过（域内） | 后端显式 SQLite `19 passed / 3 skipped`，HIST 当前 PostgreSQL integration `1 passed`；前端静态 `153/153`、typecheck；OpenAPI live/doc `218/218 paths`、`276/276 schemas`、canonical equal；OpenSpec strict、diff check 通过。 |

最终 PostgreSQL 只读前缀/精确 ID 审计：KOL profile、Assistant Thread、Knowledge、Creation、Asset、三个精确 PublishingJob、两个精确 legacy Creation、五组 fresh TaskRun 均为 `0`。

## 2026-07-31 ISSUE-48～58 Content-owned fresh 证据

| 证据面 | 矩阵 ID | 结果 | 当前证据与精确清理 |
|---|---|---|---|
| worker/probe/审批/MCP | DCI-REAL-06～09、DCI-MCP-01 | 通过（Content 内部） | fresh independent worker readiness；仅 canonical probe；dam_real legacy 409；production McpToken 定向测试。真实 provider 仍 blocked。 |
| Creation 来源分流/显式仿真 | WORK-05 | 通过 | 最新 fixture `2418a8cf-2a7d-4086-8e7d-20e8a2b6d276`：UI 首轮 failed review `7fd6b0dd-1a9a-4598-bf68-9c6e2aa5cd13` / TaskRun `fc405491-c5e3-4e03-9b7b-9f63e69c3778`；显式重试 completed review `7b741f81-7e37-4191-aefb-f891e711a4c0` / TaskRun `57f289e6-e2b0-4a00-8547-98a153e1dc86`，活动期重复 POST 返回同一 review，刷新一致。证据 `output/playwright/issue11_5-simulation-retry.json` 与三张截图。 |
| Creation cleanup | WORK-06 | 通过 | 最新 fixture 公开 DELETE 204、exact GET 404；DB Creation/review/TaskRun=`0/0/0`，UI 显示“当前范围暂无创作内容”。此前两个 run 共 4 个 Creation 也已清理；历史 orphan `1343/3` 未扩大且未直接清理。 |
| Next artifact/metadata | BROWSER-02、SHELL-05 | 通过 | 冷启动、健康后重启、宿主 build 后 fresh Chromium 148/Firefox 150/WebKit 26.4：login 13 个与 settings 21 个当前 HTML 引用 chunk 每引擎均全 200，signin 均 200；HTML ETag/build token 一致。三标题保持钱言AI模板。截图 `issue55-{chromium,firefox,webkit}.png`。 |
| card/keyboard/mobile | UI-01、A11Y-01 | card 内部通过 / keyboard 阻塞 | static 8/8、Content lint 0 error、390×844 真实 cookie 页面加载；real-only 控件未渲染且当前 in-app key harness 对基线按钮也未激活。 |
| capability gate | CAP-GATE-01～04 | 3 通过（内部）/1 阻塞（联合） | frontend static 9/9 与后端 operation-scoped status 回归通过；当前 cookie status 200、本地 jobs 200、发布历史与 `/content` 可用；策略仿真完成真实 CRUD/失败/重试/刷新/清理。real-only 素材/成片/审核和状态失败浏览器联合路径仍 `[B-DAM]`，不以 compat 替代。 |
| 当前门禁 | 三个既有 change | 通过（域内） | backend 364/8、本轮 Creation/Strategy 39、frontend static 9/9、typecheck/build 26 routes、Content lint 0 error/1 warning、OpenAPI 223/296 exact、strict validate 3/3、diff check 通过。全仓 9 error/18 warning 均按 `[B-DAM-UI]` 归 DAM error；B-OBS、B-DAM 等保持 blocked。 |

## 2026-07-31 严苛真实用户 fresh 证据索引

| 证据面 | 矩阵 ID | 结果 | 本次证据、ID 与复读 |
|---|---|---|---|
| 全 Content 路由 Chromium | SHELL-04 / MOBILE-02 | 通过 | `content-reachable-acceptance.spec.ts` 13/13；真实 cookie、13 路由与 390×800，不外推其他引擎。 |
| 三浏览器闭环 | BROWSER-01 | 阻塞/失败混合 | `output/playwright/acceptance-browser01-fresh-chromium-20260720.json` 当前 run `acceptance-browser01-1785491260492-chromium`；WebKit run `acceptance-browser01-1785491401523-webkit`；Firefox `newPage` runtime 9/9 失败，WebKit worker 非终局。 |
| Chromium KOL/Knowledge/Paging/RBAC/并发 | PAGING-01 / CONCUR-01 / RBAC-01 | 子集通过 | fresh JSON run 分别为 `acceptance-knowledge-paging-1785491265559`、`acceptance-rbac-1785491268880`、`acceptance-paging-1785491338478`、`acceptance-concur-assistant-1785491365388`；对象逐 ID DELETE 204/GET 404。 |
| 合法 publish manual fixture | PUBLISH-05/06/07 / MOBILE-02 / ASSIST-01 | 通过 | manifest `tmp/acceptance-fresh-1785491700000-manifest.json` 只作为本次 factory 输入审计；factory cleanup residual 7→0，Offer/Creation/Job/Thread 公开 GET 404，DB=0。 |
| Reports 方向沉淀 | REPORT-02 | 通过 | 组合用例在 SIM 步骤前已完成 metrics、报告行、Strategy Unit 201、Offer strategy 跳转与 DOM 复读；组合测试最终失败不覆盖本项。 |
| Strategy Simulation 动作名 | SIM-02 / ISSUE-60 | 测试过期 | static 当前 11/12，唯一失败为硬编码“刷新评审”；页面已具备同一 API 的“开始仿真 / 仿真进行中 / 重新评审”。 |
| Offer 原子完成态 | OFFER-02 / ISSUE-62 | 产品缺口，症状已清理 | 代码审计证明 `/offers` 在 Knowledge batch 前独立 commit；Offer `85f6d31b-5a12-40ba-ba5b-c42baae5c463` 的 30 秒超时不能单独定根因，但暴露了客户端补偿边界。公开 DELETE 204、GET 404、DB=0。 |
| Review-list compat 文案 | WORK-03 / ISSUE-63 | 产品文案契约失败 | `output/playwright/fresh-work03-review-20260731/` 保存 screenshot、error-context、trace；submit 201 与 job 状态正确，但 UI 未显示 canonical “已审核待发送”。Job/Creation DELETE 204，GET 404、DB/TaskRun=0。 |
| 连续侧栏导航 | SHELL-04 / ISSUE-64 | 未定因 | 首轮 `/content` 显示数据读取失败；完整路由批次 13/13，随后单条 1/1。没有失败请求/status，不改产品 shell，后续证据必须增加 requestfailed/response/console 诊断。 |
| Capability gate | CAP-GATE-01～04 | 3 内部通过 / 1 联合阻塞 | `output/playwright/capability-gate-current-browser.json` 与两张现有 PNG：Chromium 148、signin/status/jobs 200，compat review=true/media=false/finished=false，history 与 `/content` 可用；real 联合仍 blocked。 |
| 最终残留审计 | fixture cleanup | 通过 | `178549` 前缀在 Offer/Knowledge/KOL/Creation/PublishingJob/Review/Assistant/Memory/Strategy/Channel/TaskRun 为 0；最新 WORK-03 exact Creation/Job GET 404、DB/TaskRun=0。无 SQL 写入。 |

## 2026-07-31 契约收口 fresh 证据

| 证据面 | 矩阵 ID | 结果 | 本次证据、ID 与复读 |
|---|---|---|---|
| 稳定 4 ID | REPORT-02 / SIM-02 / OFFER-02 / WORK-03 | 4/4 通过 | REPORT/SIM Playwright 各 1/1；SIM runtime review `ff0dfc1a-7552-4cc1-9e3e-698d29c09cf3`、TaskRun `4ed1cb4a-57d8-48fd-b284-28cd837521ef` completed；Offer `37da6ea4-af97-4b3d-9ea9-6b7a136bff02` 原子创建 22 Knowledge，retry 不重复；WORK 定向浏览器 1/1。截图 `offer-02-atomic-success-20260731.png`、`report-sim-fixture-final.png`。 |
| flaky 3 ID | KOL-01 / KOL-02 / SHELL-04 | 3/3 当前通过 | KOL profile/relation POST 后 await 同一 SWR 数据源，列表立即各 1 条并刷新一致，最终 UI/DB 0；SHELL Chromium/Firefox/WebKit 13×3 路由 200 且标题正确。截图 `kol-01-02-immediate-consistency-20260731.png`、`firefox-content-route-smoke-20260731.png`、`webkit-mobile-content-image-20260731.png`。 |
| SIM 精确清理 | SIM-02 / WORK-06 | 通过 | factory run `acceptance-contract-20260731c`；Creation `42a66bbe-c0bd-4c00-9c05-c5aae45a9cef` 公开 DELETE 204、GET 404、策略 UI 行 1→0、DB Creation/review/TaskRun=`0/0/0`；factory cleanup attempts=1、residual `{}`、unrelated baseline unchanged。 |
| Offer 原子失败/重试/清理 | OFFER-02 / ISSUE-62 | 通过 | 后端 3 个原子性回归覆盖单 commit 幂等、payload conflict 409、Knowledge 失败 rollback；真实 cookie UI/API/DB 为 Offer 1、Knowledge 22、TaskRun 1，重复请求仍 1/22/1；UI 删除后 DELETE 204、GET 404、四类关联 DB 均 0。 |
| 图片历史文件一致性 | STUDIO-05 / BROWSER-01 / ISSUE-65 | 失败 | 两个历史 Asset detail 200，但 file/thumbnail 404；Chromium/WebKit console 可见 4 个资源错误，Firefox 公共 API 404。路由 39/39 可达只记 smoke，不覆盖该失败。 |
| DAM capability gate | CAP-GATE-01～04 | 3 内部通过 / 1 联合阻塞 | media/finished gate 继续只关闭相关控件，Content 路由、Offer/KOL/Report/SIM/Publish 本地能力可用；CAP-GATE-04 仍 `[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]`，未用 compat/stub 冒充 real。 |

## 2026-07-31 ISSUE-65 Asset 文件可用性 fresh 证据

| 证据面 | 矩阵 ID | 结果 | 本次证据、ID 与复读 |
|---|---|---|---|
| 根因与历史只读复读 | STUDIO-05 / ISSUE-65 | 通过 | PostgreSQL 只读复读两个历史 Asset 的 `storage_uri=preview_uri`，对应文件在 `/app/uploads` 精确缺失，`metadata_json.image_job_id` 对应 ImageJob 也不存在；源码确认旧 `delete_image_job` 删除文件但不删除 generated Asset。未修改/删除历史行或生成替代文件。 |
| Asset API 四态 | STUDIO-05 | 通过 | 后端 `tests/test_asset_file_availability.py` 6/6：正常、仅缩略图缺失、仅原文件缺失、双缺失，以及 Asset-owned/job-owned 删除分支。两个历史 detail 当前均 200 + `unavailable/unavailable`；file/thumbnail 保持真实 404。 |
| Chromium fresh | STUDIO-05 / BROWSER-01 | 通过 | `output/playwright/issue65-chromium-fresh.json` / PNG；fixture `6753da90-ca7d-4ca8-adfb-7b5f23ae23c3`，upload 201、正常投影 `available/fallback`、历史 unavailable 卡 2、历史 file/thumbnail 请求 `[]`、刷新通过、DELETE 204、GET 404、UI 消失。 |
| Firefox fresh | STUDIO-05 / BROWSER-01 | 通过 | `output/playwright/issue65-firefox-fresh.json` / PNG；fixture `4b0fdf27-b678-4074-b370-64c87ea28632`，同一真实 cookie/API/UI/刷新/清理断言通过。 |
| WebKit fresh | STUDIO-05 / BROWSER-01 | 通过 | `output/playwright/issue65-webkit-fresh.json` / PNG；fixture `4ac9c1bd-d4d5-4faf-b8db-8fd14d0f0d99`，同一真实 cookie/API/UI/刷新/清理断言通过。 |
| 精确清理与一致性 | fixture cleanup | 通过 | 两轮共 6 个 disposable Asset 及其 exact `entity_type=asset` TaskRun 在 PostgreSQL 均为 `0`；卷内无 `acceptance-issue65` 文件。公开 API 完成 DELETE 204 / GET 404，页面刷新后文件名消失；无 SQL 写入。 |
| 当前门禁 | 全量 / CAP-GATE-04 | 域内通过 / 联合阻塞 | 目标后端 33 passed/1 skipped、目标静态 6/6、typecheck、目标 lint 0 error；live/doc OpenAPI `226 paths / 298 schemas` canonical equal。当前 compat gate 为 review=true/media=false/finished=false，Assets/Offers 200；real DAM 仍按既有 blocker 阻塞。 |
