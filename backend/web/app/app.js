/* MWitness: interfața demo. Citește doar pachetul static json/ (făcut de backend/src/exporta_demo.py),
   deci merge la fel servită de API, de un server static sau publicată ca pagină.
   Principiile de design sunt în docs/interfata-ux.md. */
{
const ETAPE = {
  teren_gol: { nume: "neînceput", c: "var(--s-gol)", hex: "#8a8f98" },
  santier: { nume: "șantier", c: "var(--s-santier)", hex: "#f2c94c" },
  panouri: { nume: "panouri montate", c: "var(--s-panouri)", hex: "#4ea7fc" },
  gata: { nume: "construit", c: "var(--s-gata)", hex: "#4cb782" },
  nesigur: { nume: "nori, fără verdict", c: "var(--s-nesigur)", hex: "#a48bd6" },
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
// lista Guvernului e un PDF: la ~40 de titulari, numărul și data actualizării ATR-ului au intrat în coloana cu numele
const curataTitular = t => {
  t = String(t || "");
  if (/\([^)]*$/.test(t)) t = t.replace(/\s*\([^)]*$/, "");   // paranteză tăiată la capăt de rând
  if (!/^(\d|ATR|nr\.|\(|\/)|actualiz/.test(t)) return t;
  return t.replace(/^.*(?:\(actualizare\)|\d{1,2}\.\d{2}\.\d{3,4}\)?|\d{1,2}\.\d{4}\)?|\d+\))\s+/, "").replace(/^S\.?\s+(?=[A-Z])/, "");
};
const numeScurt = n => String(n || "").replace(/^parc(ul)? (fotovoltaic|solar)\s*/i, "") || n;

const D = { model: null, rezumat: null, judete: null, parcuri: [], atr: [], imagini: {}, parcDupaAtr: {} };
let harta, stratJudete, judetSel = null, vizor = null, parcSel = null;
const markere = [];
// filtrele din panoul hărții; rămân la fel când treci de la o pagină la alta
const stare = { judete: false, parcuri: true, stadii: new Set(["teren_gol", "santier", "panouri", "gata"]), mwMin: 0 };

async function json(cale) {
  const r = await fetch(cale);
  if (!r.ok) throw new Error(`${cale}: ${r.status}`);
  return r.json();
}
function imagini(id) {
  if (D.parcuri.find(p => p.parc_id === id)?.loc_aproximativ) return Promise.resolve(null);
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
  // gri, de la aproape negru (puțin aprobat) la gri deschis (mult aprobat): culoarea rămâne pentru etape
  // scară discretă: diferențele se văd de aproape, dar niciun județ nu sare în ochi
  const pasi = ["#131416", "#17191c", "#1c1e22", "#212429", "#272b31"];
  const t = Math.sqrt(Math.max(v, 0) / max);
  return pasi[Math.min(pasi.length - 1, Math.round(t * (pasi.length - 1)))];
}
let stratOrase;
// județele stau peste relief doar ca linii; stratul „MW aprobați” le umple cu alb, mai opac unde s-a aprobat mai mult
function stilJudet(f, max) {
  const v = +f.properties.mw_aprobat || 0;
  return { color: "#ffffff", opacity: .14, weight: .8, fillColor: "#ffffff",
    fillOpacity: stare.judete ? .02 + .26 * Math.sqrt(v / max) : 0 };
}
let stratDetaliu, esriPornit = false;
// cu internet, imaginea Esri World Imagery dă detaliu la zoom mare; fără internet rămân mozaicul și decupajele noastre
function fundalSatelit(h) {
  const url = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}";
  const t = new Image();
  t.onload = () => {
    esriPornit = true;
    L.tileLayer(url, { pane: "relief", maxZoom: 18, className: "fundal-sat",
      attribution: "Imagini Esri World Imagery · Copernicus Sentinel-2" }).addTo(h);
  };
  t.src = url.replace("{z}", 6).replace("{y}", 22).replace("{x}", 36);
}
// la zoom mare: conturul real al parcului (galben) și, fără internet, decupajul Sentinel-2 pus exact pe locul lui
function detaliiZoom() {
  if (!D.geometrii) return;
  const z = harta.getZoom(), vedere = harta.getBounds().pad(.3);
  stratDetaliu.clearLayers();
  for (const m of markere) {
    const p = m.parc, g = D.geometrii[p.parc_id], aproape = z >= 11 && g && vedere.contains(m.getLatLng());
    const ascunde = aproape && g.poligon;
    if (ascunde && harta.hasLayer(m)) m.setStyle({ opacity: 0, fillOpacity: 0 });
    else if (!ascunde) m.setStyle(stilParc(p, p.parc_id === parcSel));
    if (!aproape || !vizibil(p) && p.parc_id !== parcSel) continue;
    if (!esriPornit) imagini(p.parc_id).then(im => {
      if (!im?.cadre.length || harta.getZoom() < 11) return;
      const c = im.cadre[ultimaSenina(im.cadre)];
      const [nv, ne, se, sv] = g.colturi;
      L.imageOverlay(c.src, [[Math.min(se[0], sv[0]), Math.min(nv[1], sv[1])], [Math.max(nv[0], ne[0]), Math.max(ne[1], se[1])]],
        { pane: "relief", className: "decupaj", interactive: false }).addTo(stratDetaliu);
    });
    if (g.poligon) L.polygon(g.poligon, { color: SOLAR, weight: 2, fillColor: SOLAR, fillOpacity: .35 })
      .bindTooltip(m.getTooltip().getContent(), { className: "tt", sticky: true, opacity: 1 })
      .on("click", () => { location.hash = "parc-" + p.parc_id; }).addTo(stratDetaliu);
  }
}
function fundalOsm(h) {
  // fundalul OpenStreetMap se pune doar dacă se încarcă; fără internet harta rămâne pe contururi
  const t = new Image();
  t.onload = () => L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, opacity: .35,
    attribution: "&copy; OpenStreetMap", className: "fundal-osm" }).addTo(h).bringToBack();
  t.src = "https://tile.openstreetmap.org/6/36/22.png";
}
const CONTUR = "#08090a";
// pe hartă etapele se strâng în trei grupuri, ca bulinele să se citească dintr-o privire
const GRUPURI = [
  { id: "construit", nume: "construit", stadii: ["gata"], c: "#4cb782" },
  { id: "santier", nume: "în construcție", stadii: ["santier", "panouri"], c: "#f2c94c" },
  { id: "neinceput", nume: "neînceput", stadii: ["teren_gol"], c: "#c9ced6" },
];
const grupParc = p => GRUPURI.find(g => g.stadii.includes(p.stadiu_curent)) || GRUPURI[2];
// un singur galben solar, ușor de văzut pe imaginea din satelit: plin = construit, inel = încă nu e gata
const SOLAR = "#ffc21a";
const razaParc = () => 6;
const stilParc = (p, sel) => {
  const plin = grupParc(p).id === "construit";
  return { color: sel ? "#ffffff" : (plin ? "#1a1300" : SOLAR), weight: sel ? 3 : (plin ? 1 : 2.5),
    fillColor: plin ? SOLAR : "#1a1300", fillOpacity: plin ? 1 : .55, dashArray: null };
};
const ORASE_EXTRA = [["Ploiești", 44.94, 26.02], ["Brăila", 45.27, 27.96], ["Buzău", 45.15, 26.82], ["Satu Mare", 47.79, 22.88],
  ["Râmnicu Vâlcea", 45.10, 24.37], ["Drobeta-Turnu Severin", 44.63, 22.66], ["Târgoviște", 44.93, 25.46], ["Focșani", 45.70, 27.18],
  ["Botoșani", 47.75, 26.67], ["Piatra Neamț", 46.93, 26.37], ["Deva", 45.88, 22.91], ["Alba Iulia", 46.07, 23.58],
  ["Zalău", 47.19, 23.06], ["Slatina", 44.43, 24.37], ["Giurgiu", 43.90, 25.97], ["Târgu Jiu", 45.04, 23.27],
  ["Tulcea", 45.18, 28.80], ["Vaslui", 46.64, 27.73], ["Călărași", 44.20, 27.33], ["Alexandria", 43.97, 25.33],
  ["Slobozia", 44.56, 27.37], ["Reșița", 45.30, 21.89], ["Bistrița", 47.13, 24.49], ["Miercurea Ciuc", 46.36, 25.80],
  ["Sfântu Gheorghe", 45.86, 25.79], ["Titu", 44.66, 25.57], ["Mangalia", 43.82, 28.58], ["Medgidia", 44.25, 28.27]];
