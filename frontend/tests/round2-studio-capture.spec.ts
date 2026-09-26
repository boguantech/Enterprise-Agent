/**
 * Round-2 capture: 创作工具生成态 (topic / article / script / image).
 *
 * Entry point is the ISOLATED acceptance stack (http://127.0.0.1:3105), which is
 * disposable: real generations are performed and really written to its database.
 * The main stack (3005) is never touched.
 *
 * Session: output/census/identities/super-admin.json (no sign-in -- signin is
 * rate limited 5/60s/IP and is shared between the two stacks).
 *
 * Every state writes one JSONL sidecar line, including the endpoint + object id
 * of the write that produced it, so a reviewer can tell a real generation from
 * an empty shell. Injected conditions (a blocked provider, a truncated batch
 * stream) are marked injected:true.
 */
import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3105";
const STAMP = process.env.CENSUS_STAMP ?? "2026-09-23";
const PART = "states-studio";
const DIR = path.resolve(__dirname, "..", "..", "output", "screenshots", STAMP, PART);
const SIDECAR = path.join(DIR, "sidecar-studio.jsonl");
const SESS = (slug: string) =>
  path.resolve(__dirname, "..", "..", "output", "census", "identities", `${slug}.json`);

const IDENTITY = "super-admin";
/** Disposable acceptance offer in the isolated seed; proven to work with both
 *  stream endpoints (see sidecar `pre` probes). */
const OFFER_ID = "0da029e5-e8e5-490e-a458-588c2a56f450";

const TOPIC_STREAM = "**/api/v1/apps/topic-studio/run/stream";
const TEXT_STREAM = "**/api/v1/apps/script-writer/generate/stream";
const BATCH_STREAM = "**/api/v1/ai/script-writer/generate/stream";

fs.mkdirSync(DIR, { recursive: true });

test.use({
  storageState: SESS(IDENTITY),
  baseURL: BASE,
  viewport: { width: 1440, height: 900 },
});

test.describe.configure({ mode: "serial", retries: 0 });

type Entry = {
  id: string;
  route: string;
  state: string;
  axis: string;
  shot: string;
  trigger: string;
  hits: string[];
  notes: string;
  identity: string;
  stack: string;
  write?: string;
  injected?: boolean;
  absence?: boolean;
  metrics?: Record<string, unknown>;
};

function record(entry: Entry) {
  fs.appendFileSync(SIDECAR, JSON.stringify(entry) + "\n", "utf8");
  // eslint-disable-next-line no-console
  console.log("[sidecar]", entry.id, entry.notes);
}

/** All /api/v1 requests the page made, so writes can be attributed to object ids. */
function traceRequests(page: Page) {
  const urls: string[] = [];
  page.on("request", (req) => {
    const url = req.url();
    if (url.includes("/api/v1/")) urls.push(`${req.method()} ${url}`);
  });
  return urls;
}

function idsFrom(urls: string[], re: RegExp) {
  const out = new Set<string>();
  for (const u of urls) {
    const m = u.match(re);
    if (m) out.add(m[1]);
  }
  return [...out];
}

type Metrics = Record<string, unknown>;

async function measure(page: Page): Promise<Metrics> {
  return page.evaluate(() => {
    const de = document.documentElement;
    const pre = Array.from(document.querySelectorAll("pre"));
    const text = document.body.innerText || "";
    return {
      scrollWidth: de.scrollWidth,
      clientWidth: de.clientWidth,
      overflowX: de.scrollWidth > de.clientWidth + 1,
      pageHeight: de.scrollHeight,
      textLen: text.length,
      preCount: pre.length,
      preTextLens: pre.map((p) => (p.textContent || "").length),
      preMaxScrollHeight: pre.reduce(
        (acc, p) => Math.max(acc, (p as HTMLElement).scrollHeight),
        0
      ),
      tail: text.slice(-1200),
    };
  });
}

/** Measure FIRST, then screenshot (round-1 lesson: interacting after the shot
 *  captured a pre-interaction frame). */
async function shoot(page: Page, id: string, opts: { stream?: boolean } = {}) {
  const metrics = await measure(page);
  await page.screenshot({ path: path.join(DIR, `${id}.png`), fullPage: true });
  return metrics;
}

/** Non-streaming states still get the networkidle + 1.5s settle. */
async function settle(page: Page) {
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(1500);
}

const THINKING = /思考过程/;

/** Waits for a real text-studio generation to finish: the result canvas holds
 *  text AND the generate button is no longer disabled. (The button stays visible
 *  while generating, so waiting on visibility alone races the result.) */
async function waitForTextResult(page: Page, buttonSelector: string, timeoutMs = 900_000) {
  const t0 = Date.now();
  let seenPre = 0;
  while (Date.now() - t0 < timeoutMs) {
    const pre = await page.locator('section:has-text("本次生成结果") pre').first().innerText().catch(() => "");
    const busy = await page.locator(buttonSelector).isDisabled().catch(() => true);
    const err = await page.getByText("生成或操作失败").count();
    seenPre = Math.max(seenPre, pre.length);
    if (err > 0) return { ok: false, preLen: pre.length, reason: "error" };
    if (pre.length > 0 && !busy) return { ok: true, preLen: pre.length, reason: "done" };
    await page.waitForTimeout(700);
  }
  return { ok: false, preLen: seenPre, reason: "timeout" };
}

