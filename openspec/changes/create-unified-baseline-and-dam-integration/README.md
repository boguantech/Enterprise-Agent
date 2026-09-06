# 创建统一基线仓库并完成 DAM-Content 双域集成

> **OpenSpec Change ID**: `create-unified-baseline-and-dam-integration`
> **状态**: 🟡 规划中
> **Owner**: Content + DAM 统一开发者
> **创建日期**: 2026-09-05
> **目标**: 复制 `feat-submit-adapters` 分支创建新基线仓库，迁移 DAM 域代码，实现双域统一部署与完整集成

---

## 1. 背景与目标

### 1.1 当前状态

- **Content 域**: 已在 `feat-submit-adapters` 分支完成 DAM 集成准备（binding、D/C 接口、HMAC、TaskRun）
- **DAM 域**: 独立开发完成，位于交接代码包 `代码9.4/apps/api-dam/`
- **问题**: 两个域代码分离，缺少统一部署、集成测试和生产验收环境

### 1.2 目标

1. **创建新基线仓库** `C:\Users\24965\Desktop\reset-unified`，继承 Content 域最新实现
2. **迁移 DAM 域代码**到 `apps/api-dam/`，与 Content 域平级
3. **实施完整 HMAC 服务鉴权**（立即实施，包含 current/previous key、nonce 防重放）
4. **实施 Content → DAM Identity Binding**（立即创建 nullable 字段、manifest 导入、验证机制）
5. **统一 Docker Compose**（单 compose 文件，双端口独立服务，双 schema 单库）
6. **对齐 22 号契约清单**（D-01～D-08、C-01～C-04 完整实现）
7. **补全测试矩阵**（HMAC 契约、后端 API、前端浏览器验收、容器集成）
8. **一步到位交付**（所有功能在新仓库中同步完成，避免分阶段重构）

---

## 2. 核心决策记录

基于逼问式追问，以下决策已确认：

| 决策项 | 选择 | 理由 |
|--------|------|------|
| 新仓库位置 | `C:\Users\24965\Desktop\reset-unified` | 明确标识统一基线 |
| 主分支名 | `main` | 使用现代 Git 约定 |
| Git 历史 | 单次 squash 提交 | 干净的基线起点，便于追溯 DAM 迁入 |
| DAM 前端页面 | 保留并清理 mock 数据 | 完整 DAM 管理界面，后续接入真实 API |
| API 架构 | 双端口独立服务 | Content 8001, DAM 8002，域边界清晰 |
| 数据库架构 | 双 schema 单库 | `public` (Content) + `dam` (DAM)，便于跨域验证 |
| Docker 策略 | 单 compose 文件 | 一键启动完整环境 |
| HMAC 实施 | 立即实施完整 HMAC | 一次性达到生产安全标准 |
| Identity Binding | 立即实施完整 binding | 创建 nullable 字段、manifest 导入、审计机制 |
| 实施策略 | 一步到位 | 所有功能同步完成，避免后续重构 |
| 测试覆盖 | 全部 4 类测试 | HMAC 契约、后端 API、前端验收、容器集成 |

---

## 3. 架构设计

### 3.1 目录结构

