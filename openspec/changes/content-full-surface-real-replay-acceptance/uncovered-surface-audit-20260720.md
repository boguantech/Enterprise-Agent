# Content 未覆盖面扩展审计与真实回放（2026-07-20）

## 裁决

本轮没有重用既有 72 ID 的通过证据，也没有修复实现。当前代码、真实 cookie、当前 worktree 容器与 PostgreSQL 上新增执行了两个此前未独立编号的 KOL 分支，二者均真实失败：

1. 停用档案过滤发生在服务端分页之后，第一页可显示“暂无符合条件的达人档案”，但停用档案实际位于后续页。
2. 档案保存按钮允许在首个请求未完成时重复提交；首个请求 201 后弹窗关闭，第二个请求因唯一约束返回 500，用户看不到该失败。

现有 `KOL-01` 明确包含“过滤、创建”，所以应立即从“通过”重开为“失败”；既有 72 ID 的暂定裁决由 `69/0/3` 下调为 `68 通过 / 1 失败 / 3 阻塞`。建议再在 `fix-content-workshop-studio-replay-gaps` 中把两个条件分支拆为 `ISSUE-38/KOL-03` 和 `ISSUE-39/KOL-04`，避免一次基础 CRUD 继续掩盖分页与并发。本轮不自动创建 change、不修改 tasks、不 archive、不 commit；其余 71 ID 没有在本轮全量重放，因此不把既有通过证据描述为“本轮通过”。

## 运行基线

| 项目 | 当前事实 | 判定 |
|---|---|---|
| Worktree | `C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters` | 当前 |
| API / Nginx / PostgreSQL / Oransim | `18001 / 18081 / 55443 / 18003` | 当前容器 |
| 认证 | Chrome 当前用户会话完成真实 `signin`，`/auth/me` 200 | 通过 |
| Mock token | 未使用 localStorage token | 通过 |
| OpenAPI | live/doc `218 paths / 276 schemas`，canonical equal | 通过 |
| OpenSpec | `openspec validate content-full-surface-real-replay-acceptance --strict` | 通过 |
| 浏览器项目 | Playwright 配置只有 Chromium | 跨浏览器未覆盖 |
| 外部边界 | 未创建平台草稿、未发送、未恢复 poll/candidate/reconcile/scrape、未调用 DAM mock | 边界保持 |

## 路由 → 页面 → 组件 → 控件 → API → 持久化 → 刷新 → 失败态 → 清理覆盖图

| 路由 / 页面 | 主要组件与控件 | 现有矩阵 | 当前覆盖判断 | 新缺口 |
|---|---|---|---|---|
| `/content` | Creation 卡片、三视图、ReviewListDrawer、分页 | WORK-01~03 | 代码存在；既有测试覆盖 CRUD/送审 | 多页切换、删除导致页码越界、重复送审的 fresh 并发证据缺失 |
| `/content/offers` | OfferCard、创建向导、URL/文件提取 | OFFER-01~03 | 代码与测试存在 | 向导重复提交、上传取消、分页边界未独立编号 |
| `/content/offers/[id]` | overview/knowledge/assets/strategy/brand/memory Tabs | OFFER-04~09、ASSET-AI-01 | 大部分有真实回放 | 每个 Tab 在 390×800、历史异常 JSON 组合、跨 Tab 并发刷新未覆盖 |
| `/content/brands`、`[id]` | BrandKit 列表/详情、颜色、字体、Logo、voice job | BRAND-01~05 | 代码/测试/既有真实回放 | 子资源重复保存与多页资产列表未覆盖 |
| `/content/knowledge` | scope/filter、手工/URL/批量、QA/SSE | KNOW-01~04 | 代码与真实回放存在 | 多页筛选、批量部分成功、重复批量提交、移动表单未覆盖 |
| `/content/assistant` | thread rail、archive/delete、memory、SSE/tool | ASSIST-01~05 | 真实工具与 SSE 证据存在 | 双发送、归档与流并发、跨浏览器取消语义未覆盖 |
| `/content/kols` | profile/relation Tabs、过滤、Pager、两个 Modal | KOL-01~02 | **KOL-01 当前真实失败** | 建议拆出 `KOL-03` 停用分页；`KOL-04` 重复保存 |
| `/content/topic` | TopicStudio、上下文预览、历史/评分 | STUDIO-01 | 代码/测试/真实回放存在 | 多页历史、重复生成、移动端完整路径未覆盖 |
| `/content/article` | ArticleStudio、cover async job | STUDIO-02 | 当前实现和真实完成证据存在 | 刷新与重复 cover 请求竞态未独立编号 |
| `/content/script` | ScriptStudio、批次、TaskRun、Oransim | STUDIO-03~04 | 失败态与高级编辑已有证据 | 批次并发、分页、移动端长表单未覆盖 |
| `/content/image` | ImageStudio、reference upload、history、refine | STUDIO-05 | completed/504 分支已有证据 | 上传取消/模式切换/TTL、移动端及 Firefox/WebKit 文件上传未覆盖 |
| `/content/publish` | 双 Tab、筛选、draft drawer、metrics drawer | PUBLISH-01~07 | 内部 manual loop 有证据 | 真实账号只读前置仍阻塞；历史大分页/并发 drawer 未覆盖 |
| `/content/reports` | 日期/平台筛选、调整抽屉 | REPORT-01~03 | 代码和 fixture 回放存在 | 跨时区日期边界、大分页、移动抽屉未覆盖 |
| `/content/strategy-simulations` | Offer/Creation 选择、refresh review | SIM-01~02 | 代码和 fixture 回放存在 | 重复刷新与 stale response 覆盖未验证 |
| `/content/proposals`、`/videos` | 退场/边界导航 | BOUND-01~02 | 边界覆盖 | 无新增业务能力声明 |
| `/settings` | Tabs、credential/channel/account forms | SET-01~10、AI-SCENE-01 | 真实设置回放存在 | 普通操作员权限组合、重复 activate/delete/save、Firefox/WebKit 未覆盖 |
| `/admin/users` | CRUD、角色、Workspace、启停/重置 | ADMIN-01~02 | 既有管理员回放 | 内容管理员/普通操作员矩阵、并发角色修改、可精确删除测试用户契约缺失 |
| Dashboard / DAM 边界 | 侧栏、反馈、Workspace、DAM skeleton | SHELL-01~04、BOUND-03~05 | Shell Chromium 桌面/390 已覆盖 | Feedback 当前 disabled；DAM 后端不存在；Content 业务页移动与跨浏览器覆盖不足 |

