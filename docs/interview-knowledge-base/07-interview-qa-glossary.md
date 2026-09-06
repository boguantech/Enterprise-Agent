<!-- PAGE_ID: interview-kb_07_interview -->
<details>
<summary>📚 Relevant source files</summary>

- [课程一：项目故事与架构](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/lessons/0001-project-story-and-architecture.html:1)
- [课程二：多租户权限](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/lessons/0002-server-side-multitenant-authorization.html:1)
- [课程五：MCP](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/lessons/0005-mcp-tools-resources-prompts.html:1)
- [课程十：技术栈与缺口](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/lessons/0010-interview-stack-and-gaps.html:1)

</details>

# 面试问答与术语表

> **Related Pages**: [[知识库索引|README.md]], [[简历事实基线|02-fact-baseline.md]]

---

<!-- BEGIN:AUTOGEN interview-kb_07_interview_qa -->
## 高频面试问答

### 1. 为什么 REST、MCP、UI 要复用应用服务？

因为三者只是入口，不应各自复制“Offer 属于哪个 Workspace、Creation 能否发布、上下文如何组装”的业务规则。共享 service/repository 能降低规则漂移；但认证 principal 仍应由各入口注入。当前 REST 这一点更完整，MCP 还缺 token 到 Workspace/capability 的绑定。

### 2. 多租户隔离如何实现？

REST 先把请求解析为真实 User，再从 `User.workspace_id` 得到允许集合；非管理员请求其他 Workspace 返回 403。对象级服务继续检查 Offer/Asset/Knowledge/Creation 的归属。重点是 `None` 不能被解释为“查全部”。不足是单用户只绑定一个 Workspace，MCP principal 也未租户化。

### 3. RAG 的真实实现是什么？

当前是“受作用域约束的知识检索 + 上下文增强生成”：KnowledgeItem 保存来源字段，查询用类型和 `ILIKE`，Assistant 对最多 500 条候选做 token/bigram 重叠排名，再把 Offer/Knowledge/Asset/BrandKit 注入 prompt。它不是向量 RAG，也没有完整文档版本与 OCR pipeline。

### 4. 为什么 TaskRun 不直接用 Celery？

数据库队列让任务状态、业务对象、重试和审计在同一事务域里，部署也少一个 broker；`SKIP LOCKED` 支持多 worker 抢占。代价是吞吐与调度能力有限，并且当前 `unique_key` 缺数据库唯一约束，强幂等需要补 partial unique index 或 outbox/idempotency key。

### 5. PublishingJob 为什么有多个 status？

审批、分发和外部执行是不同维度。单一 status 会把“审批通过但草稿失败”和“已发送但指标未回填”揉在一起。正交状态轴更可解释，但需要集中定义合法组合与转移，避免状态爆炸。

### 6. payload snapshot 是版本控制吗？

不是完整版本控制。它保存创建 PublishingJob 时的内容，便于证明“审批/执行针对哪个快照”。项目没有通用 revision number、optimistic lock 或 revision table，所以只能称 job-level snapshot。

### 7. 发布闭环自动化到什么程度？

当前支持审批/草稿执行/证据/重试；草稿后用户手工发送，再声明 `user_confirmed_sent` 并回填累计指标。公开状态轮询、候选归因和自动 metrics 已被禁用。面试时要把“内部编排”与“平台真实完成”分开。

### 8. ROI 学习如何避免冷启动噪声？

保存原始预测和调整后预测；只从已确认发布且 cost 有效的实际指标算 ROI；Offer 总有效样本不足 20 时 multiplier 保持默认。激活后根据预测/实际关系计算校准因子，并裁剪到 0.7—1.5，防止少量极端样本造成失控。

### 9. MCP 的 Tools、Resources、Prompts 有什么区别？

Tool 是可执行读写操作；Resource 是可寻址的只读上下文；Prompt 是可复用任务模板。数量多不是设计质量，关键在可发现性、输入 schema、最小权限、幂等、错误语义和审计。当前项目数量准确，但权限要诚实说明缺口。

### 10. 你做了哪些查询性能设计？

过滤条件在 count/pagination 前应用；查询有 scope/type/status 等索引，Asset tags 用 GIN；上下文候选设置 500 条上限。缺点是 `%ILIKE%` 无 trigram/full-text index，Python 排序也只是 baseline。下一步应以真实数据做 EXPLAIN 和 p95，而不是先宣称优化比例。

### 11. 如何保证敏感信息不返回前端？

DTO 层只返回 `has_key/configured`，URL 去 userinfo/query/fragment，业务日志投影替换 token、Cookie、ID 和内部命令；Nginx access log 不写 query。仍需审计内部 logger 与 JSONB 详情，因为“响应脱敏”不等于“存储和日志都脱敏”。

### 12. 如果重构，你最先补哪三件事？

第一，MCP token 绑定 Workspace、capability 和 principal，并统一注入审计上下文；第二，为 TaskRun active `unique_key` 建数据库唯一约束并补并发测试；第三，把文档 ingestion 做成显式 SourceDocument/DocumentVersion/Chunk/Evidence 模型，再按解析器、OCR、embedding、引用链逐步交付。