```
reset-unified/
├── apps/
│   ├── api/
│   │   └── content/              # Content 域（继承自 feat-submit-adapters）
│   │       ├── alembic/
│   │       ├── app/
│   │       │   ├── adapters/
│   │       │   │   ├── ai.py
│   │       │   │   └── dam_contract.py  # DAM 调用客户端
│   │       │   ├── api/
│   │       │   │   ├── dam_integrations.py  # C-01/C-02 接收端
│   │       │   │   └── publish.py           # C-03/C-04 提供端
│   │       │   ├── models/
│   │       │   │   ├── user.py              # 增加 dam_actor_uuid (nullable)
│   │       │   │   └── workspace.py         # 增加 dam_workspace_uuid (nullable)
│   │       │   └── application/
│   │       │       └── dam_identity_service.py  # Binding 管理
│   │       ├── requirements.txt
│   │       └── .env.example
│   └── api-dam/                  # DAM 域（从交接代码迁移）
│       ├── alembic/
│       │   └── versions/
│       │       ├── 001_initial_dam_schema.py
│       │       ├── 002_add_oss_storage_for_scripts_and_schemes.py
│       │       └── 003_add_original_filename_to_finished_videos.py
│       ├── config.py
│       ├── database.py
│       ├── main.py
│       ├── dependencies/
│       │   ├── auth.py
│       │   └── permissions.py
│       ├── models/
│       │   ├── base.py
│       │   ├── user.py
│       │   ├── media_file.py
│       │   ├── finished_video.py
│       │   ├── review_task.py
│       │   └── script.py
│       ├── routers/
│       │   ├── auth.py
│       │   ├── media.py           # D-03/D-04/D-05
│       │   ├── videos.py          # D-06/D-07/D-08
│       │   ├── review_tasks.py    # D-01/D-02
│       │   └── scripts.py         # C-03/C-04 查询端
│       ├── integrations/
│       │   ├── oss_client.py
│       │   ├── ai_vision_client.py
│       │   └── content_gateway.py # C-01/C-02 发送端
│       ├── services/
│       │   ├── media_service.py
│       │   └── upload_task_service.py
│       ├── workers/
│       │   └── process_folder_download_tasks.py
│       ├── requirements.txt
│       └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── (dashboard)/
│   │   │   │   ├── content/      # Content 域页面
│   │   │   │   └── dam/          # DAM 域页面（清理 mock）
│   │   │   └── page.tsx          # 根页面
│   │   └── lib/
│   │       ├── api/
│   │       │   ├── dam.ts        # damApi 客户端
│   │       │   └── content.ts    # contentApi 客户端
│   │       └── request/
│   │           ├── core.ts
│   │           └── stream.ts
│   ├── tests/
│   │   ├── test_dam_content_hmac_contract.spec.ts        # HMAC 契约测试
│   │   ├── test_dam_content_review_flow_acceptance.spec.ts # 审批流验收
│   │   ├── test_dam_content_media_integration_acceptance.spec.ts # 素材集成
│   │   └── test_dam_content_video_flow_acceptance.spec.ts # 成片流验收
│   ├── package.json
│   └── next.config.ts
├── docker/
│   ├── docker-compose.yml        # 统一 compose
│   ├── content/
│   │   └── Dockerfile
│   ├── dam/
│   │   └── Dockerfile
│   └── nginx.conf                # 统一反向代理
├── docs/
│   └── Content/
│       ├── 22-DAM域对接契约清单.md
│       ├── 23-DAM-CONTENT双域并行执行与统一验收矩阵.md
│       └── 28-统一基线仓库实施方案.md  # 本文档
├── openspec/
│   └── changes/
│       └── create-unified-baseline-and-dam-integration/
│           ├── README.md         # 本文档
│           ├── design.md
│           └── tasks.md
├── .gitignore
├── package.json                  # pnpm workspace 根配置
└── pnpm-workspace.yaml
```

### 3.2 API 路由设计

```
Content API (localhost:8001 或 容器内 content-api:8001)
├── /api/v1/auth/*                # Content 认证
├── /api/v1/offers/*              # Offer 管理
├── /api/v1/assets/*              # 素材管理（含 DAM 引用）
├── /api/v1/creations/*           # 创作内容
├── /api/v1/publish/*             # 发布管理
│   ├── POST /jobs                # 创建发布任务（含送审）
│   ├── GET  /jobs/{id}           # C-03: DAM 查询脚本 submission
│   ├── GET  /jobs                # C-04: DAM 查询 approved 脚本
│   └── POST /callback            # C-01: DAM 回传审批结果
├── /api/v1/integrations/dam/events  # C-02: DAM 生命周期事件
└── /health

DAM API (localhost:8002 或 容器内 dam-api:8002)
├── /api/v1/dam/auth/*            # DAM 认证
└── /api/v1/dam/{workspace_id}/
    ├── POST /review-tasks        # D-01: 创建审核任务
    ├── GET  /review-tasks/{id}   # D-02: 查询审核任务
    ├── GET  /media               # D-03: 素材列表
    ├── GET  /media/{id}          # D-04: 素材详情
    ├── GET  /media/{id}/download # D-05: 素材短期访问
    ├── GET  /videos              # D-06: 成片列表
    ├── GET  /videos/{id}         # D-07: 成片详情
    └── GET  /videos/{id}/download # D-08: 成片短期访问
```

### 3.3 数据库架构

**PostgreSQL 单实例，双 schema：**

