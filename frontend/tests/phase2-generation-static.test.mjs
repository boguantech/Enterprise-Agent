import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

test("script and article generation saves real creations then reloads history", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  assert.match(source, /save_creation:\s*true/, "script/article generation must ask the backend to save a Creation");
  assert.match(source, /source_app:\s*sourceApp/, "script/article generation must tag Creation source_app");
  assert.match(source, /creationsApi\.get\(creationId\)/, "done event must re-read the saved Creation by id");
  assert.match(source, /await history\.mutate\(\)/, "history must refresh after generation and follow-up actions");
});

test("topic article and script studios share the compact raw thinking panel", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const panel = read("frontend/src/app/(dashboard)/content/_components/stream-thinking-panel.tsx");
  const topic = source.slice(source.indexOf("export function TopicStudioRealPage"), source.indexOf("function TopicList"));
  const text = source.slice(source.indexOf("function TextStudioRealPage"), source.indexOf("function BatchPredictionList"));
  const batchGenerate = text.slice(text.indexOf("const generateBatch"), text.indexOf("const generate = async"));

  assert.match(source, /StreamThinkingPanel/, "studio pages should reuse one thinking panel component");
  assert.match(panel, /function StreamThinkingPanel/, "thinking panel component should be shared");
  assert.match(panel, /text:\s*string/, "thinking panel should accept one accumulated text string");
  assert.doesNotMatch(panel, /items:\s*string\[\]/, "thinking panel must not accept chunk arrays");
  assert.doesNotMatch(panel, /visibleItems\.slice\([^)]*\)\.map|items\.map/, "thinking panel must not render each chunk as a separate block");
  assert.match(panel, /THINKING_TEXT_LIMIT\s*=\s*1000/, "thinking panel should cap display to the tail 1000 characters");
  assert.match(panel, /max-h-\[calc\(5\*1\.55em\)\]/, "thinking panel should show at most five compact lines");
  assert.match(panel, /scrollbar-width:none/, "thinking panel should hide the inner scrollbar");
  assert.match(panel, /animate-spin/, "thinking panel should use a spinner icon while active without extra status copy");
  assert.match(panel, /whitespace-pre-wrap/, "thinking panel should intentionally render raw thinking text");
  assert.match(source, /open=\{thinkingOpen && generating && !thinkingDone\}/, "thinking panel should expand while generating and collapse after output");
  assert.doesNotMatch(topic, /useState<string\[\]>\(\[\]\)/, "topic thinking should not store chunks as an array");
  assert.doesNotMatch(text, /const \[thinking, setThinking\] = useState<string\[\]>\(\[\]\)/, "article/script thinking should not store chunks as an array");
  assert.match(topic, /const \[thinking, setThinking\] = useState\(""\)/, "topic thinking should be an accumulated string");
  assert.match(text, /const \[thinking, setThinking\] = useState\(""\)/, "article/script thinking should be an accumulated string");
  assert.match(topic, /StreamThinkingPanel/, "topic studio should render the shared thinking panel");
  assert.match(text, /StreamThinkingPanel/, "article/script studio should render the shared thinking panel");
  assert.match(topic, /text=\{thinking\}/, "topic studio should pass one thinking string to the panel");
  assert.match(text, /text=\{thinking\}/, "article/script studio should pass one thinking string to the panel");
  assert.match(topic, /appendThinkingText/, "topic studio should reuse the shared thinking text accumulator");
  assert.match(text, /appendThinkingText/, "article/script studio should reuse the shared thinking text accumulator");
  assert.match(topic, /event === "thinking"/, "topic studio should append raw thinking chunks");
  assert.match(text, /event === "thinking"/, "article/script studio should append raw thinking chunks");
  assert.match(text, /event === "thinking_done"/, "article/script studio should collapse after thinking_done");
  assert.match(text, /event === "token"/, "single article/script generation should keep token-by-token output");
  assert.doesNotMatch(batchGenerate, /event === "token"/, "batch script stream must not fake token-by-token output");
  assert.doesNotMatch(batchGenerate, /appendThinkingText|setThinking\(\(prev\)/, "batch script progress must not be mixed into the thinking panel");
  assert.match(topic, /event === "plan"[\s\S]*setThinking\(""\)/, "topic studio should remove thinking once a plan is produced");
  assert.match(text, /event === "done"[\s\S]*setThinking\(""\)/, "article/script studio should remove thinking once final output is produced");
});

