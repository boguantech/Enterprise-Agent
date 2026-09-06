# Content 侧独立验证证据

> 执行日期：2026-07-30；最新复验：2026-08-11  
> 结论边界：本文件只证明 Content implementation readiness；不代表真实 DAM provider 联调、真实 binding 导入或联合生产验收完成。

## 2026-08-11 continuation fresh Content-owned evidence

本轮没有把外部 DAM/IAM/观测条件伪装成通过。Content-owned 复验结果如下：

| 范围 | 命令/证据 | 结果 |
| --- | --- | --- |
| Content 全量回归 | `DATABASE_URL=sqlite+aiosqlite:///:memory: PYTHONPATH=. .venv/Scripts/python.exe -m pytest -q` | `451 passed, 8 skipped in 24.71s` |
| DAM/RBAC/Settings 定向 | `python -m pytest -q tests/test_dam_task_security_events.py tests/test_dam_contract_adapter.py tests/test_dam_content_contract_fixture.py tests/test_dam_identity_bindings.py tests/test_dam_review_integration.py tests/test_dam_media_integration.py tests/test_dam_finished_video_integration.py tests/test_wave1_security.py tests/test_prediction_settings_governance.py` | `86 passed` |
| OpenAPI parity | `FastAPI().include_router(api_router, prefix="/api/v1").openapi()` 与 `docs/Content/api-contracts/openapi-schema.json` 对象比较 | `220 paths / 301 schemas` exact equality；production docs 由 `ENVIRONMENT=production` 门禁关闭，当前 compose 为 development |
| Python lint/typecheck | focused `uvx ruff check --select E4,E7,E9,F ...`；focused `uvx mypy --ignore-missing-imports --follow-imports=skip ...` | `All checks passed`；`Success: no issues found in 5 source files` |
| Frontend static/type/build | `pnpm exec node --test tests/content-dam-integration-static.test.mjs tests/settings-wiring-static.test.mjs`; `pnpm typecheck`; focused eslint; `pnpm build` | `19 passed`；typecheck 通过；Content 触及文件 `0 errors / 10 warnings`；production build `26 routes` 通过 |
| Full frontend lint boundary | `pnpm lint` | `9 errors / 20 warnings`，9 个 error 全在 `frontend/src/app/(dashboard)/dam/*` DAM-owned 页面，标记 `[B-DAM-UI]`；Content 触及范围保持 0 error，不越界修改 |
| Ghost dependency / client scan | Content code-only (`app/`、`tests/`、Content pages/helpers、`frontend/src/lib/api`) forbidden import scan | `damApi`、`dam_token`、`align-content-auth-with-dam-iam`、`next/font/google` 均无代码命中；文档中的 blocker/离线门禁文字不计入依赖扫描；继续复用唯一 `DamContractClient` |
| Real Content container | `docker compose ... ps`; API health; Alembic current; PostgreSQL query; signed-in API smoke | API/PostgreSQL/frontend/nginx/worker/oransim healthy；Alembic `metric1_cleanup_aggregates`；27 users、0 active DAM bindings；真实 Cookie signin 200，`auth/me`、capability status、admin accounts、prediction defaults、workspaces 200 |
| Real Cookie browser | in-app Browser + `acceptance-admin@example.com` Cookie：Workspace switch → Settings prediction save → refresh → restore; `/content`; `/content/publish`; `/admin/users` | 第二 Workspace override 保存后刷新复读 `当前工作空间覆盖`，恢复后复读 `全局默认`；Content workshop、Publish center、Users 页面可达；临时 override 已清理 |

### Blockers unchanged

- `[B-ID-DATA]` owner：Content 运维 + identity data owner。缺真实 `content-dam-bindings.v1` bytes、out-of-band SHA-256、两个真实 Workspace/Actor 与 active global-admin actor。解除/复测：`python -m app.cli import-dam-bindings --manifest <manifest> --expected-sha256 <sha256> --actor-user-id <global-admin> --apply`；影响 G3/G5、9.5、9.7、9.8、11.12。
- `[B-DAM]` owner：DAM provider team。缺 strict DAM OpenAPI、D-01～D-08 provider 与 C-01～C-04 对端。解除后运行双方 OpenAPI/provider diff，再以真实 DAM base URL 重跑 D/C 合同测试；影响 1.4、9.6、9.7、9.8、10.7、G3/G5。
- `[B-DAM-IAM]` owner：DAM identity/auth owner。缺版本化 IAM HMAC path、strict projection/command DTO、撤销/凭证语义和 provider fixture；当前不存在 `tests/test_dam_iam_management_contract.py`、`tests/test_dam_iam_reconciliation.py`，不得伪称已运行；影响 11.7、11.10、11.11、11.12、G0.5/G3/G5。
- `[B-OBS]` owner：目标监控栈/运维。Content 已有脱敏 replay/signature/cross-tenant/drift/backlog/dead-letter 事件，但缺真实阈值、通知路由和触发/恢复演练；影响 8.8、9.8、G0.5/G3/G5。
- `[J]` owner：联合验收。当前只有一个启用 `super_admin` Cookie，其他三角色均停用；真实 provider/binding/secret/canary 缺失。不得将 compat/stub/static/browser 子项升级为 DAM-real/G3-G5 或 archive。

## 1. 工具链

| 工具 | 版本 |
| --- | --- |
| Python | 3.13.7 |
| Node.js | v22.21.0 |
| pnpm | 10.12.0 |
| OpenSpec | 1.5.0 |
| Docker CLI | 29.5.3 |

冻结 consumer fixture：

- 文件：`apps/api/content/tests/fixtures/dam_content_v1_contract.json`
- SHA-256：`f4389221f104a4ab2b5766ac2268eb74cbf5dfce26128fb03dc0aecd006c52ff`
- Content OpenAPI：`223 paths / 296 schemas`