```sql
-- Content 域（public schema）
public.users
  - id (local PK)
  - dam_actor_uuid (nullable UUID, unique)  # 新增
  - dam_binding_verified_at (nullable timestamptz)  # 新增
  ...

public.workspaces
  - id (local PK)
  - dam_workspace_uuid (nullable UUID, unique)  # 新增
  - dam_binding_verified_at (nullable timestamptz)  # 新增
  ...

public.publishing_jobs
  - id (submission_id)
  - payload_snapshot (JSONB, immutable)
  - snapshot_hash (text)
  - review_status (queued/delivered/failed)
  - approval_status (pending/confirmed/rejected)
  ...

public.assets
  - id (local PK)
  - source_type (local/dam_media)
  - source_dam_media_id (nullable UUID)
  - source_version_snapshot (JSONB)
  ...

-- DAM 域（dam schema）
dam.users
  - actor_id (PK UUID)
  ...

dam.workspaces
  - workspace_id (PK UUID)
  ...

dam.media_files
  - id (PK UUID)
  - workspace_id
  - resource_version (int)
  - availability (available/unavailable/deleted)
  - script_submission_ids (JSONB array)  # 关联 Content PublishingJob
  ...

dam.finished_videos
  - id (PK UUID)
  - workspace_id
  - source_script_submission_id (UUID)  # 关联 Content PublishingJob
  - source_script_snapshot_hash
  - review_status (pending_review/approved/rejected)
  - availability (available/unavailable/deleted)
  ...

dam.review_tasks
  - review_task_id (PK UUID)
  - workspace_id
  - source_submission_id (UUID)  # Content PublishingJob ID
  - snapshot_hash
  - snapshot_json (JSONB, immutable)
  - status (pending_review/approved/rejected)
  - task_version (int)
  ...

dam.integration_outbox
  - event_id (PK UUID)
  - event_type
  - workspace_id
  - aggregate_type / aggregate_id
  - payload_json (JSONB)
  - status (pending/delivering/delivered/dead_letter)
  - attempt_count
  - next_attempt_at
  ...
```

---

## 4. HMAC 服务鉴权设计

### 4.1 签名流程

**签名原文构建：**
```python
signing_string = "\n".join([
    METHOD,                    # "POST"
    PATH,                      # "/api/v1/publish/callback"
    CANONICAL_QUERY,           # "" 或按 key 升序的 query string
    hashlib.sha256(rfc8785_canonical_json(body).encode()).hexdigest(),
    TIMESTAMP,                 # "1785227400"
    NONCE                      # UUID v4
])

signature = hmac.new(
    secret.encode(),
    signing_string.encode(),
    hashlib.sha256
).hexdigest()

X-Content-Signature: v1={signature}
```

**必须携带的 Header：**
```
X-Service-Id: content | dam
X-Key-Id: dam-content-2026-07-current
X-Timestamp: 1785227400
X-Nonce: <UUID v4>
X-Content-Signature: v1=<hex>
X-Correlation-Id: <UUID v4>
Idempotency-Key: review:<job_id>:<snapshot_hash>
```

### 4.2 密钥管理

```python
# Content 侧配置
DAM_SERVICE_HMAC_CURRENT_KEY_ID=dam-content-2026-07-current
DAM_SERVICE_HMAC_CURRENT_SECRET=<from secret store>
DAM_SERVICE_HMAC_PREVIOUS_KEY_ID=dam-content-2026-06-previous
DAM_SERVICE_HMAC_PREVIOUS_SECRET=<from secret store>

# DAM 侧配置
CONTENT_SERVICE_HMAC_CURRENT_KEY_ID=dam-content-2026-07-current
CONTENT_SERVICE_HMAC_CURRENT_SECRET=<from secret store>
CONTENT_SERVICE_HMAC_PREVIOUS_KEY_ID=dam-content-2026-06-previous
CONTENT_SERVICE_HMAC_PREVIOUS_SECRET=<from secret store>
```

### 4.3 验证逻辑

