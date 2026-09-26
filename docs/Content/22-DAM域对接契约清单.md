# DAM 域对接契约清单

## 2026-09-06 当前工作树实施状态

DAM D-01〜D-08 provider、Content C-01〜C-04 适配路由、HMAC、审核/素材/成片投影和“proxy 策略→浏览器直传 OSS→proxy confirm”上传链已在本工作树实施，并通过本地单元测试与 Compose health/migration 校验；Compose 已拆出独立 `dam-migrate`、`dam-api`、`dam-worker` 服务。DAM 不挂载本地登录/注册路由，浏览器不持有 DAM token。`content-dam-bindings.v1` 在所有环境都是一次性 ETL，导入后的数据库 binding/capability projection 是运行时唯一事实；当前 Golden Seed projection、运行时 HMAC/OSS secret 和双 Workspace 联合流量均已有独立证据。缺少导入文件或外部摘要不构成 blocker，仍缺失的 provider、运行时 secret、观测演练或联合门禁继续按对应标签记录。

## 2026-08-11 continuation contract evidence

Content router OpenAPI 已重生成并与 `docs/Content/api-contracts/openapi-schema.json` exact 对齐（`220 paths / 301 schemas`）。Content 全量回归 `451 passed, 8 skipped`，真实 Cookie/双 Workspace Settings 子项与本地 Content 页面可用；这只证明 Content-owned readiness。真实 `content-dam-bindings.v1`、DAM strict OpenAPI/D-01～D-08/C-01～C-04、IAM 管理合同、current/previous secret、观测阈值通知演练与四角色 Cookie 仍是 `[B-ID-DATA]`/`[B-DAM]`/`[B-DAM-IAM]`/`[B-SECRET]`/`[B-OBS]`/`[J]`，不得由 stub/mock/compat 关闭。

## 2026-08-11 Content 可用性与 DAM-real 联合 Gate 分层

“Content 全功能可用”在本合同中仅表示 Content-owned 业务链路和 compat 路径可用：本地素材、创作、审核前确认、发布中心账本、草稿/人工发送、设置/RBAC、报告/策略及其 API/worker/审计均应保持可读写、刷新、分页、删除和错误可见。DAM provider、binding、secret 或环境缺失时，只关闭对应 `review_submission_enabled`、`media_reference_enabled`、`finished_video_enabled` 控件。

“DAM-real 联合完成”是独立门槛，必须同时具备数据库 binding/capability projection、权威 DAM OpenAPI/D-01～D-08/C-01～C-04 流量、IAM 管理合同、真实 Cookie/双 Workspace、current/previous secret 和观测告警演练。任何 stub、mock、compat 或静态 UI 只能证明 implementation readiness，不能关闭仍存在的 provider、secret、观测或联合门禁；manifest 文件和外部摘要不属于运行时门槛。

本节覆盖旧章节中“Content 全局不可用”或“目标合同已完成”的歧义；旧段落保留用于审计追溯，不改变当前 Gate 状态。

## 2026-07-31 Capability gate 与 Content 可用性统一口径

跨域能力必须按操作维度独立 gate。`review_submission_enabled` 只控制送审，`media_reference_enabled` 只控制来源素材引用，`finished_video_enabled` 只控制已审核成片回流，外部发送/草稿能力继续由其现有 readiness 和账号状态控制；能力状态读取失败时仅对受影响操作 fail-closed，并显示明确原因。不得把一个 DAM provider 的缺失扩散成 Content 全局不可用，也不得把 disabled 能力渲染成普通空列表。

登录、Offer、品牌、知识、KOL、Creation CRUD、创作工具、本地素材、策略仿真、报告及发布中心本地账本继续可读写、分页、刷新和删除。provider、identity、secret、真实流量或环境未提供的项目统一标记为对应 blocker，不得以 stub、compat 或模拟成功代替真实证据；compat 仅是显式兼容模式，不构成 real 成功。

2026-07-31 Content 侧已完成 operation-scoped status 的前后端回归与本地浏览器复读：compat status 为 review=true/media=false/finished=false，本地发布账本与 `/content` 继续可用；状态失败的 fail-closed 由定向回归覆盖。该结果只关闭 Content implementation 缺口，real-only 审核、素材、成片与外部发送仍等待 `[B-DAM]/[B-ID-DATA]/[B-SECRET]`，不改变本合同“目标合同”的状态。

> 面向对象：DAM 后端、DAM 前端、DAM 测试与运维人员  
> 对接方：Content 域  
> 合同版本：`dam-content.v1`  
> 状态：目标合同，双方实现和联调的唯一交付清单；不代表当前代码已经完成  
> 关联 OpenSpec：`add-dam-content-three-flow-production-integration`  
> Content 侧实施 OpenSpec：`implement-content-side-dam-integration`  
> DAM 侧实施 OpenSpec：`implement-dam-side-content-integration`  
> Content 身份绑定实施：`implement-content-side-dam-integration`（不存在独立 IAM 前置 change；本文仍禁止临时猜测身份映射）  
> Content 共同账号/权限/设置补差：并入 `implement-content-side-dam-integration` 原有 spec/tasks；DAM 权威侧能力归 DAM change  
> 双域调度与验收：`docs/Content/23-DAM-CONTENT双域并行执行与统一验收矩阵.md`  
> 最后更新：2026-08-04

## 2026-08-04 身份、权限与设置边界增补

> **2026-08-10 superseded 说明**：下方第 5～6 条的“平台日志设置”和广义 Workspace 模型/API Key/Agent/仿真/业务规则/数据参数/额度已被最新产品裁决覆盖。现行设置合同仅保留 `persona_ai_enabled`、`prediction_profile` 两字段继承面；版本、升级、日志、Oransim 技术参数、容器、mock/api、人口规模、CLI、Guest token 不属于 Settings 产品能力。Guest 删除 owner 为 `[W1-GUEST-CLEANUP]`，生产 API docs 关闭 owner 为 `[W1-PROD-DOCS]`，两者不得并入 DAM IAM/provider 工作流。

本合同已有 binding 只承担三链路运行时的 DAM Actor/Workspace UUID 投影，不代表共同账号生命周期、统一管理页、角色同步或平台设置治理已完成。Content-owned 补差直接进入 `implement-content-side-dam-integration` 的既有规格与顺序任务；DAM 权威成员/角色/凭证能力进入 `implement-dam-side-content-integration` 与联合 Gate，不新建第三个治理 owner。

已确认边界如下：

1. Content 是用户、Workspace、成员关系、登录 Cookie 和 RBAC 的权威；DAM 仅维护最小 Actor/Workspace/capability projection，不建立共享数据库、跨 schema 外键或第二登录。
2. 统一入口复用 Content `/admin/users` 和 `contentApi`；浏览器不直连 DAM，Content 后端通过版本化、签名、幂等的 IAM/业务合同调用 DAM。旧“DAM 共享主权”表述仅作历史记录，已由本条 supersede。
3. 共享账号/Workspace/成员状态，角色分域保存；Content role、DAM `dam_role` 和 platform global admin 不互相隐式授予。遗留 DAM `content_role` 在迁移合同冻结前不得参与授权。
4. 两域凭证分别邀请、激活、重置和轮换，禁止复制明文密码、共享 password hash/JWT secret 或在异步任务中保存用户 token。
5. secret 由运维 secret store 管理；“系统设置”只保留平台默认值、Provider/模型目录与可选 Provider、安全策略、MCP Token、日志、媒体能力和集成配置，均只允许 platform global admin 管理。
6. “模型设置”是现有头像菜单 `/settings` 内的 Workspace 隔离 Tab，包含租户模型/API Key、Agent 参数、仿真模型、业务规则、数据参数及额度读取/分配；由切换到该 Workspace 的超级管理员维护，Workspace admin 与普通用户不可见且不得读写或查看 secret，不新增独立路由。
   租户 API Key 以应用加密密文、版本和脱敏状态存 Content DB，部署级主密钥只从 secret store/env 注入；跨域合同只传安全引用/状态，不传明文、hash 或主密钥。
