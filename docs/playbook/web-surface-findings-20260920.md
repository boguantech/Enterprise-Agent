# Web 端展示缺陷清单（2026-09-20/21 识图判读）

> 判读口径见 `docs/playbook/web-surface-state-inventory.md` §9.1（R11 单轨：识图 API `deepseek-flash`）。
> 证据产物在 `output/screenshots/2026-09-20/`（该目录已 gitignore，不随仓库分发）。
> **严重度为模型建议，需人工复核后才作为缺陷定论。**

## 0. 覆盖范围与计数

| 项 | 值 |
|---|---|
| 路由级截图（桌面 1440×900，全文页） | 23 张 |
| 识图判读成功率 | **23/23 成功，0 失败**（token 合计 ≈138.7k） |
| 客观缺陷条目 | 51 |
| 主观意见条目 | 41 |
| 严重度分布 | 高 1 · 中 18 · 低 61 |

状态级（214 条）取证由并行分区 Agent 产出，见 §3 与 §7。

## 1. 高严重度

| 路由 | 发现 | 截图 |
|---|---|---|
| `/` | 该页是**营销落地页**，无左侧边栏与中台工作区。若按「统一内容中台」验收则形态不符。**注**：根路由为公开品牌页是设计预期（`frontend/src/app/page.tsx` 注释明写），故此项**不是缺陷**，属判读前提差异。 | `desktop-01-root-landing.png` |

> 修正记录：模型给的这条"高严重度"经查证源码为**设计预期**，不计缺陷。保留在此以说明判读需复核。

## 2. 中严重度（18 条，摘其要）

均可在对应截图中复核。

| 路由 | 发现 | 类型 |
|---|---|---|
| `/content/offers` | **进度条填充长度与数值不成比例**：三张卡片填充长度肉眼近似相同，但数值为 65 / 53 / 57 | 客观·视觉映射 |
| `/content/publish` | **数量口径自相矛盾**（见 §4，已由源码确认为真缺陷） | 客观·功能 |
| `/content/knowledge` | 「+ 添加知识」浅紫底 + 白字，**对比度不足且与禁用态难以区分** | 客观·对比度 |
| `/content/knowledge` | 「提取网页」「批量导入」「提问」三个按钮中灰底 + 白字，可读性低、接近禁用态 | 客观·对比度 |
| `/content/brands` | 配色卡片**显示 3 个色点却只列 2 个色值**，且色值被裁为 `#E8DCC8...` | 客观·信息不完整 |
| `/content/brands` | 渐变卡内白色小字压在黄绿/橙亮区，**对比度低**，句末省略号截断 | 客观·对比度 |
| `/content/image` | 文本域第二行字形**被下边框裁切** | 客观·裁切 |
| `/content/image` | 配置卡片大段空白，与右栏密集内容**垂直空间明显失衡** | 客观·间距 |
| `/content/image` | 主按钮「一键绘制高保真原创配图」白字浅蓝底，**视觉接近禁用态** | 客观·对比度 |
| `/` | 主体到页脚间存在**极长空白**，纵向间距明显不均 | 客观·间距 |
| `/` | 顶部导航辅助小字 / 首屏说明 / 页脚文字**过小且对比度低** | 客观·对比度 |

其余中档条目（`/content`、`/settings`、`/dam*` 等）见 `output/screenshots/2026-09-20/report-P3-route-level.md`。

## 3. 状态级取证（并行分区 Agent）

| 分区 | 状态条目 | 产出 | 报告 |
|---|---|---|---|
| 公开面 + Content 各页 | 见底稿 §4.1–§4.14、§4.9–§4.14 | 截图 + sidecar + 识图 | `report-content.md` |
| DAM + 管理 + 壳层 | 见底稿 §4.15–§4.20 | 截图 + sidecar + 识图 | `report-dam.md` |

计数复核由 `output/census/aggregate.py` 执行，要求 **declared = 214 = 已截图 + 不可达（含原因）**。
该脚本从底稿 §4 机械提取 ID（`\|\s*`([A-Z][A-Z0-9]*-[0-9]{2})`\s*\|`），因此 §4.12 必须逐条写全、不得用通配写法。

## 4. 已由源码确认为真缺陷（功能正确性）

### 4.1 `/content/publish` 数量口径矛盾 + 分页口径错配

