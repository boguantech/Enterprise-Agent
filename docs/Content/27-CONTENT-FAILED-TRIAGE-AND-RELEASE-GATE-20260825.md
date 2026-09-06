# Content failed 项目三角度修复与生产准入文档（2026-08-25）

## 1. 事实基线

- 审计全集固定为 106 个 canonical `matrix_id`。
- JSONL 最新唯一状态：`verified=58`、`tested=31`、`failed=10`、`blocked=7`。
- 本文只处理 10 个 `failed`；7 个 `blocked` 继续按外部 DAM/Provider 前置管理，不改写为成功。
- 新增页面覆盖 ID `SURFACE-*`、`*-GAP-*`、`DEAD-API-01` 属于补充证据，不扩大 106 项分母；补充结果已经写入浏览器验收手册和补充 JSONL。

## 2. 三角度责任矩阵

### 角度一：Content 实现、数据契约与页面状态

**负责 ID：** `BRAND-02`、`BRAND-03`、`BRAND-04`、`BRAND-05`、`OFFER-10`、`REPORT-02`、`UI-01`。

**现象与根因：**

- BrandKit 创建因现有 acceptance 前置/唯一性约束返回 409，导致颜色、字体、Logo、语气链路没有在同一 disposable fixture 上完成；不能据此判定 BrandKit 业务本体已失败，也不能沿用历史通过。
- Offer 页面此前存在将第一页固定为 100 条的分页契约风险；当前代码已有 `Pager` 接线，仍需 canonical 真实回放确认 API `page/page_size/total`、刷新和末页删除。
- Reports 方向抽屉的历史 helper 先发送已退役 `interactions` 字段；移除后又暴露 `PublishingJob × platform × prediction snapshot` 不可变绑定缺失。真实重放进一步确认：PublishingJob 的 Content 平台 `xiaohongshu` 与 PredictionSnapshot 的既有 Oransim 标准别名 `xhs` 是同一平台，但 Reports 聚合做了原始字符串比较而错误过滤。必须复用既有 prediction platform normalizer 修正该比较，不绕过 immutable binding。
- `UI-01` 的当前失败属于发布页真实 capability/UI 语义与 design-system 证据未闭合，必须以现有组件和真实能力门禁复验。

**最小方案：** 复用现有 BrandKit/Offer/Reports/Publish API、service、组件、DTO、状态机和 acceptance fixture；只修正契约、fixture 前置、页面状态投影和验收断言。禁止新增 client/store/DTO、mock、fallback 或平行实现。

**完成断言：** 每个 ID 都要有点击动作、HTTP、trace/evidence path、API/DB 复读、刷新、失败/重试（适用时）、owner、原因、清理结果；写入型项必须 DELETE/404。

### 角度二：Provider 运行时与终态

**负责 ID：** `AI-SCENE-01`、`ASSET-AI-01`。

**现象与根因：** scene 保存与恢复成功，但 runtime `log_match=false`；Asset 上传成功后长期 pending，未形成可复读 terminal。该角度必须先核对既有 Provider acceptance fixture、`has_key`、active config、scene binding 和 Workspace authorization。

**最小方案：** 配置完整时复用既有 adapter、worker、AssetProcessingJob、TaskRun 和 scene binding 执行真实成功/失败/超时；配置不完整时保持 `blocked`，不使用 mock、fallback、第二 Provider、第二 key 或平行状态机。成功必须有真实 terminal trace；失败必须 fail-closed 并可重试。

**完成断言：** 成功：真实 Provider 请求、runtime trace 命中所选 scene/model、任务进入 `done/completed` 并可 API/DB/刷新复读。失败：明确 `failed`、错误原因、无伪成功 tags/confidence、清理后 DELETE/404。

### 角度三：安全接线与 MCP 验收证据

**负责 ID：** `DCI-MCP-02`。

**现象与根因：** MCP 的精确 `/mcp` 路径、认证 token、JSON-RPC `initialize`、协议协商和 token 失效需要拆成正负两条独立证据链，不能用一次未认证请求覆盖互斥断言。

**最小方案：** 复用现有 scoped disposable MCP token、API endpoint 与 Nginx upstream；exact `/mcp` 和 legacy `/mcp/` 只补齐同一上游接线与测试，不创建第二 MCP server 或 token store。

**完成断言：** 有 token 的 `initialize` 形成稳定协议协商证据；删除 token 后请求稳定失效；无 token 负向请求保持 401；token、HTTP、trace 和清理记录脱敏。

