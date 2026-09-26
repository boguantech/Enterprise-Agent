## Why

对前端 Web 面的验收目前只有"路由可达"这一层：23 个路由能打开、无 console error、无横向溢出，都已实证。
但用户真正要看的是**每一个页面在每一种交互状态下的实际展示**——抽屉打开、下拉展开、Tab 切换、填入文字与图片、
组件在各业务色变体下的样子，以及这些截图里肉眼可见的 UI/UX、设计展示、功能缺陷与显示不全。

当前差距是实测量的（见 `docs/playbook/web-surface-state-inventory.md` §5）：
215 条"页面 × 状态"条目中，只有 **23** 条（各路由首屏）有截图，**192 条未取证**；
动态详情路由 2 个未截图；多身份权限态一条未取。
换句话说，现有截图覆盖的是"页面存在"，不是"页面完整状态"。

本轮（2026-09-20）按用户裁决**只建立清单与计划、不做全面取证**（R1），
把范围锁在 **Web 桌面端**（R4：app 客户端与窄视口不纳入本轮），
把"每种状态"从口号收敛成可执行、可计数的层级（§3 五条状态轴），供后续子 Agent 逐条执行。

## What Changes

- 新增事实底稿 `docs/playbook/web-surface-state-inventory.md`：页面普查表（25 路由）、215 条状态清单、
  五条状态轴定义（数据态/权限态/交互态/表单态/视觉态）、环境与可复用 seed 数据、已知问题、待澄清项。
- 新增状态级截图驱动：把既有路由级 `frontend/tests/page-census-screenshots.spec.ts` 扩展为
  按状态 ID 驱动（点击/展开/填表/上传/切身份），截图名即状态 ID。
- 新增 vision 判读流程：对每张截图产出**客观缺陷**（溢出/截断/重叠/对比度，可由像素与 DOM 度量证实）
  与**主观意见**（美观、工整、间距），两类分区标注，主观项不作为缺陷定论。
- 明确与 138 项矩阵的关系：本轮按清单口径独立交付，不注册矩阵 ID、不写 `runs-20260825.jsonl`、不进 §9.11 登记。

## Capabilities

### New Capabilities

- `web-surface-state-inventory`: 约束 Web 端"页面 × 状态"的枚举完整性、截图命名与证据形态，
  以及客观缺陷与主观意见的分区标注规则。

### Modified Capabilities

- `content-browser-acceptance`: 增加状态级（而非路由级）取证要求与截图命名契约。

## Impact

- Docs：新增 `docs/playbook/web-surface-state-inventory.md`；关联 `docs/playbook/browser-click-acceptance-human.md`（不修改其口径）。
- Frontend/tests：扩展 `frontend/tests/page-census-screenshots.spec.ts`；不触碰产品代码。
- 产物：`output/screenshots/<日期>/`（已 gitignore），sidecar JSON 与缺陷清单 Markdown。
- 不新增 API、数据表、客户端请求层；不改 ORM；不引入 mock/fallback。
- 前置依赖：栈健康门槛（§9.1）+ 无并发写入（见底稿 §7 第 3 条）。

## Non-goals

- 不做 138 项矩阵的四态裁决，不注册新矩阵 ID。
- 不做窄视口/app 客户端展示效果（R4）。
- 不修产品代码；缺陷只登记与建议。
- 不在本轮完成 192 条状态的取证（R1：留待后续子 Agent）。
