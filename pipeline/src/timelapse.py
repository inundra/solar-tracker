"""Time-lapse GIF per park: one frame per month = median true colour of that month's clear S2 observations (P10).

Frames use exactly the scenes the stage logic counts as observations (cache `obs`, P4); months without one are
skipped, not shown blank. One getVideoThumbURL per park. Display only: nothing here changes reported results.
CLI: python -m src.timelapse --site tismana_1 | --all   -> data/timelapse/<site>.gif
"""
from __future__ import annotations

import argparse
import logging
import urllib.request
from pathlib import Path

import pandas as pd

from src import ee_client, extract, params, s2, sites
from src.log import setup_logging

OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "timelapse"
log = logging.getLogger(__name__)


def monthly_ids(df: pd.DataFrame) -> dict[str, list[str]]:
    """{'YYYY-MM': [system_index, ...]} of clear S2 observations, months in order."""
    o = df[(df["sensor"] == "S2") & df["obs"].astype(bool)].sort_values(["date", "system_index"])
    return {m: list(g["system_index"]) for m, g in o.groupby(o["date"].dt.strftime("%Y-%m"), sort=True)}


def video_url(site: dict, months: dict[str, list[str]], p: dict) -> str:
    """shortcut: frames carry no date label (EE has no text drawing); the month list is logged instead. Add
    labels client-side (Pillow) if the demo needs them."""
    import ee

    t = p["timelapse"]
    aoi = sites.aoi(site)
    outline = ee.Image().paint(aoi, 0, 2).visualize(palette=["ffff00"])
    col = ee.ImageCollection(s2.S2).filterBounds(aoi)
    frames = [col.filter(ee.Filter.inList("system:index", ids)).median()
              .visualize(bands=["B4", "B3", "B2"], min=0, max=t["vis_max"]).blend(outline) for ids in months.values()]
    return ee.ImageCollection.fromImages(frames).getVideoThumbURL({
        "region": aoi.buffer(t["buffer_m"]).bounds(), "dimensions": t["dimensions"],
        "framesPerSecond": t["fps"], "crs": "EPSG:3857"})


def path(site_id: str, out_dir: Path = OUT_DIR) -> Path:
    return out_dir / f"{site_id}.gif"


def make(site: dict, p: dict, out_dir: Path = OUT_DIR) -> Path:
    df, _ = extract.load(site["id"])
    months = monthly_ids(df)
    if not months:
        raise ValueError(f"{site['id']}: no clear S2 observation in the cache, no time-lapse")
    first, last = next(iter(months)), list(months)[-1]
    log.info("%s: %d frames, %s -> %s; months skipped (no clear obs): %d", site["id"], len(months), first, last,
             len(pd.period_range(first, last, freq="M")) - len(months))
    log.debug("%s frame months: %s", site["id"], ", ".join(months))
    url = video_url(site, months, p)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = path(site["id"], out_dir)
    tmp = dest.with_suffix(".gif.tmp")  # a half download never shows up as <site>.gif in run.py
    with urllib.request.urlopen(url, timeout=600) as r:
        tmp.write_bytes(r.read())
    tmp.replace(dest)
    log.info("%s: wrote %s (%.1f MB)", site["id"], dest, dest.stat().st_size / 1e6)
    return dest


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="src.timelapse")
    who = ap.add_mutually_exclusive_group(required=True)
    who.add_argument("--site")
    who.add_argument("--all", action="store_true")
    args = ap.parse_args(argv)
    p = params.load()
    try:
        todo = sites.load() if args.all else [sites.get(args.site)]
        project = ee_client.init()
    except (KeyError, RuntimeError) as e:
        raise SystemExit(str(e))
    logpath = setup_logging("timelapse")
    log.info("log=%s params_hash=%s ee_project=%s collection=%s timelapse=%s",
             logpath, params.hash_(), project, s2.S2, p["timelapse"])
    failed = []
    for site in todo:
        try:
            make(site, p)
        except Exception as e:  # one park failing (no cache, EE error, timeout) must not stop --all
            log.error("%s: no time-lapse: %s", site["id"], e)
            failed.append(site["id"])
    if failed:
        raise SystemExit(f"time-lapse failed for {failed}")


if __name__ == "__main__":
    main()
