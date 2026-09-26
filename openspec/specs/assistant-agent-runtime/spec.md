# assistant-agent-runtime Specification

## Purpose

Canonical Assistant PI runtime, HTTP compatibility, provider/tool protocol and confirmation boundaries.

## Requirements

### Requirement: Assistant 使用无状态 PI agent loop

系统 SHALL 使用固定版本的官方 `@earendil-works/pi-agent-core` 驱动 Assistant turn，并 SHALL 保持 Node Runtime 无业务会话持久化；`AssistantThread` 与 `AssistantMessage` MUST 是唯一会话事实来源。

#### Scenario: 正常完成一个 PI turn
- **WHEN** 管理员在现有 Assistant 页面向一个线程发送消息
- **THEN** Python SHALL 校验用户、Workspace 和线程，向 Node 提供角色、线程消息和短期委托，Node SHALL 运行 PI agent loop，并通过现有 SSE 返回思考、文本、工具和完成事件

#### Scenario: Node 在 turn 中途退出
- **WHEN** Node Runtime 在当前 turn 完成前重启或异常退出
- **THEN** 当前请求 SHALL 以可理解的失败结束，已完成持久化的线程消息 SHALL 保留，系统 MUST NOT 从第二套 PI session/checkpoint 自动续跑

### Requirement: 现有 Assistant HTTP 与页面主流程保持兼容

系统 SHALL 保留 `/api/v1/assistant/*`、现有线程/消息/角色/记忆入口和浏览器 cookie 边界；浏览器 MUST NOT 直接连接 Node Runtime 或 MCP。

#### Scenario: 前端发送和停止生成
- **WHEN** 用户从现有输入框发送消息或停止正在进行的流
- **THEN** 页面 SHALL 继续使用现有 `contentApi`/SSE/AbortSignal 逻辑，旧 generation 的事件 MUST NOT 覆盖新线程或新消息状态

#### Scenario: 非管理员访问 Assistant
- **WHEN** 未登录、`content_role='none'`、Content 域未开通、`content_user` 或不属于当前 Workspace 的用户访问 Assistant 页面/API/MCP delegation
- **THEN** 后端 SHALL 返回 401/403；只有 `super_admin`、`workspace_admin` 可继续；前端隐藏或禁用 MUST NOT 替代服务端拒绝，且不得产生线程、消息、工具或业务对象副作用

### Requirement: PI 模型调用复用现有 Python 配置与原生工具协议

Python 模型网关 SHALL 复用现有 `LLMConfig`、`ModelSceneConfig`、scene 解析、密钥、provider client、重试和配额，并 SHALL 为 OpenAI-compatible 与 Anthropic 提供原生 messages/tools/tool-call streaming；系统 MUST NOT 使用提示词 JSON 模拟工具调用。

#### Scenario: Assistant scene 使用已选择 provider
- **WHEN** 管理员在现有 Settings 场景配置中选择 Assistant provider 与模型并发起对话
- **THEN** 模型网关 SHALL 使用 `scene_key=assistant` 的配置，PI SHALL 收到原生文本和 tool-call 事件，Node MUST NOT 持久化 provider 密钥

#### Scenario: Provider 不支持原生工具调用
- **WHEN** Assistant scene 指向的 provider/model 不返回受支持的原生 tool-call 流
- **THEN** turn SHALL 以稳定、可理解的配置错误结束，系统 MUST NOT 回退到 Stub、提示词工具调用或无工具假答案

### Requirement: MCP 工具由 PI 按需选择

Node SHALL 从 MCP 发现当前委托允许的工具并转换为 PI `AgentTool`；除确定性上下文注入外，业务工具选择 MUST 由 PI loop 根据用户任务决定，系统 MUST NOT 每轮固定运行全部工具。

#### Scenario: 只需回答普通对话
- **WHEN** 用户消息不需要 Workspace、Offer、Knowledge、Memory 或生成能力
- **THEN** PI MAY 不调用 MCP 工具，并 SHALL 直接完成回复

#### Scenario: 回答依赖商品知识
- **WHEN** 用户问题需要特定 Offer 的 Knowledge 或已有 Creation 才能回答
- **THEN** PI SHALL 从允许的 MCP read 工具中选择所需工具，最终回答 SHALL 使用真实工具结果而不是预置固定检索文本

### Requirement: 写工具必须先计划后确认

除 `propose_memory_candidate` 这种不会生效的候选写入外，content-create 类工具 SHALL 在 PI `beforeToolCall` 阶段被转换为待确认计划；未经管理员在消息内确认，系统 MUST NOT 调用 handler、创建业务对象或排入 TaskRun。

#### Scenario: 用户请求生成脚本
- **WHEN** PI 准备调用脚本、图文、选题、图片或 Creation 保存工具
- **THEN** Assistant SHALL 先展示计划，并把唯一待确认的 tool 与 args 保存到对应 `AssistantMessage.metadata_json`，消息区域 SHALL 显示确认和取消按钮

#### Scenario: 用户确认待执行动作
- **WHEN** 管理员点击待确认动作的确认按钮
- **THEN** Python SHALL 从服务端消息 metadata 读取原 tool/args，通过唯一 handler 主干调用既有应用服务，并把既有 Creation、TopicPlan、ImageJob 或 TaskRun 结果返回页面；系统 MUST NOT 新建 confirmation ticket 表

#### Scenario: 用户取消待执行动作
- **WHEN** 管理员点击取消按钮
- **THEN** metadata SHALL 标记动作已取消，系统 MUST NOT 调用对应 handler 或产生业务副作用

### Requirement: 首批 Assistant 工具范围受限

Assistant 首批 SHALL 只暴露 Workspace、Offer、Knowledge、BrandKit、Memory、Creation、TopicPlan、已有 Oransim 结果读取，以及选题、脚本、图文、图片草稿生成/保存工具。审核提交、发布、外部发送、真实业务对象删除和新建 Oransim 仿真 MUST NOT 出现在 `assistant-v1` 工具配置组。

#### Scenario: 模型请求排除工具
- **WHEN** 模型尝试调用审核、发布、外部发送、删除或新建 Oransim 仿真工具
- **THEN** PI 可见工具目录 SHALL 不包含该工具，MCP 授权器也 SHALL 拒绝直接调用

#### Scenario: Soul Agent 与 Oransim
- **WHEN** 用户选择 soul_agent 角色或询问已有预测结果
- **THEN** 系统 SHALL 继续使用现有 soul_agent Markdown 角色提示词，并 MAY 读取已有 Creation/TaskRun 预测；系统 MUST NOT 把 Soul Agent 实现为子代理，也 MUST NOT 创建新的 Oransim TaskRun
