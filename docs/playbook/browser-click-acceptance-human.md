# Content 浏览器点击验收人类实施手册

> 本手册是唯一人类执行入口。新人按页面链路和 ID 卡片执行，不需要了解实现。
> 机器证据唯一写入 ../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl；该文件只追加，不覆盖、不删除历史行。
> 手册中的“启动参考态”只用于开始前定位；“本次人工执行态”必须由本次操作决定并追加 JSONL，不得把参考态当作结果。

## 0. 唯一当前口径（2026-09-17 建立）

> 本节 supersede 所有 change 级验收矩阵。自本日起**本文件是唯一的当前验收裁决与执行入口**。
> `openspec/changes/content-full-surface-real-replay-acceptance/acceptance-matrix.md` 与
> `openspec/changes/implement-dam-side-content-integration/acceptance-matrix.md` 降为历史过程记录，
> 只保留追溯价值，不再作为“当前通过”的依据；两份矩阵头部已加 supersession 指针。

### 0.1 口径规则

- 裁决只有四态：`verified / failed / blocked / tested`（判定见第 2 节）。严重级别（CRITICAL/WARNING/SUGGESTION）与执行结果相互独立，不得互相代替。
- `verified` 只能由“真实点击 → HTTP/trace → API/DB 复读 → 刷新 → 适用时失败/重试 → 精确清理 → DELETE/404”整链导出。
- 以下均**不构成** `verified`：代码存在、静态测试通过、typecheck/build 绿、页面可达、历史截图、health 200、OpenAPI diff 0、旧矩阵的历史“通过”。
- 外部前置缺失记 `blocked`，写 owner 与解除条件，不制造业务失败，也不以 compat/stub/mock/合成数据冒充 real。
- 结果只以第 4 节链路表 + 第 5 节 ID 明细 + 对应 JSONL 行为准。`docs/audits/*`、各 change 的 `verification-evidence.md`、旧 playbook 均为输入或历史；与本文件冲突时以本文件为准。

### 0.2 已确认决策（2026-09-17 用户裁决）

| # | 议题 | 决策 | 生效后果（含待同步项） |
|---|---|---|---|
| D1 | 事实源冲突（Content 矩阵标 `[B-DAM]` 阻塞 vs DAM 矩阵标 real 三链路“通过”） | **以本文件为唯一当前口径**，两份 change 矩阵降为历史 | 两份矩阵头部加 supersession 指针；不再允许“A 矩阵通过、B 矩阵阻塞”的并行结论 |
| D2 | Golden Seed 验收基线（5 用户旧图 vs 7 身份新图） | **采用 7 身份新图**，含纯 Content 与纯 DAM 边界身份；`users.content_enabled` 已退役，改由 `content_role != 'none'` + `workspace_domain_grants` 推导 | 以 `docs/GOLDEN-SEED.md` 与 `add-domain-scoped-access-and-unified-identity` 为准；“2 Workspace / 5 users”只作历史。`RBAC-01`、`ADMIN-01/02`、`SHELL-02` 的角色矩阵按 7 身份重放 |
| D3 | Content 是否引用 DAM 标签（`source_tags_snapshot` / `custom_tags_snapshot`） | **正式废弃**：Content 只保存来源身份/版本/可用性，标签主权归 DAM，Content 标签由自身打标流水线产出 | 待同步修订 `docs/Content/22-DAM域对接契约清单.md` 与根目录 `DAM 侧实现使用说明.md` 的域边界表与 C-02 事件表（重复的 `DAM 侧实现使用说明.staged.md` 已按 D6 删除）；`media.tags_changed` 不再是 Content 事实来源 |
| D4 | 三浏览器与移动视口是否硬门禁 | **Chromium 为硬门禁**；Firefox/WebKit 与 390×844 为可选覆盖，记为延期运维项 | `BROWSER-01` 只以 Chromium 判通过；Firefox `browserContext.newPage` 崩溃与 WebKit 超时不阻断当前 Gate；视口统一为 390×844 |
| D5 | Binding IAM projection 机制（一次性离线 ETL vs 同步直写） | 以 `add-domain-scoped-access-and-unified-identity` 的**同步直写 projection** 为运行时路径，不再依赖离线 ETL；不新增跨 schema 外键，DAM IAM 写路由继续返回 `409` | 待同步修订仓库入口 `AGENTS.md` 与两份矩阵中的“一次性 ETL”表述；HMAC、RequestReceipt、审批快照完整性合同不变 |
| D6 | 主 spec（`openspec/specs/**`）与已实现行为相反 | **同步修订并归档**：按 D2/D3/D5 改 `content-dam-integration-adapter` 与 `assistant-agent-runtime` 主 spec，把已达到完成态且无未决阻塞的 change 归档，并删除与 `DAM 侧实现使用说明.md` 完全重复的 `DAM 侧实现使用说明.staged.md` | 主 spec 中 `tag snapshot` / `initializes existing Content tags from the source snapshot` / `content_enabled` / 一次性 ETL 的表述全部失效；`content_enabled` 列已被 `dom1_domain_scoped_identity` 物理删除，引用它的 spec 语句必须改写为 `content_role != 'none'` + 域授权 |
| D7 | 未完成 change 的积压（实测 **16** 个，非 15） | **逐个裁决存废**：真完成的归档、仍有价值的保留并写 owner 与阻塞条件、`add-dam-content-three-flow-production-integration`（1/93）、`review-database-base-tables-20260914`（0/16）与结构损坏的 `fix-content-real-replay-gaps`（No tasks）三个先定存废 | 裁决结果与 owner 写入本文件第 8 节；未裁决前不得把其中任何一项当作已交付能力 |
| D8 | 矩阵外能力的入册边界 | **只把产品面可达能力入产品验收分母**（域级授权、DAM 标签写面、DAM 引用素材自打标、平台账号浏览器 handoff、MCP 工具面、飞书 bot、DAM real 链）。迁移升降级、worker 租约、`browser-session` WebSocket 等**运维项暂不入产品册** | 产品册的每条 ID 都必须是“面向最终用户的功能 + 浏览器真实点击可复现”；运维项单列，不得混入产品验收统计。见 5.8 分组 |
| D10 | 138 项的推进顺序 | **三阶段**：① 17 `failed` + 10 `tested` 的已知问题修复闭环 → ② 32 `no_evidence` 首次验收 → ③ 54 `verified` 因代码已变（D2/D3、域授权、标签接线）逐条复核 | 每阶段内部按 §9.5 的并行组与串行链执行；阶段间不交叉，避免根因互相干扰 |
| D11 | 执行 Agent 的修改权限与协作 | **只允许修测试 / fixture / 环境类缺陷**（如 baseURL、等待、选择器），**不得改产品代码**；所有发现必须写进问题登记（见 §9.11）供**其他 Agent 在其它 worktree 并行读取并修复** | 产品缺陷只输出根因 + 最小修复建议；修复完成后该 ID 必须由**另一个** Agent 独立复验，不得由修复者自证 |
| D12 | 外部阻塞项分类 | **逐个实测分类**：本轮可清除（`[B-DAM]`、`[B-SECRET]` 本地、Provider、前端镜像）、已废弃（`[B-ID-DATA]`、`[B-DAM-UI]`）、本期不实现（`[B-OBS]`、平台账号与外发、邮件 sink、发布门禁 10.9/10.10） | 本期不实现项**移出产品分母**，不占用验收轮次；详见 §9.10 |
| D13 | `DOMAIN-05` 与 §9.9 缺口收口 | **补路由 + 开收口 change**：为域授权新增 grant 路由与管理页（补齐"售出/撤回域"），并把 12 个无浏览器路径 ID + 9 组重复实现开成一个收口 change 统一去重补全 | 收口 change 完成前，`DOMAIN-05` 保持不可执行；§9.9 的 A/C 组不得计入 D8 的产品面分母 |

### 0.2.2 演示数据注入决策（D14–D32，2026-09-18 用户裁决）

针对"演示时大量空数据、未被使用的知识、KOL 与平台信息缺失"的补充注入计划。**未执行前，任何一项都不得当作已交付。**

> **执行状态（2026-09-20 复核）**：D14/D19/D22/D30/D31/D32 的 Content 侧与 DAM 侧种子**均已实施并跑通**（`python -m app.cli demo-seed build|verify`，verify 返回 `ok:true`、`problems:[]`）。
> **D32 已实施**：`dam.finished_videos` 由 0 补齐为**每 Workspace ≥1 条**（实测 3 条：种子 2 条 `source_domain=dam` + 链路 1 条 `source_domain=content`），全部 `approved` 且 `available`，无 `pending_review` 滞留。补齐方式遵守 D32 红线：**经既有上传链**（`create_upload_task(resource_type="finished_video")` → 真实写对象 → `confirm` → 审批至 `approved`），**未直接写库造 confirmed 状态**。
> 逐条达成度见下方「D14–D32 达成度审计」。

| # | 议题 | 决定 |
|---|---|---|
| D14 | 存在形式 | **仓库内幂等 seeder（`app/cli.py` 的 `demo-seed` 子命令）+ 仓外快照**；不保留仓库外脚本 |
| D15 | 真实性红线 | **不伪造**：平台账号保持 `last_verified_at=NULL`；`publishing_channels` 与 `workspace_feishu_configs` **不再当作缺口**；只补不依赖外部前置的本地账本 |
| D16 | 范围 | Content 侧按下表补齐；**并新增 DAM 域种子**以解开卡在 `dam.media_files=0` 等前置的验收 ID —— **已实施**：`apps/api/content/app/scripts/demo_seed.py` 的 `_seed_dam()`，经 `demo-seed` 子命令暴露 |
| D17 | 语气 | **暂不修改**（"语气过分生硬"本轮不处理） |
| D18 | uploads 持久化 | 给 `content-api` 加卷挂载 `/app/uploads`（当前无挂载，容器重建即丢 122 文件 / 135MB）。**已落地，但仅挂卷不够**：卷为 `reset-unified_content-uploads`；2026-09-21 补上遗漏的属主步骤——`content-storage-init` 一次性 root 服务（`chown -R 10001:10001`），否则 `content-worker`（uid 10001）对卷挂载点不可写，见 `ISSUE-20260921-069` |
| D19 | 与 golden_seed 共存 | seeder **后置幂等**：在 `golden_seed` 之后可重复执行；不修改 `_purge_workspace_graphs` / `_replace_users` 的基准行为 |
| D20 | 验收隔离 | **不引入演示命名空间**；当前种子数据即真实数据；演示期不受矩阵约束。**已知后果**：`WORK-01`、`PAGING-01`、`OFFER-10`、`OFFER-01`、`KOL-03` 的断言会因数据量变化而失效，记为已接受取舍，不得误判为回归 |
| D21 | source_app | 现有 12 条 creations 的 `demo_seed` **改用仓库已知值 `content_studio`**（落在 `creations.py:66` 的"保存后未仿真"分支，不触发自动预测） |
| D22 | 幂等键 | **确定性 UUIDv5**（固定 namespace + workspace + 自然键），不引入台账表、不在 UI 暴露标记 |
| D23 | 内容来源 | **手写静态**：不调 LLM 生成演示内容，保证幂等与可 review |
| D24 | 归属校正 | 每次运行把演示数据的 `created_by_user_id` 校正到当前 golden 用户（`golden_seed` 的 `delete(User)` 会让旧归属悬空） |
| D25 | 工具落点 | `app/cli.py` 新增 `demo-seed` 子命令（与 `reset-password`、`import-dam-bindings` 同级），提供 `build` / `verify` |
| D26 | 快照 | 快照 = **pg_dump + uploads 卷 + MinIO 对象 + 本地素材缓存**，存到**仓库外**；配 `scripts/demo-snapshot.ps1 -Mode Save\|Restore`，Restore 后必须做健康与数据复读校验 |
| D27 | 预测快照 | **跑真实预测生成**（不手写 `input_snapshot_hash`，按 AGENTS.md 不新增未授权 hash 用法）；`lightgbm_fast` 与 `lightgbm_persona_accuracy` **两档都要**，需先配真实 LLM |
| D28 | 学习权重 | 补 `strategy_learning_weights` 但 **`learning_active=false`** + 真实小样本 + metadata 注明未达门槛；不得伪造"已从满窗样本学到结论" |
| D29 | Oransim 接线 | 把 `oransim` 服务**加进根 `docker-compose.yml`**（现 `ORANSIM_BASE_URL=http://oransim:8001` 在该网络不可解析，实测 `gaierror`；`host.docker.internal:18003` 可达但耦合旧项目） |
| D30 | DAM 写入通道 | seeder **走 DAM service 层 + 真实 MinIO S3 客户端**（写入真实对象，保证 checksum/etag 存在，避免 `409 STORAGE_METADATA_UNVERIFIED`） |
| D31 | DAM 规模与素材 | DAM 各表 **30–50 条**（含文件夹分层），Content 侧维持中规模 12–16。素材 = **Wikimedia Commons（CC；须先把确切文件 URL + 许可证写入仓库文档再下载）+ 仓库现有真实文件**（browser-replay 截图、`artifacts/video-acceptance/golden-seed-e2e.mp4`）。两段式：**fetch 段落本地素材缓存**（一次性、显式）、**seeder 段离线只读缓存** |
| D32 | DAM 成片前置 | `finished_videos` 需要的 "confirmed 脚本 submission" **走真实 C-01 审批链**（Content 送审 → DAM ReviewTask → DAM 审批 → 签名回调 → `approved`），顺带解开 D-01/D-02/C-01；不得直接写库造 confirmed 状态 —— **已实施**（2026-09-20）：`demo_seed.py` 的 `_seed_dam_finished_videos()` 走既有上传链补齐，`finished_videos`=3、全部 `approved`+`available`、无 `pending_review` |

**D14–D32 达成度审计（2026-09-20，逐条对代码与 DB 实测）**：

| 决策 | 要求 | 实测结论 | 证据 |
|---|---|---|---|
| D14 | in-repo 幂等 seeder，落 `app/cli.py` 的 `demo-seed` 子命令 | ✅ 已达成 | `app/cli.py:354-372`（子命令）+ `app/scripts/demo_seed.py`（1559 行实现） |
| D16 | 新增 DAM 域种子 | ✅ 已达成（D32 除外） | `demo_seed.py:1320 _seed_dam()` |
| D19 | post-hoc 幂等，跑在 `golden_seed` 之后，不改 purge/replace 语义 | ✅ 已达成 | `demo_seed.py:1427-1428` 注释明写「DAM writes go over the contract, so they run after the Content transaction has committed」；重跑只 update 不 duplicate |
| D22 | 确定性 UUIDv5 | ✅ 已达成 | `demo_seed.py:76 DEMO_NAMESPACE` + `:166 stable_id()`；实测重跑 `created/updated` 计数稳定 |
| D25 | `build` / `verify` 两个动作 | ✅ 已达成 | `app/cli.py:368`；实测 `verify` 返回 `ok:true`、`problems:[]` |
| D30 | 经 DAM service 层 + 真实 MinIO 写对象，保 checksum/etag | ✅ 已达成 | `demo_seed.py:910 _dam_store_object()` 真实 POST 预签名目标；`verify` 断言 `missing_storage_metadata: []`（21/21 每 workspace 均有 checksum+etag） |
| D31 | 各表 30–50 条含文件夹层级；素材用仓库现有真实文件 | ✅ 已达成 | `media_files`=42、`tag_options`=40；`relative_path` 为真实两层路径（如 `产品图/细节/iced-latte-hero-38.png`）；`DAM_MEDIA_SPECS`(`:400`) 引用仓库内真实素材名 |
| **D32** | **成片走真实 C-01 审批链** | ✅ **已达成** | `demo_seed.py::_seed_dam_finished_videos()` 经 `create_upload_task(resource_type="finished_video")` → `_dam_store_object`（真实 MinIO）→ `confirm` → 审批 `ReviewTask`；实测 `finished_videos`=3、`approved`=3、`pending_review`=0、`script_id` 与 checksum/etag 均非空。**未直接写库**（`_seed_dam()` 的 "deliberately untouched" docstring 已同步移除） |
| D26/D27/D28 | 快照 / 预测快照 / 学习权重 | 未审计（本轮范围外） | — |

**由此得出的两条口径**（后续任何人不得再写反）：

1. 「DAM 域全部为 0」**已过期**。除 `finished_videos` 外，DAM 各业务表均有真实数据。任何「卡在 `dam.media_files=0`」的阻塞理由都不成立，必须实证重跑。
2. 「D 组 10 项 blocked 于 DAM 种子缺失」**只对其中 3 项成立**（需成片的 `CONSIST-01`、`CONSIST-02`、`DAMREAL-01`）。其余 7 项的前置已具备，其 `blocked` 属**验收 spec 写死了过期的阻塞理由**，不是数据缺失。

**执行前必须知道的推导结论**（本轮代码勘察所得，均已实测）：

- 现有 32 条知识**没有一条 `selling_point`**，而 `OFFER_COVERAGE_MISSING_LABELS` 列了「核心卖点」→ 商品完整度会长期显示缺核心卖点；补数据必须覆盖全部 9 个合法 `knowledge_type`（`brand|audience|scenario|pain_point|selling_point|objection|proof|faq|general`）。
- Content 的预测是**纯 HTTP 客户端**（`prediction_service.py`，路径 `/api/predict` 与 `/api/v2/world_model/predict`），**无进程内回退**；`ORANSIM_BASE_URL` 默认 `http://oransim:8001`，当前网络内不可解析。
- Oransim 现运行于旧项目容器 `content_feat_submit_adapters-oransim-1`（宿主 `18003`），其 `llm.mode=mock`、`api_key_set=false` → persona 档位会产出 `source=mock-fallback`，而 `prediction_service.py:1128` 将其列入黑名单，**不得记为成功**。
- 现有 6 条 `publishing_jobs` **全为 `article`**、`payload_snapshot` 无 `content_type` 键 → 不能作为 `finished_videos` 的前置（需要 script + confirmed）。
- `/app/uploads` **已是命名卷** `reset-unified_content-uploads`（实测命令：`docker inspect $(docker compose ps -q content-worker) --format '{{range .Mounts}}{{.Type}} {{.Name}} -> {{.Destination}}{{"\n"}}{{end}}'`；2026-09-21 复测 **62MB / 101 文件**，含注入脚本写入的 `demo/` 目录）。
  > **勘误（2026-09-21）**：本节此前写的「**无卷无挂载**（位于容器可写层），122 文件 / 135MB」是错的。D18（§0.2.2）早已决定为 `content-api` 加卷挂载，卷也确实存在。真正缺失的是**属主步骤**：卷挂载会掩盖 `Dockerfile.browser` 构建期的 `chown -R openlucid:openlucid /app/uploads`，全新卷以镜像目录属主（`root:root 0755`）播种，于是唯一持久化生成媒体的 `content-worker`（uid 10001）不可写 → `PermissionError: [Errno 13] ... 'uploads/generated_images/article_cover'` → `IMAGE_GENERATION_FAILED` / HTTP 500。已由 `content-storage-init` 一次性 root 服务修复，见 `ISSUE-20260921-069`。
- ~~DAM 域当前：`media_files`/`media_tags`/`tag_dimensions`/`tag_options`/`review_tasks`/`finished_videos`/`scripts`/`upload_tasks`/`dam_proposals` **全部为 0**；`dam.users`=6、`workspace_members`=7、`request_receipts`=128。~~
  - **2026-09-20 实测（DAM 种子已执行，此行是历史快照，勿再引用）**：`media_files`=42、`media_tags`=119、`tag_dimensions`=10、`tag_options`=40、`review_tasks`=17、`scripts`=10、`upload_tasks`=42、`dam_proposals`=6、`dam.users`=6、`workspace_members`=7、`request_receipts`=2094；**`finished_videos`=0**（当次快照；D32 完成后为 3，见下方"D32 已实施"）。
  - 分布：两个 Workspace 各 21 条 media；`file_type` = image 27 / video 9 / document 6；**全部 42 条都在子文件夹内，根层 0 条**。

### 0.3 已知失效的旧结论（不得再引用为当前通过）

- **5 人图证据全部失效**：`docs/audits/*`、两份矩阵与旧 playbook 里基于“2 Workspace / 5 users”的角色矩阵、Golden Seed 投影与 RBAC 结论，在 D2 生效后仅作历史。
- **`BROWSER-01` 三引擎结论失效**：改为 Chromium 单引擎判据（D4）；Firefox/WebKit 的旧“通过/阻塞”记录均不再计入分母。
- **DAM 侧矩阵 2026-09-12 的 real 三链路“通过”与同文档 2026-09-14 的“成片 E2E 未验证”互相冲突**，两者都不作为当前裁决；成片链以本文件 C8 链路重新登记。
- **任何以 compat/stub/mock 达成的“通过”**，不得外推为 real 链路通过。
- **主 spec（`openspec/specs/**`）当前不可作事实依据**（D6）：它仍写着已废弃的 tag snapshot、已被物理删除的 `content_enabled` 列与已改口径的一次性 ETL。在 D6 修订完成前，主 spec 只作历史输入，不得据此推断实现要求。
- **运维项不进产品分母**（D8）：迁移升降级、worker 租约、`browser-session` WebSocket 等即使有真实证据，也不计入产品验收统计；反之，产品册的每条 ID 都必须能用浏览器真实点击复现，不得用纯 HTTP 探针代替。

## 1. 全局执行门禁

- 使用当前 fresh Compose、真实 Cookie、真实浏览器点击和现有 Content API/service/contentApi；禁止 localStorage mock token。
- **入口固定为同源前端 `http://127.0.0.1:3005`**（D9）：Next 前端经 `/api/:path*` rewrite 代理到 Content API，浏览器与 API 同源，Cookie 与 SSE 都用 `credentials: include`。不得改用旧项目的 18081、`CONTENT_API_INTERNAL_URL` rewrite、直连 API `8001` 或本机 dev 作为验收入口；每次 run 在 JSONL 的 `http` 字段写明实际入口。
- 每个 ID 只执行一个声明的业务操作：点击 -> HTTP/trace -> API/DB 复读 -> 页面刷新 -> 适用的失败/重试 -> 精确清理 -> DELETE/404。
- 禁止真实平台登录、外发、发布、DAM 审批、创建 remote ID；禁止 mock、fallback、预填成功或新增 client/store/DTO。
- Provider、DAM、浏览器 harness 或身份前置缺失时停止写操作，记录 blocked、owner、解除条件和零副作用。
- tested 只表示执行中间态；最终必须收口为 verified、failed 或 blocked。

## 2. 四态判定

| 状态 | 判定 |
|---|---|
| verified | 声明操作已执行；HTTP/trace、API/DB 复读、刷新、适用的失败/重试和 DELETE/404 清理全部成立。 |
| failed | 前置条件可用且操作已执行；目标断言明确失败，保留 HTTP、trace、原因和清理结果。 |
| blocked | 外部/环境/授权前置缺失；停止在边界，不制造业务失败或成功，记录 owner、解除条件和零副作用清理。 |
| tested | 仅用于执行中间记录；存在未完成的真实证据链时不得作为最终结论。 |

## 3. 反馈模板

每项完成后立即复制以下模板，填入本次事实并追加为一行 JSONL；不要填入 Cookie、Token、JWT、Provider key、原始 Workspace/remote ID。

~~~json
{
  "matrix_id": "<ID>",
  "state": "verified|failed|blocked|tested",
  "http": "<method/path/status>",
  "trace": "<trace path or safe trace id>",
  "evidence_path": "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
  "owner": "<responsible owner>",
  "failure_reason": "<empty only when no failure>",
  "cleanup": "<DELETE status, GET 404, DB residual, or read-only zero-side-effect result>"
}
~~~

## 4. 业务链路总表与页面链路索引

### 4.1 业务链路总表（第一层）

链路表只回答“这条业务链现在能不能走通、由谁负责”。逐项事实以第 5 节 ID 明细 + JSONL 行为准；链路裁决由其覆盖 ID 聚合得出，不单独取证。

| 链路 | 业务链路 | 主要路由 / 入口 | 覆盖验收 ID | 当前裁决 | owner |
|---|---|---|---|---|---|
| C1 | 登录、身份与域授权 | `/login`、`/admin/users`、`/api/v1/auth/*`、`/api/v1/admin/accounts` | AUTH-01/02/03/04、ADMIN-01/02、RBAC-01/03、SHELL-02、DOMAIN-01~06 | **需按 7 身份重放**（D2）；旧 Chromium 5 人图证据已失效；域级授权能力从未有过验收 ID（D8 新补） | Content IAM / Admin owner |
| C2 | 外壳、导航与共享壳层 | 13 个 Content 路由、侧栏、Workspace 切换器、顶部反馈 | SHELL-01/03/04/05、MOBILE-02/03、BROWSER-01、BOUND-01/02 | Chromium 子集 verified；三引擎按 D4 延期 | Content shell owner |
| C3 | 设置、MCP 与系统治理边界 | `/settings` 各 Tab、`/mcp`、`/api/v1/settings/*`、`/api/v1/admin/*` | SET-01~10、DCI-MCP-01/02、ENV-02、ORPHAN-01/05/06 | 治理面接线方案见 §9.12（`ORPHAN-01` 6 端点全接）；**`/mcp` 同源 rewrite 已加，3005 → 401**（原 404），`MCPTOOL-01/02` 可重跑；`ORPHAN-03` 移除、`ORPHAN-05` 写书面归属（§9.11b E 类） | Settings / MCP owner |
| C4 | 商品、品牌与知识资产 | `/content/offers`、`/content/brands`、`/content/knowledge`、`/content/kols` | OFFER-01~10、BRAND-01~05、KNOW-01~04、KOL-01~04、HIST-01 | 多数 verified；`OFFER-10` 分页与 `SIM-03` chooser 需 fresh 重放 | Content asset owner |
| C5 | 创作工作台与 AI 场景 | `/content/topic`、`/content/article`、`/content/script`、`/content/image`、`/content/assistant` | STUDIO-01~05、ASSIST-01~05、ASSIST-PI-01、AI-SCENE-01、CONCUR-01 | **"外部 Provider 未稳定"已过期**（§9.11b C 类）：`STUDIO-02/03/04` 的 Provider 前置已实证具备（oransim healthy + 真实 persona 快照）→ 重跑；`ASSIST-05` 真实根因是 **`pi-runtime` 未进根 compose**（部署缺口，非产品）；`CONCUR-01` 是**探针时序**缺陷（停止控件真实存在）；`STUDIO-05` 曾同时有**文件名过期**（跨 spec 产物依赖）与**真实写盘缺陷**——`content-worker`(uid 10001) 对命名卷 `/app/uploads` 不可写（`ISSUE-20260921-069`，已由一次性 root 服务 `content-storage-init` 修复）；2026-09-21 复跑后 `STUDIO-02/03/04` 与 `STUDIO-05` 均 `verified`（`STUDIO-05` 为真实成功终态：`brief 201`、job `completed`、asset `GET 200`） | AI provider owner |
| C6 | 素材链（DAM 软引用、标签与自打标） | `/dam`、`/dam-proxy/media*`、`/dam-proxy/tag-dimensions*`、Offer 素材 Tab | BOUND-03、ASSET-AI-01、DAMTAG-01/02/03、SELFTAG-01、WIRING-01/02/03、CONSIST-01/02 | 标签写面与自打标为 09-14 新接线，**需按 D3 重设期望后 fresh 重放** | DAM media owner |
| C7 | 审核链（D-01/D-02/C-01） | `/dam/audits`、`/dam/scripts`、`/content` 发布前确认 | WORK-03、PUBLISH-03、CAP-GATE-01、CONSIST-01 | compat 分支 verified；real 分支 **blocked** | DAM review owner |
| C8 | 成片链（C-03/C-04 → D-06~D-08） | `/dam/videos`、`/content/publish` 成片 / 来源素材区 | CAP-GATE-02、UI-01、A11Y-01、WIRING-04、ORPHAN-08、DAMREAL-01 | **前置已具备**：`finished_videos`=3（全 `approved`+`available`）、`DAM_INTEGRATION_MODE=real`（`UI-01` 的 `mode=compat` 证据已过期）。扣 `A11Y-01`（三浏览器键盘 harness，按 D4 wontfix）外均可重跑 | DAM video owner |
| C9 | 发布中心与效果回流 | `/content/publish`、`/content/reports`、`/content/strategy-simulations` | PUBLISH-01~07、REPORT-01~03、SIM-01~03 | 只读账本 verified；`PUBLISH-07` 按平台账号未授权 wontfix；**`SIM-02` 已真实重跑为 `verified`**——此前 `failed` 系探针不等待（`locator.isVisible()` 忽略 timeout + `loadReview` 无 loading 标志），`ISSUE-20260921-077` 已修并连跑两次通过；**`REPORT-02` 已 `verified`**（2026-09-21 收口）：原为 `failed`，根因是探针按**已退役的未签名 confirm** 建 fixture + 4 处探针缺陷；改走 D32 签名链（批准 DAM 审核任务，由 DAM 签名回调）后真实跑绿，`metrics PATCH=200` 为链路走通硬证据（见该卡「现状事实」） | Publishing / Reports owner |
| C10 | 边界与退场面 | `/content/proposals`、`/content/videos`、停用自动化探针 | BOUND-01/02/04/05 | verified | Content boundary owner |
| C11 | 跨域一致性与边界条件 | 全仓 | PAGING-01、CONCUR-01、RBAC-01、HIST-01、MOBILE-02、BROWSER-01 | 部分 verified；RBAC 随 D2 失效待重放 | Content acceptance owner |
| C12 | 控件接线与未接线能力（2026-09-17 新增） | 全前端 + Content/DAM 路由总表 | WIRING-01~06、ORPHAN-01~08、CONSIST-01/02、DRIFT-01 | **已首次取证**（2026-09-19 `acceptance-noev-1789819201880`）；收敛方案见 §9.12，实施中 | Content/DAM UI owner |
| C13 | 域级授权与统一身份（2026-09-17 新增） | `/admin/users` 域访问三态、`/login` | DOMAIN-01~06 | **未执行**：能力已实现且 seed verify ready，但从未有过验收 ID | Content IAM / Admin owner |
| C14 | 平台能力接入（2026-09-17 新增） | `/settings` 平台账号、`/mcp`、飞书回调 | HANDOFF-01、MCPTOOL-01/02、FEISHU-01 | `MCPTOOL-01/02` **可重跑**（`/mcp` 同源 rewrite 已加，3005 → 401）；`HANDOFF-01`、`FEISHU-01` 按平台账号/飞书未授权 wontfix（§9.11b D 类） | Settings / MCP / Feishu owner |

