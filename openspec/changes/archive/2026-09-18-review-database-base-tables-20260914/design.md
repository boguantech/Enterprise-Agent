# 设计

## 事实边界

数据库是运行时唯一事实；staging 任务只能保存尚未确认的对象授权与状态，正式资源表保存可消费业务事实。快照是审核周期事实，不是主对象镜像。配置和授权各自只有一个写入主表。

## 处置策略

1. 使用代码静态引用、PostgreSQL catalog（FK/触发器/函数/视图）和运行查询日志三类证据确认读路径。
2. 对 `upload_tasks` 采用 expand/contract：保留兼容列，切换读取到 `media_files`，完成历史数据一致性检查后再删除冗余列。
3. 对 scene 配置先确定唯一 owner；迁移窗口内旧表只读，禁止双写。
4. 对 `memory_entries` 强化已交付 scope 的约束与删除语义；未来 scope 不以无 FK 预留。
5. 对 JSONB 设置建立领域 key 禁写清单；专用配置迁移完成后由专用表读取。

## 验证

每项处置均需有：迁移 upgrade/repeat/downgrade（若允许）、唯一性/并发测试、受影响 API 回读、worker 任务闭环和当前 Compose 运行证据。历史 seed 或静态 fixture 只能作为辅助证据。
