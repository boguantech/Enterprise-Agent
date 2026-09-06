# Content域 — SDD技术设计

> 版本: v0.1 | 状态: 已填充关键决策 | 日期: 2026-05-26
>
> 本文档基于开源项目 openlucid 源码分析和架构决策填充。
>
> 原则：**最大程度复用，最小程度重构**
> 策略：**整体复制代码 → 分模块清理 → 批量改名**

---

## 1. 系统架构

### 1.1 Content域在统一中台中的位置

```
                               Client
                                  │
                          Nginx / Traefik
                          ┌───────┴───────┐
                          │               │
                     FastAPI App    前端静态文件
                  ┌──────┴──────┐   (frontend/ 目录)
                  │             │
             /api/v1/content/*  /api/v1/dam/*
                  │
           (内部HTTP) localhost:8000
                  │
             /api/v1/dam/review-tasks  (dam_review适配器调用)
```

### 1.2 API双层路由

```
/api/v1/content/*     → Content域路由（从openlucid现有代码迁移）
/api/v1/dam/*         → DAM域路由

# 跨域内部调用（单体阶段）
Content → DAM: 内部HTTP POST localhost:8000/api/v1/dam/review-tasks
DAM → Content: 回调 POST localhost:8000/api/v1/content/publish/callback
```

---

## 2. 技术栈

| 层级 | 技术 | 来源 |
|------|------|------|
| 后端框架 | **FastAPI** (Python ≥3.11) | 现有 openlucid 不变 |
| ORM | **SQLAlchemy 2.x** (async) | 现有 openlucid 不变 |
| 数据库 | **PostgreSQL** (单实例, content schema) | 现有 openlucid 不变 |
| 迁移 | **Alembic** | 压缩为一张初始迁移 |
| 认证 | **JWT cookie + MCP token + Guest + OpenAccess** | Content域保留独立认证 |
| AI适配 | 现有 adapters/ 层（OpenAI / MIMO / Chanjing / Jogg 等） | 直接复用 |
| 发布适配 | 现有 publish/ 适配器 + **新增 dam_review** | 直接复用+新增 |
| 任务队列 | PostgreSQL 轮询（task_runs表） | 现有逻辑不变 |
| 对象存储 | 阿里云OSS / MinIO | 由统一基础设施提供 |
| 部署 | Docker Compose | 与DAM共享 |

### 2.1 Python依赖（从现有 requirements.txt 迁移）

```txt
fastapi>=0.115.0
sqlalchemy[asyncio]>=2.0.0
alembic>=1.13.0
pydantic>=2.0.0
pydantic-settings
python-jose[cryptography]
httpx
oss2
openai
Pillow
# ... 其余从现有 requirements.txt 直接复制
```

---

## 3. 代码迁移路径

### 3.1 步骤1：整体复制

```bash
# 将 openlucid/app/ 整体复制到新仓库
cp -r /path/to/openlucid/app/* /path/to/reset/apps/api/content/
# 保留目录结构：api/, application/, models/, adapters/, infrastructure/, libs/
```

### 3.2 步骤2：批量改名

```bash
# 批量替换 merchant → workspace
# 适用：表名、字段名、变量名、注释
# 涉及文件：models/*.py, application/*.py, api/*.py, infrastructure/*.py

# merchant_id → workspace_id
# Merchant → Workspace
# merchant_type → workspace_type
# scope_type='merchant' → scope_type='workspace'
```

### 3.3 步骤3：新增字段

```python
# Offer 新增 brand_id
brand_id = Column(UUID, ForeignKey("content.brands.id"), nullable=True)

# Asset 新增 media_file_id
media_file_id = Column(UUID, ForeignKey("dam.media_files.id"), nullable=True)
```

### 3.4 步骤4：新增适配器

```python
# adapters/publish/dam_review.py
# 内部HTTP调用 DAM 的审核接口

class DamReviewAdapter(BasePublishAdapter):
    """将Creation发布到DAM审核管线"""

    async def send_review(self, payload: dict) -> dict:
        dam_api_base = settings.DAM_API_BASE  # 从环境变量读取，如 http://dam-api:8002
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{dam_api_base}/api/v1/dam/review-tasks",
                headers={"X-Callback-Key": settings.DAM_CALLBACK_KEY},
                json={
                    "target_type": payload["content_type"],  # proposal/script
                    "target_id": payload["id"],
                    "title": payload.get("title", ""),
                    "summary": payload.get("summary", ""),
                    "target_data": payload,  # 关键字段快照
                    "workspace_id": payload["workspace_id"],
                    "source": "content",
                }
            )
            return resp.json()
```

