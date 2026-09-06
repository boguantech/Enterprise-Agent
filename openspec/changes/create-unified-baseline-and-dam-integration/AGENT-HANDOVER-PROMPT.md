# Agent 接续实施 Prompt

> 本文档用于其他 Agent 完整接续当前 spec 文档，执行所有代码迁移、清理、接口实现、前端接线等工作。
>
> 执行前必须完整阅读本文档和相关 spec 文档（README.md、decisions.md、design.md、tasks.md）。

---

## 一、项目背景与目标

### 1.1 当前状态

你正在接手一个**统一基线仓库创建与 DAM-Content 双域集成**项目。前置 Agent 已完成：

- 完整分析 DAM 域交接代码（50 个 Python 文件，5924 行代码）
- 验证 Content 域现有实现（binding 字段、C-01/C-02 接口、HMAC 验证）
- 通过 grilling 工具澄清 5 个核心架构冲突并完成决策
- 创建完整 spec 文档（README.md、decisions.md、design.md、tasks.md）

### 1.2 实施目标

创建全新的统一基线仓库，实现 Content 域和 DAM 域的完整集成，包括：

- 统一认证（Content 签发 JWT，包含双域信息）
- IAM 实时同步（Content 创建用户时同步到 DAM）
- 服务互调（HMAC 鉴权，D-01～D-08 和 C-01～C-04 接口）
- 前端接线（清理 mock 数据，接入真实 API）
- Docker 统一部署（单 docker-compose.yml，一键启动完整环境）

---

## 二、已确认的关键决策

### 2.1 Git 仓库配置

- **远程仓库**: `https://github.com/Cooing-code/Enterprise-Agent`
- **本地路径**: `C:\Users\24965\Desktop\reset-unified`
- **主分支**: `main`
- **Git 历史**: squash 为单个提交
- **提交信息**: 见 tasks.md Phase 1.3

### 2.2 环境变量管理

- **策略**: 根目录统一 `.env` 文件
- **位置**: `C:\Users\24965\Desktop\reset-unified/.env`
- **内容**: JWT_SECRET、OSS 配置、HMAC 密钥等
- **Content 和 DAM 共享**: JWT_SECRET 必须相同

### 2.3 OSS 存储配置

- **方案**: Docker Compose 启动 MinIO 自建存储
- **保留接口**: 预留 OSS bucket 配置（ACCESS_KEY_ID、ACCESS_KEY_SECRET、BUCKET_NAME、ENDPOINT）为空
- **优势**: 本地开发无需阿里云凭证，后续可一键切换到生产 OSS

### 2.4 数据库架构

- **实例**: 单 PostgreSQL 实例
- **Schema**:
  - Content 使用 `public` schema
  - DAM 使用 `dam` schema
- **迁移管理**:
  - Content: `public.alembic_version`
  - DAM: `dam.alembic_version`
- **初始化**: Docker Compose 的 postgres 服务通过 init-db.sql 创建 dam schema

### 2.5 Golden Seed 测试数据

- **方案**: 复用现有 Golden Seed 脚本
- **凭证来源**: 从现有电脑环境的 .env 中读取，后续配置为 GitHub Secret
- **执行命令**: `docker compose exec api python -m app.scripts.golden_seed build`
- **挂载路径**: `/golden-secrets/providers.env`

### 2.6 DAM 前端处理

- **方案**: 清理 mock 数据，接入真实 API
- **保留**: 所有页面组件（frontend/src/app/(dashboard)/dam/）
- **改造**: 删除 initialFolders、initialFiles 等 mock 常量，改为调用 damApi

### 2.7 技术栈版本

- **Python**: 3.11（Content 和 DAM 统一）
- **Node.js**: 与现有 Content 前端一致
- **PostgreSQL**: 16-alpine
- **Redis**: 7-alpine
- **Docker**: 使用默认网络（无需自定义 bridge）

### 2.8 实施顺序

- **策略**: 分阶段实施（基础 -> 后端 -> 前端）
- **顺序**: Phase 1-2（基础）-> Phase 3-6（后端接口）-> Phase 7-9（Docker + 前端 + 测试）

---

## 三、完整实施步骤

### Phase 1: 创建新基线仓库（必须首先完成）

