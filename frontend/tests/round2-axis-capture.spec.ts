/**
 * Round-2 partition "states-axis" — the A axis (permission states) across all
 * seven pre-seeded identities.
 *
 * Read-only by construction: this spec navigates and reads the DOM. It never
 * submits a form, never toggles a switch that persists, and never signs in
 * (signin is rate limited at 5/60s/IP and both stacks share 127.0.0.1). Sessions
 * come from output/census/identities/<slug>.json.
 *
 * Target stack: the ISOLATED stack on 127.0.0.1:3105. The dev stack on 3005 is
 * off-limits.
 *
 * Every A-axis state is captured twice on the SAME route: once for the identity
 * whose permission differs, once for super-admin as the control, so the
 * difference is provable from the pair rather than asserted.
 */
import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.ROUND2_BASE_URL ?? "http://127.0.0.1:3105";
const STAMP = "2026-09-21-round2";
const PARTITION = "states-axis";
const ROOT = path.resolve(__dirname, "..", "..");
const OUT_DIR = path.join(ROOT, "output", "screenshots", STAMP, PARTITION);
const SIDECAR = path.join(OUT_DIR, "sidecar-axis.jsonl");
const SESS = (slug: string) =>
  path.resolve(__dirname, "..", "..", "output", "census", "identities", `${slug}.json`);

type Kind = "probe" | "control" | "absence" | "cross-workspace";

type Target = {
  id: string;
  route: string;
  slug: string;
  kind: Kind;
  /** what the inventory expects for this identity on this route */
  expect: string;
};

const TARGETS: Target[] = [
  // ── Content domain: whole-route denial vs the control ────────────────────
  { id: "WORK-09", route: "/content", slug: "dam-only", kind: "probe", expect: "whole-page refusal (content_access_enabled=false)" },
  { id: "WORK-09", route: "/content", slug: "super-admin", kind: "control", expect: "full content workshop" },
  { id: "WORK-09", route: "/content", slug: "source-user", kind: "absence", expect: "no in-page read-only UI exists -> full editable page" },
  { id: "WORK-09", route: "/content", slug: "clone-user", kind: "cross-workspace", expect: "cross-workspace content_user sees full UI" },

  { id: "KNOW-09", route: "/content/knowledge", slug: "dam-only", kind: "probe", expect: "whole-page refusal" },
  { id: "KNOW-09", route: "/content/knowledge", slug: "super-admin", kind: "control", expect: "full knowledge base" },
  { id: "KNOW-09", route: "/content/knowledge", slug: "source-user", kind: "absence", expect: "no in-page read-only UI" },

  { id: "REPORT-07", route: "/content/reports", slug: "dam-only", kind: "probe", expect: "whole-page refusal" },
  { id: "REPORT-07", route: "/content/reports", slug: "super-admin", kind: "control", expect: "full reports page" },
  { id: "REPORT-07", route: "/content/reports", slug: "source-user", kind: "absence", expect: "no in-page read-only UI" },

  { id: "PUBLISH-11", route: "/content/publish", slug: "dam-only", kind: "probe", expect: "whole-page refusal" },
  { id: "PUBLISH-11", route: "/content/publish", slug: "super-admin", kind: "control", expect: "full publish centre" },
  { id: "PUBLISH-11", route: "/content/publish", slug: "source-user", kind: "absence", expect: "no in-page read-only UI" },

  { id: "OFFER-16", route: "/content/offers", slug: "dam-only", kind: "probe", expect: "whole-page refusal" },
  { id: "OFFER-16", route: "/content/offers", slug: "super-admin", kind: "control", expect: "full offer list, editable" },
  { id: "OFFER-16", route: "/content/offers", slug: "source-user", kind: "absence", expect: "no in-page read-only UI" },
  { id: "OFFER-16", route: "/content/offers", slug: "clone-user", kind: "cross-workspace", expect: "cross-workspace content_user sees full UI" },

  // ── DAM domain: dam_binding_enabled=false -> menu hidden ─────────────────
  { id: "DAM-15", route: "/dam", slug: "content-only", kind: "probe", expect: "DAM nav group hidden; route itself may still render" },
  { id: "DAM-15", route: "/dam", slug: "source-user", kind: "probe", expect: "DAM nav group hidden; route itself may still render" },
  { id: "DAM-15", route: "/dam", slug: "super-admin", kind: "control", expect: "DAM group visible + media grid" },
  { id: "DAM-15", route: "/dam", slug: "clone-admin", kind: "cross-workspace", expect: "other workspace's DAM binding" },

  // ── Shell: nav group gating (captured on /settings, which renders for all) ─
  { id: "SHELL-12", route: "/settings", slug: "content-only", kind: "probe", expect: "DAM group absent, Content group present" },
  { id: "SHELL-12", route: "/settings", slug: "super-admin", kind: "control", expect: "both groups present" },
  { id: "SHELL-11", route: "/settings", slug: "dam-only", kind: "probe", expect: "Content group absent, DAM group present" },
  { id: "SHELL-11", route: "/settings", slug: "super-admin", kind: "control", expect: "both groups present" },

  // ── Admin console: governance entry for non-global admins ────────────────
  { id: "ADMIN-09", route: "/admin/users", slug: "source-admin", kind: "probe", expect: "workspace_admin: governance entry absent" },
  { id: "ADMIN-09", route: "/admin/users", slug: "clone-admin", kind: "probe", expect: "workspace_admin (other ws): governance entry absent" },
  { id: "ADMIN-09", route: "/admin/users", slug: "source-user", kind: "probe", expect: "content_user: console not intended for them" },
  { id: "ADMIN-09", route: "/admin/users", slug: "super-admin", kind: "control", expect: "governance entry present" },

  // ── Settings: global-admin only since add-web-route-guards ───────────────
  // A non-global-admin no longer reaches the tab strip at all: the shared route
  // refusal replaces the page, so "credentials + scenes hidden" is unobservable.
  { id: "SET-10", route: "/settings", slug: "source-user", kind: "probe", expect: "whole-route refusal (settings is global-admin only)" },
  { id: "SET-10", route: "/settings", slug: "source-admin", kind: "probe", expect: "whole-route refusal (workspace_admin is not a global admin)" },
  { id: "SET-10", route: "/settings", slug: "super-admin", kind: "control", expect: "credentials + scenes tabs present" },
];

