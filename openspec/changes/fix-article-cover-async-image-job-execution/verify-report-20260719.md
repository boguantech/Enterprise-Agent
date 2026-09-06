# Verification Report: fix-article-cover-async-image-job-execution

## Summary

| Dimension | Status |
|---|---|
| Completeness | 8/10 tasks；4 requirements / 9 scenarios mapped；真实回放与最终清理待授权 |
| Correctness | pending/worker/same-job/deadline/exact polling/refresh recovery 已通过代码与测试；无当前 Provider 终态证据 |
| Coherence | 复用 ImageGenerationJob、TaskRun、ImageProvider、Asset、Creation 与现有前端 API |

## Completeness

- 已完成 tasks 1.1–3.2 与 4.1。
- 后端定向 19/19；前端目标静态 36/36；TypeScript 与目标 lint 通过。
- 显式 SQLite 全量 285/3 skipped；Docker PostgreSQL+asyncpg 全量 288/288。
- 前端全量静态 150/150；OpenAPI live/doc 218 paths / 276 schemas 且对象级相等；OpenSpec strict 19/19；diff check 通过。
- task 4.2/4.3 未完成：既有四次 Provider 授权已用尽，本轮未发新请求，也没有新的 fixture 或清理事实。

## Correctness

- `/creations/{id}/cover` 先持久化一个 pending Article-cover ImageJob，绑定一个 `image.article_cover.generate` TaskRun，并以 202 返回。
- worker 对 exact pre-created job 执行既有 Provider、Asset 与 Creation cover 持久化路径；completed replay 幂等，失败/whole-operation timeout 写回同一 job 的 retryable failed 状态。
- Provider adapter 仍限制每次提交最多 30 次状态 poll；worker 另有 whole-operation deadline。
- 前端只 POST 一次，立即渲染 pending/processing；每次 GET 更新同一 job。刷新后先按 Creation 发现最新 Article-cover job，再恢复 exact-ID polling，不隐式重新提交。
- 尚无修复后的真实 Provider terminal state、浏览器刷新复读和 exact cleanup，因此 STUDIO-02 仍为失败。

## Coherence

- 无新表、外部队列、第二图片账本、第二前端请求层、Provider-specific UI、DAM 或平台写入。
- 普通 DTO 继续移除 Provider task/credential；没有 placeholder completed ImageJob/Asset。
- API、worker、frontend、Nginx 使用当前 worktree source mount；API/worker 的 Provider key/base 仅记录 SET。

## Findings

- CRITICAL：2。
  - Task 4.2 未完成：缺用户授权后的最多两次真实 Provider 提交与当前浏览器终态。
  - Task 4.3 未完成：缺 ImageJob/Asset/Creation/Offer/TaskRun exact cleanup、删除后缺失复读和最终矩阵裁决。
- WARNING：默认数据库环境为同步 `postgresql`/psycopg2，pytest 收集阶段失败；SQLite 与 Docker asyncpg 结果已严格分账。
- SUGGESTION：授权后仅重跑 STUDIO-02；若两次均得到真实 failed/timeout，保留失败事实并停止，不再扩大提交次数。

## Assessment

当前不具备 archive 条件。无 archive、commit。

## 2026-07-19 授权终局 Verify

### Summary

| Dimension | Status |
|---|---|
| Completeness | 10/10 tasks；4 requirements / 9 scenarios covered |
| Correctness | pending、single TaskRun、exact job polling、真实 timeout、真实 completed、刷新复读、公开 DELETE 与缺失复读均有当前证据 |
| Coherence | 继续复用 ImageGenerationJob、TaskRun、ImageProvider、Asset、Creation 和现有前端 request layer |

### Completeness

- 用户授权最多两次新提交，本轮严格使用两次。
- 提交 1/2 证明真实 `RIGHT_CODES_TIMEOUT` 失败分支：同一 job failed/retryable、无 Asset、页面显示稳定业务态。
- 提交 2/2 证明真实成功分支：POST `202`、同一 job completed、Asset GET `200`、浏览器刷新复读成功。
- exact Offer/Creation/ImageJob/Asset 通过公开 DELETE 清理，绑定 TaskRun 与所有 run 前缀对象数据库缺失复读为 0。

### Correctness

- 首次 Playwright 红灯的根因是 harness 只接受“封面生成失败|图片生成超时|图片服务”，而产品真实显示“封面生成未完成 / 请求处理时间较长”；扩宽可见性断言后未修改产品 UI。
- 第二次清理红灯的根因是 harness 错误假设删除 ImageJob 会级联删除永久 Asset；按公开契约增加 exact Asset DELETE。finally 已完成本次对象清理，数据库只做只读缺失复核。
- 普通 DTO 未出现 Provider task、credential、workspace/user 原始标识；证据没有密钥、cookie、Provider URL 或 remote ID。

### Coherence

- 无第二图片账本、无新队列、无同步长请求回退、无 placeholder completed、无自动重提。
- API/worker 使用当前 worktree `/app/app` 只读挂载；frontend 使用当前 worktree `/app` 挂载；Nginx 使用当前 worktree配置。
- Provider key/base 仅记录 SET，模型 `gpt-image-2`，轮询 `30×2s`。

### Gates

- 默认数据库环境：同步 `postgresql`/psycopg2 在收集阶段 `9 errors`；不计为通过。
- 显式 SQLite：`285 passed, 3 skipped`。
- Docker PostgreSQL+asyncpg acceptance integration：`288 passed`。
- 前端静态 `150/150`；TypeScript 通过；目标 lint 0 error/4 warning。
- OpenAPI live/doc `218 paths / 276 schemas`，对象级相等。
- OpenSpec strict `19/19`；本 change 单项 strict 通过；`git diff --check` 无 whitespace error。
- 全局 lint 的 9 个既有 DAM error 单列，不归因于本 change。

### Findings / Assessment

- CRITICAL：0。
- WARNING：0 scoped；首次 Provider timeout 是已要求的真实失败分支。
- SUGGESTION：保留验收 harness 对稳定失败业务文案和显式 Asset DELETE 的回归。
- Assessment：满足 archive 前置条件，但本轮不 archive、不 commit。