## 2. 自动化结果

| 范围 | 可重现命令 | 结果 |
| --- | --- | --- |
| Content 后端全量 SQLite 回归 | 在 `apps/api/content` 执行 `DATABASE_URL=sqlite+aiosqlite:///:memory: PYTHONPATH=. .venv/Scripts/python.exe -m pytest -q` | 最终重跑 `345 passed, 8 skipped in 18.28s` |
| DAM 定向 consumer/provider-stub | `.venv/Scripts/python.exe -m pytest -q tests/test_dam_compatibility_approval.py tests/test_dam_contract_adapter.py tests/test_dam_data_foundation.py tests/test_dam_finished_video_integration.py tests/test_dam_identity_bindings.py tests/test_dam_media_integration.py tests/test_dam_review_integration.py tests/test_dam_content_contract_fixture.py` | `50 passed in 4.02s` |
| 真实 PostgreSQL expand/constraint/并发锁 | 对已有健康 Content PostgreSQL 容器创建一次性数据库，`alembic upgrade head` 后以 `CONTENT_DAM_POSTGRES_URL=<redacted>` 运行 `tests/test_dam_postgres_migration.py` | `3 passed in 3.33s`；一次性数据库已删除 |
| 新 Content 镜像 | `docker build -t codex-content-dam-verify:20260730 apps/api/content` | 镜像 `fbf7e798629c` 构建成功；MCP 解析为兼容的 1.29.0；验证结束后镜像已删除 |
| 容器 migration/API/recovery/isolation | 在随机 `codex_dam_verify_<suffix>` 数据库运行完整 migration、mock manifest CLI dry-run/apply、resolver 隔离、API health/OpenAPI 与 stale TaskRun recovery | 全部通过；验证容器和数据库已删除 |
| Content compose | 使用验证专用非生产环境值运行 `docker compose ... config --quiet`，并扫描旧 runtime key | compose 解析通过；`DAM_CALLBACK_KEY`/`DAM_REVIEW_TASKS_PATH` runtime match 为 0 |
| ghost dependency | 扫描 Content source-of-truth 文档、该 change、Content app/tests 与 Content 前端 | `align-content-auth-with-dam-iam` match 为 0 |
| Python fatal lint | `uvx ruff check --select E4,E7,E9,F <本 change 触及的 Python 文件>` | 通过 |
| Python typecheck | `uvx mypy --ignore-missing-imports --follow-imports=skip <16 个 DAM 核心/接线模块>` | `Success: no issues found in 16 source files` |
| 前端静态门禁 | `pnpm exec node --test tests/content-dam-integration-static.test.mjs` | `3 passed` |
| 前端 typecheck | `pnpm typecheck` | 通过 |
| 前端 production build | `pnpm build` | 通过，26 个 route 完成构建 |
| Content 触及前端 lint | `pnpm exec eslint <Content 两页面、两个 API helper、静态测试>` | `0 errors / 1 no-img warning` |
| OpenSpec | `openspec validate implement-content-side-dam-integration --strict` | `Change ... is valid` |
| OpenSpec artifacts | `openspec status --change implement-content-side-dam-integration` | `4/4 artifacts complete` |
| whitespace | `git diff --check -- <Content/change/docs scope>` | 通过；仅 Windows CRLF 提示 |

`test_dam_postgres_migration.py` 是 opt-in 测试；未提供 `CONTENT_DAM_POSTGRES_URL` 时，其 3 个用例在普通 SQLite 全量回归中跳过。其余 5 个 skip 是仓库既有可选环境用例。

## 3. 失败证据与处置

1. 首次使用工作区外层 `uv run pytest` 时，runner 未加入 Content 根目录并报 `No module named app`；系统 Python 重试又因未安装新增依赖报 `No module named rfc8785`。改用仓库现有 `.venv/Scripts/python.exe` 和显式 `PYTHONPATH=.` 后完成全量验证。这是命令环境差异，不记为代码通过或代码失败。
2. 有效全量回归首次为 `344 passed / 8 skipped / 1 failed`：`publish.py` 在 DAM 接线时漏掉既有 `_public_remote_refs` 的模块级重新导出。已改为直接重新导出现有 schema helper，不复制逻辑；重跑为 `345 passed / 8 skipped`。
3. `pnpm lint` 全仓结果为 `9 errors / 18 warnings`。9 个 error 全部位于 `frontend/src/app/(dashboard)/dam/**` 的独立 DAM-owned 页面，均为既有 `no-explicit-any`；按修改边界未处理。Content 触及文件 lint 为 0 error。因此 task 9.3 保持未勾选。
4. 首个新镜像构建把无上界的 `mcp>=1.27.0` 解析为 MCP 2.0，现有 `mcp_server.py` 因缺少 1.x `mcp.server.fastmcp` 而启动失败。使用现有接口所需的最小依赖约束 `mcp>=1.27.0,<2` 后解析为 1.29.0；重建镜像并重复完整隔离 Gate 后通过。没有迁移或复制 MCP 实现。
5. 被 Git 忽略的本机 `docker/content/.env` 可能仍保留旧变量，但新版 compose 已不再读取它；为避免改写用户本地 secret/state，本 change 只更新受版本控制的 `.env.example` 和 compose。历史非 source-of-truth 的 `docs/Content/05-SDD技术设计框架.md` 也仍含旧共享 key 示例；当前权威口径仅为 `00-AGENT-HANDOVER.md`、22/23 号文档、本 change 与运行代码。

## 4. 未完成 Gate

