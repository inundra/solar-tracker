/* MWitness: interfața demo. Citește doar pachetul static json/ (făcut de backend/src/exporta_demo.py),
   deci merge la fel servită de API, de un server static sau publicată ca pagină. */
{
const STADII = {
  teren_gol: { nume: "neînceput", cls: "gol", cul: "var(--s-gol)" },
  santier: { nume: "șantier", cls: "santier", cul: "var(--s-santier)" },
  panouri: { nume: "panouri montate", cls: "panouri", cul: "var(--s-panouri)" },
  gata: { nume: "gata", cls: "gata", cul: "var(--s-gata)" },
  nesigur: { nume: "nesigur (nori)", cls: "nesigur", cul: "var(--s-nesigur)" },
};
const CUL_HARTA = { teren_gol: "#8a96a6", santier: "#F5B301", panouri: "#3B82F6", gata: "#10a37f", nesigur: "#b48ad6" };
const PRODUS = { neinceput: "neînceput", in_constructie: "în construcție", construit: "construit", nesigur: "nesigur" };
const TEHNOLOGII = { fotovoltaic: "fotovoltaic", stocare: "stocare", eolian: "eolian", hibrid: "hibrid", necunoscuta: "nespecificată" };
const ROL = { check: "parc de verificare", track: "urmărit în construcție", lista: "listă de referință" };

const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (x, z = 0) => x == null || x === "" ? "–" : Number(x).toLocaleString("ro-RO", { maximumFractionDigits: z, minimumFractionDigits: 0 });
const norm = s => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const LUNI = ["ian", "feb", "mar", "apr", "mai", "iun", "iul", "aug", "sep", "oct", "noi", "dec"];
const luna = s => { if (!s) return "–"; const [a, l] = s.split("-"); return `${LUNI[+l - 1]} ${a}`; };
const dataRo = s => { if (!s) return "–"; const [a, l, z] = String(s).slice(0, 10).split("-"); return `${+z} ${LUNI[+l - 1]} ${a}`; };
const pastila = st => st && STADII[st] ? `<span class="pastila ${STADII[st].cls}">${esc(STADII[st].nume)}</span>` : "";
const produsPastila = (prod, st) => st ? pastila(st) : `<span class="pastila gol">${esc(PRODUS[prod] || prod || "fără date")}</span>`;

const D = { rezumat: null, judete: null, parcuri: [], atr: [], imagini: {}, parcDupaAtr: {} };
let hartaNat, stratJudete, stratParcuri, judetSel = null;

async function json(cale) {
  const r = await fetch(cale);
  if (!r.ok) throw new Error(`${cale}: ${r.status}`);
  return r.json();
}
async function imagini(id) {
  if (!(id in D.imagini)) D.imagini[id] = json(`json/imagini/${id}.json`).catch(() => null);
  return D.imagini[id];
}

/* ---------- harta națională ---------- */
function scara(v, max) {
  const t = Math.sqrt(Math.max(v, 0) / max);
  const pași = ["#eef3f9", "#cddcee", "#9fbde0", "#6a97cc", "#3b6fb0", "#1d4b88", "#10284A"];
  return pași[Math.min(pași.length - 1, Math.floor(t * (pași.length - 1) + 0.5))];
}

function cifre() {
  const r = D.rezumat, p = D.parcuri;
  const gata = p.filter(x => x.stadiu_curent === "gata");
  const constr = p.filter(x => x.stadiu_curent === "santier" || x.stadiu_curent === "panouri");
  const luniVer = p.reduce((s, x) => s + x.stadii_adevar.length, 0);
  $("#h-lead").textContent = `${fmt(r.nr_atr)} de avize tehnice de racordare (ATR) adună ${fmt(r.mw_aprobat / 1000, 1)} GW aprobați în rețea. ` +
    `Nimeni nu verifică public dacă se construiește ceva. MWitness verifică din satelit, lună de lună.`;
  $("#cifre").innerHTML = [
    ["cheie", fmt(r.mw_aprobat), "MW aprobați în ATR-uri"],
    ["", fmt(r.nr_atr), `ATR-uri, ${fmt(r.nr_companii)} companii`],
    ["", `${gata.length}`, "parcuri construite, verificate"],
    ["", `${constr.length}`, "parcuri în construcție, verificate"],
    ["", fmt(luniVer), "luni verificate pe imagini Sentinel-2"],
  ].map(([c, b, s]) => `<div class="cifra ${c}"><b>${esc(b)}</b><span>${esc(s)}</span></div>`).join("");
}

function initHarta() {
  hartaNat = L.map("harta", { zoomSnap: 0.25, scrollWheelZoom: false, attributionControl: true }).setView([45.85, 24.9], 6.75);
  fundalOsm(hartaNat);
  const max = Math.max(...D.judete.features.map(f => +f.properties.mw_aprobat || 0));
  stratJudete = L.geoJSON(D.judete, {
    filter: f => f.geometry.type !== "Point",
    style: f => ({ color: "#ffffff", weight: 1, fillColor: scara(+f.properties.mw_aprobat || 0, max), fillOpacity: .82 }),
    onEachFeature: (f, l) => {
      const p = f.properties;
      l.bindTooltip(`<b>${esc(p.nume)}</b><br>${fmt(p.mw_aprobat)} MW aprobați · ${fmt(p.nr_atr)} ATR`, { className: "eticheta-judet", sticky: true });
      l.on("click", () => { location.hash = "judet-" + p.judet; });
    },
  }).addTo(hartaNat);
  stratParcuri = L.layerGroup().addTo(hartaNat);
  for (const p of D.parcuri) {
    const m = L.circleMarker([p.lat, p.lon], { radius: 7 + Math.sqrt(+p.mwp || 10) / 3, color: "#0A1A30", weight: 2,
      fillColor: CUL_HARTA[p.stadiu_curent] || "#888", fillOpacity: 1 });
    m.bindTooltip(`<b>${esc(p.nume)}</b><br>${fmt(p.mwp, 1)} MWp · ${esc(STADII[p.stadiu_curent]?.nume || "")}`, { className: "eticheta-judet" });
    m.on("click", () => { location.hash = "parc-" + p.parc_id; });
    m.addTo(stratParcuri);
  }
  $("#legenda").innerHTML = `<b>MW aprobați în ATR, pe județ</b>
    <div class="scara">${[0, .05, .15, .3, .5, .75, 1].map(t => `<i style="background:${scara(t * max, max)}"></i>`).join("")}</div>
    <div class="capete"><span>0</span><span>${fmt(max)} MW</span></div>
    <div class="leg" style="margin-top:8px">${["teren_gol", "santier", "panouri", "gata"].map(k =>
      `<span><i style="background:${CUL_HARTA[k]};border-radius:50%"></i>${STADII[k].nume}</span>`).join("")}</div>
    <div class="mic" style="margin-top:4px">Cercurile sunt parcurile verificate. Click pe un județ sau un parc.</div>`;
}

function fundalOsm(harta) {
  // Fundalul OpenStreetMap se pune doar dacă se poate încărca (într-o pagină fără internet harta rămâne pe contururi).
  const t = new Image();
  t.onload = () => L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, opacity: .55,
    attribution: "&copy; OpenStreetMap" }).addTo(harta).bringToBack();
  t.src = "https://tile.openstreetmap.org/6/36/22.png";
}