7. Content 当前阶段只冻结 `super_admin`、`workspace_admin`、`content_user` 三类角色；`normal_user` 不属于 Content 角色，`content_enabled=false` 或无 Content 开通时拒绝 Content 域访问。角色绑定、DAM `dam_role` 和 platform global admin 分域保存，不互相隐式授予。
8. 超级管理员采用双层作用域：未切换时可管理所有租户/Workspace/账号等管理元数据；切换后业务数据、模型设置、仿真数据和运行查询严格按当前 Workspace admin 作用域执行，不能因 global-admin 身份跨租户枚举。Workspace admin 只能管理本 Workspace 用户新增/编辑/启停、邮箱、Content 密码重置和三类角色绑定；`content_user` 只能使用本 Workspace Content 业务功能，不得访问用户列表、角色管理或任一设置页。可组合权限包/Workspace-local 模板不在当前合同范围，后续另行冻结。operation-scoped capability gate 仍是用户动作可用性的唯一口径；临时 `compat|real` 只描述部署迁移模式，不能替代 Workspace entitlement、身份、权限和 readiness。

显式冲突裁决：DAM 代码中“Content 共用 JWT_SECRET”和 `X-Internal-Key` gateway 只属于待替换旧骨架；不存在 `align-content-auth-with-dam-iam` 前置。最小 binding、Content 平台设置授权、统一 Content 管理入口和安全投影归 Content implementation；DAM 权威成员/角色/凭证校验归 DAM implementation，联合验收只汇总证据。

## 0. 2026-07-30 Content 实施状态（不代表 DAM provider 就绪）

| 合同面 | Content 当前实现 | 仍未解除的 Gate |
| --- | --- | --- |
| 身份 | 现有 User/Workspace nullable UUID binding、一次性 ETL dry-run/apply CLI、脱敏审计、排队/执行双重 resolver | `[B-ID-DATA]` 两个真实 Workspace/Actor 的数据库 binding/capability projection（已有 projection 时无需输入文件） |
| D-01～D-08 consumer | 单一 strict client、固定 path/envelope/枚举、RFC 8785/HMAC、timeout/error/retry；确定性 stub 覆盖全部 8 个方法 | `[B-DAM]` DAM OpenAPI/provider 与真实流量 |
| C-01/C-02 receiver | HMAC、timestamp/nonce/event receipt、安全 replay、Workspace/hash/version/单调终态 | `[B-DAM]` DAM outbox 的真实 provider 测试 |
| C-03/C-04 provider | 复用现有 publish jobs 路径，签名 service identity、DAM Workspace 反向 binding、confirmed script allowlist | `[B-DAM]` DAM consumer provider-contract |
| 素材 | 现有 Asset soft ref、来源版本/tag snapshot、D-05 server proxy/body limit、C-02/reconciliation | 真实短链、删除/漂移、双租户联合验收 |
| 成片 | 现有 PublishingService/PublishingJob 创建单选 confirmed video job，执行前 D-07 重验 | 真实 D-06～D-08 与平台执行前联合验收 |

Content `compat` 默认和 `real` fail-closed 已实现，但本表只证明 Content implementation readiness。未取得 `[B-ID-DATA]`、`[B-DAM]` 和 `[J]` 证据前，本文顶部“目标合同、不代表双方完成”的状态保持不变。

2026-07-31 Content 内部复验补充：独立 worker 通过共享 fresh readiness，probe 规范名唯一为 `DAM_CONTRACT_PROBE_VERIFIED`；`dam_real` 不能使用 legacy confirm/reject，production MCP 必须复用 McpToken；结构化安全事件已覆盖 replay/signature/cross-tenant/drift/backlog 且脱敏。真实告警规则、阈值、通知和演练仍为 `[B-OBS]`，本合同不把“日志可测试”改写为“告警已生效”。

Creation/Oransim 是 Content 内部消费方行为，不改变 D/C 合同：manual/content_studio 只显式异步，script_writer 保留单次自动异步；Creation 删除精确清理 review 与 creation TaskRun。fresh API/DB/UI/404 证据已完成，但不构成任何真实 DAM callback 或 provider 流量证据。

显式合同解释（2026-09-06 业务决策）：C-03/C-04 仍是 GET，冻结合同没有 Actor body；Content 不静默增加 body/header alias。D-02～D-08 的 DAM 读取请求统一增加必填 `actor_id` 查询参数；该参数纳入 canonical query/HMAC，DAM 按签名 Actor、目标 Workspace 和当前 capability projection 实时复核。Content proxy 只从已验证 binding 注入该值，浏览器不得自定义或覆盖。C-03/C-04 仍以 Content 服务 HMAC、correlation/nonce 和反向 Workspace binding 为调用者审计依据；不在本阶段为 C-03/C-04 单边增加 Actor 字段。

## 1. 使用说明

本文用于让 DAM 团队在不读取 Content 内部 ORM 和页面代码的情况下，独立完成 DAM 侧实现，并在 Content 完成对应接口后直接进行合同测试和真实联调。

若本文与历史 DAM README、旧 callback 草稿或现有 DTO 冲突：

1. 正式接线以本文和关联 OpenSpec 为准。
2. 当前代码只作为可复用实现，不作为最终跨域合同。
3. 双方不得根据猜测增加别名字段或静默兼容未知状态。
4. 合同变更必须提升 `contract_version` 或通过兼容字段扩展，并同步双方 OpenAPI 和合同测试。

本合同只覆盖三条链路：

1. DAM `MediaFile` 被 Content 作为现有 `Asset` 软引用。
2. Content 图文/脚本不可变快照进入 DAM `ReviewTask`，审核结果回传 Content。
3. DAM approved `FinishedVideo` 被 Content 选中后创建新的单主成片视频 `PublishingJob`。

外部平台自动发送和自动指标抓取不在本合同范围内。

## 2. 不可违反的域边界

| 业务对象 | 主权域 | 对接规则 |
| --- | --- | --- |
| 素材二进制、OSS key、DAM 原始标签 | DAM | Content 不复制文件，不保存长期预签名 URL |
| Content 素材引用、Content 标签 | Content | 复用现有 `Asset`；首次导入 DAM 标签后独立编辑 |
| 创作内容与提交快照 | Content | `Creation` 可继续编辑；`PublishingJob.payload_snapshot` 不可变 |
| 审核记录与审核结论 | DAM | 复用 `ReviewTask`，不得建立第二套审批账本 |
| 发布和发送任务 | Content | 复用 `PublishingJob`、`TaskRun`，DAM 不保存平台发送账本 |
| 成片二进制与成片审核 | DAM | 复用 `FinishedVideo` |
| 跨域可靠投递 | 双方 | Content 复用 `TaskRun`；DAM outbox 只承担传输，不是业务账本 |