#### 任务 1.1: 复制并清理代码

```bash
# 1. 创建新目录
mkdir C:\Users\24965\Desktop\reset-unified
cd C:\Users\24965\Desktop\reset-unified

# 2. 初始化 git
git init

# 3. 复制文件（排除垃圾）
rsync -av \
  --exclude='.git' \
  --exclude='node_modules' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.pytest_cache' \
  --exclude='output/' \
  --exclude='.next' \
  C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters/ .

# 4. 清理垃圾文件（保留 goldenseed 和 provider）
find . -type d -name "__pycache__" -exec rm -rf {} +
find . -type f -name "*.pyc" -delete
find . -type d -name ".pytest_cache" -exec rm -rf {} +
rm -rf apps/api/content/.venv
rm -rf node_modules frontend/node_modules frontend/.next
rm -rf output/playwright frontend/tests/output
find . -type f -name "*.log" -delete
```

**验收标准**:
- [ ] 新目录存在且包含完整代码
- [ ] `apps/api/content/tests/fixtures/goldenseed/` 和 `provider/` 完整保留
- [ ] 仓库大小 < 200MB（排除 .git）

#### 任务 1.2: Squash 提交

```bash
git add .
git commit -m "feat: unified baseline repository

Baseline created from feat-submit-adapters branch of reset repository.

Included:
- Content domain complete implementation
- DAM integration preparation (binding fields, HMAC, adapters)
- Frontend Next.js 16 + Tailwind v4
- OpenSpec documentation
- Golden seed fixtures

Excluded:
- Git history (squashed)
- node_modules and Python virtual environments
- Test screenshots and logs
- Build artifacts

Contract version: dam-content.v1
Schema: Content (public) ready for DAM (dam) integration"

git branch -M main
```

**验收标准**:
- [ ] `git log --oneline` 只显示 1 个提交
- [ ] `git status` 显示 clean

#### 任务 1.3: 推送到远程

```bash
git remote add origin https://github.com/Cooing-code/Enterprise-Agent.git
git push -u origin main
```

**验收标准**:
- [ ] 远程仓库有 1 个提交
- [ ] GitHub 上可以看到完整代码

---

### Phase 2: 迁移 DAM 域代码（必须在 Phase 1 后）

#### 任务 2.1: 复制 DAM 代码

```bash
cd C:\Users\24965\Desktop\reset-unified

# 确认 DAM 代码已解压
ls /tmp/dam-handover/代码9.4/apps/api-dam/

# 创建目标目录并复制
mkdir -p apps/api-dam
cp -r /tmp/dam-handover/代码9.4/apps/api-dam/* apps/api-dam/
```

**验收标准**:
- [ ] `apps/api-dam/main.py` 存在
- [ ] `apps/api-dam/models/`, `routers/`, `integrations/` 目录存在
- [ ] `find apps/api-dam -name "*.py" | wc -l` 显示约 50 个文件

#### 任务 2.2: 调整 DAM 配置

**修改 `apps/api-dam/config.py`**:

```python
# 确保与 Content 共享的配置一致
JWT_SECRET: str = os.getenv("JWT_SECRET", "change-me")  # 必须与 Content 相同
JWT_ALGORITHM: str = "HS256"

# 数据库 URL（同一实例，不同 schema）
DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/unified_platform"
)

# Redis（不同 DB 编号）
REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/1")  # DB 1

# Content 服务地址
CONTENT_API_BASE: str = os.getenv("CONTENT_API_BASE", "http://content-api:8001")
```

**修改 `apps/api-dam/alembic.ini`**:

```ini
[alembic]
script_location = alembic
sqlalchemy.url = postgresql://postgres:postgres@localhost:5432/unified_platform

# 关键：使用 dam schema 的版本表
version_table_schema = dam
version_table = alembic_version
```

**验收标准**:
- [ ] JWT_SECRET 使用环境变量
- [ ] DATABASE_URL 指向 unified_platform
- [ ] alembic.ini 配置了 version_table_schema = dam

#### 任务 2.3: 创建根目录统一 .env

**创建 `C:\Users\24965\Desktop\reset-unified/.env`**:

从现有电脑环境的 .env 中读取以下配置并写入新 .env：

