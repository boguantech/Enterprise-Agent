## 1. 先统一文档口径

- [x] 1.1 更新 `docs/Content/00-AGENT-HANDOVER.md`，记录 PI 无状态边界、Python 代理、MCP Principal、管理员权限、唯一 `memory_entries`、旧 token/Memory 清理和本 change 的明确排除项。
- [x] 1.2 更新 `docs/Content/04-DDD领域模型.md` 与 `docs/Content/06-数据模型.md`，以 `Workspace -> Offer` 为唯一首期层级，补齐 AssistantThread/Message、演进后的 MemoryEntry、scoped McpToken 和 Node Runtime 非业务实体说明。
- [x] 1.3 更新 `docs/Content/07-API契约.md`、`docs/Content/08-功能清单与覆盖核对.md` 及相关 MCP/AI 配置说明，撤销“Assistant/Memory 基本完成”的旧口径并写明现有能力复用边界。
- [x] 1.4 更新 `docs/playbook/browser-click-acceptance.md`，增加 `ASSIST-PI-01~04`、`ASSIST-MEM-01`、`ASSIST-AUTH-01`、`ASSIST-TRACE-01`，保持固定表头“检查项 / 角色 / 结果 / 备注”。
- [x] 1.5 检查新文档与 `docs/decisions/2026-08-02-AI助手PI运行时与长期记忆重构决策.md` 第 10 节一致；按 2026-08-11 裁决将 Assistant/Memory 管理员固定为 `super_admin|workspace_admin`、拒绝 `content_user`，并显式保留 `assistant.use` 和质量数值门禁被本期替代的冲突说明。

## 2. 数据模型与清理合同

- [x] 2.1 编写 expand migration，为 `memory_entries` 增加候选状态、类型、扩展 surface、来源消息/用户、审批时间、override/conflict/metadata 字段，并让旧行默认不参与新运行时读取。
- [x] 2.2 扩展现有 `MemoryEntry` ORM、Pydantic schema 和 Memory service 基础查询，保留当前 Workspace/Offer scope 及图片/脚本调用方所需字段。
- [x] 2.3 编写 expand migration 扩展 `mcp_tokens` 的 Workspace、工具配置组、启停、过期和创建者字段，并更新安全响应 DTO；不得新增第二张 token 表。
- [x] 2.4 实现一次性 CLI，按显式命令删除旧 `assistant_memories`、旧 `memory_entries` 和无 scope MCP token，输出脱敏计数并保证不触碰 Workspace/Offer/Knowledge/Creation/ImageJob/TaskRun。
- [x] 2.5 编写 contract migration，在 `assistant_memories` 非空时拒绝执行，在复读为空后删除旧表、索引和 ORM 注册。
- [x] 2.6 更新开发/Compose 环境的 migration 执行说明，明确 expand、CLI 清理、token 重签、contract 的顺序和不可恢复边界。

## 3. 收敛唯一工具主干与 MCP 目录

- [x] 3.1 深化现有 `application/app_runtime.py`，为 Assistant 首批 read/content-create/memory/image 动作提供稳定 handler、输入 schema 和统一执行上下文，直接调用现有领域服务。
- [x] 3.2 将 `mcp_server.py::run_app` 改为委托 `run_openlucid_app()`，删除其中重复的 KBQA/ScriptWriter/ContentStudio/TopicStudio orchestration。
- [x] 3.3 把 `assistant_tool_registry.py` 的 Offer context、Knowledge search、Memory read 能力迁入共享主干，更新 MCP wrapper 后删除旧 registry 和固定 Assistant 工具调用链。
- [x] 3.4 为完整 MCP 目录增加唯一 policy manifest，声明工具稳定名、read/content_create/memory/destructive/external 组、确认要求和 `assistant-v1` 可见性；新增工具默认不授权。
- [x] 3.5 增加已有 Oransim 结果只读 handler，并确保任何新建仿真 TaskRun 动作不进入 `assistant-v1`。
- [x] 3.6 增加图片生成 MCP 薄工具，复用现有 ImageJob、Image service、media provider、Asset 与 TaskRun，不复制 provider 或文件持久化逻辑。
- [x] 3.7 调整 `save_creation`、`run_app` 和 Memory MCP 文档/annotations，删除“无需确认自动保存”等与新写操作策略冲突的说明。