const ORASE = [["București", 44.43, 26.10], ["Cluj-Napoca", 46.77, 23.59], ["Timișoara", 45.75, 21.23], ["Iași", 47.16, 27.59],
  ["Constanța", 44.18, 28.63], ["Craiova", 44.32, 23.80], ["Brașov", 45.65, 25.60], ["Galați", 45.44, 28.05],
  ["Oradea", 47.07, 21.93], ["Sibiu", 45.80, 24.15], ["Bacău", 46.57, 26.91], ["Pitești", 44.86, 24.87],
  ["Arad", 46.18, 21.31], ["Suceava", 47.65, 26.26], ["Baia Mare", 47.66, 23.58], ["Târgu Mureș", 46.54, 24.56]];
function initHarta() {
  // harta nu pleacă departe de România: pan limitat la țară plus o margine mică, zoom minim cât să încapă țara
  const RO = L.latLngBounds([43.6, 20.2], [48.3, 29.8]);
  // la vest, marginea e mai mare: acolo stă panoul de filtre, care acoperă o parte din hartă
  const LIMITE = L.latLngBounds([43.0, 15.5], [48.9, 30.9]);
  harta = L.map("harta", { zoomSnap: 0.25, zoomDelta: 0.5, wheelPxPerZoomLevel: 70, wheelDebounceTime: 25, scrollWheelZoom: true, zoomControl: false,
    preferCanvas: true,                // contururile, masca și punctele se desenează pe canvas, nu ca mii de noduri SVG
    maxBounds: LIMITE, maxBoundsViscosity: 1.0 }).setView([45.85, 25.6], 7);
  const zoomMinim = () => harta.setMinZoom(Math.max(5, harta.getBoundsZoom(LIMITE, false) - 0.25));
  zoomMinim();
  harta.on("resize", zoomMinim);
  vedereTara(false);
  harta.on("movestart", () => harta.eachLayer(l => l.closeTooltip && l.closeTooltip()));
  L.control.zoom({ position: "bottomright" }).addTo(harta);
  // relieful (Copernicus DEM, umbrit în backend/src/relief_romania.py) e fundalul: merge fără internet
  harta.createPane("relief").style.zIndex = 150;
  // relieful și mozaicul Sentinel-2, lipite și tăiate în dale (backend/src/dale_harta.py): fluid la zoom, merge fără internet
  L.tileLayer("harta/dale/{z}/{x}/{y}.webp", { pane: "relief", minNativeZoom: 5, maxNativeZoom: 9, maxZoom: 18,
    bounds: [[43, 19], [49, 31]], keepBuffer: 4, updateWhenZooming: false }).addTo(harta);
  fundalSatelit(harta);
  stratDetaliu = L.layerGroup().addTo(harta);
  harta.on("zoomend moveend", detaliiZoom);
  const max = Math.max(...D.judete.features.map(f => +f.properties.mw_aprobat || 0));
  // tot ce e în afara României se stinge: lumea e un inel, județele sunt găurile din el
  const gauri = [];
  for (const f of D.judete.features) {
    const g = f.geometry; if (!g || g.type === "Point" || f.properties.judet === "B") continue;   // Bucureștiul e deja în inelul Ilfovului
    const poligoane = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    for (const pol of poligoane) gauri.push(pol[0].map(([x, y]) => [y, x]));
  }
  L.polygon([[[89, -179], [89, 179], [-89, 179], [-89, -179]], ...gauri],
    { stroke: false, fillColor: "#08090a", fillOpacity: .55, interactive: false }).addTo(harta);
  harta.createPane("orase").style.zIndex = 420;
  stratOrase = L.layerGroup(ORASE.map(([n, la, lo]) => L.marker([la, lo], { pane: "orase", interactive: false, keyboard: false,
    icon: L.divIcon({ className: "oras", html: `<i></i><span>${n}</span>`, iconSize: null }) }))).addTo(harta);
  stratJudete = L.geoJSON(D.judete, {
    filter: f => f.geometry.type !== "Point",
    style: f => stilJudet(f, max),
    onEachFeature: (f, l) => {
      const p = f.properties;
      l.bindTooltip(`<b>${esc(p.nume)}</b><br>${fmt(p.mw_aprobat)} MW aprobați · ${fmt(p.nr_atr)} ATR`, { className: "tt", sticky: true });
      l.on("click", () => { location.hash = "judet-" + p.judet; });
      l.on("mouseover", () => { if (p.judet !== judetSel) l.setStyle({ fillColor: "#ffffff", fillOpacity: Math.max(l.options.fillOpacity, .06) }); });
      l.on("mouseout", () => { if (p.judet !== judetSel) stratJudete.resetStyle(l); });
    },
  }).addTo(harta);
  for (const p of D.parcuri) {
    const text = `<b>${esc(numeScurt(p.nume))}</b><br>${fmt(p.mwp, 1)} MWp · ${esc(ETAPE[p.stadiu_curent]?.nume || "")}`;
    const m = L.circleMarker([p.lat, p.lon], { radius: razaParc(p), ...stilParc(p, false) })
      .bindTooltip(text, { className: "tt", direction: "top", offset: [0, -razaParc(p)], opacity: 1 })
      .on("mouseover", () => imagini(p.parc_id).then(im => {
        if (!im?.cadre.length) return;
        const c = im.cadre[ultimaSenina(im.cadre)];
        m.setTooltipContent(`<img src="${c.src}" alt="">${text}<br><span class="tt-data">Sentinel-2 · ${esc(zi(c.data))}</span>`);
      }))
      .on("click", () => { location.hash = "parc-" + p.parc_id; });
    m.parc = p;
    markere.push(m);
  }
  $("#legenda").innerHTML = `<div class="leg-parcuri"><span class="leg-tit">Parcuri verificate</span>
      <span class="leg-el"><i style="background:${SOLAR};border-color:#1a1300"></i>construit</span>
      <span class="leg-el"><i style="background:#1a1300;border-color:${SOLAR};border-width:2px"></i>în construcție sau neînceput</span>
      <span class="leg-nota">la zoom: conturul real al parcului</span></div>
    <div class="leg-judete" id="leg-judete"><span class="leg-tit">MW aprobați pe județ</span>
      <div class="scara">${[0, .1, .3, .6, 1].map(t => `<i style="background:rgba(255,255,255,${(.02 + .26 * t).toFixed(2)})"></i>`).join("")}</div>
      <div class="capete"><span>puțin</span><span>${fmt(max)} MW</span></div></div>`;
}
function vizibil(p) {
  return stare.parcuri && stare.stadii.has(p.stadiu_curent) && (+p.mwp || 0) >= stare.mwMin;
}
function aplicaFiltre() {
  for (const m of markere) {
    const sel = m.parc.parc_id === parcSel, da = vizibil(m.parc) || sel;
    if (da && !harta.hasLayer(m)) m.addTo(harta); else if (!da && harta.hasLayer(m)) m.remove();
    m.setStyle(stilParc(m.parc, sel));
    if (sel) m.bringToFront();
  }
  stratJudete.eachLayer(l => { if (l.feature.properties.judet !== judetSel) stratJudete.resetStyle(l); });
  $("#leg-judete").hidden = !stare.judete;
  $(".leg-parcuri").hidden = !stare.parcuri;
  const c = $("#nr-vizibile"); if (c) c.textContent = `${D.parcuri.filter(vizibil).length} din ${D.parcuri.length} parcuri pe hartă`;
}

