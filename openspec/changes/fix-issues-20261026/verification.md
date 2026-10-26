# 实施切面证据

环境在复核阶段已预检一次，后续不重复预检。生产取证与用户裁决位于temp/data/issues/2026-10-26/review。下表为实施阶段记录；用户后续已批准部署，最终结果见文末。

| 切面 | 复现/根因 | 行为与删除项 | 定向验证 | 回滚 |
| --- | --- | --- | --- | --- |
| 02/13 审核轮次 | 线上409；v14任务保留v2成功回执；先写的回放/过期版本用例在旧处理器失败 | 版本命令、同轮回放、锁顺序、事实与回执原子提交；替代永久固定轮次无关key与先提交后存回执路径，三处页面调用同步 | DAM回归15 passed；Content adapter18 passed；tsc通过 | 回退该切片须同步三端调用；旧回执不删除 |
| 04/07/12 业务投影 | 已存理由被map丢弃，8列表头/7格数据；来源图与当前页面一致 | 保留当前理由；批量解析真实显示名；审核主区改业务信息；补齐成片上传人格；删除测试专用target_id兼容兜底 | DAM review/boundary/outbox22 passed；tsc通过。真实当前角色/两端字节验收待候选部署 | 无迁移，代码切片回退；模型事实不改 |
| 06/03 上传身份 | 本日2秒内两条同文件ready任务；成片无锁；旧storage测试提取已删除函数而直接失败 | 两页共用damService任务上传；同次key/policy/对象写入状态保留，完成回读；服务create/confirm正确回放且先存回执再提交；脚本明确必选；删除两份对象POST/confirm链与旧失效测试提取 | 复用原2个storage用例改测确认响应丢失/403，连同脚本来源共5 passed；DAM定向23 passed；tsc通过 | 同步回退服务与页面，无迁移；不删旧任务 |
| 09 上传边界 | 388MB TIFF在有效期内被300m网关拒绝，413误提示凭证过期 | 两域请求schema、S3签名及实际HEAD大小均限制500MiB；网关模板520MiB；同任务policy续期仅owner+pending，原错误提示删除 | 既有storage重试用例增加过期续期与超限零请求；既有S3策略用例验证范围；Content adapter18 passed；tsc通过。生产网关未修改，500MiB真实传输/内存验收待候选部署 | 恢复对应网关预算和服务/前端切片；无数据迁移 |
| 05/08 缩略图 | 缺thumbnail_key、生成图preview指向original；扩展扫描还发现DAM引用thumbnail误读original、短视频固定seek=1 | 复用Pillow/ffmpeg，移除整文件read、seek分支、原图兜底与普通文件hash；四个生图入口同步；两域限定Workspace dry-run/apply工具 | 既有资产用例验证实际2048px→512px独立文件及原图不变；既有DAM短链用例区分original/thumbnail；Content14、DAM23 passed，tsc通过。实际ffmpeg处理0.2秒视频产248B图；500MiB填充TIFF产248B图，tracemalloc峰2,108,778B、流关闭 | 无迁移；回填保留原图。500MiB填充文件为本地传输内存边界样本，不能冒充真实复杂TIFF解码或生产上传 |
| 01/10 正文 | 审核把Markdown当纯文本、摘要代正文；旧助手混合中文标点强调语法经现有解析器复现 | 单一Markdown组件移至共享目录，四页复用；详情用快照body或同Workspace本地原文；助手统一提示只规范新输出。删除旧组件路径，无重导出与历史文本重写 | 既有Markdown实际渲染8 passed；助手29 passed；DAM15 passed；tsc通过；真实页面验收待部署 | 同步回退详情DTO、共享组件调用与提示，历史消息/正文不改 |
| 11 文件夹下载 | 一个busy布尔值驱动所有行的打包标签 | 单任务同步锁，状态记录Workspace与文件夹，只有目标行显示进度；跨Workspace不投递旧任务提示。删除全局进度标签 | tsc通过；复用既有下载行为用例随全量回归；真实行状态验收待部署 | 仅页面状态，无数据库变更 |

新测试只覆盖已复现的审核回放/版本碰撞及其事务原子边界，不增加重复Happy Path。新安全字段断言扩展既有投影用例。范围完成后运行全量回归；本地绿灯不等于生产通过。

## 全量复核

- Content：623 passed、8 skipped；DAM：99 passed、2 skipped。真实PostgreSQL集成跳过项不计为通过。
- 前端：244 passed、10 failed。独立导出bbfba49运行得到238 passed、17 failed；当前10个失败名称均属于基线既有失败，代码文件未被本批修改。未为全绿删除这些失败或改产品文案。
- 删除2个失效静态测试：一个要求上传链内联在页面（实际行为已由既有storage harness覆盖）；一个强制显示已被用户裁决删除的技术元数据。成片路由用例以实际video/preview分支取代旧虚构摘要文案断言，保留全部类型/分支断言。本轮全量复核没有再新增测试文件/函数。
- 补充发现并先复现：reported.tiff被分类为other，导致上传后不进入缩图；加回TIFF文件类型并扩展既有限额用例。成片上传Session改为React state驱动禁用状态，ref只保留同步锁；删除新引入的渲染时ref读取。
- OpenAPI由当前本地FastAPI完整导出：248→252 paths，22个JSON Pointer变化；其中既有optimize-prompt/preview/video patch等漂移随实况同步，不新增对应业务实现。对象对齐与真实候选容器比较仍待部署批准。
- tsc、指定生产转发地址的Next构建、严格OpenSpec、diff检查通过。修改文件lint剩余3个与基线相同的set-state-in-effect错误，无新增lint错误，删除2个无用import。
- 全量文本日志、基线独立归档和dry-run清单位于temp/data/issues/2026-10-26/review。部署与回滚细节见deployment.md；生产尚未修改。
- 相对bbfba49的净变更已逐文件审阅：运行代码33个文件+590/-271（包含两个显式范围回填CLI与一次0行组件移动）；测试9个文件+204/-83。测试净增包含复现失败后已提交的3个审核事务用例，其余复用现有函数；不存在覆盖率目标。
- 三个增量上下文已打包在review/candidates，manifest记录运行代码版本c4078cb和精确文件清单，继承线上Linux依赖；routes-manifest所有五条代理均指向127.0.0.1:8001。候选尚未上传、构建或启动。

