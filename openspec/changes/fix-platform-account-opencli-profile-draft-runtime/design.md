## Context

平台账号登录任务已经生成账号级 browser profile 引用，但 browser worker 的启动脚本仍使用固定的共享 user-data-dir。BrowserHandoffService 也只携带 profile 字段，没有保证 noVNC/Chrome 会话真正使用该目录。结果是用户登录、账号验证和草稿执行可能处于不同登录态。

本 change 只处理真实浏览器登录和草稿闭环。现有 Content API 路径、TaskRun、SWR/contentApi、发布 executor 和 Docker worker 保持为复用边界；不新增第二套请求层，不把外部平台调用替换成 mock。

## Goals / Non-Goals

**Goals:**

- 为每个 workspace/platform/account 建立持久、可写、不可见的 Chrome Profile。
- 让签名 handoff、OpenCLI 验证和 OpenCLI 草稿使用同一 Profile。
- 让小红书和公众号都能通过 OpenCLI 创建真实草稿并回传 remote_id、状态和证据。
- 增加账号级任务锁、容器重启恢复、noVNC host/readiness 检查和账号验证门禁。
- 将普通用户配置收敛为平台和账号名称，并清理已废弃的用户凭证路径。

**Non-Goals:**

- 本轮不部署或调用 Wechatsync，不实现公众号官方 API 草稿/直发路径。
- 本轮不向普通用户提供 AppID、AppSecret、Token、Cookie、Profile 路径或远端 ID 配置。
- 本轮不删除后端 direct 兼容代码，但不在前端、capabilities 产品展示或文档中承诺直发。
- 不在没有真实平台账号时伪造登录、验证、remote_id 或成功证据。

## Decisions

### 1. 使用确定性账号 Profile，不新增 Profile 表

Profile 根目录下按 `workspace_id/platform/account_id` 组织，并在现有 `credential_meta` 中保留不可见的内部引用。这样可以复用现有账号模型和 Docker 持久卷，不引入第二套数据模型；路径只在服务端和 worker 内部流转。

### 2. 复用现有 handoff 和 TaskRun，实现持续认证的同源 noVNC 网关

现有 `/api/v1/platform-accounts/browser-handoff/open` 继续作为唯一用户入口，但不再重定向到通用 noVNC 公网 URL。签名 payload 绑定当前用户、workspace、账号、TaskRun、平台、Profile 和过期时间，并只能消费一次；成功消费后签发 HttpOnly、SameSite=Strict 的短期会话 cookie，再进入同源 session 页面。页面与 WebSocket 均重新校验登录用户、workspace、账号、TaskRun 和租约，WebSocket 在 15 分钟空闲或 30 分钟绝对时限后关闭。`/browser-handoff/validate` 不再作为公开 API。

noVNC 静态资源和 VNC WebSocket 只由 API 网关代理，compose 不发布 noVNC 宿主机端口。x11vnc 使用会话级密码，禁止 `-nopw`；对二维码等动态合成页面关闭不可靠的 XDamage/wireframe 增量路径，使用稳定帧轮询，noVNC 不请求 worker 禁止的远端分辨率变更。公网 URL 字符串格式不再参与 readiness；前端通过现有 API helper 探测同源网关。

网关不能把“已签发 ticket”当作连接全生命周期授权。WebSocket 建连后每 15 秒重新读取用户、账号、TaskRun 和账号 session；账号停用/删除、TaskRun 撤销或终止、session id 替换、账号进程死亡或 DevTools 不可达时立即关闭连接。普通网络断连只释放当前交互占用，不撤销仍在绝对有效期内的 session ticket；页面刷新重连时重新绑定交互租约，避免短暂断连破坏扫码流程。生产 Nginx 的所有 access log 必须显式使用不含 query string 的 `content_safe` 格式，避免 handoff token 落盘。

### 3. 账号独立 Display/Chrome/x11vnc，按需启动并空闲回收

worker 为每个活动账号分配独立 slot，并启动独立 Xvfb Display、窗口管理器、Chrome、x11vnc 和 CDP 端口；默认每个 worker 最多 4 个 slot。登录、验证和草稿命令都使用该账号 Profile 与对应 `OPENCLI_CDP_ENDPOINT`。Chromium 的 CDP 继续只监听账号容器 loopback；每个 slot 另有独立、仅 Docker 内网可达的 CDP 健康检查 relay 供 API 校验账号级 DevTools 活性，relay 与会话进程同生同灭且不得发布宿主端口。TaskRun 保存交互租约状态，不新增 BrowserSession 表；数据库任务锁负责跨 worker 串行化同账号操作。任务结束后保留 Profile，会话空闲回收，容器重启后按同一路径恢复。

