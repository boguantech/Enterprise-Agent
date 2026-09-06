<!-- PAGE_ID: interview-kb_05_evidence -->
<details>
<summary>📚 Relevant source files</summary>

- [Content 源码根目录](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:1)
- [迁移目录](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/alembic/versions/i2x3y4z5a6b7_publish_domain_v164.py:1)
- [测试目录](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_knowledge_server_filter_pagination.py:1)

</details>

# 关键代码证据映射

> **Related Pages**: [[简历事实基线|02-fact-baseline.md]], [[指标与验证手册|06-metrics-and-validation.md]]

---

<!-- BEGIN:AUTOGEN interview-kb_05_evidence_resume -->
## 简历句子到代码证据

下表 Markdown 链接目标均为当前机器完整绝对路径；为压缩可视列，`...` 统一代表绝对根 `C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\apps\api\content\app`，迁移、Docker、测试和外部 Oransim 行直接在链接目标中给出各自绝对路径。`作用`只描述代码能证明什么，不扩大为产品承诺。

| CV | 绝对路径与行号 | 作用 | 判定 |
|---|---|---|---:|
| CV-01 | [`C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\apps\api\content\app\api\router.py:1-75`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/api/router.py:1) | 聚合 Workspace、Offer、Knowledge、Asset、BrandKit、Creation、Publish、Simulation 等 REST 域 | A |
| CV-01 | [`...\application\context_service.py:22-162`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/context_service.py:22) | 复用 repositories 聚合商品、知识、素材、品牌和记忆上下文 | A |
| CV-01 | [`...\docker\content\docker-compose.yml:6-271`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docker/content/docker-compose.yml:6) | PostgreSQL、API、worker、browser、Oransim、Next、Nginx 运行单元 | A |
| CV-02 | [`...\models\knowledge_item.py:10-29`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/knowledge_item.py:10) | 保存 scope、知识类型、正文、结构化内容、source type/ref、confidence、tags | B |
| CV-02 | [`...\application\asset_service.py:48-69`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/asset_service.py:48) | 上传时保存原文件并计算 SHA-256 | B |
| CV-02 | [`...\adapters\asset_parser.py:39-173`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/adapters/asset_parser.py:39) | 当前解析仅覆盖图片元数据、视频/音频信息与切片；构成对“多格式 OCR”的反证边界 | C |
| CV-03 | [`...\mcp_server.py:195-222`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/mcp_server.py:195) | Pydantic/JSON 序列化与 Offer 兼容展开 | A |
| CV-03 | [`...\mcp_server.py:228-271`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/mcp_server.py:228) | 包装所有工具并记录参数摘要、耗时、total 和异常 | A |
| CV-03 | [`...\mcp_server.py:3039-3159`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/mcp_server.py:3039) | 2 Resources 与 5 Prompts 定义；61 Tools 由静态计数验证 | A |
| CV-04 | [`...\application\account_context_service.py:76-270`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/account_context_service.py:76) | REST Workspace 可访问集合、请求 scope 和资源归属校验 | A |
| CV-04 | [`...\api\offers.py:43-59`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/api/offers.py:43) | 创建 Offer 时用认证上下文覆盖 workspace，而非信任 body | A |
| CV-04 | [`...\models\mcp_token.py:9-16`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/mcp_token.py:9) | token 无 workspace/subject/scope 字段，证明 MCP 租户授权缺口 | C |
| CV-05 | [`...\application\context_service.py:49-102`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/context_service.py:49) | BrandKit/Memory 按生成层注入上下文 | B |
| CV-05 | [`...\mcp_server.py:1396-1720`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/mcp_server.py:1396) | App workflow 对策略、创作和素材工具进行编排 | B |
| CV-05 | [`...\models\creation.py:10-47`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/creation.py:10) | 保存内容、结构化结果、来源、标签、封面与 review batch | A |
| CV-06 | [`...\models\publishing_job.py:12-42`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/publishing_job.py:12) | 快照、审批/分发/执行状态、retry、remote refs、error、Feishu instance | A |
| CV-06 | [`...\application\task_service.py:203-349`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/task_service.py:203) | 陈旧任务恢复、`SKIP LOCKED` 抢占、重试/失败 | A |
| CV-06 | [`...\application\publishing_service.py:243-315`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/publishing_service.py:243) | 校验 Creation/Channel scope、生成 payload snapshot、飞书或任务入队 | A |
| CV-06 | [`...\application\platform_automation.py:1-10`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/platform_automation.py:1) | 公开验证和自动 metrics 当前返回 410，证明相关简历表述属于历史/禁用边界 | H |
| CV-07 | [`...\application\prediction_service.py:64-223`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/prediction_service.py:64) | 构建 Oransim payload、HTTP 调用、归一化 ROI/CTR/CVR/成本收益输出 | A/B |
| CV-07 | [`...\application\strategy_simulation_service.py:29-199`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/strategy_simulation_service.py:29) | 保存 raw/adjusted score；有效样本达到 20 后进行 clipped 校准 | A |
| CV-07 | [`...\application\publishing_service.py:468-516`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/publishing_service.py:468) | 已确认发送后写 cost/revenue/conversions 并刷新学习 | A |
| CV-07 | [`C:\Users\24965\Desktop\oransim\backend\oransim\agents\calibration.py:1-139`](/C:/Users/24965/Desktop/oransim/backend/oransim/agents/calibration.py:1) | 外部 Oransim 的 Soul 校准与统计 agent 融合算法 | B |