## 4. 重构 MCP 认证与管理

- [x] 4.1 定义单一 `McpPrincipal` 和授权器，将 Assistant delegation JWT 与 scoped `McpToken` 解析为 actor、Workspace、thread 和工具配置组上下文。
- [x] 4.2 复用现有 JWT 签名能力实现短期 Assistant delegation 的签发/校验，验证 audience、expiry、actor、Workspace、thread 和 `assistant-v1`，且不落库。
- [x] 4.3 重构 MCP Streamable HTTP/SSE token check，把 Principal 注入 request context，并在 list_tools 与 call_tool 两处执行同一默认拒绝策略。
- [x] 4.4 让共享 handler 从 Principal 获取授权 Workspace，并复用 account-context、Offer、Creation、Knowledge、Asset 等现有对象级校验；不得信任模型参数扩大 scope。
- [x] 4.5 扩展现有 Settings MCP token 创建/列表/删除 API，使管理员必须选择 Workspace 和服务端工具配置组，且原始 token 仍只返回一次。
- [x] 4.6 让旧无 scope token 在新认证路径中稳定拒绝，并通过一次性 CLI/Settings 文案引导管理员重新签发。

## 5. 深化现有模型网关与 Assistant 配置

- [x] 5.1 为 OpenAI-compatible adapter 增加完整 messages/tools/tool-choice/stream/cancel/usage 的 Agent 调用方法，复用现有 AsyncOpenAI client、配置、重试和温度兼容处理。
- [x] 5.2 为 Anthropic adapter 增加原生 tools、tool_use/tool_result 与流式 content block 映射，复用现有 base_url、headers、错误和重试处理。
- [x] 5.3 实现仅供 Node Runtime 使用的窄 Python 模型网关，按 `scene_key=assistant` 解析现有配置并输出统一文本/thinking/tool-call/usage/error 流；不得暴露长期 provider 密钥。
- [x] 5.4 在 `SYSTEM_SCENES` 注册 `assistant` text_llm 场景，并复用现有 Settings scene API、`ModelSceneConfig` 和模型覆盖逻辑。
- [x] 5.5 删除 Assistant 对 Stub、文本 JSON tool-call 或 provider 不支持工具时的静默回退，返回稳定、业务化配置错误。

## 6. 新增无状态 Node PI Runtime

- [x] 6.1 在现有仓库/Compose 结构中新增最小 Node service，固定 Node >=22.19 与 `@earendil-works/pi-agent-core` 0.83.0，配置 pnpm 锁文件、构建和健康检查。
- [x] 6.2 实现 MCP Streamable HTTP client 适配器，把 Principal 可见 JSON Schema 工具转换为 PI `AgentTool` 并映射进度、取消和错误；适配器不得包含 Content 业务分支。
- [x] 6.3 实现 Python 模型网关到 PI `streamFn` 的事件映射，覆盖文本、thinking、tool-call、usage、stop reason、abort 和错误。
- [x] 6.4 实现每请求创建/销毁的无状态 PI Agent，从 Python 输入构建角色、历史消息和上下文，不启用 PI SQLite/session/checkpoint。
- [x] 6.5 实现 PI `beforeToolCall`：read 自动执行，content_create 产生 `action_required`，`propose_memory_candidate` 可直接写 inactive candidate，排除工具不可见且不可调用。
- [x] 6.6 实现 PI 事件到稳定内部流协议的映射，供 Python 转换为现有 token/thinking/tool/answer/error SSE。
- [x] 6.7 在 Node 与 Python 间传播 AbortSignal、`traceparent` 和脱敏错误，保证 Python/浏览器取消后不继续执行工具或写入完成事件。

## 7. 切换 Assistant 后端与统一 Memory