> **本节（§4.1 链路表）的"状态"列是快照，不是判据。** 2026-09-20 的逐项 triage 见 **§9.11b**，那里每条都附带运行中容器/DB 的复核事实与解除条件。两者冲突时**以 §9.11b 为准**。

### 4.2 页面链路索引（第二层：逐 ID 定位）

#### 登录、导航与共享壳层

[AUTH-01](#auth-01) · [AUTH-03](#auth-03) · [AUTH-04](#auth-04) · [BOUND-01](#bound-01) · [BOUND-02](#bound-02) · [BOUND-04](#bound-04) · [BOUND-05](#bound-05) · [BROWSER-01](#browser-01) · [BROWSER-01-FIREFOX](#browser-01-firefox) · [BROWSER-02](#browser-02) · [MOBILE-03](#mobile-03) · [SHELL-01](#shell-01) · [SHELL-03](#shell-03) · [SHELL-04](#shell-04) · [WORK-04](#work-04)

#### Settings、MCP 与系统边界

[ADMIN-01](#admin-01) · [ADMIN-02](#admin-02) · [AUTH-02](#auth-02) · [DCI-MCP-01](#dci-mcp-01) · [DCI-MCP-02](#dci-mcp-02) · [ENV-01](#env-01) · [ENV-02](#env-02) · [RBAC-01](#rbac-01) · [RBAC-03](#rbac-03) · [SET-01](#set-01) · [SET-02](#set-02) · [SET-03](#set-03) · [SET-04](#set-04) · [SET-05](#set-05) · [SET-06](#set-06) · [SET-07](#set-07) · [SET-08](#set-08) · [SET-10](#set-10) · [SHELL-02](#shell-02)

#### 商品、品牌与知识资产

[ASSET-AI-01](#asset-ai-01) · [BRAND-01](#brand-01) · [BRAND-02](#brand-02) · [BRAND-03](#brand-03) · [BRAND-04](#brand-04) · [BRAND-05](#brand-05) · [HIST-01](#hist-01) · [KNOW-01](#know-01) · [KNOW-02](#know-02) · [KNOW-03](#know-03) · [KNOW-04](#know-04) · [KOL-01](#kol-01) · [KOL-02](#kol-02) · [KOL-03](#kol-03) · [KOL-04](#kol-04) · [MOBILE-02](#mobile-02) · [OFFER-01](#offer-01) · [OFFER-02](#offer-02) · [OFFER-03](#offer-03) · [OFFER-04](#offer-04) · [OFFER-05](#offer-05) · [OFFER-06](#offer-06) · [OFFER-07](#offer-07) · [OFFER-08](#offer-08) · [OFFER-09](#offer-09) · [OFFER-10](#offer-10)

#### 创作工作台

[AI-SCENE-01](#ai-scene-01) · [ASSIST-01](#assist-01) · [ASSIST-02](#assist-02) · [ASSIST-03](#assist-03) · [ASSIST-04](#assist-04) · [ASSIST-05](#assist-05) · [ASSIST-PI-01](#assist-pi-01) · [BROWSER-01-WEBKIT](#browser-01-webkit) · [CAP-GATE-01](#cap-gate-01) · [CONCUR-01](#concur-01) · [STUDIO-01](#studio-01) · [STUDIO-02](#studio-02) · [STUDIO-03](#studio-03) · [STUDIO-04](#studio-04) · [STUDIO-05](#studio-05) · [WORK-01](#work-01) · [WORK-02](#work-02) · [WORK-03](#work-03) · [WORK-05](#work-05) · [WORK-06](#work-06)

#### Reports 与策略

[REPORT-01](#report-01) · [REPORT-03](#report-03) · [SIM-01](#sim-01) · [SIM-02](#sim-02) · [SIM-03](#sim-03)

#### Publish 与 DAM 边界

[A11Y-01](#a11y-01) · [BOUND-03](#bound-03) · [BROWSER-03](#browser-03) · [CAP-GATE-02](#cap-gate-02) · [CAP-GATE-03](#cap-gate-03) · [CAP-GATE-04](#cap-gate-04) · [DCI-COMPAT-01](#dci-compat-01) · [DCI-OPS-01](#dci-ops-01) · [DCI-REAL-00](#dci-real-00) · [PAGING-01](#paging-01) · [PUBLISH-01](#publish-01) · [PUBLISH-02](#publish-02) · [PUBLISH-03](#publish-03) · [PUBLISH-04](#publish-04) · [PUBLISH-05](#publish-05) · [PUBLISH-06](#publish-06) · [PUBLISH-07](#publish-07) · [REPORT-02](#report-02) · [SET-09](#set-09) · [SHELL-05](#shell-05) · [UI-01](#ui-01)

#### 当前缺口：控件接线、未接线能力与实现一致性（2026-09-17 新增）

[WIRING-01](#wiring-01) · [WIRING-02](#wiring-02) · [WIRING-03](#wiring-03) · [WIRING-04](#wiring-04) · [WIRING-05](#wiring-05) · [WIRING-06](#wiring-06) · [ORPHAN-01](#orphan-01) · [ORPHAN-02](#orphan-02) · [ORPHAN-03](#orphan-03) · [ORPHAN-04](#orphan-04) · [ORPHAN-05](#orphan-05) · [ORPHAN-06](#orphan-06) · [ORPHAN-07](#orphan-07) · [ORPHAN-08](#orphan-08) · [CONSIST-01](#consist-01) · [CONSIST-02](#consist-02) · [DRIFT-01](#drift-01)

#### 产品面能力增补：域级授权与平台接入（2026-09-17 新增）

[DOMAIN-01](#domain-01) · [DOMAIN-02](#domain-02) · [DOMAIN-03](#domain-03) · [DOMAIN-04](#domain-04) · [DOMAIN-05](#domain-05) · [DOMAIN-06](#domain-06) · [DAMTAG-01](#damtag-01) · [DAMTAG-02](#damtag-02) · [DAMTAG-03](#damtag-03) · [SELFTAG-01](#selftag-01) · [HANDOFF-01](#handoff-01) · [MCPTOOL-01](#mcptool-01) · [MCPTOOL-02](#mcptool-02) · [FEISHU-01](#feishu-01) · [DAMREAL-01](#damreal-01)

## 5. ID 独立操作卡（106 原有 + 17 缺口项 + 15 产品面增补）

每张卡都必须独立执行。页面路径只用于定位入口；当前状态以本次新追加记录为准。

### 登录、导航与共享壳层

#### AUTH-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实登录表单与初始化状态可见
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：打开登录页并等待 setup-status -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### AUTH-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实后端错误，不跳转、不模拟成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：输入错误密码提交 -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### AUTH-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 signout 后回到登录页
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：点击退出系统并重新登录 -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：退场页明确导航
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：打开 /content/proposals -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：范围外说明页
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：打开 /content/videos -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：disabled/410 and no TaskRun
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：API boundary owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：request retired public path and reread TaskRun boundary -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click Content shell and inspect loaded DOM for inline mock/simulated-success paths -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：浏览器能力独立记录
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：当前浏览器真实登录、列表、CRUD、刷新、清理 -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-01-FIREFOX

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click /content, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：frontend standard command ready, login shell is 200/304 and first chunk is readable
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Compose/frontend runtime owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：fresh Compose frontend start, login HTML and first Next chunk readback -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### MOBILE-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click /content, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click /content, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：feedback status 真实返回
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：GET /api/v1/feedback/status -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：13 个入口均真实可达，标题与矩阵一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：逐路由导航并读取标题 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：page=1/page=2/total/搜索空态一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：创建 11 条、点击下一页、搜索、刷新、逐条 DELETE/404 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### Settings、MCP 与系统边界

#### ADMIN-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：临时用户不存在；Golden 用户保持 active
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开系统管理 -> 点击用户管理或对应管理入口 -> 执行：删除本轮临时用户并复读数据库 -> 复读权限边界、刷新和精确清理。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ADMIN-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：each account mutation is reflected and the disposable account is deleted
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Admin UI/API owner
- 页面点击：打开系统管理 -> 点击用户管理或对应管理入口 -> 执行：click admin user management; create, disable and reset disposable account -> 复读权限边界、刷新和精确清理。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### AUTH-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 signin 写入 HttpOnly Cookie 并进入受保护页
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：输入 Golden super-admin 并登录 -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
  - 落地规则（2026-09-26）：登录后不再固定跳 `/settings`。`frontend/src/lib/route-access.ts` 的 `landingPathFor()` 按 `content -> dam -> admin -> settings` 顺序返回该身份**第一个可打开**的区域，`/settings` 仅 `is_global_admin` 可开。super_admin 因此落在 `/content`，纯 DAM 身份落在 `/dam`。断言“进入受保护页”时应判为“离开 `/login`”，不要写死 `/settings`（16 个 spec 已同步改为 `waitForURL((url) => !url.pathname.startsWith("/login"))`）。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-MCP-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：生产无 token 必须 401
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：无 token 认证负向探针 -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-MCP-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：clicked token is the only credential accepted by /mcp; initialize is JSON-RPC 2.0; revoked/no-token calls are 401 and the row is deleted
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content MCP/Settings owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click Settings MCP tab, mint one scoped token, negotiate Streamable HTTP initialize, refresh, revoke and reread -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ENV-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：API health, setup status and frontend all return 200
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content runtime owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：Compose API/frontend/Nginx/DB health preflight -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ENV-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实健康状态和稳定业务错误
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：健康检查、页面刷新与失败提示 -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### RBAC-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /设置|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### RBAC-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前契约只接受 content_role/content_enabled
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开系统管理 -> 点击用户管理或对应管理入口 -> 执行：旧字段 is_admin 与当前 AccountCreate DTO 对比 -> 复读权限边界、刷新和精确清理。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：每个 Tab 真实加载或准确显示不可达；无静态假数据
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：真实登录后逐个点击 API 凭证、单场景覆盖、MCP 接入、预测设置、发布配置、语言与区域 Tab -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /设置|凭证|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：scope is redacted and token deletion is reflected
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Settings/MCP owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click MCP settings; create scoped disposable token, delete and reread token list -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /场景|模型|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实端点可达或明确业务不可达
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：补充探针 Oransim/预测设置 -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-06

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /发布|配置|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-07

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：删除后不存在
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：删除临时 Channel -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-08

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：非全局管理员显示明确禁止态，API 403
- 角色/前置：content_user；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：点击系统设置并读取权限态 -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-10

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /语言|区域|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实切换并携带 X-Workspace-Id，页面显示新 Workspace
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开系统管理 -> 点击用户管理或对应管理入口 -> 执行：点击 Workspace 切换器并切换到 disposable Workspace -> 复读权限边界、刷新和精确清理。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### 商品、品牌与知识资产

#### ASSET-AI-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：initial parse is done/completed with AI fields; invalid model fails closed; exact cleanup reaches 404/zero rows
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content Asset/Provider owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click Asset upload and retry with existing scene binding; read API/DB terminal and refresh -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 BrandKit 列表与详情
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：刷新、筛选、打开企业品牌规范 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：PATCH/API/DB/refresh persist the base profile and cleanup reaches 404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content BrandKit owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click disposable Offer-scoped BrandKit and save base form -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：color and font CRUD persist; deleted IDs disappear from existing collections and DB
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content BrandKit owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click color/font controls, save, refresh and remove exact child resources -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：Asset URL/link persists, reloads and exact Asset/BrandKit cleanup reaches 404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content BrandKit/Asset owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click Logo uploader and remove the existing BrandKit Asset link -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：valid job completes; invalid upload has zero mutation; refresh and DELETE/404 complete
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content BrandKit voice owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click BrandKit voice upload; reread valid terminal and invalid-file failure branch -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### HIST-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：稳定 404/业务空态，不 500、不伪造成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：读取不存在商品并检查真实 404 空态 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KNOW-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 scope/filter/page
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：切换商品级/企业级、筛选、搜索、分页控件 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KNOW-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 knowledge CRUD；删除后 API/DB 不残留
- 角色/前置：workspace_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：手工新增临时知识、刷新读取、删除 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KNOW-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：服务端过滤与刷新一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：搜索、刷新、失败/重试后精确删除 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KNOW-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：exact reference answer or explained failure with DELETE/404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Knowledge/Provider owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：reuse Knowledge QA fixture with real click, SSE/answer, refresh and cleanup -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KOL-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 profile CRUD 与 Workspace 隔离
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：创建 acceptance-达人档案、列表复读后精确清理 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KOL-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：保存后可复读
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：点击达人管理并创建/刷新档案 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KOL-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：filtered list is server-backed
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：KOL UI/API owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：create KOL fact, filter and reread server page -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KOL-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：duplicate is a business conflict and leaves one object
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：KOL UI/API owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：save one KOL unique key twice and reread conflict -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### MOBILE-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /商品|Offer|offer/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click /content/offers, perform declared readback, refresh and inspect failure/retry surface -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 offers 列表与空态，无演示数据
- 角色/前置：workspace_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：读取空商品态、点击新建商品并复读列表 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 Offer CRUD 闭合且失败不模拟成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：点击新建商品并复读列表/详情 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：父对象精确清理
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：删除临时 Offer→GET 404 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：详情 Tab 可达；保存后 API/刷新复读一致
- 角色/前置：workspace_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：点击总览/知识/素材/策略/品牌/记忆并编辑摘要 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：手工知识真实保存
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：知识 Tab 新增→API 复读→刷新 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-06

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /素材|Assets|资产/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Offer/Asset UI owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click Offer assets tab and reread disposable Offer -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-07

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：strategy link API 真实持久化、刷新一致、删除后关联消失
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：focused browser test 真实绑定/移除 recommended Knowledge 与 Asset -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-08

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /品牌|Brand/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Offer/Asset UI owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click Offer brand tab and verify offer scope -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-09

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：memories API 状态完整复读；范围为当前商品；移除后不再引用
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：真实创建 acceptance Memory，编辑、暂停、恢复、移除，刷新后观察计数/文案 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-10

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：server page/page_size/total match UI; page-two deletion clamps to page one; every temporary Offer reaches DELETE/404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Offer API/Page owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：create page_size + 1 temporary Offers, click next page, delete its last temporary record and verify Pager clamps after refresh -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### 创作工作台

#### AI-SCENE-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：scene save/API reread and selected Provider runtime trace complete; original binding is restored
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content Provider/Settings owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click existing settings scene selector, execute real Assistant runtime, restore and reread original scene -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：非管理员不可进入 Assistant 写能力
- 角色/前置：content_user；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：读取 Assistant 会话列表、消息与记忆入口 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：upload selection, SSE cancel/stop/refresh and exact cleanup complete
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Assistant/Provider owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：reuse BROWSER-01 real-cookie click, temporary upload and Assistant SSE cancel replay -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：线程状态一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：线程创建/刷新/DELETE/404 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：memory status transitions are persisted and both fixtures are deleted
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Assistant/Memory owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：click assistant; create offer-scoped memory, reject, refresh and reread -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：SSE terminal events, tool start/end, persisted grounded answer and honest failure branch
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Assistant/Provider owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：reuse Assistant Provider fixture with existing read-only tools, refresh and invalid-model failure branch -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-PI-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：管理员 Assistant/MCP 可达；Content 用户发送禁用并显示管理员限制
- 角色/前置：super_admin/content_user；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：用当前契约创建临时 Content 用户，管理员与受限用户真实 Cookie 页面复放 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-01-WEBKIT

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：WebKit 独立完成 BROWSER-01 全链路
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：WebKit 真实 Cookie、KOL Pager、临时上传、Assistant SSE stop、精确清理 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CAP-GATE-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：review gate 可用性与原因真实；外部 real 未就绪不阻断本地 Content CRUD
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：读取 compat 能力状态并观察审核提交 gate；继续读取本地 Creation/内容列表 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CONCUR-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：at most one stream, visible cancel control and no residual thread
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Assistant/Provider owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：reuse Assistant slow-chain reentry fixture with stop and refresh -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：topic plans generate or fail honestly, refresh rereads and cleanup reaches DELETE/404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Studio/Provider owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：reuse Topic Studio Provider fixture with real click, generation terminal, refresh and cleanup -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-02

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：真实 Creation/image job 或可见失败，不得模拟成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：输入主题并点击生成/刷新 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-03

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：pending/running/completed/failed 真实可见
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：输入主题并点击生成/轮询 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-04

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：真实 creations API 与失败业务提示
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：高级编辑保存/重写/B-roll/评分/删除 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：honest completed+asset or failed+retryable terminal, followed by exact cleanup
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Image/Provider owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：reuse Right Codes image Provider fixture with completed or retryable-failed terminal and cleanup -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content|创作/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Workbench UI/API owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click creation surface, open, refresh and reread -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：子资源与页面精确清理
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：删除临时 Creation→GET 404 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：review-list 真实建立
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：创建 Review Batch 并复读 Creation -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：不自动展开外部预测/发布
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：手工 Creation 创建并复读，不触发外部发布 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-06

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：子资源清零且 GET 404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：DELETE Creation 后复读 API/DB/UI -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### Reports 与策略

#### REPORT-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实查询请求与空态
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：刷新、日期范围、渠道筛选 -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### REPORT-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：表现保留、ROI 显示 -、不进入学习
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：读取零/空成本样本 -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SIM-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 chooser 与冷启动提示
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：选择商品/平台/创作并读取学习状态 -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SIM-02

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：真实 TaskRun/review 或明确失败
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：打开仿真、刷新、失败重试 -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SIM-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /策略|simulation/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Simulation/Creation UI owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：click creation surface, open, refresh and reread -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### Publish 与 DAM 边界

#### A11Y-01

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：互动控件有清晰 focus/active
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：键盘 focus/active 检查 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：DAM 边界页
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：打开 /dam -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：三引擎均可登录并读取受保护页面，能力差异真实呈现
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：三浏览器真实 Sign In 后读取 protected Content/Publish 与 compat status，不沿用 Chromium 写入结论 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CAP-GATE-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：对应区块隐藏/disabled 并显示原因；jobs/history 仍可用
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：读取 finished_video_enabled/media_reference_enabled=false 状态，刷新发布历史并检查 real-only 区块 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CAP-GATE-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：Content API 与本地 CRUD 仍可用，不出现全局 DAM unavailable 锁
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：在外部能力关闭时访问 Offer、Brand、Knowledge、KOL、Creation、Topic/Article/Script/Image、Reports/Simulation -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CAP-GATE-04

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：DAM real-only 控件仅在 capability ready 时启用
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：点击发布中心并读取 capability，再刷新 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-COMPAT-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：compat/ready/review 状态真实返回，real-only 能力关闭且不假称成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：真实浏览器 cookie 读取兼容审核状态并检查页面不渲染 real-only 素材/成片控件 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-OPS-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：不注入旧 callback key/path；compat 模式健康运行
- 角色/前置：environment；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：读取 fresh API 容器 DAM 相关环境投影并检查 deny-list -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-REAL-00

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：real 模式前置不满足时启动 fail-closed，不进入业务服务
- 角色/前置：environment；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：使用当前 API 镜像直接启动临时 real-mode 容器，不提供 DAM secret/probe/worker 前置 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PAGING-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：列表 total/页码/DOM 一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：Pager、刷新、删除闭环 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 jobs/accounts/capabilities 与阻断态
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：切换可发布内容/发布历史并刷新 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：固定草稿方式，不出现 direct/freepublish
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：打开配置草稿入口与平台筛选 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：准确阻断且不新建 TaskRun
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：检查无账号/未 ready 提交按钮 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：隐藏 remote ID/key/raw error
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：打开历史证据与任务状态 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /发布|Publish/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：click /content/publish, perform declared readback, refresh and inspect failure/retry surface -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-06

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /历史|表现|证据|Publish/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：click /content/publish, perform declared readback, refresh and inspect failure/retry surface -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-07

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：真实发布需 DAM provider，禁止外发
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：尝试发布前确认/失败重试 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### REPORT-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：current semantic heading and filters reread the legal prediction snapshot; direction save persists; retired interactions is absent; all internal fixtures delete cleanly
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Reports/Strategy Unit owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：click current 成效分析, filter an immutable internal PublishingJob snapshot, save a Strategy Unit, refresh and clean exact fixtures -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

> **现状事实（2026-09-21 取证，本条推翻旧的 `verified`）**：旧的 `verified` 是**假绿**。本卡的驱动 `reportObservation()`（`frontend/tests/canonical-real-rerun-20260824.spec.ts`，只服务本 ID）原先调用 `POST /api/v1/ai/script-writer/generate`——该非流式路由已被本次变更**删除**（基线 `fc425e1:apps/api/content/app/api/ai.py:893-894` 存在，现仅剩 `/script-writer/generate/stream` 与 `.../generate-multi/stream`）。因 `REPORT-02` 属 `FAILED_IDS`、不在 `RUN_IDS` 默认集内，该探针自删除路由起**再未执行**：2026-09-21 那次运行共写 72 行而 `REPORT-02` 不在其中，其最新合规行停留在 **2026-08-25**，矩阵却仍计其为 `verified`。
>
> 改为走真实 SSE 路由后，本 ID 于 2026-09-21 **真实重跑**，结果 `failed`，两条断言失败，均为**真实**原因：
> 1. 探针用**已弃用的未签名**确认路径建 fixture：`POST /api/v1/publish/jobs/{id}/confirm` → **409**「Real review decisions require a signed review callback」。核实：`application/publishing_service.py:662-666` 对 `payload_snapshot['review_mode']=='dam_real'` 一律拒绝；`api/publish.py:692` 的 `POST /jobs/{job_id}/dam-review` 已登记为 **`status_code=410, deprecated=True`**（未签名路径被有意退役）。**受支持路径是 `api/publish.py:710` 的 HMAC 签名 `POST /callback`**（`DamHmacSigner.inbound_from_settings().verify(...)` + `Idempotency-Key` + nonce + DAM workspace 绑定），即 D32 要求的 C-01 真实审批链。**该链已被证明可用**：库中已存在 `approval_status='confirmed'` 且 `review_mode='dam_real'` 的 `publishing_jobs` 行。故产品行为正确，**是卡片按退役流程编写**。
> 2. `report filter is missing fixture platform: xiaohongshu`——行内 `source_platform_id` 实测为 `xiaohongshu`（5 行），而 reports 页 `platformOptions` 取自预测绑定的 `'xhs'`，键空间不一致，筛选无法命中自身行。
>
> **收口（2026-09-21，已 `verified`）**：探针已改走 D32 的签名链并真实跑绿——`verified 2026-09-21T09:46:05`，行内 `http=UI GET reports=200;review GET=200;confirm=409;metrics PATCH=200;report GET=200;strategy POST=201;strategy GET=200`、`error=none`。做法：探针不手搓任何签名，而是**批准 DAM 审核任务**，由 DAM 自身的 `content_gateway.deliver_event` 签名并 POST `/api/v1/publish/callback`（`apps/api-dam/integrations/content_gateway.py:145-162`）；`metrics PATCH=200` 即为链路走通的硬证据（该端点仅对 `approval_status=='confirmed'` 放行，`publishing_service.py:811-812`），而 `confirm=409` 正确地表明未签名路径仍被拒绝。全程未直接写库改 `approval_status`/`finished_videos`（D32）。
>
> 同轮修掉的**四个探针缺陷**（皆属"先改真探针再重跑"的要求，且都由实跑而非阅读发现）：
> 1. fixture 建在**已删除**的非流式路由上 → 改走 `/script-writer/generate/stream`；
> 2. `remote_refs.dam_review.review_task_id` **不可见**（`_public_remote_refs` 只放行 `status/created_at/updated_at`，`schemas/publish.py:109-115`）→ 改由 `/dam-proxy/review-tasks` 按 `target_id` 反查；
> 3. DAM 代理缺 **`X-Workspace-Id`** 会返回 400（`dam_proxy.py:25-27`）→ 补头；
> 4. 渠道下拉在**行渲染前**被读取（`platformOptions` 源自 `report.items`，`reports/page.tsx:168-175`）→ 先等本行可见再读（同 `ISSUE-20260921-077` 一类）；
> 5. `page.waitForURL` 默认 `waitUntil:"load"`，而 Next.js 客户端跳转**不触发 load 事件** → 改 `expect(page).toHaveURL`。
>
> **另修正一处此前的错误定性**：本卡曾把失败归因于"`xiaohongshu` vs `xhs` 键空间不一致"。实为非因——`actual_metrics` **不含** `platform_key`（`publishing_service.py:841-874`），故 `_resolve_platform` 回落到 `job.source_platform_id`（=`xiaohongshu`），报告行**确实**返回 `xiaohongshu`（`report_eligibility=items=3;by_creation=true;by_job=true`）。真正原因是探针采样过早。**若不实跑而采信该定性，会去追一个不存在的产品缺陷。**
>
> 附带修正：探针原用 `沉淀方向` 按钮的 `.first()`，而报告列表首行是**种子**行，导致策略单元被建到种子商品上并跳转到种子 offer（`28d3a1d9`）而非本 fixture 的 offer。现按标题限定到本行，顺带消除了对种子数据的写入。

#### SET-09

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：platform-account readiness/login-entry boundary is visible and remains visible after refresh
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Settings/Platform boundary owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click settings and existing 发布配置 tab; read platform-account readiness without external login -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：业务路由有业务 title，不显示 Create Next App；键盘可取得 activeElement
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：Chromium 真实打开三路径读取 title，并执行一次 Tab 键焦点 smoke -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### UI-01

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：existing DAM capability permits a source card only in real/ready/media-reference mode; otherwise record the real boundary without creating a reference
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：DAM integration/UI owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：click Publish and reread its existing DAM source-card capability gate -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### 当前缺口：控件接线、未接线能力与实现一致性（2026-09-17 新登记）

> 本节是 2026-09-17 只读审计新登记的正式验收项，进入验收分母。它们不是新功能需求：目标是把“看起来能用、实际到不了后端”的控件收敛为“真接线”或“明确的不可用/范围外结论”二选一，并让同一业务动作只有一种实现。每项仍按第 1 节门禁执行、按第 3 节模板追加 JSONL。

#### WIRING-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：素材卡片“在线预览”控件要么到达**真实可播放的预览**，要么在进入前即为不可用只读态；不得以可点击控件承载硬编码的“不可用”文案
- 角色/前置：workspace_admin 或 content_user；当前 Compose healthy；真实 Cookie；`/dam` 素材列表已有至少一条可读素材
- 责任 owner：DAM media/UI owner
- 页面点击：进入 `/dam` -> 在素材卡片点击 Eye 图标“在线预览”（`frontend/src/app/(dashboard)/dam/page.tsx`）-> 观察预览渲染与网络请求
- **口径变更（2026-09-20 用户裁决，见 design.md 决策 7）**：本卡原措辞为“预览头图**抽帧**”。产品已决定**用浏览器原生 `<video>` 播放原视频**，`get_video_snapshot_url`（`apps/api-dam/integrations/oss_client.py`）**保持未实现**且**不作为阻塞项**。控件改接 **D-05/D-08 短期访问链路**（`GET /dam-proxy/media/{id}/download`、`/dam-proxy/videos/{id}/download`）——这是前端唯一可达、且与下载按钮同源的预签名 URL；可预览视频**首帧**，也可点击播放。预览与下载 SHALL 复用同一共享判定 helper，使二者不可能出现“预览失败而下载成功”的分叉。
- 现状事实（原证据已过期，勿再引用）：旧记录称 `onClick` 仅打开硬编码“流媒体在线预览不可用”弹窗、全程 0 请求。该实现**已按决策 7 改接**；可达性由区域 C 的 C2（`/uploads` 同源 rewrite）与 C4（运行镜像补 `next.config.ts`）共同保证。
- 预期：控件经 D-05/D-08 拿到真实预签名 URL 并渲染可播放预览（首帧可见）；**已 approved 且 available 的成片**应可播放；来源不可达时给出稳定业务原因，不得静默失败
- 反例：只有静态文案、无 HTTP 请求时判 verified 不得成立；以“控件存在”判通过不得成立
- verified：真实预签名 URL + 浏览器真实渲染首帧/可播放 + 刷新一致；failed：控件启用但 0 请求或恒失败；blocked：素材/成片不存在或短期链路不可达（须写明具体解除条件）；tested：仅确认控件渲染
- **前置注记**：`/dam` 默认进入**文件夹视图**（`dam/page.tsx` 的 `viewMode` 初值为 `"folder"`），而演示数据 42 条素材**全部位于 4 个子文件夹内、根层 0 条**。因此“列表无可用对象”不是数据缺失，须先切到网格视图或进入子文件夹后再取证（原 `blocked` 理由“DAM 列表无可用对象”即由此误判产生）。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WIRING-02

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：成片行“流媒体帧浏览”控件与 WIRING-01 同口径收敛
- 角色/前置：workspace_admin 或 content_user；真实 Cookie；`/dam/videos` 已有至少一条可读成片
- 责任 owner：DAM video/UI owner
- 页面点击：进入 `/dam/videos` -> 点击成片行 Eye 图标“在线预览”（`frontend/src/app/(dashboard)/dam/videos/page.tsx`）-> 观察预览渲染与网络请求
- **口径变更（2026-09-20 用户裁决，同 WIRING-01 与 design.md 决策 7）**：本卡原措辞“流媒体帧浏览/抽帧”改为**在线预览**；成片经 **D-08 短期访问链路**（`GET /dam-proxy/videos/{id}/download`）用原生 `<video>` 播放，`get_video_snapshot_url` 保持未实现且**不作阻塞项**。
- 现状事实（原证据已过期）：旧记录称打开硬编码不可用弹窗、无请求。该实现**已按决策 7 改接**。
- 预期：与 WIRING-01 一致，成片侧同样不得以可点击控件承载恒不可用文案；**已 approved 且 available 的成片应可真实播放**（当前 DAM 有 3 条，`review_status=approved` 且 `availability=available`）
- 反例：同 WIRING-01
- verified / failed / blocked / tested：同 WIRING-01 判定
- **前置注记**：`/dam/videos` 直接列出成片（不走文件夹视图），演示数据中已具备 3 条可用成片，故不存在“无可用对象”的前置缺口。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WIRING-03

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：素材抽屉底部“直传云端 / 下载本地”两个动作的文案与实际行为一致；“直传云端”若无上传实现不得以可点击文案呈现
- 角色/前置：workspace_admin；真实 Cookie；`/dam` 已选中一条素材
- 责任 owner：DAM media/UI owner
- 页面点击：进入 `/dam` -> 选中素材 -> 打开抽屉 -> 点击“下载到本地” -> 记录请求
- **口径变更（2026-09-20，已实施）**：原卡要求“直传云端 / 下载本地两个动作”，但“直传云端”**无独立 handler、也无对应上传路由**，其 `onClick` 与下载按钮共用 `handleDownload(selectedFile)`，只调 `damService.getMediaDownloadUrl`。按用户裁决（纯下载语义）与“不得以可点击控件承载不成立的承诺”原则，**文案已改为「下载到本地」**（`dam/page.tsx`），按钮现与行为一致。
- 现状事实：抽屉底部为**单个**「下载到本地」按钮，`onClick` 调用 `handleDownload`（经 D-05 短期访问链路的真实下载），不再存在“直传云端”文案。
- 预期：点击后到达真实下载链路（预签名 URL → 200）；文案与行为一致，无遗留上传承诺
- 反例：仍出现“直传云端”文案或点击无任何请求，不得判 verified
- verified：真实下载请求 + 200 + 刷新一致；failed：文案与行为不符；blocked：素材不存在或短期链路不可达；tested：仅确认文案
- **前置注记**：同 WIRING-01，`/dam` 默认文件夹视图且根层 0 条素材；须切网格视图或进入子文件夹后取证。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WIRING-04

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：成片抽屉底部按钮的文案与行为一致
- 角色/前置：workspace_admin；真实 Cookie；`/dam/videos` 已选中一条成片
- 责任 owner：DAM video/UI owner
- 页面点击：进入 `/dam/videos` -> 选中成片 -> 打开抽屉 -> 点击「下载成片」 -> 记录请求
- **口径变更（2026-09-20，已实施）**：原文案“直传云端并获取文件”承诺了不存在的上传语义；`handleDownload(selectedVideo.id)` 只调 `damService.getVideoDownloadUrl`（经 D-08 短期访问链路的真实下载）。已改为**「下载成片」**，与行为一致。
- 现状事实：抽屉底部为单个「下载成片」按钮，`onClick` 调用 `handleDownload`；不再存在“直传云端”文案。
- 预期：与 WIRING-03 一致（真实下载链路 + 文案与行为一致）
- 反例：同 WIRING-03
- verified / failed / blocked / tested：同 WIRING-03 判定
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WIRING-05

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：“忘记密码”入口要么到达真实重置流程，要么从登录页移除
- 角色/前置：anonymous；当前 Compose healthy；`/login` 可达
- 责任 owner：Content auth/UI owner
- 页面点击：打开 `/login` -> 点击“Forgot Password?”（`frontend/src/app/(auth)/login/page.tsx:111-116`）-> 记录跳转与请求
- 现状事实：`<a href="#">`，无 handler、无路由；但后端 `POST /api/v1/auth/forgot-password`（`app/api/auth.py:225`）与 `POST /api/v1/auth/reset-password`（`:257`）真实存在且有收发件能力
- 预期：入口到达真实重置流程（含真实邮件/失败业务态），或该入口不存在
- 反例：`href="#"` 点击后无任何状态变化仍判 verified，不得成立
- verified：真实发起重置并可见业务结果；failed：入口存在但不可达；blocked：邮件 sink 未授权（参考 SHELL-03 同类阻塞）；tested：仅确认无请求
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WIRING-06

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：“语言与区域”要么真实持久化到服务端，要么在产品文案上明确为“仅本机偏好”，不得以设置页语义暗示服务端生效
- 角色/前置：super_admin；真实 Cookie；`/settings` 可达
- 责任 owner：Settings/UI owner
- 页面点击：进入 `/settings` -> 定位“语言与区域”-> 切换“简体中文 / English”（`frontend/src/app/(dashboard)/settings/page.tsx:1115-1120`）-> 刷新并换浏览器会话复读
- 现状事实：`saveLanguage` 只写 `localStorage["od_lang"]` 后 `location.reload()`，无后端持久化请求
- 预期：有服务端持久化并在另一会话复读一致，或文案明确本机范围且不作为账号设置项
- 反例：仅本地 reload 成功即判 verified，不得成立
- verified：服务端持久化 + 跨会话复读；failed：文案与服务端语义不符；blocked：无服务端偏好接口；tested：仅确认本地写入
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ORPHAN-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：全局管理员治理面（Provider 授权、Provider 配置、能力预设、配额、用量、内容审计）要么从现有管理入口可达，要么形成书面“范围外”结论并保持不可达
- 角色/前置：super_admin；真实 Cookie；当前 Compose healthy
- 责任 owner：Content Admin owner
- 入口定位：`/admin/users` 仅有账号管理；`frontend/src/lib/api/admin.ts` 只接 `/api/v1/admin/accounts`
- 现状事实：后端已实现但无任何前端调用方 —— `GET/POST /admin/provider-authorizations`、`POST /admin/provider-authorizations/{id}/revoke`（`app/api/admin.py:40/59/72`）、`POST/GET /admin/providers`、`PATCH /admin/providers/{id}`（`:169/174/179`）、`/admin/capability-presets`（`:189/194/199`）、`/admin/quotas`（`:209/214/219`）、`GET /admin/usage`（`:229`）、`GET /admin/content-audit`（`:243`）、`GET /admin/diagnostics/content-metrics/{snapshot_id}`（`:87`）
- 预期：每个端点有可达入口且真实读写，或被明确标记“非产品面”并从路由与 OpenAPI 移除
- 反例：以“后端存在”当作能力完成，不得成立
- verified：逐端点可达或逐端点有排除结论；failed：端点存在且被产品文案暗示可用但不可达；blocked：产品未定治理面归属；tested：仅完成端点清单
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ORPHAN-02

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：DAM Proposal（方案）模块要么有可达入口，要么确认退场并从路由移除
- 角色/前置：dam_editor 或 workspace_admin；真实 Cookie；DAM provider 可达
- 责任 owner：DAM proposals owner
- 入口定位：`/dam` 下现无方案入口（`/content/proposals` 已退场）
- 现状事实：`apps/api-dam/routers/proposals.py` 的 6 个端点（`GET/POST /proposals/local`、`GET/PATCH/DELETE /proposals/local/{id}`、`GET /proposals/local/{id}/download`，`:56/121/159/191/248/284`）无任何调用方：Content `dam_contract.py`、`dam_iam_client.py` 与 `dam-proxy` 均未引用
- 预期：与 `/content/proposals` 退场口径一致，DAM 侧同族能力需明确保留意图或退场
- 反例：以“路由存在”当作能力完成，不得成立
- verified：入口真实可达并闭合 CRUD，或移除路由且有退场说明；failed：路由存在但产品面已声明退场；blocked：DAM 范围未定；tested：仅完成调用方扫描
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ORPHAN-03

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：TTS 语音合成要么有可达入口，要么确认不在本轮完成范围
- 角色/前置：super_admin 或内容操作角色；真实 Cookie；TTS provider 配置状态可读
- 责任 owner：Content media provider owner
- 入口定位：全前端无任何调用点
- 现状事实：`POST /api/v1/tts/synthesize`（`app/api/tts.py:25`）无前端调用方；品牌套件页仅有“从文件建议品牌语气”的 voice suggestion job，不消费该端点
- 预期：有真实入口并产生真实音频，或明确排除并说明与 `voice-suggestion-jobs` 的边界
- 反例：`tts.ts` 存在即视为能力完成，不得成立
- verified：入口可达 + 真实音频 + 清理；failed：端点存在但产品无入口；blocked：TTS provider 未配置；tested：仅完成调用方扫描
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ORPHAN-04

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：区分“未接线的可用下载能力”与“显式未实现的下载能力”，两者都不得以可点击控件呈现
- 角色/前置：workspace_admin；真实 Cookie；DAM 素材与文件夹已有真实数据
- 责任 owner：DAM media/UI owner
- 入口定位：`/dam` 素材抽屉的下载按钮（单对象，已验证）；文件夹/批量/方案下载无入口
- 现状事实：**未接线但路由存在** —— Content `dam-proxy` 未暴露 `GET /media/folders/download-link`（`apps/api-dam/routers/folders.py:91`）、`GET /media/folders/download-tasks/{task_id}`（`:164`）、`GET /scripts/local/{id}/download`（`apps/api-dam/routers/scripts.py:346`）、`GET /scripts/dam/{id}/download`（`:467`）、`GET /review-tasks/{id}/scheme/download`（`apps/api-dam/routers/review_tasks.py:423`）；**显式未实现** —— `POST /media/batch-download-link` 恒 `503 BATCH_DOWNLOAD_PROVIDER_UNAVAILABLE`（`apps/api-dam/routers/media.py:132-134`）、同步文件夹 ZIP 恒 `503 FOLDER_DOWNLOAD_PROVIDER_UNAVAILABLE`（`folders.py:160-161`）
- 预期：可用能力接线后可达；未实现能力要么实现，要么移除或改为明确的不可用态
- 反例：把 503 恒失败当作“已实现但未用”，不得成立
- verified：逐端点接线或明确移除；failed：恒 503 端点仍保留产品承诺；blocked：provider 未接入；tested：仅完成端点分类
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ORPHAN-05

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：飞书单条审批查询要么有可达入口，要么确认仅服务端/回调使用
- 角色/前置：super_admin；真实 Cookie；`/settings` 发布配置 Tab 可达
- 责任 owner：Publishing/Feishu owner
- 入口定位：`/settings` -> 发布配置 -> 审批流（当前仅列表）
- 现状事实：`GET /api/v1/publish/feishu/approvals/{approval_code}`（`app/api/publish.py:238`）无前端调用方；前端只调列表 `GET /publish/feishu/approvals`
- 预期：明确该端点是“产品面能力”还是“服务端/回调内部能力”，并据此接线或排除
- 反例：以列表可用替代单条查询通过，不得成立
- verified：有排除结论或真实入口；failed：产品文案暗示单条可查但不可达；blocked：Feishu 未配置；tested：仅完成调用方扫描
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ORPHAN-06

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：单对象只读孪生端点逐条判定为“允许的未接线”或“应移除”，并留下书面结论
- 角色/前置：workspace_admin / super_admin；真实 Cookie
- 责任 owner：Content API owner
- 入口定位：对应列表页已可达，单对象入口未接线
- 现状事实：`GET /api/v1/platform-accounts/{account_id}`（`app/api/platform_accounts.py:431`）、`GET /api/v1/dam-proxy/upload-tasks/{task_id}`（`app/api/dam_proxy.py:82`）、`GET /api/v1/dam-proxy/media/{media_id}`（`:157`）均无前端调用方
- 预期：或接线到详情页，或确认由后续 change 使用并记录 owner，否则移除
- 反例：以同族列表端点通过替代单对象判断，不得成立
- verified：逐条有结论且与路由状态一致；failed：产品承诺详情但不可达；blocked：归属未定；tested：仅完成调用方扫描
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ORPHAN-07

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：非流式孪生与旧版本端点逐条退场或明确保留意图，避免新旧两条同义路径长期并存
- 角色/前置：super_admin；真实 Cookie
- 责任 owner：Content API owner
- 入口定位：前端只调流式/新版本路径
- 现状事实：`POST /api/v1/apps/topic-studio/run`（`app/api/apps.py:210`，前端只调 `/run/stream`）、`POST /api/v1/ai/script-writer`（`app/api/ai.py:892`）与 `POST /api/v1/ai/script-writer/generate`（`:894`，前端只调 `/generate/stream`）、`GET /api/v1/ai/status`（`:55`）、`GET /api/v1/apps/asset-tagging/content-forms`（`apps.py:392`）与 `/campaign-types`（`:406`，仅 MCP 直接调用底层 service）
- 预期：每条要么被真实产品路径使用，要么明确标记为兼容/内部端点并说明退出计划
- 反例：把“前后端都有”当作已完成，不得成立
- verified：逐条有退场或保留结论；failed：同义路径并存且无 owner；blocked：兼容期未定；tested：仅完成端点清单
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ORPHAN-08

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：成片审核任务查询要么接入成片页，要么确认由审核中心统一承担
- 角色/前置：dam_operator 或 workspace_admin；真实 Cookie；DAM provider 可达
- 责任 owner：DAM video/review owner
- 入口定位：`/dam/audits` 已可读审核详情；`/dam/videos` 走列表内联审核
- 现状事实：`GET /api/v1/dam/{workspace_id}/videos/{video_id}/review-task`（`apps/api-dam/routers/videos.py:366`）无任何调用方（包括 Content `dam-proxy` 与 `dam_contract.py`）
- 预期：与 C7/C8 链路的审核入口收敛为单一实现，不保留第二条未被使用的查询路径
- 反例：以审核中心可用替代本端点结论，不得成立
- verified：接线或移除并说明收敛方向；failed：同族查询路径并存；blocked：DAM 范围未定；tested：仅完成调用方扫描
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CONSIST-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：同一个“审核通过”动作在三个页面只有一种实现和一种结果，不得因客户端查找差异导致同一动作在 A 页成功、B 页失败
- 角色/前置：workspace_admin；真实 Cookie；存在 `pending_review` 的 script 与 finished_video 各一条
- 责任 owner：DAM review/UI owner
- 页面点击：分别进入 `/dam/audits`、`/dam/scripts`、`/dam/videos` -> 对同一业务对象点击“审核通过/同意”-> 记录三处请求与结果
- 现状事实：`/dam/audits` 直接使用已加载的 review task（`frontend/src/app/(dashboard)/dam/audits/page.tsx:150`）；`/dam/scripts`（`dam/scripts/page.tsx:88`）与 `/dam/videos`（`dam/videos/page.tsx:160`）额外执行 `getReviewTasks({target_type})` → `find by target_id`，找不到即抛 `review_task_missing` 并提示“审核未完成”
- 预期：三处使用同一服务端解析路径（例如按 target 查询或按 task 直达），失败原因一致且可解释；不存在“仅客户端查找失败”导致的差异
- 反例：只在一个页面验证通过、未覆盖另外两处，不得成立
- verified：三处同 payload 同结果、幂等且终态一致；failed：同一动作跨页结果不一致；blocked：缺少 pending_review fixture；tested：仅完成三处代码定位
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CONSIST-02

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：同一个“下载成片/素材”动作在三个页面指向同一资源路由判定，不得按页面走不同端点
- 角色/前置：workspace_admin；真实 Cookie；存在可下载 media 与 finished_video 各一条
- 责任 owner：DAM media/video UI owner
- 页面点击：分别在 `/dam`、`/dam/videos`、`/dam/audits` 点击下载 -> 记录实际请求路径
- 现状事实：`/dam/audits/page.tsx:137` 按资源类型分流到 `getVideoDownloadUrl` / `getMediaDownloadUrl`；`/dam/videos/page.tsx:122` 恒用 `getVideoDownloadUrl`；`/dam/page.tsx:355` 恒用 `getMediaDownloadUrl`；三处标签均可能是“下载成片”
- 预期：资源类型判定复用同一处（服务端字段或共享 helper），三页同一对象得到同一端点与同一结果
- 反例：只验证单页下载成功即判合同一致，不得成立
- verified：三页同一对象端点一致且真实下载；failed：同对象跨页端点不一致；blocked：缺少可用对象；tested：仅完成代码定位
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DRIFT-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：Content → DAM 的 IAM actor 只读客户端路径与 DAM 实际挂载一致，调用必然可达或确定性 fail-closed
- 角色/前置：Content service HMAC 身份；DAM API 健康
- 责任 owner：Content/DAM IAM owner
- 入口定位：`apps/api/content/app/adapters/dam_iam_client.py`
- 现状事实：客户端签名路径为 `/api/v1/dam/iam/actors`，而 DAM `iam` router 实际挂载在 `/api/v1/iam`（`apps/api-dam/main.py:190`，`routers/iam.py:37` 为 `GET /actors/{target_actor_id}`），路径不匹配
- 预期：路径与挂载一致并完成一次真实 HMAC 调用；或确认该客户端为死代码并按 D5 移除（DAM IAM 写路由继续 `409`）
- 反例：以“代码存在且签名正确”当作合同可用，不得成立
- verified：真实签名调用返回预期投影或稳定拒绝；failed：路径不匹配导致必然 404；blocked：需要双向 HMAC secret；tested：仅完成静态路径比对
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### 5.8 产品面能力增补：域级授权与平台接入（2026-09-17 新登记，按 D8）

> 本节补齐“已实现、但从未有过验收 ID”的产品面能力。按 D8，只有能用浏览器真实点击复现、且面向最终用户的链路才进本节；迁移升降级、worker 租约、`browser-session` WebSocket 等运维项不入本节、不计入产品验收统计。

#### DOMAIN-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：超级管理员以「纯 DAM」形态创建账号时，必须显式指定 DAM 角色，创建后 Content 身份行与 DAM 成员投影**双侧同时成立且无需 ETL**
- 角色/前置：super_admin；同源 Nginx 入口；真实 Cookie；Compose healthy；`dam` schema 可达
- 责任 owner：Content IAM / Admin owner
- 页面点击：`/admin/users` -> 点击新建账号 -> 域访问选「纯 DAM」-> 确认 Content 角色选择器隐藏、DAM 角色选择器出现 -> 填 `acceptance-` 账号与 DAM 角色 -> 提交
- 现状事实：`AccountCreateRequest` 已含 `access ∈ {content,dam,both}` 与必填 `dam_role`；`admin_service` 三分支写入；`dam_projection_service.sync_dam_projection` 同步直写 `dam.users` / `dam.workspace_members`
- 预期：POST 201；响应 `content_role:"none"`、`access:"dam"`、`dam_binding_status:"verified"`；DAM 侧当次即可见，无离线导入步骤
- 反例：只看到列表新增一行、未复读 Content 行与 DAM projection 两侧，不得判 verified
- verified：201 + 双侧 DB 复读 + 列表显示「未开通 / 纯 DAM」+ 精确 DELETE/404；failed：创建成功但某一侧缺失；blocked：无 `dam` schema 或 DAM 连接；tested：仅完成表单切换
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DOMAIN-02

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：纯 DAM 身份能真实登录并取得会话，但访问任何 Content 业务路由必须 fail-closed 返回 403（不是 401）
- 角色/前置：上一步创建的 `acceptance-` 纯 DAM 账号；同源 Nginx 入口
- 责任 owner：Content IAM owner
- 页面点击：`/login` 用纯 DAM 账号真实登录 -> 进入 Shell -> 逐个访问 `/content`、`/content/offers`、`/admin/users` -> 再读 `/api/v1/auth/me`
- 驱动：`frontend/tests/domain-access-acceptance.spec.ts`（DOMAIN-01/02/04 + CAP-GATE-04 主驱动，**唯一**）；渲染层门禁亦由它断言——`refusal_parity` 覆盖 `/content`、`/content/offers`、`/admin/users` 三路由并要求 `failed_open` 为空（`ISSUE-20260921-068`）。临时 spec `domain-02-admin-users-refusal.spec.ts` 不写台账行、无法移动矩阵，其独有覆盖并入主驱动后**已删除**（同一 ID 不留双驱动）
- 现状事实：`authenticate()` 已改为域中立（不再拒绝 `content_role='none'`）；Content 授权由 `domain_grant_service.content_access_granted()` + `effective_content_access()` 统一判定。**2026-09-21 修复**：`/admin/users` 此前缺页面级域门禁，纯 DAM 身份会看到自身控制台外壳，现已按 `ISSUE-20260921-068` 补齐（`admin/users/page.tsx` 增补 `content_access_enabled` 门禁，拒绝面板抽为单一组件 `frontend/src/components/content-domain-refusal.tsx` 与 `/content/**` 共享）
- 预期：signin 200 且 `content_role:"none"`、`dam_actor_id` 已绑定；Content 业务 API 稳定 403；**`/content`、`/content/offers`、`/admin/users` 三处渲染同一个「无权限访问 Content 功能」拒绝面板，均不渲染各自的控制台外壳**；无 500、无越权数据
- 反例：登录失败记 failed、把 401 与 403 混为一谈、或未验证 Shell 渲染均不得判 verified；**只断言 403 而不看渲染，会把"数据 API 全 403 但页面仍渲染可操作外壳"漏过**（这正是 `ISSUE-20260921-068` 的漏检点）；**门禁过宽（`super_admin` 在 `/admin/users` 被拒）同样记 failed**
- verified：signin 200 + `auth/me` 反读 + Content 路由 403 + **三处拒绝态一致** + 刷新一致 + `super_admin` 在 `/admin/users` 仍完整可用（标题、`治理` Tab、`GET /api/v1/admin/accounts -> 200`）；failed：登录成功但 Content 可读，或拒绝态不覆盖 `/admin/users`，或 `super_admin` 被误拒；blocked：缺可清理账号；tested：仅登录
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DOMAIN-03

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：纯 Content 边界身份（有 Content 角色、未开通 DAM）不得产生任何 DAM 成员投影行
- 角色/前置：super_admin；`acceptance-` 纯 Content 账号
- 责任 owner：Content IAM / DAM projection owner
- 页面点击：`/admin/users` 以「纯 Content」创建账号 -> 列表复读域形态 -> 用该账号登录并访问 Content 路由 -> 读取 DAM 侧成员表
- 现状事实：`default_dam_role('none')` 返回“不生成投影”；`resolve_dam_role` 优先级为 显式 > `workspace_domain_grants.role_overrides` > 默认；`dam_pending` 已不再产生
- 预期：Content 侧角色成立；DAM 成员侧**零行**；列表显示「Content 用户 / 纯 Content」
- 反例：只验证 Content 侧可用即判 verified，不得成立（必须证明 DAM 侧零行）
- verified：双侧复读（有 / 无）+ 登录 + 精确 DELETE/404；failed：DAM 侧出现投影或 `dam_pending`；blocked：无 `dam` 连接；tested：仅创建
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DOMAIN-04

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：跨域账号（域访问 = 跨域）在 Content 与 DAM 两侧都真实可用，且两侧角色可分别指定
- 角色/前置：super_admin；`acceptance-` 跨域账号
- 责任 owner：Content IAM / DAM projection owner
- 页面点击：`/admin/users` 以「跨域」创建账号 -> 登录后访问 Content 路由与 `/dam` 素材页
- 现状事实：`access='both'` 分支同时写 Content 角色与 DAM projection；列表「域形态」列显示角色 + `跨域` + DAM 绑定状态
- 预期：Content 路由 200 且内容属本 Workspace；DAM 侧按所选 DAM 角色可读，且不越权
- 反例：只验证 Content 侧可达、或未按 DAM 角色验证权限边界，不得判 verified
- verified：双侧可达 + 角色边界（越权 403）+ 刷新一致 + 精确清理；failed：任一侧不可达或越权；blocked：DAM provider 不可达；tested：仅创建
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DOMAIN-05

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：某 Workspace 未售出某域时，该 Workspace 内**任何角色**（含 workspace_admin）访问该域都 fail-closed
- 角色/前置：super_admin 关闭目标 Workspace 的某域开关；同 Workspace 的 workspace_admin 与 content_user 各一个
- 责任 owner：Content IAM / Workspace owner
- 页面点击：用 workspace_admin 真实登录 -> 访问被关闭域的页面与 API -> 复读页面拒绝态
- 现状事实：`domain_grant_service.content_access_granted()` 已替换 `deps.py`、`account_context_service.py`、`main.py` 共 8 处域盲判定；迁移已回填存量 Workspace 授权以避免全员锁定
- 预期：被关闭域对该 Workspace 全员 403 + 页面显示稳定原因；**其他已售出域与本地 CRUD 不受影响**
- 反例：只看到一个角色 403、或未证明“其他域未被拖垮”，不得判 verified
- verified：多角色 403 + 未关闭域仍可用 + 恢复开关后复读 + 零副作用；failed：管理员可绕过或全局锁死；blocked：无多域 Workspace；tested：仅单角色探针
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DOMAIN-06

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：`content_role → dam_role` 映射（含 Workspace 级 `role_overrides`）在页面上真实生效，且不再产生不可用的 `dam_pending` 成员
- 角色/前置：super_admin；至少一个 Workspace 配了 `role_overrides`
- 责任 owner：Content IAM / DAM projection owner
- 页面点击：`/admin/users` 复读各账号的域形态与 DAM 角色 -> 在目标 Workspace 下用对应角色登录 `/dam` 验证真实可用性
- 现状事实：默认映射 `super_admin→dam_admin`、`workspace_admin→dam_admin`、`content_user→dam_downloader`；黄金seed 用两组 override 把 5 个身份的 `dam_role` 两两拉开
- 预期：列表展示的 DAM 角色与服务端投影一致；每个映射出的角色都能真实访问 DAM 且不落 `dam_pending`
- 反例：只读列表文案、未用该角色真实登录 `/dam` 验证可用性，不得判 verified
- verified：列表/投影/真实访问三者一致 + 覆盖优先级可复现；failed：展示角色与实际权限不符；blocked：DAM 不可达；tested：仅列表复读
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DAMTAG-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：DAM 素材的人工结构化标签能在浏览器上真实保存并复读
- 角色/前置：workspace_admin 或 DAM 可写角色；`/dam` 已有真实素材；标签维度至少一个
- 责任 owner：DAM media owner
- 页面点击：`/dam` -> 打开素材 -> 点击「添加标签」-> 选择维度/选项 -> 保存 -> 刷新列表与详情复读
- 现状事实：`PATCH /api/v1/dam-proxy/media/{id}/tags` 已接线（09-14）；服务端 `update_media_tags` 会删除 `manual` 旧标签、处理地域维度并写入 `media_tags(source=manual, tag_option_id)`
- 预期：保存后刷新仍存在；`tag_option_id` 真实落库；响应走 D-03 契约投影、不泄漏 `storage_key` 或预签名 URL
- 反例：只看到 toast 或本地状态变化、未复读 DB 与刷新结果，不得判 verified
- verified：保存 200 + DB 复读 + 刷新一致 + 标签清理；failed：保存成功但未持久化；blocked：无维度/选项；tested：仅表单操作
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DAMTAG-02

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：标签维度与选项目录能在浏览器上真实增删改
- 角色/前置：workspace_admin；同源 Nginx 入口
- 责任 owner：DAM media owner
- 页面点击：`/dam` -> 目录维护 UI -> 新建 `acceptance-` 维度 -> 新建选项 -> 编辑 -> 删除选项 -> 删除维度 -> 刷新复读
- 现状事实：`dam-proxy` 已暴露 `POST/PATCH/DELETE /tag-dimensions[/{id}]` 与 `/options[/{id}]`（09-14 新接线）；服务端复用既有维度/选项模型
- 预期：CRUD 全部真实持久化；删除维度后其选项与引用行为符合既有约束；刷新后列表一致
- 反例：只验证新建、未验证删除与刷新后一致性，不得判 verified
- verified：完整 CRUD + 刷新 + 精确清理（DELETE/404）；failed：任一动作未持久化；blocked：DAM 不可达；tested：仅新建
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DAMTAG-03

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：AI 视觉打标状态对操作者可解释，且能手动重新打标
- 角色/前置：workspace_admin；DAM 视觉能力已按路线 B 授权（Content `asset_tagging/vision_llm`）
- 责任 owner：DAM media / AI provider owner
- 页面点击：`/dam` -> 素材 -> 读取打标状态 -> 点击「重新打标」-> 轮询到终态 -> 刷新复读
- 现状事实：`GET /media/{id}/ai-tags` 在无任务时返回 `status="not_requested"`；`POST /media/{id}/ai-tags/retry` 已接线；worker `process_ai_tagging` 以租约执行 `pending→running→completed/failed`，落 `MediaTag(source=vision_llm)`
- 预期：状态与失败原因可见；重跑后到真实终态；未授权/失败时**清空旧 AI 标签且不伪造识别成功**
- 反例：以“请求已发出”或“状态 pending”判 verified，不得成立
- verified：真实终态 + `vision_llm` 标签落库 + 刷新一致；failed：长期 pending 或伪造成功；blocked：视觉 provider 未授权（路线 B 前置）；tested：仅读取状态
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SELFTAG-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：Content 对 DAM 软引用素材的标签由 Content 自身流水线产出，且不保存任何 DAM 标签副本（D3）
- 角色/前置：workspace_admin；**workspace 素材库中存在 DAM 软引用素材**（见下方口径变更）
- **口径变更（2026-09-21 用户裁决，见 §9.11b 裁决表第 1 项）**：本卡原前置写「**Offer 上**有 DAM 引用素材」，点击路径为 `/content/offers/{id}?tab=assets`。实测该路径**不可达**：DAM 软引用是 **workspace 级素材库**行为——`AssetService.reference_dam_media` 硬编码 `scope_type="workspace"`（`asset_service.py:223`），唯一前端入口在发布中心（`publish/page.tsx:707` 的 `referenceSourceMedia` → `POST /api/v1/assets/dam-references`），其成功文案即「素材引用已加入**现有素材库**」，全程无 Offer 选择；而 Offer 素材 Tab 按 `scope_type:'offer'` 查询（`offers/[id]/page.tsx:782`），故 workspace 级引用素材在其下**永远不可见**。**裁决：认定产品语义正确，不为一张卡片新增 Offer 级能力**（方案 B 需改 API + 加 Offer 选择器，且与"素材库"文案冲突）。
- **现行点击路径**：`/content/publish` 来源素材区 -> 引用 DAM 素材（进入 workspace 素材库）-> 在素材库/`/dam` 定位该引用素材 -> 触发解析/打标 -> 轮询到终态 -> 刷新复读
- 责任 owner：Content Asset / DAM media owner
- 现状事实：`run_parse` 对 `source_domain='dam'` 走 D-05 下载到临时文件后复用既有 `_auto_tag`，临时文件用后即删、不落 Content 存储；`_initial_dam_tags` 已删除，`metadata_json["source"]` 不再含 `source_tags_snapshot`/`custom_tags_snapshot`
- 预期：`parse_status=done` 且 `tags_json` 由 Content 产出；来源元数据**不含任何 DAM 标签键**；`assets/{id}/file` 可用
- 反例：以“标签非空”判通过而不区分标签来源，不得成立（必须证明不是 DAM 快照拷贝）
- verified：终态 + 来源元数据无标签键 + 文件端点 200 + 精确清理；failed：仍出现快照拷贝或解析不终态；blocked：D-05/视觉 provider 不可达；tested：仅触发解析
- **前置判定（2026-09-21 补充，避免再现假 blocked）**：探针查列表时必须用**该引用素材实际所属**的 workspace，而不是当前 spec 的默认 workspace——种子素材位于 `Integration Test Workspace · 多租户复验`，若按别的 workspace 查询会得到"列表 API 未返回 source_domain='dam' 的 Asset"，那是作用域取错，不是产品缺陷（`ISSUE-20260920-060`）
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### HANDOFF-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：平台账号的浏览器 handoff 会话能由操作者真实打开并读取状态，且不泄漏凭据
- 角色/前置：super_admin；`/settings` 发布配置 Tab 可达；平台账号 readiness 可读
- 责任 owner：Settings / Platform account owner
- 页面点击：`/settings` -> 平台账号 -> 触发登录/handoff -> 打开 handoff 页面 -> 读取会话状态 -> 关闭并复读
- 现状事实：`GET /platform-accounts/browser-handoff/open` 返回 `handoff_url`，前端将其打开；另有 `GET /browser-session/{task_run_id}` 与 `/browser-session/assets/{asset_path}` 读面（`browser-session` WebSocket 按 D8 不入产品册）
- 预期：handoff 页面真实可达并反映当前会话；页面与响应中**不出现 Cookie、Token、Profile、remote ID**
- 反例：只验证接口返回 200 而未真实打开 handoff 页面，不得判 verified
- verified：真实打开 + 会话状态可复读 + 无敏感字段 + 不创建平台 TaskRun；failed：handoff 不可达或泄漏凭据；blocked：无合法平台前置（同 SET-09）；tested：仅接口探针
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### MCPTOOL-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：MCP 对外暴露的工具集合可由操作者枚举，并与服务端注册一致
- 角色/前置：super_admin；`/settings` MCP 接入 Tab 可达；已创建 scoped token
- 责任 owner：Content MCP / Settings owner
- 页面点击：`/settings` -> MCP 接入 -> 创建/读取 token -> 用该 token 对同源 `/mcp` 发起 `tools/list` -> 与页面/文档清单比对
- 现状事实：`/mcp` 在 ASGI 层挂载（`app/main.py`），JSON-RPC 2.0；已有 `DCI-MCP-01/02` 只覆盖 initialize 与 token 正负向，**工具清单从未被验收**
- 预期：工具清单可由真实 token 枚举；每个工具的名称/参数与服务端注册一致；无 token 时 401
- 反例：只验证 initialize 成功即认为工具面可用，不得成立
- verified：清单可枚举且与服务端注册一致 + 撤销 token 后 401；failed：清单不可枚举或与注册漂移；blocked：`/mcp` 未在同源入口暴露；tested：仅 initialize
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### MCPTOOL-02

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：MCP 工具真实读写**当前 Workspace** 的上下文，且跨 Workspace 与未授权调用 fail-closed
- 角色/前置：super_admin scoped token；目标 Workspace 有真实 Offer/Knowledge/Memory
- 责任 owner：Content MCP / Assistant owner
- 页面点击：`/settings` -> MCP 接入 -> 取得 token -> 通过 `/mcp` 调用一个真实读工具并要求返回本 Workspace 的 Offer/Knowledge -> 再尝试跨 Workspace 目标
- 现状事实：MCP 与 `application/app_runtime.py` 是唯一工具协议/handler 主干；handler 复用既有 Content 服务
- 预期：读工具返回当前 Workspace 真实数据；跨 Workspace 目标被拒绝；不产生越权写入
- 反例：用静态工具清单或 mock 响应判通过，不得成立
- verified：真实数据一致 + 跨 Workspace 拒绝 + 零越权副作用；failed：越权可读或返回与库不一致；blocked：无可用 token/Workspace；tested：仅调用未校验数据
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### FEISHU-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：飞书机器人的命令与事件回调在真实 token 校验下返回稳定结果，且不产生隐藏自审通道
- 角色/前置：`FEISHU_BOT_VERIFICATION_TOKEN` 已配置；`/settings` 发布配置可读
- 责任 owner：Publishing / Feishu owner
- 页面点击：`/settings` -> 发布配置 -> 读取飞书连接状态 -> 用合法 verification token 对同源 `POST /api/v1/feishu-bot/commands` 与 `/events` 发起真实回调 -> 再用非法 token 重放
- 现状事实：`/feishu-bot/commands` 与 `/events` 在 Content 公开路径白名单内（`app/main.py`），由 `FEISHU_BOT_VERIFICATION_TOKEN` 门禁；两个端点**从未有过验收 ID**
- 预期：合法 token 返回真实业务结果；非法 token 被拒绝；不创建隐藏自审、不冒泡成功
- 反例：只验证端点存在或返回 200 而未区分 token 合法性，不得成立
- verified：合法/非法两条真实结果 + 无隐藏审批写入；failed：非法 token 被接受或返回伪造成功；blocked：Feishu 未配置（同 SET-06）；tested：仅合法性探针
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DAMREAL-01

- 启动参考态：未执行（2026-09-17 新登记）
- 本次人工执行态：__________
- 目标：DAM 素材引用与成片选择的 **real 链**在真实对象存储上端到端成立，并证明重复引用只产生一个 Content Asset
- 角色/前置：workspace_admin / content_user；`dam-integration-status` 为 `real` 且 `media_reference_enabled`/`finished_video_enabled` 为 true；DAM provider 与 MinIO 可用
- 责任 owner：DAM integration owner
- 页面点击：`/content/publish` -> 来源素材区选择 DAM 素材 -> 重复选择同一条 -> 成片区选择已 approved 成片 -> 提交前失效校验 -> 真实成片文件走 `/dam/videos` 上传 -> confirm -> 审核 -> 下载
- 现状事实：可执行证据已存在但从未运行 —— `frontend/tests/video-real-e2e.spec.ts` 与真实素材 `artifacts/video-acceptance/golden-seed-e2e.mp4`；`audit-20260914-final` 明确记录本轮 `videoSubmitRequests=0`，无 policy→MinIO POST→confirm→review→download 请求证据
- 预期：policy 200 → MinIO POST 2xx → confirm 2xx → review 2xx → download 2xx；重复引用返回同一 Content Asset；来源失效时阻断且不模拟成功
- 反例：以页面可达或控件存在判通过；或在 `compat` 模式下判 real 通过，均不得成立
- verified：五个真实请求齐全 + Asset 去重 + 精确清理；failed：任一环节缺失或重复引用产生两个 Asset；blocked：`[B-DAM]` 未解除、当前为 `compat`；tested：仅只读 status 探针
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

## 6. 每个 matrix_id 的复读、重试与清理附录

以下步骤适用于上面每一张卡，执行人仍须在对应 ID 的 JSONL 行中填写具体 HTTP、trace、原因和清理结果。

### 登录、导航与共享壳层

#### AUTH-01

- 复读：完成“打开登录页并等待 setup-status”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### AUTH-03

- 复读：完成“输入错误密码提交”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### AUTH-04

- 复读：完成“点击退出系统并重新登录”后，读取同一业务 API/DB；刷新 /content -> /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-01

- 复读：完成“打开 /content/proposals”后，读取同一业务 API/DB；刷新 /content/proposals；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-02

- 复读：完成“打开 /content/videos”后，读取同一业务 API/DB；刷新 /content/videos；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-04

- 复读：完成“request retired public path and reread TaskRun boundary”后，读取同一业务 API/DB；刷新 /api/v1/public/poll；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-05

- 复读：完成“click Content shell and inspect loaded DOM for inline mock/simulated-success paths”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-01

- 复读：完成“当前浏览器真实登录、列表、CRUD、刷新、清理”后，读取同一业务 API/DB；刷新 /login + Content routes；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-01-FIREFOX

- 复读：完成“click /content, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-02

- 复读：完成“fresh Compose frontend start, login HTML and first Next chunk readback”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### MOBILE-03

- 复读：完成“click /content, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-01

- 复读：完成“click /content, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-03

- 复读：完成“GET /api/v1/feedback/status”后，读取同一业务 API/DB；刷新 /api/v1/feedback/status；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-04

- 复读：完成“逐路由导航并读取标题”后，读取同一业务 API/DB；刷新 13 Content routes；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-04

- 复读：完成“创建 11 条、点击下一页、搜索、刷新、逐条 DELETE/404”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### Settings、MCP 与系统边界

#### ADMIN-01

- 复读：完成“删除本轮临时用户并复读数据库”后，读取同一业务 API/DB；刷新 /admin/users；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ADMIN-02

- 复读：完成“click admin user management; create, disable and reset disposable account”后，读取同一业务 API/DB；刷新 /admin/users；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### AUTH-02

- 复读：完成“输入 Golden super-admin 并登录”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-MCP-01

- 复读：完成“无 token 认证负向探针”后，读取同一业务 API/DB；刷新 /mcp；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-MCP-02

- 复读：完成“click Settings MCP tab, mint one scoped token, negotiate Streamable HTTP initialize, refresh, revoke and reread”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ENV-01

- 复读：完成“Compose API/frontend/Nginx/DB health preflight”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ENV-02

- 复读：完成“健康检查、页面刷新与失败提示”后，读取同一业务 API/DB；刷新 /health/oransim + /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### RBAC-01

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### RBAC-03

- 复读：完成“旧字段 is_admin 与当前 AccountCreate DTO 对比”后，读取同一业务 API/DB；刷新 /api/v1/admin/accounts；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-01

- 复读：完成“真实登录后逐个点击 API 凭证、单场景覆盖、MCP 接入、预测设置、发布配置、语言与区域 Tab”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-02

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-03

- 复读：完成“click MCP settings; create scoped disposable token, delete and reread token list”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-04

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-05

- 复读：完成“补充探针 Oransim/预测设置”后，读取同一业务 API/DB；刷新 /api/v1/settings/llm/scenes；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-06

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-07

- 复读：完成“删除临时 Channel”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-08

- 复读：完成“点击系统设置并读取权限态”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-10

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-02

- 复读：完成“点击 Workspace 切换器并切换到 disposable Workspace”后，读取同一业务 API/DB；刷新 /admin/users；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### 商品、品牌与知识资产

#### ASSET-AI-01

- 复读：完成“click Asset upload and retry with existing scene binding; read API/DB terminal and refresh”后，读取同一业务 API/DB；刷新 /content/offers/<offer>/assets；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-01

- 复读：完成“刷新、筛选、打开企业品牌规范”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-02

- 复读：完成“click disposable Offer-scoped BrandKit and save base form”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-03

- 复读：完成“click color/font controls, save, refresh and remove exact child resources”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-04

- 复读：完成“click Logo uploader and remove the existing BrandKit Asset link”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-05

- 复读：完成“click BrandKit voice upload; reread valid terminal and invalid-file failure branch”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### HIST-01

- 复读：完成“读取不存在商品并检查真实 404 空态”后，读取同一业务 API/DB；刷新 /content/offers/00000000-0000-0000-0000-000000000000；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KNOW-01

- 复读：完成“切换商品级/企业级、筛选、搜索、分页控件”后，读取同一业务 API/DB；刷新 /content/knowledge；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KNOW-02

- 复读：完成“手工新增临时知识、刷新读取、删除”后，读取同一业务 API/DB；刷新 /content/offers/<id>?tab=knowledge；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KNOW-03

- 复读：完成“搜索、刷新、失败/重试后精确删除”后，读取同一业务 API/DB；刷新 /content/knowledge；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KNOW-04

- 复读：完成“reuse Knowledge QA fixture with real click, SSE/answer, refresh and cleanup”后，读取同一业务 API/DB；刷新 /content/knowledge；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KOL-01

- 复读：完成“创建 acceptance-达人档案、列表复读后精确清理”后，读取同一业务 API/DB；刷新 /content/kols；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KOL-02

- 复读：完成“点击达人管理并创建/刷新档案”后，读取同一业务 API/DB；刷新 /content/kols；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KOL-03

- 复读：完成“create KOL fact, filter and reread server page”后，读取同一业务 API/DB；刷新 /content/kols；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KOL-04

- 复读：完成“save one KOL unique key twice and reread conflict”后，读取同一业务 API/DB；刷新 /content/kols；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### MOBILE-02

- 复读：完成“click /content/offers, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-01

- 复读：完成“读取空商品态、点击新建商品并复读列表”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-02

- 复读：完成“点击新建商品并复读列表/详情”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-03

- 复读：完成“删除临时 Offer→GET 404”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-04

- 复读：完成“点击总览/知识/素材/策略/品牌/记忆并编辑摘要”后，读取同一业务 API/DB；刷新 /content/offers/<id>；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-05

- 复读：完成“知识 Tab 新增→API 复读→刷新”后，读取同一业务 API/DB；刷新 /content/offers/<id>；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-06

- 复读：完成“click Offer assets tab and reread disposable Offer”后，读取同一业务 API/DB；刷新 /content/offers/<id>；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-07

- 复读：完成“focused browser test 真实绑定/移除 recommended Knowledge 与 Asset”后，读取同一业务 API/DB；刷新 /content/offers/{id}?tab=strategy；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-08

- 复读：完成“click Offer brand tab and verify offer scope”后，读取同一业务 API/DB；刷新 /content/offers/<id>；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-09

- 复读：完成“真实创建 acceptance Memory，编辑、暂停、恢复、移除，刷新后观察计数/文案”后，读取同一业务 API/DB；刷新 /content/offers/{id}?tab=memory；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-10

- 复读：完成“create page_size + 1 temporary Offers, click next page, delete its last temporary record and verify Pager clamps after refresh”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### 创作工作台

#### AI-SCENE-01

- 复读：完成“click existing settings scene selector, execute real Assistant runtime, restore and reread original scene”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-01

- 复读：完成“读取 Assistant 会话列表、消息与记忆入口”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-02

- 复读：完成“reuse BROWSER-01 real-cookie click, temporary upload and Assistant SSE cancel replay”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-03

- 复读：完成“线程创建/刷新/DELETE/404”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-04

- 复读：完成“click assistant; create offer-scoped memory, reject, refresh and reread”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-05

- 复读：完成“reuse Assistant Provider fixture with existing read-only tools, refresh and invalid-model failure branch”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-PI-01

- 复读：完成“用当前契约创建临时 Content 用户，管理员与受限用户真实 Cookie 页面复放”后，读取同一业务 API/DB；刷新 /content/assistant + /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-01-WEBKIT

- 复读：完成“WebKit 真实 Cookie、KOL Pager、临时上传、Assistant SSE stop、精确清理”后，读取同一业务 API/DB；刷新 WebKit fresh browser closure；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CAP-GATE-01

- 复读：完成“读取 compat 能力状态并观察审核提交 gate；继续读取本地 Creation/内容列表”后，读取同一业务 API/DB；刷新 /content 发布前确认；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CONCUR-01

- 复读：完成“reuse Assistant slow-chain reentry fixture with stop and refresh”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-01

- 复读：完成“reuse Topic Studio Provider fixture with real click, generation terminal, refresh and cleanup”后，读取同一业务 API/DB；刷新 /content/topic；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-02

- 复读：完成“输入主题并点击生成/刷新”后，读取同一业务 API/DB；刷新 /content/article；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-03

- 复读：完成“输入主题并点击生成/轮询”后，读取同一业务 API/DB；刷新 /content/script；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-04

- 复读：完成“高级编辑保存/重写/B-roll/评分/删除”后，读取同一业务 API/DB；刷新 /content/script；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-05

- 复读：完成“reuse Right Codes image Provider fixture with completed or retryable-failed terminal and cleanup”后，读取同一业务 API/DB；刷新 /content/image；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-01

- 复读：完成“click creation surface, open, refresh and reread”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-02

- 复读：完成“删除临时 Creation→GET 404”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-03

- 复读：完成“创建 Review Batch 并复读 Creation”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-05

- 复读：完成“手工 Creation 创建并复读，不触发外部发布”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-06

- 复读：完成“DELETE Creation 后复读 API/DB/UI”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### Reports 与策略

#### REPORT-01

- 复读：完成“刷新、日期范围、渠道筛选”后，读取同一业务 API/DB；刷新 /content/reports；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### REPORT-03

- 复读：完成“读取零/空成本样本”后，读取同一业务 API/DB；刷新 /content/reports；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SIM-01

- 复读：完成“选择商品/平台/创作并读取学习状态”后，读取同一业务 API/DB；刷新 /content/strategy-simulations；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SIM-02

- 复读：完成“打开仿真、刷新、失败重试”后，读取同一业务 API/DB；刷新 /content/strategy-simulations；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SIM-03

- 复读：完成“click creation surface, open, refresh and reread”后，读取同一业务 API/DB；刷新 /content/strategy-simulations；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### Publish 与 DAM 边界

#### A11Y-01

- 复读：完成“键盘 focus/active 检查”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-03

- 复读：完成“打开 /dam”后，读取同一业务 API/DB；刷新 /dam；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-03

- 复读：完成“三浏览器真实 Sign In 后读取 protected Content/Publish 与 compat status，不沿用 Chromium 写入结论”后，读取同一业务 API/DB；刷新 Chromium/Firefox/WebKit protected read-only subset；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CAP-GATE-02

- 复读：完成“读取 finished_video_enabled/media_reference_enabled=false 状态，刷新发布历史并检查 real-only 区块”后，读取同一业务 API/DB；刷新 /content/publish 成片/来源素材区；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CAP-GATE-03

- 复读：完成“在外部能力关闭时访问 Offer、Brand、Knowledge、KOL、Creation、Topic/Article/Script/Image、Reports/Simulation”后，读取同一业务 API/DB；刷新 Content 非 DAM 路由；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CAP-GATE-04

- 复读：完成“点击发布中心并读取 capability，再刷新”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-COMPAT-01

- 复读：完成“真实浏览器 cookie 读取兼容审核状态并检查页面不渲染 real-only 素材/成片控件”后，读取同一业务 API/DB；刷新 /content/publish + /api/v1/publish/dam-integration-status；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-OPS-01

- 复读：完成“读取 fresh API 容器 DAM 相关环境投影并检查 deny-list”后，读取同一业务 API/DB；刷新 Docker API runtime DAM env；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-REAL-00

- 复读：完成“使用当前 API 镜像直接启动临时 real-mode 容器，不提供 DAM secret/probe/worker 前置”后，读取同一业务 API/DB；刷新 API real-mode preflight；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PAGING-01

- 复读：完成“Pager、刷新、删除闭环”后，读取同一业务 API/DB；刷新 /content|/content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-01

- 复读：完成“切换可发布内容/发布历史并刷新”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-02

- 复读：完成“打开配置草稿入口与平台筛选”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-03

- 复读：完成“检查无账号/未 ready 提交按钮”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-04

- 复读：完成“打开历史证据与任务状态”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-05

- 复读：完成“click /content/publish, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-06

- 复读：完成“click /content/publish, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-07

- 复读：完成“尝试发布前确认/失败重试”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### REPORT-02

- 复读：完成“click current 成效分析, filter an immutable internal PublishingJob snapshot, save a Strategy Unit, refresh and clean exact fixtures”后，读取同一业务 API/DB；刷新 /content/reports；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-09

- 复读：完成“click settings and existing 发布配置 tab; read platform-account readiness without external login”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-05

- 复读：完成“Chromium 真实打开三路径读取 title，并执行一次 Tab 键焦点 smoke”后，读取同一业务 API/DB；刷新 /login、/content、/content/publish document.title；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### UI-01

- 复读：完成“click Publish and reread its existing DAM source-card capability gate”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### 当前缺口：控件接线、未接线能力与实现一致性（2026-09-17 新登记）

#### WIRING-01

- 复读：完成“打开素材卡片‘预览头图抽帧’并记录弹窗与网络请求”后，读取同一业务 API/DB；刷新 `/dam`；再次确认控件可用性、业务原因和页面语义一致。
- 重试：只有现有页面/API 声明可重试时才重试；控件恒不可用不得重试成成功。
- 清理：本卡通常不创建对象；若接线后产生抽帧/缩略图产物，按实际创建关系逐项清理并复读 404 或明确缺失。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WIRING-02

- 复读：完成“打开成片行‘流媒体帧浏览’并记录弹窗与网络请求”后，读取同一业务 API/DB；刷新 `/dam/videos`；再次确认控件可用性、业务原因和页面语义一致。
- 重试：同 WIRING-01。
- 清理：同 WIRING-01。
- blocked 清理：同 WIRING-01。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WIRING-03

- 复读：完成“分别点击素材抽屉‘直传云端’与‘下载本地’并记录各自请求”后，读取同一业务 API/DB；刷新 `/dam`；再次确认两动作的文案与行为一致。
- 重试：只有现有页面/API 声明可重试时才重试；不得用下载成功覆盖上传动作未接线的事实。
- 清理：删除本卡创建的 acceptance- 临时上传对象；每个 DELETE 记录状态，随后 GET 必须为 404。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WIRING-04

- 复读：完成“点击成片抽屉‘直传云端并获取文件’并记录请求”后，读取同一业务 API/DB；刷新 `/dam/videos`；再次确认文案与行为一致。
- 重试：同 WIRING-03。
- 清理：同 WIRING-03。
- blocked 清理：同 WIRING-03。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WIRING-05

- 复读：完成“点击登录页‘Forgot Password?’并记录跳转与请求”后，读取同一业务 API；刷新 `/login`；再次确认入口可达性与业务结果。
- 重试：只有后端明确声明可重试时才重试；未授权邮件 sink 时不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时重置请求/令牌记录（如产生）；不修改既有账号密码。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明邮件 sink owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WIRING-06

- 复读：完成“切换语言与区域并跨会话复读”后，读取同一业务 API；刷新 `/settings`；再次确认持久化范围与文案一致。
- 重试：不适用；本地写入不构成可重试服务端动作。
- 清理：恢复原语言偏好（本机与服务端各一份，若已接线）。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ORPHAN-01

- 复读：完成“逐端点确认可达入口或排除结论”后，读取路由总表与 OpenAPI；刷新 `/admin/users`；确认入口集合与端点集合一致。
- 重试：不适用；端点接线属于实现动作，本卡只判可达性。
- 清理：删除本卡创建的任何 acceptance- 临时 provider/预设/配额记录；逐 ID DELETE 后复读 404，DB 复读为 0。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明治理面归属 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ORPHAN-02

- 复读：完成“确认 DAM 方案模块入口或退场结论”后，读取路由总表；刷新 `/dam`；确认无隐含入口。
- 重试：不适用。
- 清理：删除本卡创建的 acceptance- 临时方案对象；逐 ID DELETE 后复读 404，DB 复读为 0。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 DAM 范围 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ORPHAN-03

- 复读：完成“确认 TTS 入口或排除结论”后，读取路由总表与 provider 状态；刷新相关页面；确认无隐含入口。
- 重试：不适用。
- 清理：删除本卡创建的 acceptance- 临时音频对象；逐个清理并复读缺失。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 TTS provider owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ORPHAN-04

- 复读：完成“逐端点分类（未接线可用 / 显式未实现）”后，读取路由总表与真实 HTTP 结果；刷新 `/dam`；确认无控件指向恒 503 端点。
- 重试：对显式 503 端点不重试为成功；只在页面声明可重试时重试。
- 清理：删除本卡创建的 ZIP/下载产物与临时任务记录；复读任务表为 0 残留。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 provider owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ORPHAN-05

- 复读：完成“确认飞书单条审批查询的归属结论”后，读取路由总表；刷新 `/settings` 发布配置；确认列表与单条口径一致。
- 重试：不适用。
- 清理：只读；不创建审批单、不触发真实飞书外发。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 Feishu owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ORPHAN-06

- 复读：完成“逐条单对象只读孪生端点的结论记录”后，读取路由总表与对应列表页；刷新相关页面；确认结论与路由状态一致。
- 重试：不适用。
- 清理：只读；如产生临时对象按实际创建关系逐项清理并复读 404。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ORPHAN-07

- 复读：完成“非流式孪生与旧版本端点逐条退场/保留结论”后，读取路由总表与 OpenAPI；刷新对应页面；确认无新旧同义路径并存而无 owner。
- 重试：不适用。
- 清理：只读；如产生临时生成对象（Creation/TaskRun/TopicPlan）按 ID 精确清理并复读 404。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ORPHAN-08

- 复读：完成“成片审核任务查询端点接线或收敛结论”后，读取路由总表；刷新 `/dam/audits` 与 `/dam/videos`；确认审核入口收敛为单一实现。
- 重试：不适用。
- 清理：删除本卡创建的 acceptance- 临时成片/审核任务；逐 ID DELETE 后复读 404，DB 复读为 0。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 DAM 范围 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CONSIST-01

- 复读：完成“同一业务对象在三个页面各点一次审核通过”后，读取 review task 与目标对象状态；刷新三个页面；再次确认终态、版本和文案一致。
- 重试：只在服务端声明可重试时重试；不得用某一页成功覆盖另一页的 `review_task_missing`。
- 清理：删除本卡创建的 acceptance- 审核任务与目标对象；逐 ID DELETE 后复读 404，DB 复读为 0。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明缺少 pending_review fixture 的 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CONSIST-02

- 复读：完成“同一对象在三个页面各下载一次”后，读取实际请求路径与资源版本；刷新三个页面；确认端点与结果一致。
- 重试：只在服务端声明可重试时重试。
- 清理：只读；下载到本地的临时文件按本卡记录删除，不留仓库与卷残留。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DRIFT-01

- 复读：完成“Content→DAM IAM actor 只读调用的路径与结果记录”后，读取 DAM 路由表与实际 HTTP 状态；确认路径、挂载与结论一致。
- 重试：只在 DAM 返回可重试错误码时重试；404/403/401 不重试为成功。
- 清理：只读；不写 DAM IAM（写路由继续 `409 CONTENT_IAM_AUTHORITY`）。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明双向 HMAC secret owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### 产品面能力增补：域级授权与平台接入（2026-09-17 新登记）

#### DOMAIN-01

- 复读：完成“以纯 DAM 形态创建 acceptance- 账号”后，分别读取 Content `users` 与 DAM `users`/`workspace_members` 两侧；刷新 `/admin/users`；确认域形态、Content 角色、DAM 角色与绑定状态四处一致。
- 重试：只在服务端声明可重试时重试；重复提交必须命中唯一约束并返回稳定业务错误，不得产生第二个账号。
- 清理：DELETE 该账号并复读 404；两侧行与成员关系均复读为 0。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 `dam` schema/连接 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DOMAIN-02

- 复读：完成“纯 DAM 账号真实登录并访问 Content 路由”后，读取 `auth/me` 与目标 Content API 状态码；刷新受保护页；确认 403 与页面拒绝态一致。
- 重试：401/403 不重试为成功；只在服务端声明可重试时重试。
- 清理：恢复管理员会话；按 DOMAIN-01 的清理方式删除临时纯 DAM 账号。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DOMAIN-03

- 复读：完成“以纯 Content 形态创建账号并读取 DAM 成员表”后，刷新 `/admin/users`；确认 Content 侧角色成立且 DAM 侧**零行**。
- 重试：同 DOMAIN-01。
- 清理：DELETE 该账号并复读 404；DAM 侧确认始终无残留行。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DOMAIN-04

- 复读：完成“跨域账号创建并在两侧真实访问”后，刷新相关内容页与 `/dam`；确认 Content 角色、DAM 角色与真实权限三者一致。
- 重试：同 DOMAIN-01。
- 清理：DELETE 该账号并复读 404；两侧行均复读为 0；不改动黄金账号。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 DAM provider owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DOMAIN-05

- 复读：完成“关闭某 Workspace 的某域并用多角色访问”后，读取被关闭域与另一已售出域的 API 状态码；刷新页面；确认只有被关闭域 fail-closed。
- 重试：403 不重试为成功。
- 清理：恢复原域开关并复读；确认无残留授权变更。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 Workspace owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DOMAIN-06

- 复读：完成“复读各账号域形态与 DAM 角色并用该角色真实访问 /dam”后，确认列表展示、服务端投影与真实可用性三者一致。
- 重试：不适用；映射是静态事实。
- 清理：不改动黄金账号的绑定；如创建了临时 override，恢复原值并复读。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DAMTAG-01

- 复读：完成“添加人工标签并保存”后，读取 `media_tags` 与素材详情；刷新 `/dam`；确认 `source=manual`、`tag_option_id` 与页面展示一致。
- 重试：保存失败时只在页面声明可重试时重试；重试不得产生重复标签行。
- 清理：移除本卡新增的标签并复读；不改动黄金素材的既有标签。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明维度/选项 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DAMTAG-02

- 复读：完成“维度与选项 CRUD”后，读取维度/选项表与页面目录；刷新 `/dam`；确认增删改后列表一致。
- 重试：同 DAMTAG-01。
- 清理：删除本卡创建的 `acceptance-` 维度与选项；逐 ID DELETE 后复读 404。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 DAM 可达性 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DAMTAG-03

- 复读：完成“读取打标状态并手动重新打标到终态”后，读取 `MediaTag(source=vision_llm)` 与任务状态；刷新 `/dam`；确认状态、标签与失败原因一致。
- 重试：使用页面既有“重新打标”；每次记录 attempt 与终态，不新建第二套任务。
- 清理：删除本卡创建的临时素材与 AI 标签；复读素材 404 与标签 0。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明路线 B 视觉能力授权 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SELFTAG-01

- 复读：完成“触发 DAM 引用素材解析并轮询终态”后，读取 `assets.parse_status`、`tags_json` 与 `metadata_json["source"]`；刷新 Offer 素材 Tab；确认标签来自 Content 且来源元数据无标签键。
- 重试：只在页面声明可重试时重试；重试不得产生第二个 Asset。
- 清理：DELETE 临时 Asset（若由本卡创建）并复读 404；临时文件不留 Content 存储。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 D-05/视觉 provider owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### HANDOFF-01

- 复读：完成“打开 handoff 会话并读取状态”后，读取 `/browser-session/{task_run_id}` 与平台账号 readiness；刷新 `/settings`；确认页面与响应无敏感字段。
- 重试：只在页面声明可重试时重试；不得以重试制造新的平台 TaskRun。
- 清理：关闭 handoff 会话；确认未创建平台草稿、未外发、登录态按约定清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明平台账号前置 owner 与解除条件（同 SET-09）。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### MCPTOOL-01

- 复读：完成“枚举 MCP 工具清单”后，与服务端注册清单逐一比对；刷新 `/settings` MCP Tab；确认 token 列表与工具面一致。
- 重试：401/403 不重试为成功；只在协议声明可重试时重试。
- 清理：删除本卡创建的 scoped token 并复读 404；确认撤销后旧 token 立即失效。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 `/mcp` 暴露入口 owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### MCPTOOL-02

- 复读：完成“用真实 token 调用读工具并尝试跨 Workspace”后，比对返回数据与库内事实；确认跨 Workspace 被拒绝且零越权副作用。
- 重试：同 MCPTOOL-01。
- 清理：删除 scoped token；本卡不创建领域对象，如产生临时对象按 ID 精确清理并复读 404。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 token/Workspace owner 与解除条件。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### FEISHU-01

- 复读：完成“合法 token 与非法 token 两次真实回调”后，读取响应与是否产生审批写入；刷新 `/settings` 发布配置；确认两条结果稳定且无隐藏自审。
- 重试：非法 token 不重试为成功。
- 清理：删除本卡创建的任何临时审批/通道记录；复读为 0。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 Feishu 配置 owner 与解除条件（同 SET-06）。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DAMREAL-01

- 复读：完成“real 链素材引用与成片 policy→POST→confirm→review→download”后，读取 Asset 去重结果、上传任务、审核状态与资源库；刷新发布中心；确认五个请求与终态齐全。
- 重试：只使用页面既有重试；不得合成 remote ID、不得把失败重试为成功。
- 清理：删除本卡创建的成片、上传任务、引用 Asset 与平台草稿；逐 ID DELETE 后复读 404，MinIO 侧对象同步移除。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 `[B-DAM]` 解除条件与 owner；`compat` 模式下必须记 blocked 而非通过。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

## 7. 证据与历史边界

- 本手册不保存历史 actual、历史截图结论或历史“通过”理由；执行状态只由本次 JSONL 新行决定。
- 旧总账和旧 playbook 仅供审计追溯；如与最新 JSONL 不一致，以最新 JSONL 行为准。
- 任何没有 HTTP、trace、owner、原因和清理字段的记录不得作为验收结论。
- **本文件（含 0.2 的决策与第 4/5 节的链路表与 ID 明细）是唯一当前口径。** 两份 change 级 `acceptance-matrix.md`、`docs/audits/*`、各 change 的 `verification-evidence.md` 与历史 playbook 均为输入或历史；与之冲突时以本文件为准。
- 决策变更必须先更新 0.2 表并写明生效后果与待同步项，再修改受影响的 ID 卡；不得只改 ID 卡而让 0.2 表过期。
- 验收分母 = 106 原有 ID + 17 个缺口项（`WIRING-01~06`、`ORPHAN-01~08`、`CONSIST-01/02`、`DRIFT-01`）+ 15 个产品面增补项（`DOMAIN-01~06`、`DAMTAG-01~03`、`SELFTAG-01`、`HANDOFF-01`、`MCPTOOL-01/02`、`FEISHU-01`、`DAMREAL-01`）= **138**。新增项未执行时保持 `未执行`，不得因“代码已存在”或“后端已有路由”而记 `verified`。
- 分母变更（新增/退场 ID）必须同时更新第 4.2 节索引、第 5 节卡片与第 6 节附录，三处缺一即视为文档未闭合。

## 8. Change 存废与陈旧勾选裁决（D7，2026-09-17 已裁决）

裁决前 `openspec list` 实测 35 个活跃 change：**19 个完成态 / 16 个未完成**。2026-09-17 执行了占位目录删除、6 处陈旧勾选补勾与 2 个异常 change 的归档；现为 32 个活跃 change、**19 完成 / 13 未完成**，其中 `implement-dam-side-content-integration` **153/163**、`implement-content-side-dam-integration` **91/100**。

### 8.1 三个异常项（已裁决）

| change | 裁决 | 依据 | 执行状态 |
|---|---|---|---|
| `add-dam-content-three-flow-production-integration` | **作废归档** | 2026-07-28 创建的 umbrella 骨架：DAM 半边由 `implement-dam-side-content-integration` 全量交付（D-01~D-08、C-01~C-04、Compose、前端接线），Content 半边按 2026-08-09 的冻结决定委派给 `implement-content-side-dam-integration`，§11 治理项由其他 change 承接。其 tasks.md:3 自述 "stale checked boxes below are reopened"——92 项未勾选是**刻意重开**，不是真未完成。现仅剩"最终 Gate 聚合"角色 | **已执行**：`openspec archive ... --skip-specs --yes` → `openspec/changes/archive/2026-09-18-add-dam-content-three-flow-production-integration`。用 `--skip-specs` 是因为作废场景不应把它的 delta spec 合并回主 spec |
| `review-database-base-tables-20260914` | **归档暂缓**（用户 2026-09-17 追加裁决；推翻了本表原先"保留重划范围"的建议） | 16 项中 14 项为真实未实施工作且目录内无证据文件，与已完成的 `add-domain-scoped-access-and-unified-identity` 存在排期冲突（后者 design.md:118 自述"可能冲突"）。归档前已按证据补勾 2 项已交付任务：`tasks.md:12`（DAM 012 租约，由 `implement-dam-side-content-integration` 13.10.5/13.10.6 交付并复读 `012 (head)`）与 `tasks.md:11`（Content→DAM IAM projection 只读边界与撤销传播，由同 change 12.2/AUDIT-11 交付），故归档记录为 **2/16**，不是 0/16 | **已执行**：`openspec archive ... --skip-specs --yes` → `openspec/changes/archive/2026-09-18-review-database-base-tables-20260914`。**可恢复**：底表治理的 14 项仍在归档目录内，需要时从 `archive/` 取回即可 |
| `fix-content-real-replay-gaps` | **删除** | 目录内只有 `.openspec.yaml` 与 `README.md`，无 tasks.md。README 自述是 2026-07-18 拆分后的占位骨架，真实条目已拆到三个 change，且"本目录不再承载 tasks、实现或归档，不应被 `openspec apply` 自动选择"。`No tasks` 是**预期行为，非缺陷** | **已执行**：`git rm -r openspec/changes/fix-content-real-replay-gaps` |

### 8.2 陈旧勾选（已补勾 6 项）

裁决时初判的"11 处陈旧"经**逐条读取任务正文**后下修为 6 项。其余候选的任务正文自带"当前未闭合"说明，补勾会构成伪造。

| change | 项 | 补勾依据 |
|---|---|---|
| `implement-dam-side-content-integration` | `13.10.13` | 同节 tasks.md:215 自述初始污染已由 13.11 解决并复读为 2 Workspace/5 users，"不再视为当前 Golden Seed 阻塞" |
| 同上 | `RERUN-02A` | 2026-09-14 独立审计已复读 DAM `alembic current = 012 (head)`，原"停在 011"条件消失 |
| 同上 | `RERUN-03` | 后续复核"DAM 目标文件 lint 现为 0 error"，原 2 errors 已修 |
| 同上 | `RERUN-04` | 后续复核"Content 当前源码与静态 OpenAPI 已重生成并对象级相等"，原 14 项差异已消解 |
| 同上 | `RERUN-05` | 2026-09-14 容器内 `golden_seed verify` 已返回 `status=ready`、2 Workspace/5 users、三类 provider ready |
| `implement-content-side-dam-integration` | `9.5` | 任务自带的解除条件"已有 projection 不依赖 manifest 文件或摘要"已满足；manifest 已按 D5 降为对账路径，ETL 已由 `implement-dam-side-content-integration` 11.4 交付 |

**明确未补勾（正文自证未闭合）**：

| change | 项 | 未闭合原因（任务正文要点） |
|---|---|---|
| `refine-oransim-provider-settings` | `3.2`、`3.4` | "no usable PublishingChannel/PublishingJob exists in the current database, so the required `PublishingJob × platform × snapshot` binding is not evidenced; Creation-only snapshots do not close this task" |
| `implement-content-metrics-roi-governance` | `7.1`、`7.2` | 正文自述四态 "implemented / tested / verified blocked"；"仍缺真实已验证平台账号提供的 send fact 后的 Metrics snapshot/report/diagnostic/DB 复读" |
| `implement-content-lightgbm-persona-routes` | `3.5` | UI 已交付，但被无关的 Publish 不可变快照 fixture 与 Firefox `browserContext` 崩溃吊住 |
| `restructure-content-workshop-and-publish-center`、`fix-content-publish-acceptance-gaps`、`fix-content-settings-oransim-runtime-routing`、`refine-content-surface-clarity` | 各自的 `[问题2][FE-CONTRACT-02]` | 四者正文均自述 "implemented partial / tested blocked / verified blocked"，与已勾选的同类任务 `refine-content-workbench-ui-parity-round-2` / `refine-content-legacy-ui-parity`（"implemented / tested / verified"）不同，说明它们**不在** owner change `close-content-canonical-audit-failures` 7.2 的已验证范围内 |
| `refactor-assistant-pi-runtime-memory` | `11.8`、`12.1` | 二者是**同一工作项的重复条目**（同一个 legacy 清理 CLI + scoped token 重签 + contract migration）；阻塞于历史数据来源——5 份 dump 均找不到 12+1 条授权源，无法由其他 change 关闭。应去重合并后保留 blocked |
| `add-platform-draft-confirmation-metrics-loop` | `2.16`、`5.5`、`5.6`、`5.10` | 已被归档且零未完成的 `simplify-platform-draft-manual-feedback-loop` 取代；本 change 自身声明 "must not be archived as the active product contract" |
| `fix-content-dam-approval-compatibility` | `5.1`、`5.2`、`5.3` | tasks.md 自带 2026-07-18 blocked 注记；真实 DAM 验证只能由仍未完成的 `implement-content-side-dam-integration` 满足 |

### 8.3 真实未完成项（保留，挂到本手册）

按裁决，真实未完成的 4 处不另开 change，保留在原 change 并把验收落到本手册 ID：

| 未完成项 | 归属 change | 挂载到本手册 | 解除条件 |
|---|---|---|---|
| 全路由 fresh 重放（ISSUE-48~58 Content-owned） | `content-full-surface-real-replay-acceptance` 60/61 | 本手册第 5 节全部 ID；`BROWSER-01` 按 D4 改为 Chromium 判据 | 按 D9 统一入口跑完 138 项分母 |
| Øransim 非 mock 探针 + 双 Workspace Cookie（1.3/3.3/4.1） | `refine-oransim-provider-settings` 5/11 | `AI-SCENE-01`、`STUDIO-02~04`、`SIM-02` | 真实 `source=llm`、零 parse error、`PublishingJob × platform × snapshot` binding |
| 10 个 `[B-DAM]`/`[B-DAM-IAM]`/`[J]` 外部项 | `implement-content-side-dam-integration` 91/100 | C7 审核链、C8 成片链、`DAMREAL-01`、`A11Y-01` | DAM 交付 strict OpenAPI、真实 binding、双向 secret |
| 成片闭环（policy→MinIO POST→confirm→review→download） | `implement-dam-side-content-integration` RERUN-06 | **`DAMREAL-01`** | 已存在可执行 `frontend/tests/video-real-e2e.spec.ts` + `artifacts/video-acceptance/golden-seed-e2e.mp4`；需前端镜像重建后真实执行 |

### 8.4 完成态（D6 归档对象，19 个）

`add-async-brand-voice-suggestion-job`、`add-platform-account-credentials-and-browser-handoff`、`add-platform-draft-first-executors`、`benchmark-oransim-pipeline-selection`、`close-content-canonical-audit-failures`、`create-unified-baseline-and-dam-integration`、`fix-article-cover-async-image-job-execution`、`fix-content-feishu-acceptance-probe`、`fix-content-mobile-sidebar-route-reachability`、`fix-content-publish-acceptance-fixture-gaps`、`fix-content-settings-security-replay-gaps`、`fix-content-workshop-studio-replay-gaps`、`fix-platform-account-opencli-profile-draft-runtime`、`fix-platform-account-usable-login-runtime`、`refine-content-legacy-ui-parity`、`refine-content-workbench-ui-parity-round-2`、`add-domain-scoped-access-and-unified-identity`、`fix-content-tenant-authz-and-dam-event-contract`、`implement-media-tagging-surface-and-decouple-content-tags`

归档时其 delta spec 会合并进 `openspec/specs/`，这正是 D6 修复主 spec 冲突的机制：`implement-media-tagging` 与 `add-domain-scoped-access` 的归档会分别修正 `content-dam-integration-adapter` 的 tag snapshot 口径与 Golden Seed 的 5→7 身份口径。归档前必须先确认不会与手工修订冲突。

### 8.5 回填规则

每项裁决完成后，在本表对应行补 `裁决 = 归档 / 保留 / 作废 / 并入 <change>`、`裁决人`、`裁决日期`，并在第 4.1 节链路表同步受影响链路的 owner。**未回填的行继续保持"未执行/未闭合"。**

### 8.6 2026-09-17 代码层与快照收尾（D3/D2 执行记录）

「确保后续能从统一干净的代码实施起步」的配套修复，本轮已执行并验证：

| 项 | 修复 | 验证 |
|---|---|---|
| `media.tags_changed` 仍强制已废弃字段 | 删除 `apps/api/content/app/schemas/dam_integration.py` 的 `DamLifecycleSourceTag`、`DamLifecycleData.source_tags_snapshot` 与 `validate_event_shape` 中的 `tags_changed requires source_tags_snapshot` 校验；删除 `apps/api-dam/routers/media.py` 的 `_lifecycle_source_tags()` 辅助函数与两处 `data={"source_tags_snapshot": ...}`（改为 `data={}`） | DAM 套件 `65 passed, 2 skipped`（原 66，因两个断言合并为一个负向用例净减 1）；Content DAM 相关套件 `42 passed` |
| 契约测试仍断言旧形状 | `apps/api-dam/tests/test_media_lifecycle_envelope.py`：删除 `SOURCE_TAG_FIELDS` 与两个 snapshot 形状用例，改为 `test_tags_changed_carries_no_dam_tag_snapshot()` 负向断言；更新模块 docstring 记录 D3 | 同上 |
| evidence 脚本引用已被删除的列 | `openspec/changes/implement-media-tagging-surface-and-decouple-content-tags/evidence/repair_golden_dam_projection.py:62`：`content_enabled` → `content_role <> 'none'`（该列已被 `dom1_domain_scoped_identity` 物理删除，原脚本必然报错） | 静态复核；该脚本为一次性证据工具，未重跑 |
| 静态 OpenAPI 快照漂移 | 由 `_fastapi_app.openapi()` 重新生成 `docs/Content/api-contracts/openapi-schema.json`；递归 diff **恰好 2 项**（移除 `DamLifecycleData.source_tags_snapshot` 与 `DamLifecycleSourceTag`），schemas 309→308、paths 253 不变 | 依赖快照的 4 个测试文件 `20 passed` |

**遗留测试隔离缺陷（未修，待登记）**：`apps/api/content/tests/test_dam_media_integration.py` 的 `_enable_real` 只 monkeypatch `DAM_HMAC_*`，而 `DamHmacSigner.inbound_from_settings()` 优先读 `DAM_SERVICE_HMAC_*`。当本地 `.env` 注入了方向性密钥时，`test_c02_receiver_verifies_hmac_and_replays_safe_evidence` 会以 `SERVICE_KEY_EXPIRED` 失败——这是测试未能隔离密钥来源，不是产品缺陷（清空 `DAM_SERVICE_HMAC_*` 后 7/7 通过）。修复方向：测试内显式清空方向性 setting，或让用例直接注入 signer。

## 9. 独立执行套件（交付给独立测试开发 Agent）

> 本节是**外部 Agent 的唯一执行入口**：不需要了解实现，按 9.1→9.7 顺序执行即可，产出的每一行证据都按 9.7 的契约追加。
> 设计目标：让独立 Agent 能自己起栈、自己拿身份、自己对照基线、自己判定断言、自己回写，**并且无法在"该跑什么、起始状态是什么"上产生歧义**。

### 9.1 Bootstrap

**起栈**（仓库根目录为工作目录；覆盖文件为根 `docker-compose.yml`）：

```powershell
docker compose up -d
docker compose ps --format "{{.Service}}\t{{.Status}}\t{{.Ports}}"
```

**健康门槛**（全部满足才可开始，任一不满足即停止并记 `blocked`，不得降级用手工进程替代）：

| 检查 | 期望 | 备注 |
|---|---|---|
| `docker compose ps` | 8 个服务全部 `healthy` | `postgres`、`minio`、`content-api`、`content-worker`、`dam-migrate`（退出 0）、`dam-api`、`dam-worker`、`dam-folder-worker`、`frontend` |
| `http://127.0.0.1:8001/health` | 200，`{"status":"ok","database":"connected"}` | Content API |
| `http://127.0.0.1:8002/health` | 200 | DAM API |
| **`http://127.0.0.1:3005/login`** | **200** | **验收入口（D9）** |
| `http://127.0.0.1:3005/api/v1/auth/setup-status` | 200 | 证明同源 rewrite 生效 |
| `docker compose exec -T content-api python -m app.scripts.golden_seed verify` | `status=ready`，2 Workspaces / 7 users | 见 9.2 |
| `docker compose exec -T content-api python -m app.cli demo-seed verify` | `ok: true`，`problems: []` | 见 0.2.2（D14–D32） |

**门槛之间的顺序（D19）**：`demo-seed` 是**后置幂等**的，必须在 `golden_seed` 成功之后运行——它按设计不改 `_purge_workspace_graphs` / `_replace_users` 的基准行为。若库刚被重建（`golden_seed build`，它会 `delete(TaskRun)` 清空全部任务行），须先跑一次
`docker compose exec -T content-api python -m app.cli demo-seed build`
再跑 `demo-seed verify`；两者都通过后 `golden_seed verify` 也必须仍为 `ready`（该门槛的判据见下）。

> **`golden_seed verify` 的 TaskRun 判据（2026-09-20 修订，勿再按旧口径理解）**：旧判据是"非 `system` 的 TaskRun 必须为 0"。该判据**与 D19/D27/D32 结构性冲突**：演示数据集是后置注入的，而 D27 要求真实调用 Oransim 生成预测快照、D32 要求驱动真实审核链——两者按构造必然各自产生 TaskRun。一个只在演示数据集存在**之前**才能通过的门槛，无法为一个**需要**该数据集的验收轮次把关。
> 现判据改为**引用完整性 + 终态**，即只禁止真正滞留的行：① 每个非 `system` TaskRun 的 `entity_type`/`entity_id` 必须指向仍存在的业务行（**孤儿**——这正是 `ISSUE-20260919-006` 的真实缺陷）；② 不得存在 `pending`/`running` 的未终态行。报告新增 `orphan_task_runs`、`stalled_task_runs` 两个字段（通过时为 0）。
> **未登记的 `entity_type` 只上报不报错**（报告字段 `unresolved_task_run_types`）。初版实现是"直接报错"，2026-09-20 修正：`TASK_RUN_ENTITY_MODELS` 的作用只能是**扩大**检查范围，漏登记意味着"该类型未被校验"，而不是"数据有错"。若报错，则**每次引入新的任务化实体都会让门槛失败**——那又是"非缺陷导致门槛红"，与本条要修的问题同类。实测佐证：C1 经真实上传链铸 2 条成片后，门槛仍为 `ready`（`task_runs=8, orphans=0`），未出现新类型。
> **不得**用"删掉演示数据产生的 TaskRun"来让门槛变绿：那会同时把 `demo_seed`/`demo_chain` 稿源的 Creation 报出的 `prediction_status` 由 `completed` 改成 `pending`（`api/creations.py:65-69` 只对 `manual`/`content_studio` 豁免），即伪造状态——正是 §0.3 与 design.md 反复记录的"登记与事实不符"故障模式。
> 同理，源/副本一致性检查（`副本业务关系不完整`）现在只排除 **`demo_chain`** 这一**单侧**稿源（它按设计只写非测试的副本 Workspace，因为 `prediction_service` 拒绝在测试 Workspace 跑 Persona）；`demo_seed` 两侧对称写入，**仍计入**该检查，以免 `creations`/`publishing_jobs` 退化成 `0 == 0` 的空比较。

**入口说明**：浏览器只访问 `http://127.0.0.1:3005`。前端经 `frontend/next.config.ts` 的 `/api/:path*` rewrite 代理到 Content API，因此浏览器与 API 同源，HttpOnly Cookie 与 SSE 的 `credentials: include` 都成立。**不得**使用旧项目的 `18081`、`CONTENT_API_INTERNAL_URL` rewrite、直连 `8001` 或本机 dev server。

**若 3005 不通，按以下顺序修**：

1. `docker compose ps frontend` 是否 `healthy`；`docker compose logs --tail=100 frontend`。
2. 静态 chunk 404（页面能开但点击无反应）：frontend 的 healthcheck 会复读 HTML 引用的 `_next/static` chunk；若失败，`docker compose build frontend && docker compose up -d --force-recreate frontend`。
3. 同源 rewrite 失效：确认 `NEXT_PUBLIC_CONTENT_API_URL` **为空**。该变量被设为绝对地址时 axios 会跨域直连 API，Cookie 语义被破坏。
4. 已知历史故障：宿主机 `8001` 代理在重建后可能失效，恢复用 `docker compose rm -sf content-api && docker compose up -d content-api`。

### 9.2 身份获取

**唯一凭据入口**是 `scripts/golden-acceptance.ps1`。它从 `content-api` 容器内的只读私有卷 `/golden-secrets/providers.env` 读取 `GOLDEN_SEED_ACCOUNT_PASSWORD`，只注入进程环境，**不落盘、不打印**，并同时导出 Playwright 与 PostgreSQL 所需变量。

```powershell
# 全量 Chromium 角色矩阵（默认参数已指向当前栈）
.\scripts\golden-acceptance.ps1 -Project chromium

# 单条用例定向回放
.\scripts\golden-acceptance.ps1 -TestFile browser-acceptance.spec.ts -Project chromium -Grep "<用例名>"
```

默认值（2026-09-17 已修正为当前栈，勿改回旧值）：`-BaseUrl http://127.0.0.1:3005`、`-ComposeFile docker-compose.yml`、`-ApiService content-api`。脚本导出的关键变量：`ACCEPTANCE_BASE_URL`、`ACCEPTANCE_EMAIL`、`ACCEPTANCE_PASSWORD`、`ACCEPTANCE_PGHOST/PGPORT/PGUSER/PGDATABASE/PGPASSWORD`（供 `frontend/tests/acceptance-postgres.ts` 做 DB 复读）。

> **登录限流（实测，必须遵守）**：Content 的 signin 使用进程内滑动窗口限流，`MAX_REQUESTS = 5`、`WINDOW_SECONDS = 60`（`apps/api/content/app/libs/rate_limit.py:12-13`），按客户端 IP 计数。**138 项 × 7 身份会造成大量登录**，触发 `429` 后本轮所有后续 ID 都会被污染。
>
> 执行规则：
> 1. **复用会话**：一个身份在一个 run 内只登录一次，用 `storageState` 复用 Cookie，不要每个 ID 重新 signin。
> 2. **先做会话预热**：run 开始时按 §9.2 的身份表逐个登录一次并落 `storageState`，之后不再新增登录。
> 3. **限速**：任何新增登录之间至少间隔 12 秒；`429` 视为**环境阻塞**而非产品失败，必须退避重试，且该 ID 记 `blocked`（owner=执行 Agent，原因=rate limit），不得记 `failed`。
> 4. **拆分 run**：单 run 的 ID 数控制在 40 以内，跨 run 之间至少间隔 60 秒，避免共享 IP 窗口叠加。

**可用身份与 Workspace**（Golden Seed 7 身份图，见 `docs/GOLDEN-SEED.md`）：

| # | identity | `content_role` | `dam_role` | 形态 | Workspace |
|---|---|---|---|---|---|
| 1 | `golden.super-admin@golden.internal` | `super_admin` | `dam_admin` | 跨域 | 两个 |
| 2 | `golden.source-admin@` | `workspace_admin` | `dam_operator` | 跨域 | source |
| 3 | `golden.source-user@` | `content_user` | `dam_downloader` | 跨域 | source |
| 4 | `golden.clone-admin@` | `workspace_admin` | `dam_editor` | 跨域 | clone |
| 5 | `golden.clone-user@` | `content_user` | `dam_copywriter` | 跨域 | clone |
| 6 | `golden.content-only@` | `content_user` | — | 纯 Content（**无 DAM 投影**） | source |
| 7 | `golden.dam-only@` | `none` | `dam_admin` | 纯 DAM | — |

**不要自行创建黄金账号**。临时账号一律用 `acceptance-` 前缀并在本卡结束时精确删除。密码值只存在于私有卷，**任何情况下不得写入文档、截图、JSONL 或终端输出**。

### 9.3 基线快照（回写对照物）

```powershell
python scripts/acceptance-baseline.py
```

**归约规则——真实性优先原则（2026-09-20 起）**

归约规则的目的是**回答平台此刻的真实状态**（哪些功能真能用、哪些不能），不是产生可跨轮对比的指标。因此：

- 规则**可随发现的缺陷修正**；原「不得在不同 run 之间变更，否则跨 run 不可比」条款已废除 —— 本仓不跑 benchmark，不需要跨轮可比性，需要的是一个能反映真实运行情况、支撑生产部署的**唯一事实源**。
- 每次修正 SHALL 写明"修正了什么错误"，以便审计者判断修正是否正当。
- 计数服务于"哪些功能真能用"，不服务于跨轮趋势。

当前规则：

1. 底稿 = `artifacts/browser-replay/20260824-canonical/unified-audit-ledger-20260824.jsonl`（冻结的 106-ID 记录集，每 ID 一行）。
2. 叠加 = 该目录下其余**符合证据模板的规范行**（需同时具备 `schema_version` / `record_kind` / `run_id` / `completed_at`）的 `*.jsonl`，按 `(mtime, filename)` 升序应用。非规范行 SHALL 被跳过并计数上报。
3. 文件内后行覆盖前行；文件间后文件覆盖前文件。
4. 结果 = 每个 `matrix_id` 的最新 `state`。

**修正台账**（每次口径变更逐条记录）：

| 日期 | 修正内容 | 原因 | 影响 |
|---|---|---|---|
| 2026-09-20 | 叠加层只采信规范 schema 行 | 非规范行（大写 `HTTP` 键、空 `failure_reason`、无 `schema_version`/`record_kind`/`run_id`）与规范行等价参与归约，把底账中 6 个 `verified` 覆盖为 `failed` | `DCI-MCP-01`、`ENV-02`、`PAGING-01`、`WORK-04/05/06` |
| 2026-09-20 | 排序键由 `mtime` 改为 `(mtime, filename)` | 多个 overlay 文件的 mtime 完全相同（`1788658766.409061`），仅按 mtime 排序结果不确定 | 同上 |
| 2026-09-20 | 废除"不得变更"条款 | 该条款把"手段"当成不可动的"目标"：它保护的是跨轮可比性，而实际需要的是唯一事实源 | 原则层面 |

输出 `artifacts/browser-replay/20260824-canonical/baseline-snapshot.json`，并打印无证据 ID。

> **已知缺陷（未修，见 `ISSUE-20260920-053`）**：规则 2 只检查 `matrix_id` + `state` 两个键，
> 因此**非规范 schema 的历史行**（大写的 `HTTP` 键、空 `failure_reason`、无 `schema_version`/`record_kind`/`run_id`）
> 与规范行等价参与归约，会覆盖后续有完整证据链的结论。当前受影响 ID 6 个：
> `DCI-MCP-01`、`ENV-02`、`PAGING-01`、`WORK-04`、`WORK-05`、`WORK-06`
> （底账与 `replay-20260824.jsonl` 均为 `verified`，被 `rerun-*` / `temp-rerun-*` 覆盖为 `failed`）。
> 另：规则 2 的 mtime 排序在多个文件 mtime 完全相同时结果不稳定，应按 `(mtime, filename)` 排序。
> **这与 D4 引擎门禁无关** —— 三个引擎的 rerun 文件对同样 6 个 ID 给出逐字相同的 `failed`，
> 说明是同一份结果被复制到三个引擎名下，而非 WebKit 覆盖了 Chromium。

**2026-09-17 首次冻结结果**：

| state | 数量 | 含义 |
|---|---|---|
| `verified` | 54 | 有完整闭环证据 |
| `blocked` | 25 | 前置缺失，零副作用 |
| `failed` | 17 | 已执行且断言失败 |
| `tested` | 10 | 证据链未闭合 |
| **`no_evidence`** | **32** | **从未在该证据契约下执行过** |
| 合计 | 138 | |

**32 个 `no_evidence` 恰好就是 2026-09-17 新增的 32 个 ID**（17 个缺口项 + 15 个产品面项）。106 个原有 ID 全部有行。

> **不得引用 `25-UNIFIED-AUDIT-LEDGER-20260824.md` §1.1 的 `verified=98 / blocked=8`**：该投影无法由目录内任何文件按上述规则复现（底稿单独为 58/31/10/7，叠加后为 54/25/17/10）。它只作历史。

**`no_evidence` 不是 `blocked`，也不是通过。** 独立 Agent 的任务就是把 32 个 `no_evidence` 收敛为四态之一，并复核 106 个原有 ID 的 `verified` 是否仍成立。

### 9.4 逐 ID 断言表

**列定义**：`断言` = 可机器判定的主请求；`DB 复读` = 必须读回的持久事实；`清理` = 结束条件。

新增 32 个 ID 的断言（本轮已可执行；未列出的 106 个原有 ID 的断言嵌在其卡片的"预期/反例"中，首次 fresh 回放时按同列提升进本表）：

| ID | 断言 | DB 复读 | 清理 |
|---|---|---|---|
| WIRING-01/02 | `GET /dam` 或 `/dam/videos` 后点 Eye 控件：要么产生抽帧请求，要么控件 disabled | — | 无对象 |
| WIRING-03 | 点"直传云端"与"下载本地"：两个动作各自产生请求或其中一方不存在 | — | 无对象 |
| WIRING-04 | 同上（成片抽屉） | — | 无对象 |
| WIRING-05 | 点 Forgot Password：`POST /api/v1/auth/forgot-password`（`app/api/auth.py:230`）或入口不存在；重置为 `:262` | — | 不改账号密码 |
| WIRING-06 | 切语言并换会话：`/settings` 复读一致，或文案明确本机范围 | — | 恢复原偏好 |
| ORPHAN-01 | `GET /api/v1/admin/{provider-authorizations,providers,capability-presets,quotas,usage,content-audit}` 逐条：可达或有书面排除 | — | 临时配额/预设 DELETE 404 |
| ORPHAN-02 | 直接调用 DAM `GET/POST /api/v1/dam/{ws}/proposals/local`、`GET/PATCH/DELETE /proposals/local/{id}`、`/proposals/local/{id}/download`（**dam-proxy 未暴露 proposals**，故当前无浏览器路径，见 §9.9） | `dam.dam_proposals` | 逐 ID DELETE 404 |
| ORPHAN-03 | `POST /api/v1/tts/synthesize` 可达或排除 | — | 临时音频清理 |
| ORPHAN-04 | 逐条下载端点：接线可达，或恒 503 的显式移除 | `dam.folder_download_tasks` | 任务记录 0 |
| ORPHAN-05 | `GET /publish/feishu/approvals/{approval_code}` 有结论 | — | 只读 |
| ORPHAN-06 | 三个单对象 GET 逐条有结论：`platform_accounts.py:431`、`dam_proxy.py:84`、`dam_proxy.py:159` | — | 只读 |
| ORPHAN-07 | **六个**孪生/旧端点逐条有退场或保留结论（另有 2 个未登记孪生，见 §9.9） | — | 临时生成对象 DELETE 404 |
| ORPHAN-08 | `GET /dam/{ws}/videos/{id}/review-task` 收敛或移除 | `dam.review_tasks` | 任务 DELETE 404 |
| CONSIST-01 | 同一对象在 `/dam/audits`、`/dam/scripts`、`/dam/videos` 各点一次审核：三处同结果 | `dam.review_tasks.status` | 逐 ID DELETE 404 |
| CONSIST-02 | 同一对象在三页各下载一次：端点与结果一致 | — | 本地临时文件删除 |
| DRIFT-01 | `dam_iam_client` 的 `/api/v1/dam/iam/actors` vs 实际挂载 `/api/v1/iam`：真实签名调用或判定死代码 | — | 只读（写路由仍 409） |
| DOMAIN-01 | `POST /api/v1/admin/accounts` `access=dam`+`dam_role` → 201，响应 `content_role:"none"` | `public.users` + `dam.users` + `dam.workspace_members` 三处 | DELETE 404，三处 0 |
| DOMAIN-02 | 纯 DAM 账号 `POST /auth/signin`→200；`GET /content`、`/api/v1/offers` → **403** | `auth/me.content_role='none'` | 账号 DELETE 404 |
| DOMAIN-03 | `access=content` 创建 → Content 角色成立且 `dam.users` **零行** | `dam.workspace_members` 计数=0 | DELETE 404 |
| DOMAIN-04 | `access=both` → 双侧可达，越权 403 | 两侧角色 | DELETE 404，两侧 0 |
| DOMAIN-05 | 关闭某域开关后该 Workspace 全员 403，其他域不受影响 | `workspace_domain_grants` | 恢复开关并复读 |
| DOMAIN-06 | 列表域形态 = 服务端投影 = 该角色真实访问 `/dam` | `dam.workspace_members.dam_role` | 不改黄金账号 |
| DAMTAG-01 | `PATCH /dam-proxy/media/{id}/tags` → 200，响应无 `storage_key`/预签名 URL | `dam.media_tags(source='manual', tag_option_id)` | 标签移除并复读 |
| DAMTAG-02 | 维度/选项 `POST/PATCH/DELETE /dam-proxy/tag-dimensions*` 全绿 | `dam.tag_dimensions`/`tag_options` | 逐 ID DELETE 404 |
| DAMTAG-03 | `GET /media/{id}/ai-tags` → 状态可解释；`POST /…/retry` → 终态 | `dam.media_tags(source='vision_llm')` | 临时素材 DELETE 404 |
| SELFTAG-01 | Offer 素材 Tab 触发解析 → 终态 | `assets.parse_status='done'`，`metadata_json["source"]` **不含**标签键 | Asset DELETE 404 |
| HANDOFF-01 | 真实打开 handoff 会话并复读 | — | 关闭会话，无平台 TaskRun |
| MCPTOOL-01 | 用 scoped token `tools/list` → 清单与服务端注册一致；撤销后 401 | — | token DELETE 204 |
| MCPTOOL-02 | 真实读工具返回本 Workspace 数据；跨 Workspace 拒绝 | 与库内事实比对 | token DELETE 204 |
| FEISHU-01 | 合法 token `POST /api/v1/feishu-bot/{commands,events}` → 真实结果；非法 token 拒绝 | 无隐藏审批写入 | 临时记录清理 |
| DAMREAL-01 | `video-real-e2e.spec.ts`：policy 200 → MinIO POST 2xx → confirm 2xx → review 2xx → download 2xx；重复引用同一 Asset | `dam.upload_tasks`、`dam.review_tasks`、`assets` 去重 | 成片/任务/引用/DRAFT 逐 ID DELETE 404 |

**断言书写规则**：主请求必须带 method + path + 期望状态码；`DB 复读` 必须写表名与字段；`清理` 必须写明 DELETE 状态 + 复读 404 或 DB=0。任何一格无法判定，该 ID 只能记 `tested`。

### 9.5 依赖序与分组

**可并行组**（组与组之间无依赖，可同时执行）：C1 身份/域授权、C2 外壳、C4 商品/品牌/知识、C9 发布/回流、C10 边界面、C12 缺口项。

**串行链**（前置必须先完成）：

| 序 | 链 | 前置 |
|---|---|---|
| 1 | `DOMAIN-01` → `DOMAIN-02` → `DOMAIN-03/04/06` → `DOMAIN-05` | DOMAIN-02 用 DOMAIN-01 创建的账号；DOMAIN-05 需要切换 Workspace 域开关后再复读 |
| 2 | `DAMTAG-02`（维度/选项）→ `DAMTAG-01`（打标） | 打标需要维度选项存在 |
| 3 | `DOMAIN-01` → `ADMIN-01/02` | 账号列表的域形态列依赖域授权能力 |
| 4 | `CONSIST-01` | 需要 pending_review 的 script 与 finished_video 各一条 |
| 5 | `DAMREAL-01` | 必须**最后**执行：需要前端镜像重建 + `[B-DAM]` 解除 + `dam-integration-status` 为 `real` |

**外部前置阻塞**（前置缺失时记 `blocked` 并在 JSONL 写 owner + 解除条件，不得制造业务成功）：

- Provider 依赖：C5 全部、`AI-SCENE-01`、`STUDIO-02~04`、`SIM-02`、`DAMTAG-03`、`SELFTAG-01`
- `[B-DAM]` 依赖：C7 real 分支、C8 全部、`DAMREAL-01`、`UI-01`、`A11Y-01`、`CAP-GATE-04`
- 平台账号/外发依赖：`SET-06/07/08/09`、`HANDOFF-01`、`PUBLISH-02/03/05/07`、`FEISHU-01`
- 邮件 sink 依赖：`WIRING-05`、`SHELL-03`

### 9.6 危险动作清单

**全局红线**（任何 ID 都不得违反）：禁止真实平台登录/外发/发布、禁止 DAM 审批产生外部副作用、禁止创建 remote ID、禁止合成 remote ID 或 `completed` 状态、禁止修改黄金账号与黄金数据、禁止把失败重试成成功。

**逐 ID 外部风险标注**——下列 ID 触碰外部系统，执行前必须确认"不产生外部副作用"这一条仍成立：

| ID | 外部触点 | 允许的动作 | 禁止的动作 |
|---|---|---|---|
| `SET-06`、`FEISHU-01` | 飞书 | 读配置、用合法/非法 token 探针 | 真实发消息、创建审批流 |
| `SET-07` | 发布渠道 | 建/删 `acceptance-` 渠道、check | 触发真实发布 |
| `SET-08`、`SET-09` | 平台账号 | 只读 readiness/投影 | 自助登录、新建平台 TaskRun |
| `HANDOFF-01` | 平台浏览器会话 | 打开并复读会话状态 | 凭据落盘、创建平台草稿 |
| `PUBLISH-02/03` | 发布中心 | 只读阻断态复读 | 提交真实发布 |
| `PUBLISH-05` | 平台草稿 | 仅对已有合法 disposable job 记确认 | 合成 remote ID、新建草稿 |
| `PUBLISH-06` | 手工累计指标 | 写 `acceptance-` 指标 | 创建 TaskRun |
| `PUBLISH-07`、`DAMREAL-01` | 平台外发 | 在 `[B-DAM]` 未解除时**只记 blocked** | 真实发送 |
| `BOUND-04` | 已停用自动化 API | 只读探针，期待稳定 410/disabled | 创建 TaskRun |
| `WIRING-05`、`SHELL-03` | 邮件/反馈 sink | 只读 status | 投递真实邮件 |
| `A11Y-01`、`UI-01`、`CAP-GATE-04` | DAM real-only 控件 | 只读边界 | 在 compat 下伪造 real 成功 |

### 9.7 回写契约

**run-id 生成**：`acceptance-<scope>-<yyyymmddHHMMSS>`，其中 `<scope>` 用链路或分组名（如 `acceptance-domain-20260917143012`）。同一 run 内所有行共用该 `run_id`。

**写入位置**：`artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl`，**只追加**，不覆盖、不删除历史行。这是唯一机器证据源（本文件不另立第二个）。

**每行必填字段**（18 项，缺任一字段的记录不得作为验收结论）：

```json
{
  "schema_version": "<沿用现有值>",
  "record_kind": "<沿用现有值>",
  "matrix_id": "<本文件第 5 节的 ID>",
  "state": "verified|failed|blocked|tested",
  "run_id": "acceptance-<scope>-<yyyymmddHHMMSS>",
  "route": "/实际路由",
  "role": "<9.2 的身份之一>",
  "workspace": "<source|clone|acceptance-*>",
  "action": "<本次执行的单个业务操作>",
  "expected": "<断言表 9.4 的期望>",
  "actual": "<真实观测>",
  "http": "METHOD /path -> status（入口固定 3005）",
  "trace": "<trace 路径或安全 trace id>",
  "evidence_path": "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
  "refresh_readback": "<刷新后复读结果>",
  "owner": "<9.x 卡片里的责任 owner>",
  "failure_reason": "<仅 failed/blocked 填写；verified 必须为空>",
  "cleanup": "<DELETE 状态 + GET 404 / DB=0 / read-only zero-side-effect>"
}
```

**产物命名与存放**：

| 产物 | 路径 |
|---|---|
| Playwright trace | `frontend/test-results/<用例名>/trace.zip` |
| 截图 | `output/playwright/<run-id>-<matrix_id>-<desktop\|narrow>.png` |
| 基线快照 | `artifacts/browser-replay/20260824-canonical/baseline-snapshot.json` |
| 本轮汇总 | 追加进本文件第 8 节，或另开 `acceptance-run-<run-id>.md` |

**收口要求**：一个 ID 只有在 `state` 收口为 `verified`/`failed`/`blocked`（不是 `tested`）、`cleanup` 已执行且复读成立、`failure_reason` 与 `state` 自洽时，才算完成。整轮结束时必须报告：四态计数、`no_evidence` 剩余数（相对 9.3 的 32）、以及所有 `acceptance-` 数据的清理复读结果。

### 9.8 与本文档其他章节的关系

- **新增功能/修正后如何增补本矩阵**：按第 7 节的三处同步规则，在 4.2 索引、5.x 卡片、6 附录同时加 ID；跑一次 `python scripts/acceptance-baseline.py` 让新 ID 以 `no_evidence` 出现；再按 9.4 补断言行；最后按 9.7 执行并回写。
- **删除/退场功能如何收口**：不删除卡片，改为在卡片与 4.1 链路表同时标注"退场"并给出退场证据 ID；分母不缩减，避免历史结论失锚。
- **全平台审计验收的完成判据**：138 项全部非 `no_evidence`、`verified` 覆盖所有非外部阻塞项、`failed` 为 0 或每条有 owner 与根因、且 9.6 的外部红线全程未破。

### 9.9 独立审计发现（2026-09-17，只读）

来源：对 Content/DAM 后端、前端调用图、测试与文档做的一次独立只读审计。下列条目是**矩阵自身的缺口**，必须在把它们交给执行 Agent 之前收敛。

**A. 违反 D8 的 ID —— 有卡片但无浏览器路径（12 项）**

D8 要求"产品册的每条 ID 都必须能用浏览器真实点击复现"。以下 ID 当前做不到：

| ID | 无路径的原因 |
|---|---|
| `ORPHAN-01` | `app/api/admin.py` 的治理面（provider-authorizations/providers/capability-presets/quotas/usage/content-audit）**无任何前端调用方**；`frontend/src/lib/api/admin.ts` 只有 `/admin/accounts` |
| `ORPHAN-02` | DAM `proposals.py` 六个端点无调用方；`dam_proxy` 未暴露 proposals |
| `ORPHAN-03` | `POST /api/v1/tts/synthesize` 无前端调用方 |
| `ORPHAN-04` | 文件夹/批量/脚本/方案下载端点无页面触发器 |
| `ORPHAN-05` | 单条飞书审批 GET 无前端调用方（只有列表） |
| `ORPHAN-06` | 三个单对象 GET 无详情页调用方 |
| `ORPHAN-07` | 孪生/旧端点按定义是后端专有 |
| `ORPHAN-08` | `GET /dam/{ws}/videos/{id}/review-task` 无调用方 |
| `DRIFT-01` | 纯静态路径比对，且被比对的 `/api/v1/dam/iam/actors` **根本没有挂载** |
| **`DOMAIN-05`** | **前置"关闭某 Workspace 的域开关"既无路由也无 UI** —— `WorkspaceService.set_domain_grant()`（`app/application/workspace_service.py:30-48`）是**死代码**，`app/api/workspaces.py` 无对应端点 |
| `MCPTOOL-01/02` | Settings 的 MCP Tab 能签发/撤销 token，但没有"枚举工具"的可点击界面 |
| `FEISHU-01` | `/settings` 只能**读**飞书状态，无法发起合法/非法 token 的回调探针 |

**处置建议**：`ORPHAN-01~08` 与 `DRIFT-01` 保留为"缺口项"（它们本身就要求裁定"接线 or 移除"），但**不得**按 D8 记入"产品面浏览器可点击"统计；`DOMAIN-05` 必须新增路由 + UI 或改写卡片；`MCPTOOL-01/02`、`FEISHU-01` 标为"协议探针项"，与 D8 的产品面分母分开。

**B. 未登记的孤儿能力（矩阵遗漏，2 项）**

| 能力 | 位置 | 说明 |
|---|---|---|
| `POST /api/v1/apps/script-writer/generate-multi/stream` | `app/api/ai.py:910` | 与已登记的 `generate/stream` 共用同一 handler 的第三个挂载点，无任何调用方；`ORPHAN-07` 未覆盖 |
| `WorkspaceService.set_domain_grant()` | `app/application/workspace_service.py:30-48` | **死代码**：只有 `upsert_domain_grant` 被调用，且仅来自 `create()`；这是 `DOMAIN-05` 无法执行的根因 |

**C. 未登记的孪生端点（`ORPHAN-07` 漏列，2 项）**

| 孪生对 | 位置 | 两者都被调用 |
|---|---|---|
| `POST /apps/kb-qa/ask` ↔ `/apps/kb-qa/ask/stream` | `app/api/apps.py:267` / `:278` | 是（`frontend/src/lib/api/apps.ts:250`、`:257`） |
| `POST /ai/infer-offer-knowledge` ↔ `/ai/infer-offer-knowledge-stream` | `app/api/ai.py:204` / `:242` | 是（`frontend/src/lib/api/offers.ts:224`、`:233`） |

这两对是"前后端都在用"的同义双路径，属于**设计冗余**而非孤儿，需裁定收敛方向。

**D. 重复实现（去重清单）**

| # | 重复 | 证据 | 建议 |
|---|---|---|---|
| D-1 | `ai.py:891-894` 用叠装饰器把 1 个 handler 挂到 **4 条路径**（`/apps/script-writer`、`/apps/script-writer/generate`、`/ai/script-writer`、`/ai/script-writer/generate`） | `app/api/ai.py:891-894`、`app/api/apps.py:38`、`ai.py:51` | 合并为一条规范路径 |
| D-2 | 同一个"脚本生成"动作有**两套 SSE 实现、两个 service、两个 DTO** | `apps.py:449` + `ScriptWriterService` vs `ai.py:910` + `ScriptService` | 合并 |
| D-3 | 410 独杆端点 | `PUT /publish/jobs/{id}/metrics`（`publish.py:789`）、`POST /publish/jobs/{id}/dam-review`（`:692`） | 删除 |
| D-4 | DAM 脚本投影被服务两次 | `GET /publish/jobs`（`publish.py:427`）vs `GET /publishing-jobs`（`:837`）；单条 `:657` vs `:907` | 合并 |
| D-5 | 审核通过三实现 | `dam/audits/page.tsx:150` vs `dam/scripts/page.tsx:88` vs `dam/videos/page.tsx:160` | 合并（= `CONSIST-01`） |
| D-6 | 下载分流三实现 | `dam/audits/page.tsx:137` vs `dam/videos/page.tsx:122` vs `dam/page.tsx:355` | 合并（= `CONSIST-02`） |
| D-7 | 抽帧"不可用"弹窗与"直传云端"按钮各两份 | `dam/page.tsx:1037-1094`+`:1161-1169` / `:1024-1030` vs `dam/videos/page.tsx:487-537`+`:320-326` / `:471-480` | 合并（= `WIRING-01~04`） |
| D-8 | 根目录 `DAM 侧实现使用说明.md` 是 `docs/Content/22-DAM域对接契约清单.md` 的**逐行子集**（章节 1:1 对齐，后者多 §0/§1/§2.1/§7.1.1/§14） | 两文件 §2~§13 标题一一对应 | 合并到 `22-…`，根目录副本删除（且它已因 D3 过期） |
| D-9 | 同一断言同时存在于静态 `.test.mjs` 与浏览器 `.spec.ts` | `settings-oransim-runtime-routing`、`content-surface-clarity`、`assistant-pi-memory`、`admin-domain-access`/`golden-seed-multitenant`、`dam-real-facts`/`dam-wiring-realism` 五对 | 保留一对（静态做快速前置，浏览器做终局证据） |

**E. 分母与 D8 不自洽**

`§7` 的 138 分母包含 `ENV-01`、`DCI-OPS-01`、`DCI-REAL-00`、`BROWSER-02`、`BOUND-04` 等**运维/环境探针项**，而 D8 规定运维项"单列、不得混入产品验收统计"。需在 §7 把分母拆成"产品面 N 项 + 运维面 M 项"。

**F. 未纳入任何链路的 ID（14 项）**

`BROWSER-01-FIREFOX`、`BROWSER-02`、`BROWSER-03`、`WORK-01`、`WORK-02`、`WORK-05`、`WORK-06`、`CAP-GATE-03`、`CAP-GATE-04`、`DCI-COMPAT-01`、`DCI-OPS-01`、`DCI-REAL-00`、`ENV-01` 在 §5 有卡片但未出现在 §4.1 任何链路的"覆盖验收 ID"列，因此没有任何链路裁决能聚合它们。需补入对应链路。

**G. 已修复的入口不一致（2026-09-17 本轮）**

12 个 `frontend/tests/*.spec.ts` 的 `ACCEPTANCE_BASE_URL` 默认值原指向已退场的 `18081`，与 D9 冲突，已全部改为 `http://127.0.0.1:3005`；`frontend/tests/playwright.uncovered.config.ts` 的 baseURL 同样修正。修正后全量静态套件 **216/216 通过**。（`content-closure-static.test.mjs` 中仍断言历史 playbook 记录 `18081`，那是历史记录而非当前口径，保留。）

### 9.10 阻塞项逐项分析与分类（2026-09-19 实测）

「本轮可清除」= 当前环境已具备前置，执行 Agent 应直接跑并期望 `verified`；「本期不实现」= 缺用户授权或产品决策，**移出产品分母**，不占用验收轮次。

| # | 阻塞项 | 内容 | 实测证据 | 分类 | 处置 |
|---|---|---|---|---|---|
| 1 | `[B-DAM]` | 曾要求 DAM 交付 strict OpenAPI、可访问 provider/base URL、D/C 双向实现与可清理测试租户 | 运行中 content-api：`DAM_INTEGRATION_MODE=real`、`DAM_CONTRACT_PROBE_VERIFIED=true`、`DAM_API_BASE_URL=http://dam-api:8002`；dam-api health 200、36 paths；MinIO/S3 可用；`.content-worker-readiness.json` 当日新鲜 | **✅ 本轮可清除** | 直接执行 C7/C8 与 `DAMREAL-01`；这是本轮最大的解锁项 |
| 2 | `[B-ID-DATA]` | 曾要求两个真实 Workspace/Actor binding 的离线 ETL | D5 已把运行时路径改为同步直写；seed verify 报 2 Workspaces / 7 users、6 条 DAM 投影、`dam_pending=0` | **🚫 废弃**（被 D5 取代） | 从分母移除，保留为历史 |
| 3 | `[B-SECRET]` | 曾要求双域注入不同的 current/previous key | 两侧 `DAM_HMAC_*` 与 `DAM_SERVICE_HMAC_*` 的 current+previous 均已设置且互不相同；`STORAGE_BACKEND=s3` | **✅ 本地可清除**；生产 secret-store 注入归运维表 | 本地按已验证处理；生产轮换演练移出本期 |
| 4 | `[B-OBS]` | 目标监控栈、owner、通知渠道、阈值 | 环境中无监控栈；Content 只提供结构化脱敏事件 | **🚫 本期不实现** | 移入运维表；不阻断任何产品 ID |
| 5 | `[B-DAM-UI]` | DAM 前端 9 个 lint error | 后续复核已为 `0 errors` | **✅ 已清除** | 无需动作 |
| 6 | Provider（AI 场景） | C5 全部 + `AI-SCENE-01`、`STUDIO-02~04`、`SIM-02`、`DAMTAG-03`、`SELFTAG-01` | `golden-secrets/providers.env` 的 text/image provider/key/base_url/model 全部非空；seed verify 报 text/image/vision ready。**2026-09-20 补充实测**：`oransim` 已进根 compose 且 `healthy`（D29）、`/docs` 返回 200；`prediction_snapshots` 中 `lightgbm_persona_accuracy` 有 **1 条 `status=completed` 且 `persona_source=llm`** 的真实快照（非 `mock-fallback`）；`lightgbm_fast` 6 条 | **✅ 本轮可清除**（前置已实证具备） | 直接执行 `STUDIO-02~04`、`SIM-02`；**不得**再以"Provider 不稳定/未形成稳定终态"为由记 `blocked`——该措辞无当轮证据，真实重跑后通过记 `verified`、失败登记为产品缺陷 |
| 7 | 平台账号与外发 | `SET-06/07/08/09`、`PUBLISH-02/03/05/07`、`FEISHU-01`、`HANDOFF-01` | 历史记录"3 unverified、1 expired"，无合法 verified 账号；§9.6 全局禁止真实外发 | **🚫 本期不实现** | 标记"需用户授权并提供可清理平台前置"，移出产品分母；只保留只读 readiness 可验部分 |
| 8 | 邮件/反馈 sink | `SHELL-03`、`WIRING-05` | 无不会投递真实外部邮箱的 sink | **🚫 本期不实现**（`SHELL-03` 只读 status 部分可验） | 移出分母；`WIRING-05` 只验"入口可移除"分支 |
| 9 | 前端镜像重建 | 曾阻塞 `DAMREAL-01` 的浏览器文件上传 | frontend 镜像 **2026-09-18 15:26**，`.next` 为 09-18 07:22，晚于 worktree 相关改动 | **✅ 已清除** | `DAMREAL-01` 现在可跑；素材 `artifacts/video-acceptance/golden-seed-e2e.mp4` 已存在 |
| 10 | 发布门禁 10.9/10.10 | real-mode canary、compatibility removal、生产签署 | 用户此前明确排除 | **🚫 本期不实现** | 保持排除 |

**新增（本轮引入，2026-09-19 已修复）——跨域镜像不一致**

| 项 | 事实 | 影响 | 状态 |
|---|---|---|---|
| `media.tags_changed` 单边升级 | 运行中 content-api 已含 D3 改动（`/openapi.json` 无 `DamLifecycleSourceTag`），但 dam-api 镜像曾为 2026-09-14 22:15，仍在发送 `data={"source_tags_snapshot": ...}` | Content 的 `DamLifecycleData` 是 `extra="forbid"` → DAM 标签变更事件**首次投递即 422** → 永久 4xx → 进 `dead_letter` | **✅ 已修复**：`docker compose build dam-api && up -d`，新镜像 `6deeecfae323`（2026-09-19T01:50:51Z）。容器内实测 `grep -c source_tags_snapshot /app/routers/media.py` = **0**、`grep -c _lifecycle_source_tags` = **0**，dam-api healthy。两侧现在一致 |

**镜像漂移总表（执行 Agent 必须在 9.1 健康门槛外额外确认）**：

| 服务 | 镜像构建时间 | 相关工作树编辑 | 结论 |
|---|---|---|---|
| content-api | 2026-09-18 17:02 | `dam_integration.py` 09-18 10:38 | 镜像晚于编辑，**已含改动**（已用 `/openapi.json` 证实） |
| dam-api | **2026-09-19 09:50**（已重建） | `routers/media.py` 09-18 10:39 | **✅ 无漂移**（已用容器内 grep 证实） |
| dam-worker / dam-folder-worker | 2026-09-14 | 无相关改动 | 事件 payload 由 dam-api 写入，worker 只投递，**无功能漂移** |
| frontend | 2026-09-18 15:26 | 仅 `tests/*.spec.ts`（不进镜像） | 无产品漂移 |
| **content-api** | **2026-09-20 05:01** | `scripts/golden_seed.py` 09-20 **14:39**、`app/scripts/demo_seed.py` 09-20 **14:40** | ⚠️ **漂移未收敛**（见下） |

> 规则：**镜像漂移未收敛前，任何浏览器证据只代表旧构建。** 执行 Agent 在 9.1 通过后必须先跑本节漂移表；若再次出现漂移（工作树编辑时间晚于镜像构建时间），必须先重建对应服务再开始 Phase 1。

**⚠️ `content-api` 当前漂移的实测后果与两个坑（2026-09-20 记录）**

`content-api` 镜像停在 **05:01**，而工作树里的 `golden_seed.py`（14:39）与 `demo_seed.py`（14:40）都晚于它。因为**本仓的容器不 bind-mount 源码**，只靠 `docker compose cp` 临时同步，于是有两个反复咬人的后果：

1. **容器内的门槛判据是旧的。** 镜像里的 `golden_seed.py` 仍带着**已被废止**的"非 `system` TaskRun 必须为 0"判据，故 `docker compose exec -T content-api python -m app.scripts.golden_seed verify` 直接报 `不得保留历史 TaskRun` —— 这与任何产品改动无关（该门槛只读、不写任务表）。当前工作树的判据已改为**引用完整性 + 终态**（见 §9.1 的判据说明）。
   - **临时验证**（只读，不动镜像）：
     ```powershell
     docker compose run --rm --no-deps -v "$PWD/apps/api/content/scripts:/app/scripts:ro" content-api python -m app.scripts.golden_seed verify
     ```
     （`app/scripts/golden_seed.py` 是 12 行 shim，`from scripts.golden_seed import *`，所以要挂的是真实实现那份。）
2. **`docker compose cp` 的修改会在容器重建时全部丢失。** 本轮就发生过一次：为让 `content-api` 拿到新的 `PI_RUNTIME_URL` 而 `up -d`（重建）后，先前 `cp` 进去的门槛修正**被镜像里的旧版覆盖**，门槛又变回失败。**凡有 `up -d`/重建，之前的 `cp` 一律重做。**

**收口要求**：§9.1 门槛要作为"可用判据"而不是"偶发失败"存在，必须 `docker compose build content-api` 一次把两份 seed 文件烧进镜像。**未重建前，不得用 `cp` 后的结果对外声称门槛通过** —— 那只在当次容器实例内成立。重建须在并行子 agent 的在途编辑落定后进行，否则会把半成品一并烧进镜像。

### 9.11 问题登记（供其他 Agent 跨 worktree 并行修复）

按 D11，执行 Agent **只取证、只修测试/fixture/环境类缺陷**，产品缺陷一律登记；修复由其他 Agent 在各自 worktree 并行完成，再由独立 Agent 复验。

**登记文件**：`artifacts/browser-replay/issues/open-issues.jsonl`（append-only；不存在时由第一个执行 Agent 创建空文件）。

**每行字段**：

```json
{
  "issue_id": "ISSUE-<yyyymmdd>-<序号>",
  "matrix_id": "<验收 ID>",
  "state": "open|fixing|fixed|verified|wontfix",
  "severity": "CRITICAL|HIGH|MEDIUM|LOW",
  "class": "product|test|environment|external",
  "observed": "<真实观测到的事实，含 HTTP/DB/页面文案>",
  "expected": "<§9.4 或卡片中的期望>",
  "root_cause": "<根因；定位到 file:line>",
  "minimal_fix": "<最小修复建议，不夹带重构>",
  "files": ["<涉及的 file:path>"],
  "owner": "<责任 owner>",
  "detected_by_run": "acceptance-<scope>-<yyyymmddHHMMSS>",
  "fix_worktree": "<修复所在 worktree 或 revision，未修时为空>",
  "verified_by": "<复验 run_id；未复验时为空>",
  "notes": ""
}
```

**并行协作规则**：

1. 执行 Agent 写 `state=open` + `class`。`class != product` 的项可由本 Agent 直接修，修完置 `fixed` 并填 `fix_worktree`。
2. `class=product` 的项**不得**由执行 Agent 修改产品代码；由修复 Agent 在另一个 worktree 领取，把 `state` 改为 `fixing`，完成后再置 `fixed`（填 `fix_worktree`）。
3. 修复完成后，**必须由未参与修复的独立 Agent** 重跑该 `matrix_id`，把结果追加进 `runs-20260825.jsonl`，并把本行置 `verified`、填 `verified_by`。
4. 同一 `issue_id` 只追加一行状态变更，不原地改写历史行（如需改状态，追加新行并在 `notes` 写 `supersedes: <issue_id>@<run>`）。
5. 判定为外部阻塞或本期不实现的项，置 `wontfix` 并在 `notes` 写明 §9.10 的分类与 owner；**不得**因为跑不通就置 `wontfix`。

**阶段门禁**：Phase ① 允许 `open`/`fixing` 并存；进入 Phase ② 前，Phase ① 的所有 `failed` 必须已收敛为 `fixed` 或 `wontfix`；进入 Phase ③ 前，Phase ② 同上。




### 9.11b 逐项 triage（2026-09-20，36 项：blocked 28 / tested 5 / failed 3）

本节是**处置口径的唯一来源**。每条都在运行中的容器/DB 上复核过；凡与旧证据行冲突处，以本节为准。**旧证据行里写死的理由不得再作为当轮判据**（这正是 §9.3 与 design.md 决策 13 反复记录的故障模式）。

> **重要提醒**：旧证据行的 `failure_reason` 是**当场快照**，不是产品定义。本轮复核发现其中 **13 条的理由已变为假**——数据/能力都已具备。执行 Agent **不得**照抄旧理由记 `blocked`。

> **⚠️ 进行中状态（2026-09-20，会话中断于 Docker Desktop 停机）**：A 类探针改造已部分落地——`no-evidence-first-acceptance.spec.ts` 的两轮运行（`acceptance-noev-1789896056639` 与 `...214910`）把矩阵从 `verified 102 / failed 2 / tested 6 / blocked 28` 推至 **`verified 107 / failed 9 / tested 6 / blocked 16`**。`blocked` 的下降是真实改善，但**新增的 7 项 `failed` 中至少 2 项已查实为探针缺陷而非产品缺陷**（见下），其余待 Docker 恢复后按协议重取证。**在换轮清理前，不得把这 9 项 `failed` 当作产品缺陷登记。**

| 新 `failed` | 查证结论 | 登记 |
|---|---|---|
| `WIRING-03`、`WIRING-04` | **旧判定已过期（非当前缺陷）**：该 failed 来自修复**前**的 spec 版本。旧探针的文案检查作用于整页文本，命中 `dam/page.tsx:771` 的**说明性副标题**（"…支持大文件直传云端…"）而非控件。**已修**：文案检查收窄到抽屉作用域（spec:296 `div.fixed.inset-0`，对应 `dam/page.tsx:1063` 的遮罩），并改为点击抽屉自身按钮。**时序证据**：spec mtime **17:25** > 该 run 完成 **17:24** | `ISSUE-20260920-059`（已置 `fixed`，待重跑确认） |

> **判据纪律（本轮新增，务必遵守）**：判定 `failed` 前必须比对**判定产生时刻**与**修复落地时刻**。本轮 `WIRING-03/04` 的 failed 只比修复早一分钟，若直接采信就会把一个**已被修掉的旧结论**登记成新缺陷。这与决策 14（"不得作猜测性归因"）是同一条纪律的另一面：**不得采信时点不明的结论**。

> **🚧 环境阻塞（2026-09-20 20:05）**：**Docker Desktop 已停机**（`npipe:////./pipe/dockerDesktopLinuxEngine` 不可达），`docker compose`/Postgres/MinIO/浏览器取证**全部不可用**。因此：
> - 在途的代码修改**可以继续写**（spec、seeder 均在容器外编辑），但**一律无法执行验证**；
> - 本节上表所有"待重跑确认"的项**在 Docker 恢复前不得改判**；
> - 恢复后**第一件事**是重跑 §9.1 门槛（注意 `content-api` 需先 `build`，见 §9.10 漂移表：镜像停在 05:01，而 `golden_seed.py`/`demo_seed.py` 已改到 14:40，仅靠 `cp` 同步的修正在容器重建时会丢），再依次跑 A 类探针与 B 类种子补齐。
| `MCPTOOL-01` | **探针缺协议握手**：直接 POST `tools/list`，无 `initialize`、无 `MCP-Protocol-Version` 头。**决定性佐证**：3005 与直连 8001 返回**同一个 400**，排除 rewrite；服务端确有 9 个 `@mcp.tool()`。**进一步查明**：不带会话的 `initialize` 本身即被传输层以 400 拒绝——400 的来源是协议要求，不是能力缺失。已实现握手（initialize → 取 `Mcp-Session-Id` → 带会话调 `tools/list`），握手失败则记 `blocked` 而非 `failed` | `ISSUE-20260920-058`（已修，**从未执行过**，待重跑） |
| `DAMTAG-01/03`、`CONSIST-02`、`DAMREAL-01` | **未执行却记 failed（确认为探针缺陷）**：`actual` 自述前置已具备，却未执行卡片操作仍落 `failed`。已改为真实操作（`DAMTAG-01` 真 `PATCH /media/{id}/tags` + DB 复读 + 原标签集还原；`DAMTAG-03` 点重试并轮询到终态；`CONSIST-02` 对每类资源两次解析下载端点；`CONSIST-01` 走三个审核面）。`DAMREAL-01` 改记 `blocked`：其链条会创建真实 DAM 审批对象，本轮规则禁止该 spec 写入，属**刻意的边界裁决**而非缺陷 | 已修，**待重跑** |
| `CONSIST-01` | 前置确缺（`finished_videos` pending_review=0），B 类种子补齐在途 | tasks 6d.3 |

**子 agent 自查发现的两处产品事实错误（我已从源码独立复核）**：探针草稿曾用 `dam.media_tags.media_id`，实际列名是 **`media_file_id`**（迁移 `001_initial_dam_schema.py:199` 的 `ix_media_tags_media_file_id` 证实）；抽屉 Tab 名实际为 **`基本属性`/`关联的拍摄脚本`/`AI 智能打标`**（`dam/page.tsx:1100-1102`），非其最初猜写的简写。**两处都曾静默产出错误的探针**——这正是"猜测性归因"在取证层的翻版。

**⚠️ `ENV-02` 的方法论坑（只验证了一半，务必重取）**：该探针最初用 `page.request`，它**共享浏览器的已认证 cookie jar**，因此"未鉴权访问"实测拿到 200，首轮据此误判 `failed`。改用无 cookie 的 `playwrightRequest.newContext` 后在第二轮通过，**但该修改落地于该轮末尾，只有一次绿色读数**。教训：**断言"未鉴权"必须在真正无凭据的上下文中取样**，`page.request` 不是这样的上下文。

**E 组标签探针与 MCP 握手是全新代码，一次都没执行过**，重跑时预期需调选择器。这些"已写未验"项在 Docker 恢复前**一律不得改判为 `verified`**。

#### 2026-09-21 用户裁决（本轮收口口径，8 项）

以下为收口阶段的处置授权，**逐条覆盖此前任何相反的措辞**：

| # | 议题 | 裁决 | 处置 |
|---|---|---|---|
| 1 | `SELFTAG-01` 的「Offer 上」前置 | **采用产品语义**：DAM 软引用是 **workspace 级素材库**行为（`asset_service.py:223` 硬编码；发布中心文案"已加入现有素材库"），**不为一张卡片新增 Offer 级能力** | 改卡片前置与点击路径为 workspace 级 + 发布中心入口；修探针取错 workspace 的缺陷；**不动产品代码**。见 `ISSUE-20260920-060` |
| 2 | `FEISHU-01`/`HANDOFF-01`/`PUBLISH-07` | **本轮仍排除**，维持 `wontfix`（需外部凭据且涉真实外发，§9.6 禁止） | 保持 `class=external`，写明解除条件与 owner |
| 3 | `DAMREAL-01` | **真跑** `video-real-e2e.spec.ts`（policy→MinIO POST→confirm→review→download 全链 + 精确清理） | 派 Agent 执行；通过记 verified |
| 4 | `BROWSER-01-FIREFOX`/`A11Y-01` | **维持 D4**：本轮仅 Chromium | 继续登记 `wontfix` |
| 5 | `SIM-02`/`STUDIO-02/03/04` | **真跑**，按实际结果定性 | 前置已具备（oransim healthy、`persona_source=llm` 真实快照）；通过记 verified，失败登记为真实缺陷；**禁用"Provider 不稳定"这类无证据理由** |
| 6 | `tested` 6 项（`ADMIN-01`、`ASSIST-05`、`DOMAIN-03/05/06`、`SHELL-02`） | **6 项全复验**（D11：修复者不得自证） | 由未参与修复的 clean-context Agent 只凭卡片重跑，写入新行并填 `verified_by` |
| 7 | `UI-01`/`CAP-GATE-04` | **重跑并改真实断言** | 容器现为 `DAM_INTEGRATION_MODE=real`；断言 real 下 `media_reference_enabled=true`；若仍 compat 则登记为真实缺陷 |
| 8 | `DAMTAG-01`/`DAMTAG-03` | **先重跑验证探针修复** | 两处根因均已在探针（`ISSUE-20260920-062/063`）；通过转 verified，仍失败按实际证据定性 |

> **成功判据（用户明确）**：本轮结束时，26 项非 verified 的 `blocked`/`failed`/`tested` **全部真实运行过**，举证文档**真实反映平台能力**，且平台各项能力**确实可用**——不是把状态刷绿，而是每项都有当轮可复现的证据链。

#### ⚠️ 关键结构性发现：只有 3 个 spec 会写台账行（2026-09-21 实测）

**`grep -rln 'record_kind\|runs-20260825' frontend/tests/*.spec.ts` 只返回 3 个文件**：

| 会写台账行的 spec | 覆盖的 ID |
|---|---|
| `no-evidence-first-acceptance.spec.ts` | `NO_EVIDENCE_IDS`（26 项） |
| `canonical-ledger-redrive.spec.ts` | `REDRIVE_IDS`（6 项） |
| `canonical-real-rerun-20260824.spec.ts` | `TESTED_IDS` + `FAILED_IDS` |

**其余全部 spec 只写 `output/playwright/*.json` 旁证，不产生任何台账行。** 这包括 `video-real-e2e.spec.ts`、`admin-account-lifecycle-dam-role.spec.ts`、`domain-grant-fail-closed.spec.ts`、`shell-workspace-switch-scoping.spec.ts`、`ai-provider-surface-acceptance.spec.ts`、`publish-manual-loop-acceptance.spec.ts`、各 `workshop-*` spec。

**由此得出两条硬约束，否则"重跑"是无效动作**：

1. **跑一个不写台账行的 spec，矩阵不会移动。** 这类 ID 必须**同时**产出 §3 模板的台账行（可从该 spec 的真实输出转写，但观测值必须是当轮实测的）。属此类的有：`ADMIN-01`、`DOMAIN-03`、`DOMAIN-05`、`DOMAIN-06`、`SHELL-02`、`DAMREAL-01`（其驱动 `video-real-e2e.spec.ts` 不写行）、`CAP-GATE-04`（**无 spec**）。
2. **`DOMAIN-01/02/04` 连驱动都不存在。** 产出它们那行的 run `acceptance-domain-20260919003930` 在本仓**没有任何对应 spec**（`grep` 全树只命中两个 JSONL/snapshot 工件；`reset-worktrees/feat-submit-adapters` 亦无）。因此"重跑"对这三项不可用——**必须新写 spec**。同类的还有 `STUDIO-02/03/04`、`SIM-02`、`A11Y-01`、`PUBLISH-07`。

**另有两处 spec 内在缺陷（已登记）**：

- **`BROWSER-01-FIREFOX` 的 firefox 分支从未实现**：`canonical-real-rerun-20260824.spec.ts:879` 的守卫是 `if (id === "BROWSER-01-FIREFOX" && browserName !== "firefox")`，**没有 `else`**。故 `--project=firefox` 时守卫为假，执行会**穿过**后续所有分支落到通用 `uiReadback`（`:996-1000`），把一次泛化的 Content 页读取记成 `BROWSER-01-FIREFOX`——卡片声明的"Firefox fresh-cookie login and protected-page refresh"在任何地方都未实现。
- **`FEISHU-01` 的断言可被 503 假通过**：探针判据是 `bad.status() >= 400`，而 token 未配置时该路由返回 **503**（`api/feishu_bot.py:51-56`）。若只看状态码，环境缺配会被判成"非法 token 被拒绝"。**须断言 401 而非 `>=400`**，或先确认 token 已配置。
- **`HANDOFF-01` 的探针请求本身会被 422 拦下**：探针裸 `GET /platform-accounts/browser-handoff/open`，而路由声明 `token: str = Query(..., min_length=1)`（`platform_accounts.py:196-200`），FastAPI 在进 handler 前即 422。故它恒停 `blocked`——须带 token 请求或改判据。

**结果概览**：`blocked` 28 / `tested` 5 / `failed` 3 →

| 类别 | 项数 | 处置 |
|---|---|---|
| **A. 前置已具备，改为真实探针重跑** | 13 | 改 spec 写死理由为当场探针后 Chromium 重跑 |
| **B. 数据缺口，扩 demo_seed 补齐** | 2 | `CONSIST-01`（缺 `pending_review` 成片）、`SELFTAG-01`（缺 DAM 软引用素材） |
| **C. 真实缺陷（复查后仅 1 项为产品）** | 4 | `ASSIST-05` 部署缺口（`pi-runtime` 未进根 compose）、`CONCUR-01`/`STUDIO-05` 验收 spec 缺陷、`BRAND-05` 产品缺陷。修复 + 另派 Agent 独立复验（D11） |
| **D. 外部/范围排除（§9.10）** | 5 | 维持 `wontfix`（见 §9.12 表） |
| **E. 产品处置（移除/书面归属）** | 2 | `ORPHAN-03` 移除路由；`ORPHAN-05` 写书面归属 |
| **F. 自证问题** | 5 | `tested` 由 clean-context 子 Agent 独立复跑（D11/§9.11 禁自证） |

#### A 类：前置已具备（13 项）——旧理由已为假

| ID | 旧理由（**已过期，勿引用**） | 复核后事实 | 重跑前提注记 |
|---|---|---|---|
| `WIRING-01`、`WIRING-03` | "DAM 列表无可用对象，控件未渲染" | `media_files`=**42**；根层 0 条是因为 `/dam` 默认**文件夹视图**且 42 条全在 4 个子文件夹内 | 须先切**网格视图**或进入子文件夹 |
| `WIRING-02`、`WIRING-04` | "DAM 列表无可用对象" | `finished_videos`=**3**，全部 `approved`+`available`；`/dam/videos` 不走文件夹视图 | 直接可跑 |
| `DAMTAG-01` | "`dam.media_files=0`, `tag_dimensions=0`" | `media_files`=**42**、`tag_dimensions`=**10**、`tag_options`=**40** | 直接可跑 |
| `DAMTAG-03` | "`dam.media_files=0`" | 同上；视觉能力 `providers.vision`=**true** | 直接可跑 |
| `SELFTAG-01` | "Offer 无 DAM 引用素材（`dam.media_files=0`）" | `media_files`=42 **但** `public.assets.source_domain` 全为 `NULL`——**真实缺口是 Content 侧没有软引用 Asset**，不是 DAM 无素材 | 见 **B 类**：扩种子补 |
| `CONSIST-02` | "缺可下载 media 与 finished_video（`dam.media_files=0`）" | 两者均具备（42 / 3） | 直接可跑 |
| `CONSIST-01` | "缺 `pending_review` 的 script 与 finished_video 各一条（`review_tasks=0`）" | `review_tasks`=**20**；`scripts` 有 **2** 条 `pending_review`，但 `finished_videos` **0** 条 `pending_review`（3 条全 `approved`） | 见 **B 类**：仅差 1 条 pending 成片 |
| `MCPTOOL-01`、`MCPTOOL-02` | "同源入口 3005 未暴露 `/mcp`（404）" | **已修**（区域 C3）：3005 `POST /mcp` → **401**（与 8001 一致） | 需先建 scoped token 再验工具清单 |
| `DOMAIN-01`、`DOMAIN-02`、`DOMAIN-04` | "DELETE 只软停用，清理腿不可达" | **已修**：`admin_service.deactivate_account` 现为**硬删除**（`db.delete(user)` + `remove_dam_projection`） | 清理腿现可达；须复核 DELETE 200 → GET 404。**另**：`DOMAIN-02` 的渲染层不对称已按 `ISSUE-20260921-068` 修复（纯 DAM 身份访问 `/admin/users` 现渲染与 `/content` 相同的拒绝面板）——见下方「`DOMAIN-02` 渲染层门禁收口」 |
| `UI-01` | "`mode=compat`；`media_reference_enabled=false`" | 容器实测 `DAM_INTEGRATION_MODE=**real**`、`DAM_CONTRACT_PROBE_VERIFIED=true` | **`CAP-GATE-04` 一并重跑**（同源前置） |

> **为什么不能只删掉旧理由**：这 13 项的旧 `blocked` 是**验收规格的事实性错误**，不是产品状态。改判据时必须让探针**当场取数**（`SELECT count(*)` / 真实 HTTP），否则下一次数据变化会再次产生同样的假 `blocked`。违反此点即复现 design.md 决策 13 的故障模式。

#### `DOMAIN-02` 渲染层门禁收口（2026-09-21，`ISSUE-20260921-068`）

`DOMAIN-02` 的卡片判据（三条 Content 业务 API 精确 403）在修复前后都成立，**本条不改变 `DOMAIN-02` 的 `verified` 判定**。收口的是同轮观测到的**渲染不对称**：纯 DAM 身份访问 `/admin/users` 时，页面照常挂载列表 SWR 并渲染自身控制台外壳（「账号与 Workspace 管理」标题、筛选框、空表格、「账号管理数据读取失败」错误条），而其背后每条 admin API 都已 403。

| 项 | 内容 |
|---|---|
| 驱动 | `frontend/tests/domain-access-acceptance.spec.ts`（`DOMAIN-01/02/04` 既有主驱动；本轮把渲染层门禁断言并入其中）。初判"本仓无驱动"是错的——另写的 `domain-02-admin-users-refusal.spec.ts` 不写台账行、**无法移动矩阵**，故其独有覆盖并入主驱动后已删除 |
| 复现命令 | `pwsh -NoProfile -Command "& ./scripts/golden-acceptance.ps1 -TestFile domain-access-acceptance.spec.ts -Project chromium"` |
| 修复前 | run `acceptance-domain02render-1789973776894`：`/admin/users` `settled=console-chrome`、`renderedConsoleChrome=true`；同轮 `/content`、`/content/offers` 均为 `settled=refused`。数据侧 `offers/admin_accounts/workspaces` 全 `403`，`/api/v1/dam-proxy/media` `200` |
| 修复后 | run `acceptance-domain02render-1789974424547`：`/admin/users` `settled=refused`、`readFailureBannerPresent=false`，刷新后仍 `refusesContentRole=true`；`super_admin` 无回归——标题可见、`治理` Tab 可见、`GET /api/v1/admin/accounts -> 200`（8 行）、表格 8 行；清理腿 `DELETE -> 200`、列表 `absent=true`、`public.users`/`dam.users`/`dam.workspace_members` 三表均 **0** |
| 改动 | `admin/users/page.tsx` 增补与 `content-admin-layout-client.tsx` 同形的 `content_access_enabled` 门禁；拒绝面板抽为单组件 `frontend/src/components/content-domain-refusal.tsx`（两处共享，无新文案）；**未改后端**（API 本就 403） |
| 状态 | `fixed`。**D11 已满足**：修复者自跑为临时证据，独立复跑由未参与修复者执行——run `acceptance-domain-1789981986276`（driver `domain-access-acceptance.spec.ts`，2026-09-21T09:13:23）行内 `refusal_parity={"refused":["/content","/content/offers","/admin/users"],"failed_open":[]}`、`read_failure_banner_routes=[]`、`刷新 /admin/users -> 200（拒绝面板复读=true）` |
| 非本条缺陷 | `admin-account-lifecycle-dam-role.spec.ts` 现仍失败，根因是其自带的探针缺陷（断言 DOM 出现原始代码 `DAM 角色：dam_admin`，而 `damRoleLabel` 只渲染中文「素材库管理员」），已登记 `ISSUE-20260921-066`（`class=test`）。该失败先于本次修复存在，与本条改动无关 |

#### B 类：数据缺口（2 项）——扩 `demo_seed`

| ID | 缺口 | 补法 |
|---|---|---|
| `CONSIST-01` | 需**同时**存在 `pending_review` 的 script 与 finished_video 各一条；现 script 有 2 条、成片有 0 条 | 复用既有 `_seed_dam_finished_videos()` 与 `_dam_store_object`，经真实上传链**多铸一条停留在 `pending_review`** 的成片（不走审批）。幂等键沿用 `uuid5`（D22） |
| `SELFTAG-01` | 需 Offer 上有 `source_domain='dam'` 的软引用 Asset；现 `source_domain` 全 `NULL` | 复用既有软引用链（`asset_service.py` 的 `source_domain='dam'` + `source_resource_id` 路径）创建 Content Asset 指向既有 DAM 素材。**不得**直写 `metadata_json` 造标签 |

> 两项都必须在**既有 `demo_seed` 幂等框架内**补齐，不得新建第二套种子（D14/D19/D22/D30）。

#### C 类：真实缺陷（4 项）——**2026-09-20 逐个复查后重新定性，仅 1 项为产品缺陷**

> **重大更正**：初版把 4 项都归为"真实产品缺陷"，**其中 3 项定性错误**。逐项查代码后：`ASSIST-05` 是**部署缺口**（服务未进 compose），`CONCUR-01` 与 `STUDIO-05` 是**验收 spec 自身的缺陷**。原登记的 `ISSUE-20260920-047/048` 的根因猜测**不被证据支持**，均已更正（见下）。

| ID | 分类 | 根因（已查证到代码/配置行） | owner |
|---|---|---|---|
| `ASSIST-05` | **environment（部署缺口）** | assistant 走独立 Node sidecar：`assistant_service.py:334` → `pi_runtime_client.py:40` 的 `client.stream("POST", f"{settings.PI_RUNTIME_URL}/internal/turn/stream")`。`PI_RUNTIME_URL` **无任何 env 源设置**，取 `config.py:88` 的默认 `http://pi-runtime:8787`，而该服务**不在根 `docker-compose.yml`**（实测 `grep -c pi-runtime docker-compose.yml` = **0**），DNS 解析失败（`gaierror -5`），`ConnectError` 被 `assistant_service.py:383-392` 捕获后 yield `_sse("error", …)`，`_safe_action_error` 返回类名 → SSE 体恰为 `{"message":"ConnectError"}`。**与"工具未注册/Provider 未返回"无关**：同一轮 content-api 日志有 `POST https://api.deepseek.com/chat/completions 200 OK`，Provider 本身可达 | Content 部署 owner |
| `CONCUR-01` | **test（探针时序）** | 停止控件**确实存在**：`content/assistant/page.tsx:579-583` 在 `streaming` 为真时渲染「停止生成」（部署产物已含）。spec `content-uncovered-browser-closure.spec.ts:1049` 用 `dblclick()` 后 `waitForTimeout(3000)` **单次采样** `.count()`；既不自动等待，采样点又落在流**已结束之后**（trace 实测该流仅持续 1172.9ms），此时 composer 已回到「发送」。同卡另一探针（`:214-216`）断言 `toBeVisible({timeout:20_000})` 且**通过**，佐证控件真实存在。**注**：该卡在 `ASSIST-05` 修好前仍难通过——流 1.2s 即进 error 终态，断言"流进行中存在停止控件"本身是竞态 | Assistant 验收 owner |
| `STUDIO-05` | **test（文件名过期）** | `canonical-real-rerun-20260824.spec.ts:69` 的 `specs["STUDIO-05"].file` 指向 `workshop-studio-right-codes-evidence.json`，而本仓真实生产者是 `workshop-studio-image-provider-acceptance.spec.ts:9`，写的是 `workshop-studio-image-provider-evidence.json`（**该文件已存在**，2026-09-20 09:17）。旧名来自本仓**已不存在**的 `workshop-studio-right-codes-acceptance.spec.ts`，只残留在另一 worktree。产品侧也**已无** `right_codes_image` adapter（`adapters/image/` 下只有 async/gpt/google/chanjing）。→ `fs.existsSync` 失败并 `throw`，故"操作失败"与产品无关。**附加**：卡片文案 `:1181`/`:2656` 仍写"Right Codes"，同步更正。**→ 2026-09-21 收口**：除上述文件名问题外，另有一条**真实环境缺陷**——`content-worker`(uid 10001) 对命名卷 `reset-unified_content-uploads` 挂载点 `/app/uploads` 不可写（`ISSUE-20260921-069`，已由一次性 root 服务 `content-storage-init` 修复）。复跑后 `STUDIO-05` 为 `verified` 真实成功终态：`POST /api/v1/image-jobs/brief -> 201`、job `status=completed`、`generated_asset_id` 且 `GET /api/v1/assets/{id} -> 200`、`POST refine -> 201`、`DELETE 204 -> GET 404`（行 `acceptance-image-provider-1789975452719`） | Image/验收 owner |
| `BRAND-05` | product | phase 2 `brandValidSucceeded` 合法文件分支未生成个人声音报告。已登记 `ISSUE-20260920-050`（根因**尚未定位到代码**） | Brand/Provider owner |

**`STUDIO-05` 的两条门禁缺陷（真实产品/部署缺陷，与本卡定性并列）**：① `ISSUE-20260920-049`：`image-jobs/brief` 图片已生成、已计费、审计写 `completed`，HTTP 却稳定 500（同事务 `PendingRollbackError`）；② `ISSUE-20260920-051`：`/uploads/*` 经 3005 不可达。**②已由区域 C2 修复**（`/uploads` 同源 rewrite）。

**`pi-runtime` 缺口的定性与先例**：该服务**有现成定义**（`docker/content/docker-compose.yml:138-157`，`PI_MCP_URL` 默认 `http://api:8000/mcp`），且**D29 已有同类先例**——用户当时裁决"把 `oransim` 服务加进根 `docker-compose.yml`"，本轮已生效（`oransim` 容器 `healthy`）。故本项按**同类部署收口**处理：把 `pi-runtime` 加进根 compose（并给 `content-api` 显式 `PI_RUNTIME_URL` + `depends_on`），**不是**外部阻塞。

> **D11 硬约束**：修复者**不得自证**。每项修完后由另一个 Agent 独立复跑并填 `verified_by`。
>
> **教训（并入 §9.3 的真实性原则）**：本轮 4 项"产品缺陷"里有 3 项是**验收侧**或**部署侧**问题。登记根因时把"尚未定位"写成猜测性归因（"工具未注册/Provider 未返回可用终态"）会让后续轮次沿着错误方向排查——与 §9.11b 开头"旧理由不得再作为判据"是同一条纪律。

#### D 类：外部/范围排除（5 项）

`FEISHU-01`、`HANDOFF-01`、`PUBLISH-07`（平台账号/外发未授权）、`BROWSER-01-FIREFOX`（D4 延期）、`A11Y-01`（需三浏览器键盘 harness）。按 §9.10 登记 `wontfix`、`class=external`，移出产品分母。

#### E 类：产品处置（2 项）

| ID | 处置 | 依据 |
|---|---|---|
| `ORPHAN-03` | **移除** `/api/v1/tts/synthesize` 路由（保留底层函数） | 零前端调用方；已有 `voice-suggestion-jobs` 孪生链真实接线。按"只有一种实现"原则，非产品面 |
| `ORPHAN-05` | **保留路由 + 书面归属** | `/publish/feishu/approvals` 与 `/{code}` 是飞书审批**回调与审计的内部读面**，非产品 UI 面。在 `docs/Content/07-API契约.md` 登记归属与 owner |

#### F 类：自证问题（5 项 `tested`）

`ADMIN-01`、`DOMAIN-03`、`DOMAIN-05`、`DOMAIN-06`、`SHELL-02` 的证据行状态为 `tested`，且 `notes` 明写"修复者自跑证据，待独立 Agent 复验"。按 **D11/§9.11**，须由**未参与修复**的 clean-context Agent 只凭卡片与汇报模板重跑；**不得**告知其本轮修复历史与既有结论（否则复验失去独立性）。若它的结论与主 Agent 不同，**以其为准**。

#### 已定位的验收基础设施缺陷（执行 Agent 必须一并修）

除逐项 triage 外，复核还发现三类会让结论失真的机制性缺陷，**不修则后续轮次仍会产出假 `blocked`/假 `failed`**：

| 缺陷 | 位置 | 后果 |
|---|---|---|
| **硬编码数据事实** | `no-evidence-first-acceptance.spec.ts:481-490` 的 6 行字面量（`dam.media_files=0` 等） | 数据变化后理由永久为假，而卡片照旧记 `blocked`。文件内**已有** `dbScalar` helper（`:543-544` 在用），只是没用在这里 |
| **静默兜底** | 同文件 `:708-712` 把未映射 ID 记为 `blocked "本轮未覆盖"` | **缺探针会伪装成合法 blocked**，与 `:716` 的"每 ID 恰好一行"断言配合，使遗漏不可能被发现。须改为大声失败 |
| **跨 spec 产物依赖** | `canonical-real-rerun-20260824.spec.ts:69` 的 `providerEvidenceObservation()`：文件不存在即 `throw new Error("provider evidence missing")` | **"前置 spec 未跑"被记为"产品操作失败"**，直接造成 `STUDIO-05` 的假 `failed`（`ISSUE-20260920-055`）。须区分两种终态 |
| **选择器不匹配** | 同文件 `:154` 的 `tbody tr, [data-media-id], article` | `/dam` 是 `FileCard` 网格而非 `<table>`，且无 `data-media-id`，故**恒匹配 0 元素** → 恒走 `blocked` 分支 |
| **单次采样竞态** | `content-uncovered-browser-closure.spec.ts:1049` 的 `waitForTimeout(3000)` + `.count()` | 不自动等待；采样点可落在流结束之后，把**已正确渲染**的控件记为缺失（`CONCUR-01`） |

**判据**：以上任一项未修，则该类 ID 无论重跑多少次都不产生有效证据。

#### 取证纪律（对全部 36 项生效）

1. **探针必须当场取数**：`SELECT count(*)`、真实 HTTP、DB 复读。**禁止**照抄旧证据行的 `failure_reason`。
2. **登录限流**：`apps/api/content/app/libs/rate_limit.py` 为 5 次/60 秒/IP。**429 一律按环境问题处理**，不得记为产品失败。
3. **入口只有 3005**（D9）：不得经 8001 或 18081 取证后当同源结论。
4. **清理腿必须走到**：DELETE → GET 404 → DB 复读 0，三步齐全才算 `verified`。
5. **`/dam` 取证先确认视图**：默认文件夹视图且演示素材全在子文件夹内（根层 0 条）。

### 9.12 收敛登记（2026-09-20，change: close-content-unwired-surface-gaps）

2026-09-19 的 `acceptance-noev-1789819201880` 首次为 26 个 `no_evidence` ID 取证后，**138 项矩阵已无 `no_evidence`**（全部收敛到四态之一）。非通过项的处置如下。

**change 汇总**：`close-content-unwired-surface-gaps`（`openspec validate --strict` 通过）。分两区：**收敛**（无新增能力）与**新增**（需同步跨域合同）。

| 组 | ID | 处置 | 依据 |
|---|---|---|---|
| **C 收敛：无调用方路由移除** | `ORPHAN-02`、`ORPHAN-07`、`ORPHAN-08` | 移除路由 | 逐条调用方扫描确认零引用；`ORPHAN-02` 的 `dam_proposals` 表 0 行。**实测复核**：`/api/v1/proposals`、`/api/v1/dam/{ws}/proposals/local`、`/api/v1/dam/{ws}/videos/{id}/review-task` 均返 `404`，五条 `/apps`、`/ai` 旧路由同样 `404`，`content-forms` / `campaign-types` 的 application 层函数保留 |
| **C 收敛：死代码删除** | `DRIFT-01` | 删除 `dam_iam_client` | 零 import 方、零测试；D5 后 `auth_service` 改同步直写 |
| **C 接线：治理面** | `ORPHAN-01` | 6 端点全接（读+写）+ 服务端脱敏 + 补 `workspace_id` 过滤 + 中文标签 | 6 端点均已 `require_global_admin_user`（workspace_admin 实测 403） |
| **C 接线：单对象孪生** | `ORPHAN-06` | **已接线**（补录 task §4b + delta spec 后由子 agent E 实施） | 三个单对象端点各有真实调用点：`dam/page.tsx` 素材抽屉 → `damService.getMedia`、未完成上传的续传/重试 → `damService.getUploadTask`、`publish` 页配置草稿账号详情 → `publishApi.getPlatformAccount`；成片详情复用**既有但此前零调用方**的 `damService.getVideoDetail`。**注**：初版 `tasks.md` 与 4 份 delta spec 均无本项条目却已在 `§9.12` 登记为"已收敛"，属**登记与事实不符**（`ISSUE-20260920-045`），已补 spec 后再实施。验收判据同步改为「路由已挂载 **且** 源码调用方齐全」 |
| **B 新增：下载链** | `ORPHAN-04` | 文件夹走异步（删 503 阈值分支）+ dam-proxy 暴露 + 批量走前端串行 | `dam-folder-worker` 经验证为真实链路；批量端点是无条件 503 的刻意占位 |
| **B 新增：视频预览** | `WIRING-01`、`WIRING-02` | Eye 控件改接 **D-05/D-08 短期访问链路**（`resolveDamDownloadUrl` → 原生 `<video>` 播放），移除硬编码"不可用"弹窗 | **修正**：初版判断"改接后端已返回的 `video_url`"**有误**。`videos._to_response` 的 `video_url` 只被 `PATCH /videos/{id}` 使用；列表/详情的 `_contract_video_response` 按合同白名单**不含**该字段，素材侧 `preview_url` 同样被 `test_boundary_contracts.py:65` 显式断言排除，故前端**完全不可达**。详见 `ISSUE-20260920-040` |
| **A 收敛：控件** | `WIRING-05`、`WIRING-06` | 移除 `href="#"` 死链；语言偏好标注"仅本机" | 后端 forgot-password 因邮件 sink 未授权返 503（§9.10 第 8 行） |

**关键澄清（避免后续误判）**：

- **AI 视觉打标不受抽帧能力影响**。`ai_vision_client._visual_input` 用 `open_file_stream` 拉原始文件后自调 `ffmpeg -frames:v 1` 抽帧转 base64，与 `get_video_snapshot_url`（恒 `None` 的未实现占位）是两条独立链路。`get_video_snapshot_url` 保持未实现，**不再作为阻塞项**。
- **`content-forms` / `campaign-types` 的 HTTP 路由移除后，application 层函数必须保留**。`app/adapters/prompt_builder.py:754-763` 与 MCP `get_app_config("asset_tagging")` 直接 import 这两个函数，移除会造成 MCP 工具面断裂。
- **`batch-download-link` 的 503 是刻意防御性占位**（代码注释明写"不创建伪任务/URL"），不是缺陷。保持不动且不在 UI 暴露。
- **文件夹下载的阈值逻辑原本是反的**：只有 >2GB 走异步，小文件夹直接 503。已改为任意尺寸走异步。

**外部前置项（§9.10 移出产品分母，登记为 `wontfix`）**：**2026-09-20 复核后由 13 项缩至 5 项**——其中 5 项前置已实证具备（应改为重跑），2 项改为产品处置，1 项（`UI-01`）前置已消失。

| 类别 | ID | owner | 解除条件 | 2026-09-20 复核 |
|---|---|---|---|---|
| ~~Provider 未终态~~ | ~~`SIM-02`、`STUDIO-02/03/04`~~ | Content Provider owner | — | **✅ 前置已具备，改为重跑**：`oransim` 已进根 compose 且 `healthy`、`/docs` 200；`prediction_snapshots` 存在 `persona_source=llm` 的**真实** persona 快照（非 `mock-fallback`）。原措辞"Provider 不稳定/未形成稳定终态"**无当轮证据**，不得再引 |
| ~~Provider 未终态~~ | ~~`ORPHAN-03`~~ | Content media provider owner | — | **改为移除**：`/tts/synthesize` 零前端调用方，且已有 `voice-suggestion-jobs` 孪生链（`brands.ts` 真实接线）。按"只有一种实现"移除路由、保留底层函数 |
| 平台账号/外发未授权 | `FEISHU-01`、`HANDOFF-01`、`PUBLISH-07` | Publishing / Feishu / Platform account owner | 用户授权并提供可清理平台前置 | 维持。`FEISHU_BOT_VERIFICATION_TOKEN` 实测未配置 |
| ~~平台账号/外发未授权~~ | ~~`ORPHAN-05`~~ | Publishing/Feishu owner | — | **改为书面归属**：`/publish/feishu/approvals` 列表与单条查询是审计/回调内部读面，非产品 UI 面；在 `docs/Content/07-API契约.md` 登记归属与 owner，路由保留 |
| D4 延期 | `BROWSER-01-FIREFOX` | Content acceptance owner | 需要时按 D4 重开覆盖轮次 | 维持。D4 已定本轮仅 Chromium（`runner project is chromium`） |
| real-only 边界 | `A11Y-01`、`CAP-GATE-04` | DAM video / UI owner | 进入 real 模式且具备真实对象存储链 | **部分解除**：容器实测 `DAM_INTEGRATION_MODE=real`、`DAM_CONTRACT_PROBE_VERIFIED=true`，故"进入 real 模式"已满足。`A11Y-01` 另需三浏览器键盘 harness（按上表 D4 归 wontfix）；`CAP-GATE-04` 的 `media_reference_enabled` 在 real+ready 时为 `true`，可重跑 |
| ~~real-only 边界~~ | ~~`UI-01`~~ | — | — | **✅ 前置已消失，改为重跑**：原证据 `mode=compat` 系**过期**——容器现为 `DAM_INTEGRATION_MODE=real`。`publish.py` 在 `mode=='real'` 且 binding 可解析时返回 `media_reference_enabled=true` |

**取证类重跑（非代码改动）**：A 组 6 项（非规范 schema 的重跑行曾覆盖底稿 `verified`）、B 组 5 项（依赖 `output/playwright/*-evidence.json`，由兄弟 spec 生成）、`DOMAIN-01/02/04`（原阻塞根因"DELETE 只软停用"已随 `ISSUE-20260919-001` 修复）、`SET-04`（`uiReadback` 首屏时序）、E 组 10 项。

> **E 组前提更正（2026-09-20）**：DAM 种子**已执行**（`media_files`=42 等，见 §0.2.2 达成度审计），原措辞「待 DAM seed 数据补齐」已过期。**D32 完成后 `finished_videos`=0 这一前置也已消失**——E 组 10 项的 `blocked` 前提**已全部解除**：原受 `finished_videos`=0 约束的 3 项（`CONSIST-01/02`、`DAMREAL-01`）与其余 7 项一样，其 `blocked` 均系验收 spec 写死了过期理由，须改为真实探针后重跑（区域 D2）。

**本 change 影响面的实跑结果（2026-09-20 终版，run `acceptance-noev-1789867402663`）**：Chromium 经 `scripts/golden-acceptance.ps1` 真实点击，26 项为 **`verified` 10 / `blocked` 16 / `failed` 0**。

- `verified`：`WIRING-05`、`WIRING-06`、`ORPHAN-01`、`ORPHAN-02`、`ORPHAN-04`、`ORPHAN-06`、`ORPHAN-07`、`ORPHAN-08`、`DRIFT-01`、`DAMTAG-02`。
- `failed`：**0 项**。`ORPHAN-06` 已由子 agent E 接线（`getMedia` / `getUploadTask` / `getPlatformAccount` 三个真实调用点），判据同步改为「路由已挂载 **且** 源码调用方齐全」，不再以「后端存在」充当能力。
- `blocked` 16 项：全部为 §9.10 类外部前置（DAM seed 数据为空、Provider/Feishu 未配置、`/mcp` 未纳入同源 rewrite、平台账号未授权）。

**同轮跑通的其余 spec（为 A/B 组重跑供证）**：

| spec | 结果 | 说明 |
|---|---|---|
| `content-uncovered-browser-closure.spec.ts` | 7 passed / 2 skipped | 覆盖 `BROWSER-01`、`PAGING-01`、`RBAC-01`、`HIST-01`、`MOBILE-02`、`CONCUR-01` |
| `canonical-real-rerun-20260824.spec.ts` | 1 passed | 生成 `ASSIST-02`/`ASSIST-05`/`CONCUR-01`/`KNOW-04`/`STUDIO-05`/`SET-04` 行 |
| Content 后端 | **554 passed, 8 skipped** | 需先补 `apps/api/content/requirements-test.txt`（见 `ISSUE-20260920-044` 同类环境缺陷） |
| DAM 后端 | **67 passed, 2 skipped** | `apps/api-dam/requirements-test.txt` |
| 前端静态 | **216 pass / 0 fail** | `node --test frontend/tests/*.test.mjs` |
| `tsc --noEmit` | exit 0 | |

**本轮修正的三处取证缺陷**（首验与一次重跑均因探针写错而误判为 `failed`）：

| ID | 误判原因 | 修正后的真实证据 |
|---|---|---|
| `ORPHAN-01` | 读 `/admin/users` 首屏文案即判"无入口"；治理分区的 6 个标签只在点击「治理」Tab 后存在，首屏只有 Tab 本身 | 点击后分区标签缺失=`[]`（全部可见），6 端点全 `200`，审计 `output_summary` 实测 `["[已脱敏]","[已脱敏]",…]` |
| `WIRING-06` | 读 `/settings` 默认 Tab；「仅本机偏好」声明在语言 Tab 内 | 进入语言 Tab 后读到原文；`GET /api/v1/settings/preferences -> 404`，"无服务端持久化"与文案一致 |
| `DRIFT-01` | 把 `/api/v1/iam/actors/{id}` 当作 Content 代理可转发路径；Content `dam-proxy` 只转发 `/api/v1/dam-proxy/*`，经 3005 探测必然 404 | 直连 DAM `8002`：旧路径 `/api/v1/dam/iam/actors/{id} -> 404`（从未挂载），真实挂载 `/api/v1/iam/actors/{id} -> 401 SERVICE_SIGNATURE_REQUIRED`（路由存活、HMAC 门禁生效） |

`ORPHAN-04` 的分类判据也已收紧：`batch-download-link` 在 Content 代理**根本没有注册**，请求会落到 `/media/{media_id}` 因 UUID 解析失败返 `422`——首验把这个 `422` 当成了"端点存在"。现改为断言响应体含 `uuid_parsing`，以 `422`+`uuid_parsing` 或 `404` 作为"未暴露"的判据。

**本轮由重跑暴露的真实产品缺陷（均已登记，非本 change 修复范围）**：

| 缺陷 | 影响 | 证据 |
|---|---|---|
| **分页排序非全序**（`ISSUE-20260920-052`，已 fixed） | 同一 `?page=2` URL 每次返回不同行。4 处 OFFSET/LIMIT 查询只按 `created_at` 排序，批量写入的行时间戳并列，Postgres 可任意返回。已补 `id` tiebreaker | 对固定数据集连发 6 次相同请求：前 5 次返回 `...-c-000`(id `30bd93f0`)，第 6 次返回 `...-c-002`(id `041e6d09`) —— 行确实不同。修复后 6/6 一致，`PAGING-01` 转 passed |
| **`POST /api/v1/image-jobs/brief` 稳定 500**（`ISSUE-20260920-049`） | 图片已生成、已计费、审计记录已写 `completed`，用户却收到 500。实测 2 次独立复现 | DB：`image_generation_jobs.status='completed'`、`image_url` 非空、`usage_events.status='completed'`。帧链：`create_brief(api/image_generation.py:214)` → `finalize_usage_event(quota_service.py:157 db.flush())` 抛 `PendingRollbackError` |
| **`/uploads/*` 在同源入口 404**（`ISSUE-20260920-051`） | 生成物以相对路径 `/uploads/...` 下发，但 `next.config.ts` 只 rewrite `/api/*` 与 `/health/*`。同一 URL：`8001` = 200，`3005` = 404，前端 `<img src>` 必然加载失败 | `image_service.py` 6 处、`video_service.py` 2 处下发该路径。旧架构 nginx 把 `/` 整体 proxy 到 app 故不可见；unified compose 拆成两服务后暴露 |
| **`ASSIST-05` assistant 流只回 error**（`ISSUE-20260920-047`） | SSE 无工具调用、无终态答案，`tool_message_count=0`、`answer_grounded_in_unique_fact=false` | run `acceptance-ai-surfaces-1789814696293`；`CONCUR-01`（`ISSUE-20260920-048`）疑同源 |

**问题登记**：`artifacts/browser-replay/issues/open-issues.jsonl` 现 **55 行**（`fixed` 31 / `open` 19 / `wontfix` 5）。按 D11/§9.11，所有 `fixed` 项的 `verified_by` 仍为空，须由未参与修复的独立 Agent 复跑后才能置 `verified`。

**2026-09-20 登记口径修正**：`wontfix` 由 13 项**缩至 5 项**（`A11Y-01`、`BROWSER-01-FIREFOX`、`FEISHU-01`、`HANDOFF-01`、`PUBLISH-07`）。另 8 项（`SIM-02`、`STUDIO-02/03/04`、`UI-01`、`CAP-GATE-04`、`ORPHAN-03`、`ORPHAN-05`）**由 `wontfix` 改回 `open`** —— 它们的前置已实证具备（Provider 链真实可用、`DAM_INTEGRATION_MODE=real`），或本身属产品面收敛问题而非外部阻塞。**同时更正两条根因误判**：`ISSUE-20260920-047`（`ASSIST-05`）由 `product` 改 `environment`，`ISSUE-20260920-048`（`CONCUR-01`）由 `product` 改 `test`；并新增 `055`（跨 spec 产物缺失被记为产品失败）与 `056`（`pi-runtime` 未进根 compose）。

余下 9 项 `open` 全部为**本轮新发现**，不属本 change（收敛未接线端点）范围：

| issue | 矩阵项 | 类别 | 摘要 |
|---|---|---|---|
| `ISSUE-20260920-047` | `ASSIST-05` | product | assistant SSE 只回 error，无工具调用与终态答案 |
| `ISSUE-20260920-049` | `STUDIO-05` | product | `POST /image-jobs/brief` 稳定 500，但图片已生成并计费 |
| `ISSUE-20260920-051` | `STUDIO-05` | product | `/uploads/*` 在 3005 入口 404，生成物预览不可达 |
| `ISSUE-20260920-048` | `CONCUR-01` | product | assistant 流未渲染取消控件（疑与 047 同源） |
| `ISSUE-20260920-050` | `BRAND-05` | product | 合法文件分支未产出可复核的已保存建议 |
| `ISSUE-20260920-043` | `ORPHAN-01` | product | `/media-providers` 仍暴露 `credential_keys`（用户裁决接受现状并登记） |
| `ISSUE-20260919-018` | `MCPTOOL-01/02` | environment | `/mcp` 未纳入同源 rewrite（3005→404，8001→401） |
| `ISSUE-20260919-010` | `SET-04` | test | UI 复读首屏时序（该 spec 本轮已转 `verified`，待独立复核关单） |
| `ISSUE-20260920-053` | A 组 6 项 | external | §9.3 归约采信非规范 schema 旧行，覆盖了底账结论 |

**四态复算（§9.3 归约）**：`verified` 96 / `blocked` 28 / `tested` 5 / `failed` 9 / `no_evidence` **0**。其中 6 个 `failed`（`DCI-MCP-01`、`ENV-02`、`PAGING-01`、`WORK-04/05/06`）来自**非规范 schema 的旧行覆盖**（`ISSUE-20260920-053`），底账与 `replay-20260824.jsonl` 均为 `verified`，且 repo 内**无任何 spec 覆盖这 6 项**，需按 §6.1 补 spec 后重新取证。

**本 change 未覆盖、需后续裁决的一项**：`MCPTOOL-01/02` 记 `blocked` 而非 `failed` —— 同源验收入口 `3005` 的 `POST /mcp` 返回 `404`（`frontend/next.config.ts` 的 rewrite 只覆盖 `/api/:path*`），而 API 直连 `8001/mcp` 带 token 返回 `401`，证明服务端存在且鉴权生效。按 `MCPTOOL-01` 卡片的 blocked 分支（「`/mcp` 未在同源入口暴露」）判阻塞。解除条件：把 `/mcp` 纳入同源 rewrite，或提供经 `/api` 前缀的等价入口。这是 D9 入口口径与 MCP 挂载点之间的缺口，本 change 不动。
