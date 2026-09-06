# 团队Agent使用Prompt指南

> 各成员使用此Prompt调用Agent（如Claude Code），让AI阅读你们各自域的现有代码，
> 结合已确定的架构决策和领域模型，产出详细的数据模型和API契约文档。

---

## 使用方法

```bash
# 进入你负责的现有项目代码目录
cd /path/to/your/legacy-code

# 调用Agent，附上以下Prompt（按域选择对应版本）
```

---

## Prompt：DAM域开发者版

将以下内容复制给Agent：

```
你是一个高级后端架构师。请帮我审计指定的Python后端项目，完成以下任务：

## 背景
我正在将现有DAM/DNA平台的Python后端迁移到FastAPI。
统一内容中台项目的架构决策摘要（所有决策已确认，不要质疑）：

### 架构上下文
- 两个域：DAM素材资产域 + Content内容生产域，在同一个Monorepo中
- 后端：FastAPI模块化单体，共享PostgreSQL实例但不同Schema（dam / content）
- 数据库：`dam.*` 是自己的Schema
- 认证：统一用户认证，所有API需要JWT
- 跨域通信：单体阶段通过共享Python模块直接调用

### DAM域职责（已确认）
DAM域负责以下模块：
1. 素材管理（上传/下载/OSS管道/列表/详情）
2. AI视觉打标（Qwen-VL图片识别、视频抽帧分析）
3. 成片管理（上传/审核/下载）
4. 脚本消费（只读同步Content域的已发布脚本）
5. 审核流（对Content产出的选题/脚本进行审核，以及对成片审核）
6. 通知系统（状态变更通知）

### DAM域角色（RBAC）
- dam_admin: 审核Content产出、审核成片、管理成员、脚本只读
- dam_operator: 审核成片、脚本只读
- dam_editor: 上传素材/成片、更新拍摄状态、脚本只读
- dam_copywriter: 查看素材和脚本
- dam_downloader: 下载已通过资源
- dam_pending: 仅登录

### 核心实体（由DDD文档定义，可调整）
1. MediaFile — 素材文件，聚合根
2. UploadTask — 上传任务
3. MediaTag — AI视觉标签（关联MediaFile）
4. FinishedVideo — 成片，聚合根
5. ReviewTask — 审核任务，聚合根（通用审核记录）

### DDD模块目录结构（新项目的目标结构）
api/dam/
├── models/       # SQLAlchemy模型
│   ├── media_file.py
│   ├── upload_task.py
│   ├── finished_video.py
│   └── review_task.py
├── services/     # 业务逻辑层
│   ├── media_service.py
│   ├── upload_pipeline.py
│   ├── ai_tagging_service.py
│   ├── video_service.py
│   └── review_service.py
└── routers/      # API路由
    ├── media.py
    ├── upload.py
    ├── video.py
    └── review.py

## 任务

请阅读本项目代码，针对DAM域完成以下产出：

### 产出1: 详细数据模型（按 docs/05-数据模型与API契约-通用模板.md 的格式）
阅读现有项目的模型定义文件，为每个实体产出完整的字段清单（字段名、类型、约束、默认值、说明）、索引、关联关系和枚举值。

需要覆盖的实体（基于现有代码的实际结构）：
- MediaFile（素材文件）
- UploadTask（上传任务）
- 标签相关表
- FinishedVideo（成片）
- 审核相关表
- 通知相关表
- 用户/角色相关表（如有）

### 产出2: 详细API契约（按模板格式）
阅读现有项目的路由/控制器文件，为以下模块产出API端点定义：

**素材管理：**
- 上传创建（POST /api/v1/dam/upload）
- 回调确认（POST /api/v1/dam/upload/callback）
- 素材列表（GET /api/v1/dam/media）
- 素材详情（GET /api/v1/dam/media/{id}）
- 素材下载（GET /api/v1/dam/media/{id}/download）
- 素材删除（DELETE /api/v1/dam/media/{id}）

**成片管理：**
- 成片上传（POST /api/v1/dam/videos）
- 成片列表（GET /api/v1/dam/videos）
- 成片审核（POST /api/v1/dam/videos/{id}/review）
- 成片下载（GET /api/v1/dam/videos/{id}/download）

**审核管理：**
- 创建审核任务（POST /api/v1/dam/review-tasks）
- 执行审核（POST /api/v1/dam/review-tasks/{id}/review）
- 待审核列表（GET /api/v1/dam/review-tasks）

### 产出3: 可复用逻辑提取
识别现有代码中可以直接复用的核心业务逻辑（纯函数），列出：
- 函数名和文件路径
- 核心逻辑描述
- 是否可提取为纯函数
- 依赖的外部服务

### 产出4: 边界条件清单
从现有代码中提取所有边界条件和异常处理：
- 文件格式/大小校验
- OSS超时/失败处理
- 并发冲突处理
- 事务回滚条件
- 回调校验逻辑

请先读取项目结构，然后系统性地阅读每个模块的代码，按照上面的要求产出完整文档。
将结果直接输出给我。
```

