import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("studio pages do not expose ambiguous default or custom fallback copy", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  for (const forbidden of [
    "默认通用",
    "默认通用方向",
    "默认人设",
    "默认目标",
    "默认结构",
    "自定义项",
    "自定义渠道",
    "自定义人设",
    "自定义目标",
    "自定义结构",
    "按平台默认高质量预设执行",
  ]) {
    assert.doesNotMatch(source, new RegExp(forbidden), `studio UI must not expose fuzzy copy: ${forbidden}`);
  }

  assert.match(source, /function summarizeForContext/, "studio must render short context summaries instead of long fallback copy");
  assert.match(source, /商品摘要/, "studio left context must label the offer summary");
  assert.match(source, /方向摘要/, "studio left context must label the strategy summary");
  assert.match(source, /未选择创作方向/, "studio must explain the unselected strategy state explicitly");
});

test("knowledge general type is presented as explicit background material", () => {
  const knowledgePage = read("frontend/src/app/(dashboard)/content/knowledge/page.tsx");
  const offersPage = read("frontend/src/app/(dashboard)/content/offers/page.tsx");
  const offerDetail = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");

  assert.doesNotMatch(knowledgePage, /value:\s*"general",\s*label:\s*"通用"/, "knowledge page must not label knowledge.general as generic copy");
  assert.match(knowledgePage, /KNOWLEDGE_TYPE_LABELS|knowledgeTypeLabel/, "knowledge page must consume the shared Chinese knowledge dictionary");
  assert.match(read("frontend/src/lib/content-labels.ts"), /general:\s*"背景资料"/, "shared dictionary must map knowledge.general to background material");
  assert.doesNotMatch(knowledgePage, /AI 知识库|AI 扫描当前商品|label:\s*"FAQ"|ai_infer:\s*"AI 扫描"/, "knowledge page must not expose raw AI/FAQ copy");
  assert.match(knowledgePage, /<h1[^>]*>知识库<\/h1>/, "knowledge page should use a business-facing title");
  assert.match(knowledgePage, /智能梳理当前商品/, "knowledge page should label offer inference as business knowledge organization");
  assert.match(read("frontend/src/lib/content-labels.ts"), /faq:\s*"常见问题"/, "shared dictionary must render FAQ as business-facing Chinese copy");
  assert.match(knowledgePage, /toUserFacingErrorMessage\(result\.reason/, "knowledge inference failures must use the shared error sanitizer");
  assert.match(knowledgePage, /appsApi\.listKbQaStyles/, "knowledge page should load real knowledge-answering styles");
  assert.match(knowledgePage, /appsApi\.streamKbQa|appsApi\.askKbQa/, "knowledge page should ask questions through the real KB-QA API");
  assert.match(knowledgePage, /知识问答/, "knowledge page should expose a business-facing Q&A workspace");
  assert.match(knowledgePage, /用当前商品资料回答问题/, "knowledge Q&A should stay scoped to product knowledge");
  assert.doesNotMatch(knowledgePage, /KB-QA|kb-qa|ask\/stream|model_override|config_id/, "knowledge page must not expose KB-QA implementation labels");

  for (const [name, source] of [
    ["offers page", offersPage],
    ["offer detail", offerDetail],
  ]) {
    assert.doesNotMatch(source, /general:\s*"通用(?:知识)?"/, `${name} must not label knowledge.general as generic copy`);
    assert.match(source, /knowledgeTypeLabel|KNOWLEDGE_TYPE_LABELS/, `${name} must consume the shared Chinese knowledge dictionary`);
  }

  assert.doesNotMatch(offerDetail, /faq:\s*"FAQ"/, "offer detail must not expose FAQ as a raw acronym");
  assert.match(offerDetail, /knowledgeTypeLabel|KNOWLEDGE_TYPE_LABELS/, "offer detail must render FAQ through the shared Chinese dictionary");
  assert.doesNotMatch(offerDetail, /ai_inferred:\s*"AI 扫描"|ai_generated:\s*"AI 生成"/, "offer detail must not expose AI source labels");
});

test("workspace switching is gated to super admins and does not use hardcoded demo workspaces", () => {
  const store = read("frontend/src/lib/store.ts");
  const layout = read("frontend/src/app/(dashboard)/layout.tsx");

  for (const forbidden of ["ws_1", "ws_2", "ws_3", "研发内容中心", "出海营销战役", "品牌宣传测试", "Owner", "Editor", "Viewer"]) {
    assert.doesNotMatch(store, new RegExp(forbidden), `store must not seed fake workspace data: ${forbidden}`);
  }

  assert.match(layout, /const canSwitchWorkspace = isGlobalAdmin && workspaces\.length > 1/, "workspace switching must be gated by global admin state");
  assert.match(layout, /if \(!canSwitchWorkspace\) return;/, "workspace menu must ignore clicks when switching is unavailable");
  assert.doesNotMatch(layout, /setCurrentWorkspace\(ws\);\s*setShowWorkspaceMenu\(false\);/, "workspace selection must not be reachable without the gate helper");
});

test("offer asset tags are rendered as business labels, not backend field names", () => {
  const offerDetail = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");

  for (const [field, label] of [
    ["channel_fit", "适配渠道"],
    ["selling_point", "卖点"],
    ["scenario", "场景"],
    ["content_form", "内容形式"],
    ["image_with_text", "图文海报"],
  ]) {
    assert.match(offerDetail, new RegExp(`${field}:\\s*"${label}"`), `offer detail must map ${field} to ${label}`);
  }

  assert.match(offerDetail, /formatTagLabel\(item\.category,\s*item\.tag\)/, "tag analytics chips must use the business label formatter");
  assert.match(offerDetail, /formatTagLabel\(category,\s*value\)/, "asset card tag text must use the business label formatter");
  assert.doesNotMatch(offerDetail, /return tagCategoryLabels\[value\] \|\| value;/, "unknown tag categories must not leak raw backend keys");
});

test("offer detail memory tab uses real memory APIs and business-facing copy", () => {
  const offerDetail = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");
  const memoriesApi = read("frontend/src/lib/api/memories.ts");

  for (const required of [
    "memoriesApi.list",
    "memoriesApi.forOffer",
    "memoriesApi.create",
    "memoriesApi.update",
    "memoriesApi.delete",
    "商品记忆",
    "当前会被引用",
    "记忆管理",
    "企业共用",
  ]) {
    assert.match(offerDetail, new RegExp(required), `offer memory tab should include ${required}`);
  }

  for (const endpoint of ["/api/v1/memories", "/api/v1/memories/for-offer/"]) {
    assert.match(memoriesApi, new RegExp(endpoint.replace(/\//g, "\\/")), `memory helper should call ${endpoint}`);
  }

  for (const forbidden of ["PhaseNotice", "mock", "fallback", "模拟成功", "provider", "model", "HTTP", "webhook", "UUID"]) {
    assert.doesNotMatch(offerDetail, new RegExp(forbidden), `offer memory tab must not expose technical or placeholder copy: ${forbidden}`);
  }

  assert.doesNotMatch(offerDetail, /AI 扫描|AI 推断失败|AI 扫描失败/, "offer detail must not expose raw AI action copy");
});

test("creation center exposes review confirmation through real APIs", () => {
  const creationCenter = read("frontend/src/app/(dashboard)/content/page.tsx");
  const creationsApi = read("frontend/src/lib/api/creations.ts");

  for (const required of [
    "creationsApi.getReviewList",
    "creationsApi.submitReviewList",
    "发布前确认",
    "待确认内容",
    "合作达人",
    "确认渠道",
    "提交审核",
  ]) {
    assert.match(creationCenter, new RegExp(required), `creation center should expose confirmation workspace: ${required}`);
  }

  for (const endpoint of ["/api/v1/creations/review-list/", "/submit"]) {
    assert.match(creationsApi, new RegExp(endpoint.replace(/\//g, "\\/")), `creation helper should call ${endpoint}`);
  }

  assert.match(creationsApi, /review_batch_id:\s*string/, "review batch creation response should use the real backend id field");
  assert.match(creationCenter, /setSelectedReviewBatchId\(result\.review_batch_id\)/, "creation center should open the created confirmation batch");
  assert.match(creationCenter, /useSearchParams/, "creation center should support opening confirmation by URL query");
  assert.match(creationCenter, /review_batch_id/, "creation center should read confirmation batch ids from URL query");
  assert.match(creationCenter, /toCreationBusinessError/, "creation center should sanitize confirmation errors before rendering");

  for (const forbidden of ["Review List", "review-list", "feishu_approval", "Review batch not found", "No active feishu", "Submit payload"]) {
    assert.doesNotMatch(creationCenter, new RegExp(forbidden), `creation center must not expose review implementation copy: ${forbidden}`);
  }
});

test("dashboard exposes feedback through real API with business-facing copy", () => {
  const layout = read("frontend/src/app/(dashboard)/layout.tsx");
  const feedbackApi = read("frontend/src/lib/api/feedback.ts");

  for (const required of [
    "feedbackApi.status",
    "feedbackApi.submit",
    "意见反馈",
    "反馈类型",
    "反馈内容",
    "发送反馈",
    "备用通道",
  ]) {
    assert.match(layout, new RegExp(required), `dashboard feedback entry should include ${required}`);
  }

  for (const endpoint of ["/api/v1/feedback/status", "/api/v1/feedback"]) {
    assert.match(feedbackApi, new RegExp(endpoint.replace(/\//g, "\\/")), `feedback helper should call ${endpoint}`);
  }

  for (const forbidden of ["FEEDBACK_TO_EMAIL", "mail provider", "fire-and-forget", "Feedback is not configured", "Failed to deliver feedback"]) {
    assert.doesNotMatch(layout, new RegExp(forbidden), `feedback UI must not expose backend setup copy: ${forbidden}`);
  }
});

test("offers creation surface uses business-facing inference copy", () => {
  const offersPage = read("frontend/src/app/(dashboard)/content/offers/page.tsx");
  const offersApi = read("frontend/src/lib/api/offers.ts");
  const openapi = JSON.parse(read("docs/Content/api-contracts/openapi-schema.json"));

  for (const forbidden of ["AI 推断", "真实 AI", "常见 FAQ", "真实接口", "模拟成功", "overflow-y-auto", "shadow-xl"]) {
    assert.doesNotMatch(offersPage, new RegExp(forbidden), `offers page must not expose technical or heavy modal copy: ${forbidden}`);
  }

  assert.match(offersPage, /生成知识建议/, "offers creation modal should label inference as a business knowledge suggestion");
  assert.match(offersPage, /确认智能整理结果后再写入商品与知识库/, "offers creation modal should explain the real create gate in business copy");
  assert.match(offersPage, /toBusinessDisplay/, "offers list should sanitize backend display names without changing ids");
  assert.match(offersPage, /offersApi\.createWithKnowledge/, "offers creation should use the atomic Offer and Knowledge command");
  assert.match(offersPage, /createCommandId/, "offers creation should retain an idempotency identity for safe retry");
  assert.doesNotMatch(offersPage, /knowledgeApi\.batchUpsert/, "offers creation must not split the core write across two requests");
  assert.doesNotMatch(offersPage, /offersApi\.delete\(createdOfferId\)/, "offers creation must not rely on client compensation");
  assert.match(offersApi, /\/api\/v1\/offers\/with-knowledge/, "Offer API helper should expose the atomic command endpoint");
  assert.ok(openapi.paths["/api/v1/offers/with-knowledge"]?.post?.responses?.["201"], "OpenAPI should expose the atomic command");
  assert.deepEqual(
    openapi.components.schemas.OfferWithKnowledgeCreate.required,
    ["command_id", "offer", "knowledge_items"],
    "atomic command should require its identity, Offer, and selected Knowledge",
  );
});

test("offers page follows the mock product library hierarchy", () => {
  const offersPage = read("frontend/src/app/(dashboard)/content/offers/page.tsx");

  assert.match(offersPage, /企业商品库/, "offers page should use the mock product library title");
  assert.match(offersPage, /每个商品是内容生产的核心单元/, "offers page should keep the mock product-library orientation copy");
  assert.match(offersPage, /整体完整度/, "offers page should expose the mock completeness rail");
  assert.match(offersPage, /xl:grid-cols-3/, "offers page should keep the wide three-card desktop product layout");
  assert.doesNotMatch(offersPage, /商品与服务/, "offers page should not fall back to generic menu copy as the page title");
});

test("offer detail overview is an operational dashboard instead of a repeated long summary", () => {
  const offerDetail = read("frontend/src/app/(dashboard)/content/offers/[id]/page.tsx");
  const overview = offerDetail.slice(
    offerDetail.indexOf("function OverviewTab"),
    offerDetail.indexOf("function KnowledgeTab")
  );

  assert.ok(overview.length > 0, "offer detail should keep a dedicated OverviewTab component");
  assert.doesNotMatch(offerDetail, /line-clamp-4/, "offer detail header should keep the description compact enough for the overview to enter mobile first viewport");
  assert.doesNotMatch(overview, /offer\.description/, "overview must not repeat the full offer description rendered in the header");
  assert.doesNotMatch(overview, /商品摘要/, "overview must not use a repeated product-summary card as the main body");
  assert.doesNotMatch(overview, /知识消费/, "overview must not expose a separate long-form consumption-summary block");
  assert.doesNotMatch(overview, /<StatCard label="(?:知识条目|素材数量|创作方向)"/, "overview must not duplicate backend metrics in both a top strip and the working cards");
  assert.doesNotMatch(overview, /xl:grid-cols-4/, "overview must not fall back to four loose metric cards after the completeness panel");
  assert.match(overview, /lg:grid-cols-\[320px_minmax\(0,1fr\)\]/, "overview should use a fixed readiness rail and a wide operational workspace");
  assert.doesNotMatch(overview, /<h2[^>]*>下一步动作<\/h2>/, "overview should fold next actions into the completeness panel instead of a floating action card");

  for (const required of ["知识库完整度", "待完善", "内容准备", "使用记录", "内容选题"]) {
    assert.match(overview, new RegExp(required), `overview should expose a scannable operational section: ${required}`);
  }

  assert.match(overview, /coverage\?\.missing/, "overview should still read real coverage gaps");
  assert.match(overview, /coverage\?\.topic_count/, "overview should read real topic coverage instead of hardcoded mock numbers");
  assert.match(overview, /actionDisplayLabel\(coverage\?\.next_action,\s*coverage\?\.next_action_label\)/, "overview should sanitize backend-provided next action copy before rendering");
  assert.doesNotMatch(overview, /coverage\?\.next_action_label\s*\|\|\s*actionLabel/, "overview must not render raw backend next_action_label before business-label mapping");
  assert.match(overview, /consumption\?\.creations_total/, "overview should still read the real consumption summary");
});

test("reports page uses business-facing organization and empty-state copy", () => {
  const reportsPage = read("frontend/src/app/(dashboard)/content/reports/page.tsx");

  for (const forbidden of ["当前工作空间", "未绑定工作空间", "调整策略", "策略名称", "保存策略", "shadow-xl", "Request failed", "status code"]) {
    assert.doesNotMatch(reportsPage, new RegExp(forbidden), `reports page must not expose workspace implementation copy: ${forbidden}`);
  }

  for (const required of ["筛选与动作", "当前企业", "发布记录", "手工累计表现", "沉淀方向", "沉淀创作方向", "保存并查看商品方向"]) {
    assert.match(reportsPage, new RegExp(required), `reports page should use business-facing copy: ${required}`);
  }

  assert.match(reportsPage, /lg:grid-cols-\[320px_minmax\(0,1fr\)\]/, "reports page should use the shared control-rail plus result-area layout");
  assert.match(reportsPage, /toReportsBusinessError/, "reports page should sanitize backend errors before rendering");
});

test("assistant page uses business-facing conversation copy and sanitized stream errors", () => {
  const assistantPage = read("frontend/src/app/(dashboard)/content/assistant/page.tsx");

  for (const forbidden of [
    "AI 助手",
    "对话线程",
    "线程操作",
    "归档当前线程",
    "删除当前线程",
    "真实助手消息",
    "助手流式回复失败",
    "API Key",
    "鉴权",
  ]) {
    assert.doesNotMatch(assistantPage, new RegExp(forbidden), `assistant page must not expose technical copy: ${forbidden}`);
  }

  for (const required of ["智能问答", "会话列表", "会话整理", "归档当前会话", "删除当前会话"]) {
    assert.match(assistantPage, new RegExp(required), `assistant page should use business-facing copy: ${required}`);
  }

  assert.match(assistantPage, /toUserFacingErrorMessage/, "assistant stream events must use the shared error sanitizer");
  assert.doesNotMatch(assistantPage, /String\(data\.message \?\? "助手流式回复失败"\)/, "assistant must not render raw SSE error messages");
  assert.doesNotMatch(assistantPage, /eventName === "token" \|\| eventName === "thinking"/, "assistant must not render thinking events as chat content");
  assert.match(assistantPage, /item\.role === "user"\) return true/, "assistant should hide internal non-user helper messages regardless of backend role");
});

test("KOL page uses a business-facing partner workspace without technical labels", () => {
  const kolsPage = read("frontend/src/app/(dashboard)/content/kols/page.tsx");

  for (const forbidden of [
    "当前工作空间",
    "工作空间",
    "真实达人数据",
    "平均预估效果",
    "档案未随响应返回",
    "粉丝/均播",
    "label=\"均播\"",
    "价格层级",
    "展示名",
    "ROI",
    "status code",
    "Request failed",
    "shadow-xl",
  ]) {
    assert.doesNotMatch(kolsPage, new RegExp(forbidden), `KOL page must not expose technical or fuzzy copy: ${forbidden}`);
  }

  for (const required of ["筛选与动作", "达人池", "合作名单", "当前企业", "平均播放", "报价区间", "达人名称", "匹配度", "预估回报"]) {
    assert.match(kolsPage, new RegExp(required), `KOL page should use business-facing workspace copy: ${required}`);
  }

  assert.match(kolsPage, /lg:grid-cols-\[320px_minmax\(0,1fr\)\]/, "KOL page should use the shared control-rail plus result-area layout");
  assert.match(kolsPage, /toKolsBusinessError/, "KOL page should sanitize backend errors before rendering");
  assert.match(kolsPage, /mutateProfileOptions/, "KOL profile creation should refresh relation profile options");
  assert.match(kolsPage, /await Promise\.all\(\[mutateProfiles\(\), mutateProfileOptions\(\)\]\)/, "KOL profile save should await both existing list refreshes");
  assert.match(kolsPage, /await mutateRelations\(\)/, "KOL relation save should await the existing relation refresh");
  assert.match(kolsPage, /匹配度（0–1）/, "KOL relation fit score should guide users to the backend 0-1 range");
  assert.match(kolsPage, /data-testid="kol-fit-score-error"/, "KOL relation fit score should render a field-level error");
});

test("brand pages use a business-facing brand workspace without demo or technical labels", () => {
  const brandsPage = read("frontend/src/app/(dashboard)/content/brands/page.tsx");
  const brandDetail = read("frontend/src/app/(dashboard)/content/brands/[id]/page.tsx");

  for (const [name, source] of [
    ["brands page", brandsPage],
    ["brand detail", brandDetail],
  ]) {
    for (const forbidden of [
      "AI 推断",
      "动态品牌视觉预热海报",
      "实时渲染",
      "双色 or 纯色防撞色处理",
      "Logo 联动管理器",
      "艺术品牌排版字体",
      "Request failed",
      "status code",
      "mock",
      "fallback",
      "模拟成功",
    ]) {
      assert.doesNotMatch(source, new RegExp(forbidden), `${name} must not expose demo, technical, or fake-success copy: ${forbidden}`);
    }
  }

  assert.match(brandsPage, /品牌套件中心/, "brands page should use the mock brandkit center title");
  assert.match(brandsPage, /lg:grid-cols-\[320px_minmax\(0,1fr\)\]/, "brands page should use the shared control-rail plus result-area layout");
  assert.match(brandsPage, /品牌概览/, "brands page should expose a compact brand overview");
  assert.match(brandsPage, /商品规范跟随真实商品创建/, "brands page should keep offer-scoped brandkit creation semantics explicit");
  assert.match(brandDetail, /配置统一品牌规范/, "brand detail should use the mock configuration title");
  assert.match(brandDetail, /从资料提取语气/, "brand detail should label voice suggestion as document-based extraction");
  assert.match(brandDetail, /品牌引用预览/, "brand detail should keep the preview business-facing");
  assert.match(brandDetail, /lg:grid-cols-\[320px_minmax\(0,1fr\)\]/, "brand detail should use the shared control-rail plus editor layout");
});

test("brand pages follow the mock brandkit hierarchy without nested card shells", () => {
  const brandsPage = read("frontend/src/app/(dashboard)/content/brands/page.tsx");
  const brandDetail = read("frontend/src/app/(dashboard)/content/brands/[id]/page.tsx");

  assert.match(brandsPage, /品牌套件中心/, "brand list should use the mock brandkit center title");
  assert.match(brandsPage, /公司级品牌规范/, "brand list should keep the mock company-level section");
  assert.match(brandsPage, /产品\/服务级品牌规范/, "brand list should keep the mock offer-level section");
  assert.match(brandsPage, /levelLabel="公司级"/, "brand cards should render a business-facing company-level chip");
  assert.match(brandsPage, /levelLabel="产品服务级"/, "offer brand cards should render a business-facing offer-level chip");
  assert.doesNotMatch(brandsPage, /MERCHANT LEVEL|OFFER LEVEL/, "brand level chips must not expose English implementation labels");
  assert.doesNotMatch(
    brandsPage,
    /<section className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">[\s\S]{0,700}<BrandKitSummary/,
    "brand list must not put repeated brand cards inside another card shell"
  );

  assert.match(brandDetail, /配置统一品牌规范/, "brand detail should use the mock configuration header");
  assert.match(brandDetail, /max-w-\[920px\]/, "brand detail should keep a centered editor canvas like the mock");
});
