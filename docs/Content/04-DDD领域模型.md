# Content域 — DDD领域模型（基于 openlucid 源码分析）

> 2026-08-06 口径增补：本文早期 `WorkspaceMembership.content_role` 表格及“通过 content_role=admin 获得 Content 域访问”的描述属于历史设计草案；当前阶段以 Content 本地 User/Workspace 作用域、`super_admin|workspace_admin|content_user` 三类固定角色、`content_enabled` 门禁与 `require_global_admin_user` 为准，`normal_user` 不开放 Content 域。DAM `dam_role` 只由 DAM 权威校验，遗留 `content_role` 不得隐式授予 Content 权限。系统设置与 Workspace 模型设置的最新分层、超级管理员切换作用域和用户管理边界以 22/23 号合同及 `implement-content-side-dam-integration` 第 11 组为准。

> 版本: v0.1 | 状态: 草稿 | 日期: 2026-05-26
>
> 本文档基于对 `C:\Users\24965\Desktop\openlucid` 项目源码的完整阅读分析，
> 结合重构架构决策，描述Content域在统一内容中台中的领域模型。
>
> 核心原则：**最大程度复用，最小程度重构**

---

## 1. 限界上下文 (Bounded Context)

```
┌────────────────────────────────────────────────────────────────────┐
│                        Content上下文                                 │
│                        (内容生产与分发域)                             │
│                                                                      │
│  ┌─────────────┐ ┌──────────────┐ ┌──────────────────┐              │
│  │ 品牌/产品管理 │ │  知识库      │ │  内容策略        │              │
│  │ (Brand/Offer)│ │ (Knowledge)  │ │ (StrategyUnit)   │              │
│  └─────────────┘ └──────────────┘ └──────────────────┘              │
│                                                                      │
│  ┌─────────────┐ ┌──────────────┐ ┌──────────────────┐              │
│  │ 内容创作生成 │ │ 品牌套件     │ │  发布分发        │              │
│  │ (Creation)   │ │ (BrandKit)   │ │ (Publishing)     │              │
│  └─────────────┘ └──────────────┘ └──────────────────┘              │
│                                                                      │
│  ┌─────────────┐ ┌──────────────┐ ┌──────────────────┐              │
│  │ 素材资产    │ │ 上下文记忆  │ │  AI编排         │              │
│  │ (Asset)     │ │ (Memory)     │ │  (LLMConfig)     │              │
│  └─────────────┘ └──────────────┘ └──────────────────┘              │
└────────────────────────────────────────────────────────────────────┘
```

### 1.1 跨域数据流总图

```
┌───────────────────────────────────────────────────────────────────────┐
│                         跨域数据流总图                                  │
├───────────────────────────────────────────────────────────────────────┤
│                                                                        │
│   [DAM域]      [Content域]                       │
│   ────────     ──────────                        │
│                                                                        │
│   用户上传原始素材                                                       │
│   OSS直传 → OSS回调 → MediaFile入库                                    │
│        ↓ AI视觉打标(Qwen-VL)                                            │
│   ────────────────────────                                             │
│                           │                                            │
│                           │ Content运营筛选高质量素材                    │
│                           ▼                                            │
│                     Asset(新建) ←── media_file_id ─── MediaFile        │
│                     ↓ Content二次打标                                   │
│                     (渠道/格式/营销分类)                                 │
│                                                                        │
│   ────────────────────────                                             │
│   |                      ▲                                             │
│   | Content Admin       | Creation(脚本) 发布到DAM渠道                 │
│   | 发布选题/脚本到DAM   | PublishingJob → adapter_type=dam_review     │
│   ▼                      |                                             │
│   ReviewTask创建         |                                             │
│   (target_type=proposal  |                                             │
│    /script)              |                                             │
│        ↓                 |                                             │
│   DAM Admin 审核         |                                             │
│   (通过/驳回)             |                                             │
│        ↓                 |                                             │
│   DAM回调PublishingJob   |                                             │
│   (approval_status)      |                                             │
│        ↓                 |                                             │
│   审核通过:              |                                             │
│   DAM侧可见脚本          |                                             │
│   (Editor查看/关联素材)   |                                             │
│        ↓                 |                                             │
│   Editor上传素材/成片     |                                             │
│   → 关联脚本             |                                             │
│        ↓                 |                                             │
│   DAM Admin/Operator     |                                             │
│   审核成片               |                                             │
│                                                                        │
│   ─── 关键数据映射 ──────                                             │
│   DAM.MediaFile  ←──1:1──→ Content.Asset (via media_file_id)         │
│   DAM.ReviewTask ←──1:1──→ Content.PublishingJob (via remote_refs)   │
│   DAM.ShootingScript ←─M:N─→ Content.Creation (脚本类型)              │
│   DAM.Workspace  ←──1:1──→ Content.Workspace                          │
└───────────────────────────────────────────────────────────────────────┘
```

