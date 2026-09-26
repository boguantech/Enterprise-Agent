## Context

Content 的 source of truth 是现有 `apps/api/content/app/`、OpenAPI 和 `frontend/`；DAM 的当前实现位于 `C:\Users\24965\Desktop\refactoring_project`。两域已经各自拥有可复用的业务聚合：

- Content：`Asset`、`Creation`、`PublishingJob.payload_snapshot`、`TaskRun`、review-list、发布中心、平台草稿和人工反馈闭环。
- DAM：`UploadTask`、`MediaFile`、`MediaTag`、`ReviewTask`、`FinishedVideo`、OSS 客户端、Workspace 角色权限和 `damApi`。

当前不能互通的原因不是缺少第二套模型，而是双方路径、DTO、鉴权、状态推进和可靠投递没有形成同一合同。旧 change `fix-content-dam-approval-compatibility` 只保证 DAM 不可用期间不伪造内部审核通道；它明确要求真实 DAM 接入另开 change。

本设计覆盖两个仓库，但规格和合同以本 change 为统一口径。实施必须在各自仓库复用既有聚合和前端请求层，不把 DAM 代码迁入 Content，也不把 Content ORM 复制到 DAM。

```text
DAM MediaFile ──soft ref──▶ Content Asset

Content Creation
  └─immutable PublishingJob snapshot
       └─TaskRun/outbox──▶ DAM ReviewTask
                              └─approved/rejected outbox──▶ Content callback

Approved script PublishingJob
  └──▶ DAM FinishedVideo(approved)
          └──selected──▶ new Content video PublishingJob
```

## Goals / Non-Goals

**Goals:**

- 三条跨域链路在真实双服务环境中可用、可审计、幂等、可恢复并严格隔离 Workspace。
- 审批事实始终来自不可变提交快照，发布执行始终消费获批快照。
- 复用现有业务模型、服务、API client、页面组件、TaskRun 和审核/发布状态，不创建平行素材库、审批账本或发布账本。
- DAM 能作为独立生产服务构建、迁移、监控、备份、回滚并通过自动化测试。
- 通过临时全局开关完成真实 DAM 灰度，验证后彻底删除 compatibility bypass。

**Non-Goals:**

- 不实现外部平台全自动发送或自动指标拉取；保留现有草稿优先、人工确认和人工指标能力。
- 不复制 DAM 二进制到 Content，不将短期预签名 URL作为长期数据。
- 不建立 DAM/Content 双向实时标签同步。
- 不迁移 Content 后端、ORM 或 `/api/v1/*` 现有端点到新命名空间。
- 不用失败后 mock/fallback 代替真实跨域结果。

## Decisions

### 1. 复用现有聚合，不建立跨域平行账本

- Content `Asset` 保存 DAM soft reference；DAM `MediaFile` 继续拥有二进制和源标签。
- Content `PublishingJob` 是审批后发布门禁和发送账本；DAM `ReviewTask` 只拥有审核记录和结论。
- Content `TaskRun` 复用为 Content → DAM 提交任务；DAM 增加仅用于可靠投递的 integration outbox，不承载第二套审核或发布状态。
- DAM `FinishedVideo` 拥有成片；Content 新视频 `PublishingJob` 只冻结单个主成片引用。

备选方案是新增共享 integration 数据库或复制聚合表。该方案会破坏域边界、租户隔离和独立部署，因此拒绝。

### 2. 使用同一路由扩展服务身份，不复制浏览器 API

- Content → DAM 使用现有 `POST /api/v1/dam/{workspace_id}/review-tasks`；`source_domain=content` 时要求服务 HMAC 和已签名 Actor，而不是 DAM 用户 JWT。
- DAM → Content 使用现有 `POST /api/v1/publish/callback`，升级为同一 HMAC 合同。
- Content 读取 DAM 素材/成片时复用 DAM 现有 detail/list/download 路由，为服务主体增加只读授权和 Workspace 校验。
- Content 内新增必要的业务动作只能封装现有 service，例如“引用 DAM 素材”和“从 approved DAM 成片创建 job”，不得复制 CRUD 请求层。

### 3. HMAC 服务身份包含 Actor 审计和防重放

请求携带 `X-Service-Id`、`X-Key-Id`、`X-Timestamp`、`X-Nonce`、`X-Content-Signature`。Actor ID、Actor Workspace 和业务 payload 位于签名 body 中。签名规范固定为：

```text
METHOD
PATH
CANONICAL_QUERY
SHA256(BODY)
TIMESTAMP
NONCE
```

