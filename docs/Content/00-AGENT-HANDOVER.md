# Content Agent Handover

## 2026-09-15 前端接线异常收口（W4–W16）+ 页面标题统一

- **C-03**：`content-worker` 补 `dam-api: {condition: service_started}`（启动路径无 DAM 调用，冷启动未命中由任务自身重试）。
- **C-05/M-01**：`dam.media_files.upload_task_id` ↔ `dam.upload_tasks.media_file_id` 互环外键按决策**保持不动**，约定"硬删行前先置 NULL"（应用路径是软删且已置 NULL，安全）。
- **W4–W16 共 13 项全部按"停止伪造"收口**：删除 `uploadedBy`/`thumbnail`/`shiwen` 等常量与死分支；删伪文案（"仅展示封面图"、"成片下载通道已就绪"）；`下载成片` 接通既有 `/videos/{id}/download`（media 走 `/media/{id}/download`），删除无后端路由的`下载大纲`；脚本页不再读 `metadata?.*`/`created_by`，删除恒空列与恒无效筛选；审核页不再渲染 `origin_actor_id`/不存在的快照键；设置页平台选项值改读 `executorCapabilitiesSWR.data.supported_platforms`；工作室删除 `SHIPPED_*` 静默兜底，失败时显式提示。
- **标题统一 4 字**：`/dam` 素材库→**素材中台**；`/dam/audits` 统一审核中心→**审核中心**；`/dam/scripts` 拍摄脚本、`/dam/videos` 成品视频 保持不变。
- **被异常锁死的静态断言已重写**（原断言把 `仅展示封面图` 与 `script.metadata?.*` 当成正确行为），并新增 5 组防回归断言。
- 门禁：Content 550 passed / DAM 66 passed / 前端静态 216 passed / tsc OK / openspec valid / 8-8 healthy；真实 Chromium：`dam-wiring-realism-acceptance` 1 passed（三页无错误、无伪文案）、`dam-media-tagging-acceptance` 1 passed。
- 环境注意：宿主机 8001 端口代理在重建后可能失效，恢复用 `docker compose rm -sf content-api && docker compose up -d content-api`；根因是浏览器经 `NEXT_PUBLIC_CONTENT_API_URL` 直连 API 主机（与 playbook 的同源头径不一致，已记录待定）。

## 2026-09-14 implement-media-tagging-surface-and-decouple-content-tags 收口

事实来源：`openspec/changes/implement-media-tagging-surface-and-decouple-content-tags/verification-evidence.md`。

- **Content 不再引用 DAM 标签**：删除 `_initial_dam_tags` 的拷贝路径，并移除 `metadata_json["source"]` 里的 `source_tags_snapshot`/`custom_tags_snapshot`；DAM 软引用的标签改由 Content 自己的流水线产出（`run_parse` 走 D-05 下载到临时文件后复用既有 `_auto_tag`，不落 Content 存储）。真实验收：`assets.tags_json` 为 `null`，来源元数据不含标签键。
- **DAM 标签能力浏览器全链路可达**：新增 `PATCH /dam-proxy/media/{id}/tags`、`GET/POST /media/{id}/ai-tags[/retry]`、tag-dimensions 维度/选项 CRUD；`dam` 页面接通「添加标签」真实保存、目录维护 UI、AI 打标状态与「重新打标」。Chromium 点击验收 1 passed，DB 复核 `source=manual + tag_option_id` 真实落库。
- **顺带收紧**：`PATCH /media/{id}/tags` 与 `PATCH /media/{id}` 响应改用 D-03 契约投影（不再经 `_enrich_response` 泄漏 `storage_key`/预签名 URL）。
- **测试隔离修复**：新增 `apps/api/content/tests/conftest.py`；修复前测试会绑定宿主 `DATABASE_URL`（`ship` 库），`test_wave1_security.py` 报 `users.content_enabled` 不存在，修复后 15 passed。
- **当前阻塞（需配置决策）**：`model_scene_configs.asset_tagging`（`vision_llm`）绑定到纯文本 `deepseek`，且容器无法访问 `api.deepseek.com`（`All connection attempts failed`）→ Content 对 DAM 引用的自打标**当前必然失败**（诚实失败，不伪造标签）。候选清单见 `evidence/tech-debt-candidates.md` C-01/C-02。
- **环境事件与修复**：`fix-content-tenant-authz-and-dam-event-contract` 的 outbox 探针早期 cleanup 删除了共享的 Golden DAM 投影行（`dam.workspaces/users/workspace_members`），导致 golden actor 收到 `ACTOR_NOT_AUTHORIZED`。该探针已修正为只删自有行；环境已用同一确定性公式的仅 INSERT 脚本恢复（`evidence/repair_golden_dam_projection.py`），后续验收全部通过。
- **第二轮追加（同日）**：
  - **更正**：上面的"当前阻塞（视觉 provider 配置）"是**误判**。实测 `deepseek-flash@api.deepseek.com` 可识图、容器出网正常。真实原因是 **DAM 的预签名下载 URL 固定用公网端点（`localhost:9000`）签名**，Content 在容器内服务端拉取必然 `ConnectError`。已修复：D-05 增加签名内的 `audience`（`browser` | `service`），服务端消费方取内部端点签名。
  - 同时修复：`run_parse` 覆盖 `metadata_json` **抹掉 DAM 来源身份**（导致 `assets/{id}/file` 409）→ 改为合并保留 `source`（含回归测试，已证伪）。
  - **真实复验**：Content 对 DAM 引用的自打标现为 `parse_status=done`（真实 `tags_json` + `confidence`，无错误）；既有 `assets/{id}/file` 从 409/502 恢复 **200**。
  - **模型目录移出代码**：`_BUILTIN_RECOMMENDED_MODEL_RULES` / `_STATIC_MODELS` / `_NON_CHAT_MODEL_PREFIXES` 已删除，改由 `system_settings` 的 `llm.model_recommendation_rules` / `llm.static_model_fallbacks` / `llm.non_chat_model_prefixes` 承载；未配置时代码不持有任何意见。B1 静态 TTS 目录、B2 静默回退 `gpt-4o-mini`、B4 适配器默认型号亦一并收口。
  - 门禁：Content 549 passed / DAM 66 passed / 前端 212 passed / tsc OK / 8-8 healthy。
- **未实施**：前端接线异常清单 W4–W16（`evidence/frontend-wiring-audit.md`）、迁移/配置候选 C-03/C-05、同类未改项 `setting_service._is_image_model_name` 均待逐条决策。

## 2026-09-14 fix-content-tenant-authz-and-dam-event-contract 收口

独立审计 + 修复 change 已完成真实容器验收，事实来源见 `openspec/changes/fix-content-tenant-authz-and-dam-event-contract/verification-evidence.md`：

- 本机 Docker 可正常使用：`docker compose ps` 8/8 healthy，`docker compose build`/`up -d` 成功；上一条"host Docker 被拒"的状态已被本轮覆盖。
- CRITICAL 跨 Workspace 越权写已修复：真实 Cookie 下同域 201/204 保持，跨域 POST/PATCH/DELETE 统一 403 `Resource not accessible for this account`，列表按域收敛。
- DAM `media.tags_changed` 真实服务间链路首次投递即 `delivered`（`attempt_count=1`）。
- 运行时新发现并修复 HIGH：`PATCH /media/{id}/tags` 提交后 500（`MissingGreenlet`），复验 200。
- 运行时新发现 HIGH（未实施）：Content `tests/` 缺 `conftest.py`，测试会绑定宿主 `DATABASE_URL`（`postgresql://ship@127.0.0.1:5432/ship`），`test_wave1_security.py` 因此真实报错；隔离后 15 passed。
- 运行时新发现 HIGH（未实施）：`dam` 页面"添加标签"控件无 `onClick` 且 `dam-proxy` 无标签写路由，`media.tags_changed` 目前没有浏览器侧生产者。
- Chromium 点击验收 5 流程：API key 配置 / 角色权限加载 / 导入商品 / 脚本生成 4 项全绿；企业信息生图创建路径真实通过，lineage 断言因验收规格漂移未复现（未记为通过）。

## 2026-09-14 rerun implementation status

The current worktree closes the two DAM lint errors, migrates DAM startup to lifespan, and fixes async test stream cleanup. Content OpenAPI source/snapshot is 248 paths/309 schemas and object-equal. MinIO console uses the auto-incrementing host mapping (currently 9002). Deployment replacement remains pending because the host Docker named pipe and Docker config are denied to the current process; the running DAM database is still Alembic 011. Do not claim migration 012, Golden Seed provider verification, or the real finished-video upload/confirm/review/download flow until Docker access is restored and those exact interactions are rerun.

## 2026-09-13 MinIO console port revalidation

The Compose MinIO console remains container port 9001 and now uses host port 9002 by default. `scripts/compose-auto-ports.ps1` increments the host port when occupied. The existing `trantorAgent` process occupied host 9001; after recreation the container reported `127.0.0.1:9002->9001/tcp`, health was healthy, and the console returned HTTP 200. S3 API port 9000 is unchanged.

## 2026-09-13 13.8 current-source revalidation

当前报告固定为 `docs/audits/technical-debt-audit-20260912-round2.md`；`technical-debt-audit-20260912-independent.md` 仅作历史来源。DAM 当前源码已重建并运行于 Compose：migration `011`、DAM API `36 paths/20 schemas`、Content `247 paths/306 schemas`，source/live 对象级 diff 为 0。两个 DAM worker 均以 PostgreSQL 任务事实配合 readiness heartbeat healthcheck 运行。

脚本页面已通过现有 `damService`/Content proxy 接通本地创建、审核、删除；当前 Script 模型没有持久 shooting-status 字段，拍摄状态写入列为延期子能力，禁止伪造成功。media-script 使用 `script_submission_ids`，FinishedVideo 使用 `review_status`/`availability` 和独立 download 路由。migration 011 在存在 DAM 来源关系时 downgrade 于 DDL 前确定性拒绝。outbox claim/HTTP/update 分属短事务，429/408/5xx/network retry 与永久 4xx terminal 已由既有测试覆盖。10.9/10.10 仍是延期发布门禁。

  ## 2026-09-12 独立技术债复审

当前复审报告为 `docs/audits/technical-debt-audit-20260912-round2.md`；`technical-debt-audit-20260912-independent.md` 为历史独立报告，真实证据位于 `docs/audits/evidence-20260912-independent/`。本轮继续跟踪 DAM 页面 no-op、media-script/FinishedVideo 字段与下载合同、migration 011 downgrade、outbox 事务边界、worker health、fresh OpenAPI/provider diff 和文档索引漂移。发布门禁 10.9/10.10 按用户要求排除。

### 2026-09-13 follow-up task register

主线程按以下顺序处理未验证项：先接通 DAM scripts/media/videos 真实操作并统一 DTO；再验证 migration 011 downgrade 保护；随后复核 outbox 短事务/错误分类和两个 worker health；最后在 fresh current-source runtime 可用时重做 OpenAPI/provider object diff，并修正文档索引。每项只在真实 PostgreSQL/HTTP/Compose/MinIO/Chromium 证据存在后勾选；禁止新增 client、状态库、账本、provider 耦合、mock/stub/fallback 或普通文件 hash 门禁。

### 2026-09-12 code remediation update

AUDIT-01/02/03/04 的最小代码合同已更新：D-01/upload 写入从 query-only 改为 signed body Actor（Content D-01 同时携带 canonical `actor_id` 以兼容滚动镜像）；RequestReceipt 成功请求统一提交并保存安全响应，重放与并发唯一冲突返回稳定合同错误；tag dimension/option 详情和修改统一 `contract_ok`。13.2–13.4 只有在真实 PostgreSQL/HTTP/Cookie 复核后才勾选。AUDIT-05～13 仍按独立报告逐项取证，不以旧 `[x]` 或 fixture 代替真实运行。

## 2026-09-08 binding ETL 与运行时事实

本节覆盖下文历史 manifest/hash 前置及 Redis/对象存储冲突。所有环境的 `content-dam-bindings.v1` 都是一次性 ETL，默认 dry-run，active global-admin 原子 apply；不接受 `expected_sha256`，不计算或保存 manifest hash。导入后以数据库 User/Workspace binding 与 DAM capability projection 为运行时唯一事实，不要求保留输入文件。历史 `[B-ID-DATA]` 须按当前数据库复读，不能因缺 manifest 文件或外部摘要继续阻塞。HMAC 双向密钥与对象存储 secret 继续作为服务运行时必需配置，生产密钥轮换及联合生产签署仍需真实证据。

重点反模式：以 hash 校验普通文本差异或普通种子/测试数据并设为阻塞；为非核心防护引入 Redis、重复限流状态或把网关职责下沉到 DAM。除用户明确要求外，新增或主动使用 hash/sha256 必须先询问授权，目的仅限安全、完整性、幂等；本任务已明确的 HMAC/RequestReceipt/审批快照合同继续生效。DAM 复用 PostgreSQL 事务、唯一收据、outbox 和 `folder_download_tasks`。

上传合同统一为 `upload_url + fields`。单一 S3-compatible adapter 使用 endpoint/凭据/bucket/region 配置；MinIO 是本地真实验收后端，阿里云不进入领域模型，厂商回调/媒体处理不成为业务必需能力。

## 2026-08-23 Provider 与审批职责收缩口径

本节 supersede 本文此前关于 Provider Workspace binding、Provider 审批、Workspace 模型配置、配额/成本和 Content 兼容审批的冲突表述，优先级高于历史段落。

- Content 采用过渡混合模式：短期复用现有本地 resolver、Provider adapter、Settings、scene/preset 和 contentApi，暂不猜测外部 AI 能力服务合同。
- Provider 凭证继续由全局管理员维护，但增加最小的显式 Provider–Workspace 授权关系：一个 API Key 可授权多个 Workspace，一个 Workspace 也可使用独立 Key；授权可撤销并保留 actor/reason/time 审计。
- Workspace 管理员和 content_user 不维护 Provider、凭证或技术模型；Workspace 只消费安全的 available/unavailable 状态。Workspace 场景/profile 引用仅由全局管理员写入。
- Provider 不在 Content 内建设独立人工审批；现有 is_approved 仅作兼容状态。验证并启用属于全局管理员运维操作，不形成审批单、审批人或审批历史。
- Provider 密钥立即迁移至既有 channel_secrets Fernet 封装/部署密钥边界；数据库只保留 Fernet 加密封装值、版本和脱敏状态，禁止明文，密钥不得进入 DTO、日志、浏览器、TaskRun 或证据。
- Provider 配额、价格、成本和结算由平台 AI 能力服务负责；Content 的 UsageEvent 只记录业务调用结果、幂等引用和外部 usage_ref。
- 当前 Content 不做人工内容审批。用户确认后进入“待发布”；未来 DAM/工作流系统负责人员、规则、队列与审计，Content 只保留送审、回调和状态投影接口。不得创建隐藏自审或伪造外部审批事实。
- Provider 治理不归属 content-dam-integration-adapter；DAM 仅承担未来审批/素材协作合同，当前不因 Provider 变更扩展 DAM capability。

> 2026-08-22 主审计收口以 `docs/Content/24-MAIN-AUDIT-CLOSURE-20260822.md` 为当前统一口径。历史通过仅作线索；当前 `[x]`、archive-ready、OpenAPI、PostgreSQL、Cookie、provider/binding 与浏览器签署必须按该文档重新取证。

## 2026-08-12 Assistant PI / Memory implementation continuation

现有 change `refactor-assistant-pi-runtime-memory` 已继续实施，未创建平行 Assistant/MCP/Memory 链。fresh 自动化证据：后端全量 `481 passed, 8 skipped`；Assistant/MCP 定向合同 `31 passed`；Node PI build/test/typecheck 通过（`8 passed`）；Assistant 前端静态 `4 passed`、前端 typecheck 与 26-route production build 通过；OpenSpec strict 与 `git diff --check` 通过。全前端静态集合仍有 14 个其他页面/Workspace/DAM 既有失败，因此 tasks 10.8/11.1 保持未完成，不越界修改其他 Wave owner 文件。

本轮修复了两个安全/一致性缺口：Assistant 确认/取消对嵌套 JSON 原地修改导致 action 可能停在 `pending/executing`，现改为独立 JSON 树并由“取消零 handler 调用、确认只执行一次、终态持久化”合同锁定；MCP 顶层 transport 现按请求传播并清理 trace/Principal ContextVar，且只允许 `super_admin` 显式切换目标 Workspace，`workspace_admin` 继续跨 Workspace 403。浏览器、Python、Node PI、模型网关、MCP 与共享 handler 已传播同一 W3C trace context，并只导出 allowlist 字段。

当前 worktree compose 项目为 `content_feat_submit_adapters`。`pi-runtime` 镜像已从本 worktree 构建并真实启动，健康响应为 PI `0.83.0`、`stateful=false`；API/PostgreSQL/worker/frontend/nginx 仍是旧运行容器。目标 PostgreSQL 只读复核为 Alembic `metric1_cleanup_aggregates`、`assistant_memories=12`、旧 `memory_entries=1`、`mcp_tokens=0`。按本 change 的再次确认门禁，尚未执行 `cleanup-assistant-pi-legacy`，也未重建会自动升级到 contract 的 API；因此完整 Compose、真实 Cookie、浏览器点击、真实 trace 串联和 11.8 均阻塞，不能写成 PI/Memory 已完成。解除条件：用户明确确认当前 `content_feat_submit_adapters` compose/PostgreSQL 是目标环境，并授权显式删除上述 13 条旧 Memory、重签 scoped token（当前无 token）及执行 contract migration。

## 2026-08-12 refactor-assistant-pi-runtime-memory 实施基线

本轮开始按现有 change 的 73 项任务继续实施，不新建 Assistant、MCP 或 Memory 平行链路。当前仓库中的 Node PI、Python delegation/MCP 与 `memory_entries` expand/contract 仅视为实现工作区，尚未构成真实 Compose、真实 Cookie 或浏览器验收证据；在对应任务和验收矩阵回填前，不得写成“PI/Memory 已完成”。

代码评审与测试必须保持以下硬边界：`super_admin|workspace_admin` 才能进入 Assistant、确认/取消及 Memory 治理；`content_user`、未认证、未开通 Content 或跨 Workspace 请求在 Python/MCP 入口 401/403 且零副作用；Node 不连接 PostgreSQL、不保存 session/checkpoint；MCP 与 `application/app_runtime.py` 是唯一工具协议/handler 主干；长期记忆只从 `memory_entries` 的 accepted+active 读取。旧 `assistant_memories`、旧无 scope token 和旧 `memory_entries` 只有在目标环境再次确认后，才能通过显式 CLI 清理并执行 contract migration。

