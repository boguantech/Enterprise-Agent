# 第二轮 Verify：Workshop / Studio

## 结论

本 change 的 20/20 tasks 与原定向矩阵证据大体保持成立，Right Codes completion/timeout、Topic 单一事实、Strategy 路径、Creation 级联、Knowledge 删除、BrandKit 上传、KOL 非法输入、Oransim 失败本地化和临时上传清理均有证据。但第二轮发现 Workshop 域 3 个 CRITICAL，因此本 change 当前不具备 archive 条件。

| 维度 | 结果 |
|---|---|
| Completeness | 20/20 tasks，但新增 `ISSUE-29/30/32` 尚无修复任务和闭环证据。 |
| Correctness | 定向 requirement 映射仍成立；`OFFER-06` 与 KOL 合法关系复读未被原定向覆盖。 |
| Coherence | Studio 继续复用 ImageProvider/ImageJob/Asset、`frontend/src/lib/api/*`、SWR 和现有组件；新缺口来自历史数据形态与 UI 复读。 |

## CRITICAL

1. `ISSUE-29 / OFFER-06`：Asset copy POST 成功后，搜索 API 500；根因为 PostgreSQL 对非 object `tags_json` 调用 `jsonb_each`。需兼容 object/array/null/历史形态并补真实 PostgreSQL 测试。
2. `ISSUE-30 / KOL-02`：合法 KOL relation POST 成功，合作名单仍显示 0 条；需等待/复读 SWR 并证明 API、DOM、刷新一致。
3. `ISSUE-32 / KOL-02 cleanup`：残留一条 `acceptance-workshop-studio-20260718-*` KOL profile。必须由后续验收按精确 ID 删除并确认无 relation、无残留。

## 其它边界

- `STUDIO-05` 的旧 `UNSET/阻塞` 是前置阶段事实；后续 out-of-band 注入已分别证明 completed、timeout、失败态和精确清理，不能继续把整个 Provider 记为未配置，也不能把 timeout 写成 completed。
- `ISSUE-31` 的 SSE/连接池稳定性属于跨域 WARNING，不推翻 Studio 定向结果。
- 旧 Offer 创建 strict locator 与侧栏“专属知识”属于测试漂移；产品链与当前“知识库”命名一致。

## Final assessment

**3 个 CRITICAL，必须修复后再 verify。** 不勾改现有任务、不 archive、不在本轮修改代码。

