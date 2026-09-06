# Content 浏览器点击验收人类实施手册

> 本手册是唯一人类执行入口。新人按页面链路和 ID 卡片执行，不需要了解实现。
> 机器证据唯一写入 ../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl；该文件只追加，不覆盖、不删除历史行。
> 手册中的“启动参考态”只用于开始前定位；“本次人工执行态”必须由本次操作决定并追加 JSONL，不得把参考态当作结果。

## 1. 全局执行门禁

- 使用当前 fresh Compose、真实 Cookie、真实浏览器点击和现有 Content API/service/contentApi；禁止 localStorage mock token。
- 每个 ID 只执行一个声明的业务操作：点击 -> HTTP/trace -> API/DB 复读 -> 页面刷新 -> 适用的失败/重试 -> 精确清理 -> DELETE/404。
- 禁止真实平台登录、外发、发布、DAM 审批、创建 remote ID；禁止 mock、fallback、预填成功或新增 client/store/DTO。
- Provider、DAM、浏览器 harness 或身份前置缺失时停止写操作，记录 blocked、owner、解除条件和零副作用。
- tested 只表示执行中间态；最终必须收口为 verified、failed 或 blocked。

## 2. 四态判定

| 状态 | 判定 |
|---|---|
| verified | 声明操作已执行；HTTP/trace、API/DB 复读、刷新、适用的失败/重试和 DELETE/404 清理全部成立。 |
| failed | 前置条件可用且操作已执行；目标断言明确失败，保留 HTTP、trace、原因和清理结果。 |
| blocked | 外部/环境/授权前置缺失；停止在边界，不制造业务失败或成功，记录 owner、解除条件和零副作用清理。 |
| tested | 仅用于执行中间记录；存在未完成的真实证据链时不得作为最终结论。 |

## 3. 反馈模板

每项完成后立即复制以下模板，填入本次事实并追加为一行 JSONL；不要填入 Cookie、Token、JWT、Provider key、原始 Workspace/remote ID。

~~~json
{
  "matrix_id": "<ID>",
  "state": "verified|failed|blocked|tested",
  "http": "<method/path/status>",
  "trace": "<trace path or safe trace id>",
  "evidence_path": "artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl",
  "owner": "<responsible owner>",
  "failure_reason": "<empty only when no failure>",
  "cleanup": "<DELETE status, GET 404, DB residual, or read-only zero-side-effect result>"
}
~~~

## 4. 页面链路索引

### 登录、导航与共享壳层

