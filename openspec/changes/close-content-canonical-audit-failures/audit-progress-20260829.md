# 2026-08-29 选定问题主审计进度

本记录只审计问题 1、2、3、4、8、11、12、17、19。审计基于当前工作区独立命令，不接受实施线程的完成声明作为签署。`openspec status` 的 artifact complete 只表示规划文件存在，不表示 implementation 或 verification 完成。

## 当前任务进度

- `close-content-canonical-audit-failures`：30/36；待办 5.4、7.1–7.5。
- `implement-content-metrics-roi-governance`：7.1、7.2 经本次审计回退为待办；实现与定向测试成立，公共 verified 门禁不成立。
- `refine-oransim-provider-settings`：5/11；待办 1.3、2.3、3.2、3.3、3.4、4.1。
- `implement-content-lightgbm-persona-routes`：10/13；待办 3.3、3.5、4.1。
- `refactor-assistant-pi-runtime-memory`：72/74；待办 11.8、12.1。
- `refine-content-workbench-ui-parity-round-2`：9/10；待办 2.1。
- `refine-content-legacy-ui-parity`：7/8；待办 2.1。

## 独立门禁结果

- 7 个目标 change：`openspec status --change ... --json` 成功，`openspec validate ... --strict` 全部通过。
- `git diff --check`：退出码 0，仅有 LF/CRLF 警告。
- frontend production build：失败；Turbopack 从 `frontend/src/app` 推断 workspace root，无法解析 `next/package.json`。
- frontend typecheck：在 build 完成后串行运行通过。
- frontend 全部静态合同：193 项中 178 passed、15 failed。
- 两个 UI parity 定向静态合同：6 项中 5 passed、1 failed；Strategy Simulation 终止中文句号合同失败。
- Metrics 显式 asyncpg 定向：90 passed。
- Provider/LightGBM 定向：50 passed。
- Assistant wrapper：50 passed、3 skipped；PI Runtime：11 passed，typecheck/build 通过。
- PostgreSQL migration：显式 `postgresql+asyncpg` 下 3 passed；Alembic current/head 均为 `prov1_workspace_authorizations`。
- live/static OpenAPI 递归 diff：live 226 paths/305 schemas，static 224 paths/305 schemas，共 7 个对象差异。除 `/health`、`/health/oransim` 与 info 外，`PredictionResultProjection.persona_provenance` 和 `persona_source` 也不一致。
- Docker API/PostgreSQL/frontend/Oransim 容器运行；Content frontend 未映射宿主端口，Content Nginx 未运行，`localhost:18081` 不可达。
- Oransim 环境：`LLM_MODE=mock`、`LLM_API_KEY` 为空、`LLM_STREAM=0`；真实 8-Soul Provider 证据不成立。
- `openspec/linear.yaml` 不存在；本次为 apply/status 阶段，按 linearized skill no-op，不创建或猜测 Linear binding。

## 逐问题裁决

### 问题 1 / BUILD-ROOT-01

implemented：未完成。tested：build 失败。verified：否。blocked：Turbopack root 与 Content Nginx/18081。

归属：`close-content-canonical-audit-failures:7.1`，Wave 4/frontend owner 实施。

### 问题 2 / FE-CONTRACT-02

implemented：部分。tested：178/193；UI parity 5/6。verified：否。blocked：15 个静态合同、production build、真实桌面/窄屏回放。

归属：主审计 7.2、两个 UI change 2.1、Wave 4 前端。

### 问题 3 / DUP-03

implemented：待 owner 扫描确认。tested：部分域合同存在。verified：否。blocked：缺统一 client/DTO/ledger/state-machine/component/fallback 扫描及 owner 回执。

归属：`close-content-canonical-audit-failures:7.3`，各域仅修自身重复路径。

### 问题 4 / BE-CONTRACT-04、PG-SKIP-04

implemented：部分。tested：asyncpg Metrics 90 passed、migration 3 passed；默认同步 psycopg2 collection 仍失败。verified：否。blocked：标准 wrapper/环境口径未统一、全量后端与 OpenAPI 仍未全绿。

归属：`close-content-canonical-audit-failures:7.4`，域 owner 修复测试合同，不改正确业务。

### 问题 8 / METRICS-POLL-08

implemented：代码路径呈 fail-closed。tested：Metrics 定向通过。verified：blocked。原因：change 公共 build/static/OpenAPI/真实链门禁未成立，不能保持 `[x]`。

归属：`implement-content-metrics-roi-governance:7.1`。

### 问题 11 / METRICS-INTERACTIONS-11