type Row = {
  id: string;
  route: string;
  slug: string;
  kind: Kind;
  axis: "A";
  expect: string;
  state: string;
  absence?: boolean;
  absentForm?: string;
  shot: string;
  trigger: string;
  hits: string[];
  notes: string;
  status?: number;
  finalUrl?: string;
  redirected?: boolean;
  refusal?: boolean;
  refusalCopy?: string;
  sidebarText?: string;
  navGroups?: string[];
  navItems?: string[];
  mainText?: string;
  controlHits?: {
    governanceButton?: boolean;
    credentialsTab?: boolean;
    scenesTab?: boolean;
    tabsVisible?: string[];
    mainButtons?: string[];
    inputsInMain?: number;
    fileInputs?: number;
  };
  apiForbidden?: { url: string; status: number }[];
  apiErrors?: { url: string; status: number }[];
  consoleErrors?: string[];
  error?: string;
};

const rows: Row[] = [];

// Copy changed with add-web-route-guards: the Content refusal no longer blames
// role assignment, and a refused area now renders the shared route refusal whose
// titles all start with 「当前账号」.
const CONTENT_REFUSAL = "没有权限访问 Content 功能";
const CONTENT_REFUSAL_BODY = "当前账号的 Content 访问没有打开";
const ROUTE_REFUSAL_LEAD = "当前账号";
const SETTINGS_NO_ACCESS = "当前账号无权查看或修改此设置";

/**
 * State IDs whose inventory expectation is an in-page read-only ("A3") form.
 * Evidence in this partition shows that form does not exist in the
 * implementation, so these rows carry `absence: true` and the screenshot records
 * what the route renders instead (a whole-route refusal panel, or -- for a
 * signed-in content_user -- the completely unmodified editable page).
 */
const ABSENT_EXPECTED_FORM = new Set(["KNOW-09", "REPORT-07", "PUBLISH-11", "OFFER-16"]);

async function ensureSidebarExpanded(page: Page) {
  // Wide sidebar is the default; the layout collapses it under 768px. If the
  // group labels are missing the sidebar is collapsed, so expand it once and
  // re-measure rather than screenshotting an icon rail.
  const text = await page
    .evaluate(() => document.querySelector("aside.fixed")?.textContent ?? "")
    .catch(() => "");
  if (text.includes("域")) return;
  const toggle = page.locator('button[aria-label="Toggle sidebar"]');
  if ((await toggle.count()) === 0) return;
  await toggle.first().click({ force: true }).catch(() => {});
  await page.waitForTimeout(700);
}

