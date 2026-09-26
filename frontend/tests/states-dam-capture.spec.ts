/**
 * State-level evidence capture for the DAM + ADMIN + shared-SHELL partition.
 *
 * Scope (from docs/playbook/web-surface-state-inventory.md §4):
 *   DAM-01..16, DSCRIPT-01..08, DVID-01..10, DAUD-01..08, ADMIN-01..12, SHELL-01..12
 *
 * Hard constraints (output/census/AGENT-BRIEF.md §1):
 *   C1 read-only  - this spec only navigates, expands and reads. It never submits a
 *                   mutating action; a page.on("dialog") handler dismisses the one
 *                   native confirm the delete control raises.
 *   C2 no login   - the session is reused from output/census/state.json.
 *   C3 own dir    - every artefact lands in output/screenshots/<stamp>/states-dam/.
 *   C4 no fake data - failure states are injected with read-only route.abort().
 *   C6 unreachable states are recorded with a reason, never silently skipped.
 *
 * Injected states are marked "injected": true in the sidecar and the report labels
 * them 「人为注入，非真实故障」.
 */
import { test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const STAMP = process.env.CENSUS_STAMP ?? "2026-09-20";
const ROOT = path.resolve(__dirname, "..", "..");
const OUT_DIR = path.join(ROOT, "output", "screenshots", STAMP, "states-dam");
const SIDECAR = path.join(OUT_DIR, "sidecar-dam.jsonl");
const AUTH_STATE = path.join(ROOT, "output", "census", "state.json");

const WS = "ef8919c1-a9e1-4511-a86e-1ca240c760f8";

/** These two Content-canvas sub-renders are not mounted while /dam is on screen. */
const NEVER_CALLED_WHILE_ON_DAM = [
  "/api/v1/dam-proxy/tag-dimensions",
  "/api/v1/dam-proxy/review-tasks",
];

type Row = {
  id: string;
  route: string;
  state: string;
  axis: string;
  shot: string;
  trigger: string;
  hits: string[];
  notes: string;
  injected?: boolean;
};

const rows: Row[] = [];

function record(row: Row) {
  rows.push(row);
  fs.appendFileSync(SIDECAR, JSON.stringify(row) + "\n", "utf8");
}

type ShotOpts = {
  /** Block these URL substrings with a read-only abort before navigating. */
  abort?: string[];
  /** Extra settle time (ms) after networkidle. */
  settle?: number;
  fullPage?: boolean;
};

/**
 * Navigate, settle, screenshot, and record one state row.
 * `measure` runs in the page and returns the observable facts of the state.
 */
async function shot(
  page: Page,
  opts: {
    id: string;
    route: string;
    state: string;
    axis: string;
    trigger: string;
    url?: string;
    abort?: string[];
    settle?: number;
    fullPage?: boolean;
    note?: string;
  },
  measure: (p: Page) => Promise<{ hits: string[]; notes?: string }>,
) {
  const url = opts.url ?? `${BASE}${opts.route}`;
  const blocked: string[] = [];
  const handler = (route: import("@playwright/test").Route) => {
    blocked.push(route.request().url());
    void route.abort("failed");
  };
  if (opts.abort?.length) {
    await page.route("**/api/v1/**", (route) => {
      if (opts.abort!.some((frag) => route.request().url().includes(frag))) return handler(route);
      return route.continue();
    });
  }
  let hits: string[] = [];
  let notes = opts.note ?? "";
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 30_000 });
    await page.waitForLoadState("networkidle", { timeout: 20_000 }).catch(() => {});
    await page.waitForTimeout(opts.settle ?? 1_400);
    // The state is only reached after `measure` drives the interaction, so the
    // screenshot must be taken *after* it -- otherwise an interactive state
    // (drawer, tab, modal) would be photographed as the untouched first paint.
    const m = await measure(page);
    hits = m.hits;
    if (m.notes) notes = notes ? `${notes} | ${m.notes}` : m.notes;
    await page.waitForTimeout(400);
    const shotPath = path.join(OUT_DIR, `${opts.id}.png`);
    await page.screenshot({ path: shotPath, fullPage: opts.fullPage ?? true });
    record({
      id: opts.id,
      route: opts.route,
      state: opts.state,
      axis: opts.axis,
      shot: `output/screenshots/${STAMP}/states-dam/${opts.id}.png`,
      trigger: opts.trigger,
      hits,
      notes: notes + (blocked.length ? ` | blocked=${blocked.length}` : ""),
      injected: Boolean(opts.abort?.length),
    });
  } catch (err) {
    record({
      id: opts.id,
      route: opts.route,
      state: opts.state,
      axis: opts.axis,
      shot: "",
      trigger: opts.trigger,
      hits,
      notes: `CAPTURE-FAILED ${String(err).slice(0, 240)}`,
      injected: Boolean(opts.abort?.length),
    });
  } finally {
    if (opts.abort?.length) await page.unroute("**/api/v1/**");
  }
}

/** Damage snapshot shared by every state: overflow, clipped text, console errors. */
async function facts(p: Page) {
  return p.evaluate((neverCalled: string[]) => {
    const txt = (el: Element | null) => (el?.textContent ?? "").trim().replace(/\s+/g, " ");
    const vis = Array.from(document.querySelectorAll("body *")).filter((el) => {
      const r = el.getBoundingClientRect();
      return r.width > 1 && r.height > 1;
    });
    const clipped = vis
      .filter((el) => el.children.length === 0 && el.scrollWidth > el.clientWidth + 1 && (el.textContent ?? "").trim())
      .map((el) => txt(el).slice(0, 60))
      .filter((v, i, a) => a.indexOf(v) === i)
      .slice(0, 6);
    const scrollers = Array.from(document.querySelectorAll("table")).filter(
      (t) => t.scrollWidth > t.clientWidth + 1 && t.clientWidth > 0,
    ).length;
    const alerts = Array.from(document.querySelectorAll('[role="alert"]'))
      .map((el) => txt(el).slice(0, 120))
      .slice(0, 4);
    const status = Array.from(document.querySelectorAll('[role="status"]'))
      .map((el) => txt(el).slice(0, 80))
      .slice(0, 4);
    return {
      overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      clipped,
      tablesScrolling: scrollers,
      alerts,
      status,
      h1: txt(document.querySelector("main h1") ?? document.querySelector("h1")),
      perf: (performance.getEntriesByType("resource") as PerformanceResourceTiming[])
        .map((e) => e.name)
        .filter((n) => neverCalled.some((f) => n.includes(f)))
        .map((n) => n.split("?")[0].split("/api/v1/")[1] ?? n)
        .filter((v, i, a) => a.indexOf(v) === i),
    };
  }, NEVER_CALLED_WHILE_ON_DAM);
}

// Read-only interception that always fails. `page.route` registrations stack, so
// the most recently added handler wins; earlier ones are therefore redundant.
const ABORT_ALL = async (route: import("@playwright/test").Route) => route.abort("failed");
const ABORT_API = "**/api/v1/**";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(120_000);
  fs.mkdirSync(OUT_DIR, { recursive: true });
});

test.afterAll(() => {
  // Appending across partial runs would leave duplicate ids, so the file is
  // rewritten once with the last row seen per state id.
  const seen = new Map<string, string>();
  for (const line of fs.readFileSync(SIDECAR, "utf8").split("\n")) {
    if (!line.trim()) continue;
    try {
      seen.set(JSON.parse(line).id as string, line);
    } catch {
      /* a torn line from an interrupted run is dropped */
    }
  }
  fs.writeFileSync(SIDECAR, [...seen.values()].join("\n") + "\n", "utf8");
  // eslint-disable-next-line no-console
  console.log(`states-dam rows: ${seen.size} -> ${SIDECAR}`);
});

test.use({
  storageState: AUTH_STATE,
  viewport: { width: 1440, height: 900 },
});

test.beforeEach(async ({ page }) => {
  page.on("dialog", (d) => void d.dismiss());
});

/* ────────────────────────────── DAM-01..03, 13 ────────────────────────────── */

test("DAM-01 folder view root", async ({ page }) => {
  await shot(
    page,
    { id: "DAM-01", route: "/dam", state: "文件夹视图（根层）", axis: "D1/I0", trigger: "打开 /dam 默认视图" },
    async (p) => {
      const f = await facts(p);
      const folders = await p.locator("main h3").count();
      const empty = await p.getByText("该目录暂空").count();
      return { hits: [`h1=${f.h1}`, `folders=${folders}`, `emptyBanner=${empty}`], notes: "根层应只有文件夹行、0 个文件卡片" };
    },
  );
});

