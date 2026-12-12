"""Per-pixel panel mask over a year of clear leaf-on scenes -> panel area for MWp (step 1a, after P12).

Each scene is classified with the site's held-out classifier (classify.for_site, as in extract); a pixel is panel
if it is classed panel in >= panel_mask.min_share of its clear scenes and has >= panel_mask.min_obs of them.
Panels stay panels all year; dark ground, wet fields and crops flip, so they drop out of the vote.
Scenes = the clear S2 obs of the extract cache (same ones the stage logic sees). One getInfo per site.
data/panelmask/<site>.json   panel_ha, scenes used, classifier parks, params hash
CLI: python -m src.panelmask --site titu | --all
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

MASK_DIR = Path(__file__).resolve().parents[1] / "data" / "panelmask"
log = logging.getLogger(__name__)


def window(df: pd.DataFrame, p: dict, since: str | None = None) -> list[str]:
    """system_index of the clear leaf-on S2 scenes (mwp.area_months) in the panel_mask.months_back months up to
    the newest one, oldest first; with `since` (the modules date), none before it: a park built during the
    window has no panels in its early scenes, so they outvote them (Isalnita, P12e)."""
    o = df[(df["sensor"] == "S2") & df["obs"].astype(bool) & df["date"].dt.month.isin(p["mwp"]["area_months"])]
    if since is not None:  # floor: too few scenes since modules -> latest min_obs scenes (Isalnita, ON1)
        late = o[o["date"] >= pd.Timestamp(since)]
        n = p["panel_mask"]["min_obs"]
        o = late if late["date"].nunique() >= n else o[o["date"].isin(sorted(o["date"].unique())[-n:])]
    if o.empty:
        return []
    o = o[o["date"] > o["date"].max() - pd.DateOffset(months=p["panel_mask"]["months_back"])]
    # every tile of a date: a tile-edge park needs both (Lazuri 11 vs 43 ha); make() votes once per date on the tiles mean
    return o.sort_values(["date", "system_index"]).drop_duplicates("system_index")["system_index"].tolist()


def by_tile(scenes: list[str]) -> list[list[str]]:
    """Scene ids grouped by MGRS tile (system:index ends with it), in first-seen order."""
    out: dict[str, list[str]] = {}
    for sid in scenes:
        out.setdefault(sid.rsplit("_", 1)[-1], []).append(sid)
    return list(out.values())


def by_date(scenes: list[str]) -> list[list[str]]:
    """Scene ids grouped by datatake (system:index starts with the sensing time), in order."""
    out: dict[str, list[str]] = {}
    for sid in scenes:
        out.setdefault(sid.split("_")[0], []).append(sid)
    return list(out.values())


def area_ha(res: dict | None, p: dict) -> float | None:
    """Panel area, or None when there is no mask or EE matched fewer than panel_mask.min_obs scenes."""
    if not res or res.get("n_matched", 0) < p["panel_mask"]["min_obs"]:
        return None
    return float(res["panel_ha"])


def make(site: dict, scenes: list[str], p: dict, clf=None, panel: int | None = None, aoi=None) -> dict:
    """{panel_ha, scenes, n_matched}: one getInfo. clf defaults to the site's held-out classifier; panel is the
    class value clf gives panels (default: the 4-class index; 1 for the P16 binary detector).
    Area summed on the first scene's 10 m UTM grid, as extract does per scene."""
    import ee

    tiles = by_tile(scenes)
    if len(tiles) > 1:  # ON6: one request per tile (both in one exceed EE memory at Teius), keep the larger:
        # a tile's own atmospheric correction can hide panels from the detector (Teius 15 vs 52 ha)
        res = [make(site, g, p, clf, panel, aoi) for g in tiles]
        best = max(res, key=lambda r: r["panel_ha"] or 0)
        return {**best, "scenes": scenes, "per_tile_ha": [r["panel_ha"] for r in res]}
    if clf is None:
        clf, _ = classify.for_site(site["id"], p)
    if clf is None:
        raise ValueError(f"no classifier for {site['id']}: no labelled parks besides it")
    aoi, pm = aoi or sites.aoi(site), p["panel_mask"]  # aoi: an ee.Geometry instead of the sites.yaml outline (P16 test parks)
    panel = p["classifier"]["classes"].index("panel") if panel is None else panel

    def votes(img):
        clear = img.select("cs_cdf").gte(p["s2"]["clear_threshold"])
        is_panel = s2.features(img, p).classify(clf).eq(panel)
        return is_panel.rename("panel").addBands(ee.Image(1).rename("clear")).updateMask(clear)

    col = s2.collection(aoi, p["start_date"], "2100-01-01").filter(ee.Filter.inList("system:index", scenes))
    # ON2: one vote per date on the mean of its tiles: a tile-edge park needs both tiles, and two tiles of one datatake
    # classify differently (own atmospheric correction: Stalpu 2 25 vs 39 ha), so neither is preferred
    days = ee.ImageCollection([col.filter(ee.Filter.inList("system:index", g)).mean() for g in by_date(scenes)])
    v = days.map(votes).sum()  # per pixel: dates classed panel, clear dates
    ok = v.select("clear").gte(pm["min_obs"]).And(v.select("panel").divide(v.select("clear")).gte(pm["min_share"]))
    crs = col.first().select("B4").projection()
    ha = ok.unmask(0).multiply(ee.Image.pixelArea()).divide(1e4).reduceRegion(
        ee.Reducer.sum(), aoi, p["s2"]["scale_m"], crs=crs, maxPixels=1e9).values().get(0)
    out = ee.Dictionary({"panel_ha": ha, "n_matched": col.size()}).getInfo()
    return {"panel_ha": out["panel_ha"], "n_matched": out["n_matched"], "scenes": scenes}


