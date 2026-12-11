/* MWitness: interfața demo. Citește doar pachetul static json/ (făcut de backend/src/exporta_demo.py),
   deci merge la fel servită de API, de un server static sau publicată ca pagină.
   Principiile de design sunt în docs/interfata-ux.md. */
{
const ETAPE = {
  teren_gol: { nume: "neînceput", c: "var(--s-gol)", hex: "#8e98a6" },
  santier: { nume: "șantier", c: "var(--s-santier)", hex: "#e0a100" },
  panouri: { nume: "panouri montate", c: "var(--s-panouri)", hex: "#3b82f6" },
  gata: { nume: "gata", c: "var(--s-gata)", hex: "#0e9f77" },
  nesigur: { nume: "nori, fără verdict", c: "var(--s-nesigur)", hex: "#a78bcc" },
};
const PRODUS = { neinceput: "neînceput", in_constructie: "în construcție", construit: "construit", nesigur: "fără verdict" };
const LUNI = ["ian", "feb", "mar", "apr", "mai", "iun", "iul", "aug", "sep", "oct", "nov", "dec"];

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (x, z = 0) => x == null || x === "" || isNaN(x) ? "–" : Number(x).toLocaleString("ro-RO", { maximumFractionDigits: z });
const norm = s => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const luna = s => { if (!s) return "–"; const [a, l] = s.split("-"); return `${LUNI[+l - 1]} ${a}`; };
const zi = s => { if (!s) return "–"; const [a, l, z] = String(s).slice(0, 10).split("-"); return z ? `${+z} ${LUNI[+l - 1]} ${a}` : luna(s); };
const etapa = st => ETAPE[st] ? `<span class="etapa" style="--c:${ETAPE[st].c}">${esc(ETAPE[st].nume)}</span>` : "";
// unele nume din PDF-ul Guvernului sunt tăiate la mijloc de paranteză
const titular = t => { t = String(t || ""); return (t.split("(").length > t.split(")").length) ? t + "…)" : t; };
const numeScurt = n => String(n || "").replace(/^parc(ul)? (fotovoltaic|solar)\s*/i, "") || n;

const D = { rezumat: null, judete: null, parcuri: [], atr: [], imagini: {}, parcDupaAtr: {}, radar: null, palnie: null };
let harta, stratJudete, judetSel = null, vizor = null;

async function json(cale) {
  const r = await fetch(cale);
  if (!r.ok) throw new Error(`${cale}: ${r.status}`);
  return r.json();
}
function imagini(id) {
  if (!(id in D.imagini)) D.imagini[id] = json(`json/imagini/${id}.json`).catch(() => null);
  return D.imagini[id];
}
const numeJudet = cod => D.judete.features.find(f => f.properties.judet === cod)?.properties.nume || cod;
// ultima imagine fără nori peste parc (ultima lună poate fi înnorată sau cu zăpadă)
function ultimaSenina(C) {
  for (let k = C.length - 1; k >= 0; k--) if ((C[k].inutilizabil ?? 0) < 0.05 && C[k].stadiu !== "nesigur") return k;
  return C.length - 1;
}
// pe telefon tabelele devin fișe; fiecare celulă își ia eticheta din capul de tabel
function eticheteazaTabel(t) {
  const cap = [...t.querySelectorAll("thead th")].map(th => th.textContent);
  t.querySelectorAll("tbody tr").forEach(tr => [...tr.children].forEach((td, i) => { if (cap[i] && td.colSpan === 1) td.dataset.l = cap[i]; }));
}

/* ---------- harta ---------- */
function nuanta(v, max) {
  const pasi = ["#eef3f9", "#cddcee", "#9fbde0", "#6a97cc", "#3b6fb0", "#1d4b88", "#10284A"];
  const t = Math.sqrt(Math.max(v, 0) / max);
  return pasi[Math.min(pasi.length - 1, Math.round(t * (pasi.length - 1)))];
}
function fundalOsm(h) {
  // fundalul OpenStreetMap se pune doar dacă se încarcă; fără internet harta rămâne pe contururi
  const t = new Image();
  t.onload = () => L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, opacity: .5,
    attribution: "&copy; OpenStreetMap" }).addTo(h).bringToBack();
  t.src = "https://tile.openstreetmap.org/6/36/22.png";
}
function initHarta() {
  harta = L.map("harta", { zoomSnap: 0.25, scrollWheelZoom: false }).setView([45.85, 24.9], 6.75);
  fundalOsm(harta);
  const max = Math.max(...D.judete.features.map(f => +f.properties.mw_aprobat || 0));
  stratJudete = L.geoJSON(D.judete, {
    filter: f => f.geometry.type !== "Point",
    style: f => ({ color: "#fff", weight: 1, fillColor: nuanta(+f.properties.mw_aprobat || 0, max), fillOpacity: .85 }),
    onEachFeature: (f, l) => {
      const p = f.properties;
      l.bindTooltip(`<b>${esc(p.nume)}</b><br>${fmt(p.mw_aprobat)} MW aprobați`, { className: "tt", sticky: true });
      l.on("click", () => { location.hash = "judet-" + p.judet; });
    },
  }).addTo(harta);
  for (const p of D.parcuri) {
    L.circleMarker([p.lat, p.lon], { radius: 6 + Math.sqrt(+p.mwp || 10) / 3, color: "#0A1A30", weight: 2,
      fillColor: ETAPE[p.stadiu_curent]?.hex || "#888", fillOpacity: 1 })
      .bindTooltip(`<b>${esc(numeScurt(p.nume))}</b><br>${fmt(p.mwp, 1)} MWp · ${esc(ETAPE[p.stadiu_curent]?.nume || "")}`, { className: "tt" })
      .on("click", () => { location.hash = "parc-" + p.parc_id; })
      .addTo(harta);
  }
  $("#legenda").innerHTML = `<b>MW aprobați pe județ</b>
    <div class="scara">${[0, .05, .15, .3, .5, .75, 1].map(t => `<i style="background:${nuanta(t * max, max)}"></i>`).join("")}</div>
    <div class="capete"><span>0</span><span>${fmt(max)} MW</span></div>
    <div class="leg">${["teren_gol", "santier", "panouri", "gata"].map(k => etapa(k)).join("")}</div>`;
}

function panouTara() {
  const r = D.rezumat;
  const j = D.judete.features.map(f => f.properties).filter(p => +p.mw_aprobat > 0).sort((a, b) => b.mw_aprobat - a.mw_aprobat);
  const max = j[0]?.mw_aprobat || 1;
  $("#panou").innerHTML = `<h1>${fmt(r.mw_aprobat / 1000, 0)} GW aprobați. Cât se construiește?</h1>
    <p class="lead">Atâtea avize de racordare (ATR) a dat statul pentru parcuri solare și baterii. Pe teren nu le verifică nimeni.
      Noi ne uităm din satelit, lună de lună.</p>
    <div class="cifre">
      <div class="cifra"><b>${fmt(r.nr_atr)}</b><span>ATR-uri</span></div>
      <div class="cifra"><b>${fmt(r.nr_companii)}</b><span>companii</span></div>
      <div class="cifra"><b>${fmt(r.nr_parcuri)}</b><span>parcuri verificate</span></div>
    </div>
    <p><a class="btn" href="#parcuri">Vezi parcurile verificate</a></p>
    <p class="mic">Apăsați pe un județ ca să vedeți cine are ATR-uri acolo.</p>
    <details><summary>Județele cu cei mai mulți MW aprobați</summary>
      <div class="bare">${j.slice(0, 12).map(p => `<button class="bara-rand" data-j="${esc(p.judet)}">
        <span>${esc(p.nume)}</span><i style="width:${(100 * p.mw_aprobat / max).toFixed(1)}%"></i><span class="n">${fmt(p.mw_aprobat)}</span></button>`).join("")}</div>
    </details>`;
  $$("#panou .bara-rand").forEach(b => b.onclick = () => { location.hash = "judet-" + b.dataset.j; });
}

function panouJudet(cod) {
  const f = D.judete.features.find(x => x.properties.judet === cod);
  if (!f) return panouTara();
  const p = f.properties;
  const atr = D.atr.filter(a => a.judet === cod);
  const titulari = Object.values(atr.reduce((m, a) => {
    const k = a.cui || a.titular; (m[k] ||= { titular: a.titular, cui: a.cui, mw: 0 }).mw += +a.mw || 0; return m;
  }, {})).sort((a, b) => b.mw - a.mw).slice(0, 5);
  const parcuri = D.parcuri.filter(x => x.judet === cod);
  $("#panou").innerHTML = `<a href="#harta" class="inapoi">← Toată țara</a>
    <h1>${esc(p.nume)}</h1>
    <div class="cifre">
      <div class="cifra"><b>${fmt(p.mw_aprobat)}</b><span>MW aprobați</span></div>
      <div class="cifra"><b>${fmt(p.nr_atr)}</b><span>ATR-uri</span></div>
      <div class="cifra"><b>${parcuri.length}</b><span>parcuri verificate</span></div>
    </div>
    ${parcuri.length ? `<h2>Ce am verificat aici</h2><ul class="lista">${parcuri.map(x =>
      `<li><a href="#parc-${esc(x.parc_id)}">${esc(numeScurt(x.nume))}</a>${etapa(x.stadiu_curent)}</li>`).join("")}</ul>`
      : `<p class="mic">N-am verificat încă niciun parc în ${esc(p.nume)}.</p>`}
    <details><summary>Cine are cei mai mulți MW aici</summary>
      <ul class="lista">${titulari.map(t => `<li>${t.cui ? `<a href="#companie-${esc(t.cui)}">${esc(t.titular)}</a>` : esc(t.titular)}
        <span class="n">${fmt(t.mw)} MW</span></li>`).join("")}</ul></details>
    <p style="margin-top:18px"><a class="btn sec" href="#atr-${esc(cod)}">Toate cele ${fmt(atr.length)} ATR-uri din județ</a></p>`;
}

function selecteazaJudet(cod) {
  judetSel = cod;
  stratJudete.eachLayer(l => {
    const sel = l.feature.properties.judet === cod;
    l.setStyle({ weight: sel ? 3 : 1, color: sel ? "#F5B301" : "#fff" });
    if (sel) { l.bringToFront(); harta.fitBounds(l.getBounds(), { padding: [30, 30], maxZoom: 9 }); }
  });
  harta.eachLayer(l => { if (l instanceof L.CircleMarker) l.bringToFront(); });
  panouJudet(cod);
}