- [x] 7.1 重构 `AssistantService.stream_reply()` 为 Python 持久化/代理层：使用 `can_manage_content_accounts()` 校验 `super_admin|workspace_admin` 与 Workspace，拒绝 `content_user`，保存用户消息、加载唯一线程上下文、签发 delegation、代理 PI 事件并保存 assistant/tool 消息。
- [x] 7.2 删除每轮固定运行三工具、手工 prompt 拼接、每轮 suggested-actions LLM 调用和每轮 memory extraction LLM 调用；保留必要的线程摘要/上下文裁剪并改由 PI context transform 使用。
- [x] 7.3 扩展 Assistant message schema/API，安全投影 `pending_actions`，新增按 message_id/action_id 的确认与取消入口，并在同一 metadata 上收敛普通双击状态。
- [x] 7.4 让确认入口直接调用共享 handler 和现有领域服务，把安全结果摘要/对象引用写回 action metadata；不得新建 confirmation table、平行 TaskRun 或自调用 `/mcp`。
- [x] 7.5 把 Assistant Memory list/accept/reject/update 端点切换到 `memory_entries`，保持现有前端所需响应字段和筛选行为。
- [x] 7.6 实现 `propose_memory_candidate`：只接受 rule/preference/prohibition，记录 Workspace/Offer、surface、来源线程/消息，并默认 candidate/inactive。
- [x] 7.7 实现规范化精确判重和基于现有模型网关的小集合 duplicate/conflict/distinct 判断；duplicate 不新增，未声明 override 的 conflict 不可接受。
- [x] 7.8 更新 Assistant、Topic、Article、Script、Image 的 Memory 读取为同一 service，按 Workspace/Offer/surface 确定性加载 accepted/active 规则，并删除旧 AssistantMemory 读取。
- [x] 7.9 实现 `super_admin|workspace_admin` 原地编辑、停用和删除 Memory，拒绝 `content_user`，明确 accepted 修改立即生效且不创建版本/替代链。

## 8. 最小前端接线

- [x] 8.1 保留 Assistant 页面布局、会话、角色、SSE、停止生成和记忆面板，只扩展消息类型以读取服务端 `pending_actions`。
- [x] 8.2 在现有助手消息气泡内增加确认/取消按钮、执行中/完成/失败状态和安全结果摘要，复用 `assistantApi` 与现有错误/SWR 刷新模式。
- [x] 8.3 防止确认/取消普通双击和旧 SSE generation 回写覆盖新 action 状态，不增加新的全局状态库或请求层。
- [x] 8.4 在现有 Settings 场景配置组件中展示 Assistant 场景及原生工具调用提示，复用现有 provider/model 下拉与保存逻辑。
- [x] 8.5 扩展 Settings MCP token 管理表单，复用现有页面和 API client 选择 Workspace/工具配置组并展示 scoped 安全投影；不新建 MCP 管理页面。

## 9. Trace 基础设施

- [x] 9.1 在浏览器、Python Assistant API、Node Runtime、模型网关和 MCP 请求中传播 W3C `traceparent`，并为 assistant request、PI turn、model stream、MCP tool 和 handler 建立 span。
- [x] 9.2 让现有 TaskRun enqueue/worker 继承父 trace context，保证确认后的异步 ImageJob/Prediction 等任务可关联原 Assistant turn。
- [x] 9.3 建立 allowlist trace/log 属性和脱敏错误映射，禁止 cookie、JWT、MCP token、provider key、完整 prompt 和完整工具 payload 进入普通日志或 DOM。
- [x] 9.4 在不绑定具体 collector、采样率、保留期或 benchmark 阈值的前提下，提供 OTLP 可配置出口和关闭时的稳定行为。

## 10. 最后补齐自动化测试与合同

- [x] 10.1 补齐 migration/ORM/schema/CLI 测试，覆盖 expand、旧数据不生效、显式清理、非目标表不受影响、非空旧表阻止 contract migration。
- [x] 10.2 补齐 McpPrincipal、委托 JWT、scoped token、工具配置组、list/call 双重拒绝、跨 Workspace 和旧 token 失效测试。
- [x] 10.3 补齐 app_runtime/MCP 共用 handler 合同测试，证明 run_app、图片生成、Memory 和 Assistant 确认均调用现有 service 且没有重复实现。
- [x] 10.4 补齐 OpenAI-compatible 与 Anthropic 原生 tool-call 流测试，覆盖文本、thinking、工具增量、usage、取消、provider 不支持和无 Stub/JSON 回退。
- [x] 10.5 补齐 Node PI 单元/集成测试，覆盖无工具、read 工具、写动作拦截、候选记忆、排除工具、abort、Node 失败和无 checkpoint。
- [x] 10.6 补齐 Assistant API/SSE/消息持久化/确认取消/双击/错误测试，覆盖未经确认零副作用和确认后复用 Creation/TopicPlan/ImageJob/TaskRun。
- [x] 10.7 补齐统一 Memory 测试，覆盖 scope/surface、accepted 注入、candidate/rejected 不生效、duplicate、conflict/override、管理员原地编辑和非管理员 403。
- [x] 10.8 补齐前端静态/组件/Playwright 测试，证明页面主体操作保留、消息内按钮接线、Settings scene/MCP scope 复用、错误态和旧 generation 隔离。
- [x] 10.9 更新并校验 Content OpenAPI、MCP tool schema 和相关 safe projection，保持 `/api/v1/*` 路径与现有 `contentApi` 纪律。
- [x] 10.10 运行 `openspec validate refactor-assistant-pi-runtime-memory --strict`、文档链接/格式检查和 `git diff --check`。