function panouNational() {
  const j = D.judete.features.map(f => f.properties).filter(p => +p.mw_aprobat > 0).sort((a, b) => b.mw_aprobat - a.mw_aprobat);
  const max = j[0]?.mw_aprobat || 1;
  $("#panou-judet").innerHTML = `<h2>Unde s-a aprobat cel mai mult</h2>
    <p class="mic">MW aprobați în ATR-uri, pe județe. <span style="color:var(--amber)">■</span> partea declarată fotovoltaică. Alegeți un județ.</p>
    <div class="bare">${j.slice(0, 15).map(p => `<button class="bara-rand" data-j="${esc(p.judet)}">
      <span>${esc(p.nume)}</span><span style="display:flex"><span class="fill" style="width:${(100 * p.mw_aprobat / max).toFixed(1)}%;display:flex;justify-content:flex-start">
      <span class="fill pv" style="width:${(100 * (p.mw_aprobat_fotovoltaic || 0) / p.mw_aprobat).toFixed(1)}%"></span></span></span>
      <span class="n">${fmt(p.mw_aprobat)}</span></button>`).join("")}</div>
    <p class="mic">Tehnologia lipsește la multe ATR-uri din lista Guvernului, deci partea fotovoltaică e minimă.</p>`;
  document.querySelectorAll(".bara-rand").forEach(b => b.onclick = () => { location.hash = "judet-" + b.dataset.j; });
}

function panouJudet(cod) {
  const f = D.judete.features.find(x => x.properties.judet === cod);
  if (!f) return panouNational();
  const p = f.properties;
  const atr = D.atr.filter(a => a.judet === cod);
  const titulari = Object.values(atr.reduce((m, a) => {
    const k = a.cui || a.titular; (m[k] ||= { titular: a.titular, cui: a.cui, mw: 0, n: 0 }).mw += +a.mw || 0; m[k].n++; return m;
  }, {})).sort((a, b) => b.mw - a.mw).slice(0, 6);
  const parcuri = D.parcuri.filter(x => x.judet === cod);
  $("#panou-judet").innerHTML = `<a href="#harta" class="mic" style="text-decoration:none">← toate județele</a>
    <h2 style="margin-top:8px">Județul ${esc(p.nume)}</h2>
    <dl class="dl"><dt>ATR-uri</dt><dd>${fmt(p.nr_atr)}</dd><dt>Aprobat</dt><dd>${fmt(p.mw_aprobat)} MW</dd>
      <dt>din care PV</dt><dd>${fmt(p.mw_aprobat_fotovoltaic)} MW declarați fotovoltaic</dd><dt>stocare</dt><dd>${fmt(p.mw_aprobat_stocare)} MW</dd>
      <dt>Parcuri verificate</dt><dd>${parcuri.length}</dd></dl>
    ${parcuri.length ? `<h3>Parcuri verificate din satelit</h3><ul class="lista-mica">${parcuri.map(x =>
      `<li><a href="#parc-${esc(x.parc_id)}">${esc(x.nume)}</a>${pastila(x.stadiu_curent)}</li>`).join("")}</ul>` : ""}
    <h3 style="margin-top:16px">Cei mai mari titulari de ATR</h3>
    <ul class="lista-mica">${titulari.map(t => `<li><a href="${t.cui ? "#companie-" + esc(t.cui) : "#atr-" + esc(cod)}">${esc(t.titular)}</a>
      <span class="n">${fmt(t.mw)} MW</span></li>`).join("")}</ul>
    <p style="margin-top:14px"><a class="btn" href="#atr-${esc(cod)}">Toate cele ${fmt(atr.length)} ATR-uri din ${esc(p.nume)}</a></p>`;
}