/* ---------- parcurile ---------- */
const FILTRE = {
  toate: ["Toate", () => true],
  lunar: ["Urmărite lunar", p => p.stadii_adevar.length > 0],
  neinceput: ["Neîncepute", p => p.stadiu_curent === "teren_gol"],
  constructie: ["În construcție", p => ["santier", "panouri"].includes(p.stadiu_curent)],
  gata: ["Gata", p => p.stadiu_curent === "gata"],
};
let filtru = "toate";
function paginaParcuri() {
  const n = D.parcuri.length, lunar = D.parcuri.filter(FILTRE.lunar[1]).length;
  $("#parcuri-lead").textContent = `${n} parcuri solare pe care le-am verificat pe imagini Sentinel-2. ` +
    `La ${lunar} dintre ele am notat etapa în fiecare lună; la restul avem câte o imagine de vară pe an.`;
  $("#filtre-parcuri").innerHTML = Object.entries(FILTRE).map(([k, [t, f]]) =>
    `<button data-f="${k}" class="${k === filtru ? "activ" : ""}" aria-pressed="${k === filtru}">${t} <span class="mic">${D.parcuri.filter(f).length}</span></button>`).join("");
  $$("#filtre-parcuri button").forEach(b => b.onclick = () => { filtru = b.dataset.f; paginaParcuri(); });
  const lista = D.parcuri.filter(FILTRE[filtru][1])
    .sort((a, b) => b.stadii_adevar.length - a.stadii_adevar.length || (b.mwp || 0) - (a.mwp || 0));
  $("#lista-parcuri").innerHTML = lista.map(p => `<a class="card" href="#parc-${esc(p.parc_id)}">
      <div class="poza" data-poza="${esc(p.parc_id)}"></div>
      <h3>${esc(numeScurt(p.nume))}</h3>
      <p>${esc(numeJudet(p.judet))}${p.mwp ? ` · ${fmt(p.mwp, 1)} MWp` : ""}</p>${etapa(p.stadiu_curent)}</a>`).join("") ||
    `<div class="gol-stare">Niciun parc în această categorie.</div>`;
  for (const el of $$("[data-poza]")) imagini(el.dataset.poza).then(im => {
    if (!im?.cadre.length) return;
    el.style.backgroundImage = `url("${im.cadre[ultimaSenina(im.cadre)].src}")`;
  });
}

/* ---------- fișa unui parc ---------- */
async function fisaParc(id) {
  const p = D.parcuri.find(x => x.parc_id === id);
  const sec = $("#v-parc");
  if (!p) { sec.innerHTML = `<div class="gol-stare">Nu găsim parcul „${esc(id)}”. <a href="#parcuri">Înapoi la parcuri</a></div>`; return; }
  const prima = st => p.stadii_adevar.find(s => s.stadiu === st)?.luna;
  const nota = (p.note || "").replace(/Coordonate:[^.]*\.\s*/i, "").replace(/https?:\/\/\S+/g, "").trim();
  const osm = (p.note || "").match(/https?:\/\/www\.openstreetmap\.org\/\S+/)?.[0]?.replace(/[.,)]+$/, "");
  const a = p.atr;
  sec.innerHTML = `<div class="parc-cap"><a class="inapoi" href="#parcuri">← Toate parcurile</a>
      <h1>${esc(p.nume)}</h1>
      <div class="meta"><span>${esc(numeJudet(p.judet))}${p.uat ? ", " + esc(p.uat) : ""}</span>${p.mwp ? `<span>${fmt(p.mwp, 1)} MWp</span>` : ""}${etapa(p.stadiu_curent)}</div></div>
    <div class="parc-grid">
      <div id="vizor-loc"><div class="gol-stare">Se încarcă imaginile din satelit…</div></div>
      <div class="parc-dreapta">
        <h2>Pe scurt</h2>
        <dl class="fapte">
          <dt>Deținător</dt><dd>${esc(p.detinator || "nu știm încă")}${p.cui ? `<br><a href="#companie-${esc(p.cui)}" class="mic">CUI ${esc(p.cui)}, toate ATR-urile firmei</a>` : ""}</dd>
          <dt>Putere</dt><dd>${p.mwp ? fmt(p.mwp, 1) + " MWp" : "nu știm încă"}${p.mwac ? ` (${fmt(p.mwac, 1)} MW în rețea)` : ""}</dd>
          ${prima("santier") ? `<dt>Șantier din</dt><dd>${luna(prima("santier"))}</dd>` : ""}
          ${prima("gata") ? `<dt>Gata din</dt><dd>${luna(prima("gata"))}</dd>` : ""}
          <dt>Stadiu acum</dt><dd>${esc(PRODUS[p.stadiu_produs] || p.stadiu_produs || "–")}, verificat pe ${zi(p.data_verificare)}</dd>
          <dt>ATR</dt><dd>${a ? `nr. ${esc(a.numar)}, ${fmt(a.mw, 1)} MW, pe numele ${esc(titular(a.titular))}`
            : `nelegat încă. <a href="#atr-${esc(p.judet)}">ATR-urile din județ</a>`}</dd>
        </dl>
        <p><button class="btn" id="btn-raport">Raportul de dovezi</button></p>
        <details id="det-dovezi"><summary>Dovezile, lună de lună</summary>
          <p class="mic">Etapa fiecărei luni a fost citită de un om pe imaginea Sentinel-2 indicată. Apăsați pe un rând ca să vedeți imaginea.</p>
          <table class="tabel stack" id="tabel-dovezi"><thead><tr><th>Luna</th><th>Etapa</th><th>Imaginea</th></tr></thead><tbody></tbody></table>
        </details>
        <details><summary>Surse și note</summary>
          ${nota ? `<p>${esc(nota)}</p>` : ""}
          <p class="mic">${p.sursa ? `Sursa: <a href="${esc(p.sursa)}" target="_blank" rel="noopener">${esc(new URL(p.sursa, location.href).hostname)}</a>. ` : ""}
            ${osm ? `<a href="${esc(osm)}" target="_blank" rel="noopener">Conturul pe OpenStreetMap</a>. ` : ""}
            ${a ? `Legătura cu ATR-ul: ${esc(a.sursa_legaturii || "confirmată de echipă")}.` : "Lista Guvernului dă doar județul, nu locul, așa că legătura parc–ATR o confirmă un om."}</p>
        </details>
      </div>
    </div>`;
  $("#btn-raport").onclick = () => deschideRaport(p);
  const im = await imagini(id);
  if (location.hash !== "#parc-" + encodeURIComponent(id) && location.hash !== "#parc-" + id) return;
  vizor = construiesteVizor(p, im);
}