**现象**（截图为证）：同屏显示「可发布 **0** 条」、空态「暂无可发布内容」，但底部分页显示「共 **N** 条」
（截图当次为 3；并发写入期间实测 DB 全量为 8，故写 N 以免把变动值当成常量）。

**根因**（源码确证，非判读推测）：

| 显示项 | 来源 | 口径 |
|---|---|---|
| 「可发布 N 条」/ 空态 | `availableJobs`（`content/publish/page.tsx:528-530`） | **客户端过滤后**：`approval_status === "confirmed" && !isExecutionHistory(...)` |
| Pager「共 N 条」 | `jobsPage?.total`（`:1358`） | **服务端全量** jobs 总数，未按 Tab 过滤 |

两个口径并排渲染，用户会认为"有 3 条可发布内容"却看不到任何条目。

**连带**：`Pager` 驱动的 `jobPage` 只作用于**已经过滤后**的列表，因此翻页语义也错乱（翻的是服务端分页的页，显示的却是过滤后的子集）。

**最小修复建议**（供修复 Agent 取舍，本 Agent 不改产品代码）：
1. Pager 的 `total` 改为「当前 Tab 实际渲染集合的长度」，并把服务端分页语义从该列表移除；**或**
2. 保留服务端分页但让「可发布 N 条」也显示服务端口径，并在文案上显式标注两个数字各自的范围。

### 4.2 既有 ISSUE 的一致性核对（不重复上报）

判读中若命中以下既有问题，请在分报告中注明"与既有 ISSUE 一致"，不要新建重复条目：

- `ISSUE-20260920-047` assistant SSE 只回 error
- `ISSUE-20260920-051` `/uploads/*` 在 3005 入口 404（生成图可能图裂）
- `ISSUE-20260920-049` `POST /image-jobs/brief` 稳定 500
- `ISSUE-20260920-050` BRAND-05 合法文件分支无建议
- `ISSUE-20260920-043` `/media-providers` 暴露 `credential_keys`

## 5. 反复出现的模式（跨页共性，供设计侧统一处理）

1. **浅灰小字对比度普遍偏低**：时间戳、字数计数、辅助说明、分组标题、页脚——多页命中。
2. **省略号截断高频**：侧边栏工作空间名（`Integration Test Works...`）、chips、缩略图标签、卡片标题——建议关键字段提供 hover 全称或加宽列。
3. **容器被拉伸造成大段留白**：`/settings`、`/content`、`/content/image` 均出现"左栏随右栏等高拉伸 → 底部大块空白"。
4. **主按钮与禁用态难分辨**：多处白字配浅色底，可点击性被削弱。

## 6. 方法学备忘（避免后续误判）

- **夹具产物不得记为缺陷**：`...?_rsc=...` 的 `net::ERR_ABORTED` 是 Next.js 预取在导航离开时中断。
- **`EmptyCompletion` 不是截图问题**：识图模型是推理模型，密集截图的 reasoning 会先消耗数千 token；
  脚本 `max_tokens=12000`，若仍为空须记为判读失败而非页面缺陷（端点仅暴露 `deepseek-flash`、`deepseek-v4-pro`）。
- **否定句不得计为缺陷**：编译脚本已加 `未发现/未检出/不适用` 过滤——加过滤前客观条目被虚高为 94，加后为 51。

## 7. 状态级缺陷（DAM + ADMIN + 壳层分区，63/66 已取证）

来源 `output/screenshots/2026-09-20/report-dam.md`，夹具 `frontend/tests/states-dam-capture.spec.ts`。
每条都有**可度量读数**（文本 Range rects / 包围盒 / 列宽），非目测。

