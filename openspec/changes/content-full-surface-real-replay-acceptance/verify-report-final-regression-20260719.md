# 最终全量回归与 OpenSpec Verify（2026-07-19）

## 裁决摘要

- 全量矩阵：`61 通过 / 1 失败 / 7 阻塞`。
- 新增 ISSUE：`ISSUE-33 / SHELL-04`，390×800 从企业资产组切换到创作工具组后，侧栏链接被父层拦截 pointer events；桌面 13 入口通过，移动端不可判通过。
- 重新打开并关闭：`ISSUE-31 / ASSIST-02+SET-04`。SSE finish/cancel 后 signin 与普通 Settings GET 200，task 6.4 完成。
- 关闭：`ISSUE-29/30/32`。Asset 混合 tags 搜索、KOL 合法 relation 复读、KOL fixture 清理均在当前 PostgreSQL/浏览器重放闭合。
- 本轮不 archive、不 commit；acceptance change 有 1 个 CRITICAL，不具备 archive 条件。

## 运行环境与来源

| 检查项 | 当前事实 |
|---|---|
| Worktree | `C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters` |
| API | 当前 worktree `apps/api/content/app → /app/app:ro`、`scripts → /app/scripts:ro`；宿主 `18001→8000`，`/health=200`，healthy |
| Frontend | 当前 worktree `frontend → /app`，force-recreate 后 Next production build 成功；仅经 Nginx 暴露 |
| Nginx | 当前 worktree `docker/content/nginx.dev.conf → /etc/nginx/conf.d/default.conf:ro`；`18081→80`，`/login=200` |
| PostgreSQL | postgres:16；宿主 `55443→5432`；API driver `postgresql+asyncpg`，asyncpg `0.31.0` |
| Oransim | 真实源码 `C:\Users\24965\Desktop\oransim` 是 compose build context；容器无源码 mount；`18003→8001`，`/api/health=200`，当前显式 mock LLM mode |
| Worker | 当前 worktree app mount；noVNC 仅 compose 内部，未发布宿主 VNC/CDP 端口 |

## 三类数据库与测试记账

| 基线 | 结果 | 裁决 |
|---|---|---|
| 默认数据库环境 | 全量 `266 passed, 3 skipped`；但默认连接导入时加载同步 `psycopg2`，async engine 报 `InvalidRequestError` | 测试隔离通过；默认数据库连接阻塞，未用 SQLite 冒充 |
| 显式 `sqlite+aiosqlite:///:memory:` | `266 passed, 3 skipped` | SQLite 基线通过 |
| Docker `postgresql+asyncpg` + 当前源码 | opt-in fixture 开关、完整 repo mount：`269 passed` | 真实运行数据库基线通过；一次性容器初始失败仅因运行镜像不含 pytest/错误 mount 层级，修正 harness 后全绿 |
| OpenAPI live-vs-doc | `215 paths / 274 schemas`，路径、schema 集合及 full canonical JSON 相等 | 通过 |
| 前端静态 | Node `148/148` | 通过 |
| TypeScript | `tsc --noEmit` | 通过 |
| 目标 lint | 21 个当前 Content/settings/API 文件：0 error、5 warning | 通过；warning 为 img/disable 指令 |
| 全局 lint | 9 error、17 warning | 9 error 全在历史 DAM 页面，单列且不混入 Content 结论 |
| OpenSpec strict | `openspec validate --all --strict`：16/16；四个目标 change 单项均通过 | 通过；裸 `openspec validate --strict` 需要 selector，CLI 返回 Nothing to validate |
| git diff | `git diff --check` exit 0 | 通过；仅 LF/CRLF 提示 |

## 当前浏览器与外部边界

