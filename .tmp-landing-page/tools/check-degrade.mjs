const { chromium } = await import('file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/frontend/node_modules/@playwright/test/index.mjs');
const base = 'file:///C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/.tmp-landing-page/prototypes/';
const out = 'C:/Users/24965/Desktop/reset-worktrees/feat-submit-adapters/.tmp-landing-page/prototypes/';
const file = process.argv[2];
const b = await chromium.launch();
let fail = 0;

// Baseline: JS on, motion allowed, after a full scroll pass.
async function measure(ctx, tag, scroll) {
  const p = await ctx.newPage();
  await p.setViewportSize({ width: 1440, height: 900 });
  await p.goto(base + file, { waitUntil: 'load' });
  if (scroll) {
    await p.evaluate(async () => {
      const step = window.innerHeight * 0.8;
      for (let y = 0; y < document.body.scrollHeight; y += step) {
        window.scrollTo(0, y);
        await new Promise((r) => setTimeout(r, 90));
      }
      window.scrollTo(0, 0);
      await new Promise((r) => setTimeout(r, 1200));
    });
  } else {
    await p.waitForTimeout(600);
  }
  const r = await p.evaluate(() => {
    const reveals = [...document.querySelectorAll('.reveal')];
    const hidden = reveals.filter((el) => getComputedStyle(el).opacity !== '1');
    // Text actually painted on screen, regardless of scroll position.
    const readable = [...document.querySelectorAll('h1,h2,h3,p,li,span')]
      .filter((el) => {
        const s = getComputedStyle(el);
        return s.opacity !== '0' && s.visibility !== 'hidden' && s.display !== 'none'
          && el.textContent.trim().length > 0;
      }).length;
    return {
      reveals: reveals.length,
      hidden: hidden.length,
      hiddenSample: hidden.slice(0, 3).map((el) => el.className),
      readable,
      hasJsReveal: document.documentElement.classList.contains('js-reveal'),
      bodyText: document.body.innerText.replace(/\s+/g, '').length,
    };
  });
  console.log(`${tag.padEnd(22)} reveals=${r.reveals} hidden=${r.hidden} readableEls=${r.readable} textChars=${r.bodyText} js-reveal=${r.hasJsReveal}`);
  if (r.hidden > 0) { fail++; console.log('   hidden sample:', JSON.stringify(r.hiddenSample)); }
  await p.screenshot({ path: `${out}degrade-${tag.replace(/[^a-z0-9]+/gi, '-')}.png`, fullPage: true });
  await p.close();
  return r;
}

// 1. normal: JS on, scrolled
const ctxNormal = await b.newContext();
const normal = await measure(ctxNormal, 'normal-scrolled', true);
await ctxNormal.close();

// 2. JS disabled: nothing may be hidden, at all, without scrolling
const ctxNoJs = await b.newContext({ javaScriptEnabled: false });
const nojs = await measure(ctxNoJs, 'js-disabled', false);
await ctxNoJs.close();

// 3. reduced motion: same requirement
const ctxReduced = await b.newContext({ reducedMotion: 'reduce' });
const reduced = await measure(ctxReduced, 'reduced-motion', false);
await ctxReduced.close();

await b.close();

// Content parity: the degraded renders must carry the same amount of text.
const parity = (a, name) => {
  const diff = Math.abs(a.bodyText - normal.bodyText);
  const ok = diff <= 2 && a.readable >= normal.readable - 2;
  if (!ok) fail++;
  console.log(`${ok ? 'ok  ' : 'FAIL'} content parity ${name}: textDiff=${diff} readableDiff=${a.readable - normal.readable}`);
};
parity(nojs, 'js-disabled vs normal');
parity(reduced, 'reduced-motion vs normal');

console.log(fail ? `\n${fail} degradation check(s) failed` : '\nall degradation checks pass');
process.exit(fail ? 1 : 0);
