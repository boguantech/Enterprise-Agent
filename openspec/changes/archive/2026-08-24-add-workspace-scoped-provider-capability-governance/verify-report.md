# Verify Report

变更：`add-workspace-scoped-provider-capability-governance`

## implemented

- 文档统一为“全局 Provider 共享池 + 显式 Provider–Workspace 授权关系”；仅全局管理员维护 Provider、模型和授权。
- Content 复用既有 scene/preset、resolver、adapter、Settings、`contentApi`、SWR 和 `channel_secrets` Fernet 封装；不新增 Content 审批中心、价格/成本结算或 Workspace model-setting 子系统。
- Provider 调用统一执行 Workspace 授权、Provider active、能力 scope、模型兼容性和密钥可解密校验；失败不自动切换、不模拟成功。
- `UsageEvent` 仅记录调用观测及外部 `usage_ref`，不承载价格和成本账本。
- `right_codes_image` 已登记进既有 Provider Catalog；Golden Seed ETL 复用既有 ORM、Fernet、授权、场景配置和图片 preset，不引入新 Provider 子系统。
- Golden Seed 使用 Docker 本地私有卷保存 Provider 源材料、完整数据 dump 与替换前备份；版本化文件不保存任何明文凭据。

## tested

- `python -m compileall -q app alembic/versions`：通过。
- Golden Seed / Provider 治理专项测试：Golden Seed 5 passed；Provider 治理 4 passed。
- 预测设置治理回归：24 passed。
- DAM Content 合约专项：5 passed；适配器专项：12 passed。
- 合并专项回归：45 passed；静态 OpenAPI 与运行时路由一致。
- `pnpm -C frontend typecheck`：通过。
- 真实浏览器 `golden-seed-multitenant-acceptance.spec.ts`：5 passed；覆盖两个 Workspace 的 `workspace_admin|content_user` 与全局管理员 HttpOnly Cookie、Workspace 隔离、安全投影和控制面拒绝。
- 真实浏览器 `ai-provider-surface-acceptance.spec.ts`：1 passed；素材视觉调用、场景持久化、Assistant 原生工具调用、失败分支和清理均通过。
- 真实浏览器发布回放：`content-partial-capability-acceptance.spec.ts` 的 review-list 提交确认用例 passed，确认后进入发布任务链路。
- 真实授权撤销回放：源 Workspace 图片能力 `enabled=false`，克隆 Workspace 保持 `enabled=true`，恢复授权成功；未读取密钥值。
- `openspec validate add-workspace-scoped-provider-capability-governance --strict`：通过。

## verified

本轮复核基于最新 `design.md`、4 份 delta spec、`tasks.md` 和现有 Golden Seed 容器数据；未执行 Compose 重建、启动、停止或重启。

- `openspec validate add-workspace-scoped-provider-capability-governance --strict` 与 Compose 静态配置均通过。
- Golden Seed 刷新前已将原数据库备份到 `golden_seed_backup` 私有卷，并在临时 PostgreSQL 数据库恢复验证，原始计数为 4 Workspace/9 用户。
- Golden Seed 刷新后实际为 2 Workspace/5 用户；源/副本业务计数一致：offers=4、creations=8、brandkits=1、strategy_units=4、simulation_reviews=6、publishing_jobs=3、platform_accounts=4；历史业务 TaskRun=0。
- API 重启后 `golden_seed.py verify` 返回 ready；系统调度 TaskRun 单独计数，不计入历史业务数据。Provider ready 状态通过，未输出密钥。
- Golden Seed 私有 Provider 卷存在且文件权限为 0400；版本化文件不含明文凭据。
- 数据库回读：`llm_configs.api_key` 与 `media_provider_configs.credentials` 均为 `enc:v1:` 封装；明文形态计数为 0。安全 DTO、浏览器和证据未出现 `api_key/access_token/secret_value`。
- 当前完整 Compose 已恢复：API、PostgreSQL、Oransim、Content worker、PI runtime、worker noVNC、nginx 均为运行/健康状态；现有前端容器通过 nginx 提供真实点击验收。
- Golden Seed 真实点击验收通过，浏览器使用 HttpOnly Cookie，不依赖 localStorage token；“用户确认 → 待发布/发布任务”链路通过。
- 验收矩阵已补充 `PROVIDER-RBAC-01`、`PROVIDER-AUTH-02`、`PROVIDER-REAL-03`、`CONTENT-CONFIRM-04` 四条 Content-owned 业务链路，并明确不外推 DAM G3-G5 联合完成。
- 本轮现有容器真实浏览器回放：Golden Seed 双 Workspace 五角色 `5 passed`；Review List 用户确认→发布任务 `1 passed`。首次发布用例仅因登录限流未进入页面，等待限流窗口后重跑通过。

## blocked

- 当前无新增阻塞。现有前端容器为既有无 Compose label 的运行实例，未删除或重建，以保持真实前端工作树挂载；本轮未改变容器环境。
- 本变更已完成 apply 阶段全部 28 项任务；验证通过，等待按 OpenSpec 流程同步 delta spec 并归档。
