## Context

`/content/assistant` 当前由 `AssistantService.stream_reply()` 手写固定流水线驱动：持久化用户消息、固定执行三项工具、拼接角色/摘要/最近消息、调用只支持文本流的 AI adapter、再分别调用模型生成建议与记忆候选。它没有模型驱动的 tool loop，也没有运行时级的工具 schema、选择、拦截和重试语义。

平台同时存在两套长期记忆：`assistant_memories` 只服务 Assistant，`memory_entries` 服务图片/脚本生成和 MCP。前者只有 Workspace scope 且每轮自动抽取，后者创建即生效且没有候选审批。真实页面已经出现语义重复候选，证明两套模型和精确字符串判重不能继续扩展。

Content 已经具备可复用的领域能力：

- `AssistantThread` / `AssistantMessage`、现有 `/api/v1/assistant/*` 与 SSE 页面链路。
- `LLMConfig`、`ModelSceneConfig`、OpenAI-compatible/Anthropic adapter、scene 解析、配额和 Settings 通用配置 UI。
- FastMCP Streamable HTTP/SSE、`McpToken`、大量 Workspace/Offer/Knowledge/Creation/App/Memory 工具。
- `application/app_runtime.py` 的 app/action 注册主干，以及 TopicPlan、ScriptWriter、Creation、ImageJob、Asset、TaskRun 等成熟服务。
- `ContentAuditRecord`、account-context scope helper、真实容器与浏览器验收框架。

当前 MCP 也有必须先修复的问题：token 只有 label/hash/last_used_at，没有 actor、Workspace 或工具范围；所有有效 token 都能调用包含删除、发布和外部动作的完整目录。`mcp_server.py::run_app` 与 `app_runtime.py` 重复，Assistant 又维护了另一套 `assistant_tool_registry.py`。

利益相关者是 Workspace 管理员。首期明确不支持普通运营成员；`assistant.use` 留给后续 change。

## Goals / Non-Goals

**Goals:**

- 用官方 PI agent core 建立模型驱动、可流式观察的工具循环，同时保持 Node 无业务状态。
- 让浏览器继续只依赖现有 Python Assistant API/SSE 和 cookie 权限边界。
- 把 MCP 收敛为唯一 Agent 工具协议，并让 PI、外部 Agent 和消息确认入口复用同一现有 handler/领域服务。
- 把模型配置、密钥、provider 适配和配额继续留在 Python，支持 OpenAI-compatible 与 Anthropic 原生 tool calls。
- 把长期稳定规则/偏好收敛到 `memory_entries`，同时服务 Assistant 与内容生成。
- 以管理员确认控制实际内容写入，不增加 confirmation ticket 或第二套执行账本。
- 建立端到端 trace 基础设施，支持后续真实数据和合成 benchmark。

**Non-Goals:**

- 不重构 Assistant 页面布局、会话/角色/停止生成/记忆管理主体交互。
- 不新增 Brand、Campaign/Activity 或 WorkspaceMembership/RBAC 领域层。
- 不实现 `assistant.use`；首期完全复用 `User.is_admin`。
- 不引入向量数据库、pgvector、Graphiti、Mem0/LangMem runtime 或第二套 Memory service。
- 不实现 PI session/checkpoint、跨进程 turn 续跑或独立 Node 数据库。
- 不把 Soul Agent 改为子代理，不让 Assistant 创建 Oransim 仿真。
- 不开放审核、发布、外部发送或业务对象删除工具。
- 不重写所有现有 MCP 工具；本 change 只收敛共享 PI 工具、已知重复 `run_app` 和 Assistant registry，并为完整目录加统一授权元数据。
- 不建立质量 benchmark、合成数据集或数值质量/延迟/成本门禁。

## Decisions

### 1. 运行时采用无状态 Node PI service

新增独立 Node service，固定 `@earendil-works/pi-agent-core` 0.83.0 和 Node >= 22.19。每个请求创建一个短生命周期 Agent：

