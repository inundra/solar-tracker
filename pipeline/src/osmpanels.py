"""P16: binary panel detector trained on OSM solar parks in Romania, none of them in sites.yaml.

Labels come from OSM outlines, not from people: points inside an outline (off its edge) are panel, points in a ring
around it (other OSM solar polygons removed) are not. Sampled on the least cloudy summer-2026 scenes, closest to the
OSM snapshot, so a mapped park is built. Its masks give the MWp panel area (`mwp.area_mask: p16`, since 2026-12-10); `evaluate` compares it with today's 4-class RF on our
hand-labelled points (labels/<site>.geojson), each park scored by models that never saw it.

CLI (run with the project venv; EE work one park per command, see LOG):
  python -m src.osmpanels select --osm data/p16/osm_solar_romania.geojson   -> labels/osm_parks.geojson
  python -m src.osmpanels sample --park osm-w123                            -> data/p16/samples/osm-w123.csv
  python -m src.osmpanels sample --hand titu                                -> data/p16/hand/titu.csv
  python -m src.osmpanels evaluate                                          -> per-park table in the log
  python -m src.osmpanels mask --site titu [--without isalnita]             -> data/p16/panelmask/[without_isalnita/]titu.json
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import random
from pathlib import Path

import numpy as np
import pandas as pd

from src import classify, ee_client, extract, labels, mwp, panelmask, params, s2, sites, stage
from src.log import setup_logging

PARKS = labels.DIR / "osm_parks.geojson"
TEST_PARKS = Path(__file__).resolve().parents[1] / "checks" / "osm_test_parks.geojson"  # scoring only, never trained on
DATA = Path(__file__).resolve().parents[1] / "data" / "p16"
ATTRIBUTION = "© OpenStreetMap contributors, ODbL 1.0 (Overpass, power=plant/generator solar)"
log = logging.getLogger(__name__)


def with_ratios(p: dict) -> dict:
    """params for P16 runs: classifier.ratios = osm_panels.ratios. Production (classifier.ratios) stays as set."""
    return {**p, "classifier": {**p["classifier"], "ratios": p["osm_panels"]["ratios"]}}


def rings(geom: dict) -> list[list[list[float]]]:
    """Outer rings of a Polygon / MultiPolygon."""
    return [geom["coordinates"][0]] if geom["type"] == "Polygon" else [p[0] for p in geom["coordinates"]]


def ring_ha(ring: list[list[float]]) -> float:
    """Area of a lon/lat ring, local equirectangular projection (parks are a few km across)."""
    lat0 = math.radians(sum(pt[1] for pt in ring) / len(ring))
    kx, ky = 111_320 * math.cos(lat0), 110_540
    s = sum(a[0] * kx * b[1] * ky - b[0] * kx * a[1] * ky for a, b in zip(ring, ring[1:]))
    return abs(s) / 2 / 1e4


def centroid(rs: list[list[list[float]]]) -> tuple[float, float]:
    pts = [pt for r in rs for pt in r]
    return sum(pt[0] for pt in pts) / len(pts), sum(pt[1] for pt in pts) / len(pts)


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110.54)


def shortlist(features: list[dict], site_list: list[dict], p: dict) -> list[dict]:
    """Finished OSM parks in the size range, far from every sites.yaml park; properties {osm_id, ha, name}, by id."""
    o = p["osm_panels"]
    near = [centroid([s["geometry"][0]]) for s in site_list]
    out = []
    for f in features:
        pr = f["properties"]
        if pr.get("stadiu_curent") != "gata":
            continue
        rs = rings(f["geometry"])
        ha, c = sum(ring_ha(r) for r in rs), centroid(rs)
        if o["min_ha"] <= ha <= o["max_ha"] and all(km(c, s) >= o["min_km_from_sites"] for s in near):
            out.append({"type": "Feature", "geometry": f["geometry"],
                        "properties": {"osm_id": pr["detectie_id"], "ha": round(ha, 1), "name": pr.get("nume") or ""}})
    return sorted(out, key=lambda f: f["properties"]["osm_id"])


def pick(cands: list[dict], p: dict) -> list[dict]:
    """n_parks of the shortlist, chosen with the global seed; order of the input doesn't matter."""
    cands = sorted(cands, key=lambda f: f["properties"]["osm_id"])
    chosen = random.Random(p["seed"]).sample(cands, min(p["osm_panels"]["n_parks"], len(cands)))
    return sorted(chosen, key=lambda f: f["properties"]["osm_id"])


