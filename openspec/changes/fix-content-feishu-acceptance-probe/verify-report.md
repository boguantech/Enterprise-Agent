# Verify 审计报告：fix-content-feishu-acceptance-probe

日期：2026-07-18  
Schema：`spec-driven`  
Change 状态：实现任务 13/13 完成；未执行 archive。

## 结论

本 change 的 4 项需求均有实现、回归测试、源码挂载容器和真实 Feishu acceptance probe 证据。`ISSUE-07/SET-07` 的环境阻塞已解除；HTTP 200 只证明 webhook 接收探针成功，不被解释为平台草稿、平台发送或指标完成。

## Completeness（完整性）

| 检查项 | 结果 | 证据 |
|---|---|---|
| OpenSpec artifacts | 通过 | `proposal.md`、`design.md`、`specs/content-feishu-acceptance-probe/spec.md`、`tasks.md`、本报告均存在。 |
| Tasks | 通过 | `tasks.md` 13/13；`openspec status` 与 `openspec instructions apply --json` 返回 `complete=13`、`remaining=0`、`state=all_done`。 |
| Issue/matrix traceability | 通过 | `ISSUE-07 → SET-07`，并记录 `ISSUE-01/08` 的安全投影边界；矩阵和 playbook 保留其它域失败/阻塞。 |
| Evidence | 通过 | `output/playwright/feishu-acceptance-probe-evidence.json` 只含 host、状态、固定 fixture ID、计数和环境来源，不含 webhook URL、secret、cookie 或 raw body。 |

## Correctness（正确性）

| Requirement | 实现证据 | 测试/真实证据 |
|---|---|---|
| Feishu bot endpoints are protected at rest | `app/application/channel_secrets.py`、`PublishingService.create_channel/update_channel`、`FeishuBotAdapter` | SQLite 回归覆盖 `enc:v1:`、legacy read、malformed ciphertext、发送不越界；更新 adapter 类型时 endpoint 也加密。真实 seed status 为 `endpoint_encrypted=true`。 |
| Acceptance Feishu seed is idempotent and isolated | `scripts/seed_acceptance_feishu_probe.py` 固定 UUID/名称/actor workspace，重复名称冲突即拒绝，cleanup 只删自有固定行 | 真实序列 `status → seed → status → seed → status` 始终 1 行；`cleanup → status` 为 0 行；无 PublishingJob/TaskRun/remote ID。 |
| Real probe uses the existing Feishu path | seed `probe` 先调用 `PublishingService.check_channel_health`，再调用 `get_publish_adapter("feishu_bot")`；标题/正文带 `acceptance-` | 用户授权的真实群机器人请求 HTTP `200`、body 无错误、`probe_success=true`；未执行远端消息删除。服务层回归仍覆盖 body error、非 2xx 和网络失败。 |
| Runtime environment provenance is explicit | `docker/content/docker-compose.yml` 参数化 `ORANSIM_SOURCE_DIR`，API 使用当前 worktree `app/` 与 `scripts/` 只读挂载；文档分开记录 Oransim 源码与挂载 | 真实 Oransim：`C:\Users\24965\Desktop\oransim`；API/frontend/Nginx 当前 worktree source mount；Oransim 容器无源码挂载；API `/health=200`、Nginx `/login=200`。未宣称全量 `--build`。 |

## Coherence（相干性）

| 检查项 | 结果 |
|---|---|
| Existing path reuse | 通过：复用当前 `feishu_bot` health check、`FeishuBotAdapter`、`contentApi`/既有 `/api/v1/*`；无新的生产 endpoint、请求层或 ORM 边界。 |
| Security boundary | 通过：URL 只来自本机 env，数据库保存 Fernet `enc:v1:`，ordinary DTO/status 不返回 URL、Workspace 原始标识或 secret；错误只返回稳定业务文案。 |
| Acceptance isolation | 通过：固定 UUID、`acceptance-` 命名空间、actor workspace 校验、同名冲突拒绝、job/TaskRun 引用时拒绝 cleanup。 |
| Product boundary | 通过：不恢复 Feishu approval 表单、消息删除、平台自动发送、remote ID 或指标任务。 |

## 测试记账

- 默认本机 `postgresql://ship@127.0.0.1:5432/ship` 收集异步测试时因同步 `psycopg2` 失败；已明确记录为默认环境阻塞。
- 显式 `sqlite+aiosqlite:///:memory:` Feishu/设置/fixture/surface 窄测：`33 passed, 2 skipped`。
- 后端全量显式 SQLite：`238 passed, 2 skipped`。
- 前端全量静态：`140/140`；TypeScript：`pnpm exec tsc --noEmit` 通过；目标 settings lint 通过。
- OpenAPI live-vs-doc：215/215 paths，目标安全 schema 字段一致。
- `openspec validate fix-content-feishu-acceptance-probe --strict`：通过；`git diff --check`：通过。

## Environment / external-effect audit

1. `docker compose restart api frontend nginx` 完成；因 API seed 脚本此前不在旧镜像，补充了当前 worktree `apps/api/content/scripts:/app/scripts:ro` 挂载，并以 `docker compose up -d --no-deps api` 应用配置，不重建 Oransim或数据库卷。
2. 真实探针发送一条 `acceptance-` 消息；HTTP 200 且 Feishu body 无错误。按明确授权不执行远端群消息删除。
3. 真实本地 channel 行已经 cleanup，最终状态 `channel_rows=0`、`endpoint_configured=false`、`workspace_configured=false`、`publishing_job_rows=0`、`task_run_rows=0`。
4. 全局 ESLint 的 9 个 DAM `no-explicit-any` 错误属于非本 change 跨域基线，不伪装成 Feishu 通过，也不修改 DAM 代码。

## Final assessment

Completeness、Correctness、Coherence 三维无 CRITICAL issue；Feishu change 已满足 archive 前置条件，但本轮不自动 archive、不 commit。其它域的 DAM、Provider、真实平台账号和浏览器历史阻塞保持原状态。
