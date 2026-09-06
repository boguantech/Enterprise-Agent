# 2026-08-24 tested 闭环决策表

## 口径与文件边界

审计分母固定为 canonical ledger 的 106 个 `matrix_id`。本表只裁决当前的 31 个 `tested`：每项下一次记录只能落为 `verified`、`failed` 或因禁止操作的外部前置而落为 `blocked`；不得以历史截图、`GET 200`、可达控件或未执行的写操作续写 `tested`。

每次重放在成功、失败或明确阻塞后立即追加一条 immutable run record，包含 `matrix_id`、run id、实际操作、HTTP、trace、evidence path、owner、failure reason、API/DB 与刷新复读、cleanup。runner 只接收观察结果，不接收 `state` 参数；状态由断言、阻塞前置和清理结果导出。106 行 projection 只取每个 ID 的最新有效记录。global ledger、matrix、playbook 目前是主审计的脏文件；本次用户指令授权将本轮记录即时追加到 `artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl`，但未取得 main-audit projection lease 前不改写 106 行 projection。

Provider-terminal 子集由已在同一工作区真实执行的既有 fixture evidence 投影：runner 读取 fixture 的 run id、HTTP、API/DB/SSE、refresh、cleanup 和 trace 后导出状态，不接受环境变量状态值或历史“通过”。`CANONICAL_MATRIX_IDS` 仅选择本次已完成的 matrix 子集以立即追加 record；未指定时仍运行完整 31 项。

| 文件范围 | 当前 owner / lease | 本 change 动作 |
|---|---|---|
| `openspec/changes/close-content-canonical-audit-failures/**` | 本 change | 可更新 |
| global ledger、matrix、playbook、handover、OpenAPI | main audit | 仅提供 change-local 口径，待 lease 同步 |
| canonical runner、Offer、Asset、Nginx、Compose、现有三处 page-local pager | Content acceptance / runtime；当前均 dirty | 先读当前 hunk；只追加或替换本 change 的最小 hunk，不回滚既有改动 |

## A. 本地确定性操作与安全边界（25 项）