## 2026-08-11 Assistant PI / Memory implementation contract

本 change `refactor-assistant-pi-runtime-memory` 进入实施口径：Assistant 使用独立、无状态 Node PI Core Runtime；Python 继续持有 Cookie 认证、模型 scene/provider 配置、密钥与领域服务，MCP 是唯一工具协议，`application/app_runtime.py` 是唯一 handler 主干。Node 不连接 PostgreSQL、不保存 session/checkpoint，也不拥有 Content 业务状态。

Assistant 对话、工具发现/调用、写动作确认及 Memory 治理只允许 `super_admin|workspace_admin`。`content_user`、未开通 Content、未认证或跨 Workspace 请求必须由 Python/MCP 返回 401/403，且零消息、Memory、Creation、ImageJob、TaskRun 副作用；不新增 `assistant.use`、RBAC、Provider、token 或业务账本。

长期记忆唯一事实是 `memory_entries`：`candidate|accepted|rejected`、Workspace/Offer scope、surface、判重、冲突/override 与来源审计均由同一 Memory service 管理；退役 `assistant_memories`。旧 Memory 与无 scope MCP token 不自动迁移、不在启动时清理，只能由显式一次性 CLI 清理后再执行 contract migration。Assistant PI、Memory、MCP trace 与浏览器证据是本 change 范围；Prediction、Metrics、DAM 继续由既有 Wave owner 串行维护。

## 2026-08-11 continuation fresh evidence

Content-owned 深测已复跑：后端全量 `451 passed, 8 skipped`；DAM/RBAC/Settings 定向 `86 passed`；运行时 OpenAPI 与快照 `220 paths / 301 schemas` exact；focused Python lint/typecheck、前端 `19` 个静态测试、typecheck、26-route production build 均通过；真实 Content compose/API/PostgreSQL/worker/frontend 健康，真实 Cookie 已完成第二 Workspace 两字段保存→刷新复读→恢复继承，并复读 `/content`、`/content/publish`、`/admin/users`。Golden Seed 数据库 projection、DAM provider/IAM contract、运行时 secret、观测阈值/通知/演练、三种 Content 角色 Cookie 与 G3-G5 按各自证据记录；缺少 manifest 文件或外部摘要不再作为 `[B-ID-DATA]` blocker，不得宣称尚未具备的联合生产或 archive。

本轮另以一次性 PostgreSQL 数据库执行 `alembic upgrade head` 与 `tests/test_dam_postgres_migration.py`，结果 `3 passed` 后删除数据库并复查无残留；默认 pytest 若继承同步 `psycopg2` `DATABASE_URL` 会在收集期失败，复测必须显式使用 `sqlite+aiosqlite` 或 `postgresql+asyncpg`，该配置事实不写成业务回归失败。

## 2026-08-11 Content 全功能可用的分层定义与深测边界

本阶段采用“Content-owned readiness / DAM-real joint Gate”双层口径，避免把 Content 可用性误写成联合生产完成：

- **Content 全功能可用**：登录、角色与 Workspace 作用域、Settings 两字段继承、Offer/Knowledge/Asset/Creation、内容工坊、发布中心本地账本、compat 草稿/人工发送、Reports/Strategy、operation-scoped capability gate、API/worker、迁移、审计和错误可见性均可独立运行并可深测。DAM capability 缺失时，只关闭对应 real-only 控件，不得拖垮其他 Content 路由、保存、分页、刷新、删除和历史账本。
- **DAM-real 联合完成**：只有在数据库 `content-dam-bindings.v1` binding/capability projection、权威 DAM OpenAPI/provider、IAM projection/command contract、current/previous secret、三种 Content 角色真实 Cookie、双 Workspace 和目标监控演练齐备后，才允许开启素材引用、真实送审/回调、成片回流及 G3～G5 联合 Gate。compat、stub、mock 或静态页面不得替代这些证据；manifest 输入文件和外部摘要不是运行时前置。
- **本阶段允许继续推进**：对 Content-owned 代码、迁移、API、worker、前端静态/类型/构建、OpenAPI parity、审计脱敏、replay/signature/cross-tenant/drift/backlog/dead-letter 结构化事件进行深测；补齐证据、命令和文档口径，但不得猜测 DAM provider/IAM 协议。
- **状态解释**：`8.8` 的 Content 结构化事件已通过，`[B-OBS]` 的阈值/通知/触发恢复演练仍未完成；`9.3` 只表示 Content-owned 定向验证，不表示全仓 Python/frontend lint 全绿；`9.5/9.6/9.7/9.8/10.7/11.7/11.10/11.11/11.12` 的未勾选状态继续保留。

文档冲突处理：本节及其后的最新日期记录优先于历史段落。旧 OpenAPI 数量、广义 Settings 范围、旧 IAM 前置和旧浏览器失败事实只用于追溯，不得作为当前验收期望。

## 2026-08-11 Content-DAM 剩余任务复验口径

> 2026-09-08 更新：DAM provider D-01〜D-08 与 Content C-01〜C-04 适配层已纳入当前工作树并完成真实 Compose、Golden Seed binding projection、MinIO、双 Workspace 流量和生命周期回调证据。运行时 HMAC/OSS secret 必须继续由环境提供；manifest 输入文件和外部摘要不参与运行时判定，不用 stub/mock/compat 代替真实流量。

- Content 侧安全观测已补齐可测试的脱敏结构化事件，并在 DAM `TaskRun` 达到最大重试、handler 缺失或自动化被停用时发出 `event_type=dead_letter`；事件只保留 operation、`dam-content.v1`、Workspace hash、result、latency 和 retry classification。真实 metrics/阈值/通知/演练仍属于 `[B-OBS]`，不得把日志存在写成生产告警已生效。
- Content OpenAPI 已从 `/api/v1` 路由集重生成并与运行对象级对齐；Content-owned 定向 Python fatal lint/typecheck、前端 lint/typecheck/build、ghost dependency/第二 DAM client 扫描均有 fresh 证据。该结论不等于全仓 Python/frontend lint 全绿；全仓前端 lint 仍被 DAM-owned 页面既有 9 个 error 阻断，标记 `[B-DAM-UI]`，不越界修改。
- 9.5 数据库 binding projection、9.6 DAM provider、9.7/9.8 联合 Cookie/双 Workspace/Gate 和 11.7/11.10/11.11/11.12 按各自证据记录 `[B-DAM]`、`[B-DAM-IAM]`、`[J]` 状态；缺少 manifest 文件或外部摘要不构成 `[B-ID-DATA]` blocker。禁止用 mock/stub/compat 或猜测 UUID 冒充真实完成。Content reset-password 安全投影（11.9）复用既有流程并通过 no-disclosure 回归。
- `[B-DAM-IAM]` owner 为 DAM identity/auth owner。当前 DAM 仓库只有浏览器 JWT 本域 auth/member 路由，未交付服务 HMAC 的版本化 IAM projection/command path、strict DTO、撤销/凭证语义或 provider fixture；因此 11.7/11.10 不得由 Content 猜协议实施。解除条件是上述合同和 fixture 冻结，并能用两个真实 Workspace 验证邀请/重置、角色/凭证投影、撤销传播、版本漂移和 authoritative-write reconciliation；影响 G0.5/G3/G5、9.8、11.11/11.12。解除后复测：`pytest -q tests/test_dam_iam_management_contract.py tests/test_dam_iam_reconciliation.py`，随后按 `docs/playbook/browser-click-acceptance.md` 的 `IAM-*`/G5 项使用三种 Content 角色真实 Cookie 重放。

## 2026-08-10 Wave 4 前端语义收口

- 唯一 implementation change 继续使用 `implement-content-metrics-roi-governance`，不新建第二套前端 change、请求层、指标目录或互动率公式。
- Settings 的 Workspace 预测面只显示“快速仿真 / 人格仿真”和“启用人格增强”，读取严格以服务端 `effective/source` 为准；编辑草稿与已生效投影分离，恢复继承后使用 DELETE 返回值重置。401/403 固定显示中文无权限状态并隐藏写入控件。
- Reports 只展示内容级互动率、中文业务语义、不可用原因、直接归因 ROI 与单独标记的转化估算。KOL 历史互动率继续属于合作伙伴画像，不与内容互动率共享标签、公式或聚合。
- Publish 手工累计表现继续由后端目录驱动。表现抽屉只显示目录已知中文指标及百分比形式的内容互动率；未知 numeric/raw 字段、完整 rate context、规则键和技术元数据不得进入产品界面。
- Wave 4 前端实现同时隐藏发布证据中的 TaskRun、remote ID、资源版本和原始执行错误，仅保留业务状态、确认时间、证据是否存在与稳定中文提示；平台登录 readiness 只展示“可用/暂不可用”业务状态，不展开执行器、浏览器或 CLI 配置细节。
- 2026-08-09 的 `PRED-SETTINGS-01` 失败事实只描述当时旧页面。本 Wave 已完成两项 profile 接线；2026-08-10 已使用真实 Cookie 完成保存、刷新、恢复继承及非授权拒绝态点击复验，当前验收矩阵可记为“通过”，不得再沿用旧失败或静态结果冒充浏览器通过。

## 2026-08-10 Wave 3 metrics/ROI 独立 owner 与 Wave 4 边界

| 工作项 | 独立 Owner | 唯一实现 change | 边界 |
| --- | --- | --- | --- |
| `[W3-METRICS-ROI]` 平台目录、互动率、报告、诊断、ROI 与成熟样本 | Content Metrics / ROI Owner | `implement-content-metrics-roi-governance` | 复用 `platform_metrics_catalog.py`、metrics PATCH 与 `PublishingJob.remote_refs.actual_metrics`；不得把 umbrella 11.4–11.6 当作全部实现 owner |
| `[W4-METRICS-FRONTEND]` 稳定合同后的前端接线 | Content Frontend Owner | 同一 change 的 Wave 4 tasks | 只改既有 `contentApi` helpers/pages/tests；没有真实浏览器租约时禁止点击验收 |

- Wave 2 继续持有并锁定：`app/models/prediction_snapshot.py`、`app/schemas/prediction.py`、`alembic/versions/pred1_prediction_snapshots.py`、prediction snapshot 创建/选择 service 文件。本 Wave 只消费既有 `PublishingPredictionSnapshot` binding，不修改这些文件。
- Wave 3 不修改预测算法、LightGBM/Persona 公式或 KOL 历史互动率，不创建第二套 metrics payload、表、账本、TaskRun 或证据目录，不恢复 24 小时自动拉取。
- Wave 3 的冻结合同以 `openspec/changes/implement-content-metrics-roi-governance/` 为 implementation source；umbrella 与历史 metrics changes 只作为依赖/审计记录，不能替代该 change 的 tasks、tests 和验收证据。

## 2026-08-10 Wave 1 安全面 owner 登记与文件锁

| 工作项 | 独立 Owner | 文件边界 | 完成门禁 |
| --- | --- | --- | --- |
| `[W1-GUEST-CLEANUP]` Guest 全链删除 | Content Security / Guest Cleanup Owner | `auth` Guest 路由与 schema、Guest service/model、清理 migration、middleware/Portal、前端入口、OpenAPI；`main.py` 只允许在 DAM owner 释放后串行修改 | 存量 `od_guest` 请求统一 401 并清 Cookie；路由/service/model/table/OpenAPI 均不存在；真实 cleanup migration 复读 |
| `[W1-PROD-DOCS]` 生产 API docs 关闭 | Content Security / Production Docs Owner | 环境配置、FastAPI docs/openapi 开关、生产镜像静态契约打包、production/development/test probe；不混入 Guest 或 DAM adapter 改动 | production 的 `/docs`、`/redoc`、`/openapi.json` 均不可达，development/test 保留文档能力 |

- 两项均为 Wave 1 Security Agent 的独立可验收 owner，不并入 Provider Settings 或 DAM owner。Provider Settings owner 持有 `setting_service.py`，本 Wave 不修改该文件；DAM owner 持有 `main.py` 时，Guest/docs owner 只能先完成非 `main.py` 工作并等待串行交接，禁止并行编辑。
- Settings 产品面只保留已确认的全局预测默认与 Workspace override：`persona_ai_enabled`、`prediction_profile`。版本、升级、日志、Oransim 技术参数、容器、mock/api、人口规模、CLI 和 Guest token 从产品能力删除；必要运行状态只允许由部署系统或受控 `super_admin` 运维诊断读取，不得重新包装成 Workspace 设置。
- 本节 supersede 下方 2026-08-04 “平台日志设置”与广义 “Workspace 模型/API Key/Agent/仿真/业务规则/数据参数/额度”产品模型。历史段落保留用于说明被覆盖的规格，不得静默融合或作为实施依据。

## 2026-08-09 预测迁移与内容互动率最新裁决

- 存量 `oransim_legacy_hawkes` 只做一次性统一迁移，目标固定为 `lightgbm_fast`；迁移完成后不得继续把 Legacy/Hawkes 作为产品 profile、自动回退或新结果来源。纯测试环境不要求提供独立模型/特征版本追溯证据。
- Oransim 未返回 `feature_version` 不构成当前功能硬阻塞。Content 以受控固定合同和当前 Git 版本记录兼容特征合同；不得为此新增 MD5、重复哈希校验或把哈希作为成功门禁。
- `conversion_estimate` 仅用于带明确标签的兼容展示，不进入 ROI 校准、模型学习或效果门禁；只有可直接归因的实际净收入与实际花费进入 ROI 校准。
- 当前没有真实数据或真人使用时，10,000 条/连续 30 天 Gate 记为永久外部部署阻塞，直到真实部署后产生合格证据再启用与解除；它不是当前 API、任务路由或代码交付的硬阻塞。
- Workspace 预测继承面冻结为 `persona_ai_enabled` 与 `prediction_profile` 两个业务字段。Provider 引用、凭证治理和其他广义设置不得继续扩展该继承 DTO，统一另开变更处理。
- 内容级 `engagement_rate` 的学习门槛按“每个平台 × 内容类型至少 20 条已满 14 天、字段完整的真实快照，并覆盖至少 5 个不同 PublishingJob”计算；mock、synthetic、fallback 和未满观察窗样本不计入。该门槛由 Wave3 实现 owner 接线，本 Wave2 不修改平台 metrics catalog 或 report_service。
- 失败 Persona 快照仍须保留 redacted provider/model/source 尝试证据和稳定失败来源；未生成 Soul card/prompt 时不伪造对应 hash，更不得伪造 Persona 成功。

## 2026-08-09 仿真收口口径修订（覆盖此前过严表述）

- Oransim 当前 LightGBM 接口稳定返回 `model`、`model_version` 和 KPI 结果，但不返回 `feature_version`。Content 不要求为此反向改造仿真引擎，也不把缺少该字段判定为功能不可用；继续使用已核实的 `model_version=0.2.0-alpha -> demo_v2` 兼容映射，并在结果说明中标注“上游未提供显式特征版本”。只有在对外宣称模型版本可独立追溯时，才需要上游补充该字段。
- 快速仿真和人格仿真以“先可用、再安全、再可审计”为实施顺序。输入/Persona 的 SHA-256 仅是脱敏快照的可选辅助索引，不是请求成功、任务完成、浏览器验收或生产切换的前置校验；禁止新增 MD5、重复 hash 链或用 hash 代替业务证据。生产可用性以真实响应、失败可见、权限和数据质量为准。
- 10,000 条/连续 30 天仅用于真实数据校准和生产效果声明，不阻塞开发环境、API 合同或单次真实 Persona 任务的可用性。当前无真实数据/真人使用时固定标记为永久外部部署阻塞，真实部署后再启用 Gate；不得把它描述成仿真功能故障。
- Oransim 健康接口显示 mock 只代表引擎默认运行配置；Content 人格仿真仍必须依据正式 Provider scene 的 `source=llm` 响应判断成功，不能将健康页的 mock 状态转写为 Persona 成功，也不因健康页字段而阻塞快速仿真。

## 2026-08-09 `implement-content-lightgbm-persona-routes` 实施入口

### 2026-08-09 Provider 设置治理补充（供 `refine-oransim-provider-settings` 实施）

- **覆盖关系**：本节是 `refine-oransim-provider-settings` 的业务 source of truth；该 change 的 proposal 仅做业务影响摘要，design 只展开技术决策，delta spec 定义可验收行为，tasks 只记录实施顺序。`implement-content-lightgbm-persona-routes` 保持 LightGBM/profile/snapshot 基础合同，本 change 仅覆盖 Provider 治理、解析、真实 Persona 门禁和脱敏 telemetry；任何文档不得以“实现 Agent 后续处理”代替当前 1.1–3.4 交付。

- **最新继承结论**：仿真引擎采用“全局凭证池 + 全局 `oransim_prediction` 场景默认 + Workspace 引用已批准 Provider/model”。API key、base URL secret 和凭证材料永远只存在全局 `llm_configs`，Workspace 只能保存安全引用，不得保存或覆盖 secret。
- **唯一来源**：全局默认继续复用 `model_scene_configs(scene_key="oransim_prediction", model_type="text_llm")` 与现有 `get_llm_config_for_scene()`；Workspace override 复用 Settings service 的既有 `prediction.workspace.v1:{workspace_id}` 记录，只能保存 active、approved 的全局 Provider/config ID 与 model reference，不能新增第二套 credential store、Provider client、Provider 选择器或 settings 表。
- **有效值与失败**：解析顺序固定为 Workspace override → global scene default；不存在有效 scene 绑定时必须返回稳定配置失败，不得使用 active global policy、静默换 Provider 或退回 mock/fallback。任何显式 Workspace/scene 引用失效、禁用、未批准、删除、越权或不完整时同样 fail-closed。Workspace GET 返回 `effective/source` 与安全 Provider metadata；DELETE 只清除 Workspace override 并恢复全局继承，不删除全局凭证或 scene default。
- **Persona 运行策略**：`lightgbm_persona_accuracy` 使用真实 Provider、8 Souls、完整非流式 JSON；全局服务参数固定为 `LLM_STREAM=0`、`SOUL_MAX_TOKENS=4096`、`SOUL_TEMPERATURE=0.7`，不进入 Workspace DTO。Oransim 既有 fallback 行为不改，但 Content 严格拒绝任何非 `source=llm` 证据。
- **已核实 Provider 事实**：真实非 mock Provider 可使用已授权 Golden Seed 的 Codex OpenAI-compatible 配置（`openai` / `gpt-5.6-terra`，base URL 与密钥仅来自私有 secret volume），也可使用临时 benchmark 的 DeepSeek 配置（`https://api.deepseek.com/v1` + `deepseek-v4-flash`）。无论选哪一条，均必须在同一 revision 完成非流式 8-Soul、`source=llm`、零 parse error、脱敏 snapshot、双 Workspace Cookie/DB 与浏览器证据；不得把 mock/fallback 或 synthetic proxy 当作生产 Persona 证据。
- **权限边界**：只有 platform global admin 可创建/轮换全局 Provider 凭证和修改全局场景默认；global admin 必须显式切换到目标 Workspace 后才能维护该 Workspace 的 Provider/model 引用；workspace admin 与普通用户对 Provider 设置不可见、不可读、不可写。
- **Provider 可引用范围**：Workspace 可引用全局池中标记为 `approved` 且 `active` 的 Provider/config，不另建 Workspace allowlist；未通过 approved/active 检查的引用必须 fail-closed。
- **DTO 与证据红线**：Workspace override 可写字段仅为既有业务字段与 `provider_config_id`/model reference；API key、base URL secret、token、完整 prompt/card、population、lifecycle、streaming、temperature、max-token 和其他未知字段必须 extra-forbid 整体拒绝。Snapshot 只保存 provider config/provider/model/effective source/failure、延迟、安全数值 usage/cost 和存在时的 SHA-256；不得保存 `_raw_preview`、完整 card/prompt 或 secret，未生成 card/prompt 时不得伪造 hash。

