# Change: 收敛未接线端点与控件接线缺口

## Why

2026-09-19 的浏览器验收把 138 项矩阵的 26 个「从未执行」ID 首次取证后（`artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl`，run `acceptance-noev-1789819201880`），暴露出一个**成体系的缺口**：后端能力已实现、产品面却没有路径；或者产品面放了控件、后端却没有能力。这类"看起来能用、实际到不了后端"的状态既不是通过也不是阻塞，无法用任何一端的单独结论关闭。

具体四类事实（均由本轮真实探针与调用方扫描得出，非静态推断）：

1. **治理面整体未接线**。6 个 Admin 端点（`/admin/provider-authorizations`、`/admin/providers`、`/admin/capability-presets`、`/admin/quotas`、`/admin/usage`、`/admin/content-audit`）后端全部 200，`/admin/users` 却只渲染账号管理，前端零调用方。
2. **同义路径长期并存**。非流式孪生与旧版本端点（`/apps/topic-studio/run`、`/ai/script-writer`、`/ai/script-writer/generate`、`/ai/status`）前端只调流式版；DAM 侧 `proposals` 6 条与 `videos/{id}/review-task` 无任何调用方。
3. **死代码与路径漂移**。`dam_iam_client` 的签名路径 `/api/v1/dam/iam/actors` 与 DAM 实挂 `/api/v1/iam` 不匹配，调用必然 404；且该客户端**已无任何 import 方**（`auth_service` 在 D5 之后改为同步直写 projection）。
4. **控件承载恒不可用文案**。`/dam` 与 `/dam/videos` 的 Eye 控件可点击，但打开的是硬编码「不可用」弹窗，全程 0 请求；且前端**从未引用**后端已返回的 `video_url`（实测为可用预签名 URL）。登录页 `Forgot Password?` 为 `href="#"`。

这四类各自都有一个共同性质：**产品承诺与后端事实不一致**。本 change 的目标是把每一处收敛为二选一 —— 要么真实接线，要么移除承诺 —— 不留第三种含糊状态。

## What Changes

本 change 分四个区域：A/B 为初次登记的收敛与新增；C/D 为 2026-09-20 复核后补录——C 是"已有能力到不了"的种子与可达性修复，D 是让验收能反映真实状态的验收基础设施。

### 区域 C：种子补齐与可达性修复（已实施）

依据 `docs/playbook/browser-click-acceptance-human.md` §0.2.2 的 **D14–D32 达成度审计**：Content 与 DAM 侧种子已实施并跑通（`media_files`=42、`tag_dimensions`=10、`review_tasks`=17 等，`demo-seed verify` 返回 `ok:true`），**唯一未做项是 D32**（`finished_videos`=0）。本区域补齐 D32，并修掉复核中被重跑暴露的三类产品缺陷与两个可达性缺口。

五项共同性质：**后端能力已经存在，只差一层转发、排序修正或种子补齐**。

| 编号 | 内容 | 性质 |
|---|---|---|
| C1 | `_seed_dam_finished_videos()`：按 D32 走真实审批链补齐 `dam.finished_videos` | 种子补齐 |
| C2 | `/uploads/*` 纳入 `next.config.ts` 同源代理 | 可达性 |
| C3 | `/mcp` 纳入同源 rewrite | 可达性 |
| C4 | `image-jobs/brief` 经同源入口 30s 断连 | 产品缺陷 |
| C5 | 分页排序缺全序 tiebreaker（4 处 OFFSET/LIMIT） | 产品缺陷 |

