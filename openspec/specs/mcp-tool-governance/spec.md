# mcp-tool-governance Specification

## Purpose

Canonical MCP protocol, delegation, token scope and domain-handler reuse requirements.

## Requirements

### Requirement: MCP 是唯一 Agent 工具协议

系统 SHALL 以 MCP 作为 PI 和外部 Agent 的唯一工具发现与执行协议，并 SHALL 复用现有 `application/app_runtime.py` 与领域服务作为唯一 handler 主干；系统 MUST NOT 保留 `mcp_server.py::run_app`、`assistant_tool_registry.py` 或 Assistant 专用 Gateway 中的重复业务实现。

#### Scenario: MCP 与 Assistant 调用同一生成动作
- **WHEN** 外部 Agent 通过 MCP 或 Assistant 确认入口请求相同的 script_writer/content_studio/topic_studio 动作
- **THEN** 两条入口 SHALL 解析为同一 handler 和同一 Pydantic 请求模型，并调用同一现有应用服务

#### Scenario: Python 执行已确认动作
- **WHEN** Assistant 确认入口在 Python 进程内执行一个 handler
- **THEN** 系统 SHALL 直接调用唯一 handler 主干，MUST NOT 通过 HTTP 回调本进程的 `/mcp` 再执行一次认证和序列化

### Requirement: PI 使用短期委托 Principal

Python SHALL 在真实管理员 cookie、Workspace 和线程校验成功后签发短期 Assistant delegation JWT；MCP SHALL 将其解析为包含 actor、Workspace、thread 和 `assistant-v1` tool profile 的 `McpPrincipal`。

#### Scenario: 合法 PI 委托调用 MCP
- **WHEN** Node 使用未过期、签名有效且 audience 正确的委托调用允许工具
- **THEN** MCP SHALL 使用委托内的 actor/Workspace 进行授权，并 MUST NOT 信任模型提供的 Workspace 作为授权来源

#### Scenario: 委托被篡改或过期
- **WHEN** JWT 签名、audience、actor、Workspace、thread 或过期时间校验失败
- **THEN** MCP SHALL 在工具执行前拒绝请求且不产生领域副作用

### Requirement: 外部 MCP token 必须有明确作用域

外部 Agent SHALL 继续使用可撤销、只存 hash 的 `McpToken`，但每个有效 token MUST 绑定一个 Workspace、一个或多个服务端工具配置组、启停状态和创建者；MCP SHALL 把它解析为与 PI 相同形态的 `McpPrincipal`。

#### Scenario: 创建 scoped MCP token
- **WHEN** 管理员通过现有 Settings MCP 管理入口创建 token
- **THEN** 请求 SHALL 明确选择 Workspace 与工具配置组，响应只显示一次原始 token，后续列表只显示安全投影和最后使用时间

#### Scenario: token 跨 Workspace 调用
- **WHEN** 外部 token 请求读取或写入不属于其 Workspace 的 Offer、Knowledge、Memory、Creation 或其他对象
- **THEN** handler 执行前 SHALL 返回 403，MUST NOT 依赖工具参数中的 workspace_id 放宽授权

### Requirement: 工具配置组默认拒绝

每个 MCP 工具 SHALL 声明稳定名称、输入 schema、风险类别和服务端工具配置组；新增工具 MUST 默认为未授权，直到被显式加入配置组。至少 SHALL 支持 read、content_create、memory、destructive、external 和固定 `assistant-v1` 组合。

#### Scenario: PI 发现工具目录
- **WHEN** Node 使用 `assistant-v1` Principal 列出 MCP 工具
- **THEN** MCP SHALL 只返回首批 Assistant 允许工具及其 schema，MUST NOT 返回 destructive、external、审核、发布或删除工具

#### Scenario: 调用未授权工具名
- **WHEN** 客户端绕过工具列表直接调用不属于 Principal 配置组的工具
- **THEN** MCP SHALL 在 handler 前拒绝调用，MUST NOT 以“目录不可见”作为唯一安全边界

### Requirement: 旧无 scope token 必须失效

升级后系统 MUST NOT 为现有无 Workspace/工具配置组的 token 推断权限或保留全量访问；旧 token SHALL 通过一次性 CLI 禁用或删除，并由管理员重新签发。

#### Scenario: 旧 token 在升级后调用
- **WHEN** 旧无 scope token 在清理后访问 `/mcp`
- **THEN** MCP SHALL 返回稳定未认证/已撤销响应，且管理员可在 Settings 看到需要重新签发的明确状态

### Requirement: MCP 工具必须复用现有领域授权和模型

工具 handler SHALL 调用现有 account-context、Offer/Knowledge/Creation/Memory/Image/TaskRun 等服务及 schema；工具层 MUST NOT 自行拼 SQL、复制生成 prompt、建立平行业务表或绕过现有事务语义。

#### Scenario: 图片生成工具
- **WHEN** 已确认 Assistant 动作通过 MCP/handler 请求图片生成
- **THEN** handler SHALL 复用现有 ImageJob、media provider、Asset 和 TaskRun 链，返回真实 job 标识与状态，MUST NOT 直接在 MCP 内实现图片生成

#### Scenario: 内容生成工具
- **WHEN** 已确认动作调用选题、脚本或图文生成
- **THEN** handler SHALL 复用现有 TopicPlanService、ScriptWriterService、Creation 和 scene 配置，并保持当前失败与持久化语义
