# 全路由真实回放只读 Preflight（2026-08-30）

## 登记

- run_id：`FULL-ROUTE-20260830-PREFLIGHT-01`
- source revision：`11b1634eb545aa36eca30a71076eabe5a002dfd5`
- branch：`feat/submit-adapters`
- owner：全路由验收
- 清理条件：仅允许本轮 `acceptance-` fixture；逐 ID 公共 API `DELETE` 后 `GET=404`、PostgreSQL=0、UI 消失。历史数据、真实平台、DAM 和外发保持只读。
- 证据范围：本文件为 change-local append-only 回执；未修改全局 matrix/playbook。

## 已读契约

- `AGENTS.md`、`frontend/AGENTS.md`、`docs/Content/24-MAIN-AUDIT-CLOSURE-20260822.md`、Content acceptance matrix、`docs/playbook/browser-click-acceptance.md`、`content-browser-acceptance` spec 已读取。
- `audit-progress-20260829` 在当前 worktree 未找到，不能以缺失文件推断完成或通过。
- 当前矩阵明确要求两个 Workspace、`super_admin`/`workspace_admin`/`content_user`、anonymous、HttpOnly Cookie、Chromium/Firefox/WebKit、390x800、逐项 API/DB/UI/刷新/失败重试/清理证据。

## 只读运行态

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| API `http://127.0.0.1:18001/health` | anonymous | 观察到 200 | `status=ok`、`database=connected`、`version=1.6.4`；未执行写入。 |
| Nginx `http://127.0.0.1:18081/` | anonymous | 观察到 200 | 当前页面可达。 |
| Nginx `/login` | anonymous | 观察到 200 | 登录入口可达。 |
| Nginx `/api/v1/auth/setup-status` | anonymous | 观察到 200 | `needs_setup=false`。 |
| Nginx 受保护 API | anonymous | 观察到 401 | 符合未认证拒绝预期；未伪造 Cookie。 |
| Docker CLI / Compose 重建 | 全路由验收 | 阻塞 | 当前会话对 Docker named pipe/config 无权限，无法证明 fresh Compose 镜像来自当前 worktree。 |
| Wave4/Provider/Assistant/Metrics/LightGBM freeze | 全路由验收 | 阻塞 | 当前 git worktree 仍有上述域文件修改，未收到 code-freeze/release revision；不得写通过。 |
| Playwright CLI prerequisite | 全路由验收 | 阻塞 | `npx`/Node 可用；仓库 wrapper 在 Windows `bash` 启动时返回 `E_ACCESSDENIED`，未建立浏览器会话。 |

## 发现与转交

1. **全路由回放阻塞**：原因是当前 worktree 未冻结且无法从当前会话证明 fresh Compose。解除条件：Wave4、Provider、Assistant、Metrics、LightGBM 提供冻结 revision/owner release；Docker/Compose 可重建并验证 API、PostgreSQL、frontend、Nginx、Oransim、PI、worker 健康。
2. **文档缺口**：`audit-progress-20260829` 在当前 worktree 缺失。解除条件：主审计提供唯一当前进度文件或明确其 canonical 路径。
3. **LightGBM 静态合同 drift（转交主审计/LightGBM owner）**：live `/openapi.json` 包含 prediction-defaults、workspace prediction settings、prediction-vs-actual；live `PredictionResultProjection.persona_provenance` 为可空数组、`persona_source` 为可空普通字符串，静态 OpenAPI 仍限制 `persona_source=llm` 且缺 `persona_provenance`。本线程不修改主审计独占静态 OpenAPI。

### LightGBM owner 补充（2026-08-30）

- force-recreate 后 live DTO 仍确认：`PredictionResultProjection.persona_provenance` 为可空数组，`persona_source` 为可空字符串；静态 docs drift 保持原样，本轮不改静态 OpenAPI。
- 脱敏证据：真实 TaskRun `1d1c2419…` / snapshot `e9be6ee5…` 已完成，`8-Soul`、`source=llm`；SQL 通过。
- `3.3/4.1` 仍未勾选，原因是 Cookie 与三浏览器门禁未满足；该事实不构成全路由回放通过。