```env
# 数据库（Content 和 DAM 共享）
DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform

# JWT（必须 Content 和 DAM 相同）
JWT_SECRET=<从现有 .env 读取>
JWT_ALGORITHM=HS256

# Redis
REDIS_URL_CONTENT=redis://redis:6379/0
REDIS_URL_DAM=redis://redis:6379/1

# MinIO（本地开发）
STORAGE_BACKEND=s3
S3_ENDPOINT_URL=http://minio:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET_NAME=unified-platform
S3_REGION=us-east-1

# OSS（预留，后续切换）
OSS_ACCESS_KEY_ID=
OSS_ACCESS_KEY_SECRET=
OSS_BUCKET_NAME=
OSS_ENDPOINT=

# HMAC 服务鉴权
DAM_SERVICE_HMAC_CURRENT_KEY_ID=dam-content-2026-09-current
DAM_SERVICE_HMAC_CURRENT_SECRET=<从现有 .env 读取或生成新的>
DAM_SERVICE_HMAC_PREVIOUS_KEY_ID=
DAM_SERVICE_HMAC_PREVIOUS_SECRET=

CONTENT_SERVICE_HMAC_CURRENT_KEY_ID=content-dam-2026-09-current
CONTENT_SERVICE_HMAC_CURRENT_SECRET=<从现有 .env 读取或生成新的>
CONTENT_SERVICE_HMAC_PREVIOUS_KEY_ID=
CONTENT_SERVICE_HMAC_PREVIOUS_SECRET=

# Content API
CONTENT_API_BASE_URL=http://content-api:8001

# DAM API
DAM_API_BASE_URL=http://dam-api:8002

# AI Provider（从现有 .env 读取）
LLM_API_KEY=<从现有 .env 读取>
LLM_BASE_URL=<从现有 .env 读取>
LLM_MODEL=<从现有 .env 读取>
```

**如果密钥不存在，生成新密钥**:

```python
import secrets
hmac_secret = secrets.token_urlsafe(32)
print(f"DAM_SERVICE_HMAC_CURRENT_SECRET={hmac_secret}")
```

**验收标准**:
- [ ] `.env` 文件存在于项目根目录
- [ ] JWT_SECRET 不为空
- [ ] HMAC 密钥已生成或从现有环境读取

#### 任务 2.4: 更新 pnpm workspace

**修改 `pnpm-workspace.yaml`**:

```yaml
packages:
  - 'frontend'
  - 'apps/api/content'
  - 'apps/api-dam'  # 新增
```

**验收标准**:
- [ ] `pnpm-workspace.yaml` 包含 apps/api-dam

---

### Phase 3: 实施 DAM IAM 接口（核心功能）

#### 任务 3.1: 创建 IAM 路由

**创建 `apps/api-dam/routers/iam.py`**:

完整实现见 `design.md` 第 3 节，关键接口：

- `POST /dam/iam/actors` - 创建 Actor（幂等）
- `PATCH /dam/iam/actors/{actor_id}` - 更新 Actor
- `DELETE /dam/iam/actors/{actor_id}` - 软删除 Actor
- `POST /dam/iam/workspaces` - 创建 Workspace
- `PATCH /dam/iam/workspaces/{workspace_id}` - 更新 Workspace
- `DELETE /dam/iam/workspaces/{workspace_id}` - 软删除 Workspace

**关键实现要点**:

1. 所有接口必须使用 HMAC 服务鉴权（`verify_service_hmac` dependency）
2. 只接受 `service_id == "content"` 的请求
3. 创建接口必须支持幂等（通过 email 或 content_user_id 查重）
4. 删除接口使用软删除（`is_active = false`）

**验收标准**:
- [ ] `apps/api-dam/routers/iam.py` 存在
- [ ] 包含 6 个接口函数
- [ ] 所有接口使用 HMAC 鉴权

#### 任务 3.2: 创建 IAM Schemas

**创建 `apps/api-dam/schemas/iam.py`**:

```python
from pydantic import BaseModel, EmailStr
import uuid

class CreateActorRequest(BaseModel):
    contract_version: str = "dam-content.v1"
    origin_domain: str = "content"
    content_user_id: uuid.UUID
    email: EmailStr
    display_name: str | None = None
    workspace_id: uuid.UUID
    content_role: str

class CreateActorResponse(BaseModel):
    data: dict
    meta: dict

# ... 其他 schemas
```

完整定义见 `design.md` 第 3.2 节。

**验收标准**:
- [ ] `apps/api-dam/schemas/iam.py` 存在
- [ ] 包含所有 IAM 请求/响应 schema

#### 任务 3.3: 注册 IAM 路由

**修改 `apps/api-dam/main.py`**:

```python
from routers import iam  # 新增

app.include_router(iam.router, prefix="/api/v1/dam")
```

**验收标准**:
- [ ] 启动 DAM API 后，访问 `/docs` 可以看到 IAM 接口

---

### Phase 4: 实施 Content 侧 IAM 同步

#### 任务 4.1: 创建 DAM IAM 客户端

**创建 `apps/api/content/app/adapters/dam_iam_client.py`**:

完整实现见 `design.md` 第 4.1 节，关键方法：

- `create_actor()` - 调用 DAM IAM 创建 Actor
- `update_actor()` - 调用 DAM IAM 更新 Actor
- `delete_actor()` - 调用 DAM IAM 删除 Actor
- 使用 HMAC 签名（复用 `DamHmacSigner`）

**验收标准**:
- [ ] `dam_iam_client.py` 存在
- [ ] 包含 create/update/delete 三个方法
- [ ] 使用 HMAC 签名

#### 任务 4.2: 集成到 Content Auth Service

**修改 `apps/api/content/app/application/auth_service.py`**:

在 `register_user()` 方法中添加 DAM IAM 同步逻辑：

```python
from app.adapters.dam_iam_client import DamIAMClient

async def register_user(self, email: str, password: str):
    async with self.db.begin():
        # 1. 创建 Content 用户
        user = User(...)
        self.db.add(user)
        await self.db.flush()

        # 2. 同步到 DAM
        dam_client = DamIAMClient()
        try:
            dam_actor = await dam_client.create_actor(
                content_user_id=user.id,
                email=email,
                workspace_id=user.workspace_id,
                content_role=user.content_role,
            )
            user.dam_actor_id = uuid.UUID(dam_actor["actor_id"])
            user.dam_binding_enabled = True
            user.dam_binding_verified_at = datetime.utcnow()
        except Exception as e:
            logger.warning("DAM IAM sync failed", extra={"user_id": user.id, "error": str(e)})
            # DAM 不可用时，允许 Content 用户创建成功

        await self.db.commit()
        return user
```

**验收标准**:
- [ ] 用户注册时会尝试调用 DAM IAM
- [ ] DAM 不可用时不影响 Content 用户创建
- [ ] 成功时 `dam_actor_id` 字段被填充

---

### Phase 5: 实施 Content C-03/C-04 接口

#### 任务 5.1: 新增 C-03 脚本列表接口

**修改 `apps/api/content/app/api/publish.py`**:

在文件末尾添加新路由：

```python
@router.get("/jobs", response_model=DamScriptListResponse)
async def list_publishing_jobs_for_dam(
    status: str | None = Query(None, regex="^(approved|rejected|pending)$"),
    workspace_id: uuid.UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """DAM 查询 Content 脚本列表（22 号契约 C-03）"""
    # 验证 HMAC
    verified = DamHmacSigner.from_settings().verify(...)

    if verified.service_id != "dam":
        raise HTTPException(403, "Only DAM service allowed")

    # 查询 PublishingJob
    query = select(PublishingJob).where(...)
    jobs = (await db.execute(query)).scalars().all()

    # 转换为 DAM projection
    items = [_dam_script_projection(job) for job in jobs]

    return DamScriptListResponse(data=items, meta={...})
```

完整实现见 `design.md` 第 5.1 节。

**验收标准**:
- [ ] `GET /api/v1/publish/jobs` 接口可用
- [ ] 必须携带 HMAC 签名

#### 任务 5.2: 新增 C-04 脚本详情接口

同理，添加 `GET /jobs/{job_id}` 接口。完整实现见 `design.md` 第 5.2 节。

