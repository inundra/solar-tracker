"""Descarcă parcurile solare deja construite din seturi deschise și le scrie în contractul de detecții (#39).

Folosire (din backend/; fișierele ies în backend/date_brute/cache/, unde le ia incarca_tot.py):
    python backend/src/descarca_construite.py osm                      # Overpass API, toată România
    python backend/src/descarca_construite.py tz-sam --din-ee          # Earth Engine (contul echipei Pipeline)
    python backend/src/descarca_construite.py tz-sam --fisier tzsam.geojson   # un export deja descărcat
apoi
    python backend/src/importa_detectii.py backend/date_brute/cache/osm_solar_romania.geojson --sursa osm
    python backend/src/importa_detectii.py backend/date_brute/cache/tz_sam_romania.geojson --sursa tz-sam

Surse și licențe:
- OSM: `power=plant` + `plant:source=solar` (și `generator:source=solar` cu `generator:method=photovoltaic` ca
  poligon de peste 1 ha), © contribuitorii OpenStreetMap, ODbL 1.0. Stadiul: `gata`, sau `santier` dacă are
  `construction=*` / `power=construction`. MW: `plant:output:electricity`.
- TZ-SAM (TransitionZero Solar Asset Mapper), CC BY-NC 4.0, atribuire obligatorie. În Earth Engine:
  projects/sat-io/open-datasets/TZERO/TZ-SOLAR-<trimestru>_ANALYSIS_POLYGONS, filtrat pe country = Romania.
  Stadiul: `gata`; `capacity_mw` → mwp_estimat; `constructed_before` → data_module.
Duplicatele dintre surse (IoU ≥ 0,3) le marchează importa_detectii.py; prioritatea e pipeline > tz-sam > osm.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from db import BACKEND

CACHE = BACKEND / "date_brute" / "cache"
OSM_IESIRE = CACHE / "osm_solar_romania.geojson"
TZSAM_IESIRE = CACHE / "tz_sam_romania.geojson"
OVERPASS = "https://overpass-api.de/api/interpreter"
TZSAM_TRIMESTRU = "2025Q3"
TZSAM_ASSET = "projects/sat-io/open-datasets/TZERO/TZ-SOLAR-{}_ANALYSIS_POLYGONS"

INTEROGARE_OSM = """
[out:json][timeout:300];
area["ISO3166-1"="RO"][admin_level=2]->.ro;
(
  nwr["power"="plant"]["plant:source"="solar"](area.ro);
  way["power"="generator"]["generator:source"="solar"]["generator:method"="photovoltaic"](area.ro);
  relation["power"="generator"]["generator:source"="solar"]["generator:method"="photovoltaic"](area.ro);
  nwr["power"="construction"]["construction"="plant"]["plant:source"="solar"](area.ro);
);
out tags geom;
"""


# --- geometrie fără dependențe ---

def aria_ha(inel: list[list[float]]) -> float:
    """Aria aproximativă (ha) a unui inel lon/lat, cu proiecție echirectangulară locală."""
    import math
    if len(inel) < 4:
        return 0.0
    lat0 = math.radians(sum(p[1] for p in inel) / len(inel))
    kx, ky = 111_320 * math.cos(lat0), 110_540
    s = sum((a[0] * kx) * (b[1] * ky) - (b[0] * kx) * (a[1] * ky) for a, b in zip(inel, inel[1:]))
    return abs(s) / 2 / 10_000


def inele_din_segmente(segmente: list[list[list[float]]]) -> list[list[list[float]]]:
    """Lipește way-urile unei relații (outer) în inele închise, după capete comune."""
    ramase = [list(s) for s in segmente if len(s) >= 2]
    inele = []
    while ramase:
        inel = ramase.pop(0)
        schimbat = True
        while inel[0] != inel[-1] and schimbat:
            schimbat = False
            for i, s in enumerate(ramase):
                if s[0] == inel[-1]:
                    inel += s[1:]
                elif s[-1] == inel[-1]:
                    inel += s[-2::-1]
                elif s[-1] == inel[0]:
                    inel = s[:-1] + inel
                elif s[0] == inel[0]:
                    inel = s[:0:-1] + inel
                else:
                    continue
                ramase.pop(i)
                schimbat = True
                break
        if inel[0] == inel[-1] and len(inel) >= 4:
            inele.append(inel)
    return inele


def geometrie_osm(el: dict) -> dict | None:
    pct = lambda g: [[round(p["lon"], 7), round(p["lat"], 7)] for p in g]  # noqa: E731
    if el["type"] == "way" and el.get("geometry"):
        inel = pct(el["geometry"])
        if inel[0] == inel[-1] and len(inel) >= 4:
            return {"type": "Polygon", "coordinates": [inel]}
        return None
    if el["type"] == "relation":
        exterioare = [pct(m["geometry"]) for m in el.get("members", [])
                      if m.get("type") == "way" and m.get("role") in ("outer", "") and m.get("geometry")]
        inele = inele_din_segmente(exterioare)
        if inele:
            return {"type": "MultiPolygon", "coordinates": [[i] for i in inele]}
    return None


def mw_din_text(v: str | None) -> float | None:
    """„12 MW”, „12.5 MWp”, „800 kW” → MW."""
    if not v:
        return None
    m = re.match(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*(k|m|g)?w", v.strip(), re.I)
    if not m:
        return None
    x = float(m.group(1).replace(",", "."))
    return round(x * {"k": 0.001, "m": 1, "g": 1000, None: 1e-6}[(m.group(2) or "").lower() or None], 3)


def din_osm(elemente: list[dict], min_ha: float = 1.0) -> list[dict]:
    features, vazute = [], set()
    for el in elemente:
        t = el.get("tags") or {}
        geom = geometrie_osm(el)
        if not geom:
            continue                      # noduri (fără contur) și way-uri deschise
        inele = [geom["coordinates"][0]] if geom["type"] == "Polygon" else [p[0] for p in geom["coordinates"]]
        ha = sum(aria_ha(i) for i in inele)
        if t.get("power") == "generator" and ha < min_ha:
            continue                      # panouri de acoperiș / rânduri mici
        did = f"osm-{el['type'][0]}{el['id']}"
        if did in vazute:
            continue
        vazute.add(did)
        in_constructie = t.get("power") == "construction" or "construction" in t or t.get("construction:power")
        mw = mw_din_text(t.get("plant:output:electricity") or t.get("generator:output:electricity"))
        nume = t.get("name") or t.get("operator") or ""
        features.append({"type": "Feature", "geometry": geom, "properties": {
            "detectie_id": did, "sursa": "osm", "stadiu_curent": "santier" if in_constructie else "gata",
            "uat": t.get("addr:city") or t.get("addr:village") or None, "mwp_estimat": mw,
            "data_stadiu": (t.get("start_date") or "")[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", t.get("start_date", "")) else None,
            "versiune_pipeline": f"osm-{date.today().isoformat()}",
            "nume": nume, "operator": t.get("operator"), "osm_tags": t,
        }})
    return features


def descarca_osm(url: str = OVERPASS) -> list[dict]:
    date_post = urllib.parse.urlencode({"data": INTEROGARE_OSM}).encode()
    cerere = urllib.request.Request(url, data=date_post, headers={"User-Agent": "mwitness-backend/0.3"})
    with urllib.request.urlopen(cerere, timeout=400) as r:
        return json.load(r)["elements"]


# --- TZ-SAM ---

def din_tzsam(features_in: list[dict], trimestru: str) -> list[dict]:
    iesire = []
    for f in features_in:
        p = f.get("properties") or {}
        if p.get("country") and str(p["country"]).lower() not in ("romania", "rou", "ro"):
            continue
        geom = f.get("geometry") or {}
        if geom.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        cid = p.get("cluster_id") or f.get("id")
        if cid is None:
            continue
        def zi(v):
            s = str(v or "")[:10]
            return s if re.match(r"^\d{4}-\d{2}-\d{2}$", s) else None
        cap = p.get("capacity_mw")
        iesire.append({"type": "Feature", "geometry": geom, "properties": {
            "detectie_id": f"tzsam-{cid}"[:64], "sursa": "tz-sam", "stadiu_curent": "gata",
            "mwp_estimat": round(float(cap), 3) if cap not in (None, "") else None,
            "data_module": zi(p.get("constructed_before")), "data_stadiu": zi(p.get("constructed_before")),
            "versiune_pipeline": f"tz-sam-{trimestru}",
            "constructed_after": zi(p.get("constructed_after")),
        }})
    return iesire


def descarca_tzsam_ee(trimestru: str, proiect: str | None) -> list[dict]:
    import ee  # pip install earthengine-api; autentificare: earthengine authenticate
    ee.Initialize(project=proiect) if proiect else ee.Initialize()
    fc = ee.FeatureCollection(TZSAM_ASSET.format(trimestru)).filter(ee.Filter.eq("country", "Romania"))
    return fc.getInfo()["features"]


def scrie(features: list[dict], cale: Path, sursa: str, licenta: str) -> None:
    cale.parent.mkdir(parents=True, exist_ok=True)
    obj = {"type": "FeatureCollection", "sursa": sursa, "licenta": licenta,
           "descarcat_la": date.today().isoformat(), "features": features}
    cale.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    mw = sum(f["properties"]["mwp_estimat"] or 0 for f in features)
    print(f"OK: {len(features)} parcuri ({mw:,.0f} MW declarați) → {cale}")


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="sursa", required=True)
    o = sub.add_parser("osm", help="OpenStreetMap, prin Overpass API")
    o.add_argument("--overpass", default=OVERPASS)
    o.add_argument("--din-json", type=Path, help="un răspuns Overpass (out geom) deja salvat, în loc de descărcare")
    o.add_argument("--min-ha", type=float, default=1.0, help="ignoră generatoarele mai mici de atât (implicit 1 ha)")
    o.add_argument("--iesire", type=Path, default=OSM_IESIRE)
    t = sub.add_parser("tz-sam", help="TransitionZero Solar Asset Mapper")
    g = t.add_mutually_exclusive_group(required=True)
    g.add_argument("--din-ee", action="store_true", help="citește din Earth Engine (cere earthengine-api)")
    g.add_argument("--fisier", type=Path, help="un GeoJSON exportat din TZ-SAM")
    t.add_argument("--trimestru", default=TZSAM_TRIMESTRU)
    t.add_argument("--proiect-ee", help="proiectul Google Cloud pentru Earth Engine")
    t.add_argument("--iesire", type=Path, default=TZSAM_IESIRE)
    args = p.parse_args(argv)

    if args.sursa == "osm":
        elemente = (json.loads(args.din_json.read_text(encoding="utf-8"))["elements"] if args.din_json
                    else descarca_osm(args.overpass))
        scrie(din_osm(elemente, args.min_ha), args.iesire, "OpenStreetMap (Overpass API)",
              "© contribuitorii OpenStreetMap, ODbL 1.0")
    else:
        brute = (descarca_tzsam_ee(args.trimestru, args.proiect_ee) if args.din_ee
                 else json.loads(args.fisier.read_text(encoding="utf-8"))["features"])
        scrie(din_tzsam(brute, args.trimestru), args.iesire, f"TransitionZero Solar Asset Mapper {args.trimestru}",
              "CC BY-NC 4.0, TransitionZero")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
