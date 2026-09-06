const { chromium } = await import('file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/frontend/node_modules/@playwright/test/index.mjs');
const base = 'file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/.tmp-landing-page/prototypes/';
const file = process.argv[2];
const b = await chromium.launch();
let fail = 0;

for (const w of [768, 1024, 1440]) {
  const p = await b.newPage({ viewport: { width: w, height: 900 } });
  await p.goto(base + file, { waitUntil: 'load' });
  await p.waitForTimeout(400);

  // How tall is the sticky nav, and where does the nav sit once scrolled?
  const navBottom = await p.evaluate(() => {
    const n = document.querySelector('.nav');
    return n ? Math.round(n.getBoundingClientRect().bottom) : 0;
  });

  // nav anchors + the four chain rows that jump to the stage sections
  for (const id of ['chain', 'surface', 'stage-01', 'stage-02', 'stage-03', 'stage-04']) {
    // click the in-page anchor the way a user would
    await p.evaluate(() => window.scrollTo(0, 0));
    await p.waitForTimeout(200);
    await p.locator(`a[href="#${id}"]`).first().click();
    await p.waitForTimeout(900);   // smooth scroll needs to finish

    const r = await p.evaluate((id) => {
      const el = document.getElementById(id);
      const nav = document.querySelector('.nav');
      // The first thing a user must be able to read is the section's topmost
      // visible content, which is the eyebrow label — not the h2 below it.
      const first = el.querySelector('.label') || el.querySelector('h2');
      return {
        secTop: Math.round(el.getBoundingClientRect().top),
        firstTop: Math.round(first.getBoundingClientRect().top),
        firstText: first.textContent.trim().replace(/\s+/g, ' ').slice(0, 16),
        headTop: Math.round(el.querySelector('h2').getBoundingClientRect().top),
        navBottom: Math.round(nav.getBoundingClientRect().bottom),
      };
    }, id);

    // Nothing at the top of the section may land underneath the sticky nav.
    const occluded = r.firstTop < r.navBottom;
    if (occluded) fail++;
    console.log(
      `${occluded ? 'FAIL' : 'ok  '} @${w} #${id}`,
      `secTop=${r.secTop} first("${r.firstText}")=${r.firstTop}`,
      `navBottom=${r.navBottom} gap=${r.firstTop - r.navBottom} headTop=${r.headTop}`,
    );
  }
  await p.close();
}
await b.close();
console.log(fail ? `\n${fail} anchor target(s) occluded by sticky nav` : '\nall anchors clear of sticky nav');
process.exit(fail ? 1 : 0);
