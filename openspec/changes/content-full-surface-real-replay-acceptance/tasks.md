## 1. 文档与基线冻结

- [x] 复核 `docs/Content/00-AGENT-HANDOVER.md`、`09`、`16`、`17`、`18`、`19` 与当前 `docs/playbook/browser-click-acceptance.md`，标注旧口径和 superseded 记录。
- [x] 将 `acceptance-matrix.md` 中所有条目映射到现有 Playwright 用例、静态测试、前端页面处理器和 OpenAPI path；未映射项建立待执行编号。
- [x] 固定本轮运行栈、worktree、Next/API/Nginx 端口、真实 cookie 用户、Workspace、浏览器视口和时区；禁止复用其他 worktree。
- [x] 建立本轮 `run-id`、`acceptance-` 数据命名空间、前置数据库计数和清理清单。

## 2. 静态与契约预检

- [x] 扫描 Content 主链及设置/管理页的 mock、demo ID、失败后模拟成功、原生请求层、直发/自动化旧入口和私密字段渲染。
- [x] 对照 `docs/Content/api-contracts/openapi-schema.json` 与运行时 `/openapi.json`，记录路径、状态码、请求字段和已废弃 410 行为差异。
- [x] 检查真实 API helper 是否统一复用 `contentApi`/`frontend/src/lib/api/*`，分页/解包/Workspace header 是否一致。
- [x] 生成“代码处理器 → 矩阵 ID → 现有自动化用例”的覆盖缺口报告；此阶段不判业务通过。

## 3. 认证、外壳、设置和权限回放

- [x] 执行 AUTH、SHELL、SET、ADMIN 条目，包含真实 cookie 登录、错误登录、退出、侧栏/Workspace、反馈、所有设置 Tab 和管理员生命周期。
- [x] 设置写入只使用可清理配置；真实平台账号 login/verify、hand-off、扫码和安全验证只读检查，不产生新平台 TaskRun。
- [x] 记录 401/403/422/503/未配置/未就绪分支，确认页面不以静态或 mock 状态掩盖错误。

## 4. Content 主链与数据 grounding 回放

- [x] 执行 WORK、OFFER、BRAND、KNOW、KOL 条目，逐个点击列表、详情、Tab、搜索、上传、保存、绑定、移除、暂停、恢复和删除动作。
- [x] 对每个写入动作完成 `acceptance-` 前缀创建、真实复读、刷新复读和清理；清理失败立即阻断后续共享数据回放。
- [x] 验证 Offer context、Coverage、Knowledge、Assets、BrandKit、Memory、Strategy Unit 在工作室上下文中真实传递，不出现固定业务样例。

## 5. 生成、流式和慢链回放

- [x] 执行 STUDIO-01 至 STUDIO-05，分别验证 Topic、Article、Script、Image 的输入、选项、流式生成、历史、评分/删除、参考图和高级编辑。
- [x] 对 Script 记录 `pending/running/completed/failed`、Creation、TaskRun、Oransim prediction 状态；流无结果或预测失败不得模拟完成。
- [x] 对 Image 记录 brief/poster、template、reference、lineage、refine、delete 以及 thumbnail 404/处理中/失败态。
- [x] 对每条慢链记录实际等待窗口、服务端状态、浏览器最终文案和失败是否产生持久化对象。

## 6. 审核、发布中心与手工反馈回放

- [x] 执行 review-list 真实提交，验证 DAM 兼容期 channel-free `已审核待发送`，没有 `internal_self_review`、隐式 DAM 通过或 500 转成功。
- [x] 执行 PUBLISH-01 至 PUBLISH-04，验证发布中心分层、草稿配置、能力阻断、历史、证据抽屉和私密字段投影。
- [x] 仅在 `acceptance-` disposable job 上执行 PUBLISH-05 至 PUBLISH-07，验证 user confirmation、13 平台目录、手工累计指标、零成本、幂等、单调和无 TaskRun。
- [x] 对真实平台历史 job 只做读取；严禁创建新草稿、人工发送代点、自动公开核验、候选绑定和自动指标抓取。

## 7. Reports、Strategy Simulation 和边界回放

