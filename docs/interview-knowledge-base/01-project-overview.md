<!-- PAGE_ID: interview-kb_01_overview -->
<details>
<summary>📚 Relevant source files</summary>

- [FastAPI/ASGI 入口](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:23)
- [REST 路由聚合](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/api/router.py:1)
- [Docker Compose](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docker/content/docker-compose.yml:1)
- [前端协作约束](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/frontend/AGENTS.md:1)

</details>

# 项目总览

> **Related Pages**: [[简历事实基线|02-fact-baseline.md]], [[架构与关键链路|03-architecture-flows.md]]

---

<!-- BEGIN:AUTOGEN interview-kb_01_overview_positioning -->
## 项目定位与真实能力面

这是一个面向企业营销内容运营的多租户 Content 平台：以 Workspace 为租户边界，以 Offer 为商品/服务边界，把知识、素材、品牌规范、策略单元、创作结果、发布任务和效果指标组织在同一后端。REST、MCP 和 Next.js 前端共享同一数据库与应用服务，但它们的身份与授权强度并不相同。

当前已能用源码证明的主能力包括：领域 CRUD、商品上下文聚合、词法知识检索、素材上传与媒体解析、策略/脚本/图片/视频任务、MCP 工具面、飞书审批/草稿编排、TaskRun 后台任务、人工确认已发送、人工累计指标回填，以及基于 Oransim 预测和真实 ROI 样本的校准学习。

当前不能按“完整生产能力”陈述的部分包括：多格式企业文档自动抽取与 OCR RAG、MCP caller 级 Workspace 授权、公域平台自动直发/公开轮询/自动指标抓取、DAM 真实后端、审批对象的通用版本控制。

Sources: [api/router.py:1-75](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/api/router.py:1), [platform_automation.py:1-10](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/platform_automation.py:1), [00-AGENT-HANDOVER.md:1-30](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docs/Content/00-AGENT-HANDOVER.md:1)
<!-- END:AUTOGEN interview-kb_01_overview_positioning -->

---

<!-- BEGIN:AUTOGEN interview-kb_01_overview_stack -->
## 技术栈与运行单元

```mermaid
flowchart LR
    U["浏览器 / 外部 Agent"] --> N["Nginx"]
    N --> F["Next.js frontend"]
    N --> A["FastAPI REST / MCP ASGI"]
    A --> S["Application Services"]
    S --> P["PostgreSQL + Alembic"]
    S --> W["TaskRun worker"]
    S --> O["Oransim prediction service"]
    W --> B["Browser worker / draft adapters"]
    S --> E["LLM / media / Feishu providers"]
```

| 层 | 当前事实 |
|---|---|
| API | Python 3.11、FastAPI；`/api/v1/*` 为当前正式路径 |
| 持久化 | SQLAlchemy Async、`asyncpg`、PostgreSQL 16、Alembic |
| Agent 接口 | Python MCP SDK；同一 ASGI 进程单独分发 `/mcp` 与 `/mcp/sse` |
| 前端 | `frontend/` 下 Next.js App Router；默认 Compose 的 Nginx 把 `/` 转到 Next |
| 异步任务 | 数据库型 `TaskRun` 队列，支持锁、重试与陈旧任务恢复 |
| 仿真 | 独立 Oransim HTTP 服务；默认 Compose 的 `LLM_MODE` 为 mock，不能默认宣称真实 LLM Soul 在线 |
| 部署 | Docker Compose 编排 db/api/worker/browser/oransim/frontend/nginx；API 启动时执行 Alembic |

Sources: [database.py:1-26](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/database.py:1), [main.py:80-95](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:80), [docker-compose.yml:6-271](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docker/content/docker-compose.yml:6), [frontend/AGENTS.md:1-24](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/frontend/AGENTS.md:1)
<!-- END:AUTOGEN interview-kb_01_overview_stack -->

---

<!-- BEGIN:AUTOGEN interview-kb_01_overview_story -->
## 面试叙事与边界

推荐用“问题—设计—证据—限制”讲项目：

1. **问题**：企业营销资料散落，Agent 容易用错品牌、商品事实和资源。
2. **设计**：用 Workspace/Offer 统一作用域，用领域服务复用 REST/MCP/UI，用 TaskRun 和 PublishingJob 承载长流程与发布状态，用预测与真实 ROI 形成有限闭环。
3. **证据**：展示租户校验、上下文聚合、任务抢占、payload snapshot、指标回填和学习阈值代码。
4. **限制**：主动说明检索还是词法基线、MCP token 未绑定租户、公开发布自动化已禁用、文档 OCR 未端到端接线。

一段安全的 60 秒回答：

> 我独立实现的是统一内容中台的 Content 主域。后端用 FastAPI、异步 SQLAlchemy 和 PostgreSQL，把 Workspace、Offer、Knowledge、Asset、BrandKit、StrategyUnit、Creation、PublishingJob 等对象统一起来，REST、MCP 和前端复用应用服务。REST 侧将 Workspace 校验放到服务端；长任务用数据库型 TaskRun 加 `SKIP LOCKED` 抢占和重试；发布侧保存内容快照、审批/执行/远程引用和人工指标，再把有效 ROI 样本用于预测校准。项目也有明确边界：当前知识检索是词法基线，MCP token 尚未做 Workspace 绑定，公开自动发布和自动指标回传没有作为当前产品能力开放。

Sources: [context_service.py:104-162](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/context_service.py:104), [task_service.py:227-349](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/task_service.py:227), [publishing_service.py:430-516](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/publishing_service.py:430)
<!-- END:AUTOGEN interview-kb_01_overview_story -->

---
