# 统一基线仓库技术设计

> **Change ID**: `create-unified-baseline-and-dam-integration`
> **设计版本**: v1.0
> **最后更新**: 2026-09-05

---

## 1. 架构概览

### 1.1 双域统一部署

```
┌─────────────────────────────────────────────────────────────┐
│                    统一基线仓库 (reset-unified)                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  apps/                                                      │
│  ├── api/content/        ← Content 域 (8001)               │
│  │   ├── app/                                              │
│  │   │   ├── models/     (public schema)                   │
│  │   │   ├── api/                                          │
│  │   │   │   ├── publish.py     (C-01/C-03/C-04)          │
│  │   │   │   └── dam_integrations.py (C-02)               │
│  │   │   ├── adapters/                                     │
│  │   │   │   └── dam_contract.py (DAM 调用客户端)          │
│  │   │   └── application/                                  │
│  │   │       └── dam_identity_service.py (IAM 同步)        │
│  │   └── alembic/       (public.alembic_version)          │
│  │                                                          │
│  └── api-dam/           ← DAM 域 (8002)                    │
│      ├── models/        (dam schema)                       │
│      ├── routers/                                          │
│      │   ├── auth.py                                       │
│      │   ├── iam.py     (新增: Actor/Workspace 管理)       │
│      │   ├── review_tasks.py  (D-01/D-02)                 │
│      │   ├── media.py         (D-03/D-04/D-05)            │
│      │   └── videos.py        (D-06/D-07/D-08)            │
│      ├── integrations/                                     │
│      │   └── content_gateway.py (Content 回调客户端)       │
│      └── alembic/       (dam.alembic_version)             │
│                                                            │
│  frontend/              ← Next.js 前端 (3005)              │
│  ├── src/lib/api/                                         │
│  │   ├── dam.ts         (damApi 客户端)                   │
│  │   └── content.ts     (contentApi 客户端)               │
│  └── tests/             (验收测试)                         │
│                                                            │
│  docker/                                                   │
│  └── docker-compose.yml (单 compose 启动完整环境)          │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 数据库架构

```
PostgreSQL 单实例
├── public schema (Content 域)
│   ├── users
│   │   ├── id (UUID, PK)
│   │   ├── email
│   │   ├── hashed_password
│   │   ├── content_role
│   │   ├── content_enabled
│   │   ├── dam_actor_id (UUID, nullable, unique) ← binding
│   │   ├── dam_binding_enabled
│   │   └── dam_binding_verified_at
│   ├── workspaces
│   │   ├── id (UUID, PK)
│   │   ├── name
│   │   ├── dam_workspace_id (UUID, nullable, unique) ← binding
│   │   ├── dam_binding_enabled
│   │   └── dam_binding_verified_at
│   ├── publishing_jobs (脚本)
│   ├── assets (素材引用)
│   └── alembic_version
│
└── dam schema (DAM 域)
    ├── users (actors)
    │   ├── id (UUID, PK)
    │   ├── email
    │   ├── hashed_password
    │   └── ...
    ├── workspaces
    │   ├── id (UUID, PK)
    │   └── name
    ├── workspace_members
    │   ├── user_id → dam.users.id
    │   ├── workspace_id → dam.workspaces.id
    │   ├── dam_role
    │   └── content_role ← 预留字段
    ├── review_tasks
    ├── media_files
    ├── finished_videos
    └── alembic_version
```

---

## 2. 统一认证与 IAM 同步

### 2.1 统一登录流程

```
┌────────┐     ① POST /auth/login          ┌─────────┐
│ 前端   │────────────────────────────────>│ Content │
│        │     {email, password}            │  Auth   │
│        │                                  └────┬────┘
│        │                                       │
│        │                                       │ ② 验证密码
│        │                                       │
│        │     ③ 签发 JWT                       │
│        │<──────────────────────────────────────┘
│        │     {sub: content_user_id,
│        │      content_role,
│        │      dam_actor_id,        ← 如果已绑定
│        │      dam_binding_enabled,
│        │      workspace_id,
│        │      dam_workspace_id}
│        │
│        │     ④ 访问 Content API
│        │─────────────────────────────────> Content
│        │     Authorization: Bearer <JWT>
│        │
│        │     ⑤ 访问 DAM API
│        │─────────────────────────────────> DAM
│        │     Authorization: Bearer <JWT>
│        │                                   (DAM 验证 JWT 中的
│        │                                    dam_actor_id)
└────────┘
```

### 2.2 JWT Payload 结构

```json
{
  "sub": "f47ac10b-58cc-4372-a567-0e02b2c3d479",  // content_user.id
  "email": "user@example.com",
  "content_role": "content_user",
  "content_enabled": true,
  "dam_actor_id": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",  // 如果已绑定
  "dam_binding_enabled": true,
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "dam_workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "iat": 1693900800,
  "exp": 1693929600
}
```

### 2.3 DAM 验证 JWT

```python
# apps/api-dam/dependencies/auth.py