## 未执行项

- 未登录、未创建 fixture、未执行 Content 写入、未执行跨 Workspace/RBAC 业务动作。
- 未运行三浏览器或移动端业务链；未执行 SSE cancel、失败重试、分页、并发、删除清理。
- 未触发 Provider、DAM、真实草稿、审批或外发。

## 结论

当前 run 仅为 preflight：`通过=0，失败=0，阻塞=4`。阻塞解除且 freeze revision 固定后，重新登记 run，按矩阵逐项回放；历史结果仅作线索，不计入当前统计。

## 2026-08-30 主审计返工门禁补充

- run_id：`FULL-ROUTE-20260830-REWORK-01`
- revision：`11b1634eb545aa36eca30a71076eabe5a002dfd5`
- owner：全路由验收；清理条件与上方登记一致。
- `openspec status --change content-full-surface-real-replay-acceptance --json`：exit 0，planning artifacts complete。
- `openspec validate content-full-surface-real-replay-acceptance --strict`：exit 0。
- `git diff --check`：exit 0（仅 CRLF warning）。
- `node --test frontend/tests/*.test.mjs`：exit 0，`196/196`。
- `pnpm --dir frontend typecheck`：exit 0。
- `pnpm --dir frontend build`：exit 0。
- `docker compose ... ps`：exit 0；当前 API、PostgreSQL、frontend、Nginx、Oransim 服务状态 healthy/up，worker up。
- 18081 可达性：`/`、`/login`、`/api/v1/auth/setup-status` 均 200；受保护接口仍按 anonymous 预期拒绝。
- live/static OpenAPI：`226 paths / 305 schemas`，递归对象一致，diff=0。

### 当前投影与未勾选门禁

- 当前 git status 有 294 个修改/新增/删除路径，不能证明上述栈与单一 frozen revision 绑定；未取得 Wave4、Provider、Assistant、Metrics、LightGBM 的 freeze/release owner 书面释放。
- 缺同一 revision 的 Workspace A/B、`super_admin`/`workspace_admin`/`content_user`/anonymous HttpOnly Cookie 业务证据。
- 缺 Chromium/Firefox/WebKit 与 390x800 的逐路由点击、HTTP/trace、API/DB、刷新、失败重试和精确清理证据。
- Provider/Assistant 外部前置未满足；Provider 仅允许 `source=llm` 作为通过，DAM/外发继续 blocked。
- matrix/playbook 由主审计独占；本线程未取得全局写 lease，因此未改动全局验收投影。
- 本次 rework 仍保持 `通过=0，失败=0，阻塞=4`；相关 task 保持 `[ ]`，不将静态/健康门禁提升为业务 verified。

## 当前 revision 独立复核（主审计返工，2026-08-30）

- run_id：`FULL-ROUTE-20260830-INDEPENDENT-01`
- revision：`11b1634eb545aa36eca30a71076eabe5a002dfd5`
- branch：`feat/submit-adapters`
- owner：全路由验收
- 清理条件：仅本 run 创建的 `acceptance-` fixture；逐 ID 公共 API `DELETE` 后 `GET=404`、PostgreSQL=0、UI 消失。历史数据、真实平台、DAM/外发不写入。

### 命令与真实运行证据

| 命令/检查 | exit | 真实证据与四态 |
|---|---:|---|
| `openspec status --change content-full-surface-real-replay-acceptance --json` | 0 | planning artifacts complete；仅实现计划态，不替代业务 verified。 |
| `openspec validate content-full-surface-real-replay-acceptance --strict` | 0 | strict 通过。 |
| `git diff --check` | 0 | 仅 CRLF warning。 |
| `node --test frontend/tests/*.test.mjs` | 0 | `196/196`；静态合同通过，不替代浏览器链。 |
| `pnpm --dir frontend typecheck` | 0 | TypeScript 通过。 |
| `pnpm --dir frontend build` | 0 | Next production build 通过，当前 Content 路由均生成。 |
| `docker compose -f docker/content/docker-compose.yml ps` | 0 | API/PostgreSQL/frontend/Nginx/Oransim healthy/up，worker up；当前未证明镜像与单一 frozen revision 绑定。 |
| HTTP `18001/health` | 0 | 200：`status=ok`、`database=connected`、`version=1.6.4`。 |
| HTTP `18081/`、`/login`、`/api/v1/auth/setup-status` | 0 | 全部 200；匿名受保护 API 返回 401，符合拒绝态。 |
| live/static OpenAPI recursive comparison | 0 | `226 paths / 305 schemas`，recursive diff=0。 |