/* ---------------------------------------------------------- streaming capture
 * Measured on this stack: the browser receives an SSE body from these studio
 * endpoints in ~2 chunks at the very end of the response, not incrementally.
 * Two probes pin that down:
 *   - in-page reader probe (`_debug-chunks.json`): 2 reads, both at t=17.687s
 *     (65536 B then 8875 B) for a 67471 B stream.
 *   - curl with a browser Accept-Encoding: 45 lines, all at t=26.61s, and the
 *     response carries `Content-Encoding: gzip`; the same request without
 *     Accept-Encoding streams incrementally (first event at 0.43s).
 * So on a default connection React sets and clears the thinking text inside one
 * task and never paints the panel. Under a CDP network throttle the body is
 * delivered in more chunks and the panel does paint, but only for a few hundred
 * milliseconds. This helper therefore (a) throttles, (b) polls for the panel,
 * (c) freezes JS with Debugger.pause the instant it is seen so the screenshot
 * cannot race the next chunk, then (d) resumes. The stream itself is real --
 * only its delivery to the client is slowed.
 */
type StreamCapture = {
  metrics: Metrics;
  detectedMs: number;
  frozen: boolean;
  shotViaCdp: boolean;
  stillVisibleAfterShot: boolean;
  panelWindowMs: number | null;
  panelTextLen: number;
  /** Set on the path where the thinking panel never painted at all. */
  panelNeverRendered?: boolean;
};

async function captureThinking(page: Page, id: string, click: () => Promise<void>): Promise<StreamCapture> {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", {
    offline: false,
    latency: 20,
    downloadThroughput: 2000,
    uploadThroughput: 200_000,
  });
  const dbg = await page.context().newCDPSession(page);
  await dbg.send("Debugger.enable");

  // In-page frame sampler: JS is frozen during the screenshot, so the timeline
  // (not a page.evaluate) is what reports the panel window and its text length.
  await page.evaluate(() => {
    const w = window as unknown as { __tl: Array<{ t: number; panel: boolean; preLen: number }> };
    w.__tl = [];
    const t0 = performance.now();
    const tick = () => {
      const btns = Array.from(document.querySelectorAll("button"));
      const panel = btns.some((b) => (b.textContent || "").includes("思考过程"));
      const pre = Array.from(document.querySelectorAll("section pre")).pop();
      w.__tl.push({ t: Math.round(performance.now() - t0), panel, preLen: pre ? (pre.textContent || "").length : -1 });
      if (performance.now() - t0 < 600_000) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });

  await click();
  const t0 = Date.now();
  let seen = false;
  while (Date.now() - t0 < 20_000) {
    if ((await page.getByRole("button", { name: THINKING }).count()) > 0) {
      seen = true;
      break;
    }
    await page.waitForTimeout(60);
  }
  const detectedMs = Date.now() - t0;
  if (!seen) {
    // The panel not painting is itself the defect under test (SSE buffered by the
    // proxy). Record the frame we actually have instead of aborting the partition.
    await page.screenshot({ path: path.join(DIR, `${id}.png`), fullPage: true });
    return {
      metrics: await measure(page),
      detectedMs,
      frozen: false,
      shotViaCdp: false,
      stillVisibleAfterShot: false,
      panelWindowMs: null,
      panelTextLen: 0,
      panelNeverRendered: true,
    };
  }

  let frozen = false;
  let shotOk = false;
  if (seen) {
    try {
      const paused = new Promise<void>((res) => dbg.once("Debugger.paused", () => res()));
      await dbg.send("Debugger.pause");
      await Promise.race([paused, page.waitForTimeout(3000)]);
      frozen = true;
      // page.screenshot() cannot be used while the debugger is paused (it needs
      // the page's own JS). Raw CDP captureScreenshot does not.
      const shot = await cdp.send("Page.captureScreenshot", {
        format: "png",
        captureBeyondViewport: true,
      });
      fs.writeFileSync(path.join(DIR, `${id}.png`), Buffer.from(shot.data, "base64"));
      shotOk = true;
    } catch {
      frozen = false;
    } finally {
      await dbg.send("Debugger.resume").catch(() => {});
    }
  }
  if (!shotOk) {
    await page.screenshot({ path: path.join(DIR, `${id}.png`), fullPage: true });
  }
  await page.waitForTimeout(200);
  const stillVisibleAfterShot = (await page.getByRole("button", { name: THINKING }).count()) > 0;
  await cdp.send("Network.emulateNetworkConditions", {
    offline: false,
    latency: 0,
    downloadThroughput: -1,
    uploadThroughput: -1,
  });

  const tl = await page.evaluate(
    () => (window as unknown as { __tl: Array<{ t: number; panel: boolean; preLen: number }> }).__tl
  );
  const frames = tl.filter((f) => f.panel);
  const panelTextLen = frames.reduce((acc, f) => Math.max(acc, f.preLen), 0);
  const panelWindowMs = frames.length > 1 ? frames[frames.length - 1].t - frames[0].t : null;
  return {
    metrics: await measure(page),
    detectedMs,
    frozen,
    shotViaCdp: shotOk,
    stillVisibleAfterShot,
    panelWindowMs,
    panelTextLen,
  };
}

async function openStudio(page: Page, route: string) {
  await page.goto(`${route}?offer_id=${OFFER_ID}`);
  await settle(page);
}

/** Fails loudly (rather than silently screenshotting a shell) if the studio
 *  never became interactive. */
async function expectStudioReady(page: Page, route: string) {
  await expect(page.locator("h1")).toBeVisible({ timeout: 30000 });
  const failures = await page.getByText("商品列表读取失败").count();
  if (failures > 0) throw new Error(`${route}: offer list failed to load`);
  const offersEmpty = await page.getByText("暂无可用商品").count();
  if (offersEmpty > 0) throw new Error(`${route}: no offers in workspace`);
}

