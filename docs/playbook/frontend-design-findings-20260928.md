# 前端设计评审 · 带证据的优先级清单（页面级全量）

- 依据：隔离验收栈 ru-accept（frontend :3105）24 页 1440px 截图 + DeepSeek 视觉逐页评审（55 条有效判定）。
- 设计目标：企业简洁风 Corporate Clean（白底卡片 + 企业蓝 #155eef + 灰白背景 #f8fafc，无营销腔、无技术栈名词、无装饰性闪光图标）。
- 证据目录：`output/screenshots/2026-09-28-design/`；判定原文：`design-judgments.jsonl` + `page-judgments.jsonl`。
- 本清单只做定位与定级，**本阶段不改代码**，后续统一梳理修改。

共覆盖 29 个截图（24 页，含落地页 7 切片），去重后 P2 中严重度 72 条、P3 低严重度 140 条，另有跨页通用问题 4 类。

## P0 · 已知问题（用户标记，已源码定位）

1. **[AI味] 登录页技术栈小字与术语副标题** —— 副标题「DAM 素材资产域 + AI 内容生产与分发域」、页脚「基于 Next.js 与 Tailwind CSS 构建，登录会话受保护。」。证据 `desktop-02-login.png`；源 `frontend/src/app/(auth)/login/page.tsx:72`（副标题）、`:145-149`（页脚）。修法：删除技术栈小字，副标题改为面向用户的一句话或去掉。
2. **[主题] 滑动列表/卡片背景色与主题不一致**（用户图1）—— 源码定位三处候选：
   - ① DAM 素材页文件夹图标橙黄暖色（`bg-amber-50 / text-amber-500`），全页唯一暖色块。源 `frontend/src/app/(dashboard)/dam/page.tsx:976`；证据 `desktop-30-dam-media.png`。
   - ② 图片工作台「历史文件不可用」参考图缩略图淡黄底 + 黄橙标签。源 `frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx:2764`（及 2744）；证据 `desktop-22-image.png`。
   - ③ 品牌套件页头卡青绿→橙棕渐变（见 P1-brands）。

## P1 · 高严重度（8 条，逐条已核对判定原文）

- **[文案错误（截图所示，源码现为「设定人设」）] article**：截图中表单标签显示为「设定人说」（「人设」错为「人说」）。源码 `studio-real-pages.tsx:1541` 现为「设定人设」——可能是并发写者已修复，或截图为旧构建；统一修改阶段需对照线上构建复核。  
  证据 `desktop-20-article.png`；源 `frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx:1541`
- **[布局/数据] assistant**：对话区出现两条完全相同的用户消息且无 AI 回复/加载态，疑似重复渲染或种子数据缺陷。  
  证据 `desktop-14-assistant.png`
- **[截断/可读性] kols**：「状态」列宽不足，「启用」被强制折行为「启/用」，6 行全部出现（表格第 5 列）。  
  证据 `desktop-15-kols.png`
- **[布局] settings**：每张卡片右侧「编辑 / 删除 / 激活」文字被压缩换行，呈「编 删 / 辑 除 / 活」错乱排布。  
  证据 `desktop-03-settings.png`
- **[主题一致性] brands**：「公司级品牌规范」头部整块使用青绿→橙棕多色渐变色块，是页面中面积最大的非品牌色区域，与白底卡片 + 企业蓝主色明显割裂。  
  证据 `desktop-12-brands.png`
- **[AI味/营销腔] image**：主按钮「一键绘制高保真原创配图」——「一键」「高保真」「原创」三重堆叠，典型过度吹捧式功能描述。  
  证据 `desktop-22-image.png`；源 `frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx:3447`
- **[AI味/营销腔] root-landing**：落地页第二章节大标题「一条完整的链路，不是一堆工具」——对比式贬低同类的营销腔，与「无营销腔」目标冲突。（该文案在 `frontend/src/landing/` 组件树中，dict.ts 未直接命中，定位待统一修改阶段补查。）  
  证据 `desktop-01-root-landing.tile01.png`
- **[布局（待人工复核）] root-landing**：落地页 tile02–05 截图近纯白：可能是营销页主体稀疏，也可能是整页截图 capture 缺陷（fullPage 5436px），需人工查看原图确认。  
  证据 `desktop-01-root-landing.tile02~05.png`

## 跨页通用问题（4 类，几乎每页复现）

- **侧边栏工作空间名「Integration Test Works...」被截断（全站通用组件）** —— 出现于 19 页：admin-users、article、assistant、content-workshop、dam-audits、dam-media、dam-scripts、dam-videos、image、knowledge、kols、offers、proposals、publish、reports、script、settings、strategy-simulations、topic
- **侧边栏分组「CONTENT 内容生产域」中英混排，与同级纯中文分组不统一（全站通用组件）** —— 出现于 19 页：article、assistant、brands、content-workshop、dam-audits、dam-media、dam-scripts、dam-videos、knowledge、kols、offers、proposals、publish、reports、script、settings、strategy-simulations、topic、videos
- **侧边栏「退出系统」红色（危险语义色，可接受，仅记录）** —— 出现于 16 页：article、assistant、brands、dam-audits、dam-media、dam-videos、image、knowledge、offers、proposals、reports、script、settings、strategy-simulations、topic、videos
- **种子/机器标识直出（UUID、golden.* 账号、review-lock-* 作为显示名）** —— 出现于 8 页：admin-users、brands、dam-audits、dam-videos、knowledge、proposals、script、topic

## P2 · 中严重度（72 条，按类别/页面聚类）

### AI味/技术栈外露

- **article**：营销/吹捧式：「一键生成适合多平台发布的结构化图文」「系统将结合商品卖点、策略方向和背景资料生成结构化内容」「一键生成结构化图文」。位置：页头说明、表单底部、主按钮。严重度：中  
  证据 `desktop-20-article.png`

- **content-workshop**：界面文案未见营销口号、表情符号、装饰徽标、吹捧描述或技术栈名词。唯一异常：第 5 条摘要出现未渲染的 Markdown 星号「**色温 K 值**和**显色指数 Ra**」（中）。其余如「黄铜会不会掉色？三年后我们拍了张照」属用户示例内容，非 UI 文案，不计  
  证据 `desktop-10-content-workshop.png`

- **dam-audits**：副标题：「作为 Workspace Admin，在此一站式审批从 Content 域推送的脚本与策划大纲，以及 DAM 域提审的成品视频。」——英文角色名 + 「Content 域/DAM 域」技术名词写入用户文案，「一站式」带营销腔。位置：标题下方副标题。严重度：中  
  证据 `desktop-33-dam-audits.png`

- **dam-media**：副标题：「上传并归档原始拍摄照片和视频。首屏仅加载一级文件夹，支持大文件直传云端与脚本多对多 Tab 关联。」——把「首屏仅加载一级文件夹」「直传云端」「Tab 关联」等实现细节写进用户文案。位置：标题下方，严重度中  
  证据 `desktop-30-dam-media.png`

- **dam-media**：「脚本多对多 Tab 关联」中英混排、语义含糊。严重度中  
  证据 `desktop-30-dam-media.png`

- **dam-videos**：**生硬表述与内部术语（中）**：描述句原文「管理剪辑人员提审的成品成片，允许上传时或上传后进行弱关联脚本，支持一站式双重指派及保存。」问题：①「成品成片」语义重复；②「弱关联脚本」「双重指派」为内部术语，面向用户未作解释；③整句为长句堆叠，层级不清。位置：主标题下方描述句  
  证据 `desktop-32-dam-videos.png`