| ID | 实际操作与断言 | 成功 / 失败判定 | owner | 清理或解除条件 |
|---|---|---|---|---|
| `ADMIN-02` | 新建 `acceptance-` 管理员，启用→停用→重置临时密码，刷新和 API 复读 | 状态逐次一致为 verified；任一写入或隔离不符为 failed | Admin UI/API | DELETE 用户→404；不得触碰 Golden 用户 |
| `ASSIST-04` | 用临时 Offer 创建 memory，accept/reject 状态刷新复读 | 状态与 API 一致为 verified；不一致为 failed | Assistant/Memory | DELETE memory 与 Offer→404 |
| `BOUND-04` | 请求退役公开路径并查询本轮 TaskRun | 410/disabled 且 TaskRun=0 为 verified；其他为 failed | API boundary | 无对象 |
| `BOUND-05` | 对本轮触达的 Content 页面做请求/静态 mock-fallback 检查 | 不存在内联 mock 或模拟成功为 verified；命中即 failed | Frontend boundary | 无对象 |
| `BROWSER-01-FIREFOX` | Firefox fresh cookie 登录→`auth/me`→受保护页刷新 | 真实 Cookie 链闭合为 verified；harness 或产品链断裂为 failed | Browser acceptance | 清空本轮 Firefox storage state |
| `BROWSER-02` | fresh Compose 用标准 frontend command 启动，Nginx `/login` 与首个 Next chunk 复读 | 标准命令 build/ready，登录 shell 为 `200/304` 且首个 chunk 可读为 verified；Corepack 固定版本仍不能启动或 5xx 为 failed | Compose/frontend runtime | 不保留手工替代容器；仅停止本轮命名容器；解除条件为固定 pnpm/Node、Corepack 缓存可用并完成同一链路重放 |
| `ENV-01` | Compose API/frontend/Nginx/DB health 与 Golden 脚本预检 | 现有 `/health`、setup-status 与 frontend 均可用为 verified；任一不可用为 failed | Content runtime | 无 fixture；记录容器状态 |
| `KOL-03` | 建两个暂存关系（enabled/disabled），筛选、翻页、刷新 | 服务端过滤和 total/page 一致为 verified；客户端 slice 或错集为 failed | KOL UI/API | DELETE 两个关系/档案→404 |
| `KOL-04` | 对同一唯一键连续保存两次并读取列表 | 仅一个对象且冲突业务化为 verified；重复或 500 为 failed | KOL UI/API | DELETE 唯一对象→404 |
| `MOBILE-02` | 390×800 逐页操作长表单、drawer、pager、错误态并关闭侧栏 | 无横溢出且关闭后不可见/不可聚焦为 verified；任一不符为 failed | Content shell/UI | viewport 复位；无业务对象 |
| `MOBILE-03` | 390×800 点击全部 shipped Content 路由、刷新并测横溢出 | 全部路由与读请求可达且无溢出为 verified；任一路由不符为 failed | Content shell/UI | viewport 复位；无业务对象 |
| `OFFER-06` | 临时 Offer 的素材 Tab：文案 Asset 创建、搜索、刷新、删除 | API/DOM 一致和 DELETE/404 为 verified；错集或残留为 failed | Offer/Asset UI | DELETE Asset、Offer→404 |
| `OFFER-08` | 临时无 BrandKit Offer 打开 brand Tab 并点击真实导航 | 空态与 offer-scoped 读取一致为 verified；硬编码或错误 scope 为 failed | Offer/Brand UI | DELETE Offer→404 |
| `PUBLISH-05` | 只读取合法的 `user_confirmed_sent` 历史，确认无 remote id/再次外发 | 可清理的合法内部历史存在且只读断言成立为 verified；发现 remote send 为 failed | Publish acceptance | 不新建“已外发”事实；无合法对象则 external policy `blocked` |
| `PUBLISH-06` | 对可清理的合法 publish job 打开 history/performance/evidence，保存手工表现、刷新 | 业务字段、保存与刷新一致为 verified；泄露 raw/task/remote 或不一致为 failed | Publish UI/API | DELETE job/Creation→404；无合法 job 则 `blocked` |
| `RBAC-01` | 未认证 + 三个 Golden 角色 fresh cookie 读取 auth/offers/capabilities/settings | 2xx/403 边界与 Workspace 隔离一致为 verified；越权或意外 2xx 为 failed | Auth/RBAC | 只读；清 cookie/storage |
| `SET-02` | API 凭证 Tab 读取/遮罩/刷新 | 只显示 redacted projection，刷新一致为 verified；明文或错态为 failed | Settings UI/API | 无配置写入 |
| `SET-03` | MCP 接入 Tab 读取 token scope、创建临时 token、删除后复读 | scope/删除失效一致为 verified；泄露或残留为 failed | Settings/MCP | DELETE token 后 401 |
| `SET-04` | 单场景覆盖 Tab 请求 scenes 并选择现有场景后刷新 | 2xx 与当前场景解释态一致为 verified；5xx/契约错配为 failed | Settings scene API | 仅恢复本轮已存在值；不写 secret |
| `SET-06` | 发布配置空态/阻断与 check 入口读取 | 未配置真实阻断、无外部调用/TaskRun 为 verified；模拟成功为 failed | Settings/Publish | 无 channel/job；不触发登录/验证 |
| `SET-09` | 点击设置页现有 `发布配置` Tab，读取平台账号 readiness/登录入口安全边界 | unready 阻断且新增 TaskRun=0 为 verified；可绕过或泄露为 failed | Settings/Platform boundary | 不触发外部登录；无会话/task 残留 |
| `SET-10` | 语言与区域 Tab 保存独立 locale→刷新复读 | UI/API 一致为 verified；丢失或污染 Workspace 为 failed | Settings UI/API | 恢复原 locale |
| `SHELL-01` | desktop 折叠/展开与 mobile Close sidebar，检查可见、焦点和 a11y tree | 状态、焦点和 390 宽度一致为 verified；残留可聚焦节点为 failed | Content shell/UI | viewport/storage 复位 |
| `SIM-03` | 建超过现有 page size 的 disposable Creations，搜索/选择/刷新 | server total 与 chooser 全集一致为 verified；client slice 为空/错集为 failed | Simulation/Creation UI | DELETE 全部 Creation→404 |
| `WORK-01` | 临时 Creation 在内容工坊搜索、打开、刷新与统计复读 | 卡片/API/详情一致为 verified；展示演示 id 或错集为 failed | Workbench UI/API | DELETE Creation→404 |