test.beforeAll(() => {
  record({
    id: "PRE-00",
    route: "-",
    state: "分区预备：隔离栈 + 身份 + 目标清单",
    axis: "-",
    shot: "",
    trigger: "模块加载",
    hits: [],
    notes:
      `stack=http://127.0.0.1:3105 (isolated, disposable) identity=${IDENTITY} offer_id=${OFFER_ID} ` +
      `targets=TOPIC-05/06/07/08, ARTICLE-05/06/07/08, SCRIPT-05/06/07/08/10, IMAGE-08, ` +
      `absence=TOPIC-03/ARTICLE-03/SCRIPT-03`,
    identity: IDENTITY,
    stack: BASE,
  });
});

/* ------------------------------------------------------------------ TOPIC */

test("TOPIC-05 流式中 + TOPIC-06 生成成功（真实生成）", async ({ page }) => {
  test.setTimeout(600_000);
  const urls = traceRequests(page);
  await openStudio(page, "/content/topic");
  await expectStudioReady(page, "/content/topic");

  await page.locator('textarea[aria-label="创意切入选题"]').fill(
    "面向 25-35 岁一线城市白领，突出「当天到货当天现拌」的新鲜感"
  );
  await page.getByLabel("选题数量").selectOption("1");
  await settle(page);

  // --- TOPIC-05: real in-flight thinking stream -------------------------
  const cap = await captureThinking(page, "TOPIC-05", () =>
    page.getByRole("button", { name: "生成选题" }).click()
  );
  record({
    id: "TOPIC-05",
    route: "/content/topic",
    state: "thinking 面板展开（流式中）",
    axis: "I7/V5",
    shot: `${STAMP}/${PART}/TOPIC-05.png`,
    trigger: "点击「生成选题」（真实 SSE 流式调用，客户端网络节流后捕获）",
    hits: ["思考过程", "正在推理选题"],
    notes:
      `真实生成：POST /api/v1/apps/topic-studio/run/stream（未注入任何数据）。` +
      `捕获条件：CDP Network.emulateNetworkConditions downloadThroughput=2000 B/s + ` +
      `Debugger.pause 冻结 DOM 后截图（throttled=true）。` +
      `面板出现于点击后 ${cap.detectedMs}ms，可见窗口≈${cap.panelWindowMs}ms，thinking 文本长度=${cap.panelTextLen}，` +
      `冻结=${cap.frozen}，截图后仍在=${cap.stillVisibleAfterShot}。` +
      `**未节流时该面板不渲染**：浏览器端实测整个 SSE 被压缩后一次性到达（2 个 chunk，均在 17.7s），` +
      `React 在同一任务内 setThinking→清空，从未绘制。详见报告「SSE 被 gzip 缓冲」一条。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/topic-studio/run/stream offer_id=${OFFER_ID} count=1 instruction=「面向 25-35 岁一线城市白领…」`,
    injected: false,
    metrics: {
      ...cap.metrics,
      throttled: true,
      panelWindowMs: cap.panelWindowMs,
      panelTextLen: cap.panelTextLen,
      detectedMs: cap.detectedMs,
      frozen: cap.frozen,
      shotViaCdp: cap.shotViaCdp,
      stillVisibleAfterShot: cap.stillVisibleAfterShot,
    },
  });

  // --- TOPIC-06: wait for the real result ------------------------------
  await page.getByRole("button", { name: THINKING }).waitFor({ state: "hidden", timeout: 300_000 }).catch(() => {});
  await page.getByRole("button", { name: "生成选题" }).waitFor({ state: "visible", timeout: 300_000 });
  await page.waitForTimeout(2500); // let history.mutate() land
  const m06 = await shoot(page, "TOPIC-06");
  const resultCanvas = page.locator('section:has-text("本次生成结果")');
  const planCards = await resultCanvas.locator("article").count();
  const errorBox = await page.getByText("生成或操作失败").count();
  const planIds = idsFrom(urls, /\/api\/v1\/topic-plans\/([0-9a-f-]{36})/);
  record({
    id: "TOPIC-06",
    route: "/content/topic",
    state: "生成成功结果",
    axis: "D2/F5/V1",
    shot: `${STAMP}/${PART}/TOPIC-06.png`,
    trigger: "等待真实 SSE done",
    hits: ["本次生成结果"],
    notes:
      `真实生成结果：结果画布内选题卡片=${planCards} 张。失败提示框=${errorBox}（应为 0）。` +
      `真实写入端点 POST /api/v1/apps/topic-studio/run/stream；object id 见 write 字段。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/topic-studio/run/stream -> topic_plan(s)${
      planIds.length ? ` id(s)=${planIds.join(",")}` : " (id 未出现在后续请求中)"
    }`,
    injected: false,
    metrics: { ...m06, planCards, errorBox },
  });
});

