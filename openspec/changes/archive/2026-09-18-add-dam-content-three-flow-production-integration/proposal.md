## Why

DAM 与 Content 已分别具备素材、创作、发布账本、审核任务和成片等基础能力，但当前三条跨域业务链只存在不兼容的预埋接口或兼容旁路，尚不能形成真实、可审计、可恢复的多租户生产闭环。现在需要先用统一规格固定双方事实、状态机和生产门禁，再按两个仓库分别实施，避免继续以页面按钮、DTO 骨架或 mock 数据误判为功能完成。

## What Changes

- 建立 DAM 与 Content 共同遵守的版本化服务合同，统一 Workspace、服务身份、Actor 审计、HMAC 签名、防重放、幂等键、错误码、关联 ID、Outbox 重试和定时对账。
- 复用 DAM `MediaFile` 与 Content `Asset`，增加 DAM 素材软引用、来源标签快照、短期预览解析、删除/失效同步；不复制二进制、不保存长期预签名 URL、不建立平行素材库。
- 复用 Content `PublishingJob.payload_snapshot`/`TaskRun` 与 DAM `ReviewTask`，将图文/脚本提交改为不可变快照审批，闭环 `pending_review -> approved/rejected`，禁止失败后自动转为通过。
- 复用 DAM `FinishedVideo` 与 Content 发布中心/`PublishingJob`，让已审批成片创建新的单主成片视频发送任务；不改写原脚本审批任务，不增加第三次审批。
- 补齐 DAM 本域被三条链路依赖的缺口：scheme 上传分流、素材—脚本关系、AI 标签持久化、标签/批量下载/真实 Folder 能力、审核回写、测试和部署门禁。
- **BREAKING** 真实 DAM 达到生产 Gate 后，通过临时全局开关进行灰度；验证完成后删除 `dam_compatibility_bypass` 路径、开关和兼容文案。启用真实 DAM 后，任何网络或审批失败均不得回退为兼容通过。
- 外部平台自动发送和自动指标拉取不纳入本 change；继续复用现有草稿优先、人工确认发送和人工指标回填能力。
- 三链路最小 Actor/Workspace binding 不等于共同账号、权限和设置已完成；Content-owned 补差进入 `implement-content-side-dam-integration` 第 11 组，DAM 权威项进入 DAM change，联合 Gate 只汇总证据，不创建第三个治理 owner。
- **产品边界与治理收口**：在三链路生产 Gate 中同步冻结 Content 的真实快照门槛、内容级互动率命名/投影、`interactions` 一次性删除、预测配置继承与权限、Guest 分享硬删除及生产 API 文档关闭；这些要求覆盖现有旁路实现，必须以任务和验收证据证明，不得仅以接口存在或页面隐藏宣称完成。

## Capabilities

### New Capabilities

- `dam-content-service-contract`: DAM/Content 跨域认证、租户边界、幂等、版本、可靠投递、对账和审计合同。
- `dam-content-media-reference`: DAM 素材作为 Content Asset 软引用、标签快照、可用性和删除/失效处理。
- `dam-content-approval-workflow`: Content 不可变提交快照进入 DAM 审批并将结果可靠回传 Content 的状态门禁。
- `dam-content-video-linkage`: DAM 已审批成片与 Content 新视频 PublishingJob 的单主成片关联和发送前校验。
- `dam-content-production-readiness`: DAM/Content 双服务的测试、部署、安全、多租户、迁移、观测、灰度和回滚发布门禁。

### Modified Capabilities

无。`content-dam-approval-compatibility` 尚未同步为主规格；本 change 在真实 DAM 生产验证后替代并删除其兼容运行路径，但不重复实现该 change 已完成的 nullable channel、旧自审清理和兼容期事实记录。

## Impact

- Content 仓库：`apps/api/content/app/` 的 publish/review-list/asset/executor/service-contract 边界，现有模型 JSON/关联字段、Alembic、测试、OpenAPI、`frontend/` 发布前确认/素材库/发布中心和浏览器验收文档。
- DAM 仓库：`C:\Users\24965\Desktop\refactoring_project\apps\api-dam` 的 upload/media/review/video/gateway/model/migration/worker/security，以及 DAM 前端真实 API 接线和部署资产。
- 跨域运行：服务 HMAC 密钥、Outbox/死信/对账 worker、双方 OpenAPI 合同测试、PostgreSQL/OSS/反向代理/监控/备份恢复。
- 保留并复用：Content `contentApi`/`frontend/src/lib/api/*`、`Asset`、`PublishingJob`、`TaskRun`、现有发布中心和人工反馈闭环；DAM `damApi`、`UploadTask`、`MediaFile`、`MediaTag`、`ReviewTask`、`FinishedVideo`、OSS 客户端和角色权限。
- 生产治理依赖：22/23 号合同与两个 domain change 的身份/设置任务；不得以手工 binding manifest、共享 JWT 或普通 admin settings 权限替代。