| # | 位置 | 缺陷 | 严重度 | 可确证读数 |
|---|---|---|---|---|
| D1 | `/admin/users` 状态列 | 徽标内「启用中」**逐字竖排** | 中 | 列宽 73px；文本 Range rects=**3**；整表行高因此 117/101px 两种 |
| D2 | `/admin/users` 操作列 | 「删除」按钮文字**逐字竖排** | 中 | 按钮 43.4×50px；Range rects=**2** |
| D3 | `/admin/users` 表头 | 「CONTENT 权限」**把中文词拆行** | 低 | 表头宽 122px；rects=**2**（「CONTENT 权」/「限」） |
| D4 | `/admin/users` 账号列 | UUID/长邮箱**在词中断行** | 中 | `2f605238-f2f5-4895-a13a-` rects=**2**；列宽 248px |
| D5 | `/admin/users` 失败态 | **请求失败不渲染失败态**，静默降级为「0 个账号」+ 统计卡全 0，可被误读为"真的没有账号" | 中 | `accountsErrorBanner=0`、`redErrorBlocks=0`；同页 fetch 探针 5/5 threw（证明拦截生效）。源码有 `hasError` 分支与「账号管理数据读取失败」文案，但未渲染 |
| D6 | `/dam`、`/dam/videos` 抽屉「关联的拍摄脚本」 | 0 条可选脚本时**无空态文案** | 低 | 两处 `scriptRows=0`，页面仍显示绑定说明句 |
| D7 | 侧边栏工作空间选择器 | 两个同名 Workspace 被截断成**不可区分** | 低 | 下拉两项前 24 字完全相同（`Integration Test Workspace` vs `… · 多租户复验`），截断后无法区分 |

D1–D4 **同源**：列宽分配失衡（账号列 248–348px 偏宽，状态列 69–73px / 权限列 111–122px / 操作列 150–159px 偏窄）。
修复建议统一加 `whitespace-nowrap` + 列宽下限。

### 7.1 识图判读被 DOM 度量**推翻**的项（不得当缺陷上报）

方法论关键点：**视觉判读只作线索，与度量冲突时以度量为准**。

| 视觉报告 | 度量裁决 | 证据 |
|---|---|---|
| 「操作列两个按钮**重叠**，`重置密码` 被 `删除` 覆盖」 | **误判** | 包围盒不相交，间距 8px；`scrollWidth == clientWidth` |
| 「`Workspace 管理员` 字符级截断（`Workspac/e`）」 | **误判** | 该列 `maxLines=1`、不在 `clippedLeaves` 内；只有列内折行 |
| 「表头读成『改编 WORKSPACE』」 | **无法辨认** | 源码实为「改绑 Workspace」，视觉读数不登记 |
| 「标签文字『已售出』」 | **无法辨认** | 视觉自述不确定是「已售出」还是「已授出」，不计入缺陷 |

### 7.2 本轮诚实登记的夹具/环境事项

- **夹具缺陷（已修复）**：初版在 `measure()` **之前**截图，导致 22 张交互态截图实际是**未交互首帧**
  （`DAM-01/04/11/15/SHELL-01` 曾字节级同 md5）。改为「先交互后截图」重跑后唯一图片数 **13/65 → 53/65**，
  余下 12 处重复经逐组核对均为**同一视觉状态的正确重复**。**若在修复前看过截图，需重新取。**
- **`SHELL-09` 写入风险已消除**：`POST /api/v1/feedback` 被 `route.fulfill(204)` 本地答复，服务端零写入；
  该态只证明成功回执的渲染，不代表投递链路可用。
- **DAM-10 / DVID-08 视频预览实测可用**（`videoEl=1` 可播，走短期访问 URL）——与历史上「控件不可用」的记录相反。
- **`/dam`、`/dam/scripts` 无分页器**（列表接口固定 `page_size=100`），故 `DAM-12`、`DSCRIPT-07` 无 UI 可截。
- **`/dam` 上传是隐藏 `input[type=file]` + 系统文件选择器**，页面内无弹层/拖拽区，故 `DAM-11` 四态无 UI 可截。
- **原生英文校验气泡**（`Please fill out this field.`）来自 Playwright 自带 Chromium 未装中文语言包，
  **环境所致，不记产品缺陷**。
- **并发写入确认仍在活动**：两次运行之间 `/admin/users` 账号数 **9 行 → 7 行**，列宽随之漂移。
  所有定量读数以末轮为准；D1–D4 两次测量均可复现。


## 8. 第二轮（隔离栈 + 7 身份）—— A 轴权限态

来源 `output/screenshots/2026-09-21-round2/report-axis.md`（32 张截图 / 32 条 sidecar / 识图 32-0）。
栈：隔离栈 `127.0.0.1:3105`；主栈 3005 全程未访问。

### 8.1 核心结论：权限驱动的「禁用/只读」态**在实现上不存在**

五条证据链（身份实测 + 前端源码 + 后端源码 + 对照排除 + 识图独立确认）：

1. **身份实测**：5 个 Content 页在 `content_user` 下与 `super-admin` 的**可见控件集合逐项相同**
   （按钮清单、启用输入数、disabled 集合三项全同）。`source-user` 拿到**完全可编辑**页面。
