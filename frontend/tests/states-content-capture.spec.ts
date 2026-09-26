/**
 * PUBLIC + CONTENT state capture (partition: ROOT/LOGIN/SET/WORK/OFFER/BRAND/KNOW/
 * ASSIST/KOL/REPORT/SIM/PUBLISH/TOPIC/ARTICLE/SCRIPT/IMAGE/PROP/VID).
 *
 * READ-ONLY BY CONSTRUCTION. This spec navigates, opens non-mutating overlays and
 * fills inputs without submitting. Failure states use `page.route(...).abort()` or
 * a non-2xx fulfil and are marked "人为注入，非真实故障" in the sidecar.
 *
 * No login: the session comes from output/census/state.json (signin is limited to
 * 5/60s/IP and parallel agents share the IP).
 *
 * Every state writes exactly one PNG `<ID>.png` plus one sidecar row, so the report
 * can be rebuilt from facts.
 */
import { test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const STAMP = process.env.CENSUS_STAMP ?? "2026-09-20";
const OUT_DIR = path.resolve(__dirname, "..", "..", "output", "screenshots", STAMP, "states-content");
const SIDECAR = path.join(OUT_DIR, "sidecar-content.jsonl");

const OFFER_RICH = "28d3a1d9-5267-4af7-85dc-ef6d60d28f91"; // 云砚冷萃咖啡 · 小红书种草
const OFFER_SPARSE = "4aeeee7f-15b0-49c2-bd40-d4fd659e346c"; // acceptance-sim02... (0 knowledge / 0 assets / 0 strategy)
const BRAND = "733ce7ac-adb0-4cba-bffd-a4bc6f88c944"; // 砺行整合营销

type Row = {
  id: string; route: string; state: string; axis: string;
  shot: string; trigger: string; hits: string[]; notes: string;
};
const rows: Row[] = [];

test.use({
  storageState: path.resolve(__dirname, "..", "..", "output", "census", "state.json"),
  viewport: { width: 1440, height: 900 },
});
test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(180_000);
  fs.mkdirSync(OUT_DIR, { recursive: true });
  // Fresh sidecar only for a full run; a filtered `-g` re-run appends instead of
  // clobbering rows captured by the main pass.
  if (process.env.STATES_RESET === "1") fs.writeFileSync(SIDECAR, "", "utf8");
});

test.afterAll(() => {
  // eslint-disable-next-line no-console
  console.log(`states-content rows this run: ${rows.length}`);
});

/** Navigate and let data settle. */
async function go(page: Page, route: string, waitMs = 1400) {
  await page.goto(`${BASE}${route}`, { waitUntil: "domcontentloaded", timeout: 30_000 });
  await page.waitForLoadState("networkidle", { timeout: 15_000 }).catch(() => {});
  await page.waitForTimeout(waitMs);
}

/** Screenshot + sidecar row. Never throws on a missing optional overlay. */
async function shot(
  page: Page, id: string, route: string, state: string, axis: string,
  trigger: string, notes = "",
) {
  const file = path.join(OUT_DIR, `${id}.png`);
  await page.screenshot({ path: file, fullPage: true });
  const hits = await page.evaluate(() => {
    const t = (e: Element | null) => (e?.textContent ?? "").trim().replace(/\s+/g, " ");
    const vis = [...document.querySelectorAll("body *")].filter((e) => {
      const r = e.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    });
    const uniq = (xs: string[]) => [...new Set(xs)].slice(0, 6);
    return {
      h1: t(document.querySelector("main h1") ?? document.querySelector("h1")),
      over: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      empty: uniq(vis.filter((e) => e.children.length === 0 && /暂无|还没有|没有找到|无数据|未找到|空空如也|请先/.test(t(e))).map((e) => t(e).slice(0, 70))),
      err: uniq(vis.filter((e) => e.children.length === 0 && /失败|错误|不可用|加载失败|请求失败|无法/.test(t(e))).map((e) => t(e).slice(0, 70))),
      dlg: vis.filter((e) => e.matches('[role="dialog"],[role="alertdialog"],dialog')).length,
    };
  });
  const row: Row = {
    id, route, state, axis, shot: `${STAMP}/states-content/${id}.png`, trigger,
    hits: [...(hits.h1 ? [hits.h1] : []), ...hits.empty, ...hits.err],
    notes: `overflow=${hits.over} dialog=${hits.dlg}${notes ? " | " + notes : ""}`,
  };
  rows.push(row);
  // Append immediately: a partially completed run still yields an honest ledger.
  fs.appendFileSync(SIDECAR, JSON.stringify(row) + "\n", "utf8");
}

/** Inject a read-only transport failure (never 401: the app redirects to /login). */
async function failRoute(page: Page, pattern: string, status = 503) {
  await page.route(pattern, (r) =>
    r.fulfill({ status, contentType: "application/json", body: JSON.stringify({ detail: "injected" }) }),
  );
}

/* ---------------------------------------------------------------- 4.1 PUBLIC */

test("ROOT-01 landing first paint", async ({ page }) => {
  await go(page, "/");
  await shot(page, "ROOT-01", "/", "首屏渲染、7 分区完整", "D2", "打开 /");
});

test("ROOT-02 landing scrolled sections", async ({ page }) => {
  await go(page, "/");
  await page.locator("#stage-02").scrollIntoViewIfNeeded();
  await page.waitForTimeout(1500);
  await shot(page, "ROOT-02", "/", "滚动至各分区（含 reveal 动效后）", "I6", "滚动到 #stage-02");
});

test("ROOT-03 landing login link", async ({ page }) => {
  await go(page, "/");
  await page.locator('a[href="/login"]').first().click();
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(1200);
  await shot(page, "ROOT-03", "/", "CTA 跳转 /login", "I0", "点击导航「登录」", "注：本页无主 CTA（刻意留空），跳转入口只有导航与页脚两处");
});

