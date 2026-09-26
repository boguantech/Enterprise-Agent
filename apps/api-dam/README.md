# DAM API — dam-content.v1

Content 是用户、Workspace、RBAC、HttpOnly Cookie 的权威方。浏览器通过现有 `contentApi`/`damApi` 调用 Content `/api/v1/dam-proxy/*`；Content 在服务端签署 HMAC。DAM 不挂载本地登录、注册或凭证管理路由。

## 认证与 IAM

业务请求同时验证 Content HMAC、signed Actor 和目标 Workspace 当前 capability projection。读请求的 `actor_id` 放在 canonical query；写请求允许签名 query、顶层 `actor_id` 或 `actor.actor_id`，多个来源必须一致。缺失、停用、撤销、跨 Workspace、权限不足均拒绝。owner、reviewer 和 outbox 审计采用真实 Actor UUID，HMAC 服务身份不授予管理员权限。

Content 通过既有受管理者授权、审计和幂等约束的 ETL 写入 projection；数据库 projection 是运行时事实，不要求保留输入 manifest 或普通文件摘要。DAM `/api/v1/iam/actors` 写路径返回 `CONTENT_IAM_AUTHORITY`；读取 `/api/v1/iam/actors/{target_actor_id}` 必须包含 signed `workspace_id`、`actor_id`，只返回匹配 Workspace 的最小投影。

## 复用映射

| 责任 | 现有实现 |
| --- | --- |
| D-01/D-02 审批 | ReviewTask、review_tasks router、RequestReceipt |
| D-03～D-05 素材 | MediaFile、MediaTag、UploadTask、media router |
| D-06～D-08 成片 | FinishedVideo、ReviewTask、videos router |
| C-01/C-02 投递 | IntegrationOutbox、ContentGateway、现有 outbox worker |
| C-03/C-04 来源读取 | ContentGateway typed projections |
| 本地脚本/方案 | Script、DamProposal 与当前 ReviewTask 周期 |
| 浏览器 | frontend 中现有 DAM 页面、damApi、Content proxy、Zustand |

批准仅更新审批状态；Content 用户显式发送后才进入发送队列。Content 来源快照不可变；本地 Script/Proposal 编辑复用当前审核周期。

## 对象存储

统一 S3-compatible adapter，环境变量 `STORAGE_ENDPOINT`、`STORAGE_PUBLIC_ENDPOINT`、access key/secret、bucket、region 和 addressing style 决定存储配置。MinIO 用于本地真实验收，厂商类型不进入领域模型。

上传流程：proxy 创建 UploadTask → 返回 `upload_url + fields` → 浏览器直传存储 → proxy confirm → 服务 HEAD 校验与事务落库。confirm 在所有环境中生效，旧厂商 callback 路由已删除。短期访问通过 D-05/D-08 resolve；稳定对象投影不存下载 URL。

视频截图是可选能力：当前 adapter 返回不可用，页面显示既有空缩略图状态，AI 视频截图打标记录不可用。multipart 上传返回 `storage_key`、`etag`、`size` 的服务端对象结果；下载 URL 由独立 resolve 生成。

### 视觉打标 provider 当前边界

当前已知债务是 `ai_vision_client.py` 仍保留独立视觉 provider/key 直连。Golden Seed 私有配置目前只治理 Content 文本 LLM 与图片生成 provider，不能证明 DAM 视觉打标已配置、已授权或已真实运行。已选路线 B：由 Content 的 `asset_tagging/vision_llm` 场景代执行，DAM 只保留任务与标签事实；provider/key 由 Content `super_admin` 管理，Workspace 显式授权。运行代码和测试不得写入具体 provider/model 名称；实际值只来自受控私有 Seed/运行配置。

## 本地运行与部署边界

根 `docker-compose.yml` 是本地验收栈。发布端口固定 loopback；数据库/MinIO 凭据由 `LOCAL_POSTGRES_*`、`LOCAL_MINIO_*` 显式提供。已有数据库卷修改环境变量不会轮换数据库密码；轮换属于部署操作，禁止删除数据卷来掩盖不一致。

运行 `docker compose up -d --build`，迁移由 dam-migrate 执行；重复 `alembic upgrade head` 应无新增变更。DAM `/health` 是进程存活检查，数据库、存储和 worker 需独立验收。

生产使用部署层网络与 secret 注入；根 Compose 不提供生产发布。非 DEBUG 启动拒绝默认数据库/存储凭据、遗留认证密钥、缺失 directional HMAC 和不安全 CORS。CORS 来源取 `CORS_ORIGINS`，method/header 使用有限白名单。body guard 按实际 receive 字节限制大小，覆盖 chunked 请求；错误响应与异常日志不得包含请求正文、凭据或 traceback。

## 验证与排障

在仓库根目录设置 `PYTHONPATH=apps/api-dam` 后运行 `python -m pytest apps/api-dam/tests -q`。真实 PostgreSQL 测试需按 `test_isolated_postgres.py` 开启；测试替身结果仅作为合同实现证据。

真实验收使用 Golden Seed HttpOnly Cookie、双 Workspace、Compose API/worker/MinIO；手册见 `docs/playbook/browser-click-acceptance.md`。服务错误按稳定 code、correlation 与 outbox 状态定位；浏览器不保存 DAM token，不绕过 Cookie、角色或 Workspace 检查。

当前 change、任务、验收记录位于 `openspec/changes/implement-dam-side-content-integration/`。监控、Canary、部署 rollback 与最终生产签署保持延期运维任务。
