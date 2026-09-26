# Tasks: 域级授权与统一身份

## 1. 身份模型与迁移

- [x] 1.1 在 `apps/api/content/app/models/user.py` 中把 `content_role` 的 `CHECK` 约束扩展为包含 `'none'`，并同步 `app/security_roles.py` 的 `ContentRole` Literal 与 `CONTENT_ROLES` frozenset。
- [x] 1.2 新增 `workspace_domain_grants` 模型（`workspace_id`、`domain`、`enabled`、`role_overrides`、审计列），置于 `apps/api/content/app/models/`。
- [x] 1.3 编写 Alembic 迁移：加 `content_role` 约束新值、建 `workspace_domain_grants` 表、折叠并删除 `users.content_enabled`。
- [x] 1.4 迁移脚本中输出"将被折叠的 `content_enabled=false AND content_role != 'none'` 行数"并写入迁移日志，供人工复核。
- [x] 1.5 全仓 grep `content_enabled`，逐一改造读取点：`app/security_roles.py`、`app/application/auth_service.py`、`app/application/admin_service.py`、`app/api/auth.py`。
- [x] 1.6 实现推导函数 `effective_content_access(user, workspace_grant) -> bool`，作为唯一判定入口，禁止散落判断。

## 2. 域授权

- [x] 2.1 实现 `workspace_domain_grants` 的读写服务，含 `role_overrides` 的取值合法性校验（仅允许 `dam_admin/dam_operator/dam_editor/dam_copywriter/dam_downloader`）。
- [x] 2.2 在 `app/application/workspace_service.py` 中接入域开关，使 workspace 创建/更新可设置售出域。（`create()` 默认开通 Content 域以防新租户全员锁死；新增 `set_domain_grant()`）
- [x] 2.3 在鉴权路径中把"域未售出"作为 fail-closed 条件：该 workspace 内任何用户不得获得未售出域的权限。落点 `domain_grant_service.content_access_granted()`，已替换 `deps.py`(1)、`account_context_service.py`(5)、`main.py`(2) 共 8 处域盲判定；迁移回填存量 workspace 授权以避免全员锁定。

## 3. 创建入口

- [x] 3.1 在 `app/schemas/admin.py` 的 `AccountCreateRequest` 增加 `access: Literal["content","dam","both"]`，并移除 `content_enabled` 字段。
- [x] 3.2 在 `app/application/admin_service.py` 实现三分支写入语义（见 design.md D4），`dam` 分支写 `content_role='none'` 的身份行。
- [x] 3.3 实现 `app/application/dam_projection_service.py`，同步直写 `dam.users` / `dam.workspaces` / `dam.workspace_members`；`dam`/`both` 分支不再落待绑定记录、不再依赖离线 ETL，且不触碰 DAM IAM 写路由（仍 409）。
- [x] 3.4 更新 `app/api/admin.py` 的响应体，暴露 `access` 与 `dam_binding_status`，移除 `content_enabled`。（`AccountResponse` 已含 `access`/`dam_binding_status`，`admin_service._account_response` 按 `content_role`/`dam_actor_id` 推导）
- [x] 3.5 确认 `routers/iam.py` 的 `POST/PATCH/DELETE /iam/actors` 仍返回 `409 CONTENT_IAM_AUTHORITY`（回归断言）。（`test_security_regressions.py` 已断言；本次改动未触碰 DAM 侧代码）

## 4. 角色映射

- [x] 4.1 新增单一映射函数 `default_dam_role(content_role) -> str`，覆盖 `super_admin→dam_admin`、`workspace_admin→dam_admin`、`content_user→dam_downloader`，对 `none` 返回"不生成投影"。
- [x] 4.2 接入 workspace 覆盖：优先读 `workspace_domain_grants.role_overrides`，其次回落到默认函数。（`dam_projection_service.resolve_dam_role`，优先级 显式 > 覆盖 > 默认）
- [x] 4.3 投影路径调用该函数，确保**不再产生** `dam_pending` 业务成员。（落点 `auth_service._sync_user_to_dam` + seed；实测 `dam.workspace_members` 中 `dam_pending` 计数为 0）
- [x] 4.4 增加断言：未开通 DAM 的身份不得在 `dam.workspace_members` 落行。（seed verify 的纯域边界断言逐 email 校验）

## 5. 验收 Seed

