// Playwright smoke test for the drawing-set pages in site/guide/.
// Run from the repo root after `python3 scripts/build_site.py`:
//   node scripts/guide_smoke.playwright.js            (screenshots: GUIDE_SHOTS=<dir>)
// Needs Node with the `playwright` package and a Chromium it can launch. Serves site/ with python3 -m http.server.
'use strict';
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');

const SITE = path.resolve(__dirname, '..', 'site');
const PORT = 8797;
const BASE = `http://127.0.0.1:${PORT}/guide/`;
const PAGES = ['index.html', 'packages.html', 'evidence.html'];
const SIZES = [[1440, 900], [390, 844]];
const EXTRA_WIDTHS = [360, 1920];
const DATA = '**/guide/data/guide.json';
const SHOTS = process.env.GUIDE_SHOTS;
let failures = 0;
const check = (ok, msg) => { if (!ok) failures++; console.log((ok ? 'ok   ' : 'FAIL ') + msg); };

function serve() {
  const p = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1', '--directory', SITE], { stdio: 'ignore' });
  return new Promise((res) => setTimeout(() => res(p), 800));
}

// Smallest rendered font size among visible text (HTML text nodes and SVG <text>).
const minFont = () => {
  let min = Infinity, where = '';
  const vis = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  for (const el of document.querySelectorAll('body *:not(script):not(style):not(svg):not(svg *)')) {
    if (!Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    if (!vis(el) || el.closest('.sr')) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < min) { min = fs; where = el.tagName + '.' + el.className; }
  }
  for (const t of document.querySelectorAll('svg text')) {
    if (!vis(t)) continue;
    const m = t.getScreenCTM(); if (!m) continue;
    const fs = parseFloat(t.getAttribute('font-size') || getComputedStyle(t).fontSize) * Math.hypot(m.a, m.b);
    if (fs < min) { min = fs; where = 'svg text "' + t.textContent.slice(0, 20) + '"'; }
  }
  return { min, where };
};
const noGradients = () => Array.from(document.querySelectorAll('*')).filter((el) => /gradient/.test(getComputedStyle(el).backgroundImage)).length;

(async () => {
  const server = await serve();
  const browser = await chromium.launch();
  try {
    for (const [w, h] of SIZES) {
      for (const u of PAGES) {
        const page = await browser.newPage({ viewport: { width: w, height: h } });
        const errs = [];
        page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
        page.on('pageerror', (e) => errs.push(e.message));
        await page.goto(BASE + u);
        await page.waitForSelector('[data-state=populated], section [data-state=populated], #main[data-view-state=populated]', { timeout: 10000 });
        await page.waitForTimeout(2000); // fade-in animations
        const sw = await page.evaluate(() => document.documentElement.scrollWidth);
        check(sw <= w, `${w} ${u} populated, no horizontal scroll (${sw})`);
        const f = await page.evaluate(minFont);
        check(f.min >= 12.9, `${w} ${u} smallest visible label ${f.min.toFixed(1)}px >= 13 (${f.where})`);
        check((await page.evaluate(noGradients)) === 0, `${w} ${u} no CSS gradients`);
        if (u === 'index.html' && w === 1440) {
          const g = await page.evaluate(() => { const s = document.querySelector('#fig svg').getBoundingClientRect(), t = document.querySelector('h1').getBoundingClientRect(), c = document.querySelector('#cap').getBoundingClientRect(); return { svgBottom: s.bottom, svgLeft: s.left, h1Right: t.right, capBottom: c.bottom }; });
          check(g.svgBottom <= 900 && g.h1Right <= g.svgLeft, `1440 hero figure above the fold beside the text (svg bottom ${Math.round(g.svgBottom)}, caption bottom ${Math.round(g.capBottom)})`);
          check(await page.locator('#tb svg').count() === 1 && /FIG\. 1 — .*Rust: /.test(await page.locator('#cap').textContent()), '1440 title block + FIG caption with Rust note');
        }
        if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${u.replace('.html', '')}-${w}.png`), fullPage: u !== 'index.html' });
        check(errs.length === 0, `${w} ${u} 0 console errors ${errs.join(' | ')}`);
        await page.close();
      }
    }
    for (const w of EXTRA_WIDTHS) {
      for (const u of PAGES) {
        const page = await browser.newPage({ viewport: { width: w, height: 900 } });
        await page.goto(BASE + u);
        await page.waitForSelector('#main[data-view-state=populated]');
        const sw = await page.evaluate(() => document.documentElement.scrollWidth);
        check(sw <= w, `${w} ${u} no horizontal scroll (${sw})`);
        await page.close();
      }
    }
    for (const u of PAGES) {
      // loading: hold the data file, see the skeleton
      const p1 = await browser.newPage();
      let release; const gate = new Promise((r) => (release = r));
      await p1.route(DATA, async (r) => { await gate; r.continue(); });
      await p1.goto(BASE + u);
      await p1.waitForSelector('[data-state=loading]', { timeout: 5000 });
      check(true, `${u} loading state shown while data is pending`);
      release(); await p1.waitForSelector('#main[data-view-state=populated]');
      await p1.close();
      // error + retry: first request fails, retry succeeds
      const p2 = await browser.newPage();
      const errs = [];
      p2.on('pageerror', (e) => errs.push(e.message));
      let n = 0;
      await p2.route(DATA, (r) => (n++ === 0 ? r.fulfill({ status: 503, body: 'down' }) : r.continue()));
      await p2.goto(BASE + u);
      await p2.waitForSelector('[data-state=error] #retry', { timeout: 5000 });
      check(true, `${u} error state shown on 503`);
      await p2.click('#retry');
      await p2.waitForSelector('#main[data-view-state=populated]');
      check(errs.length === 0, `${u} retry recovers to populated, no page errors`);
      await p2.close();
      // empty: a data file with no packages
      const p3 = await browser.newPage();
      await p3.route(DATA, (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ contract: 'ai-jobs.guide-pages.v1', summary: {}, packages: [] }) }));
      await p3.goto(BASE + u);
      await p3.waitForSelector('[data-state=empty]', { timeout: 5000 });
      check(true, `${u} empty state shown for a data file without packages`);
      await p3.close();
    }
  } catch (e) { failures++; console.log('FAIL ' + e.message); }
  await browser.close(); server.kill();
  console.log(failures ? `${failures} failed` : 'all Guide smoke checks passed');
  process.exit(failures ? 1 : 0);
})();
