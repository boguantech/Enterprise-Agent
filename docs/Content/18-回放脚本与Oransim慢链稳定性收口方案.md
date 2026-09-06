# 回放脚本与 Oransim 慢链稳定性收口方案

> 状态：实施收口文档
> 日期：2026-07-02
> 适用范围：历史隔离 worktree `strategy-simulation-roi-v2` 的验收结论、`/content/script`、Playwright 回放脚本、脚本生成到 `predict.oransim` 预测回写链路

## 1. 审计基线

- 当前事实基线是历史隔离 worktree `strategy-simulation-roi-v2` 留下的实现与验收记录，以及当前分支已继承文件；后续目录迁移时不再依赖绝对路径。
- 原始 `C:\Users\24965\Desktop\reset` 只作为历史对照，不作为本轮实现事实来源。
- 本轮只解决两类 P0：浏览器回放脚本随页面结构漂移误失败，以及脚本生成到 Oransim 预测回写慢链不稳定。
- 本轮不新增平行请求层，不新增 Oransim API，不修改 `C:\Users\24965\Desktop\oransim` 源码。

## 2. 已确认事实 / 目标口径 / 冲突点

| 主题 | 已确认事实 | 目标口径 | 当前冲突点 |
|---|---|---|---|
| 脚本批量生成入口 | 前端复用 `appsApi.streamScriptWriterBatch`，命中 `POST /api/v1/ai/script-writer/generate/stream` | 继续复用现有 `appsApi`，不新增平行 batch client | 无 |
| Creation 保存 | 后端 `ScriptService.generate_versions_stream()` 在 `version_done` 前保存 Creation，并把 `batch_id` 写入 `structured_content` | 页面收到 `version_done` 后应立即展示“已保存，预测排队中 / 运行中” | 旧页面更偏向“结果已生成”，用户不易理解 Oransim 仍在跑 |
| Oransim 预测任务 | 后端创建 `predict.oransim` TaskRun，并通过 `CreationResponse.prediction_status / prediction_error / oransim_prediction` 暴露状态 | 页面和测试都以 `CreationResponse.prediction_status` 为主状态来源 | 旧回放脚本仍依赖业务文案、placeholder 和 select 文本 |
| 前端轮询 | 前端已有 `creationsApi.list({ batch_id })` SWR 轮询 | 轮询展示必须区分 `pending / running / completed / failed`，超时只停止前端等待，不把任务伪装为失败 | 批次面板缺少稳定 `data-testid` 和预测错误锚点 |
| 验收脚本 | Playwright 已真实点击 `/content/script` 并轮询 API | 应使用 `data-testid`、Creation id、`GET /creations/{id}` 和 `prediction_status`，不再依赖 placeholder 正则、按钮文案正则或首个历史卡片 | 当前用例仍有 `getByPlaceholder`、`select.filter({ hasText })`、按钮文案正则 |

## 3. 本轮修改范围

| 文件路径 | 修改动作 | 目的 | 预计影响 |
|---|---|---|---|
| `docs/Content/18-回放脚本与Oransim慢链稳定性收口方案.md` | 新增 | 固定本轮慢链与回放抗漂移口径 | 后续实现和验收的 source of truth |
| `docs/Content/00-AGENT-HANDOVER.md` | 增补入口与 `/content/script` 状态边界 | 避免后续把脚本生成完成误写成预测完成 | 影响 Agent 交接 |
| `docs/Content/12-策略仿真与学习闭环实现方案.md` | 增补 Creation 生成后预测状态说明 | 统一 ROI 闭环入口状态语义 | 影响策略闭环文档 |
| `docs/Content/16-Content代码审计与补差收口方案.md` | 增补 Phase D 衍生 P0 | 记录当前 worktree 需要先收口回放和慢链 | 影响下一阶段 checklist |
| `docs/playbook/browser-click-acceptance.md` | 增补验收项 | 记录真实浏览器验收必须覆盖慢链状态 | 影响验收执行 |
| `frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx` | 为脚本关键节点补 `data-testid`、状态锚点和错误锚点 | 提升页面可测性和慢链可解释性 | 影响 `/content/script` 与 `/content/article` 共用工作室 |
| `frontend/tests/phase2-generation-static.test.mjs` | 扩展静态红线 | 锁住稳定锚点与禁止脆弱选择器 | 影响前端静态测试 |
| `frontend/tests/content-reachable-acceptance.spec.ts` | 改用稳定锚点与 Creation 状态轮询 | 降低页面结构漂移造成的误失败 | 影响真实浏览器 E2E |