## 部署授权后的补漏

候选启动前沿生成资产生命周期继续复核，发现main._startup_recovery仍扫描file_hash缺失资产并整文件读取补算。该链会重新引入本批已移除的普通文件哈希，现删除整个旧补算段及其无用依赖，保留账号/任务/解析恢复。Content全量复跑623 passed、8 skipped，py_compile通过；不新增测试文件/函数。部署包重新生成后才启动候选。
## 最终投影收口

- 实测旧成片有 source_script_submission_id，但当前已通过脚本列表不返回该记录；旧界面错误显示“无”。最小修复保留关联 ID，只将未知标题显示为“未返回”，删除无脚本展示分支。无需扩大查询权限或补造标题。
- 同类检查发现前端审核 DTO 对严格 Content 投影仍补造类型、状态、时间与对象 ID。删除此旧兼容链路，直接使用现有必填合同；不改变后端投影和权限。
- 回滚：恢复前端镜像；验收：未知关联标题如实展示、真实审核列表/详情读取成功、既有定向测试及类型检查通过。

## 已批准部署与终验

- 四服务已切换：Content API/worker issues-20261026，DAM API issues-20261026，Frontend issues-20261026-final；systemd均active，Content健康数据库connected，DAM健康ok，公网/login 200，nginx -t通过。旧容器/单元保留；首次Content因独立worker心跳未刷新而启动失败，已自动回滚，再按DAM→worker新心跳→Content→Frontend顺序成功。
- 限定回填DAM3/Content35全部更新；38条原图大小未变、派生预览存在、DAM最长边≤480/Content≤512，剩余0。未扩Workspace范围。小PNG预览可比原图字节大，不能宣称逐文件都更小。
- EgoLite真实Cookie：脚本完整Markdown尾标、方案正文标题/强调/列表/表格；同task三轮审批v1→2、v3→4、v5→6，同轮回放不变、旧版本409；当前驳回理由和真实人员显示；成片8列表头/8格。
- 真实400MiB/500MiB TIFF的DB/HEAD字节均精确一致，超500MiB零任务；真实PNG任务注入ExpiredToken后同任务续期并完成。样本是133/166页1024px TIFF，分别>99.6%有效编码数据；不代表单帧500MiB解码压力。API主进程VmHWM保持103824KiB，cgroup峰值670420992B包含页缓存/子进程，不能当Python堆峰值。
- 大文件实测暴露确认响应超过15s而事实已ready：195060c在共享上传器仅针对Axios无响应网络错误自动回读原任务；ready完成、pending仍抛错、明确403不回读。复用既有2函数，RED后GREEN。最终线上一次create/store/confirm，加一次GET，真实确认响应丢失后自动完成，无手动重试。
- 真实新生图job 7c71f1bc完成：原图1640577B/1254²，独立预览22446B/512²，file_hash为空；商品素材页实际读取thumbnail，浏览器原图下载200且1640577B。
- 文件夹A运行时仅A显示进度，B禁用但普通文案；失败注入后返回原空间两按钮均释放，另一空间无打包进度。真实worker ZIP为340505B，浏览器fetch下载200，含2文件共340277B。SDK下载事件未捕获文件，后以同一真实任务URL经浏览器fetch取回，未伪造下载事件通过。
- 助手仅新会话真实输出：3列表/3strong/中文引号，旧会话未改；登录、知识库、发布页只读回归截图完成，未对外发布。
- 本轮自建4素材、1成片、1脚本、1图片任务/商品/生成资产、1助手会话均通过已有API清理；Content和脚本复读404，DAM列表无acceptance项。审批回执/删除记录/任务与派生缩图按审计合同保留，不宣称物理全清。
- 最终Frontend244 passed/10个基线失败；tsc/生产构建通过。后端最后全量Content623/8skip、DAM99/2skip；严格OpenSpec、diff检查结果随最终文档提交记录。无新增测试文件/函数；审核fixture改为实际review_task_id，原断言保持。

证据：temp/data/issues/2026-10-26/acceptance/*.json、review/{deployment-final.txt,preview-verification.json,generated-preview-readback.json,review-final-readback.json,frontend-final-full-tests.txt}。浏览器逐项表见docs/playbook/browser-click-acceptance.md；周报见temp/data/issues/reports/2026-10-26-weekly.md。

