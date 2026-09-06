# content-workshop-frontend Delta Spec

## ADDED Requirements

### Requirement: 内容工坊承载内容对象而非发布任务对象

`/content` SHALL 作为 `内容工坊` 呈现，并以 `creation` 及送审过程为主对象。

#### Scenario: 页面标题与入口统一

- GIVEN 用户进入 `/content`
- THEN 页面可见标题 SHALL 为 `内容工坊`
- AND 侧栏入口 SHALL 使用 `内容工坊`
- AND 当前页面 SHALL NOT 继续作为终端用户语义上的 `发布管理` 或 `发布编排` 页面。

#### Scenario: 工坊不管理平台资源

- GIVEN 用户在内容工坊浏览内容
- THEN 页面 SHALL 展示创作、送审、审核队列相关能力
- AND SHALL NOT 把平台账号编辑、审批/通知渠道创建或发布任务首屏创建放在内容工坊主流程里。

### Requirement: 内容工坊显示态由现有字段派生

内容工坊 SHALL 继续复用现有后端对象，不新增 `creation` 持久化业务状态列。

#### Scenario: 固定显示业务文案

- GIVEN 前端需要展示内容状态
- THEN 页面 SHALL 只使用 `草稿`、`待审批`、`审批驳回`、`待发布`、`已发布`
- AND 这些状态 SHALL 来源于现有字段和展示层派生
- AND SHALL NOT 额外要求后端新增 `creation.status_business` 之类字段。

#### Scenario: 待发布内容不可直接回工坊编辑

- GIVEN 一条内容已经进入 `待发布`
- WHEN 用户在内容工坊查看该内容
- THEN 页面 SHALL 不再把“继续编辑”作为主动作
- AND 应通过 `去发布` 引导进入发布中心。

### Requirement: 审核队列只承担送审相关动作

原 `发送队列` SHALL 在页面语义中改为 `审核队列`。

#### Scenario: 审核队列不承载平台发布动作

- GIVEN 用户切换到审核队列
- THEN 该区域 SHALL 展示待审批、已通过、已驳回等审核状态
- AND SHALL NOT 把草稿成功、直发成功、平台账号或发布链接作为审核队列主信息。

#### Scenario: 发布前确认保留现名但澄清职责

- GIVEN 用户查看 `发布前确认`
- THEN 文档 SHALL 将其定义为送审前确认工作区
- AND SHALL NOT 将该区域描述为平台发布配置区。

### Requirement: 工坊通过去发布入口把内容交给发布中心

内容工坊 SHALL 提供后置的发布入口，而不是在工坊内展开平台发送配置。

#### Scenario: 审批通过后展示去发布

- GIVEN 一条内容已达到可发布条件
- THEN 内容卡片右上 SHALL 显示 `去发布`
- AND 该动作 SHALL 跳转到 `/content/publish`
- AND 跳转上下文 SHALL 至少包含 `content_id` 与默认平台标签。

#### Scenario: 审批驳回回落草稿家族

- GIVEN 一条内容审批被驳回
- THEN 页面 SHALL 将其显示为 `审批驳回`
- AND 用户 SHALL 能返回原工作室重新编辑后再次申请审批。
