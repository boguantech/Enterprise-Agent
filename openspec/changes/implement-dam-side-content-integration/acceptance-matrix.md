# DAM–Content 验收矩阵（2026-09-12）

> **2026-09-17 SUPERSEDED（历史文档）**：本文件自 2026-09-17 起**不再是当前裁决来源**。
> 唯一当前口径、业务链路总表与逐 ID 明细已收敛到 `docs/playbook/browser-click-acceptance-human.md`（第 0.2 节决策、第 4 节链路表、第 5 节 ID 明细）。
> 特别提示：本文件 2026-09-12 段落中 real 三链路与四角色 Chromium 的“通过”，与同文件 2026-09-14 段落“Finished video browser E2E 未验证”互相冲突，且其角色矩阵基于已退役的 5 人 Golden Seed 图与“一次性 ETL”口径；这些结论均不得再作为当前通过依据。
> 成片链、素材标签与审核链的当前裁决以 `browser-click-acceptance-human.md` 的 C6/C7/C8 链路为准。与本文件冲突时，以前者为准。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| OpenSpec strict validation | 审计 | 通过 | 107 项中 105 项完成；仅 10.9、10.10 为延期发布门禁 |
| DAM migration 001→011 与重复 upgrade | 运维 | 真实通过 | 011 对齐 media-script source 约束；真实 PostgreSQL 回填与重复升级已复读 |
| DAM/Content OpenAPI parity | 联合验收 | 真实通过 | DAM/Content route-method、envelope、字段和错误语义闭合；当前 DAM source/live runtime 均 36 paths 且对象级 diff 0；fresh immutable image rebuild 仅保留部署残余风险 |
| Compose/API/worker/MinIO 健康 | 运维 | 部分通过 | Content API/worker、DAM API/outbox worker、PostgreSQL、MinIO healthy；folder worker source-mounted `--once` 无 pending，immutable image 启动受包源阻塞；无 Redis |
| Content binding/capability projection | super_admin | 通过 | Golden Seed 一次性 ETL；数据库 projection 为运行时事实 |
| 双 Workspace DAM 访问隔离 | workspace_admin/content_user | 通过 | source/clone 真实 HttpOnly Cookie；跨 Workspace 403 |
| C-01 approve/reject 与重复/迟到 callback | workspace_admin | 通过 | 真实 Content API；单一审批事实 |
| C-01 stop/start recovery | 运维 | 通过 | 同一 event identity，恢复后 attempt 2 送达 |
| C-02 deletion/replay/stale-version | 运维 | 通过 | receipt 去重；旧 version 返回 stale，不覆盖新状态 |
| D-03～D-05 media reference | content_user | 通过 | 重复引用只生成一个 Content Asset；MinIO/HMAC 真实流量 |
| C-03/C-04 与 D-06～D-08 成片链路 | content_user | 通过 | 单主成片；来源失效 fail-closed |
| Chromium 四角色浏览器验收 | 四角色 | 通过 | source/clone workspace_admin、source/clone content_user、super_admin；Firefox/WebKit 可选 |
| real-mode preflight/canary | 联合运维 | 延期 | 10.9 未执行；不作为当前实现阻塞 |
| compatibility removal/production sign-off | umbrella owner | 延期 | 10.10 未执行；需独立发布授权 |


## 2026-09-12 重验补充

| 检查项 | 结果 | 事实 |
|---|---|---|
| 同库 Compose + worker readiness | 真实通过 | worker/API 同一 Compose DB；worker image/readiness fresh；API real preflight fail-closed→fresh health 200 |
| DAM migration | 真实通过 | 001→011、重复 upgrade；PostgreSQL `dam.alembic_version=011`，source columns/nullable constraint 已复读 |
| OpenAPI live/static 对象级 diff | 真实通过 | DAM source/live runtime 36 paths、对象 diff 0；Content live/static 245 paths、Content object diff 0；旧 host/stale-image 48 项 metadata 差异仅作历史记录 |
| 后端测试隔离 | 真实通过 | DAM 56/2、DAM 定向 28、Content DAM 定向 47、Content 全量 530/8，显式 55444 |
| Chromium Golden Seed | 真实通过 | 5 个真实 HttpOnly Cookie 双 Workspace 用例通过 |
| C-01 最新真实回放 | 真实通过 | 当前源码 DAM runtime 的 source/clone confirmed+delivered，跨 Workspace 403 |
| Outbox transaction/classification | 代码与回归验证通过 | claim 在外部 HTTP 前提交；lease_token 条件更新；429/5xx/网络错误重试，永久 4xx terminal；定向 10 passed，真实 Compose crash recovery 待镜像重建 |
| Frontend Cookie-only static contract | 验证通过 | SSE 使用 `credentials: include`，禁止 `content_token`/Authorization；195/195 passed |
| 10.9/10.10 | 延期 | 发布门禁未修改 |