function selecteazaJudet(cod) {
  judetSel = cod;
  stratJudete.eachLayer(l => {
    const sel = l.feature.properties.judet === cod;
    l.setStyle({ weight: sel ? 3 : 1, color: sel ? "#F5B301" : "#ffffff" });
    if (sel) { l.bringToFront(); hartaNat.fitBounds(l.getBounds(), { padding: [30, 30], maxZoom: 9 }); }
  });
  stratParcuri.eachLayer(m => m.bringToFront?.());
  panouJudet(cod);
}

/* ---------- lista de parcuri ---------- */
let filtruParcuri = "toate";
async function listaParcuri() {
  const filtre = { toate: "Toate", lunar: "Cu stadii lunare", neinceput: "Neîncepute", constructie: "În construcție", gata: "Construite" };
  $("#filtre-parcuri").innerHTML = Object.entries(filtre).map(([k, v]) =>
    `<button class="chip ${k === filtruParcuri ? "activ" : ""}" data-f="${k}">${v}</button>`).join("");
  document.querySelectorAll("#filtre-parcuri .chip").forEach(b => b.onclick = () => { filtruParcuri = b.dataset.f; listaParcuri(); });
  const lista = D.parcuri.filter(p => filtruParcuri === "toate" || (filtruParcuri === "lunar" && p.stadii_adevar.length) ||
    (filtruParcuri === "neinceput" && p.stadiu_curent === "teren_gol") ||
    (filtruParcuri === "constructie" && ["santier", "panouri"].includes(p.stadiu_curent)) ||
    (filtruParcuri === "gata" && p.stadiu_curent === "gata"))
    .sort((a, b) => b.stadii_adevar.length - a.stadii_adevar.length || (b.mwp || 0) - (a.mwp || 0));
  $("#lista-parcuri").innerHTML = lista.map(p => `<a class="card" href="#parc-${esc(p.parc_id)}">
      <div class="poza" data-poza="${esc(p.parc_id)}">${pastila(p.stadiu_curent)}<span class="ani"></span></div>
      <div class="corp"><h3>${esc(p.nume)}</h3>
        <p>${esc(p.judet)}${p.uat ? " · " + esc(p.uat) : ""} · ${fmt(p.mwp, 1)} MWp · ${esc(p.detinator || "deținător necunoscut")}</p>
        ${p.stadii_adevar.length ? bandaMica(p.stadii_adevar) : `<p>Imagini de vară, câte una pe an</p>`}</div></a>`).join("");
  for (const el of document.querySelectorAll("[data-poza]")) {
    imagini(el.dataset.poza).then(im => {
      if (!im || !im.cadre.length) return;
      const c = im.cadre[ultimaSenina(im.cadre)];
      el.style.backgroundImage = `url("${c.src}")`;
      el.querySelector(".ani").textContent = `Sentinel-2, ${dataRo(c.data)}`;
    });
  }
}
// ultima imagine fără nori peste parc (ultima lună poate fi înnorată sau cu zăpadă)
function ultimaSenina(C) {
  for (let k = C.length - 1; k >= 0; k--) if ((C[k].inutilizabil ?? 0) < 0.05 && C[k].stadiu !== "nesigur") return k;
  return C.length - 1;
}
function bandaMica(st) {
  return `<div class="banda" title="etapa lună de lună">${st.map(s => `<i style="background:${STADII[s.stadiu]?.cul}"></i>`).join("")}</div>
    <div class="axa"><span>${luna(st[0].luna)}</span><span>${luna(st[st.length - 1].luna)}</span></div>`;
}

