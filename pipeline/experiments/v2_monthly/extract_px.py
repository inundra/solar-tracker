"""Per-pixel stacks for the v2 model (P29 round 5): for every clear scene already kept in data/v2_aws/<site>.csv,
store NDVI, B11, blue/red and the clear mask of each AOI pixel -> data/v2_aws/px/<site>.npz (float16).
Usage: python extract_px.py <site> ...   (V2_EXTRA=<folder> adds the fresh-test parks, cache under fresh/)
"""
import concurrent.futures as cf
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import geometry_mask
from shapely.geometry import mapping, shape
from shapely.ops import transform as shp_transform

import extract_aws as ex

PX = ex.OUT / "px"


def run(site_id, s, csv):
    geom = shape(s["geometry"]) if isinstance(s["geometry"], dict) else shape({"type": "Polygon", "coordinates": s["geometry"]})
    zone, band, sq, t = ex.tile_of(geom, site_id)
    tr = Transformer.from_crs(4326, 32600 + int(zone), always_xy=True).transform
    g = shp_transform(tr, geom)
    if s.get("buffer_m"):
        g = g.buffer(s["buffer_m"])
    minx, miny, maxx, maxy = g.bounds
    minx, miny = np.floor(minx / 10) * 10, np.floor(miny / 10) * 10
    maxx, maxy = np.ceil(maxx / 10) * 10, np.ceil(maxy / 10) * 10
    shp = (int((maxy - miny) / 10), int((maxx - minx) / 10))
    aff = rasterio.transform.from_bounds(minx, miny, maxx, maxy, shp[1], shp[0])
    m = geometry_mask([mapping(g)], out_shape=shp, transform=aff, invert=True)
    df = pd.read_csv(csv)
    df = df[df["kept"] == 1].sort_values("date").reset_index(drop=True)
    bounds = (minx, miny, maxx, maxy)

    def one(i):
        name = df.loc[i, "scene"]
        d = df.loc[i, "date"]
        pre = f"sentinel-s2-l2a-cogs/{int(zone)}/{band}/{sq}/{d[:4]}/{int(d[5:7])}/{name}/"
        base = f"/vsicurl/{ex.BUCKET}/{pre}"
        try:
            scl = ex.read(base + "SCL.tif", bounds, shp)[m]
            b = {k: ex.read(base + f"{k}.tif", bounds, shp)[m] / 10000.0 for k in ["B02", "B04", "B08", "B11"]}
        except Exception as e:  # noqa: BLE001
            print("  fail", name, str(e)[:60], flush=True)
            return i, None
        clear = np.isin(scl, [4, 5, 6])
        ndvi = (b["B08"] - b["B04"]) / (b["B08"] + b["B04"] + 1e-6)
        br = b["B02"] / (b["B04"] + 1e-6)
        out = np.stack([ndvi, b["B11"], br]).astype("float16")
        out[:, ~clear] = np.nan
        return i, out

    arr = np.full((len(df), 3, int(m.sum())), np.nan, dtype="float16")
    with cf.ThreadPoolExecutor(16) as exr:
        for i, o in exr.map(one, range(len(df))):
            if o is not None:
                arr[i] = o
    PX.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(PX / f"{site_id}.npz", x=arr, dates=df["date"].values.astype(str))
    print(site_id, "px done", arr.shape, flush=True)


if __name__ == "__main__":
    S = ex.sites()
    if os.environ.get("V2_EXTRA"):
        S.update(ex.extra_sites(os.environ["V2_EXTRA"]))
    for sid in sys.argv[1:]:
        if (PX / f"{sid}.npz").exists():
            print(sid, "cached")
            continue
        csv = ex.OUT / f"{sid}.csv"
        if not csv.exists():
            csv = ex.OUT / "fresh" / f"{sid}.csv"
        run(sid, S[sid], csv)