// toată țara, în spațiul rămas liber lângă panoul de filtre
function vedereTara(anim) {
  const lat = window.innerWidth > 900;
  const opt = { paddingTopLeft: [lat ? 350 : 10, 10], paddingBottomRight: [10, 10] };
  const b = L.latLngBounds([43.6, 20.2], [48.3, 29.8]);
  anim ? harta.flyToBounds(b, { ...opt, duration: .6 }) : harta.fitBounds(b, opt);
}

function panouFiltre() {
  const r = D.rezumat;
  const jud = D.judete.features.map(f => f.properties).sort((a, b) => a.nume.localeCompare(b.nume, "ro"));
  const maxMw = Math.ceil(Math.max(...D.parcuri.map(p => +p.mwp || 0)) / 10) * 10;
  const cate = st => D.parcuri.filter(p => p.stadiu_curent === st).length;
  $("#panou-filtre").innerHTML = `
    <div class="sect">
      <h2>România</h2>
      <div class="cifre">
        <div class="cifra"><b>${fmt(r.mw_aprobat / 1000, 1)} GW</b><span>aprobați</span></div>
        <div class="cifra"><b>${fmt(r.nr_atr)}</b><span>ATR-uri</span></div>
        <div class="cifra"><b>${fmt(r.nr_parcuri)}</b><span>verificate</span></div>
      </div>
    </div>
    <div class="sect">
      <h2>Straturi</h2>
      <label class="comut"><input type="checkbox" id="f-judete" ${stare.judete ? "checked" : ""}><span>MW aprobați pe județ</span></label>
      <label class="comut"><input type="checkbox" id="f-parcuri" ${stare.parcuri ? "checked" : ""}><span>Parcuri verificate</span></label>
    </div>
    <div class="sect">
      <h2>Stadiu</h2>
      ${GRUPURI.map(g => `<label class="bifa"><input type="checkbox" data-st="${g.id}" ${g.stadii.every(st => stare.stadii.has(st)) ? "checked" : ""}>
        <i style="--c:${g.id === "construit" ? SOLAR : "transparent"};box-shadow:inset 0 0 0 2px ${SOLAR}${g.id === "neinceput" ? "88" : ""}"></i><span>${g.nume}</span><span class="n mic">${g.stadii.reduce((n, st) => n + cate(st), 0)}</span></label>`).join("")}
    </div>
    <div class="sect">
      <h2>Putere minimă <span class="n mic" id="mw-val">${stare.mwMin ? fmt(stare.mwMin) + " MWp" : "oricât"}</span></h2>
      <input type="range" id="f-mw" min="0" max="${maxMw}" step="5" value="${stare.mwMin}" aria-label="Putere minimă, MWp">
      <p class="mic" id="nr-vizibile"></p>
    </div>
    <div class="sect">
      <h2>Județ</h2>
      <select id="f-judet" aria-label="Județ"><option value="">Toată țara</option>${jud.map(j => `<option value="${esc(j.judet)}" ${j.judet === judetSel ? "selected" : ""}>${esc(j.nume)}</option>`).join("")}</select>
      <div id="detalii-judet"></div>
    </div>`;
  $("#f-judete").onchange = e => { stare.judete = e.target.checked; aplicaFiltre(); };
  $("#f-parcuri").onchange = e => { stare.parcuri = e.target.checked; aplicaFiltre(); };
  $$("#panou-filtre [data-st]").forEach(c => c.onchange = () => {
    const g = GRUPURI.find(x => x.id === c.dataset.st);
    g.stadii.forEach(st => c.checked ? stare.stadii.add(st) : stare.stadii.delete(st)); aplicaFiltre();
  });
  $("#f-mw").oninput = e => { stare.mwMin = +e.target.value; $("#mw-val").textContent = stare.mwMin ? fmt(stare.mwMin) + " MWp" : "oricât"; aplicaFiltre(); };
  $("#f-judet").onchange = e => { location.hash = e.target.value ? "judet-" + e.target.value : "harta"; };
  detaliiJudet();
  aplicaFiltre();
}