- **dam-videos**：「支持一站式双重指派及保存」偏营销化/过度承诺。位置：标题下副标题；中  
  证据 `desktop-32-dam-videos.png`

- **dam-videos**：「弱关联脚本」「双重指派」不清晰。位置：副标题；中  
  证据 `desktop-32-dam-videos.png`

- **image**：内容区标题下副标题 | **「基于商品资料和视觉参考，快速绘制适配图文与社媒的原创配图」** | 产品能力描述偏营销腔、偏空泛，未说明可交付物形态 | 中  
  证据 `desktop-22-image.png`

- **image**：中：按钮「一键绘制高保真原创配图」——"高保真"为过度吹捧的功能形容  
  证据 `desktop-22-image.png`

- **image**：中：副标题「基于商品资料和视觉参考，快速绘制适配图文与社媒的原创配图」——营销腔描述  
  证据 `desktop-22-image.png`

- **image**：中：「参考图库」旁「推荐」徽标（带星形图标），无说明来源，属装饰性徽标  
  证据 `desktop-22-image.png`

- **login**：把技术栈/框架名词写进面向用户的文案：发现。位置：卡片底部小字；原文「基于 Next.js 与 Tailwind CSS 构建，登录会话受保护。」其中「Next.js」「Tailwind CSS」为技术栈/框架名词。另副标题「DAM 素材资产域 + AI 内容生产与分发域」含「DAM」「AI」等技术/业务缩写。严重度：中  
  证据 `desktop-02-login.png`

- **login**：不必要的英文混入：发现。位置：副标题「DAM 素材资产域 + AI 内容生产与分发域」；底部小字「基于 Next.js 与 Tailwind CSS 构建，登录会话受保护。」英文/技术名词包括「DAM」「AI」「Next.js」「Tailwind CSS」。严重度：中  
  证据 `desktop-02-login.png`

- **login**：技术栈写入面向用户文案：「基于 Nextjs 与 Tailwind CSS 构建」（卡片底部，中）  
  证据 `desktop-02-login.png`

- **login**：领域名词堆砌、非用户语言：「DAM 素材资产域 + AI 内容生产与分发域」（标题下方，中）  
  证据 `desktop-02-login.png`

- **login**：中英混排层级不清：「DAM 素材资产域 + AI 内容生产与分发域」与主标题并列，术语未解释，登录场景下信息冗余（标题下方，中）  
  证据 `desktop-02-login.png`

- **proposals**：「方案管理已退场」（页面主标题，中）：拟人化口语，与「企业简洁风、无营销腔」略有偏差，建议「方案管理已下线/已迁移」  
  证据 `desktop-23-proposals.png`

- **root-landing.tile01**：营销口号式对仗句（"不是…而是…"结构） | 「一条完整的链路，不是一堆工具」 | 主标题 | 中  
  证据 `desktop-01-root-landing.tile01.png`

- **root-landing.tile06**：B AI 味 | 口号「一次读懂  持续产出」 | 中  
  证据 `desktop-01-root-landing.tile06.png`

- **script**：1 | 「外部爆款脚本/热点引入」标题前 | 橙黄色闪光/星形装饰图标 | 中  
  证据 `desktop-21-script.png`

- **script**：3 | 表单第一行标题 | 「外部**爆款**脚本/热点引入」——夸张营销化表述 | 中  
  证据 `desktop-21-script.png`

- **script**：装饰性闪光/星爆图标 3 处：「外部爆款脚本/热点引入」（中上）、「自动推荐选题」（表单右上）、「一键批量生成分镜脚本」（右中下）。位置：表单区与 CTA；严重度：中  
  证据 `desktop-21-script.png`

- **script**：营销化表述「外部爆款脚本」（折叠区标题，「爆款」为营销词）。严重度：中  
  证据 `desktop-21-script.png`

- **settings**：左侧导航项：`API 凭证`（当前选中，浅蓝底高亮）、`单场景覆盖`、`MCP 接入`、`预测设置`、`发布配置`、`本机界面语言  
  证据 `desktop-03-settings.png`

- **settings**：**把技术栈/接口名词直接写进面向用户的文案**——【位置：右侧卡片标题、按钮、子卡片正文】【严重度：中】  
  证据 `desktop-03-settings.png`

- **settings**：**同排子卡片高度/内容行数不齐**——【位置：右侧三张 Provider 子卡片】【严重度：中】  
  证据 `desktop-03-settings.png`

- **settings**：「挂载各大模型与图像多媒体服务商的 Endpoint 及密钥凭证。」——技术名词 Endpoint 写入用户文案，中  
  证据 `desktop-03-settings.png`

- **settings**：「+ 添加 Provider」——技术名词英文混入按钮，中  
  证据 `desktop-03-settings.png`

- **settings**：「挂载……服务商」搭配生硬、「添加 Provider」英文混入，中  
  证据 `desktop-03-settings.png`

- **strategy-simulations**：Orensim`、`商品级学习/平台级校准`、`冷启动`、`阈值` 属内部模型与算法术语，直接出现在用户可见文案中，未做业务化转译  
  证据 `desktop-17-strategy-simulations.png`

- **strategy-simulations**：**指标释义表达断裂（严重度：中）** — 位置：「样本数」卡片小字。原文「平台样本 / 商品总样本 0，启用阈值 20」：「平台样本」后无对应数值，数字「0」紧贴「商品总样本」，缺少分隔与单位，易被误读为断句  
  证据 `desktop-17-strategy-simulations.png`

- **strategy-simulations**：**生硬技术腔（严重度：中）** — 位置：提示条原文「商品级学习在有效 ROI 样本达到 20 条后才激活；平台级校准还要求当前平台有效样本；总样本阈值 20 条，当前仍处于冷启动，展示排序使用 Orensim 原始 ROI」。整句为内部算法口径直出，未转译为业务语言，且「后才激活」等句式读感生硬  
  证据 `desktop-17-strategy-simulations.png`

- **topic**：副标题「推理出多渠道、多角度的**爆款**内容选题」——营销腔，中  
  证据 `desktop-19-topic.png`

- **topic**：「爆款」为行业黑话，出现在副标题层级——中  
  证据 `desktop-19-topic.png`

### 主题一致性

- **article**：粉红/玫红色花形图标** —— 位于左侧「创作上下文」标题前，是全页唯一的玫红色，与蓝色主色不协调。**严重度：中  
  证据 `desktop-20-article.png`

- **brands**：正文被强行截断在句子中间**：`…互动率从 1.8% 提…` | 渐变卡描述文案末尾 | 中  
  证据 `desktop-12-brands.png`

- **brands**：「专业但不端着。用客户数据说话，避免空洞形容词；对客户讲投入产出，对消费者的文案讲具体使用场景。DO：给出可验证的数字与时间点…」（公司级品牌规范卡）——句中夹带「DO：」，位置：右侧渐变卡正文；严重度：中  
  证据 `desktop-12-brands.png`

- **brands**：右侧「公司级品牌规范」横幅为青绿→橙棕多色渐变底，与企业蓝主色、白底卡片、灰白背景明显不协调；位置：右栏顶部大卡；严重度：中  
  证据 `desktop-12-brands.png`

- **content-workshop**：1 | 术语不统一：同一审批流程出现「待审批」（指标卡）与「审核队列」「审核记录」「发布前确认后进入审核队列」（描述 / 分段标签）多套叫法 | 副标题、指标卡、分段标签 | 中  
  证据 `desktop-10-content-workshop.png`

