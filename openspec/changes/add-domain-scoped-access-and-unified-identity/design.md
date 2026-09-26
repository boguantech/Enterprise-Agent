# Design: 域级授权与统一身份

## Context

Content 与 DAM 是两个可以独立售卖的产品域。workspace 承担"企业发售单元"的角色：超级管理员为某个 workspace 配置售出哪些域，该 workspace 的管理员只能在**已售出的域内**配置角色，无法触及另一域。

这要求角色模型从当前的"单一 Content 角色"扩展为**三维**：

```
content_role × dam_role × workspace 域授权
```

并允许三种合法形态：纯 Content、纯 DAM、跨域。

现状的四条硬约束（见 `proposal.md`）使得该模型无法表达，因此需要同时改动身份模型、授权事实源、创建入口与验收图。

## Goals / Non-Goals

**Goals**

- 身份与域成员关系解耦，身份可以存在而不开通任一域。
- workspace 级域授权成为"售出哪些域"的唯一事实源。
- 纯 DAM 用户在**不新增 DAM 登录**的前提下可被创建并登录（复用统一登录机制）。
- 角色映射显式、可覆盖、可断言。

**Non-Goals**

- 不实现 DAM 独立的登录/注册/密码体系。
- 不放宽 DAM IAM 写路由的 409 合同。
- 不引入跨 schema 外键或共享数据库。
- 不改变前端 Information Architecture（不新增 DAM 用户管理页）。

## Decisions

### D1. `content_role` 增加显式枚举值 `none`，而非改为可空

**决定**：`content_role` 保持 `NOT NULL`，`CHECK` 约束扩展为包含 `'none'`。`'none'` 表示"该身份未开通 Content 域"。

**理由**：可空会让 `NULL` 与"未开通"语义混淆，且现有代码大量采用 `content_role == "content_user"` 形式的分支判断，在 `NULL` 下会静默走 else；显式 `'none'` 让"未开通"成为**可搜索、可断言、可索引**的状态。代价是需扫描所有读取 `content_role` 的位置。

**影响面**：`app/models/user.py`、`app/security_roles.py`、`app/application/*`、`app/schemas/admin.py`、前端 `admin/users/page.tsx`。

### D2. `workspace_domain_grants` 新建表承载域开关与角色覆盖

**决定**：新增表，字段至少包含 `workspace_id`、`domain`（`content` / `dam`）、`enabled`、`role_overrides`（JSONB）、审计列。

**理由**：这是**授权数据**，需要参与鉴权查询与审计，并需在 `verify()` 中做结构化断言。塞进现有 workspace settings 会退化为非结构化的隐式契约，无法验证。该表由 Content 拥有并驱动，符合"Content 是 IAM 权威"的既有契约（`docs/Content/22-DAM域对接契约清单.md`）。

**授权判定**：有效 Content 访问 = `content_role != 'none'` **AND** 该 workspace 的 `content` 域 `enabled`。

### D3. `content_enabled` 退役，改为推导

**决定**：删除 `users.content_enabled` 列；所有读取点改为由 `content_role != 'none'` 与 workspace 域授权推导。

**理由**：`content_enabled=false` 与新的 `content_role='none'` + 域授权语义重叠，保留会造成两级开关打架。单一事实源更易断言。

**迁移**：存量 `content_enabled=false AND content_role != 'none'` 的行需决策——建议迁移为 `content_role='none'` 并在迁移报告中列出行数（该组合在真实库中应极少）。

### D4. 创建入口增加 `access ∈ {content, dam, both}`

| access | 写 content.users | Content 角色 | 写 DAM |
|---|---|---|---|
| `content` | 是 | 有效角色 | 同步 projection |
| `dam` | 是（身份行，`content_role='none'`） | `none` | 经受审计 HMAC/ETL |
| `both` | 是 | 有效角色 | 经受审计 HMAC/ETL |

**关键点**：`dam` 分支**仍然创建身份行**——否则该用户没有凭据、无法登录。它只表示"该身份未开通 Content 域"。

**写入时机**：`dam` / `both` 的 DAM 侧写入**不**同步完成，落为待绑定记录后由既有离线 ETL（`dam_identity_service.import_dam_bindings`，`app/cli.py` 的 `import-dam-bindings`）落库。这是为了保持 Content→DAM 单向、受审计、可回放的既有方向，且不与"不放宽 DAM IAM 写路由"冲突。

### D5. 单一显式默认映射函数 + workspace 可覆盖

**默认函数**：

```
super_admin     -> dam_admin
workspace_admin -> dam_admin
content_user    -> dam_downloader
```