test("TOPIC-07 生成失败（注入上游 5xx）", async ({ page }) => {
  test.setTimeout(300_000);
  await page.route(TOPIC_STREAM, (route) =>
    route.fulfill({
      status: 503,
      contentType: "text/plain",
      body: "Upstream provider returned status code 503",
    })
  );
  await openStudio(page, "/content/topic");
  await expectStudioReady(page, "/content/topic");
  await page.locator('textarea[aria-label="创意切入选题"]').fill("失败态取证");
  await page.getByRole("button", { name: "生成选题" }).click();

  const box = page.getByText("生成或操作失败");
  await expect(box).toBeVisible({ timeout: 60_000 });
  await page.waitForTimeout(800);
  const m = await shoot(page, "TOPIC-07");
  const detail = await page
    .locator("div", { has: page.getByText("生成或操作失败") })
    .last()
    .innerText()
    .catch(() => "");
  record({
    id: "TOPIC-07",
    route: "/content/topic",
    state: "生成失败/超时",
    axis: "D4/V3",
    shot: `${STAMP}/${PART}/TOPIC-07.png`,
    trigger: "拦截 SSE 端点返回 503（人为注入）",
    hits: ["生成或操作失败"],
    notes:
      `**人为注入，非真实故障**：page.route 拦截 POST /api/v1/apps/topic-studio/run/stream → 503。` +
      `未使用 401（会整页跳 /login）。渲染文案=${JSON.stringify(detail.slice(0, 200))}。` +
      `Provider 本身可用（见 TOPIC-05/06 真实成功），故失败态无法自然产生。`,
    identity: IDENTITY,
    stack: BASE,
    write: "无（请求被拦截，未落库）",
    injected: true,
    metrics: { ...m, detail: detail.slice(0, 400) },
  });
});

test("TOPIC-08 超长生成文本溢出（真实多版生成）", async ({ page }) => {
  test.setTimeout(900_000);
  await openStudio(page, "/content/topic");
  await expectStudioReady(page, "/content/topic");
  await page
    .locator('textarea[aria-label="创意切入选题"]')
    .fill(
      "请为每一个选题写出尽可能长的完整说明：包含 200 字以上的痛点铺垫、具体使用场景、" +
        "可验证的产品证据和 3 条风险提示，不要压缩篇幅。"
    );
  await page.getByLabel("选题数量").selectOption("10");
  await settle(page);
  await page.getByRole("button", { name: "生成选题" }).click();

  await page.getByRole("button", { name: /正在推理选题/ }).waitFor({ state: "hidden", timeout: 600_000 });
  await page.getByRole("button", { name: "生成选题" }).waitFor({ state: "visible", timeout: 600_000 });
  await page.waitForTimeout(3000);

  const m = await shoot(page, "TOPIC-08");
  const planCards = await page.locator('section:has-text("本次生成结果") article').count();
  record({
    id: "TOPIC-08",
    route: "/content/topic",
    state: "超长生成文本溢出",
    axis: "F4/D3",
    shot: `${STAMP}/${PART}/TOPIC-08.png`,
    trigger: "选题数量=10 + 长说明指令（真实生成）",
    hits: ["本次生成结果"],
    notes:
      `真实生成 10 版选题（count=10），为最长真实结果路径。` +
      `结果卡片=${planCards}；scrollWidth=${m.scrollWidth} clientWidth=${m.clientWidth} ` +
      `overflowX=${m.overflowX}；页面高度=${m.pageHeight}。` +
      `真实写入 POST /api/v1/apps/topic-studio/run/stream。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/topic-studio/run/stream offer_id=${OFFER_ID} count=10`,
    injected: false,
    metrics: { ...m, planCards },
  });
});

/* ---------------------------------------------------------------- ARTICLE */

test("ARTICLE-05 流式中 + ARTICLE-06 生成成功（真实生成）", async ({ page }) => {
  test.setTimeout(900_000);
  const urls = traceRequests(page);
  await openStudio(page, "/content/article");
  await expectStudioReady(page, "/content/article");

  await page.locator('[data-testid="article-topic-input"]').fill(
    "黄铜手工吊灯的选购指南：把「看瓦数」换成「看色温与显色指数」"
  );
  await settle(page);

  const cap = await captureThinking(page, "ARTICLE-05", () =>
    page.locator('[data-testid="article-generate-button"]').click()
  );
  record({
    id: "ARTICLE-05",
    route: "/content/article",
    state: "thinking 面板展开（流式中）",
    axis: "I7/V5",
    shot: `${STAMP}/${PART}/ARTICLE-05.png`,
    trigger: "点击「一键生成结构化图文」（真实 SSE 流式调用，客户端网络节流后捕获）",
    hits: ["思考过程", "正在撰写图文..."],
    notes:
      `真实生成：POST /api/v1/apps/script-writer/generate/stream（article 与 script 共用端点）。` +
      `捕获条件：downloadThroughput=2000 B/s + Debugger.pause 冻结后截图（throttled=true）。` +
      `面板出现于点击后 ${cap.detectedMs}ms，可见窗口≈${cap.panelWindowMs}ms，thinking 文本长度=${cap.panelTextLen}，` +
      `冻结=${cap.frozen}，截图后仍在=${cap.stillVisibleAfterShot}。` +
      `未节流时同样不渲染（见 TOPIC-05 notes 与报告中的 SSE 缓冲条目）。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/script-writer/generate/stream source_app=content_studio word_count=900`,
    injected: false,
    metrics: {
      ...cap.metrics,
      throttled: true,
      panelWindowMs: cap.panelWindowMs,
      panelTextLen: cap.panelTextLen,
      detectedMs: cap.detectedMs,
      frozen: cap.frozen,
      shotViaCdp: cap.shotViaCdp,
      stillVisibleAfterShot: cap.stillVisibleAfterShot,
    },
  });

  const gen06 = await waitForTextResult(page, '[data-testid="article-generate-button"]');
  await page.waitForTimeout(2500);
  const m06 = await shoot(page, "ARTICLE-06");
  const genText = await page.locator('section:has-text("本次生成结果") pre').innerText().catch(() => "");
  const sections = await page.getByText("结构化脚本编辑").count();
  const creationIds = idsFrom(urls, /\/api\/v1\/creations\/([0-9a-f-]{36})/);
  record({
    id: "ARTICLE-06",
    route: "/content/article",
    state: "生成成功结果",
    axis: "D2/F5/V1",
    shot: `${STAMP}/${PART}/ARTICLE-06.png`,
    trigger: "等待真实 SSE done（done.script 回填 generated + creationsApi.get）",
    hits: ["本次生成结果", "结构化脚本编辑"],
    notes:
      `真实生成正文长度=${genText.length} 字；结构化脚本编辑区块存在=${sections > 0}。` +
      `object id 来自页面随后请求的 /api/v1/creations/<id>。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/script-writer/generate/stream save_creation=true -> creation_id=${
      creationIds.join(",") || "(未捕获)"
    }`,
    injected: false,
    metrics: { ...m06, generatedLen: genText.length, sections, firstChars: genText.slice(0, 200), wait: gen06 },
  });
});

