# 双平台事实核验审计记录

审计原则：`tasks.md` checkbox 仅是索引；任务只有在实现文件、测试文件和（需要真实环境时）平台证据同时存在时才算完成。任何一项缺失，结论均为“不适合归档”。本记录不授权创建草稿或代替用户发送。

## 43 项任务事实状态

| 任务 | 事实状态 | 证据/缺口 |
|---|---|---|
| 1.1–1.3 | 已有文档证据 | Content handover、API contract、browser playbook |
| 2.1 | 已有容器/社区调查证据 | OpenCLI adapter inventory；新鲜 Browser Bridge 读操作仍需恢复后重验 |
| 2.2–2.5 | 实现与测试存在 | `publishing_executor_service.py` list/detail/evidence gates；backend phase G tests |
| 2.6–2.7 | 实现与测试存在 | confirmation TaskRun、poll chaining tests |
| 2.8 | 实现与测试存在 | `local_draft_saved`、same-Profile handoff；小红书真实收口仍待用户 |
| 2.9 | 实现与测试存在 | creation_kind/cover/save-attempted tests |
| 2.10–2.13 | 实现与定向测试存在 | ledger/DTO、one-write、poll/restart；全矩阵回归仍缺 |
| 2.14 | 未完成 | candidate URL、submitter confirmation、admin takeover 未闭环 |
| 2.15–2.16 | 实现存在，真实证据不完整 | capacity/account availability/reconciliation 需专门回归与运行证据 |
| 3.1–3.5 | 实现与测试存在 | confirmed remote ID、nested clicks/null/ROI contract |
| 3.6 | 实现存在，去重回归不足 | 24h scheduling 已接入；自动/手工重叠需 5.9 回归 |
| 4.1–4.4 | 实现与静态测试存在 | publish center、TaskRun polling、no-direct UI |
| 4.5–4.6 | 实现存在但公共投影需复核 | 普通 PublishJob DTO 尚未完整投影 availability/observation 字段 |
| 4.7 | 未完成 | candidate confirmation UI/authorization 未闭环 |
| 4.8 | 实现与类型检查存在 | latest SWR/TaskRun drawer；需端到端状态回归 |
| 5.1–5.4 | checkbox 与部分测试证据存在 | OpenSpec strict/git diff check 已通过；后端环境仍有 async driver 测试阻断 |
| 5.5 | 未完成 | 双平台真实串行验收未完成；Browser Bridge 当前未连接 |
| 5.6 | 未完成 | 依赖所有真实证据和 5.5 |
| 5.7–5.8 | 已有产品决策/公众号证据 | `appmsgid=100000001` 仅只读使用，list/detail 同 ID |
| 5.9 | 未完成 | one-write/capacity/permissions/DTO redaction 全矩阵未完成 |
| 5.10 | 未完成 | 小红书人工发送、真实 note ID、指标闭环未完成 |

## 串行真实验收门

1. 公众号只读 list/detail/time evidence，之后由用户手动发送。
2. 小红书只读 reconciliation。
3. 用户从同一 Profile 手动发布小红书草稿。
4. 系统只读确认真实 note ID。
5. 系统只读读取指标。

系统不得点击发送，不得调用 `direct`、`freepublish`、群发或第二次草稿写入。任一门缺失时保持“不适合归档”。

## 已确认的公众号事实证据

- `PublishingJob cda118a4-8497-4819-a54b-f054e77582a9` 的 server-side `remote_id=100000001`、状态 `draft_saved`。
- confirmation TaskRun `0e658c97-46f7-4a44-928f-814c127638d2` 的 artifact 同时保存 list 和 detail。
- list 与 detail 均为 `id=100000001`；detail 返回 `platform_confirmed=true`、`status=draft`。
- 本次证据为只读 confirmation；不得再次执行 `create-draft`。
- 当前新鲜 OpenCLI 读取因 Browser Bridge 未连接失败，不能替代既有 artifact，也不能据此声称新的浏览器验收完成。

## 2026-07-18 Superseded / Blocked 判定

本 change 不按当前产品路径归档。自动公开观察、候选归因、reconciliation、24 小时指标 TaskRun 和平台抓取由手工反馈 change supersede；现有代码、历史 TaskRun、artifact 和平台事实只读保留。`4fe90b6f-0b63-4b2b-a18b-05beb69a4a20` 因缺少 `baseline_ids` 保持 blocked；新的真实平台回放只读，不创建第二个草稿。当前需要实现的真实矩阵缺口另由以下域 change 承接：设置/安全、工作台/Studio/Provider、发布/验收 fixture。