| 标记 | Owner | 当前缺口 | 解除条件 |
| --- | --- | --- | --- |
| 8.8 observability | Content runtime/运维 | Content 已有脱敏结构化事件和 DAM TaskRun dead-letter 事件；真实 metrics/阈值/通知/演练仍未配置 | 目标监控栈配置并验证 replay/signature/cross-tenant/drift/backlog/dead-letter 告警 |
| 9.3 frontend lint | DAM frontend owner | Content 触及文件 0 error；独立 DAM 页面 9 个既有 lint error 阻断全仓结果 | DAM owner 修复后重跑全仓 `pnpm lint`；Content 子门禁已通过 |
| `[B-ID-DATA]` | Content 运维 + identity data owner | 缺两个真实 Workspace/Actor manifest、外带 hash、active global-admin actor | 原子 dry-run/apply、复读与审计 |
| `[B-DAM]` | DAM team | 缺 strict OpenAPI、D-01～D-08 provider 与 C-01～C-04 对端 | 真实 provider contract 和双向流量通过 |
| `[B-DAM-IAM]` | DAM identity/auth owner | 缺权威账号/Workspace/成员/角色/凭证管理 projection/command provider | 真实 IAM consumer contract、分域邀请/重置、撤销传播和双 Workspace 对账通过 |
| `[B-SECRET]` | 双域运维 | 缺 secret store 的 current/previous key 与轮换证据 | 注入不同 key，验证轮换/过期/告警 |
| `[J]` | 联合验收 owner | 缺真实 cookie、双 Workspace、真实 provider 的浏览器/canary/rollback | 按 `DCI-*` 完成联合 Gate |

以上未完成项不得以 stub、inline mock、compatibility confirm 或 simulated success 代替。

## 4.2 2026-08-04 身份/权限/设置文档收口

- 删除独立 24 号文档与并行 governance change；共同身份/权限/设置直接按域融入 22/23 号合同和两个既有 implementation change。
- 该批次的旧缺口已由 2026-08-11 fresh 证据覆盖：task 11.3 的 global-admin guard、11.4～11.6/11.8 的两字段 Settings、固定角色、`content_enabled`、统一管理和 no-disclosure 已实现并回归；不得继续沿用“尚无实现”的历史结论。
- `/admin/users`、`adminApi`、admin/workspace service、binding 字段/resolver、TaskRun、ContentAuditRecord 与单一 DAM adapter 是唯一复用面。11.9 Content reset-password 安全投影已通过；11.7/11.10/11.11 因 IAM provider 合同缺失保持 `[B-DAM-IAM]`，11.12 保持 `[J]`。
- DAM 权威成员/角色/凭证 provider 保持 `[B-DAM-IAM]`。在版本化 path、strict projection/command DTO、撤销/凭证语义和 provider fixture 冻结前，Content 不实现猜测协议的 consumer/stub；冻结后仍只扩展现有 `DamContractClient`、`TaskRun` 与审计。

## 4.3 2026-08-06 多租户设置/角色增量裁决

- 已确认“系统设置”继续是 platform global admin 的平台默认、Provider/模型目录/安全策略入口；现有多数 `/settings/*` 仍只校验普通 `require_admin_user`，task 11.3 尚无代码或测试证据。
- 已确认在现有头像菜单 `/settings` 内新增 Workspace 级“模型设置”Tab，不新增路由；维护者是切换到当前 Workspace 的 platform global admin，Workspace admin 与普通 User 均不可见且不得读写。现有 `LLMConfig`、`LLMSceneConfig`、`SystemSetting` 无 Workspace scope，task 11.4 尚无实现证据。
- 已确认租户 API Key 采用应用加密密文/版本/脱敏状态存 Content DB，部署主密钥来自 secret store/env；当前 `LLMConfig.api_key` 明文列尚未迁移，轮换、解密失败和 no-disclosure 证据缺失，仍由 task 11.4/11.9 阻塞。
- 已确认超级管理员采用双层作用域：管理元数据可跨租户，选定 Workspace 后业务/模型/仿真数据必须继承 Workspace admin 作用域；当前 `is_global_admin` 在若干查询中仍直接放宽范围，task 11.5/11.8 尚无实现证据。
- 最新裁决 supersede 先前权限包/Workspace-local 模板方案：当前只冻结 `super_admin|workspace_admin|content_user` 三类 Content 角色，`normal_user`/`content_enabled=false` 不开放 Content 域；现有 `/admin/users` 只有 `is_admin` 二态且可全局列账号，task 11.5/11.6/11.8/11.12 尚无实现证据。
- 以上裁决已直接融入 00/20/21/22/23、Content change 的 proposal/design/spec/tasks 与主 specs；没有新建文档或并行 change。DAM 权威 IAM 与凭证 provider 仍标记 `[B-DAM-IAM]`。

## 4.1 2026-07-31 capability gate 增补

- Content 前端按 `review_submission_enabled`、`media_reference_enabled`、`finished_video_enabled` 分项消费既有 integration status；状态读取失败只关闭跨域相关动作。本地 jobs/history、Creation 与其他 Content 路由不受全局 gate 影响。
- TDD：`frontend/tests/content-dam-integration-static.test.mjs` 先出现 2 个 RED，再以现有 `contentApi`、内容工坊和发布中心组件最小实现转为 9/9；未增加 DAM 页面、client 或模拟成功。
- 后端 `test_content_acceptance_surfaces.py` 新增 operation-scoped status 回归：compat 为 review=true/media=false/finished=false；real preflight 异常为 ready=false 且三个 gate 全 false。该文件 10 passed。
- 当前真实 cookie 浏览器读取 status=200（compat、review=true、media=false、finished=false），本地 jobs=200、发布历史可切换、`/content` 可进入；策略仿真同一会话完成真实写入/失败/重试/刷新/清理。由于当前不是 real 且 DAM 外部前置未提供，本证据不升级为真实素材、成片或审核联合通过。
- task 10.7a 已完成 Content-owned 范围；task 10.7 的 real-only 键盘证据、`[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]/[B-DAM-UI]`、D/C 流量及 G3～G5 继续阻塞。