- **C1 不得直接写库造 `confirmed`**。DAM 自身校验 `source_script.status == "approved"`（`apps/api-dam/services/upload_task_service.py:323`），行 id、storage key、checksum、etag 均由 DAM 铸出；种子只驱动 `create_upload_task` → 上传真实对象 → `confirm` → 审批，与浏览器审批走同一条链。
- **C2 的依据是架构差异**：旧 `docker/content/nginx.prod.conf` 把同源 `location /` 整体 proxy 到 app，`/uploads/` 因此可达；当前 unified compose 把 frontend(3005) 与 content-api(8001) 拆成两个服务且**没有 nginx**，`next.config.ts` 只 rewrite 了 `/api/*` 与 `/health/*`，导致同一 URL 在 8001 返 200、在 3005 返 404。
- **C3 的服务端已挂载**（`apps/api/content/app/main.py:886` 处理 `/mcp`），只是同源入口未转发；`MCPTOOL-01/02` 卡片把"未在同源入口暴露"判为 blocked 而非 verified。
- **C4 的根因是代理超时，不是业务错误**：直连 `8001` 返回 `201`（实测 71.5s），经 `3005` 返回 `500`（实测 30.08s，正好是默认超时），frontend 日志为 `Failed to proxy ... ECONNRESET`。
- **C5 是确定性缺陷**：所有相关查询只按 `created_at` 排序，批量写入的行时间戳并列，Postgres 可任意返回物理顺序。实测对同一 `?page=2` URL 连发 6 次，前 5 次返回一行、第 6 次返回另一行。

### 区域 D：验收基础设施（待实施）

本区域修正"验收结论无法反映真实状态"的缺陷。**不改变任何产品行为**。

| 编号 | 内容 |
|---|---|
| D1 | §9.3 归约规则改为"真实性优先"，并只采信规范 schema 行 |
| D2 | `no-evidence-first-acceptance.spec.ts` 中写死的 `blocked` 理由与 WIRING 判据改为真实探针 |
| D3 | 新建 `canonical-ledger-redrive.spec.ts`，为 6 个无 spec 覆盖的 ID 取证 |
| D4 | `tested` 5 项由未参与修复的独立 Agent 复跑 |

- **D1**：现规则以"带 `matrix_id`+`state`"为唯一门槛，使**非规范 schema 的历史行**（大写 `HTTP` 键、空 `failure_reason`、无 `schema_version`/`record_kind`/`run_id`）与规范行等价参与归约，把底账中 6 个 `verified` 覆盖为 `failed`；排序又用 `sorted(key=st_mtime)`，而多个文件 mtime 完全相同，顺序不稳定。
- **D2**：`no-evidence-first-acceptance.spec.ts:481-490` 把 E 组 10 项**硬编码**为 `blocked` 并写明 `dam.media_files=0` —— 该理由在种子执行后已过期。WIRING-01/02 的判据则把"控件 `disabled`"当作唯一通过条件，与本 change 的实际实现（enabled + 播放真实 D-05 下载链 URL）相反，也与卡片原文（`verified` 含"明确 unavailable 业务态"）不一致。
- **D3**：`DCI-MCP-01`、`ENV-02`、`PAGING-01`、`WORK-04/05/06` 在仓库内**无任何 spec 覆盖**（`grep` 全部 `frontend/tests/*.ts` 零命中），因此无法重新取证。
- **D4**：5 项 `tested` 标记为"修复者自跑证据，待独立 Agent 复验"，按 D11/§9.11 不得由修复者自己置 `verified`。

### 区域 A：收敛（Convergence）—— 无新增业务能力

把已有后端能力的暴露面收回，或把死路由移除。**不新增任何用户可见能力**。

- **移除无调用方的 HTTP 路由**（逐条实测确认无调用方后才移除）：
  - `POST /api/v1/apps/topic-studio/run`、`POST /api/v1/ai/script-writer`、`POST /api/v1/ai/script-writer/generate`、`GET /api/v1/ai/status`；
  - `GET /api/v1/apps/asset-tagging/content-forms`、`GET /api/v1/apps/asset-tagging/campaign-types` —— **仅移除 HTTP 路由层**，`app.application.content_forms.list_content_forms` 与 `app.application.campaign_types.list_campaign_types` **必须保留**，因为 `app/adapters/prompt_builder.py:754-763` 与 MCP `get_app_config("asset_tagging")` 直接依赖 application 层。
  - DAM 侧 `proposals` 模块 6 条路由与 `GET /videos/{video_id}/review-task`，同步更新 `apps/api-dam/tests/test_openapi_baseline.py` 的 `EXPECTED_METHODS`。
- **移除死代码**：`apps/api/content/app/adapters/dam_iam_client.py`（21 行，零 import 方，零测试）。DAM 的 IAM 写路由继续返回 `409`，本项不改变该合同。
- **控件承载的恒不可用文案收敛**：
  - `/login` 的 `Forgot Password?` 死链移除（后端 `POST /api/v1/auth/forgot-password` 因邮件 sink 未授权返回 503，按 §9.10 第 8 行本期不实现）；
  - `/settings` 的语言偏好明确标注「仅本机偏好」并移出账号设置语义（不新建服务端偏好接口）。