2. **前端源码**：`src/app/(dashboard)/content/**` 无任何 `content_role` 分支。
3. **后端源码**：`api/{offers,knowledge,reports,publish}.py` 写接口 **0 处** `require_admin_user`
   （写路由 6/6/18 条）→ `content_user` **可写**。
4. **对照排除**：唯一出现的 disabled 在 super-admin 对照下**同样禁用** → 属数据态，非权限态。
5. **识图独立确认**。

**门禁实际只有三种形态**：整组菜单隐藏、单控件隐藏、整路由拒绝页（**仅当 Content 域未售出时**）。
唯一接近页内限制的是 `SET-10`（Tab 隐藏 + 提示条），属**控件隐藏**而非只读。

### 8.2 ⚠️ 对第一轮结论的修正（本文档自身的错误）

第一轮 §1 与 §7.2 曾把「非管理员」与「整路由拒绝」等同。**实测不成立**：

| 触发条件 | 结果 |
|---|---|
| `content_access_enabled === false`（**该 Workspace 未售出 Content 域**） | 整路由拒绝页 |
| `content_role` 为普通用户，但**域已售出** | **完全可编辑页面——无任何限制** |

即「非管理员」**既不产生拒绝页、也不产生只读页**。触发拒绝页的是**域授权状态**，不是角色。
拒绝页文案（`content-domain-refusal.tsx:22-24`）也因此**归因错误**——它说"请在用户角色页面分配
Content 管理员权限"，但按角色分配根本不影响结果（见 D7）。

### 8.3 A 轴新缺陷（3 条高危，源码已复核）

| # | 严重度 | 位置 | 缺陷 | 源码复核 |
|---|---|---|---|---|
| **D1** | **高** | `/settings` 非超管 | **落地为空白内容面板**：`activeTab` 硬编码 `"credentials"`，该 Tab 对非超管已移除且无回退 | `settings/page.tsx:248-249`、`:1123` **确证** |
| **D2** | **高** | `/dam` | **仅菜单级门禁**：菜单组隐藏但路由可直达，渲染完整外壳（`上传素材`+file input），仅取数 403 | — |
| **D4** | **高** | `/admin/users` | **未按角色守卫**：门禁只判 `content_access_enabled`，**不判角色** → `content_user` 直达控制台外壳 | `admin/users/page.tsx:1224` **确证** |
| D3 | 中 | `/dam` | 门禁失败**英文原文直出**（「DAM access is not enabled」），且被重复渲染两次 | — |
| D5 | 中 | `/admin/users` | 域授权**状态误导**：403 → `?? false` 回落，把**已售出**显示成「未售出」；chip 仍可点，点了还是 403 | — |
| D6 | 中 | 侧栏 vs 页内 | **入口可见、能力不可用**：侧栏 `isAdmin` 含 `workspace_admin`，页内 `canGovern` 只认 `is_global_admin` | `layout.tsx:310` vs `page.tsx:1121` **确证** |
| D7 | 中 | 拒绝页 | 文案**归因错误**（把域未售出说成角色权限问题） | — |
| D8 | 中 | `/content/publish` | 可见差异由 **DAM 绑定**驱动，清单期望的"只读"不成立 | — |

**共性**：三条高危（D1/D2/D4）都是**门禁只做菜单/控件隐藏、没做路由级守卫**，
于是页面能渲染出**空白面板或控制台外壳**，再由 XHR 403 兜底。对用户体验是"页面坏了"，对权限模型是"门在菜单上"。

### 8.4 跨 Workspace 越权探测

`clone-user`/`clone-admin` 四个探测（`/content`、`/content/offers`、`/dam`、`/admin/users`）
**均只看到自己 Workspace 的数据**。**未观测到跨 Workspace 数据泄漏。**


## 9. 第二轮 —— 创作工具生成态（F1 为最高价值发现）

来源 `output/screenshots/2026-09-21-round2/report-studio.md`（17 张 / 识图 17-0）。
栈：隔离栈 `127.0.0.1:3105`。

### 9.1 F1 ｜ SSE 被压缩后缓冲，浏览器端**全程非流式**（客观 · **高**）

**用户可感**：三个创作页（选题/图文/脚本）点生成后，**「思考过程」面板与流式正文从不绘制**——
只看到按钮转圈，然后整段结果一次性出现。