---

## Prompt：Content域开发者版

将以下内容复制给Agent：

```
你是一个高级后端架构师。请帮我审计指定的Python后端项目，完成以下任务：

## 背景
我正在将现有钱言AI传媒平台的Python后端迁移到FastAPI。
统一内容中台项目的架构决策摘要（所有决策已确认，不要质疑）：

### 架构上下文
- 两个域：DAM素材资产域 + Content内容生产域，在同一个Monorepo中
- 后端：FastAPI模块化单体，共享PostgreSQL实例但不同Schema（dam / content）
- 数据库：`content.*` 是自己的Schema
- 跨域通信：单体阶段通过共享Python模块直接调用
- Content域需要读取DAM域的MediaFile数据（通过共享API层，非直查）

### Content域职责（已确认）
Content域负责以下模块：
1. 品牌与产品管理（品牌、产品/服务方案、品牌套件）
2. AI知识库（9种知识类型的结构化存储、批量导入、网页知识抽取、QA）
3. 选题管理（创建选题、发布到DAM审核、查看审核结果）
4. 拍摄脚本管理（AI辅助生成、手动创建、发布到DAM审核、查看审核结果）
5. AI内容生成（图文/话题/短视频脚本/图片，单表多态）
6. 内容策略（策略单元：受众×场景×目标、覆盖度审计）
7. 素材二次打标（从DAM筛选素材、业务语义标注）
8. 发布分发（渠道配置、发布任务管理）

### Content域角色
- content_admin: Content域全部权限（包括品牌/产品/知识库/选题/脚本/AI生成/二次打标/发布）

### 核心实体（由DDD文档定义，可调整）
1. Brand — 品牌，聚合根（关联BrandKit）
2. Product — 产品/服务方案，聚合根
3. KnowledgeEntry — 知识条目，聚合根（9种类型）
4. Proposal — 选题，聚合根（发布到DAM审核）
5. ShootingScript — 拍摄脚本，聚合根（发布到DAM审核）
6. GeneratedContent — 生成内容，聚合根（单表多态：graphic_post/topic/script/image）
7. ContentMaterialRef — Content素材引用（从DAM筛选后的素材池）
8. StrategyUnit — 策略单元，聚合根
9. PublishChannel — 发布渠道
10. PublishTask — 发布任务，聚合根

### DDD模块目录结构（新项目的目标结构）
api/content/
├── models/
│   ├── brand.py
│   ├── product.py
│   ├── knowledge_entry.py
│   ├── proposal.py
│   ├── shooting_script.py
│   ├── generated_content.py
│   ├── content_material_ref.py
│   ├── strategy_unit.py
│   ├── publish_channel.py
│   └── publish_task.py
├── services/
│   ├── brand_service.py
│   ├── knowledge_service.py
│   ├── proposal_service.py
│   ├── script_service.py
│   ├── ai_generation_service.py
│   ├── tagging_service.py
│   ├── strategy_service.py
│   └── publish_service.py
└── routers/
    ├── brand.py
    ├── knowledge.py
    ├── proposal.py
    ├── script.py
    ├── generation.py
    ├── tagging.py
    ├── strategy.py
    └── publish.py

## 任务

请阅读本项目代码，针对Content域完成以下产出：

### 产出1: 详细数据模型（按 docs/05-数据模型与API契约-通用模板.md 的格式）
阅读现有项目的模型定义文件，为每个实体产出完整的字段清单（字段名、类型、约束、默认值、说明）、索引、关联关系和枚举值。

需要覆盖的实体（基于现有代码的实际结构）：
- 品牌相关表
- 产品/服务方案表
- 品牌套件表
- 知识条目表（关注9种类型如何存储）
- 选题相关表
- 拍摄脚本相关表
- AI生成内容相关表（关注多态存储方式）
- 策略单元相关表
- 发布渠道表
- 发布任务表
- 素材引用/标签表

### 产出2: 详细API契约（按模板格式）
阅读现有项目的路由/控制器文件，为以下模块产出API端点定义：

**品牌管理：**
- 品牌CRUD（GET/POST/PUT/DELETE /api/v1/content/brands）
- 产品CRUD（GET/POST/PUT/DELETE /api/v1/content/products）
- 品牌套件管理

**知识库：**
- 知识条目CRUD（GET/POST/PUT/DELETE /api/v1/content/knowledge）
- 批量导入（POST /api/v1/content/knowledge/batch-import）
- 网页知识抽取（POST /api/v1/content/knowledge/extract）
- 知识库QA（POST /api/v1/content/knowledge/qa）

**选题管理：**
- 选题CRUD（GET/POST/PUT/DELETE /api/v1/content/proposals）
- 发布到DAM审核（POST /api/v1/content/proposals/{id}/publish）

**脚本管理：**
- 脚本CRUD（GET/POST/PUT/DELETE /api/v1/content/scripts）
- AI生成脚本（POST /api/v1/content/scripts/ai-generate）
- 发布到DAM审核（POST /api/v1/content/scripts/{id}/publish）

**AI内容生成：**
- 图文内容生成（POST /api/v1/content/ai/graphic）
- 话题批量生成（POST /api/v1/content/ai/topics）
- 短视频脚本生成（POST /api/v1/content/ai/script）
- AI图片生成（POST /api/v1/content/ai/image）
- 流式输出SSE端点

**发布分发：**
- 渠道CRUD
- 创建发布任务（POST /api/v1/content/publish）
- 任务列表（GET /api/v1/content/publish/tasks）
- 任务重试（POST /api/v1/content/publish/tasks/{id}/retry）

### 产出3: AI调用逻辑提取
特别关注AI内容生成模块的调用封装，提取：
- LLM供应商适配逻辑（OpenAI格式兼容）
- 流式输出实现方式
- 多供应商切换逻辑
- Prompt模板管理方式
- 配额/限流管理

### 产出4: 可复用逻辑提取
识别可以直接复用的核心业务逻辑（纯函数），列出：
- 函数名和文件路径
- 核心逻辑描述
- 是否可提取为纯函数
- 依赖的外部服务

### 产出5: 边界条件清单
从现有代码中提取所有边界条件和异常处理：
- AI调用超时/失败/重试逻辑
- 知识条目去重逻辑
- 发布失败处理
- 并发生成冲突

请先读取项目结构，然后系统性地阅读每个模块的代码，按照上面的要求产出完整文档。
将结果直接输出给我。
```