## 3. 统一执行顺序

1. 先更新本矩阵、`docs/Content/25-UNIFIED-AUDIT-LEDGER-20260824.md` 和浏览器验收手册，固定需求、断言、状态、owner、解除条件和清理条件。
2. 对角度一修复 Content-owned 实现/fixture/断言，先定向测试，再相关测试。
3. 对角度二读取 Provider readiness；只有配置完整才真实执行，配置不完整立即记录 `blocked` 和 Provider owner 条件。
4. 对角度三执行 exact `/mcp` 正负链路和 token 精确清理。
5. 依次执行 OpenSpec strict、build、lint、typecheck，并使用当前 Compose、真实 Cookie、浏览器点击完成证据链。
6. 每项完成立即 append 唯一 canonical run record；禁止批量预填状态或事后补造证据。

## 4. 生产测试与部署准入

进入生产测试的条件：

- 10 个 failed 全部有明确 `verified`、`failed` 或 `blocked` 终态；不得保留“仅测试过”的模糊状态。
- Content-owned 项的失败数为 0；Provider 不可用项只能是带 owner/解除条件的 `blocked`。
- 定向测试、相关测试、OpenSpec strict、build、lint、typecheck 结果已记录；既有 DAM owner 的 lint 失败不得伪装为 Content 通过。
- 真实 Compose、Cookie、API/DB 复读、刷新、失败/重试、精确清理和 DELETE/404 证据齐全。
- 未执行真实平台发布、外部发送、DAM 审批或生产部署；这些动作需另行授权和外部 owner 签署。

## 5. 清理与撤销条件

- 所有 `acceptance-` Offer、BrandKit、Asset、TaskRun、Creation、PublishingJob、Strategy Unit 和 MCP token 按精确 ID 删除并复读 404/不存在。
- 原有 scene/config 恢复；Golden 数据只读，不改写历史事实。
- 认证状态、临时脚本、临时文件和未提交证据中的秘密全部清理；任何明文 key/token 立即判 blocker。
- 若任一 API/DB/刷新/清理证据缺失，状态回退为 `tested` 或 `blocked`，不得升级 `verified`。

## 6. 对应 OpenSpec

本责任文档对应现有 `openspec/changes/close-content-canonical-audit-failures/`。该 change 已包含 proposal、design、specs、tasks，并通过其 strict 校验；本次不新建平行 change，后续将按三角度补齐未完成任务和证据。

## 7. 2026-08-25 文档先行执行契约

状态源只取 `unified-audit-ledger-20260824.jsonl`：以下十项当前均为 `failed`。历史“通过”、补充 surface ID、静态检查和非本次 run 不改变该事实。每项下一条 canonical JSONL 只能由本行操作产生 `verified`、`failed` 或 `blocked`；`tested` 和预填状态均不允许。全项统一记录浏览器 trace、HTTP、API/DB 复读、刷新、失败/重试（适用时）、owner、原因和清理结果。