## 5. 2026-07-31 Content-owned 收口复验

本节 supersede 上文自动化数量和前端/Creation 当前裁决；2026-07-30 的隔离 migration、镜像和合同 fixture 证据仍保留。当前 worktree 未创建新 change、未归档、未提交，也未改写历史业务数据。

| 范围 | 当前 fresh 结果 |
| --- | --- |
| Content 后端全量 | `364 passed, 8 skipped in 14.91s`；首次深层 basetemp 的单失败与默认/C:\tmp 权限错误均按 harness 诊断，改用 worktree 内短临时根后全绿 |
| Creation/Strategy 定向 | `72 passed, 4 skipped`；覆盖 manual/content_studio `not_started`、显式 review、worker 终态、script_writer 单次自动任务和精确删除 |
| DAM/安全定向 | `71 passed`；覆盖 canonical probe、real legacy confirm/reject 拒绝、生产 MCP token 与结构化安全事件 |
| Python fatal lint / mypy | 本 change 核心实现和新增测试 `ruff --select E4,E7,E9,F` 通过；8 个核心源文件 mypy 通过 |
| 前端静态/type/build | `content-dam-integration-static.test.mjs` 9/9；typecheck 通过；production build 26 routes 通过 |
| 前端 lint | Content 触及范围 `0 error / 1 no-img warning`；全仓仍为 `9 errors / 18 warnings`，9 个 error 全在 DAM-owned 页面 `[B-DAM-UI]` |
| OpenAPI / OpenSpec | 运行时只排除非合同 `/health`、`/health/oransim` 后与 snapshot 对象完全相等：`223 paths / 296 schemas`；三个既有 change strict validate 全部通过 |
| Compose/chunk | `frontend_next:/app/.next` 隔离，frontend health 从 HTML 提取真实 chunk；冷重建 89.3s 后 healthy。宿主再次 `pnpm build` 后 `/login` 10、`/content` 14、`/content/publish` 15 个引用 chunk 全部 200 |

真实 cookie disposable run `acceptance-sim-final-1785464876340`：

- actor `abf01f16-a46c-486c-a2d7-406b36361140`，Workspace `f66806cf-6f5f-4971-88a8-1a21f9455bb6`；manual Creation `6f9c0d38-957b-4602-96de-8679047b04f8` 与 content_studio Creation `099e6fb6-0492-4558-86e9-64d9ecb83aa1` 的 create 响应均为 `prediction_status=not_started`，初始 review/TaskRun 均为 0。
- 显式 UI 点击后，两次公开 review POST 返回同一 `00841a04-cca3-4315-8048-8f8ae4e28016`；独立 worker TaskRun `53ef8541-70e5-4e79-be31-682711768fbe` 完成，DB 只有 1 review/1 TaskRun，UI 复读“重新评审 / 建议通过 / low”。manual UI 仍显示“当前 Creation 未仿真”。
- 连同前一 fresh run 的两个 Creation，4 个精确 ID 均经公开 DELETE 返回 204，随后公开 GET 均为 404；DB 对这 4 个 ID 的 Creation/review/TaskRun 均为 0，策略页刷新也无匹配标题。
- 历史只读基线仍为 `review_orphans=1343`、`creation_task_orphans=3`，本轮没有扩大，也没有未经授权直接清理。因此数据库级 cascade/constraint 仍不安全，当前采用同事务 service cleanup。

当前 base Compose 已恢复并确认挂载 `content_feat_submit_adapters_content_pgdata`；中途一次未显式 `-f` 的重建自动叠加开发 override，临时切到空 `dev_pgdata`，未删除或写坏原卷。恢复后用户数 22、fixture 清理前 Creation 11，worker readiness instance 为 `1de6c9fd6029-01671ea04c1d4632aaa1fd579add9b11`，只存在 `DAM_CONTRACT_PROBE_VERIFIED=false`，不存在旧 probe 别名。

`ISSUE-55/57` 的联合浏览器裁决仍不得提前关闭：当前 in-app Browser 完成 390×844、三次刷新和真实 cookie UI 复读，但该控制层的键盘注入对基线侧栏按钮也只产生 focus、未派发 activation；同时 compat 页面不渲染 real-only 三个 DAM 控件。代码/静态语义已完成，三浏览器强刷与 real-only Enter/Space 仍需在 `[B-DAM]` 前置和可用键盘 harness 下 fresh 重放。

## 6. 2026-08-10 Wave 1 安全面

本节 supersede 本文 4.2/4.3 及 playbook 中仍把 Provider 引用、Oransim、平台日志、版本或升级描述为 Settings 产品能力的旧证据；旧记录保留用于追溯，不再作为当前合同。终端继承面冻结为 `persona_ai_enabled`、`prediction_profile`。

| Gate | 结果 | 证据 |
| --- | --- | --- |
| owner 与串行边界 | 通过 | 00/23 登记 `[W1-GUEST-CLEANUP]`、`[W1-PROD-DOCS]` 独立 owner；`main.py` 在 DAM owner 释放后串行修改；本 Wave 未修改 Provider owner 的 `setting_service.py`。 |
| Guest cleanup migration | 通过 | 一次性 PostgreSQL 从 base 升到 `pred2`，写入 1 条含 raw token 的旧 Guest 行；升至 `sec1` 后该行仍为 1，升至 `sec2_drop_guest_access` 后 `to_regclass('public.guest_access') IS NULL`，角色列为 `content_enabled,content_role`；临时库已删除。 |
| production docs probing | 通过 | 独立进程探测：production 的 `/docs`、`/redoc`、`/openapi.json` 均 404；development/test 三者均 200。真实 HTTP production 实例复验仍为三个 404。 |
| 真实 Cookie + two-Workspace RBAC | 通过 | 独立 PostgreSQL + TCP Uvicorn：Workspace admin 列账号 200 且只返回 Workspace A；content_user、content-disabled 管理账号均 403；Workspace admin 全局 Settings 403；super_admin 对 A/B 的两字段 override 均 200 且 effective 不同；伪造 `X-Workspace-ID` 为 403。 |
| 存量 Guest Cookie | 通过 | 真实 TCP 请求携带 `od_guest` 返回 401，响应包含 `Max-Age=0`；不存在 Guest route/schema/service/model/OpenAPI 兼容链，也未用 410。 |
| 自动化与合同 | 通过 | Wave 1 + prediction contract + DAM OpenAPI fixture 共 `21 passed`；Settings 静态门禁 `8 passed`；前端 `pnpm typecheck` 通过；OpenAPI 由运行路由重新生成。 |