/* ---------- fișa parcului ---------- */
let vizor = null;
async function fisaParc(id) {
  const p = D.parcuri.find(x => x.parc_id === id);
  const sec = $("#v-parc");
  if (!p) { sec.innerHTML = `<div class="gol-stare">Nu există parcul ${esc(id)}. <a href="#parcuri">Înapoi la parcuri</a></div>`; return; }
  const judet = D.judete.features.find(f => f.properties.judet === p.judet)?.properties.nume || p.judet;
  const atrJud = D.atr.filter(a => a.judet === p.judet);
  sec.innerHTML = `<div class="fisa-cap"><a class="inapoi" href="#parcuri">← toate parcurile</a>
      <h1>${esc(p.nume)}</h1>
      <div class="sub"><span>${esc(p.parc_id)}</span><span>${esc(judet)}${p.uat ? ", " + esc(p.uat) : ""}</span>${pastila(p.stadiu_curent)}
      <span>${esc(ROL[p.rol] || p.rol)}</span></div></div>
    <div class="fisa">
      <div>
        <div class="bloc"><div id="vizor-loc"><div class="gol-stare">Se încarcă imaginile Sentinel-2…</div></div></div>
        <div class="bloc"><h2>Dovezile, lună de lună</h2>
          <p class="mic">Etapa fiecărei luni a fost citită de un om pe imaginea indicată (setul de adevăr). Click pe un rând ca să vedeți imaginea.</p>
          <div class="scroll"><table class="tabel stack" id="tabel-dovezi"><thead><tr><th>Luna</th><th>Etapa</th><th>Imaginea Sentinel-2</th><th>Verificat de</th></tr></thead><tbody></tbody></table></div>
        </div>
      </div>
      <div>
        <div class="bloc"><h2>Fișa proiectului</h2>
          <dl class="dl">
            <dt>Deținător</dt><dd>${esc(p.detinator || "–")}</dd>
            <dt>CUI</dt><dd>${p.cui ? `<a href="#companie-${esc(p.cui)}">${esc(p.cui)}</a>` : "–"}</dd>
            <dt>Putere</dt><dd>${fmt(p.mwp, 2)} MWp${p.mwac ? ` / ${fmt(p.mwac, 1)} MWac` : ""}</dd>
            <dt>Suprafață</dt><dd>${p.suprafata_ha ? fmt(p.suprafata_ha, 1) + " ha (gardul desenat)" : "–"}</dd>
            <dt>Stadiu</dt><dd>${esc(PRODUS[p.stadiu_produs] || p.stadiu_produs)}, verificat pe ${dataRo(p.data_verificare)}</dd>
            <dt>Prima lună cu șantier</dt><dd>${luna(p.stadii_adevar.find(s => s.stadiu === "santier")?.luna)}</dd>
            <dt>Prima lună gata</dt><dd>${luna(p.stadii_adevar.find(s => s.stadiu === "gata")?.luna)}</dd>
            <dt>Sursa</dt><dd>${p.sursa ? `<a href="${esc(p.sursa)}" rel="noopener" target="_blank">${esc(new URL(p.sursa, location.href).hostname)}</a>` : "–"}</dd>
          </dl>
          ${p.note ? `<p class="nota">${esc(p.note)}</p>` : ""}
          <div class="comenzi"><button class="btn" id="btn-raport">Raportul de dovezi datat</button></div>
        </div>
        <div class="bloc"><h2>ATR</h2>${blocAtr(p, atrJud.length)}</div>
        <div class="bloc"><h2>Unde e</h2><p class="mic">${fmt(p.lat, 5)}, ${fmt(p.lon, 5)}</p><div class="mini-harta" id="mini-harta"></div></div>
      </div>
    </div>`;
  $("#btn-raport").onclick = () => deschideRaport(p);
  const mh = L.map("mini-harta", { zoomControl: false, attributionControl: false, scrollWheelZoom: false }).setView([p.lat, p.lon], 7);
  fundalOsm(mh);
  L.geoJSON(D.judete, { filter: f => f.geometry.type !== "Point", style: f => ({ color: "#fff", weight: 1,
    fillColor: f.properties.judet === p.judet ? "#F5B301" : "#9fbde0", fillOpacity: .8 }) }).addTo(mh);
  L.circleMarker([p.lat, p.lon], { radius: 7, color: "#0A1A30", weight: 2, fillColor: CUL_HARTA[p.stadiu_curent], fillOpacity: 1 }).addTo(mh);

  const im = await imagini(id);
  if (location.hash !== "#parc-" + id) return;
  vizor = construiesteVizor(p, im);
}

function blocAtr(p, nrJud) {
  if (p.atr) {
    const a = p.atr;
    return `<dl class="dl"><dt>Titular</dt><dd>${esc(a.titular)}</dd><dt>Nr. ATR</dt><dd>${esc(a.numar)}</dd>
      <dt>Putere</dt><dd>${fmt(a.mw, 2)} MW</dd><dt>Legătură</dt><dd>${esc(a.sursa_legaturii || "confirmată")}</dd></dl>`;
  }
  return `<p>Niciun ATR legat încă. Lista Guvernului nu dă locația proiectelor, doar județul, așa că legătura dintre un parc
    văzut din satelit și ATR-ul lui se confirmă de un om, cu sursa.</p>
    <p><a class="btn sec" href="#atr-${esc(p.judet)}">Cele ${fmt(nrJud)} ATR-uri din județ</a></p>`;
}

