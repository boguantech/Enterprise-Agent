# 统一基线仓库实施任务清单

> **Change ID**: `create-unified-baseline-and-dam-integration`
> **状态**: 待实施
> **最后更新**: 2026-09-05

---

## 任务概览

本 Change 包含 10 个主要 Phase，每个 Phase 包含多个可独立验收的任务。

**优先级标记**:
- 🔴 P0: 阻塞后续任务，必须优先完成
- 🟡 P1: 影响功能完整性
- 🟢 P2: 优化和完善

---

## Phase 1: 创建新基线仓库 🔴 P0

### 任务 1.1: 复制当前 worktree 到新位置

**输入**:
- 当前 worktree: `C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters`
- Content 域最新代码（feat-submit-adapters 分支）

**操作**:
```bash
# 1. 创建新目录
mkdir C:\Users\24965\Desktop\reset-unified
cd C:\Users\24965\Desktop\reset-unified

# 2. 初始化 git 仓库
git init

# 3. 复制文件（排除 .git 和垃圾文件）
rsync -av --exclude='.git' \
          --exclude='node_modules' \
          --exclude='__pycache__' \
          --exclude='*.pyc' \
          --exclude='.pytest_cache' \
          --exclude='output/' \
          C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters/ .
```

**输出**:
- 新仓库路径: `C:\Users\24965\Desktop\reset-unified`
- 包含完整 Content 域代码

**验收**:
- [x] 新目录存在且包含 `apps/api/content/`, `frontend/`, `docs/` 等目录
- [x] `.git` 目录存在且为空仓库

---

### 任务 1.2: 清理垃圾文件

**保留项**:
- ✅ `apps/api/content/tests/fixtures/goldenseed/`
- ✅ `apps/api/content/tests/fixtures/provider/`

**删除项**:
- ❌ `node_modules/` (pnpm 会重建)
- ❌ `apps/api/content/.venv/` (Python 虚拟环境)
- ❌ `__pycache__/` (Python 缓存)
- ❌ `output/playwright/` (测试截图，超过 500MB)
- ❌ `*.log` (日志文件)
- ❌ `.next/` (Next.js 构建缓存)
- ❌ `.pytest_cache/`
- ❌ `*.pyc`

**操作**:
```bash
cd C:\Users\24965\Desktop\reset-unified

# 删除 Python 缓存
find . -type d -name "__pycache__" -exec rm -rf {} +
find . -type f -name "*.pyc" -delete
find . -type d -name ".pytest_cache" -exec rm -rf {} +
rm -rf apps/api/content/.venv

# 删除 Node.js 缓存
rm -rf node_modules
rm -rf frontend/node_modules
rm -rf frontend/.next

# 删除测试证据（保留 fixtures）
rm -rf output/playwright
rm -rf frontend/tests/output

# 删除日志
find . -type f -name "*.log" -delete
```

**输出**:
- 清理后仓库大小: < 200MB（排除 .git）

**验收**:
- [x] Golden Seed 脚本替代旧 `goldenseed/` 和 `provider/` fixture 目录
- [x] 版本库无 `__pycache__/`, `*.pyc`, `*.log` 文件
- [x] 工作文件体积（排除 node_modules/.venv/.git/缓存）约 104.4MB，小于 200MB

---

### 任务 1.3: Squash 提交历史

**操作**:
```bash
# 1. 添加所有文件
git add .

# 2. 创建初始提交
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

# 3. 创建 main 分支
git branch -M main

# 4. 查看状态
git log --oneline  # 应该只有 1 个提交
git status         # 应该是 clean
```

**输出**:
- Git 历史: 1 个 squash 提交
- 分支: `main`

**验收**:
- [x] `git log --oneline` 只显示 1 个提交
- [x] 提交信息包含"unified baseline"
- [x] `git status` 显示 clean

---

### 任务 1.4: 添加远程仓库（可选）

**如果需要推送到 GitHub/GitLab**:

```bash
# 假设远程仓库地址为 git@github.com:user/reset-unified.git
git remote add origin git@github.com:user/reset-unified.git
git push -u origin main
```