DAM 侧禁止：

- 复制 Content `Creation`、`PublishingJob` ORM 表。
- 以 Content 当前可变内容覆盖已送审快照。
- 将 Content callback 失败解释为审核失败或回滚 DAM 已完成审核。
- 将短期预签名 URL作为 `MediaFile`/`FinishedVideo` 的长期合同字段。
- 新建与现有 `ReviewTask`、`MediaFile`、`FinishedVideo` 重复的业务主表。

### 2.1 域级授权与身份模型（2026-09-14）

Content 与 DAM 是**两个可独立售卖的域**，workspace 是企业租户的发售单元。超级管理员为某个 workspace 配置售出哪些域；该 workspace 的管理员只能在已售域内配置角色，触不到另一域。角色组合因此是三维的：`content_role × dam_role × 域开关`，允许**纯 Content / 纯 DAM / 跨域**三种合法形态。

- **身份与成员解耦**：`content.users` 是统一身份表，承载凭据与登录。`content_role` 取值含显式 `none`，表示该身份**未开通 Content 域**；`workspace_id` 只表达租户归属，与是否开通该域无关。不新增 DAM 登录/注册，纯 DAM 身份与 Content 身份**共用统一登录入口**。
- **`content_enabled` 已退役**：有效 Content 访问 = `content_role != 'none'` **且** 该 workspace 的 `content` 域 `enabled`。判定入口唯一：`security_roles.effective_content_access` / `domain_grant_service.content_access_granted`。
- **域授权事实源**：`workspace_domain_grants(workspace_id, domain, enabled, role_overrides)`。未售出的域对该 workspace 内**任何**身份 fail-closed，包括其管理员。
- **创建入口**：`POST /api/v1/admin/accounts` 接受 `access ∈ {content, dam, both}`。`dam` 分支写入 `content_role='none'` 的身份行；`dam` 与 `both` 需要显式 `dam_role`（`dam` 必填，`both` 可覆盖默认映射）。
- **DAM 投影由 Content 同步写入**：`dam_projection_service.sync_dam_projection` 直写 `dam.users` / `dam.workspaces` / `dam.workspace_members`。**不存在 ETL 环节**；DAM 的 IAM 写 HTTP 路由仍返回 `409 CONTENT_IAM_AUTHORITY`，未被放宽。
- **角色映射单一入口**：`resolve_dam_role`，优先级 **显式 > workspace `role_overrides` > 默认函数**（`super_admin→dam_admin`、`workspace_admin→dam_admin`、`content_user→dam_downloader`）。未开通 DAM 的身份**不得**产生投影；`dam_pending` 不得出现在已验证的业务成员中。

## 3. 通用协议

### 3.1 基础格式

| 项目 | 约定 |
| --- | --- |
| 协议 | HTTPS；开发环境可使用受控 HTTP |
| Content API 前缀 | `/api/v1/*` |
| DAM API 前缀 | `/api/v1/dam/{workspace_id}/*` |
| Content-Type | `application/json; charset=utf-8` |
| UUID | 小写或大写输入均可，输出使用标准带连字符小写字符串 |
| 时间 | UTC RFC3339，例如 `2026-07-28T08:30:00Z` |
| 金额/计数 | 本合同不传浮点业务金额；文件大小使用整数 byte |
| JSON 未提供字段 | 表示“不修改/未知” |
| JSON `null` | 仅用于合同明确允许清空的可空字段 |
| 分页 | `page >= 1`，`1 <= page_size <= 100` |
| 排序 | 同页按 `updated_at DESC, id DESC` 稳定排序 |
| 合同版本 | 请求与事件必须携带 `contract_version="dam-content.v1"` |

跨域 payload 和 path 中的 `workspace_id`、`actor.actor_id` 使用 DAM IAM 的权威 UUID。Content 可以继续保留现有本地 User/Workspace 主键，但必须维护唯一、可审计的 DAM identity binding；不得按邮箱、名称或请求时临时猜测映射。Content 内部业务表仍使用本地主键，只有跨域服务投影和签名 payload 使用 DAM 权威 ID。

Content 侧 binding 的实施责任归 `implement-content-side-dam-integration`，不是外部 change。最低合同如下：

1. Content 现有 User 和 Workspace 主键、外键及 cookie 登录保持不变；binding 是可空 expand 字段，不建立共享 IAM 数据库或第二套登录。
2. User binding 至少表达唯一 DAM Actor UUID、enabled 和 verified-at；Workspace binding 至少表达唯一 DAM Workspace UUID、enabled 和 verified-at。真实跨域动作要求两者同时启用且已验证。
3. 绑定数据只能由版本化、显式 UUID 的受控 manifest 导入。manifest 必须同时携带 local user/workspace UUID 与 DAM actor/workspace UUID；不得只给 email、名称或模糊外部键。
4. 导入默认 dry-run；apply 校验 UUID/schema、User 当前归属、Workspace active、local/remote 唯一性、既有冲突和整批原子性。失败时整批不写入；不计算、不要求、不保存 manifest hash，也不接受 `expected_sha256`。
5. 导入、禁用、冲突和 real-mode 拒绝必须在 Content 现有审计账本留下脱敏 actor/time/result/count 摘要；不得记录 email、名称、HMAC、短期 URL 或完整 manifest。数据库 projection 是导入后的唯一运行时事实。
6. 每次排队、发送和执行跨域命令都重新解析当前 binding。缺失、未验证、停用、重复、User/Workspace 不匹配或排队后撤销时 fail closed，不调用 DAM、不把任务确认成功、不回退 compatibility。

### 3.2 成功响应

单对象：

