主审计需发送继续审计以唤醒

## 当前 revision 收口证据（2026-08-30）

本节是本轮可签署事实；历史回执只作上下文，不替代当前证据。

- 本轮向主审计线程 `019ff6c2-5a9c-7b72-ab3b-887d385058fb` 发送完整回执被平台拒绝：`session ... is archived`；按门禁保留首尾唤醒提示，需主审计先 unarchive 后继续审计。

## Golden Seed provenance follow-up (2026-08-30)

- `content_feat_submit_adapters_goldenseed_data:/data/golden.dump` 是 PostgreSQL custom dump；`pg_restore -l` exit `0`，未列出 `assistant_memories`。
- `golden.dump` 在 disposable PostgreSQL 恢复 exit `0`：`assistant_memories` 不存在、`memory_entries=0`（legacy/accepted/candidate/rejected 均 0）、`mcp_tokens=0`（unscoped=0）、`workspaces=2`、`users=5`、`task_runs=0`、Alembic `prov1_workspace_authorizations`。
- backup 卷 5 个 dump 均在 disposable PostgreSQL 恢复 exit `0`；每个均无 `assistant_memories`，`memory_entries=0/legacy=0`、`mcp_tokens=0/unscoped=0`。Git `log -S'assistant_memories'` 仅命中代码提交，无 12+1 行级数据、授权 receipt 或 dump 文件。
- 因此没有可追溯的 12+1 cleanup rows/授权来源。未从备份恢复、未构造 fixture、未修改目标 Compose 数据库。

- 本轮目标 Compose cleanup 预检：`cleanup-assistant-pi-legacy --confirm-legacy-cleanup --expected-assistant-memories 12 --expected-legacy-memory-entries 1` exit `3`（实际 `0/0` 与 `12/1` 不符）；预检先行、未发出 DELETE。
- Contract/cleanup SQLite regression subset：exit `0`，`3 passed, 26 deselected`；覆盖 assistant2 非空旧表拒绝、精确 cleanup 成功路径及计数失配零 DELETE。
- Assistant/Memory/MCP full contract rerun with `sqlite+aiosqlite`：exit `0`，`42 passed`。

### Golden Seed / backup provenance preflight (read-only)

- Compose 声明并实际存在的 external volumes：`content_feat_submit_adapters_goldenseed_data`、`content_feat_submit_adapters_goldenseed_backup`、`content_feat_submit_adapters_goldenseed_secrets`。本轮只读使用 data/backup 卷，未读取 secrets 内容。
- `golden.dump` 为 PostgreSQL custom dump（pg_restore list exit `0`，TOC 327）；SHA-256 `263d881581b4eb3cda662cda577ef0bfc290507d1e9a5893df70ecdcd62ed1cd`。在 disposable `postgres:16-alpine` 容器 `assist-audit-pg` 中恢复 exit `0`，查询：`assistant_memories` 表不存在、`memory_entries=0`（legacy/accepted/candidate/rejected 均 0）、`mcp_tokens=0`（unscoped=0）、`workspaces=2`、`users=5`、`task_runs=0`、Alembic `prov1_workspace_authorizations`。
- backup 卷 5 个 dump SHA-256：`pre-refresh.dump`=`3f470fbed2461a4efec1e9395acb54910fadbdff953262b9ce30ada0e02db464`；`pre-golden-refresh-20260824-094622.dump`=`23ccade4831b7a4265a54d52b42c2f1950a7819fba150c0ec42655f0f88009e5`；`pre-golden-email-fix-20260824-100804.dump`=`68b656720836bcb0eeb21bf380151cba3ce00489f3b3f49c48b5e873eb021870`；`pre-final-refresh-20260824015250.dump`=`f71ec5aa9b1547078c48ff67a70aaee98d4fb66f3ed463d77ed01f1ba01f0053`；`pre-build.dump`=`e1df43b91bf8097c00877037068a3e9b669d2b723cf81b03287f939efa241183`。
- 每个 backup dump 均通过 disposable DB `pg_restore` exit `0`；`pg_restore -l` 仅列出 `memory_entries`/`mcp_tokens`，没有 `assistant_memories`。逐库计数均为 `memory_entries=0/legacy=0`、`mcp_tokens=0/unscoped=0`，无 12+1 来源。
- Git history `git log --all -S'assistant_memories'` 仅命中模型/迁移代码提交，无数据 dump、授权 receipt 或 12+1 行级来源；`git ls-tree` 未发现 dump/golden evidence 文件。
- 结论：Golden Seed curate 后的 2 Workspace/5 users/task_runs=0 只证明当前 curate 状态；data/backup dump 也没有可追溯的 12+1 cleanup rows 或授权来源。未从备份恢复、未构造 fixture、未执行目标库写入。

### 快照与目标环境 preflight

- `git rev-parse HEAD`：`11b1634eb545aa36eca30a71076eabe5a002dfd5`。
- Compose 项目：`content_feat_submit_adapters`；`docker compose ... ps` exit `0`。API、PostgreSQL、content-worker、frontend、nginx 均为运行/healthy（PI runtime 容器存在但当前为 `Exited (137)`，不计 stable live）。主机端口 18001/API、55443/PostgreSQL、18081/nginx 均可达；`GET /login` exit `0`/HTTP `200`，`GET /api/health` 未带认证返回 HTTP `401`，不是健康闭环签署。
- `docker compose ... config --volumes` exit `0`；实际 external volumes 为 `content_feat_submit_adapters_goldenseed_backup`、`content_feat_submit_adapters_goldenseed_data`、`content_feat_submit_adapters_goldenseed_secrets`（未读取或输出 secret 内容）。
- `alembic current` / `alembic heads` / `alembic upgrade head`：均 exit `0`；当前与 head 均为 `prov1_workspace_authorizations`，upgrade 为 no-op。
- PostgreSQL 脱敏 identity/计数（通过 Compose `postgres:16-alpine`，密码仅经 `PGPASSWORD` 进程环境注入）：`current_database:content_platform`、`current_user:content`；`assistant_memories` 不存在；`memory_entries=0`、`legacy=0`、`accepted=0`、`candidate=0`、`rejected=0`；`mcp_tokens=0`、`unscoped=0`；非目标当前计数 `workspaces=6`、`offers=8`、`creations=20`、`task_runs=19`、`users=7`。计数查询 exit `0`。共享数据库此前读数发生漂移，未签署非目标表不变量。
- 当前不存在同一维护窗口的 `assistant_memories=12 + legacy memory_entries=1` 来源快照、删除授权/操作人 identity、旧无 scope token 基线、备份/回滚证明或双 Workspace Cookie fixture。因此未执行 cleanup CLI（确认态）、backfill、contract destructive migration 或 token 重签；没有 DELETE/数据破坏。

