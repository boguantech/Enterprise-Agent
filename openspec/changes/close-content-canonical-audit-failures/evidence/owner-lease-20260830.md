# 主审计 owner/lease 记录（2026-08-30）

Frozen revision: `11b1634eb545aa36eca30a71076eabe5a002dfd5`。

| 路径/责任 | owner | 本轮 lease | 规则 |
|---|---|---|---|
| `openspec/changes/close-content-canonical-audit-failures/**` | 主审计 | 独占 | 仅追加本轮 evidence；不回退其他 owner 改动 |
| `docs/Content/00-AGENT-HANDOVER.md` | Content handover owner | 未取得 | 本轮不编辑，避免与并行 owner 冲突 |
| `docs/playbook/browser-click-acceptance.md` | 全局验收 owner | 未取得 | 本轮不编辑；认证回放缺失时不刷新历史“通过” |
| `docs/Content/api-contracts/openapi-schema.json` | OpenAPI owner | 未取得 | 当前 live/static 已递归 diff=0，本轮不改 |
| `frontend/src/lib/request/**` | Wave 4 frontend owner | 未取得 | 仅复核，不创建第二 client/fallback |
| Assistant/Memory/MCP implementation | Assistant owner | delegated | 主审计只采信其 change-local receipt，独立重跑门禁 |
| Metrics/Provider/LightGBM implementation | respective domain owners | delegated | 主审计不改业务语义；真实 provider 缺失保持 blocked |

共享文件未取得唯一 lease 前不做写入。所有结论写入本 change-local evidence；
若需更新 handover/matrix/playbook，应先由对应 owner 明确交接 lease，再在同一
frozen revision 重跑受影响业务链。
