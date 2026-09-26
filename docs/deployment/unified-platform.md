# Unified Platform 部署手册

## 运行前提

- Docker Engine 24+ 与 Compose v2
- 默认端口：3005、55444、8001、8002、9000、MinIO 控制台 9002；控制台宿主端口由 `scripts/compose-auto-ports.ps1` 从 9002 起按占用情况递增，S3 API 固定 9000。
- 生产环境必须替换 `.env` 中的 `JWT_SECRET` 与双向 HMAC 密钥

## 配置

复制模板并填写密钥：

```powershell
Copy-Item .env.example .env
```

Content 与 DAM 使用同一个 PostgreSQL 数据库；Content 表位于 `public` schema，DAM 表位于 `dam` schema。系统不依赖 Redis：请求幂等、防重放和任务状态由 PostgreSQL 承担，网络限流由入口网关/反向代理负责。本地 Compose 使用 MinIO 进行真实 S3-compatible 验收；生产部署只替换 `STORAGE_ENDPOINT`、`STORAGE_PUBLIC_ENDPOINT`、凭据、bucket、region 和 addressing style，不修改领域、路由或前端代码。MinIO 不属于生产合同，完成本地验收后可删除其服务与卷。

## 启动与迁移

Compose Python 镜像默认使用 `https://mirrors.aliyun.com/pypi/simple/`，支持通过 `PIP_INDEX_URL` 覆盖为企业内部 PyPI。依赖版本仍由各服务 requirements 文件固定；依赖层优先复用 Docker 缓存。

```powershell
docker compose up -d --build
docker compose ps
```

容器启动时执行各自 Alembic 迁移。检查接口：

```powershell
Invoke-WebRequest http://localhost:8001/health
Invoke-WebRequest http://localhost:8002/health
Invoke-WebRequest http://localhost:3005
```

## Golden Seed

将供应商私有凭证写入 `golden-secrets/providers.env`，并以只读卷挂载到 `content-api` 后执行：

```powershell
docker compose exec content-api python -m app.scripts.golden_seed build
docker compose exec postgres psql -U postgres -d unified_platform -c "SELECT COUNT(*) FROM public.users;"
docker compose exec postgres psql -U postgres -d unified_platform -c "SELECT COUNT(*) FROM dam.users;"
```

验证 Content 用户的 `dam_actor_id`、`dam_binding_enabled` 与 DAM 成员关系均已写入。

## 备份与恢复

```powershell
docker compose exec postgres pg_dump -U postgres -d unified_platform -Fc -f /tmp/unified.dump
docker compose cp postgres:/tmp/unified.dump .\unified.dump
docker compose cp .\unified.dump postgres:/tmp/unified.dump
docker compose exec postgres pg_restore -U postgres -d unified_platform --clean --if-exists /tmp/unified.dump
```

## 日志与回滚

```powershell
docker compose logs --tail=200 content-api
docker compose logs --tail=200 dam-api
docker compose down
```

发布失败时保留数据库卷，回滚到上一镜像后重新执行 `docker compose up -d`；只有确认需要重建数据时才使用 `docker compose down -v`。

## 监控要点

- `/health`：服务存活与容器健康检查
- PostgreSQL：`public.alembic_version` 与 `dam.alembic_version` 必须分别存在
- HMAC：检查 key id、时间戳窗口、nonce 重放拒绝日志
- 前端：浏览器登录后同时验证 Content 页面与已绑定用户的 DAM 菜单

## 测试环境隔离

从仓库根目录执行测试时，先启动当前 Compose，再显式指向本地 PostgreSQL 端口；不要继承宿主 `DATABASE_URL`：

```powershell
$env:PYTHONPATH = "apps/api-dam"
Push-Location apps/api-dam
python -m pytest tests -q
Pop-Location

$env:PYTHONPATH = "."
$env:DATABASE_URL = "postgresql+asyncpg://postgres:postgres@127.0.0.1:55444/unified_platform"
Push-Location apps/api/content
python -m pytest tests -q
Pop-Location
```

DAM 隔离 PostgreSQL migration 使用 `DAM_RUN_POSTGRES_INTEGRATION=1` 的现有测试模块；它创建一次性数据库并清理。宿主 `ship` 数据库、宿主 `DATABASE_URL` 和其他 worktree 端口不属于证据环境。
