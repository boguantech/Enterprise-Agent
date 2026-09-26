# Design: 收敛未接线端点与控件接线缺口

## 背景与问题定性

本轮浏览器验收（run `acceptance-noev-1789819201880`）首次为 26 个「从未执行」ID 取证，暴露出**四类产品承诺与后端事实不一致**的状态。它们不能用任何一端的单独结论关闭：

| 类别 | 事实 | 为什么不能单独关闭 |
|---|---|---|
| 后端有、前端无 | 6 个治理端点全部 200，前端零调用方 | "后端存在"不构成产品能力（卡片明确禁止） |
| 前后端都有、无人用 | 非流式孪生、DAM proposals、成片 review-task | 同族路径并存违反"只有一种实现" |
| 有代码、路径错 | `dam_iam_client` 路径不匹配且无 import 方 | 静态签名正确不等于调用可达 |
| 有控件、无行为 | Eye 控件弹硬编码不可用；`href="#"` 死链 | 可点击控件承载恒不可用文案，本身就是缺陷 |

本 change 的判定原则统一为：**每一处收敛为"真实接线"或"移除承诺"二选一，不留第三种含糊状态。**

## 关键决策与依据

### 决策 1：区域分区（收敛 vs 新增）

change 内部分两个区域，因为两者的**语义性质不同**：

- **区域 A 收敛**：修正"已有 spec 的偏差"。改的是实现与既定期望不一致之处。
- **区域 B 新增**：引入新的用户可见能力。需要新的 requirement，且**触发跨域合同同步义务**。

若不分区的后果：新增能力会悄悄进入，而跨域合同文档仍写着"只有两条下载链路"——这正是本仓 2026-09-19 已发生的 `media.tags_changed` 单边升级踩过的坑（Content 提前改 D3 而 dam-api 镜像滞后，导致 DAM 标签事件首次投递即 422 进死信）。

### 决策 2：`contract_version` 保持 `dam-content.v1`

`DAM 侧实现使用说明.md` 允许两条路径："提升 `contract_version` 或通过兼容字段扩展"。

选择**加法扩展**，因为文件夹下载是**纯新增端点**：
- 不修改任何既有 payload 形状（D-05/D-08 单文件下载的字段一个都不动）；
- `contract_version` 是 `Literal["dam-content.v1"]` **硬编码在 6+ 处**（`schemas/dam_integration.py` 6 处 + `config.py:115`），升 v2 需要两侧同步改动，且重现跨域镜像不同步的风险；
- 按既有惯例，链路以 `D-xx` 编号在合同中登记，本项作为 **D-05 子章节**扩展。

### 决策 3：移除路由前必须做调用方扫描

所有"移除"类任务的前置是**可复现的调用方扫描**，不是"看起来没人用"。本轮已完成的扫描结果：

| 目标 | 扫描结果 |
|---|---|
| `/apps/topic-studio/run`、`/ai/script-writer`、`/ai/script-writer/generate` | 前端只调 `/run/stream` 与 `/generate/stream` |
| `/ai/status` | 无任何前端或后端调用方 |
| `/apps/asset-tagging/content-forms`、`/campaign-types` | 无 HTTP 调用方，但**底层函数被 `prompt_builder.py:754-763` 与 MCP 直接引用** |
| DAM `proposals` 6 条 | 无调用方，`dam.dam_proposals` 记录数 0 |
| DAM `videos/{id}/review-task` | 无调用方（含 dam-proxy 与 dam_contract） |
| `dam_iam_client` | **零 import 方**，零测试 |

关键区分：`content-forms` / `campaign-types` 的**价值在 application 层**（prompt_builder 与 MCP 依赖），HTTP 路由层是多余的暴露面。故只移除路由，**保留函数**。MCP 的 `get_app_config("asset_tagging")` 走 application 直调，不依赖 HTTP。

### 决策 4：治理面脱敏在服务端做

用户口径："只希望出现配置/选项等，严禁路径/业务文案/英文大段字段（面向非技术运维人员）"。