**四条独立测量**：① 页面内 `fetch` reader 探针：67471 字节的流只返回 **2 个 chunk，均在 t=17.687s**；
② 带 `Accept-Encoding` 请求：45 行全部在 **t=26.61s** 出现，响应头 `Content-Encoding: gzip`；
③ **不带** `Accept-Encoding`：**增量到达**（首个 `event: thinking` @**0.43s**）；
④ 不加节流时面板在三种采样方式下均不出现，加 CDP 节流后才出现（窗口 405–605ms）。

**根因（本文档独立复核，比原报告更进一步）**：

| 检查 | 结果 |
|---|---|
| 后端有无 gzip 中间件 | `main.py` 只有 CORS + body-size 两个中间件，**无 GZip** |
| SSE 端点有无防缓冲头 | **已设**：`X-Accel-Buffering: no` + `Cache-Control: no-cache`（`apps.py:209/250/404` 等 5 处） |
| 该头在本拓扑是否有效 | 本栈**无 nginx**（frontend 容器直服）→ 它是 **nginx 指令，Next.js 不认 → 无效** |
| 直连 API vs 经代理 | 直连 `content-length: 447629` **无压缩**；经 3005 代理 **`Content-Encoding: gzip` + `Transfer-Encoding: chunked`** |

**定论**：压缩发生在 **Next.js rewrite 代理**（`compress` 默认开启）。压缩必须先缓冲完整响应体，
故 SSE 流式被摧毁。后端设的 `X-Accel-Buffering: no` **在此拓扑下是无效功**。
**修复面在 `frontend/next.config.ts`，不在后端。**

### 9.2 其余生成态缺陷

| # | 严重度 | 位置 | 缺陷 |
|---|---|---|---|
| **F2** | 中 | `/content/script` 段落扩写 | **扩写后主画布不刷新**：服务端日志确认扩写成功（`refine_sections: len=3478`、DOM 扩写区 1113 字符），但主画布仍显示原始 **185 字**。根因 `getCreationText()` 取 `creation.content\|\|script\|\|body`，而扩写只写 `structured_content.sections` |
| **F3** | 中 | 脚本 vs 文章模式 | **能力不对称**：文章有 `目标字数`（50–5000），脚本同位置只有 `脚本版本`，`word_count` 固定 **180** → 实测正文仅 200 字。两者共用同一端点与组件 |
| F4 | 低 | `/content/image` | **确认第一轮 + 修正**：按钮 `disabled`、force click 无请求、无校验文案（确认）；但按钮左侧有**常驻** `aria-live` 提示「先填写画面描述」——它是**静态引导**而非校验失败文案，第一轮"页面完全无提示"**不准确** |
| F5 | 低 | `/content/topic` | 选题历史**空态仍带「（第 1 页）」**，且区块内无翻页控件 |
| F6 | 低 | 三页商品下拉 | 值被裁切（`acceptance-studio-sim-`）。**多为隔离栈夹具长名所致，不得据此判定主栈真实商品同样有问题** |

### 9.3 识图幻觉审计（重要方法学）

本轮对识图结果做了**必须做的自检**：与「产品真实标签集」交叉核对。

- 真实标签命中 155 次；**不存在的标签命中 37 次**；**12/17 张**判读含产品里根本不存在的导航项
  （`数据看板/内容管理/发布管理/数据分析/帮助中心/风控/v1.0.0`）→ 经源码 grep 复核，**命中 0 个源文件**。
- **根因是截图高度**：按高度分组后分离极干净——**≥3000px 组平均 1.57 处幻觉 / <3000px 组 0.00 处**。
- **结论**：本报告的 F1–F6 **无一条来自识图断言**，全部经 DOM 测量/服务端日志复核。
  识图只用于提示可疑布局与记录「无法辨认」项。
- **对 R11 的修正见底稿 §9.1 结论五（R12）**：判读前**必须把高截图切成视口高度分片**，
  并**必须做幻觉审计**；否则识图结论不可信。

### 9.4 一处重要的"模型误判"记录

识图把「失败提示与结果画布空态并存」判为**状态矛盾**。实际这是「本次生成没有结果」的正确表达，
两区块语义不冲突 → **属模型误判，不记缺陷**。


## 10. 第二轮 —— 发布/仿真/助手/品牌/知识/登录等（分区 `rest`）