### Requirement/scenario -> code -> test -> real evidence

| requirement/scenario | code | test/command | real evidence/status |
|---|---|---|---|
| 旧 Memory 只能显式、legacy-only、精确快照清理 | `app/cli.py::_cleanup_assistant_pi_legacy`；预检读取两类计数后才允许 DELETE，`MemoryEntry.status='legacy'`，accepted/candidate/rejected 保留 | `test_assistant_pi_runtime_memory.py` SQL-capture mismatch regression exit `0`; no-confirm CLI exit `2` | 当前旧表缺失、Memory 0/0，无法证明历史 12+1 或授权；未执行 destructive cleanup；`verified=blocked` |
| memory_entries expand -> backfill -> contract，旧表非空拒绝 | `alembic/versions/assistant1_pi_memory_expand.py`, `assistant2_pi_memory_contract.py` | isolated PostgreSQL migration suite previously `3 passed`; current `alembic upgrade head` exit `0` no-op at head | 本轮没有旧表/来源行，未执行本轮 backfill/contract receipt；`verified=blocked` |
| scoped MCP token 生命周期与 Workspace/tool policy | `app/mcp_security.py`, `app/models/mcp_token.py`, `app/mcp_server.py`;唯一业务 handler `app/application/app_runtime.py::run_shared_tool` | Assistant/Memory/MCP contract `42 passed`; PI runtime `11 passed` | `mcp_tokens=0`，无旧 token 基线且未签发新 token；initialize/DELETE/401 与跨 Workspace Cookie 证据缺失；`verified=blocked` |
| confirm/cancel/repeated-confirm/provider failure terminal | `app/application/assistant_service.py` metadata terminal transition；确认调用共享 `run_shared_tool` | Assistant/Content wrapper `52 passed, 3 skipped`; explicit asyncpg same; PI `11 passed` | 未有真实 Cookie/API/DB/SSE/trace action replay；`verified=blocked` |
| Assistant/Memory 角色边界 | `security_roles.py`, `mcp_security.py`, Assistant/Memory APIs | 定向合同覆盖管理员允许、content_user/越权拒绝，exit `0` | 真实四角色、双 Workspace Cookie 未建立；`verified=blocked` |
| 标准异步测试入口不继承同步 psycopg2 | `scripts/run_assistant_content_tests.py`：有效 asyncpg 原样保留，未设置/同步/无效 URL 明确选择 sqlite async fixture | 默认 wrapper exit `0` (`52 passed, 3 skipped`, `DATABASE_URL_MODE=sqlite-async-fixture-default`); explicit Compose asyncpg wrapper exit `0` (`52 passed, 3 skipped`, `asyncpg-preserved`); direct `postgresql+psycopg2` import exit `1`，AsyncEngine 明确拒绝 psycopg2 | sync failure 仅 negative evidence，不计入 tested；未静默改写显式有效 asyncpg |

### 命令回执（本轮）

| command | exit | result |
|---|---:|---|
| `openspec status --change refactor-assistant-pi-runtime-memory --json` | 0 | 72/74 complete；11.8、12.1 未完成 |
| `openspec validate refactor-assistant-pi-runtime-memory --strict` | 0 | valid |
| `git diff --check` | 0 | repository CRLF warnings only |
| default wrapper (`DATABASE_URL` unset) | 0 | 52 passed, 3 skipped |
| explicit Compose `postgresql+asyncpg` wrapper | 0 | 52 passed, 3 skipped |
| direct sync-driver negative import | 1 | `InvalidRequestError`: loaded `psycopg2` is not async |
| Assistant/Memory/MCP contracts | 0 | 42 passed |
| PI Runtime `pnpm test` | 0 | 11 passed |
| PI Runtime `pnpm typecheck` | 0 | passed |
| PI Runtime `pnpm build` | 0 | passed |
| Compose `ps`, images, health/ports | 0 | services listed; PI runtime exited 137 |
| Compose `alembic current`, `heads`, `upgrade head` | 0 | `prov1_workspace_authorizations` head; no-op upgrade |
| real-cookie Playwright `... --project=chromium` | 1 | config reported no named project |
| real-cookie Playwright without project | 1 | POST `/api/v1/auth/signin` returned `401` for configured acceptance credentials; no HttpOnly Cookie, no protected write |

### 重复能力扫描

退出 `0`。`MemoryEntry` ORM 仅 `app/models/memory_entry.py`；`McpToken` ORM 仅 `app/models/mcp_token.py`；`run_shared_tool` 仅定义于 `app_runtime.py` 并由 MCP/Assistant 调用。`mcp_server.py::run_app` 是协议/schema 适配器，业务执行委托共享 handler；`assistant_tool_registry.py`、旧 `assistant_memory.py` 已删除。Node PI 源码无 PostgreSQL、SQLite、session 或 checkpoint 依赖。未新增 client、DTO、store、token 表、ledger、confirmation table、state machine 或成功 fallback；扫描命中的通用业务 fallback/MIME fallback 不属于 Assistant/MCP 主干。

### 四态与未完成项

- `11.8`: `[ ]`; `implemented=partial`（CLI/contract 代码存在），`tested=pass`（wrapper/asyncpg/合同/PI），`verified=blocked`，`blocked=data-provenance/shared-db-drift/browser-entry`。
- `12.1 [ASSIST-CLEANUP-17]`: `[ ]`; `implemented=partial`，`tested=pass(wrapper+asyncpg)/negative-pass`，`verified=blocked`，`blocked=data-provenance/audit`。
- 唯一未完成 task：`tasks.md` 11.8、12.1。当前零行计数仅是数据库现状，不是 13 条清理完成证明。
- 唯一解除条件：在同一维护窗口提供可验证的目标 Compose/PostgreSQL identity、包含恰好 12 条 `assistant_memories` 与 1 条 `status='legacy'` `memory_entries` 的来源快照、明确一次性删除授权/操作人、旧 token 基线、备份/回滚方案和两个 Workspace 四角色真实 HttpOnly Cookie fixture；随后按 `expand -> explicit cleanup/backfill -> scoped token re-sign -> contract` 执行并记录脱敏 before/after、不变量、migration revision、MCP `initialize -> DELETE -> 401`、confirm/cancel/repeated-confirm/provider-failure 的 API/DB/SSE/trace。未满足前禁止 destructive SQL/CLI、token 重签、合成历史数据或用 HTTP 200/零行冒充 verified。