- [x] 执行 REPORT 和 SIM 条目，核验日期/平台筛选、预测 ROI vs 实际 ROI、策略调整、学习状态和零成本样本不进入学习。
- [x] 执行 BOUND 条目，确认 Proposal 退场、Video 排除、DAM 骨架和停用自动化 API 的真实边界，不将范围外计为能力完成。

## 8. 证据、复盘与交付

- [x] 为每个矩阵 ID 填写现有 playbook 固定列“检查项 / 角色 / 结果 / 备注”，结果只能为“通过/失败/阻塞”；明确排除项在备注中写“范围外/边界检查”，并附解除条件或证据路径。
- [x] 对通过项保存页面截图/DOM、脱敏请求、状态码、持久化复读和清理确认；对失败/阻塞项保存真实错误和副作用审计。
- [x] 汇总业务链路断点、与预期不符、mock/fallback 红线、目标模糊和文档冲突；每个问题绑定一个矩阵 ID、复现步骤和建议决策。
- [x] 在所有适用项均有独立证据、所有临时数据已清理、没有未批准外部副作用后，运行 `openspec validate content-full-surface-real-replay-acceptance --strict`，再进入归档前评审。

## 9. AI Provider 独立能力续播

- [x] 定向回放 `ASSET-AI-01`：真实 cookie 上传新生成的 `acceptance-` 图片，记录视觉打标请求、processing job、DB/API/刷新复读、重新识别失败分支和精确 Asset/Offer/文件清理。
- [x] 定向回放 `AI-SCENE-01` 与 `ASSIST-05`：保存并恢复场景 Provider/模型选择，以 disposable Offer/Knowledge/Assistant 线程验证实际 scene/model、tool start/end、工具消息、最终回答或真实失败，不允许 Stub/模拟成功替代 Provider。
- [x] 更新 issue/evidence/playbook/final verify，确认三个 ID 的当期“通过/失败/阻塞”、fixture 删除后缺失、严格 OpenSpec 校验与三维 verify；不 archive、不 commit。

## 10. 未覆盖面扩展与通过项重审计

- [x] 将 `KOL-03`、`KOL-04`、`PAGING-01`、`CONCUR-01`、`RBAC-01`、`HIST-01`、`MOBILE-02`、`BROWSER-01` 写入矩阵、spec、design、issue/evidence 索引，并固定旧结论的 supersession 口径。
- [x] 固定 `KOL-03/04` fresh 真实失败：精确 KOL ID、PostgreSQL/API/浏览器复读、分页/重复提交失败分支、公开 DELETE 与删除后 404/数据库 0。
- [x] 执行 `PAGING-01`：对 Creation、Knowledge、Asset、KOL、Publish、Topic、Image 的多页/筛选/删除末页边界建立 disposable 回放。
- [x] 执行 `CONCUR-01`：对代表性写表单和慢链执行普通双击、重复 payload、stale response，记录幂等/冲突/副作用与清理。
- [x] 执行 `RBAC-01`：使用访客、普通操作员、内容管理员、超级管理员真实 cookie 验证 UI/API/Workspace 组合；不使用 mock token。
- [x] 执行 `HIST-01`：用公开 API/既有 acceptance factory 建立可清理异常形态，或只读历史事实，验证安全读取、失败态与精确清理。
- [x] 执行 `MOBILE-02`：390×800 回放 KOL、Offer、Knowledge、Studio、Publish、Report 的表单/Modal/Drawer/Pager 成功与失败态。
- [x] 执行 `BROWSER-01`：在 Chromium、Firefox、WebKit 独立完成真实认证、列表、disposable 写入、SSE cancel、文件上传和清理。
- [x] 对原 69 个“通过”ID执行证据新鲜度、当前代码/测试映射、运行契约与真实证据重审计；降级任何只剩代码或历史证据的条目。
- [x] 在 80 个 ID 均具备“通过/失败/阻塞”或明确待执行记录、所有 fresh fixture 为 0 后，更新 playbook/final verify 并运行 strict gates；不 archive、不 commit。

## 11. ISSUE-40~43、HIST-01 与 MOBILE-02 显式续补

