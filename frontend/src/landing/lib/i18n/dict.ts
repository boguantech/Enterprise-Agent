/* ============================================================================
   双语词典 (zh / en)
   ----------------------------------------------------------------------------
   ⚠ 术语来源标注 —— 上线前请按标注核对:
     [核实] 取自 C:\Users\24965\Desktop\reset 代码库的 name_en 字段, 可直接用
     [新译] 我译的, reset 里无对应英文, 需市场部审校
     [专名] 平台/渠道官方名, 中英一致

   已核实可用的 name_en (勿改写):
     写作人格 6 个: Authority Expert / Business Educator / Casual Friend /
                    Direct Seller / Friendly Storyteller / Tech Founder
     结构模板 4 个: Hook-Body-CTA / Problem-Agitate-Solve /
                    Before-After-Bridge / Story-Lesson-CTA
     平台 13 个:   Blog Post / Discord / Douyin / Instagram Carousel /
                    LinkedIn / Reddit / Substack / ...
   ========================================================================== */

export const LOCALES = [
  { id: "zh", label: "中" },
  { id: "en", label: "EN" },
] as const;

export type Locale = (typeof LOCALES)[number]["id"];
export const DEFAULT_LOCALE: Locale = "zh";

const zh = {
  /* ── 品牌 / 导航 ── */
  brand: "钱言 AI",
  brandTag: "您的 AI 营销平台",
  navIdea: "理念",
  navProduct: "产品",
  navSolution: "方案",
  navSecurity: "安全",
  ctaDemo: "预约演示",

  /* ── 进度栏（7 点均有名称，当前项常显，其余 hover / focus 时显示） ── */
  progTop: "首屏",
  progStakes: "痛点",
  progIdea: "理念",
  progFoundation: "产品",
  progWorkbench: "方案",
  progEnterprise: "安全",
  progContact: "联系我们",

  /* ── §2 首屏 ── */
  heroEyebrow: "赋能全域营销与运营团队",
  heroH1a: "营销触点与渠道指数级爆发，不必再用人力填补流程的断层",
  heroH1b: "告别零散工具组装，用统一的 AI 营销平台驱动全域营销自动化",
  heroH1c: "将碎片化的营销策略、素材与执行，沉淀为企业持续运转的增长引擎",
  heroLead:
    "将您的营销策略、数据资产与多模态内容生产无缝接驳，驱动从策略生成到全渠道交付的闭环业务",

  /* Hero 拓扑图 */
  stageInput: "输入",
  stageUnderstand: "理解",
  stageGenerate: "生成",
  stageEdit: "编辑",
  stagePublish: "发布",
  srcPlatform: "平台方法论",
  srcPlatformItems: ["写作人格", "平台规则"],
  srcTenant: "企业资产",
  srcTenantItems: ["品牌调性", "卖点", "受众", "素材"],
  knowledgeExtract: "知识抽取",
  knowledgeItems: ["卖点", "受众", "场景", "痛点", "异议", "证据", "常见问题"],
  engine: "AI 多模态生成引擎",
  composerLayers: ["基底", "平台", "人格", "目标", "结构", "品牌"],
  outputs: ["文案", "短视频脚本", "图片"],
  gateReview: "审核确认",
  gateSimulation: "策略仿真",
  regionCN: "国内",
  regionGlobal: "出海",

  /* ── §3 痛点 ── */
  stakesEyebrow: "规模化增长的隐性代价",
  stakesH2a: "当多个营销项目并行，",
  stakesH2b: "管理者的视线被切断",
  stakesLead1: "渠道数量翻倍，人手就跟着翻倍；",
  stakesLead2: "产出却没有同比例增长",
  stake1: "策略断层",
  stake1Body: "前端渠道触点翻倍，后端的响应与策略拆解却只能依靠低效的人工传达",
  stake2: "资产流失",
  stake2Body:
    "每天都在发起大量的活动与物料，却几乎没有为企业留下任何可复用的策略资产",
  stake3: "黑盒执行",
  stake3Body:
    "从物料生成、合规审核到最终多渠道分发，数据与状态散落在几十个零散工具中",

  /* ── §4 转变 ── */
  transEyebrow: "从工具组装到中枢驱动",
  transH2a: "单点工具只能生成零散的物料，",
  transH2b: "唯有运营中枢才能驱动闭环增长",
  oldChain: "碎片化的旧链路",
  oldNodes: ["单点文案", "散装脚本", "临时海报", "手工表格", "零散素材"],
  oldChainNote: "杂乱无章，无法复用，每次活动都从零开始",
  newLoop: "运营中枢新闭环",
  loopNodes: ["策略", "生产", "分发", "回流"],
  newLoopNote: "结果数据自动流回底座，完成闭环，让下一个项目更聪明",

  /* ── §5 底座 ── */
  foundEyebrow: "平台能力藏在这里",
  foundH2: "无需为每个营销项目重建上下文，让全局业务底座驱动每一个触点",
  foundLead:
    "用户最容易看到的是表层的「多模态生成」，但真正决定输出能否跨渠道稳定复用的，是系统底层持续积累的营销策略资产",
  execLayer: "表面执行层",
  execLayerEn: "Execution Layer",
  assetBase: "核心资产底座",
  assetBaseEn: "Asset Foundation",
  exec1: "文案生成",
  exec1Parts: ["标题", "正文", "#标签 ×3–6"],
  exec1Hint: "小红书 / 公众号多版式",
  exec2: "短视频脚本",
  exec2Parts: ["口播文字", "画面指导", "B-roll 插入点"],
  exec2Hint: "钩子-正文-行动 等多种结构",
  exec3: "图片扩展",
  exec3Parts: ["图文海报", "产品展示"],
  exec3Hint: "尺寸与场景衍生",
  baseItems: [
    "客户知识库",
    "品牌 Tone of Voice",
    "产品卖点矩阵",
    "受众圈层策略",
    "历史优质素材库",
  ],
  baseNote:
    "底座始终服务于任务：知识、品牌规则、受众与素材在每一次生成时自动就位",

  /* ── §6 工作台 ── */
  wbEyebrow: "真实业务流转",
  wbH2a: "让属于您的AI营销平台，",
  wbH2b: "主导一个完整营销项目",
  wbLead: "从数据沉淀到成效回流，四步都在同一个任务里完成",
  step1: "数据沉淀",
  step1Body:
    "一键带入知识库，无需人工重新喂语料。历史素材与卖点自动关联到本次任务",
  step2: "策略生成",
  step2Body: "系统先拆解营销目标的结构，再逐项写出针对不同人群的话术框架",
  step3: "文案生产",
  step3Body:
    "同一份策略按各渠道规则重新排版，小红书竖图与公众号长文口径保持一致",
  step4: "成效回流",
  step4Body:
    "真实互动数据回填到同一任务，与发布前的预测对照，并校准下一次的生成权重",
  mIngest: "已关联资产",
  mStrategy: "圈层策略",
  mProduce: "产出物料",
  mReflow: "实际互动",
  uItem: "项",
  uPiece: "条",
  uUnit: "件",
  uTime: "次",
  inStore: "已入库",
  predicted: "预测",
  actual: "实际",
  fieldAudience: "人群",
  fieldScene: "场景",
  fieldPain: "痛点",
  valAudience: "高线城市白领",
  valScene: "通勤时段 · 碎片时间",
  valPain: "决策窗口短，注意力分散",

  /* ── §7 企业级 ── */
  entEyebrow: "全局可控的安全边界",
  entH2: "从执行侧到管理侧，为团队配置企业级的数字资产护城河",
  entLead:
    "告别管理黑盒，让每一条策略的流转、每一分预算的去向、每一次调用的权限都清晰可见",
  ent1: "跨部门资产隔离",
  ent1Hint: "严防数据越权访问",
  ent2: "全链路审计日志",
  ent2Hint: "记录每一次策略生成",

  /* ── §8 转化 ── */
  nextEyebrow: "下一步",
  nextH2: "让您的真实业务，在系统中全速跑通一次",
  nextCta: "开始自动化增长",
  scenePlaceholder: "场景",
  footLink1: "部署与数据边界",
  footLink2: "集成能力",
  footLink3: "常见问题",
} as const;