未修改主审计 handover、静态 OpenAPI、全局 matrix、browser playbook；未 archive、未 push。

主审计需发送继续审计以唤醒

## 2026-08-30 主审计返工回执补充

### 当前 revision / owner / 状态

- change：`refactor-assistant-pi-runtime-memory`；HEAD：`11b1634eb545aa36eca30a71076eabe5a002dfd5`；任务：72/74。
- owner：Assistant 域线程；主审计独占 handover、静态 OpenAPI、全局 matrix、browser playbook，本轮均未修改；未 archive、未 push、未勾选 11.8/12.1。
- 11.8：`implemented=partial`、`tested=pass`、`verified=blocked`、`blocked=data-provenance/shared-db-drift/browser-entry`。
- 12.1：`implemented=partial`、`tested=pass`、`verified=blocked`、`blocked=data-provenance/shared-db-drift/browser-entry`。

### requirement/scenario -> code -> test -> real preflight

| requirement/scenario | code / contract | test evidence | target/real evidence |
| --- | --- | --- | --- |
| legacy-only 12+1 cleanup，失配零副作用 | `app/cli.py::_cleanup_assistant_pi_legacy`：先读取旧表与 `status='legacy'` 精确计数，匹配后才 DELETE；live `accepted/candidate/rejected` 不在删除谓词 | SQL-capture regression：失配场景修复后 `1 passed`；wrapper/asyncpg Assistant suite `52 passed, 3 skipped` | 目标 Compose cleanup preflight exit `3`，脱敏输出实际 `0/0` 对预期 `12/1`；未发起 token 重签、DELETE 或合成历史数据。 |
| expand -> cleanup/backfill -> scoped token -> contract | `assistant1_pi_memory_expand.py`、`assistant2_pi_memory_contract.py`、唯一 `McpToken` / `MemoryEntry` | isolated PostgreSQL `tests/test_dam_postgres_migration.py`: `3 passed`；临时库 `alembic upgrade head` 首次 exit `0`，current=heads 后再次 upgrade exit `0` no-op | 目标 Compose current/heads `prov1_workspace_authorizations (head)`，target `upgrade head` exit `0` no-op；这不构成本轮 12+1 cleanup/contract receipt。目标 `mcp_tokens=0`，无旧 token 生命周期基线；禁止重签。 |
| scoped MCP initialize/DELETE/401，跨 Workspace 零副作用 | `app/mcp_security.py` Principal/policy、`mcp_server.py` 协议层、`app_runtime.py::run_shared_tool` 唯一执行主干 | Assistant/Memory/MCP contracts `42 passed`；PI runtime `11 passed` | 目标 token 表 `0`，未生成或记录明文 token，未回放 initialize/DELETE/401；Cookie/Workspace 真实链保持 blocked。 |
| confirm/cancel/repeated-confirm/provider/Node/MCP failure terminal | `assistant_service.py` message metadata 状态、现有 Creation/TaskRun 事务、Node PI 无 checkpoint | Python targeted suites pass；PI test/typecheck/build 均 exit `0`，PI test `11 passed` | PI Runtime Compose service 当前 exited `137`；无稳定 Node live service、真实 Cookie/SSE/DB/trace 回放，verified blocked。 |
| Content role boundary | `can_manage_content_accounts()`、Assistant/MCP API guard；仅 `super_admin|workspace_admin` | role negative contracts included in `42 passed` | target DB role aggregate（只读）：`super_admin=1`、`workspace_admin=2`、`content_user=4`；没有可用验收 Cookie，不能将静态角色事实升级为浏览器 verified。 |

### 只读目标 Compose / PostgreSQL / backup preflight

- Compose project：`content_feat_submit_adapters`；API、PostgreSQL、frontend、Nginx、worker、Oransim healthy，API `/health` HTTP `200`；PI Runtime image 存在但 container 当前 exited `137`。
- API 容器 image label 为当前 Compose project，数据库 scheme 为 `postgresql+asyncpg`；Alembic current/heads 均为 `prov1_workspace_authorizations (head)`。
- 只读 SQL（本轮最新）：`assistant_memories` 不存在、`memory_entries=0`、`legacy=0`、`mcp_tokens=0`、unscoped=0；动态业务计数 `workspaces=6`、`offers=8`、`creations=20`、`task_runs=16`、`publishing_jobs=10`、`usage_events=0`。此前同一共享环境读到不同业务计数，未归因漂移使非目标不变量不能签署。
- 角色/状态只读聚合：`content_user=4`、`super_admin=1`、`workspace_admin=2`；publishing 状态包含 `sent/accepted` 与 `delivered/confirmed`，不能作为本轮 assistant cleanup 的不变量证明。
- `content_feat_submit_adapters_content_pgdata` 与 secrets volume 存在；Compose 声明的外部 golden-seed backup/data volume 当前未发现。没有经确认的备份/回滚快照，不执行破坏性操作。

### 命令与退出码（本轮）

| command | exit / result |
| --- | --- |
| `openspec status --change refactor-assistant-pi-runtime-memory --json` | `0`，planning artifacts complete；tasks 72/74 |
| `openspec validate refactor-assistant-pi-runtime-memory --strict` | `0` |
| `git diff --check` | `0`，仅仓库既有 LF/CRLF warnings |
| SQLite explicit wrapper suites | `0`，`52 passed, 3 skipped` |
| explicit Compose `postgresql+asyncpg` suites | `0`，`52 passed, 3 skipped` |
| sync `postgresql+psycopg2` `import app.database` | `1`，AsyncEngine rejects psycopg2; negative evidence only |
| Assistant/Memory/MCP contracts | `0`，`42 passed` |
| PI Runtime `test` / `typecheck` / `build` | all `0`，test `11 passed` |
| isolated PostgreSQL `tests/test_dam_postgres_migration.py` | `0`，`3 passed`；no target DB writes |
| temporary PostgreSQL `alembic upgrade head` | `0`；full chain including Assistant expand/contract applied to disposable DB, then container removed |
| target Compose `alembic current` / `heads` / `upgrade head` | all `0`；head already current, upgrade no-op |
| target cleanup CLI with `--confirm` and expected `12/1` | `3`；preflight mismatch, no DELETE |
| target SQL provenance snapshot | `0` query execution；zero rows/old table absent, not cleanup proof |
| Playwright login probe | open/click/snapshot/close `0`；login response stable “incorrect email or password”, no HttpOnly Cookie or protected write |