**验收标准**:
- [ ] `GET /api/v1/publish/jobs/{job_id}` 接口可用
- [ ] HMAC 签名验证通过

---

### Phase 6: 实施 DAM 调用 C-03/C-04

#### 任务 6.1: 更新 content_gateway.py

**修改 `apps/api-dam/integrations/content_gateway.py`**:

添加两个新方法：

```python
async def get_published_scripts(
    self, workspace_id: uuid.UUID, limit: int = 50, offset: int = 0
) -> list[dict]:
    """查询 Content 已发布脚本（C-03）"""
    payload = {}
    query_params = {
        "status": "approved",
        "workspace_id": str(workspace_id),
        "limit": limit,
        "offset": offset,
    }

    headers = self.signer.sign(
        method="GET",
        path="/api/v1/publish/jobs",
        query=query_params,
        body=payload,
    )

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{self.base_url}/api/v1/publish/jobs",
            params=query_params,
            headers=headers,
            timeout=10.0,
        )
        resp.raise_for_status()
        return resp.json()["data"]

async def get_script_detail(self, submission_id: uuid.UUID) -> dict:
    """查询 Content 脚本详情（C-04）"""
    # 同理实现
```

完整实现见 `design.md` 第 6.1 节。

**验收标准**:
- [ ] `content_gateway.py` 包含 `get_published_scripts` 和 `get_script_detail` 方法
- [ ] DAM 可以通过 HMAC 调用 Content 的 C-03/C-04 接口

---

### Phase 7: Docker Compose 统一部署

#### 任务 7.1: 创建 docker-compose.yml

**创建 `docker-compose.yml` 于项目根目录**:

完整配置见 `design.md` 第 8.1 节，关键服务：

```yaml
version: '3.8'

services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: unified_platform
    ports:
      - "5432:5432"
    volumes:
      - postgres-data:/var/lib/postgresql/data
      - ./docker/init-db.sql:/docker-entrypoint-initdb.d/init-db.sql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    ports:
      - "9000:9000"
      - "9001:9001"
    volumes:
      - minio-data:/data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"]
      interval: 10s

  content-api:
    build:
      context: ./apps/api/content
      dockerfile: Dockerfile
    ports:
      - "8001:8001"
    environment:
      DATABASE_URL: ${DATABASE_URL}
      JWT_SECRET: ${JWT_SECRET}
      REDIS_URL: ${REDIS_URL_CONTENT}
      DAM_API_BASE: http://dam-api:8002
      # ... 其他环境变量
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
      minio:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8001/health"]
      interval: 30s

  dam-api:
    build:
      context: ./apps/api-dam
      dockerfile: Dockerfile
    ports:
      - "8002:8002"
    environment:
      DATABASE_URL: ${DATABASE_URL}
      JWT_SECRET: ${JWT_SECRET}
      REDIS_URL: ${REDIS_URL_DAM}
      CONTENT_API_BASE: http://content-api:8001
      # ... 其他环境变量
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
      minio:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8002/health"]
      interval: 30s

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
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
  minio-data:
```

**验收标准**:
- [ ] `docker-compose.yml` 存在于项目根目录
- [ ] 包含 postgres、redis、minio、content-api、dam-api、frontend 服务

#### 任务 7.2: 创建数据库初始化脚本

**创建 `docker/init-db.sql`**:

```sql
-- 创建 DAM schema
CREATE SCHEMA IF NOT EXISTS dam;

-- 授权
GRANT ALL ON SCHEMA public TO postgres;
GRANT ALL ON SCHEMA dam TO postgres;
GRANT ALL ON ALL TABLES IN SCHEMA public TO postgres;
GRANT ALL ON ALL TABLES IN SCHEMA dam TO postgres;
```

**验收标准**:
- [ ] `docker/init-db.sql` 存在
- [ ] 包含 `CREATE SCHEMA dam`

#### 任务 7.3: 创建 Dockerfile

**创建 `apps/api/content/Dockerfile`**:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD alembic upgrade head && \
    uvicorn app.main:app --host 0.0.0.0 --port 8001