服务端必须校验服务 allowlist、key version、恒定时间签名、五分钟 replay window、nonce 唯一性、body/path Workspace 一致性，并在执行业务动作前重新校验 Actor 的当前 Workspace 成员和权限。轮换期同时接受 current/previous key，过期 key 必须拒绝。

固定 Header 密钥无法防篡改/重放；mTLS + 服务 JWT 需要当前不存在的证书基础设施。本期选择 HMAC + Actor。

### 4. 审批使用双端不可变快照和同一 hash

Content 继续以 `PublishingJob.payload_snapshot` 作为原始冻结事实，并计算 canonical JSON SHA-256。DAM `ReviewTask` 保存脱敏 JSON、snapshot version、hash、source submission ID 和受控附件引用。DAM 审批界面不得回读当前 `Creation`。

附件只保存稳定 source identity、checksum/etag 和受控解析信息，不内嵌大文件或短期 URL。回调必须回传相同 snapshot hash；Content 在推进状态前进行一致性校验。

### 5. 审批状态和执行状态严格分离

```text
Content submit:
  approval=pending
  review=queued -> delivered | failed

DAM:
  pending_review -> approved | rejected

Content callback:
  approved -> approval=confirmed
  rejected -> approval=rejected
```

只有 confirmed 非脚本 job 能进入现有发布中心草稿配置。confirmed 脚本进入 DAM 制作链。任何提交超时、DAM 5xx、签名失败、回调失败或未知状态均不得推进为 confirmed。

### 6. Outbox 负责及时同步，对账负责最终修复

- Content 使用 `TaskRun`/worker 提交 review task，幂等键为 `publishing_job_id:snapshot_hash`。
- DAM 在审核事务、素材/成片失效事务中写 integration outbox；worker 发送回调/事件并指数退避，超过阈值进入可查询死信。
- 双方运行定时 reconciliation，通过 stable source ID、version/hash 和 updated cursor 修复漏发事件。
- 收件端以 `event_id`/idempotency key 去重；重复事件返回成功且不得产生第二次状态推进。

仅 Outbox 无法补偿永久漏发；仅按需查询会让列表长期陈旧，因此采用两者并用。

### 7. DAM 素材标签采用来源快照后独立编辑

Content 引用时把 DAM 原始标签保存为 `source_tags_snapshot`，并用现有 Content 标签规则初始化 `Asset.tags_json`。之后 Content 标签独立编辑，不反写 DAM。再次刷新来源只更新 source snapshot/availability/version，除非用户显式选择重新导入，否则不得覆盖 Content 标签。

### 8. 成片创建新的单主成片视频 PublishingJob

DAM `FinishedVideo` 必须绑定同 Workspace 的 approved 脚本 submission，而不是只保存未验证 UUID。Content 发布中心选择一个 approved/available 成片后调用专用应用动作，该动作复用现有 `PublishingService.create_job` 创建新视频 job，并冻结：

- `dam_finished_video_id`
- 来源脚本 PublishingJob ID
- DAM review task ID
- source version/hash/etag
- approved/available 观察时间

发送前再次校验同 Workspace、approved 和 available。原脚本审批 job 不被改写，视频不再进行第三次审批。

### 9. 兼容旁路使用临时全局开关并最终删除

临时配置只允许 `compat` 或 `real` 两种模式。生产灰度通过独立 canary 部署/入口流量控制实现，而不是在应用内增加永久租户开关。切到 `real` 前必须通过 DAM readiness、合同探针、密钥和队列检查。

`real` 模式失败不得回退 `compat`。回滚时先停止新提交并保留 pending 审批事实，再回滚部署；不得把 pending job 自动确认。真实链路通过灰度后，删除全局开关、compat 分支、`dam_compatibility_bypass` 写入和兼容文案。

该开关只描述部署迁移模式，不授予租户能力。每个用户动作仍须通过 operation-scoped capability、Workspace entitlement、当前 Actor/membership、binding 和 runtime readiness；单项失败只阻断受影响的外部动作，不关闭 Content 本地能力。

### 9.1 共同账号、权限和设置由两个既有 domain change 收口

本 change 只要求三链路所需的最小 Actor/Workspace binding。共同账号生命周期、统一 `/admin/users` 管理入口、Content/DAM 分域角色与凭证、platform global settings 与 Workspace model settings 按域并入两个 implementation change：Content-owned 项由 Content tasks 11.* 负责（系统设置仅 platform global admin；模型设置由切换后的超级管理员按 Workspace 维护；当前只冻结 `super_admin|workspace_admin|content_user` 三类 Content 角色，`normal_user` 不开放 Content 域；Workspace admin 只管理本 Workspace 用户；超级管理员切换后业务数据继承 Workspace admin 作用域），DAM 权威成员/角色/凭证 provider 由 DAM change 负责。

