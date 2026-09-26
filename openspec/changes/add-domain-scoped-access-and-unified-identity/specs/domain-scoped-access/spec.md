## ADDED Requirements

### Requirement: Identity is decoupled from domain membership

Content 域的身份记录 SHALL 能够存在而不开通任何业务域。`content.users` SHALL 作为统一身份表承载凭据与登录主体；`content_role` SHALL 保持非空并接受显式值 `none`，`none` 表示该身份未开通 Content 域。身份 SHALL 始终携带 `workspace_id` 以表达租户归属，且该归属 SHALL 与"是否开通该域"相互独立。Authorization SHALL NOT treat a `none` identity as a Content member under any circumstance.

#### Scenario: Identity exists without any domain role

- **WHEN** 一个身份以 `content_role='none'` 落库
- **THEN** 该身份可以登录统一入口，但在 Content 域内不持有任何角色，且不参与任何 Content 授权判定

#### Scenario: Tenant归属与域开通相互独立

- **WHEN** 一个 `content_role='none'` 的身份携带有 `workspace_id`
- **THEN** 该归属表示租户归属，且不得被解释为已开通 Content 域

#### Scenario: Dam-only identity authenticates through the unified entry

- **WHEN** 一名只在 DAM 域被授权的身份提交登录
- **THEN** 凭据由统一登录入口校验通过，且该身份未被授予任何 Content 域能力

### Requirement: Workspace domain grants govern the sold domains

系统 SHALL 以 workspace 级的域授权作为"该租户售出哪些域"的唯一事实源。每个 workspace SHALL 分别表达 Content 与 DAM 两个域的启用状态。对未售出的域，该 workspace 内的任何身份 SHALL 一律 fail-closed，无论其域内角色为何。域授权 SHALL 由超级管理员配置，且该 workspace 的管理员 SHALL NOT 能够触及未售出的域。

#### Scenario: 未售出的域对租户内所有身份关闭

- **WHEN** 某 workspace 未启用 DAM 域
- **THEN** 该 workspace 内的任何身份，包括其管理员，访问 DAM 能力时一律被拒绝

#### Scenario: 租户管理员不能越过已售域边界

- **WHEN** 某 workspace 的管理员尝试配置一个未被超管售出的域
- **THEN** 请求被拒绝，且不产生任何域授权变更

#### Scenario: 两个域可以独立售出

- **WHEN** 超管只为某 workspace 售出 Content 域而不售出 DAM 域
- **THEN** 该 workspace 的 Content 能力完整可用，而 DAM 能力全部关闭，二者互不影响

### Requirement: Account creation accepts an explicit domain access selection

Content admin 创建入口 SHALL 接受显式 `access` 取值 `content`、`dam` 或 `both`。`content` SHALL 写入身份行并授予 Content 角色；`dam` SHALL 写入身份行且 `content_role='none'`，并且 SHALL NOT 授予任何 Content 角色；`both` SHALL 同时满足两侧。DAM 侧身份的落库 SHALL 经由既有受审计的 HMAC/ETL 通道完成，SHALL NOT 通过放宽 DAM IAM 写路由实现。

#### Scenario: 创建纯 DAM 身份

- **WHEN** 操作者以 `access='dam'` 创建账号
- **THEN** 系统中产生一条 `content_role='none'` 的身份记录，且该身份的具体 DAM 成员关系由离线 ETL 落库

#### Scenario: 创建纯 Content 身份

- **WHEN** 操作者以 `access='content'` 创建账号
- **THEN** 系统中产生一条带有效 Content 角色且不产生任何 DAM projection 的身份记录

#### Scenario: 创建跨域身份

- **WHEN** 操作者以 `access='both'` 创建账号
- **THEN** 该身份同时具备 Content 角色与由 ETL 落库的 DAM 成员关系

### Requirement: DAM IAM write authority remains with Content

DAM 的 Actor 写路由 SHALL 持续拒绝直接写入。对 `POST`、`PATCH`、`DELETE` 形式的 `/iam/actors` 请求，DAM SHALL 返回 `409 CONTENT_IAM_AUTHORITY`。系统 SHALL NOT 新增 DAM 登录、注册或独立密码体系；统一登录入口与 HttpOnly Cookie 语义 SHALL 保持不变。

#### Scenario: 直接写 DAM Actor 被拒绝

- **WHEN** 任一调用方尝试通过 DAM 的 Actor 写路由创建或修改身份
- **THEN** DAM 返回 `409 CONTENT_IAM_AUTHORITY` 且不产生任何身份变更

#### Scenario: 不存在第二登录入口

- **WHEN** 审计身份认证面
- **THEN** 只存在统一登录入口，DAM 不暴露任何注册或登录路由

### Requirement: DAM role mapping is a single explicit default function with workspace override

`content_role → dam_role` SHALL 由**单一显式默认函数**决定：`super_admin → dam_admin`、`workspace_admin → dam_admin`、`content_user → dam_downloader`。workspace 级域授权 SHALL 能够覆盖个别映射。`dam_role` 的合法取值 SHALL 限定为 `dam_admin`、`dam_operator`、`dam_editor`、`dam_copywriter`、`dam_downloader`。未开通 DAM 的身份 SHALL NOT 生成 `dam_pending` 业务成员，`dam_pending` SHALL NOT 出现在验证通过态中。

#### Scenario: 默认映射被应用

- **WHEN** 一个 `content_user` 被投影到 DAM 且该 workspace 无覆盖配置
- **THEN** 其 DAM 成员角色为 `dam_downloader`

#### Scenario: Workspace 覆盖生效

- **WHEN** 某 workspace 对 `workspace_admin` 配置了 `dam_operator` 覆盖
- **THEN** 该 workspace 内由 `workspace_admin` 投影出的 DAM 成员角色为 `dam_operator` 而非默认的 `dam_admin`

#### Scenario: 未开通 DAM 的身份不产生投影

- **WHEN** 一个身份未开通 DAM 域
- **THEN** `dam.users` 与 `dam.workspace_members` 中不产生该身份的任何行，尤其不产生 `dam_pending` 行

### Requirement: Content access is derived rather than flag-gated

有效 Content 访问 SHALL 由 `content_role != 'none'` **与** 该 workspace 的 Content 域授权共同推导，SHALL NOT 依赖任何 independent 的 per-user 布尔开关。系统 SHALL 提供单一推导入口供所有授权判定复用，SHALL NOT 在调用点散落重复判断。

#### Scenario: 角色存在但租户未售出该域

- **WHEN** 一个身份持有有效 Content 角色，但其 workspace 未售出 Content 域
- **THEN** 该身份的 Content 访问被拒绝

#### Scenario: 角色为 none 但租户售出该域

- **WHEN** 一个身份的 `content_role='none'`，其 workspace 已售出 Content 域
- **THEN** 该身份仍不获得 Content 访问
