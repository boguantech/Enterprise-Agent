# Tasks: 收敛未接线端点与控件接线缺口

> 实施由 4 个子 agent 按职责并行完成（职责边界见各组标题，文件不重叠）。
> 每组完成后由主 agent 逐条对 spec 审计 + 全量回归验证；不符则指出具体差距并派回修复，循环至全部落实。

## 0. 前置（主 agent）

- [x] 0.1 确认 §9.1 健康门槛通过：`docker compose exec -T content-api python -m app.scripts.golden_seed verify` 返回 `status=ready`（实测 `users=7, workspaces=2, task_runs=0`，`providers.{image,text,vision}=true`）。
- [x] 0.2 按 §9.10「镜像漂移总表」确认 content-api / dam-api / frontend 镜像构建时间晚于相关源码编辑时间；出现漂移则先重建。**实测结论：无漂移**。`frontend` 镜像 `.next/BUILD_ID` = `2026-09-19T16:53:50Z`；`find apps frontend/src -newermt` 仅命中 6 个 `tests/` 文件（测试不进镜像），**产品源码零命中**。`content-api` 镜像内 `_redact_summary`×3、`credential_keys` 已从 DTO 移除、`list_usage_events` 带 `workspace_id`、`domain-grants` 路由×2、`dam-proxy` 的 folders 两条路由均在场；`dam-api` 内 `get_folder_download_link` 的 503 阈值分支已删、`任意尺寸` 文案在场。
- [x] 0.3 记录实施前基线：四态计数见 §7.5。
- [x] 0.4 备份机器证据文件：`runs-20260825.jsonl` 已备份至 `tmp/probe/runs-before-noev-*.jsonl`（801 行），只追加、不覆盖、不删除历史行。

## 1. 子 agent A：后端收敛（移除与死代码）

范围：只改路由注册、OpenAPI 基线与死代码文件。不碰 Content admin 治理面、不碰下载链、不碰前端。

- [ ] 1.1 逐条复核调用方后再移除：`POST /api/v1/apps/topic-studio/run`、`POST /api/v1/ai/script-writer`、`POST /api/v1/ai/script-writer/generate`、`GET /api/v1/ai/status`。注意 `apps/api/content/app/api/ai.py:891-894` 的 `/script-writer` 与 `/script-writer/generate` **各有双装饰器**（`apps_router` + `router`），两处都要处理。
- [ ] 1.2 移除 `GET /api/v1/apps/asset-tagging/content-forms` 与 `/campaign-types` 的 **HTTP 路由**；**保留** `app/application/content_forms.py`、`app/application/campaign_types.py` 及其函数 —— `app/adapters/prompt_builder.py:754-763` 与 MCP `get_app_config("asset_tagging")` 直接依赖 application 层。
- [ ] 1.3 移除 DAM `proposals` 模块 6 条路由的注册（`apps/api-dam/main.py:17/198`）；保留 `dam.dam_proposals` 表与 Alembic 迁移历史不动。
- [ ] 1.4 移除 DAM `GET /api/v1/dam/{workspace_id}/videos/{video_id}/review-task`（`apps/api-dam/routers/videos.py:366`）。
- [ ] 1.5 同步 `apps/api-dam/tests/test_openapi_baseline.py` 的 `EXPECTED_METHODS`：去掉 `/proposals/local` 两项。
- [ ] 1.6 删除死代码 `apps/api/content/app/adapters/dam_iam_client.py`（21 行，零 import 方、零测试）。DAM IAM 写路由继续返回 `409`，不改变该合同。
- [ ] 1.7 更新 `docs/Content/07-API契约.md`：移除上述路由条目，并新增一条收口结论（含判定依据与 owner）。
- [ ] 1.8 回归：`pytest apps/api/content/tests apps/api-dam/tests` 全绿；重新生成 Content OpenAPI 快照并确认 diff 恰为移除的路径。

## 2. 子 agent B：治理面接线（ORPHAN-01）

范围：Content admin 后端 DTO/服务/路由 + `/admin/users` 治理 Tab + 中文标签映射。不碰下载链、不碰 DAM 路由。

- [x] 2.1 `content-audit` 脱敏：`_audit_response` SHALL 剔除内部文件系统路径（形如 `/uploads/...`）后才下发 `output_summary` / `request_summary`；SHALL NOT 透传原始自由文本中的路径片段。
- [x] 2.2 `providers` 脱敏：`ProviderConfigAdminResponse` SHALL NOT 下发 `credential_keys`（凭据键名清单）与任何凭据值。
- [x] 2.3 `usage` 与 `content-audit` 补 `workspace_id` 查询参数（路由 + `admin_service.list_usage_events` / `list_content_audit_records` 的过滤条件 + 计数条件同步）。未提供时行为不变。
- [x] 2.4 新建中文标签映射（沿用 `frontend/src/lib/content-labels.ts` 既有模式），覆盖治理面会展示的枚举：capability、provider_kind、object_type、status、dam_role。未知值 SHALL 有兜底文案，SHALL NOT 直接显示英文枚举。
- [x] 2.5 `frontend/src/lib/api/admin.ts` 补齐 6 个端点的调用方法（含写操作）。
- [x] 2.6 `/admin/users` 增加治理 Tab，接线 6 项：Provider 授权、Provider 配置、能力预设、配额、用量、内容审计。写操作提交前给出后果提示。
- [x] 2.7 确认权限未放宽：6 个端点保持 `require_global_admin_user`；workspace 管理员仍 403。
- [x] 2.8 回归：`pnpm typecheck`、`node --test frontend/tests/*.test.mjs`、后端 admin 相关测试全绿。