Sources: [account_context_service.py:98-270](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/account_context_service.py:98), [task_service.py:227-349](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/task_service.py:227), [strategy_simulation_service.py:138-199](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/strategy_simulation_service.py:138)
<!-- END:AUTOGEN interview-kb_07_interview_qa -->

---

<!-- BEGIN:AUTOGEN interview-kb_07_interview_glossary -->
## 专有名词速查

| 术语 | 面试级解释 | 本项目对应 |
|---|---|---|
| Workspace | 租户/品牌业务数据的顶层作用域 | User、Offer、发布、审计的隔离根 |
| Offer | 被营销的商品、服务或方案及其事实 | facts、audience、selling points、ROI 参数 |
| BrandKit | 可执行的品牌视觉与语气约束 | voice/style/colors/fonts，Offer 优先回退 Workspace |
| StrategyUnit | 可组合、可评分的策略原子 | audience × scenario × objective × channel |
| Creation | 生成内容及结构化结果的持久化对象 | script/article/image/video 等结果与来源 |
| RAG | 先检索证据，再增强模型生成 | 当前是 scope + lexical retrieval，不是向量库 |
| Provenance | 内容从何而来、如何追溯 | source_type/source_ref、file hash、snapshot/refs；版本链不完整 |
| MCP | 让模型发现并调用工具/资源/模板的协议 | 61 Tools、2 Resources、5 Prompts |
| Principal | 已认证调用者的服务端身份 | REST 为 User；MCP 目前只有部署级 token |
| Tenant isolation | 一个租户无法读写另一个租户数据 | REST account context + ownership checks |
| RBAC / ABAC | 角色权限 / 基于属性的授权 | admin 是 RBAC；Workspace/resource ownership 更接近 ABAC |
| Idempotency | 重试同一请求不产生重复副作用 | TaskRun unique key 是意图，但 DB 约束未完成 |
| `SKIP LOCKED` | worker 跳过已被其他事务锁住的任务 | TaskRun 并发抢占 |
| Payload snapshot | 在某个业务时点保存输入快照 | PublishingJob 创建时冻结 Creation payload |
| State machine | 状态及合法转移的模型 | review/dispatch/execution + retry/confirm/metrics |
| GIN index | PostgreSQL 倒排索引，适合 JSONB/数组/全文 | Asset tags JSONB |
| Lexical retrieval | 按字面 token/字符串匹配检索 | ILIKE、字符/token/bigram overlap |
| Raw score | 外部模拟器原始预测 | StrategySimulationReview.raw_score |
| Adjusted score | 用历史真实指标校准后的预测 | multiplier 校准后的 adjusted_score |
| ROI | `(revenue - cost) / cost` | cost 必须为正；revenue 可由 conversions × value 推导 |
| Cold start | 样本不足，模型无法可靠个性化 | 少于 20 个有效样本不激活学习 |
| Soul Agent | 带消费者画像/行为倾向的模拟 agent | Oransim 外部服务；可选 LLM 校准 |
| OpenAPI drift | 运行接口、文档和前端类型不一致 | 以仓库 OpenAPI 与 runtime 对象比较控制 |
| Alembic head | 迁移图当前终点 | 当前单 head `dam2_nullable_compat_channel` |

Sources: [strategy_unit.py:10-30](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/strategy_unit.py:10), [strategy_simulation.py:12-51](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/strategy_simulation.py:12), [i6d7e8f9a0b1_assets_module_v2.py:21-30](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/alembic/versions/i6d7e8f9a0b1_assets_module_v2.py:21)
<!-- END:AUTOGEN interview-kb_07_interview_glossary -->

---

<!-- BEGIN:AUTOGEN interview-kb_07_interview_drill -->
## 语音教练提问协议

把下面规则作为语音模型 system/context 补充：

1. 每轮只问一个主问题，先让候选人回答 60—90 秒。
2. 追问优先检查“机制、失败场景、证据、边界”，例如：“你说隔离，MCP token 绑定在哪？”
3. 候选人若说出资料不支持的能力，立即要求给出文件、表、迁移或测试；无法给出则引导降级表述。
4. 评分维度：事实准确 40%、因果解释 25%、权衡与失败模式 20%、表达结构 15%。
5. 每题反馈格式：`正确点`、`不准确点`、`缺失证据`、`更好的 60 秒答案`、`下一追问`。
6. 必问压力题：MCP 跨租户、OCR/RAG 真实性、TaskRun 幂等竞争、payload snapshot 与版本区别、人工确认与平台回执区别、无压测数据如何回答性能。
7. 不因简历写了某项就默认实现；以 `02-fact-baseline.md` 的 A/B/C/H/N 为准。

建议模拟顺序：项目总览 → 租户权限 → RAG/来源 → MCP → Task/发布 → 数据库/性能 → 仿真 ROI → 部署审计 → 缺口改进。

Sources: [02-fact-baseline.md](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/interview-knowledge-base/02-fact-baseline.md:1), [05-code-evidence-map.md](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/interview-knowledge-base/05-code-evidence-map.md:1)
<!-- END:AUTOGEN interview-kb_07_interview_drill -->

---