```text
Browser
  -> Python /api/v1/assistant/.../messages/stream
      -> 校验 cookie / is_admin / Workspace / thread
      -> 持久化用户消息并加载线程上下文
      -> 签发短期 Assistant delegation
      -> Node PI /internal/turn/stream
          -> Python model gateway
          -> Python MCP /mcp
      <- PI events
  <- 现有 SSE event mapping
```

Node 不连接 PostgreSQL，也不保存 thread/session/checkpoint。Python 负责把 PI message/tool 事件转换成 `AssistantMessage` 和现有 SSE。AbortSignal 从浏览器传播到 Python 和 Node；进程失败只使当前 turn 失败。

**替代方案：** PI SQLite/session backend 被拒绝，因为会产生第二套会话事实与同步协议；Python 嵌入 Node 子进程被拒绝，因为并发、生命周期和故障隔离更差。

### 2. Python 继续拥有模型配置和密钥

现有 AI adapter 增加 Agent 原生调用方法，输入完整 messages、tools、tool choice、temperature/max tokens 和取消信号，输出统一流事件：文本、thinking、tool-call 增量、usage、终止原因和错误。

- OpenAI-compatible adapter 复用现有 `AsyncOpenAI` client 并传递原生 `tools`。
- Anthropic adapter 复用现有 HTTP client/headers，把 MCP/PI tool schema 转为 Anthropic tools，并把 content block/tool use delta 转为统一事件。
- 内部模型网关按 `scene_key=assistant` 解析现有 `LLMConfig`；Node 不接收长期 API key。
- 不支持原生 tool calls 的配置在运行时明确失败，不回退 Stub 或 JSON prompt。

Node 实现一个窄的 PI `streamFn` adapter，把统一模型事件映射到 PI message/tool-call 事件。该 adapter 不理解 LLMConfig 表、provider 密钥或 Content 业务。

**替代方案：** 把 provider 密钥下发 Node 被拒绝，因为会复制配置/密钥边界；让 Python 继续只生成文本、由 PI 解析 JSON 工具被拒绝，因为不可靠且无法保留原生流语义。

### 3. 现有 scene 配置只补注册，不另建配置能力

`get_ai_adapter(scene_key="assistant")` 和 `ModelSceneConfig` 已经支持 Assistant。实现只在 `SYSTEM_SCENES` 增加：

```text
assistant -> label=AI 助手, model_types=[text_llm]
```

Settings 现有单场景覆盖组件将自动渲染该条目；前端只补图标/说明。不存在 Assistant 专用 provider 表、API 或设置页面。

### 4. MCP 是唯一 Agent 工具协议，app_runtime 是共享执行主干

PI 官方 core 不内置 MCP client，因此 Node 增加一个薄适配器：连接 Streamable HTTP、发现当前 Principal 可见工具、把 JSON Schema 转为 PI `AgentTool`、调用工具并映射进度/错误。该适配器不包含工具 allowlist 或领域代码。

Python 侧不再新增“Assistant Tool Gateway”业务层。现有 `app_runtime.py` 深化为共享 handler 主干：

- `run_openlucid_app()` 继续承载 kb_qa/script_writer/content_studio/topic_studio。
- Assistant 首批共享 read/create/memory/image 动作注册为稳定 handler，并直接复用现有 service/schema。
- `mcp_server.py` 只保留 MCP schema/description/context 适配，`run_app` 改为调用 `run_openlucid_app()`。
- `assistant_tool_registry.py` 的现有三项注册迁入主干并删除。
- Assistant 确认入口在 Python 内直接调用 handler；不通过 HTTP 调用本进程 `/mcp`。

其余外部专用 MCP 工具暂不重写，但必须进入统一 policy manifest 并继续调用现有领域服务。这样避免把整个 MCP 文件重写成一次大爆炸式迁移。

### 5. MCP 认证统一为 McpPrincipal，凭据按生命周期分工

认证分为两种，授权只有一种：