来源 `output/screenshots/2026-09-21-round2/report-rest.md`（19 张 + 3 证据帧 / 识图 18-19）。
目标 19 = 已取证 **16** + 确认不存在 **3**。写操作逐条记录于 `seed-rest.json`（端点 + 对象 id）。

### 10.1 SSE 缓冲缺陷被**独立复现**（与 §9.1 F1 同一根因）

这是本轮最强的一条证据：**两个分区、两套不同方法、指向同一缺陷**。

| 分区 | 测量方法 | 结果 |
|---|---|---|
| `studio` | 页面内 `fetch` reader 探针 | 67471 字节的流只返回 **2 chunk，均在 t=17.687s** |
| `rest` | `fetch` 包裹 + `requestAnimationFrame` 采样 + CDP 节流 | 知识问答 **2 chunk / 1 ms**（长问题 4 chunk / 13 ms）；助手 **2 chunk / 9 ms**；60 s 内面板 **0 帧**；CDP `downloadThroughput=2000` **无效** |

`rest` 分区还给出了**React 层因果**：整个 SSE 在同一宏任务内投递 →
`setThinking(...)` →（`thinking_done`/`result`）`setThinking("")` 在**同一批处理**内完成 →
中间态从未提交 → 组件 `if (!visibleText) return null`。这解释了为什么"后端在流式、前端看不见"。

**影响面**：`TOPIC/ARTICLE/SCRIPT-05`、`KNOW-05`、`ASSIST-05` —— 即**全部"思考过程"面板**。

### 10.2 其余缺陷

| # | 严重度 | 位置 | 缺陷 |
|---|---|---|---|
| D2 | 中 | `/content/strategy-simulations` | **同卡片状态语义自相矛盾**：按钮「仿真进行中」+ 正文「已提交」+ 胶囊「等待执行」。按钮由 `reviewInFlight` 驱动、胶囊由 `reviewStatusLabel[pending]` 驱动（`page.tsx:389,396,412-414`） |
| D3 | 中 | `/login` | **中英混排**：标题中文，字段标签/按钮/错误/页脚全英文（`Email Address`、`Sign In`、`Incorrect email or password`、`Powered by Next.js & Tailwind CSS.`） |
| D4 | 低 | `/content/publish` | 长标题**双重截断**：96 字 → DOM 83 字（`summarize(80)`）+ `line-clamp-2`，六处复用且无 tooltip |
| D5 | 低 | `/content/offers/[id]` | 素材抽屉**遮挡列表**，文件名无省略号截断（`round2-clip.mp`） |
| D6 | 中 | `/content/brands/[id]` | 语调建议合法 `.txt` 走**失败分支**（与 `ISSUE-20260920-050` 一致，不重复上报） |

### 10.3 三条「确认不存在」的因果链（完整可复核）

| 状态 | 因果链 |
|---|---|
| `PUBLISH-04` 效果抽屉 | 渲染条件要求 `remote_refs.actual_metrics.content_performance` 为对象 → 唯一写入口 `PATCH /publishing-jobs/{id}/metrics` 要求 `external_execution.status ∈ {user_confirmed_sent, completed}`（`publishing_service.py:905-906`）→ 该字段只能由执行器产生，而 `publishing-executors/capabilities` 返回 **`enabled:false, real_runner:false`** → 三次 PATCH 均 409 → **按钮计数恒为 0** |
| `PUBLISH-05` 确认弹窗 | 弹窗只由「创建草稿」打开，该按钮受 `canSubmitExecutor` 约束 → 需账号 `verified` **且** `capabilities.enabled` → 两道门独立为假：`platform-accounts/{id}/verify` → task **failed**、`browser-gateway/probe` → `{"ready": false}`、三账号全 `unverified`、`capabilities.enabled=false` |
| `LOGIN-03` 未初始化态 | 需未初始化库；隔离栈与主栈共用实例且另有并行 Agent，禁止删库 → 不构造。源码判据 `login/page.tsx:67-69`、`:136` 已记录，证据帧给的是**反证** |

### 10.4 既有 ISSUE 核对（重要）

| ISSUE | 本轮观察 | 建议 |
|---|---|---|
| `ISSUE-20260920-047`（assistant SSE 只回 error） | **不可复现**：实测 `thinking×302 / token×129 / tool_start / tool_end / answer_done / done`，正常出答案 | **复核后可关闭**，不新开条目 |
| `ISSUE-20260920-050`（BRAND 合法文件无建议） | 一致 | 核对完成 |
| `ISSUE-20260920-049 / 051 / 043` | 本轮未涉及 | — |