def mark(chosen: list[dict], p: dict) -> list[dict]:
    """role 'train', or 'exclude' for parks in osm_panels.drop (still kept out of the other parks' rings)."""
    for c in chosen:
        c["properties"]["role"] = "exclude" if c["properties"]["osm_id"] in p["osm_panels"]["drop"] else "train"
    return chosen


def neighbours(features: list[dict], chosen: list[dict], p: dict) -> list[dict]:
    """Every other OSM solar polygon (any size or stage) within neighbour_km of a chosen park, role 'exclude':
    sample() keeps them out of the not-panel ring."""
    ids = {c["properties"]["osm_id"] for c in chosen}
    cs = [centroid(rings(c["geometry"])) for c in chosen]
    out = []
    for f in features:
        fid = f["properties"]["detectie_id"]
        if fid not in ids and any(km(centroid(rings(f["geometry"])), c) < p["osm_panels"]["neighbour_km"] for c in cs):
            out.append({"type": "Feature", "geometry": f["geometry"], "properties": {"osm_id": fid, "role": "exclude"}})
    return sorted(out, key=lambda f: f["properties"]["osm_id"])


def test_parks(features: list[dict], site_list: list[dict], used: list[dict], p: dict) -> list[dict]:
    """MWp test set: shortlisted parks (as for training) with an OSM MW tag, not in labels/osm_parks.geojson and at
    least min_km_from_sites from every training park; properties {osm_id, ha, mw, name}, by id."""
    ids = {f["properties"]["osm_id"] for f in used}
    train = [centroid(rings(f["geometry"])) for f in used if f["properties"]["role"] == "train"]
    by_id = {f["properties"]["detectie_id"]: f for f in features}
    out = []
    for f in shortlist(features, site_list, p):
        pr = f["properties"]
        mw = by_id[pr["osm_id"]]["properties"].get("mwp_estimat")
        c = centroid(rings(f["geometry"]))
        if mw and pr["osm_id"] not in ids and all(km(c, t) >= p["osm_panels"]["min_km_from_sites"] for t in train):
            out.append({**f, "properties": {**pr, "mw": mw}})
    return out


def score(areas: dict, mw: dict, cal_areas: dict, cal_mw: dict, p: dict) -> pd.DataFrame:
    """Pure: MWp interval per test park from the density of the calibration parks (as production does), vs the
    OSM MW tag: inside the interval, mid error."""
    t = pd.DataFrame([{"site_id": k, "panel_area_ha": v, "reported_mwp": cal_mw[k]} for k, v in cal_areas.items()])
    rows = []
    for k, a in sorted(areas.items()):
        e = mwp.estimate(k, a, t, p)
        if e is None:
            rows.append({"park": k, "area_ha": a, "mw": mw[k]})
            continue
        lo, hi = e["mwp"]["low"], e["mwp"]["high"]
        rows.append({"park": k, "area_ha": a, "mw": mw[k], "mwp_low": lo, "mwp_high": hi,
                     "within": lo <= mw[k] <= hi, "mid_rel_error": ((lo + hi) / 2 - mw[k]) / mw[k]})
    return pd.DataFrame(rows)


