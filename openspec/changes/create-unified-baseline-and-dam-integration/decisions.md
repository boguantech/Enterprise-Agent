# 统一基线仓库关键决策记录

> **Change ID**: `create-unified-baseline-and-dam-integration`
> **决策日期**: 2026-09-05
> **决策方法**: 逐个冲突逼问 + 代码事实验证

---

## 决策总览

本文档记录了通过 grilling 工具逐个澄清的 5 个核心架构冲突及其最终决策。

---

## 冲突 1：用户认证架构

### 发现的矛盾

- **DAM 代码现状**: 完整的 `dam.users` 表（包含 email/password/role）+ JWT 签发逻辑
- **Content 代码现状**: 完整的 `public.users` 表 + `dam_actor_id` nullable 字段 + JWT 签发逻辑
- **22 号契约**: "Content 可以继续保留现有本地 User/Workspace 主键，binding 是可空 expand 字段"

### 最终决策

**方案 B：双表并存 + nullable binding**

| 项 | 决策 |
|---|---|
| **Content 用户表** | 保留完整的 `public.users` 表（email/hashed_password/content_role/content_enabled） |
| **DAM 用户表** | 保留完整的 `dam.users` 表（email/hashed_password/dam_role） |
| **Binding 字段** | Content 增加 `dam_actor_id` (UUID, nullable, unique)，已实现 |
| **独立用户** | Content 用户可以独立存在（`dam_actor_id = NULL`），只能使用 Content 功能 |
| **绑定用户** | `dam_actor_id NOT NULL + dam_binding_enabled = true` 后可使用跨域功能 |

### 理由

1. Content 代码已经实现了这个模式（binding 字段 + CheckConstraint 已存在）
2. 符合 22 号契约"binding 是可空 expand 字段"
3. 允许 Content 在 DAM 未就绪时仍能独立运行
4. 减少迁移风险，Content 现有用户无需强制绑定

---

## 冲突 2：JWT 签发策略

### 用户需求

> "有没有办法能够统一用户可见登录入口的同时，一次登录根据用户 RBAC/ABAC 控制即可使用 content/dam 的不同功能？"

### 发现的事实

- **DAM WorkspaceMember 表**: 同时包含 `dam_role` 和 `content_role` 字段
- **Content User 表**: 有 `content_role` 和 `content_enabled` 字段

### 最终决策

**Content 主导 + DAM IAM 实时同步**

| 项 | 决策 |
|---|---|
| **统一登录入口** | 前端调用 Content `/api/v1/auth/login` |
| **JWT 签发者** | Content 域 |
| **JWT payload** | `{sub: content_user_id, content_role, content_enabled, dam_actor_id?, dam_binding_enabled?, workspace_id, dam_workspace_id?}` |
| **IAM 同步时机** | 用户创建/更新/删除时，Content 实时调用 DAM IAM 接口同步 |
| **DAM IAM 接口** | 新增 `POST /dam/iam/actors`, `PATCH /dam/iam/actors/{id}`, `DELETE /dam/iam/actors/{id}` |
| **前端访问 DAM** | 可直接使用 Content 签发的 JWT 调用 DAM 接口（DAM 验证 JWT 中的 dam_actor_id） |
| **服务间调用** | Content ↔ DAM 使用 HMAC 服务鉴权 |

### 实时同步流程

```
1. 前端 POST /api/v1/auth/register
   ↓
2. Content 创建 public.users 记录
   ↓
3. Content 调用 DAM POST /dam/iam/actors (HMAC 鉴权)
   ↓
4. DAM 创建 dam.users 记录，返回 actor_id
   ↓
5. Content 更新 user.dam_actor_id = actor_id
   ↓
6. Content 签发包含 dam_actor_id 的 JWT
   ↓
7. 前端使用此 JWT 可访问 Content 和 DAM 接口
```

### 理由

1. 真正的统一登录入口
2. 一次登录即可访问双域功能
3. 前端可直接调用 DAM 接口，无需 Content 代理所有请求
4. 符合用户"RBAC/ABAC 控制"需求
5. DAM WorkspaceMember 表已经设计了 `content_role` 字段，说明 DAM 开发者预期了这种模式

---

## 冲突 3：D-01～D-08 接口编号

### 发现的矛盾

- **我写的 README.md**: D-01 是"创建审核任务"
- **22 号契约原文**: D-01 是"创建审核任务"（经读取文件确认）
- **矛盾已解除**: 两者一致

### 最终决策

**以 22 号契约原文为准**

| 编号 | 接口 | 说明 |
|------|------|------|
| D-01 | `POST /api/v1/dam/{workspace_id}/review-tasks` | 创建审核任务 |
| D-02 | `GET /api/v1/dam/{workspace_id}/review-tasks/{task_id}` | 查询审核任务 |
| D-03 | `GET /api/v1/dam/{workspace_id}/media` | 素材列表 |
| D-04 | `GET /api/v1/dam/{workspace_id}/media/{media_id}` | 素材详情 |
| D-05 | `GET /api/v1/dam/{workspace_id}/media/{media_id}/download` | 素材短期访问 |
| D-06 | `GET /api/v1/dam/{workspace_id}/videos` | 成片列表 |
| D-07 | `GET /api/v1/dam/{workspace_id}/videos/{video_id}` | 成片详情 |
| D-08 | `GET /api/v1/dam/{workspace_id}/videos/{video_id}/download` | 成片短期访问 |

**C 侧接口**:

| 编号 | 接口 | 说明 |
|------|------|------|
| C-01 | `POST /api/v1/publish/callback` | 审批结果回调（已实现） |
| C-02 | `POST /api/v1/integrations/dam/events` | 生命周期事件（已实现） |
| C-03 | `GET /api/v1/publish/jobs?status=approved` | 已审批脚本列表（需新增） |
| C-04 | `GET /api/v1/publish/jobs/{job_id}` | 脚本详情（需新增） |

### 代码事实验证

- ✅ Content 已实现 C-01: `apps/api/content/app/api/publish.py:710 @router.post("/callback")`
- ✅ Content 已实现 C-02: `apps/api/content/app/api/dam_integrations.py:92 @router.post("/events")`
- ✅ Content 已有 PublishingJob 数据模型，C-03/C-04 只需新增路由
- ✅ DAM 代码已实现 D-01～D-08 路由

---

## 冲突 4：数据库架构

### 发现的事实

- **Content 域**: 使用 `public` schema（默认，无 `__table_args__` 指定）
- **DAM 域**: 使用 `dam` schema（所有表都有 `__table_args__ = {"schema": "dam"}`）
- **Content 迁移**: 已有多个 Alembic 迁移文件在 `apps/api/content/alembic/versions/`
- **DAM 迁移**: 3 个 Alembic 迁移文件

### 最终决策

**双 schema 单库 + 双 alembic_version 表**

| 项 | 决策 |
|---|---|
| **数据库实例** | 单 PostgreSQL 实例 |
| **Content schema** | `public` |
| **DAM schema** | `dam` |
| **Alembic 版本表** | `public.alembic_version` (Content) + `dam.alembic_version` (DAM) |
| **迁移管理** | 各自独立，分别运行 `alembic upgrade head` |
| **跨 schema 查询** | 允许（如验证 binding） |

### 迁移运行命令

```bash
# Content 迁移
cd apps/api/content
alembic upgrade head

# DAM 迁移
cd apps/api-dam
alembic upgrade head
```

### 理由

1. 物理隔离清晰，各域表不会命名冲突
2. 允许跨 schema JOIN（验证 binding、审计）
3. 各自独立升级，互不影响
4. 单库备份恢复简单

---

## 冲突 5：C-03/C-04 实现状态

### 发现的事实

- ✅ Content 已实现 C-01: `POST /publish/callback`（line 710）
- ✅ Content 已实现 C-02: `POST /integrations/dam/events`（dam_integrations.py）
- ❌ Content 未实现 C-03: `GET /publish/jobs?status=approved`
- ❌ Content 未实现 C-04: `GET /publish/jobs/{job_id}`（有 `/publish/jobs/{job_id}` 但不符合 DAM 服务鉴权要求）

### 最终决策

**新增 C-03/C-04 路由**

在 `apps/api/content/app/api/publish.py` 中新增：

```python
@router.get("/jobs", response_model=DamScriptListResponse)
async def get_publishing_jobs_for_dam(
    status: str | None = Query(None),  # approved/rejected/...
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # 验证 DAM 服务鉴权（HMAC）
    verified = DamHmacSigner.from_settings().verify(...)
    # 查询 PublishingJob 表
    # 返回符合 22 号契约的 script projection
    ...

@router.get("/jobs/{job_id}", response_model=DamScriptDetailResponse)
async def get_publishing_job_for_dam(
    job_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # 同上，验证 DAM 服务鉴权
    ...
```

### 理由

1. 复用现有 PublishingJob 数据模型，无需新增表
2. DAM 通过 HTTP 调用获取脚本，符合域边界设计
3. Content 已有完整的 HMAC 验证逻辑（`DamHmacSigner`），可直接复用
4. 两个路由实现工作量小

---

## 决策影响总结

| 决策 | 影响域 | 新增工作量 | 复用代码 |
|------|--------|-----------|---------|
| 双表并存 + binding | Content, DAM | 无（已实现） | Content 已有 binding 字段和约束 |
| Content 主导 + IAM 同步 | Content, DAM | **中**（DAM 需新增 3 个 IAM 接口） | Content 已有 JWT 签发和验证 |
| 22 号契约编号 | 文档 | 无 | 无 |
| 双 alembic_version 表 | 数据库 | 无（已实现） | 各自独立迁移 |
| 新增 C-03/C-04 | Content | **小**（2 个 GET 路由） | 复用 PublishingJob 和 DamHmacSigner |

**总新增工作量**：
- DAM 侧：3 个 IAM 管理接口（POST/PATCH/DELETE actors）
- Content 侧：2 个脚本查询接口（GET /jobs, GET /jobs/{id}）
- 文档修订：更新 design.md 和 tasks.md

**无需新增**：
- ❌ 不需要统一的 IAM 数据库
- ❌ 不需要第二套登录流程
- ❌ 不需要 token 交换机制
- ❌ 不需要合并 Alembic 迁移目录

---

## 下一步行动

基于上述决策，下一步应该：

1. ✅ 更新 `design.md`，补充以下章节：
   - 统一登录与 JWT 结构
   - DAM IAM 接口设计
   - 实时同步流程图
   - C-03/C-04 接口规范

2. ✅ 更新 `tasks.md`，拆分成可执行任务：
   - Phase X: DAM 新增 IAM 接口
   - Phase Y: Content 新增 C-03/C-04
   - Phase Z: 前端适配统一 JWT

3. ✅ 创建新基线仓库并清理垃圾文件

4. ✅ 迁移 DAM 域代码到 `apps/api-dam/`

---

**决策确认人**: 用户（通过 grilling 工具逐个确认）
**文档编写人**: Claude Code (Anthropic)
**最后更新**: 2026-09-05