### 10.5 又一处识图限制

`ASSIST-05.png` 识图返回 **HTTP 400**（长图 1.0 MB **超出端点大小限制**，重试仍 400）。
该 Agent 改用客观 DOM 证据确认，并**明确声明"未声称看到该截图内容"**——这是正确的处理方式。
**约束补充（R12 第 4 条）**：识图输入存在**体积上限**，超大整页截图需分片或降分辨率后再送。


## 当前运行容器复核（2026-09-28）

> 本节由当前运行的 `reset-unified` 容器通过 Playwright 直接访问
> `http://127.0.0.1:3005` 后原地更新。截图继续覆盖既有
> `output/screenshots/2026-09-20/` 证据文件，未创建新的版本化截图目录。
> 本次浏览器视口为 `390×800`，属于补充性窄屏检查；正式视觉验收仍按 R9 使用 `1440×900`。

### 复核范围

- `/`、`/login`
- `/settings`
- `/content`、`/content/offers`、`/content/brands`、`/content/knowledge`
- `/content/assistant`、`/content/kols`、`/content/reports`、`/content/videos`
- `/dam`、`/dam/scripts`、`/dam/videos`、`/dam/audits`
- 共 15 个路由；每个路由均重新覆盖对应窄屏截图。

### 当前测量结论

| 检查项 | 结果 | 证据 |
|---|---|---|
| 页面级横向滚动 | **未发现** | 所有 15 个路由 `scrollWidth=390`、`clientWidth=390`，`overflow=false` |
| Landing 页面内容轨道 | **存在设计性超宽元素** | `/` 的 marquee 轨道约 4016px；其外层 `overflow:hidden`，不造成页面横向滚动，属于轮播实现而非页面溢出 |
| Auth/dashboard 字体体系 | **存在明确字体体系差异** | `/` 使用 Figtree/Noto Sans SC/JetBrains Mono；`/login` 与 dashboard 使用 `ui-sans-serif / system-ui / PingFang SC / Microsoft YaHei` |
| Dashboard 同类标题/按钮 | **当前路由间一致** | `/settings`、`/content`、Content 子页、DAM 页的 H1 多为 24px/32px，按钮多为 16px/24px；assistant 的 H1 为 16px/24px，需按其页面层级单独解释 |
| 当前页面截图错误态 | **未发现 5xx** | 15 个路由 `failedResponses=0` |
| 浏览器控制台 | **1 个 401** | 当前审计捕获到 `Failed to load resource: the server responded with a status of 401 (Unauthorized)`；需结合请求 URL 进一步定位，不能作为页面崩溃结论 |
| 窄屏裁切检测 | **检测器发现若干边界框超出** | Dashboard 主要是隐藏侧栏 `left=-256/right=0`；Landing 主要是 marquee 轨道。它们未产生 `scrollWidth` 溢出，不应直接登记为页面溢出缺陷 |

### 当前确认的 UI/UX 问题

本轮只确认了数据与布局事实，没有在当前容器中确认新的页面崩溃或页面级横向滚动。
历史证据中仍有已登记问题，包括：

- `/content/publish` 可发布数量与分页总数口径不一致；
- `/content/knowledge` 多个按钮对比度不足；
- `/content/brands` 色点与色值数量不一致、色值裁切；
- `/content/image` 文本域文字被下边框裁切；
- `/admin/users` 表头与长邮箱/UUID 换行问题；
- `/admin/users` 请求失败时可能静默显示为 0 个账号；
- `/content/strategy-simulations` 状态文案可能互相矛盾；
- `/login` 存在中英混排；
- `/content/publish` 标题存在双重截断；
- `/content/offers/[id]` 抽屉与长文件名显示问题。

这些历史问题没有在本轮窄屏复核中逐项重新触发，因此继续保留为“已有证据问题”，不冒充本轮新发现。

### 证据文件

- 当前 Playwright 测量：`output/screenshots/2026-09-20/current-ui-audit.json`
- 当前覆盖截图：`output/screenshots/2026-09-20/narrow-*.png`
- 本节文档：`docs/playbook/web-surface-findings-20260920.md`

截图未纳入版本控制；只更新现有证据文件与文档。
