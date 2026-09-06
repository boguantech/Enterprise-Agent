# Unified Platform 部署手册

## 运行前提

- Docker Engine 24+ 与 Compose v2
- 可用端口：3005、5432、6379、8001、8002、9000、9001
- 生产环境必须替换 `.env` 中的 `JWT_SECRET` 与双向 HMAC 密钥

## 配置

复制模板并填写密钥：

```powershell
Copy-Item .env.example .env
```

Content 与 DAM 使用同一个 PostgreSQL 数据库；Content 表位于 `public` schema，DAM 表位于 `dam` schema。Redis 使用 DB 0/1 隔离，MinIO 提供本地对象存储。

## 启动与迁移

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