implemented：Instagram ingest alias 归一化路径存在。tested：Metrics 90 passed、migration 3 passed。verified：blocked。原因：live/static OpenAPI 仍有 7 个全对象差异，公共门禁未闭合。

归属：`implement-content-metrics-roi-governance:7.2`。

### 问题 12 / PROVIDER-REAL-12

implemented：credential/binding/resolution/fail-closed 代码与定向测试存在。tested：50 passed。verified：blocked。原因：Oransim 为 mock、无 API key、无真实 8-Soul、双 Workspace Cookie/DB 与三浏览器证据。

归属：Provider 1.3/2.3/3.2–3.4/4.1；LightGBM 3.3/3.5/4.1。

### 问题 17 / ASSIST-CLEANUP-17

implemented：cleanup wrapper/CLI 与合同测试部分存在。tested：wrapper 50 passed/3 skipped，PI 11 passed。verified：blocked。原因：当前数据库为零且旧表不存在，不能证明授权环境中精确清理历史 12+1 条、token 重签和 contract 执行过程；18081 Cookie 回放不可达。

归属：Assistant 11.8、12.1。

### 问题 19 / DOC-DRIFT-19

implemented：四态文档已建立。tested：strict/diff-check 通过。verified：blocked。原因：matrix/playbook 的历史与当前证据尚未以同一 run revision 完整重放，且公共浏览器入口不可达。

归属：`close-content-canonical-audit-failures:7.5` 与全路由验收线程。

## 主审计规则

任何子线程只能在 requirement、唯一实现、定向/相关测试、对象级契约、必要 PostgreSQL/Provider/Cookie/浏览器证据同时成立时勾选自己的 task。外部条件缺失时保留 `[ ]` 并写 `implemented / tested / verified / blocked`。主审计在所有域回执后重新独立运行公共门禁，才决定合并和 archive-ready。

## 2026-08-30 主审计复核 02

本轮以当前工作区 revision 为准，未接受责任线程完成声明作为签署依据。

### 已复验门禁

- `openspec status --change ... --json`：8 个目标 change 均可读取；artifact `isComplete=true` 仅表示规划工件齐全，不表示实现或验收完成。
- `openspec validate <change> --strict`：8 个目标 change 全部退出码 0。
- `git diff --check`：退出码 0；仅存在 LF/CRLF 转换警告。
- 前端：`node --test frontend/tests/*.test.mjs` 为 196/196；`pnpm --dir frontend typecheck` 退出码 0；`pnpm --dir frontend build` 退出码 0；`docker compose -f docker/content/docker-compose.yml build frontend` 退出码 0；`18081/login` 与首个 Next chunk 均 HTTP 200。
- 后端：LightGBM/Provider/Metrics 定向在显式 asyncpg 环境为 70 passed；Assistant/Content acceptance 在 sqlite async fixture 为 52 passed、3 skipped。默认 psycopg2 环境在 collection 阶段得到 AsyncEngine driver error，记录为负向环境证据，不计入 tested。
- PostgreSQL：使用当前 Compose 实际凭证和 `CONTENT_DAM_POSTGRES_URL=postgresql+asyncpg://...`，`tests/test_dam_postgres_migration.py` 为 3 passed；Alembic current/heads=`prov1_workspace_authorizations (head)`。
- live/static OpenAPI：直连当前 API `/openapi.json` 与 `docs/Content/api-contracts/openapi-schema.json` 递归对象比较为 226 paths/305 schemas，diff=0。
- Compose：当前 API、PostgreSQL、frontend、Nginx、Oransim、content-worker 均 healthy/running；Oransim 仍需单独核验 `LLM_MODE` 与 API key，容器健康不等于真实 Provider 证据。

### 当前四态裁决

