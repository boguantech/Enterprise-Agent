## MODIFIED Requirements

### Requirement: Golden Seed preserves a compact production-like tenancy graph

The local Golden Seed SHALL retain exactly two Workspaces and **seven** identities that together cover the three legal domain forms: 跨域、纯 Content、纯 DAM。Content 域 SHALL 恰好包含一个全局 `super_admin`、两个 `workspace_admin` 与两个 `content_user`，跨两个 Workspace 各一名管理员与一名内容用户。DAM projection SHALL 覆盖上述五个 Content 身份中的五个**可用**投影，并额外覆盖一个 DAM-only 身份。SHALL 存在恰一个纯 Content 身份（具备 Content 角色且无任何 DAM projection）与恰一个纯 DAM 身份（`content_role='none'` 且具备 DAM projection）。It SHALL retain one curated high-quality Workspace and create a second Workspace by cloning and re-keying the complete supported Content business graph. Historical records whose mandatory reference no longer belongs to the curated graph SHALL be excluded rather than assigned to a different business object. `viewer` SHALL NOT be fabricated because it is not in the current role model. Historical business `TaskRun` records SHALL NOT be retained or cloned; explicitly identified runtime system scheduler tasks MAY be created after API startup and SHALL be reported separately.

#### Scenario: Golden Seed is refreshed

- **WHEN** an operator refreshes the local Golden Seed
- **THEN** the resulting database contains the two approved Workspace graphs with seven identities covering 跨域、纯 Content 与纯 DAM 三种形态，their business associations remain internally consistent, no discarded Workspace or identity remains, and no historical `TaskRun` remains

#### Scenario: API startup sees a shared Golden Workspace

- **WHEN** the API starts with the Golden Workspace's `workspace_admin` and `content_user` members
- **THEN** it preserves their shared Workspace membership and does not apply a legacy single-account Workspace split

#### Scenario: 纯域身份不污染另一域的成员计数

- **WHEN** 每-Workspace 的 Content 角色计数被校验
- **THEN** `content_role='none'` 的身份不被计入任何 Workspace 的管理员或内容用户计数

## ADDED Requirements

### Requirement: Golden Seed verifies both domains independently

Golden Seed verification SHALL 分别校验 `content.users` 与 `dam.users` 两侧，SHALL NOT 以单一侧的计数推断另一侧状态。校验 SHALL 至少覆盖：Content 域的人数与角色矩阵；每 Workspace 的管理员与内容用户归属；DAM projection 的成员数量与角色取值；纯 Content 与纯 DAM 两个边界形态的存在性与互斥性；以及 enable 判定须同时考察两域状态与 Workspace membership。

#### Scenario: Content-only 身份通过边界校验

- **WHEN** 校验纯 Content 边界
- **THEN** 该身份存在 Content 角色、参与 Content 域角色计数，且在 `dam.users` 与 `dam.workspace_members` 中不存在对应行

#### Scenario: Dam-only 身份通过边界校验

- **WHEN** 校验纯 DAM 边界
- **THEN** 该身份存在 DAM projection，且其 `content_role='none'`，并且不被计入任何 Content 域角色计数

#### Scenario: 跨域身份两侧同时被校验

- **WHEN** 校验一个跨域身份
- **THEN** 其 Content 角色与 DAM 角色分别在各自域内被断言，且 `dam_role` 由默认映射或 Workspace 覆盖唯一确定

### Requirement: Golden Seed assigns distinct DAM roles through workspace override

Golden Seed SHALL 保证五个 Content 身份的 `dam_role` 两两不同，其手段 SHALL 是默认映射加 Workspace 级覆盖，而非引入额外的映射旁路。所有已启用的 DAM 成员 SHALL 满足 `dam_role != 'dam_pending'`。

#### Scenario: 默认映射无法区分时由覆盖补足

- **WHEN** 默认映射使两个 `workspace_admin` 同时得到 `dam_admin`
- **THEN** 其中一个身份的 `dam_role` 由所属 Workspace 的 `role_overrides` 覆盖为其他合法角色，使五个 Content 身份的 `dam_role` 两两不同

#### Scenario: 不存在 pending 业务成员

- **WHEN** 校验全部已启用的 DAM 成员
- **THEN** 不存在任何 `dam_role='dam_pending'` 的成员，且不存在未开通 DAM 的身份所产生的投影行