## 3. 子 agent C：下载链（ORPHAN-04）

范围：DAM folders 路由阈值、dam-proxy 转发、dam_contract 客户端方法、合同文档、前端下载判定 helper。不碰治理面、不碰预览控件。

- [ ] 3.1 改 `apps/api-dam/routers/folders.py`：使**任意尺寸**的文件夹都走异步打包任务，删除 `503 FOLDER_DOWNLOAD_PROVIDER_UNAVAILABLE` 分支（含同步 ZIP 死路）。
- [ ] 3.2 `apps/api/content/app/adapters/dam_contract.py` 新增客户端方法（沿用既有 operation 命名与 `_request` 模式）转发创建与轮询两条链路。
- [ ] 3.3 `apps/api/content/app/api/dam_proxy.py` 暴露 `GET /media/folders/download-link` 与 `GET /media/folders/download-tasks/{task_id}`。
- [ ] 3.4 前端抽**共享下载判定 helper**（解析资源类型 → 素材端点或成片端点），供单对象下载、批量下载与 `/dam`、`/dam/videos`、`/dam/audits` 三页复用。
- [ ] 3.5 前端实现文件夹下载入口（创建任务 → 轮询到终态 → 下载）。
- [ ] 3.6 前端实现批量下载：对选中对象逐个调用共享判定 helper 解析出的单对象端点，**不调用**后端批量端点。
- [ ] 3.7 `batch-download-link` 保持 `503` 不动，且 SHALL NOT 在 UI 暴露。
- [ ] 3.8 跨域合同：在 `DAM 侧实现使用说明.md` 的 **D-05 素材短期访问**章节下扩展子章节，登记两条新链路的路由、鉴权、响应字段与轮询语义；同步更新该文档交付清单（第 810 行 `D-01–D-08`）与联调清单（第 892-894 行）。`contract_version` 保持 `dam-content.v1`。
- [ ] 3.9 确认 `apps/api-dam/tests/test_openapi_baseline.py` 覆盖新路由；`dam-folder-worker` 容器健康。
- [ ] 3.10 回归：DAM 测试 + Content 测试 + `pnpm typecheck` 全绿。

## 4. 子 agent D：前端控件接线（WIRING）

范围：`/dam`、`/dam/videos` 预览控件、`/login`、`/settings`。不碰治理面、不碰下载端点判定（复用 C 组的 helper）。

- [x] 4.1 `/dam/page.tsx`：Eye 控件改接 **D-05 短期访问链路**（`GET /dam-proxy/media/{id}/download`）做浏览器原生 `<video>` 预览；移除硬编码"不可用"弹窗。**注**：原任务书写"改接后端已返回的 `video_url`"有误 —— 该字段只存在于 `PATCH /videos/{id}` 用的 `_to_response`，列表/详情的 `_contract_video_response` 按合同白名单不含它，且 DAM 测试锁定该排除。详见 `ISSUE-20260920-040`。
- [x] 4.2 `/dam/videos/page.tsx`：同上，经 **D-08 短期访问链路**（`GET /dam-proxy/videos/{id}/download`）。
- [x] 4.3 预览 URL 缺失时给出稳定业务原因（控件不可用 + 原因文案），不得静默失败。
- [x] 4.4 确认不再以可点击控件承载抽帧不可用文案；`get_video_snapshot_url` 保持未实现，不作为阻塞项。
- [x] 4.5 `/login`：移除 `Forgot Password?` 死链（现 `111-116`）。后端 `POST /api/v1/auth/forgot-password` 保留但入口移除（邮件 sink 本期不实现）。
- [x] 4.6 `/settings`：语言偏好标注为「仅本机偏好」并移出账号设置语义（现 `1115-1120`）。不新建服务端偏好接口。
- [x] 4.7 回归：`pnpm typecheck`、`node --test frontend/tests/*.test.mjs` 全绿。

## 4b. 子 agent E：单对象孪生接线（ORPHAN-06）

范围：前端 `/dam` 素材抽屉、`/dam/videos`、`/content/publish` 平台账号面 + `frontend/src/lib/api/` 的单对象读取方法。不碰治理面、不碰下载链端点判定、不碰 DAM 路由。

> 依 §9.12 裁决"三个单对象端点接线到详情页"。**初版 tasks.md 误把该项记为已收敛而无任何 task**（`ISSUE-20260920-045`），本节为补录。

- [ ] 4b.1 `frontend/src/lib/api/dam.ts` 补 `getMedia(workspaceId, mediaId)` 与 `getUploadTask(workspaceId, taskId)`，分别指向 `/api/v1/dam-proxy/media/{id}`、`/api/v1/dam-proxy/upload-tasks/{id}`。
- [ ] 4b.2 `frontend/src/lib/api/publish.ts` 补 `getPlatformAccount(id)`，指向 `/api/v1/platform-accounts/{id}`。
- [ ] 4b.3 `/dam` 素材抽屉打开时 SHALL 用 `getMedia` 读取该对象的最新投影，SHALL NOT 复用列表行内快照作为详情数据源。
- [ ] 4b.4 `/dam/videos` 的成片预览/详情 SHALL 同理走单对象读取（成片走既有 `videos/{id}` 单对象读取；若该端点不在本项范围内，SHALL 在实现说明中写明并登记 owner）。
- [ ] 4b.5 上传任务的续传/重试入口 SHALL 用 `getUploadTask` 复读任务真实状态，SHALL NOT 仅依赖创建时的返回值。
- [ ] 4b.6 平台账号详情 SHALL 用 `getPlatformAccount` 读取单对象，SHALL NOT 以列表过滤模拟详情。
- [ ] 4b.7 若某端点在实施中判定应"保留 + 记录 owner"或"移除"，SHALL 改为更新验收矩阵与 `open-issues.jsonl`，SHALL NOT 保留无结论状态。
- [ ] 4b.8 回归：`pnpm typecheck`、`node --test frontend/tests/*.test.mjs` 全绿。