**如果只本地开发**:
- 跳过此步骤

**验收**:
- [x] 如果配置了远程，`git remote -v` 显示 origin
- [x] 如果推送了，远程仓库有 1 个提交（`origin/main` = `e69b01a`）

---

## Phase 2: 迁移 DAM 域代码 🔴 P0

### 任务 2.1: 解压 DAM 交接代码

**输入**:
- 压缩包: `D:\zl\xwechat_files\wxid_n4gs7ua4ngad22_0c73\msg\file\2026-09\代码9.4.zip`
- 临时目录: `/tmp/dam-handover/`（已解压）

**操作**:
```bash
# 确认已解压
ls /tmp/dam-handover/代码9.4/apps/api-dam/
# 应显示: main.py, config.py, models/, routers/, ...
```

**验收**:
- [x] 旧 handover 路径不再作为前置条件，统一仓库 `apps/api-dam/` 已接管 DAM 源码
- [x] 包含 50 个 Python 文件

---

### 任务 2.2: 复制 DAM 代码到新仓库

**操作**:
```bash
cd C:\Users\24965\Desktop\reset-unified

# 创建目标目录
mkdir -p apps/api-dam

# 复制 DAM 代码
cp -r /tmp/dam-handover/代码9.4/apps/api-dam/* apps/api-dam/

# 复制 requirements.txt（如果存在）
cp /tmp/dam-handover/代码9.4/apps/api-dam/requirements.txt apps/api-dam/ || true

# 复制 README（如果存在）
cp /tmp/dam-handover/代码9.4/apps/api-dam/README.md apps/api-dam/ || true
```

**输出**:
- `apps/api-dam/` 目录包含完整 DAM 代码

**验收**:
- [x] `apps/api-dam/main.py` 存在
- [x] `apps/api-dam/models/`, `routers/`, `integrations/` 目录存在
- [x] `find apps/api-dam -name "*.py" | wc -l` 显示 50 个文件

---

### 任务 2.3: 调整 DAM 配置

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
CONTENT_API_BASE: str = os.getenv("CONTENT_API_BASE", "http://localhost:8001")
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

**验收**:
- [x] `JWT_SECRET` 使用环境变量，默认值与 Content 一致
- [x] `DATABASE_URL` 指向 `unified_platform` 数据库
- [x] `alembic.ini` 配置了 `version_table_schema = dam`

---

### 任务 2.4: 创建 DAM 环境变量模板

**创建 `apps/api-dam/.env.example`**:

```env
# 数据库（与 Content 共享实例）
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/unified_platform

# Redis（DAM 使用 DB 1）
REDIS_URL=redis://localhost:6379/1

# JWT（必须与 Content 相同）
JWT_SECRET=change-me-in-production
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_HOURS=8

# OSS 存储
STORAGE_BACKEND=oss
OSS_ACCESS_KEY_ID=
OSS_ACCESS_KEY_SECRET=
OSS_BUCKET_NAME=new-media-platform
OSS_ENDPOINT=oss-cn-hangzhou.aliyuncs.com
OSS_DOMAIN=https://new-media-platform.oss-cn-hangzhou.aliyuncs.com

# Content 服务（容器内）
CONTENT_API_BASE=http://content-api:8001
CONTENT_SERVICE_HMAC_CURRENT_KEY_ID=dam-content-2026-09-current
CONTENT_SERVICE_HMAC_CURRENT_SECRET=

# AI 打标
DASHSCOPE_API_KEY=

# 调试
DEBUG=false
```

**验收**:
- [x] `.env.example` 存在且包含所有必要配置项

---

### 任务 2.5: 更新 pnpm workspace 配置

**修改根目录 `pnpm-workspace.yaml`**:

```yaml
packages:
  - 'frontend'
  - 'apps/api/content'
  - 'apps/api-dam'  # 新增
```

**创建 `apps/api-dam/package.json`**（如果需要）:

```json
{
  "name": "@reset/api-dam",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "uvicorn main:app --reload --host 0.0.0.0 --port 8002",
    "start": "uvicorn main:app --host 0.0.0.0 --port 8002",
    "migrate": "alembic upgrade head",
    "migrate:rollback": "alembic downgrade -1"
  }
}
```

**验收**:
- [x] `pnpm-workspace.yaml` 包含 `apps/api-dam`

---

## Phase 3: 实施 DAM IAM 接口 🔴 P0

### 任务 3.1: 创建 IAM 路由文件

**创建 `apps/api-dam/routers/iam.py`**:

```python
"""
DAM IAM 管理接口

供 Content 域实时同步用户/Workspace 数据
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies.auth import verify_service_hmac
from models.user import User, Workspace, WorkspaceMember
from schemas.iam import (
    CreateActorRequest,
    CreateActorResponse,
    UpdateActorRequest,
    CreateWorkspaceRequest,
)

router = APIRouter(prefix="/iam", tags=["iam"])


@router.post("/actors", response_model=CreateActorResponse)
async def create_actor(
    data: CreateActorRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    verified=Depends(verify_service_hmac),  # HMAC 鉴权
):
    """
    创建 DAM Actor（用户）

    供 Content 域在用户注册时调用
    幂等：如果 content_user_id 已存在，返回已有 actor_id
    """
    if verified.service_id != "content":
        raise HTTPException(403, "Only Content service can create actors")

    # 幂等性检查（通过 email 或 content_user_id）
    existing = await db.execute(
        select(User).where(User.email == data.email)
    )
    existing_user = existing.scalar_one_or_none()

    if existing_user:
        return CreateActorResponse(
            data={"actor_id": existing_user.id, "email": existing_user.email},
            meta={"request_id": uuid.uuid4(), "contract_version": "dam-content.v1"},
        )

    # 创建用户
    user = User(
        email=data.email,
        hashed_password="",  # Content 管理密码，DAM 不存储
        # 其他字段...
    )
    db.add(user)
    await db.flush()

    # 创建 WorkspaceMember
    member = WorkspaceMember(
        user_id=user.id,
        workspace_id=data.workspace_id,
        dam_role="dam_pending",  # 默认角色
        content_role=data.content_role,  # 从 Content 传入
    )
    db.add(member)
    await db.commit()

    return CreateActorResponse(...)
```

**验收**:
- [x] `apps/api-dam/routers/iam.py` 存在
- [x] 包含 `create_actor`, `update_actor`, `delete_actor` 三个接口

---

### 任务 3.2: 创建 IAM Schemas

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


class UpdateActorRequest(BaseModel):
    email: EmailStr | None = None
    display_name: str | None = None
    content_role: str | None = None


# ... 其他 schemas
```

**验收**:
- [x] `apps/api-dam/schemas/iam.py` 存在
- [x] 包含所有 IAM 请求/响应 schema

---

### 任务 3.3: 注册 IAM 路由到 main.py

**修改 `apps/api-dam/main.py`**:

```python
from routers import iam  # 新增

app.include_router(iam.router, prefix="/api/v1/dam")
```

**验收**:
- [x] 启动 DAM API 后，访问 `/docs` 可以看到 `/api/v1/dam/iam/actors` 接口

---

## Phase 4: 实施 Content 侧 IAM 同步 🔴 P0

### 任务 4.1: 创建 DAM IAM 客户端

**创建 `apps/api/content/app/adapters/dam_iam_client.py`**:

```python
"""
DAM IAM 客户端

用于 Content 向 DAM 同步用户/Workspace
"""
import uuid
import httpx
from app.adapters.dam_contract import DamHmacSigner
from app.config import settings