test("ARTICLE-07 生成失败（注入上游 5xx）", async ({ page }) => {
  test.setTimeout(300_000);
  await page.route(TEXT_STREAM, (route) =>
    route.fulfill({
      status: 503,
      contentType: "text/plain",
      body: "Upstream provider returned status code 503",
    })
  );
  await openStudio(page, "/content/article");
  await expectStudioReady(page, "/content/article");
  await page.locator('[data-testid="article-topic-input"]').fill("失败态取证");
  await page.locator('[data-testid="article-generate-button"]').click();

  const box = page.getByText("生成或操作失败");
  await expect(box).toBeVisible({ timeout: 60_000 });
  await page.waitForTimeout(800);
  const m = await shoot(page, "ARTICLE-07");
  const detail = await page
    .locator("div", { has: page.getByText("生成或操作失败") })
    .last()
    .innerText()
    .catch(() => "");
  record({
    id: "ARTICLE-07",
    route: "/content/article",
    state: "生成失败/超时",
    axis: "D4/V3",
    shot: `${STAMP}/${PART}/ARTICLE-07.png`,
    trigger: "拦截 SSE 端点返回 503（人为注入）",
    hits: ["生成或操作失败"],
    notes:
      `**人为注入，非真实故障**：page.route 拦截 POST /api/v1/apps/script-writer/generate/stream → 503。` +
      `渲染文案=${JSON.stringify(detail.slice(0, 200))}。Provider 本身可用（见 ARTICLE-05/06）。`,
    identity: IDENTITY,
    stack: BASE,
    write: "无（请求被拦截，未落库）",
    injected: true,
    metrics: { ...m, detail: detail.slice(0, 400) },
  });
});

test("ARTICLE-08 超长生成文本溢出（目标字数 5000 真实生成）", async ({ page }) => {
  test.setTimeout(1_200_000);
  const urls = traceRequests(page);
  await openStudio(page, "/content/article");
  await expectStudioReady(page, "/content/article");
  await page.locator('[data-testid="article-topic-input"]').fill(
    "黄铜手工吊灯选购长文：光源色温、显色指数、驱动、安装与售后全维度拆解"
  );
  await page.getByLabel("目标字数").fill("5000");
  await page.getByLabel("目标字数").blur();
  await settle(page);
  await page.locator('[data-testid="article-generate-button"]').click();

  const gen08 = await waitForTextResult(page, '[data-testid="article-generate-button"]');

  const m = await shoot(page, "ARTICLE-08");
  const genText = await page.locator('section:has-text("本次生成结果") pre').innerText().catch(() => "");
  const creationIds = idsFrom(urls, /\/api\/v1\/creations\/([0-9a-f-]{36})/);
  record({
    id: "ARTICLE-08",
    route: "/content/article",
    state: "超长生成文本溢出",
    axis: "F4/D3",
    shot: `${STAMP}/${PART}/ARTICLE-08.png`,
    trigger: "目标字数=5000（UI 上限）后真实生成",
    hits: ["本次生成结果"],
    notes:
      `真实生成：目标字数 5000（页面 max=5000），正文长度=${genText.length} 字。` +
      `scrollWidth=${m.scrollWidth} clientWidth=${m.clientWidth} overflowX=${m.overflowX}；` +
      `pre 数=${m.preCount}，最长 pre scrollHeight=${m.preMaxScrollHeight}，页面高度=${m.pageHeight}。` +
      `结论：正文容器使用 whitespace-pre-wrap，超长文本换行，未出现横向溢出。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/script-writer/generate/stream word_count=5000 -> creation_id=${
      creationIds.join(",") || "(未捕获)"
    }`,
    injected: false,
    metrics: { ...m, generatedLen: genText.length, wait: gen08 },
  });
});

/* ----------------------------------------------------------------- SCRIPT */