### 重复能力扫描

- `MemoryEntry` ORM：`app/models/memory_entry.py` 唯一；`assistant_memories` 只在 cleanup/migration guard 中出现；退役 `assistant_memory.py` 不存在。
- `McpToken` ORM：`app/models/mcp_token.py` 唯一；未发现第二 token store、client 或 ledger。
- `app_runtime.py::run_shared_tool` 是业务 handler 主干；`mcp_server.py::run_app` 仅协议适配并委托共享 handler；未恢复 `assistant_tool_registry.py`。
- Node PI 源码无数据库/session/checkpoint；Assistant confirm 使用消息 metadata，不存在 confirmation table。
- 未发现 Assistant/Memory/MCP 成功 fallback、mock/synthetic success 或同步驱动静默转换；MCP 文件扩展名 fallback 与 Agent 成功路径无关。

### blocker / 唯一解除条件

`verified` 唯一 blocker：当前共享 Compose/PostgreSQL 不能证明为带有本轮授权的历史数据目标；不存在可审计的 12 条 `assistant_memories` + 1 条 legacy `memory_entries` 来源快照、旧无 scope token 基线、备份/回滚快照和真实双 Workspace 四身份 HttpOnly Cookie；PI Runtime 还处于 exited `137`。此前业务计数漂移进一步阻止非目标表不变量签署。

解除条件：在同一维护窗口提供目标 Compose identity、备份/回滚快照、操作人和一次性删除授权、精确 12+1 来源数据与无 scope token 基线，并使当前 snapshot 的 PI Runtime/frontend/nginx 与真实 Cookie fixture 稳定可达。届时才按 `expand -> explicit cleanup/backfill -> scoped token re-sign -> contract` 顺序执行并记录脱敏 before/after、非目标表不变量、initialize/DELETE/401、confirm/cancel/repeated-confirm/provider failure 的 API/DB/SSE/trace；否则 11.8/12.1 保持 `[ ]`。

主审计需发送继续审计以唤醒

## 2026-08-30 11.8/12.1 当前门禁（以本节为准）

主审计 `audit-progress-20260829.md` 已将本 change 复核为 72/74，待办仅为 11.8、12.1。两项都依赖同一不可替代的真实环境证据，均保持 `[ ]`：

| requirement/scenario | 现有代码/合同 | 本轮可运行测试 | 当前真实证据与结论 |
| --- | --- | --- | --- |
| expand -> 显式 cleanup/backfill -> scoped token 重签 -> contract | `assistant1_pi_memory_expand.py`、`app.cli::_cleanup_assistant_pi_legacy`、`assistant2_pi_memory_contract.py`、`McpToken` | wrapper、显式 asyncpg 定向合同、PI test/typecheck/build 可运行 | 当前 Compose 的 `memory_entries=0`、`mcp_tokens=0`、`assistant_memories` 不存在与 `prov1_workspace_authorizations (head)` 仅是当前状态；没有授权环境的 12 条旧表行 + 1 条 legacy 行的 before/after、无 scope token 数量、operator/command identity 或 migration 逐 revision receipt。因此不得运行 destructive cleanup、重签或 contract。 |
| cleanup 保留 live Memory 与非目标对象 | CLI 限定 `MemoryEntry.status == 'legacy'`；accepted/candidate/rejected 不在删除谓词中 | 相关 CLI 合同覆盖 legacy 删除与 accepted 保留 | 未获得包含精确 13 条来源、目标 Compose identity、允许删除范围和窗口的授权数据快照；不得由当前零行推断 accepted/candidate/rejected 或业务表已验证不变。 |
| scoped MCP token initialize -> DELETE -> 401 | `mcp_security.py`、`mcp_server.py`、既有 Settings/API/McpToken 模型 | Principal/token 合同测试、PI runtime tests | 当前 token 表为零，无法产生“旧 token 失效 / 新 scoped token initialize 200 / DELETE 后 401”同一维护窗口证据；不得合成或记录原始 token。 |
| confirm / double-confirm / cancel / provider-Node-MCP failure terminal | `assistant_service.py` + `app_runtime.py`，无 confirmation 表 | Assistant/Memory/MCP 合同测试 | `18081` 不可达，当前 frontend 无 host port；没有真实 HttpOnly Cookie、两个 Workspace、四种身份和 API/DB/SSE/trace 回放。不得将单元测试或 HTTP 200 记为 verified。 |

### 四态与解除条件

- `implemented=partial`：唯一 `memory_entries`、`McpToken`、`app_runtime` handler 与显式 legacy-only CLI 已存在；未建立第三 Memory/token/confirmation 表、client 或 fallback。
- `tested=pass(wrapper+asyncpg)/negative-pass`：wrapper 与显式 `postgresql+asyncpg` 合同命令、PI Runtime test/typecheck/build 的既有当前快照结果可复跑；显式 psycopg2 import 仅保留为负向驱动证据。
- `verified=blocked`：本轮不能从当前 0 行、contract head 或不可达 18081 推导出历史 cleanup、token、migration、Cookie/RBAC、SSE/trace 的生产完成。
- `blocked=data-provenance + approved-browser-entry`：解除前必须提供同一授权维护窗口的目标 Compose/PostgreSQL identity、可审计 12+1 legacy 来源快照、允许操作人和一次性删除授权、无 scope token 基线、两个 Workspace 的真实 Cookie fixture 及当前 worktree 可达 frontend/nginx 入口。之后按 expand -> 显式 cleanup/backfill -> scoped token 重签 -> contract 顺序执行并保存脱敏 before/after、非目标表不变量、initialize/DELETE/401、action terminal 与 trace。

本轮不执行 cleanup CLI 的确认态、`alembic upgrade`、token 重签、SQL DELETE 或任何合成历史数据；11.8、12.1 均保持 `[ ]`。

主审计需发送继续审计以唤醒