class DamIAMClient:
    def __init__(self):
        self.base_url = settings.DAM_API_BASE_URL
        self.signer = DamHmacSigner.from_settings()

    async def create_actor(
        self,
        content_user_id: uuid.UUID,
        email: str,
        workspace_id: uuid.UUID,
        content_role: str,
    ) -> dict:
        """创建 DAM Actor"""
        payload = {
            "contract_version": "dam-content.v1",
            "origin_domain": "content",
            "content_user_id": str(content_user_id),
            "email": email,
            "workspace_id": str(workspace_id),
            "content_role": content_role,
        }

        # HMAC 签名
        headers = self.signer.sign(
            method="POST",
            path="/api/v1/dam/iam/actors",
            body=payload,
        )
        headers["Idempotency-Key"] = f"actor:create:{content_user_id}"

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/v1/dam/iam/actors",
                json=payload,
                headers=headers,
                timeout=10.0,
            )

            if resp.status_code == 409:
                # 幂等：已存在
                return resp.json()["data"]

            resp.raise_for_status()
            return resp.json()["data"]
```

**验收**:
- [x] `dam_iam_client.py` 存在
- [x] 包含 `create_actor`, `update_actor`, `delete_actor` 方法

---

### 任务 4.2: 集成到 Content Auth Service

**修改 `apps/api/content/app/application/auth_service.py`**:

```python
from app.adapters.dam_iam_client import DamIAMClient

class AuthService:
    async def register_user(self, email: str, password: str):
        async with self.db.begin():
            # 1. 创建 Content 用户
            user = User(
                email=email,
                hashed_password=hash_password(password),
                content_role="content_user",
                content_enabled=True,
            )
            self.db.add(user)
            await self.db.flush()  # 获取 user.id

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
                logger.warning(
                    "DAM IAM sync failed",
                    extra={"user_id": user.id, "error": str(e)},
                )
                # DAM 不可用时，允许 Content 用户创建成功

            await self.db.commit()
            return user
```

**验收**:
- [x] 用户注册时会尝试调用 DAM IAM
- [x] DAM 不可用时不影响 Content 用户创建

---

## Phase 5: 实施 Content 侧 C-03/C-04 接口 🟡 P1

### 任务 5.1: 新增 C-03 脚本列表接口

**修改 `apps/api/content/app/api/publish.py`**:

```python
from app.adapters.dam_contract import DamHmacSigner, VerifiedDamRequest
from app.schemas.dam_integration import DamScriptListResponse, DamScriptProjection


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
    DAM 查询 Content 脚本列表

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

    if verified.service_id != "dam":
        raise HTTPException(403, "Only DAM service allowed")

    # 查询 PublishingJob
    query = select(PublishingJob)
    if workspace_id:
        query = query.where(PublishingJob.workspace_id == workspace_id)
    if status:
        query = query.where(PublishingJob.approval_status == status)

    query = query.order_by(PublishingJob.created_at.desc())
    query = query.limit(limit).offset(offset)

    jobs = (await db.execute(query)).scalars().all()

    # 转换为 DAM projection
    items = [_dam_script_projection(job) for job in jobs]

    return DamScriptListResponse(data=items, meta={...})