## 2026-09-13 技术债复审补充矩阵

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| DAM scripts create/capture/review/delete | workspace_admin | 未验证 | 页面当前存在 no-op；必须复用 `damService` 与 Content proxy，失败不得 toast 成功 |
| DAM media delete | workspace_admin | 未验证 | `damService.deleteMedia` 已存在但页面未接线 |
| media-script response field | content_user | 未验证 | 合同字段为 `script_submission_ids`，禁止读取 `script_ids` |
| FinishedVideo status/download | content_user | 未验证 | 使用 `review_status`/`availability` 与独立 `/{video_id}/download` |
| Migration 011 downgrade with DAM relation | 运维 | 未验证 | 需真实 PostgreSQL 保护策略；不得部分改写关系 |
| Outbox HTTP transaction boundary | 运维 | 代码/定向待复核 | claim 提交后再 HTTP；429/5xx/network retry，永久 4xx terminal |
| dam-worker/folder-worker health | 运维 | 未验证 | 复用 readiness/任务事实，补 stop/recovery/backlog 证据 |
| Fresh OpenAPI/provider object diff | 联合验收 | 历史结果不可用 | 旧 stale-image 48 项仅历史；需 fresh current-source runtime 对象级 diff |
| Handover current audit index | 审计 | 待修正文档 | 当前入口应指向 round2 报告，independent 作为历史来源 |
## 2026-09-12 独立技术债复审索引

本轮真实复核报告：`docs/audits/technical-debt-audit-20260912-independent.md`；证据：`docs/audits/evidence-20260912-independent/`。除发布门禁外，当前不得将历史 `[x]` 解释为新复审问题已通过。真实复现包括 D-01 422、GET nonce 重放、幂等重复创建、标签 500/已提交、前端上传未发请求和 Content creations 500；详细最小修复顺序见报告。

| Content `/creations` page_size=50/100 | source-admin | 真实通过 | legacy prediction status normalization prevents collection-level 500 |
| KB QA / Topic Studio cross-workspace | workspace_admin | 已验证 | access guard runs before context/provider/persistence |
| Provider error semantics | DAM worker | 已验证 | NotFound is distinct; retryable/terminal failures remain observable |
| IAM revoke propagation | Content authority | 已验证 | existing binding projection/resolver fail-closed after disable |
| DAM OpenAPI object parity | 联合验收 | 真实通过 | 当前源码挂载到现有 DAM runtime image 生成 source OpenAPI，与 live runtime 均 36 paths 且对象级 diff 0；fresh immutable image rebuild 的包源 timeout 仅为部署残余风险 |

### 2026-09-12 OpenAPI source/runtime closure

The current-source export generated inside the existing DAM runtime image matches the live runtime export exactly: 36 paths and recursive object diff `0`. The prior 48-item host/stale-image metadata diff is retained as historical evidence only. Fresh immutable image rebuild remains an external Docker/package-source risk and is not treated as a contract mismatch.
# 2026-09-13 13.8 current-source status

| 项目 | 当前结论 | 证据 |
| --- | --- | --- |
| DAM scripts create/review/delete | 已修复并验证；拍摄状态写入因当前 Script 模型无持久字段延期，UI 保持真实 pending，不模拟成功 | Content dam-proxy + `damService` 接线、typecheck/static、Compose API |
| media-script / FinishedVideo DTO | 已修复并验证 | `script_submission_ids`、`review_status`、`availability`、独立 download 路由 |
| migration 011 | 已验证 | shared PostgreSQL 011、upgrade/repeat/关系复读；DAM 来源 downgrade 确定性拒绝 |
| outbox classification | 已验证 | 10 项既有 worker/gateway 测试；429/408/5xx/network retry、永久 4xx terminal |
| worker health | 真实运行通过 | 两 worker readiness heartbeat + Compose healthcheck |
| OpenAPI/provider diff | 源码/快照通过，live 部署待重建 | 当前 Content source/snapshot 248 paths、309 schemas 对象级相等；审计中的 live 247/306 来自旧镜像，待重建后复读 |
| 10.9/10.10 | 延期 | 发布门禁按用户要求不修改、不勾选 |

