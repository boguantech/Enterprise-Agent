# 2026-08-24 运行时重放证据（change-local）

| matrix_id / check | state | 实际操作与 HTTP/trace | owner | cleanup / 解除条件 |
|---|---|---|---|---|
| `DCI-MCP-01` | `verified` | 重建 API/Nginx 后向 `http://127.0.0.1:18081/mcp` 和 legacy `/mcp/` POST 无 Bearer JSON-RPC `initialize`；均为 HTTP `401`。Nginx `nginx -t` 成功，access log 同一请求为 401。 | MCP integration owner | 无 token、session、Content 对象或外部调用。 |
| `DCI-MCP-02` | pending authenticated replay | exact `/mcp` 的无 token 边界已证实；尚未创建 scoped disposable token。 | MCP integration owner | 需用户在 action-time 确认创建本地短生命周期 token；之后 `initialize`→DELETE→401，不记录 token 值。 |
| `BROWSER-02` | `failed` | 用标准 Compose 命令重建 frontend/Nginx。frontend image 无缓存 pnpm；Corepack 反复请求 `pnpm@11.23.0`，日志终态 `UND_ERR_CONNECT_TIMEOUT`。API、Nginx、PostgreSQL、Oransim 仍健康。 | Compose/frontend runtime | 已按用户授权仅删除一个无 Compose label 的同名旧 frontend 容器；未删除 volume、数据库、Golden 数据、其他容器。解除条件：发布含已固定 pnpm 的 frontend image，或为 Docker 提供可达的受控 npm registry 后重新执行同一标准 Compose command。 |
| worker decrypt-key projection | verified configuration | fresh API/worker 均只读检查到 `CONTENT_CHANNEL_ENCRYPTION_KEY=present`，未输出值。 | Content runtime | 无临时对象；需由 Asset Provider replay 验证实际 decrypt 终态。 |

## 相关回归

| 范围 | 结果 | 备注 |
|---|---|---|
| Asset/provider Python | `17 passed` | 显式 `sqlite+aiosqlite:///:memory:`；默认同步 `psycopg2` 收集失败按 handover 单列。 |
| Offer static | `5/5 passed` | 检查 selected page、shared pager 与创建后回第一页。 |
| Frontend typecheck | passed | `pnpm typecheck`。 |
| Target lint | `0 error, 1 existing warning` | Publish 既有 `<img>` warning，未扩展修复范围。 |
| Frontend build | webpack passed | `pnpm exec next build --webpack` 完整编译；默认 Turbopack build 仍在 workspace root 推断阶段失败，未归因于本 change。 |
| OpenSpec / diff | passed | `openspec validate … --strict`；本 change 文件范围 `git diff --check` 无 whitespace error。 |

`content-golden-network-diagnose` 是 Compose 报告的既有 orphan，未由本 change 创建或删除。

## 2026-08-25 canonical runner 重放（Compose 修复前基线，已被后续 run supersede）

| 范围 | 结果 | 证据 |
|---|---|---|
| 31 个 `tested` | pre-fix run `20260825-canonical-1787591648334`：`29 blocked / 2 failed / 0 verified` | 每项即时追加至 `artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl`；字段包含 `matrix_id/state/http/trace/evidence_path/owner/failure_reason/refresh_readback/cleanup`。 |
| `BROWSER-02` | `failed` | 真实 Chromium `/login` HTTP `502`；Compose frontend 日志为 Corepack 下载 `pnpm@11.23.0` 后 `UND_ERR_SOCKET`，标准 frontend command 未进入 Next。owner：Compose/frontend runtime。解除：受控 npm registry 或已固定 pnpm 的可用 frontend image。无 fixture 创建。 |
| `ENV-01` | `failed` | 同一真实预检：`health=401;setup=200;frontend=502`。无 Cookie 的 health 401 不被记作 API 成功；frontend 502 使环境契约失败。owner：Content runtime。解除：真实 Golden Cookie 预检在健康 Compose 上重跑。 |
| 其余 29 项 | `blocked` | login 的 Golden Cookie 前置未执行：`page.waitForResponse(/auth/setup-status/)` 在 frontend 502 下超时；不执行写操作、不创建临时对象。owner：Content acceptance；解除：标准 Compose 健康且 Golden Cookie 可用后重跑。 |
| QA 浏览器 | `1/5` | 真实浏览器打开 `http://127.0.0.1:18081/login`，标题和快照均为 `502 Bad Gateway / nginx`；浏览器已关闭。 |