function detaliiJudet() {
  const loc = $("#detalii-judet"); if (!loc) return;
  if (!judetSel) {
    const j = D.judete.features.map(f => f.properties).filter(p => +p.mw_aprobat > 0).sort((a, b) => b.mw_aprobat - a.mw_aprobat);
    const max = j[0]?.mw_aprobat || 1;
    loc.innerHTML = `<p class="mic">Cei mai mulți MW aprobați</p>
      <div class="bare">${j.slice(0, 6).map(p => `<button class="bara-rand" data-j="${esc(p.judet)}">
        <span>${esc(p.nume)}</span><i style="width:${(100 * p.mw_aprobat / max).toFixed(1)}%"></i><span class="n">${fmt(p.mw_aprobat)}</span></button>`).join("")}</div>`;
    $$("#detalii-judet .bara-rand").forEach(b => b.onclick = () => { location.hash = "judet-" + b.dataset.j; });
    return;
  }
  const p = D.judete.features.find(x => x.properties.judet === judetSel).properties;
  const atr = D.atr.filter(a => a.judet === judetSel);
  const titulari = Object.values(atr.reduce((m, a) => {
    const k = a.cui || a.titular; (m[k] ||= { titular: a.titular, cui: a.cui, mw: 0 }).mw += +a.mw || 0; return m;
  }, {})).sort((a, b) => b.mw - a.mw).slice(0, 5);
  const parcuri = D.parcuri.filter(x => x.judet === judetSel);
  loc.innerHTML = `<div class="cifre">
      <div class="cifra"><b>${fmt(p.mw_aprobat)}</b><span>MW aprobați</span></div>
      <div class="cifra"><b>${fmt(p.nr_atr)}</b><span>ATR-uri</span></div>
      <div class="cifra"><b>${parcuri.length}</b><span>verificate</span></div>
    </div>
    ${parcuri.length ? `<h3>Ce am verificat aici</h3><ul class="lista">${parcuri.map(x =>
      `<li><a href="#parc-${esc(x.parc_id)}">${esc(numeScurt(x.nume))}</a>${etapa(x.stadiu_curent)}</li>`).join("")}</ul>`
      : `<p class="mic">N-am verificat încă niciun parc în ${esc(p.nume)}.</p>`}
    <h3>Cine are cei mai mulți MW</h3>
    <ul class="lista">${titulari.map(t => `<li>${t.cui ? `<a href="#companie-${esc(t.cui)}">${esc(t.titular)}</a>` : esc(t.titular)}
      <span class="n mic">${fmt(t.mw)} MW</span></li>`).join("")}</ul>
    <p><a class="btn sec" href="#atr-${esc(judetSel)}">Toate cele ${fmt(atr.length)} ATR-uri</a></p>`;
}

function selecteazaJudet(cod) {
  judetSel = cod;
  stratJudete.eachLayer(l => {
    const sel = l.feature.properties.judet === cod;
    stratJudete.resetStyle(l);
    if (sel) l.setStyle({ weight: 1.5, color: "#c9ced6", fillColor: "#ffffff", fillOpacity: Math.max(l.options.fillOpacity, .05) });
    if (sel) { l.bringToFront(); harta.flyToBounds(l.getBounds(), { paddingTopLeft: [360, 40], paddingBottomRight: [40, 40], maxZoom: 9, duration: .6 }); }
  });
  markere.forEach(m => { if (harta.hasLayer(m)) m.bringToFront(); });
  if ($("#f-judet")) $("#f-judet").value = cod;
  detaliiJudet();
}
function deselecteazaJudet() {
  if (!judetSel) return;
  judetSel = null;
  stratJudete.eachLayer(l => stratJudete.resetStyle(l));
  vedereTara(true);
  if ($("#f-judet")) $("#f-judet").value = "";
  detaliiJudet();
}