- 真实 cookie：认证/设置/路由 29/29、ISSUE-29/30 2/2、扩展 disposable CRUD 12/12、Workshop blocker 1/1、Settings 2/2、AUTH-04 1/1。
- fresh publish fixture：PUBLISH/REPORT/SIM 2/2；ASSIST 独立 1/1。每次 factory cleanup 均 `residual_types=0`、`unrelated_baseline_unchanged=true`。
- 390×800：Settings 与 Publish 刷新通过；13 路由移动点击在第 10 个入口稳定失败，故 SHELL-04 失败而非跳过。
- Feishu：授权 webhook probe `status→seed→probe→cleanup→status`，本地行 `0→1→0`、endpoint encrypted、HTTP 200/body success，无 job/TaskRun；不记录 URL/raw body，不删除远端消息。
- DAM：API 容器只读 health probe 为 `ConnectError`，保持外部 blocked，不 mock。
- Provider：Right Codes/Image key presence 均 false；UI 显示未配置且没有 placeholder completed ImageJob/Asset，STUDIO-02/05 blocked。
- 真实小红书/公众号：仅安全投影/只读检查；未 login/verify/create-draft/send/poll/candidate/reconcile/scrape。

## Fixture 清理

- 本轮 fresh Offer/Creation/PublishingJob/Review/Thread/Message/Memory、Settings LLM、Channel、BrandKit/Color/Font/Asset、KOL profile/relation、Knowledge、Strategy Unit 均由 exact ID 删除并复读缺失。
- 发现的旧 orphan Offer/Creation/ImageJob/Thread 与 orphan Simulation Review 经 acceptance 名称/关联核验后按 exact ID 逆序删除，复读均不存在。
- 严格前缀最终：KOL profile/relation、Offer、Creation、BrandKit、Asset、Knowledge、Assistant Thread/Memory、Strategy Unit、Channel、LLM config 当前可执行 fixture 残留为 0。
- 保留不改：2026-07-15/17 的 2 条历史 publishing ledger、4 条 failed TaskRun、1 个历史上传文件；它们属于既有平台/指标验收历史，不能因字符串含 acceptance 而删除。19 个临时管理员账号均 inactive，是 API 审计保留语义，active=0。

## Verify：fix-content-settings-security-replay-gaps

### Completeness

- Tasks：12/12。
- Requirements/Scenarios：4/4 requirements、7/7 scenarios；safe projection、失败语义、390×800 Tab、disposable CRUD 均有当前证据。

### Correctness

- 代码/测试映射：`setting_service`/publish safe projection、Settings 页面、静态/type/backend tests；当前 Settings 2/2、AUTH/设置读取通过。
- 容器/浏览器：source-mounted PostgreSQL、真实 cookie、桌面与 390×800。
- 清理：Settings fixture 保存/激活/失败校验/删除，最终 exact ID 不存在。

### Coherence

- 继续复用 `settingsApi`、`publishApi`、`contentApi`、SWR 与 `/api/v1/*`；无第二请求层或秘密前端隐藏。

### Findings / archive

- CRITICAL：0 scoped。
- WARNING：ISSUE-33 位于 Dashboard 移动分组切换，不推翻 Settings Tab 修复；全局 DAM lint 单列。
- SUGGESTION：后续统一移动侧栏动画/命中测试。
- 结论：本 change 自身具备 archive 条件，但本轮不 archive；建议在 ISSUE-33 change 建立后先 archive 本 change。

## Verify：fix-content-publish-acceptance-fixture-gaps

### Completeness

- Tasks：18/18；task 6.4 在本轮完成。
- Requirements/Scenarios：5/5 requirements、9/9 scenarios；manual loop、Reports/Simulation、Assistant、外部只读边界均映射。

### Correctness

- 当前 PostgreSQL 269/269；fresh PUBLISH/REPORT/SIM 与 ASSIST 浏览器通过。
- ISSUE-31：完整 SSE 持久化/刷新 + 取消 SSE + signin + Settings GET 200。
- exact cleanup：每个 factory run 残留类型 0、基线不变；未生成 remote ID、platform completed、Provider completed 或 TaskRun。

### Coherence

- 复用 PublishingJob、metrics PATCH/catalog、Assistant SSE、现有证据抽屉；无第二账本、生产 fixture endpoint 或旧自动链。

### Findings / archive

- CRITICAL：0 scoped。
- WARNING：真实平台 sent/statistics 安全只读面仍缺外部前置；PUBLISH-02/SET-09 blocked。
- SUGGESTION：把 fixture create/test/cleanup 编排固化为单一命令，禁止 serial 整组重试写操作。
- 结论：内部实现已 verify；在真实平台只读前置可用前保持不 archive。