真实 HTTP 证据使用一次性库 `wave1_cookie_rbac_evidence`，结束后 PostgreSQL 复读数据库计数为 0。未修改 LightGBM 或 metrics 公式。task 11.12 的联合浏览器刷新/页面点击仍保持 `[J]`，不得用本 API Gate 冒充完整联合 UI 签署。

## 7. 2026-08-10 本轮 Content-owned 复验与阻塞收口

本节覆盖本轮对 8.8、9.3、9.5～9.8、11.4～11.12 的复核，优先于文档中的历史数量和旧状态描述。

| 范围 | 命令/证据 | 结果 |
| --- | --- | --- |
| 安全观测与 dead-letter | `pytest tests/test_dam_task_security_events.py tests/test_dam_contract_adapter.py` | `14 passed`；补充 `dead_letter` 终态事件，字段仅含 event type、operation、contract version、Workspace hash、result、latency、retry classification；无原始 UUID、nonce、secret 或 payload |
| OpenAPI parity | `pytest tests/test_dam_content_contract_fixture.py tests/test_prediction_settings_governance.py` | `29 passed`；从 `api_router` 重生成静态快照，当前 `/api/v1/*` 合同 `220 paths / 301 schemas` 对象级一致，健康探针不写入业务快照 |
| Python lint/typecheck | `uvx ruff check --select E4,E7,E9,F ...dam 核心文件...`；`uvx mypy --ignore-missing-imports --follow-imports=skip ...` | lint 通过；`Success: no issues found in 5 source files` |
| Content frontend lint/typecheck/build | `pnpm exec eslint <Content 触及文件>`；`pnpm typecheck`；`pnpm build` | 2026-08-11 fresh：Content lint `0 errors / 10 warnings`；typecheck 通过；26 routes production build 通过 |
| ghost dependency / 第二 client | `rg` 扫描 Content pages/helpers/app/tests | `align-content-auth-with-dam-iam` 与 Content page/helper `damApi` 命中为 0；继续复用单一 `DamContractClient` |
| 全仓 frontend lint | `pnpm lint` | `10 errors / 20 warnings`；其中 9 个 DAM-owned `no-explicit-any`，另已修复 Content Settings 的 1 个 `react-hooks/set-state-in-effect`；联合全仓仍 `[B-DAM-UI]` blocked |
| DAM/RBAC/Settings 定向回归 | `pytest tests/test_dam_contract_adapter.py tests/test_dam_task_security_events.py tests/test_dam_identity_bindings.py tests/test_dam_review_integration.py tests/test_dam_media_integration.py tests/test_dam_finished_video_integration.py tests/test_dam_content_contract_fixture.py tests/test_wave1_security.py tests/test_prediction_settings_governance.py` | `86 passed`；FinishedVideo 夹具补齐既有 `Creation` 表，未改生产逻辑 |
| 前端 DAM/Settings 静态回归 | `pnpm exec node --test tests/content-dam-integration-static.test.mjs tests/settings-wiring-static.test.mjs`；`pnpm typecheck` | 2026-08-11 fresh：长 Workspace 菜单静态门禁先 RED 后 GREEN；合并 `19 passed`，typecheck 通过；保留缺省状态 fail-closed、单一 `contentApi` 与 offline build 断言 |

外部阻塞保持原样且不得用 stub/mock 标绿：

- `[B-ID-DATA]` owner 为 Content 运维 + identity data owner。缺少带 out-of-band SHA-256 的真实 `content-dam-bindings.v1` manifest、两个真实 Workspace/Actor 与 active global-admin actor；影响 Gate G3/G5、9.5、9.7、9.8、11.12。解除条件：先 dry-run，再以 expected SHA-256 + global-admin 原子 apply，逐 ID 复读 User/Workspace binding 和 ContentAuditRecord。复测命令：`python -m app.cli import-dam-bindings --manifest <manifest> --expected-sha256 <sha256> --actor-user-id <global-admin> --apply`。
- `[B-DAM]` owner 为 DAM provider team。缺少 strict OpenAPI、D-01～D-08 provider 与 C-01～C-04 对端；影响 Gate G3/G5、1.4、9.6、9.7、9.8、10.7。解除条件：双方 OpenAPI/provider contract diff 和真实 D/C 流量通过。复测命令：`pytest tests/test_dam_contract_adapter.py tests/test_dam_review_integration.py tests/test_dam_media_integration.py tests/test_dam_finished_video_integration.py`，随后使用真实 DAM base URL/cookie 重跑 API smoke。
- `[B-DAM-IAM]` owner 为 DAM identity/auth owner。缺少服务 HMAC 的版本化 IAM path、strict projection/command DTO、撤销/凭证语义和 provider fixture；现有 DAM 浏览器 JWT auth/member 路由不能冒充跨域 provider。解除条件：冻结并交付上述合同，Content 只在现有 `DamContractClient` 上实现 consumer，以现有 `TaskRun` + binding resolver + `ContentAuditRecord` 完成 authoritative-write reconciliation，再通过真实邀请/重置、撤销传播、版本漂移和双 Workspace 对账。影响 G0.5/G3/G5、9.8、11.7、11.10～11.12。复测命令：`pytest -q tests/test_dam_iam_management_contract.py tests/test_dam_iam_reconciliation.py`；随后按 playbook 的 `IAM-*`/G5 项使用四角色真实 Cookie 重放。
- `[B-OBS]` owner 为目标监控栈/运维；影响 Gate G0.5/G3/G5、8.8、9.8。Content 只交付结构化事件和 dead-letter 信号；未配置真实阈值、通知路由或演练。解除条件：以 `contract_version=dam-content.v1`、`event_type`、`workspace_hash` 等字段接入目标指标/日志系统并完成触发/恢复复测。复测命令：`pytest -q tests/test_dam_task_security_events.py tests/test_dam_contract_adapter.py`，再用目标监控栈的触发/恢复 probe 重放 replay、signature、cross-tenant、drift、backlog 和 dead-letter 事件。
- `[J]` 9.7/9.8/11.12 owner 为联合验收；影响 Gate G5 及上述三项联合任务。缺少真实 Cookie、双 Workspace、真实 provider/binding/canary 环境；因此不宣称 DAM 素材引用、pending/confirmed/rejected、成片单选或执行前失效的联合浏览器通过。解除后复测命令：按现有 `docs/playbook/browser-click-acceptance.md` 的 DCI real、IAM、G5 条目使用四角色 Cookie 重放，并将 evidence、rollback/canary 条件交付 umbrella change。

