# 前端系统性接线异常清单（2026-09-14）

范围：`frontend/src/app/(dashboard)/{dam,content,settings}/**`、`frontend/src/lib/api/**`。
已排除产品已退场的能力（`content/videos` 视频生成退场页、`content/proposals` 方案退场页、Oransim/系统控制台日志/内核系统升级、`/settings/oransim|version|logs`）。
"我方复核"= 本轮亲自 grep/读码确认；"扫描报告"= 仅由扫描产出、尚未逐条回放。

| # | 位置 | 现象 | 判定 | 严重度 | 我方复核 |
|---|---|---|---|---|---|
| W1 | `dam/page.tsx:629-632`（修前） | 「添加标签」无 `onClick`，且 `:613` 自述"不会在页面端补写标签"，与按钮矛盾 | 死控件 | HIGH | 已复核 → **本轮已修复**（真实写链路 + 文案修正） |
| W2 | `lib/api/dam.ts`（修前） | `uploadMedia()` 指向 `/api/v1/dam-proxy/media/upload`，该路由不存在 | 路径不存在 | MEDIUM | 已复核 → **本轮已删除** |
| W3 | `dam/page.tsx`（修前） | AI 打标状态（`ai_tag_status/attempts/error`）浏览器完全不可见，无法判断失败原因 | 能力不可达 | HIGH | 已复核 → **本轮已修复** |
| W4 | `dam/page.tsx:109,118` | `uploadedBy: "—"`、`thumbnail: ""` 常量；契约投影确无 `uploaded_by`/缩略图字段（allowlist） | 恒定占位 | MEDIUM | 已复核（仍存在） |
| W5 | `dam/page.tsx:683-685` | 预览弹窗文案"仅展示封面图"，但 `thumbnail` 恒为空 → 文案与事实矛盾 | 伪事实 | MEDIUM | 扫描报告 |
| W6 | `dam/videos/page.tsx:69,77` | 成片 `uploadedBy: "—"`、`thumbnail: ""`；搜索框按 `uploadedBy` 过滤 → 过滤恒无效 | 伪事实 | MEDIUM | 已复核（仍存在） |
| W7 | `dam/videos/page.tsx:101` | 上传弹窗 `uploadedBy: "shiwen"` 写死，且 createUploadTask 不回传该字段 | 伪事实 | LOW | 已复核（仍存在） |
| W8 | `dam/videos/page.tsx:70` | `associatedScriptTitle` 未解析时回退为 `source_script_submission_id`（UUID），`"无"` 分支与空态不可达 | 字段漂移 | LOW | 扫描报告 |
| W9 | `dam/audits/page.tsx:77` | `submittedBy: task.origin_actor_id \|\| task.workspace_id`；`DamReviewTaskProjection` 无 `origin_actor_id` → 渲染 Workspace UUID | 字段漂移 | MEDIUM | 已复核（仍存在） |
| W10 | `dam/audits/page.tsx:78-86,318,366-375` | `details.scenes/duration/resolution/associatedScript` 从未被赋值 → 恒空；`snapshot_json.target_audience/objectives` 键不存在 | 字段漂移 | MEDIUM | 已复核（仍存在） |
| W11 | `dam/audits/page.tsx:347,379-380` | 「下载大纲」「下载成片」只弹 toast，无下载请求；`:378` 却写"成片下载通道已就绪" | 未接线 + 伪事实 | MEDIUM | 扫描报告 |
| W12 | `dam/scripts/page.tsx:24-29` | 读 `script.metadata?.*`，但 `listLocalScripts` 返回的 `ScriptResponse` 无 `metadata` 字段 → 拍摄日期/状态/标签/关联素材恒空，筛选恒无效 | 字段漂移 | MEDIUM | 已复核（仍存在） |
| W13 | `dam/scripts/page.tsx:27` | `author: script.metadata?.author \|\| script.created_by` → 渲染原始 UUID | 字段漂移 | LOW | 已复核（仍存在） |
| W14 | `dam/audits/page.tsx:304` | 详情「来源域」`sourceDomain \|\| "dam"` 缺省回退伪造 | 伪事实 | LOW | 扫描报告 |
| W15 | `settings/page.tsx:122-131` | 发布平台/渠道选项为硬编码常量，不来自 API | 伪事实 | LOW | 扫描报告 |
| W16 | `studio-real-pages.tsx:125-164` | `SHIPPED_*_OPTIONS` 仅在 API 返回空时作为回退渲染 | 伪事实（fallback） | LOW | 扫描报告 |

## 建议的最小修复方向（未实施）

- W4/W6：不再渲染无来源字段（或显式标注"该来源不提供"），删除"仅展示封面图"等与事实矛盾的文案（W5）。
- W9/W10/W12/W13：要么在对应投影里补真实字段（跨域契约需两侧同改），要么停止渲染该列；不得用 UUID 或空值伪装成业务值。
- W11：接通真实下载（DAM 已有 `GET /media/{id}/download`、`GET /videos/{id}/download`）或删除按钮与"就绪"文案。
- W15/W16：把选项目录改为 API 驱动，或明确标注为静态文案。
