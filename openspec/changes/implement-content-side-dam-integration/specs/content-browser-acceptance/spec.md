## MODIFIED Requirements

### Requirement: 内容工坊、审核兼容态和发布中心必须分层

`/content` SHALL 只承担 Creation、发布前确认和审核队列；`/content/publish` SHALL 承担发布中心的内部账本、草稿配置、历史、证据和手工表现。临时 `compat` 模式提交结果 SHALL 明确为“已审核待发送”，不得调用 DAM 或创建隐藏自审通道；`real` 模式 SHALL 只显示真实 queued/delivered/pending/confirmed/rejected/failed 事实，身份或 DAM 失败不得回退兼容成功。

#### Scenario: compat 模式提交 review list

- **WHEN** 用户从真实 Creation 打开 review detail 并在临时全局模式为 `compat` 时提交确认
- **THEN** 系统创建 channel-free job，显示“已审核待发送”，不调用 DAM、不新增 `internal_self_review`，并可在发布中心读到同一 job

#### Scenario: real 模式提交 review list

- **WHEN** 用户使用已启用、已验证且归属一致的 DAM Actor/Workspace binding 在 `real` 模式提交真实 Creation
- **THEN** 系统原子创建 pending PublishingJob 与一个 DAM submit TaskRun，页面显示真实送审/审批状态，并在 approved/rejected 回调后刷新为稳定终态

#### Scenario: real 模式身份或 Provider 失败

- **WHEN** binding 缺失、未验证、停用、冲突、排队后撤销，或 DAM 调用失败/超时
- **THEN** 系统显示可理解的阻塞或失败状态，不创建额外 job/task、不显示“已审核待发送”、不模拟成功且不触发平台执行

#### Scenario: real job 尝试本地确认或拒绝

- **WHEN** 用户在 real 审核任务上触发历史 confirm/reject 动作
- **THEN** Content 返回稳定冲突、页面不提供该动作、状态保持不变，只有签名 C-01 可以推进已通过/已驳回

#### Scenario: 新增 real 控件使用键盘

- **WHEN** 用户只用 Tab、Enter 或 Space 操作成片加入、单选和来源素材引用
- **THEN** 控件复用现有 Button/原生 button 语义，focus、active、selected、disabled 和错误状态均可见；该路径未通过时生产联合 Gate 保持失败

#### Scenario: frontend 重新构建和强制刷新

- **WHEN** 当前 frontend Compose 冷启动、重启、宿主另行构建或三浏览器强制刷新
- **THEN** SSR HTML 引用的 `_next/static` chunk 始终可读，登录点击真实发送请求，不能依赖重建 Nginx 才恢复

#### Scenario: 旧 Proposal/Video 入口

- **WHEN** 用户进入退场 Proposal 或排除的旧 Content Video 路由
- **THEN** 页面只给出准确的退场/排除说明和合法导航，不提供会误导用户的 CRUD 或成功动作；新的 approved 成片选择只出现在既有发布中心对应业务动作中

### Requirement: 设置、平台账号、反馈和管理后台必须真实可回放

头像菜单进入的现有 `/settings` SHALL 只对 `super_admin` 可见，并且产品配置 SHALL 仅提供全局默认与 Workspace override 两级的 `persona_ai_enabled`、`prediction_profile`。版本、升级、日志、Oransim 技术参数、容器、mock/api、人口规模、CLI 和 Guest token SHALL 从页面、产品 API 与 OpenAPI 删除；Provider 凭证治理保持独立 owner，不得扩展此 Workspace DTO。普通 UI 不得暴露密钥、remote ID、artifact refs、CLI 原文或已废弃配置入口。

#### Scenario: 配置读取失败
- **WHEN** 两字段预测设置或受控平台能力读取失败
- **THEN** 页面显示业务化错误或空态，不使用静态配置、远端角色或凭证状态冒充真实状态

#### Scenario: Workspace admin 访问平台设置或模型设置
- **WHEN** `workspace_admin`、`content_user` 或 `content_enabled=false` 账号访问 Settings，或伪造/复用其他 Workspace 的选择器
- **THEN** 前端不展示入口，后端返回 403，且响应/DOM 不泄露设置是否存在、Provider 信息或其他 Workspace 信息

#### Scenario: Super admin switches Workspace for prediction override
- **WHEN** `super_admin` selects Workspace A, reads/updates the two-field prediction override, then switches to Workspace B
- **THEN** reads and writes are scoped to the selected Workspace, refresh restores the selected scope, and no A override appears in B

#### Scenario: Retired settings are absent
- **WHEN** 任一角色检查 Settings 页面、API 路由和 OpenAPI
- **THEN** 版本、升级、日志、Oransim 技术参数、容器、mock/api、人口规模、CLI 与 Guest token 均不存在，且不会以 410 兼容路由代替删除

#### Scenario: 统一账号与 Workspace 管理
- **WHEN** platform global admin 或 Workspace admin 在现有 `/admin/users` 管理账号、Workspace 内用户、binding、三类固定 Content 角色、分域角色或凭证状态
- **THEN** 页面只使用 `contentApi` 和现有管理组件；Workspace admin 只能看到本 Workspace，只能绑定 `workspace_admin|content_user`，不能授予 `super_admin` 或创建自定义模板；`normal_user`/未开通 Content 的账号无 Content 入口，不提供共享密码、不导入 `damApi`，远端 provider 失败时不模拟成功

#### Scenario: 平台 readiness 未就绪
- **WHEN** OpenCLI、Chromium、网关、noVNC 静态资源、Profile 或 worker readiness 任一项失败
- **THEN** 两个平台的新增/登录/验证动作均被阻断，并显示稳定原因；不创建平台 TaskRun

#### Scenario: 超级管理员生命周期
- **WHEN** 超级管理员对 `acceptance-` 临时账号执行创建、搜索、角色/Workspace 修改、启停、域内重置密码和删除
- **THEN** 每个动作走真实 admin API，刷新后状态一致，并按停用语义清理；不影响真实内容/Workspace，也不复制另一域密码或 token
