"""Contact sheet per park: clearest S2 scene per month 2023-2026 (TCI), AOI outline in red. For blind stage labelling.
Usage: python contact_sheet.py <site_id> ...  -> sheets/<site_id>.png
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds
from shapely.geometry import mapping, shape
from shapely.ops import transform as shp_transform

import extract_aws as ex

OUT = ex.PIPE / "data" / "v2_aws" / "sheets"
THUMB = 150


def sheet(sid, s):
    df = pd.read_csv(ex.OUT / f"{sid}.csv")
    df = df[df["kept"] == 1].copy()
    df["luna"] = df["date"].str[:7]
    best = df.sort_values("clear_frac", ascending=False).groupby("luna").head(1).set_index("luna")
    geom = shape({"type": "Polygon", "coordinates": s["geometry"]})
    zone, band, sq, t = ex.tile_of(geom, sid)
    tr = Transformer.from_crs(4326, 32600 + int(zone), always_xy=True).transform
    g = shp_transform(tr, geom)
    minx, miny, maxx, maxy = g.buffer(300).bounds
    side = max(maxx - minx, maxy - miny)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    b = (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2)
    n = int(side / 10)
    aff = rasterio.transform.from_bounds(*b, n, n)
    m = geometry_mask([mapping(g)], out_shape=(n, n), transform=aff, invert=True)
    edge = m ^ np.roll(m, 1, 0) | m ^ np.roll(m, 1, 1)
    months = [f"{y}-{mm:02d}" for y in ex.YEARS for mm in range(1, 13)]
    W = Image.new("RGB", (12 * (THUMB + 4), len(ex.YEARS) * (THUMB + 18)), "white")
    d = ImageDraw.Draw(W)
    for i, lu in enumerate(months):
        x, y = (i % 12) * (THUMB + 4), (i // 12) * (THUMB + 18)
        d.text((x + 2, y + 1), lu, fill="black")
        if lu not in best.index:
            continue
        url = f"/vsicurl/{ex.BUCKET}/sentinel-s2-l2a-cogs/{int(zone)}/{band}/{sq}/{lu[:4]}/{int(lu[5:])}/{best.loc[lu, 'scene']}/TCI.tif"
        try:
            with rasterio.open(url) as src:
                w = from_bounds(*b, transform=src.transform)
                a = src.read(window=w, out_shape=(3, n, n), boundless=True)
        except Exception as e:  # noqa: BLE001
            print(sid, lu, e)
            continue
        a = np.transpose(a, (1, 2, 0)).astype(float)
        a = np.clip(a * 1.6, 0, 255).astype("uint8")
        a[edge] = [255, 0, 0]
        im = Image.fromarray(a).resize((THUMB, THUMB))
        W.paste(im, (x, y + 14))
        d.text((x + 80, y + 1), best.loc[lu, "date"][8:], fill="gray")
    OUT.mkdir(exist_ok=True)
    W.save(OUT / f"{sid}.png")
    print(sid, "sheet ok")


if __name__ == "__main__":
    S = ex.sites()
    for sid in sys.argv[1:]:
        sheet(sid, S[sid])
