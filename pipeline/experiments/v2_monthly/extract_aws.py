"""Per-scene S2 L2A features over each park AOI, from the public AWS bucket sentinel-cogs (no Earth Engine).

Usage: python extract_aws.py <site_id> [<site_id> ...]   -> cache/<site_id>.csv
Cloud mask: SCL (clear = 4 vegetation, 5 bare, 6 water, 11 snow excluded). Scene kept if >= 80% of AOI pixels clear.
"""
import concurrent.futures as cf
import os
import re
import sys
import urllib.request
from pathlib import Path

import mgrs
import numpy as np
import pandas as pd
import rasterio
import yaml
from pyproj import Transformer
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds
from shapely.geometry import shape, mapping
from shapely.ops import transform as shp_transform

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "4")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "2")
os.environ.setdefault("CURL_CA_BUNDLE", os.path.expanduser("~/.ccr/ca-bundle.crt"))

BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
PIPE = Path(__file__).resolve().parents[2]
SITES = PIPE / "config" / "sites.yaml"
OUT = PIPE / "data" / "v2_aws"
YEARS = [2023, 2024, 2025, 2026]
RING_M = (200, 1000)  # annulus outside the AOI, for weather / drought reference
MIN_CLEAR = 0.8


def sites():
    d = yaml.safe_load(open(SITES, encoding="utf-8"))
    return {s["id"]: s for s in (d["sites"] if isinstance(d, dict) else d)}


# S2 tile names differ from the plain MGRS square near zone / band edges (checked by listing the bucket)
TILE_OVERRIDE = {"lazuri": "34UFU", "studina": "34TGP"}


def tile_of(geom, site_id=None):
    c = geom.centroid
    t = TILE_OVERRIDE.get(site_id) or mgrs.MGRS().toMGRS(c.y, c.x, MGRSPrecision=0)
    return t[:2], t[2], t[3:5], t


def list_scenes(zone, band, sq, year, month):
    pre = f"sentinel-s2-l2a-cogs/{int(zone)}/{band}/{sq}/{year}/{month}/"
    url = f"{BUCKET}/?list-type=2&prefix={pre}&delimiter=/"
    xml = urllib.request.urlopen(url, timeout=60).read().decode()
    return [p for p in re.findall(r"<Prefix>([^<]*)</Prefix>", xml) if p != pre]


def dedupe(prefixes):
    best = {}
    for p in prefixes:
        name = p.rstrip("/").split("/")[-1]  # S2A_35TLK_20260703_1_L2A
        _, _, date, n, _ = name.split("_")
        key = (name[:3], date)
        if key not in best or int(n) > best[key][0]:
            best[key] = (int(n), p)
    return [v[1] for v in best.values()]


def read(url, win_bounds, shape_):
    with rasterio.open(url) as src:
        w = from_bounds(*win_bounds, transform=src.transform)
        return src.read(1, window=w, out_shape=shape_, boundless=True, fill_value=0,
                        resampling=rasterio.enums.Resampling.nearest).astype("float32")


def stats(prefix, aoi_mask, ring_mask, bounds, shp):
    base = f"/vsicurl/{BUCKET}/{prefix}"
    scl = read(base + "SCL.tif", bounds, shp)
    valid = scl > 0
    clear = np.isin(scl, [4, 5, 6])
    n_aoi = (aoi_mask & valid).sum()
    if n_aoi < 0.9 * aoi_mask.sum():
        return None  # tile edge / no data
    cf_aoi = (clear & aoi_mask).sum() / max(aoi_mask.sum(), 1)
    if cf_aoi < MIN_CLEAR:
        return {"clear_frac": float(cf_aoi), "kept": 0}
    b = {k: read(base + f"{k}.tif", bounds, shp) / 10000.0 for k in ["B02", "B03", "B04", "B08", "B11", "B12"]}
    # sentinel-cogs items carry earthsearch:boa_offset_applied = true: DN / 10000 is reflectance
    ndvi = (b["B08"] - b["B04"]) / (b["B08"] + b["B04"] + 1e-6)
    ndbi = (b["B11"] - b["B08"]) / (b["B11"] + b["B08"] + 1e-6)
    bsi = ((b["B11"] + b["B04"]) - (b["B08"] + b["B02"])) / ((b["B11"] + b["B04"]) + (b["B08"] + b["B02"]) + 1e-6)
    bright = (b["B02"] + b["B03"] + b["B04"] + b["B08"] + b["B11"] + b["B12"]) / 6
    blue_red = b["B02"] / (b["B04"] + 1e-6)
    m = aoi_mask & clear
    r = ring_mask & clear
    row = {"clear_frac": float(cf_aoi), "kept": 1}
    for name, arr in [("ndvi", ndvi), ("ndbi", ndbi), ("bsi", bsi), ("bright", bright), ("blue_red", blue_red),
                      ("b08", b["B08"]), ("b11", b["B11"]), ("b12", b["B12"]), ("b02", b["B02"])]:
        v = arr[m]
        for q in (10, 25, 50, 75, 90):
            row[f"{name}_p{q}"] = float(np.percentile(v, q))
        row[f"{name}_sd"] = float(v.std())
        if r.sum() > 50:
            row[f"ring_{name}_p50"] = float(np.median(arr[r]))
    v_ndvi = ndvi[m]
    row["frac_ndvi_lt02"] = float((v_ndvi < 0.2).mean())
    row["frac_ndvi_lt03"] = float((v_ndvi < 0.3).mean())
    # crude panel-like spectrum: low NDVI, dark in SWIR relative to bare soil, blue >= red
    panel = (ndvi < 0.3) & (b["B11"] < 0.22) & (blue_red > 0.85) & (bright < 0.15)
    row["frac_panel_like"] = float(panel[m].mean())
    soil = (ndvi < 0.25) & (bsi > 0.05) & (b["B11"] > 0.2)
    row["frac_bare_like"] = float(soil[m].mean())
    return row