本轮主动发送至主审计线程 `019ff6c2-5a9c-7b72-ab3b-887d385058fb` 被平台拒绝：该 session 已归档；未等待确认。

## 2026-08-30 问题17续审计启动快照

本节覆盖任务 11.8 与 12.1，替代本文件中任何将当前零行状态表述为 cleanup 完成的理解。当前 `openspec status` 为 72/74，两个任务均保持 `[ ]`；本节开始后未执行 cleanup CLI 确认态、`alembic upgrade`、token 重签、SQL DELETE 或合成历史数据。

| requirement/scenario | 当前代码/合同 | 当前可用测试证据 | 当前真实证据与裁决 |
| --- | --- | --- | --- |
| 精确 12+1 cleanup，保留 accepted/candidate/rejected | `app.cli::_cleanup_assistant_pi_legacy` 要求显式 `12` 与 `1` 并只匹配 `status=legacy`；计数失配在 DELETE 前退出 | wrapper/asyncpg 定向合同与 CLI 失配零副作用测试已有通过记录，待本轮同一 revision 复跑 | Compose 只读状态 `assistant_memories` 不存在、`memory_entries=0`、`mcp_tokens=0` 不能证明历史 12+1 的来源或执行过程；禁止确认态 CLI。 |
| expand -> cleanup/backfill -> scoped token 重签 -> contract | `assistant1_pi_memory_expand`、`assistant2_pi_memory_contract`、`McpToken` 和 scoped principal 已存在 | migration/Principal 合同测试已有记录，待本轮复跑 | 当前 Alembic head 只证明当前 schema；没有同一维护窗口的迁移逐 revision receipt、旧无 scope token 基线、initialize/DELETE/401，禁止迁移和重签。 |
| confirm/cancel/double-confirm/provider-Node-MCP failure | `AssistantService` 使用唯一 `app_runtime` handler；消息 metadata 承载终态 | Python/PI 合同测试已有记录，待本轮复跑 | `18081` 拒绝连接且未提供真实 HttpOnly Cookie、双 Workspace/四身份 fixture；没有 API/DB/SSE/trace 闭环。 |

### 本轮四态与安全边界

- `implemented=partial`：存在唯一 `memory_entries`、`McpToken`、`app_runtime` 与 legacy-only CLI；没有第三 Memory/token/confirmation 表、client、store、ledger 或成功 fallback。
- `tested=pending-current-revision`：历史 wrapper、显式 asyncpg 合同和 PI 结果不可替代本节启动后的复跑；显式 psycopg2 仅保留独立负向驱动证据。
- `verified=blocked`：零行、contract head、历史测试或 HTTP 200 均不能替代授权 cleanup、token 生命周期、Cookie RBAC、SSE/trace 的同窗口真实证据。
- `blocked=data-provenance + shared-db-drift + browser-entry`：共享 Compose 的业务表计数在前次只读间发生未归因漂移，故不得将其作为非目标表不变量签署。

解除条件：提供同一维护窗口的目标 Compose/PostgreSQL identity、可审计 12 条 `assistant_memories` 加 1 条 `memory_entries.status=legacy` 来源快照、允许操作人和一次性删除授权、无 scope token 基线、当前 worktree 可达的 frontend/nginx 入口及两个 Workspace 的真实 Cookie fixture。满足后才按 `expand -> explicit cleanup/backfill -> scoped token re-sign -> contract` 执行并记录脱敏 before/after、非目标不变量、initialize/DELETE/401、action terminal 和 trace。

## 2026-08-30 问题17续审计回执（HEAD `11b1634eb545aa36eca30a71076eabe5a002dfd5`）

### requirement/scenario -> code -> test -> real evidence

| requirement/scenario | code | test | real evidence / state |
| --- | --- | --- | --- |
| 12+1 cleanup 的计数失配零副作用 | `app/cli.py::_cleanup_assistant_pi_legacy` 先只读计数 `assistant_memories` 与 `MemoryEntry.status == legacy`，两者都匹配后才执行任意 `DELETE`；仅删 legacy，accepted/candidate/rejected 保留 | 新增 SQL 捕获回归：旧表恰 12、legacy 为 0 时，断言无 `DELETE FROM assistant_memories` 或 `memory_entries`；先红 `1 failed`，修复后绿 `1 passed`；Assistant/Memory/MCP 合同 `42 passed` | 不执行确认态 CLI。当前库 `assistant_memories_present=false`、`memory_entries=0`、`legacy=0`、`mcp_tokens=0`、unscoped=0，不能替代授权前后 12+1 计数。`implemented=partial`，`tested=pass`，`verified=blocked`。 |
| expand -> explicit cleanup/backfill -> scoped re-sign -> contract | `assistant1_pi_memory_expand.py` 是 expand-only；`assistant2_pi_memory_contract.py` 在旧表非空时拒绝；`McpToken` 为唯一 token ORM | `alembic current` 与 `alembic heads` 均为 `prov1_workspace_authorizations (head)`，退出 0；本轮 wrapper/asyncpg 合同均通过 | 只读 head 不等于本轮 migration receipt。本轮未运行 `alembic upgrade`、backfill、contract 或 token 重签，故 `verified=blocked`。 |
| scoped MCP token initialize -> DELETE -> 401 与跨 Workspace 拒绝 | `mcp_security.py` 的 `McpPrincipal`/policy 与 `mcp_server.py`；Assistant 确认调用唯一 `app_runtime.py::run_shared_tool` | `test_assistant_pi_runtime_memory.py + test_assistant_memory_governance.py + test_mcp_production_auth.py`: `42 passed`；PI Runtime `11 passed` | token 表为零且无同窗口旧 token 基线；未生成或记录原始 token，未回放 initialize/DELETE/401，`verified=blocked`。 |
| confirm/cancel/repeated-confirm/provider-Node-MCP failure，持久化 terminal 与 trace | `assistant_service.py` 的消息 metadata terminal transition，`app_runtime.py` 唯一 handler，Node PI 无 session/checkpoint | Assistant/Content wrapper：`52 passed, 3 skipped`；显式 asyncpg 同命令：`52 passed, 3 skipped`；PI `test/typecheck/build` 均 0 | 三个 opt-in integration fixture 未启用；没有两个 Workspace 的真实 Cookie、SSE、DB 与 trace 闭环。`verified=blocked`。 |
| 默认同步驱动不污染正向测试 | `scripts/run_assistant_content_tests.py` 保留有效 asyncpg URL，其他/未设置驱动显式选 SQLite async fixture；应用 `database.py` 继续拒绝同步 driver | wrapper 在显式 psycopg2 下退出 0，`52 passed, 3 skipped`；独立 `import app.database` 退出 1，AsyncEngine 明确报 psycopg2 非 async；显式 Compose asyncpg 退出 0，`52 passed, 3 skipped` | sync error 是 negative evidence，不计入正向 tested；未静默把用户 sync URL 转为 asyncpg。 |

