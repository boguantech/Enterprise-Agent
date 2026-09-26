# implement-dam-side-content-integration 验证审计（2026-09-12）

## 结论

OpenSpec strict validation 通过。`tasks.md` 共 87 项，85 项已完成，未完成 10.9、10.10。未发现应回退为未完成的已勾选实现任务；4.9、10.5、10.7、10.8 的当前证据已由最新 handover 记录覆盖历史阻塞。

| 维度 | 结果 | 事实依据 |
|---|---|---|
| 完整性 | 85/87 | `openspec status --change implement-dam-side-content-integration --json` |
| 规格覆盖 | 已覆盖 | D-01～D-08、C-01～C-04、IAM/HMAC、素材、成片、Compose、前端与安全要求均有任务和代码证据 |
| 迁移 | 通过 | DAM Alembic 001→010，重复 upgrade 幂等；运行时 schema 为 010 |
| OpenAPI | 通过 | DAM 36 paths、Content 245 paths；`dam-content.v1` route/method parity 15/15 |
| Compose | 通过 | 8 个服务健康；真实 PostgreSQL、DAM API/worker、Content API、MinIO；无 Redis |
| 浏览器 | 通过 | Golden Seed Chromium 四角色/双 Workspace HttpOnly Cookie 与 dam-proxy 矩阵；Firefox/WebKit 为可选覆盖 |
| 联合 API | 通过 | Golden Seed approve/reject、重复/迟到 callback、停启恢复、媒体软引用、D-06～D-08、C-02 删除/重放、stale-version |
| 生产运维 | 延期 | 10.9 Canary/preflight 与 10.10 compatibility removal/production sign-off 不属于当前实现 Gate |

## 任务逐项审计

- 1.1–3.8：合同 fixture、HMAC/RequestReceipt、IAM projection、领域扩展、Alembic 与真实 PostgreSQL 证据齐全。
- 4.1–4.10：D-01/D-02 审批、事务 outbox、不可变快照、真实 C-01 approve/reject、重复/迟到 callback、停启恢复均有实现和证据。
- 5.1–5.5：outbox claim/lease、有限重试、dead-letter、事件身份保留及真实 C-02 lifecycle/replay 已验证。
- 6.1–6.10：媒体、标签、上传确认、provider-neutral S3 adapter、真实 MinIO 与 Content Asset 去重/删除回流已验证。
- 7.1–7.10：C-03/C-04、成片来源校验、D-06/D-07/D-08 与单主成片链路已验证。
- 8.1–8.7：现有 DAM 页面、dam-proxy、无 mock/fallback、状态分支、静态检查、typecheck/build/lint 证据齐全。
- 9.1–9.5：启动校验、稳定错误、非 root 镜像、Compose 服务、请求体上限、CORS、日志脱敏和无 Redis 证据齐全。
- 10.1–10.8：独立测试、provider readiness、真实容器、strict validation、OpenAPI parity、联合三链路和 Chromium 浏览器矩阵已验证。
- 11.1–11.4：Content proxy/HMAC/前端接线、一次性 ETL、数据库 binding/capability projection、双 Workspace 与真实 MinIO 三链路已验证。

## 真实证据缺口

1. 10.9 尚无 real-mode preflight/canary、生产监控阈值通知或 rollback 授权证据。
2. 10.10 尚无 umbrella change 执行的旧 internal key/path 清理、compatibility removal、contract migration 与生产签署证据。

这两项是延期运维/发布项，不得回写为实现失败，也不得用 stub、mock、compat、manifest 文件或普通文件 hash 代替真实证据。

## 无效阻塞与延期项

- 缺少 manifest 输入文件或外部摘要不是阻塞：数据库 binding/capability projection 是运行时唯一事实。
- Firefox/WebKit 不是当前验收阻塞：Chromium 是必需浏览器路径。
- 监控栈接入、Canary、rollback 授权和生产签署属于稳定生产测试后的运维阶段。
- 未发现 Redis、第二请求层、第二状态库、第二审批账本或浏览器 token 存储作为运行时依赖。

## 可复核命令

```text
openspec status --change "implement-dam-side-content-integration" --json
openspec validate implement-dam-side-content-integration --strict
```


## 2026-09-12 审计重验

- Compose 配置对象级回读：`content-api`、`content-worker` 的 `DATABASE_URL` 均为 `postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform`；worker 不再读取宿主 `DATABASE_URL`。PostgreSQL 宿主端口固定为本地 `55444`，避免与其他 worktree 的 `5432`/`55443` 混用。
- `content-worker` 由 `apps/api/content/Dockerfile.browser` 真实构建成功，readiness healthcheck 校验 heartbeat、worker instance、OpenCLI、Chromium、Xvfb、x11vnc、Profile 可写；Content API 在 worker 未就绪时按 `DAM_REAL_PREFLIGHT_FAILED` 拒绝，worker fresh 后 `/health` 真实通过。
- DAM migration 在 Compose PostgreSQL 上重复 `upgrade head` 通过，`dam.alembic_version=010`。DAM live OpenAPI 为 36 paths；Content live/static OpenAPI 为 245 paths，递归对象 diff 为 0。DAM live/static 均为 36 paths；去除 OpenAPI 生成器的 additionalProperties/ValidationError 动态元字段后对象级 diff 为 0。
- DAM 全量：`56 passed, 2 skipped`；DAM 定向：`28 passed`；Content DAM 定向：`47 passed`；Content 全量在显式 `127.0.0.1:55444/unified_platform` 环境：`530 passed, 8 skipped`。根目录/宿主 `ship` URL 不采纳。
- Golden Seed Chromium：五个真实 HttpOnly Cookie/双 Workspace 用例 `5 passed`。接口映射已由 signed body Actor 与 canonical query 修复；当前源码挂载 DAM runtime 的真实 C-01 source/clone 均 `confirmed`/`delivered`，跨 Workspace 403。不可变 DAM image 重建仍受外部包源缺少 pinned `pydantic-core` 阻塞。
- IAM/JWT 运行面：DAM live routes 不含 auth/register/login/workspace 写路由；旧 `routers/auth.py` 已移除，迁移所需 projection 模型保留；IAM 写 HTTP 面继续返回 `CONTENT_IAM_AUTHORITY`。
- 前端 image build：本轮已复核 BuildKit/pnpm cache，网络下载速度不稳定且长时间未完成，未用 mock/stub/fallback 替代；现有旧前端镜像可启动并返回 HTTP 200，但不作为新镜像构建通过证据。