test("LOGIN-01 setup status checking", async ({ page }) => {
  await page.route("**/auth/setup-status**", async (r) => {
    await new Promise((res) => setTimeout(res, 6000));
    await r.continue().catch(() => {});
  });
  await page.goto(`${BASE}/login`, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(900);
  await shot(page, "LOGIN-01", "/login", "初始化状态检查中", "D0", "打开 /login 首帧", "人为注入延迟（只读），非真实故障");
});

test("LOGIN-02 login form stable", async ({ page }) => {
  await go(page, "/login");
  await shot(page, "LOGIN-02", "/login", "正常登录表单", "D2", "稳定态");
});

test("LOGIN-04 native validation failure", async ({ page }) => {
  await go(page, "/login");
  await page.locator("#login-password").fill("x");
  await page.locator("button[type='submit']").click();
  await page.waitForTimeout(700);
  await shot(page, "LOGIN-04", "/login", "校验失败（空/格式错）", "F3", "空提交",
    "原生浏览器校验气泡，无自定义文案；未发出 signin 请求");
});

/* ------------------------------------------------------------- 4.2 SETTINGS */

test("SET-01 credentials tab", async ({ page }) => {
  await go(page, "/settings");
  await shot(page, "SET-01", "/settings", "API 凭证 Tab（Provider 表）", "D2", "默认 Tab");
});

test("SET-02 provider modal", async ({ page }) => {
  await go(page, "/settings");
  await page.getByRole("button", { name: "添加 Provider" }).click();
  await page.waitForTimeout(700);
  await shot(page, "SET-02", "/settings", "凭证：新增/编辑/删除弹窗", "I3", "点「添加 Provider」", "仅打开，未提交");
});

test("SET-03 scenes tab", async ({ page }) => {
  await go(page, "/settings");
  await page.getByRole("button", { name: "单场景覆盖" }).click();
  await page.waitForTimeout(1500);
  await shot(page, "SET-03", "/settings", "单场景覆盖 Tab", "D2", "切 Tab");
});

test("SET-04 mcp tab", async ({ page }) => {
  await go(page, "/settings");
  await page.getByRole("button", { name: "MCP 接入" }).click();
  await page.waitForTimeout(1500);
  await shot(page, "SET-04", "/settings", "MCP 接入 Tab（token 隐）", "D1", "切 Tab",
    "token 明分支需 POST 创建令牌，本轮不可达；本页 token 列表为空");
});

test("SET-05 prediction tab", async ({ page }) => {
  await go(page, "/settings");
  await page.getByRole("button", { name: "预测设置" }).click();
  await page.waitForTimeout(1800);
  await shot(page, "SET-05", "/settings", "预测设置 Tab", "D2", "切 Tab");
});

test("SET-06 publishing tab", async ({ page }) => {
  await go(page, "/settings");
  await page.getByRole("button", { name: "发布配置" }).click();
  await page.waitForTimeout(2500);
  await shot(page, "SET-06", "/settings", "发布配置 Tab", "D2", "切 Tab");
});

test("SET-07 platform account edit mode", async ({ page }) => {
  await go(page, "/settings");
  await page.getByRole("button", { name: "发布配置" }).click();
  await page.waitForTimeout(2500);
  const edit = page.getByRole("button", { name: "编辑" }).first();
  if (await edit.count()) {
    await edit.click();
    await page.waitForTimeout(700);
    await shot(page, "SET-07", "/settings", "发布配置：平台账号编辑态", "I3", "点平台账号「编辑」");
  } else {
    await shot(page, "SET-07", "/settings", "发布配置：平台账号编辑态", "I3", "点「编辑」", "编辑控件未渲染（无可用平台账号行）");
  }
});

test("SET-09 language tab", async ({ page }) => {
  await go(page, "/settings");
  await page.getByRole("button", { name: "本机界面语言" }).click();
  await page.waitForTimeout(1200);
  await shot(page, "SET-09", "/settings", "本机界面语言 Tab（含「仅本机」声明）", "D2", "切 Tab",
    "未点击语言卡片：点击会写 localStorage 并 location.reload()");
});

test("SET-11 empty states", async ({ page }) => {
  await go(page, "/settings");
  await page.getByRole("button", { name: "MCP 接入" }).click();
  await page.waitForTimeout(1500);
  await shot(page, "SET-11", "/settings", "空态：无 MCP 令牌 / 无渠道", "D1", "切 MCP 接入 Tab",
    "天然空（mcp-tokens=0、channels=0）；无 Provider 空态不可达：已存在 1 个凭证");
});

test("SET-12 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/settings/llm**");
  await go(page, "/settings");
  await shot(page, "SET-12", "/settings", "请求失败态", "D4", "阻断 settings/llm", "人为注入（503），非真实故障");
});

/* -------------------------------------------------------- 4.3 CONTENT WORKSHOP */

test("WORK-01 creations view", async ({ page }) => {
  await go(page, "/content");
  await shot(page, "WORK-01", "/content", "创作列表视图", "D3", "默认");
});

test("WORK-02 card expand", async ({ page }) => {
  await go(page, "/content");
  const card = page.locator('[data-creation-id] div.cursor-pointer').first();
  if (await card.count()) {
    await card.click();
    await page.waitForTimeout(700);
    await shot(page, "WORK-02", "/content", "卡片展开", "I3", "点卡片头");
  } else {
    await shot(page, "WORK-02", "/content", "卡片展开", "I3", "点卡片头", "无卡片可展开");
  }
});

test("WORK-03 review view", async ({ page }) => {
  await go(page, "/content");
  await page.getByRole("button", { name: "发布前确认" }).click();
  await page.waitForTimeout(1800);
  await shot(page, "WORK-03", "/content", "审核视图", "D2", "点「发布前确认」");
});

test("WORK-04 queue view", async ({ page }) => {
  await go(page, "/content");
  await page.getByRole("button", { name: "审核队列" }).click();
  await page.waitForTimeout(1800);
  await shot(page, "WORK-04", "/content", "队列视图", "D2", "点「审核队列」");
});

test("WORK-06 filtered empty", async ({ page }) => {
  await go(page, "/content");
  await page.getByPlaceholder("搜索创作标题或内容...").fill("zzz-no-such-creation");
  await page.waitForTimeout(2000);
  await shot(page, "WORK-06", "/content", "空态", "D1", "搜索无匹配串",
    "天然空：筛选组合无结果（真实零创作不可达：工作区已有 7 条）");
});

