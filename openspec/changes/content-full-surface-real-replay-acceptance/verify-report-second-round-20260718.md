# Verify 审计报告：第二轮全量 Content 验收

日期：2026-07-18  
主 change：`content-full-surface-real-replay-acceptance`  
分 change：`fix-content-settings-security-replay-gaps`、`fix-content-publish-acceptance-fixture-gaps`、`fix-content-workshop-studio-replay-gaps`

## 最终结论

三个分 change 的定向矩阵证据仍成立，但第二轮全量 Content 验收没有通过归档门禁。当前有 3 个 CRITICAL 实现/清理缺口、1 个跨页面运行时 WARNING、若干明确的旧 Playwright 口径漂移和外部环境阻塞。四个 change 均不得据此直接 archive；应先修复 `ISSUE-29/30/32`，稳定复验 `ISSUE-31`，再只重跑绑定矩阵与最后一次全量基线。

| 维度 | 结果 |
|---|---|
| Completeness | 主 change 28/28；三分 change 12/12、17/17、20/20。任务勾选完整，但第二轮新增缺口尚未闭合。 |
| Correctness | 定向矩阵保持通过；全量回归发现 `OFFER-06` 搜索 500、`KOL-02` 合法关系创建后 UI 不复读、Workshop KOL fixture 残留。 |
| Coherence | `contentApi`/`publishApi`/SWR/现有组件仍为唯一前端边界；OpenAPI 215 paths / 274 schemas 与仓库 JSON 一致。旧浏览器用例仍携带 superseded 产品口径。 |

## 第二轮执行快照

- 当前栈：Compose project `content_feat_submit_adapters`；API `18001`、Nginx `18081`、PostgreSQL `55443`、Oransim `18003`；API/PostgreSQL/Oransim healthy。
- 后端全量：项目 `.venv`、显式 `sqlite+aiosqlite:///:memory:`，`264 passed, 2 skipped`。第一次系统 Python 运行因缺项目依赖而在收集期失败，属于无效命令环境，不计产品失败。
- 前端静态：`148/148`；TypeScript `tsc --noEmit` 通过。
- OpenAPI：运行时与 `docs/Content/api-contracts/openapi-schema.json` 均为 `215 paths / 274 schemas`，双向 path 差异为 0。
- OpenSpec strict validate：主 change 与三个分 change 全部通过。
- 浏览器主基线：三套串行合并首次得到 `34 passed / 1 setup failed / 24 did not run`；分段复跑用于区分真实缺口、环境阻塞和 superseded 用例。`browser-acceptance` 22 项与 `content-reachable-acceptance` 12 项均完成。

## 用户要求的五类横向检查

| 检查 | 判定 | 证据/说明 |
|---|---|---|
| 其它未绑定 Content 页面 | 部分通过 | 登录、Settings、Offers/BrandKit/Knowledge、Reports、Assistant、Proposal 退场、Video 排除、Topic/Article/Script/Image 可达面通过；`OFFER-06` 与 KOL 合法创建复读失败。 |
| Settings / Workshop / Studio / Publish / Reports / Simulation / Assistant 口径 | 基本一致，有运行时告警 | “知识库”、内容工坊/发布中心分层、manual loop、ROI 与 Assistant fixture 口径一致；旧测试仍要求 channel、delivered review job 和 SSE 自动 Memory candidate。 |
| 共享能力复用 | 通过 | 页面范围无原生 `fetch`/XHR/axios；页面进口为 `frontend/src/lib/api/*`，helper 统一使用 `contentApi`；Settings/Publish 使用 `publishApi`，数据页面继续使用 SWR 和既有组件。 |
| 旧成功模拟、路径、端口、自动化文案 | 部分通过 | 主链无内联 mock、失败后模拟成功或旧自动化按钮；后端保留 executor/candidate 历史兼容路由并按 disabled/410 边界处理。Settings 的 Oransim 仍有显式 `Mock（使用内置虚拟规则）` 选项，它不是失败 fallback，但需产品确认是否允许生产可见。旧端口仅可保留在明确历史段落。 |
| handover / OpenAPI / 平台矩阵 / 浏览器手册 | 已同步当前头部口径 | 本轮固定 `18001/18081/55443/18003`、215/274、manual loop、外部账号只读、DAM blocked 和第二轮 CRITICAL；历史记录不覆盖当前裁决。 |

## CRITICAL

1. `ISSUE-29 / OFFER-06`：真实 `GET /api/v1/assets/search` 返回 500。PostgreSQL 堆栈为 `cannot call jsonb_each on a non-object`，查询直接对混合形态 `assets.tags_json` 调用 `jsonb_each`。修复后需用 object/array/null/历史异常形态做后端回归，并重跑文案 Asset 创建→搜索→slices→删除→404。
2. `ISSUE-30 / KOL-02`：合法 fit score `0.82` 的 profile/relation POST 均成功，但合作名单刷新后仍显示 0 条。定向矩阵只证明非法 `80` 被阻断，未覆盖合法提交后的 SWR/API 复读。修复后需验证 POST→列表 API→DOM→刷新→精确删除。
3. `ISSUE-32 / KOL-02 cleanup`：数据库残留一条 `acceptance-workshop-studio-20260718-*` KOL profile，relation 为 0。不得在文档审计中删除；应由修复回放按精确 ID 清理并记录 404/计数归零。

## WARNING / BLOCKED

- `ISSUE-31 / ASSIST-02 + SET-04`：KB-QA SSE 取消/结束后的重复套件中出现 asyncpg `connection is closed`，随后 `/settings/llm/scenes` 500；API restart 后 Settings 窄回放恢复。需验证连接池 pre-ping/invalidation 与取消链路，不能仅靠重启判绿。
- `SHELL-03`：真实 `/feedback/status` 返回 `enabled=false`；页面没有模拟成功，但发送闭环因邮件 sink 未配置而阻塞。
- 真实小红书/公众号 Profile 仍 expired/unverified，已发送/统计只读面不足；不创建草稿、不 login/verify、不代发。
- DAM 域真实代码未上线，`fix-content-dam-approval-compatibility` 保持 blocked，不纳入本次三个分 change 的绿色统计。
- Oransim 的显式 Mock 模式是否允许生产可见尚无产品决策；当前只记 WARNING，不将它等同于“失败后模拟成功”。

## Superseded Playwright 用例

- Assistant 旧用例假设每次 SSE 必须自动生成 Memory candidate；当前验收由 disposable candidate 独立验证 accept/reject。
- Review List 旧用例要求选择 `feishu_bot` channel；当前 DAM 兼容态为 channel-free“已审核待发送”。
- Publish 旧用例要求发布中心维护 channel、展示 delivered review job 并执行旧 confirm/reject；当前平台配置在 Settings，发布中心使用 draft-backed `confirm-sent` 与手工累计指标。
- 侧栏旧用例期待“专属知识”；当前实现、handover 和页面标题统一为“知识库”。
- Offer 创建旧用例因同一名称同时出现在标题与描述触发 strict locator；真实推断、Offer/Knowledge 写入与清理已完成。

## 归档门禁

当前判定：**3 个 CRITICAL，暂不允许 archive。** 修复顺序为 `ISSUE-29` → `ISSUE-30/32` → `ISSUE-31` 稳定性 → 更新 superseded 浏览器用例 → 只重跑 `OFFER-06`、`KOL-02`、`ASSIST-02`、`SET-04`、`SHELL-03` → 再跑一次不分段、不排除的全量 Content 浏览器基线。