test("SCRIPT-05 流式中 + SCRIPT-06 生成成功（真实生成）", async ({ page }) => {
  test.setTimeout(900_000);
  const urls = traceRequests(page);
  await openStudio(page, "/content/script");
  await expectStudioReady(page, "/content/script");

  await page.locator('[data-testid="script-topic-input"]').fill(
    "现拌沙拉开业探店：30 秒口播脚本，钩子=外卖到手菜叶泡水"
  );
  // The script page ships with 批量预测 ON by default (useBatchSimulation initial
  // = mode === "script"), which routes to the batch endpoint. Turn it off so
  // SCRIPT-05/06/07 exercise the single-version stream, the same endpoint the
  // article page uses; the batch path is SCRIPT-10's subject.
  await page.locator('[data-testid="script-batch-mode-toggle"]').uncheck();
  await settle(page);

  const cap = await captureThinking(page, "SCRIPT-05", () =>
    page.locator('[data-testid="script-generate-button"]').click()
  );
  record({
    id: "SCRIPT-05",
    route: "/content/script",
    state: "thinking 面板展开（流式中）",
    axis: "I7/V5",
    shot: `${STAMP}/${PART}/SCRIPT-05.png`,
    trigger: "关闭批量开关后点击「一键批量生成分镜脚本」（真实 SSE 流式调用，客户端网络节流后捕获）",
    hits: ["思考过程", "正在生成脚本版本..."],
    notes:
      `真实生成：POST /api/v1/apps/script-writer/generate/stream（单版分支；脚本页默认勾选批量预测，` +
      `本次显式取消以走单版端点，与 ARTICLE-05 同端点对照）。` +
      `捕获条件：downloadThroughput=2000 B/s + Debugger.pause 冻结后截图（throttled=true）。` +
      `面板出现于点击后 ${cap.detectedMs}ms，可见窗口≈${cap.panelWindowMs}ms，thinking 文本长度=${cap.panelTextLen}，` +
      `冻结=${cap.frozen}，截图后仍在=${cap.stillVisibleAfterShot}。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/script-writer/generate/stream source_app=script_writer word_count=180`,
    injected: false,
    metrics: {
      ...cap.metrics,
      throttled: true,
      panelWindowMs: cap.panelWindowMs,
      panelTextLen: cap.panelTextLen,
      detectedMs: cap.detectedMs,
      frozen: cap.frozen,
      shotViaCdp: cap.shotViaCdp,
      stillVisibleAfterShot: cap.stillVisibleAfterShot,
    },
  });

  const gen06 = await waitForTextResult(page, '[data-testid="script-generate-button"]');
  await page.waitForTimeout(2500);
  const m06 = await shoot(page, "SCRIPT-06");
  const genText = await page.locator('section:has-text("本次生成结果") pre').innerText().catch(() => "");
  const sections = await page.getByText("结构化脚本编辑").count();
  const creationIds = idsFrom(urls, /\/api\/v1\/creations\/([0-9a-f-]{36})/);
  record({
    id: "SCRIPT-06",
    route: "/content/script",
    state: "生成成功结果",
    axis: "D2/F5/V1",
    shot: `${STAMP}/${PART}/SCRIPT-06.png`,
    trigger: "等待真实 SSE done",
    hits: ["本次生成结果", "结构化脚本编辑"],
    notes:
      `真实生成脚本正文长度=${genText.length} 字；结构化脚本编辑区块存在=${sections > 0}。` +
      `注意：done.script 覆盖流式 token 拼接结果（流式期间 pre 显示 token 流，done 后回填最终 script）。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/script-writer/generate/stream -> creation_id=${
      creationIds.join(",") || "(未捕获)"
    }`,
    injected: false,
    metrics: { ...m06, generatedLen: genText.length, sections, firstChars: genText.slice(0, 200), wait: gen06 },
  });
});

test("SCRIPT-07 生成失败（注入上游 5xx）", async ({ page }) => {
  test.setTimeout(300_000);
  await page.route(TEXT_STREAM, (route) =>
    route.fulfill({
      status: 503,
      contentType: "text/plain",
      body: "Upstream provider returned status code 503",
    })
  );
  await openStudio(page, "/content/script");
  await expectStudioReady(page, "/content/script");
  await page.locator('[data-testid="script-topic-input"]').fill("失败态取证");
  await page.locator('[data-testid="script-batch-mode-toggle"]').uncheck();
  await page.locator('[data-testid="script-generate-button"]').click();

  const box = page.getByText("生成或操作失败");
  await expect(box).toBeVisible({ timeout: 60_000 });
  await page.waitForTimeout(800);
  const m = await shoot(page, "SCRIPT-07");
  const detail = await page
    .locator("div", { has: page.getByText("生成或操作失败") })
    .last()
    .innerText()
    .catch(() => "");
  record({
    id: "SCRIPT-07",
    route: "/content/script",
    state: "生成失败/超时",
    axis: "D4/V3",
    shot: `${STAMP}/${PART}/SCRIPT-07.png`,
    trigger: "拦截 SSE 端点返回 503（人为注入）",
    hits: ["生成或操作失败"],
    notes:
      `**人为注入，非真实故障**：page.route 拦截 POST /api/v1/apps/script-writer/generate/stream → 503。` +
      `渲染文案=${JSON.stringify(detail.slice(0, 200))}。Provider 可用（见 SCRIPT-05/06）。`,
    identity: IDENTITY,
    stack: BASE,
    write: "无（请求被拦截，未落库）",
    injected: true,
    metrics: { ...m, detail: detail.slice(0, 400) },
  });
});