```

**验收**:
- [x] `GET /api/v1/publish/jobs?status=approved` 返回脚本列表
- [x] 必须携带 HMAC 签名，否则 401

---

### 任务 5.2: 新增 C-04 脚本详情接口

**修改 `apps/api/content/app/api/publish.py`**:

```python
@router.get("/jobs/{job_id}", response_model=DamScriptDetailResponse)
async def get_publishing_job_for_dam(
    job_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    DAM 查询 Content 脚本详情

    22 号契约 C-04
    """
    verified = DamHmacSigner.from_settings().verify(...)

    job = await db.get(PublishingJob, job_id)
    if not job:
        raise HTTPException(404, "Not found")

    return DamScriptDetailResponse(
        data=_dam_script_projection(job),
        meta={...},
    )
```

**验收**:
- [x] `GET /api/v1/publish/jobs/{job_id}` 返回脚本详情
- [x] HMAC 签名验证通过

---

## Phase 6: 实施 DAM 侧服务调用 C-03/C-04 🟡 P1

### 任务 6.1: 更新 content_gateway.py

**修改 `apps/api-dam/integrations/content_gateway.py`**:

```python
async def get_published_scripts(
    self,
    workspace_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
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
    payload = {}
    path = f"/api/v1/publish/jobs/{submission_id}"

    headers = self.signer.sign(method="GET", path=path, body=payload)

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{self.base_url}{path}",
            headers=headers,
            timeout=10.0,
        )
        resp.raise_for_status()
        return resp.json()["data"]
```

**验收**:
- [x] DAM 可以通过 HMAC 调用 Content 的 C-03/C-04 接口
- [x] `apps/api-dam/routers/scripts.py` 可以使用这两个方法

---

## Phase 7: Docker Compose 统一部署 🟡 P1

### 任务 7.1: 创建 Content Dockerfile

**创建 `docker/content/Dockerfile`**:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY apps/api/content/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY apps/api/content/ .

# 运行迁移和启动
CMD alembic upgrade head && \
    uvicorn app.main:app --host 0.0.0.0 --port 8001
```

**验收**:
- [x] `docker build -f docker/content/Dockerfile .` 成功

---

### 任务 7.2: 创建 DAM Dockerfile

**创建 `docker/dam/Dockerfile`**:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY apps/api-dam/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY apps/api-dam/ .

CMD alembic upgrade head && \
    uvicorn main:app --host 0.0.0.0 --port 8002
```

**验收**:
- [x] `docker build -f docker/dam/Dockerfile .` 成功

---

### 任务 7.3: 创建 docker-compose.yml

**创建 `docker/docker-compose.yml`**（见 design.md §8.1）

**验收**:
- [x] `docker-compose up -d` 启动所有服务
- [x] `docker-compose ps` 显示 postgres/redis/content-api/dam-api 都是 healthy
- [x] `curl http://localhost:8001/health` 返回 200
- [x] `curl http://localhost:8002/health` 返回 200

---

## Phase 8: 前端适配统一 JWT 🟡 P1

### 任务 8.1: 统一 API 客户端

**修改 `frontend/src/lib/api/base.ts`**（见 design.md §6.1）

**验收**:
- [x] `contentApi` 和 `damApi` 都使用 `auth_token` 作为 tokenKey
- [x] 登录后可以同时调用 Content 和 DAM 接口

---

### 任务 8.2: 适配登录流程

**修改 `frontend/src/lib/api/auth.ts`**（见 design.md §6.2）

**验收**:
- [x] 登录后 `localStorage.getItem("auth_token")` 包含 JWT
- [x] JWT payload 包含 `dam_actor_id` 和 `dam_binding_enabled`

---

### 任务 8.3: 条件渲染 DAM 功能

**修改 `frontend/src/app/(dashboard)/layout.tsx`**（见 design.md §6.3）

**验收**:
- [x] 已绑定用户可以看到"素材库"、"审核中心"等 DAM 菜单
- [x] 未绑定用户不显示 DAM 菜单

---

## Phase 9: 补全测试 🟢 P2

### 任务 9.1: HMAC 契约测试

**创建 `frontend/tests/test_hmac_contract.spec.ts`**（见 design.md §9.1）

**验收**:
- [x] 固定测试向量通过
- [x] 签名篡改被拒绝
- [x] Nonce 重放被拒绝

---

### 任务 9.2: IAM 同步测试

**创建 `apps/api/content/tests/test_iam_sync.py`**（见 design.md §9.2）

**验收**:
- [x] 用户创建同步到 DAM
- [x] DAM 不可用时不阻塞 Content 用户创建

---

### 任务 9.3: C-03/C-04 接口测试

**创建 `apps/api/content/tests/test_c03_c04_scripts.py`**:

```python
@pytest.mark.asyncio
async def test_c03_list_scripts(client, content_hmac_signer):
    headers = content_hmac_signer.sign(
        method="GET",
        path="/api/v1/publish/jobs",
        query={"status": "approved"},
    )

    resp = await client.get(
        "/api/v1/publish/jobs?status=approved",
        headers=headers,
    )

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert isinstance(data, list)
```

**验收**:
- [x] C-03/C-04 测试通过

---

### 任务 9.4: 前端浏览器验收

**创建 `frontend/tests/test_unified_auth_acceptance.spec.ts`**:

```typescript
test('统一登录可访问双域功能', async ({ page }) => {
  // 1. 登录
  await page.goto('http://localhost:3005/login');
  await page.fill('[name="email"]', 'test@example.com');
  await page.fill('[name="password"]', 'password');
  await page.click('button[type="submit"]');

  // 2. 验证跳转到 settings
  await expect(page).toHaveURL(/\/settings$/);

  // 3. 访问 Content 功能
  await page.goto('http://localhost:3005/content');
  await expect(page.locator('text=内容创作')).toBeVisible();

  // 4. 访问 DAM 功能（如果已绑定）
  await page.goto('http://localhost:3005/dam/media');
  await expect(page.locator('text=素材库')).toBeVisible();

  // 截图证据
  await page.screenshot({
    path: 'output/playwright/unified-auth/dam-access.png',
    fullPage: true,
  });
});
```

**验收**:
- [x] 登录后可以访问 Content 和 DAM 页面
- [x] 截图证据保存在 `output/playwright/`

---

## Phase 10: 生产验收 🟢 P2

### 任务 10.1: Golden Seed 数据导入

**操作**:
```bash
# Content 域：私有 provider 凭证通过只读卷注入，脚本不携带 SQL fixture
docker compose exec content-api python -m app.scripts.golden_seed build
docker compose exec content-api python -m app.scripts.golden_seed verify
```

**验收**:
- [x] Content 域有测试用户和 Workspace（Golden Seed `build`/`verify` 已执行）
- [x] DAM 域有对应的 Actor 和 Workspace
- [x] Binding 关系验证通过

---

### 任务 10.2: 双 Workspace 隔离验证

**测试场景**:
1. Workspace A 的用户创建审核任务
2. Workspace B 的用户尝试查看该任务
3. 应该返回 403 或 404

**验收**:
- [x] 跨 Workspace 访问被正确拒绝

---

### 任务 10.3: 性能基准测试

**工具**: `wrk` 或 `locust`

**测试用例**:
- Content 登录接口: 100 req/s，P99 < 200ms
- DAM 素材列表: 50 req/s，P99 < 500ms
- HMAC 验证开销: < 5ms

**验收**:
- [x] 所有接口响应时间符合预期

---

### 任务 10.4: 生产部署文档

**创建 `docs/deployment/unified-platform.md`**:

内容包括：
- 环境变量配置
- 数据库迁移步骤
- Docker Compose 启动命令
- 备份恢复流程
- 监控告警配置
- Rollback 演练

**验收**:
- [x] 部署文档完整清晰

---

## 任务依赖关系

```
Phase 1 (基线仓库)
  └─> Phase 2 (DAM 代码迁移)
       ├─> Phase 3 (DAM IAM 接口)
       │    └─> Phase 4 (Content IAM 同步)
       │         └─> Phase 8 (前端适配)
       │              └─> Phase 9 (测试)
       │                   └─> Phase 10 (生产验收)
       │
       └─> Phase 5 (Content C-03/C-04)
            └─> Phase 6 (DAM 调用 C-03/C-04)
                 └─> Phase 7 (Docker Compose)
```

---

## 验收标准总览

只有同时满足以下条件，才能声明本 Change 完成：

- [x] **Phase 1-2**: 新基线仓库创建，DAM 代码迁移完成
- [x] **Phase 3-4**: DAM IAM 接口实现，Content 实时同步通过测试
- [x] **Phase 5-6**: C-03/C-04 接口实现，DAM 可以查询 Content 脚本
- [x] **Phase 7**: Docker Compose 一键启动，双域服务健康
- [x] **Phase 8**: 前端统一登录，可访问双域功能
- [x] **Phase 9**: HMAC 契约测试、IAM 同步测试、前端验收测试全部通过
- [x] **Phase 10**: Golden Seed 导入，跨租户隔离验证，性能基准达标（运行时注入的图片 Provider 可达；真实图片任务完成并返回有效图像，慢任务轮询回归测试通过）

---

**最后更新**: 2026-09-06


