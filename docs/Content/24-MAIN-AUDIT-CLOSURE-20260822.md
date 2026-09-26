# Content 主审计收口口径（2026-08-22）

## 2026-08-23 Provider/审批职责决策覆盖

本节为当前最新业务决策，覆盖本文此前将 Provider binding、审批、配额和成本作为 Content 主责的表述。

- Provider 采用过渡混合模式：Content 短期复用现有本地 resolver/adapter；外部 AI 能力服务合同冻结后迁出 Provider、密钥、配额、价格和成本主事实。
- Content 只实现最小 Provider–Workspace 授权投影、场景/profile 引用、安全可用状态、调用结果和外部 usage_ref；不建设 Provider 控制面、审批中心或第二账本。
- Provider 授权由全局管理员维护；一个 Key 可授权多个 Workspace，也可为 Workspace 配置独立 Key。Workspace 管理员和 content_user 不可维护技术配置。
- Provider 密钥立即迁入既有 现有 channel_secrets Fernet 封装/部署密钥边界。任何数据库、DTO、日志、浏览器、TaskRun、截图或证据中的明文密钥均为 blocker。
- 当前 Content 不做人工内容审批；用户确认后进入待发布。DAM/工作流系统未来负责人员、规则、队列和审批审计，Content 只验收送审/回调/状态投影接口。
- Provider change 不得修改 content-dam-integration-adapter capability；DAM 缺失仍只阻塞其真实协作能力，不阻塞 Content 本地内容链。

## 1. 结论状态

所有未归档 change、requirement、scenario 和 task 使用四态，不使用二元“完成/未完成”：

- `implemented`：存在唯一生产实现，未发现重复 client、DTO、账本、状态机、组件或成功 fallback。
- `tested`：定向测试、迁移测试、前端静态合同、typecheck/build 在当前代码快照通过。
- `verified`：strict、live/static OpenAPI、真实 PostgreSQL/容器、Cookie/RBAC、真实 provider/binding、浏览器业务链证据在当前代码快照成立。
- `blocked`：缺少外部依赖、真实身份/数据、环境或前置验收；明确记录 blocker、解除条件和未勾选 task。

只有同一 task 的 requirement、代码、测试、契约和必要真实证据均成立，才允许 `[x]`。任一层缺失时回退为 `[ ]`，并写明已成立的四态子集。历史“通过”不构成当前签署；acceptance matrix 或 playbook 修改后必须重跑对应业务链。

## 2. 当前范围

### 2.1 本轮必须收口

- production build、全部前端静态合同。
- live/static OpenAPI 对象级一致；不忽略 live 暴露的 path、method、schema、security 或 response 差异。
- PostgreSQL `expand -> backfill -> contract` 实跑，不允许以 skip 代替通过；不得改写历史 `approved`、`sent` 事实。
- fresh Compose、真实 Content Cookie、两个 Workspace、`super_admin|workspace_admin|content_user` 三种 Content 角色及未认证请求的允许/拒绝/跨 Workspace 零副作用证据。
- Oransim 真实 provider、凭证和 binding；失败路径 fail-closed，不创建平行 client/store/fallback。
- Assistant 13 条旧数据的精确清理复核、contract migration、scoped MCP token、确认/取消/失败终态。
- Metrics 唯一 catalog/账本、旧 interactions 清理、selected snapshot、direct ROI、14 天去重。
- LightGBM 两 profile、Persona provenance、snapshot、migration 和真实响应。
- 两个 UI change 补齐 delta spec 后 strict validate。

### 2.2 本轮明确排除

- 外部真实草稿和真实发送。
- DAM 外部审批、素材引用、成片回流。
- 已登记为人为阻断的外部协同设置。

混合 change 的本地 requirement 可形成 `implemented/tested/verified`；外部或 DAM requirement 保持 `[ ] / blocked`，整个 change 不得标记 `archive-ready`。

## 3. 唯一事实与禁止项

- Content 后端复用 `apps/api/content/app/`；不得重写、迁表或复制业务主干。
- 前端请求复用 `contentApi` 或 `frontend/src/lib/api/*`；不得创建页面级 client、DTO、store 或成功 fallback。
- Content 认证以 HttpOnly Cookie 为唯一真实验收路径；`localStorage content_token` 不得作为 Content 请求回退或验收证据。DAM 过渡令牌不等于 Content Cookie。
- DTO、OpenAPI、前端类型和运行时 payload 必须对象级一致，包括 nullable、enum、默认值、字段缺省与错误对象。
- `Guest` 产品角色、旧 settings 内部能力、24 小时自动拉取、旧 profile、旧 interactions 必须从运行路径和可达 UI 退役。只用于拒绝旧输入的兼容 guard 必须有负向测试且不能恢复能力。
- 静态 OpenAPI 的最终生成和提交由主审计独占；域线程只报告 live delta。
- `docs/Content/00-AGENT-HANDOVER.md`、`docs/Content/api-contracts/openapi-schema.json`、`docs/playbook/browser-click-acceptance.md` 和全局 acceptance matrix 由主审计独占。域线程只写 change-local `verify-report-20260822.md` 或消息回执。

