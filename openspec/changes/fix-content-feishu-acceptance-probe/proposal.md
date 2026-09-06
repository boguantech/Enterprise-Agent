## Why

`ISSUE-07/SET-07` 的业务语义已由服务层回归证明，但此前没有可复用的真实 Feishu `feishu_bot` channel fixture：验收只能用空渠道或 `example.invalid`，无法证明真实发送通路；同时真实 webhook token 不能以明文落库。当前需要补齐一个受控、可复读、可清理的 acceptance probe，而不恢复旧 Feishu approval 或平台自动发布能力。

## What Changes

- 复用现有 `feishu_bot` channel health check 和 `FeishuBotAdapter` 发送通路；真实探针消息使用 `acceptance-` 前缀，HTTP 2xx 且 Feishu body 无错误即视为发送成功，不实现外部消息删除。
- 新增基于环境密钥的 channel endpoint 密文存储与运行时解密；兼容读取历史明文值，但新建/更新的 Feishu channel 不再明文保存 webhook URL。
- 新增固定 ID、按 Workspace 隔离、幂等的 acceptance Feishu seed/status/probe/cleanup 工具；只允许操作 `acceptance-` 命名空间，不触碰真实基线 channel。
- 将真实 Oransim 源码位置与当前 worktree 的源码挂载/Compose 覆盖关系写入运行文档，区分默认同步 `psycopg2` 环境与显式 `sqlite+aiosqlite` 测试基线。
- 更新问题矩阵与浏览器验收手册：SET-07 证据包含 health check、真实请求、HTTP/Feishu 响应摘要、数据库密文复读和精确清理；环境阻塞与实现缺口分开记录。

## Capabilities

### New Capabilities

- `content-feishu-acceptance-probe`: Feishu 群机器人 acceptance fixture 的密文持久化、幂等 seed、真实探针和精确清理契约。

### Modified Capabilities

None. 本 change 不改变 `/api/v1/*` 路径、Feishu approval 表单、DAM 边界或平台草稿/指标产品口径。

## Impact

- Backend：channel secret helper、`PublishingService` channel 写入/health check、`FeishuBotAdapter` 运行时 endpoint 读取及 acceptance seed 脚本。
- Runtime：Content API 环境变量、Compose Oransim source context 与当前 worktree 源码挂载容器。
- Tests/docs：后端密文/幂等/HTTP 2xx 与 body error 回归，OpenAPI/静态检查，问题矩阵和 `docs/playbook/browser-click-acceptance.md` 证据补充。
- Security：真实 webhook URL 仅存在本机 `.env`/运行时环境和数据库密文中，不写入 seed 源码、日志、截图或文档正文。