async def verify_content_jwt(
    authorization: str = Header(...),
    db: AsyncSession = Depends(get_db),
):
    """验证 Content 签发的 JWT"""
    token = authorization.replace("Bearer ", "")

    # 使用共享密钥验证
    payload = jwt.decode(
        token,
        settings.JWT_SECRET,  # 与 Content 相同
        algorithms=[settings.JWT_ALGORITHM],
    )

    dam_actor_id = payload.get("dam_actor_id")
    if not dam_actor_id:
        raise HTTPException(
            status_code=403,
            detail="User is not bound to DAM actor",
        )

    if not payload.get("dam_binding_enabled"):
        raise HTTPException(
            status_code=403,
            detail="DAM binding is not enabled",
        )

    # 查询 DAM Actor
    actor = await db.get(User, UUID(dam_actor_id))
    if not actor:
        raise HTTPException(
            status_code=403,
            detail="DAM actor not found",
        )

    return actor
```

### 2.4 IAM 实时同步流程

#### 用户创建同步

```
┌────────┐   ① POST /auth/register      ┌─────────┐
│ 前端   │──────────────────────────────>│ Content │
│        │   {email, password}            │         │
└────────┘                                └────┬────┘
                                               │
                                               │ ② 创建 public.users
                                               │
                                               ▼
                                          ┌─────────┐
                                          │Content  │
                                          │User Svc │
                                          └────┬────┘
                                               │
                                               │ ③ 调用 DAM IAM (HMAC)
                                               │
                                               ▼
┌──────────────────────────────────────────────────────────┐
│ POST /dam/iam/actors                                     │
│ {                                                        │
│   "email": "user@example.com",                          │
│   "origin_domain": "content",                           │
│   "content_user_id": "f47ac10b...",                     │
│   "workspace_id": "8a508146...",                        │
│   "content_role": "content_user"                        │
│ }                                                        │
└──────────────────────────────────────────────────────────┘
                                               │
                                               ▼
                                          ┌─────────┐
                                          │   DAM   │
                                          │ IAM Svc │
                                          └────┬────┘
                                               │
                                               │ ④ 创建 dam.users
                                               │ ⑤ 创建 dam.workspace_members
                                               │
                                               │ ⑥ 返回 actor_id
                                               ▼
                                          ┌─────────┐
                                          │ Content │
                                          │User Svc │
                                          └────┬────┘
                                               │
                                               │ ⑦ 更新 user.dam_actor_id
                                               │ ⑧ 更新 dam_binding_enabled
                                               │
                                               ▼
                                          返回包含
                                          dam_actor_id
                                          的 JWT
```

#### 失败处理

```python
# apps/api/content/app/application/auth_service.py

async def register_user(email, password):
    # 1. 创建 Content 用户（事务）
    async with db.begin():
        user = User(email=email, hashed_password=hash(password))
        db.add(user)
        await db.flush()  # 获取 user.id

        # 2. 尝试同步到 DAM（幂等）
        try:
            dam_actor = await dam_iam_client.create_actor(
                email=email,
                content_user_id=user.id,
                workspace_id=user.workspace_id,
            )
            user.dam_actor_id = dam_actor.id
            user.dam_binding_enabled = True
            user.dam_binding_verified_at = datetime.utcnow()
        except DamIAMError as e:
            logger.warning(
                "DAM IAM sync failed during user creation",
                extra={"content_user_id": user.id, "error": str(e)},
            )
            # DAM 不可用时，允许 Content 用户创建成功
            # dam_actor_id 保持 NULL
            # 后续可通过管理接口补充绑定

        await db.commit()

    return user