### 本轮修改

- `apps/api/content/app/cli.py`：完整授权快照预检在任何 DELETE 之前完成，防止“旧表 12 行但 legacy 条数失配”时发出删除 SQL。
- `apps/api/content/tests/test_assistant_pi_runtime_memory.py`：将失配回归提升为精确 12+0 场景，并捕获 SQL 证明预检路径没有 DELETE。
- 本 receipt：更新四态、真实环境快照、浏览器结果与解除条件。

没有修改主审计 handover、静态 OpenAPI、全局 matrix、browser playbook、主审计 tasks；`tasks.md` 的 11.8、12.1 均保持 `[ ]`。

### 命令与退出码

| command | result |
| --- | --- |
| SQL 捕获回归（修复前） | `1 failed`，CLI 在 legacy 计数失配前发出 `DELETE FROM assistant_memories` |
| SQL 捕获回归（修复后） | exit `0`，`1 passed, 28 deselected` |
| `python scripts/run_assistant_content_tests.py` with explicit psycopg2 | exit `0`，`52 passed, 3 skipped`，`sqlite-async-fixture-for-sync-driver` |
| explicit Compose asyncpg Assistant/Content pytest | exit `0`，`52 passed, 3 skipped` |
| explicit psycopg2 `python -c "import app.database"` | exit `1`，AsyncEngine rejects non-async psycopg2 |
| Assistant/Memory/MCP contracts | exit `0`，`42 passed` |
| PI Runtime `test` / `typecheck` / `build` | all exit `0`，test `11 passed` |
| `openspec status --change ... --json` / `openspec validate ... --strict` / `git diff --check` | all exit `0` (diff-check has repository-wide CRLF warnings only) |
| Compose `alembic current` / `heads` | both exit `0`，`prov1_workspace_authorizations (head)` |
| Compose API health | exit `0`，HTTP `200`；不是 Cookie/action 验收 |
| Playwright CLI login probe | open/click/snapshot/close all exit `0`；真实登录返回稳定账号或密码错误，未签发 Cookie，未执行受保护路由或写动作 |

### Shared Compose read-only snapshot and duplicate scan

- 只读 SQL 当前为 `assistant_memories_present=false`、Memory `0/legacy=0`、MCP token `0/unscoped=0`；非目标表为 `workspaces=2`、`offers=8`、`creations=16`、`task_runs=3`。此前同一共享环境曾读到 `8/8/22/143`，未归因漂移使任何非目标不变量签署无效。
- Compose API/PostgreSQL health 可用；PI Runtime 当前未在 `docker compose ps` 中，Nginx 在后续端口探测中出现 `18081->80`，说明栈状态在本轮读操作间发生变化，不能作为 fresh/current-snapshot 链。
- `MemoryEntry` 与 `McpToken` 各只有一个 ORM；`assistant_memory.py` 与 `assistant_tool_registry.py` 不存在。`mcp_server.py::run_app` 是 MCP 协议适配，业务执行委托 `app_runtime.py::run_shared_tool`；未发现第二 handler/store/token/ledger/confirmation 表。
- Assistant/PI 源码扫描未发现成功 fallback、Stub 或 synthetic-success 路径；`mcp_server.py` 的扩展名 fallback 仅属文件 MIME 处理，不是 Agent 成功回退。

### 四态、未完成项与解除条件

- `implemented=partial`：唯一 Memory/MCP/handler 主干、legacy-only CLI、预检顺序和测试入口存在；没有新增 Provider、RBAC、Memory、token 或业务账本。
- `tested=pass`：本节表列出的 wrapper、显式 asyncpg、负向 driver、Assistant/Memory/MCP 合同、PI Runtime、strict 与 diff-check 在当前 HEAD 通过。
- `verified=blocked`：未形成授权 12+1 cleanup、逐 revision migration、token 生命周期、真实 Cookie 双 Workspace、confirm/cancel/provider-failure API/DB/SSE/trace 证据；HTTP 200、零行或历史结果不替代。
- `blocked=data-provenance + shared-db-drift + current-cookie-fixture`：需同窗口目标 DB identity、12+1 来源快照、删除授权/操作人、旧无 scope token 基线、专属或稳定的 Compose、可用的两个 Workspace 四身份 HttpOnly Cookie fixture。之后才可按 expand -> cleanup/backfill -> scoped re-sign -> contract 执行。

主审计需发送继续审计以唤醒

# ASSIST-CLEANUP-17 回执（2026-08-29）

## 四态结论

| 状态 | 结论 | 证据 |
| --- | --- | --- |
| implemented | partial | cleanup CLI、`memory_entries` contract、scoped MCP principal、统一 `run_shared_tool`、Assistant confirm/cancel/provider-failure 终态代码存在；CLI 已收窄为只删除 `status='legacy'`。 |
| tested | blocked（默认配置，待 asyncpg 重跑） | 主审计默认命令因 `DATABASE_URL` 使用同步 psycopg2 触发 AsyncEngine 驱动错误；本回合将用目标 PostgreSQL 的 `postgresql+asyncpg://` 重跑。此前 SQLite 定向结果仅作历史参考，不替代本轮 asyncpg 证据。 |
| verified | blocked | 当前 Compose 可达，Alembic 为 `prov1_workspace_authorizations (head)`（历史链包含 Assistant expand/contract），但本轮没有该 migration/cleanup 的可审计执行回执；数据库无 `assistant_memories` 表、`memory_entries=0`、`mcp_tokens=0`。 |
| blocked | data provenance/audit | 无法形成“恰好 12+1 条旧 Memory”本轮前后计数，不能以现状 0 行伪造清理完成；因此未执行 cleanup CLI（确认态）、token 重签或 migration。解除条件见下文。 |

## requirement/scenario → code → test → real evidence