workspace 可通过 `workspace_domain_grants.role_overrides` 覆盖个别映射（例如把某个 `workspace_admin` 降为 `dam_operator`）。

**不变式**：未开通 DAM 的身份**不得**生成 `dam_pending` 业务成员；`dam_pending` 仅可作为"尚未分配"的瞬时中间态，且不得出现在 verify 通过态中。

### D6. `content_role='none'` 的身份仍挂 `workspace_id`

**决定**：`workspace_id` 表达"归属哪个租户/发售单元"，与"是否开通该域"**解耦**。DAM-only 用户仍挂在某个 Content workspace 上，只是 `content_role='none'`。

**理由**：置空会让 Content 侧出现大量 `workspace_id IS NULL` 分支，且租户归属将只能由 DAM 侧表达，削弱 Content 的 IAM 权威地位。`verify()` 的每-workspace 角色计数须**忽略** `none` 用户。

### D7. 验收图扩为 7 人

| # | 身份 | content_role | dam_role | 来源 | 域形态 |
|---|---|---|---|---|---|
| 1 | super-admin | `super_admin` | `dam_admin` | 默认映射 | 跨域 |
| 2 | source-admin | `workspace_admin` | `dam_operator` | 源 workspace 覆盖 | 跨域 |
| 3 | source-user | `content_user` | `dam_downloader` | 默认映射 | 跨域 |
| 4 | clone-admin | `workspace_admin` | `dam_editor` | 克隆 workspace 覆盖 | 跨域 |
| 5 | clone-user | `content_user` | `dam_copywriter` | 克隆 workspace 覆盖 | 跨域 |
| 6 | content-only | `content_user` | — | 不投影 | 纯 Content |
| 7 | dam-only | `none` | `dam_admin` | 显式指定 | 纯 DAM |

- Content 域校验：`super_admin=1`、`workspace_admin=2`、`content_user=2`（第 6 人计入 `content_user`；第 7 人不计入）。
- DAM projection 校验：覆盖 #1–#5 与 #7 共 6 个 DAM 成员。
- **覆盖必须落在 #2、#4、#5 三处**：默认映射把 `super_admin` 与 `workspace_admin` 都收敛到 `dam_admin`，只覆盖 #2、#5 会让 #4 与 #1 撞成同一个 `dam_admin`，无法达成"5 个两两不同"。DAM 角色全集共 5 个，恰好被 #1–#5 占满。
- 覆盖配置落点：源 workspace 的 `dam` 授权 `role_overrides={"workspace_admin":"dam_operator"}`；克隆 workspace 的 `dam` 授权 `role_overrides={"workspace_admin":"dam_editor","content_user":"dam_copywriter"}`。
- 用户 #7 的 `dam_role` 为显式指定（`content_role='none'` 无法由默认函数推导），与 #1 同值但不在"5 个 content 用户两两不同"的约束范围内。

## Migration Strategy

1. 新增 Alembic 迁移：`content_role` 约束加 `'none'`；创建 `workspace_domain_grants`；折叠并删除 `content_enabled`。
2. 迁移**不**触碰 `dam.*` schema 的既有行，DAM 侧由 ETL 重放。
3. 迁移前须备份 Content 库（`pg_dump content_platform`）。当前已有基线备份：`D:/backups/content_platform_pre_rebuild.dump`。
4. 迁移为破坏性（删列），须提供可回滚路径并在报告中标注不可逆项。

## Risks / Trade-offs

- **与在飞 change 撞车**：`review-database-base-tables-20260914`（0/16 tasks）动的是库表基线，与本 change 的 `content.users` 约束改动**可能冲突**。建议排期上先落地本 change 的迁移，再让基线 review 对齐。
- **退役 `content_enabled` 是破坏性变更**：任何遗漏的读取点会静默放行或拒绝。缓解：全仓 grep + 定向测试 + 真实 Cookie 验收。
- **DAM 侧写入仍依赖离线 ETL**：创建 DAM 用户后不会立即在 DAM 可见。这是刻意取舍（保持审计与单向契约），但验收脚本必须显式跑 ETL。
- **`dam_role` 覆盖的表达力**：JSONB 覆盖表难以在 DB 层强制取值合法性，需在应用层校验。

## Alternatives Considered

- **`content_role` 改为可空**：被否，见 D1。
- **新增统一 identity 表 / 双源登录**：领域上更纯，但迁移面最大且需改动全部会话逻辑，收益不足以支撑成本。
- **直接让 `workspace_admin` 映射 `dam_operator`**：被否，用户选择以 `dam_admin` 为默认、靠 workspace 覆盖达成差异化。
- **DAM-only 用户不落 `content.users`**：被否，否则无凭据、无法复用统一登录。