11.4～11.6、11.8 的 Content RBAC/Workspace settings API 证据继续有效；11.9 Content reset-password 安全投影已复核通过；11.7、11.10、11.11 依赖 `[B-DAM-IAM]` provider，11.12 依赖 `[J]` 真实 Cookie 浏览器，均保持未完成。

## 8. 2026-08-11 fresh apply/verify 进行中

本节按 docs-first 纪律记录本轮 fresh 事实；修复、测试和最终 Gate 结果完成后在同节复写状态，不沿用旧的绿色结论。

| 范围 | 当前事实 | 验收状态 / 下一步 |
| --- | --- | --- |
| Content 后端与 OpenSpec | DAM/RBAC/Settings 定向 `86 passed`；`openspec validate implement-content-side-dam-integration --strict` 通过 | Content 可独立分支通过 |
| 2026-08-11 continuation backend/security | `pytest -q tests/test_dam_task_security_events.py tests/test_dam_contract_adapter.py`；`pytest -q tests/test_dam_content_contract_fixture.py tests/test_dam_task_security_events.py tests/test_wave1_security.py tests/test_prediction_settings_governance.py` | `14 passed` + `46 passed`；dead-letter/replay/signature/cross-tenant/drift structured-event tests and RBAC/settings/OpenAPI fixture pass |
| OpenAPI direct parity | `FastAPI(api_router).openapi()` vs `docs/Content/api-contracts/openapi-schema.json` | exact object equality: `220 paths / 301 schemas`; production `_fastapi_app` health/docs routes are intentionally outside the `/api/v1/*` snapshot |
| RBAC/Settings pytest teardown | 2026-08-11 fresh 单进程复跑 `tests/test_wave1_security.py tests/test_prediction_settings_governance.py`；真实 ASGI 请求依次返回预期 `200/403`，模块级 in-memory aiosqlite engine 显式 dispose 后 runner 正常退出 | `39 passed`；11.4/11.8 Content-owned 子门禁通过；四角色真实浏览器与 DAM 联合证据仍按 `[J]` blocked |
| 前端静态/typecheck/Content lint | DAM/Settings 静态 `17 passed`；typecheck 通过；Content 触及 lint `0 error / 9 warning` | Content 静态子门禁通过 |
| 2026-08-11 continuation frontend | `pnpm exec node --test tests/content-dam-integration-static.test.mjs tests/settings-wiring-static.test.mjs`; `pnpm typecheck`; focused Content eslint; `pnpm build` | `19 passed`; typecheck/build 通过；focused Content lint `0 errors / 10 warnings`; production build `26 routes` 通过 |
| 前端 production build | 首次 `next build` 在 `next/font/google` 请求 `fonts.gstatic.com` 失败后报 Turbopack 内部字体模块不可解析；新增离线门禁先 RED，移除构建期 Google 字体依赖后门禁 GREEN | `pnpm build` fresh 通过，26 routes 完成；9.3 重新勾选 |
| DAM provider 只读复查 | `C:\Users\24965\Desktop\refactoring_project\apps\api-dam` 仍是旧本域路由；README 明确 Content callback 尚为 TODO，未发现 `dam-content.v1`、D-01～D-08/C-01～C-04 strict OpenAPI 或 IAM projection/command contract | `[B-DAM]`/`[B-DAM-IAM]` 保持 blocked；owner 分别为 DAM provider team 与 DAM identity/auth owner；解除后运行双方 OpenAPI/provider diff、真实 D/C/IAM 流量和撤销对账 |
| binding manifest 复查 | `rg --files` 仅发现显式命名的 `apps/api/content/tests/fixtures/mock_content_dam_bindings_v1.json`；工作区、DAM 仓库和运行配置未发现真实 `content-dam-bindings.v1` bytes/out-of-band SHA-256 | `[B-ID-DATA]` 保持 blocked；mock 不计为真实输入；owner 为 Content 运维 + identity data owner；解除后先 dry-run，再执行 `python -m app.cli import-dam-bindings --manifest <manifest> --expected-sha256 <sha256> --actor-user-id <global-admin> --apply` 并复读审计 |
| 真实 Cookie 浏览器预验收 | 当前 compose 的真实 Cookie 登录成功，`/admin/users` 可读；super_admin 切换到第二 Workspace，将两字段保存为人格仿真 + Persona enabled，刷新后复读 `当前工作空间覆盖`，随后点击恢复继承并复读 `全局默认`，临时 override 已清理；环境仅 1 个启用账号，其他 26 个均停用，当前模式为 compat，未提供真实 DAM provider/binding/secret | 完成 11.12 的 super_admin 双 Workspace 子分支；9.7/9.8/11.12 的其他三角色、no-disclosure、真实 D/C 流量和 Gate 交接继续 `[J]` blocked，不升级为联合通过 |
| 2026-08-11 continuation fresh 门禁 | 后端 DAM/RBAC/Settings `86 passed`；OpenAPI router snapshot 与文档对象级相等 `220 paths / 301 schemas`；fatal ruff 通过；focused mypy `Success: no issues found in 5 source files`；Content lint `0 error / 10 warnings`；前端静态 `19 passed`；typecheck 与 26-route build 通过；strict validate 通过 | 9.3 与 Content-owned 子门禁继续通过；全仓 lint `9 errors / 20 warnings` 且 9 error 全在 DAM-owned 页面，`[B-DAM-UI]` 不变 |
| 真实 frontend 容器与 Workspace 长菜单 | `content_feat_submit_adapters-frontend-1` 只重建 frontend，等待 healthy；in-app Browser 1280×720 使用真实 Cookie | 容器 26 routes build/typecheck 后 healthy；`/admin/users` 复读 27 账号/1 启用/21 Workspace；第二 Workspace 设置为快速仿真、未启用人格增强、全局默认；修复后从首项切换第二 Workspace 并滚动点击末尾 `My Workspace` 恢复，0 console error。四角色与 DAM real 联合分支仍 blocked |