- [x] 5.1 在 `apps/api/content/scripts/golden_seed.py` 中把用户图扩为 7 人（见 design.md D7 表），`content_role` 与 `dam_role` 严格按表。
- [x] 5.2 写入两份 workspace 级 `dam` 授权 `role_overrides`（源：`{"workspace_admin":"dam_operator"}`；克隆：`{"workspace_admin":"dam_editor","content_user":"dam_copywriter"}`），使 5 个 content 用户的 `dam_role` 两两不同（#1+#4 默认同值，必须覆盖 #4 才能拉开）。
- [x] 5.3 重写 `verify()`：分别校验 `content.users` 与 `dam.users` 两侧（人数、角色矩阵、每 workspace 归属、纯域边界、`dam_role != dam_pending`、enable 判定跨两域 + workspace membership）。
- [x] 5.4 边界断言：#6 有 Content 角色且无 DAM projection；#7 有 DAM projection 且 `content_role='none'`。
- [x] 5.5 seed 直接同步写入 DAM 投影（与 `dam_projection_service` 同一套 `resolve_dam_role` 语义），不依赖任何 ETL；并写入两份 `workspace_domain_grants`（content 与 dam 均 enabled）。

## 6. 前端

- [x] 6.1 在 `frontend/src/app/(dashboard)/admin/users/page.tsx` 增加 `access` 三选一，替换现有"开通 Content 域"勾选框。
- [x] 6.2 角色下拉按所选 `access` 收敛：`dam` 时不展示 Content 角色选择。（`form.access !== "dam"` 门控 Content 角色；同时新增 `DAM 角色` 下拉，`form.access !== "content"` 时出现，纯 DAM 创建必须显式指定 `dam_role` 否则后端 422）
- [x] 6.3 同步 `frontend/src/lib/api/admin.ts` 的类型与请求体。
- [x] 6.4 列表页展示域形态（纯 Content / 纯 DAM / 跨域）与 DAM 绑定状态。（新增"域形态"列 + `domainFormLabel`/`domainFormTone`，跨域与纯 DAM 附加显示 `DAM 绑定：<status>`；空态/加载态 colSpan 6→7）

## 7. 测试与验证

- [x] 7.1 Content 定向单测：`content_role='none'` 身份不得获得任何 Content 权限；未售出域 fail-closed。（新增 `tests/test_domain_scoped_access.py`，含 HTTP 层 403 断言 —— 未售出域的 workspace_admin 拿到 403 而非 401）
- [x] 7.2 映射函数单测：默认三条映射 + workspace 覆盖优先级 + `none` 不生成投影。（同文件 4 个用例，含 `dam_pending` 拒绝）
- [x] 7.3 7 人跨域断言落在 seed 自身的 `verify()`（`len(users)!=7`、角色矩阵 1/2/3/1、`dam.users==6`、`dam_pending==0`、纯域边界逐 email 校验）；已有 `tests/test_golden_seed.py` 6 用例保持通过。
- [x] 7.4 DAM 侧回归：IAM 写路由 409 合同不变。（`tests/test_security_regressions.py:56` 断言 409 + `CONTENT_IAM_AUTHORITY`；DAM 套件实跑 66 passed / 2 skipped）
- [x] 7.5 前端静态回归断言更新。（新增 `frontend/tests/admin-domain-access-static.test.mjs` 4 用例；全部 `.test.mjs` 静态测试通过）
- [x] 7.6 真实容器验收：`docker compose exec content-api python -m app.scripts.golden_seed verify` 通过（`status: ready`）；真实 HttpOnly Cookie 登录覆盖纯 DAM 用户（signin 200、`content_role=none`、`dam_actor_id` 已绑定；读 Content 路由 403 fail-closed）；**真实浏览器点击验收**用 Playwright 1.60 驱动系统 Edge 完成（access 三态切换、纯 DAM 账号创建、列表渲染），并在过程中抓到并修掉「纯 DAM 账号被渲染成 Content 用户」的 UI 缺陷。Tabbit 后端 exit 69 不可用，已改用 Edge。详见 `verification-evidence.md` 第 4、6 节。

## 8. 文档与收口

- [x] 8.1 更新 `docs/Content/22-DAM域对接契约清单.md`，写入域级授权与 `access` 语义。（新增第 2.1 节：身份/成员解耦、`content_enabled` 退役、域授权事实源、创建入口、同步投影无 ETL、映射优先级）
- [x] 8.2 更新 `docs/GOLDEN-SEED.md` 的 7 人模型与新增命令顺序。（修正过期的 `CODEX_*` 变量名为 `TEXT_*`；新增七身份两域验收图与 `verify` 断言清单；标注无 ETL 步骤）
- [x] 8.3 标注 `docs/common/03-权限矩阵.md` 的跨域组合矩阵已由本 change 落地或仍为草稿。（新增状态更新块：矩阵已落地、`content_admin` 已不存在、纯域边界可表达、能力随租户域配置变化）
- [x] 8.4 生成 `verification-evidence.md`，包含迁移前后行数、verify 输出、真实 Cookie 验收截图/日志。（含迁移前后状态、三套测试结果、seed JSON、Cookie 验收 8 步、8 个缺陷记录、未完成项说明）

