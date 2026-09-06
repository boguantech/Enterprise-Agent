<!-- PAGE_ID: interview-kb_04_data -->
<details>
<summary>📚 Relevant source files</summary>

- [Workspace model](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/workspace.py:13)
- [Offer model](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/offer.py:14)
- [Knowledge model](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/knowledge_item.py:10)
- [PublishingJob model](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/publishing_job.py:12)
- [Knowledge repository](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/infrastructure/knowledge_repo.py:69)

</details>

# 数据模型与 SQL

> **Related Pages**: [[架构与关键链路|03-architecture-flows.md]], [[指标与验证手册|06-metrics-and-validation.md]]

---

<!-- BEGIN:AUTOGEN interview-kb_04_data_entities -->
## 核心实体与约束

```mermaid
erDiagram
    WORKSPACE ||--o{ OFFER : owns
    WORKSPACE ||--o{ USER : binds
    WORKSPACE ||--o{ STRATEGY_UNIT : scopes
    OFFER ||--o{ STRATEGY_UNIT : plans
    WORKSPACE ||--o{ CREATION : scopes
    OFFER ||--o{ CREATION : produces
    CREATION ||--o{ PUBLISHING_JOB : snapshots
    PUBLISHING_JOB ||--o{ TASK_RUN : executes
    WORKSPACE ||--o| STRATEGY_LEARNING_WEIGHT : calibrates
```

| 对象 | 关键字段/约束 | 事实边界 |
|---|---|---|
| Workspace | 名称、类型、locale、profile、active/test | 租户根 |
| User | `workspace_id` FK、`is_admin` | 当前为单 Workspace 绑定，不是多成员关系表 |
| Offer | Workspace FK、商品事实、受众/场景/卖点/证明、ROI 参数 | 商品事实和策略配置中心 |
| KnowledgeItem | 多态 `scope_type/scope_id`、type、raw/structured、source、confidence、tags；scope/type/title 唯一 | `scope_id` 无多态 FK，依赖服务校验和清理迁移 |
| Asset | 多态 scope、storage URI、file hash、metadata、text、tags、status、scores | 原文件/媒体证据；scope 同样无 DB FK |
| BrandKit | 多态 scope、voice/style、颜色/字体 | Offer 优先、Workspace 回退 |
| StrategyUnit | Workspace/Offer FK、audience/scenario/objective/channel、score | 策略原子单元 |
| Creation | Workspace/Offer UUID、content/structured、review batch/cover | 当前 ORM 的 workspace/offer 字段未声明 FK |
| PublishingJob | Workspace/Creation/Channel UUID、snapshot、三类状态、remote refs、retry/error | 多数关联未由 FK 强制 |
| TaskRun | type/entity/unique key/status/params/attempt/lock | 通用多态任务指针，无业务对象 FK |
| SimulationReview | raw/adjusted score、请求响应、平台 ROI | 保存预测前后分数 |
| LearningWeight | Workspace/Offer 唯一、样本数、multiplier/delta | 有效样本达到阈值后激活 |

Sources: [offer.py:14-41](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/offer.py:14), [knowledge_item.py:10-29](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/knowledge_item.py:10), [asset.py:14-38](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/asset.py:14), [creation.py:10-47](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/creation.py:10)
<!-- END:AUTOGEN interview-kb_04_data_entities -->

---

<!-- BEGIN:AUTOGEN interview-kb_04_data_queries -->
## 查询、索引与性能边界

知识列表先构造同一组 `scope_type`、`scope_id`、`knowledge_type`、`q` 条件，再分别执行 count 与分页查询；`q` 对 title/content 使用 `%query% ILIKE`。测试证明 9 条命中会被正确分成 8+1，而不是先分页再过滤。

等价 SQL 形态：

```sql
SELECT count(*)
FROM knowledge_items
WHERE scope_type = :scope_type
  AND scope_id = :scope_id
  AND knowledge_type = ANY(:types)
  AND (title ILIKE :pattern OR content_raw ILIKE :pattern);

SELECT *
FROM knowledge_items
WHERE /* same predicates */
ORDER BY created_at DESC
OFFSET :offset LIMIT :limit;
```

性能结论必须克制：

- Asset `tags_json` 有 PostgreSQL GIN index，可加速 JSONB containment。
- 未发现 `pg_trgm`、`tsvector` 或 pgvector 迁移；前导 `%` 的 `ILIKE` 通常不能使用普通 B-tree。
- Assistant search 先取最近 500 条，再在 Python 中用中文字符、英文 token 和 bigram 做重叠打分；不是向量召回。
- `ContextService` 每个 workspace/offer scope 各取最多 500 条知识和素材，避免无界加载，但可能截断长尾证据。
- 未执行生产数据 `EXPLAIN ANALYZE` 或压测，因此本包不提供 p95、QPS、召回率。

Sources: [knowledge_repo.py:69-103](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/infrastructure/knowledge_repo.py:69), [assistant_tool_registry.py:130-180](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/assistant_tool_registry.py:130), [assistant_tool_registry.py:246-266](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/assistant_tool_registry.py:246), [i6d7e8f9a0b1_assets_module_v2.py:21-30](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/alembic/versions/i6d7e8f9a0b1_assets_module_v2.py:21)
<!-- END:AUTOGEN interview-kb_04_data_queries -->

---

<!-- BEGIN:AUTOGEN interview-kb_04_data_migrations -->
## 迁移、版本与一致性

Alembic 使用 SQLAlchemy `Base.metadata` 和异步 engine；API lifespan 在数据库连通后运行 `alembic upgrade head`，失败则阻止启动。2026-07-22 的 `python -m alembic heads` 输出单一 head：`dam2_nullable_compat_channel`。

关键迁移事实：

- Asset v2 增加文本/标题、GIN tags index、processing jobs 和 metrics。
- Knowledge unique-title 迁移先去重，再建立 `(scope_type, scope_id, knowledge_type, title)` 唯一约束。
- Publish v1.6.4 创建 TaskRun，给发布任务添加状态、快照和远程引用索引。
- Strategy simulation 迁移创建 review/learning tables。
- orphan cleanup 迁移删除多态 Offer scope 的孤儿记录，反向证明多态关联需要应用层维护。

一致性缺口：TaskRun 的 `unique_key` 在模型和迁移中不是 unique/index。应用层先查再插，并捕获 `IntegrityError`，但数据库没有对应唯一约束时，跨 worker 竞争仍可能重复入队。改进可用 partial unique index，例如仅限制 active status 的 `unique_key`，并以数据库冲突作为幂等判定。

“版本”要区分三件事：Alembic schema revision、PublishingJob payload snapshot、业务实体 optimistic version。当前前两者存在，第三者未发现。

Sources: [alembic/env.py:21-62](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/alembic/env.py:21), [main.py:80-95](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:80), [i2x3y4z5a6b7_publish_domain_v164.py:19-41](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/alembic/versions/i2x3y4z5a6b7_publish_domain_v164.py:19), [v9k0l1m2n3o4_cleanup_offer_orphans.py:1-60](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/alembic/versions/v9k0l1m2n3o4_cleanup_offer_orphans.py:1)
<!-- END:AUTOGEN interview-kb_04_data_migrations -->

---