def run(site_id, s):
    geom = shape({"type": "Polygon", "coordinates": s["geometry"]}) if not isinstance(s["geometry"], dict) else shape(s["geometry"])
    zone, band, sq, t = tile_of(geom, site_id)
    epsg = 32600 + int(zone)
    tr = Transformer.from_crs(4326, epsg, always_xy=True).transform
    g = shp_transform(tr, geom)
    if s.get("buffer_m"):
        g = g.buffer(s["buffer_m"])  # panel outlines -> fence + buffer, like config/sites.yaml
    ring = g.buffer(RING_M[1]).difference(g.buffer(RING_M[0]))
    minx, miny, maxx, maxy = g.buffer(RING_M[1] + 50).bounds
    minx, miny = np.floor(minx / 10) * 10, np.floor(miny / 10) * 10
    maxx, maxy = np.ceil(maxx / 10) * 10, np.ceil(maxy / 10) * 10
    shp = (int((maxy - miny) / 10), int((maxx - minx) / 10))
    aff = rasterio.transform.from_bounds(minx, miny, maxx, maxy, shp[1], shp[0])
    aoi_mask = geometry_mask([mapping(g)], out_shape=shp, transform=aff, invert=True)
    ring_mask = geometry_mask([mapping(ring)], out_shape=shp, transform=aff, invert=True)
    prefixes = []
    for y in YEARS:
        for mth in range(1, 13):
            prefixes += dedupe(list_scenes(zone, band, sq, y, mth))
    print(site_id, t, len(prefixes), "scenes, aoi px", int(aoi_mask.sum()), flush=True)
    rows = []

    def one(p):
        name = p.rstrip("/").split("/")[-1]
        try:
            st = stats(p, aoi_mask, ring_mask, (minx, miny, maxx, maxy), shp)
        except Exception as e:  # noqa: BLE001
            print("  fail", name, str(e)[:80], flush=True)
            return None
        if st is None:
            return None
        st.update({"site_id": site_id, "scene": name, "date": pd.to_datetime(name.split("_")[2]).date().isoformat(),
                   "tile": t})
        return st

    with cf.ThreadPoolExecutor(16) as ex:
        for r in ex.map(one, prefixes):
            if r:
                rows.append(r)
    df = pd.DataFrame(rows).sort_values("date")
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT / f"{site_id}.csv", index=False)
    print(site_id, "done", len(df), "rows,", int(df["kept"].sum()), "clear", flush=True)


def extra_sites(folder):
    """Fresh test parks: <folder>/<PARC-ID>.geojson panel outlines (backend contururi), buffered 200 m."""
    import json
    out = {}
    for f in sorted(Path(folder).glob("*.geojson")):
        d = json.load(open(f, encoding="utf-8"))
        geom = d["features"][0]["geometry"] if "features" in d else d["geometry"]
        out["x_" + f.stem.replace("-", "").lower()] = {"geometry": geom, "buffer_m": 200}
    return out


if __name__ == "__main__":
    S = sites()
    if os.environ.get("V2_EXTRA"):
        S.update(extra_sites(os.environ["V2_EXTRA"]))
    for sid in sys.argv[1:]:
        if (OUT / f"{sid}.csv").exists():
            print(sid, "cached")
            continue
        run(sid, S[sid])
