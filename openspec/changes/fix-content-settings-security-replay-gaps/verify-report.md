# Verify 审计报告：fix-content-settings-security-replay-gaps

日期：2026-07-18  
Schema：`spec-driven`  
Change 状态：实现任务 12/12 完成；未执行 archive。

## 结论

本 change 的 4 项需求均有代码、测试和当前容器/浏览器证据。目标矩阵 `SET-01/02/03/06/07/10`、`SHELL-01` 已按真实 cookie 定向回放；`ISSUE-01/02/04/05/06/07/08/28` 的实现缺口已收口。`ISSUE-16/17`、DAM、Provider、真实平台账号和其它域的历史失败/阻塞没有被改写为通过。

## Completeness（完整性）

| 检查项 | 结果 | 证据 |
|---|---|---|
| OpenSpec planning artifacts | 通过 | `proposal.md`、`design.md`、`specs/content-settings-security-replay/spec.md`、`tasks.md` 均存在。 |
| Tasks | 通过 | `tasks.md` 12/12；`openspec status` 与 `openspec instructions apply --json` 返回 `complete=12`、`remaining=0`、`state=all_done`。 |
| 文档与字段清单 | 通过 | Content handover、API contract notes、browser playbook、change design 均绑定 ISSUE 与目标矩阵；本轮新增 source-mount/数据库基线说明。 |
| 定向问题矩阵 | 通过 | `issue-matrix-20260718.md` 的设置安全结果表和 Feishu follow-up 均保留其它域失败/阻塞。 |

## Correctness（正确性）

| Requirement | 实现证据 | 测试/验收证据 |
|---|---|---|
| Ordinary settings projections are safe | `apps/api/content/app/application/safe_projection.py`、`setting_service.py`、`app/api/publish.py`、设置页 | 后端安全回归、前端静态 `140/140`、真实 cookie 设置页安全扫描：无 token-like URL、密钥尾部、复制动作、旧 executor/宿主命令。 |
| Settings failures remain failures | `safe_business_error`、`_ensure_credential`、`get_endpoint_models`、`PublishingService.check_channel_health`、Feishu empty state | 显式 SQLite 后端窄测含 body `ok=false`、404、网络失败、空凭证：均失败且不改 readiness；SET-06 页面显示未配置/不可用空态；SET-07 真实 Feishu probe HTTP 200 且无 body error。 |
| Settings layout remains operable on narrow viewports | `frontend/src/app/(dashboard)/settings/page.tsx` 的有界 Tab 布局，保留头像入口 | 真实 cookie 浏览器点击 8 个设置 Tab；390×800 复读：`scrollWidth=390`、`clientWidth=390`、8 个 Tab 均在 viewport 内；截图见 `output/playwright/settings-security-replay-mobile-current.png`。 |
| Acceptance writes are isolated and cleanable | 既有 `settingsApi`/`contentApi`、进程内 secret、acceptance fixture；未新增请求层/ORM 边界 | `output/playwright/settings-security-replay-evidence.json` 记录保存、API/持久化复读、激活、失败校验、删除和最终空列表；密钥未进入证据。 |

### Scenario coverage

- API credentials：普通 DTO/DOM 只保留业务字段和 presence；`api_key`、密钥尾部、token-like URL 和复制动作均不出现。
- Logs/upgrade：日志/版本真实请求后的 DOM 不包含 cookie key、原始标识、旧 executor、SSH/pip/debug；升级页明确“升级动作未接入”，只读版本状态。
- Blank credential：空凭证在上游请求和配置写入前返回稳定 400，不生成 `Bearer ` 技术错误。
- Body `ok=false`：服务层回归保持 `health.ok=false`，不把 HTTP 成功写为 ready；404/网络失败也不写 ready。
- Feishu 400/404：发布配置页面显示未配置/暂不可用，阻断审批/自审提交态。
- 390×800：8 个 Tab 均可达、active tab 可见、页面不横向溢出。
- Disposable CRUD：`acceptance-` fixture 保存、复读、激活、失败校验、删除和精确清理均有 ID/状态证据。

## Coherence（相干性）

| 检查项 | 结果 |
|---|---|
| 架构边界 | 通过：复用 `settingsApi`、`publishApi`、`capabilitiesApi`、SWR、真实 cookie 和 `/api/v1/*`；无第二请求层、认证方式、Content ORM/表迁移。 |
| 服务端安全边界 | 通过：密钥、channel endpoint、内部诊断在 DTO/projection 层移除；前端不依赖 CSS 隐藏秘密。 |
| 业务错误优先于传输成功 | 通过：body `ok=false`、400/404、网络失败均保持失败/未配置；Feishu probe 只有现有 adapter 的无 body error HTTP 2xx 才报告成功。 |
| 产品入口与退场边界 | 通过：设置仍只能从头像菜单进入；协作能力未接入显示空态；旧升级/debug/宿主命令不再提供。 |
| 证据与清理 | 通过：真实请求 → 持久化/API 复读 → 浏览器刷新/点击 → 精确清理；未写入真实平台事实、remote ID 或 DAM 代码。 |

