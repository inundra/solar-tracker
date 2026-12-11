"""Fundalul din satelit al hărții: un mozaic Sentinel-2 de vară peste România, fără internet la rulare.

Pentru fiecare tile Sentinel-2 (MGRS) care atinge țara alege scenele de vară cu cea mai multă imagine utilă și face mediana lor pe pixel (fără nori)
din arhiva publică COG de pe AWS, citește imaginea în culori naturale (TCI) la rezoluție redusă și o
proiectează în Web Mercator. Scrie backend/web/app/harta/satelit.webp și satelit.json (colțurile).

Rulare: python backend/src/mozaic_romania.py   (nu cere baza de date; durează câteva minute)
"""
import json
import math
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import mgrs
import numpy as np
import rasterio
from PIL import Image
from rasterio.enums import Resampling
from rasterio.transform import from_bounds
from rasterio.warp import reproject

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
ca = Path.home() / ".ccr" / "ca-bundle.crt"
if ca.exists():
    os.environ.setdefault("CURL_CA_BUNDLE", str(ca))

BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
PREFIX = "sentinel-s2-l2a-cogs"
LAT0, LAT1, LON0, LON1 = 43.4, 48.5, 20.0, 30.0
REZ = 250                      # metri Mercator pe pixel
ANI = (2025, 2024, 2023)
LUNI = (7, 8, 6, 9, 5)
APP = Path(__file__).resolve().parents[1] / "web" / "app"
IESIRE = APP / "harta"


def merc(lat, lon):
    return lon * 20037508.34 / 180, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * 6378137


