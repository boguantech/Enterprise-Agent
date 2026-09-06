# 2026-08-31 主审计复验

本记录只保存可复验的非敏感事实，不保存密码、API key、Cookie、prompt 或原始 provider 响应。

## 公共门禁

- `node --test frontend/tests/*.test.mjs`: 196 passed, 0 failed, 0 skipped。
- `pnpm --dir frontend typecheck`: passed。
- `pnpm --dir frontend build`: passed；`/login`、`/content`、`/settings`、`/content/reports`、`/content/publish` 已生成。
- 定向后端：Metrics/Prediction/Settings/Assistant 99 passed。
- 迁移：fresh disposable PostgreSQL `alembic upgrade head` 后 `tests/test_dam_postgres_migration.py` 3 passed；数据库随后删除。
- live/static OpenAPI：226 paths、305 schemas；`info`、`paths`、`components` canonical recursive diff 0。
- `git diff --check`: exit 0；仅 LF/CRLF 提示。

## Cookie 浏览器

- `golden-seed-multitenant-acceptance.spec.ts`: Chromium 5 passed。
- 覆盖 source/clone Workspace 的 workspace_admin、content_user 与 super_admin；Provider 控制面拒绝和安全投影断言通过。
- `canonical-real-rerun-20260824.spec.ts`: Chromium 1 passed。

## Provider

- Golden Workspace 与多租户复验 Workspace 各执行一次既有 Strategy Simulation prediction review。
- 两条真实响应均为 `lightgbm_persona_accuracy`、`persona_source=llm`、`provider=openai`，各含 8 条 Soul provenance，`parse_error_count=0`，校准因子保持 `[0.8,1.2]`，并持久化 immutable prediction snapshot。
- 本轮临时 Creation/Review/PublishingJob/Channel 已用现有 API 删除；Workspace prediction override 已删除，恢复 `global_default/lightgbm_fast`。

## 未闭环事实

- Metrics 8/11：旧 24 小时入口已 fail-closed；当前没有可由真实已验证平台账号产生的 `user_confirmed_sent`/平台 `completed` 外部事实，因此 Metrics PATCH→ledger→report/diagnostic→DB 复读仍 blocked。
- Assistant 17：当前数据库与备份没有可授权复演的 12+1 历史来源，cleanup/contract 只能保持 blocked，不构造伪历史。
