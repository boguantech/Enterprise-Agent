# DAM migration runbook (`dam-content.v1`)

本手册只描述当前 `apps/api-dam` 迁移链。迁移在独立 `dam-migrate` 容器中执行，目标 schema 固定为 `dam`；Content schema 不由 DAM 迁移器修改，也不存在跨 schema 外键。

## 发布顺序

1. 构建不可变 DAM 镜像并执行 `alembic upgrade head`。
2. 先运行 expand/backfill 迁移，再切换 API/worker；重复执行必须幂等。
3. 只追加或收窄 DAM 投影字段，不改写 `ReviewTask` 的 approved/rejected/sent 历史事实。回填只写空值或新投影，不重算旧 snapshot/hash。
4. 新版本在 API/worker 健康检查通过后才允许流量进入；失败时停止新命令，保留已持久化领域事实和 outbox 原 event identity/payload。

当前链为 `001`～`011`。`008` 删除 `dam.users.hashed_password`，`010` 删除不可达 callback 列，`011` 以 expand/backfill 方式对齐 media-script source domain/source ID 关系：历史 Content 行保留并映射为 `source_domain=content`，旧 publishing job 列改为 nullable；Content 仍是密码权威方，生产回滚使用 forward-fix，不重新启用 DAM 登录。

## 运行与验证

```powershell
docker compose run --rm dam-migrate alembic upgrade head
docker compose exec -T postgres psql -U postgres -d DAM_platform -c "select version_num from dam.alembic_version"
docker compose run --rm dam-migrate alembic upgrade head
```

期望版本为 `011`；第二次 upgrade 不产生变更。升级后读取历史审核任务、素材、成片、media-script relation 和 outbox，确认 snapshot/hash、resource_version、event identity/payload 未被改写；唯一冲突必须返回合同错误而不是覆盖原行。

## 故障恢复

- migration 失败：保留失败日志和数据库事实，修复迁移脚本后重新运行同一 `upgrade head`；禁止 `stamp` 跳过未执行迁移。
- API/worker 启动失败：保持旧容器或停止新流量，先完成 schema 修复；禁止用 compat/mock 响应掩盖迁移失败。
- 已批准/已发送事实错误：新增 forward-fix 迁移和审计事件，不能通过 downgrade 删除历史。
- `008` 若需回退代码：先部署兼容代码，再执行受审计的 forward-fix；不得将恢复的 nullable 列当作密码登录来源。

OSS/provider、真实 `content-dam-bindings.v1` 和四角色联合回放属于外部前置。缺失时只记录 blocked，不在迁移或验收中写入伪造成功数据。