### 1.2 多对多离散映射关系分析

> 以下列出 Content 域与 DAM 域之间所有跨域实体映射关系，定义映射类型、方向、同步机制。

#### 映射1：Workspace（各自维护副本）

| 维度 | DAM侧 | Content侧 |
|------|-------|-----------|
| 实体 | dam.workspaces（全局共享表，物理在DAM的PostgreSQL） | content.workspaces（Content域副本） |
| 关系 | **各自维护副本**，workspace_id 相同，表结构和内容不同 |
| 说明 | DAM 负责创建 Workspace；Content 在首次收到该 workspace_id 的请求时 lazy-load 自动创建副本 |
| 同步 | **不实时同步**。DAM 写 `dam.workspaces`，Content 写 `content.workspaces`，通过相同的 workspace_id 关联 |

> **注意**：原文档中 `core.workspaces` 的引用均等价于 `dam.workspaces`（2026-05-26 确认，不建 core schema）。

#### 映射2：User → WorkspaceMembership（1:N 映射）

| 维度 | DAM侧 | Content侧 |
|------|-------|-----------|
| 实体 | WorkspaceMembership.dam_role | WorkspaceMembership.content_role |
| 关系 | **1:1 同一物理行**，同一用户在同一Workspace拥有DAM角色和Content角色 |
| 字段 | dam_role: admin/operator/editor/copywriter/downloader/pending | content_role: admin/none |
| 同步 | 实时同步（同一 `dam.workspace_members` 表，物理在DAM的PostgreSQL） |

#### 映射3：MediaFile → Asset（1:0..1 可选映射）

| 维度 | DAM侧 | Content侧 |
|------|-------|-----------|
| 实体 | dam.MediaFile | content.Asset |
| 关系 | **1:0..1** — 一个DAM素材可被Content引用为零或一个Asset记录 |
| 方向 | DAM → Content（Content主动引用） |
| 键 | `Asset.media_file_id` → `MediaFile.id`（**软引用，无FK约束**，双独立数据库无法建跨库FK） |
| 触发 | Content运营从DAM素材库筛选高质量素材时创建；写入时调一次DAM API验证文件存在 |
| 同步 | 写入时验证一次；DAM侧素材删除后Content侧出现悬空引用，展示时发现404再标记失效 |

#### 映射4：DAM MediaFile → Content BusinessTags（N:N 映射）

| 维度 | 描述 |
|------|------|
| 实体 | DAM.MediaFile.ai_visual_tags ↔ Content.Asset.tags_json |
| 关系 | **N:N 语义映射** — 同一素材在DAM侧有视觉标签（Qwen-VL输出），在Content侧有业务标签（二次打标） |
| 标签类型 | DAM: 场景/物体/人物等通用视觉标签 | Content: 渠道(douyin/xiaohongshu)、格式(unboxing/review)、营销(flash_sale/bundle) |
| 是否关联 | **不关联** — 两套标签各自独立，不互相覆盖 |
| 数据冗余 | Asset.tags_json 独立存储Content侧标签，不从DAM同步 |

#### 映射5：ReviewTask ↔ PublishingJob（1:1 跨域状态同步）

| 维度 | DAM侧 | Content侧 |
|------|-------|-----------|
| 实体 | dam.ReviewTask | content.PublishingJob |
| 关系 | **1:1** — Content一次发布对应DAM一个审核任务 |
| 方向 | Content → DAM（Content创建发布任务，触发DAM审核任务） |
| 键 | `PublishingJob.remote_refs.review_task_id` → `ReviewTask.id` |
| 状态映射 | PublishingJob.approval_status=pending → ReviewTask.status=pending_review |
| | PublishingJob.approval_status=approved → ReviewTask.status=approved |
| | PublishingJob.approval_status=rejected → ReviewTask.status=rejected |
| 触发 | Content通过 `adapter_type=dam_review` 渠道发布Creation |
| 同步 | 异步回调 — DAM审核完成后回调Content更新PublishingJob状态 |

