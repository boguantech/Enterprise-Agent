# 2026-07-18 收口审计

## 结果

- 矩阵稳定 ID：69 个。
- 当前 `docs/playbook/browser-click-acceptance.md` 收口表：69 个一对一结果行；结果枚举仅为 `通过/失败/阻塞`。
- 证据索引：`evidence-index-20260718.md`，69 个稳定 ID 全部有映射。
- 问题矩阵：`issue-matrix-20260718.md`，每个问题绑定矩阵 ID、复现、影响和解除条件。
- 严格校验：`openspec validate content-full-surface-real-replay-acceptance --strict` 返回 `Change ... is valid`。

## 运行栈只读复核

- Compose project：`content_feat_submit_adapters`。
- Nginx：`127.0.0.1:18081`；API：`127.0.0.1:18001`；PostgreSQL：`127.0.0.1:55443`；Oransim：`127.0.0.1:18003`。
- API、PostgreSQL、Nginx、frontend、worker、noVNC sidecar、Oransim 均在运行；API/PostgreSQL/Oransim healthy。
- 当前浏览器：Playwright session `content-acceptance-20260718`，真实 cookie 用户 `acceptance-admin@example.com`，Workspace `My Workspace`。

## 清理口径

以字段值严格以 `acceptance-` 开头为本 run disposable 命名空间，当前数据库只读查询为：

| 对象 | 严格前缀残留 |
|---|---:|
| Offer | 0 |
| Asset | 0 |
| BrandKit | 0 |
| Knowledge | 0 |
| Strategy Unit | 0 |
| Memory | 0 |
| Creation | 0 |
| Publishing Job | 0 |
| KOL profile/relation | 0 |

审计中仍可见两条更早历史 fixture 标题包含普通单词 `acceptance`，以及 4 条与历史平台草稿有关的 `publish.external.execute` TaskRun；它们不以 `acceptance-` 前缀命名，按安全边界只读保留，禁止删除、重试或重新执行。

## 未批准副作用复核

- 未创建新公众号/小红书草稿，未点击平台发送、公开核验、候选绑定、自动指标抓取或已停用自动化动作。
- `BOUND-04` 的四个旧动作均返回 410，零 UUID TaskRun 为 0。
- PUBLISH-05～07、REPORT-02、SIM-02 因缺少合法 disposable 前置事实保持阻塞，没有改写真实历史。
- review-list 临时 job 的 Creation 删除不级联缺陷已通过公开 DELETE 补清；该中间副作用仍记录为 `WORK-03` 失败，不倒填为无副作用。
- 图片临时 reference upload 没有删除端点，已按精确 upload_id 清理共享卷；接口缺口仍记录为 `STUDIO-05` 失败。

## 判定边界

本变更的文档验收任务可以进入归档前评审，但 Content 业务本身不是全量通过。当前失败/阻塞项必须按问题矩阵解除后，仅重跑绑定 ID；不能把本次严格校验成功理解为业务链路已全部可用。
