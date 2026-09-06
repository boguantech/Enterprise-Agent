const { chromium } = await import('file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/frontend/node_modules/@playwright/test/index.mjs');
const base = 'file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/.tmp-landing-page/prototypes/';
const files = process.argv.slice(2);
const b = await chromium.launch();
let fail = 0;

for (const f of files) {
  for (const w of [320, 375, 390, 414, 768, 1024, 1440]) {
    const p = await b.newPage({ viewport: { width: w, height: 900 } });
    await p.goto(base + f, { waitUntil: 'load' });
    await p.waitForTimeout(500);
    const r = await p.evaluate(() => {
      const lh = (el) => parseFloat(getComputedStyle(el).lineHeight) || 0;
      const lines = (el) => Math.round(el.getBoundingClientRect().height / (lh(el) || 1));

      /* gate 34 — no horizontal overflow; overflow-x must be clip, not hidden */
      const overflow = document.documentElement.scrollWidth > window.innerWidth + 1;
      const clipOk = ['clip'].includes(getComputedStyle(document.body).overflowX);

      /* gate 49 — a clickable *text label* must not wrap to 2 lines.
         Block links that intentionally stack rows are not labels; skip them. */
      const isLabelLink = (a) => {
        if (a.classList.contains('skip')) return false;          // off-screen until focused
        const kids = [...a.children];
        if (kids.some((k) => ['block', 'grid', 'flex', 'list-item'].includes(getComputedStyle(k).display))) return false;
        if (kids.length > 1) {
          const tops = new Set(kids.map((k) => Math.round(k.getBoundingClientRect().top)));
          if (tops.size > 1) return false;                        // children on different rows
        }
        return true;
      };
      const wrappedLabels = [...document.querySelectorAll('a')]
        .filter((a) => a.textContent.trim() && isLabelLink(a) && lines(a) > 1)
        .map((a) => a.textContent.trim().replace(/\s+/g, ' ').slice(0, 30));

      /* any element wider than the viewport */
      const wide = [...document.querySelectorAll('body *')]
        .filter((el) => el.getBoundingClientRect().width > window.innerWidth + 1)
        .map((el) => String(el.className || el.tagName));

      /* tap targets: effective hit area (box + any ::before extension) must reach ~40px tall.
         Measured by real hit-testing at the target's edges, not by the box alone. */
      const smallTaps = [...document.querySelectorAll('a, button')]
        .filter((el) => {
          if (el.classList.contains('skip')) return false;
          const r = el.getBoundingClientRect();
          if (r.width <= 0 || r.height <= 0) return false;
          const cx = r.left + r.width / 2;
          const probe = (y) => {
            if (y < 0 || y > window.innerHeight) return true;   // off-screen: can't disprove
            const hit = document.elementFromPoint(cx, y);
            return !!hit && (hit === el || el.contains(hit) || hit.closest('a,button') === el);
          };
          const want = 40;
          const grow = (want - r.height) / 2;
          if (grow <= 0) return false;
          return !(probe(r.top - grow + 1) && probe(r.bottom + grow - 1));
        })
        .map((el) => el.textContent.trim().replace(/\s+/g, ' ').slice(0, 20));

      /* italic headings — gate 38a */
      const italicHeads = [...document.querySelectorAll('h1,h2,h3,h4')]
        .filter((el) => getComputedStyle(el).fontStyle !== 'normal').length;

      /* banned surface effects */
      const banned = [...document.querySelectorAll('body *')].filter((el) => {
        const s = getComputedStyle(el);
        const bgImg = s.backgroundImage || '';
        const isGradText = s.webkitBackgroundClip === 'text' || s.backgroundClip === 'text';
        const hasBlurFilter = (s.backdropFilter || '').includes('blur') && !el.closest('nav');
        return isGradText || hasBlurFilter || /conic-gradient/.test(bgImg);
      }).length;

      const h1 = document.querySelector('h1');
      return {
        overflow, clipOk, wrappedLabels,
        wide: [...new Set(wide)].slice(0, 5),
        smallTaps: [...new Set(smallTaps)].slice(0, 5),
        italicHeads, banned,
        h1px: h1 ? Math.round(parseFloat(getComputedStyle(h1).fontSize)) : null,
        h1lines: h1 ? lines(h1) : null,
      };
    });

    const bad =
      r.overflow || !r.clipOk || r.wrappedLabels.length || r.wide.length ||
      r.italicHeads || r.banned || (w <= 414 && r.smallTaps.length);
    if (bad) fail++;
    console.log(`${bad ? 'FAIL' : 'ok  '} ${f.replace('.html', '')} @${w}`, JSON.stringify(r));
    await p.close();
  }
}
await b.close();
console.log(fail ? `\n${fail} viewport(s) failed` : '\nall viewports pass');
process.exit(fail ? 1 : 0);
