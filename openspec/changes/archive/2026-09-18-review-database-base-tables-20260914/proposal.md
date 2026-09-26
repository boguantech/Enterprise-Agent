# 数据库底表冗余与死表收口

## Why

当前 Content 与 DAM 底表存在已证实的运行库迁移漂移，以及待收口的 staging/正式素材双写、场景配置双表、泛型 JSONB 配置和多态记忆 scope。若不先固定消费方和事实唯一性，继续加字段会扩大影子事实与部署不一致。

## What Changes

- 为每张纳入范围的底表建立“读取方/事实唯一性/文档依据”证据清单。
- 按 P0–P3 处置 `upload_tasks`/`media_files`、`memory_entries`、配置表、scene 绑定表和标签表的冗余或过度设计。
- 先执行既有 DAM 012 租约迁移并补齐 worker 运行闭环；不新增迁移表。
- 对无法证明读路径的表保留并标记待证，不依据 seed-only 写入直接删除。

## Non-goals

- 不重写 Content/DAM ORM，不建立跨库外键。
- 不新增请求层、状态库、审批账本、Redis 或 provider 分支。
- 不使用普通文件 hash/sha256 作为审计或验收门禁。

## Impact

影响 `apps/api-dam` 任务/素材/审核模型、`apps/api/content` 配置/Memory 模型、Alembic 迁移和审计文档。实施必须先生成读写调用图，再做可回滚的 expand/contract。