Sources: 上表所列源码。
<!-- END:AUTOGEN interview-kb_05_evidence_resume -->

---

<!-- BEGIN:AUTOGEN interview-kb_05_evidence_domains -->
## 八类面试主题证据

| 主题 | 绝对路径与行号 | 面试中可证明的点 |
|---|---|---|
| 架构 | [`...\app\main.py:693-750,816-866`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:693) | REST router、静态资源、MCP SSE 入口隔离 |
| 数据模型 | [`...\models\offer.py:14-41`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/offer.py:14) | Workspace FK、商品事实 JSON 与 ROI 策略参数 |
| 权限租户 | [`...\api\assistant.py:30-66`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/api/assistant.py:30) | Assistant 的 workspace/thread 归属校验 |
| 审批版本 | [`...\models\publishing_job.py:20-42`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/publishing_job.py:20) | payload snapshot 是 job 级内容证据；无通用 version 字段 |
| 查询性能 | [`...\tests\test_knowledge_server_filter_pagination.py:21-90`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_knowledge_server_filter_pagination.py:21) | filter/count 在 pagination 前生效 |
| MCP 安全 | [`...\app\main.py:777-813`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:777) | Bearer hash 验证与 last-used 更新 |
| 迁移部署 | [`...\app\main.py:80-95`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/main.py:80) | API 启动执行 Alembic，迁移失败阻止启动 |
| 审计指标 | [`...\application\quota_service.py:49-173`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/quota_service.py:49) | UsageEvent 汇总配额；创建/完成使用事件；截断审计摘要 |
| 审计指标 | [`...\tests\test_settings_security_replay.py:23-45`](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_settings_security_replay.py:23) | 日志投影移除 secret、cookie、Workspace/User ID 与退休命令 |

部署配置还需注意两个漂移：默认 `nginx.dev.conf` 把 `/` 转 Next、`/api/v1` 转 API，但没有显式 `/mcp` location；`nginx.prod.conf` 的 upstream 名为 `app`，而 Compose 服务名为 `api`。前者意味着默认开发入口的 MCP 可能需直连 API 端口，后者是未使用配置的潜在陈旧项，不能描述成已验证生产配置。

Sources: [nginx.dev.conf:9-58](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docker/content/nginx.dev.conf:9), [nginx.prod.conf:9-45](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docker/content/nginx.prod.conf:9), [docker-compose.yml:245-271](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docker/content/docker-compose.yml:245)
<!-- END:AUTOGEN interview-kb_05_evidence_domains -->

---

<!-- BEGIN:AUTOGEN interview-kb_05_evidence_negative -->
## 反证与缺口证据

“未发现”是对本次检索范围的陈述，不等同于数学证明：

| 主张 | 检索/代码证据 | 结论 |
|---|---|---|
| 扫描 PDF OCR 已接线 | parser 只出现 image metadata、ffprobe 和 media slicing；AssetService 注释把 PDF 首图 thumbnail 置为 future | 未发现端到端 OCR |
| 向量 RAG | 迁移未出现 `pgvector/vector/embedding`；检索为 ILIKE + Python overlap score | 当前是词法基线 |
| MCP Workspace RBAC | MCPToken 只有 label/hash/last_used_at；工具参数自行传 ID | 未形成 caller-bound tenant boundary |
| 全自动发布闭环 | disabled task set 包含 confirm/poll/metrics；platform automation 返回 410 | 当前不是公域自动直发/回传 |
| 通用审批版本控制 | PublishingJob 有 snapshot，无 `version/revision/lock_version` | 只有 job 快照语义 |
| TaskRun 强幂等 | model/migration 的 `unique_key` 非 unique | 只有应用层 best-effort 去重 |
| 全域持久审计 | Usage/Audit 写入调用集中在 image/video/TTS 等生成接口；MCP 使用 logger | 审计存在但覆盖不完整 |

另外，`publishing_service.py:599-602` 读取 `asset.workspace_id`，而 `Asset` 模型只有多态 scope 字段；这是当前工作树的可疑不一致，证据素材路径可能触发属性错误。面试中不要把该分支说成经过完整验收。

Sources: [asset_parser.py:39-173](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/adapters/asset_parser.py:39), [asset_service.py:275-279](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/asset_service.py:275), [publishing_service.py:599-602](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/publishing_service.py:599), [asset.py:14-38](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/asset.py:14)
<!-- END:AUTOGEN interview-kb_05_evidence_negative -->

---