1. **Assistant delegation JWT**：Python 在 cookie、管理员、Workspace 和 thread 验证后按 turn 签发；包含 actor_id、workspace_id、thread_id、`assistant-v1` profile、audience、issued-at 与短期 expiry，不落库。
2. **外部 McpToken**：继续只存原始 token 的 hash，但扩展 `workspace_id`、`tool_profiles_json`、`is_active`、`expires_at`、`created_by_user_id`。原 token 只在创建响应出现一次。

二者解析为：

```text
McpPrincipal {
  credential_kind,
  actor_id,
  workspace_id,
  tool_profiles,
  thread_id?,
}
```

MCP dispatcher 把 Principal 放入 request context；工具和 handler 从 context 获取授权 Workspace，不能信任模型参数来扩大 scope。对象级访问继续复用 account-context/Offer/Creation 等现有 helper。

旧无 scope token 不自动赋予 `full` 或 `read`，由一次性 CLI 全部禁用/删除后重签。

#### 5.1 Assistant/Memory 的 Content RBAC（2026-08-11 裁决）

- Assistant 与 Memory 管理只允许 `super_admin`、`workspace_admin`；`content_user` 以及 `content_enabled=false` 账号在 Python API 入口即拒绝。
- 运行时和 MCP 不新增 `assistant.use` capability 或第二套角色表，直接复用 `content_access_enabled()`、`can_manage_content_accounts()` 和 `account_context_service` 的 Workspace/Offer 校验。
- 该管理员边界只覆盖 Assistant 对话、工具目录/调用、写动作确认和 Memory 治理；全局预测设置、Workspace prediction override、metrics diagnostic 仍由 `super_admin` 专属依赖负责，不能由 PI delegation 旁路。
- 旧 `is_admin=true`、`content_admin` 仅作为迁移兼容/历史文档标记；新的实现与验收必须以当前三类 Content role 为准，不能把 `User.is_admin` 镜像字段当作唯一授权事实。

### 6. 工具 policy 由服务端配置组控制

每个工具有唯一 policy 声明：stable name、group、risk、requires_confirmation、assistant-visible。配置组至少包括：

| 配置组 | 语义 |
|---|---|
| `read` | Workspace/Offer/Knowledge/BrandKit/Creation/TopicPlan/已有 Oransim 结果读取 |
| `content_create` | 选题、脚本、图文、图片和 Creation 草稿生成/保存 |
| `memory` | Memory 读取与候选提议 |
| `destructive` | 删除或不可逆修改，不进入 Assistant |
| `external` | 审核、发布、平台发送或外部 provider 动作，不进入 Assistant |
| `assistant-v1` | `read + content_create + memory` 的受限组合，并排除新建 Oransim 仿真 |

新工具默认不属于任何已授权 profile。list_tools 按 Principal 过滤；call_tool 再次按同一 policy 校验，避免“不可见即安全”。

`propose_memory_candidate` 虽然写数据库，但只创建 inactive candidate，分类为 `memory/proposal`，不要求生成前确认；调用者仍必须是 `super_admin|workspace_admin`，接受候选由同一管理员集合使用现有 Memory UI 完成。

### 7. 写动作使用现有消息 metadata，不增加确认表

当 PI 请求 `requires_confirmation=true` 的工具时，Node `beforeToolCall` 不执行 MCP 调用，而是发出 `action_required` 事件。Python 把如下最小结构写入当前 Assistant message metadata：

```json
{
  "pending_actions": [
    {
      "id": "turn-local-id",
      "tool_name": "run_app",
      "args": {},
      "summary": "生成一篇商品图文草稿",
      "status": "pending"
    }
  ]
}
```

页面在消息气泡内渲染确认/取消。新增的确认/取消 HTTP 入口按 message_id/action_id 加载服务端 metadata，验证当前管理员与线程 Workspace，并在同一消息行上以最小状态 `pending -> executing -> executed|failed|cancelled` 防止普通双击。它不是独立票据，也不建立确认审计账本。

确认后 Python 直接调用共享 handler；handler 继续使用 Creation/TopicPlan/ImageJob/TaskRun 自身的事务、幂等与状态。返回的安全结果摘要写回同一 action metadata，页面无需理解各领域 API。