def in_romania():
    """Puncte la 0,25° care cad într-un județ (test punct-în-poligon, fără shapely)."""
    jud = json.loads((APP / "json" / "judete.json").read_text())
    inele = []
    for f in jud["features"]:
        g = f["geometry"]
        if g["type"] == "Polygon":
            inele.append(g["coordinates"][0])
        elif g["type"] == "MultiPolygon":
            inele += [p[0] for p in g["coordinates"]]

    def contine(x, y, inel):
        c = False
        for (x1, y1), (x2, y2) in zip(inel, inel[1:]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c

    pts = []
    for la in np.arange(LAT0, LAT1, 0.25):
        for lo in np.arange(LON0, LON1, 0.25):
            if any(contine(lo, la, i) for i in inele):
                pts.append((la, lo))
    return pts


def scene(tile, an, luna):
    zona, banda, patrat = tile[:2], tile[2], tile[3:]
    url = f"{BUCKET}/?list-type=2&delimiter=/&prefix={PREFIX}/{int(zona)}/{banda}/{patrat}/{an}/{luna}/"
    with urllib.request.urlopen(url, timeout=60) as r:
        xml = ET.fromstring(r.read())
    ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
    return [p.text for p in xml.findall("s3:CommonPrefixes/s3:Prefix", ns)]


def acoperire(prefix):
    """Cât din scenă e imagine utilă: pixeli cu date și fără nori albi (citit dintr-o prezentare 1/64, rapid).
    Metadatele de nori din arhivă nu sunt de încredere: multe scene au 0% nori și 97% fără date."""
    try:
        with rasterio.open(f"{BUCKET}/{prefix}TCI.tif") as src:
            d = src.read(out_shape=(3, src.height // 64, src.width // 64), resampling=Resampling.average)
        s = d.sum(axis=0)
        return float(((s > 0) & (s < 600)).mean())
    except Exception:
        return 0.0


def cele_mai_senine(tile, n=6):
    """Cele mai bune n scene de vară după acoperirea utilă; din ele se face mediana pe pixel, fără nori."""
    from concurrent.futures import ThreadPoolExecutor
    cand = []
    for an in ANI:
        for luna in LUNI:
            try:
                cand += scene(tile, an, luna)
            except Exception:
                pass
    with ThreadPoolExecutor(8) as ex:
        scoruri = list(ex.map(acoperire, cand))
    return [c for v, c in sorted(zip(scoruri, cand), reverse=True) if v > 0.3][:n]


def tile_zona(lat, lon, zona):
    """Tile-ul din zona UTM vecină: la granița dintre zonele 34 și 35, ESA nu produce tile-urile de margine."""
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, 32600 + zona, always_xy=True).transform(lon, lat)
    coloane = ("ABCDEFGH", "JKLMNPQR", "STUVWXYZ")[(zona - 1) % 3]
    randuri = "ABCDEFGHJKLMNPQRSTUV"
    rand = randuri[(int(y // 100000) + (5 if zona % 2 == 0 else 0)) % 20]
    banda = mgrs.MGRS().toMGRS(lat, lon, MGRSPrecision=0)[2]
    return f"{zona}{banda}{coloane[int(x // 100000) - 1]}{rand}"


def main():
    IESIRE.mkdir(parents=True, exist_ok=True)
    tiles = set()
    for la, lo in in_romania():
        tiles.add(mgrs.MGRS().toMGRS(la, lo, MGRSPrecision=0))
        if 22.5 < lo < 25.5:
            tiles.add(tile_zona(la, lo, 34 if lo >= 24 else 35))
    tiles = sorted(tiles)
    print(len(tiles), "tile-uri", flush=True)
    x0, y0 = merc(LAT0, LON0)
    x1, y1 = merc(LAT1, LON1)
    w, h = round((x1 - x0) / REZ), round((y1 - y0) / REZ)
    dst_tr = from_bounds(x0, y0, x1, y1, w, h)
    canvas = np.zeros((3, h, w), dtype=np.uint8)
    def una(t):
        rez = []
        for s in cele_mai_senine(t):
            with rasterio.open(f"{BUCKET}/{s}TCI.tif") as src:
                f = 16
                data = src.read(out_shape=(3, src.height // f, src.width // f), resampling=Resampling.average)
                tr = src.transform * src.transform.scale(src.width / data.shape[2], src.height / data.shape[1])
                rez.append((data, tr, src.crs))
        return t, t, rez

    # scenele se aleg și se citesc în paralel; lipirea pe pânză se face pe rând, cea mai senină câștigă golurile
    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(12) as ex:
        for fut in as_completed([ex.submit(una, t) for t in tiles]):
            try:
                t, s, r = fut.result()
            except Exception as e:
                print("eroare", e, file=sys.stderr, flush=True)
                continue
            if not r:
                print(t, "fără scenă", flush=True)
                continue
            stiva = []
            for data, tr, crs in r:
                tmp = np.zeros_like(canvas)
                for b in range(3):
                    reproject(data[b], tmp[b], src_transform=tr, src_crs=crs, dst_transform=dst_tr,
                              dst_crs="EPSG:3857", resampling=Resampling.bilinear, src_nodata=0, dst_nodata=0)
                stiva.append(tmp)
            # mediana pe pixel peste scenele fără nori; tile-urile se suprapun, primul venit rămâne
            acop = np.any([x.sum(axis=0) > 0 for x in stiva], axis=0) & (canvas.sum(axis=0) == 0)
            if acop.any():
                rr, cc = np.where(acop)
                r0, r1, c0, c1 = rr.min(), rr.max() + 1, cc.min(), cc.max() + 1
                S = np.stack([x[:, r0:r1, c0:c1] for x in stiva]).astype(np.float32)
                suma = S.sum(axis=1, keepdims=True)
                S[np.broadcast_to((suma == 0) | (suma > 600), S.shape)] = np.nan
                with np.errstate(all="ignore"):
                    med = np.nanmedian(S, axis=0)
                ok = ~np.isnan(med).any(axis=0) & acop[r0:r1, c0:c1]
                sub = canvas[:, r0:r1, c0:c1]
                sub[:, ok] = med[:, ok].astype(np.uint8)
            print(t, len(r), "scene", flush=True)
    rgb = np.moveaxis(canvas, 0, -1).astype(np.float32)
    rgb = np.clip(rgb * 1.25, 0, 255) ** 0.9 * (255 / 255 ** 0.9)
    # unde nu e nicio scenă, imaginea e transparentă și se vede relieful de dedesubt
    alfa = (canvas.sum(axis=0) > 0).astype(np.uint8) * 255
    rgba = np.dstack([rgb.astype(np.uint8), alfa])
    Image.fromarray(rgba, "RGBA").save(IESIRE / "satelit.webp", quality=80, method=6)
    (IESIRE / "satelit.json").write_text(json.dumps({
        "colturi": [[LAT0, LON0], [LAT1, LON1]], "tiles": tiles,
        "sursa": "Copernicus Sentinel-2 L2A (ESA), vara 2025/2024, arhiva COG de pe AWS (Element 84)"}, ensure_ascii=False))
    print("scris", IESIRE / "satelit.webp", (w, h))


if __name__ == "__main__":
    main()