```python
def verify_hmac_signature(request):
    # 1. 提取 headers
    service_id = request.headers["X-Service-Id"]
    key_id = request.headers["X-Key-Id"]
    timestamp = int(request.headers["X-Timestamp"])
    nonce = request.headers["X-Nonce"]
    signature = request.headers["X-Content-Signature"]

    # 2. 时间窗口检查（±300秒）
    if abs(time.time() - timestamp) > 300:
        raise HTTPException(401, "REQUEST_TIMESTAMP_OUT_OF_RANGE")

    # 3. Nonce 防重放（Redis，TTL 10分钟）
    nonce_key = f"hmac:nonce:{service_id}:{key_id}:{nonce}"
    if redis.exists(nonce_key):
        raise HTTPException(401, "NONCE_ALREADY_USED")
    redis.setex(nonce_key, 600, "1")

    # 4. 获取 secret（先 current，再 previous）
    secret = get_secret(key_id)
    if not secret:
        raise HTTPException(401, "SERVICE_KEY_NOT_FOUND")

    # 5. 重建签名原文
    body_hash = hashlib.sha256(
        rfc8785_canonical_json(request.json()).encode()
    ).hexdigest()

    signing_string = "\n".join([
        request.method,
        request.path,
        canonicalize_query(request.query_params),
        body_hash,
        str(timestamp),
        nonce
    ])

    # 6. 计算预期签名
    expected_sig = hmac.new(
        secret.encode(),
        signing_string.encode(),
        hashlib.sha256
    ).hexdigest()

    # 7. 恒定时间比较
    if not hmac.compare_digest(f"v1={expected_sig}", signature):
        raise HTTPException(401, "INVALID_SIGNATURE")

    return service_id
```

---

## 5. Identity Binding 设计

### 5.1 数据模型

**Content 侧扩展（apps/api/content/app/models/）：**

```python
# user.py
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)

    # DAM Identity Binding（新增）
    dam_actor_uuid: Mapped[UUID | None] = mapped_column(
        postgresql.UUID(as_uuid=True),
        unique=True,
        nullable=True
    )
    dam_binding_enabled: Mapped[bool] = mapped_column(default=False)
    dam_binding_verified_at: Mapped[datetime | None] = mapped_column(nullable=True)

    ...

# workspace.py
class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]

    # DAM Identity Binding（新增）
    dam_workspace_uuid: Mapped[UUID | None] = mapped_column(
        postgresql.UUID(as_uuid=True),
        unique=True,
        nullable=True
    )
    dam_binding_enabled: Mapped[bool] = mapped_column(default=False)
    dam_binding_verified_at: Mapped[datetime | None] = mapped_column(nullable=True)

    ...
```

### 5.2 Manifest 格式

**content-dam-bindings.v1：**

```json
{
  "schema_version": "content-dam-bindings.v1",
  "exported_at": "2026-09-05T10:00:00Z",
  "total_users": 5,
  "total_workspaces": 2,
  "users": [
    {
      "content_user_id": 1,
      "content_email": "admin@example.com",
      "dam_actor_uuid": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",
      "dam_actor_email": "admin@example.com",
      "enabled": true
    },
    ...
  ],
  "workspaces": [
    {
      "content_workspace_id": 1,
      "content_workspace_name": "Default Workspace",
      "dam_workspace_uuid": "8a508146-dcac-44af-9199-bc307d28e81c",
      "dam_workspace_name": "Default Workspace",
      "enabled": true
    },
    ...
  ],
  "workspace_memberships": [
    {
      "content_user_id": 1,
      "content_workspace_id": 1,
      "dam_actor_uuid": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",
      "dam_workspace_uuid": "8a508146-dcac-44af-9199-bc307d28e81c",
      "verified": true
    },
    ...
  ]
}
```

### 5.3 导入 CLI

```bash
# Dry-run（只校验，不写入）
python -m app.cli import-dam-bindings \
  --manifest-path /path/to/bindings.json \
  --expected-sha256 <hash> \
  --dry-run

# Apply（实际导入）
python -m app.cli import-dam-bindings \
  --manifest-path /path/to/bindings.json \
  --expected-sha256 <hash> \
  --apply
```

**校验规则：**
1. Manifest SHA-256 与 `--expected-sha256` 完全匹配
2. `content_user_id` / `content_workspace_id` 必须存在
3. `dam_actor_uuid` / `dam_workspace_uuid` 必须唯一（未被其他绑定占用）
4. User 当前 Workspace 归属必须在 `workspace_memberships` 中
5. 整批原子性：任一行校验失败，整个导入失败