实测问题数据：
- `output_summary` 有**两种形态**：JSON（`{"changed_count":6,"result":"applied"}`）与裸内部路径（`/uploads/generated_images/<offer>/<hash>_<job>.png`）；
- `request_summary` 含 `selling_point` 等业务原文；
- `providers` 返回 `credential_keys: ["api_key","base_url"]`。

脱敏**在服务端投影层做**（`_audit_response`）而非前端过滤，因为：前端过滤意味着敏感数据已经过网，且任何新客户端都会绕过。

### 决策 5：文件夹下载统一走异步

现状逻辑是**反的**：只有 `total_size > 2GB` 走异步打包，小于则 503。而 `dam-folder-worker` 经查是**真的**（`claim_pending_task` 租约抢占 → `build_archive` 真实 zipfile 打包 → `multipart_upload_file` 传 OSS → `finish_task` 落 `zip_storage_key` + `zip_size`，轮询 5 秒，含租约续期与失败终态）。

改法：**删除阈值分支，所有尺寸走异步任务**。这样 small/large 行为统一，且不需要新写同步 ZIP 路径（同步打包会让大文件卡住 HTTP 请求）。

### 决策 6：批量下载走前端串行，不新建后端能力

`batch-download-link` 是无条件 `503 BATCH_DOWNLOAD_PROVIDER_UNAVAILABLE` 的**刻意防御性占位**——代码注释明写"无真实 OSS 时明确拒绝，不创建伪任务/URL"。它**无任何打包实现、连 worker 都没有**。

选择前端串行逐文件，因为它同时解决第二个问题：**资源类型判定必须唯一**。`/dam/audits` 按类型分流、`/dam/videos` 恒用成片端点、`/dam` 恒用素材端点——三页对同一对象会得到不同端点（CONSIST-02 的根因）。批量若各页各自循环，会把这个问题复制一份。

故抽出**共享下载判定 helper**，单对象、批量、三页全部复用。

### 决策 7：预览经 D-05/D-08 短期访问链路

查明的事实链（**初版判断有误，此处为修正后结论**）：

- `videos._to_response` 的 `video_url = get_preview_url(...)` 确实是可用预签名 URL，但该构造器**只被 `PATCH /videos/{id}` 使用**；
- 列表与详情走的是 `_contract_video_response`，它按合同白名单构造，**不含 `video_url`**；素材侧 `_contract_media_response` 同样不含 `preview_url`，且 `test_boundary_contracts.py:65` 与 `test_media_tags_route.py` **显式断言排除**，把该行为锁死；
- 因此 `video_url` / `preview_url` **前端完全不可达**，且合同层是**刻意**不投影长期预签名 URL（符合 DAM 合同"不将短期预签名 URL 作为长期合同字段"的域边界）。
- **前端对这两个字段零引用**仍然成立——但原因是它们根本到不了前端，而不是前端漏接。

结论：预览 SHALL 走 **D-05/D-08 短期访问链路**（`GET .../media/{id}/download`、`.../videos/{id}/download`），这是前端唯一可达、且与下载同源的预签名 URL。预览与下载 SHALL 复用同一共享判定 helper，使二者不可能出现"预览失败而下载成功"的分叉。

关键澄清：**AI 视觉打标不受抽帧影响**。`ai_vision_client._visual_input` 用 `open_file_stream` 拉原始文件后自调 `ffmpeg -frames:v 1` 抽帧转 base64，走的是独立链路。

用户选择原生播放原视频，接受浏览器拉取原始文件。因此 `get_video_snapshot_url` 保持未实现，不再作为阻塞项。

### 决策 8：D32 成片种子走真实审批链，不直接写库

`dam.finished_videos` 是唯一仍为 0 的 DAM 业务表。补齐方式有两个选项，选择后者：

- ❌ 直接 `INSERT INTO dam.finished_videos`：**被 D32 明文禁止**（"不得直接写库造 confirmed 状态"），且会绕过 `_finalize_upload_task`，使行缺 `checksum`/`etag`，读时触发 `409 STORAGE_METADATA_UNVERIFIED`。
- ✅ 驱动既有上传链：`create_upload_task(resource_type="finished_video", script_ids=[approved])` → 上传真实对象 → `confirm` → DAM 自行铸出 `FinishedVideo` + `ReviewTask` → 审批至 `approved`。

