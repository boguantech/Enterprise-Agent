## Why

当前 `/content/assistant` 由 Python 手写固定检索与单次文本生成流水线驱动，不能让模型按需选择工具，也把 Assistant 记忆与生成偏好拆成两套相互隔离、重复候选不断增长的模型。现有 MCP 已覆盖大量 Content 读写能力，但认证是无 Workspace、无工具范围的全局 token，且 `mcp_server.py`、`app_runtime.py` 与 Assistant 工具注册存在重复主干，不能直接作为企业运营助手的安全工具层。

本 change 在保留现有 Assistant 页面主体交互和 Content 领域服务的前提下，以官方 PI agent core 替换后台运行时，收敛 MCP、模型调用和长期记忆，让管理员能够在同一对话中安全读取企业/商品上下文、生成内容草稿并治理稳定规则与偏好。

## What Changes

- 增加独立、无状态的 Node PI Runtime service；浏览器仍通过现有 Python `/api/v1/assistant/*` 与 SSE 访问，`AssistantThread`/`AssistantMessage` 继续是唯一会话事实。
- 深化现有 Python OpenAI-compatible 与 Anthropic adapter，提供原生 messages/tools/tool-call streaming 模型网关；复用现有 `LLMConfig`、scene、密钥、重试与配额，不使用提示词 JSON 模拟工具调用。
- 把 MCP 定为唯一 Agent 工具协议，并把现有 `app_runtime.py` 收敛为 MCP、PI 和 Assistant 用户确认共同复用的唯一 handler 主干；移除 `mcp_server.py::run_app` 与 `assistant_tool_registry.py` 的重复执行实现。
- 重构 MCP 认证和目录治理：PI 使用短期委托 JWT，外部 Agent 使用 scoped `McpToken`，二者统一为 `McpPrincipal`；工具按服务端配置组授权，新增工具默认不可用。
- **BREAKING**：现有无 Workspace/工具范围的 MCP token 全部失效，必须由管理员按 Workspace 和工具配置组重新签发。
- 写工具先由 PI 展示结构化计划，并把唯一待确认 tool/args 存入现有消息 metadata；现有消息区域只新增确认/取消按钮。确认后直接调用同一 handler 与既有 Creation、TopicPlan、ImageJob、TaskRun 等服务，不新增确认票据或第二套执行账本。
- 以现有 `memory_entries` 作为唯一长期记忆模型，扩展候选审批、Workspace/Offer 作用域、用途、来源、冲突和 override 语义；Assistant、MCP 与内容生成统一读取，退役 `assistant_memories`。
- 记忆候选仅由 PI 显式调用工具产生；删除每轮回答后的独立 LLM 抽取链。候选未接受前不生效，accepted 记忆允许管理员原地编辑。
- 通过一次性 CLI 清空旧 `assistant_memories`、旧 `memory_entries` 与旧无 scope MCP token，不归档、不在启动或自动 migration 中隐藏数据删除。
- 首批工具复用现有 Workspace、Offer、Knowledge、BrandKit、Creation、TopicPlan、脚本/图文生成、ImageJob 与 Memory 能力；Soul Agent 保持角色 prompt，Oransim 只读取已有预测，不创建新仿真任务；审核、发布、外部发送与真实业务对象删除保持排除。
- 在现有 `SYSTEM_SCENES` 注册 `assistant`，复用 Settings 的通用 provider/模型配置组件；不新增 Assistant 专用配置 API、表或页面。
- 建立浏览器→Python→Node PI→模型网关/MCP→现有领域服务的 trace 传播。本期只做功能、安全合同、自动化测试、真实容器和浏览器点击验收，不建立 benchmark 或数值质量门禁。

## Capabilities

### New Capabilities

- `assistant-agent-runtime`: 无状态 PI agent loop、现有 Assistant API/SSE 兼容、原生模型工具调用、写动作计划与消息内确认。
- `mcp-tool-governance`: MCP Principal、Workspace 隔离、服务端工具配置组、外部 token 重签以及 MCP/PI 共用 handler 主干。
- `assistant-memory-governance`: 单一 `memory_entries` 模型、候选产生与审批、Workspace/Offer 生效、冲突/override、确定性注入与旧数据清理。
- `assistant-runtime-observability`: 跨浏览器、Python、PI、模型网关、MCP 和 Content 执行链的 trace 传播及脱敏错误关联。

### Modified Capabilities

- `content-browser-acceptance`: 增加管理员 Assistant provider 配置、PI 工具调用、消息内写操作确认、统一记忆治理、跨 Workspace 拒绝及真实容器回放要求。

## Impact

- 后端：`apps/api/content/app/api/assistant.py`、`application/assistant_service.py`、`application/app_runtime.py`、`application/assistant_tool_registry.py`、`mcp_server.py`、AI adapters、Settings、Memory service、MCP token/auth、CLI、models/schemas/migrations。
- 前端：保留 `frontend/src/app/(dashboard)/content/assistant/page.tsx` 主体结构，仅增加消息内确认/取消；Settings 复用现有 scene 配置组件展示 Assistant。
- 新运行单元：Node >= 22.19 的 PI Runtime service，固定依赖 `@earendil-works/pi-agent-core` 0.83.0，并在现有 Content Compose 中接线。
- 数据：扩展 `memory_entries` 与 `mcp_tokens`，退役 `assistant_memories`；旧记忆和旧 token 通过显式一次性 CLI 删除。
- 合同：保留现有 `/api/v1/assistant/*` 路径与页面入口；更新 OpenAPI、MCP 工具 schema、容器配置、运维文档和浏览器验收手册。
- 边界冲突：本 change 显式突破根 `AGENTS.md` 的“不迁表、不改 ORM”默认限制，仅授权上述 PI/MCP/Memory 所需最小模型与 migration；不授权 Content 业务模型重写、DAM 后端实现、审核/发布/外部发送工具或 Workspace→Offer 层级变更。