### 2026-08-09 正式接线与用户文案冻结

- Settings 的业务配置唯一来源是全局 `prediction.defaults.v1` 与 Workspace override；本 change 的 Workspace 继承 DTO 只包含 `persona_ai_enabled` 与 `prediction_profile`。Provider 引用及其他广义设置另开变更，任何 Workspace 数据都不得保存 API key、base URL secret 或 Provider 凭证材料。
- Provider 解析唯一走 `oransim_prediction` + `text_llm` scene，并且目标配置必须同时 `active=true`、`approved=true`；引用失效时返回稳定配置错误，不换用其他 Provider，不退回 mock/fallback。
- Settings 页面移除旧 Oransim 参数、Legacy/Hawkes、mock、人口/生命周期/技术参数和旧 Provider 旁路；只展示“快速仿真”“人格仿真”两条路径、当前 effective/source、全局默认与 Workspace 覆盖及“恢复继承”。
- 当前用户文案全部使用中文，不直接显示 `prediction_profile`、`provider_config_id`、`llm_config_id`、`model_scene_configs` 等英文字段名。

- 本轮只承认 `lightgbm_fast` 与 `lightgbm_persona_accuracy` 为产品 profile；未知值、`lightgbm_sidecar` 和 Legacy/Hawkes 产品选择统一返回 HTTP 422 / `CONTENT_PREDICTION_PROFILE_UNSUPPORTED`。Legacy/Hawkes 仅允许保留为显式标记的内部回滚实现，不得写成新 profile 结果。
- fast 路由复用 Oransim shipped `world_model_demo.pkl` 的 `/api/v2/world_model/predict?model=lightgbm_quantile`，固定校验已返回的 `model_version=0.2.0-alpha`；当前 Oransim v2 不返回 `feature_version`，Content 使用已核实的兼容映射保存说明，缺少该字段不阻断任务，也不要求反向改造 Oransim。未知 model version 仍失败。Persona 路由先取得同一 LightGBM baseline，再调用真实 LLM-backed Soul；只要出现 mock、synthetic、fallback、缺失、超时、解析错误或不完整记录，就保存稳定失败来源并 fail closed，不产出 Persona KPI。
- 每次尝试保存 prediction snapshot：profile、mode、状态、模型版本、可用的特征合同说明、输入引用、输出或失败来源，以及 Persona provider/model/source 元数据。SHA-256 只可作为脱敏索引，禁止新增 MD5、重复 hash 链或将 hash 作为业务成功门禁；生产证据不得保存密钥或完整 Persona card/prompt。
- PublishingJob 的平台指标只能绑定一个明确的 prediction snapshot；Creation 继续作为界面聚合，不再作为校准样本身份。创建发布账本时冻结绑定，后续指标写入不得自动改绑到更新预测。
- 真实数据门禁固定为至少 10,000 个合格真实样本或连续 30 天；synthetic/mock/fallback 样本不计数。当前无真实数据/真人使用时它是永久外部部署阻塞，待真实部署后再启用，不是当前代码硬阻塞；容器、真实 API、真实 Persona 与浏览器点击证据仍需独立记录，不得用 HTTP 200 或页面可见冒充业务效果。
- 2026-08-09 文件范围裁决：允许本 change 为 snapshot 绑定和消费者切换增量修改 prediction/settings/publishing/strategy/report 相关服务、DTO、model、migration 和定向测试；仍禁止修改 Settings 页面信息架构、Guest/auth/main.py、DAM adapter、平台 metrics catalog。所有既有用户改动必须保留并做最小增量。

## 2026-08-07 预测链路、Persona AI 与指标闭环探索裁决

> 本节记录 2026-08-07 与产品负责人逐项确认的探索结论，不代表代码已实现或已通过生产验收。与历史规格冲突的地方必须按下列覆盖关系处理，不得静默合并。

### 2026-08-07 同平台本地版对照审计（只读）

- 对照来源为 `C:\Users\24965\Desktop\openlucid-dev` 的 AI Marketing Hub 主文档、设置审计、本地交付文档、对应 OpenSpec 和部署脚本；这些资料属于另一套产品包装/部署方案，不能自动覆盖 Content 业务口径。
- **已确认同步**：校准样本改为固定保存 `PublishingJob × platform × prediction snapshot`；Creation 只用于界面聚合。该结论覆盖本节历史“Creation 最新预测配对、不冻结快照”的探索裁决，但当前 API/存储尚未实现，不能宣称已完成。
- **继续保留**：conversions-only 估算收入兼容口径；正式生产 Persona 禁止 Oransim `mock`/synthetic 静默降级，失败必须可见且 fail-closed。开发/基准环境可以隔离使用 mock/synthetic，但不得写入生产 Persona 结果。
- **基准后工程裁决（唯一现行决定）**：效率路线采用 plain LightGBM；正式生产准确度路线采用 LightGBM + 真实 Persona（Oransim LLM-backed Soul）。修正版基准完成 250 条臂级结果，50/50 场景 Persona 有效，0 failures，source 全为 `llm` 且 parse error 为 0。该决定覆盖本文件此前关于 Persona 只能 shadow、覆盖率不足或未批准的表述。当前代码主链仍是 Legacy/Hawkes，目标路线尚未接入，不能把产品决定写成代码已完成。
- **主链基准任务**：另开独立 thread，在临时目录执行只读、可复现的 synthetic A/B 基准；必须保存数据/代码版本、输入快照、运行参数、延迟、稳定性、Pinball、区间覆盖和排序质量等量化证据。用户已确认由 LLM-as-judge 综合裁决路线；量化证据是 Judge 的必备输入，Judge 模型/版本/提示词/材料/输出必须一并留档。该选择不等于 synthetic 结果可证明真实业务准确率。
- **可迁移部署参考**：`openlucid-dev/docker/docker-compose.yml` 的数据库/卷/健康检查/资源限制、Nginx TLS/Certbot、发布后健康探测，以及 `scripts/deploy/{package_release,deploy_vps,backup,restore,rollback}.sh` 的版本目录、备份恢复、回滚流程可作为部署设计参考；迁移前必须改名、收紧密钥/镜像校验并适配当前 Content 多服务 Compose。
- **禁止原样迁移**：`startup_sync.sh` 的子进程环境变量回写无效，且失败非致命；本地 Compose 默认 `LLM_MODE=mock`、仍有 `OpenLucid` upstream/反馈 fallback/CLI 安装路径，均与当前产品暴露边界冲突。上述实现只记录为待修正参考，不代表已接入。

- **设置受众**：`/settings` 定位为纯全局管理台，仅供 platform global admin 使用；普通终端用户不应看到版本、升级、日志、CLI、反馈、分享令牌、容器状态、mock/api、人口规模等内部运行参数。版本查询、“内核升级”、日志查询与日志导出均从 Content 产品面彻底删除，交由部署/运维系统负责；其余能力是否删除或迁入受控管理员诊断入口，继续逐项收敛。
- **预测配置层级**：预测相关业务配置采用“全局默认 + Workspace 覆盖”两级继承。全局上下文维护默认值，超级管理员切换 Workspace 后维护覆盖值；未覆盖时继承全局，Workspace 可恢复继承。删除独立 Oransim 技术 Tab，不在设置页面展示人口规模、生命周期、mock/api、容器状态等内部参数。
- **预测配置字段冻结**：首版继承面只保留两个业务字段：`persona_ai_enabled`（原 `use_llm` 的产品语义）和 `prediction_profile`（平台批准的主预测配置档）。主引擎选择、14 日归因窗口、ROI 样本门槛、收入/退款口径、指标映射/规则版本均为平台固定策略，不允许 Workspace 覆盖；`lightgbm_sidecar` 不能通过该字段冒充主 KPI。`llm_mode`、`soul_pool_size`、`lifecycle_days`、`pop_size`、`llm_config_id`、`use_real_kol`、容器/Provider/scene 等技术字段不得进入终端设置或继承 DTO。该裁决覆盖当前 `OransimConfigResponse/Update` 的整体技术参数模型，当前代码尚未完成拆分。
- **`prediction_profile` 正式合同（目标）**：仅允许 `lightgbm_fast`（plain LightGBM）和 `lightgbm_persona_accuracy`（LightGBM + 真实 Persona）；`legacy_hawkes` 与 `lightgbm_sidecar` 不得作为 Content 主 KPI profile。未知值返回 HTTP 422，稳定业务错误码为 `CONTENT_PREDICTION_PROFILE_UNSUPPORTED`，不得静默回退默认 profile。当前代码仍只接受旧 `oransim_legacy_hawkes`，属于已确认的规格—实现差距。
- **旧 OransimConfig 迁移顺序**：先 expand 新的 `prediction.defaults.v1`/Workspace override 存储和新 API；再把旧 `use_llm_per_workspace` 映射为 `persona_ai_enabled` 覆盖，缺省全局值为 false，profile 补为 `oransim_legacy_hawkes`；随后切换运行任务和前端；旧 `/settings/oransim*` 返回 410 `CONTENT_ORANSIM_CONFIG_DEPRECATED`；完成双 Workspace 复读与观测后才 contract 删除旧 schema/service/前端残留和 `system_settings[oransim]`。禁止先删历史 key 再猜测回填。
- **继承 API 冻结**：全局默认使用 `GET/PATCH /api/v1/settings/prediction-defaults`；Workspace 覆盖使用 `GET/PATCH/DELETE /api/v1/workspaces/{workspace_id}/settings/prediction`。读取 Workspace 资源必须同时返回 `effective` 与 `source`（`workspace_override` 或 `global_default`）；`DELETE` 只清除覆盖并恢复继承，不删除全局默认。该契约覆盖当前 `/settings/oransim` 单一全局 JSON 读写实现，现有路由在迁移完成前不得宣称已支持继承。
- **继承权限冻结**：全局默认和 Workspace 覆盖的读写、恢复继承及生效值读取均只允许 `super_admin`；超级管理员必须先切换到目标 Workspace 才能操作其覆盖，不能用全局身份旁路枚举其他租户业务数据。`workspace_admin` 与普通用户对这组 API 均不可见且无权访问。
- **主预测（目标与当前差距）**：生产目标为 `lightgbm_fast` 负责效率、`lightgbm_persona_accuracy` 负责正式准确度；Legacy/Hawkes 仅作为迁移期间的受控兼容回退，不进入新主 KPI。当前 Content 仍调用 Legacy/Hawkes，LightGBM/Persona 尚未接入，不能宣称已切换。
- **Persona 定义**：本项目“Persona AI”专指 Oransim 的 LLM-backed Soul 人群代理；Script Persona 仅是内容写作人格。二者当前没有统一 ID、来源、版本和输入快照。
- **Persona 运行规则**：正式 `lightgbm_persona_accuracy` 必须使用真实 LLM Soul，保存 `actual_mode/source/failure_reason`，任何 mock、synthetic、fallback、解析失败或缺失均 fail-closed；不得把失败结果标为 Persona 成功。mock/synthetic 仅允许在独立开发或基准环境，不得进入正式生产 Persona 结果。
- **预测结果证据**：每次结果必须带 `mode`、`model_version`、可用的受控特征合同说明、输入快照引用、prediction snapshot id、Persona provider/model/prompt hash（如适用）及失败来源；上游未返回显式 `feature_version` 时只影响独立追溯声明，不阻断预测任务。
- **学习闭环**：当前实现只更新 workspace × offer 的平台校准乘数，不训练或更新 LightGBM、Oransim、Persona 或特征模型。后续文档不得把该机制无条件称为“模型自学习”。
- **校准配对（历史口径，已被上方对照审计覆盖）**：曾确认继续使用 Creation 最新预测与 PublishingJob 实际指标配对、不新增不可变快照；现已改为固定保存 `PublishingJob × platform × prediction snapshot`，此处仅保留原决策与覆盖关系。
- **回传边界**：首版采用人工录入、固定 14 天窗口；“完成后 24 小时自动拉取”仅保留为历史冲突记录，不能同时作为首发承诺。
- **ROI 展示**：保留 `conversions × Offer.conv_value_cny` 的兼容估算口径，但报告使用单一 ROI 并附收入来源标签，必须区分真实归因收入与 conversion estimate；不得把估算收入无标签地称为真实收入。
- **ROI 样本门槛**：一条有效样本定义为 `PublishingJob × 平台 × 内容类型` 的一条发送后满 14 天的最新累计快照；任务必须已确认发送、成本为正且存在收入或转化。同一任务平台重复回填不重复计数。ROI 乘数同时要求 `workspace × offer` 总有效样本 ≥20 且目标平台有效样本 ≥5。
- **Guest 分享**：Guest Token、Guest Portal、长期 `od_guest` Cookie 和访客写入接口整体删除；不接受只隐藏前端、继续保留后端兼容链的方案。
- **Guest 删除实施范围**：移除 Guest 路由、服务、模型/表、middleware allowlist、Portal、前端分享入口和 OpenAPI 暴露；一次性迁移清理 Guest 凭证/访问记录，所有存量 `od_guest` Cookie 失效并统一返回 401/清除。API 契约中现有 `/auth/guest` 三行是待删除的历史冲突，不得继续作为兼容接口。
 - **API 文档暴露**：生产关闭 `/docs`、`/redoc`、`/openapi.json`，且生产镜像不打包静态 OpenAPI 契约文件；仅开发/测试或受控构建环境保留。它们不得继续依赖“只保护 `/api/*`”的边界。
- **Feedback**：MVP 删除前端 Feedback 组件与产品入口；现有后端邮件发送代码暂保留作为未来演化基础，但 MVP 不承诺持久化、负责人、状态或处理闭环。后端代码存在不等于当前产品能力。
- **OpenCLI**：固定为 Content 发布中心背后的内部发布适配器；终端用户不直接接触 CLI 命令、参数或原始运行日志，产品入口仍是 `/content/publish`。
- **互动指标**：彻底删除顶层 `interactions` 字段，不再从 API、存储、报告或代码写入/读取一个无稳定口径的总数；保留曝光、阅读/播放、点赞、评论、收藏、分享、点击、转化等原始分项。任何“总互动”或“互动率”只能由平台目录逐平台定义的带版本规则派生，快照/结果必须能解释 numerator keys、denominator key 与 mapping/rule version，且不能参与 ROI。
- **互动率学习角色**：统一字段 `engagement_rate` 只作为报告展示字段，不作为首版学习目标或输入特征；ROI 学习仍只使用收入/花费兼容口径。该结论覆盖外部审计中“必须输出互动率才能保证学习预测”的表述，不能把互动率存在等同于模型学习已接入。
- **内容互动率命名**：快照/内部模型字段固定为 `content_engagement_rate`，报告 API 投影固定为 `engagement_rate`，与 `KOLProfile.engagement_rate` 的 KOL 历史受众语义分离。前端只显示中文业务标签；同义字段必须统一中文，相近但不同的互动率、打开率、点击率、点赞率等必须严格区分。
- **内容互动率结构与投影**：`content_performance` 保存数值字段 `content_engagement_rate`，并同级保存 `engagement_rate_context` 对象；context 至少包含 numerator、denominator、`rate_key`、`rate_family`、`rule_version`、来源和 `unavailable_reason`。普通报告 API 只投影 `engagement_rate`、中文指标名称/口径和不可用原因；受控管理员诊断接口才返回完整 context，普通前端不得原样暴露技术字段。
- **互动率聚合**：报告使用统一 `engagement_rate` 展示面，但只允许同一 `rate_family`、兼容 numerator/denominator 语义和规则版本的样本按 `sum(numerator) / sum(denominator)` 加权聚合；不同规则族不得简单平均成一个总值。
- **代理分母**：缺少官方内容分母时，允许按平台定义代理分母（如 reach、views、followers），但后端必须保存 `denominator_kind`、代理字段、规则键、版本和 scope；前端不展示代理风险细节。代理规则不得无版本猜测，也不得与官方分母结果直接混合聚合。
- **代理分母优先级**：平台规则固定按“官方 impressions/reach → 内容 views/reads → followers/subscribers 账户级代理”选择分母；不允许按单次快照人工任意切换。
 - **互动率分子**：由平台/内容类型目录定义动作集合，可包含 likes/reactions、comments/replies、shares/reposts、saves/collects 等真实互动动作；clicks、conversions 默认独立，不进入统一互动率分子。
 - **互动率公式实现审计**：平台目录文档已经给出 GA4、LinkedIn、Instagram、公众号等真实字段和公式边界；但当前 `platform_metrics_catalog.py` 尚未保存 numerator/denominator/rule_version，`report_service.py` 仍按旧 `interactions / impressions` 通用计算，Instagram 仍映射旧 `interactions`。代理分母不是运行时兜底：只有目录明确批准、原始分子/分母真实存在且 context 完整时才计算，否则必须标记 `unavailable`；不得用默认 views/followers、零值或部分字段估算。
 - **原生比率分支**：当产品派生规则的真实字段不足，但同一平台/内容类型存在目录预先声明、具名且已验证的原生比率时，可以投影为 `engagement_rate`；必须将 `rate_family` 标为 `native_rate` 并保存完整 context。这是有证据的语义分支，不是合成 fallback；未预声明或原始值不完整时仍为 `unavailable`。
 - **互动率诊断 API**：完整 `engagement_rate_context` 通过独立的 `GET /api/v1/admin/diagnostics/content-metrics/{snapshot_id}` 暴露，仅 `super_admin` 可访问；普通报告 API、缓存和前端不接受 `include_context` 之类的旁路参数。