- 问题 1：implemented=部分；tested=通过（宿主/Docker build、login/chunk）；verified=blocked，尚缺同一 revision 的浏览器真实 Cookie 回放与 immutable Compose 证据。
- 问题 2：implemented=部分；tested=196/196、typecheck/build 通过；verified=blocked，尚缺双 Workspace 四角色真实 Cookie 桌面/窄屏回放。
- 问题 3：implemented=部分；tested=各域定向合同通过；verified=blocked，重复能力扫描命中测试 stub、AI fallback 和 DAM 测试替身，尚未完成逐命中 owner 归因及负向证明。
- 问题 4：implemented=部分；tested=asyncpg 定向与 migration 通过；verified=blocked，默认 psycopg2 collection 仍失败，尚缺标准 wrapper 统一和全量后端闭环。
- 问题 8：implemented=代码路径存在 fail-closed；tested=Metrics 定向通过；verified=blocked，尚缺双 Workspace/真实 Cookie 与全路由同 revision 证据。
- 问题 11：implemented=Instagram ingest alias 归一化存在；tested=Metrics 定向通过、migration 通过；verified=blocked，需重放旧字段 422、历史 approved/sent 不变及全路由证据。
- 问题 12：implemented=credential/binding/resolver/fail-closed 代码存在；tested=预测/治理定向通过；verified=blocked，Oransim 当前仍为 mock/无 API key，缺真实 source=llm 八 Soul、双 Workspace 四角色 Cookie/DB 和三浏览器证据。
- 问题 17：implemented=cleanup/token/action 代码与 wrapper 部分存在；tested=async fixture 与局部合同通过；verified=blocked，当前数据库没有可授权复现的 13 条历史来源，缺 token 重签、contract migration 与 Cookie/SSE/DB 过程证据。
- 问题 19：implemented=四态文档与当前门禁记录存在；tested=status/strict/diff/build/OpenAPI 通过；verified=blocked，matrix/playbook 尚未完成同一冻结 revision 的双 Workspace/四角色/三浏览器业务链重放。

### 任务勾选与 archive 决策

### 浏览器现场补充

Playwright CLI 已打开 `http://localhost:18081/login` 并取得真实页面快照；点击登录后使用默认 `acceptance-admin@example.com` / `Acceptance123!` 返回 `Incorrect email or password`。因此入口与静态资源可达，但真实 HttpOnly Cookie、双 Workspace、四角色授权和业务链仍为 blocked；未继续尝试未知凭证，未执行写入、发布或外部调用。

本轮不修改任何未满足五层证据的 `[ ]`。当前仍未勾选：主审计 5.4、7.1–7.5；Metrics 7.1–7.2；Provider 1.3、2.3、3.2–3.4、4.1；LightGBM 3.3、3.5、4.1；Assistant 11.8、12.1；两个 UI change 各 2.1；全路由 change 的剩余验收任务。状态继续按 `implemented / tested / verified / blocked` 管理，`archive-ready=false`。

## 2026-08-30 18:05 回执更正

- Provider owner 报告两个 Golden Workspace 的无写入 direct adapter probe：各 8 Souls、全部 `source=llm`、`parse_error_total=0`、calibration factor `0.8`，并只输出脱敏 provider/model/config/source/hash。这是当前 runtime/tested 证据，不等同于生产 Provider verified。
- Oransim 容器仍为 `LLM_MODE=mock`、`api_key_set=false`；尚无持久化 Persona snapshot、真实 global-admin HttpOnly Cookie、双 Workspace 四角色 API/DB 复读或三浏览器闭环。因此问题 12 的 Provider/LightGBM tasks 继续 `[ ]`，`verified=blocked`。
- `docs/Content/00-AGENT-HANDOVER.md:120` 的旧 active-global-policy fallback 文案已按 fail-closed 口径修正；相关 OpenSpec strict validate 与 `git diff --check` 通过。

## 2026-08-30 19:05 主审计复核

- 8 个目标 change 的 `openspec status --change ... --json` 与 `openspec validate ... --strict` 均退出码 0；任务勾选未因 artifact complete 自动提升。
- 前端独立复跑：`node --test frontend/tests/*.test.mjs`=`196/196`，`pnpm --dir frontend typecheck`、`pnpm --dir frontend build` 均退出码 0；live/static OpenAPI=`226/226 paths`、`305/305 schemas`、递归 diff=0；`git diff --check` 退出码 0。
- Compose 当前 API/PostgreSQL/frontend/Nginx/Oransim/content-worker 健康；Oransim 环境仍 `LLM_MODE=mock`、`LLM_API_KEY` 为空、`LLM_STREAM=0`，不计真实 Provider 成功。
- Wave4 当前真实认证证据：Settings Chromium/WebKit 已覆盖双 Workspace、刷新、保存、恢复继承；Reports Chromium 桌面/窄屏通过；workspace_admin/content_user=`403`、anonymous=`401`。Publish disposable fixture 在缺少不可变 prediction snapshot binding 时返回业务预期 `409`，未伪造成功；Firefox browserContext 初始化失败。问题2因此为局部 verified、整体 blocked，不能勾选主审计 7.1/7.2 或两个 UI change 的 2.1。
- Provider direct probe 仅为无写入 runtime/tested 证据（两个 Workspace 各 8 Souls、`source=llm`、0 parse error、脱敏 hash）；持久化 snapshot、非 mock Oransim、Cookie/DB/三浏览器闭环仍缺失。Assistant 仍缺授权环境恰好 13 条历史数据的 cleanup/token/contract 过程证据。

