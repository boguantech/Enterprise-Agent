## Why

2026-08-24 canonical ledger 的 106 个 ID 当前为 58 `verified`、31 `tested`、10 `failed`、7 `blocked`。其中部分失败来自可复现的 Content 接线缺口（`/mcp` 精确路径、Offer 分页、Asset Provider 失败语义），部分来自验收脚本将未执行的操作、冲突的断言或历史静态缺口写为结论。现状既不能证明产品失败，也不能把历史通过恢复为当前通过。

2026-08-25 责任分流已固定为三角度：Content 实现/数据契约/页面状态（`BRAND-02~05`、`OFFER-10`、`REPORT-02`、`UI-01`）、Provider 运行时与终态（`AI-SCENE-01`、`ASSET-AI-01`）、安全接线与 MCP 证据（`DCI-MCP-02`）。详细责任、断言、解除条件和清理条件见 `docs/Content/27-CONTENT-FAILED-TRIAGE-AND-RELEASE-GATE-20260825.md`。

本 change 用单一、可复读的 evidence chain 收口 Content-owned 缺口，同时保留 DAM real-only 与外部 Provider 前置为明确的 `blocked`，不以 mock、fallback、外发或 DAM 审批代替验证。

## What Changes

- 将 canonical replay 的每个结论绑定到实际点击/请求、API 或 DB 复读、刷新、精确清理和 `verified`/`tested`/`failed`/`blocked` 四态；禁止脚本硬编码结果或以未认证请求同时证明互斥 MCP 场景。
- 修复 Nginx 未将精确 `/mcp` 代理到现有 streamable HTTP MCP endpoint 的接线缺口；正向协商使用既有 scoped MCP token，负向请求保持 401。
- 让 Offer 列表消费既有分页 API 的 `page`、`page_size` 与 `total`，不再将第一页 100 条伪装为全集。
- 让 Asset AI 链在 Provider/secret/scene 无法解析时 fail-closed，不把 Stub 或空标签标为识别成功；保持既有 TaskRun、Asset、adapter、DTO 和清理链。
- 重放并纠正 `REPORT-02`、`BRAND-02~05`、`UI-01`、`AI-SCENE-01`、`ASSET-AI-01` 与 `DCI-MCP-01~02` 的断言、fixture 和证据，而非沿用历史状态。
- 将 31 个 `tested` 逐项按同一证据链重放为 `verified`、`failed` 或安全边界明确的 `blocked`；`GET 200`、历史 UI、未执行写操作不再构成结论。
- 对 Provider-terminal 阻塞项先读取现有 active LLM 的 `has_key`、approval、scene binding 与 Workspace authorization；若现有 Codex-compatible 配置完整，仅补齐既有 `vision_llm` scene/scope 并复用原 acceptance fixture，不创建第二个 Provider 配置或凭证存储。
- 将 `A11Y-01`、`CAP-GATE-04`、`PUBLISH-07`、`SIM-02`、`STUDIO-02~04` 保持为外部 `blocked`，记录 owner、解除条件和零外发边界。
- 修复标准 Compose 登录前置：在实际挂载的 `frontend/package.json` 固定现有 pnpm 版本与 Node image tag，禁止 Corepack 自动漂移到 latest，并复用持久化 Corepack 缓存，确保 frontend 稳定启动后再进行 Golden Cookie 验收。
- 修正 canonical runner 的真实导航前置：Content 侧栏的目标链接必须先通过现有“企业资产/创作工具”手风琴展开；健康断言使用现有 `/health` 路径，并区分浏览器可读的 `304` 与实际失败，禁止把合法缓存响应或错误路径写成失败。
- 以最新 JSONL 为事实源重开 10 个 failed：先完成 Content-owned 三角度的定向修复与真实回放；既有补充页面 ID 只作为证据，不扩大 106 项分母。
- 生产测试准入仅在 10 个 failed 均有明确 `verified/failed/blocked` 终态、Content-owned failed 清零、Provider blocker 具备 owner/解除条件且全部清理证据齐全后成立；本 change 不执行生产部署、外部发送或 DAM 审批。

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `content-browser-acceptance`: canonical evidence must describe a single executed business operation and separate unauthenticated MCP rejection from authenticated protocol negotiation, pagination, disposable BrandKit, provider and UI replays.
- `workspace-provider-binding-governance`: a Provider secret or scene-resolution failure in a worker must fail closed and must not become a Stub-backed successful Content fact.

## Impact

- Planned implementation scope: `docker/content/nginx.conf` and the Compose-mounted `docker/content/nginx.dev.conf`, `docker/content/docker-compose.yml`, root package-manager metadata, `frontend/src/app/(dashboard)/content/offers/page.tsx`, the existing Offer API helper and a shared pager extracted from the three identical page-local implementations, `apps/api/content/app/application/asset_service.py`, existing provider-resolution boundary, worker environment projection, and focused tests.
- Planned evidence scope: `frontend/tests/canonical-real-rerun-20260824.spec.ts`, existing AI-provider acceptance coverage, change-local verify evidence, and one appended canonical JSONL record per completed ID.
- Tested closure scope and per-ID assertions/owners/cleanup are fixed in `tested-closure-decision-table.md`; it has 25 local deterministic operations and 6 Provider-terminal operations.
- No new client, store, DTO, provider adapter, DAM backend, external publish action, DAM approval, schema rewrite, or migration is in scope. Global handover, OpenAPI snapshot, matrix and playbook remain unchanged until the main-audit file lease is explicit.
