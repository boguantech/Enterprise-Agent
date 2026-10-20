# 功能状态覆盖矩阵

验证日期：2026-10-10

教程页：103；去重有效成功业务状态：101；台账记录：141。

计数依据：verified、未明确排除业务计数、无 duplicate_of，且操作、结果、日期与本地截图齐全。

## 有效成功业务状态（101）

| 状态ID | 功能/页面 | 角色 | 前置条件 | 操作 | 实际结果 | 验证日期 | 截图 | 状态/计数说明 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| KNOW-QA-01 | 商品知识问答 | 全局管理员 | 已选择手册验收·澄心麦片，知识23条 | 输入每袋重量与冲泡方法问题；选择专业顾问；点击提问并等待正文和引用出现 | 返回35g、60秒热水或热牛奶冲泡、浓度和包装注意事项；引用知识3条，可用资料32条 | 2026-10-09T17:34:01+08:00 | [截图 1](screenshots/v2/qa-knowledge-answer.png) | verified / 计数 |
| IMAGE-REFINE-01 | 图片精修 | 全局管理员 | 新方形配图v1已完成 | 输入调整水杯位置和清晨侧光的精修指令，点击精修下一版，等待版本链更新 | 版本链增至2个版本，v2标记当前，近期图片新增94247d31；v1继续保留 | 2026-10-09T17:42:27+08:00 | [截图 1](screenshots/v2/qa-image-refined-v2.png) | verified / 计数 |
| DAM-UPLOAD-02 | 素材图片上传 | 全局管理员 | 上传合同修复已部署；管理员登录 | 重新选择1949B PNG测试图上传，等待素材列表回读 | 列表显示文件素材1，manual-oat-upload.png，图片，1949B；未出现未落库提示 | 2026-10-09T17:49:02+08:00 | [截图 1](screenshots/v2/qa-dam-upload-success.png)、[截图 2](screenshots/v2/qa-dam-persisted-detail.png) | verified / 计数 |
| DAM-LINK-01 | 素材关联脚本 | 全局管理员 | 测试PNG已入库；测试DAM本地脚本已批准 | 详情打开关联的拍摄脚本，点击测试脚本右侧建立关联 | 出现已关联提示，操作切换为解除关联；本地已批准脚本能够实际绑定素材 | 2026-10-09T17:50:30+08:00 | [截图 1](screenshots/v2/qa-dam-script-linked.png)、[截图 2](screenshots/v2/qa-dam-link-persisted.png) | verified / 计数 |
| TAG-DIMENSION-01 | 标签维度维护 | 全局管理员 | 测试素材详情的AI智能打标页签已打开 | 展开标签目录维护，输入手册验收·拍摄场景并点击新增维度 | 目录出现测试维度，提供该维度的新增选项表单 | 2026-10-09T17:52:12+08:00 | [截图 1](screenshots/v2/qa-tags-dimension-created.png) | verified / 计数 |
| TAG-OPTION-01 | 标签选项维护 | 全局管理员 | 测试拍摄场景维度已创建 | 在该维度输入工位早餐并点击添加选项 | 维度下出现工位早餐选项，可在素材标签选择中使用 | 2026-10-09T17:52:12+08:00 | [截图 1](screenshots/v2/qa-tags-option-created.png) | verified / 计数 |
| TAG-SAVE-01 | 素材人工标签 | 全局管理员 | 标签维度与工位早餐选项已创建 | 添加标签，选择工位早餐，城市输入上海，保存标签 | 页面提示素材标签已保存；列表和详情同时显示工位早餐、上海，原AI标签米色背景、纯色底图、卡其色块保留 | 2026-10-09T17:52:12+08:00 | [截图 1](screenshots/v2/qa-tags-saved.png)、[截图 2](screenshots/v2/qa-tags-persisted.png) | verified / 计数 |
| VIDEO-UPLOAD-01 | 本地脚本成片上传 | 全局管理员 | 本地拍摄脚本已批准；3秒手册测试MP4为4855B | 上传成片弹窗填标题、选择本地脚本和MP4，点击上传并提审；进入质量管理待审核成片并打开详情 | 审核详情出现手册验收·本地脚本成片演示，文件manual-oat-demo.mp4，等待审核，来源域dam，资源版本v1 | 2026-10-09T18:04:01+08:00 | [截图 1](screenshots/v2/qa-video-local-review-detail.png) | verified / 计数 |
| SCRIPT-SAVE-01 | 审稿后脚本保存与分类 | 全局管理员 | 脚本类型修复已部署；商品知识可用 | 脚本工作室选择1版、知识分享、关闭批量预测，生成；等待结构化结果和历史后进入内容工坊按脚本筛选 | 脚本生成与逐段编辑已保存；线上复读显示脚本专属类型（包括 script\_text\_post）统一标为“脚本”，来源标签按实际 source\_app 展示，未再因平台专属脚本类型回退为“图文”。 | 2026-10-10 | [截图 1](screenshots/v2/qa-script-type-and-edits-persisted.png)、[截图 2](screenshots/v2/qa-script-type-projection-fixed.png) | verified / 计数 |
| SCRIPT-EDIT-01 | 脚本逐段编辑 | 全局管理员 | 新生成脚本具有开场、正文、行动引导三段 | 分别编辑三段文本并逐段点击保存段落，再进入内容工坊复读 | 正文替换为35g、热水、60秒三镜头；删除未核实的中央厨房、健康适用人群描述；画布和工坊均显示新文本 | 2026-10-09T18:11:26+08:00 | [截图 1](screenshots/v2/qa-script-sections-saved.png) | verified / 计数 |
| SCRIPT-CROSS-REVIEW-01 | 脚本跨域送审 | 全局管理员 | 新生成脚本已经逐段修订并在工坊复读 | 送去确认，检查正文，点击提交审核；刷新质量管理并打开新条目 | 条目进入待审核脚本，详情为拍摄分镜脚本、来源域content、等待审核，显示编辑后正文与content-submission.v1快照版本 | 2026-10-09T18:17:50+08:00 | [截图 1](screenshots/v2/qa-script-cross-review-detail.png) | verified / 计数 |
| VIDEO-CONTENT-UPLOAD-01 | Content脚本成片上传提审 | 全局管理员 | 新Content脚本已人工批准；4855B测试MP4可用 | 上传成片填写测试标题，选择已确认Content脚本和测试MP4，点击上传并提审；在质量管理打开该成片 | 审批详情显示等待审核、manual-oat-demo.mp4、来源域content、提交b43549ea-274e-49ef-a501-1c6508417aaf、快照版本content-submission.v1 | 2026-10-09T18:28:50+08:00 | [截图 1](screenshots/v2/qa-video-content-review.png) | verified / 计数 |
| VIDEO-APPROVE-01 | 成片人工批准 | 全局管理员 | 本地脚本与Content脚本的测试成片均已上传提审 | 在质量管理逐条检查测试成片并点击同意通过；进入成品视频刷新复读 | 两条测试成片均显示已通过、可用、4855B，关联脚本标题分别对应DAM本地与Content来源 | 2026-10-09T18:28:51+08:00 | [截图 1](screenshots/v2/qa-videos-approved-persisted.png) | verified / 计数 |
| VIDEO-PREVIEW-01 | 成片在线预览 | 全局管理员 | Content来源测试成片已批准可用 | 在成品视频点击在线预览成片，再点击播放器播放，等待进度走完 | 真实video解码readyState4，duration3秒，播放进度走到0:03/0:03，无媒体错误 | 2026-10-09T18:30:07+08:00 | [截图 1](screenshots/v2/qa-video-preview-played.png) | verified / 计数 |
| KNOW-FILTER-02 | 知识搜索与类型组合筛选 | 全局管理员 | 查询参数修复已部署；澄心麦片包含3条手册验收知识 | 知识库选择澄心麦片，搜索手册验收，并把类型选为常见问题 | 只显示1条手册验收·一次冲泡多少？；背景资料不再混入；共1条、第1/1页 | 2026-10-09T18:32:14+08:00 | [截图 1](screenshots/v2/qa-knowledge-filter-fixed.png) | verified / 计数 |
| KNOW-ADD-01 | 手动新增商品知识 | 全局管理员 | 澄心麦片商品级知识已选 | 选择背景资料，填写手册验收·安全拍摄边界和拍摄防烫、禁用功效承诺说明，点击添加知识后搜索新标题 | 新增条目作为背景资料出现在知识列表，正文与提交一致 | 2026-10-09T18:33:09+08:00 | [截图 1](screenshots/v2/qa-knowledge-added.png) | verified / 计数 |
| KNOW-BATCH-01 | 批量新增与更新知识 | 全局管理员 | 已有手册验收·镜头清单条目 | 批量导入框分两行填写标题\|正文，第一行同名镜头清单，第二行新标题拍摄收尾，点击批量导入 | 提示新增1、更新1；列表保留修订后的镜头清单，并新增拍摄收尾，正文正确 | 2026-10-09T18:34:39+08:00 | [截图 1](screenshots/v2/qa-knowledge-batch-imported.png) | verified / 计数 |
| VIDEO-DOWNLOAD-01 | 成片下载落盘 | 全局管理员 | Content来源测试成片已批准；浏览器默认下载目录可写 | 成品视频点击该测试成片下载，观察Chromium下载事件并读取新落盘文件 | download completed，receivedBytes=totalBytes=4855；新文件manual-oat-demo (1).mp4与上传测试MP4逐字节一致 | 2026-10-09T18:35:26+08:00 | [截图 1](screenshots/v2/qa-video-download-source.png) | verified / 计数 |
| SCRIPT-APPROVE-01 | 批准Content脚本成为合格来源 | 全局管理员 | 新脚本已跨域进入待审核脚本 | 审核详情核对正文后点击同意通过；成品视频打开上传成片并选择新脚本 | 已批准脚本出现在来源下拉并成功用于成片提审；同一提交编号在成片审批详情保留 | 2026-10-09 | [截图 1](screenshots/v2/qa-video-content-before.png) | verified / 计数 |
| DAM-DOWNLOAD-01 | 图片下载落盘 | 全局管理员 | 测试PNG已入库且可下载 | 在素材详情点击下载到本地；读取Chromium完成记录和默认下载目录中的文件 | manual-oat-upload.png建议文件名落盘为manual-oat-upload (1).png，1949B，浏览器下载completed；与同源1949B测试PNG逐字节一致 | 2026-10-09 | [截图 1](screenshots/v2/qa-dam-download-complete.png) | verified / 计数 |
| TAG-AI-01 | 图片自动打标 | 全局管理员 | 上传图片后DAM处理任务运行 | 打开素材详情的AI智能打标，刷新后复读标签与任务终态 | 打标完成、尝试1次；米色背景、纯色底图、卡其色块已持久化 | 2026-10-09 | [截图 1](screenshots/v2/qa-tags-persisted.png) | verified / 计数 |
| OFFER-SUMMARY-01 | 商品摘要维护 | 全局管理员 | 手册测试商品已存在 | 商品详情编辑摘要，保存测试范围和冲泡说明；跨页返回复读 | 摘要保持35g、约60秒、包装为准和不作功效承诺的新文本 | 2026-10-09 | [截图 1](screenshots/v2/qa-offer-summary-persisted.png) | verified / 计数 |
| STRATEGY-CREATE-01 | 创作方向创建 | 全局管理员 | 澄心麦片已有受众和场景知识 | 策略新建填写手册验收·工位早餐认知教育，选择上班族、工位冲泡、认知教育，保存后跨页返回 | 方向持久化，显示启用中、正确受众与场景；部署计数修复后同页显示5选题，与历史一致。 | 2026-10-09 | [截图 1](screenshots/v2/qa-strategy-count-fixed.png) | verified / 计数 |
| STRATEGY-KNOWLEDGE-01 | 创作方向绑定知识 | 全局管理员 | 已创建测试方向 | 依次绑定一次冲泡多少、安全拍摄边界和镜头清单，再跨页复读 | 已选知识3条，三条记录均提供移除操作，关系已保留 | 2026-10-09 | [截图 1](screenshots/v2/qa-strategy-bound-knowledge-assets.png) | verified / 计数 |
| STRATEGY-ASSET-01 | 创作方向绑定图片 | 全局管理员 | 测试方向与精修图片存在 | 在推荐绑定素材点击精修v2图片，切离后返回策略详情 | 已选素材1，绑定generated-94247d31图片关系保留 | 2026-10-09 | [截图 1](screenshots/v2/qa-strategy-bound-knowledge-assets.png) | verified / 计数 |
| OFFER-COPY-01 | 新建商品文案素材 | 全局管理员 | 已进入测试商品素材页签 | 填写手册验收·冲泡镜头口播、正文和场景标签，点击新建文案素材并搜索 | 提示文案素材已保存，列表1条，已识别、可用，正文一致 | 2026-10-09 | [截图 1](screenshots/v2/qa-offer-copy-created.png) | verified / 计数 |
| OFFER-COPY-EDIT-01 | 修正文案素材名称与标签 | 全局管理员 | 新文案素材已保存 | 点击修正，名称追加防烫版，补充防烫标签并保存；策略推荐列表复读新名称 | 素材信息已保存，新名称和工位早餐、冲泡演示、防烫标签可见 | 2026-10-09 | [截图 1](screenshots/v2/qa-offer-copy-corrected.png) | verified / 计数 |
| BRAND-VOICE-01 | 商品品牌语气维护 | 全局管理员 | 澄心麦片商品级品牌规范存在 | 品牌资产打开测试商品配置，填写说明与清楚亲切节制语气，保存后刷新 | 说明与完整语气均保留，明确35g约60秒、包装为准和禁用功效承诺 | 2026-10-09 | [截图 1](screenshots/v2/qa-brand-config-persisted.png) | verified / 计数 |
| BRAND-LOGO-01 | 品牌视觉规范保存 | 全局管理员 | 测试商品级品牌规范已打开 | 上传演示Logo并设置主色\#D8C190、标题与正文字体Noto Sans SC；保存后刷新读取 | Logo已关联且实际解码；主色\#D8C190和两项字体配置刷新后保留 | 2026-10-09 | [截图 1](screenshots/v2/qa-brand-visual-persisted.png) | verified / 计数 |
| MEMORY-ADD-01 | 商品脚本记忆保存 | 全局管理员 | 测试商品记忆页已打开 | 选择当前商品和脚本创作，填写手册镜头表达偏好，保存 | 提示已保存；当前会被引用和记忆管理均出现该条，范围当前商品、脚本创作，使用中 | 2026-10-09 | [截图 1](screenshots/v2/qa-offer-memory-saved.png) | verified / 计数 |
| MEMORY-EDIT-01 | 商品记忆编辑 | 全局管理员 | 手册测试记忆处于使用中 | 记忆管理点击编辑，补充加水镜头小心烫手，点击保存 | 提示记忆已更新；当前引用区与管理区均显示新文本 | 2026-10-09 | [截图 1](screenshots/v2/qa-offer-memory-edited.png) | verified / 计数 |
| MEMORY-PAUSE-01 | 暂停商品记忆引用 | 全局管理员 | 仅操作刚创建的手册测试记忆 | 点击暂停使用，核对引用区与管理区；随后点击恢复使用 | 暂停后可用记忆0，原条目保留且显示已暂停和恢复使用按钮；没有删除记忆 | 2026-10-09 | [截图 1](screenshots/v2/qa-offer-memory-paused.png) | verified / 计数 |
| TOPIC-STRATEGY-01 | 策略选题持久化历史 | 全局管理员 | 创作方向已绑定3条知识1张图 | 策略点击生成选题，遇超时后未重试；从去选题工坊打开该方向历史 | 页面实际显示该策略5条选题和分镜要点；与远端只读5条持久化记录一致，旧列表计数缺陷单列。部署后新增一轮生成明确返回已生成5个选题，列表5增至10，无提前超时；复验不重复计数。 | 2026-10-09 | [截图 1](screenshots/v2/qa-strategy-topic-history.png)、[截图 2](screenshots/v2/qa-strategy-generation-fixed.png) | verified / 计数 |
| TOPIC-LIKE-01 | 选题偏好反馈 | 全局管理员 | 该策略5条选题可读取 | 对饮水机水温选题点击喜欢，刷新页面再读取 | 第四条喜欢按钮保持绿色选中，其余四条未选中，偏好已持久化 | 2026-10-09 | [截图 1](screenshots/v2/qa-topic-feedback-persisted.png) | verified / 计数 |
| MEMORY-RESUME-01 | 恢复商品记忆引用 | 全局管理员 | 手册测试记忆已暂停 | 点击恢复使用；离开页面并在重新登录后返回商品记忆复读 | 当前引用区重新出现修订后的防烫要求，管理区为使用中，提供暂停使用按钮 | 2026-10-09 | [截图 1](screenshots/v2/qa-memory-resumed-persisted.png) | verified / 计数 |
| IMAGE-GENERATE-02 | 方形商品配图生成 | 全局管理员 | 已选择澄心麦片；图生成模型可用 | 描述木桌、燕麦碗、包装、水杯和暖色晨光，允许品牌标题且禁止功效承诺；选择方图生成，刷新后打开75ff70c6历史记录 | 1254×1254图片真实解码，画面包含指定物品和暖色光线，未见减肥治疗健康功效文字；刷新后同图可打开 | 2026-10-09 | [截图 1](screenshots/v2/qa-image-request2-generated.png)、[截图 2](screenshots/v2/qa-image-request2-persisted.png) | verified / 计数 |
| KOL-CREATE-01 | 达人档案创建 | 全局管理员 | 指定工作空间管理员已登录 | 新增手册验收·冲泡演示员，账号manual\_test\_brew，领域冲泡步骤教学，保留效果字段为空；保存 | 达人池出现新档案，状态启用，粉丝播放互动无虚构数值 | 2026-10-09 | [截图 1](screenshots/v2/qa-kol-created.png) | verified / 计数 |
| KOL-RELATION-01 | 潜在合作名单维护 | 全局管理员 | 测试达人档案已创建 | 合作名单新增该达人，状态潜在、优先合作，备注未授权未签约未外发；保存后刷新 | 工作空间合作名单保留潜在关系和优先标记 | 2026-10-09 | [截图 1](screenshots/v2/qa-kol-collaboration-persisted.png) | verified / 计数 |
| KOL-EDIT-01 | 达人领域和风格修订 | 全局管理员 | 手册验收·冲泡演示员已存在 | 编辑领域为冲泡步骤与防烫教学，增加步骤字幕风格；保存刷新重新打开 | 编辑表单复读显示新领域及短句、近景演示、步骤字幕三项风格 | 2026-10-09 | [截图 1](screenshots/v2/qa-kol-edit-persisted.png) | verified / 计数 |
| KOL-RELATION-EDIT-01 | 合作优先级调整 | 全局管理员 | 当前工作空间已有测试潜在合作关系 | 编辑该关系，取消优先合作，备注普通候选待实际需求确认；保存刷新 | 名单中优先由是变为否，潜在状态保留，新备注可见 | 2026-10-09 | [截图 1](screenshots/v2/qa-kol-relation-edited.png) | verified / 计数 |
| ARTICLE-EDIT-01 | 图文正文修订保存 | 全局管理员 | 本次图文生成完成 | 在正文段落删除营销扩写，明确杯具准备、按包装加水、防烫和等待；点击保存段落；刷新后从历史重新打开 | 本次生成结果显示完整人工修订正文；历史复读保持一致 | 2026-10-09 | [截图 1](screenshots/v2/qa-article-edit-persisted.png) | verified / 计数 |
| ASSISTANT-ANSWER-01 | 助手商品知识问答 | 全局管理员 | 当前workspace已有澄心麦片知识 | AI助手新建测试会话，要求列出35g冲泡与防烫注意事项并引用；等待最终回答 | 最终答复给出冲泡三项、防烫四项和五条实际商品知识标题及ID；未见功效销量或虚构个人经历 | 2026-10-09 | [截图 1](screenshots/v2/qa-assistant-answer.png) | verified / 计数 |
| ARTICLE-REVIEW-SUBMIT-01 | 图文跨域送审 | 全局管理员 | 测试图文正文已人工修订并保存 | 内容工坊将测试图文送去确认，检查内容后提交审核；到质量管理打开对应方案 | DAM真实收到来源content的同一图文，来源提交e3be5811-a2bb-4d86-b2b3-f34462407add，正文是已修订稿 | 2026-10-09 | [截图 1](screenshots/v2/qa-article-cross-domain-detail.png) | verified / 计数 |
| ARTICLE-APPROVE-01 | 图文人工批准 | 全局管理员 | 质量管理已收到测试图文 | 核对图文和来源后点击同意通过；刷新详情，再从Content审核队列复读 | DAM详情审核通过；Content队列送审已送达、审批审核通过，右侧总状态审核通过 | 2026-10-09 | [截图 1](screenshots/v2/qa-review-status-fixed.png) | verified / 计数 |
| COVER-SUGGEST-02 | 获取图文封面建议 | 全局管理员 | 封面请求超时与DTO修复已部署；测试图文已保存 | 打开测试图文点击封面建议；按钮禁用显示正在获取建议；等待同一次请求结束 | 封面说明实际填入工位冲泡麦片三步演示，展示准备杯具、加水及等待过程，氛围专注实用；按钮恢复且无错误 | 2026-10-09 | [截图 1](screenshots/v2/qa-cover-suggestion-success.png) | verified / 计数 |
| DAM-VIDEO-UPLOAD-01 | 原始视频素材上传 | 全局管理员 | 准备4855B、3秒的manual-oat-demo.mp4手册测试文件 | 素材中台上传该MP4，等待入库，刷新后打开基本属性 | 素材列表增至2个文件；详情保留manual-oat-demo.mp4、4855B、上传时间与v1 | 2026-10-09 | [截图 1](screenshots/v2/qa-dam-video-upload-persisted.png) | verified / 计数 |
| DAM-VIDEO-PREVIEW-01 | 原始视频素材预览 | 全局管理员 | 测试MP4已入库 | 点击在线预览视频，再点击播放，等到播放结束 | 播放器实际播放至3秒结尾；DOM currentTime=duration=3、ended=true、readyState=4 | 2026-10-09 | [截图 1](screenshots/v2/qa-dam-video-preview-ended.png) | verified / 计数 |
| DAM-BATCH-DOWNLOAD-01 | 多素材批量下载 | 全局管理员 | 素材库已有手册PNG与MP4；下载扩展名修复已部署 | 勾选两个文件点击批量下载，观察两个完成事件，核对默认下载目录新文件 | MP4 4855B和PNG 1949B均completed，正确扩展名落盘；逐字节与源文件相同 | 2026-10-09 | [截图 1](screenshots/v2/qa-dam-batch-fixed-completed.png) | verified / 计数 |
| DAM-FILTER-TYPE-01 | 按格式定位素材 | 全局管理员 | 素材库有PNG和MP4 | 格式筛选从所有格式改为视频 | 列表由2项变为1项，只保留manual-oat-demo.mp4，图片排除 | 2026-10-09 | [截图 1](screenshots/v2/qa-dam-video-filter.png) | verified / 计数 |
| DAM-SEARCH-TAG-01 | 按人工标签定位素材 | 全局管理员 | PNG保存工位早餐标签；MP4无此标签 | 恢复所有格式，在搜索框输入工位早餐 | 仅返回带工位早餐标签的manual-oat-upload.png，MP4排除 | 2026-10-09 | [截图 1](screenshots/v2/qa-dam-tag-search.png) | verified / 计数 |
| TAG-OPTION-DELETE-01 | 删除未使用的标签选项 | 全局管理员 | 为清理演示创建了手册验收·过期拍摄批次及未关联素材的旧布景选项 | 展开标签目录维护，点击删除选项手册验收·旧布景 | 旧布景选项从目标维度消失，原工位早餐和上海保留 | 2026-10-09 | [截图 1](screenshots/v2/qa-tag-retire-before.png)、[截图 2](screenshots/v2/qa-tag-option-removed.png) | verified / 计数 |
| TAG-DIMENSION-DELETE-01 | 删除空的测试标签维度 | 全局管理员 | 过期拍摄批次已清空选项且未用于素材 | 点击该测试维度的删除维度，刷新素材详情再展开目录 | 手册验收·过期拍摄批次不再存在，其他目录及素材标签保留 | 2026-10-09 | [截图 1](screenshots/v2/qa-tag-retired-persisted.png) | verified / 计数 |
| DAM-LINK-CHANGE-01 | 素材关联调整 | 全局管理员 | PNG已入库；已批准Content脚本与本地脚本均可见 | 刷新素材详情后为Content脚本点击建立关联；核对按钮切换；刷新复读后再解除该Content脚本关联 | 建立关联请求成功，Content脚本显示解除关联；刷新后关系仍存在。解除后Content脚本恢复建立关联，本地脚本关系保留；未再出现幂等冲突。 | 2026-10-09 | [截图 1](screenshots/v2/qa-dam-content-script-linked-fixed.png)、[截图 2](screenshots/v2/qa-dam-content-script-linked-fixed-persisted.png)、[截图 3](screenshots/v2/qa-dam-content-script-unlinked-fixed.png) | verified / 计数 |
| KNOW-FILE-01 | 知识文件提取与持久化 | 全局管理员 | 已选择手册验收·澄心麦片商品级；准备手册测试TXT | 上传 manual-shooting-notes.txt，等待文件提取完成；核对新增条目标题、完整正文与商品归属；刷新页面复读 | 页面提示文件提取完成新增1；条目标题manual-shooting-notes.txt，正文完整包含拍摄准备、防烫边界、原片与成片归档、导入复核要求；刷新后仍显示同一条目 | 2026-10-09 | [截图 1](screenshots/v2/qa-knowledge-file-persisted.png)、[截图 2](screenshots/v2/qa-knowledge-file-persisted-refresh.png) | verified / 计数 |
| OFFER-COPY-CREATE-02 | 商品文案素材创建 | 全局管理员 | 已进入手册验收·澄心麦片商品详情的素材页；使用标记的手册测试文案 | 填写手册验收·文案素材演示2、事实性冲泡步骤与手册验收/冲泡标签，点击新建文案素材 | 列表提示文案素材已保存，筛选结果显示新素材、已识别、可用及完整正文 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-copy-created.png) | verified / 计数 |
| OFFER-COPY-EDIT-02 | 商品文案素材编辑 | 全局管理员 | 测试文案素材已创建 | 点击修正，将标题改为手册验收·文案素材演示2·修订并保存；按新标题搜索复读 | 页面提示素材信息已保存；新标题与原正文在筛选结果中复读 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-copy-edited2-persisted.png) | verified / 计数 |
| OFFER-COPY-DELETE-02 | 商品文案素材删除 | 全局管理员 | 测试文案素材已完成复读且仅用于手册验收 | 点击删除并确认；保留标题搜索条件复读列表 | 页面提示素材已删除，筛选结果为0条；其他商品素材标签仍保留 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-copy-deleted2.png) | verified / 计数 |
| OFFER-OVERVIEW-02 | 商品详情总览复读 | 全局管理员 | 手册验收·澄心麦片已存在且管理员可访问商品详情 | 打开商品详情总览，核对知识条目、素材文件、策略单元和选题数量 | 总览加载实际完整度与内容准备统计：知识27、素材7、策略1、选题15；页面无空白占位 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-overview-revisit.png) | verified / 计数 |
| OFFER-KNOWLEDGE-TAB-01 | 商品详情知识页 | 全局管理员 | 商品详情已有知识资料 | 切换知识页，等待知识列表与手动添加表单加载 | 商品知识页加载实际条目和添加入口，数据与知识库一致 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-knowledge-tab-revisit.png) | verified / 计数 |
| OFFER-STRATEGY-TAB-01 | 商品详情策略页 | 全局管理员 | 商品详情已有策略单元 | 切换策略页，等待策略绑定信息加载 | 策略页加载当前策略单元与已绑定内容 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-strategy-tab.png) | verified / 计数 |
| OFFER-BRAND-TAB-01 | 商品详情品牌页 | 全局管理员 | 商品详情已有品牌设置 | 切换品牌页，等待品牌规范加载 | 品牌页加载当前品牌语气、Logo、色彩和字体配置 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-brand-tab.png) | verified / 计数 |
| OFFER-MEMORY-TAB-01 | 商品详情记忆页 | 全局管理员 | 商品详情已有可用记忆 | 切换记忆页，等待记忆条目加载 | 记忆页加载已保存条目及启用/暂停管理入口 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-memory-tab.png) | verified / 计数 |
| OFFER-MATERIAL-LIST-01 | 商品详情素材列表 | 全局管理员 | 商品详情已有图片、视频和文案素材 | 切换素材页并清除搜索条件，等待列表加载 | 素材列表显示7条真实商品素材及识别状态、标签统计和操作入口 | 2026-10-09 | [截图 1](screenshots/v2/qa-product-material-list.png) | verified / 计数 |
| PUBLISH-FILTER-ARTICLE-01 | 发布中心图文筛选 | 全局管理员 | 已审核图文存在；平台账号未配置，当前发布保持草稿模式 | 发布中心选择平台小红书与类型图文，等待服务端列表完成；核对可发布数量、审核状态和配置草稿按钮 | 筛选返回1条手册验收·工位冲泡三步图文，标记小红书、图文、审核通过、待创建草稿；平台账号0导致配置草稿继续禁用 | 2026-10-09 | [截图 1](screenshots/v2/qa-publish-article-filter-fixed.png) | verified / 计数 |
| SCRIPT-PRECONFIRM-01 | 脚本发布前确认页 | 全局管理员 | 测试脚本已生成并保存，当前进入发布前确认 | 打开发布前确认页，核对脚本正文、合作达人选择区和提交审核按钮 | 确认页展示完整测试脚本与可选合作达人，提交审核按钮可用 | 2026-10-09 | [截图 1](screenshots/v2/w08-script-preconfirm.png) | verified / 计数 |
| SCRIPT-GENERATION-02 | 脚本版本生成结果 | 全局管理员 | 脚本主题和商品知识已准备；生成请求已等待到完成 | 等待脚本版本生成完成，打开历史中的手册验收·工位早餐演示结果 | 历史出现完整脚本正文和测试主题；来源为脚本工作室，结果可继续编辑 | 2026-10-09 | [截图 1](screenshots/v2/sc06-script-generated.png) | verified / 计数 |
| ARTICLE-REVIEW-QUEUE-01 | 质量管理待审核图文详情 | 全局管理员 | 图文已送达质量管理，尚未批准 | 打开质量管理待审核方案中的测试图文，核对正文、来源与同意/驳回操作 | 详情页显示待审核图文、来源信息与人工审批操作，正文可读 | 2026-10-09 | [截图 1](screenshots/v2/rv01-article-review-detail.png) | verified / 计数 |
| IMAGE-HISTORY-01 | 近期图片历史复读 | 全局管理员 | 图片创作已有已完成历史记录 | 打开近期图片中的测试配图，核对精修、重新生成与版本选择入口 | 历史图片实际加载，版本控制与精修入口可用，原图尺寸信息可读 | 2026-10-09 | [截图 1](screenshots/v2/im04-image-history-open.png) | verified / 计数 |
| IMAGE-VERSION-SELECT-01 | 图片历史版本选择 | 全局管理员 | 测试图片存在多个版本 | 在近期图片历史切换到v1版本，等待图片解码并核对当前版本标记 | v1图片实际解码并被标记为当前选择，版本列表仍保留其他版本 | 2026-10-09 | [截图 1](screenshots/v2/qa-image-version-v1-selected.png) | verified / 计数 |
| KNOW-FILE-SEARCH-01 | 知识文件标题检索 | 全局管理员 | TXT已成功提取为商品知识条目 | 知识库搜索框输入manual-shooting-notes并等待列表收敛 | 结果显示1条manual-shooting-notes.txt，正文完整可读 | 2026-10-09 | [截图 1](screenshots/v2/qa-knowledge-file-search.png) | verified / 计数 |
| KNOW-FILE-TYPE-01 | 知识文件类型筛选 | 全局管理员 | 已检索到manual-shooting-notes.txt | 在同一搜索条件下将类型筛选为背景资料 | 结果仍只显示该背景资料文件，标题与正文保持一致 | 2026-10-09 | [截图 1](screenshots/v2/qa-knowledge-file-search-background.png) | verified / 计数 |
| KOL-DOMAIN-FILTER-01 | 达人领域筛选 | 全局管理员 | 达人池已有手册验收·冲泡演示员 | 达人池领域输入冲泡步骤与防烫教学并等待筛选 | 结果只保留目标达人，领域与账号可读，状态启用 | 2026-10-09 | [截图 1](screenshots/v2/qa-kol-domain-filter.png) | verified / 计数 |
| KOL-POTENTIAL-FILTER-01 | 潜在合作关系筛选 | 全局管理员 | 工作空间已有测试潜在合作关系 | 切换合作名单并选择潜在状态 | 列表显示手册验收·冲泡演示员，优先否，备注与潜在状态可读 | 2026-10-09 | [截图 1](screenshots/v2/qa-kol-potential-filter.png) | verified / 计数 |
| PUBLISH-LIST-01 | 发布中心可发布列表 | 全局管理员 | 已有审核通过图文与成片；平台账号仍未配置 | 打开发布中心可发布内容并保持全部平台/全部类型 | 列表加载已审核成片、可引用素材和可发布内容；账号0且草稿按钮按权限禁用 | 2026-10-09 | [截图 1](screenshots/v2/qa-read-content-publish.png) | verified / 计数 |
| PUBLISH-XHS-FILTER-01 | 发布中心平台筛选 | 全局管理员 | 可发布内容包含小红书图文 | 平台筛选选择小红书，等待列表刷新 | 列表收敛到小红书可发布图文，草稿模式与账号阻断提示保持可见 | 2026-10-09 | [截图 1](screenshots/v2/qa-publish-xiaohongshu-filter.png) | verified / 计数 |
| ASSISTANT-LIST-01 | AI助手会话列表 | 全局管理员 | 当前工作空间已有助手会话 | 打开AI助手并等待会话列表加载 | 会话列表显示已有商品问答会话与归档入口，页面无空白占位 | 2026-10-09 | [截图 1](screenshots/v2/qa-read-content-assistant.png) | verified / 计数 |
| TOPIC-HISTORY-02 | 选题工作台历史加载 | 全局管理员 | 商品策略已生成选题历史 | 打开选题工坊，等待历史和商品筛选加载 | 历史列表显示手册验收·澄心麦片的选题条目，首条主题可见 | 2026-10-09 | [截图 1](screenshots/v2/qa-read-content-topic.png) | verified / 计数 |
| DAM-LIST-01 | 素材中台列表复读 | 全局管理员 | PNG与MP4已入库 | 打开素材中台并保持所有格式，等待列表完成 | 文件素材列表显示manual-oat-demo.mp4与manual-oat-upload.png及操作入口 | 2026-10-09 | [截图 1](screenshots/v2/qa-read-dam.png) | verified / 计数 |
| ARTICLE-LIKE-01 | 图文历史偏好反馈 | 全局管理员 | 图文历史条目已打开 | 点击测试图文历史的喜欢反馈，等待按钮状态持久化 | 喜欢按钮切换选中，偏好反馈可复读，未修改正文 | 2026-10-09 | [截图 1](screenshots/v2/a05-article-liked.png) | verified / 计数 |
| KNOW-ENTERPRISE-READ-01 | 企业级知识上下文读取 | 全局管理员 | 管理员可切换知识库层级 | 知识库切换到企业级并等待条目加载 | 企业级知识页面加载真实条目与商品级切换入口，层级显示明确 | 2026-10-09 | [截图 1](screenshots/v2/qa-enterprise-knowledge-source.png) | verified / 计数 |
| ARTICLE-EDITOR-OPEN-01 | 打开图文编辑器 | 全局管理员 | 图文历史已有测试记录 | 打开图文历史编辑器，等待段落与保存控件加载 | 编辑器显示正文段落、保存入口和当前主题，可继续人工修订 | 2026-10-09 | [截图 1](screenshots/v2/a04-article-editor.png) | verified / 计数 |
| OFFER-COPY-VIEW-01 | 商品文案素材查看 | 全局管理员 | 已在手册验收·澄心麦片创建明确标记的文案素材 | 在商品素材列表搜索测试标题，点击“查看”链接并读取文件响应正文；随后删除测试素材并复读搜索结果 | 文件路由返回完整 content\_text，正文保留换行；删除后搜索结果为空。此前 copy 素材 404 缺陷已修复。 | 2026-10-10 | [截图 1](screenshots/v2/qa-copy-asset-view-fixed.png) | verified / 计数 |
| VIDEO-SOURCE-OPTIONS-01 | 成片上传合格脚本来源 | 全局管理员 | 已打开DAM成品视频上传弹窗；Content脚本和已批准本地脚本存在 | 展开“关联脚本”下拉，读取可选来源并核对Content脚本与本地批准脚本均出现；不提交新上传 | 下拉真实列出两条Content脚本和一条本地脚本“手册验收·澄心麦片工位早餐拍摄”，来源列表不再为空；截图保留真实选项。 | 2026-10-10 | [截图 1](screenshots/v2/qa-video-source-options-fixed.png) | verified / 计数 |
| CONTENT-FILTER-SCRIPT-01 | 内容工坊脚本类型筛选 | 全局管理员 | 已登录全局管理员；内容工坊存在脚本与其他类型记录 | 在内容工坊将类型筛选改为“脚本”，等待列表回读 | 列表仅保留脚本记录；script\_text\_post 与 script\_writer 等脚本类型均显示为“脚本”，来源标签按实际工作室显示 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-filter-script.png) | verified / 计数 |
| CONTENT-FILTER-SOURCE-SCRIPT-01 | 内容工坊来源筛选 | 全局管理员 | 已登录；内容工坊存在脚本工作室记录 | 将来源筛选改为“脚本工作室” | 列表收敛为脚本工作室来源的三条澄心麦片脚本记录，标题、来源与操作入口可见 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-filter-source-script.png) | verified / 计数 |
| CONTENT-FILTER-PRODUCT-OAT-01 | 内容工坊商品筛选 | 全局管理员 | 已登录；工作空间包含多个商品内容 | 将商品筛选改为“手册验收·澄心麦片” | 列表只显示澄心麦片商品记录，其他商品记录不再出现在当前列表 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-filter-product-oat.png) | verified / 计数 |
| CONTENT-SEARCH-BREAKFAST-01 | 内容工坊标题检索 | 全局管理员 | 已登录；列表中存在工位早餐演示记录 | 在搜索框输入“工位早餐演示”并等待回读 | 列表显示标题含工位早餐演示的脚本记录，正文摘要与脚本来源同时保留 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-search-breakfast.png) | verified / 计数 |
| CONTENT-SEARCH-SCRIPT-COMBO-01 | 内容工坊组合检索 | 全局管理员 | 已登录；存在多个类型的内容记录 | 输入“工位早餐演示”，再把类型改为“脚本” | 结果保留脚本类型的工位早餐演示记录，组合条件同时生效 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-search-script-combo.png) | verified / 计数 |
| CONTENT-FILTER-IMAGE-01 | 内容工坊图片类型筛选 | 全局管理员 | 已登录；内容工坊存在图片记录或图片入口数据 | 将类型筛选改为“图片”并等待列表完成 | 页面按图片类型回读对应记录，筛选条件显示为图片 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-filter-image.png) | verified / 计数 |
| CONTENT-FILTER-TOPIC-01 | 内容工坊选题类型筛选 | 全局管理员 | 已登录；内容工坊存在选题记录 | 将类型筛选改为“选题”并等待列表完成 | 列表显示澄心麦片选题记录及其选题工作室来源，操作入口可用 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-filter-topic.png) | verified / 计数 |
| PUBLISH-FILTER-SCRIPT-01 | 发布中心脚本筛选 | 全局管理员 | 已登录；发布中心存在可发布脚本 | 将可发布内容类型改为“脚本” | 可发布内容列表按脚本类型收敛，脚本链复验条目仍显示标题 | 2026-10-10 | [截图 1](screenshots/v2/qa-publish-filter-script.png) | verified / 计数 |
| PUBLISH-SEARCH-SCRIPT-01 | 发布中心标题检索 | 全局管理员 | 已登录；发布中心存在脚本链复验条目 | 在搜索框输入“脚本链复验” | 可发布内容显示脚本链复验标题，搜索结果与审核来源信息可复读 | 2026-10-10 | [截图 1](screenshots/v2/qa-publish-search-script-chain.png) | verified / 计数 |
| PUBLISH-FILTER-XHS-SCRIPT-01 | 发布中心组合筛选 | 全局管理员 | 已登录；发布中心可发布内容具备平台和类型字段 | 先选小红书，再选脚本类型 | 列表同时应用平台与类型条件，结果区域保留当前筛选状态 | 2026-10-10 | [截图 1](screenshots/v2/qa-publish-filter-xhs-script.png) | verified / 计数 |
| DAM-FILTER-IMAGE-01 | 素材中台图片筛选 | 全局管理员 | 已登录；DAM已入库 PNG 与 MP4 测试素材 | 将格式筛选改为“图片” | 文件素材区仅显示 manual-oat-upload.png，类型与下载入口可见 | 2026-10-10 | [截图 1](screenshots/v2/qa-dam-filter-image.png) | verified / 计数 |
| DAM-SEARCH-IMAGE-01 | 素材中台图片检索 | 全局管理员 | 已登录；PNG测试素材已入库 | 在搜索框输入 manual-oat-upload | 列表保留 manual-oat-upload.png 及其属性与下载操作，其他素材被过滤 | 2026-10-10 | [截图 1](screenshots/v2/qa-dam-search-image.png) | verified / 计数 |
| DAM-SEARCH-VIDEO-01 | 素材中台视频检索 | 全局管理员 | 已登录；MP4测试素材已入库 | 在搜索框输入 manual-oat-demo | 列表保留 manual-oat-demo.mp4 及其预览、下载和属性操作 | 2026-10-10 | [截图 1](screenshots/v2/qa-dam-search-video.png) | verified / 计数 |
| KNOW-SEARCH-SHOOTING-01 | 知识库标题检索 | 全局管理员 | 已登录；商品级知识库选择澄心麦片 | 在搜索框输入“拍摄” | 知识条目列表收敛到拍摄相关条目，条目标题与删除操作可见 | 2026-10-10 | [截图 1](screenshots/v2/qa-knowledge-search-shooting.png) | verified / 计数 |
| KNOW-FILTER-BACKGROUND-01 | 知识库类型筛选 | 全局管理员 | 已登录；商品级知识库存在多种类型条目 | 将知识类型筛选改为“背景资料” | 列表按背景资料类型回读，手册验收拍摄边界等条目可见 | 2026-10-10 | [截图 1](screenshots/v2/qa-knowledge-filter-background.png) | verified / 计数 |
| CONTENT-FILTER-SOURCE-ARTICLE-01 | 内容工坊图文来源筛选 | 全局管理员 | 已登录；内容工坊存在图文工作室来源记录 | 将来源筛选改为“图文工作室”并等待列表回读 | 列表收敛为图文工作室来源记录，保留标题、商品和操作入口 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-filter-source-article.png) | verified / 计数 |
| CONTENT-FILTER-SOURCE-TOPIC-01 | 内容工坊选题来源筛选 | 全局管理员 | 已登录；内容工坊存在选题工作室来源记录 | 将来源筛选改为“选题工作室”并等待列表回读 | 列表显示选题工作室来源的澄心麦片选题，来源标签和正文摘要可见 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-filter-source-topic.png) | verified / 计数 |
| CONTENT-FILTER-SOURCE-OTHER-01 | 内容工坊其他来源筛选 | 全局管理员 | 已登录；内容工坊存在其他来源记录 | 将来源筛选改为“其他来源”并等待列表回读 | 列表显示其他来源的真实内容记录，商品标签、来源标签与操作入口可见 | 2026-10-10 | [截图 1](screenshots/v2/qa-content-filter-source-other.png) | verified / 计数 |

