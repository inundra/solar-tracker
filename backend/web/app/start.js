// Pagina de start MWitness: lupa care urmărește cursorul și arată același loc din satelit, doi ani mai târziu.
// Stratul de jos e Titu în iulie 2024 (câmp), stratul din lupă e iulie 2026 (parcul gata).
// Cadrul (colțurile în grade, conturul parcului) vine din start/cadru.json, scris de backend/src/imagini_start.py.
(() => {
  "use strict";
  const LERP = 0.1;                       // cât de moale urmărește lupa cursorul
  const IMG_W = 640, IMG_H = 360;         // pixelii imaginilor (10 m/pixel)
  const ASTEAPTA_MS = 7000;               // după atâta liniște, lupa pleacă singură la plimbare

  const erou = document.getElementById("erou");
  const lupa = document.getElementById("lupa");
  const reticul = document.getElementById("reticul");
  const eSus = document.getElementById("e-sus");
  const eJos = document.getElementById("e-jos");
  const contur = document.getElementById("contur");
  const nr = new Intl.NumberFormat("ro-RO");
  const nr2 = new Intl.NumberFormat("ro-RO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  let cadru = null;                       // start/cadru.json
  let centruParc = [IMG_W / 2, IMG_H * 0.6];
  const tinta = { x: innerWidth / 2, y: innerHeight * 0.62 };
  const neted = { x: innerWidth / 2, y: innerHeight * 0.62 };
  let mod = "intro", ultimaMiscare = 0, t0 = performance.now(), dePeParc = null;

  // ---------- geometrie: ecran <-> pixelii imaginii (SVG cu preserveAspectRatio slice = background-size: cover)
  function potrivire() {
    const W = erou.clientWidth, H = erou.clientHeight;
    const s = Math.max(W / IMG_W, H / IMG_H);
    return { s, ox: (W - IMG_W * s) / 2, oy: (H - IMG_H * s) / 2 };
  }
  const laImagine = (x, y) => { const p = potrivire(); return [(x - p.ox) / p.s, (y - p.oy) / p.s]; };
  const laEcran = (u, v) => { const p = potrivire(); return [p.ox + u * p.s, p.oy + v * p.s]; };

  function grade(u, v) {               // interpolare biliniară între cele patru colțuri
    const [tl, tr, br, bl] = cadru.colturi, a = u / IMG_W, b = v / IMG_H;
    const lon = (1 - b) * ((1 - a) * tl[0] + a * tr[0]) + b * ((1 - a) * bl[0] + a * br[0]);
    const lat = (1 - b) * ((1 - a) * tl[1] + a * tr[1]) + b * ((1 - a) * bl[1] + a * br[1]);
    return [lat, lon];
  }
  function inPoligon(u, v, pts) {
    let in_ = false;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const [xi, yi] = pts[i], [xj, yj] = pts[j];
      if ((yi > v) !== (yj > v) && u < (xj - xi) * (v - yi) / (yj - yi) + xi) in_ = !in_;
    }
    return in_;
  }

  // ---------- eticheta de lângă lupă
  const LUNI = ["ian.", "feb.", "mar.", "apr.", "mai", "iun.", "iul.", "aug.", "sept.", "oct.", "nov.", "dec."];
  const luna = s => { const [a, l] = s.split("-"); return `${LUNI[+l - 1]} ${a}`; };
  const zi = s => s.split("-").reverse().join(".");
  function eticheta(x, y) {
    if (!cadru) return;
    const [u, v] = laImagine(x, y);
    const pe = inPoligon(u, v, cadru.contur);
    if (pe !== dePeParc) {
      dePeParc = pe;
      erou.classList.toggle("pe-parc", pe);
      if (pe) {
        eSus.textContent = `${cadru.nume.toUpperCase()} · ATR ${nr2.format(cadru.atr_mw)} MW · CONSTRUIT`;
        eJos.textContent = `aprobat ${luna(cadru.atr_data)} · funcționează din ${luna(cadru.gata_din)}`;
      } else {
        eJos.textContent = `Sentinel-2 · ${zi(cadru.scene.dupa.data)}`;
      }
    }
    if (!pe) {
      const [lat, lon] = grade(u, v);
      eSus.textContent = `${lat.toFixed(4)}°N ${lon.toFixed(4)}°E`;
    }
  }

  // ---------- mișcarea lupei
  function deseneaza(x, y) {
    lupa.style.setProperty("--x", x + "px");
    lupa.style.setProperty("--y", y + "px");
    const r = reticul.offsetWidth / 2;
    reticul.style.transform = `translate(${x - r}px, ${y - r}px)`;
    reticul.classList.toggle("st", x > erou.clientWidth * 0.45);
    reticul.classList.toggle("sus", y > erou.clientHeight * 0.5);
    eticheta(x, y);
  }
  function plimbare(t) {               // o curbă Lissajous lentă, care trece din când în când prin parc
    const [px, py] = laEcran(...centruParc);
    const W = erou.clientWidth, H = erou.clientHeight;
    const s = (t - t0) / 1000;
    return { x: px + W * 0.26 * Math.sin(s * 0.21), y: py + H * 0.16 * Math.sin(s * 0.34 + 0.6) };
  }
  function cadruAnimatie(t) {
    if (mod !== "intro" && mod !== "plimbare" && t - ultimaMiscare > ASTEAPTA_MS) { mod = "plimbare"; t0 = t; }
    if (mod === "intro") {
      const [px, py] = laEcran(...centruParc);
      tinta.x = px; tinta.y = py;
      if (t > 4200) { mod = "plimbare"; t0 = t; }
    } else if (mod === "plimbare") {
      Object.assign(tinta, plimbare(t));
    }
    const lerp = mod === "plimbare" ? 0.04 : LERP;
    neted.x += (tinta.x - neted.x) * lerp;
    neted.y += (tinta.y - neted.y) * lerp;
    deseneaza(neted.x, neted.y);
    requestAnimationFrame(cadruAnimatie);
  }
  function urmeaza(x, y, felul) {
    const r = erou.getBoundingClientRect();
    tinta.x = x - r.left; tinta.y = y - r.top;
    mod = felul; ultimaMiscare = performance.now();
  }

  erou.addEventListener("pointermove", e => {
    if (e.pointerType === "mouse") urmeaza(e.clientX, e.clientY, "mouse");
    else if (e.buttons) urmeaza(e.clientX, e.clientY, "atingere");
  });
  erou.addEventListener("pointerdown", e => urmeaza(e.clientX, e.clientY, e.pointerType === "mouse" ? "mouse" : "atingere"));
  document.addEventListener("mouseleave", () => { if (mod === "mouse") { mod = "plimbare"; t0 = performance.now(); } });
  erou.addEventListener("keydown", e => {
    const pas = e.shiftKey ? 120 : 40;
    const d = { ArrowLeft: [-pas, 0], ArrowRight: [pas, 0], ArrowUp: [0, -pas], ArrowDown: [0, pas] }[e.key];
    if (!d) return;
    e.preventDefault();
    if (mod === "intro" || mod === "plimbare") { tinta.x = neted.x; tinta.y = neted.y; }
    tinta.x = Math.min(Math.max(tinta.x + d[0], 0), erou.clientWidth);
    tinta.y = Math.min(Math.max(tinta.y + d[1], 0), erou.clientHeight);
    mod = "tastatura"; ultimaMiscare = performance.now();
  });

  // ---------- trecerea spre hartă: lupa crește până acoperă tot ecranul, apoi se deschide harta pe alb
  let plecat = false;
  function spreHarta(href) {
    if (plecat) return; plecat = true;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) { location.href = href; return; }
    erou.classList.add("iesire");
    const r0 = parseFloat(getComputedStyle(erou).getPropertyValue("--r")) || 260;
    const r1 = Math.hypot(erou.clientWidth, erou.clientHeight) * 1.1;
    const start = performance.now();
    (function creste(t) {
      const k = Math.min((t - start) / 850, 1), e = 1 - Math.pow(1 - k, 3);
      erou.style.setProperty("--r", (r0 + (r1 - r0) * e) + "px");
      if (k < 1) requestAnimationFrame(creste);
      else { document.body.classList.add("alb"); setTimeout(() => { location.href = href; }, 380); }
    })(start);
  }
  document.querySelectorAll("a[data-spre-harta]").forEach(a => a.addEventListener("click", e => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault(); spreHarta(a.getAttribute("href"));
  }));
  // derularea în jos (rotiță, glisare) duce tot la hartă: pagina de start are un singur ecran
  addEventListener("wheel", e => { if (e.deltaY > 30) spreHarta("./#harta"); }, { passive: true });
  let yAtingere = null;
  addEventListener("touchstart", e => { yAtingere = e.touches[0].clientY; }, { passive: true });
  addEventListener("touchend", e => {
    if (yAtingere != null && yAtingere - e.changedTouches[0].clientY > 90) spreHarta("./#harta");
    yAtingere = null;
  }, { passive: true });
  erou.addEventListener("keydown", e => { if (e.key === "PageDown" || e.key === " ") { e.preventDefault(); spreHarta("./#harta"); } });

  // pe telefon (fără cursor) textul spune altceva
  if (matchMedia("(hover: none)").matches) {
    document.getElementById("indemn").textContent =
      "Atinge sau trage pe imagine. În cerc vezi locul în iulie 2026, în jur același loc cu doi ani înainte.";
  }

  // ---------- datele
  fetch("start/cadru.json").then(r => r.json()).then(c => {
    cadru = c;
    contur.setAttribute("points", c.contur.map(p => p.join(",")).join(" "));
    const xs = c.contur.map(p => p[0]), ys = c.contur.map(p => p[1]);
    centruParc = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
    dePeParc = null;
  }).catch(() => {});
  fetch("json/rezumat.json").then(r => r.json()).then(r => {
    document.getElementById("text-stanga").innerHTML =
      `Statul a dat <b>${nr.format(r.nr_atr)}</b> de avize de racordare, pentru <b>${nr.format(Math.round(r.mw_aprobat / 1000))} GW</b>. ` +
      "Nimeni nu merge pe teren să vadă care parcuri se construiesc cu adevărat.";
  }).catch(() => {});

  // ---------- fără mișcare: imagine împărțită în două, fără lupă
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    erou.classList.add("static");
    return;
  }
  requestAnimationFrame(cadruAnimatie);
})();