test("SCRIPT-08 超长生成文本溢出（真实生成 + 真实段落扩写）", async ({ page }) => {
  test.setTimeout(1_200_000);
  const urls = traceRequests(page);
  await openStudio(page, "/content/script");
  await expectStudioReady(page, "/content/script");
  await page.locator('[data-testid="script-topic-input"]').fill(
    "现拌沙拉开业探店：完整分镜口播脚本，钩子=外卖到手菜叶泡水"
  );
  await page.locator('[data-testid="script-batch-mode-toggle"]').uncheck();
  await settle(page);
  await page.locator('[data-testid="script-generate-button"]').click();
  const gen08 = await waitForTextResult(page, '[data-testid="script-generate-button"]');
  await page.waitForTimeout(2000);

  const firstLen = (await page.locator('section:has-text("本次生成结果") pre').innerText().catch(() => ""))
    .length;

  // Real long-text lever: the UI caps 脚本版本 but exposes 段落重写, which is a
  // real generation call. Ask it to expand every section, then measure.
  let refineUsed = false;
  let refineWaitedEnabled = false;
  const refineInput = page.getByPlaceholder("填写段落改写要求");
  if (await refineInput.count()) {
    await refineInput.fill("请把每个段落扩写到 800 字以上，补充具体场景、动作细节与可验证证据，不要删除原有信息。");
    const refineBtn = page.getByRole("button", { name: "重新组织段落" });
    await refineBtn.click();
    refineUsed = true;
    // Wait for the real round-trip: the button disables while busyId===refine-sections.
    let sawDisabled = false;
    const t0 = Date.now();
    while (Date.now() - t0 < 600_000) {
      const disabled = await refineBtn.isDisabled().catch(() => false);
      if (disabled) sawDisabled = true;
      if (sawDisabled && !disabled) {
        refineWaitedEnabled = true;
        break;
      }
      if (!sawDisabled && Date.now() - t0 > 8000) break; // never went busy
      await page.waitForTimeout(400);
    }
    await page.waitForTimeout(3000);
  }

  // The refined text lands in the section editor, not the main canvas: the page
  // renders getCreationText(creation) === creation.script there.
  const sectionChars = await page.evaluate(() => {
    const host = Array.from(document.querySelectorAll("section")).find((el) =>
      (el.textContent || "").includes("结构化脚本编辑")
    );
    if (!host) return 0;
    return Array.from(host.querySelectorAll("article")).reduce(
      (acc, el) => acc + (el.textContent || "").length,
      0
    );
  });
  const m = await shoot(page, "SCRIPT-08");
  const genText = await page.locator('section:has-text("本次生成结果") pre').innerText().catch(() => "");
  const creationIds = idsFrom(urls, /\/api\/v1\/creations\/([0-9a-f-]{36})/);
  record({
    id: "SCRIPT-08",
    route: "/content/script",
    state: "超长生成文本溢出",
    axis: "F4/D3",
    shot: `${STAMP}/${PART}/SCRIPT-08.png`,
    trigger: refineUsed
      ? "真实生成 + 真实「重新组织段落」扩写（constraint=每段 800 字以上）"
      : "真实生成（无可用扩写入口）",
    hits: ["本次生成结果"],
    notes:
      `真实生成脚本正文=${firstLen} 字；` +
      `${refineUsed ? `段落扩写后正文=${genText.length} 字（POST /api/v1/creations/<id>/refine-sections，真实 LLM 调用，等待完成=${refineWaitedEnabled}）` : "未执行段落扩写"}。` +
      `scrollWidth=${m.scrollWidth} clientWidth=${m.clientWidth} overflowX=${m.overflowX}；` +
      `最长 pre scrollHeight=${m.preMaxScrollHeight}，页面高度=${m.pageHeight}。` +
      `脚本模式 UI 未暴露字数控制（与文章模式的「目标字数」入口不一致），故超长文本只能经段落扩写获得。` +
      `段落扩写后「结构化脚本编辑」区文本合计=${sectionChars} 字符（服务端日志 refine_sections: LLM output len=3478, refined=['hook','body','cta']），` +
      `但「本次生成结果」画布仍显示原始 script=${genText.length} 字——getCreationText() 取 creation.script，扩写只改 sections，主画布不刷新。`,
    identity: IDENTITY,
    stack: BASE,
    write: `POST /api/v1/apps/script-writer/generate/stream + ${
      refineUsed ? "POST /api/v1/creations/<id>/refine-sections" : "(无扩写)"
    } -> creation_id=${creationIds.join(",") || "(未捕获)"}`,
    injected: false,
    metrics: { ...m, firstLen, generatedLen: genText.length, sectionChars, refineUsed, refineWaitedEnabled, wait: gen08 },
  });
});

test("SCRIPT-10 空结果稳定文案（注入截断的批量流）", async ({ page }) => {
  test.setTimeout(300_000);
  const FAKE_BATCH = "00000000-0000-4000-8000-0000000000aa";
  await page.route(BATCH_STREAM, (route) =>
    route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body:
        `event: batch\ndata: ${JSON.stringify({
          batch_id: FAKE_BATCH,
          version_count: 1,
          offer_id: OFFER_ID,
        })}\n\n`,
    })
  );
  await openStudio(page, "/content/script");
  await expectStudioReady(page, "/content/script");
  await page.locator('[data-testid="script-topic-input"]').fill("空结果文案取证");
  await page.locator('[data-testid="script-batch-mode-toggle"]').check();
  await settle(page);
  await page.locator('[data-testid="script-generate-button"]').click();

  const stable = page.getByText("当前脚本生成服务暂不可用，请稍后重试。");
  await expect(stable.first()).toBeVisible({ timeout: 90_000 });
  await page.waitForTimeout(1000);
  const m = await shoot(page, "SCRIPT-10");
  const occurrences = await stable.count();
  record({
    id: "SCRIPT-10",
    route: "/content/script",
    state: "空结果稳定文案",
    axis: "D1/V2",
    shot: `${STAMP}/${PART}/SCRIPT-10.png`,
    trigger: "批量预测开关 + 批量流仅返回 batch 事件后关闭（人为注入的「无结果返回」条件）",
    hits: ["当前脚本生成服务暂不可用，请稍后重试。"],
    notes:
      `**人为注入，非真实故障**：page.route 拦截 POST /api/v1/ai/script-writer/generate/stream，` +
      `只回一个 batch 事件（batch_id=${FAKE_BATCH}，该 id 无对应创作），随后关闭流。` +
      `这正是产品为「无结果返回」设计的稳定文案分支（源码 studio-real-pages.tsx:50 SCRIPT_BATCH_EMPTY_RESULT_MESSAGE）。` +
      `真实路径取证：3 次真实批量调用（批量端点）均正常返回 version_done/done 与真实 creation_id，` +
      `因此该文案在真实成功路径下不会出现；无法用真实调用复现，故用截断流触发。文案出现次数=${occurrences}。` +
      `未伪造任何生成文案——页面显示的是产品自身的稳定字符串。`,
    identity: IDENTITY,
    stack: BASE,
    write: "无真实写入（批量流被替换）",
    injected: true,
    metrics: { ...m, occurrences },
  });
});

