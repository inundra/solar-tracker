"""Relieful României pentru harta din demo, fără internet la rulare.

Citește modelul digital de elevație Copernicus GLO-90 din arhiva publică de pe AWS
(copernicus-dem-90m, licență Copernicus, gratuit), face umbrirea reliefului și scrie
backend/web/app/harta/relief.png, deja proiectat în Web Mercator, ca Leaflet să-l pună
ca imagine peste hartă (backend/web/app/harta/relief.json are colțurile).

Rulare: python backend/src/relief_romania.py   (nu cere baza de date)
"""
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from PIL import Image

LAT0, LAT1, LON0, LON1 = 43.0, 49.0, 19.0, 31.0   # puțin mai larg decât țara
PAS = 0.005                                       # grade pe pixel la citire (~450 m)
LATIME = 2400                                     # pixeli în imaginea finală
IESIRE = Path(__file__).resolve().parents[1] / "web" / "app" / "harta"
URL = ("https://copernicus-dem-90m.s3.amazonaws.com/Copernicus_DSM_COG_30_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM/"
       "Copernicus_DSM_COG_30_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM.tif")


def mozaic():
    n = round(1 / PAS)
    h, w = round((LAT1 - LAT0) / PAS), round((LON1 - LON0) / PAS)
    dem = np.zeros((h, w), dtype=np.float32)   # 0 = mare sau lipsă
    for lat in range(int(LAT0), int(LAT1)):
        for lon in range(int(LON0), int(LON1)):
            url = URL.format(ns="N", lat=lat, ew="E", lon=lon)
            try:
                with rasterio.open(url) as src:
                    bloc = src.read(1, out_shape=(n, n), resampling=Resampling.average)
            except Exception:
                continue   # nu există dală peste mare
            r0 = round((LAT1 - lat - 1) / PAS)
            c0 = round((lon - LON0) / PAS)
            dem[r0:r0 + n, c0:c0 + n] = np.nan_to_num(bloc, nan=0)
            print(f"N{lat} E{lon:03d}", flush=True)
    return dem


def umbrire(dem):
    # pantă și orientare în metri; soarele din nord-vest, 45° deasupra orizontului
    dy = PAS * 111_320
    dx = dy * np.cos(np.radians(np.linspace(LAT1, LAT0, dem.shape[0])))[:, None]
    gy, gx = np.gradient(dem * 6.0)              # relieful exagerat de 6 ori, ca să se vadă la scara țării
    gx, gy = gx / dx, gy / dy
    panta = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    az, alt = math.radians(315), math.radians(45)
    return np.clip(np.sin(alt) * np.cos(panta) + np.cos(alt) * np.sin(panta) * np.cos(az - aspect), 0, 1)


def spre_mercator(img):
    # rândurile sunt egale în latitudine; Leaflet întinde imaginea liniar în Mercator, deci le redistribuim
    y = lambda la: math.log(math.tan(math.pi / 4 + math.radians(la) / 2))
    y0, y1 = y(LAT0), y(LAT1)
    h_out = round(LATIME * (y1 - y0) / math.radians(LON1 - LON0))
    lat_rand = [math.degrees(2 * math.atan(math.exp(y1 - (y1 - y0) * (i + .5) / h_out)) - math.pi / 2) for i in range(h_out)]
    idx = np.clip(((LAT1 - np.array(lat_rand)) / PAS).astype(int), 0, img.shape[0] - 1)
    col = np.clip((np.arange(LATIME) + .5) * img.shape[1] / LATIME, 0, img.shape[1] - 1).astype(int)
    return img[idx][:, col]


def main():
    IESIRE.mkdir(parents=True, exist_ok=True)
    cache = Path('/tmp/dem_ro.npy')
    dem = np.load(cache) if cache.exists() else mozaic()
    np.save(cache, dem)
    lumina = umbrire(dem)
    apa = dem <= 0.5
    # tonuri închise, ca restul interfeței: umbrele aproape negre, versanții luminați gri închis
    gri = 12 + 46 * lumina ** 1.6 + np.sqrt(np.clip(dem / 2000, 0, 1)) * 22
    rgb = np.stack([gri, gri + 1, gri + 3], axis=-1)
    rgb[apa] = (10, 14, 20)
    rgb = spre_mercator(rgb.astype(np.uint8))
    Image.fromarray(rgb).save(IESIRE / "relief.png", optimize=True)
    (IESIRE / "relief.json").write_text(json.dumps({
        "colturi": [[LAT0, LON0], [LAT1, LON1]],
        "sursa": "Copernicus GLO-90 DEM (ESA, licență Copernicus), umbrire MWitness",
    }, ensure_ascii=False))
    print("scris", IESIRE / "relief.png", rgb.shape)


if __name__ == "__main__":
    main()