**依据**：DAM 自己不信任调用方 —— `apps/api-dam/services/upload_task_service.py:323` 在 `source_script.status != "approved"` 时抛 `source_script_invalid`。种子里已有 4+ 条 `approved` 的 DAM 本地 script，该前置天然满足，无需额外造数。

**实现落在既有 `_seed_dam()` 内**（`apps/api/content/app/scripts/demo_seed.py`），复用 `_dam_store_object`（真实写 MinIO）、`_dam_binding`（取 HMAC binding）、`_dam_stable_key`（幂等键），不新建第二套种子机制。

**幂等陷阱**：DAM 铸出行 id 与 storage key，种子无法预知，故对账只能用**自然键 title**。首版实现误把 title 与 `SELECT storage_key` 的结果集比对，导致每次运行都铸出新行（实测连跑两次得 4 行）。已修正为按 title 对账，并加 `demo-seed verify` 断言（每 workspace 至少 1 条成片、无 `pending_review` 滞留）防止回归。

### 决策 9：`/uploads/*` 经同源代理，不改后端下发形状

生成物以相对路径 `/uploads/...` 下发（`image_service.py` 6 处、`video_service.py` 2 处），由 content-api 的 `StaticFiles` 挂载提供（`main.py:686`）。

两个选项：

- ❌ 改后端下发绝对 URL：需引入"前端基址"配置，且要动 8 处下发点与既有字段语义。
- ✅ 在 `next.config.ts` 加 `/uploads/:path*` rewrite：与既有 `/api` 代理同源，**零字段改动**。

**依据（架构差异）**：旧 `docker/content/nginx.prod.conf` 把同源 `location /` 整体 proxy 到 app:8000，API 与前端同容器，故 `/uploads/` 在生产入口可达；当前 unified compose 拆成 frontend(3005) + content-api(8001) 且**无 nginx**，只 rewrite 了 `/api/*` 与 `/health/*`。实测同一 URL：`8001` = 200、`3005` = 404。按 D9 验收入口是 3005，故验收环境下必然不可达。

### 决策 10：`/mcp` 纳入同源 rewrite

MCP Streamable HTTP 服务端**已挂载**（`main.py:886` 处理 `/mcp` 与 `/mcp/`，`:907` 处理 SSE 传输），只是同源入口未转发，导致 `POST /mcp` 经 3005 返 404（直连 8001 返 401，证明服务端存在且鉴权生效）。

选项：把 MCP 挪到 `/api/v1/mcp`（改服务端挂载点，破坏既有 MCP 客户端）vs 在 rewrite 加 `/mcp`（零服务端改动）。选后者。

**依据**：`MCPTOOL-01/02` 卡片的 blocked 分支明确针对"`/mcp` 未在同源入口暴露"。这是 D9 入口口径与 MCP 挂载点之间的缺口，不是服务端能力缺失。

### 决策 11：分页排序必须有全序 tiebreaker

所有 OFFSET/LIMIT 分页查询只按 `created_at` 排序。批量写入的行时间戳并列，Postgres 对并列行可任意返回物理顺序，于是**同一 `?page=N` URL 每次返回不同行**。

**决定性证据**：对固定数据集连发 6 次相同的 `?page=2` 请求，前 5 次返回 `...-c-000`（id `30bd93f0`），第 6 次返回 `...-c-002`（id `041e6d09`）。行确实不同，非标签差异。

**修法**：在排序键追加唯一的 `id`。已修 4 处：`publishing_repo.py:100`（`/publish/jobs`）、`creation_repo.py:69`（`/creations`）、`asset_repo.py:58/140`（`/assets`），另附 `api/publish.py`（DAM 专用端点）与 `api/dam_proxy.py`（脚本列表）。