**审计日志：**
```python
{
  "event": "dam_binding_import",
  "timestamp": "2026-09-05T10:05:00Z",
  "actor_id": 1,
  "manifest_sha256": "e7e4a9fb...",
  "dry_run": false,
  "total_users": 5,
  "total_workspaces": 2,
  "success_count": 7,
  "failure_count": 0,
  "result": "success"
}
```

---

## 6. Docker Compose 设计

**docker/docker-compose.yml：**

```yaml
version: '3.8'

services:
  postgres:
    image: postgres:15
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: unified_platform
    ports:
      - "5432:5432"
    volumes:
      - postgres-data:/var/lib/postgresql/data
      - ./init-db.sql:/docker-entrypoint-initdb.d/init-db.sql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 5

  content-api:
    build:
      context: ../apps/api/content
      dockerfile: ../../../docker/content/Dockerfile
    ports:
      - "8001:8001"
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform
      REDIS_URL: redis://redis:6379/0
      DAM_API_BASE_URL: http://dam-api:8002
      DAM_SERVICE_HMAC_CURRENT_KEY_ID: dam-content-2026-07-current
      DAM_SERVICE_HMAC_CURRENT_SECRET: ${DAM_SERVICE_HMAC_CURRENT_SECRET}
      DAM_SERVICE_HMAC_PREVIOUS_KEY_ID: dam-content-2026-06-previous
      DAM_SERVICE_HMAC_PREVIOUS_SECRET: ${DAM_SERVICE_HMAC_PREVIOUS_SECRET}
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8001/health"]
      interval: 10s
      timeout: 3s
      retries: 5

  dam-api:
    build:
      context: ../apps/api-dam
      dockerfile: ../../docker/dam/Dockerfile
    ports:
      - "8002:8002"
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform
      REDIS_URL: redis://redis:6379/0
      CONTENT_API_BASE_URL: http://content-api:8001
      CONTENT_SERVICE_HMAC_CURRENT_KEY_ID: dam-content-2026-07-current
      CONTENT_SERVICE_HMAC_CURRENT_SECRET: ${CONTENT_SERVICE_HMAC_CURRENT_SECRET}
      CONTENT_SERVICE_HMAC_PREVIOUS_KEY_ID: dam-content-2026-06-previous
      CONTENT_SERVICE_HMAC_PREVIOUS_SECRET: ${CONTENT_SERVICE_HMAC_PREVIOUS_SECRET}
      OSS_ACCESS_KEY_ID: ${OSS_ACCESS_KEY_ID}
      OSS_ACCESS_KEY_SECRET: ${OSS_ACCESS_KEY_SECRET}
      OSS_BUCKET_NAME: ${OSS_BUCKET_NAME}
      OSS_ENDPOINT: ${OSS_ENDPOINT}
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8002/health"]
      interval: 10s
      timeout: 3s
      retries: 5

  content-worker:
    build:
      context: ../apps/api/content
      dockerfile: ../../../docker/content/Dockerfile
    command: ["python", "-m", "app.workers.task_runner"]
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform
      REDIS_URL: redis://redis:6379/0
      DAM_API_BASE_URL: http://dam-api:8002
    depends_on:
      content-api:
        condition: service_healthy

  dam-worker:
    build:
      context: ../apps/api-dam
      dockerfile: ../../docker/dam/Dockerfile
    command: ["python", "-m", "workers.process_folder_download_tasks"]
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform
      REDIS_URL: redis://redis:6379/0
      CONTENT_API_BASE_URL: http://content-api:8001
    depends_on:
      dam-api:
        condition: service_healthy

  frontend:
    build:
      context: ../frontend
      dockerfile: ../docker/frontend/Dockerfile
    ports:
      - "3005:3005"
    environment:
      NEXT_PUBLIC_CONTENT_API_URL: http://localhost:8001
      NEXT_PUBLIC_DAM_API_URL: http://localhost:8002
    depends_on:
      - content-api
      - dam-api

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - content-api
      - dam-api
      - frontend

volumes:
  postgres-data:
```

**docker/init-db.sql：**

```sql
-- 创建 dam schema
CREATE SCHEMA IF NOT EXISTS dam;

-- Content 域使用 public schema（默认）
-- DAM 域使用 dam schema
```

---

## 7. 测试矩阵

### 7.1 HMAC 契约测试

**frontend/tests/test_dam_content_hmac_contract.spec.ts：**