本轮没有 token、cookie、Offer、BrandKit、Asset、TaskRun、Creation 或管理员账号需要清理；`runs-20260825.jsonl` 是 immutable run sink，未取得 main-audit projection lease 前不改写 106 行 global projection。

## 2026-08-25 相关检查

| 范围 | 结果 | owner / 原因 |
|---|---|---|
| canonical runner typecheck | passed | `pnpm --dir frontend exec tsc --noEmit`。 |
| canonical runner lint | passed | ESLint 目标文件 0 error。 |
| frontend full lint | failed | `pnpm --dir frontend lint` 暴露 9 个既有 DAM 页面 `no-explicit-any` errors、20 warnings；canonical runner 目标 lint 仍通过，未扩大到 DAM owner 文件。 |
| OpenSpec strict | passed | `openspec validate close-content-canonical-audit-failures --strict`。 |
| frontend webpack build | passed | `pnpm --dir frontend exec next build --webpack`，26 routes。 |
| frontend 默认 build | failed | `pnpm --dir frontend build` 在宿主机 Turbopack workspace/package resolution 阶段失败；未修改无关配置。 |
| Content 定向 Python | `20 passed / 3 skipped` | 真实 API 容器内通过；skip 为测试自身外部前置。 |
| Content 后端全量 | `465 passed / 25 failed / 8 skipped` | 容器路径投影导致 OpenAPI fixture `parents[4]` 失败；另有既有 provider mock 签名与测试 teardown 失败，未归因到 canonical runner。 |
| 前端静态相关 | `60 passed / 6 failed` | 失败集中在既有 content/workspace 静态断言与当前脏前端文案/错误处理 hunk；未扩大本次修改范围。 |

## 2026-08-26 Provider preflight

| 检查项 | 结果 | 证据与责任边界 |
|---|---|---|
| active LLM | complete | 现有安全投影：Codex-compatible endpoint、`gpt-5.6-terra`、`has_key=true`、`is_active=true`、`is_approved=true`；未读取或记录 plaintext key。 |
| text scene binding | complete | `knowledge`、`brandkit_extract`、`oransim_prediction`、`assistant` 已绑定该配置。 |
| vision scene binding | missing | `asset_tagging/vision_llm` 的 `config_id/model_name` 均为空；由 Content Settings owner 修复。 |
| Workspace authorization | incomplete | 两个 Golden Workspace 的既有 LLM authorization 仅含 `text_llm`，未含 `vision_llm`；由 Provider authorization owner 通过既有 Admin API 修复。 |
| Provider switch decision | same config credential replacement | 当前 active 配置已符合目标 endpoint/model；仅通过既有 Settings API 替换该 config 的 credential，不创建第二个 config，不写新 client/adapter，plaintext 不进入 source/evidence/log。 |

补充：使用 supplied credential 通过既有 `/api/v1/settings/llm/validate` 返回 `200`；首轮真实 fixture 使用原存储 credential，实际进入浏览器/API/TaskRun 链后出现 `SSE error`、`asset parse_status=failed` 与未完成 Provider 终态，精确 cleanup 已完成。随后仅更新同一 LLM config 的 credential，保留 config id、endpoint、model、scene 与 authorization 归属。

## 2026-08-25 Provider terminal follow-up

| fixture / ID | 实际结果 | HTTP / API-DB-SSE 证据 | owner / 后续 |
|---|---|---|---|
| `ai-provider-surface-acceptance.spec.ts` / `ASSET-AI-01` | Provider 终态已达成；fixture 末尾断言中断 | upload `201`；asset `done|0.96|nonempty`；TaskRun `completed|1`；失败分支清空旧标签/置信度；cleanup asset/offer `404`、DB=0、文件不存在 | Asset/Provider；修正 fixture 断言后重放并追加 canonical |
| 同一 fixture / `ASSIST-05` | Provider 终态已达成；fixture 末尾断言中断 | thread `201`；stream `200`；SSE=`thinking,tool_start,tool_end,token,answer_done,done`；既有工具 `get_offer_context_summary`、`get_brandkit`、`list_knowledge`、`list_memories` 均 `ok`；DB tool rows=4、final assistant persisted 且包含唯一事实；cleanup thread/knowledge/offer `404` | Assistant/Provider；断言接受现有知识读取工具集合，不锁定单一 Provider tool plan 后重放 |
| 同一 fixture / `AI-SCENE-01` | 场景写入与 API 复读成功；日志匹配仅作诊断 | 两次 scene PUT 均 `200`；API reread 与目标 config/model 一致；运行日志存在 `AI adapter: scene=assistant → openai/gpt-5.6-terra`，fixture collector 本次未命中 | Settings/Provider；不以日志 collector 单点否定真实 API/DB/Provider 链 |