```

---

## 3. DAM IAM 接口设计

### 3.1 新增接口清单

| 接口 | 方法 | 路径 | 说明 |
|------|------|------|------|
| IAM-01 | POST | `/dam/iam/actors` | 创建 Actor（用户） |
| IAM-02 | PATCH | `/dam/iam/actors/{actor_id}` | 更新 Actor |
| IAM-03 | DELETE | `/dam/iam/actors/{actor_id}` | 删除 Actor |
| IAM-04 | POST | `/dam/iam/workspaces` | 创建 Workspace |
| IAM-05 | PATCH | `/dam/iam/workspaces/{workspace_id}` | 更新 Workspace |
| IAM-06 | DELETE | `/dam/iam/workspaces/{workspace_id}` | 删除 Workspace |

**鉴权**: 所有 IAM 接口必须使用 HMAC 服务鉴权（`X-Service-Id: content`）

### 3.2 IAM-01: 创建 Actor

**请求**:

```http
POST /dam/iam/actors HTTP/1.1
Host: dam-api:8002
Content-Type: application/json
X-Service-Id: content
X-Key-Id: dam-content-2026-09-current
X-Timestamp: 1693900800
X-Nonce: 550e8400-e29b-41d4-a716-446655440000
X-Content-Signature: v1=<HMAC-SHA256>
X-Correlation-Id: 948fef01-f552-4a42-bc3e-ad0e3aafc3fa
Idempotency-Key: actor:create:f47ac10b-58cc-4372-a567-0e02b2c3d479

{
  "contract_version": "dam-content.v1",
  "origin_domain": "content",
  "content_user_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "email": "user@example.com",
  "display_name": "张三",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "content_role": "content_user"
}
```

**响应**:

```json
{
  "data": {
    "actor_id": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",
    "email": "user@example.com",
    "created_at": "2023-09-05T08:00:00Z"
  },
  "meta": {
    "request_id": "123e4567-e89b-12d3-a456-426614174000",
    "contract_version": "dam-content.v1"
  }
}
```

**幂等性**: 如果 `content_user_id` 已存在，返回已有的 `actor_id`（200 OK）

### 3.3 IAM-02: 更新 Actor

**请求**:

```http
PATCH /dam/iam/actors/49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce HTTP/1.1
Content-Type: application/json
X-Service-Id: content
...

{
  "contract_version": "dam-content.v1",
  "email": "newemail@example.com",
  "display_name": "李四",
  "content_role": "workspace_admin"
}
```

### 3.4 IAM-03: 删除 Actor

**软删除策略**:

```http
DELETE /dam/iam/actors/49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce HTTP/1.1
X-Service-Id: content
...
```

**行为**:
- 将 `dam.users.is_active = false`
- **不删除** `workspace_members`（保留角色历史）
- **不删除** `media_files.uploaded_by`（保留审计记录）
- 返回 204 No Content

---

## 4. HMAC 服务鉴权详细设计

### 4.1 签名原文构建

```python
def build_signing_string(
    method: str,        # "POST"
    path: str,          # "/dam/iam/actors"
    query: str,         # "" 或 "key1=val1&key2=val2"（已规范化）
    body_hash: str,     # SHA-256(RFC 8785 canonical JSON)
    timestamp: int,     # Unix 时间戳
    nonce: str,         # UUID v4
) -> str:
    return "\n".join([
        method.upper(),
        path,
        query,
        body_hash,
        str(timestamp),
        nonce,
    ])
```

**示例**:

```
POST
/dam/iam/actors

e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
1693900800
550e8400-e29b-41d4-a716-446655440000
```

### 4.2 签名计算

```python
import hmac
import hashlib

signature = hmac.new(
    secret.encode('utf-8'),
    signing_string.encode('utf-8'),
    hashlib.sha256
).hexdigest()

# 返回: "v1=<64 字符 hex>"
return f"v1={signature}"
```

### 4.3 Nonce 防重放

```python
# Redis 存储
key = f"hmac:nonce:{service_id}:{key_id}:{nonce}"
ttl = 600  # 10 分钟

