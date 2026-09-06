# Content 前端矩阵外覆盖审计（2026-08-25）

## 目的与边界

`docs/Content/25-UNIFIED-AUDIT-LEDGER-20260824.md` 的 106 个 `matrix_id` 仍是当前 canonical 审计全集。本文件不把页面 HTTP 200、静态测试或历史通过扩大为业务通过，只登记矩阵未独立证明的实现面，并为补充真实点击建立唯一候选 ID。

本轮只允许：真实 Content Cookie、当前 Compose、现有 API/service/contentApi、既有 acceptance fixture 和 `acceptance-` 临时数据。禁止真实外发、平台发布、DAM 审批、mock/fallback、第二 client/store/DTO 或平行状态机。

## 已定位的矩阵外或部分覆盖实现

| 补充 ID | 实现面 | 当前证据 | 未被独立证明的动作 | 责任边界 | 解除/清理 |
|---|---|---|---|---|---|
| SURFACE-01 | `frontend/src/app/(dashboard)/content/videos/page.tsx` 与 `frontend/src/lib/api/videos.ts` | `/content/videos` 仅有排除说明；`videosApi` 无业务页面调用 | 点击排除页、脚本/图片引导；确认不出现视频生成控件；记录 `videosApi` 为退役/未接线路径，不得宣称视频能力完成 | Content UI owner | 只读；不创建视频任务。若恢复视频能力，另立 change 和矩阵 |
| SURFACE-02 | `frontend/src/app/(dashboard)/content/proposals/page.tsx` | 退场页已有局部静态/浏览器断言 | 点击退场说明和返回内容工坊，确认无旧方案提交、附件、审批入口 | Content UI owner | 只读；无对象清理 |
| BRAND-GAP-01 | `frontend/src/app/(dashboard)/content/brands/[id]/page.tsx` | 现有真实点击主要覆盖名称、描述、语气保存；BRAND-02~04 曾被 BrandKit 前置 409 中断 | 颜色新增/编辑/删除；标题/正文字体新增/编辑；刷新后列表和计数一致 | BrandKit owner | 临时 Offer/BrandKit/颜色/字体精确 DELETE/404；黄金 BrandKit 不写入 |
| BRAND-GAP-02 | 同上 `Logo 管理` 与 `voice-suggestion` 控件 | 语气文件成功/失败分支已有证据；Logo 子资源未形成同一浏览器闭环 | 临时文件上传→Asset/Link 复读→刷新→移除 Link；上传失败不显示成功 | BrandKit/Asset owner | 精确删除 Link、Asset、BrandKit、Offer；不触发外部平台 |
| OFFER-GAP-01 | `frontend/src/app/(dashboard)/content/offers/[id]/page.tsx` 素材处理区 | 文案素材 copy/search/delete 已有局部证据；本轮真实上传、file、thumbnail、parse 点击通过，但 `GET /processing-jobs` 30 秒仍为空 | 创建临时图片素材，点击解析/查看任务/文件/缩略图，刷新并记录 pending/failed/404 分支；处理记录必须由现有 AssetProcessingJob 状态机可复读 | Asset owner | Asset/TaskRun/文件精确清理；不得删除黄金 Asset |
| PUBLISH-GAP-01 | `frontend/src/app/(dashboard)/content/publish/page.tsx` | 无账号/历史只读已覆盖；确认、驳回、手工累计表现用例仍有 `test.skip` 前置 | disposable review job 点击确认或驳回；确认后录入合法/空/零成本指标；刷新、复读、DELETE/404 | Content Publish owner | 仅 compat/disposable job；不登录平台、不创建草稿、不发送 |
| REPORT-GAP-01 | `frontend/src/app/(dashboard)/content/reports/page.tsx` | 日期/渠道筛选已覆盖；策略方向抽屉因预测数据前置可能 skip | 打开“沉淀方向”、空字段边界、保存 Strategy Unit、跳转商品策略 Tab、刷新和删除 | Reports/Strategy owner | Strategy Unit、临时 Job/Creation 精确清理；无外部发布 |
| DEAD-API-01 | `frontend/src/lib/api/media-providers.ts` | 当前仅被自身引用，未被页面或验收测试调用 | 不是可达前端业务链；需确认是否为退役遗留，不能作为已验收 Provider UI | Provider owner | 本轮不删除；由 owner 决定退役或纳入独立 change |

## 执行裁决

1. `SURFACE-01/02` 属于范围边界，点击通过只证明“排除/退场语义真实”，不计入视频或旧方案业务能力。
2. `BRAND-GAP-*`、`OFFER-GAP-01`、`PUBLISH-GAP-01`、`REPORT-GAP-01` 属于 Content 内部可主动验收链；若失败，应记录为 `failed`，不能记录为外部 `blocked`。
3. `DEAD-API-01` 属于实现清理候选，不在没有 owner 决策前删除或补建页面。
4. 每个补充 ID 必须记录真实 HTTP、trace/evidence、API/DB 复读、刷新、失败/重试、精确清理及 DELETE/404。未执行项保持 `tested` 或 `blocked`，不得写成 verified。

