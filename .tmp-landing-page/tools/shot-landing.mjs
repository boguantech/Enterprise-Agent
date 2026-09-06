const { chromium } = await import('file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/frontend/node_modules/@playwright/test/index.mjs');
const base = 'file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/.tmp-landing-page/prototypes/';
const out  = 'C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/.tmp-landing-page/prototypes/';
const files = process.argv.slice(2);
const sizes = [{ w: 1440, h: 1000, tag: '1440' }, { w: 390, h: 844, tag: '390' }, { w: 320, h: 800, tag: '320' }];
const b = await chromium.launch();
for (const f of files) {
  for (const s of sizes) {
    const p = await b.newPage({ viewport: { width: s.w, height: s.h }, deviceScaleFactor: 1 });
    await p.goto(base + f, { waitUntil: 'load' });
    // Scroll through the page so viewport-triggered reveals fire, then return to top.
    await p.evaluate(async () => {
      const step = window.innerHeight * 0.8;
      for (let y = 0; y < document.body.scrollHeight; y += step) {
        window.scrollTo(0, y);
        await new Promise((r) => setTimeout(r, 90));
      }
      window.scrollTo(0, 0);
      await new Promise((r) => setTimeout(r, 1200));   // let reveal transitions settle
    });
    const scrollW = await p.evaluate(() => document.documentElement.scrollWidth);
    const hidden = await p.evaluate(() =>
      [...document.querySelectorAll('.reveal')].filter((el) => getComputedStyle(el).opacity !== '1').length);
    console.log(f, s.tag, 'scrollW=' + scrollW, 'overflow=' + (scrollW > s.w + 1), 'stillHidden=' + hidden);
    await p.screenshot({ path: out + f.replace('.html', '') + '-' + s.tag + '.png', fullPage: true });
    await p.close();
  }
}
await b.close();