### 区域 B：新增（New capability）—— 需同步跨域合同

新增用户可见能力。**这些项会改变产品面，必须按 `DAM 侧实现使用说明.md` 的规则同步跨域合同文档**。

- **治理面接线**：`/admin/users` 增加治理 Tab，接线上述 6 个端点（读 + 写）。三项强制约束：
  - `content-audit` 的 `output_summary` / `request_summary` 与 `providers` 的 `credential_keys` **必须先脱敏**才能下发。实测 `output_summary` 返回 `/uploads/generated_images/<offer>/<hash>_<job>.png` 这类内部路径；`request_summary` 含 `selling_point` 等业务文案。脱敏口径见下。
  - `usage` 与 `content-audit` **补充 `workspace_id` 查询参数**（现仅支持 `account_id` / `capability`，多 Workspace 下无法按 Workspace 查看）。
  - 治理面 UI **不得出现英文大段字段**：capability（`text_llm`）、provider_kind、object_type、status、dam_role 等枚举 SHALL 经中文标签映射呈现（沿用 `frontend/src/lib/content-labels.ts` 既有模式）。
- **下载链补全**：单文件下载已接线；**文件夹下载**新增真实产品路径；**批量下载**由前端串行逐文件实现。
- **视频预览真实接线**：`/dam` 与 `/dam/videos` 的 Eye 控件改接后端已返回的 `video_url` 做浏览器原生 `<video>` 预览，移除硬编码不可用弹窗。

### 跨域合同同步（区域 B 的强制附带项）

按 `DAM 侧实现使用说明.md`「合同变更必须提升 `contract_version` 或通过兼容字段扩展，并同步双方 OpenAPI 和合同测试」：

- 文件夹下载是**纯新增端点**，不修改任何既有 payload 形状，故走**兼容字段扩展**路径，`contract_version` **保持 `dam-content.v1`**。
- 在 `DAM 侧实现使用说明.md` 的 **D-05 素材短期访问**章节下扩展子章节，定义文件夹下载的两条链路（`GET /media/folders/download-link`、`GET /media/folders/download-tasks/{task_id}`）、鉴权、响应字段与轮询语义。
- 同步更新该文档第 810 行交付清单（`D-01–D-08 已出现在 DAM OpenAPI`）与第 892-894 行联调清单。

## Capabilities

### Modified Capabilities

- `content-dam-integration-adapter`：DAM 下载能力从"单文件"扩展为"单文件 + 文件夹（异步打包）"；移除无调用方的 `proposals` 与成片 `review-task` 查询路由；删除与实挂路径不匹配的 `dam_iam_client` 死代码。
- `workspace-provider-binding-governance`：Provider 授权、Provider 配置、能力预设、配额、用量、内容审计六个治理面从"后端已实现、无产品入口"收敛为有可达入口且真实读写；`usage` / `content-audit` 支持按 Workspace 过滤；审计与 Provider 响应按脱敏口径投影。
- `content-workbench-ui-parity`：`/dam` 与 `/dam/videos` 的预览控件改接真实 `video_url`；下载动作在 `/dam`、`/dam/videos`、`/dam/audits` 三页复用同一资源类型判定；批量下载由前端串行逐文件执行。
- `content-browser-acceptance`：本 change 的每一项必须以真实浏览器点击 + HTTP + DB 复读 + 刷新 + 清理取证，并追加进 `runs-20260825.jsonl`；不得以"代码存在"或"测试通过"替代。区域 D 追加三项：归约只采信规范 schema 行；验收卡片不得把已过期的前置写死为 `blocked`；无 spec 覆盖的 ID 必须补 spec 后方可判态。
- `golden-seed-acceptance-data`：DAM 域种子在 Content 种子之外补齐 `finished_videos`，且必须经真实审批链产出（C1），使"卡在 DAM 前置"的验收 ID 有可复现的数据基础。
- `mcp-tool-governance`：MCP Streamable HTTP 入口在 unified 架构下通过同源 rewrite 暴露，使浏览器入口可调用工具面（C3）。