## Verify：fix-content-workshop-studio-replay-gaps

### Completeness

- Tasks：20/20；6/6 requirements、14/14 scenarios 有代码与自动化映射。
- ISSUE-29/30/32 当前关闭；WORK/OFFER/BRAND/KNOW/KOL/Script 当前回放通过。

### Correctness

- Right Codes adapter 的 stub/timeout/failure tests 通过；当前 runtime 未配置真实 Provider，因此不声称 completed。
- STUDIO-01 当前 fresh Topic 最终成功但首次空结果/文案断言失败后 retry，列 WARNING。
- STUDIO-02 Article 当前通过；封面生成因 Provider 未 ready blocked。

### Coherence

- 复用 ImageProvider/ImageJob/Asset、Creation、TaskRun、`frontend/src/lib/api/*`；无 placeholder completed job、并行素材层或真实平台写入。

### Findings / archive

- CRITICAL：0 当前已证实实现缺口。
- WARNING：Topic 生成存在一次 flaky 空结果；真实图片 Provider 缺失。
- SUGGESTION：Provider ready 后只重跑 STUDIO-02/05 bounded completion/timeout/cleanup。
- 结论：不具备 archive 条件；解除 Provider blocker并取得当前真实完成证据后再 verify。

## Verify：content-full-surface-real-replay-acceptance

### Completeness

- Tasks 文件为 28/28，但任务勾选不能覆盖当前矩阵失败。
- 69 ID 当前裁决：61/1/7；每个 ID 仅使用通过/失败/阻塞。

### Correctness / Coherence

- 当前源码、容器、数据库、OpenAPI、浏览器、fixture 清理与外部边界均已分账；无旧截图/响应被用作本轮通过证据。
- `ISSUE-33/SHELL-04` 是当前真实操作证明的失败；Provider、DAM、Feedback、真实平台前置均准确 blocked。

### Findings / archive

- CRITICAL：1（ISSUE-33）。
- WARNING：Topic flaky；默认数据库连接仍加载同步 psycopg2；全局 DAM lint 9 error；历史验收账本只读保留。
- SUGGESTION：新建移动侧栏 change；本轮按要求仅提出建议，不自动创建。
- 结论：不具备 archive 条件。

## 推荐 archive 顺序

1. 可先评审并 archive `fix-content-settings-security-replay-gaps`（本轮不自动执行）。
2. 新建并完成 ISSUE-33 的移动侧栏 change 后，重跑 SHELL-01/04。
3. 真实平台安全只读前置就绪后再 archive `fix-content-publish-acceptance-fixture-gaps`。
4. 真实图片 Provider ready 并重跑 STUDIO-02/05 后 archive `fix-content-workshop-studio-replay-gaps`。
5. 保持 `fix-content-dam-approval-compatibility` blocked；DAM 上线后单独 verify。
6. 保持 `add-platform-draft-confirmation-metrics-loop` superseded/blocked，不恢复旧自动链。
7. 最后仅在 ISSUE-33 清零、所有可执行矩阵有当前证据、阻塞分类仍准确且 fresh fixture 无残留时 archive `content-full-surface-real-replay-acceptance`。

## Provider 注入后最终增量裁决

本节替代本文前述 `61/1/7`、ISSUE-33 与 Provider 未配置结论。

- 全量矩阵：`64 通过 / 2 失败 / 3 阻塞`。
- ISSUE-33/SHELL-04 已关闭：根因是 acceptance harness 用 DOM count 误判折叠菜单；修正为可见性/可交互性判断后桌面与 390×800 各 1/1，产品 layout 未修改。
- 新增 ISSUE-34/BRAND-05：有效文件 browser endpoint 三次 180 秒无 response；fresh fixture 全部精确清理。用户选择建议后续新建异步 job change，本轮不自动创建。
- 新增 ISSUE-35/STUDIO-02：Provider 已 ready，但 Article cover 在 4 次授权上限内均无 HTTP 终态，判真实失败，不再提交。
- KNOW-04 当前通过；STUDIO-05 当前通过（真实 completed + Asset、refine 504、浏览器与 exact cleanup）。
- 阻塞仅保留 `SHELL-03`、`SET-09`、`PUBLISH-02`；DAM change 继续 blocked，历史自动链继续 superseded/blocked。