## 4. 文件 owner / lease

| owner | 独占范围 | 禁止越界 |
|---|---|---|
| 主审计 | 本文、handover、静态 OpenAPI、全局 matrix/playbook、最终 tasks 回退/勾选、机械集成 | 不扩建域业务能力 |
| Assistant | Node PI、Assistant/Memory/MCP 专属模块、Assistant migrations/tests/change | 等待共享 settings 文件 lease；不改 Metrics/Prediction/DAM |
| Metrics | metrics catalog、report/ROI 专属逻辑与测试/change | 不改 Prediction、Provider、共享前端 settings |
| Provider | Oransim provider/binding 专属逻辑与测试/change | 不创建 client/store/fallback；共享 settings 文件先行 lease |
| LightGBM | prediction service/schema/snapshot migrations/tests/change | 不改 Settings UI、Metrics 业务语义 |
| Wave 1 | auth/RBAC/Guest、Content Cookie request core、安全 migrations/tests/change | 不改 Metrics 业务语义、Settings 页面 |
| Wave 4 | Settings/Reports/Publish 的 `lib/api`、SWR、页面和前端合同 | 不改 request core、后端状态机/DTO |
| Content-DAM | Content-owned adapter/API/schema/migration/tests/change | DAM 后端只读；数据库 binding projection、provider/IAM、运行时 secret 或联合流量缺失才按对应 Gate blocked，输入 manifest 文件或外部摘要不构成 blocker |
| 全路由验收 | fresh 容器、三浏览器、Cookie、matrix/playbook 回放 | 不自行修业务；缺陷路由给 owner |
| UI 对齐 | 两个 UI delta spec、非 Wave 4 页面/共享组件/样式及 UI tests | 不改状态机、DTO、request core、Wave 4 页面 |

同一物理文件同一时刻只有一个 owner。`setting_service.py`、`schemas/setting.py`、`api/setting.py` 依次由 Provider → Assistant → Wave 1 获取 lease；未收到主审计 release 不修改。Wave 4 与 UI 对齐出现页面重叠时，Wave 4 保留 Settings/Reports/Publish，UI 对齐提交 change-local spec 和不重叠 UI patch。

## 5. 每个 change 的公共门禁

```powershell
openspec status --change "<CHANGE_NAME>" --json
openspec validate <CHANGE_NAME> --strict
git diff --check
```

后端与迁移：

```powershell
Set-Location apps/api/content
python -m pytest -q <定向测试文件>
python -m pytest -q
alembic heads
alembic current
alembic upgrade head
Set-Location ../../..
```

前端：

```powershell
pnpm --dir frontend typecheck
pnpm --dir frontend build
node --test frontend/tests/*.test.mjs
```

OpenAPI 必须从 fresh API 容器导出 live JSON，并与 `docs/Content/api-contracts/openapi-schema.json` 做递归对象 diff；只比较 path 数量不合格。输出差异 JSON Pointer、live/static 值和 owner。

PostgreSQL 必须使用 disposable 数据库或经确认的目标 Compose 数据库，记录升级前 revision、逐 migration revision、backfill 行数、升级后 revision和不变量查询。测试因缺 `CONTENT_DAM_POSTGRES_URL` 等环境变量 skip 时只能记 `blocked`。

## 6. 域线程定向验收

### Assistant — `refactor-assistant-pi-runtime-memory`

```powershell
openspec status --change "refactor-assistant-pi-runtime-memory" --json
openspec validate refactor-assistant-pi-runtime-memory --strict
Set-Location apps/api/content
python -m pytest -q tests/test_content_acceptance_fixture.py tests/test_content_acceptance_surfaces.py
Set-Location pi-runtime
pnpm test
pnpm typecheck
pnpm build
```

补充精确 SQL/CLI 证据：清理前后 `assistant_memories=12`、旧 `memory_entries=1`，仅删除已授权的 13 条目标记录；scoped MCP token 重签；confirm/cancel/provider-failure 的一次执行、零执行和终态持久化。若专属 Python 测试文件不存在，先补测试，历史报告不得替代。

### Metrics — `implement-content-metrics-roi-governance`

```powershell
openspec status --change "implement-content-metrics-roi-governance" --json
openspec validate implement-content-metrics-roi-governance --strict
Set-Location apps/api/content
python -m pytest -q tests/test_platform_metrics_catalog.py tests/test_strategy_simulation_roi_v2.py tests/test_manual_feedback_loop.py
```