| ID | 当前需求与可验证断言 | 责任边界 | `blocked` 解除条件 | 清理条件 |
|---|---|---|---|---|
| `BRAND-02` | 以 `acceptance-` Offer-scoped BrandKit 建立基础资料；页面点击、PATCH/GET/DB/刷新一致 | BrandKit API/service/page 与 Content acceptance | 不适用；409 或契约不符直接记真实 `failed` | DELETE BrandKit、Offer，逐项 GET 404 |
| `BRAND-03` | 同一 fixture 对颜色及标题/正文档字体分别 CRUD；刷新后顺序和计数一致 | 既有 BrandKit DTO/state machine/page | 不适用；任一读回不一致记 `failed` | 逆序 DELETE 色彩/字体，再删 BrandKit/Offer，GET 404 |
| `BRAND-04` | 上传临时 Logo Asset、链接/移除并验证实际 Asset URL 可读 | Asset + BrandKit 既有 API/service/page | 不适用；链接、读取或移除不一致记 `failed` | DELETE logo link、Asset、BrandKit、Offer，GET 404 |
| `BRAND-05` | 以现有 voice job 提交有效文件，复读真实终态；无效文件必须业务失败且零 mutation，允许真实失败后的既有 retry | BrandKit voice job/state machine | 既有 job 无法获得授权终态时由 Provider owner 说明可用 scene/authorization | DELETE job、文件 Asset、BrandKit、Offer，GET 404 |
| `OFFER-10` | 创建超过既有页大小的临时 Offers；点击下一页、API `page/page_size/total`、刷新和末页删除后的页码钳制一致。页码钳制到目标页后必须重新读取该页，不能投影旧 SWR 页面缓存的已删卡片或旧总数 | Offer API/service/page 与既有 `Pager` | 不适用；服务端分页或 UI 投影不一致记 `failed` | DELETE 每个 Offer，列表/API/DB 无 acceptance 残留且 GET 404 |
| `REPORT-02` | 通过现有 Script Writer/Prediction task 为本 run 的 Offer/Creation 生成真实 completed `PredictionSnapshot`，再建立合法 immutable `PublishingJob × platform × prediction snapshot` 绑定；Reports 必须将既有 Content/Oransim 平台别名按同一 normalizer 比较；日期筛选后必须选择该 fixture 的实际 source platform，刷新后重做同一筛选并复读，再保存方向；方向在既有列表或详情标题任一持久化展示可见，并以 API GET/刷新复读确认；不得发送退役 `interactions` | Reports/Strategy existing API/service/component 与既有 Provider/worker fixture | Script Writer/Prediction task 无法在当前已授权 Provider 上取得 completed snapshot，或无法在内部 review sink 完成可清理 job 时由 Reports/Provider owner 解除；不得用手写 ROI、直接插库或兼容成功伪造 | DELETE Strategy Unit、PublishingJob、Creation/Offer；逐项 GET 404；PredictionSnapshot 随 Creation 精确清理 |
| `UI-01` | 先点击发布页并复读既有 `dam-integration-status`；仅当 `mode=real`、`ready=true`、`media_reference_enabled=true` 时检查现有 source/Asset card 的 token、focus-visible、active DOM，随后刷新复读。其他真实返回必须记录 UI/API 状态为 `blocked`，不得继承静态 finding 或点击引用按钮 | Publish UI/design-system 与 Content acceptance | 若唯一可验证 source-card 仍受 DAM real-only capability 限制，DAM owner 提供 real binding/fixture 后重放 | 只读 UI；复位焦点/viewport/storage；不造来源素材或外发 |
| `AI-SCENE-01` | 既有 scene 保存后执行安全 AI action；SSE/API/DB terminal 与既有安全 `model.selection` trace 共同证明所选 `assistant` scene/model 生效，随后恢复并复读原 scene。trace 只允许 scene/model，不得记录 URL、key 或请求正文；内部 gateway 的 Provider 失败必须保持稳定业务错误，不能被日志代码异常遮蔽 | Existing Provider resolver, Settings scene API, acceptance fixture | Provider owner 保证 `has_key`、approved、scene binding 与 Workspace authorization 可取得真实 terminal | 恢复原 scene/config；删除临时 thread/Offer/TaskRun，GET 404；不记录 secret |
| `ASSET-AI-01` | 上传临时图片并重新识别：成功须有非空 tags/confidence 与 `done/completed`；无效 scene/模型须 `failed`、清空 stale AI 字段并通过既有 retry 复读。`AssetProcessingJob.started_at/finished_at` 必须与当前无时区列一致，不能因 UTC-aware 值使 TaskRun 永久 `running` | Asset service, worker, existing Adapter/TaskRun lifecycle | Provider owner 保证 `asset_tagging/vision_llm` binding、authorization 和 worker decrypt material 一致；若上述已有运行时完整但时间契约失败，Content Asset owner 修复同一 service | DELETE Asset、TaskRun、Offer/文件，API/DB/UI GET 404 |
| `DCI-MCP-02` | 现有 scoped disposable token 对 exact `/mcp` 的 JSON-RPC `initialize` 协商成功；删除后同 token 失效。无 token `401` 为独立 `DCI-MCP-01` 负向链 | Existing MCP server/token API/Nginx upstream | exact `/mcp` 未指向既有 MCP upstream 时由 Content API/Nginx owner 先修复同一代理 | finally DELETE token，token list 无该 ID，旧 token 请求 401；记录仅 token ID/HTTP/trace |

本表不授权外部发布、DAM 审批、平台登录、Provider control plane 改写或将 Golden 数据作为 fixture。`docs/Content/25-*` 与浏览器验收手册仍由 main-audit owner 管理；本 change 先在本文件和 OpenSpec 更新统一口径，取得其 lease 后才同步全局矩阵。

### 7.1 本轮文件范围与租约

