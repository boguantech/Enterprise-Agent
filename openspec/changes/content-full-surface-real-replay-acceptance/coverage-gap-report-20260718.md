# 覆盖缺口报告（静态预检）

- run-id：`acceptance-20260718-001554`
- worktree：`C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters`
- branch / HEAD：`feat/submit-adapters` / `eb3cb2c8f5f38aa474d992c5b8d459203a11ba89`
- 结论边界：本报告只证明代码处理器、现有自动化和契约的映射关系；不把任何静态命中计为业务通过。

## 静态测试基线

`frontend` 目录运行以下 6 组静态测试，结果为 `48/48` 通过：

```text
pnpm -C frontend exec node --test \
  tests/content-closure-static.test.mjs \
  tests/content-real-wiring-static.test.mjs \
  tests/content-semantics-redline-static.test.mjs \
  tests/mock-style-copy-static.test.mjs \
  tests/settings-wiring-static.test.mjs \
  tests/api-modules-static.test.mjs
```

这只能说明静态断言满足当前测试文件，不能替代浏览器真实请求、持久化复读、刷新复读和清理证据。

## 处理器、矩阵 ID 与现有用例映射

| 矩阵范围 | 代码处理器 / API helper | 现有自动化或静态用例 | 缺口 / 本轮待执行编号 |
|---|---|---|---|
| AUTH-01~04 | `authApi`、`frontend/src/app/(auth)/login`、dashboard layout | `browser-acceptance.spec.ts` 1~3；`content-reachable-acceptance.spec.ts` 默认栈/当前用户 | AUTH-04 头像设置/退出未形成稳定独立用例；需真实 cookie 回放 |
| SHELL-01~04 | `frontend/src/app/(dashboard)/layout.tsx`、`feedbackApi`、`workspacesApi` | partial capability sidebar/feedback；`content-reachable-acceptance.spec.ts` 侧栏 | 多 Workspace 真实切换、13 个入口逐一截图和当前激活态仍缺独立证据 |
| SET-01~10 | `settingsApi`、`publishApi`、`capabilitiesApi`、settings page | `browser-acceptance.spec.ts` 5~11；partial settings probes；settings static | 配置/通道写入、模型列表/连接校验、平台账号安全边界、升级点击和私密字段投影需逐项实回放 |
| ADMIN-01~02 | `adminApi`、`workspacesApi`、admin users page | partial capability admin lifecycle | 需要当前 run 的创建/编辑/启停/重置/停用清理证据，不能继承历史截图 |
| WORK-01~03 | `creationsApi`、`publishApi`、content page/review detail | reachable creation/review；partial creation delete/advanced edit | Creation 筛选/详情/删除、review-list channel-free 兼容态需当前 run 独立记录 |
| OFFER-01~09 | `offersApi`、`knowledgeApi`、`assetsApi`、`strategyUnitsApi`、`brandsApi`、`memoriesApi`、offer detail page | browser offer list/detail/creation；partial offer asset/strategy/memory | Offer 删除入口、上传/解析/重识别、BrandKit logo/suggest-voice、所有写操作复读清理仍缺当前 run 证据 |
| BRAND-01~05 | `brandsApi`、brand pages | reachable BrandKit reads；partial BrandKit CRUD | Logo/主 Logo/文件语气建议需批准 fixture；字体删除和清理边界需复核 |
| KNOW-01~04 | `knowledgeApi`、`appsApi`、knowledge page | reachable knowledge read；partial KB-QA ask/stream | 手工增删、URL/文件提取、batch/infer 失败态和 Assistant 分离需逐项回放 |
| ASSIST-01~04 | `assistantApi`、assistant page | reachable Assistant stream；partial thread/memory lifecycle | 线程归档/删除、memory candidate 状态分支需当前 run 独立证据 |
| KOL-01~02 | `kolsApi`、KOL page | reachable/partial KOL CRUD and relation | 当前 run disposable profile/relation 创建、复读、清理 |
| STUDIO-01~05 | `topicPlansApi`、`creationsApi`、`imageGenerationApi`、`contentApiStream`、四类 studio | reachable topic/article/script/image；partial script advanced edit | 评分/删除历史、慢链状态、流无结果/预测失败、thumbnail 404/处理中需真实证据 |
| PUBLISH-01~04 | `publishApi`、publish page | reachable publish queue；partial channel/job history | 草稿配置、能力阻断、证据抽屉、私密字段投影需当前 run 复核 |
| PUBLISH-05~07 | `publishApi`、manual metric component、publishing executor helper | static `publish-manual-metrics-behavior.test.mjs`；旧 partial delivered-job 用例 | 当前安全口径要求 disposable draft-backed job；没有合法前置事实则阻塞，不得合成状态 |
| REPORT-01~03 | `reportsApi`、reports page、strategy unit drawer | partial reports filters/save；reports static | 零成本不进入 ROI 学习、预测/实际口径和学习状态需真实 API 证据 |
| SIM-01~02 | `strategy-simulationsApi`、strategy simulations page | strategy simulation static only | 页面真实选择/刷新 review、verdict 不阻断发布需浏览器回放 |
| BOUND-01~05 | proposals/videos pages、publishing executor routes、static redline tests | partial proposal/video; publish static | DAM 骨架、旧动作稳定 410/disabled、无 TaskRun 副作用和全链反 mock需真实核验 |

## 静态红线与契约发现

1. `frontend/src/app/(dashboard)/settings/page.tsx` 约 1712~1715 行内存在固定分享 URL，并提供复制动作；需要 SET-01/SET-10 的浏览器证据确认是否直接暴露给普通用户。
2. `frontend/src/lib/request/stream.ts` 的 `authHeaders()` 只构造 `Authorization`，没有复用 `contentApi` 的 `X-Workspace-Id` 注入；Topic/Article/Script/Assistant/KB-QA 等 SSE 链可能跨 Workspace，必须以真实请求头和数据隔离回放确认。
3. `frontend/src/lib/request/core.ts` 与 stream helper 仍读取 `localStorage` 的 `content_token`，虽会拒绝 `mock_` 前缀，但当前验收要求真实 cookie；登录成功不能仅凭该 token 分支判定。
4. `frontend/src/lib/api/publish.ts` 仍暴露 `sync-metrics`、`confirm-public-candidate` 等旧动作 helper；后端/前端是否已从可用按钮退出、旧 API 是否返回稳定 410/disabled，列入 BOUND-04/PUBLISH-03 实回放。
5. 静态 mock/demo 扫描未发现 `mockOffers`、`mockKnowledge`、`mockAssets` 或 `offer_1` 在主链页面中命中；但历史 disposable 数据和运行时错误投影仍需浏览器/数据库证据，不能据此通过 BOUND-05。

## OpenAPI 对照

- 静态契约：`docs/Content/api-contracts/openapi-schema.json`，215 paths。
- 运行时：`http://127.0.0.1:18001/openapi.json`，215 paths。
- path 集合差异：0；method、响应状态集合、参数名称/位置、request body content 类型差异：0。
- 双方均声明唯一 410 响应：`PUT /api/v1/publish/jobs/{job_id}/metrics`。
- Nginx 同源根路径 `http://127.0.0.1:18081/openapi.json` 当前为前端 404；API 真实入口应使用容器 API 诊断地址或产品明确的同源 API 路径，不能把该 404 视为契约缺失。
- 未认证探针访问旧 publishing-executor 动作得到 401，尚未证明已认证用户的稳定 410/disabled；留给 BOUND-04。