slot 分配必须使用跨进程文件锁或等价的全局互斥，不能由多个 worker 同时扫描后选择同一 Display/VNC/CDP。worker entrypoint 显式传入稳定的 browser worker id，保证周期性回收实际执行。读取 session 时同时检查该 session 的 Xvfb/Openbox/Chrome/x11vnc PID 与 DevTools，不允许用全局 heartbeat 替代账号 session liveness。noVNC 静态资源 sidecar 必须纳入 readiness 探测。

### 4. OpenCLI 是 MVP 唯一平台 adapter

小红书严格复用已安装 OpenCLI 的 `login`、`whoami`、`creator-notes`、`publish --draft`、`drafts` 命令。公众号通过同一 Profile 的官方网页扫码登录，并复用 OpenCLI `weixin drafts` 与 `weixin create-draft`；不臆造不存在的 `weixin login` 命令。Wechatsync 和官方 API 只保留未来 adapter 边界，`WECHATSYNC_BRIDGE_BIN` 不参与本轮 readiness 或执行。

### 5. 创建前后差集是草稿归因门槛

同账号锁内先读取草稿 ID 集合，再执行创建命令，然后每 3 秒轮询草稿列表，最长 60 秒。只有新增集合恰好包含一个 ID，且标题、时间窗口和平台草稿状态匹配，才在服务端写入 `draft_saved`、真实 remote_id 和经脱敏的原始平台证据。没有新增项时失败；出现多个候选时进入 `manual_required`。合成的 `opencli://` 引用不能单独充当真实证据。

时间窗口从创建前读取基线开始，到轮询响应时间结束；平台列表必须提供可解析的创建或更新时间。状态字段缺失、无法识别为草稿，或显示已公开/失败/删除时，均按未确认处理。旧的 Wechatsync/OpenCLI 映射函数只保留测试与历史兼容用途，若没有平台确认状态，不得返回 `draft_saved` 或合成成功证据引用。

`last_verified_at` 最长有效 24 小时，且每次草稿前必须执行轻量平台复验；失败时清空验证状态并阻止执行。

内容工坊的审核兼容语义由 `fix-content-dam-approval-compatibility` 单独约束。DAM 尚未落地时不调用 DAM，也不创建隐藏的 `publishing_channels` 系统自审通道；提交动作在同一事务内显式写入“已审核待发送”。未来启用真实 DAM 后必须切换为 `pending_review -> approved/rejected` 回调链，DAM 调用失败不得自动转通过。

### 6. 旧账号清理采用一次性显式任务

针对旧 `api_token`、cookie、manual 和旧 browser_profile 记录提供统计/执行分步任务；执行时在事务内删除账号及其关联登录和执行记录，不删除内容、工作区和其他平台资产。新账号不会被该任务匹配。

### 7. 公开契约与执行诊断分层

普通用户创建 DTO 只接受 `platform/account_name`，workspace 从认证上下文取得；更新 DTO 只接受 `account_name`，且 Pydantic 对额外字段直接拒绝。启用、停用和删除使用独立动作，删除先停用并异步清理会话/Profile，失败时保留“已停用、待清理”状态。公开响应只包含业务状态和时间，不返回 auth_type、credential metadata、权限 JSON、凭证键、remote ID、错误 code/stage/debug refs 或 CLI 原文。

CLI stdout/stderr 和 manifest 只留在服务端，并对嵌套字符串中的 token、cookie、secret、Authorization 和 URL query 做内容级脱敏。fake runner 与其 capability/config 从产品运行时删除；生产环境检测到历史 `CONTENT_EXECUTOR_FAKE=true` 时拒绝启动，测试改用依赖注入 runner。

## Risks / Trade-offs

- [账号数增长导致 Chrome 进程占用增加] -> 按需启动、空闲回收，并限制同账号并发。
- [noVNC 网关或内部 worker 不可达] -> readiness 检查内部进程、可写 Profile、网关开关与同源探测；未通过时设置页显示不可用且不允许进入登录闭环。
- [OpenCLI 平台输出格式变化] -> 使用现有命令 JSON/结构化输出解析，缺少稳定 remote_id 时失败并保留证据，不猜测 ID。
- [容器异常退出造成会话中断] -> Profile 使用命名持久卷，TaskRun 可重试；不把登录未完成标记为验证成功。
- [旧账号清理不可逆] -> 执行前输出统计并要求显式管理命令，清理范围只包含旧认证类型和关联账号记录。

## Migration Plan

1. 先部署文档、OpenAPI、代码和 readiness 改动，默认新建账号只走 OpenCLI Profile。
2. 在备份确认后运行一次性旧账号清理任务，先统计，再事务删除旧账号及关联执行记录。
3. 重建 `content-worker-browser`，确认 OpenCLI、Chromium、noVNC 和持久卷健康。
4. 使用真实账号完成扫码登录、验证和草稿 remote_id 验收；没有真实账号时只报告外部阻塞。
5. 回滚时保留 Profile 卷和历史内容，停止新路径即可；不恢复已明确清理的旧账号数据。

## Open Questions

无。真实平台账号和平台侧登录权限属于部署验收前提，不作为代码设计决策。