| requirement/scenario | 代码 | 测试/命令 | 真实证据 |
| --- | --- | --- | --- |
| 仅显式 CLI 清理 legacy Assistant/Memory | `apps/api/content/app/cli.py::_cleanup_assistant_pi_legacy`；仅 `MemoryEntry.status == 'legacy'`，保留 accepted/candidate/rejected | `test_explicit_cleanup_cli_deletes_only_legacy_memory_and_unscoped_tokens`：pass；未确认 CLI：退出码 2 | 目标 DB 查询：`assistant_memories` 不存在、`memory_entries=0/legacy=0`，未执行确认态删除 |
| expand/backfill/contract migration，退役 assistant_memories | `alembic/versions/assistant1_pi_memory_expand.py`、`assistant2_pi_memory_contract.py` | OpenSpec strict validate：退出码 0；本轮未运行 upgrade head | `alembic current`：`prov1_workspace_authorizations (head)`，其历史链包含 Assistant contract；未取得本轮 migration receipt |
| Memory scope/status/duplicate/conflict/override | `app/models/memory_entry.py`、`app/application/memory_service.py`、`app/application/app_runtime.py` | Assistant/Memory/MCP 定向合同测试 40 passed | 真实 DB 无可回放旧/新记录，verified 阻断 |
| scoped MCP 生命周期、跨 Workspace 拒绝 | `app/mcp_security.py`、`app/mcp_server.py`、`app/main.py` | `tests/test_mcp_production_auth.py`（纳入 40 passed）；PI manifest/tool tests 11 passed | 真实 MCP initialize/DELETE/旧 token/scoped token 401/200 未执行；目标 DB token=0 |
| Assistant/MCP 治理角色 | `app/application/assistant_service.py`、`app/mcp_security.py` | `can_manage_content_accounts` 覆盖 `super_admin|workspace_admin` 与 `content_user` 拒绝；纳入 40 passed | 真实 Cookie 角色矩阵与跨 Workspace HTTP 403 未回放 |
| Assistant confirm/cancel/provider-failure terminal、零重复副作用 | `app/application/assistant_service.py`、统一 `app/application/app_runtime.py` | Assistant PI runtime tests（40 passed）；PI Runtime terminal/provider tests（11 passed） | 真实 Cookie/API/DB/SSE/trace 回放未执行，verified 阻断 |

## 实际修改

- `openspec/changes/refactor-assistant-pi-runtime-memory/specs/content-browser-acceptance/spec.md`：新增 ASSIST-CLEANUP-17 四态与目标环境/授权门槛。
- `openspec/changes/refactor-assistant-pi-runtime-memory/specs/assistant-memory-governance/spec.md`：明确 cleanup 仅限 legacy，保留 accepted/candidate/rejected。
- `openspec/changes/refactor-assistant-pi-runtime-memory/tasks.md`：12.1 保持未完成，标注 `implemented=partial`、`tested=partial`、`verified=blocked`、`blocked=environment/auth`。
- 本轮返工门禁：默认 `DATABASE_URL` 同步驱动会使异步测试在 import 阶段失败；必须使用 `postgresql+asyncpg://` 重跑并记录退出码。
- `apps/api/content/app/cli.py`：cleanup 仅删除 `status='legacy'` MemoryEntry，避免全表删除。
- `.gitignore`：仅为测试 wrapper 增加显式例外，确保该入口随 change 可审计交付。
- `apps/api/content/tests/test_assistant_pi_runtime_memory.py`：增加 accepted Memory 保留断言，并使既有 handler mock 对齐 `workspace_id` 合同。
- 本回执文件；未修改主审计 handover、静态 OpenAPI、全局 matrix、browser playbook、主审计 tasks。

## 命令与退出码

- `openspec status --change refactor-assistant-pi-runtime-memory --json`：0（planning artifacts complete；apply task 12.1 仍未完成）。
- `openspec validate refactor-assistant-pi-runtime-memory --strict`：0。
- `git diff --check`：0。
- `python -m pytest -q tests/test_content_acceptance_fixture.py tests/test_content_acceptance_surfaces.py`（SQLite）：0，23 passed，3 skipped。
- `python -m pytest -q tests/test_assistant_pi_runtime_memory.py tests/test_assistant_memory_governance.py tests/test_mcp_production_auth.py`（SQLite）：0，40 passed。
- `corepack pnpm run build`：0；`corepack pnpm run typecheck`：0；`corepack pnpm test`：0，11 passed。
- `python -m app.cli cleanup-assistant-pi-legacy`（无确认）：内部退出码 2；未触碰 DB。
- `docker compose ... ps`：0，目标项目 API/PostgreSQL healthy。
- `alembic current`：0，revision `prov1_workspace_authorizations (head)`；`alembic history` 显示 `assistant2_pi_memory_contract -> prov1_workspace_authorizations`。
- 目标 PostgreSQL 只读计数：`assistant_memories` 查询报 relation 不存在（退出码 1），其余计数为 `memory_entries=0`、`legacy=0`、`mcp_tokens=0`、scoped=0；该现状不等同于本轮 13 条 cleanup 证据。

## 重复能力扫描

- `MemoryEntry` ORM 唯一：`app/models/memory_entry.py`；`assistant_memories` 仅遗留模型/cleanup/migration 引用。
- `McpToken` ORM 与 scoped principal 唯一：`app/models/mcp_token.py`、`app/mcp_security.py`；未发现第二 token store/client/账本。
- `run_shared_tool` 仅在 `app/application/app_runtime.py` 定义，MCP 与 Assistant 均调用该 handler。
- Node PI Runtime 源码无 persistence/checkpoint 依赖；PI tests 对此有断言。
- 本次未引入 Provider、RBAC、Memory、token 或业务账本。

## 未完成 task 与解除条件

未完成：`tasks.md` 12.1。解除条件：提供包含历史 12 条 `assistant_memories` + 1 条 legacy `memory_entries` 的明确目标数据库，或提供证明这些记录已由其他一次性操作清理的可审计 receipt；同时确认 revision/迁移顺序，再在维护窗口完成一次 CLI 前后精确计数、非目标表 hash/计数、scoped token 生命周期与 contract migration 回执，并回放 confirm/cancel/provider-failure 的 API/DB/SSE/trace。不得输出明文 token/secret。

## 回执发送