test("WORK-08 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/creations?**");
  await go(page, "/content");
  await shot(page, "WORK-08", "/content", "请求失败态", "D4", "阻断 creations 列表", "人为注入（503），非真实故障");
});

/* ----------------------------------------------------------------- 4.4 OFFERS */

test("OFFER-01 list", async ({ page }) => {
  await go(page, "/content/offers");
  await shot(page, "OFFER-01", "/content/offers", "列表首屏", "D3", "打开");
});

test("OFFER-02 wizard step 1", async ({ page }) => {
  await go(page, "/content/offers");
  await page.getByRole("button", { name: "新建商品" }).click();
  await page.waitForTimeout(800);
  await shot(page, "OFFER-02", "/content/offers", "创建向导第 1 步（基本信息）", "I3", "点「新建商品」",
    "步骤 2/3 需先跑 infer-offer-knowledge-stream（写库+AI），本轮不可达");
});

test("OFFER-03 row menu", async ({ page }) => {
  await go(page, "/content/offers");
  const more = page.getByRole("button", { name: "更多操作" }).first();
  await more.click();
  await page.waitForTimeout(500);
  await shot(page, "OFFER-03", "/content/offers", "行内下拉菜单展开", "I3", "点行「更多操作」", "仅打开，未点删除");
});

test("OFFER-04 pager", async ({ page }) => {
  await go(page, "/content/offers");
  await shot(page, "OFFER-04", "/content/offers", "分页控件", "I5", "列表底部",
    "共 7 条 / 每页 12 → 单页，按钮处于边界禁用态");
});

test("OFFER-06 detail overview", async ({ page }) => {
  await go(page, `/content/offers/${OFFER_RICH}`);
  await shot(page, "OFFER-06", `/content/offers/${OFFER_RICH}`, "详情·总览 Tab", "D2", "进详情");
});

for (const [id, tab, name] of [
  ["OFFER-07", "knowledge", "详情·知识 Tab"],
  ["OFFER-08", "assets", "详情·素材 Tab"],
  ["OFFER-09", "strategy", "详情·策略 Tab"],
  ["OFFER-10", "brandkit", "详情·品牌 Tab"],
  ["OFFER-11", "memory", "详情·记忆 Tab"],
] as const) {
  test(`${id} ${tab} tab`, async ({ page }) => {
    await go(page, `/content/offers/${OFFER_RICH}?tab=${tab}`, 2000);
    await shot(page, id, `/content/offers/${OFFER_RICH}?tab=${tab}`, name, "I3", `?tab=${tab}`);
  });
}

test("OFFER-12 knowledge inline form", async ({ page }) => {
  await go(page, `/content/offers/${OFFER_RICH}?tab=knowledge`, 1800);
  await shot(page, "OFFER-12", `/content/offers/${OFFER_RICH}?tab=knowledge`, "知识条目表单（空）", "F0", "知识 Tab 内联表单",
    "非弹窗：源码为常驻内联表单；未提交");
});

test("OFFER-14 coverage warning", async ({ page }) => {
  await go(page, `/content/offers/${OFFER_SPARSE}`, 2000);
  await shot(page, "OFFER-14", `/content/offers/${OFFER_SPARSE}`, "覆盖率缺项警告（缺「核心卖点」）", "V2", "总览 Tab",
    "天然复现：coverage-review missing 含 selling_point，readiness_score=0");
});

test("OFFER-15 long name truncation", async ({ page }) => {
  await go(page, "/content/offers", 2000);
  const m = await page.evaluate(() => {
    const els = [...document.querySelectorAll("h3.truncate")];
    return els.filter((e) => e.scrollWidth > e.clientWidth + 1)
      .map((e) => ({ txt: (e.textContent ?? "").slice(0, 40), sw: e.scrollWidth, cw: e.clientWidth }));
  });
  await shot(page, "OFFER-15", "/content/offers", "超长商品名截断", "F4", "列表卡片标题",
    `截断实测: ${JSON.stringify(m)}（详情页 h1 无截断类，故取列表）`);
});

test("OFFER-17 detail failure", async ({ page }) => {
  await failRoute(page, `**/api/v1/offers/${OFFER_RICH}/coverage-review**`);
  await go(page, `/content/offers/${OFFER_RICH}`, 2000);
  await shot(page, "OFFER-17", `/content/offers/${OFFER_RICH}`, "请求失败态", "D4", "阻断 coverage-review", "人为注入（503），非真实故障");
});

test("OFFER-18 sparse offer empty tabs", async ({ page }) => {
  await go(page, `/content/offers/${OFFER_SPARSE}?tab=knowledge`, 2000);
  await shot(page, "OFFER-18", `/content/offers/${OFFER_SPARSE}?tab=knowledge`, "空态（无知识/无素材/无策略）", "D1", "进无资料商品详情",
    "天然空：该商品 knowledge=0、assets=0、strategy_units=0（knowledge Tab 展示）");
});

/* ----------------------------------------------------------------- 4.5 BRANDS */

test("BRAND-01 list", async ({ page }) => {
  await go(page, "/content/brands");
  await shot(page, "BRAND-01", "/content/brands", "列表首屏", "D2", "打开");
});

test("BRAND-02 list empty copy", async ({ page }) => {
  await go(page, "/content/brands");
  await page.getByPlaceholder("输入商品名称").fill("zzz-no-match");
  await page.waitForTimeout(800);
  await shot(page, "BRAND-02", "/content/brands", "列表空态文案", "D1", "筛选无匹配", "天然空：客户端筛选后无结果");
});

test("BRAND-03 detail", async ({ page }) => {
  await go(page, `/content/brands/${BRAND}`, 2000);
  await shot(page, "BRAND-03", `/content/brands/${BRAND}`, "详情首屏", "D2", "进详情");
});

test("BRAND-06 long voice truncation", async ({ page }) => {
  await go(page, `/content/brands/${BRAND}`, 2000);
  const m = await page.evaluate(() => {
    const ta = document.querySelector("textarea");
    const clamped = [...document.querySelectorAll(".line-clamp-2,.line-clamp-3")];
    return {
      voiceLen: ta ? ta.value.length : 0,
      clamped: clamped.filter((e) => e.scrollHeight > e.clientHeight + 1).length,
      clampedMore: clamped.length,
    };
  });
  await shot(page, "BRAND-06", `/content/brands/${BRAND}`, "超长品牌名/语调文本", "F4", "详情页语气区",
    `实测: ${JSON.stringify(m)}（compactText 在 88/120 字硬截断）`);
});

