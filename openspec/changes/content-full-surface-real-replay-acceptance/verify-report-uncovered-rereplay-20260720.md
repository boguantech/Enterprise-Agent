# 未覆盖面扩展与通过项重审计（2026-07-20）

## 结论

本报告固定既有 72 ID 裁决，不用本轮局部回放覆盖历史结论：原口径仍为 `69 通过 / 0 失败 / 3 外部阻塞`。扩展到 80 ID 后，`KOL-03/04` 保持当前真实失败，其余六个新增 ID 仍未达到完整裁决条件，因此总口径保持 `69 通过 / 2 失败 / 3 外部阻塞 / 6 待执行`。

本轮没有修复实现，没有 archive、commit、平台草稿、直发、DAM 写入或外部账号动作。三浏览器子集和 390×800 子集产生了新鲜证据，但不把部分覆盖升级为完整 ID 通过。

## 证据层级

| 结论层 | 本轮结果 |
|---|---|
| 代码存在 | Content 路由、API helper、OpenAPI path 与分页控件已静态映射 |
| 测试覆盖 | 前端静态 `146/146`；后端 acceptance 隔离 SQLite `16 passed / 2 skipped` |
| 当前真实通过 | Chromium/Firefox/WebKit 独立 cookie 登录、KOL Modal 单次写入和 exact cleanup 子链；访客重定向/401；六个移动路由可达且无 document 横向溢出 |
| 当前真实失败 | `KOL-03 / ISSUE-38`、`KOL-04 / ISSUE-39` 固定不变 |
| 外部阻塞 | `SHELL-03`、`SET-09`、`PUBLISH-02` 固定不变；本轮未触碰外部平台 |
| 待执行 | `PAGING-01`、`CONCUR-01`、`RBAC-01`、`HIST-01`、`MOBILE-02`、`BROWSER-01` 仍缺完整矩阵证据 |

## 覆盖图与新缺口

| 路由 | 页面 / 组件 / 控件 | API / 持久化 | 刷新 / 失败 / 清理 | 当前判定 |
|---|---|---|---|---|
| `/content/kols` | `KolsPage` / active filter / `Pager` | `GET /api/v1/ai/kol-profiles` / `kol_profiles` | 先分页后前端筛选造成假空态；23 个既有 fresh ID 均 DELETE/404/DB 0 | `KOL-03` 失败 |
| `/content/kols` | profile Modal / 保存 | `POST /api/v1/ai/kol-profiles` / unique platform+handle | 普通双击得到 201+500，第二错误不可见；exact cleanup 完成 | `KOL-04` 失败 |
| `/content/knowledge` | `KnowledgePage` / 类型与文本筛选 | 固定 `GET ...page=1&page_size=8` / `knowledge_items` | 只对当前 8 条本地过滤，页面无 Pager；尚缺 9+ fresh fixture 真实裁决 | `PAGING-01` WARNING 候选 |
| `/content/publish` | `PublishPage` / 平台、类型、历史 Tab | 固定 `page=1&page_size=100` 后本地过滤 / `publishing_jobs` | 超过 100 条时无 Pager；真实平台历史只读，尚未建 disposable 101+ 集 | `PAGING-01` 待执行 |
| `/content`、`/content/topic`、`/content/image` | Creation/Topic/Image history Pager | 对应 list API / Creation、TopicPlan、ImageJob | 代码有 Pager，但末页删除回退与筛选重置缺 fresh 多页证据 | `PAGING-01` 待执行 |
| `/content/*`、`/settings`、`/admin/users` | dashboard guard、写控件 | cookie middleware、admin dependencies、Workspace header | 访客路由重定向且 KOL/admin API 401；普通成员/Content 管理员真实 cookie 缺失 | `RBAC-01` 待执行 |
| 六个 Content 主路由 | 390×800 页面与 KOL 长 Modal | 真实读取；本轮未做移动写入 | 六路由无横向溢出；KOL Modal 884px，保存按钮 y=1171，尚缺滚动提交和五类表单 | `MOBILE-02` 待执行 |
| `/content/kols` | 三引擎登录、列表、Modal、保存、删除 | 三个独立 KOL ID / `kol_profiles` | 三引擎均 201、DOM 回读、204、404、DB 0；SSE/upload/Pager 未覆盖 | `BROWSER-01` 部分通过、整项待执行 |
| 历史列表与账本 | JSON、缺字段、孤儿、旧枚举 | 当前只读 DB 中抽样 JSON 类型 | 现存样本只有预期 array/object/SQL NULL，没有合法 scalar/孤儿 fixture | `HIST-01` 待执行 |