### Workshop change 增量 verify

- Completeness：tasks 当前 20/25；7.1 与 7.3 已执行但分别得到真实失败，7.2/7.4 已闭合，7.5 文档与门禁完成后可勾选。
- Correctness：BRAND-05 和 STUDIO-02 各有当前真实失败证据，不能以静态代码或历史成功覆盖；KNOW-04/STUDIO-05 有请求、API/浏览器复读和精确清理。
- Coherence：仍复用 BrandKit/Knowledge/ImageProvider/ImageJob/Asset/Creation 与现有前端 API；未创建 placeholder job、平台草稿或第二请求层。
- CRITICAL：2（ISSUE-34、ISSUE-35）。WARNING：Provider refine 504 是已记录失败分支，不推翻 STUDIO-05 主生成闭环。SUGGESTION：为 BRAND-05 提出独立异步 job change；STUDIO-02 在新方案获批前禁止第 5 次提交。
- 结论：`fix-content-workshop-studio-replay-gaps` 不具备 archive 条件。

### Acceptance change 增量 verify

- Completeness：69 个 ID 均保持三态裁决；当前 `64/2/3`。
- Correctness：所有新写 fixture 均 exact cleanup 并复读 404；Provider readiness 已从旧 `UNSET` 更新为当前 `SET`，不复用旧截图/响应。
- Coherence：外部平台、DAM、Feedback 边界未扩大；无 archive、commit 或真实平台历史修改。
- CRITICAL：2（BRAND-05、STUDIO-02）。WARNING：默认数据库同步驱动与历史 DAM lint 继续单列。SUGGESTION：先完成两个 owning fix/new change，再重跑受影响 ID。
- 结论：`content-full-surface-real-replay-acceptance` 不具备 archive 条件。

### 更新后的 archive 顺序

1. 评审 `fix-content-mobile-sidebar-route-reachability`；其自身无 CRITICAL，可先 archive（本轮不自动执行）。
2. 评审 `fix-content-settings-security-replay-gaps`；其自身仍具备 archive 条件。
3. 提出并批准 BRAND-05 异步 job 独立 change，完成后只重跑 BRAND-05。
4. 为 ISSUE-35 明确 STUDIO-02 新方案后重跑，禁止超出 4 次既有授权。
5. `fix-content-workshop-studio-replay-gaps` 在 ISSUE-34/35 清零后再 archive。
6. `fix-content-publish-acceptance-fixture-gaps` 等待真实平台安全只读前置；DAM change 保持 blocked，旧自动链保持 superseded/blocked。
7. 最后仅在 0 CRITICAL、所有可执行 ID 有当前证据且无 fresh fixture 残留时 archive acceptance change。

## 异步品牌语气与 KNOW-04 引用修复后的最新 Verify

本节替代上方 `64/2/3` 与 ISSUE-34 的旧裁决。

- 全量矩阵：`65 通过 / 1 失败 / 3 阻塞`。
- ISSUE-34/BRAND-05 已关闭：一个真实异步 job 202→completed，显式保存、API/刷新复读及 exact cleanup 闭合。
- ISSUE-36/KNOW-04 已在当前回放发现并关闭：唯一 server-owned 引用只缺末尾标点时确定性映射；非流式/SSE/刷新/清理闭合。
- ISSUE-35/STUDIO-02 是唯一 CRITICAL；未发第 5 次 Provider 请求。

### Completeness

- `add-async-brand-voice-suggestion-job`：10/10 tasks，4 requirements / 10 scenarios mapped。
- `fix-content-workshop-studio-replay-gaps`：28/28 tasks；KNOW-04 regression reopen 已闭合。
- Acceptance：69 个稳定 ID 均为通过/失败/阻塞三态。

### Correctness

- BRAND-05 当前请求、持久化/复读、浏览器刷新、失败分支和精确清理证据齐全。
- KNOW-04 当前 JSON/SSE 使用同一 disposable Knowledge fact；删除后 Knowledge/Offer 均 404。
- OpenAPI live/doc 为 218 paths / 276 schemas 且 canonical equal。
- 默认数据库同步 `psycopg2` 导入失败继续与显式 SQLite、Docker PostgreSQL+asyncpg 结果分账。

