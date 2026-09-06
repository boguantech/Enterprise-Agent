# 内容工坊 / 发布中心前端实现审计清单

审计日期：2026-07-05
审计 worktree：`C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters`
分支与基线：`feat/submit-adapters` @ `eb3cb2c`

## 1. 审计结论

当前 OpenSpec 文档变更 `restructure-content-workshop-and-publish-center` 已完成并通过严格校验；当前未提交前端 diff 已覆盖主要页面信息架构、命名、设置页账号区、发布中心弹窗和 API helper，但还不能视为完全验收通过。

核心阻断项有三类：

- 真实浏览器运行栈中 `/api/v1/platform-accounts` 与 `/api/v1/publishing-executors/capabilities` 返回 404，导致发布中心与设置页的真实平台账号 / executor 能力接线不可用。
- `pnpm -C frontend lint` 失败，其中本次触碰的 `content/page.tsx`、`layout.tsx` 存在 React hooks 规则错误。
- 发布中心列表层仍把 `脚本` 展示为可配置发布，并给出“可发送至草稿”的业务暗示；虽然弹窗提交按钮会禁用，但列表层语义不符合“脚本仅展示、不可发布”的 spec。

## 2. 已验收通过

- [x] OpenSpec 文档任务完成：`openspec status --change restructure-content-workshop-and-publish-center --json` 显示 proposal/design/specs/tasks 均为 done。
- [x] OpenSpec 严格校验通过：`openspec validate restructure-content-workshop-and-publish-center --strict`。
- [x] `/content` 页面主标题已统一为 `内容工坊`，侧栏入口已使用 `内容工坊 / 发布中心`，旧的 `发布管理 / 发布编排 / 发送队列` 未在当前前端源码中作为主口径出现。
- [x] `/content` 已按目标拆出 `创作列表 / 发布前确认 / 审核队列`，并展示 `草稿 / 待审批 / 审批驳回 / 待发布 / 已发布` 等业务态。
- [x] `去发布` deep link 已包含 `content_id` 与 `default_platform`，入口能从内容工坊跳转到发布中心。
- [x] `/content/publish` 主标题已统一为 `发布中心`，默认 tab 为 `可发布内容`，并有 `发布历史` 切换。
- [x] 发布中心没有继续暴露新增 channel、创建内部发布任务等旧编排台主入口；平台账号和 channel 配置收拢到设置页。
- [x] 设置页已有 `平台账号`、`审批/通知渠道`、账号 login/verify 任务按钮与执行器能力读取入口。
- [x] 发布弹窗已包含平台、账号、定时、发送方式、只读审核产物预览和二次确认；默认发送方式为草稿。
- [x] 直发按钮按账号权限、平台能力、公众号 `api_token` 条件禁用；后端仍需做强校验。
- [x] 证据抽屉和内容表现抽屉已经放在发布中心历史区域。
- [x] `publishApi` 继续通过 `contentApi` 调用 `/api/v1/*`，未新造 `/api/v1/content/*` 前端路径。
- [x] 静态测试通过：`publish-executors-static.test.mjs`、`content-real-wiring-static.test.mjs`、`mock-style-copy-static.test.mjs`。
- [x] TypeScript 通过：`pnpm -C frontend typecheck`。
- [x] 目标 Playwright 验收通过：`content-reachable-acceptance.spec.ts` 中 `sidebar reachable Content pages load without application errors` 与 `Creation review and publish queue APIs are reachable on default stack` 通过。
- [x] `git diff --check -- frontend openspec docs` 无 whitespace error。

## 3. 未完成 / 不符合预期

- [ ] P0：真实浏览器运行栈接口不一致。
  - 证据：在已登录浏览器访问 `/content/publish`，`GET /api/v1/platform-accounts?...` 返回 404，`GET /api/v1/publishing-executors/capabilities` 返回 404。
  - 影响：发布中心显示“平台账号读取失败 / 执行器能力读取失败”，设置页显示“发布配置加载失败”，无法完成真实平台账号配置、账号读取、直发能力判断和后续执行器提交验收。
  - 代码现状：源码中存在 `apps/api/content/app/api/platform_accounts.py`、`apps/api/content/app/api/publishing_executors.py` 与 router 注册；当前运行容器需要重建 / 迁移 / 对齐到该 worktree。

- [ ] P0：lint 未过。
  - 命令：`pnpm -C frontend lint`。
  - 本次触碰文件中的阻断错误：
    - `frontend/src/app/(dashboard)/content/page.tsx:904`
    - `frontend/src/app/(dashboard)/content/page.tsx:912`
    - `frontend/src/app/(dashboard)/content/page.tsx:918`
    - `frontend/src/app/(dashboard)/layout.tsx:97`
  - 影响：当前 diff 还不能按前端质量门禁合并。

- [ ] P0：`脚本` 内容在发布中心列表层仍被表达成可发布。
  - 证据：真实截图中 `脚本` 卡片展示 `待发送`、`审批通过，可配置平台账号后发送至草稿`，且 `配置发布` 按钮可点击。
  - 已做到：弹窗内识别 `selectedIsScript` 后禁用最终 `发送至草稿` 按钮，并提示“脚本内容暂不进入真实发布闭环”。
  - 缺口：spec 要求脚本仅展示、不可发布，列表层也应禁用或改文案，避免用户误以为脚本已可投喂平台。

- [ ] P1：定时字段 UI 存在但当前任何填值都会禁用提交。
  - 代码：`frontend/src/app/(dashboard)/content/publish/page.tsx:302` 将 `scheduledAt` 判为 `scheduledDisabled`，`canSubmitExecutor` 在有定时时禁止提交；提交 payload 也未传定时时间。
  - 影响：spec 中“定时”字段有明确位置和确认语义，但当前实现实际只支持立即发送。若后端暂不支持，应在字段层禁用或改成只读说明，而不是允许填写后再禁用提交。