必须证明唯一 catalog/账本、旧 interactions 无运行读写、selected snapshot 不漂移、direct ROI 对象一致、14 天同 Workspace/平台/内容去重；PostgreSQL migration 不 skip。

### Provider — `refine-oransim-provider-settings`

```powershell
openspec status --change "refine-oransim-provider-settings" --json
openspec validate refine-oransim-provider-settings --strict
Set-Location apps/api/content
python -m pytest -q tests/test_prediction_settings_governance.py tests/test_prediction_lightgbm_persona_routes.py
```

必须证明 provider 引用、凭证、Workspace binding、真实 provider 响应和错误 fail-closed。不得新增 client/store/fallback；密钥不得进入日志或证据。

### LightGBM — `implement-content-lightgbm-persona-routes`

```powershell
openspec status --change "implement-content-lightgbm-persona-routes" --json
openspec validate implement-content-lightgbm-persona-routes --strict
Set-Location apps/api/content
python -m pytest -q tests/test_prediction_lightgbm_persona_routes.py tests/test_prediction_settings_governance.py
```

必须覆盖两个 profile、Persona provenance、输入/模型 snapshot、migration 和真实响应；外部 30 天门禁保持 `[ ] / blocked`，Settings UI 交 Wave 4。

### Wave 1 — `fix-content-settings-security-replay-gaps`

```powershell
openspec status --change "fix-content-settings-security-replay-gaps" --json
openspec validate fix-content-settings-security-replay-gaps --strict
Set-Location apps/api/content
python -m pytest -q tests/test_content_acceptance_fixture.py tests/test_content_acceptance_surfaces.py
Set-Location ../../..
node --test frontend/tests/workspace-contract-static.test.mjs frontend/tests/content-real-wiring-static.test.mjs
```

必须清理 Guest/旧设置内部能力，Content 请求 Cookie-only；两个 Workspace、三种 Content 角色及未认证请求覆盖允许、拒绝、跨 Workspace 和零副作用。只保留有负向测试的旧输入拒绝 guard。

### Wave 4 — 前端接线

```powershell
node --test frontend/tests/settings-wiring-static.test.mjs frontend/tests/settings-oransim-runtime-routing-static.test.mjs frontend/tests/content-metrics-wave4-static.test.mjs frontend/tests/publish-manual-metrics-behavior.test.mjs
pnpm --dir frontend typecheck
pnpm --dir frontend build
```

必须复用 `contentApi`/SWR/共享类型与 helper，覆盖拒绝态和设置页 UI；不得创建页面级 client/DTO/fallback，不修改 request core。

### Content-DAM — `implement-content-side-dam-integration`

```powershell
openspec status --change "implement-content-side-dam-integration" --json
openspec validate implement-content-side-dam-integration --strict
Set-Location apps/api/content
python -m pytest -q tests/test_dam_content_contract_fixture.py tests/test_dam_contract_adapter.py tests/test_dam_data_foundation.py tests/test_dam_identity_bindings.py tests/test_dam_media_integration.py tests/test_dam_review_integration.py tests/test_dam_finished_video_integration.py tests/test_dam_postgres_migration.py
```

Content-owned 合同、迁移和观测可收口；DAM 后端保持只读。缺数据库 binding projection、provider/IAM、运行时 secret 或三种 Content 角色时对应任务保持 `[ ] / blocked`，change 不得 archive-ready；缺少输入 manifest 文件或外部摘要不作为阻塞条件。

### UI 对齐

```powershell
openspec status --change "refine-content-workbench-ui-parity-round-2" --json
openspec validate refine-content-workbench-ui-parity-round-2 --strict
openspec status --change "refine-content-legacy-ui-parity" --json
openspec validate refine-content-legacy-ui-parity --strict
node --test frontend/tests/content-ui-parity-round-2-static.test.mjs frontend/tests/content-legacy-ui-parity-static.test.mjs
pnpm --dir frontend typecheck
pnpm --dir frontend build
```

先补两个 change 的 delta spec，再做视觉/信息层级/窄屏/可达性。复用既有组件/API，不碰状态机、DTO 和 Wave 4 页面。

### 全路由真实回放

在域代码 freeze 后重建 fresh Compose，确认镜像来自当前 worktree。以真实 Cookie 依次回放两个 Workspace、三种 Content 角色及未认证请求和三浏览器；按“检查项 / 角色 / 结果 / 备注”写入 playbook。修改 matrix/playbook 后重跑受影响链。发现产品缺陷只提交 owner、复现、期望/实际和证据，不扩建业务能力。

## 7. 回执格式

每个线程必须返回：change 名、commit/diff 摘要、requirement/scenario → 代码 → 测试 → 真实证据映射、四态、未勾选 task、blocker ID/解除条件、命令/退出码、修改文件清单、重复能力扫描结果。只有主审计复核后才能修改最终 `[x]`、合并和归档状态。