## 9. 2026-08-11 分层口径与深测续验

用户已确认采用“Content-owned readiness / DAM-real joint Gate”分层定义：Content 自有业务和 compat 路径继续深测并保持可用；真实 DAM 三链路、IAM、观测告警和四角色联合浏览器证据仍是独立外部 Gate。

本轮可复现的 Content 定向结果：

- `apps/api/content` 工作目录执行 `python -m pytest -q tests/test_dam_task_security_events.py tests/test_dam_contract_adapter.py tests/test_dam_content_contract_fixture.py tests/test_dam_identity_bindings.py`：`25 passed`。
- `frontend` 工作目录执行 `pnpm exec node --test tests/content-dam-integration-static.test.mjs`：`11 passed`；`pnpm typecheck`：通过。
- DAM 核心文件执行定向 `ruff check`：通过；全仓 `ruff check app tests` 仍存在既有非 DAM 错误，因此不能把全仓 Python lint 写成绿灯。
- `openspec validate implement-content-side-dam-integration --strict`：通过；未重新运行 production build，沿用同日已记录的 26-route fresh build 证据。

文档/代码差异已收口如下：

1. 真实 manifest 解除命令已修正为 `python -m app.cli import-dam-bindings --manifest <manifest> --expected-sha256 <sha256> --actor-user-id <global-admin> --apply`；执行时必须使用带 async SQLAlchemy driver 的 Content 容器或显式 `DATABASE_URL`。
2. `tests/test_dam_iam_management_contract.py` 和 `tests/test_dam_iam_reconciliation.py` 当前不存在，只能作为 DAM IAM 合同交付后的新增复测入口，不得在当前报告中伪称已运行。
3. 当前快照以运行对象等值的 `220 paths / 301 schemas` 为准；旧章节的 218/223 paths 或旧 Settings/IAM 描述仅保留历史追踪。
4. 8.8 的结构化事件与 dead-letter 已就绪，但 `[B-OBS]` 监控阈值、通知路由和触发/恢复演练仍未完成；9.3 的勾选仅覆盖 Content-owned 定向门禁。

以上修订不关闭任何外部 blocker，不改变 90/100、不可 archive、不可宣称联合生产完成的结论。

## 10. 2026-08-11 continuation fresh container/PostgreSQL re-run

本轮在不改变工作区既有用户改动的前提下重新执行 Content-owned 门禁，并把真实数据库证据与外部 blocker 分开记录：