### 3.5 步骤5：数据库初始化

```bash
# 基于现有DB Schema生成一张初始迁移
alembic revision --autogenerate -m "content_initial_schema"
# 编辑生成的迁移，去掉已被 squash 的历史
# 手动调整 merchant → workspace 表名和字段名
```

---

## 4. Content域认证（2026-05-26 确认）

### 4.1 认证模式

| 模式 | 方法 | 说明 |
|------|------|------|
| Admin JWT | Cookie: `od_access_token` | WebUI 管理后台，本地验签（共享 JWT_SECRET） |
| Guest | Cookie: `od_guest` | 可分享只读链接 |
| OpenAccess | 无认证 | 新部署启动引导 |

> **MCP Token 模式已废弃**（2026-05-26 确认）。AI Agent 统一走普通 JWT，用服务账号登录 DAM 拿 token。
>
> Content 不维护自己的 users 表。JWT 本地验签（共享 `JWT_SECRET`），需要用户详情时调用 DAM 的 `/auth/verify` 接口。

### 4.2 跨域认证

```
用户登录 DAM → 获取JWT → 访问 /api/v1/dam/*
用户登录 Content → 获取JWT → 访问 /api/v1/content/*

# 如果用户需要在两个域之间切换：
# 前端通过统一登录页，各域各自签发JWT
# 或通过core层的统一认证中心
```

---

## 5. dam_review 适配器设计

### 5.1 调用时序

```
Content PublishingJob (adapter_type=dam_review)
  │
  ├─ 1. POST /api/v1/dam/review-tasks (内部HTTP)
  │     payload: {target_type, target_data, workspace_id, source}
  │
  ├─ 2. DAM创建 ReviewTask, 返回 {review_task_id}
  │     PublishingJob.remote_refs.review_task_id = review_task_id
  │     PublishingJob.review_status = delivered
  │
  ├─ 3. DAM Admin 审核
  │
  ├─ 4. DAM 回调 (POST /api/v1/content/publish/callback)
  │     payload: {review_task_id, approval_status, review_comment}
  │
  └─ 5. Content 更新 PublishingJob.approval_status
```

### 5.2 适配器注册

```python
# 在 publishing_service.py 的适配器工厂中注册
PUBLISH_ADAPTERS = {
    "feishu_bot": FeishuBotAdapter,
    "webhook": WebhookAdapter,
    "dam_review": DamReviewAdapter,  # 新增
}

# PublishingChannel.adapter_type = "dam_review" 时自动选择
```

---

## 6. 前端策略

> **前端技术栈（2026-05-26 确认）**：统一使用 Next.js，DAM 和 Content 共用一个 Next.js 应用（`apps/web`）。

| 阶段 | 前端方案 | 说明 |
|------|---------|------|
| **Phase 0-1** | Next.js（apps/web） | DAM 和 Content 共用同一个 Next.js 应用 |
| **Phase 2+** | 继续 Next.js | 不回退到 HTML+JS |

> **前端架构**：
> ```
> Nginx: /api/v1/content/* → Content API (8001)
>        /api/v1/dam/*     → DAM API (8002)
>        /*                → Next.js 前端（apps/web）
> ```

---

## 7. Content域SDD技术决策明细

### 7.1 开发环境架构

```yaml
# Content域独立 docker-compose.yml
version: '3.8'
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: content_platform
    ports: ["5433:5432"]          # 与DAM侧不同端口避免冲突
    volumes: ["./data/postgres:/var/lib/postgresql/data"]

  api:
    build: .
    ports: ["8001:8000"]          # Content API 在 8001
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/content_platform
      JWT_SECRET: ...                # 与DAM共享同一个密钥（2026-05-26 确认统一用 JWT_SECRET）
      DAM_API_BASE: http://dam-api:8002  # 内部调用DAM的地址
      DAM_CALLBACK_KEY: shared-secret    # 回调共享密钥
    depends_on: [postgres]
    volumes: ["./app:/app"]               # 热重载

  nginx:
    image: nginx:alpine
    ports: ["80:80"]
    volumes: ["./nginx.conf:/etc/nginx/conf.d/default.conf"]
    depends_on: [api]
```

### 7.2 dam_review 回调安全