## 11. 真实容器与浏览器收口

- [x] 11.1 使用现有包管理纪律安装/锁定 Node Runtime 依赖，运行 Python、Node 和前端 lint/typecheck/build 及全部定向测试。
- [x] 11.2 构建并启动当前 worktree 的真实 Content Compose，验证 frontend、Python API、Node PI、MCP、PostgreSQL 和 worker 健康，不使用其他 worktree 容器。
- [x] 11.3 使用真实管理员 cookie 回放 Assistant scene 配置、普通对话、真实 MCP read、停止生成、provider/Node/MCP 失败和刷新持久化。
- [x] 11.4 回放写动作计划、取消零副作用、确认后真实 TopicPlan/Creation/ImageJob/TaskRun、普通双击和精确 ID 清理。
- [x] 11.5 回放 PI 候选 Memory、接受/拒绝/编辑/停用/删除、Assistant 与脚本/图文/图片确定性生效及 duplicate/conflict/override。
- [x] 11.6 回放非管理员、其他 Workspace、过期 delegation、未授权工具、旧 MCP token 和 scoped 外部 token，证明 401/403 与零副作用。
- [x] 11.7 从脱敏证据关联浏览器、Python、Node PI、模型网关、MCP、handler 和最终 TaskRun/业务对象的同一 trace。
- [ ] 11.8 在用户再次确认目标环境后执行一次性旧 Memory/token 清理 CLI，复读为零、重新签发 scoped token，再执行 contract migration。当前数据库为零且旧表不存在，缺少历史 12+1 条授权清理、token 重签与 contract 执行过程证据。当前四态：implemented=partial、tested=pass、verified=blocked、blocked=data-provenance/shared-db-drift/browser-entry。
- [x] 11.9 更新验收矩阵结果、容器命令、工具版本、阻塞项和清理清单；不得把未建立 benchmark 或数值门禁描述为质量已达标。

## 12. 2026-08-28 选定审计问题局部收口

- [ ] 12.1 [问题17][ASSIST-CLEANUP-17] 在确认目标环境后执行 13 条旧数据 cleanup、scoped MCP token 重签与 expand/backfill/contract migration，并补 confirm/cancel/provider-failure 终态证据；独立验收：项目标准 Assistant/Content wrapper（错误同步或未设置 URL 时使用 sqlite async fixture）、显式 `postgresql+asyncpg` 定向合同命令、pi-runtime test/typecheck/build、cleanup 前后 SQL、MCP initialize/DELETE/401、confirm/cancel/provider-failure API/DB/SSE、`alembic upgrade head`。同步 psycopg2 仅作为独立负向证据，不计入 tested。四态必须独立记录：`implemented`（代码与 wrapper 存在）、`tested`（wrapper 与 asyncpg 合同命令可运行；负向 sync 命令明确失败）、`verified`（目标环境真实 cleanup/contract/Cookie 证据）、`blocked`（数据/授权缺失时保持阻断）；当前预期为 implemented=partial、tested=pass(wrapper+asyncpg)/negative-pass、verified=blocked、blocked=data-provenance/audit。当前四态：implemented=partial、tested=pass(wrapper+asyncpg)/negative-pass、verified=blocked、blocked=data-provenance/shared-db-drift/browser-entry。Golden Seed `golden.dump` 与 5 个 backup dump 均只读恢复为 assistant_memories 不存在、memory_entries=0/legacy=0、mcp_tokens=0/unscoped=0，未发现 12+1 来源；未恢复或构造 fixture。