def save(res: dict, site_id: str, mask_dir: Path = MASK_DIR) -> Path:
    mask_dir.mkdir(parents=True, exist_ok=True)
    path = mask_dir / f"{site_id}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return path


def load(site_id: str, mask_dir: Path = MASK_DIR) -> dict | None:
    path = mask_dir / f"{site_id}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def for_mwp(site_id: str, scored_id: str, p: dict, base: Path = MASK_DIR.parent / "p16" / "panelmask") -> dict | None:
    """Mask whose area feeds the MWp of `scored_id` (mwp.area_mask). p16: the scored park's own mask from `base`
    (made without its own labels); other parks' masks from base/without_<scored_id> when that folder exists
    (`osmpanels mask --site X --without <scored_id>`), so the calibration never saw the scored park's labels.
    A mask missing from that folder is None (park dropped). No folder: base masks, which saw the scored park's
    labels if it has any (today Tismana 1/2, Rovinari: no reported MWp, so nothing scored on them)."""
    if p["mwp"]["area_mask"] == "rf4":
        return load(site_id)
    leak_free = base / f"without_{scored_id}"
    return load(site_id, leak_free if site_id != scored_id and leak_free.is_dir() else base)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="src.panelmask")
    who = ap.add_mutually_exclusive_group(required=True)
    who.add_argument("--site")
    who.add_argument("--all", action="store_true")
    args = ap.parse_args(argv)
    try:
        todo = sites.load_all() if args.all else [sites.get(args.site)]
        project = ee_client.init()
    except (KeyError, RuntimeError) as e:
        raise SystemExit(str(e))
    p = params.load()
    path = setup_logging("panelmask")
    log.info("log=%s params_hash=%s ee_project=%s panel_mask=%s months=%s", path, params.hash_(), project,
             p["panel_mask"], p["mwp"]["area_months"])
    failed = []
    for site in todo:
        try:
            df, _ = extract.load(site["id"])
            clf, trained_on = classify.for_site(site["id"], p)
            scenes = window(df, p)
            res = make(site, scenes, p, clf)
            res.update({"site_id": site["id"], "classifier_trained_on": trained_on, "params_hash": params.hash_(),
                        "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
            out = save(res, site["id"])
            log.info("%s: panel %.2f ha (area used: %s) from %d scenes (EE matched %d) %s..%s, classifier trained on %s -> %s",
                     site["id"], res["panel_ha"], area_ha(res, p), len(scenes), res["n_matched"], scenes[:1], scenes[-1:],
                     trained_on, out)
        except Exception:  # one failing park must not stop the others
            log.exception("%s failed", site["id"])
            failed.append(site["id"])
    if failed:
        raise SystemExit(f"failed: {failed}")


if __name__ == "__main__":
    main()
