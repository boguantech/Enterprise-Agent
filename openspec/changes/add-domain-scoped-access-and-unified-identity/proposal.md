## Why

Content（内容生产）与 DAM（数字资产管理）在业务上是**两个可以独立售卖的域**，workspace 是企业租户的**发售单元**——超级管理员可以选择只售出其中一个域。但当前实现把二者绑成了 1:1 的固定关系：

1. **身份与成员耦合**。`content.users` 同时充当身份表与 Content 成员表：`content_role` 为 `NOT NULL` 且受 `CHECK (content_role IN ('super_admin','workspace_admin','content_user'))` 约束（`app/models/user.py`），无法表达"有身份、但未开通某域"。`content_enabled` 本意是"未开通 Content"，但它只是一个布尔，与角色语义重叠，且无法承载域级授权。
2. **DAM 身份没有产品级入口**。`dam.users` / `dam.workspace_members` 只能由 `scripts/golden_seed.py` 或 `workers/import_legacy_core_data.py` 派生；DAM IAM 写路由硬返回 `409 CONTENT_IAM_AUTHORITY`（`apps/api-dam/routers/iam.py`）。因此产品里**根本产不出"只用 DAM"的用户**。
3. **角色映射缺失且投影不可用**。没有显式的 `content_role → dam_role` 映射，投影成员一律落 `dam_pending`，而 `dam_pending` 被 `apps/api-dam/dependencies/permissions.py` 的业务 API 明确拒绝——即投影出来的成员事实上不可用。
4. **验收图与真实模型脱节**。`verify()` 固定 5 人并强制全量 `content_enabled`，既装不下纯域用户，也无法校验域边界。

## What Changes

- `content.users` **升格为统一身份表**：`content_role` 增加显式枚举值 `none`，表示"该身份未开通 Content 域"，使**身份**与**域成员关系**解耦。
- `content_enabled` **退役**：有效 Content 访问由 `content_role != 'none'` **且** workspace 域授权开启 Content 共同推导，消除两级开关。
- 新增 `workspace_domain_grants` 表，承载 workspace 级的**域开关与角色覆盖**，作为"该租户售出哪些域、各角色映射到什么"的唯一事实源。
- 扩展 Content admin 创建入口，增加 `access ∈ {content, dam, both}`：
  - `content`：写身份行 + Content 角色，并同步 DAM projection；
  - `dam`：写身份行（`content_role='none'`），经**受审计 HMAC/ETL** 写 `dam.users` / `dam.workspace_members`；
  - `both`：两侧都写。
- 新增**单一显式默认映射函数** `content_role → dam_role`（`super_admin→dam_admin`、`workspace_admin→dam_admin`、`content_user→dam_downloader`），支持 workspace 级覆盖；未开通 DAM 的身份**不得**生成 `dam_pending` 业务成员。
- `verify()` 重写为 **7 人、跨两域**校验。
- **维持不变**：DAM 的 `POST/PATCH/DELETE /iam/actors` 仍返回 `409`；不新增 DAM 登录/注册；统一登录入口与凭据机制不变。

## Capabilities

### New Capabilities

- `domain-scoped-access`: 身份与域成员关系解耦；workspace 级域授权决定该租户售出哪些域；角色在各自域内独立授予；允许纯 Content、纯 DAM 与跨域三种形态。

### Modified Capabilities

- `golden-seed-acceptance-data`: 验收图从 5 人扩为 7 人；改为跨 `content.users` 与 `dam.users` 两域分别校验；新增纯域边界断言与"所有启用 DAM 成员 `dam_role != dam_pending`"断言。

## Impact

- Backend(Content)：`app/models/user.py`（角色枚举与约束）、`app/security_roles.py`、`app/application/{auth_service,admin_service,dam_identity_service}.py`、`app/schemas/admin.py`、`app/api/admin.py`、`app/cli.py`；新增 Alembic 迁移（`content_role` 增加 `none`、`workspace_domain_grants` 建表、存量 `content_enabled` 折叠）。
- Backend(DAM)：`models/user.py`、`dependencies/permissions.py`、`routers/iam.py`（维持 409 合同）。
- Frontend：`src/app/(dashboard)/admin/users/page.tsx`（access 选择 + 域内角色）。
- Seed：`apps/api/content/scripts/golden_seed.py`（7 人图、映射函数、跨域 verify）。
- Ops：无 Compose 变更、无镜像变更。
- **明确不做**：不新增 DAM 登录/注册；不放宽 DAM IAM 写路由；不引入第二套鉴权链路；不改变统一登录入口与 HttpOnly Cookie 语义；不新增跨 schema 外键。
