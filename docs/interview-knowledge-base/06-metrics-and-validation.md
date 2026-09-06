<!-- PAGE_ID: interview-kb_06_metrics -->
<details>
<summary>📚 Relevant source files</summary>

- [OpenAPI 快照](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docs/Content/api-contracts/openapi-schema.json:1)
- [知识分页测试](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_knowledge_server_filter_pagination.py:21)
- [ROI 测试](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_strategy_simulation_roi_v2.py:34)
- [审计/配额服务](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/quota_service.py:49)

</details>

# 指标与验证手册

> **Related Pages**: [[数据模型与 SQL|04-data-model-and-sql.md]], [[面试问答与术语表|07-interview-qa-glossary.md]]

---

<!-- BEGIN:AUTOGEN interview-kb_06_metrics_verified -->
## 已验证静态指标

2026-07-22 在当前工作树实际复核：

| 指标 | 结果 | 验证方式 |
|---|---:|---|
| MCP Tools | 61 | 统计 `@mcp.tool()` |
| MCP Resources | 2 | 统计 `@mcp.resource(` |
| MCP Prompts | 5 | 统计 `@mcp.prompt()` |
| OpenAPI paths | 218 | 解析仓库 JSON 的 `paths` 对象 |
| OpenAPI schemas | 276 | 解析 `components.schemas` |
| OpenAPI info.version | 1.6.4 | 解析 `info.version` |
| Alembic heads | 1 | `python -m alembic heads`，head 为 `dam2_nullable_compat_channel` |
| 本包定向测试 A | 7 passed | 知识过滤分页、日志脱敏、Nginx safe log |
| 本包定向测试 B | 6 passed | ROI 预测/回填/冷启动、禁用自动化、草稿停止边界 |

测试 B 首次在默认环境收集失败：SQLAlchemy async engine 加载了同步 `psycopg2`。显式使用 `postgresql+asyncpg` DSN 后通过。这与交接文档要求“默认环境、显式 SQLite、PostgreSQL integration 分账”一致，也说明不能只报一个脱离驱动/数据库类型的总测试数。

交接文档还记录了更大的验收矩阵，但本次没有全量复跑；语音模型应称“仓库交接记录为……”，不能称“本次验证为……”。

Sources: [00-AGENT-HANDOVER.md:1-30](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docs/Content/00-AGENT-HANDOVER.md:1), [openapi-schema.json:1](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docs/Content/api-contracts/openapi-schema.json:1), [test_knowledge_server_filter_pagination.py:21-103](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_knowledge_server_filter_pagination.py:21)
<!-- END:AUTOGEN interview-kb_06_metrics_verified -->

---

<!-- BEGIN:AUTOGEN interview-kb_06_metrics_commands -->
## 可复现验证命令

从仓库根运行；DSN 使用占位符，禁止把真实凭证放入资料包或终端截图。

```powershell
rg -c '@mcp\.tool\(\)' apps/api/content/app/mcp_server.py
rg -c '@mcp\.resource\(' apps/api/content/app/mcp_server.py
rg -c '@mcp\.prompt\(' apps/api/content/app/mcp_server.py

@'
import json
from pathlib import Path
d = json.loads(Path('docs/Content/api-contracts/openapi-schema.json').read_text('utf-8'))
print(len(d['paths']), len(d['components']['schemas']), d['info']['version'])
'@ | python -

Push-Location apps/api/content
python -m alembic heads
Pop-Location

rg -n 'pgvector|embedding|tsvector|pg_trgm' apps/api/content/app apps/api/content/alembic
rg -n 'version|revision|lock_version' apps/api/content/app/models
rg -n 'unique_key' apps/api/content/app/models/task_run.py apps/api/content/alembic/versions
```

性能验证建议而非现有结果：准备去标识化的不同规模数据集，分别对知识 list/search、上下文聚合和 MCP 工具运行 `EXPLAIN (ANALYZE, BUFFERS)`，记录 p50/p95、扫描行数、buffer hit、返回总量与 500 条截断比例；再比较 trigram/full-text/vector 方案。没有这些数据前，不把“性能优化”量化成百分比。

发布闭环验证应断言：scope 不匹配返回 403；草稿成功必须有稳定 remote/evidence；草稿后不会自动 poll/metrics；`user_confirmed_sent` 之后才允许写指标；相同时间点的累计快照被拒绝；有效 ROI 样本达到 20 才激活学习。

Sources: [test_phase_g_draft_first_executors.py:773-857](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_phase_g_draft_first_executors.py:773), [test_strategy_simulation_roi_v2.py:375-470](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_strategy_simulation_roi_v2.py:375)
<!-- END:AUTOGEN interview-kb_06_metrics_commands -->

---

<!-- BEGIN:AUTOGEN interview-kb_06_metrics_observability -->
## 审计与可观测性边界

当前存在四类证据：

| 机制 | 持久化 | 覆盖面 | 敏感信息处理 |
|---|---:|---|---|
| `UsageEvent` | 是 | image/video/TTS 等生成调用，含 provider/model/units/status/error/object | 字段可含 detail/error，写入方应避免秘密；当前不是所有 API 都写 |
| `ContentAuditRecord` | 是 | 生成内容的 request/output summary、moderation、operator notes；发布合规查询 | summary 截断 600 字，但截断不等于语义脱敏 |
| MCP `mcp.audit` logger | 否，取决于日志后端 | 所有注册工具的非空参数摘要、耗时、total、exception | wrapper 可能记录业务 ID；不是租户审计表 |
| PublishingJob/TaskRun JSON | 是 | payload snapshot、remote refs、last error、metrics history、actor audit | ordinary DTO 有 safe projection，但内部 JSON 仍应按敏感数据治理 |

安全日志方面，Uvicorn 安装 query token 过滤器；Nginx `content_safe` 使用 `$uri` 而非包含 query string 的 `$request_uri`；测试验证所有 access_log 都使用 safe format 或关闭。设置与发布 DTO 通过 safe projection 移除 token、Cookie、Workspace/User ID、内部命令和 query secret。

需指出的缺口：`account_context_service.py:43-65` 的 info log 记录 raw UID、workspace 和 cookie names；这不等于泄露密钥，但与更严格的“业务 ID 不进普通日志”原则存在张力。MCP 参数日志也应引入字段 allowlist/hash，并把 principal/workspace/capability/result 写入统一不可变审计表。

Sources: [quota_service.py:21-25](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/quota_service.py:21), [quota_service.py:88-173](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/quota_service.py:88), [access_log_security.py:7-28](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/libs/access_log_security.py:7), [nginx.dev.conf:1-20](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docker/content/nginx.dev.conf:1)
<!-- END:AUTOGEN interview-kb_06_metrics_observability -->

---
