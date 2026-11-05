# 合并创作台与审核发布链路

## Context

当前分支已经具备 BrandKit、审核批次、发布任务、DAM 上传任务和 DAM→Content 素材引用。zip 新增的前端行为里，多数可以直接复用这些契约，只有三处后端做不到。本设计只补这三处，并说明为什么不能更简单。

## 逐条结论

| 行为 | 结论 | 依据 |
|---|---|---|
| 品牌与产品同页，配置规范可编辑 | 复用 | `brands` 的 colors、fonts、assetLinks、voice 端点已存在 |
| 每个工作区只有一个品牌 | 新增 | `brandkits` 没有 `(scope_type, scope_id)` 唯一约束 |
| AI 助手、图片创作并入创作工具 | 复用 | 只改导航，不改接口 |
| 选题、内容、脚本合并为创作台 | 复用 | 写入仍走 `topic_plans` 与 `creations` |
| 删除三个独立路由并跳转 | 前端 | 旧链接重定向到 `/content/studio?step=N` |
| 创作台产出进审核中心 | 复用 | `POST /creations/review-batches` 与 `POST /review-lists/{id}/submit` |
| 图片产出进审核中心 | 新增 | `ImageGenerationJob` 完成后只注册 `Asset`，审核批次只认 `Creation` |
| 审核通过进发布中心 | 复用 | 提交审核时 `PublishingService` 已按 `Creation` 建发布任务 |
| 知识库、创作台从素材中台导入 | 复用 | 列表走 `GET /assets/dam-candidates`；知识库导入文档时用 `POST /assets/dam-references` 取正文。`dam-references` 生成的是 Content Asset 引用，不是知识条目，所以知识条目仍由现有 `batch-upsert` 写入 |
| 发布内容回投素材中台与知识库 | 新增 | 只有 DAM→Content 引用，没有 Content→DAM 方向 |

## 缺口一：工作区品牌唯一

最小方案：给 `brandkits` 增加部分唯一索引，限定 `scope_type = 'workspace'` 下 `scope_id` 唯一，并在创建服务里先查后拒。

为什么不能更简单：只在页面上取第一条会让重复数据继续被写入，配置规范读到哪一条不确定。全表唯一会误伤产品级品牌规范，而本次只约束工作区品牌。产品级品牌规范不再开入口，已有数据保留但不新增入口。

同一模式：全仓创建 BrandKit 的路径只有 `BrandKitService.create`，约束加在这一处即可覆盖。

## 缺口二：图片完成后生成 Creation

最小方案：图片任务到达完成态时，在现有 `_persist_generated_asset` 之后写一条 `Creation`，`content_type` 取图片，正文指向该 `Asset`。审核与发布不做任何改动。

为什么不能更简单：给 `Asset` 加 `review_status` 会让可复用素材带上单一审核状态，同一素材被多处引用时状态互相覆盖，还要重做审核入口和发布任务。让图片绕过审核直接进发布中心则违反“先审核后发布”。生成 `Creation` 后，审核批次、审核提交、发布任务三条现有链路原样生效。

同一模式：`image_service.py` 有多处完成态调用 `_persist_generated_asset`，全部改为走同一个“注册 Asset 并生成 Creation”的收口，不逐处手写。

## 缺口三：发布内容回投

最小方案：发布中心两个动作。送素材中台调用 DAM 上传任务，文件字节由服务端已有资源提供，不经过浏览器。送知识库先写 `KnowledgeItem`，再在同一事务内调用同一个回投入口投影到素材中台。

为什么不能更简单：新增专用投影端点会让素材入库出现第二条路径，上传任务上的容量、确认与幂等约束都要复制一份。前端把正文下载成文件再上传会把正文当文件重传，失败后无法从服务端恢复，这是 zip 里创作记录的做法，不采用。

同一模式：文字内容与图片内容共用一个回投入口，按 `Creation` 取正文或图片字节，不分别为两种内容写回投。

## 文件级取舍

zip 共 217 个文本文件，与当前分支对比：181 个相同、32 个不同、4 个新增。基线是 `65d4c2a`（2026-10-20），当前分支在其后有约 30 个已验收提交。

### 揽取

| 文件 | 取什么 |
|---|---|
| `content/studio/page.tsx`（新增） | 创作台四步流水线 |
| `content/_components/studio-real-pages.tsx` | 知识库与素材中台导入、送发布、送分镜 |
| `content/brands/_components/brand-kit-editor.tsx`（新增） | 抽出的品牌规范编辑器 |
| `content/brands/[id]/page.tsx` | 改为渲染该编辑器的深链接页 |
| `content/offers/page.tsx` | 上方品牌资产、下方产品服务 |
| `content/offers/[id]/page.tsx` | 只取 `effectiveKit` 继承工作区品牌的读取 |
| `content/knowledge/page.tsx` | 素材中台导入 |
| `content/page.tsx` | 审核中心改名与创作记录页签 |
| `content/_components/creation-records.tsx`（新增） | 只取聚合查看，不取 `buildDamFile` 下载重传 |
| `layout.tsx` | 导航重组：创作工具组、品牌与产品、审核中心 |
| `settings/page.tsx` | 只取服务商预设回填 |

### 丢弃

| 文件 | 原因 |
|---|---|
| `login/page.tsx` | 预填 `admin@example.com` / `Admin@123456` |
| `content/reports/page.tsx` | 去掉指向发布任务的链接 |
| `content/publish/page.tsx` | 删除约 295 行，含成品视频上传与素材引用 |
| `lib/api/dam.ts`、`dam/page.tsx`、`dam/videos/page.tsx`、`dam/scripts/page.tsx`、`dam/audits/page.tsx` | 比当前分支旧，回退审核版本、上传续期与预览 |
| `lib/api/assets.ts`、`knowledge.ts`、`assistant.ts`、`creations.ts`、`http.ts`、`apps.ts` | 去掉 25MiB 限制、预览判定、`optimizePrompt`、`media_id`、审核冲突文案与 90 秒超时 |
| `next.config.ts` | 去掉 `proxyClientMaxBodySize` 与图片任务代理超时 |
| `content/assistant/page.tsx` 及移动的 `markdown-message.tsx` | 去掉提示词优化 |
| `content/_components/file-extract-dropzone.tsx` | 回退到旧的单文件提取 |
| 五个 `frontend/tests/*.test.mjs` | 配套删除上述已验收契约的断言 |

## Risks

- 图片 `Creation` 的 `content_type` 必须落在审核提交已识别的取值内，否则 `target_type` 判定会走错分支。
- 回投的服务端字节来源要复用上传任务的确认与幂等，不能绕过 `confirm_upload_task` 直接写素材表。
- 三个独立路由删除后，仓内所有指向它们的链接都要改为创作台，否则出现死链。