### 当前业务四态

| 范围 | 状态 | 原因/解除条件 |
|---|---|---|
| 全路由任务及受影响 Content 链 | `blocked` | 当前 worktree 有 294 个修改/新增/删除路径，未取得 Wave4、Provider、Assistant、Metrics、LightGBM 的同一 frozen revision 与 owner release。 |
| RBAC/Workspace | `blocked` | 缺同一 revision 下 Workspace A/B、`super_admin`/`workspace_admin`/`content_user`/anonymous HttpOnly Cookie 的允许、401/403、跨 Workspace 零副作用证据。 |
| BROWSER-01/MOBILE-02 | `blocked` | 未形成 Chromium/Firefox/WebKit 与 390x800 的独立点击、HTTP/trace、API/DB、刷新、失败重试和精确清理证据；Firefox browserContext 既有失败仍未解除。 |
| Provider/Assistant | `blocked` | Provider 仍 mock/无 key；真实 `source=llm` 与 Assistant 13 条 cleanup 前置未满足。DAM/外发继续 blocked。 |

### 当前统计

本 run 不把静态、健康或局部认证证据提升为业务通过：`通过=0 / 失败=0 / 阻塞=4`。未登录写入、未创建 fixture、未执行真实外发/DAM 审批；全局 matrix/playbook 未修改，相关 task 保持 `[ ]`。

## 外部域依赖更新（问题12，2026-08-30）

- 问题12 change-local receipt 已报告 OpenSpec `10/13`、定向预测/治理 `50 passed`、compileall/strict/diff/追踪性通过，force-recreate 后 health 200，runtime OpenAPI 含 `persona_provenance`。
- Resolver 已按 `Workspace override → oransim_prediction scene → active+approved credential` 解析；缺失/失效返回 422 fail-closed。
- 当前 Oransim `LLM_MODE=mock`、`api_key_set=false`；`PROVIDER-REAL-12` 仍因非 mock 八 Soul、global-admin Cookie、双 Workspace DB、三浏览器条件缺失而 blocked。未将 mock 或历史证据计为 verified。
- 问题12线程未修改本线程全局验收文档；其 `handover:120` 旧 `active_global_policy` fallback 文案冲突转交主审计确认，本线程不修改 handover。

## 主审计依赖更新（19:05，2026-08-30）

- Wave4 局部证据：Settings Chromium/WebKit 双 Workspace 认证回放通过，Reports Chromium 回放通过；这些结果仅属于局部链，不构成全路由 verified。
- Publish 当前失败：缺不可变 prediction snapshot binding，真实请求返回 `409`；该失败保持当前投影，不能用静态门禁或局部认证证据覆盖。
- Firefox：browserContext 创建失败，三浏览器门禁仍未满足。
- Provider：仍为 mock/无 key；真实 `source=llm` 前置未满足。
- Assistant：缺少 13 条 cleanup 来源证据。
- 全路由任务继续保持 `[ ]`；等待所有域冻结 revision 后，重新登记 current run，仅追加受影响链的四态结果与解除条件。

## Golden Seed 独立三浏览器/移动复核（2026-08-30）

- run_id：`FULL-ROUTE-20260830-GOLDEN-01`
- revision：`11b1634eb545aa36eca30a71076eabe5a002dfd5`
- owner：全路由验收
- 前置约束：只使用现有 `scripts/golden-acceptance.ps1` 与 Golden Seed 私有卷；未执行 curate/refresh、未创建账号或 fixture。

### 基础门禁