test("BRAND-07 detail failure", async ({ page }) => {
  await failRoute(page, `**/api/v1/brandkits/${BRAND}`);
  await go(page, `/content/brands/${BRAND}`, 1500);
  await shot(page, "BRAND-07", `/content/brands/${BRAND}`, "请求失败态", "D4", "阻断 brandkit 主资源", "人为注入（503），非真实故障");
});

/* -------------------------------------------------------------- 4.6 KNOWLEDGE */

test("KNOW-01 first paint", async ({ page }) => {
  await go(page, "/content/knowledge");
  await shot(page, "KNOW-01", "/content/knowledge", "首屏（offer 范围）", "D2", "打开");
});

test("KNOW-02 workspace scope", async ({ page }) => {
  await go(page, "/content/knowledge");
  await page.locator("select").first().selectOption("workspace");
  await page.waitForTimeout(1800);
  await shot(page, "KNOW-02", "/content/knowledge", "切 workspace 范围", "I6", "范围下拉选「企业级」");
});

test("KNOW-03 type filter", async ({ page }) => {
  await go(page, "/content/knowledge");
  await page.locator('select:has(option[value="all"])').selectOption("faq");
  await page.waitForTimeout(1600);
  await shot(page, "KNOW-03", "/content/knowledge", "类型筛选（9 种 knowledge_type）", "I6", "类型下拉选「常见问题」");
});

test("KNOW-06 filtered empty", async ({ page }) => {
  await go(page, "/content/knowledge");
  await page.locator("select").first().selectOption("offer");
  await page.waitForTimeout(1200);
  const sel = page.locator("select").nth(1);
  const opts = await sel.locator("option").evaluateAll((os) =>
    os.map((o) => ({ v: (o as HTMLOptionElement).value, t: o.textContent ?? "" })),
  );
  const sparse = opts.find((o) => o.t.includes("acceptance-sim02"));
  if (sparse) {
    await sel.selectOption(sparse.v);
    await page.waitForTimeout(2000);
  }
  await shot(page, "KNOW-06", "/content/knowledge", "筛选后空态", "D1", "选无知识的商品范围",
    `天然空：该商品 knowledge=0；实测选中=${sparse?.t ?? "未找到"}`);
});

test("KNOW-07 long body", async ({ page }) => {
  await go(page, "/content/knowledge");
  await page.locator("select").first().selectOption("workspace");
  await page.waitForTimeout(1800);
  const m = await page.evaluate(() => {
    const els = [...document.querySelectorAll(".line-clamp-3,.line-clamp-2")];
    return { n: els.length, clamped: els.filter((e) => e.scrollHeight > e.clientHeight + 1).length };
  });
  await shot(page, "KNOW-07", "/content/knowledge", "长正文截断/换行", "F4", "企业级范围（9 条）", `实测: ${JSON.stringify(m)}`);
});

test("KNOW-08 pager", async ({ page }) => {
  await go(page, "/content/knowledge");
  await page.locator("select").first().selectOption("workspace");
  await page.waitForTimeout(1800);
  const next = page.getByRole("button", { name: "下一页" });
  if (await next.isEnabled().catch(() => false)) {
    await next.click();
    await page.waitForTimeout(1800);
  }
  await shot(page, "KNOW-08", "/content/knowledge", "分页", "I5", "翻下一页",
    "天然可达：企业级范围 9 条 / 每页 8 → 2 页");
});

test("KNOW-10 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/knowledge?**");
  await go(page, "/content/knowledge");
  await shot(page, "KNOW-10", "/content/knowledge", "请求失败态", "D4", "阻断 knowledge 列表", "人为注入（503），非真实故障");
});

/* -------------------------------------------------------------- 4.7 ASSISTANT */

test("ASSIST-01 first paint", async ({ page }) => {
  await go(page, "/content/assistant", 2000);
  await shot(page, "ASSIST-01", "/content/assistant", "会话首屏", "D2", "打开");
});

test("ASSIST-02 threads rail", async ({ page }) => {
  await go(page, "/content/assistant", 2000);
  await shot(page, "ASSIST-02", "/content/assistant", "左栏 threads", "I0", "默认 rail", "默认面板即 会话列表");
});

test("ASSIST-03 thread actions rail", async ({ page }) => {
  await go(page, "/content/assistant", 2000);
  await page.getByRole("button", { name: "会话整理" }).click();
  await page.waitForTimeout(900);
  await shot(page, "ASSIST-03", "/content/assistant", "左栏 thread-actions", "I3", "点「会话整理」", "仅打开，未归档/删除");
});

test("ASSIST-04 memories rail", async ({ page }) => {
  await go(page, "/content/assistant", 2000);
  await page.getByRole("button", { name: "记忆整理" }).click();
  await page.waitForTimeout(1200);
  await shot(page, "ASSIST-04", "/content/assistant", "左栏 memories", "I3", "点「记忆整理」", "仅打开，未接受/拒绝");
});

test("ASSIST-06 SSE streaming in progress", async ({ page }) => {
  // Hold the SSE request open so the in-flight controls render. Read-only: the
  // request never reaches the backend, so no message is persisted.
  await page.route("**/api/v1/assistant/threads/*/messages/stream**", async (r) => {
    await new Promise((res) => setTimeout(res, 4000));
    await r.abort().catch(() => {});
  });
  await go(page, "/content/assistant", 2000);
  await page
    .getByPlaceholder("输入问题，助手会读取当前工作空间知识与已确认记忆...")
    .fill("流式进行中的取证请求");
  await page.getByRole("button", { name: "发送", exact: true }).click();
  await page.waitForTimeout(1600);
  const st = await page.evaluate(() => {
    const t = [...document.querySelectorAll("button")].map((b) => (b.textContent ?? "").trim());
    const leaves = [...document.querySelectorAll("body *")]
      .filter((e) => e.children.length === 0)
      .map((e) => (e.textContent ?? "").trim());
    return {
      stop: t.some((x) => x.includes("停止生成")),
      gen: leaves.some((x) => x.includes("正在生成")),
    };
  });
  await shot(page, "ASSIST-06", "/content/assistant", "SSE 流式进行中（含取消控件）", "D0", "发送后立即截屏",
    `人为注入挂起（请求被拦截未落库），非真实故障；实测 停止生成=${st.stop} 正在生成=${st.gen}`);
  await page.waitForTimeout(3500);
});

