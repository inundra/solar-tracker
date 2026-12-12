"""Per-pixel change zone: where the park changed, so stage dates are not diluted by the rest of the outline (P12 B).

For each leaf-on season (mwp.area_months) every clear scene is classified with the site's held-out classifier
(classify.for_site), one scene per date. A pixel is vegetated that summer if classed vegetation in >=
panel_mask.min_share of its clear scenes, given >= panel_mask.min_obs of them; fewer -> unknown that summer.
Changed in year Y: vegetated in every known summer before Y (at least one), not vegetated in Y and in every known
summer after it (it lasts, as stage.lasting). The zone = changed pixels as polygons with their change year;
zones under panel_mask.min_obs pixels are dropped. One getInfo per site.
data/changezone/<site>.geojson   FeatureCollection (EPSG:4326), properties year + count (pixels)
CLI: python -m src.changezone --site titu | --all
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src import classify, ee_client, extract, params, s2, sites
from src.log import setup_logging

ZONE_DIR = Path(__file__).resolve().parents[1] / "data" / "changezone"
log = logging.getLogger(__name__)


def seasons(df: pd.DataFrame, p: dict) -> dict[int, list[str]]:
    """{year: system_index of its clear leaf-on S2 scenes, one per date}, years in order."""
    o = df[(df["sensor"] == "S2") & df["obs"].astype(bool) & df["date"].dt.month.isin(p["mwp"]["area_months"])]
    o = o.sort_values(["date", "system_index"]).drop_duplicates("date")
    return {int(y): g["system_index"].tolist() for y, g in o.groupby(o["date"].dt.year)}


def make(site: dict, by_year: dict[int, list[str]], p: dict, clf=None) -> dict:
    """GeoJSON FeatureCollection of the changed pixels (one getInfo)."""
    import ee

    if clf is None:
        clf, _ = classify.for_site(site["id"], p)
    if clf is None:
        raise ValueError(f"no classifier for {site['id']}: no labelled parks besides it")
    aoi, pm = sites.aoi(site), p["panel_mask"]
    veg = p["classifier"]["classes"].index("vegetation")
    years = sorted(by_year)
    col = s2.collection(aoi, p["start_date"], "2100-01-01")

    def votes(img):
        clear = img.select("cs_cdf").gte(p["s2"]["clear_threshold"])
        is_veg = s2.features(img, p).classify(clf).eq(veg)
        return is_veg.rename("veg").addBands(ee.Image(1).rename("clear")).updateMask(clear)

    def summer(ids):  # 1 vegetated, 0 not, -1 unknown (too few clear scenes)
        v = col.filter(ee.Filter.inList("system:index", ids)).map(votes).sum().unmask(0)
        known = v.select("clear").gte(pm["min_obs"])
        is_veg = v.select("veg").divide(v.select("clear").max(1)).gte(pm["min_share"])
        return ee.Image(-1).where(known, is_veg).int()

    u = {y: summer(by_year[y]) for y in years}  # builds the graph only, nothing fetched
    change = ee.Image(0).int()
    for i, y in enumerate(years[1:], 1):
        before, after = years[:i], years[i:]
        ok = u[y].eq(0)
        for b in before:
            ok = ok.And(u[b].neq(0))
        ok = ok.And(ee.Image.cat([u[b].eq(1) for b in before]).reduce(ee.Reducer.max()))
        for a in after:
            ok = ok.And(u[a].neq(1))
        change = change.where(change.eq(0).And(ok), y)
    crs = col.filter(ee.Filter.inList("system:index", by_year[years[0]])).first().select("B4").projection()
    zone = change.updateMask(change.gt(0)).rename("year")
    fc = zone.reduceToVectors(geometry=aoi, crs=crs, scale=p["s2"]["scale_m"], geometryType="polygon",
                              labelProperty="year", reducer=ee.Reducer.countEvery(), maxPixels=1e9)
    out = fc.map(lambda f: f.transform("EPSG:4326", 1)).getInfo()
    if sum(f["properties"].get("count", 0) for f in out["features"]) < pm["min_obs"]:
        out["features"] = []
    return {"type": "FeatureCollection", "features": out["features"]}


def polygons(fc: dict | None) -> list:
    """Every polygon of the zone: reduceToVectors gives Polygon and MultiPolygon features (MultiPolygons were dropped
    until 2026-12-11, 60-91% of each park's zone area)."""
    out = []
    for f in (fc or {}).get("features", []):
        g = f["geometry"]
        out += [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []
    return out


def area_ha(fc: dict | None) -> float:
    """Zone area from its pixel counts (10 m pixels)."""
    return sum(f["properties"].get("count", 0) for f in (fc or {}).get("features", [])) / 100


def geometry(fc: dict | None):
    """ee.Geometry of the zone, or None when there is none."""
    polys = polygons(fc)
    if not polys:
        return None
    import ee

    # planar: painted geodesic, some zones filled most of the AOI (Isalnita 310 ha for a 22.5 ha zone, 2026-12-11)
    return ee.Geometry.MultiPolygon(polys, None, False)


def save(fc: dict, site_id: str, zone_dir: Path = ZONE_DIR) -> Path:
    zone_dir.mkdir(parents=True, exist_ok=True)
    path = zone_dir / f"{site_id}.geojson"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fc, f, ensure_ascii=False)
    return path


def load(site_id: str, zone_dir: Path = ZONE_DIR) -> dict | None:
    path = zone_dir / f"{site_id}.geojson"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="src.changezone")
    who = ap.add_mutually_exclusive_group(required=True)
    who.add_argument("--site")
    who.add_argument("--all", action="store_true")
    args = ap.parse_args(argv)
    try:
        todo = sites.load() if args.all else [sites.get(args.site)]
        project = ee_client.init()
    except (KeyError, RuntimeError) as e:
        raise SystemExit(str(e))
    p = params.load()
    path = setup_logging("changezone")
    log.info("log=%s params_hash=%s ee_project=%s panel_mask=%s months=%s", path, params.hash_(), project,
             p["panel_mask"], p["mwp"]["area_months"])
    failed = []
    for site in todo:
        try:
            df, _ = extract.load(site["id"])
            clf, trained_on = classify.for_site(site["id"], p)
            by_year = seasons(df, p)
            fc = make(site, by_year, p, clf)
            fc.update({"site_id": site["id"], "classifier_trained_on": trained_on, "params_hash": params.hash_(),
                       "scenes_per_year": {y: len(v) for y, v in by_year.items()},
                       "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
            out = save(fc, site["id"])
            ha = {}
            for f in fc["features"]:
                y = f["properties"]["year"]
                ha[y] = round(ha.get(y, 0) + f["properties"]["count"] * 0.01, 1)  # 10 m pixel = 0.01 ha
            log.info("%s: change zone %d polygons, ha by year %s, scenes/year %s -> %s", site["id"],
                     len(fc["features"]), ha, fc["scenes_per_year"], out)
        except Exception:  # one failing park must not stop the others
            log.exception("%s failed", site["id"])
            failed.append(site["id"])
    if failed:
        raise SystemExit(f"failed: {failed}")


if __name__ == "__main__":
    main()