## 4. 状态模型

`/content/script` 批量生成必须拆成两段展示：

1. `version_done`：Creation 已保存，页面可立即展示该版本卡片。
2. `prediction_status`：
   - `pending`：预测排队中。
   - `running`：预测运行中。
   - `completed`：Oransim 预测完成，展示 `预估回报`。
   - `failed`：Creation 保留，展示业务化失败说明和刷新入口。

超时规则：

- 前端等待超时只停止当前等待或展示业务化提示，不改写后端 TaskRun。
- Oransim 不可达时页面展示失败态，不模拟成功。
- 已保存 Creation 不因预测失败被删除；清理由验收脚本在 finally 中通过真实 DELETE 执行。

## 5. 回放脚本抗漂移规则

- 主路径优先使用 `data-testid`。
- 可以保留中文文案用于用户阅读，但 Playwright 不以长业务文案作为结构锚点。
- 禁止在 `/content/script` 主回放中使用：
  - placeholder 正则作为输入锚点
  - `select.filter({ hasText })` 作为控件锚点
  - “首个历史卡片”作为成功锚点
  - “已完成”纯文案作为唯一成功条件
- 成功断言必须落到真实 Creation id、`prediction_status=completed` 和 `oransim_prediction.status=done`。
- 失败断言必须落到业务化错误态，且不得出现 provider key、模型名、HTTP 状态码或底层鉴权错误词。

## 6. 验收标准

- `node --test frontend/tests/phase2-generation-static.test.mjs` 通过。
- `ACCEPTANCE_BASE_URL=http://127.0.0.1:18081 pnpm -C frontend exec playwright test tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --grep "script studio starts real generation" --reporter=line --retries=0` 通过，或在 provider / Oransim 不可达时以真实失败态通过。
- `/content/script` 真实点击后，页面可见批次结果区、每个 Creation 结果、预测状态、预测错误锚点。
- API 证据能证明新增 Creation 被真实保存，`GET /api/v1/creations/{id}` 返回 `prediction_status`，完成时返回 `oransim_prediction.roi_p50`。

## 7. 本轮执行记录

- 2026-07-02：`node --test frontend/tests/phase2-generation-static.test.mjs` 通过，结果 `21/21`。
- 2026-07-02：`python -m pytest tests/test_strategy_simulation_roi_v2.py -q` 在 `apps/api/content` 下通过，结果 `28/28`。
- 2026-07-02：真实容器 `strategy_sim_roi_v2` 中 `api`、`postgres`、`oransim` healthy，`frontend` production build 后 `http://127.0.0.1:18081/content/script` 返回 `200`。
- 2026-07-02：真实浏览器执行 `ACCEPTANCE_BASE_URL=http://127.0.0.1:18081 pnpm -C frontend exec playwright test tests/content-reachable-acceptance.spec.ts --config tests/playwright.config.ts --grep "script studio starts real generation" --reporter=line --retries=0` 通过，结果 `1/1`。

## 8. 后续非目标

- 不实现自动发布执行层 Phase F。
- 不实现自动采集或公域平台回传。
- 不新增 Oransim 数据表或修改 Oransim 源码。
- 不把 provider 暂不可用伪装成生成成功或预测成功。