test("ASSIST-07 SSE error state", async ({ page }) => {
  await failRoute(page, "**/api/v1/assistant/threads/*/messages/stream**", 500);
  await go(page, "/content/assistant", 2000);
  await page
    .getByPlaceholder("输入问题，助手会读取当前工作空间知识与已确认记忆...")
    .fill("触发错误态");
  await page.getByRole("button", { name: "发送", exact: true }).click();
  await page.waitForTimeout(2500);
  const msg = await page.evaluate(() => {
    const leaves = [...document.querySelectorAll("body *")]
      .filter((e) => e.children.length === 0)
      .map((e) => (e.textContent ?? "").trim());
    return [...new Set(leaves.filter((x) => /失败|错误|重试|暂未完成/.test(x)))].slice(0, 4);
  });
  await shot(page, "ASSIST-07", "/content/assistant", "SSE 错误态", "D4", "阻断 stream 接口（500，非 401）",
    `人为注入（500），非真实故障；实测文案=${JSON.stringify(msg)}；与既有 ISSUE-20260920-047（assistant SSE 只回 error）一致`);
});

test("ASSIST-08 empty thread", async ({ page }) => {
  await go(page, "/content/assistant", 2000);
  const btn = page.getByRole("button").filter({ hasText: "新对话" }).first();
  if (await btn.count()) {
    await btn.click();
    await page.waitForTimeout(1500);
  }
  await shot(page, "ASSIST-08", "/content/assistant", "无会话空态", "D1", "选一条空「新对话」会话",
    "天然空：该会话 messages=0");
});

test("ASSIST-09 long bubble overflow", async ({ page }) => {
  await page.route("**/api/v1/assistant/threads/*/messages/stream**", (r) => r.abort());
  await go(page, "/content/assistant", 2200);
  await page
    .getByPlaceholder("输入问题，助手会读取当前工作空间知识与已确认记忆...")
    .fill("LONGTOKEN".repeat(60));
  await page.getByRole("button", { name: "发送", exact: true }).click();
  await page.waitForTimeout(1800);
  const m = await page.evaluate(() => {
    const b = [...document.querySelectorAll("div")].filter((e) => /whitespace-pre-wrap/.test(e.className));
    return b.map((e) => ({ len: (e.textContent ?? "").length, sw: e.scrollWidth, cw: e.clientWidth }));
  });
  await shot(page, "ASSIST-09", "/content/assistant", "超长消息/代码块溢出", "F4", "发送超长无断点串",
    `人为注入中断（abort），非真实故障；实测: ${JSON.stringify(m)}`);
});

test("ASSIST-10 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/assistant/threads?**");
  await go(page, "/content/assistant", 2000);
  await shot(page, "ASSIST-10", "/content/assistant", "请求失败态", "D4", "阻断 threads 列表", "人为注入（503），非真实故障");
});

/* ------------------------------------------------------------------- 4.8 KOLS */

test("KOL-01 profiles tab", async ({ page }) => {
  await go(page, "/content/kols", 1800);
  await shot(page, "KOL-01", "/content/kols", "档案 Tab", "D2", "默认");
});

test("KOL-02 relations tab", async ({ page }) => {
  await go(page, "/content/kols", 1500);
  await page.getByRole("button", { name: "合作名单" }).click();
  await page.waitForTimeout(1800);
  await shot(page, "KOL-02", "/content/kols", "合作关系 Tab", "I3", "切 Tab");
});

test("KOL-03 profile dialog create", async ({ page }) => {
  await go(page, "/content/kols", 1800);
  await page.getByRole("button", { name: "新增达人档案" }).click();
  await page.waitForTimeout(800);
  await shot(page, "KOL-03", "/content/kols", "档案弹窗（新增）", "I3", "点「新增达人档案」", "仅打开，未提交");
});

test("KOL-04 profile dialog edit", async ({ page }) => {
  await go(page, "/content/kols", 1800);
  const edit = page.locator('button[title="编辑"]').first();
  if (await edit.count()) {
    await edit.click();
    await page.waitForTimeout(800);
    await shot(page, "KOL-04", "/content/kols", "档案弹窗（编辑，已填）", "F1", "点行内「编辑」");
  } else {
    await shot(page, "KOL-04", "/content/kols", "档案弹窗（编辑，已填）", "F1", "点行内「编辑」", "无行内编辑按钮");
  }
});

test("KOL-05 relation dialog", async ({ page }) => {
  await go(page, "/content/kols", 1500);
  await page.getByRole("button", { name: "合作名单" }).click();
  await page.waitForTimeout(1800);
  await page.getByRole("button", { name: "新增合作关系" }).click();
  await page.waitForTimeout(800);
  await shot(page, "KOL-05", "/content/kols", "关系弹窗（新增/编辑）", "I3", "点「新增合作关系」", "仅打开，未提交");
});

test("KOL-06 relation validation failure", async ({ page }) => {
  await go(page, "/content/kols", 1500);
  await page.getByRole("button", { name: "合作名单" }).click();
  await page.waitForTimeout(1600);
  await page.getByRole("button", { name: "新增合作关系" }).click();
  await page.waitForTimeout(700);
  await page.locator('input[name="fit_score"]').fill("1.5");
  await page.getByRole("button", { name: /^保存$/ }).click();
  await page.waitForTimeout(700);
  await shot(page, "KOL-06", "/content/kols", "表单校验失败", "F3", "匹配度填 1.5 后提交",
    "客户端早退（未发请求）：错误文案「匹配度必须在 0–1 之间」");
});

