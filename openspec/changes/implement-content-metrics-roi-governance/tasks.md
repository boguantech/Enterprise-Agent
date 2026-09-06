## 1. Owner 与冻结合同

- [x] 1.1 在 Content handover 与 umbrella change 登记 `implement-content-metrics-roi-governance` 为独立 Wave 3 owner，umbrella 11.4–11.6 只引用本 change，不宣称全部实现
- [x] 1.2 冻结并 strict validate aliases、raw fields、numerator/denominator、rate metadata、currency/timezone/exchange rate、14-day attribution、unavailable、direct/estimate 和 dedup specs
- [x] 1.3 固化 Wave 2 文件禁改清单与 Wave 4 无浏览器租约边界

## 2. Catalog 与写入合同

- [x] 2.1 扩展 `platform_metrics_catalog.py` 的唯一目录 dataclasses、aliases、raw fields、首版 rate rules 和 financial/time metadata
- [x] 2.2 扩展目录 DTO/API，使用 extra-forbid typed object 并增加 catalog contract tests
- [x] 2.3 在既有 metrics PATCH 写入 raw platform fields、`content_engagement_rate` 与 `engagement_rate_context`，缺字段稳定 unavailable 且不零填充
- [x] 2.4 保持同一 `actual_metrics`/history/evidence 账本，增加稳定 snapshot ID、14-day metadata、currency/timezone/exchange rate 和 attribution 标签

## 3. 报告、诊断与旧字段删除

- [x] 3.1 收口普通报告 DTO/service，只投影 engagement rate、中文语义、unavailable reason 和明确 direct/estimate ROI 字段
- [x] 3.2 增加 `super_admin`-only content metrics diagnostic API，完整返回 raw/context 且其他角色 no-disclosure
- [x] 3.3 从后端 DTO/service/executor/report/OpenAPI 一次性删除 `interactions`、`total_interactions`、`actual_interactions`，旧客户端提交稳定 422
- [x] 3.4 增加不可逆 JSON cleanup migration，递归删除旧 aggregate keys 而不伪造分项或替代账本

## 4. Selected snapshot 与 ROI consumers

- [x] 4.1 报告、策略排序和学习消费者只读取 PublishingJob/platform selected prediction snapshot，不修改 Wave 2 snapshot 文件
- [x] 4.2 ROI 只使用 CNY-normalized actual spend 与 direct-attributed net revenue；conversion estimate 仅显式展示并排除 calibration/ranking/effect gates
- [x] 4.3 实现 latest cumulative per PublishingJob/platform/content-type dedup、14-day maturity、总样本 20 与平台/内容类型最小 5 门禁
- [x] 4.4 增加 direct/estimate separation、selected snapshot mismatch、14-day latest cumulative 和 duplicate-count tests

## 5. Wave 4 frontend

- [x] 5.1 在既有 `settings.ts`、`reports.ts`、`publish.ts` 消费稳定 OpenAPI 类型，删除旧 aggregate fields 和任何平行目录/公式
- [x] 5.2 更新 Reports/Publish/Settings 现有页面中文语义、engagement unavailable、direct ROI 与 conversion estimate 标签及 loading/empty/error/denied 状态
- [x] 5.3 更新静态/typecheck/build/browser test code；未取得真实浏览器租约时不执行点击验收并明确记录
- [x] 5.4 Settings 将服务端 `effective/source` 与本地编辑草稿分离，401/403 显示稳定中文拒绝态并隐藏写入控件
- [x] 5.5 Reports/Publish 只投影内容互动率与目录中文指标，隐藏未知 raw numeric/context 字段并保持 KOL 互动率独立语义
- [x] 5.6 同步修正先前 PRED-SETTINGS 失败证据、Wave 4 浏览器矩阵和前端静态测试预期

## 6. 验收与证据

- [x] 6.1 通过 catalog contract、old interactions 422、migration JSON cleanup、OpenAPI object diff 和前后端定向回归
- [x] 6.2 在真实 PostgreSQL 验证 migration、14-day cumulative dedup 和 two-Workspace/report/diagnostic authorization
- [x] 6.3 运行 Python lint/typecheck、前端 static/typecheck/build 与 `openspec validate implement-content-metrics-roi-governance --strict`
- [x] 6.4 更新 OpenAPI snapshot、Content handover、验收 playbook 与 change verification evidence，确认未修改预测算法、Wave 2 snapshot 文件或恢复 24 小时自动拉取
- [x] 6.5 重新运行 Wave 4 定向 static、typecheck、build、strict validate，并在真实容器与真实 cookie 浏览器会话可用时执行 Settings/Reports/Publish 点击验收

## 7. 2026-08-28 选定审计问题局部收口

### 2026-08-29 remediation preflight

The first rerun found a stale Provider authorization fixture rather than a
runtime Metrics defect. The fixture now models the existing authorization and
snapshot persistence contract; no Provider behavior was changed.

- [ ] 7.1 [问题8][METRICS-POLL-08] 清理或 fail-closed 旧 24 小时 poll/reconcile/sync 路径，保留仅用于拒绝旧输入的兼容 guard；独立验收：`rg -n "POLL_WINDOW|poll_task|reconcile|sync_metrics|24.?hour|24h" apps/api/content`，metrics 定向测试，并断言无新 TaskRun/metrics snapshot。当前四态：implemented / tested / verified blocked；本轮 Provider snapshot 与普通 Chromium 已复验，仍缺真实已验证平台账号提供的 send fact，故不能伪造 Metrics PATCH→ledger→report/diagnostic→DB 复读。
- [ ] 7.2 [问题11][METRICS-INTERACTIONS-11] 固化 Instagram `total_interactions` ingest alias → `instagram_action_total`，完成 DTO/storage/report/ROI/OpenAPI/frontend 禁止旧 aggregate 以及 JSON cleanup migration；独立验收：catalog/ROI pytest、旧字段 422、migration cleanup、live/static OpenAPI 递归 diff。当前四态：implemented / tested / verified blocked；alias、旧字段 422、fresh PostgreSQL migration、OpenAPI diff=0 均通过，仍缺真实已验证平台 send fact 后的 Metrics snapshot/report/diagnostic/DB 复读。