已尝试向主审计线程 `019ff6c2-5a9c-7b72-ab3b-887d385058fb` 发送回执；协作通道返回 `agent not found`，Codex 线程通道因当前 approval policy=never 拒绝。故按要求保留本文件首行唤醒提示，未等待主审计确认。

## 返工门禁更新（本轮）

- 默认三组 pytest 在 import 阶段因同步 `psycopg2` 驱动失败，退出码 2；该配置仅作为 blocker。
- 该默认命令已显式 `exit $LASTEXITCODE` 重跑确认，shell 退出码同为 2。
- 从 `docker/content/.env` 静默读取数据库参数，使用 `postgresql+asyncpg://` 连接 `localhost:55443/content_platform`（密码未输出）重跑同三组：50 passed、3 skipped，退出码 0；因此本轮 `tested=pass(asyncpg)`，默认配置仍记录 `blocked`。
- 目标 Compose/API/PostgreSQL healthy；只读计数仍为 `memory_entries=0`、`legacy=0`、`mcp_tokens=0`，`assistant_memories` 不存在；Alembic `prov1_workspace_authorizations (head)`。没有本轮 13 条 cleanup 执行回执，故 `verified=blocked`，未执行任何破坏性操作。
- 最新重复能力扫描退出码 0：`run_shared_tool` 仅由 `app_runtime.py` 定义并由 MCP 调用；MemoryEntry/McpToken 各一套 ORM；未发现 Node persistence/checkpoint 或第二 token/store/ledger。

## 最新四态覆盖（返工门禁）

以本节为当前有效状态：`implemented=partial`（代码已实现）；`tested=pass(asyncpg)/blocked(default-config)`（目标 asyncpg URL 定向命令通过，默认同步 psycopg2 配置在 import 阶段退出码 2）；`verified=blocked`（无本轮 13 条 cleanup/contract/Cookie 真实回执）；`blocked=data-provenance/audit`。既有 0 行计数仅为当前数据库事实，不是 13 条清理完成证明。

## 一次性返工命令回执（本轮最终）

- 新增 `apps/api/content/scripts/run_assistant_content_tests.py`：测试专用 wrapper，无业务副作用；有效 `postgresql+asyncpg` URL 原样保留，未设置/同步/不支持驱动时显式选用 `sqlite+aiosqlite:///:memory:`，不把同步 URL 改写为 asyncpg，不打印 URL/密码。
- wrapper 在 `DATABASE_URL=postgresql+psycopg2://...` 下：退出码 0，50 passed，3 skipped；模式提示 `sqlite-async-fixture-for-sync-driver`。
- 独立负向 `DATABASE_URL=postgresql+psycopg2://...; python -c "import app.database"`：底层拒绝退出码 1，包含 AsyncEngine/psycopg2 非 async driver；该 negative evidence 不计入 tested。
- 显式 Compose asyncpg URL（密码由 `.env` 环境变量静默注入）三组定向 pytest：退出码 0，50 passed，3 skipped。
- 最新 `openspec status --change ... --json`、`openspec validate ... --strict`、`git diff --check`：均退出码 0。
- 最新 PI Runtime `test/typecheck/build`：均退出码 0，11 tests 通过。
- 最新 Compose `ps`、Alembic current、只读 SQL：均退出码 0；API/PostgreSQL healthy，revision `prov1_workspace_authorizations (head)`，`memory_entries=0`、`legacy=0`、`mcp_tokens=0`、scoped=0，`assistant_memories` 表计数为 0（不存在）。因无 13 条本轮数据 provenance/cleanup receipt，未执行任何 destructive 操作。

## 最终回执覆盖（当前 revision）

- 标准入口实现位于 `apps/api/content/scripts/run_assistant_content_tests.py`；它只负责测试进程环境，不创建业务 client/store/DTO/ledger。有效 `postgresql+asyncpg` URL 原样保留；未设置、同步或不支持驱动时明确选择 `sqlite+aiosqlite:///:memory:`，且不打印 URL、密码或 token。
- 同步 `postgresql+psycopg2` 仍可通过直接 `python -c "import app.database"` 复现 AsyncEngine 非异步驱动错误（退出码 1），作为独立 negative evidence；wrapper 的 SQLite 通过结果不覆盖该负向语义。
- 重复能力扫描中仍可见 `app/mcp_server.py::run_app`，但其仅为 MCP tool schema/协议适配器；实际业务执行调用 `app/application/app_runtime.py::run_shared_tool`，未发现第二套 handler。生成的 `__pycache__` 命中不计为能力实现。
- 真实 Compose/Cookie/浏览器闭环、13 条旧数据前后计数、contract migration 执行、scoped token 重签和 confirm/cancel/provider-failure 真实终态仍未形成；因此 12.1 保持 `[ ]`，不得将现有零行计数写成 cleanup 完成。
- 本文件首行的唤醒提示与本行均保留，以覆盖协作通道拒绝发送回执的门禁要求。
- 本轮再次尝试发送主审计线程时，协作通道返回 `agent not found`；Codex 线程通道明确返回 `session ... is archived`（需主审计先 unarchive），因此发送被平台拒绝。

## 真实 Cookie 浏览器尝试（新增）

- 运行 `corepack pnpm exec playwright test tests/assistant-pi-memory-acceptance.spec.ts --project=chromium`：退出码 1；当前 Playwright 配置未声明 named project（`Available projects: ""`），未把该失败计作浏览器验收。
- 运行同一 test（无 `--project`）：退出码 1；真实浏览器访问 `http://127.0.0.1:18081/login` 返回 `net::ERR_CONNECTION_REFUSED`，发生于登录前，未创建会话、未执行 Assistant/MCP/Memory 写操作。
- 同时 `docker compose -p content_feat_submit_adapters -f docker/content/docker-compose.yml ps`：退出码 0；API 映射 `18001`、PostgreSQL 映射 `55443`，frontend 容器 healthy 但无主机端口映射，当前无可供现有 Cookie Playwright 场景使用的 frontend/nginx URL。
- 因此真实 Cookie、双 Workspace 四身份、MCP initialize/DELETE/401、confirm/cancel/repeated-confirm/provider-failure 的 API/DB/SSE/trace 仍为 `verified=blocked`。解除条件：以当前 snapshot 启动并公布 approved frontend/nginx 入口，提供现有安全 secret path 的验收身份与两个 Workspace fixture，再以真实 Cookie 重放并记录脱敏结果。

主审计需发送继续审计以唤醒