## 已验证但不计数（31）

| 状态ID | 功能/页面 | 角色 | 前置条件 | 操作 | 实际结果 | 验证日期 | 截图 | 状态/计数说明 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DAM-DETAIL-01 | 素材持久化复读 | 全局管理员 | PNG已通过页面上传 | 浏览器刷新，再点击查看属性与关联脚本 | 素材仍存在；详情显示图片、1949B、上传时间2026/10/9 17:48:23与资源版本v1 | 2026-10-09T17:49:43+08:00 | [截图 1](screenshots/v2/qa-dam-persisted-detail.png) | 重复状态，原状态 DAM-UPLOAD-02 |
| TAG-PERSIST-01 | 标签持久化复读 | 全局管理员 | 人工标签已保存且AI打标完成 | 刷新浏览器，重开素材详情与AI智能打标 | 工位早餐与上海仍显示，米色背景、纯色底图、卡其色块仍保留，打标完成且尝试1次 | 2026-10-09T17:56:06+08:00 | [截图 1](screenshots/v2/qa-tags-persisted.png) | 重复状态，原状态 TAG-SAVE-01 |
| DAM-LINK-PERSIST-01 | 关联持久化复读 | 全局管理员 | PNG已关联手册测试本地脚本 | 刷新后重开详情和关联的拍摄脚本 | 测试脚本继续显示解除关联，绑定在刷新后保留 | 2026-10-09T17:56:06+08:00 | [截图 1](screenshots/v2/qa-dam-link-persisted.png) | 重复状态，原状态 DAM-LINK-01 |
| PUBLISH-VIDEO-ADD-01 | 批准成片加入发布中心 | 全局管理员 | Content来源成片已批准且可用 | 发布中心在已审核成片选择测试成片，点击加入可发布内容 | 提示成片已加入可发布内容，原脚本审核记录保持不变；可发布数量由2变3，新增视频类型卡片 | 2026-10-09 | [截图 1](screenshots/v2/qa-video-publishing-added.png) | 台账标记不计业务状态 |
| BRAND-COLOR-01 | 品牌主色保存 | 全局管理员 | 测试商品品牌规范已打开 | 添加色值，输入\#D8C190，保存配置后刷新 | Primary色值\#D8C190保留，引用预览展示该主色 | 2026-10-09 | [截图 1](screenshots/v2/qa-brand-visual-persisted.png) | 重复状态，原状态 BRAND-LOGO-01 |
| BRAND-FONT-01 | 标题与正文字体保存 | 全局管理员 | 测试商品品牌规范已打开 | 标题和正文字体均选择Noto Sans SC，保存后刷新 | 两项字体配置均保留，左侧统计字体2项 | 2026-10-09 | [截图 1](screenshots/v2/qa-brand-visual-persisted.png) | 重复状态，原状态 BRAND-LOGO-01 |
| SURFACE-HOME-READ | 内容中台工作台读取 | 全局管理员 | 当前管理员会话有效 | 打开内容中台首页并等待工作台数据加载 | 工作台加载真实导航、工作空间和内容入口 | 2026-10-09 | [截图 1](screenshots/v2/00-content-home.png) | 台账标记不计业务状态 |
| SURFACE-WORKSHOP-READ | 内容工坊列表读取 | 全局管理员 | 工作空间已选择 | 打开内容工坊并等待列表加载 | 工坊列表显示可操作的内容生产入口与已有条目 | 2026-10-09 | [截图 1](screenshots/v2/01-workshop.png) | 台账标记不计业务状态 |
| SURFACE-OFFERS-READ | 商品服务库列表读取 | 全局管理员 | 商品服务数据可访问 | 打开产品服务库并等待商品卡片加载 | 商品服务库显示手册验收·澄心麦片及完整度信息 | 2026-10-09 | [截图 1](screenshots/v2/02-offers.png) | 台账标记不计业务状态 |
| SURFACE-BRANDS-READ | 品牌资产列表读取 | 全局管理员 | 管理员已进入企业资产 | 打开品牌资产页面并等待品牌列表加载 | 品牌资产页面显示可维护品牌条目与操作入口 | 2026-10-09 | [截图 1](screenshots/v2/03-brands.png) | 台账标记不计业务状态 |
| SURFACE-KNOWLEDGE-READ | 知识库入口读取 | 全局管理员 | 管理员已进入企业资产 | 打开知识库并等待层级、商品和条目加载 | 知识库显示层级选择、手册验收·澄心麦片和真实条目 | 2026-10-09 | [截图 1](screenshots/v2/04-knowledge.png) | 台账标记不计业务状态 |
| SURFACE-ASSISTANT-READ | AI助手入口读取 | 全局管理员 | 工作空间已有会话数据 | 打开AI助手并等待会话区域加载 | AI助手页面显示会话区域、角色选择和引用问答入口 | 2026-10-09 | [截图 1](screenshots/v2/05-assistant.png) | 台账标记不计业务状态 |
| SURFACE-KOL-READ | 达人管理入口读取 | 全局管理员 | 管理员可访问达人模块 | 打开达人合作并等待达人池加载 | 达人管理显示达人池、合作名单与新增档案入口 | 2026-10-09 | [截图 1](screenshots/v2/06-kols.png) | 台账标记不计业务状态 |
| SURFACE-PUBLISH-READ | 发布中心入口读取 | 全局管理员 | 管理员已完成登录 | 打开发布中心并等待审批内容加载 | 发布中心显示已审核成片、可引用素材和可发布内容区域 | 2026-10-09 | [截图 1](screenshots/v2/09-publish.png) | 台账标记不计业务状态 |
| SURFACE-TOPIC-READ | 选题工作台入口读取 | 全局管理员 | 商品策略已有选题历史 | 打开选题工坊并等待商品与历史数据加载 | 选题工作台显示商品筛选、创作方向与历史入口 | 2026-10-09 | [截图 1](screenshots/v2/10-topic.png) | 台账标记不计业务状态 |
| SURFACE-ARTICLE-READ | 图文工作室入口读取 | 全局管理员 | 商品资料可用 | 打开内容创作图文工作室并等待表单加载 | 图文工作室显示商品、渠道、人设、目标和历史区域 | 2026-10-09 | [截图 1](screenshots/v2/11-article.png) | 台账标记不计业务状态 |
| SURFACE-SCRIPT-READ | 脚本工作室入口读取 | 全局管理员 | 商品资料可用 | 打开脚本创作工作室并等待表单加载 | 脚本工作室显示商品、方向、主题与版本参数 | 2026-10-09 | [截图 1](screenshots/v2/12-script.png) | 台账标记不计业务状态 |
| SURFACE-IMAGE-READ | 图片工作室入口读取 | 全局管理员 | 商品资料可用 | 打开图片创作工作室并等待生成表单加载 | 图片工作室显示商品、尺寸、描述和历史区域 | 2026-10-09 | [截图 1](screenshots/v2/13-image.png) | 台账标记不计业务状态 |
| SURFACE-DAM-READ | 素材中台入口读取 | 全局管理员 | DAM工作区已绑定 | 打开素材中台并等待文件列表加载 | 素材中台显示文件素材列表、格式筛选和上传入口 | 2026-10-09 | [截图 1](screenshots/v2/14-dam.png) | 台账标记不计业务状态 |
| SURFACE-DAM-SCRIPTS-READ | 拍摄脚本列表读取 | 全局管理员 | DAM脚本数据可访问 | 打开分镜脚本并等待列表加载 | 脚本列表显示已保存脚本与审核相关操作 | 2026-10-09 | [截图 1](screenshots/v2/15-dam-scripts.png) | 台账标记不计业务状态 |
| SURFACE-USERS-READ | 用户管理列表读取 | 全局管理员 | 全局管理员具备用户管理权限 | 打开用户管理并等待列表加载 | 用户管理显示当前工作空间成员与权限操作入口 | 2026-10-09 | [截图 1](screenshots/v2/18-users.png) | 台账标记不计业务状态 |
| SURFACE-SETTINGS-READ | 发布设置入口读取 | 全局管理员 | 平台账号尚未配置 | 通过发布中心设置入口打开设置页并等待配置加载 | 设置页显示平台账号配置区和当前空授权状态 | 2026-10-09 | [截图 1](screenshots/v2/19-settings.png) | 台账标记不计业务状态 |
| SURFACE-PROPOSALS-READ | 方案列表读取 | 全局管理员 | 内容审核数据可访问 | 打开内容方案列表并等待数据加载 | 方案列表显示待审核/已审核内容与状态筛选入口 | 2026-10-09 | [截图 1](screenshots/v2/20-proposals.png) | 台账标记不计业务状态 |
| SURFACE-BRANDS-ENTRY-READ | 品牌资产入口复读 | 全局管理员 | 管理员已登录 | 重新打开品牌资产入口并等待条目加载 | 品牌资产入口可读取当前品牌配置与维护区域 | 2026-10-09 | [截图 1](screenshots/v2/b01-brands.png) | 台账标记不计业务状态 |
| SURFACE-DAM-ROOT-READ | DAM根列表复读 | 全局管理员 | 管理员已登录且素材已入库 | 从素材中台根列表等待文件卡片加载 | 根列表可读取已入库素材与批量操作入口 | 2026-10-09 | [截图 1](screenshots/v2/d01-dam.png) | 台账标记不计业务状态 |
| PUBLISH-FILTER-XHS-01 | 发布中心平台筛选 | 全局管理员 | 已登录；发布中心可发布内容包含平台信息 | 将平台筛选改为“小红书” | 列表按小红书平台筛选，页面保留已审核成片与可引用素材区域 | 2026-10-10 | [截图 1](screenshots/v2/qa-publish-filter-xhs.png) | 重复状态，原状态 PUBLISH-XHS-FILTER-01 |
| DAM-FILTER-VIDEO-01 | 素材中台视频筛选 | 全局管理员 | 已登录；DAM已入库 PNG 与 MP4 测试素材 | 将格式筛选改为“视频” | 文件素材区仅显示 manual-oat-demo.mp4，预览、下载和属性入口可见 | 2026-10-10 | [截图 1](screenshots/v2/qa-dam-filter-video.png) | 重复状态，原状态 DAM-FILTER-TYPE-01 |
| KNOW-SCOPE-ENTERPRISE-01 | 知识库层级切换 | 全局管理员 | 已登录；管理员可访问企业级知识层级 | 将知识层级切换为“企业级”并等待列表回读 | 页面显示企业级知识库上下文与对应条目，商品级切换入口保留 | 2026-10-10 | [截图 1](screenshots/v2/qa-knowledge-scope-enterprise.png) | 重复状态，原状态 KNOW-ENTERPRISE-READ-01 |
| SCRIPT-CONTEXT-PREDICTION-NOT-STARTED-01 | 单版脚本预测状态映射 | 全局管理员 | 已登录；单版脚本历史已生成且没有 predict.oransim TaskRun | 部署状态映射修复后刷新脚本历史，并通过同源 API 复读 prediction\_status | 4 条 script\_writer 单版历史均返回 not\_started，页面显示“预测未启动”；有真实 TaskRun 的批量脚本状态映射保持独立 | 2026-10-10T02:32:00+08:00 | [截图 1](screenshots/v2/qa-script-prediction-not-started-fixed.png) | 台账标记不计业务状态 |
| STRATEGY-TOPIC-COUNT-PROJECTION-01 | 策略详情选题数量复读 | 全局管理员 | 已登录；手册验收·澄心麦片策略已有持久化选题 | 进入商品详情的策略页，刷新策略单元和创作准备区域 | 手册验收·工位早餐认知教育显示10条选题，已有选题数量同步显示10；数量来自持久化选题聚合 | 2026-10-10T02:48:00+08:00 | [截图 1](screenshots/v2/qa-strategy-topic-count-projection-fixed.png) | 台账标记不计业务状态 |
| COVER-SUGGEST-PROJECTION-01 | 图文封面建议修复复读 | 全局管理员 | 已登录；已有手册测试图文历史可打开编辑器 | 点击封面建议，观察等待态并等待返回 | 按钮进入并退出“正在获取建议”禁用态，封面说明框返回包含倒粉、注水防烫、静置60秒的真实建议 | 2026-10-10T02:54:00+08:00 | [截图 1](screenshots/v2/qa-cover-suggestion-success-fixed.png) | 台账标记不计业务状态 |

