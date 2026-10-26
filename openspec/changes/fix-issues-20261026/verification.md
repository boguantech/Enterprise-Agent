# 实施切面证据

环境在复核阶段已预检一次，后续不重复预检。生产取证与用户裁决位于temp/data/issues/2026-10-26/review。生产部署未批准。

| 切面 | 复现/根因 | 行为与删除项 | 定向验证 | 回滚 |
| --- | --- | --- | --- | --- |
| 02/13 审核轮次 | 线上409；v14任务保留v2成功回执；先写的回放/过期版本用例在旧处理器失败 | 版本命令、同轮回放、锁顺序、事实与回执原子提交；替代永久固定轮次无关key与先提交后存回执路径，三处页面调用同步 | DAM回归15 passed；Content adapter18 passed；tsc通过 | 回退该切片须同步三端调用；旧回执不删除 |
| 04/07/12 业务投影 | 已存理由被map丢弃，8列表头/7格数据；来源图与当前页面一致 | 保留当前理由；批量解析真实显示名；审核主区改业务信息；补齐成片上传人格；删除测试专用target_id兼容兜底 | DAM review/boundary/outbox22 passed；tsc通过。真实当前角色/两端字节验收待候选部署 | 无迁移，代码切片回退；模型事实不改 |
| 06/03 上传身份 | 本日2秒内两条同文件ready任务；成片无锁；旧storage测试提取已删除函数而直接失败 | 两页共用damService任务上传；同次key/policy/对象写入状态保留，完成回读；服务create/confirm正确回放且先存回执再提交；脚本明确必选；删除两份对象POST/confirm链与旧失效测试提取 | 复用原2个storage用例改测确认响应丢失/403，连同脚本来源共5 passed；DAM定向23 passed；tsc通过 | 同步回退服务与页面，无迁移；不删旧任务 |
| 09 上传边界 | 388MB TIFF在有效期内被300m网关拒绝，413误提示凭证过期 | 两域请求schema、S3签名及实际HEAD大小均限制500MiB；网关模板520MiB；同任务policy续期仅owner+pending，原错误提示删除 | 既有storage重试用例增加过期续期与超限零请求；既有S3策略用例验证范围；Content adapter18 passed；tsc通过。生产网关未修改，500MiB真实传输/内存验收待候选部署 | 恢复对应网关预算和服务/前端切片；无数据迁移 |
| 05/08 缩略图 | 缺thumbnail_key、生成图preview指向original；扩展扫描还发现DAM引用thumbnail误读original、短视频固定seek=1 | 复用Pillow/ffmpeg，移除整文件read、seek分支、原图兜底与普通文件hash；四个生图入口同步；两域限定Workspace dry-run/apply工具 | 既有资产用例验证实际2048px→512px独立文件及原图不变；既有DAM短链用例区分original/thumbnail；Content14、DAM23 passed，tsc通过。实际ffmpeg处理0.2秒视频产248B图；500MiB填充TIFF产248B图，tracemalloc峰2,108,778B、流关闭 | 无迁移；回填保留原图。500MiB填充文件为本地传输内存边界样本，不能冒充真实复杂TIFF解码或生产上传 |
| 01/10 正文 | 审核把Markdown当纯文本、摘要代正文；旧助手混合中文标点强调语法经现有解析器复现 | 单一Markdown组件移至共享目录，四页复用；详情用快照body或同Workspace本地原文；助手统一提示只规范新输出。删除旧组件路径，无重导出与历史文本重写 | 既有Markdown实际渲染8 passed；助手29 passed；DAM15 passed；tsc通过；真实页面验收待部署 | 同步回退详情DTO、共享组件调用与提示，历史消息/正文不改 |

新测试只覆盖已复现的审核回放/版本碰撞及其事务原子边界，不增加重复Happy Path。新安全字段断言扩展既有投影用例。范围完成后运行全量回归；本地绿灯不等于生产通过。