- Golden Cookie 测试前置仅限 `scripts/golden-acceptance.ps1` 的进程内 `ACCEPTANCE_EMAIL` 投影：它必须与私有卷的 Golden password 属于同一既有帐号，finally 恢复调用前环境；不写认证文件、不改 API 认证链。
- Provider fixture 的 DB 复读固定为宿主已有 `psql` 到本 Compose 已映射的 Postgres 端口；连接参数仅由 `golden-acceptance.ps1` 从既有 Compose 私有运行时进程内投影，并在 finally 清除。不得在 Playwright 中反复启动 Compose Go client、不得写入密码或把 DB 复读替换为 mock/API 代替。
- 已复现的 `ASSET-AI-01` 运行时根因：当前数据库的 `asset_processing_jobs.started_at/finished_at` 为无时区列，而既有 `AssetService.run_parse` 写入 UTC-aware 值，asyncpg 在提交 `processing` 状态时拒绝该值，导致 Asset=`pending`、TaskRun=`running`。最小修复只在同一 service 将这两个 job 生命周期时间规范为 UTC-naive；不改 Provider、ORM 或迁移。
- 第二次真实 Provider 连接失败证明另一个同一链路缺口：Asset handler 的 rollback 会使已载入的 `TaskRun` 过期；`task_service._run_task` 的 except 随即访问旧对象，触发 `MissingGreenlet`，使已失败的 Asset 对应 TaskRun 保持 `running`。最小修复只在该既有 error branch rollback 后按原 ID 重新读取 TaskRun，再按原 retry 状态机落为 `failed` 或 `pending`；不吞掉 Provider 错误、不新增任务状态机。回归断言覆盖 rollback/refresh 后的 failed terminal。
- 角度一只读取或最小修正既有 `frontend/tests/content-surface-coverage-gap-acceptance.spec.ts`、`frontend/tests/content-partial-capability-acceptance.spec.ts`、`frontend/tests/workshop-brand-knowledge-acceptance.spec.ts`、`frontend/src/app/(dashboard)/content/{offers,reports,publish}/page.tsx` 和既有 `contentApi` helpers/`Pager`。
- 角度一、二的 DB 复读共用单一 `frontend/tests/acceptance-postgres.ts` 测试适配器；它只读取上述进程内 `ACCEPTANCE_PG*` 运行时参数并调用宿主已有 `psql`，不创建 client、store、DTO、持久化配置或 mock。
- 角度三的 canonical MCP operation 复用同一 DB 适配器，仅复读 disposable token 行的存在与删除后为零；`raw_token` 只停留在本次浏览器进程变量，禁止出现在 trace、JSONL、日志或页面截图。
- `OFFER-10` 复用同一 canonical runner 和 Offer API：仅在 Golden workspace 初始总数小于页面大小时创建 `page_size + 1` 个带本 run 前缀的 Offer；先真实点击第二页，再由既有 DELETE API 清掉第一页临时项，并在第二页通过现有“删除”按钮删除最后一个临时项以触发 `Pager` 的真实页码钳制。初始总数不满足隔离前置时不得触碰既有 Offer，记录真实失败而不是删除历史数据。
- 若浏览器进程在清理 promise 建立前中断，重放前只允许通过 `CANONICAL_CLEANUP_OFFER_PREFIX` 指定上一 run 的精确前缀；runner 仅对该前缀逐 ID 调用既有 DELETE 并复读 404/DB zero，随后才重新读取隔离前置。不得按模糊名称或全表清理。
- `REPORT-02` 的 immutable fixture 由本 run 创建一条 Offer，并通过现有 Script Writer API/service 生成绑定 Creation 和 `predict.oransim` task；真实 Provider 的同步生成请求允许受限 90 秒，随后必须等待 API/DB 复读到 completed `PredictionSnapshot`，只使用返回的 `prediction_snapshot_id`，禁止手写 ROI、直接插库、mock、fallback 或把 failed snapshot 当成功。超时仍须记录为 `failed` 并复读零残留。报告前置还须记录 source platform、metrics 的 snapshot ID 与 immutable binding 是否一致，聚合响应是否按 Creation/Job 命中。随后创建一个本 run 的 Feishu-bot review channel，endpoint 固定为现有 Compose 内部 acceptance sink，禁止复用任意已存外部 channel；只执行内部 review delivery、兼容模式既有 confirmed 状态复读和手工 metrics 回流，不执行 dispatch、平台登录或外发；Strategy Unit、PublishingJob、Creation、Offer、channel 均按 ID DELETE 并复读 404/DB zero，PredictionSnapshot 随 Creation 精确清理。
- `AI-SCENE-01` 的 runtime trace 固定复用既有 PI trace allowlist：API 已解析的 adapter 只经现有 `config_id`、`model_override` 传给 PI；PI 在 gateway 已接受真实流后仅记录 `span=model.selection`、`operation=assistant.scene`、`model`。gateway 的错误分支使用模块 logger 记录脱敏错误码并返回既有稳定错误；不得输出 Provider URL、key、请求正文或新增 trace store/endpoint。
- 角度二只读取或最小修正既有 `frontend/tests/ai-provider-surface-acceptance.spec.ts`、`apps/api/content/app/application/asset_service.py`、现有 Settings/Provider API 与 worker/Compose projection。
- 角度三只读取或最小修正既有 `frontend/tests/canonical-real-rerun-20260824.spec.ts`、Settings MCP token API、`docker/content/nginx{,.dev}.conf` 和现有 MCP server；不创建 token store/server/client。
- 在取得主审计 lease 后，已将本 change 最新四态与责任/解除/清理口径同步到 `docs/Content/25-UNIFIED-AUDIT-LEDGER-20260824.md` 与 `docs/playbook/browser-click-acceptance.md`；OpenAPI、handover 与 DAM owner 文件仍不在本轮写入范围；canonical run JSONL 仅追加。