| 命令 | exit | 证据 |
|---|---:|---|
| `openspec list --json` | 0 | `content-full-surface-real-replay-acceptance=60/61`，仍为 in-progress。 |
| `openspec status --change content-full-surface-real-replay-acceptance --json` | 0 | planning artifacts complete；最后一项真实验收 task 未关闭。 |
| `openspec validate content-full-surface-real-replay-acceptance --strict` | 0 | strict 通过。 |
| `git diff --check` | 0 | 仅换行 warning。 |
| live/static OpenAPI recursive diff | 0 | `226 paths / 305 schemas`，diff=0。 |
| HTTP API `/health` | 0 | 200，database connected。 |
| HTTP Nginx `/`、`/login`、`/api/v1/auth/setup-status` | 0 | 全部 200。 |
| HTTP Oransim `/api/health` | 0 | 200；`llm.mode=mock`、`api_key_set=false`，Provider real 门禁未满足。 |

### Golden Seed 浏览器命令

第一次使用旧版 `powershell.exe` 嵌套执行脚本，六项目均在脚本解析阶段 exit 1；未启动浏览器。随后改用当前 PowerShell 7 直接执行同一脚本，脚本在读取私有卷密码前被 Docker named pipe 权限拒绝，六项目均 exit 1：

| project | exit | 四态 | 真实原因 |
|---|---:|---|---|
| `chromium` | 1 | `blocked` | Docker named pipe/config permission denied，无法读取 Golden Seed 私有卷密码。 |
| `firefox` | 1 | `blocked` | 同上；未建立 browserContext。 |
| `webkit` | 1 | `blocked` | 同上；未建立 browserContext。 |
| `chromium-narrow` | 1 | `blocked` | 同上；未进入 390x844 页面。 |
| `firefox-narrow` | 1 | `blocked` | 同上。 |
| `webkit-narrow` | 1 | `blocked` | 同上。 |

脚本在认证前停止，因此本 run 未发送登录/业务写请求，未产生账号、fixture、TaskRun、外发或 DAM 副作用。主审计既有 Chromium Golden Seed `5/5`、Settings Chromium/WebKit 与 Reports Chromium 证据仅作线索，不替代本 run 的独立复验；Settings Workspace locator strict-mode violation 仍保持失败线索，未修改业务代码。

### 解除命令与当前投影

解除条件：在具有 Docker named pipe 权限、可读取既有 Golden 私有卷且代码已冻结的会话中执行：

```powershell
$projects = 'chromium','firefox','webkit','chromium-narrow','firefox-narrow','webkit-narrow'
foreach ($project in $projects) {
  .\scripts\golden-acceptance.ps1 -Project $project -Trace retain-on-failure
}
```

并继续按 matrix 回放 Settings/Reports/Publish/Provider/Assistant 受影响链。当前统计：基础门禁 `tested=7`；业务 `verified=0 / failed=0 / blocked=6`。全路由 task 保持 `[ ]`，matrix/playbook 未取得 lease且未修改。

## Golden Seed 当前 revision 独立复放（2026-08-30，用户授权后）

- run_id：`FULL-ROUTE-20260830-GOLDEN-02`
- revision：`11b1634eb545aa36eca30a71076eabe5a002dfd5`
- branch：`feat/submit-adapters`
- owner：全路由验收
- 数据边界：复用现有 Golden Seed；未创建账号/fixture、未 curate/refresh、未执行平台/DAM/外发写入。
- 当前 worktree 仍有 294 个修改/新增/删除路径，不能宣称 frozen revision；最后验收 task 保持 `[ ]`。

### 基础门禁命令

