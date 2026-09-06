## Context

DAM 当前已经存在 `UploadTask`、`MediaFile`、`MediaTag`、`ReviewTask`、`FinishedVideo`、OSS client、JWT/Workspace 权限、路由骨架、worker 和前端 `damApi`，但跨域部分仍是兼容草稿：`ContentGateway` 使用旧 internal key/path，`ReviewTask` 缺不可变 snapshot/hash，`update_media_scripts()` 仍为 `pass`，AI tagging 未持久化，FinishedVideo 只保存未验证 `script_id`，也没有可靠 integration outbox。

22 号合同与 umbrella change 是联合业务规范。本 change 只切出 DAM 实施责任；Content 对端、最小 IAM binding、统一 Content 管理入口和 Content 设置授权均由 `implement-content-side-dam-integration` 实施，不存在 `align-content-auth-with-dam-iam` 前置。DAM 权威账号、成员、角色、凭证与实时校验仍归本 change。任务使用 `[P]`、`[B-CONTENT]`、`[J]` 标识可并行、跨域阻塞和联合 Gate，但 OpenSpec checkbox 仍是每个 Agent 的独立执行账本。

## Goals / Non-Goals

**Goals:**

- 在现有 DAM 聚合、路由和页面上实现 22 号合同的 DAM provider/consumer 责任。
- 将 DAM inbound HMAC/Actor 授权、outbound Content client、outbox、幂等和安全错误收敛成深模块。
- 允许两个 Agent 先用固定合同 fixture 并行推进，在明确的 provider Gate 才互相阻塞。
- DAM 与 Content 分别审计代码、迁移、租户隔离和运行安全，最终由 umbrella 统一验收。

**Non-Goals:**

- 不在当前 Content worktree 修改 `refactoring_project` 业务代码；apply 时由 DAM Agent 在 DAM 仓库执行。
- 不复制 Content `Creation`、`Asset`、`PublishingJob`、`TaskRun` 或平台发送账本。
- 不新建第二套 DAM 素材、审批、成片、OSS 或前端请求层。
- 不把合同 stub、localStorage token 或 mock UI 证据视为真实跨域/生产通过。
- 不实现外部平台自动发送或自动指标抓取。

## Decisions

### 1. 以 22 号合同为单一交接合同

DAM D-01～D-08、Content C-01～C-04、HMAC 向量、错误码和状态机直接消费 22 号文档；双方生成 OpenAPI 和合同 fixture 做机械差异检查。历史 README、旧 `/api/v1/content/internal/*` path 和字段别名只作为迁移输入，不形成第二份合同。

### 2. DAM IAM 是 Actor/Workspace 权威

DAM inbound service dependency 先验 HMAC，再按 path/body 的 DAM Workspace UUID 查询现有 WorkspaceMember 并检查当前角色。Content→DAM 每次实时复核；DAM→Content 则在业务事务/outbox 入队前完成授权，把 Actor 作为服务 HMAC 覆盖的审计断言发送，避免 callback 再回查 DAM 造成故障环路。DAM 只负责权威 User/Workspace/WorkspaceMember、`dam_role`、`content_enabled` 和 DAM 凭证生命周期；Content 的 `super_admin|workspace_admin|content_user` 固定角色、platform global admin、系统设置 guard 与 Workspace 模型设置作用域由 Content change 负责，DAM 不消费遗留 `content_role` 做 Content 提权。

浏览器 JWT 和服务 HMAC 使用不同 dependency/credential，不允许相互替代。Content 最小 binding 只解决本地 ID 与 DAM 权威 ID 的投影；DAM 继续深化现有 User/Workspace/WorkspaceMember 完成权威账号与成员治理，不另建 DAM 用户库。

### 3. 一个 inbound contract dependency 和一个 outbound Content gateway

在 DAM adapter/integration 边界统一实现 canonical JSON、HMAC、nonce receipt、idempotency、DTO、超时/错误和日志脱敏。所有 D endpoint 复用 inbound dependency；outbox worker 和 C-03/C-04 读取复用升级后的 `ContentGateway`。router/service 不重复组 header、签名、重试或字段别名。

### 4. 只深化现有业务聚合