**替代方案：** 前端分别调用多个 REST client 被拒绝，因为会复制工具映射；Python 自调用 `/mcp` 被拒绝，因为增加无意义的内部 HTTP 和再次认证；独立 confirmation table 被拒绝，因为没有跨会话授权或合规审计需求。

### 8. memory_entries 演进为唯一 Memory Domain

保留现有表名与核心 scope/surface 字段，增加最小治理字段：

```text
status: candidate | accepted | rejected
memory_type: rule | preference | prohibition
surface: all | assistant | topic | article | script | image
confidence
source_thread_id / source_message_id
created_by_user_id / accepted_by_user_id / rejected_by_user_id
accepted_at / rejected_at
override_memory_id
conflict_json / metadata_json
```

现有 `workspace_id`、`scope_type`、`scope_id`、`content`、`source`、`source_ref`、`is_active` 保留。首期管理员可以原地编辑 candidate 或 accepted；不创建版本表或 replacement chain。

读取规则：

- 只读取 `status=accepted AND is_active=true`。
- 无 Offer 时只读 Workspace `all/assistant`。
- 有 Offer 时读取 Offer + Workspace 对应 surface/all；Offer 规则优先。
- 全量确定性注入，不使用向量相似度决定关键规则召回。
- Offer 与 Workspace 冲突只有 `override_memory_id` 明确指向目标后才允许接受。

候选写入规则：

- 删除 `AssistantService` 的每轮 `_extract_memory_candidates()`。
- PI 只有在明确记忆意图或稳定规则出现时调用 `propose_memory_candidate`。
- 规范化精确匹配先判重；随后通过现有模型网关在适用小集合中分类 duplicate/conflict/distinct。
- duplicate 返回已有行；conflict 可创建候选但接受时必须选择 override；事实/FAQ/一次性内容拒绝成为长期记忆。

Assistant Memory API 继续保持页面所需的 list/accept/reject/update 形态，但底层改为 Memory service 和 `memory_entries`。MCP add_memory 语义改为候选提议，避免外部 Agent 绕过审批直接激活。

### 9. 数据迁移采用 expand、显式清理、contract

不迁移旧数据，也不归档：

1. Expand migration 为 `memory_entries`、`mcp_tokens` 增加新字段，旧行保持不可用状态；新增 `assistant` scene 元数据不需要表变更。
2. 部署新代码和 Node service，但在清理完成前不得宣布新 runtime 可用。
3. 操作者确认目标环境后运行一次性 CLI：删除旧两套 Memory 行、禁用/删除旧无 scope MCP token，输出脱敏计数并复读为零。
4. 管理员重新签发 scoped MCP token，并从零建立新候选/accepted 记忆。
5. Contract migration 在确认 `assistant_memories` 为空后删除该表及旧索引/模型；非空时 migration 必须失败而不是隐式清数据。

回滚边界：expand 与代码切换前可以回滚；执行旧数据清理和 contract migration 后不恢复垃圾数据，回滚只能保留新表结构并前向修复。CLI 不删除 Workspace、Offer、Knowledge、Creation、ImageJob 或 TaskRun。

### 10. 首批工具只接入成熟 Content 能力

PI read 自动执行；content_create 先确认。首批包括：

- Workspace/Offer 概览和上下文。
- Knowledge 搜索/读取、BrandKit、Memory、Creation、TopicPlan、已有预测结果读取。
- `run_app` 的 script_writer/content_studio/topic_studio 已有动作。
- `save_creation`。
- 新增 MCP 图片生成薄工具，直接调用现有 ImageJob/Asset/provider/TaskRun 服务。
- `propose_memory_candidate`。

不包含 create/update/delete Offer/Knowledge/Asset、审核、发布、平台发送、视频提交、删除、Oransim 新建任务。`kb_qa` 不作为 Assistant 的嵌套问答工具；PI 应读取 Knowledge 后直接回答，避免模型套模型。外部 MCP 仍可按其 profile 使用原有工具。

### 11. Trace 基建与业务审计分离