- **互动率字段完整性**：首版不自动抓取或补全；只有用户录入规则要求的全部分子/分母字段，或明确录入平台值为 0，才计算 `engagement_rate`。表现快照可以保存，但字段缺失时互动率必须为 `unavailable`，不得按零或部分字段估算。
- **互动率规则族**：首版冻结 `exposure_action_rate`、`content_consumption_action_rate`、`audience_action_rate` 三类产品派生规则族，并新增 `native_rate` 保留 GA4、Substack、LinkedIn 等官方具名比率；原生比率只允许同平台/同字段/同版本聚合。
- **主互动率选择**：每个平台/内容类型由目录显式指定唯一 `primary_rate_key + rule_version`；原始字段足够时优先使用跨平台可比较的产品派生规则，不能由前端或报告临时决定。
- **主值回退**：产品派生主值不可计算时始终回退到平台原生比率；因此同一 `engagement_rate` 可能跨快照改变 `rate_family`，必须依赖后端 `rate_key/rule_version` 解释，不能无条件比较。
- **跨规则族聚合（后续能力约束）**：未来若允许 native 与 product-derived 主值进入同一数值聚合，不得直接平均或硬合分子分母；必须先转换为独立的 `normalized_engagement_score`。该分数不是原始互动率，必须另有基线和版本；首版按下一条决策暂不生成。
- **Oransim 语义边界（2026-08-07 复核）**：现有 `KOLProfile.engagement_rate`/`kol_engagement_rate` 继续保留，表示 KOL 历史受众互动输入；不得改写为内容实际互动率。Oransim 内部 `engage_prob`、CTR/CVR 及 synthetic/demo priors 不是平台回传的内容互动率，也不是首版归一化基线。
- **首版归一化取舍（2026-08-07 已确认）**：首版暂不生成 `normalized_engagement_score`。新增内容级 `engagement_rate` 必须与 KOL 字段分离，并保存真实分子、分母、`rate_key`、`rate_family`、`rule_version`、来源与不可用原因；跨规则族先并列展示，待平台×内容类型积累足够真实快照后再评估经验基线。该结论覆盖“已有 Oransim 字段可直接归一化”的推测，不删除 KOL 互动率。
- **平台指标证据增量**：2026-08-07 外部官方资料审计已修正五个平台的分类：抖音有单视频原始计数 API；微信视频号有官方后台单篇动态字段，但自然内容通用 Analytics API 仍受权限/上下文限制；小红书有单篇笔记后台指标但未核实第三方 Analytics API；Reddit 有单帖/单评论 Insights，但商业 API 需批准/合同；Discord 仅有单消息 reaction 计数且无曝光分母。上述事实不等于 Content 已自动接线，首版真实回传能力仍按 09 文档各平台边界执行。

### 明确冲突与权威关系

- Persona 唯一权威口径：生产调用必须真实、可追溯、失败即失败；不得保留静默降级或无来源结果的兼容语义。
- 本节早先的 Creation 最新预测配对已被上方“同平台本地版对照审计”覆盖；权威目标改为固定保存 `PublishingJob × platform × prediction snapshot`，但不覆盖既有 API/数据结构的历史事实，历史样本仍不可复现。
- ROI 样本门槛覆盖当前代码“只按 Creation 最新预测、无固定 14 天检查、无平台 ≥5 检查”的实现；在实现完成前不得把现有 `learning_active` 当作已满足新门槛。
- 本节人工 14 天边界覆盖 `add-platform-draft-confirmation-metrics-loop` 中 24 小时自动拉取的首发口径；该 change 的自动链应继续标记 superseded/blocked，人工反馈规格保持优先。
- 当前运行时与目标路线仍有差距：代码仍走 Legacy/Hawkes，尚未写入 LightGBM/Persona profile、预测来源和不可变快照；实现前不得宣称主 ROI 已替换。synthetic 基准只证明工程链路可运行，真实业务门禁仍需在生产数据上执行。
- 本节不改变 `fix-content-settings-security-replay-gaps` 的安全 DTO 结论，也不等于批准继续向普通用户暴露其历史八个设置 Tab；设置页面信息架构仍待下一轮裁决。
- 正式生产 Persona 禁止 `llm_mode=mock`、synthetic 或静默 fallback；这些只允许在隔离开发/基准环境。生产结果必须记录真实模式、来源和失败原因。
- 本节关于版本/升级与日志彻底删除的裁决，覆盖 2026-08-04“系统设置管理平台日志”以及 `fix-content-settings-security-replay-gaps` 中继续验收日志/版本业务投影的旧产品范围；历史安全脱敏要求仅用于尚未删除前的过渡保护，不构成保留接口的理由。
- 两级预测配置覆盖旧的“单一 Oransim 设置页/全局技术参数直接展示”描述；全局默认与 Workspace override 的字段清单、继承 API 和权限边界仍需后续 OpenSpec 单独冻结。
- Guest 分享整体删除覆盖任何仅隐藏 `/guest-access` 或保留长期 Cookie/访客写接口的旧实现描述；历史 Guest 访问事实只允许作为迁移/清理审计记录，不得继续接受新请求。
 - 生产关闭 API 文档覆盖 FastAPI 默认公开 docs/redoc/openapi 配置及静态契约打包；开发环境可保留，但不得将开发开关或静态文件带入生产，也不得以 OpenAPI 静态文件公开替代受控文档。
- Feedback 前端删除覆盖“邮件反馈入口已可用”的旧产品表述；后端邮件链路保留仅是代码兼容，不得在导航、设置页或 OpenAPI 能力目录中继续承诺 Feedback 闭环。
- OpenCLI 内部适配器边界覆盖任何把 OpenCLI 当作普通终端 CLI 产品入口的旧描述；CLI 原始输出只能作为服务端脱敏执行证据，不进入普通用户 DTO/页面。
- 顶层 `interactions` 删除覆盖旧的兼容字段和任何把曝光、点击、转化混入互动总数的报告逻辑；当前 13 个 shipped platform label 的目录尚无互动率分子、分母或规则版本字段，历史数据迁移与未验证平台的降级策略仍需另行定义。
- `interactions` 迁移采用本次 change 一次性删除：删除写入、读取、报告投影、OpenAPI 字段和历史 JSON 键，不做旧总数到分项的伪回填；旧客户端继续提交该字段必须返回稳定 422，禁止静默忽略或长期只读兼容。
- 互动率证据策略已确认：对来源不足的平台继续核查官方 API、平台开发者文档或受控 owner-dashboard 证据；核实前不使用 mock、不按默认 views 公式填充、不把候选公式写成产品标准。详细平台证据审计见 `docs/Content/09-平台能力矩阵-生成分发回传.md` 的 2026-08-07 小节。
- **快照元数据兼容取舍**：首版继续允许指标快照缺省映射版本、原始平台字段、币种、时区、汇率和归因窗口，也暂不强制报告把缺元数据的跨平台/跨币种/跨时区结果标为不可比较；该风险明确保留，元数据治理列入后续补差。

## 2026-08-04 DAM / Content 账号、权限与设置治理口径

- 三链路现有 DAM binding 只解决跨域 Actor/Workspace UUID 投影，不等于共同账号、共同角色或共同设置已经完成。Content-owned 补差继续由 `implement-content-side-dam-integration` 的原有 spec/tasks 承担，不新建并行文档、change 或身份聚合。
- 认证继续分域：DAM 是共享 Actor/Workspace/成员关系权威，Content 保留 cookie、User/Workspace 主键与本地授权；禁止共享数据库、共享 JWT secret、复制明文密码/密码 hash 或让 Content 管理页持有 `dam_token`。
- 统一管理入口复用现有 Content `/admin/users` 与 `contentApi`。统一账号、Workspace、成员状态和 binding，但 Content 角色、DAM `dam_role` 与 platform global admin 分别表达；DAM 遗留 `content_role` 在迁移合同冻结前不得参与运行时授权。
- 设置分为两层但复用同一入口：现有头像菜单 `/settings` 只对 platform global admin 可见；“系统设置”Tab 管理平台默认值、Provider/模型目录与可选 Provider、安全策略、MCP Token、平台日志、媒体能力和跨域集成；同页新增“模型设置”Tab，按当前 Workspace 隔离模型/API Key、Agent 参数、仿真模型、业务规则、数据参数及额度读取/分配。超级管理员切换到 Workspace 后负责维护，Workspace admin 与普通用户均不可见且不得管理，不新增独立路由。
- Workspace 模型设置的租户 API Key 采用应用加密后存 Content DB：按 Workspace scope 保存密文、版本和脱敏状态，部署级主密钥只由 channel_secrets Fernet 封装/env 注入；任何普通 DTO、日志、TaskRun、浏览器 DOM 或 DAM 合同均不得出现明文、hash、主密钥或完整 secret。
- 超级管理员采用双层作用域：未切换 Workspace 时可管理租户、Workspace、账号和角色等管理元数据；切换后业务数据、模型设置、仿真设置和运行查询必须严格继承当前 Workspace admin 的业务范围，禁止用 global-admin 旁路枚举其他租户业务数据。
- Content 当前阶段冻结三类角色：`super_admin`（platform global admin）、`workspace_admin`（单 Workspace 账号/成员管理）和 `content_user`（本 Workspace 全部 Content 业务功能）；`normal_user` 不是 Content 角色，`content_enabled=false` 或无 Content 开通时不得访问 Content 域。统一管理入口仍复用现有 `/admin/users` 与 `contentApi`；Workspace admin 仅可在自己的 Workspace 新增/编辑/停用用户、维护邮箱和重置 Content 密码，不得访问平台系统设置或模型/仿真设置；当前不实现可组合/逐项编辑的角色模板，后续另行冻结。
- **2026-08-11 Assistant/Memory RBAC 增量裁决**：Assistant 对话、`assistant-v1` 工具发现/调用、写动作确认及长期 Memory 候选审批/编辑/停用/删除仅允许 `super_admin|workspace_admin`；`content_user`、`content_enabled=false`、未认证或跨 Workspace Principal 统一 401/403 且零副作用。实现必须复用 `content_access_enabled()`、`can_manage_content_accounts()` 与 account-context，不新增 `assistant.use` 或第二套 RBAC；全局预测设置、Workspace prediction override 和 metrics diagnostic 仍只归 `super_admin`。
- 当前 Content `/api/v1/settings/*` 多数只校验普通 `is_admin`，`LLMConfig/SystemSetting` 没有 Workspace scope，`/admin/users` 只有 `is_admin` 二态且无法表达三类固定 Content 角色/`content_enabled`；DAM 仍有共享 JWT 和 `X-Internal-Key` 旧假设，统一管理页仍未接后端。这些均为生产权限/合同缺口；对应 Content-owned 顺序任务见原 change 第 11 组，未完成真实双 Workspace 验收前不得宣称多租户生产就绪。
- 与旧文档冲突时：最小 binding、Content 平台设置权限、统一 Content 管理入口与安全投影均归 `implement-content-side-dam-integration`；DAM 权威成员/角色/凭证 API 归 DAM change 和联合 Gate；不存在 `align-content-auth-with-dam-iam` 幽灵前置。

## 2026-08-04 内容工坊与商品策略信息密度收口

- `/content` 的左侧控制轨按当前视图显示职责：创作列表只显示搜索与内容筛选，发布前确认只显示一处待确认批次选择，审核队列不再复制最近审核列表。发布前确认主区不得再渲染第二个批次下拉框。
- 发布前确认展示的 ROI 是 Creation 已有的内容级 Oransim 预测。选择合作达人只作为审核提交信息，当前提交接口不会自动重新测算达人效果；页面必须明确这一边界，并只提供现有 `/content/strategy-simulations` 入口，不新增测算接口或模拟成功。
- 兼容模式仍依法落账为 `review_status=delivered / approval_status=confirmed / dispatch_status=not_requested` 的“已审核待发送”，但页面删除“当前使用兼容审核流程，确认后可前往发布中心继续处理”等重复说明，状态结果由审核队列与发布中心承载。
- 商品策略页只扁平化“策略素材与选题”下的已绑定知识、已绑定素材、推荐绑定知识、推荐绑定素材四组列表：保留主区边界和分组标题，删除分组外围卡片与条目卡片线框，使用留白和细分隔线表达层级。本轮不扩展为全 Content 页面卡片重构。
- 输入占位文案必须描述用户任务，不使用“例如 / 如：”硬编码样例；脚本批次空结果统一显示带完整标点的稳定业务错误。上述变更只修改前端语义与布局，不改 Review List、PublishingJob、Oransim 或 DAM 合同。
- 本节 supersede 旧能力审计中把“左侧筛选 / 待确认内容 + 主区批次下拉”同时视为目标态的布局描述；历史真实接口和提交 201 证据继续有效，不因视觉去重而改写。

## 2026-08-03 Content 页面业务语义与控件收口

- Strategy Unit“创作准备”只展示已选知识、已选素材、已有选题及唯一下一步动作；不得把 `linked / total inventory` 机械比例包装为业务覆盖率，也不得展示与真实准入规则重复或冲突的“生成就绪：是/否”。Coverage API 合同本轮不变。
- 商品素材的 slices 入口只对 `asset_type=video` 展示，名称固定为“查看视频分段”。当前后端视频能力仅包括 MIME/ffprobe 元数据、首帧缩略图和 30 秒基础分段，不具备语音转写或镜头语义识别；图片、文案、文档和音频不得展示该入口。
- Reports 与 Strategy Simulation 禁止直接展示 `reading_count`、`article` 等内部 key；平台指标复用既有 metrics catalog 中文 label，Creation 类型通过统一展示字典转换。未知 key 不得回退为原字段名。
- Reports 起止日期仍以 `start_date/end_date` 请求参数进入既有 API，但前端必须由一个日期区间组件统一编辑；删除“数据范围：当前企业”等无操作价值说明。Image Studio 不展示无法在本页控制的高级配置摘要。
- 本段与旧用户手册中“所有素材均可查看片段”、旧回放中“高级设置应可见”及报告直接回显内部指标 key 的口径冲突时，以本段为准；不得偷偷保留旧 UI 作为 fallback。

## 2026-08-03 设置页与 Oransim 运行路由收口

> **Superseded（2026-08-10）**：本节关于设置页展示 Oransim 运行状态的内容已由上方 Wave 1 安全合同覆盖。`/health/oransim` 仅保留为 `super_admin` 运维诊断，不再由 Settings 页面读取；容器、mock/api、人口规模或其他引擎参数不得重新进入产品设置。

- `model_scene_configs(scene_key="oransim_prediction", model_type="text_llm")` 是 Oransim 请求级 Provider/模型选择的唯一显式覆盖；未覆盖时跟随现有全局活动 LLM 凭证。历史 `SystemSetting(key="oransim").llm_config_id` 不再进入 `predict.oransim` 执行链，也不得在设置页提供第二个 Provider 选择器。
- Content 只在内部 `/api/predict` 请求体中传递请求级 Provider 信封；API key 不得进入 TaskRun params、Creation、StrategySimulationReview、预测结果、日志或公开响应。Oransim 通过请求局部上下文使用该配置，不修改进程环境变量，避免并发请求互相污染。
- 运行真实数值只走既有公开健康链：Oransim `/api/health` 提供 `runtime.process_memory_bytes` 与 `runtime.inflight_predictions`，Content `/health/oransim` 原样代理。禁止新增监控服务、读取 Docker 私有接口或由前端猜测指标。
- 设置页移除已确认无实际布局效果的“精简版面”、环境变量投影、内部 scene key 和独立 Provider 决策引擎；单场景覆盖合并为一个“跟随全局默认 / 凭证标签 + 模型”选择器。桌面与窄屏验收只认真实 `/settings` DOM/交互与同一健康 API，不以静态源码或历史截图替代。
- 旧文档中的“设置页完整展示 Oransim 环境变量”和“本轮不修改 Oransim 源码”与本段冲突时，以本段为准；允许的 Oransim 改动仅限公开健康合同、预测请求模型和请求级 Provider 上下文，仿真算法与 ROI 结果合同保持不变。

## 2026-07-31 Content-owned 内部修复复验

### Capability gate 统一口径（2026-07-31）

- DAM 或外部发送 provider 未就绪时，按操作能力分别判断 `review_submission_enabled`、`media_reference_enabled`、`finished_video_enabled` 及外部发送/草稿能力；状态读取失败按受影响能力 fail-closed。只禁用或隐藏对应审核、素材引用、成片回流和真实发送控件，并显示稳定、可操作的阻断原因，不得把“无数据”误报为能力已开启。
- Content 本地能力不随外部 gate 全局关闭：登录、Offer、品牌、知识、KOL、Creation CRUD、创作工具、本地素材、策略仿真、报告、发布中心本地账本、分页、刷新和删除继续走现有 `contentApi`/SWR/组件并可用。
- 外部 provider、identity、secret、真实流量或目标环境缺失统一记为 `[B-DAM]`、`[B-ID-DATA]`、`[B-SECRET]`、`[B-OBS]` 或对应联合 Gate 阻塞；不得写成 Content 代码失败，不得用 stub、compat 或模拟成功补齐真实结果。`compat` 只表示兼容审核能力本身，不能代表 real provider 成功。

- 独立 `content-worker` 以 fresh readiness 运行，API 保持 embedded worker=false；real 前置只认 `DAM_CONTRACT_PROBE_VERIFIED`。`dam_real` legacy confirm/reject 固定拒绝，终态只接受签名 C-01；production MCP 复用 McpToken 并要求 Bearer token。
- manual/content_studio create 只返回 `not_started`，不隐式建 review/TaskRun；策略仿真页显式创建 pending review 并复用 `predict.oransim`，script_writer 仍只自动排一个任务。Creation 删除在同事务清理精确 review 和 `entity_type=creation` TaskRun。
- frontend 已隔离 Compose `.next`、从 HTML 真实 chunk 做 healthcheck、Nginx 等待 healthy；来源 card/控件复用现有组件，metadata 使用 `%s | 钱言AI`。`/login`、`/content`、`/content/publish` SSR 和刷新标题正确。
- fresh cookie run `acceptance-sim-final-1785464876340` 的 manual/studio 初始 review/TaskRun=0；最新 disposable Creation `2418a8cf-2a7d-4086-8e7d-20e8a2b6d276` 又完成 UI 失败→显式重试→活动期重复 POST 幂等→刷新 completed 闭环。两次显式尝试各自一条 review/TaskRun；公开 DELETE 204、exact GET 404，DB Creation/review/TaskRun=0，UI 消失。历史 orphan 基线保持 `1343 review / 3 creation TaskRun`，未直接清理。
- ISSUE-55 已关闭：当前构建 fresh Chromium 148、Firefox 150、WebKit 26.4 在冷启动、健康后重启、宿主 build 后强刷均无 chunk 404；每引擎 login 13 个、settings 21 个引用 chunk 全 200，真实 signin 200。显式 restart 在 frontend health 前有瞬时 502，healthy 后恢复且无产物混装。
- capability gate 前后端回归已补齐：static 9/9、后端定向文件 10 passed；当前 cookie status/jobs 均 200、发布历史与 `/content` 可用。real-only UI/流量仍因外部前置缺失阻塞，不以 compat 替代。
- 最新 fresh 门禁：后端 `364 passed / 8 skipped`，本轮 Creation/Strategy 定向 `39 passed`，既有 DAM/安全定向 `71 passed`，前端静态 9/9、typecheck/build 26 routes 通过，Content lint 0 error/1 warning，OpenAPI `223/296` exact parity，三个 strict validate 与 diff check 通过。全仓仍是 DAM-owned 9 error/18 warning `[B-DAM-UI]`。
- 联合 Gate 尚未完成：`[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]/[B-DAM-UI]`、真实 callback、D/C 流量和 G3～G5 继续 blocked。ISSUE-57 缺 real-only 三控件的可用三浏览器键盘证据，不得用 compat/stub 升级。

