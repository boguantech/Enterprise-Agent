import { expect, test, type Browser, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

/**
 * 首发页浏览器验收。
 *
 * 口径来源：.tmp-landing-page/research/09-acceptance-criteria.md
 * 由 .tmp-landing-page/tools/ 下四个量测脚本迁移而来：
 *   check-landing.mjs  → 七档门禁（R1–R7）
 *   check-anchor.mjs   → 锚点落点净空（A1–A2）
 *   check-degrade.mjs  → 降级三态内容一致（M2–M3）
 *   shot-landing.mjs   → 揭示无滞留（M1）
 *
 * LANDING_URL 可指向原型 file:// 以先验证测试自身正确性（轮次 20 定的做法）。
 */
const BASE = process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005";
const TARGET = process.env.LANDING_URL ?? `${BASE}/`;
const EVIDENCE_DIR = path.resolve(__dirname, "../../output/playwright/landing-page");

// 七档：320 起因为它是仍需支持的最窄真机宽度
const WIDTHS = [320, 375, 390, 414, 768, 1024, 1440] as const;
// 锚点：导航两个 + S1 链路四行指向的四个阶段
const ANCHORS = ["chain", "surface", "stage-01", "stage-02", "stage-03", "stage-04"] as const;

test.beforeAll(() => {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
});

/** 滚完整页让揭示全部触发，再回顶并等过渡落定。 */
async function scrollThrough(page: Page) {
  await page.evaluate(async () => {
    const step = window.innerHeight * 0.8;
    for (let y = 0; y < document.body.scrollHeight; y += step) {
      window.scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 90));
    }
    window.scrollTo(0, 0);
  });
  await page.waitForTimeout(1200);
}