- `ReviewTask` 增加 source submission、snapshot/version/hash、attachment refs、service/Actor audit 和 resource version；唯一约束为 Workspace + source submission + hash。同一 submission 不同 hash 返回 `SNAPSHOT_HASH_CONFLICT`。
- `MediaFile`/`MediaTag` 继续主权素材和标签；只增加 availability/resource version/hash/etag 等合同所需投影字段。
- media-to-script 使用唯一明确关系表，保存 DAM Workspace、MediaFile、Content PublishingJob 和 observed snapshot/version；拒绝 JSON cache + relation table 双写。
- `FinishedVideo` 增加 Content source PublishingJob、source ReviewTask、observed hash/version/etag 和 availability；继续复用现有 DAM review fields。
- `UploadTask`、OSS callback/finalize 与 worker 继续复用；补齐 `scheme` 分支、AI tagging 持久任务和 race idempotency，不建立新上传系统。

### 5. outbox 只承担跨域可靠传输

新增 integration outbox、delivery attempt/dead-letter 和 nonce/idempotency receipt。outbox payload 保存合同事件和安全审计，不保存第二份 ReviewTask/MediaFile/FinishedVideo 状态。审核终态、素材/成片 lifecycle 事实与 outbox 行在同事务提交；worker 独立 session、bounded exponential retry、审计重放。

### 6. 短期访问不成为持久合同字段

D-05/D-08 通过现有 OSS client 动态生成短期 URL、expiry 和 resource version。数据库、OpenAPI 稳定对象、access log 和前端持久 store 都不保存 URL；Content 必须先经 D-04/D-07 做状态校验，download 成功不替代可用性校验。

### 7. 跨域依赖按 Gate 而不是按文件耦合

- `[P]`：模型/迁移、HMAC、D endpoint、outbox、DAM 前端、local tests 可用固定合同 fixture 立即并行。
- `[B-CONTENT]`：C-03/C-04 provider 合同验证、真实 callback/event delivery、IAM binding 的真实双租户验证等待 Content 对端。
- `[J]`：双方 OpenAPI diff、真实三链路、replay/reconciliation、canary 和 compatibility removal 只在两个 change 各自审计通过后运行。

任何阻塞项只能记录 blocked evidence，不得用 mock 成功勾选真实 Gate。

### 8. DAM 前端只复用 damApi 和现有页面

`frontend/src/lib/request/dam.ts` 继续作为 DAM 请求模块；页面只通过统一 request layer 访问后端，并复用现有上传、表格、弹窗和 `(dashboard)/dam/*` 路由。删除硬编码 folders/files、Unsplash 和 fallback success，不迁移到第二状态库或第二页面树。

## Risks / Trade-offs

- [Content provider 尚未就绪] → DAM local contract stub 与真实 provider 证据分账；`[B-CONTENT]` 和 `[J]` 保持未完成。
- [IAM UUID 历史数据不一致] → real mode 依赖前置 binding/backfill 审计；不按 email/name 自动合并。
- [新增 outbox 被误用为业务账本] → schema/API 只允许 transport state；领域状态始终从原聚合读取。
- [事件乱序或重复] → event ID、resource version、terminal rules、receipt 和相同安全响应共同保证幂等。
- [现有模型字段不足] → expand migration 只补合同/索引字段，禁止重建聚合或跨域 FK。
- [当前 DAM 测试/部署基础薄弱] → 先建立隔离 PostgreSQL、迁移测试、可复现容器和 worker entrypoint，再宣称生产就绪。
- [前端过渡期双 Token] → 浏览器 DAM JWT 与 service HMAC 严格分层；真实联合验收不得以 localStorage 伪造 Content 登录成功。

## Migration Plan

1. 冻结 22 号合同 fixture、DAM OpenAPI target 和固定 HMAC 向量；保持现有行为未切 real。
2. 部署 expand migration：review snapshot、resource version、media relation、video source、receipt、outbox 和索引。
3. 部署 inbound contract dependency、D-01～D-08、升级 ContentGateway 和 outbox worker，以 stub 验证但不宣称联调。
4. 分别启用不可变审批、素材 lifecycle、成片来源验证和 DAM 前端真实接线。
5. Content C-01～C-04 与 IAM binding 就绪后运行 provider contract 和双 Workspace 真实验证。
6. 两个 domain audit 均通过后进入 umbrella real-mode canary；失败停止新命令、保留领域事实并回滚 deployment/config。
7. 联合稳定后由 umbrella change 删除 compatibility 路径和旧 internal key/path，执行 contract migration。

## Open Questions

无新的业务决策待定。DAM apply 前必须获得：DAM 仓库写权限、可运行 PostgreSQL/OSS/worker 环境、secret store current/previous key、Content C-01～C-04 OpenAPI/环境以及两个真实 Workspace。