def load_parks(path: Path = PARKS) -> list[dict]:
    """All features of labels/osm_parks.geojson: role 'train' (chosen parks) and 'exclude' (their neighbours)."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)["features"]


def sample_park(park: dict, others: list[dict], p: dict):
    """ee.FeatureCollection of features at panel (cls 1) / not-panel (cls 0) points on the park's scenes."""
    import ee

    o, th = p["osm_panels"], p["s2"]["clear_threshold"]
    geom = ee.Geometry(park["geometry"])
    region = geom.buffer(o["ring_m"][1])
    ring = region.difference(geom.buffer(o["ring_m"][0]), 1)
    if others:  # neighbouring OSM solar parks are not "not panel"
        polys = [[r] for f in others for r in rings(f["geometry"])]
        ring = ring.difference(ee.Geometry.MultiPolygon(polys).buffer(o["ring_m"][0]), 1)
    pts = ee.FeatureCollection.randomPoints(geom.buffer(o["inner_buffer_m"]), o["points"], p["seed"]).map(
        lambda f: f.set("cls", 1)).merge(
        ee.FeatureCollection.randomPoints(ring, o["points"], p["seed"]).map(lambda f: f.set("cls", 0)))

    def clear_share(img):
        c = img.select("cs_cdf").gte(th).unmask(0).reduceRegion(ee.Reducer.mean(), region, 20, maxPixels=1e9)
        return img.set("clear_share", c.get("cs_cdf"))

    col = (s2.collection(region, *o["scenes"]).map(clear_share).filter(ee.Filter.gte("clear_share", o["min_clear_frac"]))
           .sort("CLOUDY_PIXEL_PERCENTAGE").limit(o["n_scenes"]))

    def one(img):
        clear = img.select("cs_cdf").gte(th)
        return s2.features(img, p).updateMask(clear).sampleRegions(pts, ["cls"], p["s2"]["scale_m"]).map(
            lambda f: f.set("scene", img.get("system:index")))

    return ee.FeatureCollection(col.map(one)).flatten()


def to_frame(fc: dict, park_id: str) -> pd.DataFrame:
    df = pd.DataFrame([f["properties"] for f in fc["features"]])
    df.insert(0, "park", park_id)
    return df


def scores(y: np.ndarray, pred: np.ndarray) -> dict:
    """Panel (1) vs not (0): precision, recall, share of not-panel points called panel."""
    tp, fp = int(((pred == 1) & (y == 1)).sum()), int(((pred == 1) & (y == 0)).sum())
    n_pos, n_neg = int((y == 1).sum()), int((y == 0).sum())
    return {"precision": tp / (tp + fp) if tp + fp else float("nan"),
            "recall": tp / n_pos if n_pos else float("nan"),
            "false_panel": fp / n_neg if n_neg else float("nan"), "n_panel": n_pos, "n": len(y)}


def park_folds(df: pd.DataFrame, p: dict):
    from sklearn.model_selection import GroupKFold

    return list(GroupKFold(n_splits=p["osm_panels"]["folds"]).split(df, df["cls"], df["park"]))


def forest(p: dict):
    """Same settings as the EE classifier (trees, seed); sklearn here because evaluation is offline."""
    from sklearn.ensemble import RandomForestClassifier

    return RandomForestClassifier(n_estimators=p["classifier"]["trees"], random_state=p["seed"], n_jobs=-1)


def read_dir(d: Path) -> pd.DataFrame:
    files = sorted(d.glob("*.csv"))
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True) if files else pd.DataFrame()


