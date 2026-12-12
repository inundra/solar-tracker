"""Decupaje Sentinel-2 (culori reale) pentru fișa fiecărui parc din demo.

Pentru parcurile cu stadii lunare în setul de adevăr se ia exact imaginea citată de validator în
stadii_adevar (id_imagine), deci banda lunară și poza sunt aceeași dovadă. Pentru celelalte parcuri
se ia cea mai senină scenă de vară din fiecare an (2022–2026), ca „înainte” și „după”.

Sursa: arhiva publică Sentinel-2 L2A COG de pe AWS (s3://sentinel-cogs, Element 84), fără cont.
Se citește doar fereastra din jurul parcului din TCI.tif (10 m), nu scena întreagă.

    python backend/src/imagini_sentinel.py               # toate parcurile
    python backend/src/imagini_sentinel.py DB-001 GJ-001 # doar acestea

Scrie backend/date_brute/cache/imagini/<parc_id>/<aaaa-ll-zz>.jpg și index.json; exporta_demo.py le pune în pachetul web.
Imaginile Sentinel-2 sunt date Copernicus (licență liberă, cu mențiunea sursei).
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import mgrs
import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.windows import from_bounds

sys.path.insert(0, str(Path(__file__).resolve().parent))
from db import BACKEND, conecteaza  # noqa: E402

BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
PREFIX = "sentinel-s2-l2a-cogs"
IESIRE = BACKEND / "date_brute" / "cache" / "imagini"
ANI_VARA = range(2022, 2027)
LUNI_VARA = (6, 7, 8, 9)
MARGINE_M = 350      # cât teren în jurul gardului
LATURA_MIN_M = 1600  # decupaj minim, ca parcurile mici să nu fie doar câțiva pixeli
# parcuri mari fără contur în bază: latura decupajului, ca să încapă tot parcul (măsurată pe imagine)
LATURA_PARC = {"DB-003": 3000, "GR-004": 2400, "OT-001": 2000, "SM-001": 2800}

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "3")
ca = Path.home() / ".ccr" / "ca-bundle.crt"
if ca.exists():
    os.environ.setdefault("CURL_CA_BUNDLE", str(ca))


def tile_mgrs(lat: float, lon: float, zona: int | None = None) -> str:
    """Tile-ul Sentinel-2 (ex. 35TLK). Cu `zona`, tile-ul din zona UTM vecină (tile-urile se suprapun la margine)."""
    if zona is None:
        return mgrs.MGRS().toMGRS(lat, lon, MGRSPrecision=0)
    x, y = Transformer.from_crs(4326, 32600 + zona, always_xy=True).transform(lon, lat)
    coloane = ("ABCDEFGH", "JKLMNPQR", "STUVWXYZ")[(zona - 1) % 3]
    randuri = "ABCDEFGHJKLMNPQRSTUV"
    rand = randuri[(int(y // 100000) + (5 if zona % 2 == 0 else 0)) % 20]
    banda = mgrs.MGRS().toMGRS(lat, lon, MGRSPrecision=0)[2]
    return f"{zona}{banda}{coloane[int(x // 100000) - 1]}{rand}"


def scene_din_luna(tile: str, an: int, luna: int) -> list[str]:
    """Directoarele scenelor dintr-o lună (ex. S2B_35TLK_20240105_0_L2A)."""
    zona, banda, patrat = tile[:2], tile[2], tile[3:]
    url = f"{BUCKET}/?list-type=2&delimiter=/&prefix={PREFIX}/{int(zona)}/{banda}/{patrat}/{an}/{luna}/"
    with urllib.request.urlopen(url, timeout=60) as r:
        xml = ET.fromstring(r.read())
    ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
    return [p.text for p in xml.findall("s3:CommonPrefixes/s3:Prefix", ns)]


def nori_scena(prefix: str) -> float:
    nume = prefix.rstrip("/").rsplit("/", 1)[1]
    try:
        with urllib.request.urlopen(f"{BUCKET}/{prefix}{nume}.json", timeout=60) as r:
            return float(json.load(r)["properties"].get("eo:cloud_cover", 100))
    except Exception:
        return 100.0


def citeste(prefix: str, cadru: dict) -> tuple[np.ndarray, float] | None:
    """Fereastra din TCI.tif; întoarce (rgb, fracție pixeli inutilizabili: nori sau fără date)."""
    try:
        with rasterio.open(f"{BUCKET}/{prefix}TCI.tif") as src:
            if src.crs.to_epsg() != cadru["epsg"]:
                return None
            w = from_bounds(*cadru["bbox"], transform=src.transform)
            rgb = src.read(window=w, boundless=True, fill_value=0, out_shape=(3, cadru["h"], cadru["w"]))
    except Exception as e:  # o scenă stricată nu oprește restul
        print(f"  ! {prefix}: {e}", file=sys.stderr)
        return None
    rgb = np.moveaxis(rgb, 0, -1)
    gol = (rgb.sum(axis=2) == 0)
    nor = (rgb.min(axis=2) > 170)
    return rgb, float((gol | nor).mean())


def cadru_parc(p: dict, zona: int | None = None, tile: str | None = None) -> dict:
    tile = tile or tile_mgrs(p["lat"], p["lon"], zona)
    epsg = 32600 + int(tile[:2])
    tr = Transformer.from_crs(4326, epsg, always_xy=True)
    inele = p["poligon"] or [[[p["lon"], p["lat"]]]]
    xs, ys = zip(*(tr.transform(x, y) for inel in inele for x, y in inel))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    lat = max(max(xs) - min(xs), max(ys) - min(ys)) + 2 * MARGINE_M
    lat = max(lat, LATURA_MIN_M, LATURA_PARC.get(p["parc_id"], 0))
    lat = round(lat / 20) * 20
    bbox = (cx - lat / 2, cy - lat / 2, cx + lat / 2, cy + lat / 2)
    n = int(lat / 10)
    contur = []
    if p["poligon"]:
        for inel in p["poligon"]:
            contur.append([[round((x - bbox[0]) / 10, 1), round((bbox[3] - y) / 10, 1)]
                           for x, y in (tr.transform(*pt) for pt in inel)])
    return {"tile": tile, "epsg": epsg, "bbox": bbox, "w": n, "h": n, "latura_m": lat, "contur": contur}


def salveaza(rgb: np.ndarray, cale: Path) -> None:
    v = np.clip(rgb.astype(np.float32) * 1.35, 0, 255) ** 0.92 * (255 / 255 ** 0.92)
    Image.fromarray(v.astype(np.uint8)).save(cale, quality=86, optimize=True)


def cadre_adevar(p: dict, cadru: dict) -> list[dict]:
    """Imaginea citată de validator pentru fiecare lună (stadii_adevar.id_imagine)."""
    cadre = []
    for s in p["stadii"]:
        m = re.match(r"(S2[ABC])_MSIL2A_(\d{8})T\d+_R\d+_T(\d\d[A-Z]{3})_", s["id_imagine"] or "")
        if not m:
            continue
        sat, data, tile = m.groups()
        if tile != cadru["tile"]:
            continue
        an, luna = int(data[:4]), int(data[4:6])
        cand = [x for x in scene_din_luna(tile, an, luna) if f"/{sat}_{tile}_{data}_" in x]
        cel_mai_bun = None
        for prefix in cand:
            r = citeste(prefix, cadru)
            if r and (cel_mai_bun is None or r[1] < cel_mai_bun[1][1]):
                cel_mai_bun = (prefix, r)
        if cel_mai_bun:
            cadre.append({"luna": s["luna"], "data": f"{data[:4]}-{data[4:6]}-{data[6:]}", "stadiu": s["stadiu"],
                          "id_imagine": s["id_imagine"], "rgb": cel_mai_bun[1][0], "inutilizabil": cel_mai_bun[1][1]})
    return cadre


def cadre_vara(p: dict, cadru: dict) -> list[dict]:
    """Cea mai senină scenă de vară din fiecare an."""
    cadre = []
    for an in ANI_VARA:
        cand = []
        for luna in LUNI_VARA:
            cand += scene_din_luna(cadru["tile"], an, luna)
        cand = sorted(cand, key=nori_scena)[:14]
        cel_mai_bun = None
        for prefix in cand:
            r = citeste(prefix, cadru)
            if r and (cel_mai_bun is None or r[1] < cel_mai_bun[1][1]):
                cel_mai_bun = (prefix, r)
            if cel_mai_bun and cel_mai_bun[1][1] < 0.01:
                break
        # parcul poate cădea în partea fără date a tile-ului (marginea orbitei): atunci anul se sare
        if cel_mai_bun and cel_mai_bun[1][1] < 0.3:
            nume = cel_mai_bun[0].rstrip("/").rsplit("/", 1)[1]
            data = re.search(r"_(\d{8})_", nume).group(1)
            cadre.append({"luna": f"{data[:4]}-{data[4:6]}", "data": f"{data[:4]}-{data[4:6]}-{data[6:]}",
                          "stadiu": None, "id_imagine": nume, "rgb": cel_mai_bun[1][0],
                          "inutilizabil": cel_mai_bun[1][1]})
    return cadre


def proceseaza(p: dict) -> str:
    cadru = cadru_parc(p)
    cadre = cadre_adevar(p, cadru) if p["stadii"] else cadre_vara(p, cadru)
    if not cadre and not p["stadii"]:  # parc la marginea zonei UTM: tile-ul din zona vecină
        try:
            vecin = cadru_parc(p, int(cadru["tile"][:2]) - 1)
            cadre, cadru = cadre_vara(p, vecin), vecin
        except IndexError:  # punctul nu e în acoperirea zonei vecine
            pass
    if not cadre and not p["stadii"]:  # tile-ul de dedesubt (tile-urile se suprapun ~10 km)
        vecin = cadru_parc(p, tile=tile_mgrs(p["lat"] - 0.1, p["lon"]))
        if vecin["tile"] != cadru["tile"]:
            cadre, cadru = cadre_vara(p, vecin), vecin
    dosar = IESIRE / p["parc_id"]
    dosar.mkdir(parents=True, exist_ok=True)
    index = []
    for c in cadre:
        fisier = f"{c['data']}.jpg"
        salveaza(c["rgb"], dosar / fisier)
        index.append({k: c[k] for k in ("luna", "data", "stadiu", "id_imagine")} |
                     {"fisier": fisier, "inutilizabil": round(c["inutilizabil"], 3)})
    meta = {"parc_id": p["parc_id"], "tile": cadru["tile"], "latura_m": cadru["latura_m"],
            "px": cadru["w"], "contur": cadru["contur"],
            "tip": "adevar" if p["stadii"] else "vara", "cadre": index,
            "sursa": "Copernicus Sentinel-2 L2A (ESA), arhiva COG de pe AWS (Element 84)"}
    (dosar / "index.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"{p['parc_id']}: {len(index)} cadre ({meta['tip']}, {cadru['tile']}, {cadru['latura_m']} m)"


def parcuri(ids: list[str]) -> list[dict]:
    with conecteaza() as conn:
        rows = conn.execute(
            "SELECT parc_id, ST_Y(geom), ST_X(geom), ST_AsGeoJSON(poligon)::json FROM parcuri"
            " WHERE (cardinality(%s::text[]) = 0 OR parc_id = ANY(%s)) ORDER BY parc_id", (ids, ids)).fetchall()
        rez = []
        for pid, lat, lon, poli in rows:
            stadii = conn.execute(
                "SELECT to_char(luna, 'YYYY-MM'), stadiu, id_imagine FROM stadii_adevar"
                " WHERE parc_id = %s AND sursa_imagine = 'sentinel-2' ORDER BY luna", (pid,)).fetchall()
            inele = [inel for poligon in poli["coordinates"] for inel in poligon[:1]] if poli else None
            rez.append({"parc_id": pid, "lat": lat, "lon": lon, "poligon": inele,
                        "stadii": [{"luna": a, "stadiu": b, "id_imagine": c} for a, b, c in stadii]})
    return rez


def main(argv: list[str]) -> int:
    lista = parcuri([a.upper() for a in argv])
    with ThreadPoolExecutor(max_workers=6) as ex:
        for linie in ex.map(proceseaza, lista):
            print(linie, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