```
Content PublishingJob (adapter_type=dam_review)
  │
  ├─ POST http://dam-api:8002/api/v1/dam/review-tasks
  │   Header: X-Callback-Key: <shared-secret>
  │   Body: {target_type, target_data, workspace_id, source}
  │
  └─ DAM审核完成后回调:
     POST http://content-api:8001/api/v1/content/publish/callback
     Header: X-Callback-Key: <shared-secret>
     Body: {review_task_id, approval_status, review_comment}
```

> 安全机制: 内部网络（Docker内网）+ 共享密钥 Header 校验。仅内网可达，不暴露公网。

### 7.3 批量改名脚本（merchant→workspace）

```bash
#!/bin/bash
# scripts/rename-merchant-to-workspace.sh
# 在整体复制代码后执行

# 1. 表名改名（Alembic迁移）
# merchants → workspaces
# merchant_id → workspace_id
# merchant_type → workspace_type

# 2. Python代码批量替换
find apps/api/content -name "*.py" -type f | xargs sed -i \
  -e 's/merchant_id/workspace_id/g' \
  -e 's/merchant_type/workspace_type/g' \
  -e 's/Merchant/Workspace/g' \
  -e 's/merchant/workspace/g'

# 3. scope_type 值改名
find apps/api/content -name "*.py" -type f | xargs sed -i \
  -e "s/scope_type='merchant'/scope_type='workspace'/g" \
  -e 's/scope_type="merchant"/scope_type="workspace"/g'

# 4. API路径改名（如适用）
find apps/api/content/routers -name "*.py" -type f | xargs sed -i \
  -e 's|/merchants/|/workspaces/|g' \
  -e 's|/merchants|/workspaces|g' \
  -e 's|for-merchant|for-workspace|g'

# 5. 前端文件改名
find frontend -name "*.html" -o -name "*.js" | xargs sed -i \
  -e 's/merchant_id/workspace_id/g' \
  -e 's/merchant/workspace/g'

echo "改名完成。请检查以下未覆盖的文件："
grep -r "merchant" apps/api/content/ --include="*.py" -l
```

### 7.4 数据库初始迁移SQL

```python
# alembic/versions/001_content_initial.py
"""Content域初始Schema"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '001'
down_revision = None
branch_labels = ('content',)
depends_on = None

def upgrade():
    # 以下SQL基于现有openlucid的schema，压缩为一张迁移

    # 1. Workspace
    op.create_table('workspaces',
        sa.Column('id', postgresql.UUID(), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('workspace_type', sa.String(32), nullable=False, server_default='goods'),
        sa.Column('default_locale', sa.String(16), nullable=False, server_default='zh-CN'),
        sa.Column('supported_locales', postgresql.JSONB(), nullable=True),
        sa.Column('brand_profile_json', postgresql.JSONB(), nullable=True),
        sa.Column('tone_profile_json', postgresql.JSONB(), nullable=True),
        sa.Column('compliance_profile_json', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # 2. Users
    op.create_table('users',
        sa.Column('id', postgresql.UUID(), primary_key=True),
        sa.Column('email', sa.String(255), nullable=False, unique=True),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_admin', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('workspace_id', postgresql.UUID(), sa.ForeignKey('workspaces.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_users_email', 'users', ['email'])
    op.create_index('ix_users_workspace_id', 'users', ['workspace_id'])

    # 3. Brands（新增）
    op.create_table('brands',
        sa.Column('id', postgresql.UUID(), primary_key=True),
        sa.Column('workspace_id', postgresql.UUID(), sa.ForeignKey('workspaces.id'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('industry', sa.String(128), nullable=True),
        sa.Column('locale', sa.String(16), nullable=False, server_default='zh-CN'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_brands_workspace', 'brands', ['workspace_id'])

    # 4. Offers
    op.create_table('offers',
        sa.Column('id', postgresql.UUID(), primary_key=True),
        sa.Column('workspace_id', postgresql.UUID(), sa.ForeignKey('workspaces.id'), nullable=False),
        sa.Column('brand_id', postgresql.UUID(), sa.ForeignKey('brands.id'), nullable=True),
        sa.Column('offer_type', sa.String(32), nullable=False, server_default='product'),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        # ... 其余字段同现有 model 定义
    )

    # 5. Knowledge Items
    # ...（同现有 schema 定义）

    # 6. Assets + AssetSlices + AssetProcessingJobs + AssetMetrics
    # ...（同现有 schema 定义）

    # 7. StrategyUnits + 关联表
    # ...（同现有 schema 定义）

    # 8. TopicPlans
    # ...（同现有 schema 定义）

    # 9. Creations
    # ...（同现有 schema 定义）

    # 10. BrandKits + Colors + Fonts + AssetLinks
    # ...（同现有 schema 定义）

    # 11. PublishingChannels + PublishingJobs
    # ...（同现有 schema 定义，新增 dam_review 适配器枚举）

    # 12. LLM/Media 配置
    # ...（同现有 schema 定义）

    # 13. MemoryEntries
    # ...（同现有 schema 定义）

    # 14. 配额/审计/任务
    # ...（同现有 schema 定义）

def downgrade():
    # 反向删除所有表
    pass  # 生产环境不需要回滚
```