## 2026-07-30 Content 侧实施检查点

- `implement-content-side-dam-integration` 已完成 Content-owned 的最小模型、expand migration、binding manifest/CLI/audit/resolver、单一 typed client、RFC 8785/HMAC、inbound receipt、审批/素材/成片后端、`contentApi` 前端接线和确定性合同测试；没有新增素材库、审批账本、发布账本、请求层或重复页面。
- `compat` 仍是生产默认。`real` 启动与请求前置要求 base URL、两把不同 key、worker、operator contract probe 和当前 User/Workspace binding 全部满足；排队后 binding 撤销/漂移、来源删除或成片版本漂移均 fail closed，不调用 compatibility confirm。
- Content OpenAPI 已机械更新到当前运行时的 `223 paths / 296 schemas`；本 change 新增浏览器验收 ID 为 `DCI-COMPAT-01`、`DCI-REAL-00～05`、`DCI-TENANT-01～02`。
- 2026-07-30 自动化基线为 Content 后端 SQLite `345 passed / 8 skipped`、DAM 定向 `50 passed`；2026-07-31 最新数量见上方复验段。隔离真实 PostgreSQL migration/约束/并发锁 `3 passed` 且测试库已删除；完整命令、工具版本、失败证据和未完成 Gate 见 `openspec/changes/implement-content-side-dam-integration/verification-evidence.md`。
- 当前不能宣称三链路生产可用：`[B-DAM]` DAM OpenAPI/provider D-01～D-08、secret/告警配置、全仓 frontend lint 与 `[J]` 真实 cookie 联合验收仍未完成。数据库 binding/capability projection、D/C real flow 已有独立证据；stub 和隔离容器 fixture 只证明 implementation readiness。
- 显式冲突裁决：仓库根 `AGENTS.md` 的历史“Content 后端完全复用、不迁表、不改 ORM”与本 change 要求的 binding/source/hash/receipt/unique 最小 expand 冲突；用户本轮已明确授权这些最小字段、约束和 migration。该授权不扩展为 ORM 重写、迁业务表、共享 IAM 或任何 DAM-owned 实现。

## 2026-07-30 Content 侧 DAM 身份绑定与实施口径收口

- 旧文档引用的独立 IAM 前置 change 在当前仓库不存在，不再作为前置、owner 或 Gate。Content 侧最小身份绑定、expand migration、严格 manifest 解析/导入、审计、fail-closed 和测试统一由 `implement-content-side-dam-integration` 负责。
- Content 不重构登录、不重键现有 `User`/`Workspace`，也不建立第二套 IAM。实现只在现有对象上增加可空、唯一的 DAM Actor/Workspace UUID、enabled 和 verified-at 绑定字段；本地 `User.workspace_id` 仍是 Content 授权边界，跨域 path/body 才使用已验证的 DAM 权威 UUID。
- 绑定导入只能通过现有 Content 管理 CLI 和应用服务消费版本化 JSON manifest；每条记录必须显式给出 local user/workspace UUID 与 DAM actor/workspace UUID。所有环境均为一次性 ETL，默认 dry-run，apply 前校验 active global-admin、用户归属、Workspace 状态、重复/冲突和全批次原子性；不计算、要求或保存 manifest hash，不接受 `expected_sha256`；导入后只读取数据库 binding projection；禁止按 email、名称或首次远端响应猜测映射。
- 导入、禁用、重绑冲突与 real-mode 拒绝必须复用 `ContentAuditRecord` 记录脱敏摘要和 actor/time；不得把邮箱、名称、HMAC、短期 URL、完整 payload 或跨租户原始标识写入普通日志。
- real mode 的送审、素材引用、成片选择、跨域读取和 TaskRun 执行均须重新解析当前绑定。User/Workspace 任一缺失、未验证、停用、重复、归属不一致或在排队后被撤销时 fail closed，不排队、不发送、不回退 compatibility confirmed。
- 当前代码复用口径：租户授权复用 `account_context_service`；身份承载深化现有 `User`/`Workspace`；导入入口扩展 `app.cli`；审计复用 `ContentAuditRecord`/`create_content_audit_record`；异步与恢复复用 `TaskRun`/handler registry；素材继续使用 `Asset.scope_type/scope_id`（不存在 `Asset.workspace_id`）；审批/成片继续使用 `PublishingJob`/`PublishingService`。
- 前端 Content 三链路只通过 `contentApi` 和 `frontend/src/lib/api/*` 调 Content 后端。`frontend/AGENTS.md` 中浏览器 `damApi`/`dam_token` 双 Token 纪律只适用于独立 DAM 页面历史边界，不适用于 Content 集成；Content 页面不得直连 DAM、读取 HMAC 或持久化短期访问 URL。
- 现有 canonical `content-browser-acceptance` 中“DAM 未落地时兼容通过”的要求仍适用于 `compat`；本 change 必须提交 delta spec，补充 `real` 模式 pending/approved/rejected、身份缺失拒绝和失败不模拟成功，不能直接覆盖历史兼容行为。
- 详细代码复用图、冲突、风险、阻塞项和执行顺序记录在 `openspec/changes/implement-content-side-dam-integration/content-code-reuse-audit.md`。未完成 Content implementation readiness、真实 DAM provider 合同和双 Workspace 联合验收前，不得宣称三链路生产可用。

## 2026-07-28 DAM / Content 三链路统一规格口径

- 新 owning change 为 `add-dam-content-three-flow-production-integration`，统一覆盖两个代码库：本仓库 Content 与 `C:\Users\24965\Desktop\refactoring_project` DAM。当前只完成 proposal/design/specs/tasks，尚未 apply、未实现、未产生真实 DAM 成功证据。
- 当前三条目标链固定为：DAM `MediaFile` 软引用到现有 Content `Asset`；Content 复用 `PublishingJob.payload_snapshot`/`TaskRun` 进入 DAM `ReviewTask` 并回传 `approved/rejected`；DAM approved `FinishedVideo` 在 Content 创建新的单主成片视频 `PublishingJob`。
- 复用红线：不得新建平行素材库、审批账本、发布账本、前端请求层或重复页面；Content 继续使用 `contentApi`/`frontend/src/lib/api/*`，DAM 继续使用 `damApi`，二进制仍归 DAM。
- 跨域合同固定为 HMAC + Actor 审计、Workspace 重新授权、nonce/replay 防护、幂等、Content `TaskRun`、DAM integration outbox 与定时对账；审批保存脱敏不可变 JSON + hash + 稳定附件引用，不回读可变 Creation。
- DAM 标签首次引用保存来源快照并初始化 Content 标签，此后 Content 独立编辑，不做双向实时同步。源删除时活动引用失效，已审批/已发送快照保留 `source_deleted` 历史事实。
- compatibility bypass 只在迁移期由临时全局 `compat|real` 开关控制；生产灰度通过 canary 部署/入口流量完成。`real` 模式失败绝不自动回退或确认；稳定后删除 bypass、开关和兼容文案。
- 本 change 的生产范围不包含外部平台全自动发送和自动指标拉取；继续以草稿优先、人工确认发送和人工指标回填为准。
- 与本段冲突的旧“DAM 本轮不实装/只保留骨架”描述只代表历史阶段。进入实施前必须先通过本 change 的 apply-ready 规格；未完成任务和真实双服务验收前，仍不得宣称 DAM/Content 已可生产。
- 统一事实审计见 `docs/Content/21-DAM-CONTENT生产就绪审计与分阶段计划.md`；规范性要求以 `openspec/changes/add-dam-content-three-flow-production-integration/` 下 proposal、design、五份 spec 和 tasks 为准。

## 2026-07-21 Content 分页、并发、历史形态与移动回放收口

- owning change 继续为 `content-full-surface-real-replay-acceptance`，未新建或归档 change，未 commit。当前 80 个稳定 ID 的 supersession 裁决为 `77 通过 / 0 失败 / 3 阻塞`；阻塞只保留 `SHELL-03`、`SET-09`、`PUBLISH-02`。
- `ISSUE-40~42 / PAGING-01` 当前真实通过：KOL 在 Chromium、Firefox、WebKit 删除末页唯一行后均回退到合法页；Knowledge 的 `q`/`knowledge_type` 在 count 与 rows 分页前使用同一服务端条件；Publish 以真实 page/total 支持 101 条目的两页 Pager。fresh 回放分别保存于 `acceptance-browser01-fresh-{chromium,firefox,webkit}-20260720.json`、`acceptance-knowledge-paging-concur-fresh-20260720.json`、`acceptance-paging-extended-fresh-20260720.json`，所有精确 ID 均公开 DELETE 204、GET 404。
- `ISSUE-43 / CONCUR-01 / BROWSER-01` 当前真实通过：Assistant 有可见停止控件、独立 `AbortController` 和 generation stale-response 守卫；三浏览器均证明停止后新请求是独立 request，旧 error/finally 不覆盖当前 UI，刷新后 stale error 为 0。三引擎 fresh 用例 `3 passed`，同时完成真实 cookie、KOL Pager、PNG 上传和 exact cleanup。
- `HIST-01` 当前真实通过：仅在 `CONTENT_ACCEPTANCE_FIXTURES=1` 下，公开 acceptance factory/CLI 创建旧 `approval_status=accepted` 账本、缺失 Creation 的孤儿关联、JSON array/scalar Creation。fresh run `acceptance-hist-20260721030545` 的四个对象精确 ID 已写入 manifest；普通 API/发布历史安全读取后 factory cleanup，逐 ID GET 404。没有直接 SQL 造数据。
- `MOBILE-02` 当前真实通过：fresh run `acceptance-mobile02-20260721030409` 在 390×800 完成 Offer 删除/失败阻断、Knowledge 创建/刷新/删除、Studio 评分/刷新/删除、Publish 确认/指标幂等/旧快照 409/刷新、Report Strategy Unit 与 Simulation Review 保存/刷新；factory `residual_ids={}`、无关基线不变，Offer/Creation/PublishingJob/Assistant Thread 公开 GET 均为 404。
- 外部副作用边界保持：Feedback `enabled=false`；平台账号当前为 3 个 `unverified`、1 个 `expired`，没有 verified 前置。当前审计窗口内 `platform.account.*`、`publish.external.*` TaskRun 为 0，两个 fresh run 的 TaskRun/PublishingJob 残留为 0；未登录/验证、未创建平台草稿、未发送、未调用 DAM。
- 当前门禁：目标后端显式 SQLite `19 passed / 3 skipped`，HIST 当前 PostgreSQL integration `1 passed`（两者分账）；前端静态 `153 passed`、typecheck 通过；OpenAPI live/doc `218 paths / 276 schemas` 且对象级相等；OpenSpec strict、diff check 通过。

## 2026-07-20 KOL 分页与重复提交收口

- `ISSUE-38 / KOL-03` 已由 owning change `fix-content-workshop-studio-replay-gaps` 收口：KOL 列表新增兼容的三态 `activity=active|inactive|all`，row/count 在 offset/limit 前使用同一服务端过滤；21 active + 1 inactive 的真实 cookie/PostgreSQL/API/浏览器回放显示 inactive `total=1` 且第一页直接出现唯一停用档案。
- `ISSUE-39 / KOL-04` 已收口：KOL profile/relation API 将唯一约束冲突稳定映射为 409；Modal 使用即时 ref-backed in-flight 锁并禁用动作。普通双击只产生一个 POST 201/一个对象；重复业务键保留 Modal 并显示中文业务错误。
- 本轮共创建 24 个 `acceptance-kol-0720-*` profile，均经公开 DELETE 精确删除，逐 ID GET 404，最终 PostgreSQL 前缀计数 0。完整证据为 `openspec/changes/fix-content-workshop-studio-replay-gaps/kol-pagination-submit-closure-20260720.md`。
- `PAGING-01`、`CONCUR-01` 只完成 KOL 子路径，整项仍待执行；Knowledge/Publish 分页、跨页面并发、三种 Content 角色 RBAC、历史异常形态、移动完整表单和三浏览器完整集合的既有 WARNING/待执行结论保持不变。
- 后端新增定向测试仅在显式 `sqlite+aiosqlite` 隔离下得到 `4 passed`，不得称为 PostgreSQL 集成测试。PostgreSQL 通过结论仅限本轮真实 API/DB/浏览器回放。未 archive、未 commit。

## 2026-07-19 最新增量裁决

- 当前矩阵为 `65 通过 / 1 失败 / 3 阻塞`。BRAND-05 已通过持久异步 TaskRun 闭合；KNOW-04 的末尾标点引用回归已用唯一 canonical 映射修复并真实 JSON/SSE 复读。
- 唯一实现失败为 `ISSUE-35 / STUDIO-02`。`fix-article-cover-async-image-job-execution` 已完成 8/10：202 pending ImageJob、单一 TaskRun worker、whole-operation deadline、exact-ID 浏览器轮询和刷新恢复均通过测试与容器门禁；真实 Provider 回放与精确清理仍未执行，既有四次提交授权已用尽，未获新授权前不得再次提交。
- `SHELL-03`、`SET-09`、`PUBLISH-02` 继续按用户决定阻塞。DAM change 继续 blocked；旧自动平台链继续 superseded/blocked。
- 当前 OpenAPI live/doc 均为 `218 paths / 276 schemas` 且对象级相等。默认同步 `psycopg2` 收集失败、显式 SQLite `285 passed / 3 skipped`、Docker `postgresql+asyncpg` `288 passed` 继续分账，不得以 SQLite 代替默认环境。

## Source of Truth

### 2026-07-18 第二轮全量 Content 验收裁决

- 三个定向修复 change 的原证据继续有效，但全量归档门禁未通过。主报告为 `openspec/changes/content-full-surface-real-replay-acceptance/verify-report-second-round-20260718.md`。
- 当前新增真实缺口：`ISSUE-29/OFFER-06` Asset 搜索在混合 `tags_json` 上 500；`ISSUE-30/KOL-02` 合法合作关系 POST 后列表仍为 0；`ISSUE-32/KOL-02 cleanup` 残留一条 `acceptance-workshop-studio-20260718-*` KOL profile。修复前不得 archive。
- `ISSUE-31/ASSIST-02+SET-04` 为跨域运行时稳定性告警：SSE 取消/结束后观察到 asyncpg closed connection，并污染后续 Settings 请求。重启恢复不等于问题解决。
- 本轮唯一运行栈为 API `127.0.0.1:18001`、Nginx `127.0.0.1:18081`、PostgreSQL `127.0.0.1:55443`、Oransim `127.0.0.1:18003`；OpenAPI 当前为 `215 paths / 274 schemas`。旧端口和 273 schemas 只能作为历史快照。
- 当前页面仍复用 `frontend/src/lib/api/*`、`contentApi`、`publishApi`、SWR 和既有组件；页面范围未发现原生 fetch、第二请求层、失败后模拟成功或旧自动化按钮。Settings 的 Oransim `Mock` 是显式模式而非失败 fallback，是否允许生产可见需另行产品确认。

- 2026-07-17 起，平台草稿后的产品闭环以 `simplify-platform-draft-manual-feedback-loop` 为准：小红书和公众号只承诺账号设置、登录验证与创建草稿；用户在平台侧人工发送后，可在发布中心记录 `user_confirmed_sent`，该状态是用户声明，不是平台核验的 `completed`，不要求或合成 remote ID。
- 公域公开轮询、候选归因、reconciliation、24 小时指标 TaskRun 和平台指标抓取退出产品能力面；旧实现仅作为可恢复的历史兼容代码保留，普通入口统一停用，未执行的旧自动任务不得继续消耗 browser worker。历史 `completed`、remote ID、候选、证据和自动快照保持只读事实，不回写、不降级。
- 新指标口径为目录驱动的手工累计快照：13 个 shipped platform label 共用一个后端目录与 alias 层，只有小红书和公众号具备账号/草稿能力；快照仅允许写入 `user_confirmed_sent` 或历史 `completed` job，成本为零或缺省时可展示内容表现但不得进入 ROI/Oransim 学习。
- 手工快照继续复用 `PATCH /api/v1/publishing-jobs/{id}/metrics`、`remote_refs.actual_metrics`、嵌套 `content_performance` 和既有 Asset 证据引用；不新增表、TaskRun、证据目录或第二套 metrics payload。截图复用用户 Asset。`source_reference` 只接受服务端校验后的非 URL 脱敏文字（未来受控引用必须显式 allowlist），URL/URI 输入拒绝，历史不安全值在普通 DTO 中省略。目录模式的顶层 `impressions`/`interactions` 不接受客户端旁路输入，只能由当前平台/内容类型目录中明确的无损 mapping 派生；旧 ROI-only 请求保持兼容。

### 2026-07-18 发布/报告/仿真/助手验收 fixture 边界

- `ISSUE-23/24/25/26` 不是“没有点击”的待确认项，而是已由真实回放证明的安全阻塞或证据缺口；绑定矩阵为 `PUBLISH-02`、`PUBLISH-05~07`、`REPORT-02`、`SIM-02`、`ASSIST-01~04`。
- 受影响回放允许使用 `acceptance-<run-id>-...` disposable Content fixture，但只能通过既有 API/服务或显式受审计的 acceptance factory 建立最小内部事实。fixture 必须保存精确 ID、actor/run 元数据，并按“创建 → API/持久化复读 → 动作 → 刷新复读 → 精确清理 → 缺失复读”闭环。
- fixture 可以表达 Content-only 的 `local_draft_saved`、`user_confirmed_sent`、手工指标、报告/仿真 Review、Assistant Thread/Message/Memory candidate；不得写入或声称平台 remote ID、平台 `completed`、Provider `completed`、真实发送、历史数据或外部证据。不要通过生产 API 暴露 fixture bypass，也不要新建第二套账本、TaskRun、metrics payload 或证据目录。
- 当前主链仍是用户在真实平台侧人工发送后记录 `user_confirmed_sent`，再复用既有 metrics PATCH/catalog/SWR/证据抽屉；public poll、candidate attribution、reconciliation、自动 metrics scraping 继续停用。真实小红书/公众号账号只读检查草稿/发送/统计，不能创建新草稿、代发或触发自动链。
- Reports、Strategy Simulation 和 Assistant 只能读取/写入本次命名 fixture；无合法 Offer/ROI/Review 前置时显示空态或阻断，不借用真实历史内容。精确清理若产生残留 ID，验收必须保持阻塞并报告残留，不得把部分删除记为通过。

