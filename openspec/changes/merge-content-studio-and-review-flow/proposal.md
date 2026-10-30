# 合并创作台与审核发布链路

## Why

`frontend-source-20261030.zip` 是 `65d4c2a`（2026-10-20）时代的前端快照，比当前分支 `fix/issues-20261027` 旧。整包覆盖会回退 2026-10-26 之后已验收的 DAM 审核版本、上传续期与预览修复。本次只揽取其中符合八条确认行为的新增，并补齐现有后端做不到的三处缺口。

## What Changes

- 品牌与产品合并到一个页面：上方品牌资产、下方产品服务。每个工作区只有一个品牌，产品有多个，配置规范复用现有 BrandKit 编辑。后端补工作区品牌唯一约束，产品级品牌规范不再开入口。
- AI 助手与图片创作并入创作工具导航组。
- 选题、内容、脚本合并为一条可回退的创作台流水线。删除 `/content/topic`、`/content/article`、`/content/script` 三个独立页面，旧链接跳到创作台对应步骤。
- 创作台与图片创作的产出都进审核中心。图片任务完成后生成一条 `Creation`，复用现有审核批次，不给 `Asset` 加审核状态。
- 审核通过的图片与内容一样进发布中心，发布任务仍由 `Creation` 审核提交产生。
- 知识库与创作台可从素材中台导入，复用 `GET /api/v1/assets/dam-candidates` 与 `POST /api/v1/assets/dam-references`。
- 发布中心提供两个独立动作：送素材中台，或送知识库。送知识库时在同一事务内再投影一份到素材中台；送素材中台时不同步到知识库。回投复用 DAM 上传任务，文件来源改为服务端已有资源。

## Non-goals

- 不整包覆盖 zip。丢弃登录页预填凭据、报告页去掉发布跳转、发布页删减的约 295 行，以及 zip 中比当前分支更旧的 `dam.ts`、审核页、脚本页、上传与预览实现。
- 不新增聚合端点，不给 `Asset` 加审核字段，不新建第二套素材库或审核链路。
- 不迁移 152 个端点到 `/api/v1/content/*`，不改 DAM 审核版本、上传续期与预览的现有契约。

## Impact

- 前端：`frontend/src/app/(dashboard)/layout.tsx`、`content/offers/page.tsx`、`content/studio/page.tsx`、`content/page.tsx`、`content/knowledge/page.tsx`、`content/publish/page.tsx`、`content/_components/studio-real-pages.tsx`、`content/brands/_components/brand-kit-editor.tsx`。
- 后端：`apps/api/content` 的 BrandKit、图片任务、审核批次与发布任务；`apps/api-dam` 的上传任务增加服务端已有资源来源。
- 被删除的三个独立创作路由的调用方需一并改为创作台。
