## ADDED Requirements

### Requirement: Assistant PI runtime 与统一记忆必须真实浏览器回放

验收任务 SHALL 在当前 worktree 的真实 Content Compose、真实管理员 cookie 和可清理 Workspace/Offer 数据上回放 Assistant provider 配置、PI MCP 读工具、写动作确认、统一 Memory 和失败/越权分支；静态测试、普通文本回复或历史 Assistant smoke MUST NOT 替代该回放。

#### Scenario: ASSIST-PI-01 配置现有 Assistant scene
- **WHEN** 管理员在 Settings 的现有场景配置组件选择一个支持原生工具调用的 OpenAI-compatible 或 Anthropic provider/model
- **THEN** 保存、刷新和真实 Assistant turn SHALL 使用同一 `assistant` scene 配置；验收结束后 SHALL 恢复原配置

#### Scenario: ASSIST-PI-02 PI 读取真实 Workspace 上下文
- **WHEN** 管理员在 disposable 线程中提出必须读取 `acceptance-` Offer、Knowledge、Memory 或 Creation 才能回答的问题
- **THEN** SSE SHALL 显示真实 PI/MCP 工具事件，持久化消息 SHALL 对应真实结果，回答 MUST NOT 使用其他 Workspace 数据或固定 mock

#### Scenario: ASSIST-PI-03 写动作未经确认
- **WHEN** PI 提议生成脚本、图文、选题或图片，用户尚未点击确认或点击取消
- **THEN** 页面 SHALL 展示计划与确认/取消，数据库/API SHALL 证明没有新增对应 Creation、TopicPlan、ImageJob 或 TaskRun

#### Scenario: ASSIST-PI-04 确认后复用现有创建链
- **WHEN** 管理员确认一个 disposable 生成动作
- **THEN** 系统 SHALL 通过同一 handler 和现有领域服务创建真实对象，页面刷新后可读回，并按精确 ID 清理且复读缺失

#### Scenario: ASSIST-MEM-01 候选接受后跨链生效
- **WHEN** PI 提议一个 Offer 或 Workspace 稳定规则，管理员从现有记忆面板接受
- **THEN** 同一 `memory_entries` 行 SHALL 在 Assistant 与对应脚本/图文/图片生成链生效；拒绝、停用或删除后 SHALL 不再注入

#### Scenario: ASSIST-AUTH-01 非管理员与跨 Workspace 拒绝
- **WHEN** 非管理员或绑定其他 Workspace 的 Principal 访问 Assistant、Memory 或 MCP 工具
- **THEN** API/MCP SHALL 返回 403，工具不可见或不可调用，且没有消息、Memory、Creation、ImageJob 或 TaskRun 副作用

#### Scenario: ASSIST-TRACE-01 Trace 可关联
- **WHEN** 一个真实 Assistant turn 完成模型调用、MCP read 和经确认写入
- **THEN** 验收 SHALL 从脱敏日志/trace 证据关联浏览器请求、Python、Node PI、模型网关、MCP 和最终业务对象，且不得暴露 token、cookie、密钥或完整敏感正文

### Requirement: ASSIST-CLEANUP-17 必须按四态记录收口证据

Assistant cleanup/contract 收口 SHALL 在 change-local receipt 中独立记录 `implemented`、`tested`、`verified`、`blocked` 四态；任一态不得由另一态推断。`verified` 只有在已确认目标 Compose/PostgreSQL、取得本轮删除授权并形成前后精确计数、migration revision、scoped token 生命周期和 action terminal 证据后才能成立；环境不可达或授权缺失时 SHALL 保持 `blocked`，不得以零行或 HTTP 200 代替。

#### Scenario: 目标环境或删除授权缺失
- **WHEN** 审计无法证明当前 Compose/PostgreSQL 是目标环境，或没有本轮明确的一次性旧数据删除授权
- **THEN** receipt SHALL 将代码实现与可运行测试分别记录为 `implemented`/`tested`，将真实环境验证记录为 `blocked`，并 SHALL NOT 执行 cleanup CLI、scoped token 重签或 contract destructive migration

#### Scenario: 目标环境与授权已确认
- **WHEN** 操作者确认目标环境并授权一次性清理
- **THEN** receipt SHALL 记录恰好 13 条旧 Memory 的 cleanup 前后计数、非目标业务表不变、旧 token 失效、新 scoped token 401/200、expand/backfill/contract revision，以及 confirm/cancel/provider-failure 的持久化终态和脱敏 trace

#### Scenario: 默认测试环境使用同步数据库驱动
- **WHEN** `DATABASE_URL` 指向 `postgresql+psycopg2://` 或其他同步驱动
- **THEN** Assistant/Content 异步定向 pytest SHALL 记录 AsyncEngine 驱动错误并阻断；重跑 MUST 使用与目标 PostgreSQL 匹配的 `postgresql+asyncpg://` URL，不得以同步 psycopg2 结果充当 tested 证据

#### Scenario: 项目标准入口遇到未设置或错误同步驱动
- **WHEN** 通过 change-local 的无副作用 Assistant/Content 测试入口运行，且 `DATABASE_URL` 未设置或为同步/无效驱动
- **THEN** 入口 SHALL 显式选择 `sqlite+aiosqlite:///:memory:` 安全 fixture 并输出非敏感模式提示；不得把同步 URL 静默改写为 asyncpg，不得覆盖用户显式传入的有效 asyncpg URL；同步驱动拒绝 SHALL 仍可由独立负向命令复现

## 2026-08-30 ASSIST-CLEANUP-17 当前门禁

真实浏览器、PostgreSQL 和 cleanup/contract 证据必须来自同一当前 worktree/revision 与已确认目标环境。历史截图、HTTP 200、当前零行或没有 HttpOnly Cookie 的登录页只能作为非签署上下文；不得将其计为 11.8/12.1 verified。

- 角色边界固定为 `super_admin|workspace_admin`；`content_user`、未认证和跨 Workspace 请求必须记录 401/403 与零副作用。
- 浏览器入口不可达、登录未签发 Cookie、PI Runtime 未健康或目标数据 provenance 缺失时，真实链路保持 `verified=blocked`，并记录 owner 与解除条件。