两类证据不得互相冒充完成：受控 manifest 可以用于 G3 合同联调，但不能代替多租户生产日常账号治理；身份/设置任务也不能代替 D-01～D-08、C-01～C-04 和三链路真实流量。G5 前必须同时通过。

### 10. 生产迁移与运行门禁

- DAM 增加 Dockerfile、worker、readiness/liveness、可移植 Alembic 配置和 production runtime validation。
- Content/DAM 迁移采用 expand → backfill → contract，并由独立 migration job 执行；应用副本不得在启动时并发抢迁移。
- 双服务必须有结构化关联日志、敏感字段脱敏、指标/告警、死信查询、备份/恢复演练和至少两个 Workspace 的越权测试。

### 11. Content 产品边界与治理收口

本节是本 change 对 Content 既有设置、指标和分享旁路的覆盖裁决；旧文档或旧 API 表中相冲突的描述必须在实现同步时废止，不得静默兼容。

> **2026-08-09 覆盖记录（高于本节旧文字）**：预测产品 profile 由当前 handover 与 `implement-content-lightgbm-persona-routes` 统一冻结为 `lightgbm_fast`、`lightgbm_persona_accuracy` 两值。本文原先写入的 `oransim_legacy_hawkes` 默认/允许值已废止；Legacy/Hawkes 只可作为显式标记的迁移期内部回滚，不能进入 Content 主 KPI 或新的设置 DTO。不可变 prediction snapshot/provenance 的实现 owner 是 Wave 2 change；本 change 只负责联合 Gate 和 14 日真实指标快照的验收。

> **用户确认增量（2026-08-09）**：当前纯测试环境中的历史 `oransim_legacy_hawkes` 值一次性统一回填为 `lightgbm_fast`，不要求额外版本追溯；`feature_version` 缺失暂不作为硬阻塞，按受控固定合同与当前 git 版本记录即可。内容级 `engagement_rate` 的真实样本门槛冻结为每个“平台 × 内容类型”至少 20 条、发送满 14 天且字段完整的真实快照，并覆盖至少 5 个不同 `PublishingJob`。

- **真实快照与校准**：校准样本固定为每个 `PublishingJob × platform × content_type` 一条发送后满 14 天的最新累计快照；任务必须确认已发送、成本为正且存在收入或转化。同一任务/平台重复回填不重复计数。`workspace × offer` 总有效样本少于 20 或目标平台少于 5 时不得启用 ROI 校准乘数。预测快照必须绑定发布任务和版本，Creation 只做界面聚合。
- **指标语义**：平台目录保留曝光、阅读/播放、点赞、评论、收藏、分享、点击、转化等原始分项及证据来源，并承载每个平台/内容类型的 numerator、denominator、`rate_key` 与 `rule_version`。`content_performance` 内部保存数值 `content_engagement_rate` 和同级 `engagement_rate_context`；普通报告 API 只投影 `engagement_rate`、中文名称/口径及不可用原因，完整 context 仅限受控管理员诊断接口 `GET /api/v1/admin/diagnostics/content-metrics/{snapshot_id}`，且只允许 `super_admin`。只有目录明确批准且真实原始字段齐全时才计算；若目录预声明具名原生比率，可显式使用 `native_rate` 分支，否则不能以通用 `interactions / impressions` 或默认分母兜底。不同 `rate_family` 不得合并成统一分数，互动率不进入首版 ROI 学习。
- **`interactions` 迁移**：一次性从 DTO、存储 JSON、服务、报告、前端类型和 OpenAPI 删除；历史总数不得伪拆分。旧客户端提交该字段必须稳定返回 422，不得静默忽略或保留长期只读兼容。
- **预测配置继承**：只允许 `persona_ai_enabled`（兼容旧 `use_llm` 的产品语义）和平台批准的 `prediction_profile` 作为全局默认/Workspace 覆盖字段；主引擎、14 日窗口、ROI 门槛、收入/退款口径、指标规则及 Oransim/Provider/容器参数均不进入 Workspace DTO。全局默认 API 为 `GET/PATCH /api/v1/settings/prediction-defaults`，Workspace 覆盖 API 为 `GET/PATCH/DELETE /api/v1/workspaces/{workspace_id}/settings/prediction`；Workspace GET 返回 `effective` 与 `source`，DELETE 恢复继承。所有读写只允许 `super_admin`，其他角色统一拒绝。
- **Profile 与迁移合同**：首版 `prediction_profile` 正式枚举为 `lightgbm_fast` 与 `lightgbm_persona_accuracy`；未知值、`oransim_legacy_hawkes`、`lightgbm_sidecar` 和其他值稳定返回 422 `CONTENT_PREDICTION_PROFILE_UNSUPPORTED`，不得静默回退。旧 `use_llm_per_workspace` 的迁移仍按 expand → backfill → runtime/frontend cutover → 旧路由 410 → 双 Workspace 观测 → contract 删除执行；Legacy/Hawkes 只允许在迁移期间以内部回滚标记存在。
- **Guest 与文档暴露**：Guest Token/Portal/长期 Cookie/访客写入链路、模型/表、路由和 OpenAPI 一次性删除，清理历史凭证/访问记录并使存量 Cookie 失效。生产关闭 `/docs`、`/redoc`、`/openapi.json`，且生产镜像不包含静态 OpenAPI 文件；开发/测试可保留。
- **已知实现冲突**：当前 Content 仍存在 `interactions` 接受/读取、单一全局 Oransim JSON、普通 `is_admin` 设置守卫、Guest 完整后端链和默认公开 API 文档；这些是本节任务的待修正事实，不能以现有端点可调用作为完成证据。