---

## 产出物提交流程

每个开发者使用上述Prompt产出结果后，按以下步骤提交：

```bash
# 1. 在 docs/ 下创建自己的域目录
mkdir -p docs/dam/data-model
mkdir -p docs/dam/api-contracts

mkdir -p docs/content/data-model
mkdir -p docs/content/api-contracts

# 2. 将Agent产出的数据模型写入对应文件
# 格式参考 docs/05-数据模型与API契约-通用模板.md

# 3. 将Agent产出的API契约写入对应文件

# 4. 将可复用逻辑清单写入
docs/dam/reusable-logic.md  或  docs/content/reusable-logic.md

# 5. 提交PR
git checkout -b feature/docs/dam-data-model   # DAM开发者
git checkout -b feature/docs/content-data-model  # Content开发者
git add docs/
git commit -m "docs: add detailed data model and API contracts for [dom]"
git push
```

## 冲突协调碰头会

各自完成文档产出后，按以下议程碰头：

```
时长：1-2小时
参与人：DAM开发者 + Content开发者

议程：
1. 各自展示数据模型（30min）
   - DAM开发者展示所有表结构
   - Content开发者展示所有表结构
   - 标记需要跨域访问的表

2. 识别冲突（30min）
   - 对比审核任务的状态枚举是否一致
   - 对比MediaFile ID的引用格式是否一致
   - 对比分页参数格式是否一致
   - 对比日期时间格式是否一致
   - 对比错误响应格式是否一致
   - 逐条填写 docs/05-数据模型与API契约-通用模板.md 中的冲突协调记录

3. 对齐跨域接口（20min）
   - 确认Content需要的DAM接口清单
   - 确认DAM需要的Content接口清单
   - 协商接口定义，写入 docs/api-contracts/

4. 更新DDD文档（10min）
   - 根据实际代码发现的差异，更新 docs/04-DDD领域模型.md

5. 确定下一阶段任务（10min）
   - 各自开始编码
   - 确定第一次集成的时间点
```