test("KOL-07 empty state", async ({ page }) => {
  await go(page, "/content/kols", 1600);
  await page.getByPlaceholder("搜索名称、账号或领域").fill("zzz-no-such-kol");
  await page.waitForTimeout(1800);
  await shot(page, "KOL-07", "/content/kols", "空态（两 Tab 各自）", "D1", "搜索无匹配", "天然空：档案 Tab 筛选后无结果");
});

test("KOL-08 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/ai/kol-profiles?**");
  await go(page, "/content/kols", 1800);
  await shot(page, "KOL-08", "/content/kols", "请求失败态", "D4", "阻断 kol-profiles", "人为注入（503），非真实故障");
});

/* ---------------------------------------------------------------- 4.9 REPORTS */

test("REPORT-01 first paint", async ({ page }) => {
  await go(page, "/content/reports", 2000);
  await shot(page, "REPORT-01", "/content/reports", "首屏（含日期区间）", "D2", "打开");
});

test("REPORT-02 date range focus", async ({ page }) => {
  await go(page, "/content/reports", 2000);
  await page.locator('input[type="date"]').first().focus();
  await page.waitForTimeout(600);
  await shot(page, "REPORT-02", "/content/reports", "日期区间选择器", "I2", "聚焦起始日期",
    "源码无比对弹层：为两个原生 date input 的 fieldset，无「展开」动作");
});

test("REPORT-03 strategy drawer", async ({ page }) => {
  await go(page, "/content/reports", 2000);
  const b = page.getByRole("button", { name: "沉淀方向" }).first();
  if (await b.count()) {
    await b.click();
    await page.waitForTimeout(1800);
    await shot(page, "REPORT-03", "/content/reports", "策略调整抽屉", "I3", "点「沉淀方向」", "仅打开，未保存");
  } else {
    await shot(page, "REPORT-03", "/content/reports", "策略调整抽屉", "I3", "点「沉淀方向」",
      "无「沉淀方向」按钮：当前区间无可复盘行");
  }
});

test("REPORT-04 empty range", async ({ page }) => {
  await go(page, "/content/reports", 1800);
  const d = page.locator('input[type="date"]');
  await d.first().fill("2020-01-01");
  await d.nth(1).fill("2020-01-02");
  await page.waitForTimeout(2200);
  await shot(page, "REPORT-04", "/content/reports", "空区间无数据态", "D1", "区间改到 2020-01-01..02", "天然空：该区间 0 条");
});

test("REPORT-06 metric values", async ({ page }) => {
  await go(page, "/content/reports", 2200);
  await shot(page, "REPORT-06", "/content/reports", "图表/指标数值溢出或空值", "V0", "默认 30 天区间",
    "无图表库（源码确认）；关注 - 空值占位与金额格式");
});

test("REPORT-08 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/reports/prediction-vs-actual**");
  await go(page, "/content/reports", 2000);
  await shot(page, "REPORT-08", "/content/reports", "请求失败态", "D4", "阻断 reports", "人为注入（503），非真实故障");
});

/* -------------------------------------------------------------------- 4.10 SIM */

test("SIM-01 first paint", async ({ page }) => {
  await go(page, "/content/strategy-simulations", 2000);
  await shot(page, "SIM-01", "/content/strategy-simulations", "首屏列表", "D3", "打开");
});

test("SIM-02 empty", async ({ page }) => {
  await go(page, "/content/strategy-simulations", 1800);
  await page.getByPlaceholder("搜索标题或内容").fill("zzz-no-match");
  await page.waitForTimeout(1800);
  await shot(page, "SIM-02", "/content/strategy-simulations", "空态", "D1", "搜索无匹配",
    "源码文案为「当前范围暂无创作内容」/「当前范围暂无可排序的创作内容」——与底稿「当前范围暂无可用创作对象」不符");
});

test("SIM-04 simulation result", async ({ page }) => {
  await go(page, "/content/strategy-simulations", 1800);
  const sel = page.locator("select").first();
  const opts = await sel.locator("option").evaluateAll((os) =>
    os.map((o) => ({ v: (o as HTMLOptionElement).value, t: o.textContent ?? "" })),
  );
  const sparse = opts.find((o) => o.t.includes("acceptance-sim02"));
  if (sparse) {
    await sel.selectOption(sparse.v);
    await page.waitForTimeout(2500);
  }
  const c = page.getByRole("button", { name: /acceptance-sim02-1789970000-creation/ }).first();
  if (await c.count()) {
    await c.click();
    await page.waitForTimeout(2500);
  }
  await shot(page, "SIM-04", "/content/strategy-simulations", "仿真结果（含失败 verdict）", "V3", "选有评审记录的商品与创作",
    "源码无展开/收起：结果内联渲染；该创作评审记录 status=failed");
});

test("SIM-05 content type label", async ({ page }) => {
  await go(page, "/content/strategy-simulations", 2000);
  const labels = await page.locator('[data-testid="creation-type-label"]').allTextContents();
  await shot(page, "SIM-05", "/content/strategy-simulations", "中文内容类型映射", "V4", "列表内容类型标签",
    `实测标签=${JSON.stringify(labels.slice(0, 8))}`);
});

test("SIM-06 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/creations?**");
  await go(page, "/content/strategy-simulations", 2200);
  await shot(page, "SIM-06", "/content/strategy-simulations", "请求失败态", "D4", "阻断初始 creations 加载", "人为注入（503），非真实故障");
});

/* ---------------------------------------------------------------- 4.11 PUBLISH */

test("PUBLISH-01 available tab", async ({ page }) => {
  await go(page, "/content/publish", 2200);
  await shot(page, "PUBLISH-01", "/content/publish", "可用内容 Tab", "D2", "默认");
});

test("PUBLISH-02 history tab", async ({ page }) => {
  await go(page, "/content/publish", 2200);
  await page.getByRole("button", { name: "发布历史" }).click();
  await page.waitForTimeout(1800);
  await shot(page, "PUBLISH-02", "/content/publish", "发布历史 Tab", "I3", "切 Tab");
});

