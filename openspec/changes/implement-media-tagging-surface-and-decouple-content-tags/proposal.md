## Why

审计用真实容器复现了两类"业务事实不唯一"的缺陷，它们互为因果：

1. **HIGH 语义漂移（Content 侧）**：现规范 `content-dam-integration-adapter` 明确要求 Content "store only stable source identity/version/availability/**tag snapshot**" 并在引用时 "**initializes existing Content tags from the source snapshot**"。实现确实照做了：`AssetService.reference_dam_media()`（`apps/api/content/app/application/asset_service.py:178`）用 `_initial_dam_tags()`（`:64`）把 DAM 的维度标签与 `custom_tags` **整体拷入** `assets.tags_json`；而再次引用同一素材时 `_refresh_dam_asset_source()`（`:362`）**只更新 `metadata_json["source"]`，从不刷新 `tags_json`**；DAM 侧 `media.tags_changed` 在 Content 没有任何消费者（`_persist_ai_tags` 更是根本不发该事件）。结果是：DAM 标签一旦变化（人工改标签或 AI 打标），Content 的 `tags_json` **永久停留在首次引用时的快照**。这既是"两套标签机制并存"，也是文档要求与业务意图（Content 只引用素材内容、不引用标签）之间的目标漂移。

2. **HIGH 能力不可达（DAM 浏览器侧）**：DAM 后端已实现完整标签能力——人工结构化标签（`routers/media.py:362 PATCH /media/{id}/tags`）、维度/选项目录 CRUD（`routers/tag_dimensions.py`）、AI 视觉打标 worker（`workers/process_ai_tagging.py`，`ai_tag_status/attempts/error` 落在 `dam.upload_tasks`）。但 `dam-proxy`（`apps/api/content/app/api/dam_proxy.py`）只暴露 `GET /tag-dimensions` 与 `GET /media` **读**接口，因此浏览器侧：改标签按钮是死控件（`frontend/src/app/(dashboard)/dam/page.tsx:629-632` 无 `onClick`，且与 `:613` 自述"不会在页面端补写标签"矛盾）、目录不可维护、AI 打标失败原因完全不可见、也无法手动重跑。

## What Changes

- **Content 停止引用 DAM 标签**：删除 `_initial_dam_tags` 对 DAM 维度/自定义标签的拷贝；DAM 软引用素材的标签改由 **Content 自己的打标机制**产出（复用既有 `AssetService._auto_tag()` 与既有 `asset.parse` 任务队列，不新增链路、不新增队列）。
- **DAM 软引用素材进入既有解析流水线**：`AssetService.run_parse()` 对 `source_domain == "dam"` 的素材走 D-05 短时下载到临时文件后执行既有 metadata/slice/自动打标步骤，临时文件用后即删，不落 Content 存储（保持软引用语义）。
- **打通 DAM 标签的浏览器写面**：`dam-proxy` 新增素材标签写入、标签维度/选项目录 CRUD、AI 打标状态读取与手动重跑 4 组路由，全部复用既有 HMAC 契约与既有 DAM 路由，不新增第二套链路。
- **前端按真实事实接线**：`dam/page.tsx` 接通"添加标签"（选择维度选项并保存）、新增目录维护 UI、新增"重新打标"与打标状态展示，并修正与按钮矛盾的自述文案。

## Capabilities

### New Capabilities

- `dam-media-tagging-surface`: DAM 素材标签能力（人工结构化标签写入、标签维度/选项目录维护、AI 视觉打标状态与手动重跑）必须通过现有服务合同对已授权浏览器可达，且失败原因对操作者可解释。

### Modified Capabilities

- `content-dam-integration-adapter`: 调整 "DAM media is represented by the existing Asset aggregate"，取消"从 DAM 快照初始化 Content 标签"的要求，改为 Content 仅存储来源身份/版本/可用性，标签由 Content 自身打标机制产出；并明确禁止以拷贝方式维护第二份 DAM 标签事实。

## Impact

- Backend(Content)：`app/application/asset_service.py`（`reference_dam_media`、`_auto_tag`、`run_parse`、删除 `_initial_dam_tags`）、`app/application/task_service.py`（`enqueue_asset_parse` 透传触发用户）、`app/api/assets.py`（`trigger_parse` 透传用户）、`app/api/dam_proxy.py`、`app/adapters/dam_contract.py`。
- Backend(DAM)：`routers/media.py`（AI 打标状态读 / 手动重跑）、`routers/upload_tasks.py` 或 media 路由选定其一，`schemas/` 对应响应。
- Frontend：`src/app/(dashboard)/dam/page.tsx`、`src/lib/api/dam.ts`。
- Tests：Content 标签解耦与解析分支、dam-proxy 新路由、前端静态断言；真实容器 Cookie/HMAC 验收。
- **明确不做**：不新增 Alembic 迁移、不改表结构（DAM `ai_tag_*` 列与 Content `tags_json/parse_status` 均已存在）、不新增中间件/队列/第二套链路、不新增 provider 耦合。