## 2026-09-13 current-source audit verification

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| DAM scripts/media/videos actionable controls | workspace_admin | 已修复并验证 | 真实命令复用 `damService`/Content proxy；无合同的文件夹创建、批量下载控件已移除；静态 195/195、typecheck 通过 |
| Media/video response contracts | content_user | 已修复并验证 | media 使用 `script_submission_ids`；video 使用 `review_status`/`availability` 与专用 download |
| Content media/video DELETE proxy | workspace_admin | 已修复并验证 | typed adapter 与 proxy 均返回真实 204；Content fixture+adapter 18 passed |
| DAM gateway/outbox/OpenAPI regression | 运维 | 已验证 | 定向 13 passed；短事务/lease 分类和 DAM OpenAPI baseline 通过 |
| Compose/OpenSpec | 运维 | 已验证 | `docker compose config --quiet` 与 strict validate 通过 |
| 10.9/10.10 | 联合运维 | 延期 | 用户明确排除的发布门禁保持未勾选 |

| 2026-09-13 当前容器独立审计 | 已验证/初始阻塞已解除 | Compose health、测试、OpenAPI diff、Cookie、Chromium 页面和 DAM 上传真实通过；初始共享库污染已由 seed build 恢复，DeepSeek provider switch 后文本/视觉和生成链路通过 | 容器内旧 seed CLI 待下次重建；不把历史快照当当前失败 |
| 2026-09-13 DeepSeek provider switch | 真实运行通过/镜像 CLI 待重建 | 当前工作树 seed build 后 verify ready；DeepSeek 文本与图片消息真实调用通过；`asset_tagging/vision_llm` 与文本场景共用配置；Chromium 脚本 200，图片任务 completed | 运行镜像内旧 seed CLI 字段版本待下次允许重建时同步；图片生成仍为既有 async_image provider |

## 2026-09-13 已知技术债关闭矩阵

| 检查项 | 角色 | 当前结果 | 关闭条件 |
|---|---|---|---|
| 配置邮箱不再运行时提权 | super_admin / revoked user | 待实施 | persisted role 唯一授权，撤销后 403 且零角色写入 |
| media PATCH body Actor | workspace_admin | 待实施 | 真实 proxy→DAM 成功；缺失/篡改/跨 Workspace 均拒绝 |
| Script create/update/delete replay | dam_editor | 待实施 | 同键回放原响应，payload conflict/in-progress 稳定 409，零重复资源 |
| AI/folder task lease recovery | worker | 待实施 | 双 worker、crash、过期恢复、旧 token 拒绝，外部 I/O 无长事务 |
| storage unavailable + envelope | content_user | 待实施 | 真实 MinIO/provider 失败返回 503 retryable，meta 完整且无伪 URL |
| worker log redaction | 运维 | 待实施 | 日志不含 storage key、异常正文、签名或 traceback |
| 登录和设置权限 | super_admin/workspace_admin/content_user | 待实施 | 登录无预填；仅 super_admin 渲染 API Key/Provider 控件；后端 403 保持 |
| DAM 错误/空态与成片回读 | content_user | 待实施 | 403/5xx/network 与真实空态分离；上传确认后服务端列表可见 |
| 文件夹层级 | content_user | 待实施 | 真实嵌套 prefix 可导航，无第二目录树 |
| 商品/Brand Kit 部分失败 | content_user | 待实施 | 第二步失败显式可重试，不吞错、不宣称完整成功 |
| frontend non-root / MinIO port | 运维 | 待实施 | recreate 后容器用户与 9001 实际映射复读 |
| Golden Seed | 验收 | 外部数据阻塞 | 干净或显式 reset 数据库 verify 通过；不修改数量合同 |
| OpenAPI/docs current index | 审计 | 待实施 | Content 247/DAM 36 current 基线；旧数量仅历史 |
| 发布门禁 10.9/10.10 | 联合运维 | 延期 | 保持原状态，本轮不修改 |

## 2026-09-13 DAM 视觉打标 provider 决策基线

| 检查项 | 角色 | 当前结果 | 关闭条件 |
|---|---|---|---|
| 硬编码 DashScope/qwen-vl-plus | 运维/架构 | 待治理 | 选定 A/B/C 并完成唯一 provider、model、密钥和 Workspace 授权链路 |
| DAM API key 权限 | super_admin / Workspace | 待决策 | 密钥仅服务端保存；权限、撤销和跨 Workspace 失败可复核；浏览器/task payload 无密钥 |
| Golden Seed 视觉配置 | 验收 | 外部配置阻塞 | 私有 Seed 明确治理 DAM 视觉 capability，或按选定路线证明复用 Content 权威配置 |
| 真实识图链路 | content_user / worker | 未运行 | 真实 MinIO 对象→provider→`MediaTag`→DAM API/Chromium，失败不伪造标签 |
| 路线 A/B/C | 产品/架构 | 已选 B：Content 权威配置并代执行 | 单一 active `asset_tagging/vision_llm`、OpenAI-compatible、Workspace 显式授权；完成接线、测试和真实容器验收 |
| 设置页权限可见性 | super_admin / workspace_admin / content_user | 待修复 | 身份先行；仅 super_admin 加载 provider/key/scene 管理面；其他角色只看本 Workspace 能力状态或拒绝态 |
| 运行/测试代码 provider/model 解耦 | 开发/测试 | 待修复 | 源码和测试不含具体 provider/model 名称或默认值；受控私有 Seed/运行配置提供实际值 |
| 发布门禁 10.9/10.10 | 联合运维 | 延期 | 保持原状态，不纳入本项实施 |

