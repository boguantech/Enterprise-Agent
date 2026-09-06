const { chromium } = await import('file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/frontend/node_modules/@playwright/test/index.mjs');
const base = 'file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/.tmp-landing-page/prototypes/';
const out = 'C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/.tmp-landing-page/prototypes/';
const [file, width, ...sels] = process.argv.slice(2);
const w = Number(width);
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: w, height: 900 }, deviceScaleFactor: 2 });
await p.goto(base + file, { waitUntil: 'load' });
await p.evaluate(async () => {
  const step = window.innerHeight * 0.8;
  for (let y = 0; y < document.body.scrollHeight; y += step) {
    window.scrollTo(0, y);
    await new Promise((r) => setTimeout(r, 90));
  }
  window.scrollTo(0, 0);
  await new Promise((r) => setTimeout(r, 1200));
});
for (const sel of sels) {
  const el = p.locator(sel).first();
  const name = sel.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '');
  await el.scrollIntoViewIfNeeded();
  await p.waitForTimeout(300);
  await el.screenshot({ path: `${out}crop-${w}-${name}.png` });
  console.log('cropped', sel);
}
await b.close();