#### 映射6：Creation(script) → DAM只读消费（软引用）

| 维度 | Content侧 | DAM侧 |
|------|----------|-------|
| 实体 | content.Creation (content_type=script) | 无独立表 |
| 关系 | **软引用** — DAM 不建 ShootingScript 表，直接通过 API 消费 Content 脚本 |
| 方向 | DAM 前端调 `GET /api/v1/content/scripts?status=published` 拉取已发布脚本 |
| 同步 | 无需同步，DAM 实时读 Content API |
| 只读消费 | DAM 的 Editor/Operator/Admin 通过 Content API 只读查看脚本内容 |

> **注意**：原文档中 `dam.ShootingScript` 表已废弃，不需要实现（2026-05-26 确认）。`FinishedVideo.script_id` 是软引用，指向 `content.creations.id`。

#### 映射7：Asset B-Roll → Creation B-Roll（N:N 引用映射）

| 维度 | 描述 |
|------|------|
| 实体 | Content Asset (via media_file_id) → DAM MediaFile 用于脚本B-roll规划 |
| 关系 | **N:N** — 一个脚本引用多个B-roll素材；一个素材被多个脚本引用 |
| 存储 | Creation.structured_content.scenes[].b_roll → `asset_id`（Content侧Asset的ID） |
| 说明 | Content侧脚本规划B-roll时使用Content Asset ID，通过 Asset.media_file_id 可追溯到DAM的MediaFile |

> **注意**：原文档中 `ShootingScript.b_roll_specs.json` 已废弃，B-roll规划存在 `content.creations.structured_content` 里。

#### 映射8：BrandKitAssetLink → MediaFile（N:N 品牌资产映射）

| 维度 | Content侧 | DAM侧 |
|------|----------|-------|
| 实体 | content.BrandKitAssetLink.asset_id | dam.MediaFile.id |
| 关系 | **N:N** — 品牌套件可引用多个DAM素材作为Logo/参考图等 |
| 路径 | BrandKitAssetLink → Asset.media_file_id → MediaFile |
| 说明 | 通过Asset的media_file_id间接引用DAM素材 |

---

### 1.3 跨域数据流分类

| 流类型 | 方向 | 实时性 | 机制 |
|--------|------|--------|------|
| **素材引用** | DAM → Content | 最终一致 | Asset.media_file_id存DAM MediaFile ID |
| **审核提交** | Content → DAM | 同步 | PublishingJob.dam_review → ReviewTask |
| **审核回执** | DAM → Content | 异步回调 | ReviewTask完成 → 更新PublishingJob |
| **脚本消费** | Content → DAM | 实时 | DAM前端直接调 GET /api/v1/content/scripts?status=published |
| **拍摄状态** | DAM → Content | — | 不涉及（DAM不建ShootingScript表，无拍摄状态回写） |
| **标签独立** | 各自 | — | DAM视觉标签与Content业务标签互不干扰 |

---

## 2. 核心实体（基于现有代码直接映射）

### 2.1 租户与用户

#### `Workspace`（工作空间 = 企业）— 原名 Merchant

> 代码对应: `app/models/merchant.py` → `merchants` 表
>
> **重要说明（2026-05-26 确认）**：Content 域维护自己的 `content.workspaces` 副本，不共享 `dam.workspaces`。
> DAM 负责创建 Workspace，Content 在首次收到该 workspace_id 的请求时 lazy-load 自动创建副本。
> 两张表 workspace_id 相同，但字段内容不同（Content 侧保留品牌画像等 Content 专属字段）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| name | String(255) | 企业/Workspace名称 |
| workspace_type | String(32) | goods / service / hybrid（原名 merchant_type） |
| default_locale | String(16) | 默认语言，zh-CN |
| supported_locales | JSONB | 支持的语言列表 |
| brand_profile_json | JSONB | 品牌画像 |
| tone_profile_json | JSONB | 语气风格画像 |
| compliance_profile_json | JSONB | 合规要求 |

> 重构动作: 表名 `merchants` → `workspaces`, `merchant_type` → `workspace_type`

#### `User`（用户）

