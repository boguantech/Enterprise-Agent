# REPORT / SIM 真实回放证据

## 检查项 / 角色 / 结果 / 备注

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| REPORT-01 日期/渠道筛选 | 内容管理员 | 通过 | `/content/reports` 真实刷新；开始日期从 `2026-06-17` 改为 `2026-01-01`、结束日期改为 `2026-07-18`，渠道选择“其他渠道”，结果真实返回 1 条。 |
| REPORT-02 预测偏差与策略调整 | 内容管理员 | 阻塞 | 报告行真实显示预估 ROI `-`、实际 ROI `-`、偏差“仅内容表现，不计算 ROI”；策略抽屉明确“该内容未绑定商品，无法保存创作方向”，保存按钮禁用。解除条件：提供带真实 Offer 且有有效 ROI 的 disposable metrics job。 |
| REPORT-03 零/空成本不学习 | 内容管理员 | 通过 | 页面显示总成本 `¥0`、总营收 `¥0`、平均实际 ROI `-`、平均偏差 `-`，并明确“零/空成本记录保留表现，但不参与 ROI 学习”；行展示 `reading_count 12 / reading_users 0`。 |
| SIM-01 仿真与学习状态 | 内容管理员 | 通过 | `/content/strategy-simulations` 真实读取 Offer/平台/Creation；切换平台为“小红书”、搜索 `acceptance-` 后显示当前范围暂无创作内容；样本数 0、Offer/平台样本 0、阈值 20、平台权重 1.000、使用 Oransim 原始 ROI，明确评审只辅助发布判断。 |
| SIM-02 刷新仿真评审 | 内容管理员 | 阻塞 | 页面存在“刷新评审”按钮，但当前没有合法 `acceptance-` Creation；点击会为既有真实 Creation 写入评审，按安全策略未点击。解除条件：提供 disposable Creation/Review fixture。 |
| 临时数据清理 | 内容管理员 | 通过 | DB 复读 `acceptance-` Strategy Unit、Creation、Publishing Job 均为 0；本段没有写入。 |

## 脱敏请求/状态

- Reports 的日期/渠道筛选、策略仿真 Offer/平台/搜索均通过真实页面状态和同源 API 回读。
- 未把阅读/互动字段当 ROI；零成本样本 ROI 始终为 `-`，未触发学习/排序写入。
- 证据来源：Codex In-app Browser DOM 快照、PostgreSQL 只读查询（2026-07-18）；未保存私密字段或外部平台数据。