- **dam-media**：**中英混排不一致**：侧边栏分组标签中，仅中间一组为「**CONTENT** 内容生产域」，而「素材资产域」「系统管理」两组无英文前缀，同层级标签样式不统一  
  证据 `desktop-30-dam-media.png`

- **dam-videos**：**术语不统一（中）**：同一对象出现三种叫法——页面标题「**成品视频**」、侧栏菜单与面包屑「**成片库**」、描述句「成品**成片**」。位置：内容区标题、面包屑、侧栏菜单、描述句  
  证据 `desktop-32-dam-videos.png`

- **image**：左列「智能推荐参考图」4 张缩略图 | 使用**淡黄/米色底**，其上「历史文」标签为**黄橙色底**，与全站白底卡片、企业蓝、灰白背景体系明显不协调（页面其他缩略图位均为灰白底） | 中  
  证据 `desktop-22-image.png`

- **offers**：四者对同一层级实体的称呼互不统一，层级关系不清。**严重度：中**。位置：左侧导航 / 顶栏 / 内容区左上  
  证据 `desktop-11-offers.png`

- **reports**：右侧指标区排布不统一：第一行 4 卡，第二行仅“平均偏差”1 卡且右侧大片空白，第三行 3 卡，行数/宽度不一致。位置：指标卡区；严重度：中  
  证据 `desktop-16-reports.png`

- **root-landing.tile00**：**导航与正文不共轴**：导航胶囊左边缘约 x=140、内部 logo 约 x=157，而正文/Hero 左对齐线约 x=217，左基准线不统一。位置：顶部导航 vs 正文｜严重度：中  
  证据 `desktop-01-root-landing.tile00.png`

- **script**：主 CTA「一键批量生成分镜脚本」为浅蓝紫实心按钮（表单右中下），明显浅于左侧选中项「脚本创作」的深企业蓝，同页出现两种蓝。严重度：中  
  证据 `desktop-21-script.png`

### 布局

- **content-workshop**：3 | 左列卡片被拉伸至与右列列表齐平，三个下拉框下方出现大面积空白（约卡片高度下半段） | 左列「创作概览」卡片底部 | 中  
  证据 `desktop-10-content-workshop.png`

- **content-workshop**：左栏「创作概览」卡片在三个下拉框下方至卡片底部留出大片空白，与右栏列表不等高，留白失衡（中）  
  证据 `desktop-10-content-workshop.png`

- **dam-videos**：**语义重叠、含义不明（中）**：数据行标题「门店出餐流程成片 01」下方另有一行灰色小字（辨识为「可用」），与同行「已通过」标签的语义关系不明，用户无法判断二者区别。位置：表格数据行「视频标题」列下方小字。（该小字字号极小，内容辨识存在不确定）  
  证据 `desktop-32-dam-videos.png`

- **image**：中：中间栏「补充参考」下方大片空白，左右栏高度严重不均  
  证据 `desktop-22-image.png`

- **knowledge**：1 | **左右栏高度严重失衡**：左栏内容在 `批量导入` 按钮处结束，其下留出大面积空白；右栏 `知识条目` 列表一直延伸至页面底部，两栏视觉重量不均 | 左栏底部 vs 右栏 | 中  
  证据 `desktop-13-knowledge.png`

- **kols**：中：左侧「筛选与动作」卡片下方约一半高度为空白，与右侧表格卡片底部不对齐，留白明显不均（左卡片底部约与表格第 6 行齐平，右侧卡片下有分页行）  
  证据 `desktop-15-kols.png`

- **offers**：三张卡片描述与进度条之后下方留有大片空白（约占卡片高度三分之一），内容未撑满。位置：卡片底部。严重度：中  
  证据 `desktop-11-offers.png`

- **root-landing.tile00**：**垂直节奏不均**：Hero 最后一行小字（约 y=527）到「00 链路总览」（约 y=773）之间留白约 230px，远大于页内其他间距（标题与副文案约 40px）。位置：Hero 下方｜严重度：中  
  证据 `desktop-01-root-landing.tile00.png`

- **root-landing.tile00**：**句子成分残缺**：「同时服务多个品牌与项目的内容、增长与运营团队」为无谓语的名词短语，孤立成句读起来生硬（缺「为…服务 / 专为…打造」）。位置：Hero 分隔线下小字（约 y=527）｜严重度：中  
  证据 `desktop-01-root-landing.tile00.png`

- **script**：左栏「创作上下文」卡片下方 | 该卡后直到页面底部为大面积空白，左栏高度远短于右栏，左右栏严重不均衡 | 中  
  证据 `desktop-21-script.png`

- **script**：「本次生成结果」卡片 | 空态内容（图标＋主副文案）悬在大面积空白中，卡片高度明显过高 | 中  
  证据 `desktop-21-script.png`

### 截断/可读性

- **admin-users**：表头「WORKSPACE」及内容换行为 3–4 行，末行「migration-94694e52-…」竖排 5 行，致该行行高远高于其余行，表格行高不均——中  
  证据 `desktop-40-admin-users.png`

- **image**：左列「知识灵感」4 条标签 | 文本均被截断为 4–6 字：「云南保山日…」「12小时低温…」「常温锁鲜不…」「主要使用场…」，**信息不可读** | 中  
  证据 `desktop-22-image.png`

- **image**：左列「智能推荐参考图」4 张缩略图 | 缩略图内文本被截断为 **「generat…」（英文单词被裁切）** | 中  
  证据 `desktop-22-image.png`

- **image**：左列智能推荐参考图缩略图 | **「generat…」** | 中文界面内不必要的英文混入，且被截断为半词 | 中  
  证据 `desktop-22-image.png`

- **image**：中：多处长文本截断：「云南保山日晒豆…」「卖点 12 小时低温…」「卖点 常温锁鲜不…」「场景 主要使用场…」「中段给蔬果流转与…」，且画面焦点两条标签内容几乎重复  
  证据 `desktop-22-image.png`

- **image**：中：参考图卡片标签「历史文」「generat…」两行错位截断  
  证据 `desktop-22-image.png`

- **kols**：中：「达人互动率」表头折为两行，与右侧「状态」列挤压；「平台 / 领域」列中「wechat_official_account / 品牌叙事」折行  
  证据 `desktop-15-kols.png`

- **offers**：均在句中/词中被省略号截断，卡片 3 截断在逗号之后。**严重度：中  
  证据 `desktop-11-offers.png`

- **offers**：三张卡片正文均两行截断且断在句中：卡片 1「…主推 250ml 常温锁鲜装，客…」、卡片 2「…与门店…」、卡片 3「…与选灯知识，…」——语义不完整。位置：卡片描述区。严重度：中  
  证据 `desktop-11-offers.png`

- **settings**：**文字被截断**——【位置：左侧栏顶部工作空间选择器】【严重度：中】  
  证据 `desktop-03-settings.png`

- **strategy-simulations**：**文字被裁切（严重度：中）** — 位置：「评审范围」卡片底部。最后一条列表项「黄龙店开业：我们把「吃得饱」写进了菜单」及其下方「图文」标签被卡片下边缘切断，显示不完整；该区域未见滚动条或渐隐提示  
  证据 `desktop-17-strategy-simulations.png`

- **strategy-simulations**：左栏内容列表末项「黄龙店开业：我们把「吃得饱」写进了菜单」下方的「图文」标签被面板下边缘裁切（中）  
  证据 `desktop-17-strategy-simulations.png`