## 2026-08-30 20:05 主审计复核

- 8 个目标 change 的 status JSON 与 strict validate 均退出码 0；任务文件未出现可依据五层证据勾选的新 `[x]`。
- 独立后端复跑：预测/Provider/Metrics 定向 `70 passed`；Assistant/Content async fixture `52 passed, 3 skipped`。默认 psycopg2 仍只作为 AsyncEngine 拒绝的 negative evidence。
- 独立前端复跑：`node --test frontend/tests/*.test.mjs`=`196/196`，typecheck/build 退出码 0；Docker Compose 服务保持 healthy，`18081/login=200`，首个 Next chunk=200。
- live/static OpenAPI 递归对象比较：`226/226 paths`、`305/305 schemas`、`diffCount=0`。
- Wave4 局部认证证据不改变整体裁决：Settings Chromium/WebKit 双 Workspace、Reports Chromium 已通过；Publish 因缺 immutable prediction snapshot binding 返回 `409`，Firefox browserContext 失败。问题2及主审计 7.1/7.2、两个 UI `2.1` 仍 blocked。
- Provider 仍为 mock/空 API key；无持久化 Persona snapshot、四角色 Cookie/DB/三浏览器闭环。Assistant 仍无可授权复现的 13 条 legacy 来源与 cleanup/token/contract 过程证据。
- 当前 heartbeat 会话调用线程消息工具时返回 `dynamic tools unavailable`，本轮 follow-up 未能发送；解除通信阻断需恢复 codex_app MCP 线程消息能力。任务不因消息失败自动勾选，archive-ready 继续为 false。

## 2026-08-30 21:05 主审计复核