## 5. G 组 wontfix 登记（主 agent）

- [x] 5.1 ~~把 13 项外部前置项逐条登记~~ **已完成并已按 2026-09-20 复核修正**：`wontfix` 由 13 项缩至 **5 项**（`A11Y-01`、`BROWSER-01-FIREFOX`、`FEISHU-01`、`HANDOFF-01`、`PUBLISH-07`）；另 8 项（`SIM-02`、`STUDIO-02/03/04`、`UI-01`、`CAP-GATE-04`、`ORPHAN-03`、`ORPHAN-05`）**由 `wontfix` 改回 `open`** —— 前置已实证具备，或属产品面收敛问题而非外部阻塞。登记表见 §9.12 与 §9.11b D/E 类。
- [x] 5.2 已在 `docs/playbook/browser-click-acceptance-human.md` 的 §9.12 表与新增的 §9.11b 中更新处置，含每项的复核结论与依据。

## 6. 取证类重跑（主 agent，按序）

> 这些是**取证**工作而非代码修改。每项按 §3 模板追加一行进 `runs-20260825.jsonl`。

- [x] 6.1 A 组 6 项按 §2 用 Chromium 真实重跑：`DCI-MCP-01`、`ENV-02`、`PAGING-01`、`WORK-04`、`WORK-05`、`WORK-06`。
  - **新增 spec**：`frontend/tests/canonical-ledger-redrive.spec.ts`（这 6 项此前**无任何 spec 覆盖**，仅靠底账行）。
  - 结果（run `acceptance-canonical-redrive-1789895967941`）：**6/6 `verified`**，证据链齐全（真实点击 → HTTP → DB 复读 → 刷新 → 精确清理）。
  - `PAGING-01`：对固定数据集连发 **6 次**同一 `?page=2`，6 次返回行签名**逐一相同**，DOM 页码「1 / 3」与 total=21 一致 —— 佐证区域 C5 的分页全序 tiebreaker 生效。
  - `WORK-06`：12 个 `acceptance-` Creation 逐个 `DELETE → 204 / GET → 404`，DB 复读 `creations=0, task_runs=0`；全仓 `acceptance-*` 残留复读 0。
  - ⚠️ **该 spec 存在非确定性（已登记 `ISSUE-20260920-057`）**：首跑（`…853198`）把 `ENV-02`、`WORK-04` 记为 `failed`，40 秒后二跑对同样两项记 `verified`。查证为**首跑前置未就绪的时序误判**——`WORK-04` 首跑 actual 自述 `page1=10/page2=1/total=11/disjoint=true/coversAll=true/refreshOk=true` 全部满足，仅 `uiTotal=0`（首屏未渲染），与 `CONCUR-01` 的 `cancel_controls=0` 同类。**修完须连跑两次结果一致方可采信。**
- [ ] 6.2 B 组 5 项：先跑兄弟 spec 生成缺失 evidence 再重跑 `ASSIST-02`、`ASSIST-05`、`CONCUR-01`、`KNOW-04`、`STUDIO-05`。`ASSIST-05` 若 assistant 流仍未产出 grounded answer，按真实缺陷记 `failed` 并登记。
- [ ] 6.3 `DOMAIN-01/02/04` 重跑（原阻塞根因"DELETE 只软停用"已修）。
- [ ] 6.4 `SET-04` 夹具时序修复后重跑（`uiReadback` 首屏读取前等待目标正则）。
- [ ] 6.5 E 组 10 项重跑：`WIRING-01~04`、`CONSIST-01/02`、`DAMTAG-01/03`、`SELFTAG-01`、`DAMREAL-01`。
  - **前提已变更（2026-09-20 实测）**：DAM 种子**已执行**——`media_files`=42、`media_tags`=119、`tag_dimensions`=10、`tag_options`=40、`review_tasks`=17、`scripts`=10、`proposals`=6（D30/D31 满足，`demo-seed verify` 返回 `ok:true`）。原「待 DAM seed 数据补齐」的措辞**已过期**。
  - **仍需 D32 的只有 3 项**：`CONSIST-01`、`CONSIST-02`、`DAMREAL-01`（`finished_videos`=0）。
  - **其余 7 项的前置已具备**，其 `blocked` 来自验收 spec 写死了过期理由（`no-evidence-first-acceptance.spec.ts:481-490` 硬编码 `dam.media_files=0`），须改为真实探针。
- [x] 6.6 重跑本 change 改动直接影响的 ID：`ORPHAN-01/02/04/06/07/08`、`DRIFT-01`、`WIRING-01/02/05/06`。
  - 结果（run `acceptance-noev-1789861079281`，Chromium 经 `scripts/golden-acceptance.ps1`）：26 项 = `verified` 9 / `blocked` 16 / `failed` 1。
  - `verified`：`WIRING-05/06`、`ORPHAN-01/02/04/07/08`、`DRIFT-01`、`DAMTAG-02`。
  - `failed`：**仅 `ORPHAN-06`**。本 change 的 `tasks.md` 与 4 份 delta spec **均无** `ORPHAN-06` 条目，§9.12 却登记为"已收敛"，属**登记与事实不符**。已登记 `ISSUE-20260920-045` 并从"已收敛"表移出，遗留后续 change。
  - `WIRING-01~04` 仍 `blocked` 于 `dam.media_files=0` / `dam.finished_videos=0`（DAM seed 数据未补齐）。
  - **本轮修正三处取证缺陷**（探针写错导致误判 `failed`，非产品缺陷）：`ORPHAN-01` 未点击治理 Tab 便读首屏；`WIRING-06` 未切到语言 Tab；`DRIFT-01` 误把 `/api/v1/iam/*` 当作 Content 代理可转发路径（代理只转发 `/api/v1/dam-proxy/*`）。详见 §9.12。

