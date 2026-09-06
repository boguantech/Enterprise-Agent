<!-- PAGE_ID: interview-kb_02_baseline -->
<details>
<summary>📚 Relevant source files</summary>

- [MCP server](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/mcp_server.py:1)
- [租户上下文服务](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/account_context_service.py:1)
- [素材解析器](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/adapters/asset_parser.py:1)
- [发布自动化边界](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/platform_automation.py:1)

</details>

# 简历表述—项目事实基线

> **Related Pages**: [[关键代码证据映射|05-code-evidence-map.md]], [[面试问答与术语表|07-interview-qa-glossary.md]]

---

<!-- BEGIN:AUTOGEN interview-kb_02_baseline_resume-map -->
## CV-01 至 CV-07 判定

| ID | 简历主张摘要 | 等级 | 可证实部分 | 必须收窄的部分 |
|---|---|---:|---|---|
| CV-01 | 统一领域对象，MCP/REST/UI 复用 | A/B | 核心 ORM、路由、上下文服务、MCP 工具、Next 前端与 Compose 均存在 | Creation/PublishingJob 等部分 UUID 没有数据库 FK；“统一”主要是共享数据库与服务，不是所有入口同等授权 |
| CV-02 | 多格式文档/OCR 自动转 RAG，带来源版本与证据 | C | 原文件可保存、SHA-256、`source_type/source_ref`、知识/素材检索存在 | 当前 parser 只做图片元数据和视频/音频切片；未发现 Word/Excel/PPT/网页正文/扫描 PDF OCR 的端到端抽取和显式版本链 |
| CV-03 | 61 Tools、2 Resources、5 Prompts，统一序列化/异常/日志 | A/B | 数量静态计数准确；工具包装器记录参数摘要、耗时、total、异常；资源和 prompts 可定位 | 工具日志是 logger，不是 MCP 专用持久化审计表；“结构化异常”应说统一包装与日志，不能说所有工具都有标准错误 DTO |
| CV-04 | 服务端租户/权限阻止跨品牌访问写入 | A（REST）/C（MCP） | REST 有真实用户—Workspace 绑定、作用域和资源归属校验 | MCP token 只有 hash/label/last_used_at，无 Workspace 绑定；直接 MCP 工具可接收调用者给定 ID，不能声称完整 caller 级租户隔离 |
| CV-05 | 策略—选题—脚本—素材—多模态—归档编排 | B | 路由、应用服务、TaskRun 与 Creation/Asset 结果对象覆盖主流程；上下文含 Offer/Knowledge/Asset/BrandKit/Memory | 不是单一通用工作流引擎；事实/品牌一致性主要靠上下文与 prompt/应用规则，未发现统一的生成后事实校验器 |
| CV-06 | PublishingJob/TaskRun、飞书、多平台草稿、轮询重试证据 | B/H | 状态轴、payload snapshot、remote refs、错误/重试、飞书、草稿执行和 TaskRun 可证实 | 当前公开轮询、候选归因和自动 metrics handler 被禁用；产品闭环是草稿后人工发送、人工确认和人工累计指标 |
| CV-07 | 统计/规则 + Soul Agent 预测，真实 ROI 回流校准 | A/B | Content 调 Oransim；保存 raw/adjusted score；真实 cost/revenue/conversions 计算 ROI；20 样本后校准 | Oransim 是外部服务；默认 Compose 使用 mock LLM；学习只吸收满足条件的已确认发布指标，不是每次生成都自动更新策略 |

Sources: [mcp_server.py:228-271](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/mcp_server.py:228), [mcp_token.py:9-16](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/mcp_token.py:9), [asset_parser.py:39-173](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/adapters/asset_parser.py:39), [platform_automation.py:1-10](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/platform_automation.py:1)
<!-- END:AUTOGEN interview-kb_02_baseline_resume-map -->

---

<!-- BEGIN:AUTOGEN interview-kb_02_baseline_safe-wording -->
## 建议替换表述

最需要改写的是 CV-02、CV-04、CV-06：

- **CV-02 安全版**：建立 Workspace/Offer 作用域的知识与素材基座，保存原文件哈希、存储引用和知识来源字段；支持按作用域、知识类型及标题/正文关键词检索。当前自动解析重点覆盖图片与音视频，文档 OCR/Office 抽取仍是扩展项。
- **CV-04 安全版**：REST 侧把 Workspace 选择、Offer/Asset/Knowledge/Creation 等归属校验下沉到服务端，避免只靠 Prompt；MCP 已有 Bearer token 和传输 Host/Origin 限制，但 token 的租户绑定仍需补强。
- **CV-06 安全版**：用 PublishingJob 与 TaskRun 承载审批、草稿执行、远程引用、失败重试和证据；当前产品采用“平台草稿—人工发送—人工确认—人工累计指标回填”，公开轮询与自动指标抓取保留历史代码但未启用。

CV-03 建议把“统一结构化异常”改为“统一序列化、调用日志与异常记录”；CV-07 把“闭环”改成“可运行的半自动闭环”，能经得住追问。

Sources: [knowledge_item.py:10-29](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/models/knowledge_item.py:10), [account_context_service.py:98-270](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/account_context_service.py:98), [publishing_service.py:430-516](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/publishing_service.py:430)
<!-- END:AUTOGEN interview-kb_02_baseline_safe-wording -->

---

<!-- BEGIN:AUTOGEN interview-kb_02_baseline_gaps -->
## 高风险追问缺口

| 追问 | 诚实答案 |
|---|---|
| RAG 用的什么向量库和 embedding？ | 当前主证据是 PostgreSQL `ILIKE` + Python token/bigram 排序；未发现 pgvector/embedding 检索，应称词法 RAG 基线 |
| 如何保证 MCP 不跨租户？ | 目前不能完整保证 caller 级租户隔离；token 未绑定 Workspace。可说明 REST 已完成、MCP 是待补的 capability scope/RBAC |
| 文档版本怎么做？ | Knowledge 有来源字段、Asset 有 hash；未发现 DocumentVersion/Revision 实体。发布有 job payload snapshot，但不是通用文档版本模型 |
| 发布是不是自动直发？ | 当前不是。支持有限平台的草稿执行，之后由用户发送并确认；公开轮询/自动指标已禁用 |
| 你们的性能数据是多少？ | 没有可信压测数据时不报 QPS/延迟。可谈查询结构、索引现状、500 条候选上限和下一步 EXPLAIN/压测方案 |
| 审计是否覆盖所有操作？ | 有 UsageEvent、ContentAuditRecord、MCP logger 和发布 JSON 审计，但持久化审计主要覆盖生成类和发布类局部路径，不是全域统一审计 |

Sources: [knowledge_repo.py:69-103](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/infrastructure/knowledge_repo.py:69), [assistant_tool_registry.py:130-180](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/assistant_tool_registry.py:130), [context_service.py:104-162](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/context_service.py:104)
<!-- END:AUTOGEN interview-kb_02_baseline_gaps -->

---
