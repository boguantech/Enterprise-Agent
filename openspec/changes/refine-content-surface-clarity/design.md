## Context

当前四页问题来自同一种结构性原因：服务端内部事实被直接当成用户文案，或同一事实被重复包装成无操作价值的卡片。Coverage 的百分比是绑定数除以商品全部库存，但真实生成就绪只要求至少一条绑定知识；Asset slices 对图片也会产生一条技术 frame；Reports 已有平台 metrics catalog，却直接回显指标 key；Image 高级设置完全不可编辑。

## Goals / Non-Goals

**Goals**

- 用户只看到可理解、可行动且与真实能力一致的状态。
- 复用现有 API 与组件边界，统一内容类型和平台指标中文语义。
- 桌面与窄屏保持单一、紧凑、键盘可用的筛选体验。

**Non-Goals**

- 不实现视频转写、镜头语义识别或新视频 provider。
- 不改变 Coverage、Asset slices、Reports 或 Creation 的公开响应合同。
- 不新增日期库、素材链路、metrics fallback 或平台配置副本。

## Decisions

### 1. 创作准备只表达行动状态

保留现有 Coverage API，但页面只展示已选知识、已选素材、已有选题及现有 `next_action` 的中文动作。百分比、商品全库分母和 `is_ready_to_generate` 文案不展示；下方既有绑定列表仍是详细事实来源。

### 2. 视频分段入口按真实业务类型显示

列表仅在 `asset.asset_type === "video"` 时显示“查看视频分段”。现有后端可用能力仅为 MIME/ffprobe 元数据、首帧缩略图和 30 秒基础分段；不把该能力称为视频内容识别。图片/文案继续保留查看、修正、重新识别和识别记录等适用动作。

### 3. Reports 复用 metrics catalog

Reports 通过现有 `publishApi.getMetricsCatalog()` 读取后端中文 label，和发布中心共用一个 label resolver。未知指标不得回退显示内部 key；只隐藏未知展示项，原始报告数据和 ROI 计算不变。

起止日期继续作为两个请求参数，但由共享 `DateRangeField` 在一个视觉组件内编辑；不引入第三方日期依赖。渠道选择复用 `NativeSelect`，删除数据范围口号。

### 4. 内容类型集中映射

创建纯展示 helper，将 Creation `content_type` 映射为统一中文。API、搜索和持久化继续使用原始枚举，避免把本地化文字写回合同。

### 5. 删除无控制权的只读配置

Image Studio 删除“高级设置”整段；真实生成质量与底层配置仍由既有 provider/capability/settings 管理，页面不复制只读值。

### 6. 内容工坊采用视图专属控制轨

保留现有 `view` 与 `selectedReviewBatchId` 状态，不新增筛选或批次状态。创作列表视图显示搜索、类型、来源和商品筛选；发布前确认视图显示左侧唯一批次列表；审核队列不再复制“最近审核”。主区发布前确认删除批次 `<select>`，移动端沿用左侧控制轨自然堆叠，不创建第二套移动控件。

发布前确认读取的 `oransim_prediction` 明确标为“内容级预估”。达人选择仍由现有 submit payload 保存，不触发新的预测。页面提供策略仿真入口，但不得暗示该入口会携带尚未提交的前端达人选择。

### 7. 策略关联列表扁平化

`StrategyLinksPanel` 保留一个主 section。`LinkColumn` 与 `RecommendationColumn` 改为语义分组和行列表：分组用间距与顶部细分隔线，条目用行级底部分隔线，不再使用 rounded/border/background 的嵌套卡片。交互按钮、数据源和 API 保持不变。

### 8. 稳定业务文案

脚本批次无结果继续复用单一常量，只补齐完整中文标点；商品名称输入改为任务导向占位文案。禁止为修复静态测试引入示例数据或新 fallback。

## Test Seams

- API seam：现有 Asset、Coverage、metrics catalog 与 Reports 响应，不新增合同。
- DOM seam：四个真实路由的可见中文、条件按钮、无内部 key/冗余文案。
- Interaction seam：日期区间键盘/点击修改仍产生同一 Reports 请求参数，视频按钮只在视频素材行可达。
- Browser seam：真实 cookie、当前 Compose、桌面与 390px 窄屏无 document 横向溢出。
- Workbench seam：三种视图只显示各自控制项，Review List submit 请求及 PublishingJob 状态合同不变。
- Offer strategy seam：四组绑定/推荐数据和按钮继续可达，分组与条目没有外围卡片线框。