test("generation stream errors are sanitized before reaching studio UI", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const http = read("frontend/src/lib/api/http.ts");

  assert.match(source, /toUserFacingErrorMessage/, "studio stream handlers must import the shared error sanitizer");
  assert.doesNotMatch(source, /String\(record\??\.message \|\|/, "SSE error events must not render raw provider messages");
  for (const forbidden of ["Invalid API Key", "AuthenticationError", "bad_response_status_code"]) {
    assert.doesNotMatch(source, new RegExp(forbidden), `studio UI must not contain provider error copy: ${forbidden}`);
    assert.doesNotMatch(http, new RegExp(forbidden), `shared sanitizer must not contain exact provider error copy: ${forbidden}`);
  }
  assert.match(http, /当前生成服务暂不可用/, "shared sanitizer must collapse provider failures into business Chinese");
});

test("script studio exposes Oransim batch generation and prediction polling", () => {
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const api = read("frontend/src/lib/api/apps.ts");
  const compose = read("docker-compose.yml");

  assert.match(api, /streamScriptWriterBatch/, "apps helper must expose batch script writer stream");
  assert.match(api, /\/api\/v1\/ai\/script-writer\/generate\/stream/, "batch helper must call the existing Content batch endpoint");
  assert.match(page, /appsApi\.streamScriptWriterBatch/, "script studio must use the batch stream helper");
  assert.match(page, /version_count:\s*versionCount/, "batch payload must send version_count");
  assert.match(page, /target_niches:\s*category \? \[category\] : null/, "batch payload must pass confirmed Content niche mapping");
  assert.match(page, /creationsApi\.list\(\{ batch_id:/, "script studio must poll real Creation rows by batch_id");
  assert.match(page, /prediction\?\.roi_p50/, "script studio must read persisted roi_p50");
  assert.match(page, /预估回报/, "script studio should present prediction results in business Chinese");
  assert.match(page, /CreationResponse\.prediction_status|creation\.prediction_status/, "script studio must use CreationResponse.prediction_status as the primary slow-chain state");
  assert.match(page, /getPredictionStatusLabel/, "script studio must translate prediction states into user-facing labels");
  assert.doesNotMatch(page, /ROI P50/, "script studio must not expose technical metric names");
  assert.match(compose, /\n  oransim:/, "content compose must wire an Oransim service");
  assert.match(compose, /context: \.\/vendor\/oransim/, "Oransim must build from the vendored source in this repository, so a clean clone can deploy without a sibling checkout");
  assert.match(compose, /oransim[\s\S]*dockerfile:\s+docker\/Dockerfile/, "Oransim service must use the upstream Dockerfile");
  assert.match(compose, /image: \$\{ORANSIM_IMAGE:-reset-unified-oransim:local\}/, "Oransim must default to an image this repo builds");
  assert.doesNotMatch(compose, /image: \$\{ORANSIM_IMAGE:-content_feat_submit_adapters-oransim/, "Oransim must not default to the retired legacy project's image tag");
});

test("script studio exposes stable slow-chain anchors for browser replay", () => {
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const acceptance = read("frontend/tests/content-reachable-acceptance.spec.ts");

  for (const required of [
    'data-testid="script-version-count-select"',
    'data-testid="script-batch-results"',
    'data-testid="script-batch-creation-row"',
    'data-testid="script-prediction-status"',
    'data-testid="script-prediction-error"',
    'data-creation-id={creation.id}',
    'data-prediction-status={status}',
  ]) {
    assert.match(page, new RegExp(required.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")), `script studio should expose stable replay anchor: ${required}`);
  }

  assert.match(page, /data-testid=\{mode === "script" \? "script-topic-input"/, "script topic input should expose a stable data-testid when in script mode");
  assert.match(page, /data-testid=\{mode === "script" \? "script-generate-button"/, "script generate button should expose a stable data-testid when in script mode");
  assert.doesNotMatch(
    acceptance,
    /getByPlaceholder\([^)]*脚本|locator\("select"\)\.filter\(\{ hasText: "1 版" \}\)|getByRole\("button", \{ name: \/一键批量生成分镜脚本/,
    "script E2E must not depend on placeholder regex, select text filtering, or long button-copy regex"
  );
  assert.match(acceptance, /getByTestId\("script-topic-input"\)/, "script E2E should fill the topic through data-testid");
  assert.match(acceptance, /getByTestId\("script-version-count-select"\)/, "script E2E should select version count through data-testid");
  assert.match(acceptance, /getByTestId\("script-generate-button"\)/, "script E2E should click generation through data-testid");
  assert.match(acceptance, /waitForCreationPredictionTerminal/, "script E2E should verify the saved Creation through a dedicated prediction-status poller");
  assert.ok(acceptance.includes("/api/v1/creations/${creationId}"), "prediction poller should query the saved Creation by id");
  assert.match(acceptance, /prediction_status/, "script E2E should wait on prediction_status");
});

test("script batch stream closes without results as a business failure", () => {
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  assert.match(page, /SCRIPT_BATCH_EMPTY_RESULT_MESSAGE/, "script studio must centralize the empty batch failure copy");
  assert.match(page, /SCRIPT_BATCH_RESULT_TIMEOUT_MS/, "script studio must define a wait ceiling for started batches");
  assert.match(page, /当前脚本生成服务暂不可用，请稍后重试。/, "script studio must show a business-facing failure for empty batch completion");
  assert.match(page, /receivedBatchResult/, "script studio must track whether the batch produced any saved result");
  assert.match(page, /new AbortController\(\)/, "started script batch streams must be abortable");
  assert.match(page, /window\.setTimeout[\s\S]*SCRIPT_BATCH_RESULT_TIMEOUT_MS/, "started script batches must time out when no result is written back");
  assert.match(page, /streamScriptWriterBatch\([\s\S]*abortController\.signal/, "batch stream must receive the abort signal");
  assert.match(page, /page\.items\.length === 0[\s\S]*SCRIPT_BATCH_EMPTY_RESULT_MESSAGE/, "empty Creation polling must become a terminal business failure");
  assert.match(page, /terminalError/, "batch result panel must render the terminal failure instead of a neutral empty state");

  for (const forbidden of ["Invalid API Key", "API Key", "401", "custom/mimo", "model"]) {
    assert.doesNotMatch(page, new RegExp(forbidden, "i"), `script batch failure must not expose technical copy: ${forbidden}`);
  }
});

test("script batch result wait window covers the real slow generation path", () => {
  const page = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const match = page.match(/const SCRIPT_BATCH_RESULT_TIMEOUT_MS = (\d+);/);

  assert.ok(match, "script studio must define an explicit batch result wait window");
  assert.ok(
    Number(match[1]) >= 120000,
    "script batch wait window must exceed the observed 67s real generation path"
  );
});

test("script history surfaces persisted prediction results without technical labels", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const historyList = source.slice(
    source.indexOf("function CreationHistoryList"),
    source.indexOf("function ReferenceAssetsPanel")
  );

  assert.match(historyList, /getPredictionRecord\(creation\)/, "history cards must read persisted Creation prediction data");
  assert.match(historyList, /预估回报/, "history cards must label persisted prediction data in Chinese business copy");
  assert.match(historyList, /prediction\?\.roi_p50/, "history cards must render persisted roi_p50");
  assert.doesNotMatch(historyList, /ROI P50/, "history cards must not expose technical metric names");
});

test("script studio exposes Creation advanced editing through existing creations APIs", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const api = read("frontend/src/lib/api/creations.ts");
  const scriptPage = read("frontend/src/app/(dashboard)/content/_components/script-studio.tsx");

  assert.match(api, /regenerateBrollPlan/, "creations helper must expose B-roll regeneration");
  assert.match(api, /brollSuggestions/, "creations helper must expose B-roll asset suggestions");
  assert.match(api, /constraint:\s*string/, "refine helper payload must match backend constraint field");
  assert.match(api, /new_text\?:\s*string/, "section update helper payload must match backend new_text field");
  assert.doesNotMatch(api, /instruction:\s*string/, "refine helper must not use stale instruction field");
  assert.doesNotMatch(api, /content\?:\s*string;\s*\n\s*text\?:\s*string;/, "section update helper must not use stale content/text fields");

  for (const required of [
    "creationsApi.regenerateBrollPlan",
    "creationsApi.brollSuggestions",
    "broll_plan",
    "B-roll 分镜",
    "重新规划分镜",
    "匹配素材",
    "按要求改写",
    "保存段落",
  ]) {
    assert.match(source, new RegExp(required), `script studio should expose advanced editing surface: ${required}`);
  }

  assert.match(source, /constraint:\s*refineInstruction/, "section refine calls must send backend constraint");
  assert.match(source, /new_text:\s*sectionDrafts/, "manual section save must send backend new_text");
  assert.match(source, /regenerateBrollPlan\(currentCreation\.id,\s*\{\s*constraint:/, "B-roll regeneration must pass the same user constraint");
  assert.match(source, /brollSuggestions\(currentCreation\.id,\s*\{\s*aspect:/, "B-roll suggestions must request real matches for the selected aspect");
  assert.match(scriptPage, /creationsApi\.regenerateBrollPlan/, "script wrapper must keep the B-roll helper visible to static closure tests");
  assert.match(scriptPage, /creationsApi\.brollSuggestions/, "script wrapper must keep the B-roll suggestions helper visible to static closure tests");
});

test("text studios keep backend-backed personalization controls inside the input card before generation", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const studio = source.slice(source.indexOf("function TextStudioRealPage"), source.indexOf("function BatchPredictionList"));
  const markup = studio.slice(studio.indexOf("<StudioShell"));
  const topicInput = markup.indexOf("创意切入选题");
  const parameterMount = markup.indexOf("{textStudioParameterControls}");
  const primaryAction = markup.indexOf("一键生成结构化图文");
  const language = studio.indexOf("语言版本");
  const channel = studio.indexOf("分发渠道");
  const persona = studio.indexOf("设定人设");
  const goal = studio.indexOf("内容目标");
  const structure = studio.indexOf("叙事结构");

  assert.ok(topicInput >= 0, "text studio must expose the topic input");
  assert.ok(parameterMount > topicInput, "personalization controls should mount after the topic input");
  assert.ok(channel > language, "channel control should stay with the personalization row");
  assert.ok(persona > channel, "persona control should stay with the personalization row");
  assert.ok(goal > persona, "goal control should stay with the personalization row");
  assert.ok(structure > goal, "structure control should stay with the personalization row");
  assert.ok(primaryAction > parameterMount, "primary generation action must follow the backend-backed personalization row");
  assert.match(studio, /appsApi\.listScriptPlatforms/, "text studio must read backend platform options");
  assert.match(studio, /appsApi\.listScriptPersonas/, "text studio must read backend persona options");
  assert.match(studio, /appsApi\.listScriptStructures/, "text studio must read backend structure options");
  assert.match(studio, /appsApi\.listScriptGoals/, "text studio must read backend goal options");
});

test("topic and text studios use a two-column workspace, not nested three-column canvases", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const topic = source.slice(source.indexOf("export function TopicStudioRealPage"), source.indexOf("function TopicList"));
  const text = source.slice(source.indexOf("function TextStudioRealPage"), source.indexOf("function BatchPredictionList"));

  assert.doesNotMatch(topic, /xl:grid-cols-\[minmax\(0,0\.92fr\)_minmax\(380px,1\.08fr\)\]/, "topic studio must not add a nested desktop split beside the left context rail");
  assert.doesNotMatch(text, /xl:grid-cols-\[minmax\(0,0\.95fr\)_minmax\(390px,1\.05fr\)\]/, "text studios must not add a nested desktop split beside the left context rail");
  assert.match(topic, /className="space-y-4"/, "topic studio main area should stack input and result in the right workspace");
  assert.match(text, /className="space-y-4"/, "text studio main area should stack input and result in the right workspace");
});

test("topic suggestion uses dynamic context and feeds the generated instruction", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const topic = source.slice(source.indexOf("export function TopicStudioRealPage"), source.indexOf("function TopicList"));

  assert.match(topic, /topicInstructionPlaceholder = useMemo/, "topic placeholder should be derived from current context");
  assert.match(topic, /channelLabel/, "topic placeholder should include the selected distribution channel");
  assert.match(topic, /externalText\.trim\(\)|externalUrl\.trim\(\)/, "topic placeholder should react to supplemental background state");
  assert.match(topic, /appsApi\.suggestScriptTopic\(\{[\s\S]*channel:\s*channel \|\| null/, "suggest-topic should send selected channel to the backend");
  assert.match(topic, /external_context_text:\s*externalText\.trim\(\) \|\| null/, "suggest-topic should send supplemental background text");
  assert.match(topic, /external_context_url:\s*externalUrl\.trim\(\) \|\| null/, "suggest-topic should send supplemental background URL");
  assert.match(topic, /setInstruction\(result\.topic\)/, "suggest-topic response should fill the instruction textarea");
  assert.match(topic, /instruction:\s*instruction \|\| null/, "topic stream generation should use the textarea instruction");
  assert.doesNotMatch(topic, /是一套面向|提炼三个可发布角度|的3个你不知道的用法/, "topic UI must not ship hardcoded recommendation examples");
});

test("publish page aligns creation panels and wraps job rows on narrow screens", () => {
  const page = read("frontend/src/app/(dashboard)/content/publish/page.tsx");
  const jobRow = page.slice(page.indexOf("function JobRow"), page.indexOf("export default function ContentPublishPage"));

  assert.match(page, /md:grid-cols-\[minmax\(0,1fr\)_10rem_10rem\]/, "publish filters should retain a responsive bounded grid");
  assert.doesNotMatch(jobRow, /lg:grid-cols-\[minmax\(0,1\.4fr\)_auto_auto_auto_auto\]/, "job row should not use cramped fixed auto columns");
  assert.match(page, /min-w-0 flex-1/, "job content should shrink without overflowing");
  assert.match(page, /flex-wrap/, "job status and action groups should wrap on narrow screens");
});

test("image studio exposes both brief and poster image-job paths with template loading", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  assert.match(source, /imageGenerationApi\.templates/, "image studio must read /api/v1/image-templates");
  assert.match(source, /imageGenerationApi\.createBrief/, "image studio must submit brief mode to /api/v1/image-jobs/brief");
  assert.match(source, /imageGenerationApi\.createPoster/, "image studio must submit poster mode to /api/v1/image-jobs");
  assert.match(source, /template_id/, "poster mode must pass a real template_id");
  assert.match(source, /imageGenerationApi\.list/, "image studio must reload real image-job history");
});

test("image studio reloads lineage when selecting history and exposes full image actions", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const assetsApi = read("frontend/src/lib/api/assets.ts");

  assert.match(source, /selectImageJob/, "image studio should route all history and version selection through a loader");
  assert.match(source, /imageGenerationApi\.lineage\(job\.id\)/, "selecting a job must read its real version chain");
  for (const copy of ["智能推荐参考图", "参考图库", "本地参考图", "模板海报", "精修下一版", "版本链", "删除图片"]) {
    assert.match(source, new RegExp(copy), `image studio should expose action copy: ${copy}`);
  }
  assert.match(source, /imageGenerationApi\.suggestReferences/, "image studio must request real AI reference suggestions");
  assert.match(source, /imageGenerationApi\.uploadReference/, "image studio must upload temporary local references through the real endpoint");
  assert.match(source, /assetsApi\.upload/, "image studio must save local references to the real asset library");
  assert.match(source, /assetsApi\.highlights/, "image studio must read real asset highlight slices for visual cues");
  assert.match(source, /assetsApi\.checkDuplicate/, "image studio must check duplicates before saving references to the asset library");
  assert.match(assetsApi, /\/api\/v1\/assets\/highlights/, "assets helper must expose highlights");
  assert.match(assetsApi, /\/api\/v1\/assets\/check-duplicate/, "assets helper must expose duplicate checks");
  assert.ok(assetsApi.includes("/api/v1/assets/${assetId}/slices"), "assets helper must expose asset slices");
});

test("image studio keeps the primary generation action in the first viewport flow", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const page = source.slice(source.indexOf("export function ImageStudioRealPage"), source.indexOf("function Pager"));
  const markup = page.slice(page.indexOf("<StudioShell"));
  const targetMarker = page.indexOf("IMAGE_STUDIO_FIRST_VIEWPORT_TARGET");
  const aspectSection = markup.indexOf("图片画面宽高比例");
  const primaryAction = markup.indexOf("一键绘制高保真原创配图");
  const inspirationPanel = markup.indexOf("知识灵感");
  const referencePanel = markup.indexOf("<ReferenceAssetsPanel");
  const extraDrawer = markup.indexOf("补充参考");

  assert.ok(targetMarker >= 0, "image studio must keep an explicit first viewport layout target marker");
  assert.ok(aspectSection >= 0, "image studio must expose aspect ratio before generation");
  assert.ok(inspirationPanel >= 0, "image studio must keep inspiration chips as a secondary panel");
  assert.ok(referencePanel >= 0, "image studio must keep reference gallery as a secondary panel");
  assert.ok(primaryAction > aspectSection, "primary image action should follow aspect selection");
  assert.ok(primaryAction < inspirationPanel, "primary image action must appear before secondary inspiration chips");
  assert.ok(primaryAction < referencePanel, "primary image action must appear before the secondary reference gallery");
  assert.ok(primaryAction < extraDrawer, "primary image action must appear before optional supplemental reference drawer");
  assert.equal(markup.indexOf("高级设置"), -1, "platform-controlled read-only settings must stay out of the image studio");
});

test("image studio placeholders avoid hardcoded example copy and derive the brief from context", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");
  const page = source.slice(source.indexOf("export function ImageStudioRealPage"), source.indexOf("function Pager"));

  assert.doesNotMatch(page, /placeholder=(?:"[^"]*(?:例如|如：|无机石|地铺|防刮|商场)[^"]*"|\{[^}]*"[^"]*(?:例如|如：|无机石|地铺|防刮|商场)[^"]*"[^}]*\})/, "image studio must not ship hardcoded example placeholders");
  assert.match(page, /const imageBriefPlaceholder = useMemo/, "image studio should derive brief placeholder from current offer or strategy context");
  assert.match(page, /aria-label="图片描述"[\s\S]*placeholder=\{imageBriefPlaceholder\}/, "image description textarea must use the derived placeholder");
});

test("studio text inputs avoid hardcoded happy-path example placeholders", () => {
  const source = read("frontend/src/app/(dashboard)/content/_components/studio-real-pages.tsx");

  assert.doesNotMatch(
    source,
    /placeholder=(?:"[^"]*(?:例如|如：|大型商场|防刮|测试实录|无机石|地铺)[^"]*"|\{[^}]*"[^"]*(?:例如|如：|大型商场|防刮|测试实录|无机石|地铺)[^"]*"[^}]*\})/,
    "studio input placeholders must not contain hardcoded happy-path examples"
  );
});

test("content product and brand pages do not ship literal example placeholders", () => {
  const files = [
    "frontend/src/app/(dashboard)/content/offers/page.tsx",
    "frontend/src/app/(dashboard)/content/offers/[id]/page.tsx",
    "frontend/src/app/(dashboard)/content/brands/page.tsx",
    "frontend/src/app/(dashboard)/content/brands/[id]/page.tsx",
  ];

  const literalPlaceholderPattern = /placeholder=(?:"([^"]*)"|\{["'`]([^"'`]+)["'`]\})/g;
  const examplePattern = /(?:^|\s)(?:例如|如：|https?:\/\/|\.\.\.)/;

  for (const file of files) {
    const source = read(file);
    for (const match of source.matchAll(literalPlaceholderPattern)) {
      const placeholder = match[1] ?? match[2] ?? "";
      assert.doesNotMatch(
        placeholder,
        examplePattern,
        `${file} must use task-oriented or dynamic placeholder copy instead of literal examples: ${placeholder}`
      );
    }
  }
});