## 三浏览器 fresh fixture

| 引擎 | 版本 | 精确 ID | 创建与浏览器复读 | 清理 |
|---|---|---|---|---|
| Chromium | 150.0.7871.125 | `08b088ed-eb5b-4581-8a2c-dae9cb835fcf` | POST 201；表格显示 `acceptance-browser-chrome-20260720` | DELETE 204；GET 404；DB 0 |
| Firefox | 152.0.4 | `b9194208-e669-40c4-8ca1-05dd0e4fa2b8` | POST 201；表格显示 `acceptance-browser-firefox-20260720` | DELETE 204；GET 404；DB 0 |
| WebKit | 26.5 | `e027332d-3ec3-4308-9f39-22d9de50c88b` | POST 201；表格显示 `acceptance-browser-webkit-20260720` | DELETE 204；GET 404；DB 0 |

完整机器可读证据见 `output/playwright/acceptance-uncovered-rereplay-20260720.json`，CLI snapshot/network 证据见 `output/playwright/acceptance-uncovered-rereplay-cli-20260720/`。三条 exact ID 和 `acceptance-browser-%`、`acceptance-uncovered-%` 前缀最终 PostgreSQL 计数均为 0。

## CRITICAL / WARNING / SUGGESTION

### CRITICAL

1. `ISSUE-38 / KOL-03`：`frontend/src/app/(dashboard)/content/kols/page.tsx` 在服务端分页后对 inactive 状态本地筛选，导致第一页假空态和错误 total。Owning change：丰富 `fix-content-workshop-studio-replay-gaps`。
2. `ISSUE-39 / KOL-04`：同一页面 profile Modal 没有 in-flight 提交锁；后端 unique violation 映射为 500，首个成功关闭 Modal 后第二错误不可见。Owning change：丰富 `fix-content-workshop-studio-replay-gaps`。

### WARNING

1. `PAGING-01`：Knowledge 固定只读第一页 8 条且没有 Pager；Publish 固定只读前 100 条再本地筛选。它们是代码级高置信缺口，但尚未用 fresh 9+/101+ fixture 判成真实失败。
2. `RBAC-01`：当前用户模型只有 `is_admin`，Content layout 对非管理员整体拒绝；矩阵中的“普通操作员 / 内容管理员 / 超级管理员”组合没有完整可执行凭证和当前真实 cookie 证据。
3. `MOBILE-02`：无横向溢出不等于表单可完成。KOL 保存按钮在初始视口以下，其他长表单、Drawer、上传与错误态仍未执行。
4. Verify harness：生产 API 镜像没有 pytest；宿主默认 DATABASE_URL 加载同步 psycopg2，只有显式 aiosqlite 隔离门禁可运行。该结果不是当前 PostgreSQL 集成通过。

### SUGGESTION

1. 主 acceptance change 保留六项 pending，不勾选 tasks 10.3~10.8；补齐后再统一更新 playbook 与 final verify。
2. 为 Knowledge/Publish 增加真实多页 Playwright：9+ Knowledge、101+ disposable internal publishing jobs；筛选、刷新、末页删除和逐 ID 清理。
3. 为 RBAC 准备可物理删除的 acceptance account fixture 或一次性账号工厂，分别生成企业成员、Content 管理员、全局管理员真实 cookie，并验证 Workspace 隔离。
4. 为 HIST-01 增加只通过公开 API/acceptance factory 构造的兼容旧形态；不能直接 SQL 造异常成功。
5. 把 Playwright config 扩展为 Chromium/Firefox/WebKit projects，并加入每引擎独立 SSE cancel、上传、Pager 和 finally cleanup；不复用 storage state。

## 门禁

- live/doc OpenAPI：paths `218/218`、schemas `276/276`，名称 diff 均为 0。
- `openspec validate content-full-surface-real-replay-acceptance --strict`：通过。
- `git diff --check`：通过，仅既有 LF/CRLF warnings。
- 未 archive、未 commit、未修复实现。

## 2026-07-20 KOL 实现修复后的当前 supersession

本节 supersede 本报告中 `KOL-03/04` 的当前失败与“未修复实现”表述；其余裁决保持不变。