/* ---------- parcurile ---------- */
const FILTRE = {
  toate: ["Toate", () => true],
  lunar: ["Urmărite lunar", p => p.stadii_adevar.length > 0],
  neinceput: ["Neîncepute", p => p.stadiu_curent === "teren_gol"],
  constructie: ["În construcție", p => ["santier", "panouri"].includes(p.stadiu_curent)],
  gata: ["Construite", p => p.stadiu_curent === "gata"],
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
  parcSel = id;
  aplicaFiltre();
  // parcul ajunge în mijlocul hărții rămase între panoul din stânga și fișă; zoom de județ, ca să rămână context
  const z = Math.min(Math.max(harta.getZoom(), 8.5), 9.5);
  const lat = window.innerWidth > 900 ? harta.unproject(harta.project([p.lat, p.lon], z).add([80, 0]), z) : L.latLng(p.lat, p.lon);
  harta.flyTo(lat, z, { duration: .6 });
  $("#sertar-titlu").textContent = `${numeJudet(p.judet)} · ${p.parc_id}`;
  $("#sertar-inchide").setAttribute("href", judetSel ? "#judet-" + judetSel : "#harta");
  const prima = st => p.stadii_adevar.find(s => s.stadiu === st)?.luna;
  const nota = (p.note || "").replace(/Coordonate:[^.]*\.\s*/i, "").replace(/https?:\/\/\S+/g, "").trim();
  const osm = (p.note || "").match(/https?:\/\/www\.openstreetmap\.org\/\S+/)?.[0]?.replace(/[.,)]+$/, "");
  const a = p.atr;
  sec.innerHTML = `<div class="parc-cap">
      <h1>${esc(p.nume)}</h1>
      <div class="meta"><span>${esc(numeJudet(p.judet))}${p.uat ? ", " + esc(p.uat) : ""}</span>${p.mwp ? `<span>${fmt(p.mwp, 1)} MWp</span>` : ""}${etapa(p.stadiu_curent)}</div></div>
    <div class="parc-grid">
      <div id="vizor-loc"><div class="gol-stare">Se încarcă imaginile din satelit…</div></div>
      <div class="parc-dreapta">
        <h2>Pe scurt</h2>
        <dl class="fapte">
          <dt>Deținător</dt><dd>${esc(p.detinator || "nu știm încă")}${p.cui ? `<br><a href="#companie-${esc(p.cui)}" class="mic">CUI ${esc(p.cui)}, toate ATR-urile firmei</a>` : ""}</dd>
          <dt>Putere</dt><dd>${p.mwp ? fmt(p.mwp, 1) + " MWp" + (p.mwac ? ` (${fmt(p.mwac, 1)} MWac)` : "") : p.mwac ? `MWp nepublicat; ${fmt(p.mwac, 1)} MW aprobați în aviz` : "nepublicată"}</dd>
          ${prima("santier") ? `<dt>Șantier din</dt><dd>${luna(prima("santier"))}</dd>` : ""}
          ${prima("gata") ? `<dt>Construit din</dt><dd>${luna(prima("gata"))}</dd>` : ""}
          <dt>Stadiu acum</dt><dd>${esc(PRODUS[p.stadiu_produs] || p.stadiu_produs || "–")}, verificat pe ${zi(p.data_verificare)}</dd>
          <dt>ATR</dt><dd>${a ? `nr. ${esc(a.numar)}, ${fmt(a.mw, 1)} MW, pe numele ${esc(titular(a.titular))}`
            : `nelegat încă. <a href="#atr-${esc(p.judet)}">ATR-urile din județ</a>${atrPosibile(p).length ? `<br><span class="mic">Posibil, după numele din titular (de confirmat de un om): ${atrPosibile(p).map(x => `<a href="#companie-${esc(x.cui)}">${esc(x.titular)}</a>, ${fmt(x.mw, 1)} MW`).join("; ")}</span>` : ""}`}</dd>
        </dl>
        ${sectiuneModel(p)}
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

// ATR-uri din același județ al căror titular conține numele locului parcului (ex. „Tismana 1”): doar propuneri
function atrPosibile(p) {
  const loc = norm(numeScurt(p.nume).replace(/^centrala fotovoltaic[aă]\s*/i, "").replace(/\(.*\)/, "").trim());
  if (loc.length < 4) return [];
  const re = new RegExp("\\b" + loc.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b");
  return D.atr.filter(a => a.judet === p.judet && a.cui && !/primari|municipi|consiliu/i.test(a.titular) && re.test(norm(a.titular))).slice(0, 3);
}
/* ce spune modelul (pipeline v1): cifrele rulării de verificare, nu etichetele echipei */
const zile = z => `${z > 0 ? "+" : z < 0 ? "−" : ""}${fmt(Math.abs(z))} ${Math.abs(z) === 1 ? "zi" : "zile"}`;
const proc = x => `${x > 0 ? "+" : x < 0 ? "−" : ""}${fmt(Math.abs(x), 1)}%`;
function modelParc(p) { return D.model?.parcuri?.[p.parc_id] || null; }
const ETAPE_MODEL = { neinceput: "var(--s-gol)", in_constructie: "var(--s-santier)", construit: "var(--s-gata)" };
function bandaV2(p) {
  const v = D.model?.v2?.parcuri?.[p.parc_id];
  if (!v) return "";
  const luni = Object.keys(v.lunar).sort();
  return `<dt>Lună de lună</dt><dd>${v.acuratete_lunara != null ? `etapa corectă în ${fmt(v.acuratete_lunara, 1)}% din luni` : "parc nou, fără etape lunare verificate de mână"}
      <div class="timeline model" aria-label="Etapa dată de model pentru fiecare lună" style="grid-template-columns:repeat(${luni.length},minmax(0,1fr))">${luni.map(l => `<i style="--c:${ETAPE_MODEL[v.lunar[l]]}" title="${esc(luna(l))}: ${esc(PRODUS[v.lunar[l]])}"></i>`).join("")}</div>
      <div class="axa"><span>${esc(luna(luni[0]))}</span><span>${esc(luna(luni[luni.length - 1]))}</span></div></dd>`;
}
function sectiuneModel(p) {
  const m = modelParc(p), M = D.model, v2 = M?.v2?.parcuri?.[p.parc_id];
  if (!M) return "";
  if (!m && !v2) return `<h2>Ce spune modelul</h2><p class="mic">Modelul nu a rulat încă pe acest parc. Fișa arată doar ce a verificat echipa pe imagini.</p>`;
  const adevar = { teren_gol: "neinceput", santier: "in_constructie", panouri: "in_constructie", gata: "construit" }[p.stadiu_curent];
  const azi = m?.etapa_azi || (v2 ? v2.lunar[Object.keys(v2.lunar).sort().pop()] : null);
  const bine = azi === adevar;
  return `<h2>Ce spune modelul</h2>
    <dl class="fapte">
      <dt>Etapa azi</dt><dd>${esc(PRODUS[azi])} ${bine ? '<span class="mic">la fel ca echipa</span>' : '<span class="mic avert">echipa vede altceva: ' + esc(ETAPE[p.stadiu_curent]?.nume || "") + "</span>"}</dd>
      ${bandaV2(p)}
      ${m?.eroare_defrisare_zile != null ? `<dt>Defrișarea</dt><dd>${zile(m.eroare_defrisare_zile)} față de echipă</dd>` : ""}
      ${m?.eroare_panouri_zile != null ? `<dt>Panourile</dt><dd>${zile(m.eroare_panouri_zile)} față de echipă</dd>` : ""}
      ${m?.eroare_mwp_proc != null ? `<dt>MWp</dt><dd>mijlocul intervalului la ${proc(m.eroare_mwp_proc)} față de puterea publicată</dd>` : ""}
    </dl>
    ${p.loc_aproximativ ? `<p class="mic avert">Pentru acest parc, pipeline-ul a rulat pe un loc propus de echipa lui din imagini, neconfirmat. Tratați cifrele cu rezervă.</p>` : ""}
    <p class="mic">${v2 ? "Etapa lunară vine din modelul v2: un ansamblu de clasificatori Random Forest pe imaginile Sentinel-2, antrenat de fiecare dată fără acest parc. " : ""}${m ? `${v2 ? "Datele și MWp vin" : "Cifrele vin"} din pipeline-ul v1 (commit ${esc(M.commit)}), comparate cu verificarea echipei. Minus înseamnă mai devreme sau mai puțin.` : ""}</p>`;
}

function construiesteVizor(p, im) {
  const loc = $("#vizor-loc");
  if (!im?.cadre.length) {
    loc.innerHTML = `<div class="gol-stare">${p.loc_aproximativ
      ? "Locul exact al parcului nu e public: știm doar comuna. Nu arătăm o imagine din satelit, pentru că ar fi a satului, nu a parcului."
      : "Pentru acest parc nu avem încă o imagine de satelit fără nori."}</div>`;
    $("#det-dovezi").hidden = !p.stadii_adevar.length;
    return null;
  }
  const C = im.cadre, n = C.length, lunar = im.tip === "adevar" || im.tip === "model";
  const contur = (im.contur || []).map(inel => `<polygon points="${inel.map(([x, y]) => `${x},${y}`).join(" ")}" fill="none" stroke="#ffffff" stroke-width="${im.px / 220}" stroke-dasharray="${im.px / 80} ${im.px / 160}"/>`).join("");
  const vecini = (im.vecini || []).map(v => v.contur.map(inel => `<polygon points="${inel.map(([x, y]) => `${x},${y}`).join(" ")}" fill="none" stroke="#ffffff" stroke-opacity=".45" stroke-width="${im.px / 300}" stroke-dasharray="${im.px / 160} ${im.px / 160}"/>`).join("")
    + `<text x="${v.eticheta[0]}" y="${v.eticheta[1]}" fill="#ffffff" fill-opacity=".8" font-size="${im.px / 28}" text-anchor="middle" style="paint-order:stroke" stroke="#000" stroke-opacity=".6" stroke-width="${im.px / 200}">${esc(v.nume)}</text>`).join("");
  const barM = im.latura_m >= 2000 ? 1000 : 500;
  const culoare = c => c.stadiu ? ETAPE[c.stadiu].c : "var(--s-panouri)";
  loc.innerHTML = `<div class="vizor" id="vizor">
      <img class="inainte" alt="">
      <img class="acum" alt="Imagine Sentinel-2 a parcului">
      <svg viewBox="0 0 ${im.px} ${im.px}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${vecini}${contur}</svg>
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
      ${im.tip === "model" ? "Etapa din fiecare lună e verificată pe imagine." : im.tip === "adevar" ? "Etapele lunare sunt verificate de mână (setul de validare)." : ""}
      ${contur ? `Linia albă punctată e conturul parcului${im.contur_sursa ? ": " + esc(im.contur_sursa) : ""}.` : ""}
      ${vecini ? "Linia subțire e parcul vecin." : ""}</p>`;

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
  const st = p.stadii_adevar.length ? p.stadii_adevar : C.map(c => ({ luna: c.luna, stadiu: c.stadiu || null, data_imagine: c.data, id_imagine: c.id_imagine }));
  const tb = $("#tabel-dovezi tbody");
  tb.innerHTML = st.slice().reverse().map(s => {
    const k = idx[s.luna];
    return `<tr ${k != null ? `data-i="${k}"` : ""}><td>${esc(luna(s.luna))}</td><td>${s.stadiu ? etapa(s.stadiu) : '<span class="mic">imagine de vară</span>'}</td>
      <td>${s.data_imagine ? esc(zi(s.data_imagine)) : "fără imagine senină"}<div class="id-img">${esc(s.id_imagine || "")}</div></td></tr>`;
  }).join("");
  eticheteazaTabel($("#tabel-dovezi"));
  tb.onclick = e => {
    const tr = e.target.closest("tr[data-i]"); if (!tr) return;
    opreste(); arata(+tr.dataset.i); v.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };
  arata(i);
  return { opreste };
}

function deschideRaport(p) {
  $("#dialog-titlu").textContent = `Raportul de dovezi: ${numeScurt(p.nume)}`;
  $("#dialog-sub").textContent = `Făcut pe ${zi(D.rezumat.exportat_la)} din etapele lunare și lista ATR. Îl puteți copia într-un dosar sau un e-mail.`;
  const m = modelParc(p), v2 = D.model?.v2?.parcuri?.[p.parc_id];
  const aziV2 = v2 ? v2.lunar[Object.keys(v2.lunar).sort().pop()] : null;
  const txtModel = (m || v2) ? [`- **Etapa de azi după model:** ${PRODUS[m?.etapa_azi || aziV2]}`,
    v2?.acuratete_lunara != null ? `- **Etapa lunară corectă (model v2, fără acest parc la antrenare):** ${fmt(v2.acuratete_lunara, 1)}% din luni` : "",
    v2 ? `- **Etapa dată de model, lună de lună:** ${Object.keys(v2.lunar).sort().map(l => `${l} ${PRODUS[v2.lunar[l]]}`).join("; ")}` : "",
    m?.eroare_defrisare_zile != null ? `- **Data defrișării:** ${zile(m.eroare_defrisare_zile)} față de verificarea manuală` : "",
    m?.eroare_panouri_zile != null ? `- **Data panourilor:** ${zile(m.eroare_panouri_zile)} față de verificarea manuală` : "",
    m?.eroare_mwp_proc != null ? `- **MWp:** mijlocul intervalului la ${proc(m.eroare_mwp_proc)} față de puterea publicată` : "",
    `- **Sursa:** ${v2 ? `etapa lunară din modelul v2 (${D.model.v2?.sursa || "–"})` : ""}${v2 && m ? "; " : ""}${m ? `${v2 ? "datele și MWp" : "cifrele"} din pipeline-ul v1, commit ${D.model.commit}` : ""}`].filter(Boolean).join("\n")
    : "_Modelul nu a rulat încă pe acest parc._";
  $("#dialog-text").textContent = (p.raport || "Raportul lipsește din pachet.").replace(/(## Stadiul prezis de pipeline\s*\n\s*)_Nicio înregistrare\._/, `$1${txtModel}`);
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
document.addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (!$("#dialog").hidden) return inchideDialog();
  if (!$("#paleta").hidden) return inchidePaleta();
  if (!$("#sertar").hidden) location.hash = $("#sertar-inchide").getAttribute("href").slice(1);
});

/* ---------- companii și ATR ---------- */
let atrPagina = 50;
function initAtr() {
  const jud = D.judete.features.map(f => f.properties).sort((a, b) => a.nume.localeCompare(b.nume, "ro"));
  $("#atr-judet").innerHTML += jud.map(j => `<option value="${esc(j.judet)}">${esc(j.nume)}</option>`).join("");
  const n = D.atr.filter(legat).length;
  $("#atr-stare").innerHTML = `<b>${fmt(n)} ATR-uri</b> sunt legate de parcuri pe care le urmărim din satelit. ` +
    `Pentru celelalte ${fmt(D.atr.length - n)}, lista oficială dă doar județul, nu și locul, așa că încă nu le putem pune pe hartă.`;
  for (const id of ["#atr-q", "#atr-judet", "#atr-legate"]) $(id).addEventListener("input", () => { atrPagina = 50; paginaAtr(); });
}
const legat = a => !!(D.parcDupaAtr[a.id] || a.detectie_id);
function peTeren(a) {
  const p = D.parcDupaAtr[a.id];
  if (p) return `<a href="#parc-${esc(p.parc_id)}">${etapa(p.stadiu_curent)} <span class="mic">vezi parcul</span></a>`;
  if (a.detectie_id) return esc(PRODUS[a.stadiu_produs] || "văzut din satelit");
  return '<span class="mic" title="Lista oficială dă doar județul, nu și locul parcului">loc nepublicat</span>';
}
function paginaAtr() {
  const q = norm($("#atr-q").value.trim()), cuiQ = q.replace(/^ro\s*/, "");
  const j = $("#atr-judet").value;
  const doarLegate = $("#atr-legate").checked;
  const rez = D.atr.filter(a => (!j || a.judet === j) && (!doarLegate || legat(a)) &&
    (!q || norm(a.titular).includes(q) || (a.cui && a.cui === cuiQ) || norm(a.numar).includes(q)))
    .sort((a, b) => legat(b) - legat(a));      // cele văzute din satelit primele, restul în ordinea listei
  const mw = rez.reduce((s, a) => s + (+a.mw || 0), 0);
  const legate = rez.filter(legat).length;
  $("#atr-rezumat").textContent = `${fmt(rez.length)} ${rez.length === 1 ? "ATR" : "ATR-uri"}, ${fmt(mw, mw < 100 ? 1 : 0)} MW${j ? " în " + numeJudet(j) : ""}` +
    (legate ? `. ${legate === 1 ? "Unul e legat" : legate + " sunt legate"} de un parc urmărit din satelit.` : ".");
  const cuiuri = [...new Set(rez.map(a => a.cui).filter(Boolean))];
  const cuiFirma = q && cuiuri.length === 1 ? cuiuri[0] : (/^\d{4,}$/.test(cuiQ) ? cuiQ : null);
  // parcurile firmei: cele cu CUI-ul ei și cele legate de unul dintre ATR-urile ei
  const parcuriFirma = cuiFirma ? [...new Set([...D.parcuri.filter(p => p.cui === cuiFirma),
    ...D.atr.filter(a => a.cui === cuiFirma).map(a => D.parcDupaAtr[a.id]).filter(Boolean)])] : [];
  if (cuiFirma && (rez.length || parcuriFirma.length)) {
    const a0 = rez.find(a => a.cui) || { titular: parcuriFirma[0].detinator, cui: cuiFirma };
    const jud = [...new Set([...rez.map(a => a.judet), ...parcuriFirma.map(p => p.judet)].map(numeJudet))];
    const listaParcuri = parcuriFirma.length
      ? `<ul class="parcuri-firma">${parcuriFirma.map(p => `<li><a href="#parc-${esc(p.parc_id)}">${esc(numeScurt(p.nume))}</a>
          <span class="mic">${esc(numeJudet(p.judet))} · ${fmt(p.mwp, 1)} MWp</span> ${etapa(p.stadiu_curent)}</li>`).join("")}</ul>`
      : '<span class="mic">niciun parc pe care să-l urmărim încă; locul ATR-urilor nu apare în lista oficială</span>';
    $("#atr-companie").innerHTML = `<div class="companie"><h2>${esc(a0.titular)}</h2>
      <dl class="fapte"><dt>CUI</dt><dd>${esc(a0.cui)}</dd>
      <dt>ATR-uri</dt><dd>${rez.length ? `${rez.length}, cu ${fmt(mw, 1)} MW în total` : '<span class="mic">niciunul în lista din 2026</span>'}</dd>
      <dt>Județe</dt><dd>${jud.map(esc).join(", ")}</dd>
      <dt>Parcuri</dt><dd>${listaParcuri}</dd></dl></div>`;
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

/* ---------- despre date ---------- */
function paginaDespre() {
  const r = D.rezumat;
  $("#v-despre").innerHTML = `<h1>Despre date</h1>
    <p class="lead">De unde vine fiecare număr din pagină.</p>
    <h2>Ce folosim</h2>
    <ul><li><b>Lista ATR-urilor</b> publicată de Guvern în 2026: ${fmt(r.nr_atr)} avize, ${fmt(r.mw_aprobat)} MW, ${fmt(r.nr_companii)} companii.
        Lista dă titularul, CUI-ul, puterea și județul, dar nu și locul exact.</li>
      <li><b>${r.nr_parcuri} parcuri solare</b> găsite și verificate de echipă; acestea sunt setul de adevăr cu care verificăm modelul. La ${r.nr_parcuri_lunare} dintre ele am notat etapa în fiecare lună,
        cu ID-ul imaginii pe care ne-am uitat.</li>
      <li><b>Imaginile</b> sunt chiar scenele Sentinel-2 din notițele noastre, decupate din arhiva publică Copernicus (10 m pe pixel).
        Pentru parcurile fără etape lunare am luat cea mai senină imagine din fiecare vară, 2022–2026.</li>
      <li><b>Contururile județelor</b>: geoBoundaries (CC BY 4.0).</li></ul>
    <h2>Limite</h2>
    <ul><li>Lista Guvernului nu dă locul exact al unui ATR. Legătura dintre un parc și ATR-ul lui o confirmăm de mână, cu sursa.</li>
      <li>Modelul a rulat pe 20 dintre parcuri. Detecția pe toată țara, pornind de la imagini, nu e încă făcută.</li></ul>
    ${D.model ? `<h2>Cât de bine merge modelul</h2>
    <ul>${D.model.v2 ? `<li>Etapa lunară (modelul v2) iese corectă în <b>${D.model.v2.medii.acuratete_lunara}%</b> din luni pe cele 9 parcuri verificate lună de lună, fiecare scorat cu un model antrenat fără el; 94% dacă acceptăm o toleranță de ±2 luni, cât e și incertitudinea etichetelor; peste 90% la ${esc(D.model.v2.medii.peste_90)} parcuri. Prima variantă, scorată o singură dată, avea ${D.model.v2.medii.prima_scorare}%, iar designul final a fost ales văzând scorurile, deci cifra e încă puțin optimistă. Pe 6 parcuri noi, etapa de azi e corectă la ${esc(D.model.v2.medii.parcuri_noi_corecte)}.</li>` : ""}
      <li>Pipeline-ul v1, înghețat pe 11 decembrie, avea <b>${D.model.medii.acuratete_lunara}%</b> pe aceleași parcuri (în eșantion) și <b>${D.model.medii.giurgiu_prima_scorare}%</b> pe un parc nou scorat o singură dată.</li>
      <li>Etapa de azi e corectă la <b>${esc(D.model.medii.etapa_azi_corecta)}</b> parcuri.</li>
      <li>Datele sunt încă grosiere: defrișarea iese în medie la ${D.model.medii.eroare_defrisare_zile} de zile, panourile la ${D.model.medii.eroare_panouri_zile} de zile de verificarea manuală.</li>
      <li>MWp e un interval. Cuprinde puterea publicată la ${esc(D.model.medii.mwp_in_interval)} parcuri și la ${esc(D.model.medii.mwp_osm)} parcuri OSM de test.</li></ul>
    <p class="mic">Sursa: ${esc(D.model.sursa)}.</p>` : ""}
    <p class="mic">Date actualizate pe ${esc(zi(r.exportat_la))}.</p>`;
}

/* ---------- căutarea rapidă (Cmd+K) ---------- */
let activ = 0;
function sugestii(text) {
  const box = $("#sugestii"), q = norm(text.trim());
  const grup = (t, xs, f) => xs.length ? `<div class="grup">${t}</div>` + xs.map(f).join("") : "";
  const rand = (href, titlu, sub, semn) => `<a href="${href}" role="option">${semn}<span class="r-text">${titlu}${sub ? `<small>${sub}</small>` : ""}</span></a>`;
  const gol = '<i class="punct gol"></i>';
  const pParc = p => rand(`#parc-${esc(p.parc_id)}`, esc(numeScurt(p.nume)), `${esc(numeJudet(p.judet))}${p.mwp ? " · " + fmt(p.mwp, 1) + " MWp" : ""} · ${esc(ETAPE[p.stadiu_curent]?.nume || "")}`,
    `<i class="punct" style="--c:${ETAPE[p.stadiu_curent]?.c || "var(--mut)"}"></i>`);
  if (q.length < 2) {
    const urm = D.parcuri.filter(p => p.stadii_adevar.length).sort((a, b) => (b.mwp || 0) - (a.mwp || 0)).slice(0, 5);
    box.innerHTML = grup("Parcuri urmărite lunar", urm, pParc) +
      grup("Pagini", [["#harta", "Harta"], ["#parcuri", "Parcurile verificate"], ["#atr", "Companii și ATR"], ["#despre", "Despre date"]],
        ([h, t]) => rand(h, t, "", gol));
  } else {
    const parcuri = D.parcuri.filter(p => norm(`${p.nume} ${p.detinator} ${p.uat} ${p.parc_id}`).includes(q)).slice(0, 5);
    const judete = D.judete.features.map(f => f.properties).filter(j => norm(j.nume).includes(q)).slice(0, 3);
    const locuri = [...ORASE, ...ORASE_EXTRA].map((o, k) => [...o, k]).filter(o => norm(o[0]).includes(q)).slice(0, 4);
    const comp = {};
    for (const a of D.atr) if (a.cui && (norm(a.titular).includes(q) || a.cui === q.replace(/^ro\s*/, ""))) {
      (comp[a.cui] ||= { titular: a.titular, cui: a.cui, mw: 0, n: 0 }).mw += +a.mw || 0; comp[a.cui].n++;
    }
    const companii = Object.values(comp).sort((a, b) => b.mw - a.mw).slice(0, 5);
    box.innerHTML = grup("Parcuri", parcuri, pParc) +
      grup("Firme", companii, c => rand(`#companie-${esc(c.cui)}`, esc(c.titular), `CUI ${esc(c.cui)} · ${c.n} ATR · ${fmt(c.mw)} MW`, gol)) +
      grup("Județe", judete, j => rand(`#judet-${esc(j.judet)}`, esc(j.nume), `${fmt(j.mw_aprobat)} MW aprobați`, gol)) +
      grup("Locuri", locuri, o => rand(`#loc-${o[3]}`, esc(o[0]), "zboară acolo pe hartă", gol)) ||
      `<div class="gol-text">Nu găsim nimic pentru „${esc(text)}”. Încercați o parte din nume sau CUI-ul fără RO.</div>`;
  }
  activ = 0; marcheaza();
}
function marcheaza() {
  const xs = $$("#sugestii a");
  xs.forEach((a, k) => a.setAttribute("aria-selected", k === activ));
  xs[activ]?.scrollIntoView({ block: "nearest" });
}
function deschidePaleta() {
  $("#paleta").hidden = false;
  $("#cauta").value = ""; sugestii("");
  $("#cauta").focus();
}
function inchidePaleta() { $("#paleta").hidden = true; }
$("#cauta-btn").onclick = deschidePaleta;
$("#cauta-harta").onclick = deschidePaleta;
if (!/Mac|iPhone|iPad/.test(navigator.platform)) $("#kbd").textContent = "Ctrl K";
document.addEventListener("keydown", e => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $("#paleta").hidden ? deschidePaleta() : inchidePaleta(); }
  else if (e.key === "/" && $("#paleta").hidden && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement?.tagName)) { e.preventDefault(); deschidePaleta(); }
});
$("#cauta").addEventListener("input", e => sugestii(e.target.value));
$("#cauta").addEventListener("keydown", e => {
  const n = $$("#sugestii a").length; if (!n) return;
  if (e.key === "ArrowDown") { e.preventDefault(); activ = (activ + 1) % n; marcheaza(); }
  else if (e.key === "ArrowUp") { e.preventDefault(); activ = (activ - 1 + n) % n; marcheaza(); }
});
$("#sugestii").addEventListener("mousemove", e => {
  const a = e.target.closest("a"); if (!a) return;
  const k = $$("#sugestii a").indexOf(a); if (k !== activ) { activ = k; marcheaza(); }
});
$("#sugestii").addEventListener("click", e => { if (e.target.closest("a")) inchidePaleta(); });
$("#paleta").addEventListener("click", e => { if (e.target.id === "paleta") inchidePaleta(); });
$("#f-cauta").addEventListener("submit", e => {
  e.preventDefault();
  const a = $$("#sugestii a")[activ];
  if (a) { location.hash = a.getAttribute("href").slice(1); inchidePaleta(); }
});

