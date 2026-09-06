## ADDED Requirements

### Requirement: memory_entries 是唯一长期记忆事实

系统 SHALL 演进现有 `memory_entries` 以承载 Assistant 与内容生成的长期稳定规则/偏好，并 SHALL 退役 `assistant_memories`；不得新建第三张长期记忆表。

#### Scenario: Assistant 与生成器读取记忆
- **WHEN** Assistant、脚本、图文、选题或图片生成需要适用记忆
- **THEN** 所有调用方 SHALL 从同一 Memory service 与 `memory_entries` 读取，MUST NOT 分别读取 Assistant 专用表和生成专用表

### Requirement: 记忆只保存稳定规则与偏好

长期记忆 SHALL 只接受跨会话复用的 rule、preference 或 prohibition；企业事实、商品事实、FAQ 证据和一次性任务内容 MUST 继续来自 Workspace、Offer、Knowledge、BrandKit、Creation 或用户当前消息。

#### Scenario: 用户陈述商品事实
- **WHEN** 用户只是在本轮提供价格、库存、功能或 FAQ 事实且未要求形成稳定规则
- **THEN** PI SHALL 使用该信息完成当前任务，但 MUST NOT 创建长期记忆候选

#### Scenario: 用户明确要求记住偏好
- **WHEN** 用户明确表达“以后所有脚本不要使用夸张承诺”等跨会话稳定规则
- **THEN** PI MAY 调用 `propose_memory_candidate` 创建候选，并 SHALL 记录 Workspace/Offer scope、适用用途和来源消息

### Requirement: 候选由 PI 显式提议且接受后生效

系统 SHALL 删除每轮回答后的独立记忆抽取链；只有 PI 显式调用候选工具才创建 candidate。candidate 与 rejected MUST NOT 注入 Assistant 或内容生成 prompt，只有 accepted 且 active 的记忆 SHALL 生效。

#### Scenario: 普通对话完成
- **WHEN** 一个 turn 没有出现稳定规则或用户记忆意图
- **THEN** 系统 SHALL 完成回答且不运行第二次候选抽取模型调用、不新增 Memory 行

#### Scenario: 管理员接受候选
- **WHEN** 管理员在现有记忆整理面板接受 candidate
- **THEN** 该行 SHALL 变为 accepted/active，并从下一次适用 Assistant 或生成调用开始生效

#### Scenario: 管理员拒绝候选
- **WHEN** 管理员拒绝 candidate
- **THEN** 该行 SHALL 变为 rejected/inactive，并 MUST NOT 参与运行时注入

### Requirement: 记忆按 Workspace Offer 和用途确定性生效

每条记忆 SHALL 绑定 `scope_type=workspace|offer`、对应 scope_id 和受控用途 `all|assistant|topic|article|script|image`。运行时 SHALL 确定性加载所有适用 accepted/active 记忆；首期 MUST NOT 使用向量相似度决定关键规则是否被召回。

#### Scenario: Offer 生成脚本
- **WHEN** 为一个 Offer 生成脚本
- **THEN** Memory service SHALL 返回该 Offer 的 script/all 记忆及所属 Workspace 的 script/all 记忆，并 SHALL 保持明确、稳定的顺序

#### Scenario: Workspace 级 Assistant 对话
- **WHEN** Assistant 线程没有聚焦 Offer
- **THEN** 运行时 SHALL 只注入 Workspace 的 assistant/all accepted/active 记忆，MUST NOT 混入其他 Workspace 或任意 Offer 记忆

### Requirement: 候选必须判重并阻止未声明冲突

Memory service SHALL 先执行规范化精确判重，再使用现有模型网关对候选与适用 accepted 规则进行 duplicate/conflict/distinct 分类。重复候选 SHALL 指向现有记忆而不新增行；冲突候选在未声明 override 目标前 MUST NOT 被接受。

#### Scenario: 语义重复候选
- **WHEN** PI 提议的内容与适用 accepted 或 candidate 记忆语义等价但措辞不同
- **THEN** 系统 SHALL 返回已有记忆及 duplicate 结果，并 MUST NOT 创建新的重复行

#### Scenario: Offer 规则覆盖 Workspace 规则
- **WHEN** Offer candidate 与 Workspace accepted 规则冲突且管理员选择明确 override 目标
- **THEN** 系统 SHALL 保存 override 关系并允许接受；运行时 SHALL 让 Offer 规则覆盖该目标 Workspace 规则，同时保留其他不冲突规则