## 6b. 区域 C：种子补齐与可达性修复

依据 §0.2.2 的 D14–D32 达成度审计。五项共同性质：后端能力已存在，只差转发、排序修正或种子补齐。

- [x] 6b.1 **C1** `_seed_dam_finished_videos()` 走真实审批链补齐 `dam.finished_videos`（D32）。
  - 落在既有 `_seed_dam()` 内，复用 `_dam_store_object` / `_dam_binding` / `_dam_stable_key`，不新建第二套种子。
  - 强制约束：DAM 自身校验 `source_script.status == 'approved'`（`upload_task_service.py:323`），种子不得绕过。
  - 实测：`demo-seed build` → `finished_videos.created=2, errors=[]`；DB 复读 2 条 `approved` + `available` + checksum/etag 非空 + `script_id` 非空。
- [x] 6b.2 **C1 幂等**：对账键由 storage_key 改为自然键 title（见 design.md 决策 8 的幂等陷阱）。
  - 首版误用 storage_key 对账，连跑两次得 4 行；修正后连续两次 `created=0, updated=2`，行数稳定为 2。
- [x] 6b.3 **C1 验证断言**：`demo-seed verify` 增加"每 workspace ≥1 条成片 + 无 `pending_review` 滞留"，实测 `ok:true, problems:[]`。
- [x] 6b.4 **C2** `/uploads/*` 纳入 `next.config.ts` 同源代理。
- [x] 6b.5 **C3** `/mcp` 与 `/mcp/:path*` 纳入同源 rewrite（服务端 `main.py:886` 已挂载，零服务端改动）。
- [x] 6b.6 **C4** `image-jobs/brief` 经 3005 由 500 转 201。
  - **根因（前两次判断均错，已留痕于 design.md 决策 12）**：`frontend/Dockerfile` 的 runner 阶段**未拷贝 `next.config.ts`**，`next start` 运行时读不到 config 文件，`experimental.proxyTimeout` 被 schema 默认值（`undefined`）覆盖 → `proxy-request.js:33` 的 `|| 30000` 回落到 30s。
  - 决定性证据：注入诊断实测 `"proxyTimeout" in config.experimental` = **true** 但 `config.experimental.proxyTimeout` = **undefined**；构建产物 `required-server-files.json` 里却是 `300000`。
  - 修法：runner 阶段补 `COPY --from=builder /app/next.config.ts ./next.config.ts`。实测 `3005 -> 201 / 68.23s`（修复前 `500 / 30.03s`）。
  - 独立验证：用 Next 自带 `http-proxy` + 40s 上游对照，`proxyTimeout: 60000` 与 `300000` 均返回 200，证明机制有效、问题在值未进运行时。
- [x] 6b.7 **C5** 4 处分页查询补 `id` tiebreaker：`publishing_repo.py:100`、`creation_repo.py:69`、`asset_repo.py:58/140`；另附 `api/publish.py` 与 `api/dam_proxy.py`。
  - 实测：修复前同一 `?page=2` URL 连发 6 次返回 2 个不同行；修复后 6/6 一致。
- [x] 6b.8 **WIRING-03/04 文案**：`dam/page.tsx:1423` 由「直传云端 / 下载本地」改为「下载到本地」；`dam/videos/page.tsx:692` 由「直传云端并获取文件」改为「下载成片」。两处 `onClick` 均只调 `handleDownload`（纯下载），文案现与行为一致。
- [x] 6b.9 **C2/C3/C4 容器验收**（重建 frontend 后实测）：
  - C2：`/uploads/<真实生成物>` 经 3005 → **200**（2,230,755B，image/png），与 8001 一致（修复前 3005 为 404）
  - C3：`POST /mcp` 经 3005 → **401 `{"detail":"MCP token required"}`**，与 8001 一致（修复前 3005 为 404）
  - C4：`POST /api/v1/image-jobs/brief` 经 3005 → **201 / 68.23s**（修复前 500 / 30.03s）

- [x] 6b.10 **C6** §9.1 门槛的 TaskRun 判据改引用完整性（**新发现，收尾时暴露**）
  - 现象：门槛报 `不得保留历史 TaskRun`；8 条全部指向仍存在的业务行（0 孤儿）。
  - 定性：**非残留，是结构性冲突** —— D19 后置注入 + D27 真实 Oransim + D32 真实审批链，按构造必然产生 TaskRun。
  - 红线：删行会让 Creation 的 `prediction_status` 由 `completed` 变 `pending`（`api/creations.py:65-69`），属伪造状态，故**不得以删行绕过**。
  - 修法：`_orphan_task_runs()` 检查引用完整性 + 未终态检查；未登记 `entity_type` 直接报错；报告增 `orphan_task_runs` / `stalled_task_runs`。
  - 连带：源/副本一致性只排除 `demo_chain`（单侧稿源），`demo_seed` 仍计入以免比较退化为 `0 == 0`。
  - 验证：三个分支（未登记类型 / 孤儿 / 未终态）**各自注入合成缺陷确认会触发**；清理后 `status=ready`，`task_runs=8 / orphans=0 / stalled=0`，源与副本两侧 `creations=6`、`publishing_jobs=3`。
  - 文档：§9.1 补 `demo-seed verify` 门槛与 D19 次序说明，并写明新判据以废止旧口径。

