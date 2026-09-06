<!-- PAGE_ID: interview-kb_00_readme -->
<details>
<summary>📚 Relevant source files</summary>

- [仓库协作基线](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/AGENTS.md:1)
- [Content 当前交接基线](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docs/Content/00-AGENT-HANDOVER.md:1)
- [课程目录](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/lessons/0001-project-story-and-architecture.html:1)

</details>

# 技术面试知识库：索引与使用说明

> **Related Pages**: [[项目总览|01-project-overview.md]], [[简历事实基线|02-fact-baseline.md]]

---

<!-- BEGIN:AUTOGEN interview-kb_00_readme_scope -->
## 用途、快照与证据等级

这是一份给语音模型使用的“技术面试官 + 学习教练”知识库。它把简历中的七条项目描述标为 `CV-01` 至 `CV-07`，再与当前工作树的源码、Alembic 迁移、Docker 配置、OpenAPI 和测试建立映射。

快照日期为 **2026-07-22**，Git HEAD 为 `eb3cb2c8f5f38aa474d992c5b8d459203a11ba89`。工作树存在大量未提交修改，因此本文描述的是“当前工作树事实”，不是该提交的纯净内容；发送资料时应连同本目录一起发送，不应只根据 commit 回看。

证据等级：

| 等级 | 含义 |
|---|---|
| A | 当前源码/迁移/配置直接证明，并有测试或静态计数复核 |
| B | 主链路存在，但能力范围、调用方或外部依赖有限 |
| C | 只发现数据结构、入口或局部代码，未发现端到端实现证据 |
| H | 历史代码仍在，但当前产品边界明确禁用或替代 |
| N | 在指定搜索范围内未发现；只能回答“未发现证据”，不能断言绝对不存在 |

资料包结构校验结果为 8/8 pages、24/24 sections、0 errors；绝对路径与起始行审计通过。6 个 Mermaid block 已成功抽取，但本机没有 `mmdc`，因此只完成结构检查，未完成 Mermaid CLI 渲染验证，不能把它们记作“已渲染通过”。

事实优先级：当前代码与迁移 > 当前 OpenAPI/测试 > `00-AGENT-HANDOVER.md` 当前段落 > 课程笔记 > 历史文档。课程用于解释概念，不用于替代实现证据。

Sources: [AGENTS.md:1-22](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/AGENTS.md:1), [00-AGENT-HANDOVER.md:1-30](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/docs/Content/00-AGENT-HANDOVER.md:1), [结构校验 JSON](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/interview-knowledge-base/_reports/structure_validation.json:1)
<!-- END:AUTOGEN interview-kb_00_readme_scope -->

---

<!-- BEGIN:AUTOGEN interview-kb_00_readme_index -->
## 八页索引与语音模型使用法

| 文件 | 回答的问题 |
|---|---|
| `README.md` | 如何读取、证据等级、脱敏规则 |
| `01-project-overview.md` | 项目解决什么问题、有哪些运行单元 |
| `02-fact-baseline.md` | 七条简历表述哪些成立、哪些需降级 |
| `03-architecture-flows.md` | 请求、权限、任务、发布、学习如何流转 |
| `04-data-model-and-sql.md` | 核心表、约束、查询、索引、迁移 |
| `05-code-evidence-map.md` | 绝对路径、行号、作用、对应 CV 句子 |
| `06-metrics-and-validation.md` | 数量、测试、复现命令、可观测性边界 |
| `07-interview-qa-glossary.md` | 高频追问、术语解释、追问协议 |

语音模型应先读 `02`，再根据问题跳转到 `03`—`06`。回答时采用四段式：**结论 → 代码机制 → 可验证证据 → 限制/改进**。若资料只支持 B/C/H/N，禁止升级成“已全面上线”。

Sources: [toc.yaml](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/interview-knowledge-base/toc.yaml:1)
<!-- END:AUTOGEN interview-kb_00_readme_index -->

---

<!-- BEGIN:AUTOGEN interview-kb_00_readme_privacy -->
## 脱敏与禁止推断规则

- 不输出 `.env` 中的值、访问令牌、Cookie、平台账号、真实业务 ID、远程草稿 ID、用户邮箱或实际业务数据。
- 可以解释环境变量名、字段名、状态名和测试中的虚构值，但不能把测试 fixture 当成生产数据。
- “存在表/字段”不等于“所有链路都写入”；“安装 OCR 依赖”不等于“扫描 PDF 已接线”；“保留轮询 handler”不等于“产品启用了公开状态轮询”。
- 数量只引用本包列出的复核命令。延迟、QPS、召回率、成本节省等没有基准测试的数据一律不编造。
- 安全结论必须分 REST 与 MCP：REST 有用户—Workspace 绑定；当前 MCP token 模型没有 Workspace 归属字段。

Sources: [safe_projection.py:16-37](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/app/application/safe_projection.py:16), [test_settings_security_replay.py:23-45](/C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/apps/api/content/tests/test_settings_security_replay.py:23)
<!-- END:AUTOGEN interview-kb_00_readme_privacy -->

---