[AUTH-01](#auth-01) · [AUTH-03](#auth-03) · [AUTH-04](#auth-04) · [BOUND-01](#bound-01) · [BOUND-02](#bound-02) · [BOUND-04](#bound-04) · [BOUND-05](#bound-05) · [BROWSER-01](#browser-01) · [BROWSER-01-FIREFOX](#browser-01-firefox) · [BROWSER-02](#browser-02) · [MOBILE-03](#mobile-03) · [SHELL-01](#shell-01) · [SHELL-03](#shell-03) · [SHELL-04](#shell-04) · [WORK-04](#work-04)

### Settings、MCP 与系统边界

[ADMIN-01](#admin-01) · [ADMIN-02](#admin-02) · [AUTH-02](#auth-02) · [DCI-MCP-01](#dci-mcp-01) · [DCI-MCP-02](#dci-mcp-02) · [ENV-01](#env-01) · [ENV-02](#env-02) · [RBAC-01](#rbac-01) · [RBAC-03](#rbac-03) · [SET-01](#set-01) · [SET-02](#set-02) · [SET-03](#set-03) · [SET-04](#set-04) · [SET-05](#set-05) · [SET-06](#set-06) · [SET-07](#set-07) · [SET-08](#set-08) · [SET-10](#set-10) · [SHELL-02](#shell-02)

### 商品、品牌与知识资产

[ASSET-AI-01](#asset-ai-01) · [BRAND-01](#brand-01) · [BRAND-02](#brand-02) · [BRAND-03](#brand-03) · [BRAND-04](#brand-04) · [BRAND-05](#brand-05) · [HIST-01](#hist-01) · [KNOW-01](#know-01) · [KNOW-02](#know-02) · [KNOW-03](#know-03) · [KNOW-04](#know-04) · [KOL-01](#kol-01) · [KOL-02](#kol-02) · [KOL-03](#kol-03) · [KOL-04](#kol-04) · [MOBILE-02](#mobile-02) · [OFFER-01](#offer-01) · [OFFER-02](#offer-02) · [OFFER-03](#offer-03) · [OFFER-04](#offer-04) · [OFFER-05](#offer-05) · [OFFER-06](#offer-06) · [OFFER-07](#offer-07) · [OFFER-08](#offer-08) · [OFFER-09](#offer-09) · [OFFER-10](#offer-10)

### 创作工作台

[AI-SCENE-01](#ai-scene-01) · [ASSIST-01](#assist-01) · [ASSIST-02](#assist-02) · [ASSIST-03](#assist-03) · [ASSIST-04](#assist-04) · [ASSIST-05](#assist-05) · [ASSIST-PI-01](#assist-pi-01) · [BROWSER-01-WEBKIT](#browser-01-webkit) · [CAP-GATE-01](#cap-gate-01) · [CONCUR-01](#concur-01) · [STUDIO-01](#studio-01) · [STUDIO-02](#studio-02) · [STUDIO-03](#studio-03) · [STUDIO-04](#studio-04) · [STUDIO-05](#studio-05) · [WORK-01](#work-01) · [WORK-02](#work-02) · [WORK-03](#work-03) · [WORK-05](#work-05) · [WORK-06](#work-06)

### Reports 与策略

[REPORT-01](#report-01) · [REPORT-03](#report-03) · [SIM-01](#sim-01) · [SIM-02](#sim-02) · [SIM-03](#sim-03)

### Publish 与 DAM 边界

[A11Y-01](#a11y-01) · [BOUND-03](#bound-03) · [BROWSER-03](#browser-03) · [CAP-GATE-02](#cap-gate-02) · [CAP-GATE-03](#cap-gate-03) · [CAP-GATE-04](#cap-gate-04) · [DCI-COMPAT-01](#dci-compat-01) · [DCI-OPS-01](#dci-ops-01) · [DCI-REAL-00](#dci-real-00) · [PAGING-01](#paging-01) · [PUBLISH-01](#publish-01) · [PUBLISH-02](#publish-02) · [PUBLISH-03](#publish-03) · [PUBLISH-04](#publish-04) · [PUBLISH-05](#publish-05) · [PUBLISH-06](#publish-06) · [PUBLISH-07](#publish-07) · [REPORT-02](#report-02) · [SET-09](#set-09) · [SHELL-05](#shell-05) · [UI-01](#ui-01)

## 5. 106 个 ID 独立操作卡

每张卡都必须独立执行。页面路径只用于定位入口；当前状态以本次新追加记录为准。

### 登录、导航与共享壳层

#### AUTH-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实登录表单与初始化状态可见
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：打开登录页并等待 setup-status -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### AUTH-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实后端错误，不跳转、不模拟成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：输入错误密码提交 -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### AUTH-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 signout 后回到登录页
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：点击退出系统并重新登录 -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：退场页明确导航
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：打开 /content/proposals -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：范围外说明页
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：打开 /content/videos -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：disabled/410 and no TaskRun
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：API boundary owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：request retired public path and reread TaskRun boundary -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click Content shell and inspect loaded DOM for inline mock/simulated-success paths -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：浏览器能力独立记录
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：当前浏览器真实登录、列表、CRUD、刷新、清理 -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-01-FIREFOX

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click /content, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：frontend standard command ready, login shell is 200/304 and first chunk is readable
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Compose/frontend runtime owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：fresh Compose frontend start, login HTML and first Next chunk readback -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### MOBILE-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click /content, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click /content, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：feedback status 真实返回
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：GET /api/v1/feedback/status -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：13 个入口均真实可达，标题与矩阵一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：逐路由导航并读取标题 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：page=1/page=2/total/搜索空态一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：创建 11 条、点击下一页、搜索、刷新、逐条 DELETE/404 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### Settings、MCP 与系统边界

#### ADMIN-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：临时用户不存在；Golden 用户保持 active
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开系统管理 -> 点击用户管理或对应管理入口 -> 执行：删除本轮临时用户并复读数据库 -> 复读权限边界、刷新和精确清理。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ADMIN-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：each account mutation is reflected and the disposable account is deleted
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Admin UI/API owner
- 页面点击：打开系统管理 -> 点击用户管理或对应管理入口 -> 执行：click admin user management; create, disable and reset disposable account -> 复读权限边界、刷新和精确清理。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### AUTH-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 signin 写入 HttpOnly Cookie 并进入受保护页
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：输入 Golden super-admin 并登录 -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-MCP-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：生产无 token 必须 401
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：无 token 认证负向探针 -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-MCP-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：clicked token is the only credential accepted by /mcp; initialize is JSON-RPC 2.0; revoked/no-token calls are 401 and the row is deleted
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content MCP/Settings owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click Settings MCP tab, mint one scoped token, negotiate Streamable HTTP initialize, refresh, revoke and reread -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ENV-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：API health, setup status and frontend all return 200
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content runtime owner
- 页面点击：打开 /login -> 使用已授权真实 Cookie/登录前置 -> 点击登录或目标入口 -> 执行：Compose API/frontend/Nginx/DB health preflight -> 验证受保护页面与刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ENV-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实健康状态和稳定业务错误
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：健康检查、页面刷新与失败提示 -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### RBAC-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /设置|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### RBAC-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前契约只接受 content_role/content_enabled
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开系统管理 -> 点击用户管理或对应管理入口 -> 执行：旧字段 is_admin 与当前 AccountCreate DTO 对比 -> 复读权限边界、刷新和精确清理。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：每个 Tab 真实加载或准确显示不可达；无静态假数据
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：真实登录后逐个点击 API 凭证、单场景覆盖、MCP 接入、预测设置、发布配置、语言与区域 Tab -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /设置|凭证|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：scope is redacted and token deletion is reflected
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Settings/MCP owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click MCP settings; create scoped disposable token, delete and reread token list -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /场景|模型|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实端点可达或明确业务不可达
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：补充探针 Oransim/预测设置 -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-06

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /发布|配置|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-07

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：删除后不存在
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：删除临时 Channel -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-08

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：非全局管理员显示明确禁止态，API 403
- 角色/前置：content_user；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：点击系统设置并读取权限态 -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-10

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /语言|区域|Settings/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click /settings, perform declared readback, refresh and inspect failure/retry surface -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实切换并携带 X-Workspace-Id，页面显示新 Workspace
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：打开系统管理 -> 点击用户管理或对应管理入口 -> 执行：点击 Workspace 切换器并切换到 disposable Workspace -> 复读权限边界、刷新和精确清理。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### 商品、品牌与知识资产

#### ASSET-AI-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：initial parse is done/completed with AI fields; invalid model fails closed; exact cleanup reaches 404/zero rows
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content Asset/Provider owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click Asset upload and retry with existing scene binding; read API/DB terminal and refresh -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 BrandKit 列表与详情
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：刷新、筛选、打开企业品牌规范 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：PATCH/API/DB/refresh persist the base profile and cleanup reaches 404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content BrandKit owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click disposable Offer-scoped BrandKit and save base form -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：color and font CRUD persist; deleted IDs disappear from existing collections and DB
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content BrandKit owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click color/font controls, save, refresh and remove exact child resources -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：Asset URL/link persists, reloads and exact Asset/BrandKit cleanup reaches 404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content BrandKit/Asset owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click Logo uploader and remove the existing BrandKit Asset link -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BRAND-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：valid job completes; invalid upload has zero mutation; refresh and DELETE/404 complete
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content BrandKit voice owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click BrandKit voice upload; reread valid terminal and invalid-file failure branch -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### HIST-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：稳定 404/业务空态，不 500、不伪造成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：读取不存在商品并检查真实 404 空态 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KNOW-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 scope/filter/page
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：切换商品级/企业级、筛选、搜索、分页控件 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KNOW-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 knowledge CRUD；删除后 API/DB 不残留
- 角色/前置：workspace_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：手工新增临时知识、刷新读取、删除 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KNOW-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：服务端过滤与刷新一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：搜索、刷新、失败/重试后精确删除 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KNOW-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：exact reference answer or explained failure with DELETE/404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Knowledge/Provider owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：reuse Knowledge QA fixture with real click, SSE/answer, refresh and cleanup -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KOL-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 profile CRUD 与 Workspace 隔离
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：创建 acceptance-达人档案、列表复读后精确清理 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KOL-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：保存后可复读
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：点击达人管理并创建/刷新档案 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KOL-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：filtered list is server-backed
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：KOL UI/API owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：create KOL fact, filter and reread server page -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### KOL-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：duplicate is a business conflict and leaves one object
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：KOL UI/API owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：save one KOL unique key twice and reread conflict -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### MOBILE-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /商品|Offer|offer/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click /content/offers, perform declared readback, refresh and inspect failure/retry surface -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 offers 列表与空态，无演示数据
- 角色/前置：workspace_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：读取空商品态、点击新建商品并复读列表 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 Offer CRUD 闭合且失败不模拟成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：点击新建商品并复读列表/详情 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：父对象精确清理
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：删除临时 Offer→GET 404 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：详情 Tab 可达；保存后 API/刷新复读一致
- 角色/前置：workspace_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：点击总览/知识/素材/策略/品牌/记忆并编辑摘要 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：手工知识真实保存
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：知识 Tab 新增→API 复读→刷新 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-06

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /素材|Assets|资产/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Offer/Asset UI owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click Offer assets tab and reread disposable Offer -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-07

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：strategy link API 真实持久化、刷新一致、删除后关联消失
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：focused browser test 真实绑定/移除 recommended Knowledge 与 Asset -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-08

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /品牌|Brand/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Offer/Asset UI owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：click Offer brand tab and verify offer scope -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-09

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：memories API 状态完整复读；范围为当前商品；移除后不再引用
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：真实创建 acceptance Memory，编辑、暂停、恢复、移除，刷新后观察计数/文案 -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### OFFER-10

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：server page/page_size/total match UI; page-two deletion clamps to page one; every temporary Offer reaches DELETE/404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Offer API/Page owner
- 页面点击：展开现有企业资产菜单 -> 点击对应页面 -> 创建或选择 acceptance- 临时事实 -> 执行：create page_size + 1 temporary Offers, click next page, delete its last temporary record and verify Pager clamps after refresh -> 立即做 API/DB 复读并刷新。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### 创作工作台

#### AI-SCENE-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：scene save/API reread and selected Provider runtime trace complete; original binding is restored
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content Provider/Settings owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click existing settings scene selector, execute real Assistant runtime, restore and reread original scene -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：非管理员不可进入 Assistant 写能力
- 角色/前置：content_user；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：读取 Assistant 会话列表、消息与记忆入口 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：upload selection, SSE cancel/stop/refresh and exact cleanup complete
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Assistant/Provider owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：reuse BROWSER-01 real-cookie click, temporary upload and Assistant SSE cancel replay -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：线程状态一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：线程创建/刷新/DELETE/404 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：memory status transitions are persisted and both fixtures are deleted
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Assistant/Memory owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：click assistant; create offer-scoped memory, reject, refresh and reread -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：SSE terminal events, tool start/end, persisted grounded answer and honest failure branch
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Assistant/Provider owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：reuse Assistant Provider fixture with existing read-only tools, refresh and invalid-model failure branch -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### ASSIST-PI-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：管理员 Assistant/MCP 可达；Content 用户发送禁用并显示管理员限制
- 角色/前置：super_admin/content_user；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：用当前契约创建临时 Content 用户，管理员与受限用户真实 Cookie 页面复放 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-01-WEBKIT

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：WebKit 独立完成 BROWSER-01 全链路
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：WebKit 真实 Cookie、KOL Pager、临时上传、Assistant SSE stop、精确清理 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CAP-GATE-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：review gate 可用性与原因真实；外部 real 未就绪不阻断本地 Content CRUD
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：读取 compat 能力状态并观察审核提交 gate；继续读取本地 Creation/内容列表 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CONCUR-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：at most one stream, visible cancel control and no residual thread
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Assistant/Provider owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：reuse Assistant slow-chain reentry fixture with stop and refresh -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：topic plans generate or fail honestly, refresh rereads and cleanup reaches DELETE/404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Studio/Provider owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：reuse Topic Studio Provider fixture with real click, generation terminal, refresh and cleanup -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-02

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：真实 Creation/image job 或可见失败，不得模拟成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：输入主题并点击生成/刷新 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-03

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：pending/running/completed/failed 真实可见
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：输入主题并点击生成/轮询 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-04

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：真实 creations API 与失败业务提示
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：高级编辑保存/重写/B-roll/评分/删除 -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### STUDIO-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：honest completed+asset or failed+retryable terminal, followed by exact cleanup
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Image/Provider owner
- 页面点击：展开现有创作工具菜单 -> 点击对应创作页面 -> 填写 acceptance- 临时输入 -> 执行：reuse Right Codes image Provider fixture with completed or retryable-failed terminal and cleanup -> 等待真实终态并刷新复读。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /内容|Content|创作/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Workbench UI/API owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：click creation surface, open, refresh and reread -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：子资源与页面精确清理
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：删除临时 Creation→GET 404 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：review-list 真实建立
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：创建 Review Batch 并复读 Creation -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：不自动展开外部预测/发布
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：手工 Creation 创建并复读，不触发外部发布 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### WORK-06

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：子资源清零且 GET 404
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：DELETE Creation 后复读 API/DB/UI -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### Reports 与策略

#### REPORT-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实查询请求与空态
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：刷新、日期范围、渠道筛选 -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### REPORT-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：表现保留、ROI 显示 -、不进入学习
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：读取零/空成本样本 -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SIM-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 chooser 与冷启动提示
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：选择商品/平台/创作并读取学习状态 -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SIM-02

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：真实 TaskRun/review 或明确失败
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：打开仿真、刷新、失败重试 -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SIM-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /策略|simulation/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Simulation/Creation UI owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：click creation surface, open, refresh and reread -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

### Publish 与 DAM 边界

#### A11Y-01

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：互动控件有清晰 focus/active
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：键盘 focus/active 检查 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BOUND-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：DAM 边界页
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：打开 /dam -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### BROWSER-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：三引擎均可登录并读取受保护页面，能力差异真实呈现
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：三浏览器真实 Sign In 后读取 protected Content/Publish 与 compat status，不沿用 Chromium 写入结论 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CAP-GATE-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：对应区块隐藏/disabled 并显示原因；jobs/history 仍可用
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：读取 finished_video_enabled/media_reference_enabled=false 状态，刷新发布历史并检查 real-only 区块 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CAP-GATE-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：Content API 与本地 CRUD 仍可用，不出现全局 DAM unavailable 锁
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：在外部能力关闭时访问 Offer、Brand、Knowledge、KOL、Creation、Topic/Article/Script/Image、Reports/Simulation -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### CAP-GATE-04

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：DAM real-only 控件仅在 capability ready 时启用
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：点击发布中心并读取 capability，再刷新 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-COMPAT-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：compat/ready/review 状态真实返回，real-only 能力关闭且不假称成功
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：真实浏览器 cookie 读取兼容审核状态并检查页面不渲染 real-only 素材/成片控件 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-OPS-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：不注入旧 callback key/path；compat 模式健康运行
- 角色/前置：environment；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：读取 fresh API 容器 DAM 相关环境投影并检查 deny-list -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### DCI-REAL-00

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：real 模式前置不满足时启动 fail-closed，不进入业务服务
- 角色/前置：environment；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：从当前 Content 页面或既有同源 API 入口开始 -> 执行：使用当前 API 镜像直接启动临时 real-mode 容器，不提供 DAM secret/probe/worker 前置 -> 记录 HTTP、trace、API/DB 复读、刷新和清理；不得新增测试入口。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PAGING-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：列表 total/页码/DOM 一致
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：Pager、刷新、删除闭环 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-01

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：真实 jobs/accounts/capabilities 与阻断态
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：切换可发布内容/发布历史并刷新 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：固定草稿方式，不出现 direct/freepublish
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：打开配置草稿入口与平台筛选 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-03

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：准确阻断且不新建 TaskRun
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：检查无账号/未 ready 提交按钮 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-04

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：隐藏 remote ID/key/raw error
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：打开历史证据与任务状态 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /发布|Publish/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：click /content/publish, perform declared readback, refresh and inspect failure/retry surface -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-06

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：当前语义页面可见，刷新后仍可见 /历史|表现|证据|Publish/i
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：click /content/publish, perform declared readback, refresh and inspect failure/retry surface -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### PUBLISH-07

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：真实发布需 DAM provider，禁止外发
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：尝试发布前确认/失败重试 -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### REPORT-02

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：current semantic heading and filters reread the legal prediction snapshot; direction save persists; retired interactions is absent; all internal fixtures delete cleanly
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Reports/Strategy Unit owner
- 页面点击：进入对应 Reports/策略页面 -> 点击当前语义的筛选、复盘或策略控件 -> 执行：click current 成效分析, filter an immutable internal PublishingJob snapshot, save a Strategy Unit, refresh and clean exact fixtures -> 记录页面响应、API/DB 复读和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SET-09

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：platform-account readiness/login-entry boundary is visible and remains visible after refresh
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Settings/Platform boundary owner
- 页面点击：打开用户菜单 -> 点击设置 -> 进入对应 Tab/协议入口 -> 执行：click settings and existing 发布配置 tab; read platform-account readiness without external login -> 记录 HTTP、协议/状态、刷新和撤销结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### SHELL-05

- 启动参考态：verified（仅定位用）
- 本次人工执行态：__________
- 目标：业务路由有业务 title，不显示 Create Next App；键盘可取得 activeElement
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：Content acceptance owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：Chromium 真实打开三路径读取 title，并执行一次 Tab 键焦点 smoke -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

#### UI-01

- 启动参考态：blocked（仅定位用）
- 本次人工执行态：__________
- 目标：existing DAM capability permits a source card only in real/ready/media-reference mode; otherwise record the real boundary without creating a reference
- 角色/前置：super_admin；当前 Compose healthy；真实 Cookie；Workspace 与角色匹配；现有页面/API 可达。
- 责任 owner：DAM integration/UI owner
- 页面点击：进入 /content/publish -> 展开现有企业资产菜单 -> 点击发布中心 -> 执行：click Publish and reread its existing DAM source-card capability gate -> 记录页面响应、同源 API 和刷新结果。
- 预期：完成目标操作并保留该操作对应的 HTTP、trace、API/DB 复读和刷新事实。
- 反例：只有页面或 GET 200、只看到旧缓存/历史截图、写入未持久化、刷新丢失、失败未进入终态、清理未达 DELETE/404，均不得判 verified。
- verified：目标断言、证据链和清理全部成立；failed：操作已执行且目标断言失败；blocked：前置不可授权或不可用且零禁止副作用；tested：证据链未闭合。
- 证据：../../artifacts/browser-replay/20260824-canonical/runs-20260825.jsonl，按本 ID 追加一行；trace 和截图只写脱敏路径。

## 6. 每个 matrix_id 的复读、重试与清理附录

以下步骤适用于上面每一张卡，执行人仍须在对应 ID 的 JSONL 行中填写具体 HTTP、trace、原因和清理结果。

### 登录、导航与共享壳层

#### AUTH-01

- 复读：完成“打开登录页并等待 setup-status”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### AUTH-03

- 复读：完成“输入错误密码提交”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### AUTH-04

- 复读：完成“点击退出系统并重新登录”后，读取同一业务 API/DB；刷新 /content -> /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-01

- 复读：完成“打开 /content/proposals”后，读取同一业务 API/DB；刷新 /content/proposals；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-02

- 复读：完成“打开 /content/videos”后，读取同一业务 API/DB；刷新 /content/videos；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-04

- 复读：完成“request retired public path and reread TaskRun boundary”后，读取同一业务 API/DB；刷新 /api/v1/public/poll；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-05

- 复读：完成“click Content shell and inspect loaded DOM for inline mock/simulated-success paths”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-01

- 复读：完成“当前浏览器真实登录、列表、CRUD、刷新、清理”后，读取同一业务 API/DB；刷新 /login + Content routes；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-01-FIREFOX

- 复读：完成“click /content, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-02

- 复读：完成“fresh Compose frontend start, login HTML and first Next chunk readback”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### MOBILE-03

- 复读：完成“click /content, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-01

- 复读：完成“click /content, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-03

- 复读：完成“GET /api/v1/feedback/status”后，读取同一业务 API/DB；刷新 /api/v1/feedback/status；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-04

- 复读：完成“逐路由导航并读取标题”后，读取同一业务 API/DB；刷新 13 Content routes；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-04

- 复读：完成“创建 11 条、点击下一页、搜索、刷新、逐条 DELETE/404”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### Settings、MCP 与系统边界

#### ADMIN-01

- 复读：完成“删除本轮临时用户并复读数据库”后，读取同一业务 API/DB；刷新 /admin/users；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ADMIN-02

- 复读：完成“click admin user management; create, disable and reset disposable account”后，读取同一业务 API/DB；刷新 /admin/users；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### AUTH-02

- 复读：完成“输入 Golden super-admin 并登录”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-MCP-01

- 复读：完成“无 token 认证负向探针”后，读取同一业务 API/DB；刷新 /mcp；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-MCP-02

- 复读：完成“click Settings MCP tab, mint one scoped token, negotiate Streamable HTTP initialize, refresh, revoke and reread”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ENV-01

- 复读：完成“Compose API/frontend/Nginx/DB health preflight”后，读取同一业务 API/DB；刷新 /login；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ENV-02

- 复读：完成“健康检查、页面刷新与失败提示”后，读取同一业务 API/DB；刷新 /health/oransim + /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### RBAC-01

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### RBAC-03

- 复读：完成“旧字段 is_admin 与当前 AccountCreate DTO 对比”后，读取同一业务 API/DB；刷新 /api/v1/admin/accounts；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-01

- 复读：完成“真实登录后逐个点击 API 凭证、单场景覆盖、MCP 接入、预测设置、发布配置、语言与区域 Tab”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-02

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-03

- 复读：完成“click MCP settings; create scoped disposable token, delete and reread token list”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-04

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-05

- 复读：完成“补充探针 Oransim/预测设置”后，读取同一业务 API/DB；刷新 /api/v1/settings/llm/scenes；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-06

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-07

- 复读：完成“删除临时 Channel”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-08

- 复读：完成“点击系统设置并读取权限态”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-10

- 复读：完成“click /settings, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-02

- 复读：完成“点击 Workspace 切换器并切换到 disposable Workspace”后，读取同一业务 API/DB；刷新 /admin/users；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### 商品、品牌与知识资产

#### ASSET-AI-01

- 复读：完成“click Asset upload and retry with existing scene binding; read API/DB terminal and refresh”后，读取同一业务 API/DB；刷新 /content/offers/<offer>/assets；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-01

- 复读：完成“刷新、筛选、打开企业品牌规范”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-02

- 复读：完成“click disposable Offer-scoped BrandKit and save base form”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-03

- 复读：完成“click color/font controls, save, refresh and remove exact child resources”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-04

- 复读：完成“click Logo uploader and remove the existing BrandKit Asset link”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BRAND-05

- 复读：完成“click BrandKit voice upload; reread valid terminal and invalid-file failure branch”后，读取同一业务 API/DB；刷新 /content/brands；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### HIST-01

- 复读：完成“读取不存在商品并检查真实 404 空态”后，读取同一业务 API/DB；刷新 /content/offers/00000000-0000-0000-0000-000000000000；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KNOW-01

- 复读：完成“切换商品级/企业级、筛选、搜索、分页控件”后，读取同一业务 API/DB；刷新 /content/knowledge；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KNOW-02

- 复读：完成“手工新增临时知识、刷新读取、删除”后，读取同一业务 API/DB；刷新 /content/offers/<id>?tab=knowledge；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KNOW-03

- 复读：完成“搜索、刷新、失败/重试后精确删除”后，读取同一业务 API/DB；刷新 /content/knowledge；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KNOW-04

- 复读：完成“reuse Knowledge QA fixture with real click, SSE/answer, refresh and cleanup”后，读取同一业务 API/DB；刷新 /content/knowledge；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KOL-01

- 复读：完成“创建 acceptance-达人档案、列表复读后精确清理”后，读取同一业务 API/DB；刷新 /content/kols；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KOL-02

- 复读：完成“点击达人管理并创建/刷新档案”后，读取同一业务 API/DB；刷新 /content/kols；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KOL-03

- 复读：完成“create KOL fact, filter and reread server page”后，读取同一业务 API/DB；刷新 /content/kols；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### KOL-04

- 复读：完成“save one KOL unique key twice and reread conflict”后，读取同一业务 API/DB；刷新 /content/kols；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### MOBILE-02

- 复读：完成“click /content/offers, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-01

- 复读：完成“读取空商品态、点击新建商品并复读列表”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-02

- 复读：完成“点击新建商品并复读列表/详情”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-03

- 复读：完成“删除临时 Offer→GET 404”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-04

- 复读：完成“点击总览/知识/素材/策略/品牌/记忆并编辑摘要”后，读取同一业务 API/DB；刷新 /content/offers/<id>；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-05

- 复读：完成“知识 Tab 新增→API 复读→刷新”后，读取同一业务 API/DB；刷新 /content/offers/<id>；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-06

- 复读：完成“click Offer assets tab and reread disposable Offer”后，读取同一业务 API/DB；刷新 /content/offers/<id>；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-07

- 复读：完成“focused browser test 真实绑定/移除 recommended Knowledge 与 Asset”后，读取同一业务 API/DB；刷新 /content/offers/{id}?tab=strategy；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-08

- 复读：完成“click Offer brand tab and verify offer scope”后，读取同一业务 API/DB；刷新 /content/offers/<id>；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-09

- 复读：完成“真实创建 acceptance Memory，编辑、暂停、恢复、移除，刷新后观察计数/文案”后，读取同一业务 API/DB；刷新 /content/offers/{id}?tab=memory；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### OFFER-10

- 复读：完成“create page_size + 1 temporary Offers, click next page, delete its last temporary record and verify Pager clamps after refresh”后，读取同一业务 API/DB；刷新 /content/offers；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### 创作工作台

#### AI-SCENE-01

- 复读：完成“click existing settings scene selector, execute real Assistant runtime, restore and reread original scene”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-01

- 复读：完成“读取 Assistant 会话列表、消息与记忆入口”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-02

- 复读：完成“reuse BROWSER-01 real-cookie click, temporary upload and Assistant SSE cancel replay”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-03

- 复读：完成“线程创建/刷新/DELETE/404”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-04

- 复读：完成“click assistant; create offer-scoped memory, reject, refresh and reread”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-05

- 复读：完成“reuse Assistant Provider fixture with existing read-only tools, refresh and invalid-model failure branch”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### ASSIST-PI-01

- 复读：完成“用当前契约创建临时 Content 用户，管理员与受限用户真实 Cookie 页面复放”后，读取同一业务 API/DB；刷新 /content/assistant + /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-01-WEBKIT

- 复读：完成“WebKit 真实 Cookie、KOL Pager、临时上传、Assistant SSE stop、精确清理”后，读取同一业务 API/DB；刷新 WebKit fresh browser closure；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CAP-GATE-01

- 复读：完成“读取 compat 能力状态并观察审核提交 gate；继续读取本地 Creation/内容列表”后，读取同一业务 API/DB；刷新 /content 发布前确认；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CONCUR-01

- 复读：完成“reuse Assistant slow-chain reentry fixture with stop and refresh”后，读取同一业务 API/DB；刷新 /content/assistant；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-01

- 复读：完成“reuse Topic Studio Provider fixture with real click, generation terminal, refresh and cleanup”后，读取同一业务 API/DB；刷新 /content/topic；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-02

- 复读：完成“输入主题并点击生成/刷新”后，读取同一业务 API/DB；刷新 /content/article；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-03

- 复读：完成“输入主题并点击生成/轮询”后，读取同一业务 API/DB；刷新 /content/script；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-04

- 复读：完成“高级编辑保存/重写/B-roll/评分/删除”后，读取同一业务 API/DB；刷新 /content/script；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### STUDIO-05

- 复读：完成“reuse Right Codes image Provider fixture with completed or retryable-failed terminal and cleanup”后，读取同一业务 API/DB；刷新 /content/image；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-01

- 复读：完成“click creation surface, open, refresh and reread”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-02

- 复读：完成“删除临时 Creation→GET 404”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-03

- 复读：完成“创建 Review Batch 并复读 Creation”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-05

- 复读：完成“手工 Creation 创建并复读，不触发外部发布”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### WORK-06

- 复读：完成“DELETE Creation 后复读 API/DB/UI”后，读取同一业务 API/DB；刷新 /content；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### Reports 与策略

#### REPORT-01

- 复读：完成“刷新、日期范围、渠道筛选”后，读取同一业务 API/DB；刷新 /content/reports；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### REPORT-03

- 复读：完成“读取零/空成本样本”后，读取同一业务 API/DB；刷新 /content/reports；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SIM-01

- 复读：完成“选择商品/平台/创作并读取学习状态”后，读取同一业务 API/DB；刷新 /content/strategy-simulations；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SIM-02

- 复读：完成“打开仿真、刷新、失败重试”后，读取同一业务 API/DB；刷新 /content/strategy-simulations；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SIM-03

- 复读：完成“click creation surface, open, refresh and reread”后，读取同一业务 API/DB；刷新 /content/strategy-simulations；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

### Publish 与 DAM 边界

#### A11Y-01

- 复读：完成“键盘 focus/active 检查”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BOUND-03

- 复读：完成“打开 /dam”后，读取同一业务 API/DB；刷新 /dam；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### BROWSER-03

- 复读：完成“三浏览器真实 Sign In 后读取 protected Content/Publish 与 compat status，不沿用 Chromium 写入结论”后，读取同一业务 API/DB；刷新 Chromium/Firefox/WebKit protected read-only subset；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CAP-GATE-02

- 复读：完成“读取 finished_video_enabled/media_reference_enabled=false 状态，刷新发布历史并检查 real-only 区块”后，读取同一业务 API/DB；刷新 /content/publish 成片/来源素材区；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CAP-GATE-03

- 复读：完成“在外部能力关闭时访问 Offer、Brand、Knowledge、KOL、Creation、Topic/Article/Script/Image、Reports/Simulation”后，读取同一业务 API/DB；刷新 Content 非 DAM 路由；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### CAP-GATE-04

- 复读：完成“点击发布中心并读取 capability，再刷新”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-COMPAT-01

- 复读：完成“真实浏览器 cookie 读取兼容审核状态并检查页面不渲染 real-only 素材/成片控件”后，读取同一业务 API/DB；刷新 /content/publish + /api/v1/publish/dam-integration-status；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-OPS-01

- 复读：完成“读取 fresh API 容器 DAM 相关环境投影并检查 deny-list”后，读取同一业务 API/DB；刷新 Docker API runtime DAM env；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### DCI-REAL-00

- 复读：完成“使用当前 API 镜像直接启动临时 real-mode 容器，不提供 DAM secret/probe/worker 前置”后，读取同一业务 API/DB；刷新 API real-mode preflight；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PAGING-01

- 复读：完成“Pager、刷新、删除闭环”后，读取同一业务 API/DB；刷新 /content|/content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-01

- 复读：完成“切换可发布内容/发布历史并刷新”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-02

- 复读：完成“打开配置草稿入口与平台筛选”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-03

- 复读：完成“检查无账号/未 ready 提交按钮”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-04

- 复读：完成“打开历史证据与任务状态”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-05

- 复读：完成“click /content/publish, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-06

- 复读：完成“click /content/publish, perform declared readback, refresh and inspect failure/retry surface”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### PUBLISH-07

- 复读：完成“尝试发布前确认/失败重试”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### REPORT-02

- 复读：完成“click current 成效分析, filter an immutable internal PublishingJob snapshot, save a Strategy Unit, refresh and clean exact fixtures”后，读取同一业务 API/DB；刷新 /content/reports；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SET-09

- 复读：完成“click settings and existing 发布配置 tab; read platform-account readiness without external login”后，读取同一业务 API/DB；刷新 /settings；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### SHELL-05

- 复读：完成“Chromium 真实打开三路径读取 title，并执行一次 Tab 键焦点 smoke”后，读取同一业务 API/DB；刷新 /login、/content、/content/publish document.title；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

#### UI-01

- 复读：完成“click Publish and reread its existing DAM source-card capability gate”后，读取同一业务 API/DB；刷新 /content/publish；再次确认目标值、终态、计数和页面语义一致。
- 重试：只有现有页面/API声明可重试时才点击现有重试/重新识别/重新评审；记录每次 HTTP 和终态，不创建第二套 fixture；Provider/DAM 禁止动作不得重试为成功。
- 清理：删除本卡创建的 acceptance- 临时对象；每个 DELETE 记录状态，随后 GET 必须为 404 或列表明确缺失；DB 复读为 0；文件、TaskRun、Creation、Strategy、MCP token 等关联对象按实际创建关系逐项清理。
- blocked 清理：不执行写操作，记录 read-only inspection / zero side effect；写明 owner 与解除条件，解除后仍从本卡第一步重新执行。
- 反馈：使用第 3 节 JSON 模板，追加后再开始下一个 ID。

## 7. 证据与历史边界

- 本手册不保存历史 actual、历史截图结论或历史“通过”理由；执行状态只由本次 JSONL 新行决定。
- 旧总账和旧 playbook 仅供审计追溯；如与最新 JSONL 不一致，以最新 JSONL 行为准。
- 任何没有 HTTP、trace、owner、原因和清理字段的记录不得作为验收结论。