| 范围 | 命令/证据 | 结果 |
| --- | --- | --- |
| Content full regression | `DATABASE_URL=sqlite+aiosqlite:///:memory: PYTHONPATH=. .venv/Scripts/python.exe -m pytest -q`（`apps/api/content`） | `451 passed, 8 skipped in 24.71s`；未使用 mock 代替本地业务回归 |
| DAM/RBAC/Settings focused regression | `.venv/Scripts/python.exe -m pytest -q tests/test_dam_task_security_events.py tests/test_dam_contract_adapter.py tests/test_dam_content_contract_fixture.py tests/test_dam_identity_bindings.py tests/test_dam_review_integration.py tests/test_dam_media_integration.py tests/test_dam_finished_video_integration.py tests/test_wave1_security.py tests/test_prediction_settings_governance.py` | `86 passed in 14.79s` |
| OpenAPI direct parity | `FastAPI().include_router(api_router, prefix="/api/v1").openapi()` 与 `docs/Content/api-contracts/openapi-schema.json` 对象比较 | `runtime paths=220 schemas=301`、`doc paths=220 schemas=301`、`exact=True` |
| Focused Python quality | `uvx ruff check --select E4,E7,E9,F <DAM 接线文件>`；`uvx mypy --ignore-missing-imports --follow-imports=skip app/adapters/dam_contract.py app/api/dam_integrations.py app/application/dam_identity_service.py app/models/inbound_dam_receipt.py app/schemas/dam_integration.py` | Ruff `All checks passed`；mypy `Success: no issues found in 5 source files`。`publishing_executors.py` 的既有 union alias 诊断不纳入本 change focused 5-file 门禁，不宣称全仓 mypy 全绿 |
| Frontend quality | `pnpm exec node --test tests/content-dam-integration-static.test.mjs tests/settings-wiring-static.test.mjs`; `pnpm typecheck`; focused eslint; `pnpm build` | 静态 `19 passed`；typecheck 通过；focused Content eslint `0 errors / 10 warnings`；production build `26 routes` 通过 |
| Full frontend lint boundary | `pnpm lint` | `9 errors / 20 warnings`；9 个 error 全在 `frontend/src/app/(dashboard)/dam/*` 的 DAM-owned 页面，继续标记 `[B-DAM-UI]`，不越界修复 |
| Existing compose smoke | `docker compose -f docker/content/docker-compose.yml ps`；`curl.exe -m 5` 探测 API/frontend/nginx 路由 | API、worker、PostgreSQL、frontend、nginx、oransim healthy；`/health=200`、`/api/v1/health=401`（未认证符合门禁）、`/`、`/content`、`/content/publish`、`/admin/users` 均 `200` |
| In-app Browser real Cookie re-read | in-app Browser existing session：`/content` → `/content/publish` → `/admin/users` → `/settings` | 真实 `acceptance-admin` Cookie 会话保持登录；Content workshop、Publish center、Users 页面可见；Settings 页面可读当前 Workspace 和预测/Provider 分区。当前会话仅为 super_admin，未将本地页面可达性升级为四角色或 DAM-real 联合证据 |
| API docs environment gate | `.venv/Scripts/python.exe -m pytest -q tests/test_wave1_security.py`；compose `ENVIRONMENT=development` probes | `15 passed` 覆盖 production docs disabled/development docs enabled 配置；当前验证 compose 明确为 development，因此 `/docs`、`/redoc`、`/openapi.json` 返回 `200` 属预期，不作为 production exposure 证据 |
| Fresh PostgreSQL migration/constraints | 一次性库 `codex_content_dam_verify_20260811`：`create database` → `DATABASE_URL=postgresql+asyncpg://.../codex_content_dam_verify_20260811 .venv/Scripts/python.exe -m alembic upgrade head` → `CONTENT_DAM_POSTGRES_URL=... .venv/Scripts/python.exe -m pytest -q tests/test_dam_postgres_migration.py` → `drop database` | `alembic upgrade head` 成功；`3 passed in 66.40s`；测试库已删除并复查 `pg_database` 计数为 `0` |
| Default DB driver guard | 未显式设置异步 `DATABASE_URL` 时直接运行 pytest | 收集期因 `psycopg2` 非 async driver 失败；该环境配置问题已在本证据中显式记录，复测必须使用 `sqlite+aiosqlite` 或 `postgresql+asyncpg`，不把它写成业务回归失败 |

本轮没有发现真实 manifest、DAM provider/IAM contract、四角色 Cookie、双 Workspace 联合 real 流量或观测阈值/通知/演练输入；`[B-ID-DATA]`、`[B-DAM]`、`[B-DAM-IAM]`、`[B-OBS]`、`[J]` 及 G3～G5 继续 blocked。上述本地/容器证据只表示 Content-owned readiness，不能用于 archive 或联合生产签署。

## 11. OpenSpec verify report (2026-08-11)

| 维度 | 结果 |
| --- | --- |
| Completeness | `90/100` tasks complete；未完成项为 `1.4, 9.5, 9.6, 9.7, 9.8, 10.7, 11.7, 11.10, 11.11, 11.12`。其中 `1.4/9.5/9.6/11.7/11.10/11.11` 等待外部合同或真实输入，`9.7/9.8/11.12` 为联合 `[J]`，`10.7` 为真实三浏览器键盘 harness/Gate 证据缺口。 |
| Correctness | Content-owned requirements 有代码、定向回归、OpenAPI parity、真实 PostgreSQL/compose smoke 和当前 super_admin Cookie 页面证据；real provider、真实 manifest、四角色 Cookie、IAM authority、观测阈值与 G3-G5 场景明确标记未覆盖，不以 stub/mock/compat 推断。 |
| Coherence | 实现继续复用单一 `DamContractClient`、binding resolver、Asset、PublishingJob、TaskRun、ContentAuditRecord、`contentApi` 和现有 UI；未发现第二 DAM client、identity ledger、outbox、素材库或共享密码表。 |

### CRITICAL（archive 前必须解除）

- 真实 `content-dam-bindings.v1` manifest、外带 SHA-256、两个真实 Workspace/Actor 和 active global-admin actor 缺失（`[B-ID-DATA]`，影响 G3/G5/9.5/9.7/9.8/11.12）。
- DAM strict OpenAPI、D-01～D-08/C-01～C-04 provider 与真实 D/C 流量缺失（`[B-DAM]`，影响 1.4/9.6/9.7/9.8/10.7/G3/G5）。
- DAM 权威 IAM projection/command、撤销/凭证语义和 provider fixture 缺失（`[B-DAM-IAM]`，影响 11.7/11.10/11.11/11.12/G0.5/G3/G5）。
- 四角色真实 Cookie、双 Workspace real 浏览器路径与 G5/canary/rollback 交接缺失（`[J]`，影响 9.7/9.8/11.12）。

### WARNING（联合 Gate 前必须完成）

- 目标监控栈的 replay/signature/cross-tenant/drift/backlog/dead-letter 阈值、通知路由和触发/恢复演练缺失（`[B-OBS]`）；当前仅有可测试脱敏结构化事件。
- 全仓 frontend lint 仍有 9 个 DAM-owned 页面 error（`[B-DAM-UI]`）；Content 触及范围已无 error，但不能把全仓 lint 写成全绿。

结论：strict validate 通过且 Content-owned readiness 可独立深测，但存在 CRITICAL 外部 blocker，不能 archive、不能宣称 DAM-real 联合生产完成，也不能将当前 change 的 tasks 全部勾选。
