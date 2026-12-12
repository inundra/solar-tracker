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

const D = { model: null, rezumat: null, judete: null, parcuri: [], atr: [], imagini: {}, parcDupaAtr: {}, radar: null, palnie: null };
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
      <dt>Parcuri</dt><dd>${listaParcuri}</dd></dl>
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
const zileR = n => n === 1 ? "o zi" : `${fmt(n)} ${n >= 20 && (n % 100 === 0 || n % 100 >= 20) ? "de " : ""}zile`;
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
        text += ` · termenul CfD e încă înainte: mai sunt ${zileR(zileIntre(R.calculat_la, s.data))}`;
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
    ? `<div class="mic">PIF-ul din listă e depășit cu ${zileR(r.zile_depasire)}</div>`
    : `<div class="mic">depășit cu ${zileR(r.zile_depasire)}</div>`;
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
  if ((m = h.match(/^radar(?:-(depasit|cfd))?$/))) { arataVedere("radar"); paginaRadar(m[1]); return; }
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