#### Scenario: 冲突没有 override 目标
- **WHEN** 管理员尝试接受 conflict 状态候选但未指定被覆盖记忆
- **THEN** API SHALL 返回稳定业务冲突并保持 candidate 未生效

### Requirement: 管理员可直接编辑停用和删除记忆

首期只有 Content 管理角色 `super_admin`、`workspace_admin` SHALL 能创建、接受、拒绝、编辑、停用或删除 Memory；`content_user`、未开通或跨 Workspace 账号 SHALL 被拒绝。candidate 和 accepted SHALL 允许原地编辑；accepted 保存后 SHALL 立即影响后续读取，不建立不可变版本或 replacement candidate 链。实现 SHALL 复用 `content_access_enabled()`、`can_manage_content_accounts()` 与现有 account-context 校验，不新增 `assistant.use` 或第二套 RBAC。

#### Scenario: 编辑已接受记忆
- **WHEN** 管理员在现有记忆面板修改 accepted 内容并保存
- **THEN** 系统 SHALL 更新同一 Memory 行与 updated_at，下一次适用调用 SHALL 使用新内容

#### Scenario: 普通用户修改记忆
- **WHEN** 非管理员直接调用记忆创建、审批、编辑、停用或删除 API/MCP 工具
- **THEN** 系统 SHALL 返回 403 且不改变 Memory 状态

### Requirement: 旧记忆通过显式 CLI 清空

系统 SHALL 提供一次性 CLI，在明确目标环境执行时仅删除标记为 legacy 的旧 `assistant_memories` 与旧 `memory_entries` 数据且不归档；accepted/candidate/rejected `memory_entries` MUST 保留。schema migration 与应用启动 MUST NOT 隐式执行该数据清理。

#### Scenario: 执行一次性清理
- **WHEN** 操作者在确认环境后执行清理命令
- **THEN** 命令 SHALL 删除两套旧记忆数据、输出脱敏计数，并允许通过数据库/API 复读为零；命令 MUST NOT 删除 Workspace、Offer、Knowledge、Creation 或其他业务数据

#### Scenario: 清理计数与授权快照不一致
- **WHEN** 操作者没有显式声明 `assistant_memories=12` 与 `memory_entries.status=legacy=1`，或目标数据库的实际计数不等于该授权快照
- **THEN** CLI SHALL 在任何 DELETE 前以非零退出，输出仅含脱敏计数差异；它 MUST NOT 删除 `assistant_memories`、任意 `memory_entries`、无 scope token 或非目标业务对象

## 2026-08-30 当前验收门禁

本 change 的 `ASSIST-CLEANUP-17` 真实验证必须绑定当前 revision、目标 Compose/PostgreSQL identity、同一维护窗口的 12+1 来源快照和一次性删除授权。当前 `assistant_memories` 缺失、`memory_entries=0` 或 `mcp_tokens=0` 仅表示现状，不得推导历史 cleanup、token 重签或 contract migration 已完成。

- 正向测试入口使用显式 `postgresql+asyncpg://` 或默认 `sqlite+aiosqlite:///:memory:`；显式 `postgresql+psycopg2://` 只作为独立 AsyncEngine negative evidence。
- `implemented`、`tested`、`verified`、`blocked` 独立记录；任一层缺少目标环境、授权、前后精确计数、迁移 revision、token 生命周期或 Cookie/API/DB/SSE/trace 证据时，11.8/12.1 必须保持 `[ ]`。
- 只有在所有前置同时成立时，才允许 `expand -> explicit cleanup/backfill -> scoped token re-sign -> contract`；失配预检必须在任何 DELETE 前退出且零副作用。

### Requirement: Assistant cleanup and action terminals require current evidence

Assistant closure SHALL require an authorized one-time cleanup, scoped MCP token re-signing, expand/backfill/contract migration evidence and persisted confirm/cancel/provider-failure terminal evidence. A zero row count without the authorized cleanup record SHALL not prove completion.

#### Scenario: Authorized cleanup is replayed
- **WHEN** the operator confirms the target environment and runs the cleanup CLI
- **THEN** exactly the declared 13 legacy records are counted and removed, non-target business tables remain unchanged, and pre/post counts plus command identity are recorded without secrets.

#### Scenario: Action is cancelled or provider-failed
- **WHEN** an Assistant action is cancelled, double-submitted, or fails at Provider resolution
- **THEN** cancellation produces zero business side effects, duplicate confirmation is idempotent, and the persisted action/message reaches a stable failed or cancelled terminal state.
