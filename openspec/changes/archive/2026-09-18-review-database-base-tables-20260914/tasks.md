# 任务

- [ ] 盘点 Content/DAM 全部表，补齐 FK、触发器、函数、视图和代码读写矩阵。
- [ ] 复核 `usage_events`/`content_audit_records` 是否双写，并冻结最小字段投影。
- [ ] 复核 `capability_presets`/`media_capability_defaults`/`account_quota_policies` 的唯一解析入口。
- [ ] 退场 `UploadTask` 的脚本/标签 JSON 缓存，归一对象标识字段。
- [ ] 在目标 PostgreSQL 生成最终 schema catalog（表/FK/触发器/函数/视图/索引），对照模型与 Alembic 退场历史。
- [ ] 冻结 Content/DAM 两侧收据的单写边界与跨域幂等关联。
- [ ] 盘点状态枚举和 JSON/JSONB 字段，补 CHECK、版本及刷新契约。
- [ ] 证明启动 auto-seed/Golden Seed 的配置写入均有唯一运行时读取方，移除生产静默覆盖。
- [x] 复核 Content→DAM IAM projection 的只读边界、撤销传播和 reconciliation 证据。
- [x] 部署并验证既有 DAM migration 012，复跑双 worker 租约与迟到结果保护。
- [ ] 为 `upload_tasks` 与 `media_files` 设计 expand/contract 迁移，删除确认后不再需要的镜像列。
- [ ] 选定唯一 scene 配置表，完成旧表只读迁移和双写禁止测试。
- [ ] 收紧 `memory_entries` scope/JSON 扩展并补齐删除、冲突和读取契约。
- [ ] 明确 `system_settings` 领域 key 禁写边界，完成专用配置归一。
- [ ] 明确 `custom_tags` 与 `media_tags` 回读/写入边界并补测试。
- [ ] 运行 OpenSpec strict、迁移测试、后端测试和真实 Compose 回归。