## 失败（6）

| 状态ID | 功能/页面 | 角色 | 前置条件 | 操作 | 实际结果 | 验证日期 | 截图 | 状态/计数说明 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DAM-UPLOAD-01 | 素材上传 | 全局管理员 | 管理员已登录；1949B PNG手册测试图 | 素材中台文件选择上传；点击重试上传任务；复读页面服务端任务状态 | 策略200；存储POST403 AccessDenied，success\_action\_status未写入策略；任务pending且尚未落库 | 2026-10-09T17:34:01+08:00 | [截图 1](screenshots/v2/qa-dam-retry-observed.png) | 失败 |
| KNOW-FILTER-01 | 知识检索 | 全局管理员 | 澄心麦片商品包含手工知识和导入知识 | 搜索手册验收并把类型筛选为常见问题 | 类型选择值为faq，但搜索手册验收后仍显示3条：2条背景资料与1条常见问题。组合筛选未按交集收敛。已提交本地复现修复。 | 2026-10-09T17:36:33+08:00 | [截图 1](screenshots/v2/qa-knowledge-faq-search.png) | 失败 |
| IMAGE-GENERATE-01 | 简述配图 | 全局管理员 | 澄心麦片已选；方图1:1；已有商品知识 | 输入工位燕麦主图简述，点击生成配图，等待图片解码及近期历史记录出现 | 生成1254×1254方形商品配图，页面v1与近期图片同时出现；实际画面带商品标题和卖点文字，需由使用者检查文案 | 2026-10-09T17:40:12+08:00 | [截图 1](screenshots/v2/qa-image-square-generated.png) | 失败 |
| STRATEGY-TIMEOUT-01 | 策略选题超时与陈旧计数 | 全局管理员 | 方向与资料绑定完成 | 点击生成选题，等待并复读结果 | 浏览器提示请求处理时间较长，列表仍0；后端68秒真实保存5条。客户端超时与计数展示缺陷本地已修，正在部署。 | 2026-10-09 | [截图 1](screenshots/v2/qa-strategy-topics-observed.png) | 失败 |
| COVER-SUGGEST-01 | 图文封面建议 | 全局管理员 | 新测试图文生成并保存，creation 797ed2e9-c519-448b-904f-82c4dd4381ec | 图文工作室点击封面建议，等待返回 | 页面显示生成或操作失败、请求处理时间较长；建议输入为空。已定位默认15秒超时与建议DTO字段不匹配，交子代理修复 | 2026-10-09T20:11:45+08:00 | [截图 1](screenshots/v2/qa-cover-suggestion-timeout.png) | 失败 |
| ARTICLE-GENERATE-01 | 图文生成 | 全局管理员 | 商品知识可用；选择小红书、亲切朋友、知识分享、300字目标 | 输入手册验收·工位冲泡三步主题，点击生成，等到正文与历史记录出现 | 得到三步冲泡正文，包含35g、防烫、约60秒及包装为准；生成后审稿发现附带营销扩写，后续单独人工修订 | 2026-10-09 | [截图 1](screenshots/v2/qa-article-generated.png) | 失败 |