浏览器透传/接收 trace header，Python 与 Node 使用 OpenTelemetry API 传播 `traceparent`。关键 span：assistant.request、pi.turn、model.stream、mcp.tool、handler.execute、task.enqueue、task.run、memory.propose/accept。

TaskRun 使用现有 params 或安全关联字段保存父 trace context，worker 创建关联 span。Trace 默认只含工具名、风险组、模型、耗时、token 用量、状态和安全对象引用；完整 prompt、密钥、cookie、JWT、MCP token 与敏感 payload 不进入普通日志。

本 change 只验证 trace 能关联功能链路，不规定采样率、保留期、质量分数或成本阈值。后续 change 基于真实 trace 与合成数据集建立 benchmark。

## Risks / Trade-offs

- **[Node 无 checkpoint，进程失败会丢失当前 turn]** → 明确把失败限制在当前请求，保留已提交的 Thread/Message；不为低价值恢复建立第二账本。
- **[模型虽属于 OpenAI/Anthropic 协议但实际不支持原生 tools]** → 运行时明确失败并指向 Assistant scene 配置，不做 JSON/Stub 回退。
- **[MCP 目录很大，一次性重写会扩大风险]** → 本期只抽取共享 PI handler 和已知重复实现；完整目录统一加 policy/auth，但不重写所有业务工具。
- **[消息 metadata 承载确认状态，缺少独立审计历史]** → 这是已确认的产品取舍；只保留当前动作状态与最终业务对象引用，真实结果由既有模型记录。
- **[accepted 记忆原地编辑会失去旧文本]** → 这是已确认的简化；依赖 updated_at 和管理员权限，不建立版本链。
- **[确定性注入的记忆数量可能增长]** → 延续并收紧现有每 scope active 上限，重复/冲突检查在写入时治理；首期不引入向量召回。
- **[旧 MCP token 全部失效会中断外部 Agent]** → 文档先行，Settings 明确提示，清理与重签放在同一维护窗口，并提供安全投影确认新 token 范围。
- **[新增 Node service 增加部署单元]** → Node 只承担 PI loop，无数据库和业务状态；健康检查、超时和 Compose 依赖清晰，故障不会破坏业务数据。
- **[trace 可能泄漏业务内容]** → 采用 allowlist 属性和脱敏错误摘要，禁止默认记录完整 prompt/tool payload。

## Migration Plan

1. 先更新 Content handover、DDD、数据模型、API、功能覆盖、MCP 管理和浏览器验收文档，显式替换旧 runtime/Memory/MCP 权限口径。
2. 添加 expand migration、模型/schema 与一次性 cleanup CLI；migration 不删除旧数据。
3. 收敛 `app_runtime`、MCP policy/Principal 和外部 token 管理；让现有 MCP 工具先通过新授权回归。
4. 深化 OpenAI/Anthropic adapter 和 Assistant scene 配置，完成模型网关合同。
5. 新增 Node PI service、MCP client adapter、事件映射、取消和 trace。
6. 把 Assistant API 切到 PI，接入消息 metadata 确认、统一 Memory 和首批工具；删除固定工具/每轮候选抽取链。
7. 最小修改 Assistant 消息确认按钮和 Settings 展示，不重构页面。
8. 补齐后端、Node、前端、MCP、migration/CLI、契约和静态测试。
9. 构建并启动真实 Content Compose，验证 Python/Node/MCP/worker/前端健康。
10. 使用真实管理员 cookie 完成 Assistant read、取消写、确认写、Memory、跨 Workspace 拒绝、provider 失败、trace 和精确清理回放。
11. 确认环境后运行旧 Memory/token 清理 CLI；复读为零并重签 scoped token。
12. 在旧表为空的前提下执行 contract migration，更新 OpenAPI 与验收证据。

## Open Questions

本 proposal discovery 范围内没有剩余业务决策。OTLP collector 产品、采样率、保留期、真实数据集与 benchmark 数值阈值明确留给后续 change，不阻塞本 change 的 trace 传播和功能验收。
