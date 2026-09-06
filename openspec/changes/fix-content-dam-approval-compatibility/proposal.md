## Why

DAM 审批域尚未落地时，内容工坊仍需把已确认内容推进到可创建平台草稿的状态。当前实现通过隐藏的 `internal_self_review` 发布通道伪装审核送达，既污染 `publishing_channels`，也与未来 DAM `review_tasks` 契约和“禁止静默回退”要求冲突。

## What Changes

- **BREAKING** 删除 `internal_self_review` 系统自审通道及其自动创建、投递和前端测试口径。
- 将 `publishing_jobs.review_channel_id` 调整为可空，使 DAM 兼容期不再需要伪造通知通道。
- DAM 未落地的兼容期不调用 DAM：内容工坊提交后在同一事务内明确写入“已审核待发送”，不经过异步通知、失败回退或模拟外部成功。
- 保留未来 DAM 接口 DTO 和状态映射：启用真实 DAM 集成后，必须走 `pending_review -> approved/rejected`，调用失败不得自动转通过。
- 提供一次性后台清理，彻底删除历史 `internal_self_review` 渠道及其关联审核 job；不删除 creation、workspace 或平台账号。
- 发布中心继续只允许审核通过的非脚本内容创建真实平台草稿；小红书草稿仍受真实账号验证、运行时和证据门禁约束。

## Capabilities

### New Capabilities

- `content-dam-approval-compatibility`: DAM 未落地期间的显式审核状态过渡、未来 DAM 契约边界和旧系统自审数据清理。

### Modified Capabilities

None.

## Impact

- 后端：review-list API、publishing service/model/schema、Alembic migration、历史数据清理脚本和相关测试。
- 前端：内容工坊提交后的状态/文案与 API 类型；继续复用 `publishApi`，不新增请求层。
- 文档：Content handover、API 契约、平台能力矩阵和当前平台账号草稿 change。
- DAM：只做接口兼容，不实现或调用尚未落地的 DAM 域，不新增静默回退。

## Verification Status (2026-07-18)

**Blocked — DAM domain code is not available in this worktree.** The compatibility implementation and its documentation remain valid, but tasks 5.1–5.3 are deliberately not marked complete in this turn. We will not claim real DAM callback verification, rebuild success, browser success, or platform-account success without the external DAM implementation and the required real account. A future DAM-enabled change must verify `pending_review -> approved/rejected`, failure-without-fallback, and executor gating as a separate scope.