/** en: [核实]=来自 reset 的 name_en; [新译]=我译, 待市场部审校 */
const en: Record<keyof typeof zh, string | readonly string[]> = {
  brand: "Qiansi AI", // [新译] 品牌罗马化, 需确认官方拼写
  brandTag: "Your AI Marketing Platform", // [新译]
  navIdea: "Approach",
  navProduct: "Product",
  navSolution: "Plan",
  navSecurity: "Security",
  ctaDemo: "Book a Demo",

  progTop: "Top",
  progStakes: "Challenges",
  progIdea: "Approach",
  progFoundation: "Product",
  progWorkbench: "Plan",
  progEnterprise: "Security",
  progContact: "Contact Us",

  heroEyebrow: "Built for full-funnel marketing and ops teams", // [新译]
  heroH1a:
    "Touchpoints and channels are exploding — stop patching the gaps with headcount", // [新译]
  heroH1b:
    "Replace stitched-together tools with one AI marketing platform driving end-to-end automation", // [新译]
  heroH1c:
    "Turn scattered strategy, assets and execution into a growth engine that keeps running", // [新译]
  heroLead:
    "Connect your marketing strategy, data assets and multimodal content production into one closed loop — from strategy generation to omnichannel delivery.", // [新译]

  stageInput: "Input",
  stageUnderstand: "Understand",
  stageGenerate: "Generate",
  stageEdit: "Edit",
  stagePublish: "Publish",
  srcPlatform: "Platform Methodology", // [新译] 代码中无中英标签, 属营销自拟词
  srcPlatformItems: ["Personas", "Platform Rules"], // [核实] Persona 为代码实体名
  srcTenant: "Enterprise Assets", // [核实] 前端导航分组「企业资产」
  srcTenantItems: ["Brand Voice", "Selling Points", "Audience", "Assets"], // [核实] brand_voice 为字段名
  knowledgeExtract: "Knowledge Extraction", // [新译]
  knowledgeItems: [
    "Selling Point", // [核实] selling_point
    "Audience", // [核实] audience
    "Scenario", // [核实] scenario
    "Pain Point", // [核实] pain_point
    "Objection", // [核实] objection
    "Proof", // [核实] proof
    "FAQ", // [核实] faq
  ],
  engine: "AI Multimodal Generation Engine", // [新译]
  composerLayers: [
    "Base", // [核实] Composer 六层: BASE
    "Platform", // [核实] PLATFORM
    "Persona", // [核实] PERSONA
    "Goal", // [核实] GOAL
    "Structure", // [核实] STRUCTURE
    "Brand", // [核实] BRAND
  ],
  outputs: ["Copy", "Video Script", "Image"], // [核实] content_type: article/video/image
  gateReview: "Review & Approval", // [核实] review_status / approval_status
  gateSimulation: "Strategy Simulation", // [核实] StrategySimulationReview
  regionCN: "China", // [核实] region: zh
  regionGlobal: "Global", // [核实] region: en/global

  stakesEyebrow: "The hidden cost of scaling", // [新译]
  stakesH2a: "When projects run in parallel,",
  stakesH2b: "leaders lose visibility",
  stakesLead1: "Channels double, headcount doubles —",
  stakesLead2: "output does not.",
  stake1: "Strategy Gap",
  stake1Body:
    "Front-end touchpoints double, yet back-end response and strategy breakdown still rely on slow manual handoffs.",
  stake2: "Asset Leakage",
  stake2Body:
    "Campaigns and creatives launch daily, yet almost no reusable strategic assets accumulate for the business.",
  stake3: "Black-box Execution",
  stake3Body:
    "From generation to compliance review to multichannel delivery, data and status scatter across dozens of disconnected tools.",

  transEyebrow: "From tool assembly to a central hub", // [新译]
  transH2a: "Point tools only produce scattered material —",
  transH2b: "only an operations hub drives closed-loop growth",
  oldChain: "Fragmented legacy chain",
  oldNodes: [
    "One-off copy",
    "Loose scripts",
    "Ad-hoc posters",
    "Manual sheets",
    "Stray assets",
  ],
  oldChainNote: "Disorganised, non-reusable, every campaign starts from zero.",
  newLoop: "Closed loop on the hub",
  loopNodes: ["Strategy", "Production", "Delivery", "Feedback"],
  newLoopNote:
    "Results flow back into the foundation, closing the loop and making the next project smarter.",

  foundEyebrow: "Where the platform's real capability lives", // [新译]
  foundH2:
    "No need to rebuild context for every project — let a global foundation drive every touchpoint",
  foundLead:
    "What users notice first is surface-level multimodal generation. What actually determines whether output stays reusable across channels is the strategic assets accumulating underneath.",
  execLayer: "Execution Layer",
  execLayerEn: "Execution Layer",
  assetBase: "Asset Foundation",
  assetBaseEn: "Asset Foundation",
  exec1: "Copy Generation",
  exec1Parts: ["Title", "Body", "#Tags ×3–6"],
  exec1Hint: "Multiple formats for Xiaohongshu / WeChat", // [专名]
  exec2: "Video Script",
  exec2Parts: ["Voiceover", "Visual Direction", "B-roll Cues"], // [核实] visual_direction / broll_plan
  exec2Hint: "Hook-Body-CTA and more structures", // [核实] name_en
  exec3: "Image Expansion",
  exec3Parts: ["Poster with Text", "Product Demo"], // [核实] image_with_text / product_demo
  exec3Hint: "Size and scenario variants",
  baseItems: [
    "Customer Knowledge Base",
    "Brand Tone of Voice", // [核实] brand_voice
    "Selling Point Matrix",
    "Audience Segments",
    "High-performing Asset Library",
  ],
  baseNote:
    "The foundation always serves the task: knowledge, brand rules, audience and assets are in place on every generation.",

  wbEyebrow: "Real business flow", // [新译]
  wbH2a: "Let your AI marketing platform",
  wbH2b: "lead a complete marketing project",
  wbLead:
    "From data accumulation to results feedback, all four steps happen inside one task.",
  step1: "Data Accumulation",
  step1Body:
    "Pull in the knowledge base in one click — no re-feeding corpora. Past assets and selling points attach to this task automatically.",
  step2: "Strategy Generation",
  step2Body:
    "The system breaks down the marketing goal's structure first, then writes messaging frameworks for each audience.",
  step3: "Copy Production",
  step3Body:
    "One strategy, re-laid-out per channel — Xiaohongshu verticals and WeChat long-form stay on message.",
  step4: "Results Feedback",
  step4Body:
    "Real engagement data flows back into the same task, is compared against the pre-launch forecast, and calibrates the next generation's weights.",
  mIngest: "Assets linked",
  mStrategy: "Audience strategies",
  mProduce: "Creatives produced",
  mReflow: "Actual engagement",
  uItem: "",
  uPiece: "",
  uUnit: "",
  uTime: "",
  inStore: "Stored",
  predicted: "Forecast",
  actual: "Actual",
  fieldAudience: "Audience",
  fieldScene: "Scenario",
  fieldPain: "Pain point",
  valAudience: "Urban white-collar",
  valScene: "Commute · fragmented time",
  valPain: "Short decision window, divided attention",

  entEyebrow: "A security boundary you can control", // [新译]
  entH2:
    "From execution to management — an enterprise-grade moat around your digital assets",
  entLead:
    "No more management black box. Every strategy handoff, every unit of budget and every permission call stays visible.",
  ent1: "Cross-team Asset Isolation",
  ent1Hint: "Prevents unauthorised data access",
  ent2: "End-to-end Audit Log",
  ent2Hint: "Records every strategy generation",

  nextEyebrow: "Next step", // [新译]
  nextH2: "Run your real business through the system, at full speed, once",
  nextCta: "Start Automating Growth",
  scenePlaceholder: "Scenario",
  footLink1: "Deployment & data boundary",
  footLink2: "Integrations",
  footLink3: "FAQ",
};

export const DICT = { zh, en } as const;
export type DictKey = keyof typeof zh;