test("video generation is explicitly excluded from the current completion scope", () => {
  const source = read("frontend/src/app/(dashboard)/content/videos/page.tsx");
  const layout = read("frontend/src/app/(dashboard)/layout.tsx");
  const coverage = read("docs/Content/08-功能清单与覆盖核对.md");
  const acceptance = read("docs/playbook/browser-click-acceptance.md");

  assert.match(source, /视频生成已排除/, "video page must render an exclusion notice");
  assert.match(source, /本期不开放视频链路/, "video page must state the business scope constraint");
  assert.doesNotMatch(source, /videosApi\.generateForCreation/, "excluded video page must not expose generation calls");
  assert.doesNotMatch(layout, /href:\s*"\/content\/videos"/, "sidebar must hide the video entry");
  assert.match(coverage, /视频[\s\S]*排除项/, "coverage matrix must mark video as excluded");
  assert.match(acceptance, /视频[\s\S]*排除项/, "acceptance playbook must mark video as excluded");
});

test("publish distribution uses a real content publish page", () => {
  const page = read("frontend/src/app/(dashboard)/content/publish/page.tsx");
  const api = read("frontend/src/lib/api/publish.ts");
  const coverage = read("docs/Content/08-功能清单与覆盖核对.md");
  const acceptance = read("docs/playbook/browser-click-acceptance.md");

  assert.match(page, /publishApi\.listPlatformAccounts/, "publish page must read real platform accounts");
  assert.match(page, /publishApi\.getExecutorCapabilities/, "publish page must read real executor capabilities");
  assert.doesNotMatch(page, /publishApi\.(?:listChannels|createChannel)/, "channel maintenance must remain in settings rather than the publish center");
  for (const action of ["submitExecutorJob", "confirmJobSent", "updateJobMetrics"]) {
    assert.match(page, new RegExp(`publishApi\\.${action}`), `publish page must expose real job action: ${action}`);
  }
  assert.doesNotMatch(page, /publishApi\.(?:confirmExecutorDraft|restartExecutorPoll|syncExecutorMetrics)/, "superseded automatic recovery actions must stay out of the product page");
  for (const forbidden of ["Telegram", "Discord", "机器人", "webhook"]) {
    assert.doesNotMatch(page, new RegExp(forbidden, "i"), `publish page must not expose technical or adapter copy: ${forbidden}`);
  }
  assert.match(page, /function summarize\(/, "publish page must shorten long Creation titles before rendering");
  assert.match(page, /payload_snapshot/, "publish job rows must fall back to the real task snapshot when Creation titles are not in the current page");
  assert.match(page, /replace\(\/\\bAI\\b\/g, "智能"\)/, "publish page must localize AI wording in displayed Creation titles");
  assert.match(page, /lg:grid-cols-4/, "publish page should keep its operational summary responsive on wide screens");
  assert.match(api, /updateJobMetrics/, "publish helper must expose metrics回传");
  assert.match(api, /\/api\/v1\/publishing-jobs\/\$\{id\}\/metrics/, "publish helper must call the current PATCH metrics endpoint");
  assert.doesNotMatch(api, /\/api\/v1\/publish\/jobs\/\$\{id\}\/metrics/, "publish helper must not call the deprecated PUT metrics endpoint");
  assert.match(page, /openMetricsDialog/, "publish page should expose a metrics回传 dialog from job rows");
  assert.match(page, /publishApi\.updateJobMetrics/, "publish page must save metrics through publishApi");
  assert.match(page, /手工累计表现/, "publish page should retain the catalog-driven manual metrics path");
  for (const copy of ["确认已发送", "平台未提供", "成本（元）", "成交金额", "成交数", "累计截止时间", "保存累计表现"]) {
    assert.match(page, new RegExp(copy), `publish page should include business-facing metrics copy: ${copy}`);
  }
  assert.doesNotMatch(page, /mock|模拟成功/i, "publish page must not contain mock success copy");
  assert.match(coverage, /内部编排[\s\S]*已完成/, "coverage doc must mark internal publish orchestration as complete");
  assert.match(coverage, /公域自动直发[\s\S]*未完成|公域平台自动直发[\s\S]*尚未接入/, "coverage doc must not overstate public-platform auto publishing");
  assert.match(acceptance, /内部编排[\s\S]*已完成/, "acceptance playbook must record internal publish orchestration as complete");
  assert.match(acceptance, /公域自动直发[\s\S]*未完成|公域平台自动直发[\s\S]*尚未接入/, "acceptance playbook must record that public-platform auto publishing is not complete");
  for (const forbidden of ["公域自动直发已完成", "自动回传已完成", "小红书直发已完成", "视频号已完成"]) {
    assert.doesNotMatch(`${coverage}\n${acceptance}`, new RegExp(forbidden), `docs must not claim ${forbidden}`);
  }
});
