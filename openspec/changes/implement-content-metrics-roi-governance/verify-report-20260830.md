# Metrics 审计问题 8/11 当前证据

- 问题 8 `METRICS-POLL-08`：implemented/tested 已成立。`submit_external_publish_poll_task`、`restart_external_publish_poll_task` 与 metrics pull 入口使用既有 fail-closed guard；24 小时自动拉取负向合同通过，未新增 TaskRun。verified 保持 blocked，原因是当前 Compose 尚缺合法 immutable prediction snapshot 绑定的手工 Metrics 写入→ledger→report/diagnostic→PostgreSQL 复读链。
- 问题 11 `METRICS-INTERACTIONS-11`：implemented/tested 已成立。Instagram `total_interactions` 只作为 ingest alias 并归一化为 `instagram_action_total`；旧字段 422、catalog/ROI/migration 合同和 live/static OpenAPI 对象 diff=0。verified 保持 blocked，原因同上，尚无当前 Compose 合法 snapshot 的真实写入/报告复读证据。

当前执行证据：`python -m pytest -q tests/test_manual_feedback_loop.py tests/test_metrics_roi_governance.py tests/test_platform_metrics_catalog.py` 为 76 passed；`pnpm --dir frontend typecheck`、`pnpm --dir frontend build` 与 `node --test frontend/tests/*.test.mjs` 分别通过；PostgreSQL migration 在 asyncpg 下通过。未恢复 24 小时自动拉取，也未把 provider raw alias 暴露到 DTO、storage、report、ROI 或前端。
