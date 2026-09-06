## Why

Content 商品、报告、策略仿真和图片工作台仍把机械覆盖率、内部字段名、只读平台配置和不适用于当前素材类型的动作暴露给业务用户，造成信息噪声与错误能力暗示。需要在不新增 API、数据表或回退链路的前提下，统一业务语义和控件可见性。

## What Changes

- 商品策略页把“创作准备”改为紧凑行动状态，删除机械百分比、总库分母和“生成就绪”口号。
- 商品素材页只对视频素材展示基础视频分段入口；图片、文案、文档和音频不显示该动作。
- 成效分析复用现有平台指标目录把内部指标 key 映射为中文，并以一个日期区间组件承载起止日期；删除“数据范围：当前企业”等无操作价值文案。
- 策略仿真通过统一内容类型语义映射显示中文，不再回显 `article` 等内部枚举。
- 图片创作删除无法在页面控制的“高级设置”只读区，不复制平台配置。
- 内容工坊按创作列表、发布前确认、审核队列三种视图显示各自控制项，删除重复批次选择、无效跨视图筛选和兼容流程赘述。
- 发布前确认把已有结果明确为内容级预测；达人选择不伪装成达人模拟测算，只复用现有策略仿真入口。
- 商品策略页将四组绑定/推荐内容改为扁平列表，以留白和分隔线替代嵌套卡片线框。
- 修正脚本空结果稳定文案和商品名称示例占位文案。

## Capabilities

### New Capabilities

- `content-surface-clarity`: 约束 Content 可见语义、条件动作、日期区间和只读配置去噪。

### Modified Capabilities

- `content-browser-acceptance`: 增加四个真实页面的中文语义、条件可见性、桌面和窄屏交互验收。

## Impact

- Frontend：Offer 详情、Content Workbench、Reports、Strategy Simulation、Image Studio、共享日期区间和语义标签 helper。
- Backend：继续复用现有 Asset `asset_type`、Coverage、metrics catalog 和 report API；不新增端点或持久化字段。
- Docs/tests：更新 Content handover、功能核对、用户手册、浏览器验收表及定向静态/浏览器测试。