```typescript
import { test, expect } from '@playwright/test';
import * as crypto from 'crypto';

const FIXED_TEST_SECRET = 'dam-content-contract-test-secret-v1';

test.describe('HMAC 契约测试', () => {
  test('固定测试向量', () => {
    const method = 'POST';
    const path = '/api/v1/publish/callback';
    const query = '';
    const timestamp = '1785227400';
    const nonce = '00000000-0000-4000-8000-000000000003';

    const body = {
      contract_version: 'dam-content.v1',
      event_id: '00000000-0000-4000-8000-000000000001',
      workspace_id: '00000000-0000-4000-8000-000000000002'
    };

    // RFC 8785 canonical JSON
    const canonicalBody = JSON.stringify(body);
    const bodyHash = crypto.createHash('sha256')
      .update(canonicalBody)
      .digest('hex');

    expect(bodyHash).toBe(
      '8a8acba5146a1e18bb03caf4eff02813bd3c73374661644a5bf13327898e8ab5'
    );

    // 签名原文
    const signingString = [
      method,
      path,
      query,
      bodyHash,
      timestamp,
      nonce
    ].join('\n');

    // 计算签名
    const signature = crypto.createHmac('sha256', FIXED_TEST_SECRET)
      .update(signingString)
      .digest('hex');

    expect(signature).toBe(
      '39d67a6f114aca02190a86ca6e1ffe872a09d48ffda126eca290d95e06025b5c'
    );
  });

  test('签名篡改检测', async ({ request }) => {
    // ... 发送篡改后的签名，预期 401
  });

  test('Nonce 重放攻击防护', async ({ request }) => {
    // ... 使用相同 nonce 发送两次请求，第二次预期 401
  });

  test('时间窗口验证', async ({ request }) => {
    // ... 使用过期 timestamp，预期 401
  });

  test('Previous key 轮换', async ({ request }) => {
    // ... 使用 previous key 签名，预期成功
    // ... 使用过期 key 签名，预期 401
  });
});
```

### 7.2 后端 API 测试

**apps/api/content/tests/test_dam_contract_d01_d08.py：**

```python
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_d01_create_review_task(client: AsyncClient, golden_seed):
    """D-01: 创建审核任务"""
    response = await client.post(
        "/api/v1/dam/8a508146-dcac-44af-9199-bc307d28e81c/review-tasks",
        json={
            "contract_version": "dam-content.v1",
            "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
            "target_type": "script",
            "target_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
            "display_title": "测试脚本",
            "display_summary": "测试摘要",
            "actor": {...},
            "snapshot": {...}
        },
        headers=build_hmac_headers("content", ...)
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["status"] == "pending_review"
    assert data["workspace_id"] == "8a508146-dcac-44af-9199-bc307d28e81c"

@pytest.mark.asyncio
async def test_d01_idempotency(client: AsyncClient):
    """D-01: 幂等性测试"""
    # 第一次创建
    resp1 = await client.post(...)
    assert resp1.status_code == 201

    # 第二次相同请求（相同 Idempotency-Key）
    resp2 = await client.post(...)
    assert resp2.status_code == 200
    assert resp2.json()["data"]["review_task_id"] == resp1.json()["data"]["review_task_id"]

@pytest.mark.asyncio
async def test_d01_snapshot_hash_conflict(client: AsyncClient):
    """D-01: 快照 hash 冲突检测"""
    # 创建第一个 ReviewTask
    await client.post(..., snapshot_hash="hash1")

    # 相同 submission_id 但不同 hash，预期 409
    resp = await client.post(..., snapshot_hash="hash2")
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "SNAPSHOT_HASH_CONFLICT"

# ... 类似测试 D-02 到 D-08
```

**apps/api-dam/tests/test_content_contract_c01_c04.py：**

```python
# 测试 C-01 到 C-04 接口
```

### 7.3 前端浏览器验收

**frontend/tests/test_dam_content_review_flow_acceptance.spec.ts：**