- [x] 先运行 KOL 末页删除、Knowledge 服务端筛选分页、Publish 101+ Pager 和 Assistant cancel 的现有浏览器用例，保存 RED 结果。
- [x] 为 Knowledge repository/service/API 增加 count/rows 同条件的 `q` 与 `knowledge_type` 过滤回归，再最小实现并更新 OpenAPI。
- [x] 为 KOL 删除末页唯一行增加合法页回退回归，再最小修复 Pager 状态。
- [x] 为 Publish 101+ 数据增加真实 page/total/Pager 回归，再最小接线且保持平台副作用为零。
- [x] 为 Assistant SSE 增加可见停止控件、AbortController、generation stale-response 防护与取消后新请求回归。
- [x] 扩展公开 acceptance factory/CLI，生成并清理旧枚举、孤儿关联和 JSONB array/scalar 合法历史形态；普通 API 安全投影不 500。
- [x] 在当前容器以 fresh `acceptance-` fixture 完成 API/PostgreSQL/浏览器复读、刷新、失败/幂等、公开清理与删除后 404。
- [x] 在 Chromium、Firefox、WebKit 独立回放登录、KOL Pager、Assistant cancel/stale、文件上传与精确清理。
- [x] 在 390×800 完成 Offer、Knowledge、Studio、Publish、Report 的提交/失败/刷新/清理闭环；未具备合法外部前置的动作保持阻塞。
- [x] 复读 `SHELL-03`、`SET-09`、`PUBLISH-02` 的当前阻塞与解除条件，确认未产生外部写入、平台 TaskRun、草稿或发送。
- [x] 更新 acceptance matrix、issue/evidence index、playbook 和 final verify，运行 OpenSpec strict、OpenAPI parity、目标测试、typecheck 与 diff check；不 archive、不 commit。

## 12. 2026-07-30 ISSUE-48~58 决策与重放续补

- [x] 将 18 条 fresh 结果按“通过/失败/阻塞/待决/已解决”统一口径写入现有 acceptance matrix，并区分结果与 CRITICAL/WARNING/SUGGESTION 严重级别。
- [x] 逐项确认独立 worker、probe 规范名、real 审批唯一入口、MCP token、Oransim 来源分流、Creation 子资源删除、frontend Gate、外部 DAM blocker、observability 和 lint 所有权；只增补既有 artifacts。
- [x] 隔离现有 frontend Compose 的 `/app/.next` 构建产物并增加 HTML→chunk health smoke，验证冷启动、重启、宿主另行 build 和三浏览器强制刷新均无静态 404。

## 13. 2026-07-31 Capability gate 与本地能力回归

- [x] 13.1 为 `review_submission_enabled`、`media_reference_enabled`、`finished_video_enabled` 及状态读取失败增加前后端 RED 回归；断言只影响对应控件、原因可见、本地 Content 路由和 CRUD 不受影响。
- [x] 13.2 以当前状态接口和既有 Content 组件做最小实现，禁止新增请求层、DAM 页面或全局禁用开关；更新 CAP-GATE-01~04 的 API/DB/UI 复读与清理证据；真实 real-only 控件和外部流量仍按 `[B-DAM]` 阻塞。
- [x] 将根 Next metadata 统一为“钱言AI”模板并补 `/login`、`/content`、`/content/publish` SSR/刷新/客户端跳转标题回归；不以 DOM effect 建第二状态层。
- [ ] 消费 `implement-content-side-dam-integration` 与 `fix-content-workshop-studio-replay-gaps` 的修复结果，使用 fresh disposable fixture 重放 ISSUE-48~58 中所有 Content-owned 项，记录 API/PostgreSQL/UI/三浏览器/键盘/移动端复读与精确清理。
- [x] 保持 `[B-DAM]/[B-ID-DATA]/[B-SECRET]/[B-OBS]/[B-DAM-UI]` 和 G3～G5 为 blocked，逐项记录 owner/解除条件；DAM 未完成时不得创建真实 callback、remote ID、素材/成片或跨租户成功证据。
- [x] 更新 playbook、issue/evidence index、verify report 和 handoff，运行三个受影响 change 的 strict validate、OpenAPI parity、定向测试、typecheck/build、Content lint 子门禁与 diff check；不 archive、不 commit。
