# 同类扫描与处置

使用系统rg.exe，避免pnpm的rg.cmd转义管道符。扫描命令以 `rg -n -F -e <pattern> <roots>` 为准。

| 模式 / roots | 命中与处置 |
| --- | --- |
| approveReviewTask( / rejectReviewTask(；frontend | scripts、audits、videos三个生产入口全部携带task_version；共享damService唯一调用合同 |
| review_task( / execute_review(；Content与DAM | Content proxy/client传递当前版本并将版本纳入key；DAM先回放、再锁行/校验，事实与安全回执同事务提交；旧直接调用测试更新 |
| task_version / pending_review；DAM scripts/proposals | 两类本地编辑继续复用任务，先锁审核行再修改对象，和审核执行保持锁顺序 |
| uploaded_by / reviewer_id / reject_reason；DAM routers与Content DTO、前端 | 已接通Workspace聚合产生的用户ID安全名称批量投影；审核/成片同用，当前理由在脚本列表与详情保留。删除表格缺格、技术字段主区与测试专用target_id兜底，无第二身份库 |
| createUploadTask(；frontend/src | 已将两页重复对象POST/confirm删除，复用damService模块uploadDamFile；服务create/confirm补齐同一RequestReceipt回放及原子提交。凭证续期/大小边界在2.4补齐 |
| thumbnail_key / preview_uri；两域服务 | DAM已有ffmpeg，Content已有AssetService缩图；生成图preview_uri=storage_uri为同类缺口，2.5复用现有实现 |
| MarkdownMessage / selectedAudit.summary；frontend | 审核复用现有组件；助手按裁决仅修改模型新输出规范 |
| folderDownloadBusy；frontend | 素材页全局boolean误投所有行；2.7改为带Workspace/目录身份的单任务状态 |

该表随切片实施更新。回归使用生产处理器和adapter边界；显式stub不代表真实容器验收。