**同类风险未修（登记备查）**：`asset_repo.py:264/273`、`brandkit_repo.py:50/76`、`knowledge_repo.py:101`、`offer_repo.py:33` 同样只按 `created_at` 排序且参与分页，具备同一缺陷条件；未观察到实际错位，故未改，避免超出本 change 范围。

### 决策 12：`image-jobs/brief` 只修运行时配置缺失，不改同步语义

**根因是运行镜像缺 `next.config.ts`，不是业务错误，也不是超时值配得不够大。**

实测：直连 `8001` 返回 `201`（68.6s）；经 `3005` 返回 `500`（30.03s）；frontend 日志为 `Failed to proxy ... Error: socket hang up / code: 'ECONNRESET'`。

排查过程与结论（**前两次判断都是错的，留痕以免重蹈**）：

| 判断 | 实测结果 | 结论 |
|---|---|---|
| ① "同步长请求本身失败" | 直连 8001 = 201 / 68.6s | ❌ 业务侧正常 |
| ② "代理超时值不够大，配 `proxyTimeout` 即可" | 配了 `300_000` 后**行为完全不变**，仍 30.03s | ❌ 值没生效，但当时未察觉 |
| ③ **运行镜像缺 config 文件** | 注入诊断后实测：`"proxyTimeout" in config.experimental` = **true**，但 `config.experimental.proxyTimeout` = **undefined** | ✅ 键存在、值丢失 |

机制：`next start` 在**运行时**重新读取 `next.config.ts`。`frontend/Dockerfile` 的 runner 阶段只从 builder 拷贝 `.next` / `public` / `node_modules` / `package.json`，**没有 `next.config.ts`**。找不到文件时 Next 用 schema 默认值兜底，而 `proxyTimeout` 的默认是 `undefined`（`config-shared.js:213`），于是 `proxy-request.js:33` 的 `proxyTimeout || 30000` 回落到 **30s**。

这解释了全部观察：构建产物 `required-server-files.json` 里确实写着 `300000`（构建阶段 config 在场），而运行时读到 `undefined`。

修法：在 runner 阶段 `COPY --from=builder /app/next.config.ts ./next.config.ts`。实测修复后 `3005 -> 201 / 68.23s`。

**独立验证**：为排除"proxyTimeout 机制本身失效"的可能，曾用 Next 自带的 `next/dist/compiled/http-proxy` 加一个 40s 延迟的上游做对照：`proxyTimeout: 60000` → 200（40.0s）；传入真实配置值 `300000` → 200（40.0s）。机制本身有效，问题只在值没进运行时。

**风险（已知并接受）**：同步等待 68s 的 HTTP 请求本身就是反模式 —— 占用连接、用户无进度反馈、代理与上游任一侧抖动都会失败。本 change 只止血使其可达，**异步化（创建即返 `task_id` + 轮询）登记为后续 change**，理由：那是 API 形状变更，需前端配合，属区域 B 口径，不应与止血混在一个 change 里。

## 风险与缓解