## 测试记账

### Baseline

- 默认环境 `DATABASE_URL=postgresql://ship@127.0.0.1:5432/ship`：异步 SQLAlchemy 收集阶段加载同步 `psycopg2` 并失败；这是默认环境阻塞，不被计为实现通过，也没有用 SQLite 结果冒充默认环境。
- 显式 `DATABASE_URL=sqlite+aiosqlite:///:memory:` 设置/Feishu/fixture/surface 窄测：`33 passed, 2 skipped`。
- 前端设置相关静态测试：`22/22`；目标文件 ESLint：通过；`pnpm exec tsc --noEmit`：通过。

### Final

- 后端全量显式 SQLite：`238 passed, 2 skipped`。
- 前端全量静态 Node tests：`140/140`。
- 前端 TypeScript：`pnpm exec tsc --noEmit` 通过。
- OpenAPI live-vs-doc：运行时 `215` paths、文档 `215` paths，路径集合一致；目标安全 schema 字段集合一致且无 endpoint/secret masked 值。
- `openspec validate fix-content-settings-security-replay-gaps --strict`：通过。
- `openspec validate fix-content-feishu-acceptance-probe --strict`：通过。
- `git diff --check`：通过；仅有现有工作树的 LF/CRLF 转换提示。
- 容器：当前源码挂载 API 重建/启动后 `/health=200` 且 database connected；前端生产构建完成；Nginx 重启后 `/login=200`。
- 浏览器：真实 cookie 登录后设置页 8 个 Tab 均点击；移动端 390×800 的 scroll/Tab 断言通过；Feishu acceptance probe 真实 HTTP 200、body 无错误并完成本地精确清理。

## Warnings（不阻断本 change）

1. 全局 `pnpm exec eslint` 仍有 9 个既有 DAM 页面 `no-explicit-any` 错误；本 change 不修改 DAM 域，目标 settings/API lint 已通过，因此该结果单独记录为跨域静态基线问题。
2. Oransim 真实源码为 `C:\Users\24965\Desktop\oransim`；当前 API/frontend/Nginx 使用本 worktree 挂载，Oransim 容器无源码挂载而由该目录作为 build context 构建。本轮只重启/重建 API 配置挂载，不宣称全量 `docker compose --build`。
3. Feishu 真正 webhook URL 只存在本机 `docker/content/.env`/运行环境；数据库只保存 `enc:v1:`，探针消息未执行远端删除。HTTP 200 只证明群机器人接收探针，不证明平台草稿、平台发送或指标完成。
4. 全量浏览器其它域历史失败/阻塞（Provider、DAM、真实平台账号、KB-QA/Oransim 高阶链）仍按矩阵保留，不作为本 change 的通过条件。

## Final assessment

Completeness、Correctness、Coherence 三维无 CRITICAL issue；目标 settings change 已满足 archive 前置条件，但本轮不自动 archive、不 commit。全局 DAM lint 与其它域环境阻塞已明确隔离，不能作为本 change 的绿色全量依据。

## 2026-07-19 Final Regression Addendum

- Completeness：12/12 tasks；4 requirements 及其 scenarios 均保持代码、测试和当前浏览器证据映射。
- Correctness：SET-01/02/03/06/07/10、SHELL-01 当前证据未被后续回归推翻；SET-09 仍按用户决策保持外部阻塞，不属于本 change 的伪通过项。
- Coherence：继续复用 settings/contentApi/SWR/真实 cookie 与 `/api/v1/*`；无 secret projection 回退、第二请求层或设置侧栏入口漂移。
- 当前门禁：默认数据库环境仍加载同步 `postgresql`/psycopg2，pytest 收集阶段 `9 errors`，不计为通过；显式 SQLite `285 passed, 3 skipped`；Docker PostgreSQL+asyncpg `288 passed`。前端静态 `150/150`、TypeScript 通过、OpenAPI `218/276` 对象级一致、OpenSpec strict `19/19`、diff check 通过。
- CRITICAL：0。WARNING：全局 9 个既有 DAM lint error 单列。SUGGESTION：无 scoped 必修项。
- Assessment：具备 scoped archive 条件；本轮不 archive、不 commit。默认同步 psycopg2 仍作为环境 WARNING 保留。