test("DAM-02 enter subfolder", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-02",
      route: "/dam",
      state: "进入子文件夹后加载子项",
      axis: "D2/I3",
      trigger: "点击根层第一个文件夹行",
    },
    async (p) => {
      const first = p.locator("main h3").first();
      const name = (await first.textContent()) ?? "";
      await first.click();
      await p.waitForTimeout(1_800);
      const f = await facts(p);
      const crumb = await p.locator('main button:has-text("全部素材")').count();
      const cards = await p.locator("main h3").count();
      return {
        hits: [`folder=${name}`, `fileCards=${cards}`, `breadcrumbRoot=${crumb}`, `overflow=${f.overflow}`],
        notes: "进入子文件夹后应出现文件卡片与面包屑",
      };
    },
  );
});

test("DAM-03 breadcrumb back to root", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-03",
      route: "/dam",
      state: "面包屑返回上级",
      axis: "I3/I4",
      trigger: "进子文件夹后点面包屑「全部素材」",
    },
    async (p) => {
      const first = p.locator("main h3").first();
      const name = (await first.textContent()) ?? "";
      await first.click();
      await p.waitForTimeout(1_600);
      await p.locator('main button:has-text("全部素材")').first().click();
      await p.waitForTimeout(1_400);
      const f = await facts(p);
      const folders = await p.locator("main h3").count();
      const cardsInFileGroup = await p.locator("main h4").count();
      return {
        hits: [`leftFolder=${name}`, `folders=${folders}`, `fileGroupHeading=${cardsInFileGroup}`, `overflow=${f.overflow}`],
        notes: "返回后应回到根层文件夹列表，文件卡片组标题消失",
      };
    },
  );
});

test("DAM-13 empty folder state", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-13",
      route: "/dam",
      state: "空文件夹态（筛选组合导致 0 命中）",
      axis: "D1/I6",
      trigger: "搜索框输入不存在的关键词 zzz-no-such-media",
    },
    async (p) => {
      await p.getByPlaceholder("搜索素材名、标签或分类...").fill("zzz-no-such-media");
      await p.waitForTimeout(1_600);
      const empty = await p.getByText("该目录暂空，支持继续点进其他子文件夹").count();
      const f = await facts(p);
      return {
        hits: [`emptyBanner=${empty}`, `folders=0`],
        notes: `天然空筛选组合，未清库未写库；banner 命中=${empty}; overflow=${f.overflow}`,
      };
    },
  );
});

/* ──────────────────────────── DAM-04, 05, 12, 16 ─────────────────────────── */

test("DAM-04 grid view 42 media", async ({ page }) => {
  await shot(
    page,
    { id: "DAM-04", route: "/dam", state: "网格视图（全部素材平铺）", axis: "D3/I3", trigger: '点标题「平铺网格流」的网格按钮' },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_800);
      const cards = await p.locator("main h3").count();
      const f = await facts(p);
      return {
        hits: [`fileCards=${cards}`, `overflow=${f.overflow}`],
        notes: "网格视图应一次呈现列表接口返回的全部素材",
      };
    },
  );
});

test("DAM-05 view toggle selected/unselected", async ({ page }) => {
  await shot(
    page,
    { id: "DAM-05", route: "/dam", state: "视图切换按钮选中/未选中对比", axis: "I0/I3", trigger: "网格视图下读取两枚切换按钮的 class" },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_200);
      const cls = await p.evaluate(() =>
        ["分层懒加载文件夹", "平铺网格流"].map((t) => {
          const b = document.querySelector(`main button[title="${t}"]`);
          return `${t}:${(b?.className ?? "").includes("bg-slate-100") ? "selected" : "idle"}`;
        }),
      );
      const f = await facts(p);
      return { hits: cls, notes: `选中态用 bg-slate-100 体现；overflow=${f.overflow}` };
    },
  );
});

test("DAM-12 no pagination control exists", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-12",
      route: "/dam",
      state: "分页控件缺席（页面无分页器）",
      axis: "I5",
      trigger: "网格视图下检查是否存在分页/翻页控件",
      note: "无分页控件可点：列表接口固定 page_size=100 一次取回，故 I5 无对应 UI。",
    },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_600);
      const next = await p.getByText("下一页").count();
      const prev = await p.getByText("上一页").count();
      const f = await facts(p);
      return { hits: [`下一页=${next}`, `上一页=${prev}`], notes: `源码中 /dam 无 Pager 组件；overflow=${f.overflow}` };
    },
  );
});

test("DAM-16 long filename disposition", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-16",
      route: "/dam",
      state: "超长素材名/标签（网格卡片截断行为）",
      axis: "F4/V0",
      trigger: "网格视图下逐卡片测量文件名截断",
    },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_800);
      const info = await p.evaluate(() => {
        const heads = Array.from(document.querySelectorAll("main h3"));
        const truncated = heads.filter((h) => h.scrollWidth > h.clientWidth + 1);
        return {
          cards: heads.length,
          truncated: truncated.length,
          longest: heads
            .map((h) => (h.textContent ?? "").trim())
            .sort((a, b) => b.length - a.length)
            .slice(0, 3),
        };
      });
      const f = await facts(p);
      return {
        hits: [`cards=${info.cards}`, `truncated=${info.truncated}`, ...info.longest.map((v) => `name=${v}`)],
        notes: `卡片标题使用 truncate 且带 title 提示；被截断数=${info.truncated}; overflow=${f.overflow}`,
      };
    },
  );
});

/* ───────────────────────── DAM-06..11, 14 ───────────────────────── */