function construiesteVizor(p, im) {
  const loc = $("#vizor-loc");
  if (!im?.cadre.length) {
    loc.innerHTML = `<div class="gol-stare">Pentru acest parc nu avem încă o imagine de satelit fără nori.</div>`;
    $("#det-dovezi").hidden = !p.stadii_adevar.length;
    return null;
  }
  const C = im.cadre, n = C.length, lunar = im.tip === "adevar";
  const contur = (im.contur || []).map(inel => `<polygon points="${inel.map(([x, y]) => `${x},${y}`).join(" ")}" fill="none" stroke="#F5B301" stroke-width="${im.px / 220}" stroke-dasharray="${im.px / 80} ${im.px / 160}"/>`).join("");
  const barM = im.latura_m >= 2000 ? 1000 : 500;
  const culoare = c => c.stadiu ? ETAPE[c.stadiu].c : "var(--s-panouri)";
  loc.innerHTML = `<div class="vizor" id="vizor">
      <img class="inainte" alt="">
      <img class="acum" alt="Imagine Sentinel-2 a parcului">
      <svg viewBox="0 0 ${im.px} ${im.px}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${contur}</svg>
      <div class="linie" hidden></div>
      <div class="eticheta st" id="et-st"></div><div class="eticheta dr" id="et-dr" hidden></div>
      <div class="scala" style="width:${(100 * barM / im.latura_m).toFixed(1)}%"><i></i>${barM === 1000 ? "1 km" : "500 m"}</div>
      <input type="range" id="taie" min="0" max="100" value="50" aria-label="Mută linia dintre înainte și după" hidden>
    </div>
    <div class="comenzi">
      <button class="btn" id="v-play">▶ Redă</button>
      <button class="btn sec icon" id="v-prev" aria-label="Luna anterioară">‹</button>
      <button class="btn sec icon" id="v-next" aria-label="Luna următoare">›</button>
      <span class="spatiu"></span>
      <button class="btn sec" id="v-comp" aria-pressed="false">Înainte și după</button>
    </div>
    <div class="timeline" id="timeline" tabindex="0" role="slider" aria-label="Alegeți imaginea" aria-valuemin="1" aria-valuemax="${n}"
      style="grid-template-columns:repeat(${n},minmax(0,1fr))">${C.map(c => `<i style="--c:${culoare(c)}"></i>`).join("")}</div>
    <div class="axa"><span>${esc(luna(C[0].luna))}</span><span>${esc(luna(C[n - 1].luna))}</span></div>
    ${lunar ? `<div class="leg">${Object.keys(ETAPE).map(etapa).join("")}</div>` : ""}
    <p class="sursa">${lunar ? "O imagine pe lună" : "Câte o imagine de vară pe an"}, Copernicus Sentinel-2, 10 m pe pixel.
      ${contur ? "Linia galbenă punctată e gardul parcului." : ""}</p>`;

  const v = $("#vizor"), acum = v.querySelector(".acum"), inainte = v.querySelector(".inainte"), linie = v.querySelector(".linie");
  const tl = $("#timeline"), taie = $("#taie"), play = $("#v-play");
  let i = ultimaSenina(C), comp = false, timer = null;
  const baza = Math.max(0, C.findIndex(c => c.stadiu === "teren_gol"));
  const text = c => `${zi(c.data)}${c.stadiu ? " · " + ETAPE[c.stadiu].nume : ""}`;
  inainte.hidden = true;

  function arata(k) {
    i = Math.max(0, Math.min(n - 1, k));
    acum.src = C[i].src;
    $("#et-st").textContent = comp ? "Înainte: " + text(C[baza]) : text(C[i]);
    $("#et-dr").textContent = comp ? "După: " + text(C[i]) : "";
    tl.setAttribute("aria-valuenow", i + 1);
    tl.setAttribute("aria-valuetext", text(C[i]));
    [...tl.children].forEach((b, j) => b.classList.toggle("sel", j === i));
    $$("#tabel-dovezi tr[data-i]").forEach(tr => tr.classList.toggle("sel", +tr.dataset.i === i));
  }
  function seteazaComp(on) {
    comp = on;
    $("#v-comp").setAttribute("aria-pressed", on);
    inainte.hidden = linie.hidden = taie.hidden = $("#et-dr").hidden = !on;
    acum.classList.toggle("dupa", on);
    if (on) { inainte.src = C[baza].src; if (i === baza) i = ultimaSenina(C); }
    arata(i);
  }
  function opreste() { clearInterval(timer); timer = null; play.textContent = "▶ Redă"; }
  $("#v-prev").onclick = () => { opreste(); arata(i - 1); };
  $("#v-next").onclick = () => { opreste(); arata(i + 1); };
  play.onclick = () => {
    if (timer) return opreste();
    if (comp) seteazaComp(false);
    if (i >= n - 1) arata(0);
    play.textContent = "❚❚ Pauză";
    timer = setInterval(() => { if (i >= n - 1) return opreste(); arata(i + 1); }, lunar ? 650 : 1100);
  };
  $("#v-comp").onclick = () => { opreste(); seteazaComp(!comp); };
  taie.oninput = () => v.style.setProperty("--taie", taie.value + "%");
  // timeline-ul e și slider: tras cu degetul sau mouse-ul, ori săgeți
  const dinX = x => { const r = tl.getBoundingClientRect(); return Math.floor(n * (x - r.left) / r.width); };
  tl.addEventListener("pointerdown", e => { opreste(); tl.setPointerCapture(e.pointerId); arata(dinX(e.clientX)); });
  tl.addEventListener("pointermove", e => { if (tl.hasPointerCapture(e.pointerId)) arata(dinX(e.clientX)); });
  tl.addEventListener("keydown", e => {
    const d = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[e.key];
    if (d) { e.preventDefault(); opreste(); arata(i + d); }
    else if (e.key === "Home") { e.preventDefault(); arata(0); } else if (e.key === "End") { e.preventDefault(); arata(n - 1); }
  });

  // tabelul de dovezi: etapele din setul de adevăr, legate de imagini după lună
  const idx = Object.fromEntries(C.map((c, k) => [c.luna, k]));
  const st = p.stadii_adevar.length ? p.stadii_adevar : C.map(c => ({ luna: c.luna, stadiu: null, data_imagine: c.data, id_imagine: c.id_imagine }));
  const tb = $("#tabel-dovezi tbody");
  tb.innerHTML = st.slice().reverse().map(s => {
    const k = idx[s.luna];
    return `<tr ${k != null ? `data-i="${k}"` : ""}><td>${esc(luna(s.luna))}</td><td>${s.stadiu ? etapa(s.stadiu) : '<span class="mic">imagine de vară</span>'}</td>
      <td>${s.data_imagine ? esc(zi(s.data_imagine)) : "fără imagine senină"}<div class="id-img">${esc(s.id_imagine || "")}</div></td></tr>`;
  }).join("");
  eticheteazaTabel($("#tabel-dovezi"));
  tb.onclick = e => {
    const tr = e.target.closest("tr[data-i]"); if (!tr) return;
    opreste(); arata(+tr.dataset.i); v.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  arata(i);
  return { opreste };
}

function deschideRaport(p) {
  $("#dialog-titlu").textContent = `Raportul de dovezi: ${numeScurt(p.nume)}`;
  $("#dialog-sub").textContent = `Făcut pe ${zi(D.rezumat.exportat_la)} din etapele lunare și lista ATR. Îl puteți copia într-un dosar sau un e-mail.`;
  $("#dialog-text").textContent = p.raport || "Raportul lipsește din pachet.";
  $("#dialog").hidden = false;
  $("#dialog-inchide").focus();
}
const inchideDialog = () => { $("#dialog").hidden = true; };
$("#dialog-inchide").onclick = inchideDialog;
$("#dialog").onclick = e => { if (e.target.id === "dialog") inchideDialog(); };
$("#dialog-copiaza").onclick = async e => {
  const b = e.currentTarget;
  try { await navigator.clipboard.writeText($("#dialog-text").textContent); b.textContent = "Copiat"; }
  catch { b.textContent = "Selectați textul de mână"; }
  setTimeout(() => { b.textContent = "Copiază textul"; }, 1600);
};
document.addEventListener("keydown", e => { if (e.key === "Escape") { inchideDialog(); $("#sugestii").hidden = true; } });

/* ---------- firma din spatele avizului: date publice ANAF (migrarea 007) ----------
   În radar vin pe fiecare rând (radar.json, coloanele firma_*); pentru pagina companiei, din json/firme.json.
   Un pachet vechi nu le are: atunci nu apar nici linia, nici filtrul, nici blocul. Lipsa datelor nu e niciodată 0. */
const GARANTIE_EUR_PE_MW = 30000;   // 30 EUR/kW, cerută la autorizația de înființare (Ordinul ANRE 16/2026)
const TEXT_FIRME = "Multe proiecte reale sunt dezvoltate prin firme-vehicul fără angajați; aceste date descriu firma care deține avizul, nu proiectul. Garanția de 30 EUR/kW se cere la autorizația de înființare (Ordinul ANRE 16/2026, după rezumatul CMS din 28.05.2026).";
const ETICHETA_FIRMA_GOALA = "firmă fără salariați și cu cifra de afaceri 0 în anul raportat";
const FARA_ANAF = "nu am găsit date ANAF";
const STARE_FIRMA = { activa: "activă", inactiva: "inactivă fiscal", dizolvata: "dizolvată prin fuziune", radiata: "radiată" };
// „1 salariat”, „19 salariați”, „20 de salariați”; „1 ATR”, „20 de ATR-uri”
const deN = n => n >= 20 && (n % 100 === 0 || n % 100 >= 20) ? "de " : "";
const salariati = n => n === 1 ? "1 salariat" : `${fmt(n)} ${deN(n)}salariați`;
const nrAtr = n => n === 1 ? "1 ATR" : `${fmt(n)} ${deN(n)}ATR-uri`;
const lei = x => Math.abs(x) >= 1e6 ? `${fmt(x / 1e6, 1)} mil. lei` : `${fmt(x)} lei`;
const eur = x => x >= 1e6 ? `~${fmt(x / 1e6, 1)} mil. EUR` : `~${fmt(x)} EUR`;
// Contorul: doar cifrele raportate cu 0. Fără bilanț (ANAF dă denumirea și indicatorii goi) ele sunt null, deci firma
// nu intră aici, ci la „nu am găsit date ANAF”. Aceeași regulă în SQL: descarca_anaf.SQL_CONTOR (testată în test_anaf.py).
const firmaGoala = r => r.firma_salariati === 0 && r.firma_cifra_afaceri != null && +r.firma_cifra_afaceri === 0;
const faraDateAnaf = r => !r.firma_stare && r.an_bilant == null;
const ETICHETA_GARANTIE = "garanție estimată la cererea autorizației de înființare (30 EUR/kW)";
// Garanția unui rând din radar, pe rândul „Garanție la AI” din detalii: suma (mw × 30.000 EUR) sau, pentru ATR-urile
// cu CfD, nota despre scutire (garantie_nota, din api.py; suma rămâne în date și în CSV).
function garantieRand(r) {
  if (r.garantie_nota) return r.garantie_nota;
  return r.garantie_ai_eur != null ? `${eur(r.garantie_ai_eur)}, estimată la cererea autorizației de înființare (30 EUR/kW)` : "";
}
// Pe pagina companiei: suma pentru ATR-urile peste 1 MW fără CfD, plus nota dacă unele (sau toate) au CfD.
// Un atr.json vechi nu are garantie_nota: atunci toate primesc suma, ca înainte.
function garantieCompanie(atrs) {
  const peste1 = atrs.filter(a => +a.mw > 1), cfd = peste1.filter(a => a.garantie_nota);
  const rest = peste1.filter(a => !a.garantie_nota), mw = rest.reduce((s, a) => s + (+a.mw || 0), 0);
  const p = [];
  if (rest.length) p.push(`${eur(mw * GARANTIE_EUR_PE_MW)} (pentru ${nrAtr(rest.length)} peste 1 MW, ${fmt(mw, 1)} MW)`);
  if (cfd.length) p.push(`${rest.length ? `${nrAtr(cfd.length)} cu CfD: ` : ""}${cfd[0].garantie_nota}`);
  return p.length ? `${ETICHETA_GARANTIE}: ${p.join("; ")}` : "";
}
// „firmă înființată în 2023 · 0 salariați · cifră de afaceri 2025: 0 lei · active: 408,2 mil. lei”
function linieFirma(r) {
  const p = [];
  if (!r.cui) p.push("lista Guvernului nu dă CUI-ul firmei, deci n-am putut-o căuta la ANAF");
  else if (faraDateAnaf(r)) p.push(FARA_ANAF);
  else {
    if (r.firma_infiintata) p.push(`firmă înființată în ${String(r.firma_infiintata).slice(0, 4)}`);
    if (r.firma_stare === "radiata") p.push("firmă radiată");
    if (r.firma_stare === "dizolvata") p.push("firmă dizolvată prin fuziune");
    if (r.firma_stare === "inactiva") p.push("firmă inactivă fiscal");
    if (r.an_bilant == null) p.push(`bilanț 2025 sau 2024: ${FARA_ANAF}`);
    else {
      p.push(r.firma_salariati == null ? "salariați: nu apar în bilanț" : salariati(r.firma_salariati));
      p.push(`cifră de afaceri ${r.an_bilant}: ${r.firma_cifra_afaceri == null ? "nu apare în bilanț" : lei(r.firma_cifra_afaceri)}`);
      if (r.firma_active != null) p.push(`active: ${lei(r.firma_active)}`);
    }
  }
  return p.join(" · ");
}
// Codul CAEN de pe pagina companiei: cel din registrul TVA (actual), cu textul ANAF al codului (den_caen_registru,
// din bilanțurile pe 2025, vedeți SQL_FIRME în api.py). Codul din bilanț doar când registrul n-are cod; acolo 3511 poate
// fi codul vechi, care acoperea orice producție de energie electrică.
function caenFirma(f) {
  if (f.cod_caen) return `${f.cod_caen}${f.den_caen_registru ? ` – ${f.den_caen_registru}` : ""} (registrul TVA)`;
  if (f.caen_bilant === "3511")
    return "3511 în bilanț (în nomenclatorul vechi CAEN Rev.2, 3511 însemna orice producție de energie electrică)";
  if (f.caen_bilant) return `${f.caen_bilant}${f.den_caen ? ` – ${f.den_caen}` : ""} (în bilanțul ${f.an_bilant})`;
  return "";
}

let firmeCerut = null;
function incarcaFirme() {
  // D.firme: undefined = încă nu știm, null = pachet fără firme.json, altfel {campuri, firme: {cui: [...]}}
  return firmeCerut ||= json("json/firme.json").then(F => { D.firme = F; }, () => { D.firme = null; });
}
function blocFirma(cui, atrs) {
  if (D.firme === undefined) {
    const h = location.hash;
    incarcaFirme().then(() => { if (location.hash === h) paginaAtr(); });
    return `<p class="mic">Se încarcă datele ANAF…</p>`;
  }
  if (!D.firme) return "";
  const v = D.firme.firme[cui], f = v ? Object.fromEntries(D.firme.campuri.map((k, i) => [k, v[i]])) : null;
  const r = { cui };
  if (f) Object.assign(r, { firma_infiintata: f.data_inregistrare, firma_salariati: f.salariati,
    firma_cifra_afaceri: f.cifra_afaceri, an_bilant: f.an_bilant, firma_stare: f.stare, firma_active: f.active });
  const caen = f ? caenFirma(f) : "";
  const fapte = f && !faraDateAnaf(r) ? `<dl class="fapte">
      ${f.denumire ? `<dt>Denumire ANAF</dt><dd>${esc(f.denumire)}</dd>` : ""}
      ${f.stare ? `<dt>Stare</dt><dd>${esc(STARE_FIRMA[f.stare] || f.stare)}${f.stare_text ? ` <span class="mic">(la ANAF: „${esc(f.stare_text)}”)</span>` : ""}</dd>` : ""}
      ${f.judet_sediu ? `<dt>Sediul social</dt><dd>${esc(numeJudet(f.judet_sediu))}</dd>` : ""}
      ${caen ? `<dt>Cod CAEN</dt><dd>${esc(caen)}</dd>` : ""}
      ${f.an_bilant != null && f.profit_net != null ? `<dt>Rezultat net ${f.an_bilant}</dt><dd>${f.profit_net < 0 ? "pierdere " + lei(-f.profit_net) : "profit " + lei(f.profit_net)}</dd>` : ""}
    </dl>` : "";
  return `<div class="firma-anaf"><h3>Firma, după datele publice ANAF${f ? ` (${esc(zi(f.descarcat_la))})` : ""}</h3>
    <p class="firma-linie">${esc([linieFirma(r), garantieCompanie(atrs)].filter(Boolean).join(" · "))}</p>
    ${fapte}<p class="mic onest">${esc(TEXT_FIRME)}</p></div>`;
}

/* ---------- companii și ATR ---------- */
let atrPagina = 50;
function initAtr() {
  const jud = D.judete.features.map(f => f.properties).sort((a, b) => a.nume.localeCompare(b.nume, "ro"));
  $("#atr-judet").innerHTML += jud.map(j => `<option value="${esc(j.judet)}">${esc(j.nume)}</option>`).join("");
  for (const id of ["#atr-q", "#atr-judet"]) $(id).addEventListener("input", () => { atrPagina = 50; paginaAtr(); });
}
function peTeren(a) {
  const p = D.parcDupaAtr[a.id];
  if (p) return `<a href="#parc-${esc(p.parc_id)}">${etapa(p.stadiu_curent)}</a>`;
  if (a.detectie_id) return esc(PRODUS[a.stadiu_produs] || "văzut din satelit");
  return '<span class="mic">neverificat</span>';
}
function paginaAtr() {
  const q = norm($("#atr-q").value.trim()), cuiQ = q.replace(/^ro\s*/, "");
  const j = $("#atr-judet").value;
  const rez = D.atr.filter(a => (!j || a.judet === j) &&
    (!q || norm(a.titular).includes(q) || (a.cui && a.cui === cuiQ) || norm(a.numar).includes(q)));
  const mw = rez.reduce((s, a) => s + (+a.mw || 0), 0);
  const legate = rez.filter(a => D.parcDupaAtr[a.id] || a.detectie_id).length;
  $("#atr-rezumat").textContent = `${fmt(rez.length)} ATR-uri, ${fmt(mw)} MW${j ? " în " + numeJudet(j) : ""}` +
    (legate ? `. ${legate} au un parc verificat de noi.` : ".");
  const cuiuri = [...new Set(rez.map(a => a.cui).filter(Boolean))];
  if (q && cuiuri.length === 1) {
    const a0 = rez.find(a => a.cui);
    const jud = [...new Set(rez.map(a => numeJudet(a.judet)))];
    $("#atr-companie").innerHTML = `<div class="companie"><h2>${esc(a0.titular)}</h2>
      <dl class="fapte"><dt>CUI</dt><dd>${esc(a0.cui)}</dd><dt>ATR-uri</dt><dd>${rez.length}, cu ${fmt(mw, 1)} MW în total</dd>
      <dt>Județe</dt><dd>${jud.map(esc).join(", ")}</dd>
      <dt>Verificat</dt><dd>${legate ? `${legate} ${legate === 1 ? "ATR are" : "ATR-uri au"} un parc pe care l-am văzut din satelit` : "niciun parc verificat încă"}</dd></dl>
      ${blocFirma(a0.cui, rez)}</div>`;
  } else $("#atr-companie").innerHTML = "";
  $("#atr-tabel tbody").innerHTML = rez.slice(0, atrPagina).map(a => `<tr>
    <td>${a.cui ? `<a href="#companie-${esc(a.cui)}">${esc(a.titular)}</a>` : esc(a.titular)}</td>
    <td>${esc(numeJudet(a.judet))}</td><td class="n">${fmt(a.mw, 1)}</td><td>${esc(zi(a.data_atr))}</td><td>${peTeren(a)}</td></tr>`).join("") ||
    `<tr><td colspan="5"><div class="gol-stare">Niciun ATR nu se potrivește. Încercați doar o parte din nume.</div></td></tr>`;
  eticheteazaTabel($("#atr-tabel"));
  $("#atr-mai-mult").innerHTML = rez.length > atrPagina
    ? `<button class="btn sec" id="atr-plus">Arată încă ${Math.min(100, rez.length - atrPagina)}</button> <span class="mic">din ${fmt(rez.length - atrPagina)} rămase</span>` : "";
  $("#atr-plus")?.addEventListener("click", () => { atrPagina += 100; paginaAtr(); });
}

/* ---------- radarul de termene ANRE ----------
   json/radar.json se încarcă doar când se deschide #radar; dacă lipsește, doar pagina asta arată un mesaj.
   Semnalele vin calculate din bază (v_radar_termene); etichetele, din același fișier, ca să fie identice cu CSV-ul din API. */
const SEMNALE = [ // ordinea cartonașelor și culoarea punctului
  ["pif_depasit_neverificat", "var(--s-nesigur)"], ["pif_depasit_santier", "var(--s-santier)"],
  ["pif_depasit_teren_gol", "var(--s-gol)"], ["pif_depasit_dar_cfd", "var(--r-cfd)"],
  ["alta_sursa_depasita", "var(--r-alta-depasita)"], ["in_termen", "var(--acc)"],
  ["termen_alta_sursa", "var(--r-alta)"], ["fara_pif", "var(--mut)"],
  ["construit", "var(--s-gata)"], ["anulat", "var(--ink)"],
];
const culoareSemnal = Object.fromEntries(SEMNALE);
// Ordinea rândurilor, după filtrare: întâi ce cere atenție, apoi firmele cu cele mai multe date (CUI-ul și cele 6 date
// ANAF, oricâți MW ar avea), apoi MW descrescător, apoi id-ul. Aceeași ca în api.py (ORDINE_RADAR, CAMPURI_COMPLET),
// deci ca /api/radar și CSV-ul; test_radar.py le compară.
const ORDINE_RADAR = ["pif_depasit_dar_cfd", "pif_depasit_neverificat", "pif_depasit_santier", "pif_depasit_teren_gol", "alta_sursa_depasita", "termen_alta_sursa", "in_termen", "fara_pif", "construit", "anulat"];
const CAMPURI_COMPLET = ["cui", "firma_stare", "firma_infiintata", "an_bilant", "firma_salariati", "firma_cifra_afaceri", "firma_active"];
const completRadar = r => CAMPURI_COMPLET.filter(k => r[k] != null && r[k] !== "").length;
const ordineRadar = (a, b) => ORDINE_RADAR.indexOf(a.semnal) - ORDINE_RADAR.indexOf(b.semnal) || completRadar(b) - completRadar(a) || b.mw - a.mw || a.id - b.id;
// Grupuri de semnale din lista „Semnal” (valori „grup:<cheie>”); #radar-depasit și #radar-cfd le aleg direct.
const GRUPURI_RADAR = {
  depasit: { eticheta: "Termen trecut (toate)", f: r => r.semnal.startsWith("pif_depasit_") },
  cfd: { eticheta: "cu dată țintă CfD", f: r => r.data_cfd != null },
};
// Tabelul arată primele 15 rânduri ale selecției; „+ N alte ATR-uri” mai adaugă câte 50. Orice filtru o ia de la 15.
const RADAR_PRIMELE = 15, RADAR_PAS = 50;
let radarCerut = null, radarPagina = RADAR_PRIMELE;
const radarDeschise = new Set();   // id-urile ATR-urilor cu detaliile deschise
// „o zi”, „19 zile”, „20 de zile”, „101 zile”
const zile = n => n === 1 ? "o zi" : `${fmt(n)} ${n >= 20 && (n % 100 === 0 || n % 100 >= 20) ? "de " : ""}zile`;
const zileIntre = (de, la) => Math.round((Date.parse(la) - Date.parse(de)) / 864e5);
function aziLocal() { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; }
/* Textul semnalului pe rând, din datele rândului („Termen trecut de 162 de zile · șantier pe teren”). Cu un câmp
   lipsă rămâne eticheta fixă din radar.json (aceeași ca pe cartonașe și în CSV). Sursele stau în detalii. */
const LUNI_LUNG = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie", "noiembrie", "decembrie"];
const lunaAn = d => `${LUNI_LUNG[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
// „1 zi”, „19 zile”, „20 de zile”, „1.234 de zile”
const nrZile = n => n === 1 ? "1 zi" : `${fmt(n)} ${deN(n)}zile`;
// ce s-a văzut pe teren, după termenul trecut; la „neverificat” rândul arată doar termenul (vedeți „Pe teren” în detalii)
const TEREN_DEPASIT = { pif_depasit_neverificat: "", pif_depasit_santier: " · șantier pe teren", pif_depasit_teren_gol: " · teren gol" };
function textSemnal(r) {
  const s = r.semnal, z = r.zile_depasire;
  // termenele anunțate în afara listei: data CfD și data anunțată de firmă (punerea sub tensiune nu e un termen)
  const termene = (r.alte_surse || []).filter(x => x.tip === "cfd_data_tinta" || x.tip === "declaratie_companie").map(x => x.data).sort();
  if (s === "pif_depasit_dar_cfd" && z && r.data_cfd) return `Termen trecut de ${nrZile(z)}, dar cu termen nou în ${String(r.data_cfd).slice(0, 4)}`;
  if (s in TEREN_DEPASIT && z) return `Termen trecut de ${nrZile(z)}${TEREN_DEPASIT[s]}`;
  if (s === "termen_alta_sursa") {
    const viitor = termene.find(d => d >= D.radar.calculat_la);   // azi nu e trecut, ca în v_radar_termene
    if (viitor) return `Termen anunțat: ${lunaAn(viitor)}`;
  }
  if (s === "alta_sursa_depasita" && termene.length) return `Termen anunțat pentru ${lunaAn(termene.at(-1))}, trecut`;
  if (s === "in_termen") {
    // „PIF estimat 2033” n-are zi: anul e cel din text
    const an = r.data_pif ? String(r.data_pif).slice(0, 4) : String(r.pif_text || "").match(/\b(?:19|20)\d\d\b/g)?.at(-1);
    if (an) return `În termen până în ${an}`;
  }
  if (s === "fara_pif") return "Rețea rezervată, fără termen";
  return D.radar.etichete.semnal[s] || s;
}
const chipSemnal = r => `<span class="etapa" style="--c:${culoareSemnal[r.semnal]};white-space:normal">${esc(textSemnal(r))}</span>`;

/* Antetul radarului, „De la aviz la priză”: cinci pași de la aviz la racordare, apoi ce pune MWitness lângă fiecare
   aviz. Pașii vin din json/palnie.json (/api/palnie), fiecare cu sursa și data ei: primii patru din același raport ANRE,
   ultimul de la Transelectrica. Cifrele de sub pași vin din radar.json (aceleași reguli ca tabelul) și din rezumat.json.
   Fără palnie.json (un pachet vechi) antetul nu apare; fără radar.json lipsesc doar cifrele de sub pași. Niciun număr
   nu e scris aici de mână. */
let palnieCerut = null;
const PASI_FLUX = { atr_valabile: "Aviz de racordare", contract: "Contract de racordare", contract_ac: "Autorizație de construire",
  contract_ac_ai: "Autorizație ANRE", racordat_2026: "Racordat în 2026" };
const gw1 = mw => (mw / 1000).toLocaleString("ro-RO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });   // „66,0”
const gwRotund = mw => mw >= 10000 ? fmt(mw / 1000) : gw1(mw);                                                    // „114”, „2,5”
const ziLuna = d => `${+String(d).slice(8, 10)} ${LUNI_LUNG[+String(d).slice(5, 7) - 1]}`;                         // „20 august”
const ziLunaAn = d => `${ziLuna(d)} ${String(d).slice(0, 4)}`;                                                    // „25 mai 2027”
const proiecte = n => n === 1 ? "1 proiect" : `${fmt(n)} ${deN(n)}proiecte`;
const SAGEATA = `<svg aria-hidden="true" width="18" height="28" viewBox="0 0 18 28"><path d="M4 4 L14 14 L4 24"/></svg>`;
const linkExt = (url, text) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>` : esc(text);

function arataAntetRadar() {
  const P = D.palnie, R = D.radar, el = $("#radar-palnie");
  const pasi = (P?.trepte || []).filter(s => +s.mw > 0);
  if (!pasi.length) { el.innerHTML = ""; return; }
  const baza = +pasi[0].mw, t = P.termen_ai, g = P.lista_guvern;
  const ai = pasi.find(s => s.cheie === "contract_ac_ai"), rac = pasi.find(s => s.cheie === "racordat_2026");
  // scăderea de la un pas la următorul are sens doar între pașii din aceeași sursă (aceeași zi)
  const scade = i => i > 0 && pasi[i].url === pasi[i - 1].url ? `−${gwRotund(pasi[i - 1].mw - pasi[i].mw)} GW` : "";
  const pas = (s, i) => {
    const cheie = s.cheie === "contract_ac_ai" && t;
    return `<div class="flux-pas${cheie ? " cheie" : ""}" title="${esc(s.eticheta)}">
      <span class="flux-eticheta">${i + 1} · ${esc(PASI_FLUX[s.cheie] || s.eticheta)}</span>
      <span class="flux-gw">${gw1(s.mw)} <small>GW</small></span>
      <span class="flux-bara"><i class="${s.url === pasi[0].url ? "" : "alta"}" style="width:${Math.max(1, 100 * s.mw / baza).toFixed(1)}%"></i></span>
      <span class="flux-n">${s.proiecte != null ? proiecte(s.proiecte) : `până la ${esc(ziLuna(s.la_data))}`}</span>
      ${scade(i) ? `<span class="flux-scade">${scade(i)}</span>` : ""}
      ${cheie ? `<span class="flux-termen">${t.confirmat ? "Termen" : "Termen estimat"}<br>${esc(ziLunaAn(t.data))}</span>` : ""}
    </div>`;
  };
  const legatura = i => `<div class="flux-sageata">${SAGEATA}${scade(i) ? `<span class="flux-scade">${scade(i)}</span>` : ""}</div>`;

  // sursele pașilor, grupate: pașii la rând cu același link au o singură sursă („pașii 1–4”)
  const grupuri = [];
  pasi.forEach((s, i) => { const x = grupuri.at(-1); if (x && x.s.url === s.url) x.pana = i + 1; else grupuri.push({ s, de: i + 1, pana: i + 1 }); });
  const care = x => x.de === x.pana ? `pasul ${x.de}` : `pașii ${x.de}–${x.pana}`;
  const scurt = x => `${x.s.sursa.split(",")[0]}, ${ziLunaAn(x.s.la_data)} (${care(x)})`;

  // ce pune MWitness lângă fiecare aviz: din lista Guvernului (radar.json), cu aceleași reguli ca tabelul
  let cifre = "";
  if (R) {
    const rand = R.randuri, suma = xs => xs.reduce((s, r) => s + (+r.mw || 0), 0);
    const cuFirme = R.campuri.includes("firma_stare");
    // fără CUI sau fără bilanț nu știm salariații și cifra de afaceri: nu intră în cifră (ca firmaGoala și contorul)
    const goale = cuFirme ? rand.filter(firmaGoala) : [], necunoscut = cuFirme ? rand.filter(r => !r.cui || r.an_bilant == null) : [];
    const faraTermen = rand.filter(r => r.semnal === "fara_pif");
    const prim = rand.length ? rand.reduce((a, b) => ordineRadar(a, b) <= 0 ? a : b) : null;   // primul rând din tabel
    const rz = D.rezumat;
    cifre = `<div class="flux-cifre-cap"><h3>Ce pune MWitness lângă fiecare aviz</h3>
        <span>din lista Guvernului: ${nrAtr(rand.length)} peste 1 MW, ${gw1(suma(rand))} GW</span></div>
      <div class="flux-cifre">
        ${cuFirme ? `<div class="flux-cifra"><span class="flux-sursa">Cine · ANAF</span><b>${gwRotund(suma(goale))} GW</b>
          <span>la firme fără angajați și fără venituri în ultimul bilanț</span>
          ${necunoscut.length ? `<span class="flux-nota">la ${gwRotund(suma(necunoscut))} GW nu știm: lista nu dă CUI-ul sau firma n-are bilanț</span>` : ""}</div>` : ""}
        <div class="flux-cifra"><span class="flux-sursa">Când · listă + CfD</span><b>${gwRotund(suma(faraTermen))} GW</b>
          <span>fără niciun termen public</span></div>
        ${rz?.nr_parcuri ? `<div class="flux-cifra"><span class="flux-sursa">Ce e pe teren · Sentinel-2</span>
          <b>${fmt(rz.nr_parcuri)} <small>${deN(rz.nr_parcuri)}parcuri</small></b>
          <span>verificate pe imagini din satelit${rz.nr_parcuri_lunare ? `, ${fmt(rz.nr_parcuri_lunare)} dintre ele lună de lună` : ""}</span></div>` : ""}
        ${prim ? `<div class="flux-sageata">${SAGEATA}</div>
        <div class="flux-exemplu" style="--c:${culoareSemnal[prim.semnal]}"><span class="flux-sursa">Un semnal pe fiecare aviz</span>
          <b>${esc(titular(prim.titular))} · ${fmt(prim.mw, 1)} MW</b>${chipSemnal(prim)}</div>` : ""}
      </div>`;
  }

  const p = R?.termen_prelungit;
  el.innerHTML = `<section class="flux" aria-labelledby="flux-titlu">
    <div><h2 id="flux-titlu">De la aviz la priză</h2>
      <p class="flux-lead">${gwRotund(baza)} GW au aviz.${ai ? ` Doar ${gwRotund(ai.mw)} GW au toate actele.` : ""}${rac
        ? ` <b>${gwRotund(rac.mw)} GW</b> s-au racordat în ${esc(String(rac.la_data).slice(0, 4))}.` : ""}</p></div>
    <div class="flux-pasi">${pasi.map((s, i) => (i ? legatura(i) : "") + pas(s, i)).join("")}</div>
    ${cifre}
    <div class="flux-subsol">
      <p class="flux-surse">Surse: ${grupuri.map(scurt).join(" · ")}${R && g ? ` · lista Guvernului, ${esc(ziLunaAn(g.la_data))}, și ANAF (cifrele de sub pași)` : ""} · Sentinel-2.${t && !t.confirmat ? ` Termenul din ${esc(lunaAn(t.data))} e estimat.` : ""}</p>
      <details><summary>Surse</summary><ul>
        ${grupuri.map(x => `<li>${care(x).replace(/^p/, "P")}: ${linkExt(x.s.url, x.s.sursa)}, situația la ${esc(ziLunaAn(x.s.la_data))}.${x.s.url_primar
          ? ` ${linkExt(x.s.url_primar, "Comunicatul original")}.` : ""}${x.s.nota ? ` ${esc(x.s.nota)}` : ""}</li>`).join("")}
        ${g ? `<li>Lista Guvernului: ${linkExt(g.url, g.sursa)}, ${esc(ziLunaAn(g.la_data))}${g.mw != null ? `: ${gw1(g.mw)} GW${g.proiecte != null ? `, ${nrAtr(g.proiecte)}` : ""}` : ""}.
          E o selecție, nu un pas: pe ea se calculează radarul și cifrele de sub pași.</li>` : ""}
        ${t ? `<li>Termenul: ${linkExt(t.url, t.sursa)}. ${esc(t.text)}</li>` : ""}
        <li>ANAF: registrul TVA și ultimul bilanț depus (2025, altfel 2024), date publice.</li>
        <li>Sentinel-2 (Copernicus): parcurile verificate de echipă, cu imaginea citată pe pagina fiecărui parc.</li>
      </ul></details>
      ${t ? `<details><summary>Ce nu știm încă</summary>
        <p>Până la termen (estimat: ${esc(ziLunaAn(t.data))}), titularii contractelor de racordare existente peste 1 MW trebuie să
          obțină autorizația de înființare: o verificare pe acte, nu pe teren. Pentru contractele încheiate în 2026, operatorul
          poate prelungi termenul o singură dată, cu cel mult 12 luni${p ? `, deci cel târziu ${esc(ziLunaAn(p.data))}` : ""}.
          ATR-urile fără contract au altă regulă. Un PIF depășit nu înseamnă că ordinul a fost încălcat.</p>
        <ul>
          <li>Data intrării în vigoare a ordinului: ordinul nu o scrie. Presupunem 25 mai 2026, ziua publicării în
            Monitorul Oficial nr. 436, deci și termenul e o estimare.</li>
          <li>Dacă ordinul a fost modificat după publicare: am citit textul publicat de Transelectrica, nu varianta consolidată.</li>
          <li>Cine poate cere prelungirea. După textul publicat (art. V alin. 4), doar contractele încheiate în 2026,
            până la intrarea în vigoare; pentru cele mai vechi ordinul nu prevede prelungire. N-am confirmat lectura asta.</li>
          <li>Cine a cerut sau a primit prelungirea. Titularul o cere cu documente justificative; dacă operatorul nu
            răspunde în 10 zile lucrătoare, termenul crește automat cu durata întârzierii, cel mult 12 luni.</li>
          <li>Cine are deja autorizația de înființare: nu există un registru public.</li>
          <li>Etapa și PIF-ul sunt cele din lista Guvernului (aprilie–mai 2026). Operatorii au completat coloane diferite:
            Transelectrica, Rețele Electrice și Delgaz dau etapa, fără PIF; Oltenia și CEZ dau PIF-ul, fără etapă.
            De aceea, la ATR-urile cu PIF depășit nu știm ce regulă se aplică.</li>
          <li>„Teren neverificat” înseamnă că n-am legat încă nicio imagine de ATR, nu că nu s-a construit nimic.</li>
        </ul>
        <p>Definițiile radarului: docs/decizii/2026-12-09_radar-termene.md.</p>
      </details>` : ""}
    </div>
  </section>`;
}

// link = undefined (#radar), "depasit" (#radar-depasit) sau "cfd" (#radar-cfd)
function paginaRadar(link) {
  palnieCerut ||= json("json/palnie.json").then(P => { D.palnie = P; }, () => { D.palnie = null; });
  palnieCerut.then(arataAntetRadar);
  const h = location.hash;
  if (!D.radar) radarCerut ||= json("json/radar.json").then(R => {
    // rândurile vin ca liste, în ordinea din `campuri`
    R.randuri = R.randuri.map(v => Object.fromEntries(R.campuri.map((k, i) => [k, v[i]])));
    R.dupaId = new Map(R.randuri.map(r => [String(r.id), r]));
    initRadar(R);
    D.radar = R;   // abia după ce pagina s-a construit: dacă fișierul e incomplet, următoarea vizită îl cere din nou
  }).catch(err => {
    radarCerut = null;   // la următoarea vizită încercăm din nou
    $("#radar-continut").innerHTML = `<div class="gol-stare">Radarul nu e în pachetul de date (${esc(err.message)}).
      Rulați <code>python backend/src/exporta_demo.py</code>, apoi reîncărcați pagina. Restul paginilor merg normal.</div>`;
    throw err;
  });
  const gata = D.radar ? Promise.resolve() : radarCerut;
  // cifrele de sub pași au nevoie de radar.json: antetul se desenează din nou când vine și el
  gata.then(() => { arataAntetRadar(); if (location.hash === h) deschideRadar(link); }, () => {});
  // pe #radar-cfd, rândul deschis vine în ecran abia după ce s-au desenat și antetul, și tabelul (altfel antetul,
  // venit mai târziu, l-ar împinge în jos). Îl punem chiar sub bara de sus, măsurată: pe telefon bara are trei
  // rânduri și e mult mai înaltă decât cei 72 px din scroll-padding-top.
  if (link === "cfd") Promise.all([palnieCerut, gata]).then(() => {
    const tr = $("#radar-tabel tr.deschis");
    if (location.hash !== h || !tr) return;
    const bara = $(".cap")?.getBoundingClientRect().bottom ?? 0;
    window.scrollTo(0, scrollY + tr.getBoundingClientRect().top - bara - 8);
  }, () => {});
}

// Un link direct pornește de la o selecție cunoscută: doar grupul lui în lista „Semnal”, celelalte filtre goale.
// Pe #radar-cfd, primul rând își deschide singur detaliile, ca data CfD să se vadă fără clic.
function deschideRadar(link) {
  const grup = link && `grup:${link}`;
  if (grup && [...$("#radar-semnal").options].some(o => o.value === grup)) {
    for (const id of ["#radar-judet", "#radar-q", "#radar-mw"]) $(id).value = "";
    if ($("#radar-firma-goala")) $("#radar-firma-goala").checked = false;
    $("#radar-semnal").value = grup;
    radarPagina = RADAR_PRIMELE;
    radarDeschise.clear();
    const prim = filtreazaRadar().rez[0];
    if (link === "cfd" && prim) radarDeschise.add(String(prim.id));
  }
  arataRadar();
}

function initRadar(R) {
  // un radar.json exportat înainte de migrarea 007 nu are firma: atunci nu apar contorul, filtrul și linia firmei
  const cuFirme = R.campuri.includes("firma_stare");
  const jud = D.judete.features.map(f => f.properties).sort((a, b) => a.nume.localeCompare(b.nume, "ro"));
  $("#radar-continut").innerHTML = `
    <p id="radar-vechi" hidden></p>
    <div class="cifre" id="radar-cifre"></div>
    <p class="mic" id="radar-alte-surse" hidden></p>
    ${cuFirme ? `<div class="companie firme-cutie">
      <div class="cifra"><b id="radar-firme-n"></b><span id="radar-firme-text"></span></div>
      <p class="onest">${esc(TEXT_FIRME)}</p></div>` : ""}
    <div class="atr-filtre">
      <label>Județ<select id="radar-judet"><option value="">Toată țara</option>${jud.map(j =>
        `<option value="${esc(j.judet)}">${esc(j.nume)}</option>`).join("")}</select></label>
      <label>Companie sau CUI<input type="search" id="radar-q" placeholder="ex. Danube Solar sau 1590082"></label>
      <label>Semnal<select id="radar-semnal"><option value="">Toate semnalele</option>
        <option value="grup:depasit">${esc(GRUPURI_RADAR.depasit.eticheta)}</option>
        ${R.campuri.includes("data_cfd") ? `<option value="grup:cfd">${esc(GRUPURI_RADAR.cfd.eticheta)}</option>` : ""}
        ${SEMNALE.map(([s]) => `<option value="${s}">${esc(R.etichete.semnal[s])}</option>`).join("")}</select></label>
      <label>MW minim<input type="text" id="radar-mw" inputmode="decimal" autocomplete="off" placeholder="peste 1 MW"></label>
      ${cuFirme ? `<label class="bifa"><input type="checkbox" id="radar-firma-goala"><span>${esc(ETICHETA_FIRMA_GOALA)}</span></label>` : ""}
    </div>
    <div class="comenzi"><p class="rezumat" id="radar-rezumat"></p><span class="spatiu"></span>
      <button class="btn sec" id="radar-csv">Descarcă CSV</button></div>
    <div class="scroll"><table class="tabel radar-tabel" id="radar-tabel"><thead><tr><th>Titular</th><th>Județ</th>
      <th class="n">MW</th><th>Semnal</th><th><span class="vizual-ascuns">Detalii</span></th></tr></thead><tbody></tbody></table></div>
    <p id="radar-mai-mult"></p>`;
  for (const id of ["#radar-judet", "#radar-q", "#radar-semnal", "#radar-mw", "#radar-firma-goala"])
    $(id)?.addEventListener("input", () => { radarPagina = RADAR_PRIMELE; radarDeschise.clear(); arataRadar(); });
  $("#radar-csv").onclick = descarcaRadar;
  // un clic pe rând sau pe „+” deschide detaliile; linkurile din rând (compania) merg mai departe
  $("#radar-tabel tbody").addEventListener("click", e => {
    const tr = e.target.closest("tr.rand");
    if (tr && !e.target.closest("a")) comutaRadar(tr);
  });
  // un radar.json exportat înainte de migrarea 006 nu are datele din alte surse: atunci propoziția nu apare
  if (R.campuri.includes("alte_surse")) {
    const n = R.randuri.filter(r => r.alte_surse?.length).length;
    $("#radar-alte-surse").hidden = false;
    $("#radar-alte-surse").textContent = `Date din alte surse decât lista (CfD, anunțuri ale firmelor) avem doar pentru ` +
      `${n === 1 ? "un ATR" : fmt(n) + " ATR-uri"}, legate de listă după numele firmei, cu CUI-ul neconfirmat; PIF-ul din listă rămâne cel al operatorului.`;
  }
}

function filtreazaRadar() {
  const q = norm($("#radar-q").value.trim()), cuiQ = q.replace(/^ro\s*/, "");
  const j = $("#radar-judet").value, s = $("#radar-semnal").value;
  const mwMin = parseFloat($("#radar-mw").value.replace(",", ".")) || 0;
  const goala = $("#radar-firma-goala")?.checked;
  // totalurile pe semnal țin cont de județ, companie, MW și filtrul firmei, dar nu de semnalul ales (ca /api/radar)
  const baza = D.radar.randuri.filter(r => (!j || r.judet === j) && +r.mw >= mwMin &&
    (!q || norm(r.titular).includes(q) || (r.cui && r.cui === cuiQ)));
  const faraSemnal = goala ? baza.filter(firmaGoala) : baza;
  // un semnal sau un grup de semnale (GRUPURI_RADAR)
  const potrivit = s.startsWith("grup:") ? GRUPURI_RADAR[s.slice(5)].f : r => r.semnal === s;
  // contorul firmelor: toate filtrele, mai puțin bifa firmei, ca să arate mereu cât din selecție e în grup
  const pentruContor = s ? baza.filter(potrivit) : baza;
  return { faraSemnal, pentruContor, rez: (s ? faraSemnal.filter(potrivit) : faraSemnal.slice()).sort(ordineRadar) };
}

function peTerenRadar(r) {
  const e = D.radar.etichete.teren;
  if (r.stare_teren === "fara_santier_legat" || !r.sursa_teren) return `<span class="mic">${esc(e.fara_santier_legat)}</span>`;
  if (r.sursa_teren === "setul_de_adevar" && r.parc_id)
    return `<a href="#parc-${esc(r.parc_id)}">${etapa(r.stare_teren)}</a><div class="mic">verificat de echipă</div>`;
  return `${etapa(r.stare_teren) || esc(e[r.stare_teren] || r.stare_teren)}<div class="mic">din satelit</div>`;
}

// Datele din alte surse, câte una pe linie sub PIF-ul din listă, mereu cu tipul și linkul.
// `data` e ultima zi a perioadei: precizia spune cât de exactă e („T4 2027” = 31.12.2027).
function dataSursa(s) {
  const [a, l, z] = String(s.data).split("-");
  return s.precizie === "zi" ? `${z}.${l}.${a}` : s.precizie === "luna" ? `${LUNI[+l - 1]} ${a}` : `T${Math.ceil(+l / 3)} ${a}`;
}
function alteSurseRadar(r) {
  const R = D.radar, tipuri = R.etichete.tip_sursa || {}, mw = x => fmt(x, 1);
  return (r.alte_surse || []).map(s => {
    let text;
    if (s.tip === "cfd_data_tinta") {
      // un CfD acoperă doar o parte din ATR: arătăm mereu „X din Y MW”
      text = `${tipuri[s.tip] || "CfD"}: ${dataSursa(s)}` + (s.mw != null ? ` · ${mw(s.mw)} din ${mw(r.mw)} MW` : "");
      if (r.semnal === "pif_depasit_dar_cfd" && s.data >= R.calculat_la)
        text += ` · termenul CfD e încă înainte: mai sunt ${zile(zileIntre(R.calculat_la, s.data))}`;
    } else if (s.tip === "pus_sub_tensiune") {
      text = `${tipuri[s.tip] || s.tip} (anunț ${dataSursa(s)}${s.mw != null ? `, ${mw(s.mw)} MW` : ""})`;
    } else {
      text = `${tipuri[s.tip] || s.tip}: ${dataSursa(s)}`;
    }
    // comparăm cu o zecimală, ca pe pagină: 170,00 MW în CfD față de 169,97 în listă nu e „mai mult”
    const peste = s.tip === "cfd_data_tinta" && s.mw != null && Math.round(s.mw * 10) > Math.round(r.mw * 10)
      ? `<div>CfD-ul acoperă mai mulți MW decât ATR-ul din listă (${mw(s.mw)} față de ${mw(r.mw)} MW).</div>` : "";
    return `<div class="sursa-alta"${s.nota ? ` title="${esc(s.nota)}"` : ""}>${esc(text)} ·
      <a href="${esc(s.url)}" target="_blank" rel="noopener">sursă</a>${peste}</div>`;
  }).join("");
}
function pifListaRadar(r) {
  const lista = r.pif_text ? `„${esc(r.pif_text)}”` : '<span class="mic">lipsește din listă</span>';
  const depasit = !r.zile_depasire ? "" : r.semnal === "pif_depasit_dar_cfd"
    ? `<div class="mic">PIF-ul din listă e depășit cu ${zile(r.zile_depasire)}</div>`
    : `<div class="mic">depășit cu ${zile(r.zile_depasire)}</div>`;
  return lista + depasit;
}
function conflictRadar(r) {
  return r.conflict_surse ? `<div class="conflict-nota" title="Sursele de termen ale acestui ATR (PIF-ul estimat din listă, data CfD, data anunțată de firmă) nu sunt de acord dacă termenul a trecut: una e înainte de ${esc(zi(D.radar.calculat_la))}, alta e în ziua aceea sau mai târziu. Punerea sub tensiune nu e un termen și nu intră în calcul.">sursele nu se potrivesc</div>` : "";
}

// Rândul scurt: titularul (cu numărul ATR dedesubt), județul, MW, semnalul și butonul „+”. Restul stă în detalii.
function randRadar(r) {
  const id = esc(r.id), deschis = radarDeschise.has(String(r.id));
  const numar = String(r.numar).startsWith("fara-numar-") ? "fără număr ATR în listă" : "ATR " + esc(r.numar);
  return `<tr class="rand${r.conflict_surse ? " conflict" : ""}${deschis ? " deschis" : ""}" data-id="${id}">
    <td class="c-nume">${r.cui ? `<a href="#companie-${esc(r.cui)}">${esc(titular(r.titular))}</a>` : esc(titular(r.titular))}
      <div class="id-img">${numar}</div></td>
    <td class="c-jud">${esc(numeJudet(r.judet))}</td>
    <td class="c-mw n">${fmt(r.mw, 1)}</td>
    <td class="c-semnal">${chipSemnal(r)}</td>
    <td class="c-plus"><button type="button" class="plus" aria-expanded="${deschis}" aria-controls="radar-det-${id}"
      aria-label="Detalii: ${esc(titular(r.titular))}, ${numar}">${deschis ? "−" : "+"}</button></td></tr>` +
    (deschis ? detaliiRadar(r) : "");
}
function detaliiRadar(r) {
  const R = D.radar;
  const alte = alteSurseRadar(r) + conflictRadar(r), garantie = garantieRand(r);
  return `<tr class="detalii${r.conflict_surse ? " conflict" : ""}" id="radar-det-${esc(r.id)}"><td colspan="5">
    <dl class="fapte radar-det">
      <dt>PIF în listă</dt><dd>${pifListaRadar(r)}</dd>
      <dt>Alte surse</dt><dd>${alte || '<span class="mic">nu avem date din alte surse</span>'}</dd>
      <dt>Pe teren</dt><dd>${peTerenRadar(r)}</dd>
      <dt>Regula ANRE</dt><dd>${esc(R.etichete.regula[r.regula] || r.regula)}</dd>
      ${R.campuri.includes("firma_stare") ? `<dt>Firma (ANAF)</dt><dd>${esc(linieFirma(r))}</dd>` : ""}
      ${garantie ? `<dt>Garanție la AI</dt><dd>${esc(garantie)}</dd>` : ""}
    </dl></td></tr>`;
}
// Deschide sau închide detaliile unui rând fără să refacă tabelul: butonul rămâne același, deci și focusul.
function comutaRadar(tr) {
  const id = tr.dataset.id, buton = tr.querySelector("button.plus"), deschis = radarDeschise.has(id);
  if (deschis) { radarDeschise.delete(id); $(`#radar-det-${CSS.escape(id)}`)?.remove(); }
  else { radarDeschise.add(id); tr.insertAdjacentHTML("afterend", detaliiRadar(D.radar.dupaId.get(id))); }
  tr.classList.toggle("deschis", !deschis);
  buton.setAttribute("aria-expanded", String(!deschis));
  buton.textContent = deschis ? "+" : "−";
}

function arataRadar() {
  const R = D.radar;
  if (!R) return;
  const azi = aziLocal();
  // Pachetul demo e o fotografie: semnalele rămân cele din ziua exportului; pagina o spune când exportul e mai vechi.
  const vechi = $("#radar-vechi");
  vechi.hidden = !(azi > R.calculat_la);
  if (!vechi.hidden) vechi.innerHTML = `<b>Semnalele sunt calculate pe ${esc(zi(R.calculat_la))}, nu azi.</b>
    De atunci, unele PIF-uri „în viitor” pot fi trecute, iar zilele de depășire au crescut.
    Pentru cifrele de azi rulați <code>python backend/src/exporta_demo.py</code>.`;
  const { faraSemnal, pentruContor, rez } = filtreazaRadar();
  const suma = xs => xs.reduce((s, r) => s + (+r.mw || 0), 0);
  const cuFirme = R.campuri.includes("firma_stare");
  if (cuFirme) {
    // fără bilanț = nu știm salariații și cifra de afaceri: nu intră în contor, se numără separat;
    // fără CUI în listă n-am avut ce căuta la ANAF, deci nu-i amestecăm cu firmele fără bilanț (ca SQL_CONTOR)
    const grup = pentruContor.filter(firmaGoala);
    const faraCui = pentruContor.filter(r => !r.cui).length;
    const faraBilant = pentruContor.filter(r => r.cui && r.an_bilant == null).length;
    $("#radar-firme-n").textContent = `${nrAtr(grup.length)} · ${fmt(suma(grup))} MW`;
    $("#radar-firme-text").textContent = `din ${nrAtr(pentruContor.length)} (${fmt(suma(pentruContor))} MW) selectate sunt la o ` +
      `${ETICHETA_FIRMA_GOALA} (ultimul bilanț găsit: 2025, altfel 2024). ` +
      (faraCui ? `La ${nrAtr(faraCui)} lista nu dă CUI-ul, deci n-am avut ce căuta la ANAF. ` : "") +
      (faraBilant ? `La ${nrAtr(faraBilant)} cu CUI ${FARA_ANAF} pentru 2025 sau 2024.` : "");
  }
  $("#radar-cifre").innerHTML = SEMNALE.map(([s]) => {
    const xs = faraSemnal.filter(r => r.semnal === s);
    return `<div class="cifra"><b>${fmt(xs.length)}</b><span>${esc(R.etichete.semnal[s])} · ${fmt(suma(xs))} MW</span></div>`;
  }).join("");
  $("#radar-rezumat").textContent = `${rez.length === 1 ? "1 ATR" : fmt(rez.length) + " ATR-uri"}, ${fmt(suma(rez))} MW.` +
    ` Semnale calculate pe ${zi(R.calculat_la)}.`;
  $("#radar-csv").disabled = !rez.length;
  // doar primele radarPagina rânduri; contoarele și rezumatul de mai sus numără toată selecția
  $("#radar-tabel tbody").innerHTML = rez.slice(0, radarPagina).map(randRadar).join("") ||
    `<tr><td colspan="5"><div class="gol-stare">Niciun ATR nu se potrivește. Încercați alt județ sau alt semnal.</div></td></tr>`;
  const rest = rez.length - radarPagina;
  $("#radar-mai-mult").innerHTML = rest > 0
    ? `<button class="btn sec" id="radar-plus">+ ${rest === 1 ? "1 alt ATR" : `${fmt(rest)} ${deN(rest)}alte ATR-uri`}</button>` : "";
  $("#radar-plus")?.addEventListener("click", () => {
    const vechi = radarPagina;
    radarPagina += RADAR_PAS;
    arataRadar();
    // butonul a fost refăcut: focusul trece pe primul rând nou, ca tastatura să continue de unde a rămas
    $$("#radar-tabel tr.rand")[vechi]?.querySelector("button.plus").focus();
  });
}

// Aceleași coloane și valori ca /api/radar.csv (backend/src/api.py, csv_radar): „;”, virgulă zecimală, BOM.
function csvRadar(randuri) {
  const R = D.radar, e = R.etichete, t = R.termen, tipuri = e.tip_sursa || {};
  const numar = x => x == null || x === "" ? "" : String(Number(x)).replace(".", ",");
  // ca alte_surse_text() din api.py: „CfD: 2028-09-15 (zi), 520 din 1043,7 MW, <link>”, despărțite de „ | ”
  const alte = r => (r.alte_surse || []).map(s => `${tipuri[s.tip] ?? s.tip}: ${s.data} (${s.precizie}), ` +
    (s.mw != null ? `${numar(s.mw)} din ${numar(r.mw)} MW, ` : "") + s.url).join(" | ");
  const celula = x => { const s = x == null ? "" : String(x); return /[";\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const linie = r => {
    const contract = r.regula === "contract" && t;
    const v = { ...r, mw: numar(r.mw), numar_atr: r.numar, semnal_text: e.semnal[r.semnal], regula_text: e.regula[r.regula],
      termen_estimat: contract ? t.data : null, termen_confirmat: contract ? (t.confirmat ? "da" : "nu") : null,
      pe_teren: e.teren[r.stare_teren] ?? r.stare_teren,
      mw_cfd: numar(r.mw_cfd), alte_surse: alte(r), conflict_surse: r.conflict_surse ? "da" : "nu",
      garantie_ai_eur: numar(r.garantie_ai_eur) };
    return R.campuri_csv.map(k => celula(v[k])).join(";");
  };
  return "﻿" + [R.campuri_csv.join(";"), ...randuri.map(linie)].join("\r\n") + "\r\n";
}
function descarcaRadar() {
  const url = URL.createObjectURL(new Blob([csvRadar(filtreazaRadar().rez)], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: `radar_termene_${D.radar.calculat_la}.csv` });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* ---------- despre date ---------- */
function paginaDespre() {
  const r = D.rezumat;
  $("#v-despre").innerHTML = `<h1>Despre date</h1>
    <p class="lead">De unde vine fiecare număr din pagină și ce lipsește încă.</p>
    <h2>Ce folosim</h2>
    <ul><li><b>Lista ATR-urilor</b> publicată de Guvern în 2026: ${fmt(r.nr_atr)} avize, ${fmt(r.mw_aprobat)} MW, ${fmt(r.nr_companii)} companii.
        Lista dă titularul, CUI-ul, puterea și județul, dar nu și locul exact.</li>
      <li><b>${r.nr_parcuri} parcuri solare</b> găsite și verificate de echipă. La ${r.nr_parcuri_lunare} dintre ele am notat etapa în fiecare lună,
        cu ID-ul imaginii pe care ne-am uitat.</li>
      <li><b>Imaginile</b> sunt chiar scenele Sentinel-2 din notițele noastre, decupate din arhiva publică Copernicus (10 m pe pixel).
        Pentru parcurile fără etape lunare am luat cea mai senină imagine din fiecare vară, 2022–2026.</li>
      <li><b>Contururile județelor</b>: geoBoundaries (CC BY 4.0).</li></ul>
    <h2>Ce nu e încă aici</h2>
    <ul><li>Detecțiile automate din satelit. Apar pe hartă după rularea finală a pipeline-ului.</li>
      <li>Legătura automată dintre un parc și ATR-ul lui. Fără coordonate în lista Guvernului, o confirmăm de mână, cu sursa.</li></ul>
    <h2>Cum se reface</h2>
    <p>Din rădăcina repo-ului: <code>bash backend/incarca_tot.sh</code>, apoi <code>python backend/src/imagini_sentinel.py</code> și
      <code>python backend/src/exporta_demo.py</code>. Ca să porniți doar pagina: <code>python backend/demo.py</code>.</p>
    <p class="mic">Date exportate pe ${esc(zi(r.exportat_la))}. Echipa Inundra, Rospin Data Processing Masterclass 2026.</p>`;
}

/* ---------- căutarea de sus ---------- */
function sugestii(text) {
  const box = $("#sugestii"), q = norm(text.trim());
  if (q.length < 2) { box.hidden = true; return; }
  const parcuri = D.parcuri.filter(p => norm(`${p.nume} ${p.detinator} ${p.uat}`).includes(q)).slice(0, 5);
  const judete = D.judete.features.map(f => f.properties).filter(j => norm(j.nume).includes(q)).slice(0, 3);
  const comp = {};
  for (const a of D.atr) if (a.cui && (norm(a.titular).includes(q) || a.cui === q.replace(/^ro\s*/, ""))) {
    (comp[a.cui] ||= { titular: a.titular, cui: a.cui, mw: 0, n: 0 }).mw += +a.mw || 0; comp[a.cui].n++;
  }
  const companii = Object.values(comp).sort((a, b) => b.mw - a.mw).slice(0, 5);
  const grup = (t, xs, f) => xs.length ? `<div class="grup">${t}</div>` + xs.map(f).join("") : "";
  box.innerHTML = grup("Parcuri", parcuri, p => `<a href="#parc-${esc(p.parc_id)}">${esc(numeScurt(p.nume))}<small>${esc(numeJudet(p.judet))} · ${esc(ETAPE[p.stadiu_curent]?.nume || "")}</small></a>`) +
    grup("Județe", judete, j => `<a href="#judet-${esc(j.judet)}">${esc(j.nume)}<small>${fmt(j.mw_aprobat)} MW aprobați</small></a>`) +
    grup("Companii", companii, c => `<a href="#companie-${esc(c.cui)}">${esc(c.titular)}<small>${c.n} ATR · ${fmt(c.mw)} MW</small></a>`) ||
    `<div class="gol">Nu găsim nimic pentru „${esc(text)}”.</div>`;
  box.hidden = false;
}
$("#cauta").addEventListener("input", e => sugestii(e.target.value));
$("#cauta").addEventListener("focus", e => sugestii(e.target.value));
$("#sugestii").addEventListener("click", () => { $("#sugestii").hidden = true; $("#cauta").value = ""; });
document.addEventListener("click", e => { if (!e.target.closest(".cautare")) $("#sugestii").hidden = true; });
$("#f-cauta").addEventListener("submit", e => {
  e.preventDefault();
  const prim = $("#sugestii a");
  if (prim) { location.hash = prim.getAttribute("href").slice(1); $("#sugestii").hidden = true; $("#cauta").value = ""; $("#cauta").blur(); }
});

/* ---------- rutare ---------- */
function arataVedere(v) {
  $$(".vedere").forEach(s => { s.hidden = s.id !== "v-" + v; });
  document.body.classList.toggle("harta-activa", v === "harta");
  const meniu = v === "parc" ? "parcuri" : v;
  $$(".meniu a").forEach(a => {
    const da = a.dataset.v === meniu;
    a.classList.toggle("activ", da);
    if (da) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
}
function ruta() {
  vizor?.opreste?.(); vizor = null;
  const h = decodeURIComponent(location.hash.slice(1));
  let m;
  if (h !== "harta" && !h.startsWith("judet-")) window.scrollTo(0, 0);
  if ((m = h.match(/^parc-(.+)$/))) { arataVedere("parc"); fisaParc(m[1]); return; }
  if (h === "parcuri") { arataVedere("parcuri"); paginaParcuri(); return; }
  if ((m = h.match(/^(atr|companie)(?:-(.+))?$/))) {
    arataVedere("atr");
    $("#atr-q").value = m[1] === "companie" ? m[2] || "" : "";
    $("#atr-judet").value = m[1] === "atr" && m[2] ? m[2] : "";
    atrPagina = 50; paginaAtr(); return;
  }
  if (h === "despre") { arataVedere("despre"); paginaDespre(); return; }
  if ((m = h.match(/^radar(?:-(depasit|cfd))?$/))) { arataVedere("radar"); paginaRadar(m[1]); return; }
  arataVedere("harta");
  setTimeout(() => harta.invalidateSize(), 0);
  if ((m = h.match(/^judet-([A-Z]{1,2})$/))) selecteazaJudet(m[1]);
  else {
    if (judetSel) { judetSel = null; stratJudete.setStyle({ weight: 1, color: "#fff" }); harta.setView([45.85, 24.9], 6.75); }
    panouTara();
  }
}

(async () => {
  try {
    [D.rezumat, D.judete, D.parcuri, D.atr] = await Promise.all(["rezumat", "judete", "parcuri", "atr"].map(n => json(`json/${n}.json`)));
  } catch (err) {
    $("#panou").innerHTML = `<h1>Datele nu s-au încărcat</h1><p class="lead">${esc(err.message)}</p>
      <p class="mic">Rulați <code>python backend/src/exporta_demo.py</code>, apoi reîncărcați pagina.</p>`;
    return;
  }
  // ATR-urile legate în setul de adevăr (validare/parcuri.csv)
  for (const p of D.parcuri) if (p.atr?.id != null) D.parcDupaAtr[p.atr.id] = p;
  initHarta(); initAtr();
  window.addEventListener("hashchange", ruta);
  ruta();
})();
}