> **重要说明（2026-05-26 确认）**：Content 域**不维护自己的 users 表**。
> 所有用户数据只存在 `dam.users`（物理在 DAM 的 PostgreSQL）。
> Content 验证 JWT 时本地验签（共享 `JWT_SECRET`），需要用户信息时调用 DAM 的 `/auth/verify` 接口。
> openlucid 原有的 `content.users` 表在迁移重构时**废弃，不迁移**。

> **权限模型**: Content域保持 `is_admin` 模式。
> 在统一内容中台中，通过 `WorkspaceMembership.content_role = admin` 获得Content域访问。

---

### 2.2 品牌与产品

#### `Brand`（品牌）— 聚合根

> **新表**（现有信息在 merchant.brand_profile_json 中，重构时提升为独立实体）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| workspace_id | UUID | FK→Workspace |
| name | String(255) | 品牌名称 |
| description | Text | 品牌描述 |
| industry | String(128) | 所属行业 |
| locale | String(16) | 语言 |

#### `Offer`（产品/服务方案）— 聚合根

> 代码对应: `app/models/offer.py` → `offers` 表 — **直接复用**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| workspace_id | UUID | FK→Workspace（原名 merchant_id） |
| brand_id | UUID | FK→Brand（**新增**） |
| offer_type | String(32) | product / service / bundle / solution |
| offer_model | String(64) | physical_product / digital_product / ... |
| name | String(255) | 产品名称 |
| description | Text | 描述 |
| positioning | Text | 市场定位 |
| target_audience_json | JSONB | 目标受众 |
| target_scenarios_json | JSONB | 使用场景 |
| core_selling_points_json | JSONB | 核心卖点 |
| objections_json | JSONB | 常见异议 |
| proofs_json | JSONB | 支撑证据 |
| pricing_info_json | JSONB | 定价信息 |
| locale | String(16) | 语言 |
| status | String(32) | active / archived |
| primary_objective | String(32) | 主要营销目标 |
| secondary_objectives_json | JSONB | 次要营销目标 |

> 重构动作: `merchant_id` → `workspace_id`，新增 `brand_id`，其余**全部保留**

---

### 2.3 知识库

#### `KnowledgeEntry`（知识条目）— 聚合根

> 代码对应: `app/models/knowledge_item.py` → `knowledge_items` 表 — **直接复用**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| scope_type | String(32) | workspace / offer（原名 merchant/offer） |
| scope_id | UUID | 所属范围ID |
| knowledge_type | String(64) | brand / audience / scenario / selling_point / pain_point / objection / proof / faq / general |
| title | String(512) | 条目标题 |
| content_raw | Text | 原始内容 |
| content_structured_json | JSONB | 结构化内容 |
| source_type | String(32) | manual / file / url / imported / ai_inferred / web_extracted |
| source_ref | String(1024) | 来源引用 |
| language | String(16) | 语言 |
| confidence | Float | 置信度 |
| tags_json | JSONB | 标签 |

> 唯一约束: `(scope_type, scope_id, knowledge_type, title)`
> 重构动作: `scope_type = "merchant"` → `scope_type = "workspace"`

---

### 2.4 品牌套件

#### `BrandKit`（品牌套件）— 聚合根

> 代码对应: `app/models/brandkit.py` → `brandkits` 表 — **直接复用，保留分离表**

**brandkits**
| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| scope_type | String(32) | workspace / offer |
| scope_id | UUID | FK→Workspace或Offer |
| name | String(255) | 套件名称 |
| brand_voice | Text | 品牌语调（核心内容） |
| style_anchor_json | JSONB | 视觉风格摘要 |
| status | String(32) | draft / active / archived |

**brandkit_colors** — 颜色定义（role: primary/secondary/tertiary/accent/custom）
**brandkit_fonts** — 字体定义（role: title/body/custom）
**brandkit_asset_links** — 品牌资产关联（logo/参考图等）

> 重构动作: `scope_type = "merchant"` → `scope_type = "workspace"`，其余**全部保留**

---

### 2.5 内容素材（Content侧）

#### `Asset`（素材文件）— 聚合根