- **topic**：左侧「创作上下文」卡内「商品摘要」值「云南保山日晒豆做的12小时慢…」被省略号截断（位置：左卡中部）——中  
  证据 `desktop-19-topic.png`

- **topic**：「偏好记忆」标签换行成两行，与同列「品牌语气」等单行字段行高错位（位置：左卡「知识沉淀」下端）——中  
  证据 `desktop-19-topic.png`

## P3 · 低严重度（140 条，按类别/页面聚类）

### AI味/技术栈外露

- **admin-users**：装饰性徽标 | **低**：一处。「治理」按钮左侧带四角闪光/星形图标（顶部栏右侧），与文案「治理」无语义关联，属装饰性图标。 | 顶部栏右侧「治理」按钮  
  证据 `desktop-40-admin-users.png`

- **admin-users**：补充（不计为 AI 味，但属同源问题）：面向用户的枚举值直接使用英文技术值「DAM 绑定：verified / disabled / unbound」（表格「域形态」列），见 E-3  
  证据 `desktop-40-admin-users.png`

- **assistant**：过度吹捧：仅「语气清晰克制」（智能问答卡片副标题）属自评式描述，低  
  证据 `desktop-14-assistant.png`

- **brands**：营销腔/口语化样板文案（属卡片内数据，非产品营销句式，但行文明显是生成的示例腔） | `专业但不端着，用客户数据说话，避免空洞形容词；对客户讲投入产出，对消费者的文案讲具体使用场景。DO：给出可验证的数字与时间点，例如「3 周内产出 24 条图文，互动率从 1.8% 提…` | 右栏渐变卡正文 | 低  
  证据 `desktop-12-brands.png`

- **brands**：产品文案层面 AI 味整体较轻：无表情符号、无吹捧、无技术栈名词、无免责声明；主要痕迹集中在渐变卡内的示例文案口语化与 `DO：` 中英混排  
  证据 `desktop-12-brands.png`

- **brands**：「专业但不端着」属口语化表述，与「企业简洁风、无营销腔」略冲突；位置同上；严重度：低  
  证据 `desktop-12-brands.png`

- **dam-audits**：**技术/领域名词写进面向用户文案** — 位置：副标题「作为 Workspace Admin，在此一站式审批从 **Content 域**推送的脚本与策划大纲，以及 **DAM 域**提审的成品视频。」严重度：**中  
  证据 `desktop-33-dam-audits.png`

- **dam-audits**：**轻度营销腔** — 同上句中的「**一站式审批**」。严重度：**低  
  证据 `desktop-33-dam-audits.png`

- **dam-audits**：列表项标题如「三张图看懂我们的蔬菜周转」「入夏第一杯冷萃怎么选」「早八出门前的 30 秒解决方案」属示例数据，界面本身未出现口号、表情符号、装饰徽标、吹捧描述或免责声明。严重度：低（仅数据示例风格偏营销）  
  证据 `desktop-33-dam-audits.png`

- **dam-media**：技术实现/术语写进面向用户文案** | **发现**。副标题原文：「上传并归档原始拍摄照片和视频。**首屏仅加载一级文件夹，支持大文件直传云端与脚本多对多 Tab 关联。**」其中「首屏仅加载一级文件夹」（前端加载策略）、「大文件直传云端」（上传实现方式）、「脚本多对多 Tab 关联」（数据模型/关联关系）均为实现层描述，非用户视角的表达 | 位置：内容区标  
  证据 `desktop-30-dam-media.png`

- **dam-media**：**生硬的技术腔表述**：「支持大文件直传云端与脚本多对多 Tab 关联」——「脚本多对多 Tab 关联」语义不清，普通用户无法理解；「首屏仅加载一级文件夹」是工程视角  
  证据 `desktop-30-dam-media.png`

- **dam-videos**：主标题**：「成品视频」，位于内容区左上（约 y=112，粗体大号）。副标题一行：「管理剪辑人员提审的成品成片，允许上传时或上传后进行弱关联脚本，支持一站式双重指派及保存。」  
  证据 `desktop-32-dam-videos.png`

- **dam-videos**：过度吹捧的功能描述 | **发现 1 处（低）**：副标题「支持**一站式**双重指派及保存」——「一站式」为营销化措辞，且未说明具体能力边界。位置：主标题下方描述句  
  证据 `desktop-32-dam-videos.png`

- **image**：（对照组：空态文案「暂无生成画布配图，请先完成配置并点击生成」为纯操作指引，无营销腔，符合目标风格。）  
  证据 `desktop-22-image.png`

- **image**：中**：「智能推荐参考图」「知识灵感」卖点化命名（B）、副标题营销腔（B）、智能推荐缩略图暖黄配色破坏主题（C）、近期图片「已完成」重复且无缩略图（D）、知识灵感/参考图文本大面积截断不可读（D）、英文「generat…」与英文工作空间名混入且截断（E）  
  证据 `desktop-22-image.png`