- 当前运行 API 前缀继续使用 `/api/v1/*`，本阶段不迁移到 `/api/v1/content/*`。
- Oransim 引入 Content 的当前口径以 `12-策略仿真与学习闭环实现方案.md` v0.2 为准：先做仿真评审，再做 Content 侧平台 ROI 校准。
- 当前代码事实、文档目标与补差顺序以 `16-Content代码审计与补差收口方案.md` 为准；后续进入 ROI 闭环或自动发布执行层改造前，先读该文档。
- Phase E 之后的自动发布执行层、账号绑定、TaskRun 队列、remote id 补抓与内容表现层回传推进，以 `17-多平台自动发布执行层代码审计与补差推进方案.md` 为准；后续进入小红书 / 公众号 / 视频号自动发送接线前，先读该文档。
- `/content/script` 回放脚本抗漂移与脚本生成到 Oransim 预测慢链稳定性，以 `18-回放脚本与Oransim慢链稳定性收口方案.md` 为准；脚本生成完成不等于 Oransim 预测完成，页面和测试必须以 `CreationResponse.prediction_status` 为主状态来源。
- Settings 保存模型列表继续以真实 API wiring 为准：保存后的模型列表走 `GET /settings/llm/{config_id}/models`，未保存凭证探测才走 fetch-models；`/settings/oransim/env` 只保留兼容诊断，不再由页面展示或作为 Provider 来源。
- 2026-07-18 设置安全回放口径以 `fix-content-settings-security-replay-gaps` 为准：`ISSUE-01/02/04/05/06/07/08/28` 对应 `SET-01/02/03/06/07/10`、`SHELL-01`。普通用户 DTO 只返回业务状态与配置 presence；LLM endpoint 去除 token-like query/fragment，渠道不返回 endpoint/auth/routing 原值，日志不返回 secret、cookie、用户/Workspace 原始标识、宿主命令或 executor debug ref。HTTP 2xx 但 body `ok=false` 仍是失败；400/404/网络错误显示稳定未配置/失败/可重试态，不能写成 ready，也不能保留可误提交的 Feishu 表单。设置页 Tab 在 390x800 必须可达；CRUD 回放只允许 `acceptance-` disposable fixture，保存、复读、激活、失败校验、删除与精确清理均需留证，密钥只在进程内生成且不写入日志、截图或文档。

### 2026-07-18 设置安全回放字段与证据清单（ISSUE-01/02/04/05/06/07/08/28）

本段是 `SET-01/02/03/06/07/10` 与 `SHELL-01` 的当前验收口径；旧手册段落只作历史记录，不得覆盖本段。

| 表面 | 普通用户可见字段 | 必须移除或业务化 | 失败状态要求 |
|---|---|---|---|
| LLM 凭证 | `id`、`label`、`provider`、`has_key`、无 query/fragment/userinfo 的 `base_url`、`model_name`、`is_active` | `api_key`、密钥尾部/preview、token-like URL 参数 | 空凭证在发出上游请求或写库前返回稳定 400 |
| 飞书配置 | `app_id`、凭证 presence、`is_active`、时间 | `app_secret`、verification token、masked secret；未配置时不保留误导性的可提交表单 | 400/404/空审批定义显示未配置/不可用，不创建隐藏自审通道 |
| 发布渠道 | 名称、角色/类型、endpoint/auth/routing 是否已配置、脱敏健康状态、启用状态 | endpoint 原值、auth/routing 值、审批/人员/部门 ID、raw detail/debug | body `ok=false` 保持失败且不得把 `is_active` 当作 ready |
| 日志/版本 | 安全日志消息、当前/最新版本、可重试业务状态 | cookie/secret、原始用户或 Workspace ID、宿主命令、executor/debug ref | 读取/核查失败必须显示稳定空态或重试态 |

安全边界由服务端 DTO/响应 helper 执行，前端只消费 `settingsApi`、`publishApi`、`capabilitiesApi` 与 SWR 的安全投影，不通过 CSS 隐藏私密字段，也不新增请求层。
- 国内图文种草链执行层的历史选型见 [2026-06-22-Content自动发布执行层与多平台改写总决策.md](../decisions/2026-06-22-Content自动发布执行层与多平台改写总决策.md) 与 [2026-06-21-国内图文种草链自动发布与数据回传执行层选型.md](../decisions/2026-06-21-国内图文种草链自动发布与数据回传执行层选型.md)；当前产品口径由本文件“2026-07-14 OpenCLI Profile 草稿闭环补救口径”覆盖：小红书和公众号只承诺账号级云端扫码、OpenCLI 真实草稿与证据回传，不提供 fake、Wechatsync、公众号凭证或直发产品路径。
- 平台账号凭证、远程浏览器登录交接和验证语义以 [2026-07-07-平台账号凭证与远程浏览器登录交接决策.md](../decisions/2026-07-07-平台账号凭证与远程浏览器登录交接决策.md) 和 [add-platform-account-credentials-and-browser-handoff](../../openspec/changes/add-platform-account-credentials-and-browser-handoff/proposal.md) 为准：保存账号不等于登录完成，`platform.account.login` 只准备远程浏览器入口，`platform.account.verify` 成功才写 `last_verified_at`；发布中心只读消费已验证平台账号。
- 平台账号当前口径以 [fix-platform-account-opencli-profile-draft-runtime](../../openspec/changes/fix-platform-account-opencli-profile-draft-runtime/proposal.md) 为准：普通用户只选择公众号或小红书并填写账号名称；两者均依赖 `content-worker-browser`、OpenCLI、账号级持久 Profile 和同源认证浏览器网关。设置页始终显示两个平台入口，readiness 未就绪时展示稳定原因并阻止提交。登录入口固定为 `/api/v1/platform-accounts/browser-handoff/open` 的单次短期签名 URL；noVNC/VNC 不发布宿主端口，也不存在 `CONTENT_BROWSER_RUNTIME_PUBLIC_URL` 产品配置。
- 页面信息架构、用户可见命名、组件位置与交互主链路以 [2026-07-05-内容工坊与发布中心强分层和发布入口后置决策.md](../decisions/2026-07-05-内容工坊与发布中心强分层和发布入口后置决策.md) 和 [restructure-content-workshop-and-publish-center/frontend-spec.md](../../openspec/changes/restructure-content-workshop-and-publish-center/frontend-spec.md) 为准：`/content` 用户可见名固定为 `内容工坊`，`/content/publish` 用户可见名固定为 `发布中心`，`发送队列` 统一改称 `审核队列`。
- DAM 审批兼容期以 [fix-content-dam-approval-compatibility](../../openspec/changes/fix-content-dam-approval-compatibility/proposal.md) 为准：对方代码未落地时不调用 DAM，内容工坊提交后在同一事务内进入“已审核待发送”；禁止创建 `internal_self_review` 或其他隐藏通知通道，禁止把 DAM 调用失败静默转为通过。未来启用真实 DAM 后才采用 `pending_review / approved / rejected` 回调状态机。
- 平台能力边界对照以 [09-平台能力矩阵-生成分发回传.md](09-平台能力矩阵-生成分发回传.md) 为准，避免把“页面存在”误写成“平台链路已完成”。
- 本轮不修改 `C:\Users\24965\Desktop\oransim` 源码，也不实现 DAM 后端；DAM 只保留 Content 送审/回调接口边界。平台账号与发布前端只复用 `contentApi`、`publishApi` 和既有页面，不新增平行请求层。
- 真实验收只使用当前 worktree 的 `docker/content/docker-compose.yml` 与其 `.env` 端口映射；本机 Next `127.0.0.1:3005` 必须显式把 `CONTENT_API_INTERNAL_URL` 指向同一栈的 Nginx/API。不得复用其他 worktree 容器或默认 URL 回退来判定能力。

## Content 主链真实接线与 Remock 清扫

- Content 主链页面必须复用现有 `/api/v1/*` 后端能力和 `frontend/src/lib/api/*` 请求模块，不新增平行请求层，不在页面内自建 mock 数据源。
- API helper 基建收口：新增页面只能通过 `contentApi` 或 `frontend/src/lib/api/*` 既有 helper 访问后端，普通 JSON 请求统一 `unwrapData`，分页统一 `normalizePage`，OpenAPI 漂移先更新 `docs/Content/api-contracts/openapi-schema.json` 再接线。
- `/content/offers/[id]` 详情页以 `GET /api/v1/offers/{id}/context` 为主数据源，必要时并发补充 `coverage-review`、`assets`、`brandkits`、`strategy-units`；不新增重复的 Offer 详情聚合后端。
- 旧演示 ID（例如 `offer_1`）不再兼容、不映射到真实 Offer；页面捕获 404 后展示真实空态并引导返回商品库。
- `/content/knowledge` 是企业知识库管理页；`/content/assistant` 是 AI 助手页，两者在侧边栏、面包屑和页面标题中必须拆分清楚。
- Offer 详情页的 BrandKit Tab 只读取展示真实 offer-scoped/workspace BrandKit、颜色、字体、Logo/资产链接；复杂编辑入口回到品牌套件中心。
- Offer 详情页的素材 Tab 使用真实 `assetsApi.list/upload/delete/parse` 与 `/api/v1/assets/{id}/thumbnail`，图片必须显示真实缩略图；接口失败或无数据时只显示空态/重试，不模拟成功。
- 图片生成工作室、图文、脚本和选题页面继续复用 `appsApi`、`creationsApi`、`imageGenerationApi`、`assetsApi` 等既有模块；商品详情素材能力继续复用资产模块，不新增平行素材请求层。
- `/content/script` 批量生成继续复用 `appsApi.streamScriptWriterBatch`、`predict.oransim` TaskRun 和 `creationsApi.list/get`；页面必须展示 `pending / running / completed / failed`，失败只展示业务化说明，不模拟预测成功。
- Content 主链 remock 清扫范围包括：`offers`、`offers/[id]`、`knowledge`、`assistant`、`brands`、`topic`、`article`、`script`、`image`、`reports`、`proposals`、`strategy-simulations`。DAM 页面本轮仍是骨架边界，不在本轮实装 DAM 后端。
- 禁止在 Content 主链中保留 `mockOffers`、`mockKnowledge`、`mockAssets`、`mockGenerated*`、`Mock 数据兜底`、失败后“模拟成功”、硬编码 `offer_1` 或硬编码“泽山生态”作为真实业务数据。

## 策略仿真与学习闭环 v0.2

- 仿真评审通过 `/api/v1/strategy-simulations/reviews` 触发或刷新，verdict 仅建议，不阻断发布。
- 学习闭环废弃互动率代理，不再使用 `TARGET_INTERACTION_RATE`、`baseline_interaction_rate`、`weight_multiplier` 作为业务口径。
- 发布回填统一使用 `PATCH /api/v1/publishing-jobs/{id}/metrics`，旧 `PUT /api/v1/publish/jobs/{id}/metrics` 返回 410。
- 有效学习样本必须具备 `cost > 0`，且提供 `revenue` 或 `conversions`；conversions-only 时使用 `Offer.conv_value_cny` 推算 revenue。
- `strategy_learning_weights` 为 `workspace_id + offer_id` 单行粒度，平台校准结果存入 `platform_multipliers / platform_roi_deltas / platform_sample_counts` JSON。

## 发布执行层边界

- 当前 `/api/v1/publish/*` 只覆盖 Content 内部 review / dispatch 编排、飞书审批 / 机器人 / 通知类通道，以及发布任务状态机；它不等于国内公域平台公开账号自动发布。
- 当前 `/content/publish` 路由在用户语义上应被视为 `发布中心`。当前代码“完成”只代表内部发布账本、确认 / 驳回 / 重试、手工 ROI 指标回填和历史查询可用，不代表已实现小红书 / 公众号 / 视频号直发。
- 后续 `/publishing-executors/*` 只作为外部执行层的控制面 API 预留语义；产品与运营仍从 `/content/publish` 进入统一发布入口，页面不会另起第二套发布工作台。
- 国内图文种草链当前产品能力只覆盖小红书和公众号的真实草稿创建。两者统一使用账号级持久 Chrome Profile、同源认证浏览器网关和 OpenCLI；普通用户只填写平台与账号名称。direct、公众号 AppID/AppSecret、Wechatsync 和自定义 bridge 仅保留后端历史兼容或未来 adapter 边界，不进入当前产品入口、readiness 或验收承诺。
- Phase F 执行层固定口径为：Content 调 CLI、`publishing_jobs` 为主账本、`TaskRun` 为执行队列、Workspace 平台账号使用独立 `platform_accounts` 模型和 `/api/v1/platform-accounts` API、成功摘要进 `remote_refs.external_execution`、失败 / 调试摘要进 `last_error`；不要把账号塞进 `publishing_channels`，也不要另起平行发布入口。
- `/api/v1/publishing-executors/*` 是后端控制面，只负责提交执行、查 TaskRun、取证据和触发内容表现同步；产品与运营侧统一入口仍是 `/content/publish`。
- Phase F/G 当前执行口径为：`publish.external.execute` 先创建 `TaskRun`，真实 OpenCLI 只创建草稿；`draft_saved` 必须由本次任务唯一新增的真实 remote id、平台草稿状态和脱敏证据共同确认。零候选、多个候选、时间或状态不可确认时写 `failed/manual_required`，不得按同标题旧草稿或合成 URI 标记成功。
- Phase G+ 固定口径为：DAM 未落地的兼容期不调用 DAM，`publishing_job` 允许无 `review_channel_id` 并在提交事务内显式落为 `review_status=delivered / approval_status=confirmed / dispatch_status=not_requested`；这表示“已审核待发送”，不是 DAM 审核成功。未来 DAM 启用后，审核引用写入 `remote_refs.dam_review`，仅由真实 `approved/rejected` 回调更新审批状态，调用失败不得自动确认或触发 executor。平台账号登录/验证复用 `platform_accounts.credential_meta / last_verified_at / last_error` 和 `TaskRun(task_type="platform.account.login|verify")`，但只有 `verify` 成功才允许更新 `last_verified_at`。
- Phase G.1 当前固定口径为：`PublishExecutionTaskParams.platform_payload` 是 worker 的平台投喂快照；产品运行时只允许真实 runner。生产或预发检测到历史 `CONTENT_EXECUTOR_FAKE=true` 必须拒绝启动，自动测试使用依赖注入 stub。服务端账本可以保留脱敏 artifact 和 remote id，但普通用户 API 与页面不得展示 remote id、stage、code、debug refs 或 CLI 原文。
- 上游仓库复用纪律：Content 继续持有企业 / 商品规范、策略改写、任务与学习闭环；OpenCLI、Wechatsync、`multi-platform-publisher` 的复用都应落在独立执行层或桥接层，不改写 Content 核心领域边界。

## 真实验收与文件追踪纪律

- `docker/content` 是本轮真实容器验收入口，compose、nginx 配置和 `.env.example` 必须出现在分支 diff 中。
- `apps/api/content/Dockerfile`、`.dockerignore`、`alembic.ini`、`requirements*.txt`、`pyproject.toml` 与完整 `alembic/` 运行链必须可追踪。
- `docs/Content/api-contracts/openapi-schema.json`、`docs/Content/content-capability-audit-2026-06-04.html` 和 `docs/playbook/browser-click-acceptance.md` 是验收证据，不得被 `.gitignore` 静默吞掉。
- 本轮允许工作区保留未提交业务代码；不要自动 commit，不要把“可追踪”误解成“已提交”。

## 2026-07-14 OpenCLI Profile 草稿闭环补救口径

> 2026-07-17 supersession：本节中关于公开内容补抓、候选绑定、自动指标读取和 24 小时轮询的描述仅用于解释历史实现与记录，不再是受支持产品能力。账号级 Profile、登录验证、一次草稿写入、同 Profile handoff、证据留存和禁止直发仍有效；草稿后的受支持路径改为用户人工发送、`user_confirmed_sent` 和手工累计指标。