## 当前真实失败

### ISSUE-38 / KOL-01（建议拆为 KOL-03）：停用过滤与分页次序错误

- 路径：`/content/kols` → 达人池 → “仅停用” → Pager。
- 代码：`frontend/src/app/(dashboard)/content/kols/page.tsx:110` 仅把“仅启用”映射为 `active_only=true`；“仅停用”请求 `active_only=false`。`page.tsx:136` 再对当前页做本地 `!item.is_active` 过滤。
- Fixture：20 个 active + 1 个 inactive，全部 `acceptance-uncovered-20260720-1205-*`。
- 页面 1：`GET ...active_only=false&page=1&page_size=10` 200；DOM 为“共 21 条，第 1 / 3 页”及“暂无符合条件的达人档案”。
- 页面 2：同 API `page=2` 200；唯一 inactive ID `8cb82717-4dee-4ac5-b7af-4baf32326053` 才出现。
- PostgreSQL/API：创建后精确对象存在，页面全导航刷新后行为一致。
- 结论：实现失败，不是外部阻塞，也不能由 KOL 基础 CRUD 测试判通过。

### ISSUE-39 / KOL-01（建议拆为 KOL-04）：重复保存产生不可见 500

- 路径：`/content/kols` → 新增达人档案 Modal → 保存。
- 代码：`page.tsx:170` 发起创建，`page.tsx:174` 首次成功即关闭 Modal；`FormActions` 没有提交中状态或 disabled。
- 动作：同一按钮在首个请求 in-flight 时普通点击两次。
- 请求：首个 `POST /api/v1/ai/kol-profiles` 201，第二个同 payload POST 500。
- 持久化：API/PostgreSQL 只有 ID `a992ee39-a134-4003-b05f-cb6c69115670` 一条；第二个请求触发 `uq_kol_profiles_platform_handle` UniqueViolation/IntegrityError。
- 浏览器：首个成功已关闭 Modal，第二个错误不能显示在 Modal 中。
- 结论：没有重复数据，但用户可见语义和 API 冲突映射失败；应返回稳定 409/业务错误并防止并发重复提交。

## 未覆盖路径与建议矩阵 ID

| 建议 ID | 范围 | 必须新增的场景 | 当前分类 |
|---|---|---|---|
| `KOL-03` | KOL profile filter + Pager | active/inactive/all 均由服务端正确过滤后分页；page 1/2、total、空态、刷新一致 | 当前真实失败 |
| `KOL-04` | KOL profile/relation submit | 快速双击、相同 payload、唯一冲突；最多一个对象、无 500、用户可见错误、exact cleanup | 当前真实失败 |
| `PAGING-01` | Creation/Knowledge/Asset/KOL/Publish/Topic/Image 列表 | 21+ fixture、上一页/下一页、筛选重置页码、删除末页最后一项 | 未覆盖 |
| `CONCUR-01` | 所有写表单/慢链按钮 | double click、stale response、重复 PATCH/POST、幂等键或提交锁 | 未覆盖 |
| `RBAC-01` | 内容管理员/普通操作员/超级管理员 | 前端可见性 + 后端 403 + Workspace header 隔离；不能只用管理员 cookie | 未覆盖 |
| `HIST-01` | 历史异常数据 | JSON object/array/null/scalar、孤儿关联、缺字段、过期状态在列表/详情/筛选中的安全读 | 未覆盖 |
| `MOBILE-02` | Content 主业务表单 | 390×800 下 KOL/Offer/Knowledge/Studio/Report 抽屉完整提交与错误态 | 未覆盖 |
| `BROWSER-01` | Chromium/Firefox/WebKit | 登录、SSE cancel、文件上传、sticky/modal/pager 的三浏览器最小烟测 | 未覆盖；当前配置仅 Chromium |