test("PUBLISH-03 evidence drawer", async ({ page }) => {
  await go(page, "/content/publish", 2200);
  await page.getByRole("button", { name: "发布历史" }).click();
  await page.waitForTimeout(1800);
  const b = page.getByRole("button", { name: "证据" }).first();
  if (await b.count()) {
    await b.click();
    await page.waitForTimeout(1500);
    await shot(page, "PUBLISH-03", "/content/publish", "证据抽屉", "I3", "历史 Tab 点「证据」", "仅打开");
  } else {
    await shot(page, "PUBLISH-03", "/content/publish", "证据抽屉", "I3", "历史 Tab 点「证据」", "无「证据」按钮（历史为空或无执行记录）");
  }
});

test("PUBLISH-06 manual metrics dialog", async ({ page }) => {
  await go(page, "/content/publish", 2200);
  await page.getByRole("button", { name: "发布历史" }).click();
  await page.waitForTimeout(1800);
  const b = page.getByRole("button", { name: "手工累计表现" }).first();
  if (await b.count()) {
    await b.click();
    await page.waitForTimeout(1500);
    await shot(page, "PUBLISH-06", "/content/publish", "手填指标弹窗", "F0", "历史 Tab 点「手工累计表现」", "仅打开，未保存");
  } else {
    await shot(page, "PUBLISH-06", "/content/publish", "手填指标弹窗", "F0", "历史 Tab 点「手工累计表现」",
      "触发控件未渲染：需 external.status ∈ {user_confirmed_sent, completed} 且指标目录可用");
  }
});

test("PUBLISH-08 empty available", async ({ page }) => {
  await go(page, "/content/publish", 2400);
  await shot(page, "PUBLISH-08", "/content/publish", "空态「暂无可发布内容」", "D1", "可用内容 Tab",
    "天然空：4 条 job 均已 confirmed 且有执行记录，故不在可用列表");
});

test("PUBLISH-09 no verified platform account", async ({ page }) => {
  await go(page, "/content/publish", 2400);
  await shot(page, "PUBLISH-09", "/content/publish", "平台账号未授权态", "V2", "可用内容 Tab",
    "天然态：6 个平台账号全部 verification_status=unverified / last_verified_at=null");
});

test("PUBLISH-12 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/publish/jobs?**");
  await go(page, "/content/publish", 2200);
  await shot(page, "PUBLISH-12", "/content/publish", "请求失败态", "D4", "阻断 publish/jobs", "人为注入（503），非真实故障");
});

/* ------------------------------------------------- 4.12 TOPIC / ARTICLE / SCRIPT */

const STUDIOS = [
  { pfx: "TOPIC", route: "/content/topic", h: "选题策略工作室", ta: "textarea[aria-label='创意切入选题']", gen: /生成选题/ },
  { pfx: "ARTICLE", route: "/content/article", h: "图文创作工作室", ta: "[data-testid='article-topic-input']", gen: /一键生成结构化图文/ },
  { pfx: "SCRIPT", route: "/content/script", h: "脚本创作工作室", ta: "[data-testid='script-topic-input']", gen: /一键批量生成分镜脚本/ },
] as const;

for (const s of STUDIOS) {
  test(`${s.pfx}-01 empty form`, async ({ page }) => {
    await go(page, s.route, 2000);
    await shot(page, `${s.pfx}-01`, s.route, "首屏空表单", "F0", "打开");
  });

  test(`${s.pfx}-02 filled text`, async ({ page }) => {
    await go(page, s.route, 2000);
    await page.locator(s.ta).fill("围绕咖啡豆风味与办公室场景，写一组有具体场景细节的内容");
    await page.waitForTimeout(800);
    await shot(page, `${s.pfx}-02`, s.route, "填入文字", "F1", "在主题输入框填入文字", "仅填表，未提交");
  });

  test(`${s.pfx}-04 disabled submit on empty`, async ({ page }) => {
    await go(page, s.route, 2000);
    const btn = page.getByRole("button", { name: s.gen }).first();
    const dis = await btn.isDisabled().catch(() => null);
    await shot(page, `${s.pfx}-04`, s.route, "校验失败（空输入）", "F3", "空表单直接观察提交按钮",
      `源码无校验错误文案，空输入仅表现为按钮 disabled；实测 disabled=${dis}`);
  });
}

test("SCRIPT-09 batch toggle", async ({ page }) => {
  await go(page, "/content/script", 2000);
  const t = page.locator("[data-testid='script-batch-mode-toggle']");
  const before = await t.isChecked().catch(() => null);
  if (before === true) await t.uncheck().catch(() => {});
  await page.waitForTimeout(700);
  await shot(page, "SCRIPT-09", "/content/script", "批量仿真开关（关）", "I4", "取消勾选「开启批量预测与效果估算」",
    `默认勾选（script 默认开）=${before}；ARTICLE-09 不存在（开关仅 mode==="script" 渲染）`);
});

/* ------------------------------------------------------------------ 4.13 IMAGE */

test("IMAGE-01 brief mode", async ({ page }) => {
  await go(page, "/content/image", 2200);
  await shot(page, "IMAGE-01", "/content/image", "brief 模式（简述配图）", "D2", "默认");
});

test("IMAGE-03 generation history queue", async ({ page }) => {
  await go(page, "/content/image", 1800);
  const sel = page.locator("select").first();
  const opts = await sel.locator("option").evaluateAll((os) =>
    os.map((o, i) => ({ i, t: o.textContent ?? "" })),
  );
  const rich = opts.find((o) => o.t.includes("云砚冷萃"));
  if (rich) {
    await sel.selectOption({ index: rich.i });
    await page.waitForLoadState("networkidle").catch(() => {});
    await page.waitForTimeout(3000);
  }
  const st = await page.evaluate(() => {
    const t = (e: Element) => (e.textContent ?? "").trim();
    const labels = [...document.querySelectorAll("body *")]
      .filter((e) => e.children.length === 0)
      .map(t)
      .filter((x) => /^(已完成|生成失败|生成中|排队中|等待生成)$/.test(x));
    const imgs = [...document.querySelectorAll("img")].filter((i) => (i as HTMLImageElement).naturalWidth > 0);
    return { statusLabels: [...new Set(labels)], loadedImgs: imgs.length };
  });
  await shot(page, "IMAGE-03", "/content/image", "生成队列（近期图片）", "V4", "切到有生成记录的商品",
    `实测状态标签=${JSON.stringify(st.statusLabels)} 成功加载图=${st.loadedImgs}；进行中/失败变体需 POST 生成，本轮不可达`);
});