- **knowledge**：右上主操作**：蓝色按钮 `智能推理当前商品  
  证据 `desktop-13-knowledge.png`

- **knowledge**：3 | 把技术名词写进面向用户文案 | `智能推理当前商品` 中的「**推理**」属 AI 技术语汇，业务用户难以理解；同一按钮还配了 `✦` 星形图标，构成典型 AI 产品视觉语汇 | 页面右上主按钮 | 低  
  证据 `desktop-13-knowledge.png`

- **knowledge**：4 | 过度吹捧的功能描述 | `智能推理当前商品`。「智能」为宣传性前缀，但整体仍是动作描述，未达「吹捧」程度 | 页面右上主按钮 | 低  
  证据 `desktop-13-knowledge.png`

- **knowledge**：5 | 装饰性徽标 | `知识资料`（页头 H1 上方的小标签 + 彩色图标）。信息量为零，且与 H1「知识库」语义几乎重复 | 页头左上方 | 低  
  证据 `desktop-13-knowledge.png`

- **knowledge**：结论**：该页整体「AI 味」很淡，主要残留是「智能推理」「✦」这一组按钮措辞与图标  
  证据 `desktop-13-knowledge.png`

- **knowledge**：1 | `提问` 按钮为**灰色填充**（带发送图标），而本页其他主操作（`智能推理当前商品`）为蓝色，同一页面主操作色不统一 | 右栏「知识问答」卡片底部右侧 | 低  
  证据 `desktop-13-knowledge.png`

- **knowledge**：**低**：统一主操作按钮配色（C-1）；弱化或删除 `知识资料` eyebrow（B-5 / E-3）；重新表述 `智能推理当前商品`（B-3 / B-4）；消除 `显示 7 / 7` 与分页的信息重复（D-6 / E-4）  
  证据 `desktop-13-knowledge.png`

- **knowledge**：轻度营销化用词：右上角按钮「智能推理当前商品」（"智能"属 AI 营销词）。位置：页面右上，严重度 低  
  证据 `desktop-13-knowledge.png`

- **knowledge**：装饰性徽标：右上「专业顾问」为功能标签（带图标），非吹捧性徽标，不计。严重度 低  
  证据 `desktop-13-knowledge.png`

- **kols**：「沉淀可复用」属产品说明腔，但未构成吹捧性口号，客体量级为低  
  证据 `desktop-15-kols.png`

- **login**：装饰性徽标：发现。位置：卡片顶部标题上方；内容为蓝色盾牌线性图标，置于浅蓝圆角方形底色内。可视为装饰性/安全类徽标。严重度：低  
  证据 `desktop-02-login.png`

- **login**：层级不清：发现。位置：主标题「统一内容中台」与副标题「DAM 素材资产域 + AI 内容生产与分发域」；副标题更像内部系统边界说明，与登录页用户任务关联弱。严重度：低  
  证据 `desktop-02-login.png`

- **login**：与技术实现无关的小字说明：「登录会话受保护。」（同上行，低）  
  证据 `desktop-02-login.png`

- **login**：「Nextjs」书写不规范，应为「Next.js」（卡片底部，低）  
  证据 `desktop-02-login.png`

- **login**：「登录会话受保护」语义模糊，未说明保护方式，属生硬表达（卡片底部，低）  
  证据 `desktop-02-login.png`

- **proposals**：装饰性徽标**：卡片标题左侧各有一个圆形图标（左卡为灯泡状图形，右卡为盾牌内勾选图形），属功能示意图标；是否定位为「装饰性徽标」无法从单图判定，此处不作定性  
  证据 `desktop-23-proposals.png`

- **proposals**：唯一小标签「旧页面说明」（副标题上方，蓝字+图标）：功能标注，非吹捧，低  
  证据 `desktop-23-proposals.png`

- **publish**：补充说明（供参考，不计为 AI 味）：  
  证据 `desktop-18-publish.png`

- **publish**：侧边栏存在「AI 助手」「策略仿真」等条目，属**功能模块命名**，非口号或吹捧式描述  
  证据 `desktop-18-publish.png`

- **reports**：「展示已录入的发布后表现；零/空成本记录保留表现，但不参与 ROI 学习。」  
  证据 `desktop-16-reports.png`

- **reports**：**压缩过度、语义不明**｜位置：「发布回流」副标题「零/空成本记录保留表现，但不参与 ROI 学习。」｜「保留表现」缺少宾语，读者难以判断保留的是什么｜严重度**低  
  证据 `desktop-16-reports.png`

- **reports**：“ROI 学习”“手工累计表现”“平台后台读数”偏内部/生硬。位置：发布回流说明与条件；严重度：低  
  证据 `desktop-16-reports.png`

- **root-landing.tile01**：功能过度概括、无具体名词的吹捧式描述 | 「再到真实表现回到下一轮规划」 | 副标题末尾 | 低  
  证据 `desktop-01-root-landing.tile01.png`

- **root-landing.tile03**：「AI 味」信号（营销口号／表情符号／装饰性徽标／吹捧描述／免责声明／技术栈名词）  
  证据 `desktop-01-root-landing.tile03.png`

- **root-landing.tile06**：补充：「AI 内容营销平台」位于底部条最左，为品类/品牌定位式表述，非技术栈名词，不计入技术栈问题；但「AI」在无任何产品说明的页面上单独出现，信息量为零。严重度：低  
  证据 `desktop-01-root-landing.tile06.png`

- **script**：整体形态**：左侧固定导航 + 右侧单列表单页。右栏自上而下为：参数表单卡片（外部爆款脚本/热点引入、脚本主题/切入角度、8 个下拉/数字字段、勾选项、提交按钮）→「本次生成结果」**空态卡片** →「脚本历史（第 1 页）」**空态列表  
  证据 `desktop-21-script.png`

- **script**：页首同一卡片右侧还有两个选择器：「商品：云砚冷萃咖啡·小红书种草」「方向：不绑定创作方向」；下方另有独立信息卡「创作上下文」（知识沉淀 7 条、爆款素材 26 个、商品摘要、方向摘要、100%）  
  证据 `desktop-21-script.png`

- **script**：5 | 「本次生成结果」空态 | 「开始**您的**脚本内容创作」——客服/营销腔 | 低  
  证据 `desktop-21-script.png`

- **script**：彩色装饰图标**：位置＝「外部爆款脚本/热点引入」前的橙黄闪光图标、「自动推荐选题」前的蓝紫闪光图标，是白底表单中唯一的非企业蓝彩色元素。严重度：**低  
  证据 `desktop-21-script.png`

- **script**：「开始您的脚本内容创作」（结果空态标题），「您的」偏营销腔。严重度：低  
  证据 `desktop-21-script.png`

- **settings**：右侧主卡片：标题 `API 凭证管理 (API Credentials)` + 右上按钮 `+ 添加 Provider`，内部平铺 3 张 Provider 子卡片  
  证据 `desktop-03-settings.png`

- **settings**：原文：`API 凭证管理 (API Credentials)`、`+ 添加 Provider`、`挂载各大模型与图像多媒体服务商的 Endpoint 及密钥凭证。`、`Text/Vision Provider`、`MCP 接入`（左侧导航）  
  证据 `desktop-03-settings.png`

- **settings**：Endpoint`、`Provider`、`MCP` 属实现层术语，未做用户语言转译  
  证据 `desktop-03-settings.png`

- **settings**：**装饰性图标/表情符号**——【位置：主卡片标题 `API 凭证管理` 左侧】【严重度：低】  
  证据 `desktop-03-settings.png`

- **settings**：**过度吹捧的功能描述**——【位置：主卡片副标题】【严重度：低】  
  证据 `desktop-03-settings.png`

- **settings**：原文：`挂载各大模型与图像多媒体服务商的 Endpoint 及密钥凭证。` 中「各大」属泛化宣传措辞，与工具型 Saas 的克制语气不符  
  证据 `desktop-03-settings.png`

- **settings**：「AI 味」信号**（位置：主内容区 / 标题区）  
  证据 `desktop-03-settings.png`

- **strategy-simulations**：主标题**：主内容区左上「**策略仿真**」（标题左侧带折线趋势图标）；顶部工具条面包屑同名「策略仿真」。副标题一行：「复用 Orensim 预测、发布回填和 ROI 学习权重，辅助内容发布前评审与后续展示排序」  
  证据 `desktop-17-strategy-simulations.png`

- **strategy-simulations**：技术栈/框架名词写进用户文案 | **发现**（见下）  
  证据 `desktop-17-strategy-simulations.png`

- **strategy-simulations**：副标题：「复用 **Orensim** 预测、发布回填和 **ROI 学习权重**…」  
  证据 `desktop-17-strategy-simulations.png`

- **strategy-simulations**：「平台权重」指标卡小字：「使用 **Orensim** 原始 ROI」  
  证据 `desktop-17-strategy-simulations.png`

- **strategy-simulations**：提示条：「**商品级学习**在有效 **ROI 样本**达到 20 条后才激活；**平台级校准**还要求当前平台有效样本；总样本**阈值** 20 条，当前仍处于**冷启动**，展示排序使用 **Orensim 原始 ROI**」  
  证据 `desktop-17-strategy-simulations.png`

- **topic**：主标题 | 「选题策略工作室」（卡片内大标题），副标题「基于商品资料和热点信息，推理出多渠道、多角度的爆款内容选题」 | 主内容区顶部标题卡 | —  
  证据 `desktop-19-topic.png`

- **topic**：**营销口号式描述：「爆款内容选题」  
  证据 `desktop-19-topic.png`

- **topic**：位置：标题卡副标题。用词带营销腔，非企业简洁表述  
  证据 `desktop-19-topic.png`

- **topic**：**装饰性徽标：四角星/闪光图标共 4 处  
  证据 `desktop-19-topic.png`

- **topic**：**过度吹捧 + 口语化的功能描述：「系统将自动拉取商品卖点、场景与常见问题，无需人工粘贴繁杂背景」  
  证据 `desktop-19-topic.png`