### Coherence

- 继续复用 TaskRun、BrandKit PATCH、ContextService、现有 AI adapter 与 `frontend/src/lib/api/*`；无第二请求层、模糊引用推断、模拟成功或平台写入。

### Findings / archive

- CRITICAL：1（ISSUE-35/STUDIO-02）。
- WARNING：默认数据库 driver、历史 DAM lint 与 STUDIO-05 refine 504 继续单列。
- SUGGESTION：获批后完成 `fix-article-cover-async-image-job-execution`，只重跑 STUDIO-02。
- 结论：acceptance change 仍不具备 archive 条件；无 archive、commit。

## Article cover 异步 apply 后的最新 Verify

本节不替代 ISSUE-35 的失败证据，只更新 owning change 的实现和门禁状态。

- 全量矩阵保持 `65 通过 / 1 失败 / 3 阻塞`。
- `fix-article-cover-async-image-job-execution` 当前 8/10；真实 Provider 回放与最终证据/清理仍未完成。
- 后端定向 19/19、显式 SQLite 全量 285/3 skipped、Docker PostgreSQL+asyncpg 全量 288/288；默认 `postgresql` 同步 psycopg2 在收集阶段 9 error，继续单列。
- 前端目标静态 36/36、全量静态 150/150、TypeScript 通过、目标 lint 0 error；全局 lint 9 error 均位于历史 DAM 页面。
- OpenAPI live/doc 218 paths / 276 schemas 且对象级相等；`/api/v1/creations/{creation_id}/cover` 返回 202/422。
- OpenSpec strict 19/19，`git diff --check` 通过。
- source-mounted API、worker、frontend、Nginx 已重启；API/Nginx/Oransim HTTP 200，PostgreSQL driver 为 `postgresql+asyncpg`、宿主端口 55443；Provider key/base 只记录 SET。

### Findings / archive

- CRITICAL：1（ISSUE-35 / STUDIO-02 仍缺当前真实 Provider 终态、刷新复读与精确清理）。
- WARNING：默认数据库环境加载同步 psycopg2；全局 DAM lint 9 error；这些不混入 Article cover 实现结论。
- SUGGESTION：用户授权后最多两次真实提交，只重跑 STUDIO-02；不得用静态代码、旧响应或 placeholder completed job 替代。

## 2026-07-19 Article cover 授权终局 Verify

### 全量裁决

- 矩阵：`66 通过 / 0 失败 / 3 阻塞`。
- 阻塞：`SHELL-03`（Feedback sink 未启用）、`SET-09` 与 `PUBLISH-02`（缺真实已验证平台账号及合法只读 sent/statistics 前置）。
- DAM 真实域未上线继续作为 `fix-content-dam-approval-compatibility` 外部 blocker；不 mock 通过，不计为当前可执行矩阵失败。

### Completeness

- 三个原实现 change：settings 12/12、workshop 28/28、publish fixture 18/18。
- 补充 owning changes：mobile sidebar 7/7、async brand voice 10/10、article cover async 10/10。
- 所有可执行矩阵均有当前请求、持久化/API复读、浏览器或安全动作证据和精确清理；三个阻塞项均有环境事实与解除条件。

### Correctness

- STUDIO-02 最多两次新授权提交已用完：第一次真实 timeout failed/retryable 且无 Asset；第二次真实 completed、Asset 200、浏览器刷新复读成功。
- 当前 run 的 Offer/Creation/ImageJob/Asset 公开 DELETE 后，数据库只读缺失复读及绑定 TaskRun 均为 0。
- 全前缀最终审计额外发现一个 2026-07-15 acceptance PublishingJob 与 4 个 failed related TaskRun；通过现有公开 PublishingJob DELETE 精确清理，API 204/404，最终所有审计表 acceptance 计数为 0。未直接删库。
- SHELL-04、BRAND-05、KNOW-04、STUDIO-02 的 owning changes 均以当前真实回放关闭；没有使用历史截图、localStorage token、inline mock 或 simulated-success fallback。

### Coherence