test("IMAGE-02 poster mode", async ({ page }) => {
  await go(page, "/content/image", 2200);
  await page.getByRole("button", { name: "模板海报" }).click();
  await page.waitForTimeout(1500);
  await shot(page, "IMAGE-02", "/content/image", "poster 模式（模板海报）", "I3", "点「模板海报」",
    "模式为页内状态，无 query 参数");
});

test("IMAGE-04 generated images render", async ({ page }) => {
  await go(page, "/content/image", 1800);
  const sel = page.locator("select").first();
  const opts = await sel.locator("option").evaluateAll((os) =>
    os.map((o, i) => ({ i, t: o.textContent ?? "" })),
  );
  const rich = opts.find((o) => o.t.includes("云砚冷萃"));
  if (rich) {
    await sel.selectOption({ index: rich.i });
    await page.waitForLoadState("networkidle").catch(() => {});
    await page.waitForTimeout(3000);
  }
  const imgs = await page.evaluate(() =>
    [...document.querySelectorAll("img")]
      .filter((i) => (i as HTMLElement).offsetParent !== null)
      .map((i) => ({ src: (i.getAttribute("src") ?? "").slice(0, 64), nw: (i as HTMLImageElement).naturalWidth }))
      .filter((x) => x.nw > 0),
  );
  await shot(page, "IMAGE-04", "/content/image", "生成图渲染", "D2", "切换到有生成记录的商品",
    `实测加载成功图片 ${imgs.length} 张；ISSUE-051 未复现（/uploads/* 经 3005 返回 200）`);
});

test("IMAGE-05 broken image fallback", async ({ page }) => {
  // 404 (not abort): the app keys its fallback off a completed load failure.
  await page.route("**/uploads/**", (r) =>
    r.fulfill({ status: 404, headers: { "cache-control": "no-store" }, body: "" }),
  );
  await page.route("**/thumbnail**", (r) =>
    r.fulfill({ status: 404, headers: { "cache-control": "no-store" }, body: "" }),
  );
  await go(page, "/content/image", 1800);
  const sel = page.locator("select").first();
  const opts = await sel.locator("option").evaluateAll((os) =>
    os.map((o, i) => ({ i, t: o.textContent ?? "" })),
  );
  const rich = opts.find((o) => o.t.includes("云砚冷萃"));
  if (rich) {
    await sel.selectOption({ index: rich.i });
    await page.waitForTimeout(3500);
  }
  const st = await page.evaluate(() => {
    const imgs = [...document.querySelectorAll("img")];
    const leaves = [...document.querySelectorAll("body *")]
      .filter((e) => e.children.length === 0)
      .map((e) => (e.textContent ?? "").trim());
    return {
      imgs: imgs.length,
      broken: imgs.filter((i) => i.complete && i.naturalWidth === 0).length,
      fallback: [...new Set(leaves.filter((x) => /图片暂不可预览|图片还在生成中|任务状态|预览暂不可用/.test(x)))],
    };
  });
  await shot(page, "IMAGE-05", "/content/image", "图裂兜底", "D5", "对 /uploads/** 与缩略图返回 404",
    `人为注入（404，非 abort），非真实故障；实测 img=${st.imgs} 破损=${st.broken} 兜底文案=${JSON.stringify(st.fallback)}`);
});

test("IMAGE-06 empty canvas", async ({ page }) => {
  await go(page, "/content/image", 1800);
  const sel = page.locator("select").first();
  const opts = await sel.locator("option").evaluateAll((os) =>
    os.map((o, i) => ({ i, t: o.textContent ?? "" })),
  );
  const sparse = opts.find((o) => o.t.includes("acceptance-sim02"));
  if (sparse) {
    await sel.selectOption({ index: sparse.i });
    await page.waitForTimeout(2500);
  }
  await shot(page, "IMAGE-06", "/content/image", "空态", "D1", "切到无素材/无历史商品", "天然空：该商品 0 素材 0 生成记录");
});

test("IMAGE-07 disabled submit", async ({ page }) => {
  await go(page, "/content/image", 2200);
  const btn = page.getByRole("button", { name: /一键绘制高保真原创配图|正在绘制/ }).first();
  const dis = await btn.isDisabled().catch(() => null);
  await shot(page, "IMAGE-07", "/content/image", "提交禁用（非提交中变体）", "V6", "空画面描述下观察提交按钮",
    `实测 disabled=${dis}；「提交中」变体需 POST 生成，本轮不可达`);
});

test("IMAGE-09 request failure", async ({ page }) => {
  await failRoute(page, "**/api/v1/image-jobs**");
  await go(page, "/content/image", 2500);
  await shot(page, "IMAGE-09", "/content/image", "请求失败态", "D4", "阻断 image-jobs", "人为注入（503），非真实故障；注意 page_size>20 时后端本身即 500");
});

/* --------------------------------------------------------------- 4.14 RETIRED */

test("PROP-01 retired notice", async ({ page }) => {
  await go(page, "/content/proposals", 1500);
  await shot(page, "PROP-01", "/content/proposals", "方案管理退场说明", "D2", "打开");
});

test("PROP-02 jump to workshop", async ({ page }) => {
  await go(page, "/content/proposals", 1500);
  await page.getByRole("link", { name: /前往内容工坊/ }).click();
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(1500);
  await shot(page, "PROP-02", "/content/proposals", "跳转 /content", "I0", "点「前往内容工坊」");
});

test("VID-01 excluded notice", async ({ page }) => {
  await go(page, "/content/videos", 1500);
  await shot(page, "VID-01", "/content/videos", "视频生成已排除说明", "D2", "打开");
});

test("VID-02 jump to script studio", async ({ page }) => {
  await go(page, "/content/videos", 1500);
  await page.getByRole("link", { name: /继续脚本创作/ }).click();
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(1800);
  await shot(page, "VID-02", "/content/videos", "跳转 /content/script", "I0", "点「继续脚本创作」");
});
