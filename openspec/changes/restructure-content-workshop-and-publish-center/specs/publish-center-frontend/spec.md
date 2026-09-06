# publish-center-frontend Delta Spec

## ADDED Requirements

### Requirement: 发布中心承载发布动作与回执对象

`/content/publish` SHALL 作为 `发布中心` 呈现，并以审批通过后的可发布内容和单次发布任务为主对象。

#### Scenario: 页面标题与首屏切换统一

- GIVEN 用户进入 `/content/publish`
- THEN 页面可见标题 SHALL 为 `发布中心`
- AND 页面首屏 SHALL 默认显示 `可发布内容`
- AND 顶部 SHALL 提供 `可发布内容 / 发布历史` 切换
- AND 页面 SHALL NOT 继续以终端用户可见语义暴露 `发布管理` 或 `发布编排` 命名。

#### Scenario: 发布中心不承载账号与渠道维护

- GIVEN 用户在发布中心查看待发布内容
- THEN 页面 SHALL 只读使用平台账号和渠道状态
- AND SHALL NOT 把平台账号编辑或审批/通知渠道创建作为发布中心首屏主动作
- AND 缺配置时 SHALL 引导用户跳转设置页。

### Requirement: 发布入口后置到审批通过后的内容

发布中心 SHALL 只把审批通过后的内容作为可配置发布对象。

#### Scenario: 可发布列表字段固定

- GIVEN 用户查看 `可发布内容`
- THEN 每条卡片 SHALL 展示标题、平台标签、类型标签、商品来源标签、策略矩阵标签、业务主状态和 `配置发布` 入口
- AND 已发布、失败、草稿成功的记录 SHALL 进入 `发布历史`
- AND SHALL NOT 在可发布列表中继续保留这些完成态记录。

#### Scenario: 单条内容单平台发布

- GIVEN 用户从可发布列表进入发布动作
- THEN 本期发布动作 SHALL 针对单条内容和单个平台
- AND 文档 SHALL NOT 把一条审批内容同时发多个平台写成当前范围。

### Requirement: 发布配置弹窗只允许配置投递参数

发布中心 SHALL 通过弹窗承载发布配置，审核产物在弹窗中只读展示。

#### Scenario: 弹窗字段顺序固定

- GIVEN 用户点击可发布内容卡片
- WHEN 发布配置弹窗打开
- THEN 顶部 SHALL 并列展示平台、账号、定时、发送方式
- AND 下方 SHALL 展示标题、正文、封面、标签等审核产物预览
- AND 审核产物 SHALL 默认为只读。

#### Scenario: 二次确认弹窗必需

- GIVEN 用户准备提交发布
- WHEN 点击发送按钮
- THEN 系统 SHALL 打开二次确认弹窗
- AND 该弹窗 SHALL 展示平台 Logo、账号昵称、预计发送时间、发送方式和内容标题。

#### Scenario: 发送方式默认草稿

- GIVEN 用户首次打开发布配置弹窗
- THEN 发送方式 SHALL 默认选中 `草稿`
- AND `草稿 / 直发` SHALL 作为明确的胶囊切换存在。

### Requirement: 发布中心只使用业务化状态表达

发布中心 SHALL 用业务主状态展示单次发布进展。

#### Scenario: 主状态固定

- GIVEN 列表或详情需要展示发布状态
- THEN 页面 SHALL 只使用 `待发送`、`发送中`、`草稿成功`、`发送成功`、`失败`、`需人工处理`
- AND SHALL 明确区分 `草稿成功` 与 `发送成功`
- AND SHALL NOT 向用户暴露 `manual_required`、`draft_saved`、`completed` 等内部码。

#### Scenario: 草稿态不展示成效同步主动作

- GIVEN 一条发布记录仍是草稿态
- THEN 页面 SHALL 不显示内容表现同步主动作
- AND 应将状态解释为“草稿已生成，等待人工公开”。

### Requirement: 脚本内容本期只读不可发布

脚本内容本期 SHALL 可以进入发布中心列表与筛选，但 SHALL NOT 进入真实发布闭环。

#### Scenario: 脚本进入弹窗但按钮置灰

- GIVEN 用户点击一条脚本内容
- WHEN 发布配置弹窗打开
- THEN 页面 SHALL 展示脚本摘要
- AND 发布按钮 SHALL 置灰
- AND 页面 SHALL 提示脚本需等待后续 DAM / 视频 URL / 外链能力接线。

### Requirement: 发布中心继续复用现有 Content API 纪律

发布中心未来实现 SHALL 继续复用现有 `/api/v1/*`、`contentApi` 与既有 helper。

#### Scenario: 不发明第二发布数据模型

- GIVEN 前端需要展示发布数据
- THEN 实现 SHALL 优先复用 `creation`、`publishing_job`、`platform_account`、`publishing-executors` 与 `remote_refs`
- AND 若筛选需要跨对象字段，前端 MAY 做展示层 join
- AND SHALL NOT 暗中扩展本地私有发布模型替代后端对象。

#### Scenario: 继续使用现有页面表面

- GIVEN 未来需要实现证据、草稿链接、公开链接和成效入口
- THEN 这些能力 SHALL 放在现有 `/content/publish` 页面内
- AND SHALL NOT 新增第二发布工作台。