- **topic**：**口语化、自我吹捧：「系统将自动拉取商品卖点、场景与常见问题，无需人工粘贴繁杂背景」**（与 B-3 同一处）  
  证据 `desktop-19-topic.png`

- **topic**：「系统将自动拉取商品卖点、场景与常见问题，无需人工粘贴繁杂背景」——承诺式吹捧小字，低  
  证据 `desktop-19-topic.png`

### 主题一致性

- **admin-users**：**低｜表头/正文大小写不统一** —— 表头「WORKSPACE」「CONTENT 权限」「改绑 WORKSPACE」为全大写英文，正文与标题（「账号与 Workspace 管理」）用「Workspace」「Content」，同页大小写规范不一致  
  证据 `desktop-40-admin-users.png`

- **article**：左侧「创作上下文」标题前的**粉红/玫红色花形图标**（内容区左上卡片标题行）  
  证据 `desktop-20-article.png`

- **article**：右侧卡片顶部「行业实时热点/背景输入」前的**橙黄色星形图标  
  证据 `desktop-20-article.png`

- **article**：橙黄色星形图标** —— 位于右侧卡片「行业实时热点/背景输入」前，与蓝色主色不协调。**严重度：低  
  证据 `desktop-20-article.png`

- **article**：中**：B-1 四处装饰性闪光/星形徽标；C 玫红色图标破坏蓝色主色；D-1 工作空间名截断；E-2 按钮名与引导文案不符；E-3 术语不统一；E-4 导航命名层级混乱  
  证据 `desktop-20-article.png`

- **article**：低**：B-2「一键生成」措辞；C 橙黄星形、红色退出；D-2/3/4/5/6；E-5/6  
  证据 `desktop-20-article.png`

- **brands**：右宽栏：一组自下而上的层级卡片——`公司级品牌规范`（渐变头图卡）、`企业级 / Workspace 统一视觉`（含 `配色`/`标题字体`/`正文字体` 三张小卡）、`产品/服务级品牌规范`（虚线边框**空态**）  
  证据 `desktop-12-brands.png`

- **brands**：**高｜渐变头图与「白底卡片 + 企业蓝 + 灰白背景」冲突**：右栏第一张卡 `公司级品牌规范` 的头部整块使用**灰绿→深棕/橙**的浓重渐变色块（左上偏灰绿、右侧偏暗棕橙），且覆盖了标题 `砺行整合营销`、说明文案与右上角 `更新: 2026/9/18`。这是页面中面积最大的非品牌色区域，与其余全白卡片和蓝色主色明显割裂  
  证据 `desktop-12-brands.png`

- **brands**：字体命名中英混排不统一 | `思源宋体 Heavy` / `思源黑体 Regular`（中文名 + 英文字重） | 右栏字体小卡 | 低  
  证据 `desktop-12-brands.png`

- **dam-audits**：**标签形式不统一** — `待审核素材` 无计数徽标，其余三个均有。位置：内容区标签条。严重度：**低  
  证据 `desktop-33-dam-audits.png`

- **dam-media**：发现冲突：文件夹图标为橙黄色暖色系**。位于「全部素材」卡片内 4 行列表的每行左侧（产品图 / 活动素材 / 素材库 / 门店实拍），图标为黄色文件夹图形 + 淡黄/浅橙圆形底。整页其余色彩仅为白、浅灰白、企业蓝，此处的饱和黄色是全页唯一的暖色，与「白底卡片 + 企业蓝」主色明显不协调  
  证据 `desktop-30-dam-media.png`

- **dam-media**：列表中每个文件夹行的图标为橙黄色方块底，与「企业蓝主色 + 灰白背景」的冷色调不一致。位置：四条列表项最左侧，严重度低  
  证据 `desktop-30-dam-media.png`

- **image**：面包屑 vs 页面标题 vs 导航 | 「图片创作」/ **「图片创作工作室」** / 左栏「图片创作」 | 同一功能三种命名，层级与用词不统一 | 低  
  证据 `desktop-22-image.png`

- **image**：低**：危险色跳色（C）、画面焦点 chip 重复（D）、顶部空白与命名层级不统一（D/E）、小字数据声明（B）  
  证据 `desktop-22-image.png`

- **kols**：低** — 「粉丝 / 平均播放」列数值同样折成两行（如「245,000 /」「88,000」），列内换行规律不统一（部分行 3 位分隔符同行）  
  证据 `desktop-15-kols.png`

- **proposals**：术语不统一**：位置：主标题 vs 左卡正文。标题为「方案管理」，正文为「方案列表」「方案附件」，同一对象出现三种称法。严重度：**低  
  证据 `desktop-23-proposals.png`

- **proposals**：无某列表/面板使用与周围不协调底色的情况  
  证据 `desktop-23-proposals.png`

- **publish**：浅黄色告警条**（位置：列表卡片内，文案「当前没有可用平台账号。请前往设置页维护平台账号后再发布。」）：是全页唯一的暖色色块，偏离蓝灰体系。属语义化告警色，可接受。**严重度：低  
  证据 `desktop-18-publish.png`

- **publish**：侧边栏「企业资产」为浅蓝底选中态、「发布中心」为实心蓝选中态，属主色深浅层级，未见不协调  
  证据 `desktop-18-publish.png`

- **publish**：**格式不统一**：「已审核于 2026/9/20 11:53:42」月、日未补零。**严重度：低  
  证据 `desktop-18-publish.png`

- **publish**：标签页卡片下方提示条为淡黄底＋深黄字（「当前没有可用平台账号…打开设置」），是全页唯一非白/蓝/灰的大面积色块；属语义告警色，与主题轻微冲突（低）  
  证据 `desktop-18-publish.png`

- **reports**：**同一功能命名层级不统一**｜位置：顶栏「成效分析」/ 正文 H1「成效分析」/ 眉题「效果复盘」/ 面板标题「发布回流」｜三套称法指同一业务域，层级不清；且顶栏标题与正文 H1 完全重复｜严重度**低  
  证据 `desktop-16-reports.png`

- **root-landing.tile00**：**用词重复 + 语体不一致**：「读懂」在主标题（「一次读懂」）与正文（「从读懂要卖的东西开始」）重复；「要卖的东西」偏口语，与同段「审核交付」「真实表现」的书面语体不统一。位置：Hero 标题 / 第二章节正文｜严重度：低  
  证据 `desktop-01-root-landing.tile00.png`

- **root-landing.tile03**：主题一致性（配色冲突、局部底色不协调）  
  证据 `desktop-01-root-landing.tile03.png`

- **script**：主按钮色不统一**：位置＝右栏表单底部「一键批量生成分镜脚本」，为**浅蓝偏紫的实心按钮**；而侧栏选中项「脚本创作」是饱和的**企业蓝**实心块。同一页面出现两种蓝，且按钮上的白色文字在浅色底上对比度偏低。严重度：**中  
  证据 `desktop-21-script.png`

- **settings**：**子卡片左侧图标配色不统一**——【位置：三张子卡片左上角图标】【严重度：低】第一张子卡片图标为**紫色系**，第二、三张为**蓝色系**，同一列表内图标色系不一致  
  证据 `desktop-03-settings.png`

- **settings**：第一张卡片内容为 3 行（标题单行），第二、三张因标题换行为 4 行（`acceptance-settings-security-` / `1790436829095`），导致同排卡片高度与内部节奏不统一，第二、三张卡片的徽标行被下推  
  证据 `desktop-03-settings.png`