| 风险 | 缓解 |
|---|---|
| 移除路由破坏外部集成方 | 全部移除项均经调用方扫描确认零引用；DAM 侧文档明确合同只覆盖 D-01~D-05 等已登记链路，`proposals` 不在其中；移除同步更新 OpenAPI 基线与合同文档 |
| 治理面暴露过多能力 | 6 端点保持 global-admin-only（实测 workspace_admin 一律 403）；脱敏在服务端做；写操作给出后果提示 |
| 文件夹下载对大量文件造成存储压力 | 延迟加载：只有在页面加载时创建一个 task 才会生成；用户需主动触发下载 |
| 前端串行批量下载对大量文件较慢 | 前端串行不阻塞主线程；UI 需给出进度反馈 |
| 本地已有 135+ 未提交文件，子 agent 并行写冲突 | 按职责拆 4 个子 agent，文件边界不重叠（见 tasks.md 各组范围声明） |
| **C1** 种子幂等失败导致 `finished_videos` 每次运行翻倍 | 对账键必须用 DAM 可预知的自然键（title），不能用 DAM 铸出的 storage key；`verify` 加"无 `pending_review` 滞留 + 每 workspace ≥1 条"断言锁死 |
| **C1** 审核回调触发 Content 侧下游副作用 | 种子的成片 `source_domain="dam"`（本地 script 分支），不经 Content 侧回调；实测 `errors:[]` |
| **C2/C3** rewrite 扩大代理面带来越权风险 | 两者都只是把已存在的同源服务转发出去：`/uploads` 是 `StaticFiles` 只读挂载，`/mcp` 服务端自带 token 校验（`_mcp_token_check`）；不新增鉴权路径 |
| **C4** 同步长请求占用连接 | 已知并接受为**止血**；根治手段（异步化）在决策 12 的风险段登记为后续 change |
| **C4** 运行镜像缺 `next.config.ts` 会让**其它**运行时读取的配置项同样静默回落 | 这是本轮的实际根因，且影响面不限于本项：任何在服务器运行时读取的配置（rewrites 用构建产物不受影响，但 `experimental.*` 这类运行时消费项会）都可能被默认值覆盖。已补 `COPY next.config.ts`，但**未逐项审计其它运行时配置项**是否也被静默回落 —— 建议后续按同一手法核查 |
| **C5** 只修 4 处、同类风险仍有 5 处未修 | 已在决策 11 列明未修位置；未观察到实际错位，且扩大修改面会超出本 change 范围 |
| **D1** 改归约口径使历史计数变化 | §9.3 改为"真实性优先"原则并记录"修正了什么错误"；不删除任何历史证据行（append-only 不变） |
| **D2** 改 spec 判据可能掩盖真实缺陷 | 判据必须对齐卡片原文（`verified` 含"明确 unavailable 业务态"），并把"enabled + 硬编码不可用弹窗 + 0 请求"仍判 `failed` |
| **D3** 6 个 ID 的底账 `verified` 本身可能无当轮证据 | 重取证据而非直接采信底账；新 spec 走真实点击 + HTTP + DB 复读 |
| **C6** 降低门槛严格度会掩盖真实滞留 | 判据未放宽到"不检查"，而是换成**语义正确**的检查：孤儿抓的正是 `ISSUE-20260919-006` 的真实缺陷，未终态抓的是卡住的运行；三个分支各以注入合成缺陷验证会触发。旧判据的问题不是"太严"而是**不可满足** |
| **C6** 源/副本一致性排除稿源会掩盖真实不对称 | 只排除**单侧**稿源 `demo_chain`；`demo_seed` 两侧对称写入故仍计入，实测两侧 `creations=6`、`publishing_jobs=3`，比较非空。**曾误排除两者致退化为 `0 == 0`，已留痕于决策 13** |

## 与既有 change 的关系

- 本 change **不修改** `add-domain-scoped-access-and-unified-identity` 交付的域授权模型与 `content_role → dam_role` 映射。
- 本 change 覆盖 `close-content-canonical-audit-failures` 未闭合的部分 §5 缺口项；后者的 `[问题2][FE-CONTRACT-02]` 等阻塞项仍按其自身 owner 处理。
- 本 change 完成后，`docs/playbook/browser-click-acceptance-human.md` 的 138 项矩阵 SHALL 无 `no_evidence`。
- 区域 C/D 与 `close-content-canonical-audit-failures` 的关系：后者未闭合的 §5 缺口项由本 change 的区域 A/B 覆盖；区域 C 修的是复核中**新发现**的缺陷（分页确定性、代理超时、可达性），区域 D 修的是**验收结论本身**能否反映真实状态。两者都不改变后者已登记的 owner 归属。

## 本 change 的自纠记录

本轮复核推翻了本 change 自身的三处结论，逐条留痕以免后续重蹈：