> 代码对应: `app/models/asset.py` → `assets` 表 — **保留并增强**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| scope_type | String(32) | workspace / offer |
| scope_id | UUID | 所属范围ID |
| **media_file_id** | UUID | **新增** 软引用→DAM.MediaFile（无FK约束，双独立数据库；写入时调DAM API验证一次） |
| asset_type | String(32) | image / video / audio / document / url / copy |
| file_name | String(512) | 文件名 |
| mime_type | String(128) | MIME类型 |
| storage_uri | String(1024) | 存储URI |
| preview_uri | String(1024) | 预览URI |
| metadata_json | JSONB | 元数据 |
| parse_status | String(32) | pending / processing / done / failed |
| status | String(32) | raw / reviewed / approved / deprecated |
| language | String(16) | 语言 |
| tags_json | JSONB | 业务标签（二次打标结果） |
| title | String(512) | 标题 |
| content_text | Text | 提取的文字内容 |
| file_hash | String(64) | 文件哈希 |

> 重构动作: 新增 `media_file_id`，其他字段**全部保留**

#### `AssetSlice`（素材切片）— `asset_slices` 表，直接复用
#### `AssetProcessingJob`（素材处理任务）— `asset_processing_jobs` 表，直接复用
#### `AssetMetric`（素材使用指标）— `asset_metrics` 表，直接复用

---

### 2.6 内容策略

#### `StrategyUnit`（策略单元）— 聚合根

> 代码对应: `app/models/strategy_unit.py` → `strategy_units` 表 — **直接复用，保留独立字段**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| workspace_id | UUID | FK→Workspace（原名 merchant_id） |
| offer_id | UUID | FK→Offer |
| name | String(255) | 策略单元名称 |
| audience_segment | String(255) | 受众细分 |
| scenario | String(255) | 使用场景 |
| marketing_objective | String(32) | 营销目标 |
| channel | String(64) | 目标渠道 |
| status | String(32) | active / archived |
| language | String(16) | 语言 |
| notes | Text | 备注 |
| asset_count | Integer | 关联素材数（缓存） |
| topic_count | Integer | 关联话题数（缓存） |
| coverage_score | Float | 覆盖度评分 |
| trend_status | String(16) | up / flat / down / unknown |

#### `StrategyUnitAssetLink`（策略单元×素材关联）— 直接复用
#### `StrategyUnitKnowledgeLink`（策略单元×知识关联）— 直接复用

---

### 2.7 内容创作与AI生成

#### `TopicPlan`（话题计划）— 聚合根

> 代码对应: `app/models/topic_plan.py` → `topic_plans` 表 — **直接复用**

包含标题、钩子、角度、关键要点、评分、策略单元关联等。直接复用完整表。

#### `Creation`（创作内容）— 聚合根，单表多态

> 代码对应: `app/models/creation.py` → `creations` 表 — **直接复用**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| workspace_id | UUID | FK→Workspace |
| offer_id | UUID | FK→Offer（可选） |
| title | String(512) | 内容标题 |
| content | Text | 内容正文 |
| content_type | String(50) | general / script / post / article |
| structured_content | JSONB | 结构化内容（脚本分镜等） |
| source_app | String(80) | topic-studio / script-writer / manual / mcp |
| cover_image_url | Text | 封面图URL |

> `structured_content` 结构示例:
> ```json
> // 短视频脚本
> {"scenes": [{"scene_no":1, "narration":"...", "b_roll": "asset_id", "duration":15}]}
> // 图文帖子
> {"body": "...", "images": ["asset_id"], "cta": "..."}
> ```

#### `ImageGenerationJob`, `VideoGenerationJob` — 异步生成任务，直接复用

---

### 2.8 上下文记忆

#### `MemoryEntry`（上下文记忆）

> 代码对应: `app/models/memory_entry.py` → `memory_entries` 表 — **直接复用**

保存AI生成时的用户偏好，同scope下跨会话生效。

---

### 2.9 AI编排与配置

| 模型 | 表 | 说明 |
|------|-----|------|
| LLMConfig | llm_configs | LLM供应商配置 — 直接复用 |
| LLMSceneConfig | llm_scene_configs | 场景→LLC配置映射 — 直接复用 |
| ModelSceneConfig | model_scene_configs | 场景+模型类型→配置 — 直接复用 |
| MediaProviderConfig | media_provider_configs | 媒体生成供应商 — 直接复用 |
| CapabilityPreset | capability_presets | 能力预设（供应商+模型+配额）— 直接复用 |

---

### 2.10 发布分发

#### `PublishingChannel`（发布渠道）— 聚合根