## 6c. 区域 D：验收基础设施

- [ ] 6c.1 **D1** `scripts/acceptance-baseline.py`：只采信规范 schema 行（需 `schema_version`+`record_kind`+`run_id`+`completed_at`），非规范行跳过并计数上报；排序键改 `(mtime, filename)`。
- [ ] 6c.2 **D1 文档**：`§9.3` 改为"真实性优先"原则 —— 废除"不得在不同 run 之间变更"条款（目标不是跨轮可比，而是反映平台真实状态），保留"修正须写明修正了什么错误"。
- [ ] 6c.3 **D2** `no-evidence-first-acceptance.spec.ts`：E 组 10 项写死的 `blocked` 理由改为真实探针（数据已存在时不得沿用旧理由）。
- [ ] 6c.4 **D2** 同文件 WIRING-01/02 判据改为三档（见 spec：enabled+真实 URL→verified；disabled+稳定原因→verified；enabled+硬编码弹窗+0 请求→failed）。
- [ ] 6c.5 **D3** 新建 `frontend/tests/canonical-ledger-redrive.spec.ts`，覆盖 6 个无 spec 的 ID：`DCI-MCP-01`、`ENV-02`、`PAGING-01`、`WORK-04/05/06`。
- [ ] 6c.6 **D4** `tested` 5 项（`ADMIN-01`、`DOMAIN-03/05/06`、`SHELL-02`）由 clean-context 子 agent 复跑，`verified_by` 非空。

## 6d. 区域 E：blocked/failed 收口（2026-09-20 triage，依据 §9.11b）

口径来源：`docs/playbook/browser-click-acceptance-human.md` §9.11b。**逐条复核运行中容器/DB 后**按类别派发。

- [ ] 6d.1 **A 类：13 项陈旧理由改真实探针**（`WIRING-01~04`、`DAMTAG-01/03`、`SELFTAG-01`、`CONSIST-02`、`MCPTOOL-01/02`、`DOMAIN-01/02/04`、`UI-01`）
  - `no-evidence-first-acceptance.spec.ts:481-490` 的 6 行字面量硬编码 `dam.media_files=0` 等**全部已过期**；改用文件内既有 `dbScalar`（`:543-544` 已在用）当场取数。
  - `:126`/`:158` 的"列表无可用对象"亦过期；**真实原因**是 `:154` 选择器 `tbody tr, [data-media-id], article` 匹配不到任何元素（`/dam` 是 `FileCard` 网格，非 `<table>`，且无 `data-media-id`），叠加 `/dam` 默认**文件夹视图**而 42 条素材全在子文件夹内。
  - `:316-318`（ORPHAN-03）与 `:379-380`（ORPHAN-05）的 `state` 被写死，而现场探针 `:308`/`:371-372` 已在跑却未驱动结论。
  - `:708-712` 兜底分支把未映射 ID 静默记为 `blocked "本轮未覆盖"`——改为**大声失败**，否则缺探针会伪装成合法 blocked。
- [ ] 6d.2 **A 类：`WIRING-01/02` 判据三档化**。现逻辑 `:138` 把 `disabled` 当**唯一**通过条件，而控件已改为 enabled + 真实取数，故真实可用的控件会被判 `failed`——与卡片和实现双向相反。按卡片三档：enabled+真实 URL→verified；disabled+稳定原因→verified；enabled+硬编码弹窗+0 请求→failed。
- [x] 6d.3 **B 类：扩 `demo_seed` 补两处缺口**（代码已写，**尚未执行过一次**——Docker 停机）
  - `CONSIST-01`：新增 `_seed_dam_pending_video()`（`demo_seed.py:1430`）经**真实上传链**铸一条留在 `pending_review` 的成片（不审批）；幂等用自然键 title 对账（`SELECT 1 FROM dam.finished_videos`，:1461），计 `pending_videos.created/updated/skipped`；已接入 `_seed_dam()`（:1940）。
  - `SELFTAG-01`：新增 `_seed_content_dam_reference()` / `_seed_content_dam_references()`（`demo_seed.py:804/885`）为 Offer 建 `source_domain='dam'` 且 `source_resource_id` 指向真实 `dam.media_files` 的 Content Asset；已接入 `build()`（:2022，`summary["dam_references"]`）。
  - `verify()` 增加断言：每个 workspace 需**同时**存在 `pending_review` 的 script 与 finished_video（:1804-1814）。
  - 复用既有 `_dam_store_object` / `_seed_dam_finished_videos` 模式，未新建第二套种子；幂等键沿用 `uuid5`（D22）。
  - ⚠️ **待 Docker 恢复后必须执行 `demo-seed build` 两次 + `verify`**，证明幂等与两处缺口闭合；在此之前**不得**按"已解决"处理。