```

**创建 `apps/api-dam/Dockerfile`**（类似）

**创建 `frontend/Dockerfile`**（基于现有 Next.js 项目）

**验收标准**:
- [ ] 三个 Dockerfile 都存在
- [ ] `docker-compose up -d` 可以启动所有服务

---

### Phase 8: 前端适配统一 JWT

#### 任务 8.1: 统一 API 客户端

**修改 `frontend/src/lib/api/base.ts`**:

```typescript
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

// Content API
export const contentApi = createApiInstance({
  baseURL: process.env.NEXT_PUBLIC_CONTENT_API_URL || "http://localhost:8001",
  tokenKey: "auth_token",
});

// DAM API（复用同一 token）
export const damApi = createApiInstance({
  baseURL: process.env.NEXT_PUBLIC_DAM_API_URL || "http://localhost:8002",
  tokenKey: "auth_token",  // 关键：复用 Content token
});
```

**验收标准**:
- [ ] `contentApi` 和 `damApi` 都使用 `auth_token`
- [ ] 登录后可以同时调用两个域的接口

#### 任务 8.2: 清理 DAM 前端 mock 数据

**修改 `frontend/src/app/(dashboard)/dam/page.tsx`**:

删除以下 mock 数据：

```typescript
// 删除这些常量
const initialFolders: Folder[] = [...];
const childFoldersMockData: Record<string, Folder[]> = {...};
const initialFiles: MediaFile[] = [...];
```

改为从 damApi 获取真实数据：

```typescript
import { damApi } from "@/lib/api/base";

export default function DamMediaPage() {
  const [folders, setFolders] = useState<Folder[]>([]);
  const [files, setFiles] = useState<MediaFile[]>([]);

  useEffect(() => {
    damApi.get("/api/v1/dam/media/folders").then((res) => {
      setFolders(res.data.data);
    });
  }, []);

  // ...
}
```

**对以下页面执行相同操作**:
- `frontend/src/app/(dashboard)/dam/audits/page.tsx`
- `frontend/src/app/(dashboard)/dam/scripts/page.tsx`
- `frontend/src/app/(dashboard)/dam/videos/page.tsx`

**验收标准**:
- [ ] 所有 DAM 页面不再包含 mock 数据常量
- [ ] 所有页面改为调用 damApi 真实接口

#### 任务 8.3: 条件渲染 DAM 功能

**修改 `frontend/src/app/(dashboard)/layout.tsx`**:

```typescript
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
            <NavLink href="/dam">素材库</NavLink>
            <NavLink href="/dam/audits">审核中心</NavLink>
            <NavLink href="/dam/videos">成片管理</NavLink>
          </>
        )}
      </Sidebar>

      {children}
    </div>
  );
}

function parseJwt(token: string) {
  const base64Url = token.split('.')[1];
  const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
  return JSON.parse(window.atob(base64));
}
```

**验收标准**:
- [ ] 已绑定用户可以看到 DAM 菜单
- [ ] 未绑定用户不显示 DAM 菜单

---

### Phase 9: 补全测试

#### 任务 9.1: 后端 API 测试

**创建 `apps/api/content/tests/test_iam_sync.py`**:

```python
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
    assert user["dam_actor_id"] == "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce"
```

**创建 `apps/api/content/tests/test_c03_c04_scripts.py`**（测试 C-03/C-04 接口）

**验收标准**:
- [ ] IAM 同步测试通过
- [ ] C-03/C-04 测试通过

#### 任务 9.2: 前端浏览器验收

**创建 `frontend/tests/test_unified_auth_acceptance.spec.ts`**:

```typescript
test('统一登录可访问双域功能', async ({ page }) => {
  await page.goto('http://localhost:3005/login');
  await page.fill('[name="email"]', 'test@example.com');
  await page.fill('[name="password"]', 'password');
  await page.click('button[type="submit"]');

  await expect(page).toHaveURL(/\/settings$/);

  // 访问 Content 功能
  await page.goto('http://localhost:3005/content');
  await expect(page.locator('text=内容创作')).toBeVisible();

  // 访问 DAM 功能
  await page.goto('http://localhost:3005/dam');
  await expect(page.locator('text=素材库')).toBeVisible();

  await page.screenshot({
    path: 'output/playwright/unified-auth/dam-access.png',
    fullPage: true,
  });
});
```

**验收标准**:
- [ ] 登录后可以访问 Content 和 DAM 页面
- [ ] 截图证据保存在 output/playwright/

---

## 四、环境配置清单

### 4.1 Golden Seed 私有凭证

**从现有电脑环境读取以下配置并创建 `/golden-secrets/providers.env`**:

```env
GOLDEN_SEED_CODEX_API_KEY=<从现有 .env 读取>
GOLDEN_SEED_CODEX_BASE_URL=<从现有 .env 读取>
GOLDEN_SEED_CODEX_MODEL=<从现有 .env 读取>
GOLDEN_SEED_IMAGE_PROVIDER=<从当前运行时配置读取>
GOLDEN_SEED_IMAGE_API_KEY=<从当前运行时配置读取>
GOLDEN_SEED_IMAGE_BASE_URL=<从当前运行时配置读取>
GOLDEN_SEED_IMAGE_MODEL=<从当前运行时配置读取>
GOLDEN_SEED_ACCOUNT_PASSWORD=admin123
```

**Docker Compose 挂载**:

```yaml
services:
  content-api:
    volumes:
      - ./golden-secrets:/golden-secrets:ro