- **settings**：低**：标题前橙色装饰图标（B3）；「各大」宣传措辞（B4）；图标色系与状态徽标/退出文字配色偏差（C1–C3）；操作区字号与排列（D3）；翻译腔与层级重复（E3、E4）  
  证据 `desktop-03-settings.png`

- **strategy-simulations**：为记录起见，两处非纯白底色：① 主内容区中部**浅蓝色提示条**（位于三张指标卡与「仿真评审」卡之间）；②「评审范围」列表中被选中项「黄铜会不会掉色？三年后我们拍了张照」的**浅蓝底**。二者均为品牌蓝的浅色变体，属提示/选中语义色，**未构成不协调**（严重度：低）  
  证据 `desktop-17-strategy-simulations.png`

- **topic**：位置：「本次生成结果」空态标题。与副文案「生成结果会实时出现在这里」句式、语气不统一，带客服腔  
  证据 `desktop-19-topic.png`

- **topic**：「绑定素材」与左侧导航「素材中台」用词不统一——低  
  证据 `desktop-19-topic.png`

### 布局

- **article**：4 | 表单第二行「叙事结构 / 目标字数」 | 仅占两列，与上一行四列栅格不对齐；「目标字数」输入框较宽，右侧留出大片空白，与上一行右边界不齐 | 低  
  证据 `desktop-20-article.png`

- **brands**：两栏不等高**：左栏 `使用提示` 卡底部明显低于右栏最后一组内容底部，底部留白不均 | 主内容区 | 低  
  证据 `desktop-12-brands.png`

- **brands**：左右栏间距（约 230px 起算）宽于栏内卡片间距，节奏不均 | 主内容区 | 低  
  证据 `desktop-12-brands.png`

- **dam-audits**：**左右两栏底边不对齐** — 左侧列表卡片一直延伸至页面下方，右侧详情面板明显更矮，右栏下方留出大片空白，视觉上两栏不平衡。位置：主内容区左右两列。严重度：**低  
  证据 `desktop-33-dam-audits.png`

- **dam-media**：**筛选区比例失衡**：「所有格式」下拉框横向拉满筛选区中部（约占内容区宽度 2/3，约 900px），对于单一格式筛选而言过宽，导致右侧「批量下载 (0)」被挤到最右角落，二者视觉权重不匹配  
  证据 `desktop-30-dam-media.png`

- **dam-media**：**「全部素材」条孤立**：该条为一条高约 40px 的白色圆角条，内仅「全部素材」四字，上下均与其他模块留白分隔，既无面包屑层级指示作用也无操作，视觉上像一条悬空的空壳行  
  证据 `desktop-30-dam-media.png`

- **dam-media**：搜索入口仅有放大镜图标、宽度极窄且无占位提示文字，与右侧「所有格式」下拉的体量失衡。位置：工具栏最左，严重度低  
  证据 `desktop-30-dam-media.png`

- **image**：顶部面包屑行右侧空白 | 面包屑与右侧铃铛/头像之间为大片空白，标题行信息密度极低 | 低  
  证据 `desktop-22-image.png`

- **image**：图片输出空态本身**未见缺失**，页面**未见元素重叠**，**未见错别字  
  证据 `desktop-22-image.png`

- **knowledge**：3 | 层级不清（近义标签并列） | 页头 `知识资料`（eyebrow）与 H1 `知识库` 语义重叠，未表达出明确的主从关系 | 页头 | 低  
  证据 `desktop-13-knowledge.png`

- **knowledge**：**中**：补全 `手动添加` 表单的字段标签（E-2）；统一侧边栏分组命名（E-1）；缓解左右栏高度失衡（D-1）  
  证据 `desktop-13-knowledge.png`

- **kols**：低** — 左侧面板「新增达人档案」按钮与下方搜索框之间的间距，明显大于搜索框与「平台」「擅长领域」「仅启用」各控件之间的间距，垂直节奏不均  
  证据 `desktop-15-kols.png`

- **kols**：低** — 左侧「筛选与动作」卡片内容结束后留有约 1/3 卡高的空白区，无空态提示或辅助说明  
  证据 `desktop-15-kols.png`

- **offers**：位置：三张卡片描述区之下，卡片高度明显大于内容高度（约下半部为空）。三卡等高但内容行数近似，留白显得未收敛。**严重度：低  
  证据 `desktop-11-offers.png`

- **proposals**：左卡片底部大面积留白**：左卡「为什么不再展示方案列表」正文在卡片高度约 45% 处结束，其下留有约等于三行文字高度的空白；右卡内容基本填满。两卡等高对齐，导致左卡视觉重心明显偏上。位置：主区左卡片下部；严重度：**中  
  证据 `desktop-23-proposals.png`

- **proposals**：左侧说明卡正文结束后剩约三分之一卡高空白（中部大卡，低）：卡片高度由右侧卡片撑开，留白不均  
  证据 `desktop-23-proposals.png`

- **reports**：**左侧「筛选与动作」卡片存在大面积无效空白**｜位置：左侧筛选卡，渠道下拉框「全部渠道」下方至卡片底边｜卡片底部与右侧 KPI 区强行对齐，留出约两张卡高度的空白，间距明显不均｜严重度**中  
  证据 `desktop-16-reports.png`

- **root-landing.tile03**：说明：所提供图片为一张纯白/空白图（约 1440×1040），画面内未呈现任何可辨识的界面元素、文字或控件。以下各项均无法从图中确证  
  证据 `desktop-01-root-landing.tile03.png`

- **root-landing.tile05**：可确证：水平线左端起始于画面左侧约 1/10 处，右端结束于约 2/3 处，**未与任何左对齐基准（如卡片左边缘、栅格起点）对齐**；其上下方均为空白，无法判断该线属于哪个区块  
  证据 `desktop-01-root-landing.tile05.png`

- **root-landing.tile05**：严重度：无法评级（若该线确为分隔线且左侧悬空，可视为对齐问题，但缺乏参照，不足以判定）  
  证据 `desktop-01-root-landing.tile05.png`

- **root-landing.tile06**：间距明显不均**：「AI 内容营销平台」与「一次读懂  持续产出」之间为紧凑小间距，而「一次读懂  持续产出」与右侧「登录」之间为超宽留白，底部条呈「左侧两项成组 + 右侧单项」的双端分布。位置：底部条。严重度：低（若设计意图为两端分布，则属合理；若意图为三项等距，则属间距失衡——图中无法判定意图）  
  证据 `desktop-01-root-landing.tile06.png`

- **settings**：第二行仅一张卡片、右侧大片空白，网格不均，低  
  证据 `desktop-03-settings.png`

- **strategy-simulations**：左右两栏底部高度差大，右栏下方大片空白，间距不均（低）  
  证据 `desktop-17-strategy-simulations.png`

- **topic**：位置：「本次生成结果」卡。空态容器高度约占首屏高度的三分之一，与上方表单区、下方历史区之间形成大段空白，纵向节奏失衡  
  证据 `desktop-19-topic.png`

### 截断/可读性

- **admin-users**：**中｜WORKSPACE 列列宽过窄导致三行折行** —— 表格第 2 列，「Integration Test / Workspace · / 多租户复验」被折成 3 行，行高被撑高（目视约 88–90px），表格纵向密度明显低于常规企业后台；同列其他行仅 1–2 行，行高不均  
  证据 `desktop-40-admin-users.png`