| 原结论 | 实际情况 | 处置 |
|---|---|---|
| §9.12 登记 `ORPHAN-06`「已接线到详情页」 | tasks.md 与 4 份 delta spec **均无该条目**，实际未实施 | 补 spec + task §4b 后由子 agent 实施；登记 `ISSUE-20260920-045` |
| §9.12 登记 `WIRING-01/02`「改接后端已返回的 `video_url`」 | `video_url` 只被 `PATCH /videos/{id}` 使用，列表/详情按合同白名单不含该字段，前端**完全不可达** | 决策 7 已修正为走 D-05/D-08 短期访问链路；登记 `ISSUE-20260920-040` |
| 「D 组 10 项 blocked 于 DAM 种子缺失」 | DAM 种子**已执行**（`media_files`=42 等），仅 3 项仍受 `finished_videos`=0 约束，其余 7 项的 `blocked` 来自 spec 写死了过期理由 | §0.2.2 达成度审计 + 区域 D2 修判据 |
| **§9.1 门槛「非 `system` TaskRun 必须为 0」** | 该判据**与 D19/D27/D32 结构性冲突**，且我一度把由此产生的 8 条 TaskRun 误判为"自己测试的残留"并准备删除 | 决策 13：判据改为引用完整性 + 终态（见下） |
| **「C 类 4 项均为真实产品缺陷」** | **4 项里 3 项定性错误**：`ASSIST-05` 是部署缺口（`pi-runtime` 未进根 compose）、`CONCUR-01` 与 `STUDIO-05` 是验收 spec 自身缺陷。原登记 `ISSUE-20260920-047/048` 的根因是**猜测性归因**（"工具未注册/Provider 未返回可用终态"），不被证据支持 | 见下方决策 14；`047` 改 `class=environment`、`048` 改 `class=test`，并登记 `055`（跨 spec 产物依赖伪装成产品失败）与 `056`（`pi-runtime` 部署缺口） |

共同教训：**登记与事实不符**是本仓的重复故障模式 —— 四次都发生在"把计划/推断当成已完成状态写进文档"或"把未知状态归因于最近的已知原因"。因此区域 D 的 requirement 明确要求：阻塞必须由真实探针当场判定，不得写死。

### 决策 13：`golden_seed verify` 的 TaskRun 判据改为引用完整性，而非"必须为 0"

**触发**：本轮收尾时 §9.1 门槛报 `不得保留历史 TaskRun`。第一反应是"我先前 C4/C5 探测留下的残留，删掉即可"——**该判断错误**。实测 8 条全部指向仍存在的业务行（0 条孤儿）：7 条 `predict.oransim` 属于 `demo_seed`(4)/`demo_chain`(3) 的 Creation，1 条 `dam.review.submit` 属于 D32 的 C-01 提交链。

**为什么是结构性冲突**：D19 规定演示数据集**后置**注入（在 `golden_seed` 之后）；D27 要求真实调用 Oransim 生成预测快照；D32 要求驱动真实审批链。二者按构造必然各产生 TaskRun。于是"非 system TaskRun 必须为 0"**只在演示数据集存在之前**成立 —— 一个在验收所需状态下达不到的门槛，不能为需要该状态的轮次把关。

**为什么不能靠删行绕过**：删掉那 7 条预测 TaskRun 会让 `demo_seed`/`demo_chain` 的 Creation 报出的 `prediction_status` 由 `completed` 变成 `pending`（`api/creations.py:65-69` 只对 `manual`/`content_studio` 豁免），即**伪造状态** —— 正是本节表格里反复出现的同一故障模式。故删行不是"清理"，是制造假象。

**修法**：判据拆成两条，只禁止真正滞留的行：

1. **孤儿**：非 `system` TaskRun 的 `entity_type`/`entity_id` 必须指向仍存在的业务行。这正是 `ISSUE-20260919-006` 的真实缺陷（1 条 creation 已删的 `predict.oransim` 残留），修正后的判据**仍然抓得住它**。
2. **未终态**：不得存在 `pending`/`running` 的非 `system` 行。

`entity_type` 未在 `TASK_RUN_ENTITY_MODELS` 中登记时**直接报错**，迫使新增任务化实体被显式登记而非静默漏检。报告新增 `orphan_task_runs` / `stalled_task_runs` 两字段（通过时均为 0）。

**同类判据的连带修正**：源/副本一致性检查（`副本业务关系不完整`）同样被 `demo_chain` 的单侧写入触发 —— 它按设计只写非测试的副本 Workspace（`prediction_service` 拒绝在测试 Workspace 跑 Persona）。此处**只排除 `demo_chain`**：`demo_seed` 两侧对称写入，仍计入检查。