- `KOL-03 / ISSUE-38`：当前真实通过。服务端对 `activity=active|inactive|all` 在 count/分页前过滤；21 active + 1 inactive 的 PostgreSQL/API/浏览器回放得到 inactive total=1、第一页 1 行，active 10/10/1。
- `KOL-04 / ISSUE-39`：当前真实通过。Modal 普通 dblclick 只有一个 POST 201/一个对象；重复唯一键为 409，Modal 保持打开并显示中文业务错误。
- 24 个本轮 `acceptance-kol-0720-*` profile 均通过公开 DELETE 精确清理，逐 ID GET 404，最终 PostgreSQL 前缀计数 0。
- 扩展 80 ID 的当前口径变为 `71 通过 / 0 失败 / 3 外部阻塞 / 6 待执行`。这是对两个失败 ID 的 fresh supersession，不重审计或改写其余 78 项。
- `PAGING-01`、`CONCUR-01` 只有 KOL 子路径通过，整项仍待执行；Knowledge/Publish、RBAC、HIST、MOBILE、BROWSER 缺口不变。
- 定向后端 `4 passed` 仅来自显式 `sqlite+aiosqlite` 隔离；不称为 PostgreSQL 集成通过。当前 PostgreSQL 结论仅来自真实 API/DB/浏览器 replay。
- 本轮修改实现与 owning change artifacts，但未 archive、未 commit；未触碰外部平台、DAM、草稿或直发。

## 2026-07-20 待执行项验收收口

本节 supersede 上文“6 待执行”口径；不改写 KOL 旧失败记录及其后续 supersession。80 个 ID 的当前裁决为 `72 通过 / 3 失败 / 5 阻塞`。原 69 个通过项保持既有裁决，但本轮只把 `151` 条 fresh 静态/契约映射、typecheck、OpenAPI 对比和本轮实际浏览器子集称为“当前证据”；未逐 ID 真实重放的条目不描述为“本轮真实通过”。

| ID | 当前裁决 | fresh 事实 |
|---|---|---|
| `PAGING-01` | 失败 | Creation `101` 为 `10/10/.../1`、Asset `25` 为 `24/1`、Publish internal job `101` 为 `100/1`，服务端分页正确；Knowledge `9` 条时页面固定读取前 `8` 条并对单页本地搜索，精确搜索第 9 条显示“暂无匹配知识”；KOL 三引擎删除末页最后一条后均显示非法“第 2 / 1 页”；Publish 页面仍无 101+ Pager。Topic/Image 当前均 0，未执行 21 次真实 Provider 写入。 |
| `CONCUR-01` | 失败 | KOL 普通双击单 POST、唯一冲突 409；Knowledge 普通双击单 POST 201；Assistant 普通双击单 SSE。三者提交重入子路径通过，但 Assistant 无停止/取消控件，无法完成 stale response/cancel 要求，其他慢链不可外推。 |
| `RBAC-01` | 通过 | 四类独立 cookie：访客路由转登录/API 401；成员 Content/KOL API 200、admin 403；Content 管理员 Content/KOL API 200、admin 403；全局管理员 admin 200。成员与 Content 管理员访问其他 Workspace 均 403。两个临时账号公开 DELETE 后均 `is_active=false`。 |
| `HIST-01` | 阻塞 | 公开 API 可创建、复读并清理 object/null；array/scalar 均被请求 schema 422 拒绝，现库无合法孤儿/旧枚举 disposable 样本。不得直接 SQL 造通过。 |
| `MOBILE-02` | 阻塞 | 390×800 六路由均无横向溢出；KOL Modal 可滚动到保存、真实重复 409 和中文错误可见，fixture DELETE/404。Offer/Knowledge/Studio/Publish/Report 的长表单/Drawer/Pager 写入仍未形成独立闭环，不能外推。 |
| `BROWSER-01` | 失败 | Chromium/Firefox/WebKit 均独立真实登录、KOL 11 条 Pager、PNG 上传 201/删除 204、KOL 逐 ID DELETE/404；三引擎均无 SSE cancel 控件，且均复现 KOL “第 2 / 1 页”。 |

### Fresh fixture 与清理