## 测试覆盖批判性复核

| 事实层 | KOL 基础 CRUD | KOL-03 | KOL-04 |
|---|---|---|---|
| 代码存在 | 是 | 是，但组合逻辑错误 | 是，但无提交锁/冲突映射 |
| 静态测试 | `content-pages-static` 只断言 helper 带 `active_only` | 没有分页后过滤断言 | 没有重复提交断言 |
| 浏览器测试 | `content-reachable` 与 `content-partial-capability` 覆盖单次 CRUD/合法 relation | 没有 21+ 混合 active 数据和 page 2 | 没有双击或并发 POST |
| 当前真实结果 | 单次 CRUD 可用 | 失败 | 失败 |
| 外部依赖 | 无 | 无 | 无 |

## 当前阻塞与未覆盖的区别

- `SHELL-03`：`GET /api/v1/feedback/status` 当前 200、`enabled=false`，是当前环境阻塞。
- `SET-09` / `PUBLISH-02`：公开投影中 4 个账号均为 `unverified` 或 `expired`；本轮只读，没有 login/verify/create-draft/send TaskRun，是安全前置阻塞。
- DAM：当前 Content compose 没有 DAM 后端服务；只保留边界结论，不 mock 通过。
- Firefox/WebKit、普通操作员、全业务移动端不是“外部阻塞”，而是尚未建立测试/fixture 的未覆盖面，不应写成通过或阻塞。

## Fixture 清理

- 成功创建 23 个精确 KOL ID；其中首个 inactive 在重建顺序时已先 DELETE 204、GET 404。
- 最终批次 22 个现存对象全部通过公开 `DELETE /api/v1/ai/kol-profiles/{id}` 返回 204，并逐 ID GET 404。
- API 前缀残留 `[]`；PostgreSQL `display_name LIKE 'acceptance-uncovered-20260720-1205%'` 最终计数 `0`。
- 未直接修改 PostgreSQL，未创建 relation、TaskRun、平台账号、草稿、remote ID 或 DAM 对象。
- 脱敏结构化证据：`output/playwright/acceptance-uncovered-20260720-kol-evidence.json`。

## 优先级

### CRITICAL

1. `ISSUE-38/KOL-01→KOL-03`：停用筛选分页会产生第一页假空态和错误 total。
2. `ISSUE-39/KOL-01→KOL-04`：重复保存把唯一冲突暴露为 500，且失败发生在 Modal 关闭后不可见。

### WARNING

1. Playwright 只配置 Chromium；现有 390×800 只覆盖 Shell/Settings/Publish，不能外推到所有 Content 表单。
2. 现有 72 ID 多数以页面级动作聚合，分页、并发、权限组合和历史异常形态没有稳定 ID，测试通过会掩盖条件分支。
3. `content-worker-novnc` 当前容器 health 为 unhealthy；本轮 KOL/API 路径不依赖它，但平台浏览器能力不能据此宣称全绿。

### SUGGESTION

1. 丰富 `fix-content-workshop-studio-replay-gaps`：新增 KOL-03/KOL-04 requirements、后端冲突映射测试、混合分页 Playwright、双击提交 Playwright 与 exact cleanup。
2. 丰富主 acceptance change：加入 PAGING-01、CONCUR-01、RBAC-01、HIST-01、MOBILE-02、BROWSER-01，并把“未覆盖”与“外部阻塞”分列统计。
3. 不在本轮创建新 change。若跨页面分页/并发整改超出 workshop owning change，再提出独立 `fix-content-list-pagination-and-submit-idempotency` change。

## 本轮统计

- 新增业务路径真实回放：`0 通过 / 2 失败 / 0 阻塞`。
- 现有 72 ID 暂定重裁决：`68 通过 / 1 失败 / 3 阻塞`；失败 ID 为重开的 `KOL-01`，其余 71 ID 未做本轮全量重放。
- 运行门禁：真实 cookie、当前栈、OpenAPI parity、OpenSpec strict、fixture cleanup 共 `5 通过 / 0 失败`。
- 当前外部/安全阻塞复读：`3` 个矩阵 ID（SHELL-03、SET-09、PUBLISH-02）；DAM 为域级外部 blocker，不计入 72 ID。
- 新识别但尚未执行的独立覆盖候选：`6`（PAGING-01、CONCUR-01、RBAC-01、HIST-01、MOBILE-02、BROWSER-01），不伪装成“阻塞”或“通过”。