/* ---------- rutare ---------- */
function arataVedere(v) {
  $$(".vedere").forEach(s => { s.hidden = s.id !== "v-" + v; });
  document.body.classList.toggle("harta-activa", v === "harta");
  const meniu = v;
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
  if (h !== "harta" && !h.startsWith("judet-") && !h.startsWith("parc-") && !h.startsWith("loc-")) window.scrollTo(0, 0);
  const parc = h.match(/^parc-(.+)$/);
  $("#sertar").hidden = !parc;
  document.body.classList.toggle("cu-sertar", !!parc);
  if (!parc && parcSel) { parcSel = null; aplicaFiltre(); }
  if (parc) {
    arataVedere("harta");
    setTimeout(() => harta.invalidateSize(), 0);
    $("#v-parc").scrollTop = 0;
    fisaParc(parc[1]); return;
  }
  if (h === "parcuri") { arataVedere("parcuri"); paginaParcuri(); return; }
  if ((m = h.match(/^(atr|companie)(?:-(.+))?$/))) {
    arataVedere("atr");
    $("#atr-q").value = m[1] === "companie" ? m[2] || "" : "";
    $("#atr-judet").value = m[1] === "atr" && m[2] ? m[2] : "";
    atrPagina = 50; paginaAtr(); return;
  }
  if (h === "despre") { arataVedere("despre"); paginaDespre(); return; }
  arataVedere("harta");
  setTimeout(() => harta.invalidateSize(), 0);
  if ((m = h.match(/^loc-(\d+)$/))) {
    const o = [...ORASE, ...ORASE_EXTRA][+m[1]];
    deselecteazaJudet();
    if (o) setTimeout(() => harta.flyTo([o[1], o[2]], 10.5, { duration: .9 }), 50);
    return;
  }
  if ((m = h.match(/^judet-([A-Z]{1,2})$/))) selecteazaJudet(m[1]);
  else deselecteazaJudet();
}

(async () => {
  try {
    [D.rezumat, D.judete, D.parcuri, D.atr] = await Promise.all(["rezumat", "judete", "parcuri", "atr"].map(n => json(`json/${n}.json`)));
    D.geometrii = await json("json/geometrii.json").catch(() => ({}));
    D.model = await json("json/model_v1.json").catch(() => null);
  } catch (err) {
    $("#panou-filtre").innerHTML = `<h1>Datele nu s-au încărcat</h1><p class="lead">${esc(err.message)}</p>
      <p class="mic">Rulați <code>python backend/src/exporta_demo.py</code>, apoi reîncărcați pagina.</p>`;
    return;
  }
  // ATR-urile legate în setul de adevăr (validare/parcuri.csv)
  for (const a of D.atr) a.titular = curataTitular(a.titular);
  for (const p of D.parcuri) if (p.atr) p.atr.titular = curataTitular(p.atr.titular);
  for (const p of D.parcuri) if (p.atr?.id != null) D.parcDupaAtr[p.atr.id] = p;
  initHarta(); panouFiltre(); initAtr();
  window.addEventListener("hashchange", () => { inchideDialog(); ruta(); });
  ruta();
})();
}
