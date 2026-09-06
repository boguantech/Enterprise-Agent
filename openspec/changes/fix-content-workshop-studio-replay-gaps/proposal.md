## Why

真实回放证明工作台存在运行 API 断链、删除后账本残留、输入校验静默、底层错误英文直出、图片 Provider 未配置、临时上传无法清理和图片状态残留等实现缺口（`ISSUE-09/10/12/13/14/15/18/19/20/21/22/27/37/38/39`，矩阵 `WORK-03`、`OFFER-07`、`BRAND-01~05`、`KNOW-03/04`、`KOL-02~04`、`ASSET-AI-01`、`STUDIO-01~05`）。`ISSUE-16/17` 还需要把已确认的产品口径落成可验证契约。最终全量回归又证明 `BRAND-05` 与 `KNOW-04` 缺少本轮独立 disposable fixture，且 `STUDIO-02/05` 必须在当前 Provider runtime 上重放，故本 change 重新打开补齐当前证据。AI Provider 独立续播进一步证明公开 Asset DELETE 会遗留该 Asset 的 `asset.parse` TaskRun，因此再次最小重开清理生命周期。未覆盖面回放随后证明 KOL 停用筛选在服务端分页后才由前端过滤，并且 KOL Modal 普通双击会形成 `201+500` 且错误不可见，因此本 change 按既有 owning 归属再次最小重开。

## What Changes

- 2026-07-30 未覆盖链路重开：`manual/content_studio` Creation 保存不再同步或自动运行 Oransim，而是在现有策略仿真页显式异步触发；`script_writer` 批次继续复用已有 `predict.oransim` 自动异步链，后续“全部 eligible Creation 自动异步”只保留为非本轮候选。
- 将 `StrategySimulationReview` 明确为 Creation 子资源，复用 `CreationService.delete` 在同一事务精确清理 review 与 `entity_type=creation` 的 TaskRun；删除后 API/数据库/UI 均不得残留。
- 补齐工作台运行 API 与 OpenAPI/frontend helper 的路径一致性，修正 Creation-job 生命周期、知识删除一致性、BrandKit/资产上传契约和 KOL 输入校验。
- 将 extract-text、Oransim 不支持平台和 Provider 未配置等失败映射成稳定业务语义，保留真实 `failed`/TaskRun/Creation 审计事实。
- 按分层契约补齐 context-preview 的 BrandKit/Memory 摘要、数量和解析/注入状态；继续复用各 Studio 已有的 `resolve_brand_voice()`、Memory `surface` 和 prompt 组装，不复制底层生成实现。
- 按单一事实归属修正 Topic Plan 生成结果与历史的重复呈现，复用同一个 `topic_plan_id`。
- 将 Right Codes 接入现有 ImageProvider 抽象：OpenAI-compatible 异步提交、有界轮询、默认 `gpt-image-2` 可配置覆盖，支持文生图、参考图和 refine，前端不变。
- 为 cover/brief/poster 空结果、模式切换、参考上传取消/失败建立明确空态和清理语义；不使用 placeholder ImageJob 判定 Provider 通过。
- 用 fresh Offer/BrandKit/Knowledge fixture 在真实浏览器补齐文件建议品牌语气的有效/无效分支、Knowledge 非流式与 SSE QA、刷新复读和精确清理。
- 在当前已注入的真实 Provider runtime 上有界重放 Article cover 与 Image Studio 成功/失败分支，每项最多 4 次提交、每项最多 30 次轮询。
- 让公开 Asset DELETE 在删除 Asset 前精确删除同一 Asset 的 `asset.parse` TaskRun，并用真实视觉打标回放证明任务、文件和对象无残留。
- 让 KOL active/inactive/all 在服务端过滤后分页，保持 total、页码、DOM 与刷新结果一致。
- 为 KOL profile/relation 写入增加前端 in-flight 提交锁，并将唯一约束冲突映射为稳定 409 和可见业务错误。
- 只重跑绑定 Studio/工作台矩阵 ID，完成后再全量回归。

## Capabilities

### New Capabilities

- `content-workshop-studio-replay`: 工作台运行契约、分层生成上下文摘要、Topic 单一事实呈现和图片 Provider/临时上传状态语义。

### Modified Capabilities

None. 现有 Content API、Asset、Creation、ImageJob、TaskRun 和前端 request/API 模块继续复用；本 change 不迁移表、不新增第二套生成或素材请求层。

## Impact

- Backend：Content context/topic/script/image/brand/knowledge/strategy/KOL 服务、ImageProvider 工厂与现有 schemas/OpenAPI。
- Frontend：`studio-real-pages`、Topic/Article/Script/Image 页面、现有 `contentApi`/`appsApi`/`creationsApi`/`imageGenerationApi`/`assetsApi`。
- 2026-07-30 重开影响：现有 Creation create/delete、Strategy Simulation review API/service、`predict.oransim` TaskRun handler、策略仿真页与 prediction status；不新增表、页面、请求层或队列。
- Runtime：Right Codes Provider 环境变量和异步 task polling；密钥只由运行环境注入。
- Acceptance：`ISSUE-16/17/19` 先完成契约/Provider 前置，再使用 `acceptance-` fixture 复读、清理和浏览器证据；重开范围包含 `BRAND-05`、`KNOW-04`、`STUDIO-02/05` 当前 replay；真实平台账号在本 change 只读。