def evaluate(osm: pd.DataFrame, hand: pd.DataFrame, p: dict) -> pd.DataFrame:
    """Per hand-labelled park: OSM detector (trained on OSM parks only) vs 4-class RF trained on the other
    hand-labelled parks, both scored as panel / not panel on that park's points. Plus OSM grouped CV rows."""
    cols = s2.feature_names(p)
    panel = p["classifier"]["classes"].index("panel")
    osm, hand = s2.add_ratios(osm, p), s2.add_ratios(hand, p)
    rows = []
    for train, test in park_folds(osm, p):
        m = forest(p).fit(osm.iloc[train][cols], osm.iloc[train]["cls"])
        t = osm.iloc[test]
        rows.append({"park": f"osm fold ({t['park'].nunique()} parks)", "model": "osm",
                     **scores(t["cls"].to_numpy(), m.predict(t[cols]))})
    osm_model = forest(p).fit(osm[cols], osm["cls"])
    for site in sorted(hand["site"].unique()):
        t, rest = hand[hand["site"] == site], hand[hand["site"] != site]
        y = (t["class"] == panel).astype(int).to_numpy()
        pred4 = forest(p).fit(rest[cols], rest["class"]).predict(t[cols])
        rows.append({"park": site, "model": "rf4 (other hand parks)", **scores(y, (pred4 == panel).astype(int)),
                     "acc4": float((pred4 == t["class"]).mean())})
        rows.append({"park": site, "model": "osm", **scores(y, osm_model.predict(t[cols]))})
        both = pd.concat([osm[cols + ["cls"]], rest[cols].assign(cls=(rest["class"] == panel).astype(int))])
        rows.append({"park": site, "model": "osm + other hand parks",
                     **scores(y, forest(p).fit(both[cols], both["cls"]).predict(t[cols]))})
    return pd.DataFrame(rows)


def detector(site_id: str, osm: pd.DataFrame, p: dict, without: tuple[str, ...] = ()):
    """EE binary RF (1 = panel) on the OSM samples + every hand-labelled park except site_id and `without`
    (panel vs the rest): the "OSM + other hand parks" model of `evaluate`. Returns (classifier, hand parks)."""
    import ee

    cols = s2.feature_names(p)
    panel = p["classifier"]["classes"].index("panel")
    osm = s2.add_ratios(osm, p)
    # column names sent once, rows as number lists rounded to 1e-5 (EE's 10 MB request limit; a feature dict per row
    # repeats every key). Rebuilt into features server-side.
    keys = ee.List(cols + ["cls"])
    data = osm[cols + ["cls"]].round(5).to_numpy().tolist()
    up = ee.FeatureCollection(ee.List(data).map(lambda r: ee.Feature(None, ee.Dictionary.fromLists(keys, r))))
    hand = [x for x in classify.labelled_parks() if x != site_id and x not in without]
    own = classify.training_set(hand, p).map(lambda f: f.set("cls", ee.Number(f.get("class")).eq(panel)))
    clf = ee.Classifier.smileRandomForest(numberOfTrees=p["classifier"]["trees"], seed=p["seed"]).train(
        up.merge(own), "cls", cols)
    return clf, hand