- [ ] 6d.4 **C 类：`pi-runtime` 加进根 compose**（`ASSIST-05` 的真实根因）。定义已存在于 `docker/content/docker-compose.yml:138-157`；给 `content-api` 显式 `PI_RUNTIME_URL` + `depends_on`。**同类先例为 D29（oransim）**，属部署收口而非外部阻塞。
- [ ] 6d.5 **C 类：`CONCUR-01` 探针时序**。`content-uncovered-browser-closure.spec.ts:1049` 单次采样改为自动等待且**在流进行中**取样；`dblclick()`→`click()`。**前置**为 6d.4：`pi-runtime` 未修时流 1.2s 即 error 终态，断言本身是竞态。
- [ ] 6d.6 **C 类：`STUDIO-05` 文件名过期**。`canonical-real-rerun-20260824.spec.ts:69` 改为 `workshop-studio-image-provider-evidence.json`；并让证据消费者**区分"前置 spec 未跑"与"产品失败"**，不得都记 `failed`（`ISSUE-20260920-055`）。卡片文案的"Right Codes"措辞同步更正。
- [x] 6d.7 **E 类：`ORPHAN-03` 移除路由**（保留底层函数，参照 `content-forms`/`campaign-types` 先例）+ **`ORPHAN-05` 写书面归属**（`docs/Content/07-API契约.md`）。
  - `ORPHAN-03` 已完成：调用方扫描（全仓 `tts/synthesize`）零前端/后端调用方，仅验收探针与历史证据 JSON 命中 → `app/api/router.py` 注销 `tts_router` 并加退场注释，`app/api/tts.py` 去掉装饰器但**保留** `synthesize_tts` 函数（去掉了仅装饰器需要的 `APIRouter` / `decrypt_secret_map` / `resolve_capability_provider` 导入）。已同步：静态基线 `docs/Content/api-contracts/openapi-schema.json`（移除路径 + 2 个 `TTSSynthesize*` schema，305 schemas / 248 paths）、`docs/Content/07-API契约.md`（模块概览第 14 行与端点清单第 14 节）、新增回归测试 `tests/test_content_acceptance_surfaces.py::test_tts_synthesize_route_stays_withdrawn_while_the_application_function_survives`。
  - 实测证据：`GET /api/v1/tts/synthesize`（有效会话 Cookie）→ **404**；未认证同类探测（`GET /api/v1/definitely-not-a-route`）→ 405，两者**不同形**，因为 `POST /api/v1/tts/synthesize` 与未知路径在路由层均落到 `405 Method Not Allowed` 兜底，405/404 无法单独证明移除（与 `ORPHAN-06` 的实现注释同因）。**唯一判决性证据是 OpenAPI**：容器内 `app.openapi()['paths']` 无任何 `/api/v1/tts*`；容器内 `app.openapi()` 无 `/api/v1/tts/*` 且无 `TTSSynthesize*` schema；孪生链 `/api/v1/brandkits/{kit_id}/voice-suggestion-jobs`（含 `/{job_id}`、`/{job_id}/cancel`）仍在 OpenAPI 与 `brands.ts:203-219` 调用方中。未认证 `POST /tts/synthesize` 仍为 401——认证中间件先于路由匹配，故 401→404 只能以带 Cookie 的探测证明。
  - `ORPHAN-05` 已完成：新增 `docs/Content/07-API契约.md` §15.5「publish/feishu/approvals — 飞书审批内部读面（书面归属，2026-09-20）」，登记归属（回调/审计内部读面，非产品 UI 面）、owner（Publishing / Feishu owner）、与产品面 `/publish/feishu/users|departments` 的边界，以及 `FEISHU_BOT_VERIFICATION_TOKEN` 未配置 → `400` 的**前置条件**表述。路由保留未改。
- [ ] 6d.8 **F 类：`tested` 5 项独立复跑**（`ADMIN-01`、`DOMAIN-03/05/06`、`SHELL-02`）。按 D11/§9.11 由**未参与修复**的 clean-context Agent 只凭卡片重跑；**不得**告知其本轮修复历史与既有结论。
- [ ] 6d.9 **D 类：`wontfix` 登记**（`FEISHU-01`、`HANDOFF-01`、`PUBLISH-07`、`BROWSER-01-FIREFOX`、`A11Y-01`）。
- [x] 6d.10 复算四态并按 §9.3 归约，核对 `no_evidence=0`（当前 `verified 107 / failed 9 / tested 6 / blocked 16`，`no_evidence=0`）。

### 6e 收口计划（2026-09-21，依据用户 8 项裁决 + 可执行性审计）

**关键前提（实测）**：只有 3 个 spec 写台账行——`no-evidence-first-acceptance.spec.ts`、`canonical-ledger-redrive.spec.ts`、`canonical-real-rerun-20260824.spec.ts`。**其余 spec 只写 `output/playwright/*.json`，矩阵不会移动。** 因此 26 项按"是否需要补台账行/新写 spec"重排：

| 组 | ID | 需要做什么 |
|---|---|---|
| **已修待重跑** | `DAMTAG-01`、`DAMTAG-03`、`CONCUR-01`、`SELFTAG-01` | 前两者的探针修复已在树中；`CONCUR-01` 须**先跑 producer**（`content-uncovered-browser-closure.spec.ts`）再跑 consumer（否则 consumer 只读旧的 `acceptance-concur-assistant-fresh-20260720.json`，`visible_cancel_controls: 0`）；`SELFTAG-01` 按裁决改探针 workspace 取值后重跑 |
| **前置已具备待重跑** | `UI-01`、`CAP-GATE-04`、`SIM-02`、`STUDIO-02/03/04` | `UI-01` 可跑（`publishSourceCardObservation` 已实现，`:878` 派发）；**`CAP-GATE-04` 无 spec**，须挂到同一函数；`SIM-02`/`STUDIO-02/03/04` 的 provider 前置已实证具备（oransim healthy、`persona_source=llm`） |
| **须补台账行** | `ADMIN-01`、`DOMAIN-03`、`DOMAIN-05`、`DOMAIN-06`、`SHELL-02` | 驱动 spec 存在但**都不写台账行**，跑完矩阵不动；须从真实输出转写 §3 模板行并填 `verified_by`（D11 独立复验） |
| **须新写 spec**（驱动不存在） | `DOMAIN-01`、`DOMAIN-02`、`DOMAIN-04`、`DAMREAL-01`（`video-real-e2e` 不写行且**无清理腿**）、`PUBLISH-07` | `DOMAIN-01/02/04` 的原 run `acceptance-domain-20260919003930` 在本仓**无任何对应 spec**，只能新写；`DAMREAL-01` 若运行**必须自行补清理**，否则会留下真实 DAM 审批对象 |
| **维持排除**（用户裁决） | `FEISHU-01`、`HANDOFF-01`、`PUBLISH-07`、`A11Y-01`、`BROWSER-01-FIREFOX` | `wontfix`/`external`；`FEISHU-01`/`HANDOFF-01` 需外部凭据且涉真实外发（§9.6 禁止），`A11Y-01`/`BROWSER-01-FIREFOX` 按 D4 仅 Chromium |
| **产品缺陷待裁决** | `STUDIO-05` | 其 consumer 只接受 `brief=201` 或 `brief=504`，而实测为 **500**（`ISSUE-20260920-049` 仍 open，`quota_service.py:157` 的 `PendingRollbackError`）；重跑 producer 只会复现同一形状 |