- **article**：2 | 左侧「创作上下文」卡片 ·「商品摘要」行 | 值「云南保山日晒豆做的12小时慢...」被截断，末尾省略号 | 低  
  证据 `desktop-20-article.png`

- **article**：「云南保山日晒豆做的12小时慢...」被省略号截断，位置：创作上下文卡片「商品摘要」。严重度：低，可能为刻意截断，但图中确证为截断  
  证据 `desktop-20-article.png`

- **assistant**：低：左侧「会话列表」中「知识覆盖检查」和「内容方向梳理」的描述均截断为「已记下这条偏好，后续生成会遵守。它会先进...」。位置：左侧会话列表卡片。严重度：低  
  证据 `desktop-14-assistant.png`

- **dam-scripts**：**省略号写法不规范** — 位置：搜索框占位符「搜索脚本标题或标签...」，使用三个半角句点，而非中文省略号「……」。严重度：**低  
  证据 `desktop-31-dam-scripts.png`

- **image**：左列「画面焦点」 | 两个 chip 文本**完全相同**且均被截断，均为「中段给蓝莓圆转与…」 | 低  
  证据 `desktop-22-image.png`

- **image**：左列智能推荐参考图标签 | **「历史文」** | 疑为「历史文档」被截断，标签语义不完整 | 低  
  证据 `desktop-22-image.png`

- **kols**：中** — 「平台 / 领域」列换行难看：第 3 行显示「wechat_official_account / 品牌叙」后单独换行一个「事」字（"品牌叙事"被拆字）  
  证据 `desktop-15-kols.png`

- **offers**：**卡片描述文字被截断且断句不完整  
  证据 `desktop-11-offers.png`

- **offers**：**侧边栏工作空间名截断  
  证据 `desktop-11-offers.png`

- **offers**：中**：卡片描述截断（D1）；侧边栏工作空间名截断（D3）；四处命名不一致（E1）；英文测试环境名外露（E2）  
  证据 `desktop-11-offers.png`

- **root-landing.tile01**：主标题**：「一条完整的链路，不是一堆工具」（页面左上方，约 x=215 处起；**顶部字符被图像上边缘裁切**，字形上沿不完整）  
  证据 `desktop-01-root-landing.tile01.png`

- **root-landing.tile03**：布局缺陷（重叠、截断、对齐、间距、空态缺失）  
  证据 `desktop-01-root-landing.tile03.png`

- **script**：「创作上下文」卡「商品摘要」行 | 值「云南保山日晒豆做的12小时慢...」被截断 | 低  
  证据 `desktop-21-script.png`

- **script**：「商品摘要 云南保山日晒豆做的12小时慢...」被省略号截断（低，可能为设计）  
  证据 `desktop-21-script.png`

- **settings**：中**：侧栏工作空间名截断（D1）；同排子卡片高度不齐（D2）；技术术语直出（B1）；原始 ID/占位域名充当用户文案（B2、E2）；中英混排（E1）  
  证据 `desktop-03-settings.png`

- **settings**：卡片标题「acceptance-settings-security-1790436829095」折行断在连字符处，低  
  证据 `desktop-03-settings.png`

- **topic**：**文字截断且无展开入口：「云南保山日晒豆做的12小时慢...」  
  证据 `desktop-19-topic.png`

- **topic**：位置：「创作上下文」卡「商品摘要」行，被省略号截断，卡内未见查看/展开控件  
  证据 `desktop-19-topic.png`

- **topic**：位置：侧边栏工作空间名。疑似测试数据未替换，且已被截断  
  证据 `desktop-19-topic.png`

- **topic**：「选题历史（第 1 页）」第二张卡被视口底部裁切，且第 1 页未见翻页控件——低  
  证据 `desktop-19-topic.png`

## 干净页面（可作为风格基准）

- **videos**（`desktop-24-videos.png`）：无营销腔、配色收敛、布局均衡，仅个别低严重度文案问题。
- **dam-scripts**（`desktop-31-dam-scripts.png`）：无营销腔、配色收敛、布局均衡，仅个别低严重度文案问题。

## 校准与勾选（2026-09-29）

源码对照当前工作区（含此前未提交修改）。未按 DeepSeek 识图原文逐条当事实；下列为源码可证的处置。落地页整页改写未做：文档点名的「一条完整的链路，不是一堆工具」「一次读懂 持续产出」在 `frontend/src` 中不存在，当前 `dict.ts` 仍是另一套营销文案，需单独一轮，不在本次勾选范围。

### 已改（源码已落地）

- [x] P0-1 登录页技术栈小字与术语副标题（`login/page.tsx`）
- [x] P0-2① DAM 文件夹图标暖色 → 企业蓝（`dam/page.tsx`）
- [x] P0-2③ / P1 brands 整卡渐变 → 1.5px 色条 + 白卡片（`brands/page.tsx`）
- [x] P1 kols「启用」折行、「达人互动率」表头折行、「平台/领域」裸枚举折字：表头改「互动率」且 `whitespace-nowrap`，平台走 `contentPlatformLabel`（`kols/page.tsx`）
- [x] P1 settings 卡片操作换行（`whitespace-nowrap` / `shrink-0`）
- [x] P1 image 主按钮「一键绘制高保真原创配图」→「生成配图」
- [x] 跨页「CONTENT 内容生产域」→「内容生产域」（`layout.tsx`）
- [x] 跨页 dam-videos 术语：侧栏与面包屑「成片库」→「成品视频」，与页标题一致（`layout.tsx`）
- [x] settings 面向用户的技术词：导航「服务凭证」、标题去掉钥匙表情与 `(API Credentials)`、回调地址、本机界面语言、弹窗「添加/修改服务商」、授权密钥、接口地址、模型名称、表单控件中文选项、校验提示、渠道表单「添加审批/通知渠道」（`settings/page.tsx`）
- [x] dam-audits / dam-media / dam-videos 副标题中的域名词、首屏加载、弱关联、一站式（对应 page 文案）
- [x] strategy-simulations 的 Oransim / 冷启动 / 阈值直出
- [x] proposals「方案管理已退场」→「方案管理已停用」
- [x] offers 紫渐变主按钮 → `bg-blue-600`
- [x] studio 页「一键 / 爆款 / 高保真」与非蓝闪光图标（`studio-real-pages.tsx`）
- [x] dam 素材详情「一键多对多绑定…Workspace」→「可在详情中绑定或解除与当前企业已发布拍摄脚本的关联。」

### 核对后不改（有依据）

- P0-2② / image「历史文件不可用」淡黄底：状态警告，与全站 amber 提示条一致，不是装饰色。
- article「设定人说」：源码已是「设定人设」，清单条目过时。
- assistant 双条用户消息无回复：发送失败时已清掉悬空本地消息；「无回复」不能仅凭一张截图定成渲染缺陷。
- 侧栏工作空间名截断：`layout.tsx` 已有 `title={workspaceName}`，长种子名不扩侧栏。
- 「退出系统」红色：危险操作，清单已标明可接受。
- brands 正文「DO：」与截断语气：`brand_voice` 种子内容，不是界面文案。
- content-workshop「**色温 K 值**」：源码无对应字符串，按用户内容处理。
- 种子 UUID / golden.* 显示名：验收数据，不在界面层改写。
- 左右栏留白、指标卡行数不齐、摘要省略号：密度问题，P3，本次不动。
- 落地页 tile02–05 近白、导航不共轴、口号改写：见文首，不在本次范围。
