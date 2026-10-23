# Why

2026-10-23八条内测工单经真实EgoLite、线上日志、只读数据库与对象HEAD复核并逐条裁决。需修复上传边界、知识结构/编辑、问答呈现、颜色身份、删除入口和多文件资料处理。证据与裁决：`temp/data/issues/2026-10-23/review/`；本地票据：`temp/data/issues/tickets/20261023.md`。

# What Changes

- Content素材25MiB单文件限制与30MiB代理请求体；清晰失败。
- 新推断全部七类使用明确标题/正文结构；Web与共享服务一致，不再字符串复制双写。旧记录不自动改。
- 知识库与商品知识统一完整查看/编辑，沿用GET/PATCH和分页。
- 知识问答保留换行、复用Markdown组件、保留可折叠思考。
- 颜色编辑按实体ID；删除菜单常显，明确关联删除影响。
- Content与DAM普通素材多选，串行逐项结果及失败重试。
- 多份文件作为同一商品资料，逐项提取/移除/结果确认；共享知识库调用同步调整。

# Capabilities

## New Capabilities
- `issue-batch-20261023`: 此批次授权行为及验收合同。

## Modified Capabilities
无独立主模型或领域合同重写；复用现有API。

# Impact

frontend现有Content/DAM页面与共享组件、Next配置；Content上传API与知识推断边界；对应测试及验收文档。无新数据库表、迁移、依赖、状态库、请求层；生产部署已获用户明确授权。不用subagent、不自动合并、不改历史知识、不新增回收站或批量多商品创建。