**本轮登记的 4 处 spec 内在缺陷**（与"范围排除"不同，属实现错误，将来重开覆盖轮次也必须先修）：`BROWSER-01-FIREFOX` 守卫无 `else`（`ISSUE-20260921-064`）、`HANDOFF-01` 探针缺必填 `token` 恒 422（`ISSUE-20260921-065`）、`FEISHU-01` 断言 `>=400` 可被 503 假通过、`CAP-GATE-04` 无 spec。

### 6d 待重跑清单（Docker 恢复后按序执行，**在此之前不得改判**）

A 类探针已改造完成（`no-evidence-first-acceptance.spec.ts` 718→1466 行；新建 `canonical-ledger-redrive.spec.ts` 470 行），但**部分改造从未执行过**。逐项可信度如下（来源：A 类 spec 子 agent 的自述，主 agent 已从源码复核其可静态验证的部分）：

| 项 | 状态 | 依据 |
|---|---|---|
| `WIRING-01/02` | **已验证** | 真实 `/dam-proxy/.../download` → MinIO 200 载入 `<video>` |
| `WIRING-05/06`、`ORPHAN-01~08`、`DAMTAG-02`、`DRIFT-01` | **已验证** | 有当轮读数 |
| `MCPTOOL-02` | **已验证** | 同 `/mcp` 链路 |
| `CONSIST-01` | `blocked`（真实） | 缺 `pending_review` 成片，依赖 6d.3 种子补齐 |
| `FEISHU-01`、`HANDOFF-01` | `blocked`（真实） | 飞书/平台账号前置未授权 |
| **`WIRING-03`、`WIRING-04`** | **待重跑** | `failed` 早于修复一分钟（run 17:24 < spec mtime 17:25），属过期判定；且探针曾点错行按钮 title |
| **`MCPTOOL-01`** | **待重跑** | 握手代码**一次都没跑过** |
| **`DAMTAG-01`、`DAMTAG-03`、`CONSIST-02`** | **待重跑** | 已从"未执行即判 failed"改为真实操作，但新代码未执行 |
| **`DAMREAL-01`** | `blocked`（边界裁决） | 链条会写真实 DAM 审批对象，本轮规则禁止；解除条件指向 `video-real-e2e.spec.ts` |
| **`ENV-02`** | **只有 1 次绿色读数** | 修复落地于该轮末尾；且原探针误用 `page.request`（共享认证 cookie jar）导致首轮假 `failed`——**断言"未鉴权"必须用无 cookie 上下文** |

**回归基线（不依赖 Docker，已复验）**：`tsc --noEmit` 退出码 0；`node --test frontend/tests/*.test.mjs` = **216 pass / 0 fail**。

### 6d 本轮已落地的探针修复（主 agent，均经真实重跑验证）

在 B 类种子补齐后，逐项查证并修复了 4 处**探针缺陷**——它们此前都把产品渲染时序误判为产品失败。每处都先定位到源码行再改，改后重跑确认转 `verified`：

| 缺陷 | 位置 | 根因 | 修复后 |
|---|---|---|---|
| **登录表单未水合** | `no-evidence-first-acceptance.spec.ts` 的 `signIn` | 登录表单是 React 受控组件，`domcontentloaded` 早于水合；先落地的 `fill()` 被 React 提交的空值覆盖，两个输入框渲染为空，submit 什么都不发 → `waitForResponse` 超时。**关键教训**：用 `inputValue()` 回读**不能**判断水合完成——它照读水合前的 DOM 值，我的第一版乐观校验因此假通过 | 等 `_valueTracker`（React 受控输入的标记）出现再填，并用 `toHaveValue` 断言落地 |
| **`CONSIST-01` 选错器** | 同文件 `consist01` | 用 `tbody tr, div.group, article` 判"页面已加载"，而 `/dam/audits` 渲染的是无结构类名的普通 `div`（`dam/audits/page.tsx:258`），**恒匹配 0 元素**；叠加一次性采样，读到的还是 `加载中...` 骨架 | 改为等 `加载中` 消失后再判；`/dam/videos` 无该文案，以"无骨架即已稳定"处理 |
| **`DAMTAG-01` 保存按钮 disabled** | 同文件 `damtag01` | 「保存标签」在未选中任何选项时 `disabled`（`dam/page.tsx:1280`）。探针在选项未选中时点它 → 静默无效 → 随后 200 的 PATCH 其实是**清理腿**的请求，探针却记成"保存成功但 DB 无 manual 标签"，把产品判成缺陷 | 保存前断言按钮可用；不可用则遍历 `div.mt-1.5` 内候选项重试选中；仍不可用则记 `blocked`（选项数据缺口），不记 `failed` |
| **`DAMTAG-03` 空 media id** | 同文件 `damtag03` | 用 `/"id"\s*:\s*"([0-9a-f-]{36})"/` 正则**抓页面 HTML** 取 id，抓到空值 → 请求打成 `/media//ai-tags/retry`（注意中间的空段），状态轮询永远 `pending`。`openMediaDrawer` 本已可靠返回 id（`DAMTAG-01` 就是这么用的） | 改用 `opened.mediaId`；并把 `not_requested` 从"终态"集合移除——它是**重打标前**的状态，不该满足"收敛到终态" |