- Creation `101`、PublishingJob `101`、Asset `25`：全部通过公开 API 创建；分别 `101/101/25` 个 DELETE 204 + GET 404。
- Knowledge `9 + 1`：9 条分页 fixture 和 1 条双击 fixture全部 DELETE 204 + GET 404。
- 三浏览器各 11 个 KOL：末页对象由 UI DELETE 204 + GET 404，其余逐 ID DELETE 204 + GET 404；最终 API total 0、PostgreSQL 前缀 0。
- Mobile KOL 1 个：DELETE 204 + GET 404。
- HIST object/null 2 个：DELETE 204 + GET 404；array/scalar 422，未落库。
- RBAC 2 个临时账号按公开删除语义停用；PostgreSQL active 前缀 0、inactive 2。临时 reference upload 文件计数 0。
- Assistant 双击只有 1 个真实 SSE 请求；页面复用既有线程但导航取消前未落库，PostgreSQL 对本轮 `acceptance-concur-*` 消息计数 0。

### 门禁与验证类别

- 前端全量静态：`151 passed`；typecheck 通过。
- 后端：显式 `sqlite+aiosqlite` 隔离下 acceptance + KOL 定向 `20 passed / 2 skipped`，其中去掉 KOL 4 条即既有 `16 passed / 2 skipped`。这不是 PostgreSQL 集成测试。
- 生产 API 镜像：`python -m pytest --version` 返回 `No module named pytest`。
- PostgreSQL 结论只来自公开 API + 当前真实 PostgreSQL + 浏览器复读/只读 SQL 清理审计；未运行 pytest PostgreSQL integration suite。
- live/doc OpenAPI：`218 paths / 276 schemas`，名称 diff 0。
- 外部平台、DAM、真实草稿、直发写入均为 0；没有恢复 superseded 自动链。

### 新增问题与 owning change 建议

- `ISSUE-40 / PAGING-01`：KOL 删除末页最后一条不回退合法页。建议新 change `fix-content-list-pagination-boundaries`。
- `ISSUE-41 / PAGING-01`：Knowledge 固定第一页 8 条后本地筛选，产生可复现假空态。建议同一分页 change。
- `ISSUE-42 / PAGING-01`：Publish 固定第一页 100 条且无 Pager；101 个 internal disposable job 已证明服务端有第 2 页。建议同一分页 change。
- `ISSUE-43 / CONCUR-01 / BROWSER-01`：Assistant 没有 SSE cancel/stale response 控件。建议新 change `add-content-stream-cancel-and-stale-response-guards`。
- 本轮只审计和回放这些新缺口，不在主 acceptance change 内顺手修复。

## 2026-07-20 task 41 最终复核

本节是本报告的最终裁决入口。80 个稳定 ID 的结论保持 `72 通过 / 3 失败 / 5 阻塞`，不因门禁通过而升级 `PAGING-01`、`CONCUR-01`、`BROWSER-01`，也不把 `HIST-01`、`MOBILE-02` 的部分子路径外推为通过。

### 清理补偿与删除后缺失

最终只读 PostgreSQL 前缀审计发现先前报告为已清理、但当前卷中仍存在的 10 个 Knowledge 和 1 个 Offer。它们均使用 `acceptance-admin@example.com` 的当前真实 cookie，经公开 API 精确清理；未直接写数据库：

- Knowledge：`0ff793f0-6783-4317-80e0-9fa730857348`、`30cdf580-e3a0-437a-9439-b127c3e4f24d`、`a2496bce-73ac-4b2c-84e0-cfe880510dc2`、`e223e759-0d34-454f-981a-5404c5126da4`、`4d9984b5-c852-4e43-a32f-aea85eef5f58`、`5ff797d4-60c0-4e8e-9507-a627242d459a`、`e624a06b-daf4-431e-8c84-a8c201fbfd2c`、`8ad87d47-f5b2-4024-bf97-de24b2cfeda5`、`8725eeb2-0f4c-4b94-a3d6-d7379fe17fb0`、`8b9d261c-7bbf-4dd5-b89c-73da2ef485a0`：逐项 `DELETE /api/v1/knowledge/{id} → 204`，随后 `GET → 404`。
- Offer：`42b42c68-a629-4ca9-a568-255a98bd8e43`：`DELETE /api/v1/offers/{id} → 204`，随后 `GET → 404`。
- 当前 PostgreSQL 对 `acceptance-paging-*`、`acceptance-knowledge-*`、`acceptance-concur-*`、`acceptance-hist-*`、`acceptance-mobile-*`、`acceptance-browser01-*`、`acceptance-kol-0720-*` 的 Asset、processing job、Assistant message/thread、Creation、ImageJob、Knowledge、KOL、Offer、PublishingJob、TaskRun、TopicPlan 计数均为 `0`。
- `acceptance-rbac-*` 账号按公开 DELETE 的停用语义为 `active=0 / inactive=2`；这是审计留痕，不是可登录或活跃 fixture。

