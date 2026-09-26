## ADDED Requirements

### Requirement: DAM 域种子经真实审批链产出成片

`dam.finished_videos` 是 DAM 域中唯一需要"上游脚本已批准"才能存在的表。种子的填充 SHALL 驱动既有上传与审核链，SHALL NOT 直接写入该表。

具体路径 SHALL 为：对一条 `status='approved'` 的 DAM 本地 script 发起 `create_upload_task(resource_type="finished_video")` → 上传真实对象到 DAM 铸出的 storage key → `confirm` → DAM 自行产出 `FinishedVideo` 与其 `ReviewTask` → 将该 `ReviewTask` 审批至终态。

依据：DAM 自行校验源脚本状态（`apps/api-dam/services/upload_task_service.py:323` 在源脚本非 `approved` 时抛 `source_script_invalid`），且行 id、storage key、`checksum`、`etag` 均由 DAM 铸出；直接写库会使这些字段缺失，读取时触发 `409 STORAGE_METADATA_UNVERIFIED`。

#### Scenario: 成片来自真实审批链

- **WHEN** 种子执行完毕
- **THEN** 每个活跃 Workspace SHALL 至少有一条 `dam.finished_videos` 记录，其 `review_status` 为终态、`checksum` 与 `etag` 非空、`script_id` 指向一条 `approved` 的脚本

#### Scenario: 不得留下待审滞留

- **WHEN** 种子执行完毕
- **THEN** 种子产出的成片 SHALL NOT 停留在 `pending_review`

#### Scenario: 源脚本未批准时不得伪造成片

- **WHEN** 目标 Workspace 内不存在 `status='approved'` 的 DAM 本地 script
- **THEN** 种子 SHALL 报告该前置缺失并跳过成片填充，SHALL NOT 绕过校验直接写库

### Requirement: DAM 种子可重复执行且不重复铸行

种子 SHALL 幂等：重复执行 SHALL NOT 产生重复行。对账 SHALL 使用 DAM 可预知的自然键，SHALL NOT 依赖 DAM 铸出的标识（行 id、storage key）——种子无法在写入前预知后者。

#### Scenario: 连续执行不改变行数

- **WHEN** 种子连续执行两次
- **THEN** 第二次执行的成片 `created` 计数 SHALL 为 `0`，且表中成片行数 SHALL 与第一次执行后相同

#### Scenario: 幂等性由验证动作锁定

- **WHEN** 执行种子验证动作
- **THEN** 该动作 SHALL 断言成片存在且无待审滞留，使幂等回退可被立即发现