> 实际SQL从现有alembic迁移脚本中逐表提取，压缩为一个初始迁移。
> 关键改动：
> - `merchants` → `workspaces`（含字段改名）
> - 新增 `brands` 表
> - `offers` 新增 `brand_id`
> - `assets` 新增 `media_file_id`

### 7.5 用户与认证架构（2026-05-26 确认）

> **决策**：Content 不维护自己的 users 表，不建 core schema。
>
> - `dam.users` + `dam.workspaces` + `dam.workspace_members` 物理在 DAM 的 PostgreSQL，是全局共享表
> - Content 域不存用户密码，JWT 本地验签（共享 `JWT_SECRET`）
> - Content 需要用户详情时调用 DAM 的 `/auth/verify` 接口
> - Content 维护自己的 `content.workspaces` 副本（lazy-load，首次请求时自动创建）
> - 原 openlucid 的 `content.users` 表**迁移时废弃，不迁移**

### 7.6 API限流方案

> 直接复用 openlucid 现有的 `app/libs/rate_limit.py`。
>
> ```python
> # 基于 SQLAlchemy + Redis（可选）的滑动窗口限流
> # 关键端点限流策略：
> POST /api/v1/content/auth/signin       → 5次/分钟/IP
> POST /api/v1/content/ai/*              → 按配额策略控制
> POST /api/v1/content/publish/*         → 10次/分钟/用户
> GET  /api/v1/content/assets/upload     → 按文件大小和配额控制
> ```

### 7.7 CORS配置

> **决策**: Nginx统一处理。
>
> ```nginx
> # nginx.conf
> server {
>     listen 80;
>
>     # Content前端
>     location /content/ {
>         alias /var/www/content/;
>         index index.html;
>     }
>
>     # Content API
>     location /api/v1/content/ {
>         proxy_pass http://content-api:8000;
>         proxy_set_header Host $host;
>         proxy_set_header X-Real-IP $remote_addr;
>     }
>
>     # DAM API
>     location /api/v1/dam/ {
>         proxy_pass http://dam-api:8000;
>         proxy_set_header Host $host;
>         proxy_set_header X-Real-IP $remote_addr;
>     }
>
>     # DAM前端
>     location /dam/ {
>         alias /var/www/dam/;
>         index index.html;
>     }
> }
> ```
>
> 所有请求经过同一个 Nginx 端口（80），不存在跨域问题。后端不需要配置 CORS。

### 7.8 健康检查和监控

> Content域在 `/health` 端点提供基础健康检查：
> ```json
> {
>   "status": "ok",
>   "version": "0.1.0",
>   "db": "connected",
>   "uptime_seconds": 3600
> }
> ```
>
> 监控指标（后续扩展）:
> - API请求延迟 P50/P95/P99
> - AI服务调用成功率
> - 数据库连接池使用率
> - 发布任务成功率

### 7.9 日志格式

```python
# 复用 openlucid 现有日志配置，统一格式
LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
# 示例:
# 2026-05-26 10:30:00 | INFO    | offer_service | Offer created: id=xxx
# 2026-05-26 10:30:01 | ERROR   | publish_job   | Publish failed: job_id=xxx
```

> 两个域各自独立日志，不强制统一日志收集。后续如有需要可接入 ELK/Loki。

### 7.10 前端构建与部署

```bash
# Content 前端（纯静态，无需构建）
# 直接复制 frontend/ 目录到部署环境
cp -r frontend/ /var/www/content/

# DAM 前端（纯静态，无需构建）
cp -r frontend/ /var/www/dam/

# 更新时只需替换文件，Nginx自动生效
# 不需要构建步骤，也不需要node_modules
```
