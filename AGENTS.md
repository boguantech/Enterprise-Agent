# 统一内容中台 Agent 协作指南

本文件是仓库级协作入口。进入代码前先读本文，再读 `docs/Content/00-AGENT-HANDOVER.md` 和对应域文档。

## 重点经典反模式与执行约束

- DAM 身份授权以**同步直写 projection** 为运行时路径（账号在 Content 域创建/变更时即写入 `dam.users`/`dam.workspace_members`），不要求离线导入步骤即可生效；`content-dam-bindings.v1` manifest 保留为受审计的一次性对账路径。不计算、要求或保存 manifest hash，不接受 `expected_sha256`。数据库 binding/capability projection 是运行时唯一事实。HMAC 与 S3/OSS secret 仍是服务运行时必需配置。
- 禁止用 hash/sha256 校验普通文件、文本差异、测试/种子数据，或据此设置实施与验收阻塞。除用户明确要求外，新增或主动使用 hash/sha256 必须先询问授权；适用目的仅限安全、完整性、幂等。本任务已明确要求的 HMAC、RequestReceipt 与审批快照完整性合同继续生效。
- 为非核心防护引入必需运行时依赖、重复维护限流状态、把入口网关职责下沉到业务服务，均为重点反模式。DAM 不依赖 Redis；业务正确性复用 PostgreSQL 事务、RequestReceipt 唯一约束、HMAC 与 outbox。文件夹任务复用 `folder_download_tasks`。
- 对象存储统一为 S3-compatible adapter；MinIO 只用于本地真实验收，阿里云仅通过 endpoint/凭据/bucket/region 切换。业务层不感知 provider，厂商回调与媒体处理不得进入领域模型。

## 1. Source of Truth

- Content 域当前 source of truth：`docs/Content/00-AGENT-HANDOVER.md`、`docs/Content/api-contracts/openapi-schema.json`、`apps/api/content/app/`。
- 前端纪律：`frontend/AGENTS.md`。
- 当前运行 API 路径以现有 OpenAPI 为准：`/api/v1/*`。
- `/api/v1/content/*` 是后续路径收敛目标，本阶段不迁移 152 个端点。

## 2. 域边界

- Content 后端完全复用：不重写、不迁表、不改 ORM。
- DAM 本 change 允许实装 `apps/api-dam` 的 provider 责任：D-01〜D-08、DAM 本地 Script/Proposal/审核、素材/成片、OSS、outbox、worker 与对应测试。必须优先复用现有模型、路由、service、gateway、worker、`damApi`、proxy、页面、组件和状态管理，禁止新建重复请求层、状态库、审批账本、素材库、页面树或 mock/fallback。
- DAM 不挂载本地登录/注册路由；浏览器不得保存或发送 DAM token。D-01〜D-08、上传策略/确认及 Content proxy 暴露的 DAM 读写均使用 Content service HMAC，旧 bearer/JWT 仅保留迁移代码引用，不构成运行时合同。
- Content 仍是用户、Workspace、RBAC、HttpOnly Cookie 和 Content `dam-proxy` 的权威方。本 change 不重写 Content 主数据、不建立跨 schema 外键；`[B-CONTENT]` 任务保持阻塞，除非另有 OpenSpec 明确授权。
- 跨域联调可使用确定性 fixture/stub，但必须明确带 `mock` 或 `stub` 标识，不得作为真实联合通过证据。

## 3. 前端接线纪律

- 真实前端在 `frontend/`，不是 `apps/web`。
- 所有 Content 请求通过 `contentApi` 或基于它封装的 `frontend/src/lib/api/*` 模块。
- 接线页面必须删除内联 mock 和失败后“模拟成功”的 fallback。
- 本阶段设置页引入 SWR 统一读取状态；批量 Content 页面后续按同模式拆分。

## 4. 验收纪律

- 文档先行，然后代码，然后测试，最后真实容器和浏览器点击验收。
- 设置页验收以真实 cookie 登录为准，不以 localStorage mock token 作为成功依据。
- 浏览器点击验收手册维护在 `docs/playbook/browser-click-acceptance.md`，表头固定为“检查项 / 角色 / 结果 / 备注”。

## 5. 生产环境入口

- 站点：`https://qian.cooingcode.space`（落地页 `/`，登录 `/login`）。
- SSH：`ssh enterprise-platform`（`~/.ssh/config`，用户 `deploy`，密钥 `~/.ssh/ecs_deploy_ed25519`，免密 sudo）。不要用 `root`，会 Permission denied。
- 主机：阿里云 ECS `121.43.195.160`，主机名 `iZbp1fbaaa0nteu9jd6xiyZ`，Alibaba Cloud Linux 3，`deploy` uid 1001。运行时是 Podman + systemd，不是 Docker。
- 容器：Content API、Content worker、DAM API、DAM worker、Frontend、MinIO、Oransim、PI runtime。健康检查 Content `/health`、站点 `/login`。
- 登录不走 SSH 密码。浏览器账号口令不入库；向用户索取或复用其已有会话。密钥、Cookie、对象存储凭据不写入文档。