### 当前时刻门禁

- 当前 worktree Compose：API `18001`、Nginx `18081`、PostgreSQL `55443`、Oransim `18003` 均运行，API/PostgreSQL/Oransim healthy。
- 前端全部 `.test.mjs`：`151 passed / 0 failed`；`pnpm typecheck` 通过。
- live/doc OpenAPI：`218 paths / 276 schemas`；path/schema 名称双向差异均为 `0`。
- `openspec validate content-full-surface-real-replay-acceptance --strict` 通过；`git diff --check` 通过，仅有既有 LF/CRLF 提示。
- 生产 API 镜像执行 `python -m pytest --version` 仍为 `No module named pytest`。本轮没有 PostgreSQL pytest integration suite；显式 aiosqlite 的 `20 passed / 2 skipped` 只能称为隔离测试。
- 未 archive、未 commit；未执行外部平台、DAM、真实草稿或直发写入。

## 2026-07-21 最终续补 supersession

本节替代本报告此前 `72 通过 / 3 失败 / 5 阻塞` 的最终裁决。当前 80 个稳定 ID 为：

- `77 通过`
- `0 失败`
- `3 阻塞`：`SHELL-03`、`SET-09`、`PUBLISH-02`

### 当前真实通过

- `ISSUE-40~42 / PAGING-01`：三浏览器 KOL 末页回退、Knowledge 服务端过滤分页、Publish 101+ Pager 均 fresh 通过；所有大集合 exact ID 公开 DELETE 204/GET 404。
- `ISSUE-43 / CONCUR-01 / BROWSER-01`：三浏览器真实停止控件、AbortController、新旧独立 SSE request、stale guard、刷新复读和上传清理均通过。
- `HIST-01`：opt-in acceptance factory/CLI 创建旧枚举、孤儿关联、JSON array/scalar 四类合法历史形态；当前 PostgreSQL integration、API/DOM 与 cleanup 后逐 ID 404 均通过。
- `MOBILE-02`：390×800 的 Offer、Knowledge、Studio、Publish、Report/Simulation 完成提交、失败/幂等、刷新和清理，主 fixture 四个公开详情 GET 均 404。

### 保持阻塞与解除条件

- `SHELL-03`：Feedback 200 但 `enabled=false`。解除条件是用户授权并提供不会向真实外部邮箱投递、可清理的 sink。
- `SET-09`：账号为 3 unverified + 1 expired。解除条件是用户授权且亲自完成合法登录/验证；自动化不得代扫码或创建 TaskRun。
- `PUBLISH-02`：没有当前 verified 账号和合法可审计 draft 前置。解除条件是合法事实已存在且用户授权；不得合成 remote ID、`completed` 或平台发送。

### 最终门禁与副作用

- 当前容器 API/Nginx/PostgreSQL/Oransim 运行；真实 cookie、fresh `acceptance-` fixture。
- 后端目标显式 SQLite `19 passed / 3 skipped` 与 HIST PostgreSQL integration `1 passed` 分账；前端静态 `153 passed`、typecheck 通过。
- live/doc OpenAPI `218 paths / 276 schemas` 且 canonical equal；OpenSpec strict、diff check 通过。
- 当前审计窗口没有 `platform.account.*`、`publish.external.*` TaskRun；fresh run TaskRun/PublishingJob residual 为 0。未调用平台登录/验证/草稿/发送、未调用 DAM。
- 最终 PostgreSQL 只读审计中，最新 BROWSER/Knowledge/Paging/HIST/MOBILE 的 KOL、Thread、Knowledge、Creation、Asset、精确 PublishingJob、legacy Creation 和 TaskRun 计数均为 0。
- 未 archive、未 commit。

## 2026-07-31 ISSUE-48～58 Content-owned supersession