async function probe(page: Page, t: Target): Promise<Row> {
  const apiErrors: { url: string; status: number }[] = [];
  const consoleErrors: string[] = [];
  const onResponse = (r: { url: () => string; status: () => number }) => {
    const status = r.status();
    if (status >= 400) apiErrors.push({ url: r.url().slice(0, 240), status });
  };
  const onConsole = (m: { type: () => string; text: () => string }) => {
    if (m.type() === "error") consoleErrors.push(m.text().slice(0, 260));
  };
  page.on("response", onResponse);
  page.on("console", onConsole);

  const row: Row = {
    id: t.id,
    route: t.route,
    slug: t.slug,
    kind: t.kind,
    axis: "A",
    expect: t.expect,
    state: t.kind === "control" ? "A0 有权（对照）" : "A1 无权限",
    shot: "",
    trigger: `storageState=${t.slug}.json, goto ${t.route}`,
    hits: [],
    notes: "",
  };

  try {
    const resp = await page.goto(`${BASE}${t.route}`, {
      waitUntil: "domcontentloaded",
      timeout: 30_000,
    });
    await page.waitForLoadState("networkidle", { timeout: 20_000 }).catch(() => {});
    await page.waitForTimeout(1_500);
    await ensureSidebarExpanded(page);
    await page.waitForTimeout(600);

    const shot = path.join(OUT_DIR, `${t.id}__${t.slug}.png`);
    await page.screenshot({ path: shot, fullPage: true });

    const shape = await page.evaluate(() => {
      const txt = (el: Element | null) => (el?.textContent ?? "").trim().replace(/\s+/g, " ");
      const fixed = document.querySelector("aside.fixed");
      const main = document.querySelector("main");
      const vis = (el: Element) => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
      };
      const navItems = fixed
        ? Array.from(fixed.querySelectorAll("a[href]"))
            .filter((a) => vis(a))
            .map((a) => txt(a) || a.getAttribute("href") || "")
            .filter(Boolean)
        : [];
      const sidebarText = fixed ? (fixed as HTMLElement).innerText.replace(/\s+/g, " ").trim() : "";
      // Group labels carry Tailwind `uppercase`, so the DOM text is
      // "CONTENT 内容生产域". Match case-insensitively on the Chinese suffix so
      // the check is about the group being rendered, not its letter case.
      const navGroups = ["素材资产域", "内容生产域", "系统管理"].filter((g) =>
        sidebarText.includes(g),
      );
      const mainButtons = main
        ? Array.from(main.querySelectorAll("button"))
            .filter((b) => vis(b))
            .map((b) =>
              (b.getAttribute("aria-label") || txt(b) || b.getAttribute("title") || "").trim(),
            )
            .filter(Boolean)
            .slice(0, 50)
        : [];
      // The settings page renders its tab rail inside a plain <aside>, so tab
      // labels are read from the non-fixed asides only.
      const subAside = Array.from(document.querySelectorAll("aside")).filter(
        (a) => !a.classList.contains("fixed"),
      );
      const subAsideText = subAside.map((a) => (a as HTMLElement).innerText.replace(/\s+/g, " ")).join(" ");
      const allButtons = main
        ? Array.from(main.querySelectorAll("button")).filter((b) => vis(b))
        : [];
      return {
        finalUrl: window.location.href,
        sidebarText,
        navGroups,
        navItems: navItems.slice(0, 40),
        mainText: main ? (main as HTMLElement).innerText.replace(/\s+/g, " ").trim().slice(0, 3_000) : "",
        bodyText: document.body.innerText.replace(/\s+/g, " ").slice(0, 5_000),
        subAsideText,
        mainH2s: main
          ? Array.from(main.querySelectorAll("h1, h2"))
              .map((h) => txt(h))
              .filter(Boolean)
              .slice(0, 12)
          : [],
        mainButtons,
        disabledMainButtons: allButtons
          .filter((b) => (b as HTMLButtonElement).disabled)
          .map((b) => (b.getAttribute("aria-label") || txt(b) || "").trim())
          .filter(Boolean)
          .slice(0, 30),
        inputsInMain: main ? main.querySelectorAll("input, select, textarea").length : 0,
        enabledInputsInMain: main
          ? Array.from(main.querySelectorAll("input, select, textarea")).filter(
              (el) => !(el as HTMLInputElement).disabled,
            ).length
          : 0,
        fileInputs: document.querySelectorAll('input[type="file"]').length,
      };
    });

    const bodyText = shape.bodyText;
    const refusal = bodyText.includes(CONTENT_REFUSAL) || bodyText.includes("当前账号未开通 Content 内容生产");
    const routeRefusal = bodyText.includes(ROUTE_REFUSAL_LEAD);
    const hits: string[] = [];
    if (refusal) {
      hits.push(`整路由拒绝页：${CONTENT_REFUSAL}`);
      const m = bodyText.match(/(没有权限访问 Content 功能|当前账号未开通 Content 内容生产)[^]{0,140}/);
      if (m) row.refusalCopy = m[0];
    }
    if (routeRefusal && !refusal) {
      hits.push("共享路由拒绝页（当前账号…）");
      const m = bodyText.match(/当前账号[^]{0,140}/);
      if (m) row.refusalCopy = m[0];
    }
    if (bodyText.includes(CONTENT_REFUSAL_BODY)) hits.push("拒绝文案（Content 访问未打开）");
    if (bodyText.includes(SETTINGS_NO_ACCESS)) hits.push(`页内提示：${SETTINGS_NO_ACCESS}…`);
    if (bodyText.includes("正在验证 Content 管理员权限")) hits.push("仍在「正在验证 Content 管理员权限…」骨架态");

    const tabsVisible = ["API 凭证", "单场景覆盖", "MCP 接入", "预测设置", "发布配置", "本机界面语言"].filter(
      (label) => shape.subAsideText.includes(label),
    );

    const controlHits = {
      governanceButton: shape.mainButtons.some((b) => b.includes("治理")),
      credentialsTab: tabsVisible.includes("API 凭证"),
      scenesTab: tabsVisible.includes("单场景覆盖"),
      tabsVisible,
      mainButtons: shape.mainButtons,
      mainH2s: shape.mainH2s,
      disabledMainButtons: shape.disabledMainButtons,
      inputsInMain: shape.inputsInMain,
      enabledInputsInMain: shape.enabledInputsInMain,
      fileInputs: shape.fileInputs,
      navGroupFlags: {
        damGroup: shape.navGroups.includes("素材资产域"),
        contentGroup: shape.navGroups.includes("内容生产域"),
        adminGroup: shape.navGroups.includes("系统管理"),
      },
    };

    Object.assign(row, {
      status: resp?.status(),
      finalUrl: shape.finalUrl,
      redirected: shape.finalUrl.split("?")[0] !== `${BASE}${t.route}`,
      refusal,
      state: refusal
        ? "A1 整路由拒绝页"
        : t.kind === "control"
        ? "A0 有权（对照）"
        : t.kind === "absence"
        ? "A0 有权（期望 A3 只读态，实现不存在）"
        : t.kind === "cross-workspace"
        ? "A0 有权（跨 Workspace）"
        : "A2 控件/菜单隐藏（无整页拒绝）",
      absence: ABSENT_EXPECTED_FORM.has(t.id) || undefined,
      absentForm: ABSENT_EXPECTED_FORM.has(t.id)
        ? "页内只读/禁用（A3）期望形态在实现上不存在；本行记录该路由实际渲染的形态"
        : undefined,
      sidebarText: shape.sidebarText.slice(0, 600),
      navGroups: shape.navGroups,
      navItems: shape.navItems,
      mainText: shape.mainText.slice(0, 900),
      controlHits,
      apiForbidden: apiErrors.filter((e) => e.status === 403),
      apiErrors: apiErrors.slice(0, 25),
      consoleErrors: consoleErrors.slice(0, 12),
      hits,
      shot: path.relative(ROOT, shot).replace(/\\/g, "/"),
    });
    return row;
  } catch (err) {
    row.error = String(err).slice(0, 400);
    row.consoleErrors = consoleErrors.slice(0, 12);
    row.apiErrors = apiErrors.slice(0, 25);
    return row;
  } finally {
    page.off("response", onResponse);
    page.off("console", onConsole);
  }
}

test.describe.configure({ mode: "serial" });

test("A axis: 7 identities x permission states (isolated stack 3105)", async ({ browser }) => {
  test.setTimeout(900_000);
  fs.mkdirSync(OUT_DIR, { recursive: true });

  for (const t of TARGETS) {
    const session = SESS(t.slug);
    expect(fs.existsSync(session), `session file for ${t.slug}`).toBeTruthy();
    const context = await browser.newContext({
      storageState: session,
      viewport: { width: 1440, height: 900 },
      baseURL: BASE,
    });
    const page = await context.newPage();
    const row = await probe(page, t);
    rows.push(row);
    // eslint-disable-next-line no-console
    console.log(
      `${row.id}__${row.slug} status=${row.status} refusal=${row.refusal} groups=[${(row.navGroups ?? []).join("|")}] tabs=[${(row.controlHits?.tabsVisible ?? []).join("|")}] gov=${row.controlHits?.governanceButton}`,
    );
    await context.close();
  }

  fs.writeFileSync(SIDECAR, rows.map((r) => JSON.stringify(r)).join("\n") + "\n", "utf8");
  // eslint-disable-next-line no-console
  console.log(`A-axis rows: ${rows.length} -> ${SIDECAR}`);
});