> **一处已避免的自我伤害（留痕）**：第一次修正时把两个稿源都排除了，门槛随即通过 —— 但 `creations` 与 `publishing_jobs` 两侧都变成 `0 == 0`，**检查静默失效**。这正好复现了决策 12 表格里"③ 值没生效但当时未察觉"的同类错误：门槛变绿不等于判据仍在工作。改为只排除单侧稿源后，两侧为 `6`/`3`，比较非空。三个检测分支（未登记类型 / 孤儿 / 未终态）均以注入合成缺陷的方式**逐个验证会触发**，而非仅看绿灯。

### 决策 14：`blocked`/`failed` 的定性必须先查证到代码或配置行，不得作猜测性归因

**触发**：§9.11b 的 triage 把 4 项失败的初判为"真实产品缺陷"。逐项查证后 **3 项定性错误**：

| ID | 初判 | 查证后 | 决定性证据 |
|---|---|---|---|
| `ASSIST-05` | product | **environment（部署缺口）** | `PI_RUNTIME_URL` 无任何 env 源设置，取 `config.py:88` 默认 `http://pi-runtime:8787`；该服务**不在根 compose**（`grep -c pi-runtime` = **0**）；content-api 内 DNS `gaierror -5`；`ConnectError` 被 `assistant_service.py:383-392` 捕获后 yield error，`_safe_action_error` 返回类名 → SSE 体恰为 `{"message":"ConnectError"}` |
| `CONCUR-01` | product | **test（探针时序）** | 停止控件**存在**（`content/assistant/page.tsx:579-583`，且已在部署产物中）；spec 用 `dblclick()` 后 `waitForTimeout(3000)` **单次采样**，采样点落在流结束**之后**（trace 实测该流仅 1172.9ms）。同卡另一探针 `toBeVisible({timeout:20_000})` **通过**，反证控件存在 |
| `STUDIO-05` | product | **test（文件名过期）** | 消费者 `canonical-real-rerun-20260824.spec.ts:69` 指向 `workshop-studio-right-codes-evidence.json`，真实生产者 `workshop-studio-image-provider-acceptance.spec.ts:9` 写的是 `workshop-studio-image-provider-evidence.json`（**该文件已存在**）。旧名来自本仓**已不存在**的同名 spec，只残留在另一 worktree |

**为什么这是本 change 必须处理的**：这三项**都不是**产品缺陷，却被写成产品缺陷。若照初判派子 agent 去"修 assistant runtime / 加取消控件 / 修图片链"，会得到三处**无必要的产品改动**——正是用户反复禁止的"重复造轮子"。而且 `ISSUE-20260920-047` 的原始根因写作"未定位…或 Provider 未返回可用终态"，是**猜测被当成结论**；同一轮 content-api 日志里有 `POST https://api.deepseek.com/chat/completions 200 OK`，Provider 完全可达。

**规则（并入 §9.11b 取证纪律）**：
1. 记 `blocked`/`failed` 前必须把根因落到**具体文件行或配置键**；做不到就写 `unknown` 并保持 `tested`，**不得**写一个听起来合理的猜测。
2. 区分三类终态：**产品缺陷** / **验收侧缺陷（spec、探针、夹具）** / **部署或环境缺口**。三者 owner 不同、修法不同。
3. **缺前置不等于产品失败**：证据消费者依赖兄弟 spec 的产物时，文件缺失必须记为"前置未跑"，不得记为产品 `failed`（`canonical-real-rerun-20260824.spec.ts` 的 `throw new Error("provider evidence missing")` 正是此坑，已登记 `ISSUE-20260920-055`）。
4. **`pi-runtime` 的处理有既有先例**：D29 已把 `oransim` 加进根 compose 并生效（容器 `healthy`），§9.10 第 6 行据此判"Provider 类本轮可清除"。`pi-runtime` 是同一根因在 assistant 链路上的残留，故按**同类部署收口**，不归外部阻塞。
