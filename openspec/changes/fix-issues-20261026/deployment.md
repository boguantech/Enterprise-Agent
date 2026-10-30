# 20261026 部署候选与验收计划

状态：用户已于2026-10-26明确批准按本计划执行四个服务切换、DAM3/Content35预览回填与真实浏览器验收，并要求沿用其他工单周报格式。分支fix/issues-20261026，基线bbfba49。

## 验证与已知限制

- Content全量623 passed、8 skipped；DAM全量99 passed、2 skipped。跳过项包括需显式隔离PostgreSQL的集成检查，不能计为真实容器通过。
- 前端全量244 passed、10 failed；基线归档运行238 passed、17 failed，剩余10项名称均在基线复现，涉及BrandKit/导航/工作坊布局/策略文案。本批没有新增失败，未修改这些域或删除这些失败。
- tsc和Next生产构建通过。构建显式使用CONTENT_API_INTERNAL_URL=http://127.0.0.1:8001；发布前递归检查routes-manifest代理目标。
- 修改文件lint剩余3项set-state-in-effect，与基线同位置、同规则；本批引入的ref渲染读取已修正，删除2个无用import。未禁用lint规则。
- 严格OpenSpec、diff空白检查通过。OpenAPI由当前本地FastAPI生成；候选容器启动后仍须与其实际导出对象逐字段对齐。
- 本地500MiB填充TIFF仅验证输入流内存边界；不替代生产大文件上传或复杂TIFF解码验收。

## 已核实运行形态

所有操作经Windows SSH，以deploy登录，sudo podman。主机network=host，工作目录/app。保留配置、挂载、权限和启动命令，环境变量仅在服务器受限文件或进程内转移，不输出、不进入Git。

| 服务 | 现有镜像 | 现有命令/挂载 | 候选 |
| --- | --- | --- | --- |
| Content API | localhost/reset-unified-content:issues-20261023 | uvicorn app.main:app --host 127.0.0.1 --port 8001；uploads可写，readiness只读 | localhost/reset-unified-content:issues-20261026 |
| DAM API | localhost/reset-unified-dam:issues-20261022 | uvicorn main:app --host 127.0.0.1 --port 18102；无挂载 | localhost/reset-unified-dam:issues-20261026 |
| Frontend | localhost/reset-unified-frontend:issues-20261023-color | ./node_modules/.bin/next start -H 127.0.0.1 -p 18100；保留entrypoint | localhost/reset-unified-frontend:issues-20261026 |
| Content task worker | localhost/reset-unified-content:dam-authority-reproject-20261016 | 原python -c启动task_worker_loop(worker_id="content-worker-lite")；uploads/readiness可写 | 同Content候选镜像；文章配图任务也走该生成路径，必须同步 |

DAM worker镜像与命令保留。该批未修改其循环或消息合同；不重建其他服务。当前systemd单元为container-<正式容器名>.service，PIDFile引用旧容器ID；切换时必须重新生成/安装对应单元，不能只rename后沿用旧PIDFile。

## 构建、切换与回滚

下列编号步骤保留准备阶段决策；实际执行结果见文末。最终Frontend已包含195060c确认恢复及412324c事实投影收口，镜像后缀为issues-20261026-final。

1. 三个本地增量构建上下文已准备在temp/data/issues/2026-10-26/review/candidates，manifest标记运行代码版本c4078cb及精确文件清单，尚未上传。后端从各自当前API镜像继承，只覆盖该批修改/新增的应用文件；无pip安装、数据库迁移或新配置项。Frontend从当前线上镜像继承，保留Linux node_modules，覆盖本地已通过生产构建的.next运行产物与next.config.ts；排除cache，不复制Windows node_modules。候选容器必须验证跨平台构建产物可用，失败即停止切换。
2. 记录旧容器与镜像、systemd单元和qian站点Nginx配置备份。配置/凭据备份保存在服务器仅所有者可读目录。普通文件按内容/对象比较，不生成hash。
3. 用旧容器的配置创建API/Frontend候选，临时只监听127.0.0.1:18001/18112/18101。健康检查、应用模块导入、ffmpeg/Pillow实际生成缩图、Content OpenAPI对象对齐通过后才切正式服务。候选worker不与旧worker并行消费真实任务。
4. 协调短切换窗口：先停止旧Frontend接收不兼容的旧审核命令，再停止相关systemd服务；旧容器保留为*-previous-20261026。按原命令/端口启动新DAM、Content worker（等新heartbeat）、Content API、Frontend，重建对应systemd单元并daemon-reload。Content real-mode启动要求独立worker的fresh readiness，必须保持此顺序。验证/health、/login、worker readiness，失败立即恢复旧容器和原单元。
5. 只改/etc/nginx/conf.d/reset-unified.conf的qian站点/unified-platform对象上传location：300m→520m。保留其他路由30m和其他站点配置；nginx -t通过后reload。仓库edge模板对应预算已改。失败恢复该文件备份并reload。实际文件名经nginx -T确认，替代原计划误记的qian.cooingcode.space.conf。
6. 最后以真实Cookie会话执行下表。任何失败记录实际状态，不回退到模拟成功。回滚应用时同步回退两域审核合同与前端，避免新旧版本命令混用。

## 回填范围与回滚