## 本轮新增根因与修复决策

`OFFER-GAP-01` 的真实点击已确认：上传响应 `201`，文件和缩略图读取 `200`，重新识别响应成功；但 `asset_processing_jobs` 没有对应记录。现有 `AssetProcessingJob` DTO、Repository 和页面读取链存在，生产写入点缺失，导致“识别记录”永远为空，worker 的 `asset.parse` 结果也无法由页面复读。

修复边界：复用现有 `AssetProcessingJob`，在现有 parse enqueue 前写入一条 `pending` 记录；worker 执行时更新 `processing`、`done` 或 `failed`、时间和错误；历史缺失记录由 worker 执行时补建。不得新增 client/store/DTO、不得把 TaskRun 伪装成处理记录。修复后重新执行上传→file/thumbnail→parse→processing-jobs→刷新→DELETE/404；若 Provider/worker 仍失败，状态必须明确为 `failed` 并保留原因。

补充发现：后端既有 `AssetProcessingJobStatus.DONE = "done"`，前端状态字典遗漏 `done`，导致已完成任务在页面显示为“待处理”。此为同一 AssetProcessingJob 链路的状态投影缺口，归 Asset owner 与 Content UI owner 共同收口，不新增状态值。

补充发现：Offer 删除真实点击返回 `204` 后立即 GET 偶发仍返回 `200`，随后才返回 `404`。根因是 `delete_offer` 依赖请求结束阶段提交，响应已可见而提交尚未对下一请求可见。责任边界是 Content Offer API；修复为删除端点显式 `commit`，保持现有 service/repository，不新增删除链路。

同样的真实复读竞态在 BrandKit 删除出现：`DELETE /brandkits/{id}=204` 后立即 GET 偶发 `200`。BrandKit 删除端点同样显式提交，确保验收的 DELETE→404 语义稳定。

## 补充回放结果

| ID | 本轮状态 | 真实证据与结论 | 后续条件 |
|---|---|---|---|
| SURFACE-01/02 | verified | Chromium Cookie 点击视频排除页、脚本引导、方案退场页、内容工坊返回；无视频生成/旧方案提交入口，无技术错误 | 仅表示边界语义，不表示视频或旧方案能力完成 |
| BRAND-GAP-01/02 | verified | BrandKit 颜色 POST/PATCH/DELETE、字体 POST/PATCH、Logo upload/link、刷新复读、移除 Link、Asset/BrandKit/Offer DELETE→404 均通过 | 继续保留 Provider voice terminal 作为独立阻塞，不与本 ID 混淆 |
| OFFER-GAP-01 | tested | 上传 `201`、file/thumbnail `200`、重新识别 POST 成功、processing-jobs 返回记录、刷新后复读、Asset/Offer DELETE→404 通过；本地 worker 窗口内记录可为 `pending`，不得写成 terminal verified | 需要 worker 终态 `done/failed` 的独立重放；Provider 失败必须落 `failed` 与 error_msg |
| PUBLISH-GAP-01 | verified-boundary | 审核任务真实进入“可发布内容”，显示“审核通过/仅审核与查看”；切换“发布历史”不出现该任务，未创建平台账号、草稿或外发事实 | 确认已发送/指标写入须复用既有 local-draft acceptance fixture；当前页面无账号时不宣称已验证 |
| REPORT-GAP-01 | failed | 真实进入报告方向抽屉前置；现有 helper 的 metrics PATCH 先暴露 `422 extra_forbidden(interactions)`，移除过时字段后继续暴露 `409 immutable PublishingJob × platform × prediction snapshot binding` | 修复/重建既有 fixture 的不可变 prediction snapshot 绑定；不得用 mock 或绕过 API |
| DEAD-API-01 | tested-static | `media-providers.ts` 仍无页面调用，仅为遗留 client 候选；本轮未新增页面或平行 Provider 链路 | Provider owner 决定退役或独立纳入 change |

## 本轮责任文件范围

- 文档：本文件；canonical 106 项状态仍由主审计总账维护。
- 验收：`frontend/tests/content-surface-coverage-gap-acceptance.spec.ts`。
- 允许的业务修复范围：仅限上述补充点击暴露的 Content-owned 缺陷；优先复用现有 API、service、组件、DTO、状态机。
- 禁止触碰：DAM 页面/后端、真实平台账号与发布、Provider 外部控制面、`media-providers.ts` 的无决策删除。