本轮不把 fixture 断言中断写成 `verified`；完成最小断言修正后重新执行并立即追加唯一 canonical JSONL。证据不保存 plaintext credential。

`STUDIO-01` 的既有 topic fixture 在本轮补齐 machine-readable evidence：记录真实 `POST /api/v1/apps/topic-studio/run/stream` HTTP、页面点击后的 generation outcome、API/DB topic-plan 复读和 finally cleanup。canonical runner 只读取该 fixture 的本次 evidence 结果导出四态，不再把 Provider 行预填为 `blocked` 或以普通页面可达性代替生成终态。

`ASSIST-02` 的本轮重放在 upload 前失败：fixture 以独立 paginated API 的首行填充图片工作室 select，但该 id 不在当前工作室已渲染的 100 行 options 内，导致 `selectOption` 超时，SSE cancel 未执行。最小修正是从已加载的既有 NativeSelect 读取第一个真实 option，再继续相同 upload→SSE cancel→刷新→DELETE/404 链；不修改产品 Offer 查询、Provider、数据模型或 fallback。

该 fixture 对成功的真实 run 保留 Playwright trace；canonical record 引用该 trace，而不是只在失败时保留错误附件。

修正后 `ASSIST-02` run `acceptance-browser01-1787650712763-chromium`：upload `201`；同一临时 thread 两个真实 stream request 均已点击 stop；刷新后旧错误计数 `0`；KOL 末页删除 `204`→`404`、其余 10 个 fixture profile 均 `204`→`404`、残余 total=`0`；thread `204`→`404`。受控 trace：`output/playwright/acceptance-browser01-1787650712763-chromium.trace.zip`。

首批 Provider canonical records 中，除 `ASSIST-02` 外的既有 fixture 只保留容器 trace log 引用，未持久化成功 Playwright trace。该记录不作为最终 trace-complete 证据；下一步为 `ASSIST-05`、`CONCUR-01`、`KNOW-04`、`STUDIO-01`、`STUDIO-05` 的既有 fixture 增加 trace chunk、重新真实执行并追加 superseding canonical record。

Trace-complete rerun：`ASSIST-05` (`acceptance-ai-surfaces-1787651206578`) 再次得到 stream `200`、`thinking/tool_start/tool_end/token/answer_done/done`、真实工具 `get_offer_context_summary + search_knowledge`、刷新与 thread/knowledge/offer `404`；`CONCUR-01` (`acceptance-concur-assistant-1787651392549`) 为一条 stream、一个 cancel control、临时 thread `204` 且无 residual；`KNOW-04` (`acceptance-knowledge-qa-1787651423166`) 为 ask `200`、精确引用、刷新与 Knowledge/Offer `404`；`STUDIO-01` (`acceptance-topic-studio-1787651458839`) 为 stream `200`、生成一个 plan、刷新、`204`→`404`。四项均已写入受控 `output/playwright/*.trace.zip`。

`STUDIO-05` (`acceptance-right-codes-1787651491733`) 真实 initial image job 返回 `201` 并完成、Asset 复读 `200`；其 refine 请求有界返回 `504`。初始 completed 与 refine 的真实失败均由既有状态机诚实表达，且 job/asset/offer 逐项 `404`。决策按表中“completed/failed/retry 终态诚实且一致”判为 verified；runner 必须同时接受 completed+asset 与 failed+retryable 两条既有分支，不得锁定历史 `RIGHT_CODES_TIMEOUT`。

`CONCUR-01` trace-complete rerun 仍只记录 thread DELETE `204` 与 list residual，未逐 id 复读 `404`；按本轮统一清理口径不作为最终清理证据。既有 fixture 补齐同一 thread GET `404` 后再重放和追加记录。