### New Capabilities

无。本 change 不引入新的 spec 能力域；区域 C/D 的 requirement 全部增量写入上述既有 capability。

## 非目标（Non-goals）

- **不修改 `content_role → dam_role` 映射与域授权模型**。`add-domain-scoped-access-and-unified-identity` 已交付，本 change 不触碰。
- **不实现视频抽帧缩略图**。`get_video_snapshot_url` 保持未实现；预览走 `video_url` 原生播放。用户已明确接受浏览器拉取原始视频文件。
- **不新建批量下载后端能力**。`batch-download-link` 的 `503 BATCH_DOWNLOAD_PROVIDER_UNAVAILABLE` 是**刻意的防御性占位**（代码注释明写"不创建伪任务/URL"），保持不动且不在 UI 暴露；批量由前端串行实现。
- **不实现邮件 sink**。`forgot-password` 后端能力保留，但入口移除。
- **不新增服务端语言偏好接口**。语言偏好维持本机范围语义。
- **不改 `contract_version`**。保持 `dam-content.v1`。区域 C 全部为既有端点在新架构下的可达性修正与种子补齐，不修改任何既有 payload 形状。
- **不动 G 组外部前置项**（Provider 未终态、平台账号未授权、D4 延期）。这些按 §9.10 在本 change 内登记为 `wontfix` 并移出产品分母，但不做代码改动。
- **不改 `image-jobs/brief` 的同步语义**。它仍是同步长请求；本轮只修代理超时使其可达，异步化登记为后续 change（见 design.md 决策 12 的风险段）。
- **不新建第二套 DAM 种子机制**。C1 扩展既有 `demo_seed.py` 的 `_seed_dam()`，复用其 `_dam_store_object` / `_dam_binding` / `_stable_key` 既有件，不引入并行实现。
- **不删除或改写历史证据行**。D1 修正的是**归约口径**，不是证据文件本身；`artifacts/browser-replay/**` 保持 append-only。

## 验收口径

本 change 完成必须同时满足：

1. `openspec validate close-content-unwired-surface-gaps --strict` 通过。
2. 区域 A 的移除项：`openspec/specs/**` 与 `docs/Content/07-API契约.md`、合同文档、OpenAPI 快照、`EXPECTED_METHODS` 基线全部一致，无残留引用。
3. 区域 B 的新增项：每一项有真实浏览器取证行（点击 → HTTP → DB 复读 → 刷新 → 精确清理）。
4. 全量回归：`apps/api/content/tests` 550+、`apps/api-dam/tests`、`frontend/tests/*.test.mjs` 216、`pnpm typecheck`、`pnpm build` 全绿。
5. `golden_seed verify` 返回 `status=ready`；DB 无 `acceptance-` 残留。
6. 【验收矩阵文档】`docs/playbook/browser-click-acceptance-human.md` 的链路表、卡片、§9.10、§9.11 与本 change 的裁决一致。

区域 C/D 追加口径：

7. **C1**：`python -m app.cli demo-seed build` 连续两次运行，第二次的 `finished_videos.created` 必须为 `0`、`updated` 为预期值（幂等，D19）；`demo-seed verify` 返回 `ok:true` 且**每 workspace 至少 1 条成片、无 `pending_review` 滞留**。
8. **C2/C3**：同一 URL 在浏览器入口（D9 的 `3005`）与 API 直连（`8001`）返回一致状态；`/uploads/<真实生成物>` 在 `3005` 返 200；`POST /mcp` 在 `3005` 返回鉴权响应而非 `404`。
9. **C4**：`POST /api/v1/image-jobs/brief` 经 `3005` 返回 `201` 而非 `500`，且耗时不被代理提前切断。
10. **C5**：对固定数据集，同一 `?page=N` URL 连发 6 次必须返回同一行（确定性）。
11. **D1**：非规范 schema 的行 SHALL NOT 参与归约；脚本必须报告被跳过的行数。
12. **D2**：验收 spec 中 SHALL NOT 出现写死的 `blocked` 理由 —— 阻塞必须由真实探针当场判定。
13. **D3**：6 个 ID 各有规范行写入 `runs-20260825.jsonl`。
14. **D4**：5 项 `tested` 由未参与修复的独立 Agent 复跑，`verified_by` 非空。