test.describe("首发页 · 七档响应式门禁", () => {
  for (const width of WIDTHS) {
    test(`@${width} 无溢出 · 无折行可点标签 · 触摸区达标 · 无禁用效果`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(TARGET, { waitUntil: "load" });
      await scrollThrough(page);

      const result = await page.evaluate(() => {
        const vw = window.innerWidth;

        // R3：gate 49 只针对「文本标签」折行。块级堆叠链接（数字+名称+说明）不算。
        const isLabelLink = (a: Element) => {
          // 跳转链接未聚焦时在视口外，量不到真实尺寸
          if (a.classList.contains("skip") || a.classList.contains("lp-skip")) return false;
          const kids = [...a.children];
          if (kids.some((k) => ["block", "grid", "flex", "list-item"].includes(getComputedStyle(k).display))) {
            return false;
          }
          if (kids.length > 1) {
            const tops = new Set(kids.map((k) => Math.round(k.getBoundingClientRect().top)));
            if (tops.size > 1) return false;
          }
          return true;
        };

        const wrappedLabels: string[] = [];
        document.querySelectorAll("a").forEach((a) => {
          if (!isLabelLink(a)) return;
          const cs = getComputedStyle(a);
          const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.5;
          const lines = Math.round(a.getBoundingClientRect().height / lh);
          if (lines > 1) wrappedLabels.push((a.textContent ?? "").trim().slice(0, 20));
        });

        const wide: string[] = [];
        document.querySelectorAll("body *").forEach((el) => {
          const r = el.getBoundingClientRect();
          if (r.width > vw + 1) wide.push(el.tagName + "." + String(el.className).slice(0, 30));
        });

        // R5：触摸区用真实命中测试，不信任盒子尺寸（.tap 用不占布局的伪元素扩域）
        const smallTaps: string[] = [];
        document.querySelectorAll("a, button").forEach((el) => {
          if (el.classList.contains("skip") || el.classList.contains("lp-skip")) return;
          const r = el.getBoundingClientRect();
          if (r.width <= 0 || r.height <= 0) return;
          const grow = (40 - r.height) / 2;
          if (grow <= 0) return;
          const cx = r.left + r.width / 2;
          const probe = (y: number) => {
            // 探测点在视口外时 elementFromPoint 返回 null，此时无法证伪，不算失败。
            // 漏掉这一条会把视口下方的页脚链接误报为触摸区不足。
            if (y < 0 || y > window.innerHeight) return true;
            const hit = document.elementFromPoint(cx, y);
            return !!hit && (hit === el || el.contains(hit) || hit.closest("a,button") === el);
          };
          if (!probe(r.top - grow + 1) || !probe(r.bottom + grow - 1)) {
            smallTaps.push((el.textContent ?? "").trim().replace(/\s+/g, " ").slice(0, 20) || el.tagName);
          }
        });

        let italicHeads = 0;
        document.querySelectorAll("h1,h2,h3,h4").forEach((h) => {
          if (getComputedStyle(h).fontStyle !== "normal") italicHeads++;
        });

        // R7：渐变文字 / 导航外的毛玻璃 / 锥形渐变，三类一律禁止
        let banned = 0;
        document.querySelectorAll("body *").forEach((el) => {
          const cs = getComputedStyle(el);
          if (cs.webkitBackgroundClip === "text" || cs.backgroundClip === "text") banned++;
          if (cs.backdropFilter && cs.backdropFilter !== "none" && !el.closest("nav")) banned++;
          if (cs.backgroundImage.includes("conic-gradient")) banned++;
        });

        const h1 = document.querySelector("h1");
        const h1cs = h1 ? getComputedStyle(h1) : null;

        return {
          overflow: document.documentElement.scrollWidth > vw + 1,
          overflowX: getComputedStyle(document.body).overflowX,
          wrappedLabels,
          wide,
          smallTaps,
          italicHeads,
          banned,
          h1px: h1cs ? Math.round(parseFloat(h1cs.fontSize)) : 0,
        };
      });

      expect(result.overflow, `@${width} 出现横向滚动`).toBe(false);
      expect(result.wrappedLabels, `@${width} 可点文本折行`).toEqual([]);
      expect(result.wide, `@${width} 元素超出视口宽度`).toEqual([]);
      expect(result.italicHeads, `@${width} 出现斜体标题`).toBe(0);
      expect(result.banned, `@${width} 出现禁用表面效果`).toBe(0);
      expect(result.h1px, `@${width} h1 字号异常`).toBeGreaterThan(20);
      // 触摸区只在触屏档位（≤414px）判定失败：鼠标指针精度高，桌面档不需要 40px 命中区。
      if (width <= 414) {
        expect(result.smallTaps, `@${width} 触摸区不足 40px`).toEqual([]);
      }
    });
  }
});

test.describe("首发页 · 锚点落点", () => {
  for (const width of [768, 1024, 1440]) {
    test(`@${width} 六个锚点落点均让开吸顶导航`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(TARGET, { waitUntil: "load" });
      await page.waitForTimeout(400);

      for (const id of ANCHORS) {
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(200);
        await page.locator(`a[href="#${id}"]`).first().click();
        await page.waitForTimeout(900);

        const r = await page.evaluate((anchorId) => {
          const el = document.getElementById(anchorId)!;
          const nav = document.querySelector("nav")!;
          // 断言对象必须是区块顶部第一个可读元素（眉标签），不是 h2——
          // h2 在标签下方 30–60px，用它会漏判「标签已被导航压住」。
          const first = el.querySelector(".lp-label, .label") ?? el.querySelector("h2")!;
          return {
            firstTop: Math.round(first.getBoundingClientRect().top),
            navBottom: Math.round(nav.getBoundingClientRect().bottom),
          };
        }, id);

        const gap = r.firstTop - r.navBottom;
        expect(gap, `@${width} #${id} 落点被导航遮挡`).toBeGreaterThan(0);
        // 上界防的是「scroll-margin-top 与区块内边距叠加出巨大空白」这个真实缺陷
        expect(gap, `@${width} #${id} 落点空白过量（${gap}px）`).toBeLessThan(140);
      }
    });
  }
});

