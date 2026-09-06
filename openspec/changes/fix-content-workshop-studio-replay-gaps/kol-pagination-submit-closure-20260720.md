# KOL-03 / KOL-04 分页与重复提交收口证据（2026-07-20）

## 运行边界

- Worktree：`C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters`
- 同源入口：`http://127.0.0.1:18081`
- API / PostgreSQL：`127.0.0.1:18001` / `127.0.0.1:55443`
- 浏览器：Playwright CLI headed Chromium，session `kol-closure-20260720`
- 认证：真实登录表单与服务端 cookie，用户 `acceptance-admin@example.com`，Workspace `My Workspace`
- 所有写入均通过公开 `/api/v1/ai/kol-profiles` API；未使用 mock token、inline mock、SQL 插入或模拟成功。

## KOL-03 / ISSUE-38

以平台 `acceptance-kol-0720-page` 通过公开 API 创建 21 个启用档案和 1 个停用档案。服务端在 count/offset/limit 前应用 `activity`：

| 请求 | 状态 | total / 当前页 |
|---|---:|---|
| `activity=inactive&page=1&page_size=10` | 200 | `1 / 1`，唯一 ID `cb280a97-d6ef-4573-8ad6-0e7596545f75`，`is_active=false` |
| `activity=active&page=1&page_size=10` | 200 | `21 / 10` |
| `activity=active&page=2&page_size=10` | 200 | `21 / 10` |
| `activity=active&page=3&page_size=10` | 200 | `21 / 1` |

PostgreSQL 同期复读为 `true=21 / false=1`。浏览器在 `/content/kols` 输入同一平台并选择“仅停用”，DOM 显示“共 1 条，第 1 / 1 页”、唯一停用档案，上一页/下一页均禁用；请求为 `GET ...activity=inactive...=200`，不再出现第一页假空态或错误 total。

22 个分页 fixture 精确 ID：

`d509216f-36ac-40a0-bd7c-126ae03e26cd`、`e66b44d0-d221-4bb6-afb5-83cd0e244d64`、`b11fc651-ead1-41f2-9366-183cf5da09dd`、`fe205a2b-ce9c-42b8-be5e-dd769dcc2151`、`ea7d7a1c-b751-48c7-957b-2e4a991c2af4`、`d872665e-ead5-46f8-bfaf-ca1dabebffa5`、`d3d6df80-21df-4057-88f5-07b47dee2227`、`10a0bb65-33c3-4d01-a81f-ca5e074dfb46`、`0db54d12-a684-4e08-b2b8-5427555024c3`、`c5c70988-3761-4000-9fba-50481d48a614`、`22bdd095-0523-408d-aa52-8b3a4d797df2`、`051b4641-7a45-4264-bbf1-8dd18d11812c`、`b4b780f8-8340-46e3-bfbf-8fc4b6985756`、`ff14d401-4b9b-4f5e-9767-3c15c90595ea`、`d93eb7f6-6b53-47f8-bde1-2e53645d54cd`、`c6b805ff-a4ed-4be9-b812-c538ce94ea50`、`7965d682-9f77-4d07-98c3-08b700f708c4`、`279673de-3cc4-4db2-88db-feb6fde7af4a`、`52a630b6-74f6-4482-ba0f-edf59e774d97`、`b5813516-bae4-46cd-ad79-a06a71b58b5f`、`66893344-4c72-4897-ae13-00e716e22dde`、`cb280a97-d6ef-4573-8ad6-0e7596545f75`。

## KOL-04 / ISSUE-39

- 在新增档案 Modal 对保存按钮执行普通 `dblclick`，浏览器网络只出现一个 `POST /api/v1/ai/kol-profiles=201`。
- 持久化对象唯一 ID 为 `1c51b9bd-26b0-4a71-b639-26f3a5604dde`；PostgreSQL 对 `platform=acceptance-kol-0720-concur` 计数为 1。
- 再次用相同 `platform+handle` 提交时 API 返回稳定 409，Modal 保持打开；前端显示“该平台账号已存在，请勿重复创建。”，不再出现 `201+500` 或关闭后不可见错误。
- 最终中文失败态复读 fixture 为 `71e6d10e-37c6-4d8a-8eb0-c4b757fa43d1`；重复请求 409，Modal 保持打开并显示同一中文业务错误。
- Workspace-KOL relation 的相同唯一键也由同一 API 边界收敛为 409，并有独立后端回归测试；本轮未额外创建 relation 浏览器 fixture。

## 精确清理

- 上述 22 个分页 ID、双击 ID `1c51b9bd-26b0-4a71-b639-26f3a5604dde` 和中文错误 ID `71e6d10e-37c6-4d8a-8eb0-c4b757fa43d1` 均逐 ID 调用公开 DELETE，全部返回 204。
- 每个 ID 删除后 detail GET 均为 404。
- 两个分页/并发平台的 list API 最终 `total=0`；最终 PostgreSQL `platform LIKE 'acceptance-kol-0720-%'` 计数为 0。
- 没有平台草稿、直发、DAM、真实平台账号或外部 TaskRun 副作用。

## 门禁与裁决

- 后端定向回归：显式 `sqlite+aiosqlite` 隔离下 `4 passed`；这是单元/契约回归，不是 PostgreSQL 集成测试。
- 前端定向静态回归：`19 passed`；TypeScript `tsc --noEmit` 通过；容器 production build 通过。
- 当前 PostgreSQL 结论只来自上述真实 API/DB/浏览器回放，不借用 SQLite 测试表述。
- `KOL-03`：当前真实通过，关闭 ISSUE-38 的实现失败。
- `KOL-04`：当前真实通过，关闭 ISSUE-39 的实现失败。
- `PAGING-01` 与 `CONCUR-01` 仅 KOL 子路径通过；Knowledge/Publish/其他列表与其他写面未完成，整项继续待执行。