- [ ] P1：发布历史分类会混入非发布历史对象。
  - 代码：`frontend/src/app/(dashboard)/content/publish/page.tsx:294-295` 把 `approval_status !== confirmed` 的 job 归入 `historyJobs`。
  - 影响：发布历史目标态应承载草稿成功、直发成功、失败、需人工处理等发布执行历史；审批驳回 / 未确认 job 不应和平台回执历史混在一起。

- [ ] P1：发布中心筛选条仍不完整。
  - 现状：发布中心只提供搜索、平台、类型；内容工坊只提供搜索、类型、来源、商品。
  - 缺口：spec 要求统一筛选条至少能表达商品 / 类型 / 策略 / 平台等业务筛选；后端暂缺时允许前端 join 展示，但缺口需要显式保留。

- [ ] P1：发布中心提供 `提交 DAM 审核` 动作，页面职责边界需要再收口。
  - 代码：`frontend/src/app/(dashboard)/content/publish/page.tsx:526-533`。
  - 风险：IA 文档要求发布中心用户主要感知平台、账号、定时、发送方式、状态、回执、证据、成效；DAM 审核是预留接口能力，审批动作主链路在内容工坊。若保留该按钮，需要把它定位为次级调试 / 预留动作，并避免误导为本期强门禁。

- [ ] P1：DAM 状态与证据抽屉可能泄露内部技术态 / 原始 JSON。
  - 代码：`frontend/src/app/(dashboard)/content/publish/page.tsx:499-502` 直接显示 `DAM ${damReview.status}`；`977-989` 直接 `JSON.stringify(damReview / lastError)`。
  - 影响：spec 要求列表与详情优先显示中文业务态，不向前台用户暴露原始英文码、原始响应体或敏感 payload。

- [ ] P2：内容工坊卡片 action 仍有语义小偏差。
  - 代码：`frontend/src/app/(dashboard)/content/page.tsx:269-279` 右上角已有 `去发布`，`341-348` 展开区再次出现 `去发布`。
  - 影响：spec 明确“卡片右上保留去发布”；展开区重复主动作会加重页面复杂度。

- [ ] P2：当前真实截图中发布中心可发布列表出现大量重复 `acceptance roi creation`。
  - 判断：这可能来自历史验收数据，不一定是 UI bug。
  - 风险：若真实数据常见同一 creation 多条 job，发布中心需要更清楚表达“同一 job 重试 / 改定时更新”还是“多条可发布任务”，避免用户误判。

## 4. 浏览器截图证据

- `C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\.agent\audit-screenshots\20260705-frontend-ia\01-content-workshop.png`
- `C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\.agent\audit-screenshots\20260705-frontend-ia\02b-publish-center-stable.png`
- `C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\.agent\audit-screenshots\20260705-frontend-ia\03-publish-config-modal-script.png`
- `C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters\.agent\audit-screenshots\20260705-frontend-ia\04-settings-publish-config.png`

截图读数：

- `内容工坊` 页面整体命名、三个工作区和 `审核队列` 口径正确。
- `发布中心` 页面在稳定态显示平台账号 / executor 能力读取失败，且可发布列表中脚本卡片仍呈现可发布语义。
- 脚本配置弹窗内最终提交按钮已禁用，但列表按钮和卡片文案仍需调整。
- 设置页发布配置区结构基本正确，但受接口 404 影响显示加载失败。

## 5. 已执行校验

| 类型 | 命令 / 动作 | 结果 |
| --- | --- | --- |
| OpenSpec | `openspec validate restructure-content-workshop-and-publish-center --strict` | PASS |
| 静态测试 | `node --test frontend/tests/publish-executors-static.test.mjs` | PASS |
| 静态测试 | `node --test frontend/tests/content-real-wiring-static.test.mjs` | PASS |
| 静态测试 | `node --test frontend/tests/mock-style-copy-static.test.mjs` | PASS |
| 类型检查 | `pnpm -C frontend typecheck` | PASS |
| Lint | `pnpm -C frontend lint` | FAIL |
| Playwright | `pnpm -C frontend exec playwright test tests/content-reachable-acceptance.spec.ts -g "sidebar reachable Content pages load|Creation review and publish queue APIs are reachable" --reporter=line` | PASS |
| 浏览器截图 | 已登录真实页面截图并人工阅读 | PARTIAL，发现运行栈接口 404 |
| Diff whitespace | `git diff --check -- frontend openspec docs` | PASS |

## 6. 建议收口顺序

1. 先对齐运行栈：重建 / 迁移 Content API，使 `/api/v1/platform-accounts` 与 `/api/v1/publishing-executors/capabilities` 在真实容器中返回 200。
2. 修复本次 touched 文件 lint 阻断项，再复跑 `pnpm -C frontend lint`。
3. 调整脚本卡片列表层文案与按钮禁用，确保脚本不会被表达为“可发送至草稿”。
4. 明确定时字段本期语义：若后端未支持，字段应禁用并用稳定文案说明；若支持，则提交 payload 与后端契约要补齐。
5. 收紧发布历史筛选，只展示真实发布执行历史。
6. 翻译 DAM / last_error / manual_required 等内部状态，证据抽屉只展示脱敏摘要和引用。
7. 补充针对平台账号 endpoint、executor capabilities、脚本禁发、定时禁用原因、发布历史分类的前端静态与 Playwright 用例。
