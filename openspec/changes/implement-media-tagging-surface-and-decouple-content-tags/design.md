## Context

事实来源是真实容器与当前源码（file:line 见 proposal）。仓库红线：业务事实唯一、高内聚低耦合、复用既有代码、不新增迁移/中间件/第二套链路；禁止用 mock/stub/静态 fixture 作为通过证据。

## Goals / Non-Goals

- Goals：消除 Content 对 DAM 标签的快照式二次维护；让 DAM 引用素材的标签由 Content 自己的机制产出；让 DAM 已实现的标签能力在浏览器侧真实可达且失败可解释。
- Non-Goals：不改 DAM 标签数据模型；不新增迁移；不改 DAM 打标 worker 的领取协议；不新增队列；不让 Content 消费 DAM 标签。

## Decisions

### D1 Content 不再拷贝 DAM 标签（事实唯一）

- `reference_dam_media()` 不再调用 `_initial_dam_tags()`；新建软引用时 `tags_json=None`，`parse_status="pending"`（如实表达"尚未打标"，而不是"已完成且无标签"）。
- 删除 `_initial_dam_tags()`（无引用即删，不留兼容层）。
- 影响面（已确认）：`broll_matching_service._flatten_tags`、`style_extractor`、`image_service` 对 DAM 素材的标签信号改由 Content 自己的打标提供；`assets.tags_json["custom"]` 不再包含 DAM `custom_tags`（符合"不引用 DAM 标签"）。

### D2 DAM 软引用素材复用既有解析/打标流水线

不新增触发面、不新增 worker：

- `enqueue_asset_parse(db, asset_id, *, local_user_id)` 把触发用户写入 `task_runs.params`（既有 `enqueue_task` 已支持 `params`）。
- `_handle_asset_parse`（`app/application/task_service.py:425`）从 `task.params` 读取 `local_user_id`，透传给 `run_parse`。
- `run_parse` 分支：当 `source_domain == "dam"` 且无 `storage_uri` 时，先经 `get_dam_media_access()`（既有 D-05 短时访问）把源文件流式落到 `tempfile`（沿用 `DAM_PROXY_MAX_BYTES` 上限），用该路径执行既有 metadata 提取 / slice 生成 / `_auto_tag`；**跳过缩略图落盘**（软引用不得把 DAM 字节复制进 Content 存储）；`finally` 删除临时文件。
- `_auto_tag(asset, metadata, *, image_path=None)`：新增可选覆盖参数（默认行为不变），使 DAM 素材能把临时文件路径交给既有 vision 调用。
- 触发点：`POST /assets/dam-references` 建引用后即入队（与 `POST /assets/{id}/parse` 同一队列、同一 handler），`POST /assets/{id}/parse` 保持为人工重打标入口。

### D3 DAM 标签写面只在既有路由上补"可达性"

- DAM 已具备 `PATCH /media/{id}/tags` 与 `tag-dimensions` 全套 CRUD，**不新增业务逻辑**；仅新增两处媒体级 AI 打标路由：`GET /media/{id}/ai-tags`（读 `ai_tag_status/attempts/error`）与 `POST /media/{id}/ai-tags/retry`（把关联 `UploadTask` 置回 `pending`，复用既有 worker 领取机制）。
- 不扩展 D-03 媒体投影（跨域严格合同，`extra="forbid"`），避免为展示字段改动契约版本；AI 打标状态走独立的媒体级路由。
- Content `dam_proxy` 侧只做"签名转发 + 账户权限"，新增：`PATCH /media/{id}/tags`、`GET /media/{id}/ai-tags`、`POST /media/{id}/ai-tags/retry`、tag-dimensions 的 `POST/PATCH/DELETE`（维度与选项）。全部复用 `DamContractClient._request` 既有签名与重放保护。

### D4 前端只呈现真实事实

- 「添加标签」改为真实写链路：从既有 `damApi.getTagDimensions()` 拉真实目录 → 选择选项（含城市快捷值）→ `PATCH` → 重新拉取素材。
- 新增目录维护 UI（维度/选项增删改）；权限由后端 `dam_editor`/`dam_admin` 强制，前端按后端业务错误提示，不前端伪造权限。
- 新增 AI 打标状态与「重新打标」；删除 `page.tsx:613` 与按钮矛盾的自述文案，改为与实现一致的真实描述。

### D5 验收规格漂移同批收口

引用已删除产品能力（Oransim / 系统控制台日志 / 内核系统升级 / `/settings/version|logs`）的失效规格按"被测对象不存在"处理，不以改绿方式掩盖；具体清单见证据文档。

## Risks / Trade-offs

- 自动入队意味着每次引用 DAM 素材都会排入一次视觉打标（既有 `_auto_tag_semaphore` 串行、`AUTO_TAG_TIMEOUT_SECONDS` 限时）。若 vision provider 未配置，任务会如实失败并把 `parse_status` 置 `failed`——这是诚实的失败，不是伪成功。
- Content 侧 `tags_json` 在打标完成前为空，DAM 素材的 b-roll/风格匹配信号会短暂缺失；打标完成后恢复。
- 目录维护 UI 暴露给 `dam_editor` 创建、`dam_admin` 改删（沿用 DAM 既有依赖），前端不做权限推断。
- D-03 投影不变，因此跨域合同无需版本升级；但 AI 打标状态不进入跨域投影，Content 其他域仍看不到 DAM 标签事实——这是"内容域不引用标签"的必然结果，不是缺口。

## Migration Plan

无数据库迁移。部署即生效；回滚为还原 `reference_dam_media`/`run_parse` 分支、`dam_proxy` 路由与前端接线。

## Open Questions

无。

### D6 D-05 短时访问按受众分别签名

`sigv4` 把 `Host` 纳入签名，因此一个预签名 URL 只能服务于一个端点。D-05 新增**签名内**的 `audience`（`browser` | `service`）：浏览器消费方（`dam-proxy`）取 `STORAGE_PUBLIC_ENDPOINT`（`http://localhost:9000`），服务端消费方（Content 的 D-05 调用方：`assets/{id}/file` 代理与 DAM 引用素材自打标）取 `STORAGE_ENDPOINT`（`http://minio:9000`）。

- DAM：`oss_client.get_download_url(..., public: bool)`；`GET /media/{id}/download?audience=`（默认 `browser`，向后兼容）。
- Content：`DamContractClient.get_media_download(..., audience="browser")`，`AssetService.get_dam_media_access` 固定传 `service`。
- 未给 `videos/{id}/download` 加 `audience`：目前没有服务端消费方（浏览器是唯一调用方），避免为假设需求提前扩展。

### D7 模型目录从代码移入 `system_settings`

`_BUILTIN_RECOMMENDED_MODEL_RULES`、`_STATIC_MODELS`、`_NON_CHAT_MODEL_PREFIXES` 三张代码内表全部删除，改由 `system_settings` 的三个 key 承载（见 `evidence/tech-debt-candidates.md` A2 段）。未配置时代码**不持有任何意见**：不过滤、不伪造回退目录、取 provider 目录首项。适配器默认型号一并外置，未配置即显式失败。