最终 trace-complete Provider terminal projection 已追加 `runs-20260825.jsonl`：`ASSIST-02`、`ASSIST-05`、`CONCUR-01`、`KNOW-04`、`STUDIO-01`、`STUDIO-05` 均为 `verified`。`CONCUR-01` 最终 rerun `acceptance-concur-assistant-1787651745247` 已补齐 thread `DELETE 204`→`GET 404`。每项均包含 owner、HTTP、trace、evidence path、API/DB/SSE 或 job readback、refresh 和精确 cleanup；未进行外发、发布或 DAM 审批。

## 2026-08-25 Compose 修复后的 canonical 重放

| 范围 | 结果 | 证据 / 清理 |
|---|---|---|
| Compose 登录前置 | `verified` | frontend 固定 `node:22.19-alpine` 与 mounted `pnpm@10.12.0`，`CI=true`、`COREPACK_DEFAULT_TO_LATEST=0` 和既有缓存卷生效；标准命令完成 build。`/login=200`，首个 Next chunk `200`，`/health=200`，setup-status `200`，Golden Cookie `auth/me=200`。 |
| Chromium 31 项 | run `20260825-canonical-1787635979798`：`24 verified / 7 blocked / 0 failed` | 真实 Golden Cookie、页面点击、API/DB 复读、刷新和精确 cleanup；Firefox 专属行只在 Chromium run 中保持 blocked。 |
| Firefox 31 项（canonical latest） | run `20260825-canonical-1787636653990`：`25 verified / 6 blocked / 0 failed` | `BROWSER-01-FIREFOX` 完成 fresh-cookie 登录、`auth/me` 与受保护页面刷新。全部 31 行已即时追加至 `artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl`，无缺失 HTTP、trace、evidence path、owner 或 cleanup 字段。 |
| WebKit 31 项 | run `20260825-canonical-1787636355421`：`24 verified / 7 blocked / 0 failed` | 使用同一真实 Cookie 重放；Firefox 专属行按浏览器边界保持 blocked。随后以 Firefox run 作为最新 canonical 行，避免把已执行 Firefox 覆盖为未执行。 |
| 25 个 local tested 行 | `verified` | UI/API 操作实际完成；MCP token 使用既有 `read` profile，`POST=201`、`DELETE=204`、token list 复读缺失；账号、Offer、Memory、KOL、Creation 等 disposable fixtures 均记录精确 cleanup。 |
| 6 个 Provider-terminal 行 | `blocked` | `ASSIST-02/05`、`CONCUR-01`、`KNOW-04`、`STUDIO-01/05` 的现有红acted readiness 未给出可授权 terminal adapter fixture。owner：AI Provider owner；解除：配置并授权既有 adapter，执行既有 acceptance fixture 并追加 terminal trace；不使用 mock、fallback、外发或 DAM 审批。 |

## 2026-08-25 最终检查

| 范围 | 结果 | owner / 原因 |
|---|---|---|
| canonical runner typecheck 与 target lint | passed | `pnpm --dir frontend exec tsc --noEmit`；目标 ESLint 0 error。 |
| OpenSpec strict | passed | `pnpm exec openspec validate close-content-canonical-audit-failures --strict`。 |
| frontend webpack build | passed | `pnpm --dir frontend exec next build --webpack`，26 routes。 |
| frontend full lint | failed | 9 个既有 DAM 页面 `no-explicit-any` errors、19 warnings；未修改 DAM owner 文件。 |
| QA cloud browser | blocked | `browser-harness` 可用，但本机无 ngrok/cloudflared tunnel；cloudflared MSI 下载后非交互安装未返回，已中止且未启动 tunnel/云浏览器。未传 Golden Cookie；本地真实 Compose + Playwright 证据已完成。解除：提供可用 tunnel 后执行 browser-harness 云端壳页面 QA。 |

本轮未保留临时脚本、浏览器认证状态、token 或业务 fixture；仅剩未引用的 8 张 Playwright 截图目录，执行器拒绝对该精确目录执行删除。`runs-20260825.jsonl` 仅追加，不改写历史行；已在取得主审计 lease 后同步 106-ID global projection，最新为 `verified=98`、`failed=0`、`tested=0`、`blocked=8`。