## 2026-09-13 implementation closure note

## 2026-09-13 port and contract revalidation

| 检查项 | 当前结果 | 证据 |
|---|---|---|
| MinIO 控制台宿主端口 | 已验证 | 容器 9001 映射到 `127.0.0.1:9002`，容器 healthy，HTTP 200；`scripts/compose-auto-ports.ps1` 从 9002 起自动递增空闲端口 |
| Content 全量回归 | 已验证 | `531 passed, 8 skipped` |
| DAM 全量回归 | 已验证 | `58 passed, 2 skipped` |
| OpenSpec strict | 已验证 | change validation passed |
| DAM fresh image | 环境阻塞 | ffmpeg Debian 包下载极慢，未将未完成构建写成通过 |

## 2026-09-14 rerun implementation status

| 检查项 | 当前结果 | 证据 |
|---|---|---|
| DAM lint/startup/test cleanup | 已验证 | `58 passed, 2 skipped`; lint `0 errors`、1 existing warning; lifespan and AsyncByteStream cleanup |
| Current image replacement | 环境阻塞 | Docker config and named pipe return permission denied before build |
| DAM migration 012 | 未完成 | running database remains 011; no manual SQL used |
| Golden Seed provider verify | 未完成 | requires current content image and private provider configuration |
| Finished video real flow | 未完成 | no real video file was submitted; no false evidence recorded |

## 2026-09-14 current runtime continuation

| 检查项 | 当前结果 | 证据 |
|---|---|---|
| DAM runtime migration | 已验证 | Compose `dam-api` reports `012 (head)`; lease columns present on both task tables |
| Golden Seed provider verify | 已验证 | Existing data curated in place; container verify `ready`, 2 workspaces/5 users, text/image/vision ready |
| Frontend image replacement | 环境阻塞 | Node base-image token fetch from Docker Hub failed |
| Finished video browser E2E | 未验证 | Current browser image lacks worktree file input; no upload/MinIO POST/confirm/review/download requests recorded |


已完成路线 B 代码接线与本地验证：DAM 视觉任务仅经 Content HMAC `visual-tags` 执行，复用 `asset_tagging/vision_llm`、LLMConfig、场景、Workspace 授权和视觉 adapter；DAM 不含视觉密钥/provider/model 默认。UploadTask/FolderDownloadTask 使用 migration 012 租约，AI/folder 外部 I/O 与短事务分离，MediaTag source 为 `vision_llm`。媒体关联 PATCH 使用 body Actor；Script CRUD 保存 RequestReceipt 安全响应；storage provider transient error 为 503 retryable；异常 envelope 含 request/correlation/contract metadata；reconcile 日志脱敏。登录页空字段，设置页仅 super_admin 请求全局凭据，素材/成片错误态与上传回读、Brand Kit 部分失败、文件夹 prefix 层级和 frontend non-root 已接线。

验证：DAM 全量 58 passed/2 skipped；Content DAM 合同 5 passed；frontend typecheck 与 DAM/Content 静态集合通过；OpenSpec strict 与 compileall 通过。真实 Compose 当前仍为旧容器（MinIO 9001 运行映射尚未复读，DAM/Content 镜像未重建）；Golden Seed clean reset、migration 012 upgrade/repeat/downgrade、真实 MinIO/HttpOnly Cookie/Chromium 需部署窗口复跑，故 13.10.13/13.10.15 保持未完成。发布门禁 10.9/10.10 继续延期。


| 当前复跑审计 2026-09-13 | 部分通过 | Strict OpenSpec 46/46、Compose health、DAM/Content 测试、Alembic 011/repeat、Chromium 20 页面/Cookie/素材策略通过；镜像源码漂移、frontend lint、Content OpenAPI 14 项漂移、Golden Seed provider 配置及成片闭环仍未完成 | 不把静态测试、旧镜像、页面可见或 Provider 缺失时的禁用状态写成业务全功能通过 |
| RERUN-02A 运行迁移/租约 | 阻塞 | 工作树 012_task_leases.py 与 lease worker 尚未进入当前镜像/数据库；运行 DB 011 且表无 lease 列 | 部署时先执行既有 Alembic 012，再复读 worker 过期恢复，不手工改库 |
