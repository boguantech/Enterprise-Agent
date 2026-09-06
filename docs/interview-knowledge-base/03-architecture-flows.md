<!-- PAGE_ID: interview-kb_03_architecture -->
<details>
<summary>📚 Relevant source files</summary>

- [ASGI 入口](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:280)
- [上下文聚合](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/context_service.py:22)
- [任务服务](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/task_service.py:46)
- [发布服务](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/publishing_service.py:243)

</details>

# 架构与关键链路

> **Related Pages**: [[数据模型与 SQL|04-data-model-and-sql.md]], [[关键代码证据映射|05-code-evidence-map.md]]

---

<!-- BEGIN:AUTOGEN interview-kb_03_architecture_layers -->
## 分层与入口

```mermaid
flowchart TB
    C["Client"] --> G["Nginx"]
    G --> UI["Next.js UI"]
    G --> REST["FastAPI REST"]
    MC["MCP Client"] --> MCP["MCP ASGI Dispatcher"]
    REST --> APP["Application Services"]
    MCP --> APP
    APP --> REPO["Repositories and ORM"]
    REPO --> DB["PostgreSQL"]
    APP --> TASK["TaskRun Queue"]
    TASK --> EXT["Providers and Browser Worker"]
```

`main.py` 在同一进程中创建 FastAPI，但顶层 ASGI dispatcher 将 `/mcp` 和 `/mcp/sse` 提前分流，避免普通 FastAPI 中间件破坏 SSE。REST router 聚合 Content 各域；应用服务负责业务规则；Repository/ORM 负责数据访问；任务 worker 与 API 可嵌入同进程，也可独立运行。

`ContextService` 将 Workspace、Offer、两级 Knowledge/Asset、BrandKit 和 Memory 聚合为生成上下文。BrandKit 优先取 Offer scope，再回退 Workspace scope；每个知识/素材 scope 最多读取 500 条，这是安全上限，也是召回边界。

Sources: [main.py:693-750](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:693), [main.py:816-866](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:816), [context_service.py:22-162](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/context_service.py:22)
<!-- END:AUTOGEN interview-kb_03_architecture_layers -->

---

<!-- BEGIN:AUTOGEN interview-kb_03_architecture_tenant -->
## REST 与 MCP 安全链路

```mermaid
sequenceDiagram
    participant U as REST User
    participant M as Middleware
    participant A as AccountContext
    participant S as DomainService
    participant D as Database
    U->>M: Cookie or JWT plus optional Workspace header
    M->>A: Resolve real user
    A->>D: Load user Workspace binding
    A->>A: Enforce requested Workspace
    A->>S: Pass authorized scope
    S->>D: Load resource and verify ownership
    S-->>U: Scoped result or 403
```

REST 安全不是 Prompt 规则：非全局管理员只能访问其 `User.workspace_id`；`resolve_request_workspace_scope` 特别避免用 `None` 表示全量；Offer、BrandKit、Creation、Asset、Knowledge 等再做对象归属校验。创建 Offer 时服务端用认证上下文覆盖请求中的 workspace。

MCP 安全需要拆成三层：

1. **传输层**：限制允许的 Host/Origin。
2. **认证层**：Bearer token 经 SHA-256 hash 查表，并更新 `last_used_at`。
3. **授权层缺口**：`MCPToken` 没有 workspace/subject/scope 字段；直接工具经常接收 `workspace_id` 或资源 ID。因此当前只能证明“接入认证 + 部分资源关系校验”，不能证明“调用者绑定租户”。

Prompt 中“不要猜 ID”是 Agent 行为约束，不是安全边界。建议改进为 token 绑定 `workspace_id`/capabilities，并在统一 tool wrapper 注入不可覆盖的 principal，再对每次读写执行 scope check。

Sources: [account_context_service.py:76-270](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/account_context_service.py:76), [offers.py:43-59](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/api/offers.py:43), [main.py:777-813](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:777), [mcp_token.py:9-16](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/mcp_token.py:9)
<!-- END:AUTOGEN interview-kb_03_architecture_tenant -->

---

<!-- BEGIN:AUTOGEN interview-kb_03_architecture_publish -->
## 审批、任务、发布与学习闭环

```mermaid
stateDiagram-v2
    [*] --> PendingReview
    PendingReview --> Approved
    PendingReview --> Rejected
    Approved --> DraftExecuting
    DraftExecuting --> DraftSaved
    DraftExecuting --> Failed
    Failed --> DraftExecuting: retry
    DraftSaved --> UserConfirmedSent
    UserConfirmedSent --> MetricsRecorded
    MetricsRecorded --> LearningRefresh
```

```mermaid
flowchart LR
    K["Offer Knowledge BrandKit"] --> C["Creation"]
    C --> P["Prediction raw and adjusted"]
    C --> J["PublishingJob payload snapshot"]
    J --> T["TaskRun draft execution"]
    T --> R["Remote refs and evidence"]
    R --> U["User confirms sent"]
    U --> M["Manual cumulative metrics"]
    M --> L["ROI learning refresh"]
```

`PublishingJob` 用多个正交状态轴记录 review、dispatch、execution，并保存 `payload_snapshot`、`remote_refs`、`last_error`、retry 字段和 Feishu instance。快照解决“送审/执行时内容是什么”的证据问题，但模型没有通用 `version` 或乐观锁字段，因此应称 **job-level snapshot**，不称完整审批版本系统。

`TaskRun` 入队时应用层按 `unique_key` 查重；worker 用 `FOR UPDATE SKIP LOCKED` 抢占，陈旧 running 任务可回队，异常按 `max_attempts` 重试。注意迁移未给 `unique_key` 建唯一约束，所以跨进程并发下的强幂等仍有缺口。

当前产品路径在草稿后由用户手工发送，再调用 `user_confirmed_sent`；该状态是用户声明，不是平台回执。指标只允许写入已确认任务，然后刷新策略学习。公开轮询、草稿候选确认和自动抓指标的任务类型被显式禁用。

Sources: [publishing_job.py:12-42](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/publishing_job.py:12), [task_service.py:46-105](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/task_service.py:46), [task_service.py:203-349](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/task_service.py:203), [publishing_service.py:430-516](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/publishing_service.py:430)
<!-- END:AUTOGEN interview-kb_03_architecture_publish -->

---
