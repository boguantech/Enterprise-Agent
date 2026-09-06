## Why

平台账号服务已经可以生成账号级 browser profile，但浏览器 worker 仍固定使用共享 profile，导致登录、验证和草稿任务可能落到不同会话。公众号和小红书因此无法形成可验证的真实草稿闭环，页面也继续暴露已废弃的凭证和直发概念。

## What Changes

- 统一公众号、小红书和后续平台的 MVP 账号路径为云端 Chrome Profile + OpenCLI 草稿。
- 按 workspace/platform/account_id 持久化和隔离 Profile，让 handoff、验证和草稿使用同一浏览器会话。
- 移除 noVNC 宿主机直出端口，通过同源认证网关持续代理页面和 WebSocket；单次签名 token 全程绑定用户、workspace、账号和 TaskRun。
- 每个活动账号使用独立 Display、Chrome、x11vnc 和持久 Profile，默认每个 worker 最多 4 个并发会话，并增加租约、空闲回收、Profile 可写检查、数据库任务锁和容器重启保活。
- 设置页新增账号只接收平台和账号名称；隐藏 Cookie、Token、AppID、AppSecret、Profile 路径、远端 ID 和 Wechatsync 配置。
- 小红书使用 OpenCLI login、whoami、creator-notes、publish --draft、drafts；公众号使用 OpenCLI create-draft、drafts。
- 发布中心只提供草稿创建。服务端必须用创建前后平台草稿差集确认本次唯一 remote_id、平台草稿状态和原始平台证据；缺失或歧义时失败/人工处理，不模拟成功。
- 普通用户 API 采用严格白名单 DTO：创建只接收平台和账号名称，更新只接收账号名称；启停和删除使用独立动作，响应不暴露内部认证、Profile、权限、remote id 或调试字段。
- 移除 fake runner 产品配置；生产环境发现历史 fake 开关为真时拒绝启动。
- Wechatsync 与官方 API 保留为未来 adapter/兼容代码，不作为本轮普通用户路径或 readiness 能力。
- 后端保留 direct 兼容接口，但前端、能力展示和产品文档不再提供直发入口。
- 提供一次性旧账号及关联登录/执行记录清理任务，不删除内容本体和工作区。

## Capabilities

### New Capabilities
- `platform-account-opencli-runtime`: 账号级 Chrome Profile、签名 handoff、任务锁、运行时 readiness、验证和 OpenCLI 草稿执行。
- `platform-account-settings`: 平台账号名称配置、平台身份回写、旧账号清理和用户可见能力边界。

### Modified Capabilities
- None.

## Impact

- 影响 Content 平台账号 TaskRun、BrowserHandoffService、publishing executor、browser worker、Docker 持久卷和 OpenAPI。
- 影响 `frontend` 设置页、发布中心及现有 `contentApi`/`publishApi` 类型接线。
- 需要更新 Content handover、平台能力矩阵、平台账号 ADR、浏览器验收手册和相关静态/后端测试。
- 真实平台扫码账号不纳入自动化测试；没有真实账号时只能报告外部验收阻塞。2026-07-15 已使用真实“小红书验收账号”提交一次草稿任务，但任务超时失败且未取得 remote_id、平台草稿状态或证据；在结果确认前不得重复提交。
