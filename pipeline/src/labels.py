"""Pure: hand-drawn training points per park, labels/<site>.geojson (P5).

Each point carries its class and the S2 scene it was read from (image_id = system:index, image_date),
so the classifier (P6) samples the same scene the human looked at.
CLI: python -m src.labels   -> points per class per park vs the done-when target in params.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src import params, sites

DIR = Path(__file__).resolve().parents[1] / "labels"


def path(site_id: str) -> Path:
    return DIR / f"{site_id}.geojson"


def point(lon: float, lat: float, cls: str, image_id: str, image_date: str, p: dict) -> dict:
    if cls not in p["classifier"]["classes"]:
        raise ValueError(f"unknown class {cls!r}; valid: {p['classifier']['classes']}")
    if not image_id or not image_date:
        raise ValueError("every label point needs the source image id and date")
    return {"type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},  # ~0.1 m
            "properties": {"class": cls, "image_id": image_id, "image_date": image_date}}


def load(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)["features"]


def save(features: list[dict], p: Path) -> None:
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": features}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def inside(lon: float, lat: float, rings: list) -> bool:
    """Even-odd ray casting on the outer ring of sites.yaml geometry ([lon, lat] pairs)."""
    ring, hit = rings[0], False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def check(site: dict, features: list[dict], p: dict) -> dict:
    """Counts per class (points inside the AOI only) and how many each class still needs.
    Panel is required only in built parks (labels.panel_sites); other not where the outline has none
    (labels.no_other_sites)."""
    counts = {c: 0 for c in p["classifier"]["classes"]}
    outside = 0
    for f in features:
        cls = f["properties"]["class"]
        if cls not in counts:
            raise ValueError(f"unknown class {cls!r} in {site['id']} labels; valid: {list(counts)}")
        if inside(*f["geometry"]["coordinates"], site["geometry"]):
            counts[cls] += 1
        else:
            outside += 1
    need = p["labels"]["min_per_class"]
    lp = p["labels"]
    required = [c for c in counts if (c != "panel" or site["id"] in lp["panel_sites"])
                and (c != "other" or site["id"] not in lp.get("no_other_sites", []))]
    return {"counts": counts, "outside": outside,
            "missing": {c: need - counts[c] for c in required if counts[c] < need}}


def clearest_scenes(ts: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    """The clearest S2 observation of each month in a cached time series (data/timeseries/<site>.csv),
    newest first, n months: gives a spread of seasons to label on."""
    s2 = ts[(ts["sensor"] == "S2") & ts["obs"].astype(str).str.lower().eq("true")]
    s2 = s2.assign(month=s2["date"].str[:7]).sort_values(["clear_frac", "date"], ascending=False)
    top = s2.drop_duplicates("month").sort_values("date", ascending=False).head(n)
    return top[["date", "system_index", "clear_frac"]].reset_index(drop=True)


def main() -> None:
    p = params.load()
    for s in sites.load():
        r = check(s, load(path(s["id"])), p)
        status = "ok" if not r["missing"] else f"missing {r['missing']}"
        print(f"{s['id']:12s} {r['counts']}  outside AOI: {r['outside']}  {status}")


if __name__ == "__main__":
    main()