```json
{
  "data": {},
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

列表：

```json
{
  "data": [],
  "total": 0,
  "page": 1,
  "page_size": 20,
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

### 3.3 错误响应

```json
{
  "error": {
    "code": "IDEMPOTENCY_PAYLOAD_CONFLICT",
    "message": "Idempotency key was already used with another payload",
    "retryable": false
  },
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

错误响应不得包含：

- traceback、SQL、内部文件路径。
- HMAC secret、签名原文、JWT、Cookie。
- OSS 私有 key、长期 URL、CLI/debug 原文。
- 其他 Workspace 是否存在目标对象的信息。

### 3.4 HTTP 状态和重试

| HTTP | 语义 | 调用方自动重试 |
| --- | --- | --- |
| `200` | 查询/幂等重放成功 | 否 |
| `201` | 首次创建成功 | 否 |
| `400` | 请求业务格式错误 | 否 |
| `401` | 服务身份或签名无效 | 否，先修复配置 |
| `403` | Workspace/Actor 无权限 | 否 |
| `404` | 当前 Workspace 内不可见或不存在 | 否 |
| `409` | 幂等冲突、非法状态迁移、版本冲突 | 否，进入对账或人工处理 |
| `422` | 字段校验失败/未知枚举 | 否 |
| `429` | 限流 | 是，遵守 `Retry-After` |
| `500/502/503/504` | 临时服务失败 | 是，指数退避 |

建议退避：`5s → 30s → 2m → 10m → 30m`，加入 0–20% jitter；超过最大次数进入 dead letter，不得无限重试。

## 4. HMAC 服务鉴权

### 4.1 必须携带的 Header

| Header | 示例 | 说明 |
| --- | --- | --- |
| `X-Service-Id` | `content` / `dam` | 调用服务身份 |
| `X-Key-Id` | `dam-content-2026-07-current` | 密钥版本 |
| `X-Timestamp` | `1785227400` | Unix 秒 |
| `X-Nonce` | UUID v4 | 单次请求随机值 |
| `X-Content-Signature` | `v1=9be2...` | HMAC-SHA256 小写十六进制 |
| `X-Correlation-Id` | UUID v4 | 全链路关联 ID |
| `Idempotency-Key` | `review:<job_id>:<snapshot_hash>` | 所有写请求必填，最长 160 字符 |

### 4.2 签名原文

以 `\n` 连接，末尾不追加换行：

```text
METHOD
PATH
CANONICAL_QUERY
SHA256(RFC8785_JSON_BODY)
TIMESTAMP
NONCE
```

规则：

1. `METHOD` 使用大写。
2. `PATH` 使用反向代理转发后的原始 API path，不包含 scheme、host、fragment。
3. Query 按 key、value 升序，使用 RFC3986 percent encoding；无 query 时为空字符串。
4. JSON body 使用 RFC 8785 JSON Canonicalization Scheme；空 body 的 SHA-256 为标准空字节哈希。
5. `X-Content-Signature = "v1=" + hex(HMAC-SHA256(secret, signing_string_utf8))`。
6. 服务端用恒定时间比较签名。
7. 允许时间误差 `±300` 秒。
8. 相同 `X-Service-Id + X-Key-Id + X-Nonce` 在 10 分钟内只能使用一次。
9. 轮换期只接受 current 和 previous key；过期 key 返回 `401 SERVICE_KEY_EXPIRED`。

### 4.3 Actor 审计对象

所有跨域写请求 body 必须包含：

```json
{
  "actor": {
    "actor_id": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",
    "actor_type": "user",
    "origin_domain": "content",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "role_snapshot": "content_editor"
  }
}
```

#### Actor 类型定义（2026-09-05 新增）

本合同支持三类 Actor：

| actor_type | 说明 | actor_id 来源 | 典型场景 |
| --- | --- | --- | --- |
| `user` | 自然人用户 | DAM IAM 权威 UUID | 用户登录后手动操作 |
| `ai_assistant` | AI 助手代表用户 | Content MCP Token ID | AI 助手代表用户创建/送审 |
| `service` | 系统服务 | 固定 service UUID | 系统补偿、定时任务 |

**字段约束：**

- `actor_id` 是 DAM IAM 权威账号 UUID（user 类型）或 Content 域内稳定标识（ai_assistant、service）
- `actor_type=ai_assistant` 时，Content 必须在 Actor 对象中添加 `on_behalf_of_user_id`（DAM Actor UUID）
- `actor_type=service` 时，若存在原始触发用户，保留 `origin_actor_id`

**鉴权与审计要求：**

- Content → DAM 命令由 DAM 使用本地 IAM 数据重新检查 Actor 当前 Workspace membership；Content 必须在排队前和实际发送前分别完成本地授权并解析当前稳定 DAM identity binding
- DAM → Content callback/lifecycle event 由 DAM 在写 outbox 前完成 Actor 当前权限校验，Content 验证 DAM HMAC 签名、时间、Workspace 与本地对象归属后接受该签名 Actor 断言，不再同步回查 DAM IAM，避免形成回调故障环路
- `role_snapshot` 只用于审计，不得替代实时授权
- 审计日志必须区分 user、ai_assistant、service 三类操作，AI 操作必须记录 `on_behalf_of_user_id`

### 4.4 HMAC 固定测试向量

以下 secret 仅用于双方自动化合同测试，严禁用于任何部署环境：

```text
secret = dam-content-contract-test-secret-v1
```

输入：

```text
method    = POST
path      = /api/v1/publish/callback
query     =
timestamp = 1785227400
nonce     = 00000000-0000-4000-8000-000000000003
```

RFC 8785 canonical body：

```json
{"contract_version":"dam-content.v1","event_id":"00000000-0000-4000-8000-000000000001","workspace_id":"00000000-0000-4000-8000-000000000002"}
```

预期 body SHA-256：

```text
8a8acba5146a1e18bb03caf4eff02813bd3c73374661644a5bf13327898e8ab5
```

实际签名原文中 path 后存在一个空 query 行：

```text
POST
/api/v1/publish/callback

8a8acba5146a1e18bb03caf4eff02813bd3c73374661644a5bf13327898e8ab5
1785227400
00000000-0000-4000-8000-000000000003
```

预期 Header：

```text
X-Content-Signature: v1=39d67a6f114aca02190a86ca6e1ffe872a09d48ffda126eca290d95e06025b5c
```

双方实现必须用此向量得到完全一致结果后，才能进入真实接口联调。

## 5. 统一幂等与事件顺序

### 5.1 幂等规则

接收方必须持久化：

- `idempotency_key`
- `workspace_id`
- `request_body_hash`
- 首次 HTTP 状态
- 首次安全响应
- `created_at`
- `expires_at`

行为：

1. 相同 key、Workspace、body hash：返回首次结果，不重复创建对象或推进状态。
2. 相同 key 但 body hash/Workspace 不同：返回 `409 IDEMPOTENCY_PAYLOAD_CONFLICT`。
3. Content 送审 key 固定为 `review:{publishing_job_id}:{snapshot_hash}`。
4. 生命周期事件用稳定 `event_id` 去重。

### 5.2 版本和乱序

- `ReviewTask.task_version`、`MediaFile.resource_version`、`FinishedVideo.resource_version` 均为从 1 开始的单调递增整数。
- 事件携带产生事件时的版本。
- 低于接收端已知版本的事件视为 stale，返回成功但不覆盖状态。
- `deleted` 是资源可用性终态；不得被更旧的 `available` 事件复活。
- 审批 `approved/rejected` 是终态；同一 ReviewTask 不允许相互反转。

## 6. Content 调用 DAM 的接口

### 6.1 接口总表

| 编号 | 接口 | 当前基础 | DAM 必须完成 |
| --- | --- | --- | --- |
| D-01 | `POST /api/v1/dam/{workspace_id}/review-tasks` | 路由已存在 | 增加 HMAC/Actor、快照/hash、幂等和目标响应 |
| D-02 | `GET /api/v1/dam/{workspace_id}/review-tasks/{task_id}` | 已存在 | 增加服务只读鉴权和合同字段 |
| D-03 | `GET /api/v1/dam/{workspace_id}/media` | 已存在 | 增加服务只读鉴权、稳定版本/availability、真实 script 过滤 |
| D-04 | `GET /api/v1/dam/{workspace_id}/media/{media_id}` | 已存在 | 增加服务只读鉴权和目标字段 |
| D-05 | `GET /api/v1/dam/{workspace_id}/media/{media_id}/download` | 已存在 | 返回短期 URL、过期时间和资源版本 |
| D-06 | `GET /api/v1/dam/{workspace_id}/videos` | 已存在 | 增加服务鉴权、来源脚本 submission、approved/available 过滤 |
| D-07 | `GET /api/v1/dam/{workspace_id}/videos/{video_id}` | 已存在 | 增加服务鉴权和目标字段 |
| D-08 | `GET /api/v1/dam/{workspace_id}/videos/{video_id}/download` | 已存在 | 返回短期 URL、过期时间和资源版本 |

#### 浏览器直连禁止规则（2026-09-05 更新）

**浏览器不得直连 DAM API**。所有用户发起的 DAM 操作必须通过 Content API 代理层：

1. **前端调用路径**：浏览器 → Content API `/api/v1/dam-proxy/*` → DAM API（HMAC 签名）
2. **DAM API 鉴权**：D-01～D-08 只接受 HMAC 签名（`X-Service-Id=content`），不接受用户 JWT
3. **Content 代理职责**：
   - 解析用户 JWT，获取 `user_id` 和 `dam_actor_id`、`dam_workspace_id`
   - 校验用户的 DAM binding 是否启用且已验证
   - 使用 `DamContractClient` 调用 DAM API（HMAC 签名）
   - 将 DAM 响应返回给浏览器

**实施要点**：

- DAM API 移除所有 `get_current_user` 依赖（JWT 鉴权），只保留 `verify_service_hmac`
- Content 创建 `/api/v1/dam-proxy/media`、`/api/v1/dam-proxy/videos` 等代理端点
- 前端移除 `damApi` 客户端，统一使用 `contentApi`

### 6.2 D-01 创建审核任务

请求：

```json
{
  "contract_version": "dam-content.v1",
  "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
  "source_domain": "content",
  "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "target_type": "script",
  "target_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "display_title": "南京项目短视频脚本",
  "display_summary": "审批展示用脱敏摘要",
  "actor": {
    "actor_id": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",
    "actor_type": "user",
    "origin_domain": "content",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "role_snapshot": "content_editor"
  },
  "snapshot": {
    "schema_version": "content-submission.v1",
    "hash_algorithm": "sha256",
    "hash": "e7e4a9fb...",
    "payload": {
      "source_creation_id": "15026821-c4ba-4fc2-96e6-91cc1a8dc02e",
      "source_offer_id": "a274d559-4772-4fbc-85a0-4328d4f4bebc",
      "content_type": "script",
      "title": "南京项目短视频脚本",
      "body": "已脱敏的送审正文",
      "structured_content": {},
      "tags": ["南京", "项目实景"],
      "asset_refs": [
        {
          "ref_type": "dam_media",
          "ref_id": "06e32840-ef20-4a26-83d5-7aa6ca26663e",
          "role": "reference",
          "filename": "project-reference.jpg",
          "mime_type": "image/jpeg",
          "size": 2481024,
          "checksum": "sha256:ab12...",
          "availability": "available"
        }
      ]
    }
  }
}
```

字段：

| 字段 | 必填 | 约束 |
| --- | --- | --- |
| `source_submission_id` | 是 | Content `PublishingJob.id`，是跨域唯一提交 ID |
| `target_type` | 是 | `proposal` 或 `script`；非脚本图文统一使用 `proposal` |
| `target_id` | 是 | 固定等于 `source_submission_id`，不使用可变 Creation ID |
| `display_title` | 是 | 1–255 字符，已脱敏 |
| `display_summary` | 是 | 最大 2000 字符，已脱敏 |
| `snapshot.schema_version` | 是 | 当前仅 `content-submission.v1` |
| `snapshot.hash` | 是 | `SHA256(RFC8785(snapshot.payload))` 小写 hex |
| `snapshot.payload` | 是 | 不可变 JSON；DAM 必须原样持久化 |
| `asset_refs` | 否 | 只允许稳定引用，不允许预签名 URL |

DAM 校验：

1. path Workspace、Actor Workspace 必须相等。
2. `target_id == source_submission_id`。
3. `snapshot.hash` 与 payload 重算结果相等。
4. `target_type=script` 时 `content_type=script`。
5. 非脚本内容必须使用 `target_type=proposal`。
6. 同一 `source_submission_id + snapshot.hash` 只能有一个 ReviewTask。
7. 同一 `source_submission_id` 使用不同 hash 违反 PublishingJob 不可变约束，必须返回 `409 SNAPSHOT_HASH_CONFLICT`；重新提交必须先在 Content 创建新的 PublishingJob ID，再创建新的 ReviewTask。

成功响应 `201`；幂等重放返回 `200`：

```json
{
  "data": {
    "review_task_id": "25c042de-9aa8-4e3c-b609-a0d33b5be6ac",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
    "target_type": "script",
    "status": "pending_review",
    "snapshot_hash": "e7e4a9fb...",
    "task_version": 1,
    "created_at": "2026-07-28T08:30:00Z",
    "updated_at": "2026-07-28T08:30:00Z"
  },
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

### 6.3 D-02 查询审核任务

服务响应必须包含：

```json
{
  "review_task_id": "25c042de-9aa8-4e3c-b609-a0d33b5be6ac",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "target_type": "script",
  "status": "approved",
  "snapshot_schema_version": "content-submission.v1",
  "snapshot_hash": "e7e4a9fb...",
  "task_version": 2,
  "review_comment": "内容符合要求",
  "reject_reason": null,
  "reviewer": {
    "reviewer_id": "38993137-128e-421d-9f93-c6376235524f"
  },
  "reviewed_at": "2026-07-28T09:00:00Z",
  "created_at": "2026-07-28T08:30:00Z",
  "updated_at": "2026-07-28T09:00:00Z"
}
```

查询响应不得返回 HMAC 信息、内部 outbox、OSS secret 或未脱敏 traceback。

### 6.4 D-03/D-04 素材列表与详情

查询参数：

| 参数 | 说明 |
| --- | --- |
| `type` | `image|video|document` |
| `script_submission_id` | Content approved 脚本 `PublishingJob.id` |
| `q` | 标题搜索 |
| `folder_name` | 文件夹 |
| `availability` | `available|unavailable|deleted`；Content 选择器固定传 `available` |
| `updated_after` | RFC3339，对账游标 |
| `page/page_size` | 分页 |

每个对象的服务投影：

```json
{
  "id": "06e32840-ef20-4a26-83d5-7aa6ca26663e",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "title": "南京项目实景",
  "original_filename": "nanjing-project.jpg",
  "file_type": "image",
  "mime_type": "image/jpeg",
  "file_size": 2481024,
  "checksum": "sha256:ab12...",
  "etag": "oss-etag",
  "resource_version": 3,
  "availability": "available",
  "tags": [
    {
      "id": "589be6e6-b5d8-4095-a591-716475adcc67",
      "value": "南京",
      "dimension_id": "27f96515-5f5a-41f8-a024-f54460127c32",
      "dimension_name": "地域维度",
      "source": "manual",
      "confidence": null
    }
  ],
  "custom_tags": ["项目实景"],
  "script_submission_ids": [
    "dfe1308c-e4f6-4fb9-b762-348661419bfc"
  ],
  "created_at": "2026-07-27T08:00:00Z",
  "updated_at": "2026-07-28T08:00:00Z"
}
```

`storage_key` 不属于 Content 持久合同。DAM 可在浏览器 JWT 响应中继续使用，但服务投影不应要求 Content 保存。

### 6.5 D-05 素材短期访问

响应：

```json
{
  "data": {
    "resource_id": "06e32840-ef20-4a26-83d5-7aa6ca26663e",
    "resource_version": 3,
    "url": "https://short-lived.example/...",
    "expires_at": "2026-07-28T08:40:00Z",
    "content_disposition": "inline",
    "mime_type": "image/jpeg"
  },
  "meta": {}
}
```

要求：

- URL TTL 建议 5–10 分钟，最大不得超过 1 小时。
- URL 不得写入 outbox、普通访问日志、Content Asset 长期字段。
- `availability != available` 时返回 `409 SOURCE_UNAVAILABLE`。

### 6.6 D-06/D-07 成片列表与详情

查询参数：

| 参数 | 说明 |
| --- | --- |
| `review_status` | Content 选择器固定为 `approved` |
| `availability` | Content 选择器固定为 `available` |
| `source_script_submission_id` | approved 脚本 PublishingJob ID |
| `updated_after` | 对账游标 |
| `page/page_size` | 分页 |

对象：

```json
{
  "id": "5e274c54-74a1-4bc0-87f4-e33ae0e7bdac",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "title": "南京项目成片",
  "original_filename": "nanjing-final.mp4",
  "mime_type": "video/mp4",
  "file_size": 182480124,
  "checksum": "sha256:cd34...",
  "etag": "oss-video-etag",
  "source_script_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "source_script_snapshot_hash": "e7e4a9fb...",
  "review_task_id": "4ae3d234-50bc-4378-895b-fb8337549e33",
  "review_status": "approved",
  "availability": "available",
  "resource_version": 4,
  "reviewed_at": "2026-07-28T10:00:00Z",
  "created_at": "2026-07-28T09:20:00Z",
  "updated_at": "2026-07-28T10:00:00Z"
}
```

DAM 必须在建立 `source_script_submission_id` 时调用 Content 查询并校验：

- PublishingJob 存在。
- Workspace 相同。
- 内容类型为 script。
- `approval_status=confirmed`。

不得只接受未经验证的 UUID。

### 6.7 D-08 成片短期访问

响应字段与 D-05 相同，`mime_type` 必须为允许的视频类型。Content 创建平台草稿/执行任务前会重新查询 D-07；D-08 成功不替代状态校验。

## 7. DAM 调用 Content 的接口

### 7.1 接口总表

| 编号 | 接口 | Content 交付状态 | DAM 用途 |
| --- | --- | --- | --- |
| C-01 | `POST /api/v1/publish/callback` | 已有旧骨架，需升级 | 回传审批结果 |
| C-02 | `POST /api/v1/integrations/dam/events` | 目标新增 | 回传素材/成片删除和可用性变化 |
| C-03 | `GET /api/v1/publish/jobs/{publishing_job_id}` | 已有用户接口，需增加服务投影 | 验证单个脚本 submission |
| C-04 | `GET /api/v1/publish/jobs` | 已有列表，需增加服务过滤 | 查询 approved 脚本 submission |

Content callback base URL必须来自 DAM 部署配置，不接受请求 body 传入任意 `callback_url`，防止 SSRF。

### 7.1.1 IAM 管理合同（2026-09-05 新增）

为支持"浏览器不直连 DAM"架构，Content 需要查询 DAM Actor 信息（用户名、邮箱、角色）用于前端展示。IAM 管理合同提供以下接口：

| 编号 | 接口 | DAM 交付状态 | Content 用途 |
| --- | --- | --- | --- |
| I-01 | `POST /api/v1/iam/actors` | 已存在 | 创建 DAM Actor（用户注册时） |
| I-02 | `GET /api/v1/iam/actors/{actor_id}` | **需新增** | 查询 Actor 信息（用户资料、审批人信息） |
| I-03 | `DELETE /api/v1/iam/actors/{actor_id}` | 已存在 | 删除 Actor（用户注销时） |

**I-02 查询 Actor 信息**

请求：

```
GET /api/v1/iam/actors/{actor_id}
X-Service-Id: content
X-Key-Id: content-dam-current
X-Timestamp: 1785227400
X-Nonce: <uuid>
X-Content-Signature: v1=<hmac>
X-Correlation-Id: <uuid>
```

响应：

```json
{
  "data": {
    "actor_id": "49d1dcf3-89e2-4d6a-a6dd-87f7cb4a8cce",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "display_name": "张三",
    "email": "zhangsan@example.com",
    "dam_role": "dam_operator",
    "enabled": true,
    "created_at": "2026-07-01T00:00:00Z",
    "updated_at": "2026-07-28T10:00:00Z"
  },
  "meta": {
    "request_id": "c7808a3e-65c2-4fe5-8b0f-c0ac21e3db5d",
    "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
    "contract_version": "dam-content.v1"
  }
}
```

**字段说明**：

- `display_name`：用户显示名称（前端展示审批人等场景）
- `email`：用户邮箱（脱敏后可用于审计）
- `dam_role`：DAM 域角色（如 `dam_admin`、`dam_operator`、`dam_viewer`）
- `enabled`：账号是否启用

**使用场景**：

1. Content 展示审批任务时，显示审批人姓名
2. Content 用户管理页面，显示 DAM 域用户信息
3. 审计日志中补充 Actor 详细信息

**缓存策略（Content 可选实施）**：

- Content 可创建 `dam_actor_cache` 表缓存 Actor 信息（5 分钟 TTL）
- 首次查询调用 I-02，后续从缓存读取
- 缓存过期后重新查询

### 7.2 C-01 审批结果回调

请求：

```json
{
  "contract_version": "dam-content.v1",
  "event_id": "4118e88c-d47d-4f21-9fed-ef1f4340f221",
  "correlation_id": "948fef01-f552-4a42-bc3e-ad0e3aafc3fa",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "review_task_id": "25c042de-9aa8-4e3c-b609-a0d33b5be6ac",
  "source_submission_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
  "snapshot_hash": "e7e4a9fb...",
  "approval_status": "approved",
  "task_version": 2,
  "review_comment": "内容符合要求",
  "reject_reason": null,
  "reviewer": {
    "reviewer_id": "38993137-128e-421d-9f93-c6376235524f"
  },
  "reviewed_at": "2026-07-28T09:00:00Z",
  "actor": {
    "actor_id": "38993137-128e-421d-9f93-c6376235524f",
    "actor_type": "user",
    "origin_domain": "dam",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "role_snapshot": "dam_operator"
  }
}
```

字段规则：

| 字段 | 规则 |
| --- | --- |
| `event_id` | DAM outbox 稳定 UUID，重试不得变化 |
| `approval_status` | 仅 `approved|rejected` |
| `reject_reason` | rejected 必填，1–1000 字符；approved 必须为空 |
| `review_comment` | 可空，最大 1000 字符 |
| `task_version` | 终态转换后的 ReviewTask 版本 |
| `snapshot_hash` | 必须与 D-01 创建时一致 |
| `reviewed_at` | DAM 审核事务提交时间 |

响应：

```json
{
  "data": {
    "status": "applied",
    "event_id": "4118e88c-d47d-4f21-9fed-ef1f4340f221",
    "publishing_job_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
    "approval_status": "confirmed",
    "duplicate": false
  },
  "meta": {}
}
```

重复回调返回 `200`、`duplicate=true`。回调失败不得撤销 DAM 本地审核结果；必须保留 outbox 并重试。

### 7.3 C-02 生命周期事件

请求：

```json
{
  "contract_version": "dam-content.v1",
  "event_id": "57d80a9d-21f6-4c61-90bc-91a09ccfb3dd",
  "correlation_id": "f453406d-399f-4fb8-8d1e-80910e143870",
  "event_type": "media.deleted",
  "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
  "aggregate_type": "media_file",
  "aggregate_id": "06e32840-ef20-4a26-83d5-7aa6ca26663e",
  "resource_version": 4,
  "occurred_at": "2026-07-28T10:30:00Z",
  "data": {
    "availability": "deleted",
    "reason_code": "user_deleted"
  },
  "actor": {
    "actor_id": "38993137-128e-421d-9f93-c6376235524f",
    "actor_type": "user",
    "origin_domain": "dam",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "role_snapshot": "dam_admin"
  }
}
```

允许事件：

| `event_type` | `aggregate_type` | 必填 data |
| --- | --- | --- |
| `media.availability_changed` | `media_file` | `availability` |
| `media.deleted` | `media_file` | `availability=deleted`、`reason_code` |
| `media.tags_changed` | `media_file` | `source_tags_snapshot` |
| `video.availability_changed` | `finished_video` | `availability`、`review_status` |
| `video.review_changed` | `finished_video` | `review_status`、`review_task_id` |
| `video.deleted` | `finished_video` | `availability=deleted`、`reason_code` |

Content 对 stale 事件返回 `200`，但不覆盖更新版本。DAM 不得因 Content 返回 stale 而修改自身资源。

### 7.4 C-03/C-04 脚本 submission 查询

C-03 服务投影：

```json
{
  "data": {
    "publishing_job_id": "dfe1308c-e4f6-4fb9-b762-348661419bfc",
    "workspace_id": "8a508146-dcac-44af-9199-bc307d28e81c",
    "creation_id": "15026821-c4ba-4fc2-96e6-91cc1a8dc02e",
    "content_type": "script",
    "title": "南京项目短视频脚本",
    "approval_status": "confirmed",
    "snapshot_hash": "e7e4a9fb...",
    "confirmed_at": "2026-07-28T09:00:00Z",
    "source_availability": "available",
    "updated_at": "2026-07-28T09:00:00Z"
  },
  "meta": {}
}
```

C-04 查询参数：

```text
workspace_id=<uuid>
content_type=script
approval_status=confirmed
q=<optional>
page=1
page_size=20
```

DAM 只能把 C-03/C-04 当作制作来源查询，不得保存或展示 Content 私密执行字段、平台账号、remote ID、debug ref 或密钥状态。

## 8. 状态机和映射

### 8.1 审批链

```text
Content PublishingJob
  review_status: queued ──▶ delivered
                    └────▶ failed (可重试，不等于 rejected)

  approval_status: pending
                      ├── DAM approved ──▶ confirmed
                      └── DAM rejected ──▶ rejected

DAM ReviewTask
  pending_review ──▶ approved
         └─────────▶ rejected
```

映射：

| DAM | Content |
| --- | --- |
| `pending_review` | `approval_status=pending` |
| `approved` | `approval_status=confirmed` |
| `rejected` | `approval_status=rejected` |
| callback 投递失败 | Content 保持原状态；DAM outbox retry |
| DAM 创建失败 | Content `review_status=failed` 或 pending retry；绝不 confirmed |

### 8.2 素材可用性

```text
available ──▶ unavailable ──▶ available
    └──────────────▶ deleted
unavailable ───────▶ deleted
```

`deleted` 不可通过旧事件恢复。若 DAM 恢复物理对象，应创建新 MediaFile ID，或通过新合同版本定义恢复动作。

### 8.3 成片

审核：

```text
pending_review ──▶ approved
         └────────▶ rejected
```

可用性与审核状态分离：

- 只有 `review_status=approved AND availability=available` 可供 Content 新建视频 PublishingJob。
- `approved + unavailable` 不可选择。
- Content 视频 job 创建后不进行第三次审批。
- 执行前 Content 再次调用 D-07 校验。

## 9. DAM 最小数据字段

字段可存于现有表或明确的一对一扩展表，但不得建立重复业务聚合。

### 9.1 ReviewTask 必须补充

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `source_submission_id` | UUID | Content PublishingJob ID |
| `snapshot_schema_version` | string | `content-submission.v1` |
| `snapshot_hash` | string | SHA-256 hex |
| `snapshot_json` | JSON | 脱敏不可变 payload |
| `attachment_refs` | JSON | 稳定附件引用 |
| `source_service_id` | string | `content` |
| `origin_actor_id` | UUID | 原始操作人 |
| `origin_actor_role_snapshot` | string | 审计用 |
| `task_version` | int | 单调递增 |
| `correlation_id` | UUID | 全链路关联 |

数据库约束建议：

- unique：`workspace_id + source_submission_id + snapshot_hash`
- index：`workspace_id + status + updated_at`
- index：`workspace_id + source_submission_id`

### 9.2 MediaFile 必须补充或保证

| 字段 | 说明 |
| --- | --- |
| `checksum/etag` | 稳定内容版本证据 |
| `resource_version` | 每次标签/可用性/关联变化递增 |
| `availability` | `available|unavailable|deleted` |
| `script_submission_ids` | 真实关联表或唯一选定实现，不能保留 `pass` |
| `updated_at` | 对账游标 |

### 9.3 FinishedVideo 必须补充

| 字段 | 说明 |
| --- | --- |
| `source_script_submission_id` | approved script PublishingJob ID |
| `source_script_snapshot_hash` | 来源脚本快照 hash |
| `review_task_id` | 成片审核任务 |
| `checksum/etag` | 内容证据 |
| `resource_version` | 单调递增 |
| `availability` | `available|unavailable|deleted` |

### 9.4 IntegrationOutbox

| 字段 | 说明 |
| --- | --- |
| `event_id` | UUID，稳定去重 ID |
| `event_type` | callback/lifecycle 事件类型 |
| `workspace_id` | 租户 |
| `aggregate_type/id` | 来源对象 |
| `aggregate_version` | 产生事件的资源版本 |
| `payload_json` | 已脱敏合同 payload |
| `status` | `pending|delivering|delivered|dead_letter` |
| `attempt_count` | 重试次数 |
| `next_attempt_at` | 下次重试时间 |
| `last_error_code` | 安全错误码 |
| `created_at/delivered_at` | 审计时间 |

审核状态和 outbox 状态不得共用一个字段。

## 10. DAM 实现检查清单

### 10.1 后端

- [ ] D-01–D-08 已出现在 DAM OpenAPI。
- [ ] 浏览器 JWT 与服务 HMAC 两种认证不会互相伪造。
- [ ] HMAC 签名、current/previous key、nonce、防重放已实现。
- [ ] Actor 当前 Workspace membership/role 会被重新校验。
- [ ] ReviewTask 保存不可变 snapshot/hash，而不是回读 Creation。
- [ ] 重复送审返回同一 ReviewTask。
- [ ] 同 idempotency key 不同 body 返回 409。
- [ ] 审核终态与 outbox 在同一事务提交。
- [ ] callback 失败不会回滚审核事实。
- [ ] media/video detail 不要求 Content 保存 `storage_key` 或短期 URL。
- [ ] MediaFile script 关联不再是 `pass`，能按 submission 查询。
- [ ] FinishedVideo 不能绑定未验证、跨 Workspace 或未 approved 脚本。
- [ ] 删除/失效/标签变化会产生 outbox 事件。
- [ ] dead letter 可查询、可审计、可幂等重放。
- [ ] reconciliation 支持 `updated_after + page`。

### 10.2 前端

- [ ] DAM 审核详情只展示持久化送审快照。
- [ ] Content-origin task 明确显示来源 submission、hash 和版本。
- [ ] 审核按钮只能对 `pending_review` 生效。
- [ ] 重复点击不会产生第二次状态推进。
- [ ] 成片上传必须选择 C-04 返回的 approved script submission。
- [ ] 素材/成片列表没有内联 mock、Unsplash 或失败后模拟成功。
- [ ] 统一复用 `damApi`，没有第二套 fetch/axios client。

### 10.3 运维

- [ ] 正式 HMAC key 来自 secret store。
- [ ] current/previous key 轮换经过演练。
- [ ] DAM API、worker、migration job 分离。
- [ ] readiness 检查数据库、OSS、队列和 Content 合同探针。
- [ ] production 启动会拒绝默认 JWT、DEBUG、空 HMAC key 和不安全 CORS。
- [ ] access log 不记录 query token、预签名 URL、签名或私密 payload。
- [ ] outbox backlog、callback retry、dead letter、reconciliation drift 有指标和告警。
- [ ] PostgreSQL、对象 metadata、outbox、ReviewTask 快照完成备份恢复演练。

## 11. 双方合同测试

### 11.1 HMAC

- [ ] 双方使用同一固定测试向量得到完全相同的 signature。
- [ ] body 任一字节、path、query、timestamp、nonce 变化均导致签名失败。
- [ ] previous key 在轮换窗口内成功，过期后失败。
- [ ] 重放 nonce 被拒绝且不产生业务副作用。

### 11.2 多租户

- [ ] Workspace A 服务请求不能读取 Workspace B media/video/review。
- [ ] path Workspace 与 body/Actor Workspace 不同直接拒绝。
- [ ] Actor 权限在排队后被撤销，实际执行仍被拒绝。
- [ ] 404/403 不泄露目标是否存在。

### 11.3 审批

- [ ] 创建一次、重试多次，只存在一个 ReviewTask。
- [ ] Creation 后续编辑不改变 DAM 审核内容。
- [ ] snapshot hash 不符拒绝创建。
- [ ] approved/rejected 回调只推进匹配 job/hash。
- [ ] 重复、乱序、伪造 callback 不反转终态。
- [ ] Content 不可用时 DAM outbox 保留并最终补发。

### 11.4 素材

- [ ] 相同 MediaFile 重复引用只创建一个 Content Asset。
- [ ] Content 不保存预签名 URL。
- [ ] DAM 标签变化只更新来源快照，不覆盖 Content 用户标签。
- [ ] 删除事件使活动引用不可用。
- [ ] 已审批/已发送历史只标记 `source_deleted`，不改写事实。
- [ ] 漏失事件可由 reconciliation 修复。

### 11.5 成片

- [ ] 未 approved、跨 Workspace、无来源脚本的成片不可绑定。
- [ ] Content 只能选择 approved + available 成片。
- [ ] 一个视频 PublishingJob 只能有一个主成片。
- [ ] 选择成片不会修改原脚本 PublishingJob，也不触发第三次审批。
- [ ] 执行前 source 失效会阻断，不会模拟成功。

## 12. 联调顺序

1. 双方先交换 OpenAPI 和 HMAC 固定测试向量。
2. DAM 完成 D-01/D-02，Content 完成 C-01，跑审批纯 API 合同测试。
3. DAM 完成 outbox，验证 Content 停机、恢复、重复回调和 dead letter。
4. DAM 完成 D-03–D-05 和 lifecycle events，跑素材软引用。
5. DAM 完成 C-03/C-04 调用、D-06–D-08，跑成片链。
6. 双方使用两个真实 Workspace 做越权与删除/失效测试。
7. 真实 PostgreSQL、OSS、API、worker、frontend 容器联调。
8. 浏览器真实 cookie/JWT 验收。
9. canary 环境切换 `real`，观察队列、回调、对账和错误率。
10. 全量稳定后删除 compatibility bypass，不保留失败自动通过路径。

## 13. DAM 交付物

DAM 团队交付时必须提供：

- DAM OpenAPI JSON。
- HMAC 固定测试向量和自动化测试。
- 数据库迁移及回滚/向后兼容说明。
- D-01–D-08 API 测试报告。
- outbox、dead letter、reconciliation 测试报告。
- 两 Workspace 越权报告。
- 前端 typecheck/build 和无 mock 扫描结果。
- 真实 PostgreSQL + OSS 容器启动证据。
- 备份恢复演练记录。
- 联调环境 base URL、`X-Service-Id`、`X-Key-Id`，密钥本身只通过 secret store 交付。

只提供页面截图、Swagger 页面或单次成功响应，不视为完成合同交付。

## 14. 2026-09-13 已知技术债合同补充

本节与 `implement-dam-side-content-integration` 的 current debt delta 同义，并优先于历史完成口径。写命令必须声明唯一 signed Actor 传递方式；媒体关联 PATCH 使用现有 body Actor dependency。DAM Script 创建、修改、删除必须复用现有 RequestReceipt safe replay。存储 client/presign/provider transient failure 返回完整、可重试的 503 envelope。AI tagging 与 folder download 复用现有 PostgreSQL 任务表补租约、短事务和过期恢复；不得引入 Redis、新队列或第二任务状态。

Content persisted role 与当前 Workspace membership 是唯一运行时授权事实；配置邮箱不在请求路径自动提升 super_admin。浏览器登录不内置验收凭据，Settings 只对 super_admin 渲染 Provider/API Key 操作。DAM 页面区分错误与空态，成片确认后回读服务端列表，文件夹复用 prefix 层级，商品/Brand Kit 部分失败显式可见。日志使用现有脱敏 helper，不暴露 storage key。

验收按文档、代码、测试、真实 Compose/PostgreSQL/MinIO/HttpOnly Cookie/Chromium 顺序执行。当前 Golden Seed 共享库数量不满足模型时保持阻塞。发布门禁 10.9/10.10 保持原状态。禁止新增 client、状态库、审批/幂等/投递账本、provider 领域耦合、模拟成功或普通文件 hash 门禁。

## 2026-09-13 implementation closure note

已完成路线 B 代码接线与本地验证：DAM 视觉任务仅经 Content HMAC `visual-tags` 执行，复用 `asset_tagging/vision_llm`、LLMConfig、场景、Workspace 授权和视觉 adapter；DAM 不含视觉密钥/provider/model 默认。UploadTask/FolderDownloadTask 使用 migration 012 租约，AI/folder 外部 I/O 与短事务分离，MediaTag source 为 `vision_llm`。媒体关联 PATCH 使用 body Actor；Script CRUD 保存 RequestReceipt 安全响应；storage provider transient error 为 503 retryable；异常 envelope 含 request/correlation/contract metadata；reconcile 日志脱敏。登录页空字段，设置页仅 super_admin 请求全局凭据，素材/成片错误态与上传回读、Brand Kit 部分失败、文件夹 prefix 层级和 frontend non-root 已接线。

验证：DAM 全量 58 passed/2 skipped；Content DAM 合同 5 passed；frontend typecheck 与 DAM/Content 静态集合通过；OpenSpec strict 与 compileall 通过。真实 Compose 当前仍为旧容器（MinIO 9001 运行映射尚未复读，DAM/Content 镜像未重建）；Golden Seed clean reset、migration 012 upgrade/repeat/downgrade、真实 MinIO/HttpOnly Cookie/Chromium 需部署窗口复跑，故 13.10.13/13.10.15 保持未完成。发布门禁 10.9/10.10 继续延期。