本节替代本报告对 ISSUE-48～58 的当前 Content-owned 裁决，但不改写其历史发现。当前子集为 `10 通过 / 0 失败 / 1 阻塞`：ISSUE-55 已以当前构建完成 fresh Chromium/Firefox/WebKit 强刷；只保留 ISSUE-57 real-only 三控件的可用三浏览器键盘证据阻塞。

### 当前通过

- ISSUE-48～52：fresh 独立 worker/readiness、canonical probe、dam_real legacy 409、工坊 integration-status 分支、production MCP token-required 的实现与定向测试通过；真实 D/C provider 仍未执行。
- ISSUE-53/54：最新 disposable Creation `2418a8cf-2a7d-4086-8e7d-20e8a2b6d276` 由真实 UI 点击“开始仿真”，failed review `7fd6b0dd-1a9a-4598-bf68-9c6e2aa5cd13` 绑定唯一 TaskRun `fc405491-c5e3-4e03-9b7b-9f63e69c3778`（2/2）；PATCH 为 `xhs` 后点击“重新评审”得到 completed review `7b741f81-7e37-4191-aefb-f891e711a4c0` 与唯一 TaskRun `57f289e6-e2b0-4a00-8547-98a153e1dc86`（1/2）。活动期重复 POST 返回同一重试 review，刷新终态一致。公开 DELETE 204、exact GET 404，DB Creation/review/TaskRun=0，UI 消失；无直接 DB cleanup。
- ISSUE-56/58：card/控件复用现有组件；`/login`、`/content`、`/content/publish` SSR 标题分别为“登录/内容工坊/发布中心 | 钱言AI”，发布中心客户端进入和三次刷新一致。
- ISSUE-55：当前构建 fresh Chromium 148、Firefox 150、WebKit 26.4 的 login 13 个、settings 21 个 HTML 引用 chunk 每引擎全部 200，signin 均为 200；冷启动、健康后重启、宿主 build 后强刷未出现 chunk 404。`docker compose restart` 在 frontend health 前有瞬时 502，healthy 后恢复且 asset 集合一致，诊断为 readiness 窗口而非 Next 产物混装。
- CAP-GATE-01～04：前端 static 9/9 与后端 operation-scoped status/fail-closed 回归通过；当前 cookie status、发布账本均 200，发布历史和 Content/策略仿真本地链路可用。real-only 审核/素材/成片及状态失败联合浏览器路径继续随 `[B-DAM]` 阻塞，不把 compat 当 real。

### 当前阻塞

- ISSUE-57：实现/静态语义已有 focus/active/selected/disabled；compat 不渲染 real-only 加入/选择/引用控件。当前 in-app Browser 键盘注入对基线侧栏按钮也只 focus、不 activation，无法形成应用真实通过或失败证据。解除条件为 `[B-DAM]` real 前置及可用的 Chromium/Firefox/WebKit 键盘 harness。

### 门禁、环境与清理

- 最终 fresh 门禁为 backend `364 passed / 8 skipped`、本轮 Creation/Strategy 定向 `39 passed`、既有 DAM/security `71 passed`、frontend static 9/9、typecheck、26-route build、OpenAPI `223/296` exact、strict validate 3/3 与 diff check 通过。全量首次使用过深 basetemp 产生一个文件路径失败，默认/C:\tmp 又受 sandbox/ACL 阻断；改用 worktree 内短临时根后 364/8 全绿，故该过程记 harness 诊断而非代码失败。
- Content 触及 lint `0 error / 1 warning`；全仓 `9 error / 18 warning`，9 error 全部属于 DAM-owned `[B-DAM-UI]`。mypy 8 个核心源文件、OpenAPI `223 paths / 296 schemas` canonical exact、三个 strict validate 均通过。
- base Compose 当前挂载 `content_pgdata` 和 `frontend_next`。一次未显式 `-f` 的重建自动叠加开发 override，临时挂空 `dev_pgdata`；原卷未删除/改写，恢复后用户 22，fixture 清理前 Creation 11。该环境偏差不计产品失败。
- 历史只读 orphan 基线为 `1343 review / 3 creation TaskRun`；本轮未扩大、未直接删除。此前 4 个及最新 1 个 disposable Creation 的精确子资源当前均为 0，公开 GET 404。
- `[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]/[B-DAM-UI]`、真实 callback、D/C 流量、G3～G5 保持 blocked；未 archive、未 commit、未制造 remote ID/素材/成片/compat real success。