## 阻断（2）

| 状态ID | 功能/页面 | 角色 | 前置条件 | 操作 | 实际结果 | 验证日期 | 截图 | 状态/计数说明 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PUBLISH-ACCOUNT-01 | 发布草稿与后续复盘 | 全局管理员 | 图文、脚本、成片均有已审核记录 | 进入发布中心，复读账号数量与配置草稿按钮 | 平台账号0；配置草稿禁用。未创建草稿，未公开发送，未回填指标；需要真实平台账号授权后继续 | 2026-10-10 | [截图 1](screenshots/v2/qa-publish-account-blocked-current.png) | 阻断 |
| SIMULATION-REALITY-01 | 真实策略仿真能力 | 全局管理员 | 测试图文已保存 | 策略仿真选择测试图文与小红书并点击开始；复读完成结果并核查运行模型来源 | 任务完成但高风险不建议发布，ROI -1；线上模型来自2000条合成演示数据，正文不参与快速预测，真实商业有效性未成立。详见defects/simulation-prediction-provenance.md | 2026-10-09 | [截图 1](screenshots/v2/qa-simulation-review-observed.png) | 阻断 |

## 未确认（1）

| 状态ID | 功能/页面 | 角色 | 前置条件 | 操作 | 实际结果 | 验证日期 | 截图 | 状态/计数说明 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SCRIPT-CONTEXT-PREDICTION-PENDING-01 | 脚本上下文复验的预测状态 | 全局管理员 | 已登录；单版脚本生成结构化结果已出现 | 等待线上预测状态并刷新脚本历史卡片 | 结构化编辑器和历史卡片可见，等待20秒后卡片仍显示“预测排队中”，未取得预测终态；不计为生成成功或模型质量结论 | 2026-10-10T02:11:00+08:00 | [截图 1](screenshots/v2/qa-script-context-prediction-pending.png) | 未确认 |