| 命令 | exit | 结果 |
|---|---:|---|
| `openspec status --change content-full-surface-real-replay-acceptance --json` | 0 | change `60/61`，in-progress；planning artifacts complete。 |
| `openspec validate content-full-surface-real-replay-acceptance --strict` | 0 | strict 通过。 |
| `git diff --check` | 0 | 仅 CRLF warning。 |
| `node --test frontend/tests/*.test.mjs` | 0 | `196/196`。 |
| `pnpm --dir frontend typecheck` | 0 | 通过。 |
| `pnpm --dir frontend build` | 0 | 通过；Content 路由生成。 |
| `docker compose -f docker/content/docker-compose.yml ps` | 0 | API/PostgreSQL/frontend/Nginx/Oransim healthy/up，worker up。 |
| HTTP API `18001/health` | 0 | 200，`database=connected`。 |
| HTTP Nginx `/`、`/login`、`/api/v1/auth/setup-status` | 0 | 全部 200。 |
| HTTP Oransim `18003/api/health` | 0 | 200，但 `llm.mode=mock`、`api_key_set=false`，real Provider blocked。 |
| live/static OpenAPI recursive diff | 0 | `226 paths / 305 schemas`，diff=0。 |

### Anonymous/Denied 只读探针

| 身份 | 请求 | HTTP | 四态 |
|---|---|---:|---|
| anonymous | `/api/v1/auth/me` | 401 | `tested` |
| anonymous | `/api/v1/offers?page=1&page_size=1` | 401 | `tested` |
| anonymous | `/api/v1/admin/provider-authorizations` | 401 | `tested` |
| anonymous | `/api/v1/settings/llm` | 401 | `tested` |
| denied | Golden Seed 专用 denied 账号 | — | `blocked`；现有测试未提供该账号，未创建替身账号。content_user 对 Provider/settings 的 403 仅作部分拒绝证据。 |

### Golden Seed 浏览器项目

直接使用当前 `frontend/node_modules/.bin/playwright.cmd`，密码仅从进程环境 `GOLDEN_SEED_ACCOUNT_PASSWORD` 读取，不落盘、不打印。

| 项目 | 结果 | 逐项证据 |
|---|---|---|
| Chromium desktop | `verified`（5/5） | source/clone `workspace_admin`、`content_user` 各自 Cookie 登录后仅读所属 Workspace；Provider/settings 403；super_admin 两 Workspace 与安全管理面通过。 |
| Chromium 390×844 | `verified`（5/5） | 同一四个 Workspace 角色与 super_admin 的窄视口登录、Workspace 隔离与拒绝态通过。 |
| Firefox desktop | `blocked` | 首条测试在 `browserContext.newPage` 抛出 `TypeError: Cannot read properties of undefined (reading '_page')`，其余 4 条未运行。exit=1。 |
| Firefox 390×844 | `blocked` | 同一 `browserContext.newPage` TypeError，4 条未运行。exit=1。 |
| WebKit desktop | `blocked` | 登录页未出现 `#login-email`，首条测试 30s timeout，4 条未运行。exit=1。 |
| WebKit 390×844 | `blocked` | 登录后 `page.waitForURL("**/settings")` 30s timeout，4 条未运行。exit=1。 |

Firefox/WebKit 失败均发生在业务断言前，无登录后业务写请求、fixture、TaskRun、外发或 DAM 副作用；问题回 browser/runtime owner，不修改业务实现。既有 Chromium Golden Seed `5/5` 只能作为当前同 revision 局部证据，不能替代三浏览器全矩阵。

### 当前四态与解除条件

- `verified`：基础运行/契约门禁 11 项；Chromium desktop/narrow Golden Seed 局部 10 条测试。
- `failed`：0 个已执行的产品业务断言失败。
- `blocked`：全路由验收、denied 专用身份、Firefox desktop/narrow、WebKit desktop/narrow、真实 Provider/Assistant 链。
- `未执行`：Settings/Reports/Publish/Assistant/Provider 逐项刷新/失败/清理业务链；三浏览器完整 matrix/playbook 回放；390x800（当前项目配置为 390x844，存在视口口径差异）。

解除命令：在能读取 Golden Seed 私有卷、Docker named pipe 可用、Firefox/WebKit runtime 正常且所有域提供同一 frozen revision 的环境中，执行现有 `scripts/golden-acceptance.ps1` 或等价直接 Playwright 命令，完成上述六项目及 denied 账号证据后，再按 matrix 回放受影响链。当前全路由统计保持 `verified=0 / failed=0 / blocked=4`，不将局部浏览器通过提升为全路由 verified；matrix/playbook 未取得 lease，未修改。