```

### 4.2 执行 Golden Seed

```bash
# 启动 Docker Compose
docker-compose up -d

# 等待服务健康
docker-compose ps

# 执行 Golden Seed
docker-compose exec content-api python -m app.scripts.golden_seed build

# 验证数据
docker-compose exec postgres psql -U postgres -d unified_platform -c "SELECT COUNT(*) FROM public.users;"
docker-compose exec postgres psql -U postgres -d unified_platform -c "SELECT COUNT(*) FROM dam.users;"
```

---

## 五、验收标准总览

只有同时满足以下所有条件，才能声明本项目完成：

### 5.1 基础设施

- [ ] 新仓库 `C:\Users\24965\Desktop\reset-unified` 创建完成
- [ ] Git 历史 squash 为 1 个提交，推送到 `https://github.com/Cooing-code/Enterprise-Agent`
- [ ] DAM 代码完整迁移到 `apps/api-dam/`
- [ ] 根目录 `.env` 文件创建完成，包含所有必要配置
- [ ] `docker-compose.yml` 创建完成，包含 postgres、redis、minio、content-api、dam-api、frontend

### 5.2 后端接口

- [ ] DAM IAM 接口（POST/PATCH/DELETE /dam/iam/actors）实现完成
- [ ] Content IAM 同步逻辑实现完成（register_user 调用 DAM IAM）
- [ ] Content C-03/C-04 接口实现完成（GET /publish/jobs）
- [ ] DAM 调用 C-03/C-04 接口实现完成（content_gateway.py）

### 5.3 Docker 部署

- [ ] `docker-compose up -d` 可以一键启动所有服务
- [ ] 所有服务健康检查通过（postgres、redis、minio、content-api、dam-api、frontend）
- [ ] `curl http://localhost:8001/health` 返回 200
- [ ] `curl http://localhost:8002/health` 返回 200
- [ ] `curl http://localhost:3005` 可以访问前端

### 5.4 前端集成

- [ ] DAM 前端页面 mock 数据已清理
- [ ] DAM 前端页面接入真实 damApi
- [ ] 登录后可以同时访问 Content 和 DAM 页面
- [ ] 已绑定用户可以看到 DAM 菜单，未绑定用户不显示

### 5.5 测试覆盖

- [ ] IAM 同步测试通过（test_iam_sync.py）
- [ ] C-03/C-04 接口测试通过（test_c03_c04_scripts.py）
- [ ] 前端浏览器验收通过（test_unified_auth_acceptance.spec.ts）
- [ ] 测试截图保存在 output/playwright/

### 5.6 数据验证

- [ ] Golden Seed 执行成功
- [ ] public.users 表有测试用户
- [ ] dam.users 表有对应的 Actor
- [ ] Content User 的 dam_actor_id 字段已填充
- [ ] dam.workspace_members 表有成员关系

---

## 六、故障排查指南

### 6.1 常见问题

**问题 1: Docker Compose 启动失败**

```bash
# 检查端口占用
netstat -ano | findstr "5432"
netstat -ano | findstr "6379"
netstat -ano | findstr "8001"
netstat -ano | findstr "8002"

# 清理旧容器
docker-compose down -v
docker-compose up -d
```