- 已按用户授权执行现有 `golden_seed.py curate --apply`，未新建账号或 Provider。PostgreSQL 结果为 2 Workspace、5 users、task_runs=0，Codex 与 Right Codes 记录均存在；随后只读 `verify` 为 ready。该结果解除“无 Golden Seed/无双租户数据”阻断，但不替代真实 Provider 或业务链证据。
- `golden_seed.py verify-network` 已真实执行，Right Codes 图片提交因 TLS `INTERNAL_ERROR` 失败；该失败已记录为外部 Provider 阻断，不能改记为成功，也不能用 mock-fallback 代替。
- 真实 Golden super-admin 登录：`/api/v1/auth/signin` HTTP 200、返回 HttpOnly session cookie；`golden-seed-multitenant-acceptance.spec.ts --project=chromium` 为 5 passed，覆盖 source/clone admin、source/clone user、super-admin 的双 Workspace/RBAC 读取。
- `settings-oransim-runtime-routing-acceptance.spec.ts --project=chromium` 使用同一 Golden super-admin 凭据首次登录成功，但 Workspace 菜单选择在第 121 行命中 3 个按钮，Playwright strict mode violation；retry 未形成有效回放。该项已转 Wave4/UI owner 修复稳定 locator，不能勾选 Settings 2.1 或主审计 7.1/7.2。
- Compose 仍为 api/PostgreSQL/frontend/Nginx/oransim/content-worker healthy；Oransim 运行时仍 `LLM_MODE=mock` 且无 API key。Provider/LightGBM 的 direct probe 仍只计无写入 tested，不计持久化 snapshot、真实 Oransim、双 Workspace 四角色 DB/Cookie 与三浏览器 verified。
- 当前四态调整：问题 1 tested 通过、verified blocked（缺同 revision 浏览器全链）；问题 2 implemented/tested，verified blocked（Golden RBAC 读链通过，但 Settings locator、Reports/Publish/三浏览器未全链）；问题 3 implemented/tested，verified blocked（重复能力命中尚未逐项归因）；问题 4 implemented/tested，verified blocked（asyncpg 迁移通过，默认 psycopg2 collection 仍拒绝）；问题 8 implemented/tested，verified blocked（缺双 Workspace 真实链）；问题 11 implemented/tested，verified blocked（缺旧 aggregate 422/历史 approved-sent 不变的当前回放）；问题 12 implemented/tested，verified blocked（DeepSeek/Codex 口径待用户确认，Oransim mock、Right Codes TLS、持久化/三浏览器证据缺失）；问题 17 implemented/tested，verified blocked（无可追溯 13 条历史来源）；问题 19 implemented/tested，verified blocked（matrix/playbook 尚无同一冻结 revision 的完整三浏览器链）。
- 本轮未修改任何未满足五层证据的 `[ ]`，未 merge、push 或 archive；`archive-ready=false`。已向 Provider、LightGBM、Assistant、Wave4、UI、全路由 owner 发送一次性解除阻断指令，要求优先使用 Golden Seed、必要时调用 `request_user_input`，并给出可复验命令。
- Assistant owner 已只读恢复 `golden.dump` 与 5 个 backup dump 到 disposable PostgreSQL：均无 `assistant_memories`、`memory_entries=0/legacy=0`、`mcp_tokens=0/unscoped=0`，也无 12+1 历史来源或授权 receipt；未触碰目标 Compose、未执行 cleanup。11.8/12.1 继续 `implemented=partial / tested=pass / verified=blocked`，解除条件改为用户明确指定可追溯备份或授权最小审计 fixture 后，再执行 preview→精确 apply→post-count 与 token/contract/MCP 业务链。
- LightGBM owner 已确认 Golden Seed 唯一凭据为 OpenAI/Codex（非 DeepSeek），并通过 `request_user_input` 请求 Provider 口径；在未收到选择前不替换 SPEC、不伪造 Persona 成功。3.3/3.5/4.1 保持 `[ ]`。
- frontend image `04f8b32ba54e` 重建后，主审计再次使用 Golden super-admin 私有凭据运行 `settings-oransim-runtime-routing-acceptance.spec.ts --project=chromium --workers=1`：global-admin Cookie、双 Workspace、desktop/390×800、刷新、保存与恢复继承均通过（1 passed；denied case 因未提供 denied 凭据按脚本设计 skipped）。该证据解除原 Workspace locator/hydration 阻断的 Chromium 部分；Firefox/WebKit、全路由矩阵与四角色仍未闭环，问题 2/19 继续 verified=blocked。
- owner 并行修改期间的后续门禁：前端静态合同仍 `196/196`，typecheck 退出码 0；一次独立 `next build` 因已有并发 build 锁退出 1（执行器竞争，不计产品失败），必须在代码冻结后串行重跑并记录新 revision。
- 代码锁释放后已串行重跑 `pnpm --dir frontend build`，Next.js Turbopack production build、TypeScript、26/26 static pages 全部通过（exit 0）。
- 当前 Compose 实际凭据下重跑 `tests/test_dam_postgres_migration.py`（`DATABASE_URL` 与 `CONTENT_DAM_POSTGRES_URL` 均为 asyncpg）为 `3 passed`；未将默认 psycopg2 collection error 误记为迁移通过。
- 当前 API `/openapi.json` 与静态 schema 递归比较脚本输出 `226/226 paths`、`305/305 schemas`、`diff_count=0`。
- 裁决修订：Settings Chromium locator/hydration blocker 已由 owner 修复并经主审计复跑通过；问题 2 的剩余 blocker 仅为 denied Cookie、Reports/Publish 完整链、Firefox/WebKit 与全路由同 revision，不再把旧 locator 失败作为当前原因。
- Wave4 owner 后续回执：Chromium Settings 已通过；WebKit 当前一次失败为后端登录限流 429，Firefox 仍是 browserContext 环境阻断，均未伪造通过，需限流窗口后单次重试并保留四态。Metrics owner 的隔离 ledger 复跑先因 fixture 使用非法 `instagram/browser` ExternalExecutionRef 枚举退出 1，正修正隔离 fixture；不改变生产 catalog/ledger 语义。
- Wave4 后续真实重放：等待限流窗口后 WebKit global-admin Settings 重跑 exit 0；Firefox 单次 global-admin 启动仍 exit 1（browserContext 环境失败），未伪造 Cookie。Settings 当前有 Chromium+WebKit 通过、Firefox blocked，不能提升为三浏览器 verified。
- 共享 PostgreSQL 在 Metrics 并行验收后发生未授权漂移：当前为 4 Workspace、6 users、9 task_runs（新增 `migration-2ab4c95f-41f0-4e77-a635-5fb2bb9e3a9b`、`review-lock-9588b6a4-cad4-49ea-a3ee-61561ff0a439` 及 `95841a99-5bfc-4b71-968e-40ea513d2c1c@example.test`），`mcp_tokens=0`。来源尚未确认；主审计未执行删除/停用/再次 curate。所有依赖 Golden Seed 2/5 的 Cookie/DB 证据冻结，Metrics owner 被要求先追溯外键与可逆清理授权；问题 4/8/11/19 继续 blocked。
- Metrics owner 在记录漂移后因 usage limit 进入 system error，未完成 7.1/7.2 复跑；该通信/资源失败不改变任务勾选，待 heartbeat 或用户恢复线程后按既有 prompt 继续。