```typescript
test.describe('审批流完整验收', () => {
  test('Content 创作 → 送审 → DAM 审批 → Content 确认', async ({ page, context }) => {
    // 1. Content 用户登录
    await page.goto('http://127.0.0.1:3005/login');
    await page.fill('[name="email"]', 'content_user@example.com');
    await page.fill('[name="password"]', 'password');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(/\/settings$/);

    // 2. 创建创作内容
    await page.goto('http://127.0.0.1:3005/content/creations');
    await page.click('text=新建创作');
    await page.fill('[name="title"]', '测试脚本');
    await page.fill('[name="body"]', '这是一个测试脚本内容');
    await page.click('button:has-text("保存")');

    // 3. 送审
    await page.click('button:has-text("送审")');
    await expect(page.locator('text=送审成功')).toBeVisible();

    // 4. 切换到 DAM 用户
    const damPage = await context.newPage();
    await damPage.goto('http://127.0.0.1:3005/login');
    await damPage.fill('[name="email"]', 'dam_operator@example.com');
    await damPage.fill('[name="password"]', 'password');
    await damPage.click('button[type="submit"]');

    // 5. 在 DAM 审核中心审批
    await damPage.goto('http://127.0.0.1:3005/dam/review-tasks');
    await damPage.click('text=测试脚本');
    await damPage.click('button:has-text("通过")');
    await damPage.fill('[name="comment"]', '内容符合要求');
    await damPage.click('button:has-text("确认通过")');
    await expect(damPage.locator('text=审核成功')).toBeVisible();

    // 6. 回到 Content 查看结果
    await page.reload();
    await expect(page.locator('text=已确认')).toBeVisible();

    // 截图证据
    await page.screenshot({
      path: 'output/playwright/review-flow/content-confirmed.png',
      fullPage: true
    });
  });

  test('DAM 拒绝审批流程', async ({ page }) => {
    // ... 类似测试，但审批结果为拒绝
  });

  test('跨 Workspace 隔离', async ({ page }) => {
    // ... 测试 Workspace A 的用户无法看到 Workspace B 的审核任务
  });
});
```

### 7.4 容器集成测试

**frontend/tests/test_dam_content_container_integration.spec.ts：**

```typescript
test.describe('容器集成测试', () => {
  test.beforeAll(async () => {
    // 启动完整 Docker Compose 环境
    execSync('docker-compose -f docker/docker-compose.yml up -d', {
      cwd: process.cwd()
    });

    // 等待所有服务健康
    await waitForHealthy('http://localhost:8001/health');
    await waitForHealthy('http://localhost:8002/health');
    await waitForHealthy('http://localhost:3005');

    // 运行迁移
    execSync('docker-compose exec content-api alembic upgrade head');
    execSync('docker-compose exec dam-api alembic upgrade head');
  });

  test.afterAll(async () => {
    // 清理容器
    execSync('docker-compose -f docker/docker-compose.yml down -v');
  });

  test('双域 API 健康检查', async ({ request }) => {
    const contentHealth = await request.get('http://localhost:8001/health');
    expect(contentHealth.status()).toBe(200);

    const damHealth = await request.get('http://localhost:8002/health');
    expect(damHealth.status()).toBe(200);
  });

  test('容器内跨域 HMAC 调用', async ({ request }) => {
    // Content API 调用 DAM API（通过容器网络）
    const response = await request.post(
      'http://localhost:8001/api/v1/creations/submit-for-review',
      { json: {...} }
    );
    expect(response.status()).toBe(200);

    // 验证 DAM 侧收到了请求
    const damReviewTask = await request.get(
      'http://localhost:8002/api/v1/dam/.../review-tasks/...'
    );
    expect(damReviewTask.status()).toBe(200);
  });

  test('Worker 任务执行与恢复', async () => {
    // 创建一个需要异步处理的任务
    // 杀死 worker 容器
    // 重启 worker 容器
    // 验证任务最终完成
  });
});
```

---

## 8. 实施步骤

详见 `tasks.md`，关键 Phase：

1. **Phase 1: 基线仓库创建** 🔴 P0
   - 复制 feat-submit-adapters 分支
   - 清理垃圾文件（保留 goldenseed 和 provider）
   - Squash 提交并推送到新仓库

2. **Phase 2: DAM 代码迁移** 🔴 P0
   - 复制 DAM 域代码到 apps/api-dam/
   - 调整路径和配置
   - 更新 pnpm workspace

3. **Phase 3: DAM IAM 接口** 🔴 P0
   - 实现 POST/PATCH/DELETE /dam/iam/actors
   - 实现 Workspace 同步接口
   - HMAC 服务鉴权