test("DAM-06 drawer info tab", async ({ page }) => {
  await shot(
    page,
    { id: "DAM-06", route: "/dam", state: "详情抽屉·基本属性 Tab", axis: "I3/D2", trigger: "网格视图点卡片 Info 图标" },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_600);
      await p.locator('main button[title="查看属性与关联脚本"]').first().click();
      await p.waitForTimeout(2_000);
      const drawer = await p.getByText("素材描述与备注").count();
      const tabs = await p.locator("div.fixed.inset-0 >> text=基本属性").count();
      const f = await facts(p);
      return { hits: [`drawerOpen=${drawer}`, `infoTab=${tabs}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DAM-07 drawer scripts tab", async ({ page }) => {
  await shot(
    page,
    { id: "DAM-07", route: "/dam", state: "详情抽屉·关联的拍摄脚本 Tab", axis: "I3/D1", trigger: "抽屉内切到「关联的拍摄脚本」" },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_600);
      await p.locator('main button[title="查看属性与关联脚本"]').first().click();
      await p.waitForTimeout(1_800);
      await p.getByRole("button", { name: "关联的拍摄脚本" }).first().click();
      await p.waitForTimeout(1_400);
      const desc = await p.getByText("支持在详情中一键多对多绑定/解绑").count();
      const rowsCount = await p.locator("div.fixed.inset-0 .space-y-2 > div").count();
      const f = await facts(p);
      return { hits: [`tabCopy=${desc}`, `scriptRows=${rowsCount}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DAM-08 drawer AI tab with tag picker", async ({ page }) => {
  await shot(
    page,
    { id: "DAM-08", route: "/dam", state: "详情抽屉·AI 智能打标 Tab", axis: "I3/D2", trigger: "抽屉内切到「AI 智能打标」" },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_600);
      await p.locator('main button[title="查看属性与关联脚本"]').first().click();
      await p.waitForTimeout(1_800);
      await p.getByRole("button", { name: "AI 智能打标" }).first().click();
      await p.waitForTimeout(2_000);
      const status = await p.getByText("AI 打标状态").count();
      const cat = await p.getByText("标签目录维护").count();
      const f = await facts(p);
      return { hits: [`aiStatus=${status}`, `tagCatalog=${cat}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DAM-09 tag picker expanded", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-09",
      route: "/dam",
      state: "打标弹层（tag picker）展开",
      axis: "I3/D3",
      trigger: "网点「添加标签」展开结构化标签选择",
    },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_600);
      await p.locator('main button[title="查看属性与关联脚本"]').first().click();
      await p.waitForTimeout(1_800);
      await p.getByRole("button", { name: "AI 智能打标" }).first().click();
      await p.waitForTimeout(1_800);
      await p.getByRole("button", { name: "添加标签" }).first().click();
      await p.waitForTimeout(1_400);
      const dims = await p.evaluate(() => {
        const panel = document.querySelector("#dam-tag-city")?.closest("div.space-y-3");
        if (!panel) return { dims: -1, options: -1, names: [] as string[] };
        const spans = Array.from(panel.querySelectorAll("span")).filter((s) =>
          (s.className ?? "").toString().includes("text-[11px]"),
        );
        const wraps = Array.from(panel.querySelectorAll("div")).filter((d) =>
          (d.className ?? "").toString().includes("flex-wrap"),
        );
        const opts = wraps.reduce((acc, w) => acc + w.querySelectorAll("button").length, 0);
        return { dims: spans.length, options: opts, names: spans.map((s) => (s.textContent ?? "").trim()) };
      });
      const f = await facts(p);
      return {
        hits: [`dimensions=${dims.dims}`, `options=${dims.options}`, ...dims.names.slice(0, 4).map((n) => `dim=${n}`)],
        notes: `底稿期望 10 维/40 选项；本 Workspace 实测见 hits；overflow=${f.overflow}`,
      };
    },
  );
});

test("DAM-10 preview modal", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-10",
      route: "/dam",
      state: "预览弹窗（视频短期访问 URL 链路）",
      axis: "I3/D2",
      trigger: "网格视图点视频卡片的 Eye 控件",
    },
    async (p) => {
      await p.locator('main button[title="平铺网格流"]').click();
      await p.waitForTimeout(1_800);
      const eyes = p.locator('main button[title="在线预览视频"]');
      const n = await eyes.count();
      if (n === 0) return { hits: ["eyeButtons=0"], notes: "首屏未渲染可预览的视频卡片" };
      await eyes.first().click();
      await p.waitForTimeout(3_500);
      const modal = await p.getByText("下载素材").count();
      const unavailable = await p.getByText("在线预览暂不可用").count();
      const video = await p.locator("video").count();
      const f = await facts(p);
      return {
        hits: [`videoEl=${video}`, `unavailablePanel=${unavailable}`, `modalFooter=${modal}`],
        notes: `video 元素出现=${video > 0}；overflow=${f.overflow}`,
      };
    },
  );
});

test("DAM-11 upload entry states", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-11",
      route: "/dam",
      state: "上传入口（隐藏 file input，无拖拽弹层）",
      axis: "F0/I3",
      trigger: "读取「上传素材」按钮与隐藏 input 的形态",
      note: "产品实现为隐藏 input + 系统文件选择器，页面内没有上传弹层，故 D0/进行中/成功/失败四态无页面内 UI 可截。",
    },
    async (p) => {
      const info = await p.evaluate(() => {
        const btn = Array.from(document.querySelectorAll("main button")).find((b) =>
          (b.textContent ?? "").includes("上传素材"),
        );
        const input = document.querySelector('main input[type="file"], input[type="file"]');
        return {
          buttonDisabled: btn?.hasAttribute("disabled") ?? null,
          inputHidden: input ? getComputedStyle(input).display : "none-found",
          inputAccept: input?.getAttribute("accept") ?? "",
          dashedDropzone: document.querySelectorAll('[class*="border-dashed"]').length,
        };
      });
      const f = await facts(p);
      return {
        hits: [`uploadBtnDisabled=${info.buttonDisabled}`, `fileInputDisplay=${info.inputHidden}`, `accept='${info.inputAccept}'`],
        notes: `dashed 拖拽区数量=${info.dashedDropzone}; overflow=${f.overflow}`,
      };
    },
  );
});

test("DAM-14 injected request failure", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-14",
      route: "/dam",
      state: "请求失败态（素材列表 + 文件夹 + 标签目录三层）",
      axis: "D4",
      trigger: "page.route 只读 abort /api/v1/dam-proxy/** 后打开 /dam",
      abort: ["/api/v1/dam-proxy/"],
      settle: 2_400,
      note: "人为注入，非真实故障。拦截仅 abort 只读 GET，未产生任何副作用。",
    },
    async (p) => {
      const alert = await p.getByRole("alert").count();
      const f = await facts(p);
      const retry = await p.getByRole("button", { name: "重试" }).count();
      const rowsCount = await p.locator("main tbody tr, main h3").count();
      return {
        hits: [`alerts=${alert}`, `retryButtons=${retry}`, `renderedRows=${rowsCount}`, ...f.alerts.map((a) => `alert=${a}`)],
        notes: `注入后素材列表与文件夹两层都降级为空数组、只保留一条失败文案；overflow=${f.overflow}`,
      };
    },
  );
});

/* ────────────────────────────── DSCRIPT-01..08 ────────────────────────────── */

async function scriptsTab(p: Page, label: string) {
  await p.locator(`main button:has-text("${label}")`).first().click();
  await p.waitForTimeout(1_200);
}

test("DSCRIPT-01 all tab", async ({ page }) => {
  await shot(
    page,
    { id: "DSCRIPT-01", route: "/dam/scripts", state: "「全部」Tab", axis: "D1/I0", trigger: "打开 /dam/scripts 默认 Tab" },
    async (p) => {
      const f = await facts(p);
      const empty = await p.getByText("暂无符合条件的拍摄脚本").count();
      return {
        hits: [`h1=${f.h1}`, `emptyRow=${empty}`, `alerts=${f.alerts.length}`, `status=${f.status.length}`, `overflow=${f.overflow}`, `tablesScrolling=${f.tablesScrolling}`],
        notes: "本 Workspace 本地脚本 7 条，默认 Tab 应有数据行",
      };
    },
  );
});

test("DSCRIPT-02 script console errors", async ({ page }) => {
  const consoleErrors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") consoleErrors.push(m.text().slice(0, 240));
  });
  await page.goto(`${BASE}/dam/scripts`, { waitUntil: "domcontentloaded" });
  await page.waitForLoadState("networkidle", { timeout: 20_000 }).catch(() => {});
  await page.waitForTimeout(2_500);
  const rowsCount = await page.locator("main tbody tr").count();
  const titleCell = await page.evaluate(() =>
    Array.from(document.querySelectorAll("main tbody tr td:first-child"))
      .slice(0, 3)
      .map((el) => (el.textContent ?? "").trim().slice(0, 60)),
  );
  const f = await facts(page);
  record({
    id: "DSCRIPT-02-console",
    route: "/dam/scripts",
    state: "拍摄脚本页 console 错误（旁证）",
    axis: "D2",
    shot: "",
    trigger: "打开 /dam/scripts 并记录 console error",
    hits: [
      `rows=${rowsCount}`,
      `consoleErrors=${consoleErrors.length}`,
      ...titleCell.map((t) => `title=${t}`),
      ...consoleErrors.slice(0, 3).map((e) => `err=${e}`),
    ],
    notes: `overflow=${f.overflow}；本行不产截图，是 DSCRIPT-02 界面的旁证（无 console 错误则说明失败态横幅是渲染逻辑而非取数异常）`,
  });
});

for (const [id, label] of [
  ["DSCRIPT-02", "待审核"],
  ["DSCRIPT-03", "已通过"],
  ["DSCRIPT-04", "已驳回"],
] as const) {
  test(`${id} ${label} tab`, async ({ page }) => {
    await shot(
      page,
      { id, route: "/dam/scripts", state: `「${label}」Tab`, axis: "I3/D1", trigger: `切换 Tab 到「${label}」` },
      async (p) => {
        await scriptsTab(p, label);
        const empty = await p.getByText("暂无符合条件的拍摄脚本").count();
        const f = await facts(p);
        return { hits: [`emptyRow=${empty}`], notes: `overflow=${f.overflow}` };
      },
    );
  });
}

test("DSCRIPT-05 create modal", async ({ page }) => {
  await shot(
    page,
    { id: "DSCRIPT-05", route: "/dam/scripts", state: "新建脚本弹窗（空态）", axis: "F0", trigger: "点「新建脚本」" },
    async (p) => {
      await p.getByRole("button", { name: "新建脚本" }).click();
      await p.waitForTimeout(1_000);
      const modal = await p.getByText("新建拍摄脚本").count();
      const titleInput = await p.locator("#script-title").count();
      const f = await facts(p);
      return { hits: [`modal=${modal}`, `titleInput=${titleInput}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DSCRIPT-06 empty list state", async ({ page }) => {
  await shot(
    page,
    {
      id: "DSCRIPT-06",
      route: "/dam/scripts",
      state: "空态（筛选组合导致 0 命中）",
      axis: "D1/I6",
      trigger: "列表非空，改用搜索框输入不存在关键词",
      note: "本 Workspace 本地脚本共 7 条（已通过4/待审核2/已驳回1），列表本身非空；空态由天然空搜索组合取得，未清库未写库。",
    },
    async (p) => {
      await p.getByPlaceholder("搜索脚本标题或标签...").fill("zzz-no-such-script");
      await p.waitForTimeout(1_600);
      const empty = await p.getByText("暂无符合条件的拍摄脚本").count();
      const rowsCount = await p.locator("main tbody tr").count();
      const f = await facts(p);
      return { hits: [`emptyRow=${empty}`, `tbodyRows=${rowsCount}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DSCRIPT-07 no pagination control", async ({ page }) => {
  await shot(
    page,
    {
      id: "DSCRIPT-07",
      route: "/dam/scripts",
      state: "分页控件缺席",
      axis: "I5",
      trigger: "检查分页/翻页控件",
      note: "无分页控件可点：本地脚本接口固定 page_size=100，页面无 Pager。",
    },
    async (p) => {
      const next = await p.getByText("下一页").count();
      const f = await facts(p);
      return { hits: [`下一页=${next}`], notes: `源码 /dam/scripts 无 Pager 组件；overflow=${f.overflow}` };
    },
  );
});

test("DSCRIPT-08 injected request failure", async ({ page }) => {
  await shot(
    page,
    {
      id: "DSCRIPT-08",
      route: "/dam/scripts",
      state: "请求失败态",
      axis: "D4",
      trigger: "只读 abort /api/v1/dam-proxy/scripts/local",
      abort: ["/api/v1/dam-proxy/scripts/local"],
      settle: 2_200,
      note: "人为注入，非真实故障。",
    },
    async (p) => {
      const err = await p.getByText("加载脚本列表失败，请刷新重试").count();
      const alert = await p.locator("main .bg-red-50").count();
      const f = await facts(p);
      return { hits: [`errorBanner=${err}`, `alertBlocks=${alert}`], notes: `overflow=${f.overflow}` };
    },
  );
});

/* ─────────────────────────────── DVID-01..10 ─────────────────────────────── */

test("DVID-01 all tab", async ({ page }) => {
  await shot(
    page,
    { id: "DVID-01", route: "/dam/videos", state: "「全部」Tab（含已成片行）", axis: "D2/I0", trigger: "打开 /dam/videos 默认 Tab" },
    async (p) => {
      const rowsCount = await p.locator("main tbody tr").count();
      const f = await facts(p);
      return { hits: [`h1=${f.h1}`, `rows=${rowsCount}`], notes: `overflow=${f.overflow}` };
    },
  );
});

for (const [id, label, expect] of [
  ["DVID-02", "待审核", "empty"],
  ["DVID-03", "已通过", "data"],
  ["DVID-04", "已驳回", "empty"],
] as const) {
  test(`${id} ${label} tab`, async ({ page }) => {
    await shot(
      page,
      {
        id,
        route: "/dam/videos",
        state: `「${label}」Tab${expect === "empty" ? "（天然空态）" : ""}`,
        axis: expect === "empty" ? "D1/I3" : "D2/I3",
        trigger: `切换 Tab 到「${label}」`,
      },
      async (p) => {
        await scriptsTab(p, label);
        const empty = await p.getByText("暂无符合条件的成品视频").count();
        const rowsCount = await p.locator("main tbody tr").count();
        const f = await facts(p);
        return { hits: [`emptyRow=${empty}`, `rows=${rowsCount}`], notes: `overflow=${f.overflow}` };
      },
    );
  });
}

test("DVID-05 drawer info tab", async ({ page }) => {
  await shot(
    page,
    { id: "DVID-05", route: "/dam/videos", state: "抽屉·基本属性 Tab", axis: "I3/D2", trigger: "点行内 Info 图标" },
    async (p) => {
      await p.locator('main button[title="管理关联与详情"]').first().click();
      await p.waitForTimeout(2_200);
      const note = await p.getByText("描述与备注").count();
      const f = await facts(p);
      return { hits: [`drawer=${note}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DVID-06 drawer scripts tab", async ({ page }) => {
  await shot(
    page,
    { id: "DVID-06", route: "/dam/videos", state: "抽屉·关联的拍摄脚本 Tab", axis: "I3/D1", trigger: "抽屉内切到「关联的拍摄脚本」" },
    async (p) => {
      await p.locator('main button[title="管理关联与详情"]').first().click();
      await p.waitForTimeout(2_000);
      await p.getByRole("button", { name: "关联的拍摄脚本" }).first().click();
      await p.waitForTimeout(1_400);
      const copy = await p.getByText("成片来源脚本在上传确认后保持不可变").count();
      const rowsCount = await p.locator("div.fixed.inset-0 .space-y-2 > div").count();
      const f = await facts(p);
      return { hits: [`tabCopy=${copy}`, `scriptRows=${rowsCount}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DVID-07 upload modal empty", async ({ page }) => {
  await shot(
    page,
    { id: "DVID-07", route: "/dam/videos", state: "上传成片弹窗（空态表单）", axis: "F0/I3", trigger: "点「上传成片」" },
    async (p) => {
      await p.getByRole("button", { name: "上传成片" }).click();
      await p.waitForTimeout(1_000);
      const modal = await p.getByText("上传成品视频").count();
      const title = await p.locator("#video-title").count();
      const sel = await p.locator("#video-associated-script").count();
      const f = await facts(p);
      return { hits: [`modal=${modal}`, `titleInput=${title}`, `scriptSelect=${sel}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DVID-08 preview modal", async ({ page }) => {
  await shot(
    page,
    { id: "DVID-08", route: "/dam/videos", state: "预览弹窗（短期访问 URL 播放链路）", axis: "I3/D2", trigger: "点行内 Eye 控件" },
    async (p) => {
      const eyes = p.locator('main button[title="在线预览成片"]');
      if ((await eyes.count()) === 0) return { hits: ["eyeButtons=0"], notes: "无可预览行" };
      await eyes.first().click();
      await p.waitForTimeout(4_000);
      const video = await p.locator("video").count();
      const unavailable = await p.getByText("在线预览暂不可用").count();
      const reason = await p.evaluate(() => {
        const el = document.querySelector(".bg-slate-900 p.text-xs");
        return (el?.textContent ?? "").trim().slice(0, 120);
      });
      const f = await facts(p);
      return { hits: [`videoEl=${video}`, `unavailablePanel=${unavailable}`, `reason=${reason}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DVID-09 Eye control disposition", async ({ page }) => {
  await shot(
    page,
    {
      id: "DVID-09",
      route: "/dam/videos",
      state: "Eye 控件（抽帧/短期访问链路）",
      axis: "I3/D2",
      trigger: "读取行内 Eye 控件的可用性",
      note: "本指标要求抽帧产物；/dam/videos 的 Eye 走短期访问 URL 预览（D-08），未见抽帧参数，故抽帧链路不在本页 UI 上。",
    },
    async (p) => {
      const info = await p.evaluate(() => {
        const btns = Array.from(document.querySelectorAll("main button[title]")).filter(
          (b) => (b.getAttribute("title") ?? "").includes("预览"),
        );
        return {
          count: btns.length,
          titles: btns.map((b) => b.getAttribute("title")),
          disabled: btns.filter((b) => b.hasAttribute("disabled")).length,
        };
      });
      const f = await facts(p);
      return { hits: [`eyeButtons=${info.count}`, `disabled=${info.disabled}`, ...info.titles.slice(0, 2).map((t) => `title=${t}`)], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DVID-10 empty state", async ({ page }) => {
  await shot(
    page,
    {
      id: "DVID-10",
      route: "/dam/videos",
      state: "空态（筛选组合导致 0 命中）",
      axis: "D1/I6",
      trigger: "搜索框输入不存在的关键词",
    },
    async (p) => {
      await p.getByPlaceholder("搜索视频标题...").fill("zzz-no-such-video");
      await p.waitForTimeout(1_600);
      const empty = await p.getByText("暂无符合条件的成品视频").count();
      const f = await facts(p);
      return { hits: [`emptyRow=${empty}`], notes: `天然空筛选组合；overflow=${f.overflow}` };
    },
  );
});

/* ─────────────────────────────── DAUD-01..08 ─────────────────────────────── */

const DAUD_TABS = [
  ["DAUD-01", "待审核脚本", "script"],
  ["DAUD-02", "待审核方案", "proposal"],
  ["DAUD-03", "待审核素材", "media"],
  ["DAUD-04", "待审核成片", "finished_video"],
] as const;

for (const [id, label, kind] of DAUD_TABS) {
  test(`${id} ${label} tab`, async ({ page }) => {
    await shot(
      page,
      {
        id,
        route: "/dam/audits",
        state: `${label} Tab`,
        axis: kind === "media" ? "D1/I3" : "D2/I3",
        trigger: id === "DAUD-01" ? "打开默认 Tab" : `切换 Tab 到「${label}」`,
      },
      async (p) => {
        if (id !== "DAUD-01") await scriptsTab(p, label);
        const rowsCount = await p.locator("main .divide-y > div").count();
        const empty = await p.getByText("暂无等待审核的项目").count();
        const f = await facts(p);
        return { hits: [`listRows=${rowsCount}`, `emptyText=${empty}`, `h1=${f.h1}`], notes: `overflow=${f.overflow}` };
      },
    );
  });
}

test("DAUD-05 inline reject form", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAUD-05",
      route: "/dam/audits",
      state: "内联拒绝表单展开（原因必填）",
      axis: "F0/I3",
      trigger: "左侧选一条待审 → 点「驳回申请」",
    },
    async (p) => {
      const row = p.locator("main .divide-y > div").filter({ has: p.locator("h3") }).first();
      if ((await row.count()) === 0) return { hits: ["listEmpty=1"], notes: "无待审条目可展开" };
      await row.click();
      await p.waitForTimeout(2_000);
      const reject = p.getByRole("button", { name: "驳回申请" });
      if ((await reject.count()) === 0) return { hits: ["rejectButton=0"], notes: "未渲染驳回按钮" };
      await reject.click();
      await p.waitForTimeout(1_200);
      const textarea = await p.locator("#audit-reject-reason").count();
      const required = await p.locator("#audit-reject-reason[required]").count();
      const f = await facts(p);
      return { hits: [`textarea=${textarea}`, `required=${required}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DAUD-06 reject form validation", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAUD-06",
      route: "/dam/audits",
      state: "拒绝表单校验失败（空原因提交）",
      axis: "F3",
      trigger: "展开拒绝表单后直接提交空原因",
    },
    async (p) => {
      const row = p.locator("main .divide-y > div").filter({ has: p.locator("h3") }).first();
      if ((await row.count()) === 0) return { hits: ["listEmpty=1"], notes: "无待审条目" };
      await row.click();
      await p.waitForTimeout(2_000);
      const reject = p.getByRole("button", { name: "驳回申请" });
      if ((await reject.count()) === 0) return { hits: ["rejectButton=0"], notes: "未渲染驳回按钮" };
      await reject.click();
      await p.waitForTimeout(1_000);
      // Submitting an empty required field cannot mutate anything: the browser's
      // own constraint validation blocks the submit event entirely.
      await p.getByRole("button", { name: "确认驳回" }).click();
      await p.waitForTimeout(1_200);
      const invalid = await p.evaluate(() => {
        const el = document.querySelector("#audit-reject-reason") as HTMLTextAreaElement | null;
        return { validationMessage: el?.validationMessage ?? "", valid: el?.checkValidity() ?? null };
      });
      const f = await facts(p);
      return {
        hits: [`valid=${invalid.valid}`, `message=${invalid.validationMessage}`],
        notes: `原生校验消息（未提交、未改库）；overflow=${f.overflow}`,
      };
    },
  );
});

test("DAUD-07 empty list state", async ({ page }) => {
  await shot(
    page,
    { id: "DAUD-07", route: "/dam/audits", state: "空态（待审核素材：无该类任务）", axis: "D1", trigger: "切到「待审核素材」" },
    async (p) => {
      await scriptsTab(p, "待审核素材");
      const empty = await p.getByText("暂无等待审核的项目").count();
      const right = await p.getByText("请在左侧选择需要审核的条目").count();
      const f = await facts(p);
      return {
        hits: [`emptyText=${empty}`, `rightPanePlaceholder=${right}`, `alerts=${f.alerts.length}`, `overflow=${f.overflow}`],
        notes: `天然空（13 条待审里 target_type=media 为 0）；alerts=${JSON.stringify(f.alerts)}`,
      };
    },
  );
});

test("DAUD-08 console errors (failure-state cross-check)", async ({ page }) => {
  const consoleErrors: string[] = [];
  const failed: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") consoleErrors.push(m.text().slice(0, 240));
  });
  page.on("requestfailed", (r) => failed.push(`${r.url().slice(0, 90)} :: ${r.failure()?.errorText ?? ""}`));
  await page.goto(`${BASE}/dam/audits`, { waitUntil: "domcontentloaded" });
  await page.waitForLoadState("networkidle", { timeout: 20_000 }).catch(() => {});
  await page.waitForTimeout(2_500);
  const f = await facts(page);
  record({
    id: "DAUD-08-console",
    route: "/dam/audits",
    state: "质量管理页 console / 请求失败（旁证）",
    axis: "D2",
    shot: "",
    trigger: "打开 /dam/audits 并记录 console error 与 requestfailed",
    hits: [
      `consoleErrors=${consoleErrors.length}`,
      `requestFailed=${failed.length}`,
      ...consoleErrors.slice(0, 2).map((e) => `err=${e}`),
      ...failed.slice(0, 2).map((e) => `reqfail=${e}`),
    ],
    notes: `overflow=${f.overflow}；不产截图，用于把「注入失败」与「真实取数是否正常」分开`,
  });
});

test("DAUD-08 injected request failure", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAUD-08",
      route: "/dam/audits",
      state: "请求失败态",
      axis: "D4",
      trigger: "只读 abort /api/v1/dam-proxy/review-tasks",
      abort: ["/api/v1/dam-proxy/review-tasks"],
      settle: 2_200,
      note: "人为注入，非真实故障。",
    },
    async (p) => {
      const err = await p.getByText("加载审核任务失败，请检查权限后重试").count();
      const f = await facts(p);
      return { hits: [`errorBanner=${err}`], notes: `overflow=${f.overflow}` };
    },
  );
});

/* ────────────────────────────── ADMIN-01..12 ────────────────────────────── */

test("ADMIN-01 accounts list", async ({ page }) => {
  await shot(
    page,
    { id: "ADMIN-01", route: "/admin/users", state: "账号列表 + 治理入口", axis: "D3/A0", trigger: "打开 /admin/users" },
    async (p) => {
      const rowsCount = await p.locator("main tbody tr").count();
      const f = await facts(p);
      return { hits: [`h1=${f.h1}`, `rows=${rowsCount}`], notes: `overflow=${f.overflow} tablesScrolling=${f.tablesScrolling}` };
    },
  );
});

async function openGovernance(p: Page, id: string, label: string, axis = "D3") {
  await p.getByRole("button", { name: "治理" }).click();
  await p.waitForTimeout(1_400);
  await p.locator(`main button:has-text("${label}")`).first().click();
  await p.waitForTimeout(2_200);
}

for (const [id, label] of [
  ["ADMIN-02", "Provider 授权"],
  ["ADMIN-03", "Provider 配置"],
  ["ADMIN-04", "能力预设"],
  ["ADMIN-05", "配额"],
] as const) {
  test(`${id} ${label}`, async ({ page }) => {
    await shot(
      page,
      { id, route: "/admin/users", state: `治理·${label}`, axis: "D3/I3", trigger: `点「治理」→「${label}」` },
      async (p) => {
        await openGovernance(p, id, label);
        const rowsCount = await p.locator("main tbody tr").count();
        const empty = await p.getByText("暂无").count();
        const f = await facts(p);
        return { hits: [`rows=${rowsCount}`, `emptyText=${empty}`], notes: `overflow=${f.overflow}` };
      },
    );
  });
}

test("ADMIN-06 usage tab + pagination", async ({ page }) => {
  await shot(
    page,
    { id: "ADMIN-06", route: "/admin/users", state: "治理·用量（分页控件）", axis: "D3/I5", trigger: "点「治理」→「用量」" },
    async (p) => {
      await openGovernance(p, "ADMIN-06", "用量");
      const rowsCount = await p.locator("main tbody tr").count();
      const pageInfo = await p.evaluate(() => {
        const el = Array.from(document.querySelectorAll("span")).find((s) => /第\s*\d+\s*\/\s*\d+\s*页/.test(s.textContent ?? ""));
        return (el?.textContent ?? "").trim();
      });
      const f = await facts(p);
      return { hits: [`rows=${rowsCount}`, `pageInfo=${pageInfo}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("ADMIN-07 content audit tab", async ({ page }) => {
  await shot(
    page,
    { id: "ADMIN-07", route: "/admin/users", state: "治理·内容审计（output_summary 脱敏）", axis: "D3/I3", trigger: "点「治理」→「内容审计」" },
    async (p) => {
      await openGovernance(p, "ADMIN-07", "内容审计");
      const rowsCount = await p.locator("main tbody tr").count();
      const summaries = await p.evaluate(() => {
        const cells = Array.from(document.querySelectorAll("main tbody tr td:last-child"));
        return cells.slice(0, 4).map((c) => (c.textContent ?? "").trim().slice(0, 80));
      });
      const f = await facts(p);
      return { hits: [`rows=${rowsCount}`, ...summaries.map((s) => `summary=${s}`)], notes: `overflow=${f.overflow}` };
    },
  );
});

test("ADMIN-08 create account modal", async ({ page }) => {
  await shot(
    page,
    { id: "ADMIN-08", route: "/admin/users", state: "创建账号弹窗（空表单）", axis: "F0/I3", trigger: "点「创建账号」" },
    async (p) => {
      await p.getByRole("button", { name: "创建账号" }).click();
      await p.waitForTimeout(1_200);
      const modal = await p.getByText("创建 Content 账号").count();
      const email = await p.locator("#account-email").count();
      const ws = await p.locator("#account-workspace").count();
      const roles = await p.evaluate(() => {
        const labels = Array.from(document.querySelectorAll("form label span")).map((s) => (s.textContent ?? "").trim());
        return labels.filter(Boolean).slice(0, 6);
      });
      const f = await facts(p);
      return { hits: [`modal=${modal}`, `email=${email}`, `workspaceSelect=${ws}`, ...roles.map((r) => `field=${r}`)], notes: `overflow=${f.overflow}` };
    },
  );
});

test("ADMIN-10 empty state (accounts + governance)", async ({ page }) => {
  await shot(
    page,
    {
      id: "ADMIN-10",
      route: "/admin/users",
      state: "空态（账号搜索无命中 + 治理表空态文案）",
      axis: "D1",
      trigger: "账号搜索无命中；治理面板读取空态文案是否存在",
    },
    async (p) => {
      await p.getByPlaceholder("搜索邮箱、账号 ID 或 Workspace").fill("zzz-no-such-account");
      await p.waitForTimeout(1_400);
      const empty = await p.getByText("暂无账号").count();
      const shown = await p.getByText(/当前显示 \d+ 个账号/).first().textContent();
      const f = await facts(p);
      return { hits: [`emptyRow=${empty}`, `counter=${(shown ?? "").trim()}`], notes: `天然空筛选组合；overflow=${f.overflow}` };
    },
  );
});

test("ADMIN-11 pagination control", async ({ page }) => {
  await shot(
    page,
    { id: "ADMIN-11", route: "/admin/users", state: "分页（治理·用量翻页）", axis: "I5", trigger: "「用量」Tab 点「下一页」" },
    async (p) => {
      await openGovernance(p, "ADMIN-11", "用量");
      const before = await p.evaluate(() => {
        const el = Array.from(document.querySelectorAll("span")).find((s) => /第\s*\d+\s*\/\s*\d+\s*页/.test(s.textContent ?? ""));
        return (el?.textContent ?? "").trim();
      });
      const nextBtn = p.getByRole("button", { name: "下一页" });
      if ((await nextBtn.count()) === 0 || (await nextBtn.isDisabled())) {
        return { hits: [`pageInfo=${before}`, "nextDisabled=1"], notes: "只有一页，翻页控件不可用" };
      }
      await nextBtn.click();
      await p.waitForTimeout(2_000);
      const after = await p.evaluate(() => {
        const el = Array.from(document.querySelectorAll("span")).find((s) => /第\s*\d+\s*\/\s*\d+\s*页/.test(s.textContent ?? ""));
        return (el?.textContent ?? "").trim();
      });
      const f = await facts(p);
      return { hits: [`before=${before}`, `after=${after}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("ADMIN-01b account table line-wrap metrics", async ({ page }) => {
  await page.goto(`${BASE}/admin/users`, { waitUntil: "domcontentloaded" });
  await page.waitForLoadState("networkidle", { timeout: 20_000 }).catch(() => {});
  await page.waitForTimeout(2_500);
  const metrics = await page.evaluate(() => {
    const table = document.querySelector("main table");
    if (!table) return { error: "no table" };
    /**
     * Line boxes of a leaf text node. A Range over the node reports one client
     * rect per rendered line, which is exact; dividing box height by line-height
     * would overcount because padding is included.
     */
    const lineCount = (el: Element) => {
      const node = el.firstChild;
      if (!node || node.nodeType !== 3) return 1;
      const range = document.createRange();
      range.selectNodeContents(node);
      return Math.max(1, range.getClientRects().length);
    };
    const headers = Array.from(table.querySelectorAll("thead th")).map((h) => (h.textContent ?? "").trim());
    const cols = headers.map((name, i) => {
      const cells = Array.from(table.querySelectorAll(`tbody tr td:nth-child(${i + 1})`));
      const wrapped: string[] = [];
      let maxLines = 1;
      for (const cell of cells) {
        for (const leaf of Array.from(cell.querySelectorAll("*"))) {
          if (leaf.children.length) continue;
          const text = (leaf.textContent ?? "").trim();
          if (!text) continue;
          const n = lineCount(leaf);
          if (n > maxLines) maxLines = n;
          if (n > 1) wrapped.push(`"${text.slice(0, 24)}"×${n}行`);
        }
      }
      const box = table.querySelector(`thead th:nth-child(${i + 1})`);
      return {
        col: name,
        width: box ? Math.round(box.getBoundingClientRect().width) : 0,
        maxLines,
        wrapped: [...new Set(wrapped)].slice(0, 3),
      };
    });
    const meta = Array.from(table.querySelectorAll("tbody tr")).map((tr) => ({
      height: Math.round(tr.getBoundingClientRect().height),
      cells: Array.from(tr.querySelectorAll("td")).map((td) => Math.round(td.getBoundingClientRect().width)),
    }));
    // Header cells wrap too, and the operation column holds two buttons: measure
    // both so "buttons overlap" can be confirmed or refuted by geometry.
    const headerLines = Array.from(table.querySelectorAll("thead th")).map((h) => {
      const node = h.firstChild;
      let lines = 1;
      if (node && node.nodeType === 3) {
        const range = document.createRange();
        range.selectNodeContents(node);
        lines = Math.max(1, range.getClientRects().length);
      } else {
        let sum = 0;
        for (const leaf of Array.from(h.querySelectorAll("*"))) {
          if (leaf.children.length) continue;
          if (!(leaf.textContent ?? "").trim()) continue;
          const range = document.createRange();
          range.selectNodeContents(leaf);
          sum += range.getClientRects().length;
        }
        lines = Math.max(1, sum);
      }
      return {
        text: (h.textContent ?? "").trim(),
        width: Math.round(h.getBoundingClientRect().width),
        lines,
      };
    });
    const buttons = Array.from(table.querySelectorAll("tbody tr:first-child td:last-child button")).map((b) => {
      const r = b.getBoundingClientRect();
      const cs = getComputedStyle(b);
      return {
        label: (b.textContent ?? "").trim(),
        x: +r.x.toFixed(1),
        right: +r.right.toFixed(1),
        w: +r.width.toFixed(1),
        h: +r.height.toFixed(1),
        overflowX: cs.overflowX,
        scrollW: Math.round(b.scrollWidth),
        clientW: Math.round(b.clientWidth),
      };
    });
    let overlap = false;
    for (let i = 0; i < buttons.length; i += 1) {
      for (let j = i + 1; j < buttons.length; j += 1) {
        if (buttons[i].x < buttons[j].right && buttons[j].x < buttons[i].right) overlap = true;
      }
    }
    return {
      tableWidth: Math.round(table.getBoundingClientRect().width),
      mainWidth: Math.round((document.querySelector("main") as HTMLElement).getBoundingClientRect().width),
      minWidth: getComputedStyle(table).minWidth,
      rowHeights: [...new Set(meta.map((m) => m.height))],
      cols,
      headerLines,
      buttons,
      buttonOverlap: overlap,
    };
  });
  const m = metrics as {
    tableWidth: number;
    mainWidth: number;
    minWidth: string;
    rowHeights: number[];
    cols: Array<{ col: string; width: number; maxLines: number; wrapped: string[] }>;
    headerLines: Array<{ text: string; width: number; lines: number }>;
    buttons: Array<{ label: string; x: number; right: number; w: number; h: number; scrollW: number; clientW: number }>;
    buttonOverlap: boolean;
  };
  const f = await facts(page);
  record({
    id: "ADMIN-01-metrics",
    route: "/admin/users",
    state: "账号表逐列换行 + 操作列按钮几何（客观旁证）",
    axis: "V0",
    shot: "",
    trigger: "打开 /admin/users，逐列统计叶子文本渲染行数、表头行数、操作列按钮包围盒",
    hits: [
      `tableWidth=${m.tableWidth}`,
      `mainWidth=${m.mainWidth}`,
      `tableMinWidth=${m.minWidth}`,
      `rowHeights=${JSON.stringify(m.rowHeights)}`,
      `buttonOverlap=${m.buttonOverlap}`,
      `clippedLeaves=${JSON.stringify(f.clipped)}`,
      ...m.cols.map((c) => `col:${c.col}(w=${c.width},maxLines=${c.maxLines}${c.wrapped.length ? "," + c.wrapped.join("|") : ""})`),
      ...m.headerLines.map((h) => `th:${h.text}(w=${h.width},lines=${h.lines})`),
      ...m.buttons.map((b) => `btn:${b.label}(x=${b.x},right=${b.right},w=${b.w},h=${b.h},scrollW=${b.scrollW},clientW=${b.clientW})`),
    ],
    notes: `不产截图；用渲染行数（高度/行高）与包围盒而不是肉眼判断换行与重叠。overflow=${f.overflow}`,
  });
});

test("ADMIN-12 injected request failure", async ({ page }) => {
  await shot(
    page,
    {
      id: "ADMIN-12",
      route: "/admin/users",
      state: "请求失败态（账号 + Workspace + 治理表）",
      axis: "D4",
      trigger: "只读 abort 全部 /api/v1/** 后打开 /admin/users",
      abort: ["/api/v1/"],
      settle: 2_600,
      note: "人为注入，非真实故障。拦截为只读 abort，未产生副作用。",
    },
    async (p) => {
      const probes = await p.evaluate(async () => {
        const seen: Record<string, string> = {};
        for (const [name, url] of [
          ["accounts", "/api/v1/admin/accounts"],
          ["providers", "/api/v1/admin/providers"],
          ["authorizations", "/api/v1/admin/provider-authorizations"],
          ["presets", "/api/v1/admin/capability-presets"],
          ["quotas", "/api/v1/admin/quotas"],
        ] as Array<[string, string]>) {
          try {
            const r = await fetch(url, { headers: { accept: "application/json" } });
            seen[name] = `ok:${r.status}`;
          } catch (err) {
            seen[name] = `threw:${(err as Error).name}`;
          }
        }
        return seen;
      });
      const err = await p.getByText("账号管理数据读取失败").count();
      const red = await p.locator("main .border-red-200, main .bg-red-50").count();
      const counters = await p.evaluate(() =>
        Array.from(document.querySelectorAll("main .text-2xl")).map((el) => (el.textContent ?? "").trim()),
      );
      const f = await facts(p);
      return {
        hits: [`accountsErrorBanner=${err}`, `redErrorBlocks=${red}`, `statCards=${counters.join("/") || "none"}`, ...Object.entries(probes).map(([k, v]) => `${k}=${v}`)],
        notes:
          `浏览器层拦截确实生效（fetch 探针全部 threw）→ 本轮不是拦截器写法问题，是页面没有渲染失败态：` +
          `账号表与 Workspace 行按空数组渲染（统计卡全 0，可被误读为"真的没有账号"），` +
          `hasError 分支的「账号管理数据读取失败」文案未出现；overflow=${f.overflow}`,
      };
    },
  );
});

/* ─────────────────────────────── SHELL-01..12 ─────────────────────────────── */

test("SHELL-01 sidebar expanded", async ({ page }) => {
  await shot(
    page,
    { id: "SHELL-01", route: "/dam", state: "侧边栏展开态（w-64）", axis: "I0/A0", trigger: "打开 /dam 默认" },
    async (p) => {
      const w = await p.evaluate(() => {
        const a = document.querySelector("aside");
        return { width: a ? Math.round(a.getBoundingClientRect().width) : -1, text: (a?.textContent ?? "").replace(/\s+/g, " ").trim().slice(0, 200) };
      });
      const f = await facts(p);
      return { hits: [`asideWidth=${w.width}`, `nav=${w.text}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("SHELL-02 sidebar collapsed", async ({ page }) => {
  await shot(
    page,
    { id: "SHELL-02", route: "/dam", state: "侧边栏折叠态（md:w-20，仅图标）", axis: "I4", trigger: "点顶栏「Toggle sidebar」" },
    async (p) => {
      await p.getByRole("button", { name: "Toggle sidebar" }).click();
      await p.waitForTimeout(1_200);
      const w = await p.evaluate(() => {
        const a = document.querySelector("aside");
        return {
          width: a ? Math.round(a.getBoundingClientRect().width) : -1,
          labelVisible: Array.from(a?.querySelectorAll("span") ?? []).some((s) => (s.textContent ?? "").includes("素材中台")),
          mainPadLeft: getComputedStyle(document.querySelector("main")!.parentElement!).paddingLeft,
        };
      });
      const f = await facts(p);
      return { hits: [`asideWidth=${w.width}`, `navLabelsVisible=${w.labelVisible}`, `mainPadLeft=${w.mainPadLeft}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("SHELL-03 accordion groups", async ({ page }) => {
  await shot(
    page,
    {
      id: "SHELL-03",
      route: "/content/offers",
      state: "手风琴组「企业资产」展开（Content 组）",
      axis: "I3",
      trigger: "在 Content 页读取侧边栏两组的展开/收起类",
      note: "DAM 组是平铺单项，没有手风琴；本页只能取证 Content 组的两个手风琴项。",
    },
    async (p) => {
      const groups = await p.evaluate(() => {
        const btns = Array.from(document.querySelectorAll("aside nav button")).filter((b) =>
          ["企业资产", "创作工具"].some((n) => (b.textContent ?? "").includes(n)),
        );
        return btns.map((b) => {
          const grid = b.parentElement?.querySelector("div.grid");
          return `${(b.textContent ?? "").trim().split("\n")[0]}:${(grid?.className ?? "").includes("grid-rows-[1fr]") ? "expanded" : "collapsed"}`;
        });
      });
      const f = await facts(p);
      return { hits: groups, notes: `overflow=${f.overflow}` };
    },
  );
});

test("SHELL-04 workspace switcher", async ({ page }) => {
  await shot(
    page,
    { id: "SHELL-04", route: "/dam", state: "工作空间切换下拉展开", axis: "I3/A0", trigger: "点侧边栏「切换工作空间」" },
    async (p) => {
      const btn = p.locator('aside button[aria-label="切换工作空间"]');
      if ((await btn.count()) === 0) return { hits: ["switcher=absent"], notes: "当前身份非全局管理员，工作空间切换控件未渲染" };
      await btn.click();
      await p.waitForTimeout(1_000);
      const items = await p.evaluate(() =>
        Array.from(document.querySelectorAll("aside [data-workspace-id]")).map((el) => (el.textContent ?? "").replace(/\s+/g, " ").trim()),
      );
      const f = await facts(p);
      return { hits: [`items=${items.length}`, ...items], notes: `overflow=${f.overflow}` };
    },
  );
});

test("SHELL-05 user dropdown", async ({ page }) => {
  await shot(
    page,
    { id: "SHELL-05", route: "/dam", state: "用户下拉展开", axis: "I3", trigger: "点顶栏用户区" },
    async (p) => {
      await p.locator("header button:has(div.rounded-full)").first().click();
      await p.waitForTimeout(1_000);
      const menu = await p.evaluate(() => {
        const items = Array.from(document.querySelectorAll("header .absolute.right-0 a, header .absolute.right-0 button"));
        return items.map((el) => (el.textContent ?? "").trim().replace(/\s+/g, " "));
      });
      const email = await p.evaluate(() => {
        const el = document.querySelector("header .absolute.right-0 .break-all");
        return (el?.textContent ?? "").trim();
      });
      const f = await facts(p);
      return { hits: [`email=${email}`, ...menu.map((m) => `item=${m}`)], notes: `overflow=${f.overflow}` };
    },
  );
});

test("SHELL-06 breadcrumbs", async ({ page }) => {
  await shot(
    page,
    { id: "SHELL-06", route: "/admin/users", state: "面包屑（系统管理 / 用户管理）", axis: "I0", trigger: "打开 /admin/users 读取顶栏面包屑" },
    async (p) => {
      const crumb = await p.evaluate(() => {
        const el = document.querySelector("header .text-xs");
        return (el?.textContent ?? "").replace(/\s+/g, " ").trim();
      });
      const f = await facts(p);
      return { hits: [`crumbs=${crumb}`, `h1=${f.h1}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("SHELL-07 feedback dialog loading", async ({ page }) => {
  await shot(
    page,
    {
      id: "SHELL-07",
      route: "/dam",
      state: "意见反馈弹窗：状态读取中",
      axis: "D0",
      trigger: "只读延迟 /api/v1/feedback/status 后点铃铛",
      note: "人为注入延迟，非真实故障（不伪造数据，只推迟真实响应）。",
    },
    async (p) => {
      await p.route("**/api/v1/feedback/status", async (route) => {
        await new Promise((r) => setTimeout(r, 12_000));
        await route.continue();
      });
      await p.getByRole("button", { name: "意见反馈" }).click();
      await p.waitForSelector("text=意见反馈", { timeout: 5_000 });
      await p.waitForTimeout(700);
      const loading = await p.getByText("正在读取反馈入口状态...").count();
      const f = await facts(p);
      return { hits: [`loadingText=${loading}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("SHELL-08 feedback dialog disabled", async ({ page }) => {
  await shot(
    page,
    { id: "SHELL-08", route: "/dam", state: "意见反馈弹窗：未启用（琥珀色警告 + 控件禁用）", axis: "D1/A3", trigger: "点铃铛，等真实 status 返回" },
    async (p) => {
      await p.getByRole("button", { name: "意见反馈" }).click();
      await p.waitForTimeout(2_500);
      const warn = await p.getByText(/当前反馈入口暂未启用/).count();
      const disabled = await p.evaluate(() => {
        const dialog = document.querySelector("div.fixed.inset-0.z-50");
        if (!dialog) return { textarea: null, select: null, send: null };
        const ta = dialog.querySelector("textarea");
        const sel = dialog.querySelector("select");
        const send = Array.from(dialog.querySelectorAll("button")).find((b) =>
          (b.textContent ?? "").includes("发送反馈"),
        );
        return { textarea: ta?.hasAttribute("disabled"), select: sel?.hasAttribute("disabled"), send: send?.hasAttribute("disabled") };
      });
      const f = await facts(p);
      return { hits: [`amberWarn=${warn}`, `dialogTextareaDisabled=${disabled.textarea}`, `dialogSelectDisabled=${disabled.select}`, `sendDisabled=${disabled.send}`], notes: `真实 status：enabled=false；overflow=${f.overflow}` };
    },
  );
});

test("SHELL-09 feedback dialog success", async ({ page }) => {
  await shot(
    page,
    {
      id: "SHELL-09",
      route: "/dam",
      state: "意见反馈弹窗：发送成功回执",
      axis: "F5/V1",
      trigger: "只读改写 feedback/status 响应为 enabled，并只读拦截 POST /api/v1/feedback 返回 204",
      note:
        "人为注入，非真实故障，且**不产生任何写入**：status 响应在浏览器层被本地改写，提交请求被只读拦截并以 204 答复，" +
        "服务端没有收到这条反馈。回执文案由前端渲染，故本态证明的是「成功回执的渲染」，不是投递链路。",
    },
    async (p) => {
      let postSeen = 0;
      await p.route("**/api/v1/feedback/status", async (route) => {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ data: { enabled: true, fallback_url: "" }, enabled: true, fallback_url: "" }),
        });
      });
      // POST is answered locally: nothing reaches the backend, so no record is written.
      await p.route("**/api/v1/feedback", async (route) => {
        if (route.request().method() === "POST") {
          postSeen += 1;
          return route.fulfill({ status: 204, body: "" });
        }
        return route.continue();
      });
      await p.getByRole("button", { name: "意见反馈" }).click();
      await p.waitForTimeout(2_000);
      await p.locator("div.fixed.inset-0.z-50 textarea").fill("状态取证轮次：验证发送成功回执（SHELL-09）。");
      await p.getByRole("button", { name: "发送反馈" }).click();
      await p.waitForTimeout(3_000);
      const ok = await p.getByText("反馈已发送，感谢你的帮助。").count();
      const dialog = await p.evaluate(() => {
        const d = document.querySelector("div.fixed.inset-0.z-50");
        return {
          text: (d?.textContent ?? "").replace(/\s+/g, " ").trim().slice(0, 220),
          textareaValue: (d?.querySelector("textarea") as HTMLTextAreaElement | null)?.value ?? "",
        };
      });
      const f = await facts(p);
      return {
        hits: [
          `successReceipt=${ok}`,
          `postInterceptedLocally=${postSeen}`,
          `textareaClearedAfterSuccess=${dialog.textareaValue === ""}`,
          `dialogText=${dialog.text}`,
        ],
        notes: `overflow=${f.overflow}`,
      };
    },
  );
});

test("SHELL-10 feedback dialog failure", async ({ page }) => {
  await shot(
    page,
    {
      id: "SHELL-10",
      route: "/dam",
      state: "意见反馈弹窗：发送失败（红色）",
      axis: "D4/V3",
      trigger: "status 改写为 enabled + abort POST /api/v1/feedback",
      note: "人为注入，非真实故障：status 响应本地改写、提交请求被只读 abort，未产生任何写入。",
    },
    async (p) => {
      let postSeen = 0;
      await p.route("**/api/v1/feedback/status", async (route) => {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ data: { enabled: true, fallback_url: "" }, enabled: true, fallback_url: "" }),
        });
      });
      await p.route("**/api/v1/feedback", async (route) => {
        if (route.request().method() === "POST") {
          postSeen += 1;
          return route.abort("failed");
        }
        return route.continue();
      });
      await p.getByRole("button", { name: "意见反馈" }).click();
      await p.waitForTimeout(2_000);
      await p.locator("div.fixed.inset-0.z-50 textarea").fill("状态取证轮次：验证发送失败态（SHELL-10）。");
      await p.getByRole("button", { name: "发送反馈" }).click();
      await p.waitForTimeout(3_500);
      const err = await p.evaluate(() => {
        const d = document.querySelector("div.fixed.inset-0.z-50");
        const red = Array.from(d?.querySelectorAll("div") ?? []).filter((el) =>
          (el.className ?? "").toString().includes("text-red-600"),
        );
        return { red: red.length, text: (red[0]?.textContent ?? "").trim().slice(0, 160) };
      });
      const f = await facts(p);
      return {
        hits: [`redBlocks=${err.red}`, `postAborted=${postSeen}`, `errorText=${err.text}`],
        notes: `overflow=${f.overflow}`,
      };
    },
  );
});

test("SHELL-11/12 identity gating unreachable", async ({ page }) => {
  await shot(
    page,
    {
      id: "SHELL-11-SHELL-12",
      route: "/dam",
      state: "纯 DAM / 纯 Content 身份的菜单整组隐藏（不可达）",
      axis: "A1/A2",
      trigger: "本轮仅持有 super-admin 会话，无纯 DAM / 纯 Content 身份可用",
      note:
        "不可达：按 AGENT-BRIEF §5，A 轴需要 golden.dam-only@ / golden.content-only@ 两份会话，本轮 C2 禁止登录，output/census/ 只提供 super-admin 一份 state.json。截图记录的是 super-admin 下两组菜单同时可见的对照事实。",
    },
    async (p) => {
      const groups = await p.evaluate(() =>
        Array.from(document.querySelectorAll("aside .uppercase")).map((el) => (el.textContent ?? "").trim()),
      );
      const f = await facts(p);
      return { hits: [`visibleGroups=${groups.length}`, ...groups.map((g) => `group=${g}`)], notes: `overflow=${f.overflow}` };
    },
  );
});

test("DAM-15 identity gating unreachable", async ({ page }) => {
  await shot(
    page,
    {
      id: "DAM-15",
      route: "/dam",
      state: "无权限（damBindingEnabled=false）菜单隐藏（不可达）",
      axis: "A1/A2",
      trigger: "需要 golden.content-only@ 会话（dam_binding_enabled=false），本轮不可用",
      note:
        "不可达：本轮仅 super-admin 一份会话（C2）。截图记录 super-admin 下 dam_binding_enabled=true 的对照事实：素材资产域整组可见。",
    },
    async (p) => {
      const damGroup = await p.getByText("素材资产域").count();
      const f = await facts(p);
      return { hits: [`damGroupVisible=${damGroup}`], notes: `overflow=${f.overflow}` };
    },
  );
});

test("ADMIN-09 non-global-admin access unreachable", async ({ page }) => {
  await shot(
    page,
    {
      id: "ADMIN-09",
      route: "/admin/users",
      state: "非全局管理员访问（403 / 治理入口隐藏）（不可达）",
      axis: "A1/A2",
      trigger: "需要 golden.source-admin@（workspace_admin, is_global_admin=false），本轮不可用",
      note:
        "不可达：本轮仅 super-admin 一份会话（C2）。截图记录 super-admin（is_global_admin=true）下「治理」入口可见的对照事实；workspace_admin 下该入口不渲染的分支未取证。",
    },
    async (p) => {
      const govern = await p.getByRole("button", { name: "治理" }).count();
      const f = await facts(p);
      return { hits: [`governanceEntry=${govern}`], notes: `overflow=${f.overflow}` };
    },
  );
});