- 本节 supersede 本文之前关于公众号 AppID/AppSecret、Wechatsync 主路径和前端直发入口的描述。MVP 统一为云端 Chrome Profile + OpenCLI 草稿：普通用户只填写平台账号名称，不填写 AppID、AppSecret、Token、Cookie、Profile 路径、远端 ID 或 Wechatsync 配置。
- Profile 内部固定按 `workspace_id/platform/account_id` 持久化。登录 handoff、验证 TaskRun、草稿 TaskRun 必须使用同一 Profile；browser worker 不得再固定使用 `/profiles/browser-runtime`。
- 小红书通过 noVNC 官方网页登录/扫码，验证使用已安装 OpenCLI 的 `xiaohongshu login`、`whoami`、`creator-notes`；草稿使用 `publish --draft` 和 `drafts`。公众号通过同一 Profile 官方网页扫码，验证使用 `weixin drafts`，草稿使用 `weixin create-draft` 和 `drafts`。不臆造不存在的 `weixin login` 命令。
- Wechatsync、`WECHATSYNC_BRIDGE_BIN` 和公众号官方 API 本轮不参与 MVP readiness 或执行，只保留未来 adapter/兼容边界；自定义 bridge 不得被当作标准 Wechatsync CLI 使用。
- 发布中心只显示并创建草稿。前端隐藏直发入口；后端旧 direct 接口保留兼容，但不作为 capabilities 产品能力或文档承诺。草稿成功必须有真实 remote_id、平台状态和证据，缺失时失败或人工处理，禁止占位成功。
- 账号级登录、验证和草稿使用现有 TaskRun 数据库锁串行执行；每个活动账号使用独立 Display、Chrome、x11vnc、CDP 和持久 Profile，默认单 worker 最多 4 个会话。容器重启后按同一路径恢复，不允许新账号切换或覆盖其他账号画面。
- noVNC 不发布宿主机端口，x11vnc 禁止 `-nopw`。`/browser-handoff/open` 的签名 token 必须绑定发起用户/workspace/account/TaskRun 且只能消费一次；此后页面和 WebSocket 通过同源认证网关持续校验短期会话 cookie，15 分钟空闲或 30 分钟绝对时限后关闭。公开 `/browser-handoff/validate` 和 `CONTENT_BROWSER_RUNTIME_PUBLIC_URL` 均已废弃。
- Chromium DevTools 只在账号 worker 内监听 loopback；API 通过每个 slot 独立、仅 Docker 内网可达的 CDP relay 检查账号级活性。relay 与 Chrome/VNC 同生同灭并纳入回收，CDP 与 VNC 均不得发布宿主端口。
- 旧 `api_token`、cookie、manual、旧 browser_profile 账号及其关联登录/执行记录由一次性显式清理任务删除；内容本体和工作区数据不删除。没有真实平台账号时，扫码登录、验证和 remote_id 草稿验收标记为外部配置阻塞，不使用 mock/fake runner 替代。2026-07-15 当前 workspace 已使用“小红书验收账号”完成真实扫码、验证和一次草稿任务提交；最新 TaskRun `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20` 最终失败，主账本没有 `external_execution`、remote_id 或证据。平台侧草稿是否实际创建仍不可确认，在状态账本修复并完成平台侧核验前严禁再次提交，避免重复草稿。
- 能力 readiness 不得用布尔配置或公网 URL 格式伪装为 worker 已就绪：browser worker 通过共享 `/profiles/.content-worker-readiness.json` 写入新鲜心跳，API capabilities 检查 OpenCLI、Chromium、Xvfb、x11vnc、Profile 可写和认证网关；前端再通过现有 `publishApi` 探测同源网关。任一项失败时新增账号入口保持不可用。
- 普通用户账号创建 DTO 只接受平台和账号名称，workspace 来自认证上下文；PATCH 只允许改账号名称，启停和删除使用显式动作。公开响应不返回 auth_type、credential metadata、权限 JSON、凭证键、Profile、remote id、错误 code/stage/debug refs 或 CLI 原文。
- `CONTENT_EXECUTOR_FAKE` 不再选择产品 runner；生产/预发发现历史开关为 true 时拒绝启动。测试必须显式注入 stub。草稿执行在账号锁内先读取平台草稿 ID，再创建并每 3 秒轮询最多 60 秒；仅唯一新增且标题/时间窗口/平台草稿状态匹配时成功。验证最长有效 24 小时，每次草稿前必须真实轻量复验。
- 2026-07-15 对最新失败 TaskRun 做只读平台复核：`opencli xiaohongshu drafts` 返回两个同标题候选 `s:530a2858-ec94-4cc4-a6a7-53af5c734bb7`、`s:dd26a4b9-d5c0-4777-b822-b3bcca19a3d0`，但两者 `updated_at` 为空、`type=image`，且没有可确认的草稿状态；临时使用官方 OpenCLI 1.8.6 复核仍得到完全相同字段。前三次历史 TaskRun 均在草稿读取或发布命令阶段失败，只有最新任务进入成功发布后的轮询；该历史 artifact 未持久化创建前基线，因而无法把两个候选唯一归因到本次任务。当前代码已让后续 artifact 在成功、歧义和超时分支均保存 `baseline_ids`，但不得把 `drafts` 命令上下文、`s:` 候选或同标题匹配放宽为成功证据。
- 2026-07-15 新增公众号验收账号记录，真实验收范围限定为该单一浏览器账号的只读草稿箱、已发送内容和后台统计；禁止直发。容器 OpenCLI `weixin drafts` 原生只返回 `Index/Title/Time`，当前 worker 无 Wechatsync bridge；本变更增加本地 adapter override，尝试从同一草稿卡片 DOM 提取 `appmsgid`、编辑链接、状态和时间，提取不到则保持 `manual_required`。内容表现 DTO 新增嵌套 `clicks`，views/likes/comments/shares/saves/collects/follows/clicks 不映射为顶层 impressions/interactions，不进入 ROI。
- 公众号草稿 payload 必须显式携带规范化 `creation_kind` 与原始 `creation_type`。当前精确映射只有：`article -> article`，`plain_text/text_post -> plain_text`；`script`、`script_article`、`script_video`、`script_text_post`、`topic`、`image`、`general`、`blog_post` 和其他自由字符串没有公众号草稿业务契约，必须在任何平台写命令前明确失败，不得按前缀或正文形态静默转成 `official_account_article`。
- 当前安装 OpenCLI 1.8.4 仅提供 `weixin create-draft` 图文草稿命令，官方 API 兼容实现也仅调用 `/draft/add` 的 `articles[]`；两者都没有独立纯文本草稿能力。公众号 `plain_text` 因此返回 `manual_required/unsupported`，不调用图文草稿 adapter。`article` 继续复用现有 payload builder、TaskRun、`publishing_jobs` 和 artifact manifest，但必须在执行前具备可上传的本地封面；缺封面不读取基线、不调用 `create-draft`，避免生成平台可见但不可发表的伪成功草稿。
- OpenCLI `create-draft` 原生 JSON 的 `status=draft saved` 才表示页面观察到保存成功并允许进入既有 baseline/list/detail 确认轮询；`status=save attempted, check browser to confirm` 只证明点击尝试，必须落为 `manual_required` 并保留脱敏 artifact，不得继续自动确认或写 `draft_saved`。真实回归只读复用既有公众号 `appmsgid=100000001`，严禁再次调用 `create-draft`。
- 2026-07-16 12:10 CST 已在当前 worktree 的 `content-worker` 内复用公众号验收账号同一持久 Profile，只读执行 `weixin draft-detail --id 100000001`；平台返回同一标题、`id=100000001`、`platform_confirmed=true`、原生 `status=draft`、稳定编辑 URL 和 `platform://weixin/draft-detail/100000001` 证据引用。该复核未调用 `create-draft`，仅证明既有草稿详情 adapter 与稳定平台 ID 可用。
- 2026-07-15 实证补充：worker 重建后 OpenCLI daemon/extension 已重新连接；原适配器在真实草稿页显示“暂无素材”时把 `weixin drafts` 与 `weixin sent` 错误返回为 `EMPTY_RESULT`，会阻断空账号验证和第一次草稿基线。当前本地覆盖已改为认证成功时返回 `[]`，并新增同 Profile 的只读 `draft-detail`/`stats`；空列表不产生平台 ID 或成功证据。唯一历史 job `64aa2839-104a-4923-a1ac-159328a3452a` 是小红书且已有 `DRAFT_CONFIRMATION_TIMEOUT`，不得复用于公众号。
- 2026-07-15 22:28 CST 后续真实验收已通过正常 Content 审核兼容链创建公众号 publishing job `cda118a4-8497-4819-a54b-f054e77582a9`，并提交唯一草稿 TaskRun `5d8c79fa-7494-46b9-8fe8-07f18b776094`。任务最终为 `DRAFT_CONFIRMATION_TIMEOUT`，artifact 的创建前基线为空，轮询后平台返回一条同标题、`更新于 14:28`、`图文内容不完整` 的草稿卡片，但 `id/status/url` 均不可确认；平台草稿箱仍保留该行，已发送列表为空。只读复核同时发现本地 `weixin/drafts.js` 覆盖因未转义的嵌套模板字面量无法被容器 Node 20 解析，OpenCLI 因而回退到内置适配器，只输出 `Index/Title/Time`。在覆盖修复并从同一现有草稿取得稳定 `appmsgid`、草稿状态、平台时间和证据前，公众号也严禁再次提交；不得凭唯一标题或 14:28 文案补写成功。
- 2026-07-16 收口审计发现 `content_executor_artifacts` 原先只挂载到 worker，导致 API 的只读 confirmation/reconciliation 入口看不到 worker 已保存的源 manifest。当前部署口径固定为：worker 对现有 evidence volume 读写，API 在同一路径 `/app/executor-artifacts` 只读挂载；不得复制 manifest、改用数据库拼接 baseline，或创建第二套证据目录。
- 共享卷修复生效后，TaskRun `4fe90b6f-0b63-4b2b-a18b-05beb69a4a20` 的源 manifest 被确认只有两个同标题写后候选，没有 `baseline_ids` 或等价创建前快照；通用 reconciliation 因此继续以 `source draft evidence has no baseline_ids` 拒绝。除非产品负责人明确批准带 actor 审计的一次性历史本地确认规则，否则 2.16 必须保持未完成，不得合成 baseline 或补写 `local_draft_saved`。
- 2026-07-16 真实发布中心复验发现：公众号已有 pending 公开轮询 TaskRun，但账本仍显示“公开核验未开始”。当前口径要求所有平台的只读 poll 在成功入队后即通过既有 `remote_refs.external_execution.public_observation_status` 写 `running`；不得覆盖已成立的草稿状态、remote ID 或证据历史。
- 2026-07-16 准备公众号人工发送 handoff 时发现新 login TaskRun 的初始响应会短暂读取账号上一次已消费链接。公开 TaskRun DTO 现在只在 `credential_meta.last_task_run_id` 等于当前 TaskRun、当前 params 未记录 `handoff_consumed_at` 且 `expires_at` 仍有效时返回 handoff；pending、跨 TaskRun、已消费或过期链接一律隐藏。
- 2026-07-15 业务链路更正：当前 workspace 虽没有 `publishing_channels`，但正常内容工坊入口 `POST /api/v1/review-list/submit` 已复用 `create_compatibility_approved_job`，在 DAM 未落地兼容期合法创建 `review_channel_id=null / review_status=delivered / approval_status=confirmed / dispatch_status=not_requested` 的“已审核待发送”账本；公众号草稿验收必须从该入口取得真实 publishing job，不得调用仍要求真实渠道的兼容 `POST /api/v1/publish/jobs`、创建 mock channel、直接 SQL 插入或绕过审核状态。
- 2026-07-15 公众号闭环验收补充：用户已授权在只读基线与幂等检查后创建恰好一个公众号草稿；Content 禁止直发。草稿取得完整平台确认后，由用户在公众号后台手动发送，随后 Content 仅以已确认平台标识做已发送内容发现和指标读取。完整 `remote_id` 与 evidence refs 只保留在服务端账本，普通用户页面只显示业务状态、时间、摘要和证据存在性。
- 2026-07-15 冷启动数据审计：原 `openlucid-dev` 数据库和历史 `content-postgres-1` 均为空；真实可复用存档位于 `strategy_sim_roi_v2_content_pgdata`。安全迁入只允许白名单 3 个真实 Offer 及其知识、文案素材、商品 BrandKit、策略单元，排除所有 `acceptance-*`、用户、Workspace、配置、Creation、PublishingJob、TaskRun 和平台账号历史。完整口径见 `19-真实冷启动数据安全增量迁入方案.md`；全量 `--apply` 的 TRUNCATE 模式仍禁止直接执行。
- 2026-07-15 用户确认后已完成安全增量迁入：新增 3 Offer、4 Knowledge、2 文案 Asset、1 商品 BrandKit、3 Color、2 Font、3 Strategy Unit，0 删除/0 冲突；平台账号、TaskRun、Creation、PublishingJob 数量未变化。浏览器商品列表和详情已显示真实数据；同步修复 BrandKit 显式 Offer scope 被 workspace filter 错误排空的问题。

## 2026-07-18 真实回放缺口与后续 OpenSpec 口径

- `ISSUE-16 / STUDIO-01` 不再表述为 BrandKit/Memory 全链路缺失。原始 OpenLucid 与当前 Content 都保持分层注入：BrandKit 的 `brand_voice` 由 `resolve_brand_voice()` 单独进入 Topic/Script 生成调用，Memory 由 `surface` 规则进入 Script/Image prompt；统一 context-preview 只提供 Offer/Strategy/Knowledge/Asset 摘要。后续只补 preview 的摘要、数量、解析/注入状态和可复核证据，不重复实现底层 prompt。
- `ISSUE-17 / STUDIO-01` 采用单一事实归属：生成结果和选题历史复用同一个 `topic_plan_id`，不创建第二对象，也不在两个区块完整复制同一事实。
- 图片 Provider 前置采用 Right Codes OpenAI Images-compatible 异步路径：提交固定 `POST /draw/v1/images/generations`、`async=true`，任务查询固定使用站点级 `GET /v1/tasks/{task_id}`（不得带 `/draw`），默认 `gpt-image-2`、模型可配置覆盖；三条既有文生图/参考图/refine 路径复用 ImageProvider、ImageJob 和 Asset，不改前端。密钥只由运行时 channel_secrets Fernet 封装/out-of-band 注入，不进入 `.env`、文档、种子数据、截图或日志。
- 本轮允许 `acceptance-` disposable Content fixture，但必须通过现有 API/服务或测试工厂优先建立，按精确 ID 复读、留证、清理；不伪造平台 remote ID、平台发送、Provider completed 或真实账号事实。
- 真实小红书/公众号账号在新的回放 change 中只读核查，不创建新草稿、不代人工发送、不恢复旧 public poll/candidate/metrics 自动链。当前支持路径仍是人工发送后记录 `user_confirmed_sent`，再通过现有 metrics PATCH 保存手工累计快照；旧 `add-platform-draft-confirmation-metrics-loop` 的自动化任务仅作为历史 superseded/blocked 记录。

## 2026-07-18 `fix-content-workshop-studio-replay-gaps` 实施口径

本段绑定问题矩阵中的 `ISSUE-09/10/12/13/14/15/16/17/18/19/20/21/22/27/28`，只覆盖 `WORK-03`、`OFFER-07`、`BRAND-04`、`KNOW-03`、`KOL-02`、`STUDIO-01~05`。`ISSUE-16` 是分层 `context-preview` 契约缺口：预览可以返回 Offer/Strategy/Knowledge/Asset 的安全摘要，以及 BrandKit/Memory 的可用性、解析状态、计数和适用 surface 注入状态；不得返回原始 brand voice、memory 文本或完整 prompt。四个 Studio 不复制一套 BrandKit/Memory 能力：BrandKit 继续复用 `resolve_brand_voice()`，Topic/Script 按既有边界注入；Memory 继续按 `surface` 规则注入 Script/Image，缺失层显示 absent/not_applicable，不能从 stale state 补齐。

Topic Plan 的结果区与历史区只引用同一个 `topic_plan_id`；结果区保留一份 canonical full presentation，历史区最多显示同 ID 的入口/状态，不按标题去重，也不生成第二事实。图片链路只复用现有 `ImageProvider`、`ImageGenerationJob`、`Asset` 和前端 `imageGenerationApi`：Right Codes 提交使用 `/draw/v1/images/generations`、`async=true`，轮询使用站点级 `/v1/tasks/{task_id}`，默认 `gpt-image-2` 且允许配置覆盖，文生图、参考图和 refine 统一经过同一 ImageJob/Asset 链并做有界轮询。Provider 未 ready 时保持阻塞，不使用 placeholder completed job；密钥只由运行时注入。

`supplemental`/`qr` 临时上传以精确 `upload_id` 删除，覆盖移除、失败、取消、模式切换和刷新后的 TTL 清理；永久 Asset 不受影响。受影响矩阵回放固定记录：真实请求、持久化复读、失败/取消/空态、精确清理和浏览器证据，且只允许 `acceptance-` disposable Content fixture，不写真实平台账号、不改写历史事实。

### 2026-07-18 targeted replay continuation

- STUDIO-01 真实 cookie 回放发现并修复成功态 `TopicContextPreviewCard` 被错误条件隐藏；当前 DOM 显示 BrandKit `未配置 · 0`、Memory `当前环节不适用 · 0`，不含 raw voice、Memory 或 prompt。disposable Topic Plan 生成、刷新、同一 `topic_plan_id` 复读和删除后缺失复读闭合。
- STUDIO-02 disposable Creation 真实生成并 GET 复读；空 cover suggestion 会清除旧 brief，显示“暂无可用封面建议”和重试，重试仍保持真实空态，Creation 已精确删除。
- STUDIO-03/04 使用 `acceptance-workshop-script-*` Offer 经既有 batch API 创建 disposable structured Script Creation，并由真实 worker 执行 `predict.oransim`；unsupported platform 保持 TaskRun/Creation `failed`，刷新后的历史区显示稳定中文而不直出底层英文。浏览器完成段落保存、B-roll 素材匹配、评分和删除；Creation DELETE 后 Creation、Offer、关联 TaskRun 均精确复读为缺失。失败事实只在用户明确删除 disposable Creation 时清理。
- STUDIO-05 未配置错误已改为稳定中文。Right Codes 官方契约确认站点级任务路径为 `/v1/tasks/{task_id}`，完成响应可为无 `status` 的 Images `data` shape；两者均已加入 adapter 回归。真实 `gpt-image-2` probe 提交后在 30 次有界轮询中 timeout，未形成 completed/ImageJob/Asset 证据，Provider readiness 继续阻塞。
- 浏览器安全策略拒绝本地 supplemental 文件上传，且截图能力两次超时；不得绕过。因此 upload UI/screenshot 证据保持缺口。审计 fixture 最终 `residual_ids={}`；全局 TaskRun 是动态队列，不再进入静态 baseline manifest，fixture 自身 TaskRun 仍按 exact entity predicate 清理和复读。
- 最终续播新增闭环：WORK-03 的 Creation/job 先 GET `200`、DELETE Creation `204` 后两者均 `404`；OFFER-07 的详情与三个 recommendation/coverage GET 均 `200` 且推荐为空时 `total=0`；KNOW-03 的 detail/list/delete/缺失复读一致；KOL-02 修复浏览器原生 `max` 先于 React handler 拦截的问题，输入 `80` 现在显示字段级 0–1 错误且 fetch/XHR 记录为空。所有 disposable fixture 均精确清理且无关基线不变。
- 最终当前 worktree 栈重启后 API/PostgreSQL/Oransim/noVNC 健康、Nginx 页面 `200`；后端 `264 passed, 2 skipped`、前端静态 `148 passed`、typecheck 通过。Right Codes runtime key presence 仍为 `UNSET`，所以 5.2/5.4/6.2 保持未完成，不 archive。

## 2026-09-09 DAM joint follow-up

`implement-dam-side-content-integration` strict validation passes. Live Compose has 8 healthy services and no Redis. Runtime OpenAPI probes report DAM 36 paths and Content 245 paths; the frozen `dam-content.v1` fixture matches all D-01～D-08/upload/C-01/C-02/C-04 route-method pairs. C-03 uses `/api/v1/publish/jobs/{job_id}` at runtime; `publishing_job_id` is only the fixture placeholder name. DAM parity tests pass 15/15. A fresh Golden Seed real-mode submission remained pending during bounded polling, so no new approval/rejection/retry/browser evidence was recorded. 4.9, 10.7, 10.8, 10.9 and 10.10 remain joint gates; no mock, stub, manifest digest or hash gate is used to claim completion.

## 2026-09-09 fresh real rerun result