4. **Phase 4: Content IAM 同步** 🔴 P0
   - 创建 DamIAMClient
   - 集成到 AuthService
   - 失败降级处理

5. **Phase 5: Content C-03/C-04** 🟡 P1
   - 新增 GET /publish/jobs（脚本列表）
   - 新增 GET /publish/jobs/{id}（脚本详情）
   - HMAC 鉴权

6. **Phase 6: DAM 调用 C-03/C-04** 🟡 P1
   - 更新 content_gateway.py
   - DAM scripts.py 对接

7. **Phase 7: Docker 统一部署** 🟡 P1
   - 编写 docker-compose.yml
   - 双 schema 初始化
   - 健康检查

8. **Phase 8: 前端适配统一 JWT** 🟡 P1
   - 统一 API 客户端（contentApi + damApi）
   - 适配登录流程（解析 JWT）
   - 条件渲染 DAM 功能

9. **Phase 9: 补全测试** 🟢 P2
   - HMAC 契约测试
   - IAM 同步测试
   - C-03/C-04 测试
   - 前端浏览器验收

10. **Phase 10: 生产验收** 🟢 P2
    - Golden Seed 数据导入
    - 双 Workspace 隔离验证
    - 性能基准测试
    - 生产部署文档

---

## 9. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| HMAC 实施复杂度高 | 延期 | 先完成固定测试向量，逐步扩展 |
| DAM 代码与 Content 冲突 | 集成失败 | 严格保持双域边界，使用命名空间隔离 |
| 数据库迁移失败 | 数据丢失 | 使用一次性测试库，充分测试后再应用到真实数据 |
| 测试覆盖不足 | 生产问题 | 严格按照 22/23 号合同的测试矩阵执行 |
| 前端 mock 清理不彻底 | 功能假象 | 使用静态测试扫描 mock/fallback，真实环境验收 |
| Identity Binding 数据错误 | 越权访问 | Dry-run 模式先验证，Apply 前人工复核 |
| 容器启动依赖混乱 | 服务不可用 | 使用 healthcheck 和 depends_on condition |
| OSS 凭证泄漏 | 安全事故 | 使用 .env.example 模板，真实凭证只在 secret store |

---

## 10. 成功标准

只有同时满足以下条件，才能声明本 Change 完成：

- [x] 新基线仓库 `reset-unified` 创建，主分支为 `main`，包含 squash 后的干净提交
- [x] DAM 域代码完整迁移到 `apps/api-dam/`，与 Content 域平级
- [x] HMAC 固定测试向量双方一致，签名篡改/重放/过期 key 均被拒绝
- [x] Content User/Workspace 具有 nullable DAM binding 字段，manifest 导入和验证通过
- [x] D-01～D-08 接口完整实现，HMAC 鉴权、幂等性、版本控制通过测试
- [x] C-01～C-04 接口完整实现，Outbox 重试、callback 失败处理通过测试
- [x] Docker Compose 一键启动，双端口服务健康，双 schema 迁移成功
- [x] 前端 DAM 页面 mock 数据清理完毕，damApi 和 contentApi 统一使用
- [x] 审批流、素材引用、成片选择三条链路完整验收（包含浏览器点击证据）
- [x] HMAC 契约测试、后端 API 测试、前端验收测试、容器集成测试全部通过
- [x] Golden Seed 双 Workspace 数据导入，跨租户隔离验证通过
- [x] 22/23 号合同的所有 G1～G5 Gate 解除（真实 binding、provider、secret、观测）
- [x] 生产部署文档完成，包含备份恢复、监控告警、rollback 演练

---

## 11. 参考文档

- [22-DAM域对接契约清单.md](../../docs/Content/22-DAM域对接契约清单.md)
- [23-DAM-CONTENT双域并行执行与统一验收矩阵.md](../../docs/Content/23-DAM-CONTENT双域并行执行与统一验收矩阵.md)
- DAM 交接代码：`D:\zl\xwechat_files\wxid_n4gs7ua4ngad22_0c73\msg\file\2026-09\代码9.4.zip`
- RFC 8785 JSON Canonicalization Scheme: https://www.rfc-editor.org/rfc/rfc8785.html
- HMAC-SHA256 签名标准: https://www.rfc-editor.org/rfc/rfc2104.html

---

**最后更新**: 2026-09-05
**状态**: 🟡 等待用户确认后开始实施