## Risks / Trade-offs

- [临时全局开关扩大故障影响面] → 使用 canary 部署和入口流量灰度；切换前执行 readiness/contract preflight；真实失败只阻断提交，不自动通过。
- [双端保存快照增加存储] → 只保存脱敏 JSON 和稳定附件引用，限制 schema/version/体积，二进制留在 DAM OSS。
- [HMAC key 泄露] → key version、secret store、定期轮换、最小服务 allowlist、replay 防护和审计告警。
- [Outbox 重复或乱序] → event ID 去重、对象 version/hash 比较、终态不可逆规则和 reconciliation。
- [源素材删除影响历史] → 活动引用置 unavailable；已审批/已发送快照保留 source_deleted 标记，禁止物理抹除审计事实。
- [两个仓库发布节奏不一致] → 先发布向后兼容合同和数据库 expand，再部署 DAM，再启用 real；合同测试锁定版本。
- [旧 compatibility change 仍为 active] → 本 change 不重复其已完成任务；真实灰度结束后显式归档/删除兼容运行路径并更新 handover。

## Migration Plan

1. 文档先行：合并本 change 的合同、状态机、OpenAPI 和验收矩阵，不改变运行模式。
2. DAM 本域补齐：scheme、关系、AI 标签、真实前端、测试、部署、安全门禁。
3. 双方做向后兼容数据 expand，增加 source identity、snapshot/hash、outbox/事件和视频引用字段。
4. 部署 HMAC current/previous key、合同探针和双端接收能力；仍保持 `compat`。
5. 部署真实 submit/callback/media/video 路径，运行合同/容器/浏览器双租户验收。
6. 在 canary 部署设置临时全局模式为 `real`，限制入口流量并观察回调、队列、死信和租户隔离。
7. 扩大流量；若失败，停止新提交、保留 pending 状态并回滚部署，不自动改为 confirmed。
8. 全量稳定后删除 compat 代码、全局开关和文案；执行 contract migration，归档旧 compatibility change。
9. 完成备份恢复、迁移回滚和灾备演练后签署生产 Gate。

## Open Questions

已确认：当前纯测试环境旧 profile 一次性回填到 `lightgbm_fast`；缺失 `feature_version` 暂不作为硬阻塞，使用受控固定合同/git 版本记录；内容级互动率聚合门槛为每平台×内容类型至少 20 条满 14 天完整真实快照、覆盖至少 5 个不同 PublishingJob；`conversion_estimate` 只允许带来源标签展示，不进入 ROI 校准；Workspace 继承面冻结为 `persona_ai_enabled` 与 `prediction_profile` 两字段，广义模型/API Key/Agent/仿真设置另开变更。

模型真实数据 Gate 的“连续 30 天”在当前没有真实数据和真人使用时标记为永久外部阻塞，不作为当前代码硬阻塞；进入真实部署并具备真实观测后再按产品 Gate 启用，不能用 synthetic/mock/两条首尾样本替代。

部署时仍需由运维提供正式域名、HMAC key、secret store、OSS、数据库、备份保留期、告警目标和 canary 流量规则；这些是环境输入，不改变本设计。预测 profile 以当前 handover 与 Wave 2 change 的两条 LightGBM 路线为准，未来新增值必须另开变更。
