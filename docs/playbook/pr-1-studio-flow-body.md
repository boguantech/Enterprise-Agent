## 背景

`frontend-source-20261030.zip` 是 `65d4c2a`（2026-10-20）时代的前端快照，比本分支旧。整包覆盖会回退 2026-10-26 之后已验收的 DAM 审核版本、上传续期与预览修复，所以只揽取其中符合八条确认行为的新增，并补齐现有后端做不到的三处缺口。

## 揽取

- 创作台把选题、内容、脚本收成一条可回退的流水线。`/content/topic`、`/content/article`、`/content/script` 分别 307 到 `/content/studio?step=1/2/3`，与创作台的步骤编号一致。
- AI 助手与图片创作并入创作工具导航组，内容工坊改名审核中心。
- 品牌与产品同一页面：上方品牌资产、下方产品服务，配置规范复用现有 BrandKit 编辑，产品级品牌规范不再开入口。
- 知识库与创作台每一步都从素材中台导入。候选列表走已有 `GET /assets/dam-candidates`，文档正文走已有 `POST /assets/dam-references`，知识条目仍由 `batch-upsert` 写入。
- 发布中心对完成内容提供两个独立动作：送素材中台，或送知识库。

## 丢弃

- 登录页预填 `admin@example.com`。
- 报告页去掉指向发布任务的链接。
- 发布页被删掉的约 295 行。
- zip 里比本分支更旧的 `dam.ts`、审核页、脚本页、上传与预览实现，以及配套删掉的 25MiB 限制、预览判定、`optimizePrompt`、`media_id`、审核冲突文案与代理超时。
- 创作记录页里把正文下载成文件再重传的入库路径。它与确认的服务端投影冲突，不采用。

## 三条后端增补

1. 一个工作区只有一个品牌。`brandkits` 对工作区范围加部分唯一索引 `uq_brandkits_one_workspace_brand`，`BrandKitService.create` 在冲突时抛 `ConflictError`。产品级品牌规范保留数据，只是不再开入口。
2. 图片任务完成后除了注册 `Asset`，还生成一条 `Creation`（`content_type=image`）。审核批次与发布任务本来就只认 `Creation`，所以图片走同一条审核再进发布中心，不给 `Asset` 加审核状态。
3. 发布中心回投复用 DAM 上传任务，文件来源是服务端已有资源的 `source_bytes`，不经过浏览器。送素材中台只投影一次、不写知识条目。送知识库先按标题更新或写入知识条目，再在同一事务内投影，投影失败则整笔回滚。

## 验证

- `pytest tests/test_studio_review_flow.py tests/test_async_image_provider.py`：26 passed。
- `openspec validate merge-content-studio-and-review-flow --strict`：valid。
- 浏览器点击记录在 `docs/playbook/browser-click-acceptance.md` 的「2026-10-30 创作台与审核发布链路」。旧路由步骤、知识库导入、创作台导入、送素材中台与送知识库已在本地 DAM 与 S3 兼容存储上点通。真实图片生成没有凭据，图片进入审核再进发布由测试覆盖。
