const { chromium } = require('playwright');
const U = (process.env.MWITNESS_URL || 'http://localhost:8000/') + '#';
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, recordVideo: { dir: 'video-brut', size: { width: 1440, height: 900 } } });
  const pg = await ctx.newPage();
  const W = ms => pg.waitForTimeout(Math.round(ms*1.45));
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
  // 0. pagina de start: lupa peste Titu
  await pg.goto(U.replace(/#$/, '') + 'start.html'); await W(1200);
  await sub('În jur: iulie 2024, câmp. În cerc: același loc în iulie 2026, un parc de 54 MWp.');
  for (const [x, y] of [[560, 420], [900, 300], [720, 480]]) { await pg.mouse.move(x, y, { steps: 40 }); await W(1500); }
  await W(3000);
  // 1. harta
  await pg.goto(U + 'harta'); await W(1500);
  await sub('Statul a dat 1.432 de avize de racordare (ATR): 81,6 GW, la 847 de companii.'); await W(6000);
  await sub('Fiecare aviz ține loc în rețea. Nimeni nu verifică pe teren dacă se construiește ceva.'); await W(6000);
  await sub('Dolj are 5.478 MW aprobați. În stânga: parcurile verificate aici și cine are cei mai mulți MW.');
  await nav('judet-DJ'); await W(5000);
  // 2. parcul de test
  await nav('parc-DB-001'); await sub('Titu, 54 MWp. Fiecare pătrățel de sub imagine e o lună, citită pe o imagine Sentinel-2.'); await W(3000);
  await pg.click('#v-play'); await W(4000);
  await sub('Teren gol până în aprilie 2025, șantier din mai, panouri din august, construit în martie 2026.'); await W(14000);
  await sub('Înainte și după: ianuarie 2024 și decembrie 2026. Linia albă punctată e conturul parcului.');
  await pg.click('#v-comp'); await W(1200);
  const box = await pg.locator('#vizor').boundingBox();
  const y = box.y + box.height / 2;
  await pg.mouse.move(box.x + box.width * .5, y);
  for (const f of [.2, .85, .5]) { await pg.mouse.down(); await pg.mouse.move(box.x + box.width * f, y, { steps: 30 }); await pg.mouse.up(); await W(1200); }
  await W(2000);
  await sub('Ce spune modelul, antrenat fără acest parc: construit. Lună de lună nimerește etapa în 3 luni din 4 aici, în 88% pe cele 9 parcuri verificate. Data panourilor o prinde încă prea târziu.');
  await fisa(560); await W(9000);
  await sub('Asta primește clientul: un raport datat, cu ID-ul fiecărei imagini, pe care îl poate verifica oricine.');
  await pg.click('#btn-raport'); await W(3000);
  await pg.evaluate(() => document.querySelector('#dialog pre').scrollBy({ top: 400, behavior: 'smooth' })); await W(6000);
  await pg.keyboard.press('Escape'); await W(800);
  // 3. o firmă
  await nav('harta');
  await sub('O bancă sau un fond pornește de la o firmă. Căutăm CUI-ul OMV Petrom: 1590082.');
  await pg.keyboard.press('Control+k'); await W(600); await pg.keyboard.type('1590082', { delay: 140 }); await W(1500);
  await pg.keyboard.press('Enter'); await W(2500);
  await sub('16 ATR-uri, 224 MW, și niciunul cu loc public. Asta vrem să știm pentru fiecare.'); await W(7000);
  await nav('parcuri'); await sub('30 de parcuri verificate; modelul a rulat pe 15. Echipa Inundra, Rospin 2026.'); await W(3000);
  await pg.click('#filtre-parcuri button[data-f=constructie]'); await W(4000);
  await sub('Demo: python backend/demo.py · cod: github.com/inundra/solar-tracker'); await W(5000);
  const v = pg.video(); await ctx.close(); console.log(await v.path());
  await b.close();
})();
