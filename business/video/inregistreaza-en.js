const { chromium } = require('playwright');
const U = (process.env.MWITNESS_URL || 'http://localhost:8000/') + '#';
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, recordVideo: { dir: 'video-brut-en', size: { width: 1440, height: 900 } } });
  const pg = await ctx.newPage();
  const W = ms => pg.waitForTimeout(Math.round(ms*1.2));
  const sub = async t => pg.evaluate(t => {
    let el = document.getElementById('subtitrare');
    if (!el) { el = document.createElement('div'); el.id = 'subtitrare';
      el.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:5000;max-width:900px;background:#0f1011f0;border:1px solid #1f2023;color:#fff;font:500 20px/1.4 Inter,system-ui,sans-serif;padding:12px 20px;border-radius:10px;text-align:center;pointer-events:none';
      document.body.appendChild(el); }
    el.textContent = t; el.style.display = t ? '' : 'none';
    const dr = location.hash.startsWith('#parc-');
    el.style.left = dr ? 'auto' : '50%'; el.style.right = dr ? '40px' : 'auto'; el.style.transform = dr ? 'none' : 'translateX(-50%)';
    el.style.maxWidth = dr ? '520px' : '900px'; el.style.bottom = dr ? '60px' : '28px';
  }, t);
  const nav = async h => { await pg.evaluate(h => { location.hash = h; }, h); await W(900); };
  const fisa = async top => { await pg.evaluate(t => document.querySelector('#v-parc').scrollTo({ top: t, behavior: 'smooth' }), top); await W(1200); };
  // 0. start page: lens over Titu
  await pg.goto(U.replace(/#$/, '') + 'start.html'); await W(1000);
  await sub('Outside the circle: July 2024, a field. Inside: the same place in July 2026, a 54 MWp solar park.');
  for (const [x, y] of [[560, 420], [900, 300], [720, 480]]) { await pg.mouse.move(x, y, { steps: 40 }); await W(1200); }
  await W(1500);
  // 1. map
  await pg.goto(U + 'harta'); await W(1200);
  await sub('Romania has issued 1,432 grid connection permits (ATRs): 81.6 GW on paper, held by 847 companies.'); await W(4500);
  await sub('Each permit reserves grid capacity. Nobody checks on site whether anything is being built.'); await W(4500);
  // 2. investor starts from a company
  await sub('An investor checks a seller. Search by company tax ID: OMV Petrom, 1590082.');
  await pg.keyboard.press('Control+k'); await W(500); await pg.keyboard.type('1590082', { delay: 110 }); await W(1000);
  await pg.keyboard.press('Enter'); await W(2000);
  await sub('16 permits, 224 MW, and none with a public location. This is what we want to know for every permit.'); await W(5000);
  // 3. test park
  await nav('parc-DB-001'); await sub('Titu, 54 MWp. Each square below the image is one month, read from a Sentinel-2 image.'); await W(2500);
  await pg.click('#v-play'); await W(3000);
  await sub('Bare land until April 2025, construction from May, panels from August, built by March 2026.'); await W(11000);
  await sub('Before and after: January 2024 vs December 2026. The dotted white line is the park outline.');
  await pg.click('#v-comp'); await W(1000);
  const box = await pg.locator('#vizor').boundingBox();
  const y = box.y + box.height / 2;
  await pg.mouse.move(box.x + box.width * .5, y);
  for (const f of [.2, .85, .5]) { await pg.mouse.down(); await pg.mouse.move(box.x + box.width * f, y, { steps: 25 }); await pg.mouse.up(); await W(900); }
  await W(1000);
  await sub('What the model says, trained without this park: built. Across 9 hand-checked parks it gets the monthly stage right in 88% of months.');
  await fisa(560); await W(7000);
  await sub('What the client gets: a dated evidence report with the ID of every satellite image, which anyone can verify.');
  await pg.click('#btn-raport'); await W(2500);
  await pg.evaluate(() => document.querySelector('#dialog pre').scrollBy({ top: 400, behavior: 'smooth' })); await W(4500);
  await pg.keyboard.press('Escape'); await W(600);
  // 4. parks list
  await nav('parcuri'); await sub('30 parks checked by hand; the model ran on 15. Filter: under construction.'); await W(2000);
  await pg.click('#filtre-parcuri button[data-f=constructie]'); await W(3500);
  await sub('MWitness by Team Inundra · code: github.com/inundra/solar-tracker'); await W(4000);
  const v = pg.video(); await ctx.close(); console.log(await v.path());
  await b.close();
})();