if redis.exists(key):
    raise HTTPException(401, "NONCE_ALREADY_USED")

redis.setex(key, ttl, "1")
```

### 4.4 密钥轮换

```python
# Content 配置
DAM_SERVICE_HMAC_CURRENT_KEY_ID=dam-content-2026-09-current
DAM_SERVICE_HMAC_CURRENT_SECRET=<secret-from-vault>
DAM_SERVICE_HMAC_PREVIOUS_KEY_ID=dam-content-2026-08-previous
DAM_SERVICE_HMAC_PREVIOUS_SECRET=<old-secret>

# 验证逻辑
def verify_signature(key_id, signature, signing_string):
    if key_id == current_key_id:
        expected = compute_signature(current_secret, signing_string)
    elif key_id == previous_key_id:
        expected = compute_signature(previous_secret, signing_string)
        logger.warning("Using previous HMAC key", extra={"key_id": key_id})
    else:
        raise HTTPException(401, "INVALID_KEY_ID")

    if not hmac.compare_digest(signature, expected):
        raise HTTPException(401, "INVALID_SIGNATURE")
```

---

## 5. Content 新增 C-03/C-04 接口

### 5.1 C-03: 查询已审批脚本列表

**路由**:

```python
# apps/api/content/app/api/publish.py

@router.get("/jobs", response_model=DamScriptListResponse)
async def list_publishing_jobs_for_dam(
    status: str | None = Query(None, regex="^(approved|rejected|pending)$"),
    workspace_id: uuid.UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    DAM 查询 Content 脚本列表（服务鉴权）

    22 号契约 C-03
    """
    # 验证 HMAC
    verified = DamHmacSigner.from_settings().verify(
        headers=request.headers,
        method=request.method,
        path=request.url.path,
        query_items=list(request.query_params.multi_items()),
        raw_body=await request.body(),
    )

    # 解析 workspace_id
    if verified.service_id != "dam":
        raise HTTPException(403, "Only DAM service can access this endpoint")

    # 查询 PublishingJob
    query = select(PublishingJob).where(PublishingJob.workspace_id == workspace_id)

    if status:
        query = query.where(PublishingJob.approval_status == status)

    query = query.order_by(PublishingJob.created_at.desc())
    query = query.limit(limit).offset(offset)

    jobs = (await db.execute(query)).scalars().all()

    # 转换为 DAM projection
    items = [_dam_script_projection(job) for job in jobs]

    return DamScriptListResponse(
        data=items,
        meta=DamResponseMeta(
            request_id=uuid.uuid4(),
            correlation_id=verified.correlation_id,
            contract_version="dam-content.v1",
        ),
    )
```

### 5.2 C-04: 查询脚本详情

```python
@router.get("/jobs/{job_id}", response_model=DamScriptDetailResponse)
async def get_publishing_job_for_dam(
    job_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    DAM 查询 Content 脚本详情（服务鉴权）

    22 号契约 C-04
    """
    verified = DamHmacSigner.from_settings().verify(...)

    job = await db.get(PublishingJob, job_id)
    if not job:
        raise HTTPException(404, "Publishing job not found")

    return DamScriptDetailResponse(
        data=_dam_script_projection(job),
        meta=DamResponseMeta(...),
    )
```

### 5.3 Projection 转换

```python
def _dam_script_projection(job: PublishingJob) -> DamScriptProjection:
    """将 PublishingJob 转换为 DAM 可见的脚本投影"""
    return DamScriptProjection(
        submission_id=job.id,
        workspace_id=job.workspace_id,
        title=job.payload_snapshot.get("title", ""),
        body=job.payload_snapshot.get("body", ""),
        approval_status=job.approval_status,  # approved/rejected/pending
        snapshot_hash=job.snapshot_hash,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )
```

---

## 6. 前端适配

### 6.1 统一 API 客户端

```typescript
// frontend/src/lib/api/base.ts

export function createApiInstance(config: {
  baseURL: string;
  tokenKey: string;
}) {
  const instance = axios.create({ baseURL: config.baseURL });

  instance.interceptors.request.use((req) => {
    const token = localStorage.getItem(config.tokenKey);
    if (token) {
      req.headers.Authorization = `Bearer ${token}`;
    }
    return req;
  });

  instance.interceptors.response.use(
    (res) => res,
    (error) => {
      if (error.response?.status === 401) {
        localStorage.removeItem(config.tokenKey);
        window.location.href = "/login";
      }
      return Promise.reject(error);
    }
  );

  return instance;
}

// Content API（主登录）
export const contentApi = createApiInstance({
  baseURL: process.env.NEXT_PUBLIC_CONTENT_API_URL || "http://localhost:8001",
  tokenKey: "auth_token",  // 统一 token key
});

// DAM API（复用同一 token）
export const damApi = createApiInstance({
  baseURL: process.env.NEXT_PUBLIC_DAM_API_URL || "http://localhost:8002",
  tokenKey: "auth_token",  // 复用 Content token
});
```

### 6.2 登录流程

```typescript
// frontend/src/lib/api/auth.ts

export async function login(email: string, password: string) {
  const response = await contentApi.post("/api/v1/auth/login", {
    email,
    password,
  });

  const { token, user } = response.data;

  // 存储统一 token
  localStorage.setItem("auth_token", token);

  // 解析 JWT 判断是否有 DAM 权限
  const payload = parseJwt(token);

  return {
    user,
    hasDamAccess: payload.dam_binding_enabled === true,
    damActorId: payload.dam_actor_id,
  };
}

function parseJwt(token: string) {
  const base64Url = token.split('.')[1];
  const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
  return JSON.parse(window.atob(base64));
}
```

### 6.3 条件渲染 DAM 功能

```typescript
// frontend/src/app/(dashboard)/layout.tsx

export default function DashboardLayout() {
  const token = localStorage.getItem("auth_token");
  const payload = token ? parseJwt(token) : null;

  const showDamFeatures = payload?.dam_binding_enabled === true;

  return (
    <div>
      <Sidebar>
        <NavLink href="/content">内容创作</NavLink>
        <NavLink href="/content/publish">发布管理</NavLink>

        {showDamFeatures && (
          <>
            <NavLink href="/dam/media">素材库</NavLink>
            <NavLink href="/dam/review-tasks">审核中心</NavLink>
            <NavLink href="/dam/videos">成片管理</NavLink>
          </>
        )}
      </Sidebar>

      {children}
    </div>
  );
}
```

---

## 7. 数据库迁移策略

### 7.1 迁移文件组织

```
apps/api/content/alembic/
├── versions/
│   ├── a0p1q2r3s4t5_add_publishing_tables.py
│   ├── dam1_add_dam_binding_to_users.py       ← 新增
│   └── dam2_add_dam_binding_to_workspaces.py  ← 新增
└── alembic.ini

apps/api-dam/alembic/
├── versions/
│   ├── 001_initial_dam_schema.py
│   ├── 002_add_oss_storage.py
│   └── 003_add_original_filename.py
└── alembic.ini (schema_version_table = "dam.alembic_version")
```

### 7.2 DAM Alembic 配置

```ini
# apps/api-dam/alembic.ini

[alembic]
script_location = alembic
sqlalchemy.url = postgresql://user:pass@localhost:5432/unified_platform

# 关键配置：使用 dam schema 的版本表
version_table_schema = dam
version_table = alembic_version
```

### 7.3 迁移运行

```bash
# Content 迁移
cd apps/api/content
alembic upgrade head
# 执行: public.alembic_version

# DAM 迁移
cd ../api-dam
alembic upgrade head
# 执行: dam.alembic_version
```

### 7.4 双向验证迁移

```python
# apps/api/content/alembic/versions/dam1_add_dam_binding_to_users.py

def upgrade():
    op.add_column('users',
        sa.Column('dam_actor_id', UUID(as_uuid=True), nullable=True)
    )
    op.add_column('users',
        sa.Column('dam_binding_enabled', sa.Boolean(),
                  server_default='false', nullable=False)
    )
    op.add_column('users',
        sa.Column('dam_binding_verified_at',
                  sa.DateTime(timezone=True), nullable=True)
    )

    op.create_index(
        'uq_users_dam_actor_id_not_null',
        'users',
        ['dam_actor_id'],
        unique=True,
        postgresql_where=sa.text('dam_actor_id IS NOT NULL'),
    )

    op.create_check_constraint(
        'ck_users_dam_binding_enabled_verified',
        'users',
        'NOT dam_binding_enabled OR '
        '(dam_actor_id IS NOT NULL AND dam_binding_verified_at IS NOT NULL)',
    )
```

---

## 8. Docker Compose 设计

### 8.1 服务定义

```yaml
version: '3.8'

services:
  postgres:
    image: postgres:15
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: unified_platform
    volumes:
      - postgres-data:/var/lib/postgresql/data
      - ./init-db.sql:/docker-entrypoint-initdb.d/init-db.sql
    ports:
      - "5432:5432"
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

  content-api:
    build:
      context: ./apps/api/content
      dockerfile: ../../../docker/content/Dockerfile
    ports:
      - "8001:8001"
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform
      REDIS_URL: redis://redis:6379/0
      JWT_SECRET: ${JWT_SECRET}
      DAM_API_BASE_URL: http://dam-api:8002
      DAM_SERVICE_HMAC_CURRENT_KEY_ID: ${DAM_SERVICE_HMAC_CURRENT_KEY_ID}
      DAM_SERVICE_HMAC_CURRENT_SECRET: ${DAM_SERVICE_HMAC_CURRENT_SECRET}
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy

  dam-api:
    build:
      context: ./apps/api-dam
      dockerfile: ../../docker/dam/Dockerfile
    ports:
      - "8002:8002"
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform
      REDIS_URL: redis://redis:6379/1  # 不同 DB 编号
      JWT_SECRET: ${JWT_SECRET}  # 与 Content 相同
      CONTENT_API_BASE_URL: http://content-api:8001
      CONTENT_SERVICE_HMAC_CURRENT_KEY_ID: ${CONTENT_SERVICE_HMAC_CURRENT_KEY_ID}
      CONTENT_SERVICE_HMAC_CURRENT_SECRET: ${CONTENT_SERVICE_HMAC_CURRENT_SECRET}
      OSS_ACCESS_KEY_ID: ${OSS_ACCESS_KEY_ID}
      OSS_ACCESS_KEY_SECRET: ${OSS_ACCESS_KEY_SECRET}
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy

  frontend:
    build:
      context: ./frontend
    ports:
      - "3005:3005"
    environment:
      NEXT_PUBLIC_CONTENT_API_URL: http://localhost:8001
      NEXT_PUBLIC_DAM_API_URL: http://localhost:8002
    depends_on:
      - content-api
      - dam-api

volumes:
  postgres-data:
```

### 8.2 初始化脚本

```sql
-- docker/init-db.sql

-- 创建 DAM schema
CREATE SCHEMA IF NOT EXISTS dam;

-- 授权（可选，生产环境建议分离用户）
GRANT ALL ON SCHEMA public TO postgres;
GRANT ALL ON SCHEMA dam TO postgres;
```

---

## 9. 测试策略

### 9.1 HMAC 契约测试

```typescript
// frontend/tests/test_hmac_contract.spec.ts

test('固定测试向量', () => {
  const SECRET = 'test-secret-v1';
  const signingString = [
    'POST',
    '/dam/iam/actors',
    '',
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    '1693900800',
    '550e8400-e29b-41d4-a716-446655440000',
  ].join('\n');

  const signature = crypto
    .createHmac('sha256', SECRET)
    .update(signingString)
    .digest('hex');

  expect(signature).toBe('expected-signature-hex');
});
```

### 9.2 IAM 同步测试

```python
# apps/api/content/tests/test_iam_sync.py

@pytest.mark.asyncio
async def test_user_creation_syncs_to_dam(client, mock_dam_api):
    # 模拟 DAM IAM 返回
    mock_dam_api.post("/dam/iam/actors").respond_json({
        "data": {"actor_id": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce"}
    })

    # Content 注册用户
    resp = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "password123"
    })

    assert resp.status_code == 201
    user = resp.json()["user"]

    # 验证 binding
    assert user["dam_actor_id"] == "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce"
    assert user["dam_binding_enabled"] is True
```

---

**设计版本**: v1.0
**最后更新**: 2026-09-05