test.describe("首发页 · 降级与揭示", () => {
  /** 量三个数：揭示滞留数、可读元素数、可见文本字符数。 */
  async function measure(browser: Browser, opts: Parameters<Browser["newContext"]>[0], scroll: boolean) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, ...opts });
    const page = await ctx.newPage();
    await page.goto(TARGET, { waitUntil: "load" });
    if (scroll) await scrollThrough(page);
    else await page.waitForTimeout(600);

    const r = await page.evaluate(() => {
      const reveals = [...document.querySelectorAll(".reveal, [data-reveal]")];
      return {
        stillHidden: reveals.filter((el) => getComputedStyle(el).opacity !== "1").length,
        readable: [...document.querySelectorAll("h1,h2,h3,p,li,span")].filter((el) => {
          const cs = getComputedStyle(el);
          return (
            cs.opacity !== "0" &&
            cs.visibility !== "hidden" &&
            cs.display !== "none" &&
            (el.textContent ?? "").trim().length > 0
          );
        }).length,
        textChars: document.body.innerText.replace(/\s+/g, "").length,
      };
    });
    await ctx.close();
    return r;
  }

  test("正常态滚完整页后无揭示滞留", async ({ browser }) => {
    const r = await measure(browser, {}, true);
    expect(r.stillHidden, "有 .reveal 元素滞留在不可见态").toBe(0);
  });

  test("禁用 JS 与减弱动效两态下内容完整且与正常态一致", async ({ browser }) => {
    const normal = await measure(browser, {}, true);
    const noJs = await measure(browser, { javaScriptEnabled: false }, false);
    const reduced = await measure(browser, { reducedMotion: "reduce" }, false);

    // 这是「内容黑洞」缺陷的回归保障：默认 opacity:0 会让未滚到的区块永久不可见。
    expect(noJs.stillHidden, "禁用 JS 时有内容不可见").toBe(0);
    expect(reduced.stillHidden, "减弱动效时有内容不可见").toBe(0);

    // 只查隐藏计数不够：若内容被换成 display:none，计数仍是 0 但内容已消失。
    expect(Math.abs(noJs.textChars - normal.textChars), "禁用 JS 时文本量与正常态不一致").toBeLessThanOrEqual(2);
    expect(Math.abs(reduced.textChars - normal.textChars), "减弱动效时文本量与正常态不一致").toBeLessThanOrEqual(2);
    expect(noJs.readable).toBeGreaterThanOrEqual(normal.readable - 2);
    expect(reduced.readable).toBeGreaterThanOrEqual(normal.readable - 2);
  });
});

test.describe("首发页 · 公开可达与登录兼容", () => {
  test("未登录访问 / 得到首发页，不跳转登录", async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();
    const res = await page.goto(TARGET, { waitUntil: "load" });

    expect(res?.status()).toBe(200);
    expect(page.url(), "访问 / 被重定向").not.toContain("/login");
    await expect(page.locator("h1")).toContainText("一次读懂");
    await scrollThrough(page);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "landing-desktop.png"), fullPage: true });
    await ctx.close();
  });

  test("移动档：导航锚点隐藏、仅登录可见、无横向滚动", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(TARGET, { waitUntil: "load" });
    await page.waitForTimeout(400);

    // gate 49 修复的预期结果：窄屏隐藏锚点，导航只剩登录
    for (const id of ["chain", "surface"]) {
      await expect(page.locator(`nav a[href="#${id}"]`)).toBeHidden();
    }
    await expect(page.locator('nav a[href="/login"]')).toBeVisible();

    await scrollThrough(page);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "landing-narrow.png"), fullPage: true });
  });

  test("点击导航登录到达 /login 且表单可用", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(TARGET, { waitUntil: "load" });
    await page.locator('nav a[href="/login"]').click();
    await page.waitForURL(/\/login/);
    await expect(page.locator("#login-email")).toBeVisible();
    await expect(page.locator("#login-password")).toBeVisible();
  });
});