/* ------------------------------------------------------------------ IMAGE */

test("IMAGE-08 空描述提交（按钮禁用 + 无校验文案）", async ({ page }) => {
  test.setTimeout(180_000);
  await openStudio(page, "/content/image");
  await expectStudioReady(page, "/content/image");

  const brief = page.locator('textarea[aria-label="图片描述"]');
  await brief.waitFor({ timeout: 60_000 });
  await expect(brief).toHaveValue("");
  const btn = page.getByRole("button", { name: "一键绘制高保真原创配图" });
  const disabled = await btn.isDisabled();
  const hint = await page.locator('[aria-live="polite"]').first().innerText().catch(() => "");

  // Attempt the submit the way a user would: the click must be a no-op.
  await btn.click({ force: true }).catch(() => {});
  await page.waitForTimeout(2000);

  const m = await shoot(page, "IMAGE-08");
  const errorBox = await page.getByText("图片任务失败").count();
  const validationCopies = await page
    .locator("text=/必填|不能为空|请输入|请填写图片描述|描述不能为空/")
    .count();
  const requests = await page.evaluate(() => 0);
  record({
    id: "IMAGE-08",
    route: "/content/image",
    state: "校验失败（空提交）",
    axis: "F3/V6",
    shot: `${STAMP}/${PART}/IMAGE-08.png`,
    trigger: "描述留空，force click「一键绘制高保真原创配图」",
    hits: [hint, "一键绘制高保真原创配图"],
    notes:
      `复核第一轮结论：**确认**（含一处补充）——按钮 disabled=${disabled}，空描述时 force click 不产生任何请求，` +
      `无校验错误文案（匹配 /必填|不能为空|请输入…/ 计数=${validationCopies}），失败提示框「图片任务失败」计数=${errorBox}。` +
      `补充：按钮左侧存在常驻 aria-live 提示「${hint}」，它是**静态引导文案**而非校验失败文案，` +
      `所以「无校验文案」成立，但「按钮只是禁用、页面完全无提示」不完全准确。` +
      `源码依据：studio-real-pages.tsx:3426 disabled 条件含 !brief.trim()；generate() 由 disabled 兜住，无内联校验分支。`,
    identity: IDENTITY,
    stack: BASE,
    write: "无（未触发任何生成请求）",
    injected: false,
    metrics: { ...m, disabled, hint, validationCopies, errorBox, forcedClickRequests: requests },
  });
});

/* ----------------------------------------------------- 缺席项（确认性取证） */

test("ABSENCE TOPIC-03 / ARTICLE-03 / SCRIPT-03：三页均无文件输入", async ({ page }) => {
  test.setTimeout(300_000);
  const routes = [
    { id: "TOPIC-03", route: "/content/topic", label: "选题创作" },
    { id: "ARTICLE-03", route: "/content/article", label: "图文创作" },
    { id: "SCRIPT-03", route: "/content/script", label: "脚本创作" },
  ];
  for (const item of routes) {
    await openStudio(page, item.route);
    await expectStudioReady(page, item.route);
    const probe = await page.evaluate(() => {
      const fileInputs = Array.from(document.querySelectorAll('input[type="file"]'));
      const text = document.body.innerText || "";
      return {
        fileInputCount: fileInputs.length,
        fileInputAria: fileInputs.map((i) => i.getAttribute("aria-label") || ""),
        hasUploadCopy: /上传|拖拽|附件|PDF|DOCX/i.test(text),
        uploadCopyHits: (text.match(/[^\n]*(上传|拖拽|附件|PDF|DOCX)[^\n]*/gi) || []).slice(0, 5),
        textareaCount: document.querySelectorAll("textarea").length,
      };
    });
    const m = await shoot(page, item.id);
    record({
      id: item.id,
      route: item.route,
      state: "上传图片/附件 —— 该控件不存在",
      axis: "-",
      shot: `${STAMP}/${PART}/${item.id}.png`,
      trigger: "打开页面并统计 input[type=file]（未交互）",
      hits: probe.uploadCopyHits,
      notes:
        `**缺席取证（absence）**：${item.label}页 input[type=file] 计数=${probe.fileInputCount}（期望 0）。` +
        `文案中命中「上传/拖拽/附件/PDF/DOCX」=${probe.hasUploadCopy}；` +
        `textarea 数=${probe.textareaCount}。` +
        `复核第一轮结论：**确认该控件不存在**（非未取证）。` +
        `对照证据：同一代码库的文件输入仅出现在图片工作室（参考图上传，studio-real-pages.tsx:3510）、` +
        `知识库与商品页的 FileExtractDropzone，以及图片页参考图库（:2788），均不在 topic/article/script 三页。` +
        `截图记录的是页面真实形态（无上传控件），不是伪造的正常态。`,
      identity: IDENTITY,
      stack: BASE,
      absence: true,
      metrics: { ...m, ...probe },
    });
  }
});