- Content 请求层、ORM、ImageProvider/ImageJob/TaskRun/Asset、BrandKit/Knowledge 与 manual publishing loop 边界保持一致。
- 不创建真实平台草稿、不代发、不恢复旧自动轮询/归因/指标抓取；Feishu 仅保留已授权 probe 边界。
- `add-platform-draft-confirmation-metrics-loop` 继续 superseded/blocked；`fix-content-dam-approval-compatibility` 继续 blocked。

### 当前门禁

- 默认数据库环境：同步 `postgresql`/psycopg2 在 pytest 收集阶段 `9 errors`，单列为环境失败，不计为通过。
- 显式 SQLite：`285 passed, 3 skipped`；不冒充默认数据库结果。
- Docker PostgreSQL+asyncpg acceptance integration：`288 passed`。
- 前端静态 `150/150`；TypeScript 通过；目标 lint 0 error/4 warning。
- 全局 lint：9 个既有 DAM error、17 warnings，跨域单列。
- OpenAPI live/doc `218 paths / 276 schemas` 且对象级相等。
- OpenSpec strict `19/19`；`git diff --check` 无 whitespace error。

### Findings / archive

- CRITICAL：0。
- WARNING：2：全局 DAM lint 历史错误；STUDIO-05 refine 的真实有界 504 分支。二者均未被伪造成 scoped 成功事实。
- SUGGESTION：保持 Provider key 仅在用户级/运行环境，不写入仓库；保留两处 harness 回归（失败文案可见性、显式 Asset DELETE）。
- Acceptance assessment：可执行项和 fixture 零残留条件满足；阻塞分类准确。具备“建议 archive”条件，但本轮不 archive、不 commit。
- 结论：owning change 与 acceptance change 均不具备 archive 条件；无 archive、commit。

## 2026-07-20 AI Provider 独立能力最终 Verify

本节替代上文按 69 个 ID 计算的最终统计；`acceptance-matrix.md` 现有 72 个稳定 ID。

### Completeness

- Acceptance tasks: 31/31；12 requirements / 28 scenarios mapped.
- ASSET-AI-01、AI-SCENE-01、ASSIST-05 均有本轮真实请求、精确 disposable ID、PostgreSQL/API 复读、浏览器刷新、真实失败分支、公开 DELETE 与删除后缺失证据。
- Owning workshop change: 31/31；ISSUE-37 的最小实现和 2/2 定向服务回归已完成。

### Correctness

- ASSET-AI-01 当前视觉打标写入非空结构化 tags/confidence 并在刷新后可见；失败分支清空旧 AI 结果且保持 failed；Asset/TaskRun/文件/Offer 精确清理闭合。
- AI-SCENE-01 不以 scene 保存或配置存在判通过：实际 Assistant 调用日志匹配所选 scene/provider/model，原 assistant/asset_tagging scene 已恢复并复读。
- ASSIST-05 的三个工具均有 start/end 和持久化 tool 消息；最终回答只使用 disposable Knowledge 事实。Provider 失败分支无假答案，两线程及上下文清理为 0。

### Coherence

- 当前 source-mounted API/frontend/Nginx、PostgreSQL+asyncpg 与真实登录会话保持原验收边界；没有 localStorage mock、inline mock、模拟成功、placeholder completed job、真实平台草稿或平台历史修改。
- 全库只读审计发现的 11 条历史 orphan Asset TaskRun 与本 run 精确 ID 无关，保持只读并单列为 WARNING；本轮 disposable 核心对象残留为 0。

### Findings / archive

- 当前矩阵：`69 通过 / 0 失败 / 3 阻塞`（72 ID）。
- 阻塞仍为 `SHELL-03`、`SET-09`、`PUBLISH-02`，均是用户已确认的外部/安全前置；DAM change 继续 blocked，旧自动链继续 superseded/blocked。
- CRITICAL: 0.
- WARNING: 2 — 11 条非本 run 历史 orphan Asset TaskRun；既有 STUDIO-05 refine 真实有界 504 分支。两者均未被伪造为本轮成功事实。
- SUGGESTION: 在另行授权的维护 change 中审计历史 orphan TaskRun，不在验收 change 顺手清理。
- Assessment: final strict gates and task synchronization 已通过，具备建议 archive 条件；本轮不 archive、不 commit。
