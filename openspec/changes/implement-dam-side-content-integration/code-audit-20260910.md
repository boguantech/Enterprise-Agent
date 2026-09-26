# 真实代码核验审计（2026-09-10）

本审计直接读取当前工作树代码，对照 `tasks.md`、SPEC 与 design；结论不使用测试名称或历史 evidence 代替代码事实。

## 高风险发现

### CRITICAL-01：本地 DAM 业务路由仍保留与新认证边界冲突的权限链

`apps/api-dam/routers/media.py`、`videos.py`、`scripts.py`、`proposals.py` 等写/本地业务路由使用 `require_dam_role()`，而该依赖调用 `get_current_user_or_service()`。后者明确拒绝浏览器 Bearer，只接受 `X-Service-Id=content`；Content HMAC 请求被包装成 `ServicePrincipal(id=UUID(0), is_super_admin=True)`。这与“浏览器仅经 Content dam-proxy、服务 HMAC、每次按 signed Actor capability 复核”的要求不一致：

- 本地写路由没有统一的 `require_content_hmac_actor`，无法从 HMAC 请求取得真实 Actor；
- `ServicePrincipal` 被当作 `dam_admin`，存在绕过资源 owner/当前成员语义的路径；
- 依赖实际 `current_user.id` 的写入/审计可能使用零 UUID。

重点位置：`dependencies/auth.py:30-45`、`dependencies/permissions.py:59-78`、`routers/media.py:235-298`、`routers/videos.py:204-369`、`routers/scripts.py:58-293`、`routers/proposals.py:58-255`。

这属于实现漂移与生产授权攻击面，应在发布前统一改为 signed Actor dependency，或明确把本地 DAM 路由隔离为不可达迁移代码并加入静态门禁。

### CRITICAL-02：IAM 管理端点只有 HMAC，没有管理者授权、Workspace 约束或审计

`apps/api-dam/routers/iam.py:10-49` 的 create/update/delete/get actor 端点仅依赖 `verify_content_hmac`：任意持有 Content→DAM 服务 HMAC 的调用方都可以创建 Workspace、创建 active User、修改任意 actor 的 email/display_name/content_role、批量修改全部 Workspace membership，或禁用任意 actor。没有 `super_admin`/IAM owner 命令约束、目标 Workspace capability 校验、reason/actor/time 审计和幂等合同。

这偏离 handover 中“Content 是 IAM 权威、DAM 只消费 projection”的边界，也构成高价值横向权限提升面。`create_actor` 还会在缺失时创建 Workspace（`iam.py:15-17`），属于 DAM 反向拥有 Content 主数据的漂移。

### HIGH-03：OSS callback 在生产代码中恒定拒绝，且路由仍保留旧厂商回调语义

`apps/api-dam/integrations/oss_client.py:82-83` 的 `verify_oss_callback()` 固定返回 `False`。`routers/upload_tasks.py:164-220` 仍暴露旧 OSS callback 处理、解析 `bucket/object/etag` 并调用 `handle_oss_callback`。因此代码同时声称 provider-neutral S3 adapter，又保留不可用的厂商 callback 入口；真实上传确认只能依赖另一条路径，callback 任务不可能成功。这与任务 6.4/6.10 的真实 upload/confirm/callback 证据不一致，应删除旧入口或实现明确的 S3-compatible 事件合同，不能保留死代码作为生产契约。

### HIGH-04：生产 Compose 使用公开默认凭据与明文端口暴露

`docker-compose.yml:3-18` 固定 `POSTGRES_PASSWORD=postgres`、`MINIO_ROOT_USER=minioadmin`、`MINIO_ROOT_PASSWORD=minioadmin`，并把 PostgreSQL 5432、MinIO 9000/9001、Content 8001、DAM 8002、frontend 3005 发布到宿主机。若该 Compose 被用于非隔离环境，数据库和对象存储可被直接访问；这与“运行时 secret 必需配置、生产切换 secret store”的安全要求冲突。启动校验只校验 DAM directional HMAC，不校验数据库/MinIO 默认凭据或公网暴露。

### HIGH-05：CORS 与错误处理边界过宽，配置不可环境化

`apps/api-dam/main.py:116-123` 固定允许 localhost 两个 Origin、所有 method/header，并允许 credentials；没有从配置读取受信 Origin，也没有生产拒绝 wildcard/非 TLS 的校验。请求体中间件只检查 `Content-Length`，对 chunked/缺失长度请求没有上限控制。全局 `Exception` handler 使用 `logger.exception`，虽然响应脱敏，但日志会保留完整异常栈；需确认生产日志策略、PII/object key 进入异常文本时的脱敏边界。

### MEDIUM-06：README 与实现仍宣传已删除的本地登录/注册路径

`apps/api-dam/README.md:185-201` 仍要求调用 `/api/v1/dam/auth/register` 并 SQL 提权；`README.md:419-432` 仍记录旧 debug traceback；`README.md:497-512` 仍描述浏览器直连 DAM。虽然 `main.py` 没有挂载 auth router，但这些文档会诱导运维执行不存在或不合规的操作，属于交付漂移。

### MEDIUM-07：对象存储与媒体处理存在“实现存在但能力恒为空”的技术债

`oss_client.py:101-107` 的视频 snapshot 始终返回 `None/[]`，`multipart_upload_file()` 返回预签名下载 URL 而非 provider-neutral upload result（`oss_client.py:124-141`）。代码中多个页面/响应仍调用 `_enrich_response()`、`_to_response()` 直接附加 URL，只有 contract projection 才隐藏 storage key。若非 contract 路由仍被误挂载或被内部复用，可能泄露短 URL；能力退化也未在启动 readiness 中明确报告。

## 已确认的正向事实

- `get_current_user_or_service()` 对浏览器 Bearer 默认 fail-closed；DAM 主入口未挂载 auth router。
- `verify_content_hmac` 具备 timestamp、current/previous key、nonce/idempotency receipt、constant-time compare；`require_content_hmac_actor` 会复核 Workspace membership 与 actor status。
- `oss_client.py` 使用 boto3 S3 adapter，业务代码未直接依赖 `oss2`；contract media/video projection 不返回 `storage_key`。
- Compose 未引入 Redis；前端 `frontend/src/lib/request/dam.ts` 复用 `contentApi`，未发现第二 DAM request client。

## 建议处置优先级

1. 先修 CRITICAL-01/02：统一所有可达 DAM 业务命令到 signed Actor capability，IAM 改为 Content-authorized projection command，补充 actor/reason/time 审计和幂等。
2. 再处理 HIGH-03/04/05：删除或重做死 callback；Compose secrets/ports 改为部署注入并默认内网；CORS、chunked body limit、日志脱敏做生产配置校验。
3. 清理 MEDIUM-06/07：同步 README、移除旧路径示例，明确视频 snapshot/multipart 的支持边界并在 readiness/contract 中显式失败。