Rebuilt the stale Content API image and restarted the existing worker. Golden Seed real-mode acceptance now completes for both source and clone Workspace: C-01 `confirmed`, dispatch remains `not_requested`; repeated DAM media reference returns one Content Asset and cross-Workspace read is 403. Finished-video D-06/D-07/D-08 and C-02 deletion/replay also complete with real MinIO/HMAC/RequestReceipt evidence. Reject, local Compose stop/recovery, stale-version no-regression, four-role browser, IAM management, monitoring canary and production sign-off remain unverified and must stay open.

## 2026-09-09 current acceptance policy supersession

The current acceptance scope uses Golden Seed as the real IAM and four-role Cookie source. A separate external IAM account delivery is not a blocker when the database projection and HttpOnly Cookie evidence are available. Firefox and WebKit execution are optional coverage and are not acceptance blockers; Chromium remains the required browser path for the current gate. Monitoring-stack wiring, canary approval and rollback authorization are post-stable operational work and are deliberately deferred; they must not be configured or used to block the DAM implementation gate before stable production testing.

This supersedes only the current gate interpretation; historical rows remain audit evidence. No task is marked complete without its stated real evidence. The active next work is the remaining C-01 bounded failure/recovery and stale-version coverage, the strict provider diff closure, and the Chromium Golden Seed browser replay. This change has no task `12.7`; no fabricated task number is added.

## 2026-09-10 10.8 scope decision

10.5 is closed by live OpenAPI/provider parity and real dual-Workspace C-01～C-04 traffic. 10.8 is closed by the fresh Golden Seed Chromium matrix for source/clone workspace_admin, source/clone content_user and super_admin using real HttpOnly Cookies and dam-proxy authorization; Firefox/WebKit are optional coverage and non-blocking. Remaining 4.9/10.7 failure replay and stale-version no-regression evidence stays open.


## 2026-09-10 local outage scope

C-01 outage recovery is limited to local Compose stop/recovery. Existing outbox event `e183baf8-00a6-4355-8b85-d5947e8cd76c` remained the same event, then delivered at attempt 2 after Content API/worker restart. The finite delivery matrix is timeout, 429/5xx, and permanent 4xx. 10.7 uses stale-version no-regression; production outage drills, monitoring, Canary and rollback remain outside this implementation gate.



## 2026-09-10 4.9/10.7 closure

4.9 与 10.7 已按当前裁决关闭：真实 Compose/Content API 完成 approve、reject、重复/迟到 callback、Content stop/start 后 outbox 原事件补发；429 仅由既有 worker 错误分类合同测试覆盖。真实 callback 旧 `task_version=1` 重放到已确认 `task_version=2` 后返回 stale 语义且保持 confirmed/version 2。部署 rollback 与生产授权不属于本实现 Gate。

## 2026-09-10 implement-dam-side-content-integration audit

OpenSpec strict validation 通过，任务 85/87 完成。当前已完成项覆盖 DAM D-01～D-08、Content C-01～C-04、IAM/HMAC、迁移、Compose、OpenAPI、MinIO、双 Workspace、真实 callback/replay、D-06～D-08 和 Chromium 四角色 Cookie/dam-proxy 验收。审计报告与矩阵见 `openspec/changes/implement-dam-side-content-integration/verification-report-20260910.md`、`acceptance-matrix.md`。

未完成仅 10.9 real-mode preflight/canary 与 10.10 compatibility removal/contract migration/production sign-off，归类为延期运维/发布项，不回退已完成实现任务。缺少 manifest 文件或外部摘要、Firefox/WebKit、Redis、普通文件 hash 均不是当前阻塞；数据库 binding/capability projection 是运行时唯一事实。不得用 mock/stub/compat 冒充真实通过。

## 2026-09-10 code-level security audit

当前代码读取发现需在生产发布前处理的实现风险，详见 `openspec/changes/implement-dam-side-content-integration/code-audit-20260910.md`：

- CRITICAL：`media/videos/scripts/proposals` 的部分写路由仍通过 `require_dam_role` + `ServicePrincipal` 兼容链，未统一取得 signed Actor；IAM actor 管理端点只有 HMAC，缺少管理者授权、Workspace 约束和审计，并可反向创建/修改 DAM 用户与 Workspace projection。
- HIGH：OSS callback 校验恒定返回 false 但旧 callback 路由仍可达；Compose 固定 PostgreSQL/MinIO 默认凭据并暴露宿主端口；CORS 固定且 method/header 全放行，chunked body 无大小门禁。
- MEDIUM：DAM README 仍宣传本地注册/JWT/直连和旧 debug 路径；视频 snapshot/multipart 存在恒为空或返回下载 URL 的技术债。

这些问题不能用当前测试绿灯、mock/stub 或历史 evidence 抵消；在修复或明确隔离前，DAM 仅可视为实现审计未闭合，不应宣称生产安全。

## 2026-09-10 security boundary remediation

DAM HMAC requests now extract the signed actor from the canonical query/body and `require_dam_role` rechecks the active User/WorkspaceMember capability for every service-routed write. A HMAC service principal no longer receives implicit `dam_admin`; missing or disabled actors fail closed. DAM IAM mutation endpoints return `CONTENT_IAM_AUTHORITY`; Content remains the projection authority. The legacy OSS callback route was removed; uploads use S3-compatible policy/confirm. CORS origins are environment-configured, methods/headers are allowlisted, and chunked request bodies are buffered and bounded before routing.

## 2026-09-12 技术债审计收口范围

本轮只处理技术债审计中非发布门禁阻塞。Compose `content-api` 与独立 `content-worker` 固定使用同一 Compose PostgreSQL URL；worker 从仓库内 `apps/api/content/Dockerfile.browser` 构建，复用 `/profiles/.content-worker-readiness.json` 和唯一 worker instance，API 依赖 worker healthy/readiness 后再启动。宿主 `DATABASE_URL` 不得覆盖 worker，测试入口显式固定工作目录、`PYTHONPATH` 和目标 Compose 数据库（本地端口 `55444`），禁止误连 `ship`。

当前事实：DAM Alembic migration 为 `011`，当前源码挂载到现有 DAM runtime image 生成的 source OpenAPI 与 live runtime 均为 `36 paths` 且对象递归 diff 为 `0`；历史 48 项仅是宿主生成器与旧 immutable image 的 metadata 差异。fresh immutable image rebuild 的 Docker/package source timeout 属于部署残余风险。Content live OpenAPI 在 real-mode worker readiness 成功后生成。IAM 写 HTTP 面保持 `CONTENT_IAM_AUTHORITY` 拒绝，DAM 未挂载 JWT/注册/Workspace 管理路由；必要迁移代码保留在迁移边界。10.9 real-mode/canary 与 10.10 compatibility removal/production sign-off 继续是延期发布门禁，不在本轮处理。

## 2026-09-12 independent audit remediation closure

`/api/v1/creations` normalizes legacy prediction projection statuses before Pydantic serialization, so page sizes 50/100 cannot fail on historical rows. Offer-backed KB QA and Topic Studio routes perform `ensure_offer_access` before context/provider work. DAM browser requests remain Content Cookie/SSE credentials through the existing request layer. Provider adapters preserve NotFound versus retryable/terminal failures; worker tasks remain failed/retryable instead of completed on provider exceptions. Content IAM account/workspace authority changes now clear local DAM binding enabled/verified state before commit; the existing audited ETL is the only re-enable path and the resolver remains fail-closed. 10.9 and 10.10 remain deferred release gates.

### 2026-09-12 continuation verification

`openspec validate implement-dam-side-content-integration --strict` 与 `docker compose config --quiet` 通过。DAM 全量 `56 passed, 2 skipped`，Content 全量 `530 passed, 8 skipped`；DAM PostgreSQL 迁移/并发 `2 passed`，Content PostgreSQL `3 passed`。真实 Compose HTTP 复核确认 `/creations?page_size=50`、上传策略、创建/送审返回 200/201，跨 Workspace Offer/KB QA 返回 403；`dam.alembic_version=011` 且 media-script source 约束已复读。Chromium Golden Seed 脚本使用真实私有凭据完成四角色加 super_admin `5 passed (7.3s)`。Content/DAM fresh image rebuild 均实际尝试；Docker Hub metadata/package source timeout 阻止 immutable image replacement，但不影响同一 runtime source/live OpenAPI diff 0 的 API 合同结论。10.9、10.10 仍为延期发布门禁。

随后使用当前源码挂载到现有 DAM runtime image，在同一真实运行时生成 source OpenAPI，与 live OpenAPI 对象级 diff 为 `0`（两者均 36 paths）；此前 48 项仅是宿主生成器与旧 immutable image 的 metadata 差异，不再视为合同漂移。fresh immutable image rebuild 的 Docker/package-source timeout 仍是部署残余风险，不阻断当前 API 合同验收。

## 2026-09-12 round-2 re-audit addendum

当前源码复核新增 R2-00 outbox 事务边界、R2-01 Docker package-source build blocker、R2-02 stale Cookie-only static assertion、R2-03 worker health coverage。未把旧镜像结果升级为当前源码通过；未登录 Content 请求真实返回 401，Content 容器环境为 development 且 `DISABLE_AUTH`/`ALLOW_OPEN_ACCESS` 未开启。当前源码 DAM HTTP 的 HMAC replay/expiry/signature、cross-workspace、D-01 actor、tag idempotency 和持久化响应已复核。待 fresh immutable Compose 成功后，才可复跑双 Workspace Cookie、上传/确认、审批、成片、脚本、商品导入、企业生图和 API Key 配置。


### 2026-09-12 Build retry correction

DAM Dockerfile 保留所有既有依赖版本，仅为 pip 安装增加 120 秒超时与 10 次重试。宿主与独立 Python 3.11 容器已成功解析 `boto3==1.35.99`，原阻塞归因为包源瞬时超时/空响应；待 clean recreate 成功后再升级 Compose 真实验收结论。

本轮已完成 R2-00 Outbox 短事务 claim、事务外 Content 投递、lease_token 条件更新及 HTTP 429/5xx/永久 4xx 分类；DAM Outbox 与 gateway 回归测试 `10 passed`。R2-02 Cookie-only SSE 静态合同已修正，前端静态测试 `195 passed`。真实 Compose crash recovery 仍待镜像重建后复验。

R2-01 已完成：DAM 四个镜像通过阿里云 PyPI 源成功构建，固定版本 `boto3==1.35.99` 与 `pydantic-core==2.27.1` 均安装成功；`dam-migrate` 退出 0、`dam-api` healthy、`dam-worker` 与 `dam-folder-worker` 已启动。Compose/Dockerfile 支持 `PIP_INDEX_URL` 覆盖企业镜像，后续构建优先复用依赖层缓存。

### 2026-09-12 Chromium correction

使用前端 internal proxy（浏览器不直连 Content/DAM）重跑当前源码前端与当前源码 Content，Golden Seed Chromium 5/5 通过；证据 docs/audits/evidence-20260912-independent/chromium-source-round2-corrected.txt。此前 source browser timeout 来自错误的 direct-backend 开发变量，不作为产品缺陷。

### 2026-09-13 current-source audit verification

当前源码已关闭 DAM 前端 no-op、media/video DTO 漂移和 Content DELETE proxy 缺口：脚本创建/审核/删除、素材删除、成片审核/下载均复用既有 `damService`/Content proxy；无合同的文件夹创建、批量下载控件已移除。前端 static `195 passed`、typecheck 通过；DAM 定向 13 passed，Content DAM fixture+adapter 18 passed；Content 静态 OpenAPI 已由当前 runtime 同步并纳入 media/video DELETE，Compose config 与 OpenSpec strict validate 通过。shooting-status 写入因当前 Script 模型无持久字段继续延期；10.9/10.10 为明确延期发布门禁。


## 2026-09-13 当前容器独立审计（优先于历史段落）

当前报告：[technical-debt-audit-20260913-current.md](../audits/technical-debt-audit-20260913-current.md)，证据目录：`docs/audits/evidence-20260913/`。现有 Compose 健康、Content/DAM 测试、OpenSpec strict、source/live OpenAPI diff、HttpOnly Cookie、Chromium 页面和真实 DAM 上传已通过；DeepSeek provider switch 后 Golden Seed verify、文本/视觉调用、Chromium 脚本 200 和真实图片任务 completed。workspace_admin API 凭证读取按合同 403；初始共享库污染已由显式 seed build 恢复为 2 Workspace/5 users。

当前未关闭债务：配置邮箱运行时提升 super_admin、AI tagging 外部调用租约、folder download 外部 I/O 事务边界、frontend runner non-root、运行容器 MinIO console 端口漂移和历史 OpenAPI 数量索引漂移。发布门禁、Firefox/WebKit、监控/Canary/生产签署保持延期，不作为本轮实现阻塞。

前端独立复核补充：当前登录页仍预填验收账号密码（AUDIT-20260913-08）；设置页直接访问仍渲染 API Key 表单，后端对 workspace_admin 返回 403 但前端边界未拒绝（09）；DAM 素材/成片加载失败显示为空列表（10）；成片上传成功后未回读列表（11）；商品创建吞掉 Brand Kit 失败（12）；文件夹层级压平（13）；API 凭证 is_approved 语义与无审批账本合同漂移（14）。详见当前审计报告，不得把静态覆盖写成真实功能通过。
后端独立复核新增未关闭项：媒体关联 PATCH Actor body/query 不一致可能 422；Script 写操作 replay_response 未接线；预签名 provider 异常被归类为不可重试 500；安全异常 envelope 缺少 meta；reconcile worker 直接记录私有 storage key。详见 AUDIT-20260913-15～19。

2026-09-13 DeepSeek provider switch 已完成：Golden Seed 的同一 LLMConfig 使用 `deepseek / https://api.deepseek.com / deepseek-flash`，同时绑定四个文本场景与 `asset_tagging/vision_llm`；双 Workspace 授权范围为 `text_llm + vision_llm`。当前工作树 seed build 已真实更新现有 PostgreSQL，verify ready；DeepSeek 文本和图片消息调用、Chromium 脚本生成 200、真实图片任务 completed。图片生成仍使用既有独立 async_image provider。当前 Content 运行镜像内 seed CLI 仍为旧字段版本，属于下次重建处理的源/镜像漂移，不影响已验证的 API runtime。

## 2026-09-13 DAM visual provider debt（待路线决策）

DAM 当前 `ai_vision_client.py` 直连 DashScope `qwen-vl-plus`，密钥来自 DAM `DASHSCOPE_API_KEY`；Golden Seed 私有配置只治理 Content 文本 LLM 与图片生成 provider，未治理 DAM 视觉理解。Content 已有 `asset_tagging/vision_llm`、`LLMConfig`、`ModelSceneConfig`、provider authorization、加密凭据和视觉 adapter，但尚未接入 DAM UploadTask/worker/MediaTag 链路。

已选路线 B：DAM 保留任务、worker 和标签事实，由 Content 复用现有 provider/权限链路代执行；使用单一 active `asset_tagging/vision_llm` 配置、OpenAI-compatible 协议和 Workspace 显式授权。本地 Golden Seed 显式提供当前 provider 配置，未授权不回退；provider/key 继续只由 Content `super_admin` 配置。当前 `ModelSceneConfig` 不支持按 Workspace 使用不同 key，需另立需求才可扩展。非 `super_admin` 只看本 Workspace 能力状态或拒绝态，不能看到全局 provider/key/完整 endpoint；运行代码和测试不含具体 provider/model 名称。详见 `openspec/changes/implement-dam-side-content-integration/design.md` 的“DAM 视觉打标 provider 复盘与路线 B 实施合同”。

## 2026-09-13 implementation closure note

已完成路线 B 代码接线与本地验证：DAM 视觉任务仅经 Content HMAC `visual-tags` 执行，复用 `asset_tagging/vision_llm`、LLMConfig、场景、Workspace 授权和视觉 adapter；DAM 不含视觉密钥/provider/model 默认。UploadTask/FolderDownloadTask 使用 migration 012 租约，AI/folder 外部 I/O 与短事务分离，MediaTag source 为 `vision_llm`。媒体关联 PATCH 使用 body Actor；Script CRUD 保存 RequestReceipt 安全响应；storage provider transient error 为 503 retryable；异常 envelope 含 request/correlation/contract metadata；reconcile 日志脱敏。登录页空字段，设置页仅 super_admin 请求全局凭据，素材/成片错误态与上传回读、Brand Kit 部分失败、文件夹 prefix 层级和 frontend non-root 已接线。

验证：DAM 全量 58 passed/2 skipped；Content DAM 合同 5 passed；frontend typecheck 与 DAM/Content 静态集合通过；OpenSpec strict 与 compileall 通过。真实 Compose 当前仍为旧容器（MinIO 9001 运行映射尚未复读，DAM/Content 镜像未重建）；Golden Seed clean reset、migration 012 upgrade/repeat/downgrade、真实 MinIO/HttpOnly Cookie/Chromium 需部署窗口复跑，故 13.10.13/13.10.15 保持未完成。发布门禁 10.9/10.10 继续延期。

## 2026-09-13 当前复跑审计

报告：[technical-debt-audit-20260913-rerun.md](../audits/technical-debt-audit-20260913-rerun.md)，证据：`docs/audits/evidence-20260913-rerun/`。OpenSpec 结构已修正并严格校验 `46 passed, 0 failed`；DAM/Content 测试、前端静态测试/typecheck、Compose health、Alembic 011/repeat、MinIO 9000/9002 和 Chromium 页面/Cookie/素材策略请求均已重新取证。

当前仍未完成：工作树与运行镜像关键文件漂移；frontend lint 2 errors/10 warnings；Content live/static OpenAPI 14 项差异；容器 Golden Seed verify 因 Provider 私有配置不完整失败；成片真实文件 upload/confirm/review/download 未形成请求证据；主 DAM change 仍有 5 项任务未完成。发布门禁、Firefox/WebKit、监控/Canary/生产签署为延期项。
当前复跑新增关键运行阻塞：工作树已有 migration 012_task_leases.py 与 lease worker，但现有 dam-api 镜像/数据库仍为 Alembic 011，upload_tasks/folder_download_tasks 无 lease 列。健康 worker 是旧实现存活证据，不能写成租约合同通过。详见 RERUN-02A。

2026-09-14 独立审计复跑已以当前容器事实 supersede 上述旧阻塞：运行 DAM 为 `012 (head)`，Golden Seed `ready`，Content/DAM source/live OpenAPI diff 均为 0，后端和前端回归通过。独立报告为 `docs/audits/technical-debt-audit-20260914-final.md`，证据目录为 `docs/audits/evidence-20260914-independent/`。成片真实上传闭环、商品导入、企业信息、生图和 provider key 写读的完整当前点击证据仍未形成；一次全量 Chromium 复跑观察到真实 signin `429`，限流窗口后的 super_admin 单测通过。发布门禁及延期运维项保持原状态。