## 8. 2026-08-26 本 change 最新 canonical 结果

以 `runs-20260825.jsonl` 的 latest-per-ID 读取本 change 的十个历史 `failed`：`verified=9`、`failed=0`、`blocked=1`、`tested=0`。

| 状态 | ID | 证据与清理结论 |
|---|---|---|
| `verified` | `AI-SCENE-01`、`ASSET-AI-01` | 真实 scene/model selection trace、Asset success/fail-closed terminal、API/DB/刷新及 scene/fixture 恢复完成 |
| `verified` | `BRAND-02~05` | Offer-scoped BrandKit、子资源/voice job 的真实点击、终态与 DELETE/404/DB=0 完成 |
| `verified` | `DCI-MCP-02` | Settings 点击、scoped token `initialize=200`、独立无 token `401`、撤销后 `401`、DB=0 完成 |
| `verified` | `OFFER-10` | 第 2 页点击、末项 UI 删除后目标页强制复读、刷新、所有临时 Offer DELETE/404/DB=0 完成 |
| `verified` | `REPORT-02` | Script Writer completed snapshot、platform alias binding、报告筛选/刷新、Strategy Unit 和所有内部 fixture DELETE/404/DB=0 完成 |
| `blocked` | `UI-01` | 发布页与 integration-status 均为 200，但真实返回 `mode=compat`、`media_reference_enabled=false`，来源卡按现有门禁未渲染；owner=`DAM integration/UI owner`；解除：已有 real binding 与 source-media fixture 授权后只读重放 |

外部 DAM 项保持 `blocked`，不执行审批、外发或发布：`A11Y-01` 需 real-only keyboard harness；`CAP-GATE-04` 需 manifest/provider/IAM/secret/observability；`PUBLISH-07` 需同一 real delivery 前置。owner 均为 DAM integration owner；解除后只可在已授权 existing fixture 上重放。

本节固化 change-local 结果，并已在取得主审计 lease 后同步 106-ID global projection/matrix/playbook：最新投影为 `verified=98`、`failed=0`、`tested=0`、`blocked=8`。OpenAPI、handover 与 DAM owner 文件未改写。JSONL 已逐项追加，解析和 credential marker 检查均为零异常。

### 8.1 验证与残留

- 通过：受影响 Python acceptance 13/13、frontend targeted lint/typecheck、PI runtime build、OpenSpec strict、frontend webpack production build、真实 Compose/Golden Cookie Chromium 十项重放。
- 全量 frontend lint：未通过，限 4 个未修改 DAM owner 页面中的 9 个 `no-explicit-any` errors（另有 19 warnings）；本 change 不取得 DAM 文件写权限。
- 默认 Turbopack host build：Windows workspace-root 解析失败，现有 `turbopack.root` 已正确；同一源码的 Compose frontend build 与 host webpack production build 通过。
- 已清理：认证 state、fixture state、临时 SQLite、Offer、BrandKit、Asset、TaskRun、Creation、PublishingJob、Strategy Unit、MCP token 均无残留。未引用 Playwright screenshot 目录仍在 `frontend/test-results/canonical-real-rerun-20260-98bf3-state-from-fresh-operations-chromium`；执行器拒绝删除命令，解除条件为在同一工作树删除该精确目录。它不包含认证 state，也不是 canonical evidence。