function construiesteVizor(p, im) {
  const loc = $("#vizor-loc");
  if (!im || !im.cadre.length) {
    loc.innerHTML = `<div class="gol-stare">Nu există încă imagini pentru acest parc. Rulați <code>python backend/src/imagini_sentinel.py ${esc(p.parc_id)}</code>.</div>`;
    return null;
  }
  const C = im.cadre, n = C.length;
  const lunar = im.tip === "adevar";
  const contur = im.contur.map(inel => `<polygon points="${inel.map(([x, y]) => `${x},${y}`).join(" ")}" fill="none" stroke="#F5B301" stroke-width="${im.px / 220}" stroke-dasharray="${im.px / 80} ${im.px / 160}"/>`).join("");
  const barKm = im.latura_m >= 2000 ? 1000 : 500;
  loc.innerHTML = `<div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:baseline">
      <h2>${lunar ? "Imaginile Sentinel-2, lună de lună" : "Imaginile Sentinel-2, câte o vară pe an"}</h2>
      <span class="mic">${n} imagini · tile ${esc(im.tile)} · ${fmt(im.latura_m / 1000, 1)} × ${fmt(im.latura_m / 1000, 1)} km</span></div>
    <div class="vizor" id="vizor" style="--taie:50%">
      <img class="inainte" alt="" hidden>
      <img class="acum" alt="">
      <svg viewBox="0 0 ${im.px} ${im.px}" preserveAspectRatio="xMidYMid slice">${contur}</svg>
      <div class="linie" hidden></div>
      <div class="stampila" id="st-st"></div><div class="stampila dreapta" id="st-dr"></div>
      <div class="scala" style="width:${(100 * barKm / im.latura_m).toFixed(1)}%"><i></i>${barKm === 1000 ? "1 km" : "500 m"}</div>
    </div>
    <div class="comenzi">
      <button class="btn sec" id="v-prev" aria-label="Imaginea anterioară">◀</button>
      <button class="btn" id="v-play" aria-pressed="false">▶ Pornește</button>
      <button class="btn sec" id="v-next" aria-label="Imaginea următoare">▶</button>
      <input type="range" id="v-slider" min="0" max="${n - 1}" value="${n - 1}" aria-label="Alege imaginea">
      <button class="btn sec" id="v-comp" aria-pressed="false">Înainte / după</button>
      ${im.contur.length ? '<button class="btn sec" id="v-contur" aria-pressed="true">Gardul</button>' : ""}
    </div>
    <div class="luni" id="v-luni" style="grid-template-columns:repeat(${n},minmax(0,1fr))">${C.map((c, i) =>
      `<button data-i="${i}" title="${esc(luna(c.luna))}: ${esc(STADII[c.stadiu]?.nume || dataRo(c.data))}" style="background:${c.stadiu ? STADII[c.stadiu].cul : "var(--blue)"}"></button>`).join("")}</div>
    <div class="axa"><span>${esc(luna(C[0].luna))}</span><span>${esc(luna(C[n - 1].luna))}</span></div>
    ${lunar ? `<div class="leg" style="margin-top:8px">${Object.keys(STADII).map(k => `<span><i style="background:${STADII[k].cul}"></i>${STADII[k].nume}</span>`).join("")}</div>` : ""}
    <p class="mic">Sursa: ${esc(im.sursa)}. Linia galbenă e gardul parcului din setul de adevăr${im.contur.length ? "" : " (nedesenat încă pentru acest parc)"}.
      Imagini Copernicus Sentinel-2, 10 m pe pixel.</p>`;

  const v = $("#vizor"), acum = v.querySelector(".acum"), inainte = v.querySelector(".inainte"), linie = v.querySelector(".linie");
  const slider = $("#v-slider"), svg = v.querySelector("svg");
  let i = n - 1, comp = false, timer = null;
  const prima = C.findIndex(c => c.stadiu === "teren_gol");
  const baza = prima >= 0 ? prima : 0;
  const eticheta = c => `<span>${esc(dataRo(c.data))}</span>${c.stadiu ? `<span style="background:${STADII[c.stadiu].cul};color:#0A1A30">${esc(STADII[c.stadiu].nume)}</span>` : ""}`;
  function arata(k) {
    i = Math.max(0, Math.min(n - 1, k));
    acum.src = C[i].src;
    slider.value = i;
    $("#st-dr").innerHTML = eticheta(C[i]);
    $("#st-st").innerHTML = comp ? eticheta(C[baza]) : "";
    if (!comp) { $("#st-st").innerHTML = eticheta(C[i]); $("#st-dr").innerHTML = ""; }
    document.querySelectorAll("#v-luni button").forEach((b, j) => b.classList.toggle("sel", j === i));
    document.querySelectorAll("#tabel-dovezi tr[data-i]").forEach(tr => tr.classList.toggle("sel", +tr.dataset.i === i));
  }
  function seteazaComp(on) {
    comp = on;
    $("#v-comp").setAttribute("aria-pressed", on);
    inainte.hidden = !on; linie.hidden = !on;
    if (on) {
      inainte.src = C[baza].src;
      // imaginea curentă stă în dreapta liniei, cea de dinainte în stânga
      inainte.classList.remove("dupa"); acum.classList.add("dupa");
      inainte.style.zIndex = 0; acum.style.zIndex = 1;
      if (i === baza) arata(ultimaSenina(C));
    } else { acum.classList.remove("dupa"); }
    arata(i);
  }
  function opreste() { clearInterval(timer); timer = null; $("#v-play").textContent = "▶ Pornește"; $("#v-play").setAttribute("aria-pressed", false); }
  $("#v-prev").onclick = () => { opreste(); arata(i - 1); };
  $("#v-next").onclick = () => { opreste(); arata(i + 1); };
  slider.oninput = () => { opreste(); arata(+slider.value); };
  $("#v-play").onclick = () => {
    if (timer) return opreste();
    if (comp) seteazaComp(false);
    if (i >= n - 1) arata(0);
    $("#v-play").textContent = "❚❚ Oprește"; $("#v-play").setAttribute("aria-pressed", true);
    timer = setInterval(() => { if (i >= n - 1) return opreste(); arata(i + 1); }, lunar ? 650 : 1100);
  };
  $("#v-comp").onclick = () => { opreste(); seteazaComp(!comp); };
  if ($("#v-contur")) $("#v-contur").onclick = e => { const on = svg.style.display === "none"; svg.style.display = on ? "" : "none"; e.target.setAttribute("aria-pressed", on); };
  $("#v-luni").onclick = e => { const b = e.target.closest("button"); if (b) { opreste(); arata(+b.dataset.i); } };
  const muta = x => { const r = v.getBoundingClientRect(); v.style.setProperty("--taie", `${Math.max(0, Math.min(100, 100 * (x - r.left) / r.width))}%`); };
  v.addEventListener("pointermove", e => { if (comp && (e.pointerType === "mouse" || e.buttons)) muta(e.clientX); });
  v.addEventListener("pointerdown", e => { if (comp) muta(e.clientX); });
  document.onkeydown = e => {
    if (!document.body.contains(v) || /INPUT|SELECT|TEXTAREA/.test(document.activeElement?.tagName)) return;
    if (e.key === "ArrowLeft") { opreste(); arata(i - 1); } else if (e.key === "ArrowRight") { opreste(); arata(i + 1); }
  };

  // tabelul de dovezi: stadiile din setul de adevăr, legate de cadre după lună
  const idxLuna = Object.fromEntries(C.map((c, k) => [c.luna, k]));
  const st = p.stadii_adevar.length ? p.stadii_adevar : C.map(c => ({ luna: c.luna, stadiu: null, data_imagine: c.data, id_imagine: c.id_imagine, verificat_de: "–" }));
  document.querySelector("#tabel-dovezi tbody").innerHTML = st.slice().reverse().map(s => {
    const k = idxLuna[s.luna];
    return `<tr ${k != null ? `data-i="${k}"` : ""}><td>${esc(luna(s.luna))}</td><td>${s.stadiu ? pastila(s.stadiu) : '<span class="mic">imagine de vară</span>'}</td>
      <td>${s.data_imagine ? esc(dataRo(s.data_imagine)) : "fără imagine senină"}<div class="id-img">${esc(s.id_imagine || "")}</div></td><td>${esc(s.verificat_de)}</td></tr>`;
  }).join("");
  document.querySelector("#tabel-dovezi tbody").onclick = e => {
    const tr = e.target.closest("tr[data-i]"); if (!tr) return;
    opreste(); arata(+tr.dataset.i); v.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  arata(ultimaSenina(C));
  return { opreste };
}

function deschideRaport(p) {
  $("#dialog-titlu").textContent = `Raportul de dovezi: ${p.nume}`;
  $("#dialog-sub").textContent = `Generat de MWitness pe ${dataRo(D.rezumat.exportat_la)}, din setul de adevăr și lista ATR. Markdown, gata de pus într-un dosar.`;
  $("#dialog-text").textContent = p.raport || "Raportul nu e în pachet.";
  $("#dialog").hidden = false;
  $("#dialog-inchide").focus();
}
$("#dialog-inchide").onclick = () => { $("#dialog").hidden = true; };
$("#dialog").onclick = e => { if (e.target.id === "dialog") $("#dialog").hidden = true; };
document.addEventListener("keydown", e => { if (e.key === "Escape") $("#dialog").hidden = true; });
$("#dialog-copiaza").onclick = async e => {
  try { await navigator.clipboard.writeText($("#dialog-text").textContent); e.target.textContent = "Copiat"; }
  catch { e.target.textContent = "Selectați textul"; }
  setTimeout(() => { e.target.textContent = "Copiază"; }, 1600);
};

/* ---------- ATR ---------- */
let atrPagina = 100;
function initAtr() {
  const jud = D.judete.features.map(f => f.properties).sort((a, b) => a.nume.localeCompare(b.nume, "ro"));
  $("#atr-judet").innerHTML += jud.map(j => `<option value="${esc(j.judet)}">${esc(j.nume)}</option>`).join("");
  const teh = [...new Set(D.atr.map(a => a.tehnologie))].sort();
  $("#atr-teh").innerHTML += teh.map(t => `<option value="${esc(t)}">${esc(TEHNOLOGII[t] || t)}</option>`).join("");
  for (const id of ["#atr-q", "#atr-judet", "#atr-teh"]) $(id).addEventListener("input", () => { atrPagina = 100; randeazaAtr(); });
}
function randeazaAtr() {
  const q = norm($("#atr-q").value.trim()), cuiQ = q.replace(/^ro\s*/, "");
  const j = $("#atr-judet").value, t = $("#atr-teh").value;
  const rez = D.atr.filter(a => (!j || a.judet === j) && (!t || a.tehnologie === t) &&
    (!q || norm(a.titular).includes(q) || (a.cui && a.cui === cuiQ) || norm(a.numar).includes(q)));
  const mw = rez.reduce((s, a) => s + (+a.mw || 0), 0);
  const numeJ = j ? D.judete.features.find(f => f.properties.judet === j)?.properties.nume : null;
  $("#atr-titlu").textContent = numeJ ? `ATR-urile din județul ${numeJ}` : "Lista ATR-urilor";
  $("#atr-lead").textContent = `${fmt(rez.length)} ATR-uri, ${fmt(mw)} MW aprobați. Sursa: lista titularilor de ATR publicată de Guvern (2026). ` +
    `Coloana „Pe teren” spune dacă un parc văzut din satelit a fost legat de ATR.`;
  const cuiuri = [...new Set(rez.map(a => a.cui).filter(Boolean))];
  if (q && cuiuri.length === 1) {
    const a0 = rez[0];
    const jud = [...new Set(rez.map(a => a.judet))];
    $("#atr-companie").innerHTML = `<div class="bloc"><h2>${esc(a0.titular)}</h2>
      <dl class="dl"><dt>CUI</dt><dd>${esc(a0.cui)}</dd><dt>ATR-uri</dt><dd>${rez.length}</dd><dt>Aprobat</dt><dd>${fmt(mw, 1)} MW</dd>
      <dt>Județe</dt><dd>${jud.map(esc).join(", ")}</dd><dt>Pe teren</dt><dd>${rez.filter(a => a.detectie_id || D.parcDupaAtr[a.id]).length} legate de un parc văzut din satelit</dd></dl></div>`;
  } else $("#atr-companie").innerHTML = "";
  document.querySelector("#atr-tabel tbody").innerHTML = rez.slice(0, atrPagina).map(a => `<tr>
    <td>${a.cui ? `<a href="#companie-${esc(a.cui)}">${esc(a.titular)}</a>` : esc(a.titular)}${a.cui ? `<div class="mic">CUI ${esc(a.cui)}</div>` : ""}</td>
    <td>${esc(a.numar)}<div class="mic">${esc(dataRo(a.data_atr))}</div></td><td>${esc(a.judet)}</td><td class="n">${fmt(a.mw, 2)}</td>
    <td>${esc(a.etapa || "–")}</td><td>${esc(a.data_pif ? dataRo(a.data_pif) : a.an_pif || "–")}</td>
    <td>${D.parcDupaAtr[a.id] ? `<a href="#parc-${esc(D.parcDupaAtr[a.id].parc_id)}">${pastila(D.parcDupaAtr[a.id].stadiu_curent)}</a>` :
      a.detectie_id ? produsPastila(a.stadiu_produs) : '<span class="mic">nelegat încă</span>'}</td></tr>`).join("") ||
    `<tr><td colspan="7" class="gol-stare">Niciun ATR nu se potrivește.</td></tr>`;
  $("#atr-mai-mult").innerHTML = rez.length > atrPagina ? `Se văd primele ${atrPagina} din ${fmt(rez.length)}, după MW. <button class="btn sec" id="atr-plus">Arată încă 200</button>` : "";
  $("#atr-plus")?.addEventListener("click", () => { atrPagina += 200; randeazaAtr(); });
}

/* ---------- despre ---------- */
function despre() {
  const r = D.rezumat;
  $("#despre-continut").innerHTML = `
    <h2>Ce arată demo-ul</h2>
    <ul><li><b>${fmt(r.nr_atr)} ATR-uri</b> (${fmt(r.mw_aprobat)} MW, ${fmt(r.nr_companii)} companii) din lista titularilor de ATR publicată de Guvern. Lista dă titularul, CUI-ul, puterea și județul, dar nu locul exact.</li>
      <li><b>${r.nr_parcuri} parcuri solare</b> din setul de adevăr al echipei (<code>validare/parcuri.csv</code>), dintre care <b>${r.nr_parcuri_lunare}</b> au etapa citită lună de lună pe imagini Sentinel-2 (<code>validare/stadii_lunare.csv</code>), cu ID-ul fiecărei imagini.</li>
      <li><b>Imaginile</b> sunt chiar scenele citate în setul de adevăr, decupate din arhiva publică Copernicus Sentinel-2 L2A (AWS, Element 84), 10 m pe pixel. Pentru parcurile fără stadii lunare: cea mai senină scenă de vară din fiecare an, 2022–2026.</li>
      <li><b>Conturul județelor</b>: geoBoundaries (CC BY 4.0).</li></ul>
    <h2>Ce nu arată încă</h2>
    <ul><li>Detecțiile automate ale pipeline-ului: acum în pachet sunt ${fmt(r.nr_detectii)}. Când ieșirile rulării finale (<code>pipeline/outputs/*.json</code>) sunt în repo, comanda de mai jos le adaugă pe hartă și în fișe.</li>
      <li>Legătura automată parc ↔ ATR: lista Guvernului nu are coordonate, deci legătura se confirmă de un om, cu sursa.</li></ul>
    <h2>Cum se reface</h2>
    <p>Din rădăcina repo-ului: <code>bash backend/incarca_tot.sh</code> (baza), <code>python backend/src/imagini_sentinel.py</code> (imaginile), <code>python backend/src/exporta_demo.py</code> (pachetul acestei pagini). Pornire fără bază: <code>python backend/demo.py</code>.</p>
    <p class="mic">Pachet exportat pe ${esc(dataRo(r.exportat_la))}. Echipa Inundra, Rospin Data Processing Masterclass 2026.</p>`;
}

/* ---------- căutarea din bară ---------- */
function sugestii(text) {
  const box = $("#sugestii"), q = norm(text.trim());
  if (q.length < 2) { box.hidden = true; return; }
  const parcuri = D.parcuri.filter(p => norm(`${p.nume} ${p.detinator} ${p.uat} ${p.parc_id}`).includes(q)).slice(0, 6);
  const judete = D.judete.features.map(f => f.properties).filter(j => norm(j.nume).includes(q) || norm(j.judet) === q).slice(0, 3);
  const comp = {};
  for (const a of D.atr) if (a.cui && (norm(a.titular).includes(q) || a.cui === q.replace(/^ro\s*/, ""))) {
    (comp[a.cui] ||= { titular: a.titular, cui: a.cui, mw: 0, n: 0 }).mw += +a.mw || 0; comp[a.cui].n++;
  }
  const companii = Object.values(comp).sort((a, b) => b.mw - a.mw).slice(0, 6);
  const grup = (t, xs, f) => xs.length ? `<div class="grup">${t}</div>` + xs.map(f).join("") : "";
  box.innerHTML = grup("Parcuri verificate", parcuri, p => `<a href="#parc-${esc(p.parc_id)}">${esc(p.nume)}<small>${esc(p.judet)} · ${fmt(p.mwp, 1)} MWp · ${esc(STADII[p.stadiu_curent]?.nume)}</small></a>`) +
    grup("Județe", judete, j => `<a href="#judet-${esc(j.judet)}">${esc(j.nume)}<small>${fmt(j.nr_atr)} ATR · ${fmt(j.mw_aprobat)} MW</small></a>`) +
    grup("Companii cu ATR", companii, c => `<a href="#companie-${esc(c.cui)}">${esc(c.titular)}<small>CUI ${esc(c.cui)} · ${c.n} ATR · ${fmt(c.mw)} MW</small></a>`) ||
    `<div class="grup">Nimic găsit pentru „${esc(text)}”</div>`;
  box.hidden = false;
}
$("#cauta").addEventListener("input", e => sugestii(e.target.value));
$("#cauta").addEventListener("focus", e => sugestii(e.target.value));
$("#sugestii").addEventListener("click", () => { $("#sugestii").hidden = true; $("#cauta").value = ""; });
document.addEventListener("click", e => { if (!e.target.closest(".cautare")) $("#sugestii").hidden = true; });
$("#f-cauta").addEventListener("submit", e => {
  e.preventDefault();
  const prim = $("#sugestii a");
  if (prim) { location.hash = prim.getAttribute("href").slice(1); $("#sugestii").hidden = true; $("#cauta").value = ""; }
});

/* ---------- rutare ---------- */
function arataVedere(v) {
  document.querySelectorAll(".vedere").forEach(s => { s.hidden = s.id !== "v-" + v; });
  document.querySelectorAll(".meniu a").forEach(a => a.classList.toggle("activ", a.dataset.v === v || (v === "parc" && a.dataset.v === "parcuri")));
}
function ruta() {
  vizor?.opreste?.(); vizor = null;
  const h = decodeURIComponent(location.hash.slice(1));
  let m;
  if ((m = h.match(/^parc-(.+)$/))) { arataVedere("parc"); fisaParc(m[1]); window.scrollTo(0, 0); return; }
  if (h === "parcuri") { arataVedere("parcuri"); listaParcuri(); return; }
  if ((m = h.match(/^(atr|companie)(?:-(.+))?$/))) {
    arataVedere("atr");
    $("#atr-q").value = m[1] === "companie" ? m[2] : "";
    $("#atr-judet").value = m[1] === "atr" && m[2] ? m[2] : "";
    $("#atr-teh").value = ""; atrPagina = 100; randeazaAtr(); return;
  }
  if (h === "despre") { arataVedere("despre"); despre(); return; }
  arataVedere("harta");
  setTimeout(() => hartaNat.invalidateSize(), 0);
  if ((m = h.match(/^judet-([A-Z]{1,2})$/))) selecteazaJudet(m[1]);
  else { if (judetSel) { judetSel = null; stratJudete.setStyle({ weight: 1, color: "#fff" }); hartaNat.setView([45.85, 24.9], 6.75); } panouNational(); }
}

(async () => {
  try {
    [D.rezumat, D.judete, D.parcuri, D.atr] = await Promise.all(["rezumat", "judete", "parcuri", "atr"].map(n => json(`json/${n}.json`)));
  } catch (err) {
    $("#h-lead").textContent = `Nu pot încărca datele (${err.message}). Rulați python backend/src/exporta_demo.py.`;
    return;
  }
  // ATR-urile legate în setul de adevăr (validare/parcuri.csv), pe lângă cele legate de o detecție
  for (const p of D.parcuri) if (p.atr?.id != null) D.parcDupaAtr[p.atr.id] = p;
  cifre(); initHarta(); initAtr();
  window.addEventListener("hashchange", ruta);
  ruta();
})();
}