## B. 真实 Provider 终态（6 项）

| ID | 实际操作与断言 | 成功 / 失败 / 阻塞判定 | owner | 清理或解除条件 |
|---|---|---|---|---|
| `ASSIST-02` | 临时 thread 发送无副作用问答，观察 SSE 增量、stop 与失败态 | 协议/终态/刷新一致为 verified；错误冒泡或并发错乱为 failed；无授权 Provider 终态为 blocked | Assistant/Provider | DELETE thread/messages/TaskRun；需允许的 Provider 运行 |
| `ASSIST-05` | 临时 thread 触发既有工具，复读 start/end/result 与最终回答 | 事件顺序和失败业务化为 verified；伪成功为 failed；SSE 失败必须保留 HTTP 与脱敏错误码；无授权 Provider 为 blocked | Assistant/Provider | DELETE thread、Creation/TaskRun→404 |
| `CONCUR-01` | 同一临时 prompt 普通双击、stop、刷新 | 最多一个 stream 且旧流不覆盖为 verified；重复真实流为 failed；无授权 Provider 为 blocked | Assistant/Provider | DELETE thread/messages/TaskRun→404 |
| `KNOW-04` | 临时 Offer/Knowledge 提问，复读 SSE 或准确业务失败 | 真正回答/可解释失败为 verified；假成功/500 为 failed；无授权 Provider 为 blocked | Knowledge/Provider | DELETE Knowledge、Offer、TaskRun→404 |
| `STUDIO-01` | `acceptance-` topic 生成、评分、刷新 | plan/rating 终态一致为 verified；错终态为 failed；无授权 Provider 为 blocked | Studio/Provider | DELETE plan/Creation/TaskRun→404 |
| `STUDIO-05` | image 生成、选择、refine、失败后 retry，复读 lineage | completed/failed/retry 终态诚实且一致为 verified；空资产成功为 failed；无授权 Provider 为 blocked | Image/Provider | DELETE job/Asset/lineage→404 |

## 执行顺序

1. A 组按无写→暂存 fixture→移动端→环境顺序运行；环境或产品断言一经否定立即记录 `failed`，不以旧证据回填。
2. B 组先读取脱敏 Provider readiness；只在现有授权允许时执行。缺少授权或终态即写 `blocked`，不更改外部配置、不发送、不发布。
3. 结束后运行定向/相关测试、OpenSpec strict、typecheck/build/lint；清理认证状态和所有 `acceptance-` ID，最后申请 main-audit lease 同步 projection。

## 2026-08-26 Provider 解阻塞前置

只读 preflight 已确认现有 active LLM 为 Codex-compatible `gpt-5.6-terra`，`has_key=true` 且 approved；两个 Golden Workspace 的既有 LLM authorization 仅声明 `text_llm`，`asset_tagging/vision_llm` scene 未绑定。先以 supplied credential 通过既有 validate API 得到 HTTP `200`，再以既有 Settings API 替换同一 config 的 credential；不创建第二个 config。解阻塞动作仅限：通过既有 Admin authorization API 将现有 LLM 配置的 capability scope 扩展为 `text_llm + vision_llm`，通过既有 Settings scene API 绑定 `asset_tagging/vision_llm`，随后复用既有真实 Provider acceptance fixture。若真实调用仍超时或失败，按实际 HTTP/SSE/TaskRun 终态记录 `failed`，不得改为 mock 或 fallback；若仍缺少授权/终态，保持 `blocked`。