**问题 2: Alembic 迁移失败**

```bash
# Content 迁移
docker-compose exec content-api alembic upgrade head

# DAM 迁移
docker-compose exec dam-api alembic upgrade head

# 检查版本表
docker-compose exec postgres psql -U postgres -d unified_platform -c "SELECT * FROM public.alembic_version;"
docker-compose exec postgres psql -U postgres -d unified_platform -c "SELECT * FROM dam.alembic_version;"
```

**问题 3: HMAC 签名验证失败**

```bash
# 检查密钥是否一致
docker-compose exec content-api env | grep HMAC
docker-compose exec dam-api env | grep HMAC

# 检查时间戳是否在窗口内（默认 300 秒）
date +%s
```

**问题 4: 前端无法访问 API**

```bash
# 检查 CORS 配置
curl -H "Origin: http://localhost:3005" http://localhost:8001/health -v

# 检查环境变量
docker-compose exec frontend env | grep NEXT_PUBLIC
```

### 6.2 日志查看

```bash
# 查看所有服务日志
docker-compose logs -f

# 查看特定服务日志
docker-compose logs -f content-api
docker-compose logs -f dam-api
docker-compose logs -f frontend

# 查看最近 100 行
docker-compose logs --tail=100 content-api
```

---

## 七、提交与交付

### 7.1 分阶段提交

每完成一个 Phase，创建一个 git 提交：

```bash
# Phase 1 完成后
git add .
git commit -m "feat(baseline): create unified baseline repository

- Copy from feat-submit-adapters branch
- Clean garbage files (preserve goldenseed and provider)
- Squash history to single commit
- Push to https://github.com/Cooing-code/Enterprise-Agent

Change-Id: create-unified-baseline-and-dam-integration
Phase: 1/10"

# Phase 2 完成后
git add .
git commit -m "feat(dam): migrate DAM domain code to apps/api-dam/

- Copy DAM code from /tmp/dam-handover/
- Configure alembic.ini for dam schema
- Create unified .env at project root
- Update pnpm-workspace.yaml

Change-Id: create-unified-baseline-and-dam-integration
Phase: 2/10"

# ... 以此类推
```

### 7.2 最终交付清单

完成所有 Phase 后，确认以下产物：

- [ ] 新仓库 `https://github.com/Cooing-code/Enterprise-Agent` 包含所有代码
- [ ] 10 个 Phase 对应 10 个 git 提交
- [ ] README.md 包含完整的部署文档
- [ ] .env.example 包含所有环境变量模板
- [ ] docker-compose.yml 可以一键启动
- [ ] Golden Seed 数据导入成功
- [ ] 所有测试通过
- [ ] 前端可以正常访问 Content 和 DAM 功能

---

## 八、重要提醒

1. **严格按照 Phase 顺序执行**：不要跳过任何步骤，Phase 1-2 是所有后续工作的基础。

2. **每个 Phase 必须验收**：完成一个 Phase 后，必须通过验收标准才能进入下一个。

3. **遇到问题立即停止**：如果某个步骤失败，先排查原因，不要继续执行后续步骤。

4. **保持与 spec 文档一致**：所有实现必须严格遵循 `design.md` 和 `tasks.md`，不要自行发挥。

5. **测试驱动**：每完成一个功能，立即编写测试并运行，确保功能正确。

6. **文档同步更新**：如果发现 spec 文档有误，先停止实施，更新文档后再继续。

7. **保留所有证据**：测试截图、日志输出、验收结果都要保存在 `output/` 目录。

8. **不要删除 emoji**：尽管文档要求不使用 emoji，但代码中现有的 emoji（如前端 UI）不要删除。

9. **安全第一**：所有密钥和凭证都要通过环境变量或 secret 管理，不要硬编码在代码中。

10. **沟通优先**：如果遇到任何与本 prompt 或 spec 文档冲突的情况，立即向用户提问，不要擅自决定。

---

**执行时间估算**: 完整执行所有 Phase 预计需要 6-8 小时（不含测试和故障排查时间）。

**最后更新**: 2026-09-05

**版本**: v1.0