def compare(old: dict, new: dict, reported: dict, p: dict) -> pd.DataFrame:
    """Panel area and held-out MWp interval per park, today's masks vs P16 masks; parks missing from `new` drop out
    of both, so the two calibrations use the same parks."""
    out = []
    for name, areas in (("rf4", old), ("p16", new)):
        t = pd.DataFrame([{"site_id": k, "panel_area_ha": areas.get(k), "reported_mwp": reported.get(k)} for k in new])
        cal = mwp.calibrate(t, p["mwp"]["target_rel_error"], p["mwp"]["density_quantiles"])
        keep = ["site_id", "mwp_low", "mwp_high", "within", "mid_rel_error"]
        out.append(t.merge(cal[keep] if len(cal) else pd.DataFrame(columns=keep), on="site_id", how="left")
                   .assign(mask=name))
    return pd.concat(out, ignore_index=True)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="src.osmpanels")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sel = sub.add_parser("select")
    sel.add_argument("--osm", type=Path, required=True, help="Overpass download (detectie features)")
    smp = sub.add_parser("sample")
    who = smp.add_mutually_exclusive_group(required=True)
    who.add_argument("--park", help="osm id from labels/osm_parks.geojson")
    who.add_argument("--hand", help="sites.yaml id with labels/<id>.geojson")
    sub.add_parser("evaluate")
    msk = sub.add_parser("mask")
    msk.add_argument("--site", required=True)
    msk.add_argument("--without", help="scored park whose hand labels must not train this mask (leak-free chain)")
    sub.add_parser("compare")
    tst = sub.add_parser("testset")
    tst.add_argument("--osm", type=Path, required=True)
    sub.add_parser("test").add_argument("--park", required=True)
    sub.add_parser("score")
    args = ap.parse_args(argv)
    p = with_ratios(params.load())
    path = setup_logging(f"osmpanels-{args.cmd}")
    log.info("log=%s params_hash=%s osm_panels=%s", path, params.hash_(), p["osm_panels"])

    if args.cmd == "select":
        with open(args.osm, encoding="utf-8") as f:
            feats = json.load(f)["features"]
        short = shortlist(feats, sites.load_all(), p)
        chosen = mark(pick(short, p), p)
        near = neighbours(feats, chosen, p)
        with open(PARKS, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "attribution": ATTRIBUTION, "source": args.osm.name,
                       "features": chosen + near}, f, ensure_ascii=False)
        log.info("%d OSM polygons, %d shortlisted, %d chosen (%.0f ha), %d neighbours kept out of the rings -> %s",
                 len(feats), len(short), len(chosen), sum(c["properties"]["ha"] for c in chosen), len(near), PARKS)
        return
    if args.cmd == "evaluate":
        res = evaluate(read_dir(DATA / "samples"), read_dir(DATA / "hand"), p)
        log.info("\n%s", res.to_string(index=False, float_format="%.3f"))
        return
    if args.cmd == "testset":
        with open(args.osm, encoding="utf-8") as f:
            feats = json.load(f)["features"]
        chosen = test_parks(feats, sites.load_all(), load_parks(), p)
        with open(TEST_PARKS, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "attribution": ATTRIBUTION, "source": args.osm.name,
                       "features": chosen}, f, ensure_ascii=False)
        log.info("%d OSM MWp test parks (%.0f MW tagged) -> %s", len(chosen), sum(c["properties"]["mw"] for c in chosen),
                 TEST_PARKS)
        return
    if args.cmd == "score":
        cal = ["ciorani", "ratesti", "studina", "vacaresti"]
        cal_mw = {s: mwp.calibration_mwp(sites.get(s)) for s in cal}
        tests = {f["properties"]["osm_id"]: f["properties"]["mw"] for f in load_parks(TEST_PARKS)}
        done = {k: json.loads((DATA / "test" / f"{k}.json").read_text(encoding="utf-8"))
                for k in tests if (DATA / "test" / f"{k}.json").exists()}
        log.info("test parks done: %d of %d", len(done), len(tests))
        for name, cal_area, key in (("today's 4-class masks", lambda s: panelmask.area_ha(panelmask.load(s), p), "rf4_ha"),
                                    ("P16 masks", lambda s: panelmask.area_ha(panelmask.load(s, DATA / "panelmask"), p), "p16_ha")):
            t = score({k: d[key] for k, d in done.items()}, tests, {s: cal_area(s) for s in cal}, cal_mw, p)
            if len(t) and "mid_rel_error" in t:
                log.info("%s: mean |mid error| %.0f%%, median %.0f%%, inside %d of %d\n%s", name,
                         100 * t["mid_rel_error"].abs().mean(), 100 * t["mid_rel_error"].abs().median(),
                         int(t["within"].sum()), len(t), t.to_string(index=False, float_format="%.2f"))
        return
    if args.cmd == "compare":
        new = {f.stem: panelmask.area_ha(panelmask.load(f.stem, DATA / "panelmask"), p)
               for f in sorted((DATA / "panelmask").glob("*.json"))}
        old = {k: panelmask.area_ha(panelmask.load(k), p) for k in new}
        rep = {s["id"]: mwp.calibration_mwp(s) for s in sites.load_all()}
        log.info("\n%s", compare(old, new, rep, p).to_string(index=False, float_format="%.2f"))
        return

    try:
        project = ee_client.init()
    except RuntimeError as e:
        raise SystemExit(str(e))
    if args.cmd == "test":
        park = next((f for f in load_parks(TEST_PARKS) if f["properties"]["osm_id"] == args.park), None)
        if park is None:
            raise SystemExit(f"unknown test park {args.park!r}; see {TEST_PARKS}")
        import ee

        o, raw = p["osm_panels"], params.load()  # raw: production features (no ratios) for today's 4-class RF
        aoi = ee.Geometry(park["geometry"]).buffer(o["test_buffer_m"])
        df = s2.to_frame(s2.scene_rows(aoi, *o["test_window"], p).getInfo(), p["s2"]["min_clear_frac"]).assign(sensor="S2")
        scenes = panelmask.window(df, p)
        if len(scenes) < p["panel_mask"]["min_obs"]:
            raise SystemExit(f"{args.park}: {len(scenes)} clear leaf-on scenes, need {p['panel_mask']['min_obs']}")
        site = {"id": args.park}
        clf, hand = detector(args.park, read_dir(DATA / "samples"), p)
        new = panelmask.make(site, scenes, p, clf, panel=1, aoi=aoi)
        rf4 = classify.train(classify.training_set(classify.labelled_parks(), raw), raw)
        old = panelmask.make(site, scenes, raw, rf4, aoi=aoi)
        res = {"park": args.park, "mw": park["properties"]["mw"], "p16_ha": new["panel_ha"], "rf4_ha": old["panel_ha"],
               "scenes": scenes, "hand_parks": hand, "params_hash": params.hash_()}
        out = DATA / "test" / f"{args.park}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        log.info("ee_project=%s %s (%s MW tagged): P16 %.2f ha, 4-class %.2f ha from %d scenes -> %s", project,
                 args.park, res["mw"], res["p16_ha"], res["rf4_ha"], len(scenes), out)
        return
    if args.cmd == "mask":
        site = sites.get(args.site)
        df, _ = extract.load(site["id"])
        mod = stage.decide(df, p)["modules_date"] if p["panel_mask"]["from_modules"] else None
        scenes = panelmask.window(df, p, mod and mod["from"])
        without = (args.without,) if args.without else ()
        clf, hand = detector(site["id"], read_dir(DATA / "samples"), p, without)
        res = panelmask.make(site, scenes, p, clf, panel=1)
        res.update({"site_id": site["id"], "classifier": "p16 osm + hand", "hand_parks": hand,
                    "osm_parks": sum(f["properties"]["role"] == "train" for f in load_parks()),
                    "params_hash": params.hash_()})
        out = panelmask.save(res, site["id"], DATA / "panelmask" / f"without_{args.without}" if args.without
                             else DATA / "panelmask")
        old = panelmask.load(site["id"]) or {}
        log.info("ee_project=%s %s: panel %.2f ha (today's mask %s ha) from %d scenes (EE matched %d), hand parks %s -> %s",
                 project, site["id"], res["panel_ha"], old.get("panel_ha"), len(scenes), res["n_matched"], hand, out)
        return
    if args.park:
        parks = load_parks()
        park = next((f for f in parks if f["properties"]["osm_id"] == args.park and f["properties"]["role"] == "train"), None)
        if park is None:
            raise SystemExit(f"unknown OSM park {args.park!r}; see {PARKS}")
        c = centroid(rings(park["geometry"]))
        others = [f for f in parks if f is not park
                  and km(centroid(rings(f["geometry"])), c) < p["osm_panels"]["neighbour_km"]]
        df = to_frame(sample_park(park, others, p).getInfo(), args.park)
        out = DATA / "samples" / f"{args.park}.csv"
    else:
        site = sites.get(args.hand)
        pts = classify.usable(labels.load(labels.path(args.hand)), site)
        df = to_frame(classify.sample(args.hand, pts, p).getInfo(), args.hand).drop(columns="park")
        out = DATA / "hand" / f"{args.hand}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, encoding="utf-8")
    by = df.groupby("cls" if args.park else "class").size().to_dict() if len(df) else {}
    log.info("ee_project=%s %s: %d points %s, scenes %s -> %s", project, args.park or args.hand, len(df), by,
             sorted(df["scene"].unique()) if "scene" in df else "per label", out)


if __name__ == "__main__":
    main()