已执行只读dry-run：DAM Workspace ebb37162-141d-59dd-8ca2-3533bbfecbdf共3个候选；Content Workspace ef8919c1-a9e1-4511-a86e-1ca240c760f8共35个候选，原文件均存在。清单在temp/data/issues/2026-10-26/review/{dam,content}-preview-dry-run.json。

批准后先重跑dry-run并核对ID集合；新增范围停止该项并报告。apply前在服务器受限文件保存精确ID的旧thumbnail_key/preview_uri。顺序运行，无全库扫描或并行回填：

```text
DAM: python -m workers.repair_thumbnails --workspace-id ebb37162-141d-59dd-8ca2-3533bbfecbdf --apply
Content: python -m app.scripts.repair_asset_thumbnails --workspace-id ef8919c1-a9e1-4511-a86e-1ca240c760f8 --apply
```

工具仅新增派生文件并条件更新预览指针，保留原图与业务内容。逐条记录结果/错误；读取实际缩图字节和尺寸，再次dry-run确认剩余。失败保留可继续的清单，不改成ready成功。回滚只对仍等于本轮新指针的行恢复备份旧值，避免覆盖并发更新；派生文件可保留作审计，不删除原文件。代码回滚与指针回滚分别记录。

## 真实浏览器与数据验收

继续使用EgoLite，新建本阶段TaskSpace并复用已有Cookie。登录会话若失效再用阻塞式方式请求所需信息。检查表写入docs/playbook/browser-click-acceptance.md，表头为检查项/角色/结果/备注。

| 工单 | 最小可验证切面 |
| --- | --- |
| 01/10 | 打开脚本/方案审核，标题、列表、表格、强调来自完整正文；旧助手消息字节不改，新回答观察规范Markdown；真实模型响应未满足则记录，不伪造输出 |
| 02/13 | 用显式测试脚本完成修改重提、审核、同轮重复请求、旧版本拒绝；核对同轮仅一次版本递增/outbox；不改客户真实待审脚本 |
| 04/07/12 | 已驳回脚本显示当前理由；真实提交人/审核人/关联脚本；成片8列表头与8格数据逐列一致 |
| 03/06 | 未选脚本阻止提交；快速连点一次上传；注入确认响应丢失后同任务恢复；DB核对只一条成片，不删除既有重复成片 |
| 09 | 真实400MiB级TIFF及500MiB边界上传、超限零创建、413容量提示、过期policy同任务续期；记录对象实际大小与进程内存，样本无用户敏感内容 |
| 05/08 | 3+35存量逐条读预览指针、对象字节/尺寸；真实新生图持久化独立preview；原图下载大小不变。发生模型计费调用按本批真实验收范围执行并记录 |
| 11 | 两个文件夹A/B，A打包时只有A显示进度且B无新增任务；完成/失败释放；切Workspace不污染其他行 |
| 回归入口 | 登录、素材、脚本、审核、知识库、发布、AI助手逐页打开与截图；缺数据/缺角色明确记未验证 |

只清理本阶段显式创建的测试资源；不自动合并或归档change。全部生产验收完成后，才生成带前后图的最终周报。

## 实际执行结果

- 四个正式服务均已切换、systemd active：Content API/worker使用localhost/reset-unified-content:issues-20261026；DAM API使用localhost/reset-unified-dam:issues-20261026；Frontend使用localhost/reset-unified-frontend:issues-20261026-final。Content健康数据库connected、DAM健康ok、站点/login 200。DAM worker及其他容器未替换。
- 启动前发现Content恢复任务仍补算普通文件hash，删除被替代链路后重新跑Content全量623/8skip并重新打包。候选OpenAPI对象252路径与本地完全相等；ffmpeg/Pillow真实产图通过。
- 首次四服务切换Content因worker freshness不满足而失败，立即恢复原四服务。纠正启动顺序为DAM→新worker且fresh heartbeat→Content API→Frontend后完成；未绕过readiness。
- 原四个容器保留为*-previous-20261026，原inspect/systemd/Nginx及指针备份位于/var/lib/reset-unified/deployments/issues-20261026（受限权限）。Frontend验收追加修复的两个恢复点为*-previous-20261026-confirm和*-previous-20261026-final。完整合同回滚使用原四服务；仅最终前端修复可恢复final检查点。
- Nginx实际文件/etc/nginx/conf.d/reset-unified.conf，qian对象上传location 520m已生效，其他路由30m不变。nginx -t通过；另一个站点boguaninfo.com的既有重复server_name warning未扩入本批。
- 执行前dry-run ID集合仍为精确DAM3/Content35；apply全部更新，剩余0；38条派生预览存在、最长边480/512、原文件大小不变。回填之外只创建本批隔离验收资源，清理通过；保留原始资产、审计事实及派生文件保留合同。
- 真实验收暴露大文件确认已ready但响应超15s。共享上传器仅对Axios无响应错误自动GET原任务；pending仍失败、明确403不掩盖。195060c完成既有函数RED/GREEN后候选部署；真实丢失200确认响应时一次create/store/confirm+一次GET自动完成。
- 最终投影删除前端补造审核事实兼容分支；已有非空脚本ID但标题未返回时如实显示“未返回”。线上列表/详情正常，成片8列8格。既有测试fixture按真实review_task_id改写，保留断言；最终244通过/10基线失败、tsc和生产构建通过。
- 浏览器逐项结果及材料：docs/playbook/browser-click-acceptance.md、temp/data/issues/reports/2026-10-26-weekly.md。未推送、合并或归档change。