> 代码对应: `app/models/publishing_channel.py` — **直接复用，新增 DAM 渠道类型**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | PK |
| workspace_id | UUID | FK→Workspace |
| name | String(128) | 渠道名称 |
| role | String(16) | review / dispatch |
| adapter_type | String(32) | feishu_bot / webhook / **dam_review**（新增）|
| endpoint_url | Text | Webhook URL |
| is_active | Boolean | 是否启用 |

#### `PublishingJob`（发布任务）— 聚合根

> 代码对应: `app/models/publishing_job.py` — **直接复用**

两阶段模型: review（审核）→ dispatch（分发）。
DAM作为其中一个 `adapter_type=dam_review` 的渠道。

**DAM渠道工作流:**
```
Content Admin → 发布Creation(脚本类型) → PublishingJob(DAM渠道)
  → 调用DAM API创建ReviewTask → PublishingJob.review_status = delivered
  → DAM Admin在DAM中审核 → DAM回调PublishingJob
  → approval_status = approved → DAM侧脚本可见
```

---

### 2.11 配额与审计

| 模型 | 表 | 复用 |
|------|-----|------|
| AccountQuotaPolicy | account_quota_policies | 直接复用 |
| UsageEvent | usage_events | 直接复用 |
| ContentAuditRecord | content_audit_records | 直接复用 |
| TaskRun | task_runs | 直接复用 |

---

## 3. 聚合边界

| 聚合根 | 内部实体 | 事务范围 |
|--------|---------|---------|
| Offer | — | 独立 |
| KnowledgeEntry | — | 独立 |
| BrandKit | BrandKitColor, BrandKitFont, BrandKitAssetLink | 级联 |
| Asset | AssetSlice, AssetMetric, AssetProcessingJob | 级联 |
| StrategyUnit | StrategyUnitAssetLink, StrategyUnitKnowledgeLink | 级联 |
| TopicPlan | — | 独立 |
| Creation | — | 独立 |
| PublishingChannel | — | 独立 |
| PublishingJob | — | 独立 |

---

## 4. 领域事件

| 事件 | 触发时机 | 消费者 |
|------|---------|--------|
| OfferCreated | 新建Offer | 策略单元初始化 |
| PublishingJobCreated | 发布到DAM渠道 | DAM→创建ReviewTask |
| PublishingJobApproved | DAM审核通过 | DAM→脚本可见 |
| PublishingJobRejected | DAM审核驳回 | Content→重新编辑 |

---

## 5. 模块目录（对应现有代码）

```
apps/api/content/
├── routers/      ← app/api/*.py 直接复用，共25+路由
├── services/     ← app/application/*.py 直接复用
├── models/       ← app/models/*.py merchant→workspace改名
├── adapters/     ← app/adapters/*.py 直接复用 + dam_review适配器
└── infrastructure/ ← app/infrastructure/*.py 直接复用
```

---

## 6. 重构动作汇总

| 改动 | 范围 | 工作量 |
|------|------|--------|
| `merchants` → `workspaces` | 表名+1处model | 小 |
| `merchant_id` → `workspace_id` | 所有model+service约20处 | 中 |
| `scope_type='merchant'` → `scope_type='workspace'` | 知识/品牌套件/素材 | 小 |
| 新增 `Brand` 实体 | 1张新表 | 小 |
| 新增 `Offer.brand_id` | 1个新字段 | 小 |
| 新增 `Asset.media_file_id` | 1个新字段 | 小 |
| 新增 `dam_review` 适配器 | 1个新适配器 | 中 |
| 其余所有代码 | 直接复制 | 无 |






# 2026-08-11 Assistant PI 领域增量裁决

首期租户层级固定为 `Workspace -> Offer`，不引入 Brand/活动或新的 Membership/RBAC 聚合。`AssistantThread`/`AssistantMessage` 是产品会话事实；`MemoryEntry` 是唯一长期记忆聚合，支持 rule/preference/prohibition、candidate/accepted/rejected、Workspace/Offer scope 与显式 override；scoped `McpToken` 是凭据实体而非业务账本。Node PI Runtime 是无状态技术实体，不持有 Content 领域状态，所有读写通过 MCP 与 Python `app_runtime.py` handler。

Assistant/Memory 管理角色固定为 `super_admin|workspace_admin`，`content_user` 只保留普通 Content 业务能力，不得访问 Assistant 或 Memory 管理。该段覆盖历史 `is_admin`/`content_admin` 单角色描述。