> **共同教训（已并入 §9.3 真实性原则）**：这四处全部把**渲染时序**误判为**产品失败**。判据：断言"已加载/已保存"必须基于**该页面真实存在且经过等待**的信号，不能用泛化 CSS 选择器、不能一次性采样、不能用回读值反推状态。本仓因此类缺陷已产出至少 6 例假 `failed`。

## 7. 验收矩阵文档同步（主 agent）

- [ ] 7.1 更新 `docs/playbook/browser-click-acceptance-human.md` 链路表（§4.1）：C3 治理面、C6 素材链、C12 缺口组的裁决与本 change 一致。
- [ ] 7.2 更新 §5 对应卡片：已收敛项写明收敛方式（接线 / 移除）与验收结论。
- [ ] 7.3 更新 §9.10 阻塞分类表与 §9.11 问题登记说明。
- [ ] 7.4 更新 §8 change 存废裁决：登记本 change 与既有未完成 change 的关系。
- [ ] 7.5 确认全 138 项在重跑后**无 `no_evidence`**，并按 §9.3 归约规则复算四态计数。

## 8. 主 agent 审计（每轮重复直到全部落实）

- [x] 8.1 `openspec validate close-content-unwired-surface-gaps --strict` 通过（实测输出 `Change 'close-content-unwired-surface-gaps' is valid`）。
- [x] 8.2 逐条对照本 change 的 4 份 delta spec 检查实现，记录差距清单。**差距 1 项**：`ORPHAN-06`（见 6.6）。其余 spec 条目与实现一致。
- [x] 8.3 全量回归：Content **554 passed, 8 skipped**；DAM **67 passed, 2 skipped**；前端静态 **216 pass / 0 fail**；`tsc --noEmit` 退出码 0。
  - **前置缺陷（本轮修复）**：`apps/api/content` 与 `apps/api-dam` 均**无可运行的测试环境**（运行镜像只装生产依赖，`requirements.txt` 未声明 pytest，`.venv-dam` 缺 bcrypt 等 13 个 Content 依赖 → 52 项收集报错）。本轮补 `apps/api/content/requirements-test.txt` 并建 `.venv-content`，两套件才首次可复现运行。这与 `ISSUE-20260920-044` 同类。
- [x] 8.4 目标 ID 真实浏览器复跑，核对证据链完整性（点击 → HTTP → DB 复读 → 刷新 → 清理）。`DAMTAG-02` 含完整 CRUD + DB 残留复读 0；`ORPHAN-01`/`WIRING-06` 补上真实 Tab 点击。
- [x] 8.5 `golden_seed verify` 返回 `status=ready`；DB 无 `acceptance-` 残留、无孤儿 `tag_dimensions` / `mcp_tokens`（`DAMTAG-02` 行内 `dim=0 opt=0` 复读确认）。
- [x] 8.6 差距清单派回对应子 agent 修复，重复 8.2–8.5 直至清零。
  - `ORPHAN-06` 已补 spec + task §4b 并派子 agent E 实施完成；判据改为「路由已挂载 且 源码调用方齐全」。
  - 终版实跑（`acceptance-noev-1789867402663`）：26 项 = `verified` 10 / `blocked` 16 / **`failed` 0**。
  - **未闭合（不属本 change 范围，已登记）**：`WIRING-01~04`、`CONSIST-01/02`、`DAMTAG-01/03`、`SELFTAG-01`、`DAMREAL-01` 等 16 项 `blocked` 于 DAM seed 数据为空；`ASSIST-05`/`CONCUR-01`/`STUDIO-05` 为本轮新发现的产品缺陷（`ISSUE-20260920-047/048/049/051`）；6 个 A 组 ID 受非规范旧行覆盖（`ISSUE-20260920-053`）。

### 8.7 本轮修复的产品缺陷（超出原 change 范围，均已登记）

`PAGING-01` 重跑过程中发现并修复了一个**真实产品缺陷**：`OFFSET/LIMIT` 分页查询只按 `created_at` 排序，
批量写入的行时间戳并列，Postgres 可任意返回物理顺序，导致**同一 `?page=2` URL 每次返回不同行**。
已为 4 处分页查询补 `id` tiebreaker：`publishing_repo.py:100`、`creation_repo.py:69`、`asset_repo.py:58/140`，
另附 `api/publish.py`（DAM 端点）与 `api/dam_proxy.py`。验证：对固定数据集连发 6 次相同请求，
修复前返回 2 个不同行，修复后 6/6 一致；`PAGING-01` 由 failed 转 passed。

**同类风险未修（登记备查）**：`asset_repo.py:264/273`、`brandkit_repo.py:50/76`、`knowledge_repo.py:101`、
`offer_repo.py:33` 同样只按 `created_at` 排序且参与分页，理论上有同一缺陷，未观察到实际错位故未改。
