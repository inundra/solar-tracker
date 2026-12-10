"""CLI entry: python -m src.run --site <id> [--dry] [--refresh] -> outputs/<site_id>.json per CONTRACT.md (P9).

Uses the cached time series (data/timeseries/, src.extract) unless --refresh. MWp density comes from the OTHER
parks' caches (src.mwp.estimate); the output is validated against CONTRACT.schema.json before it is written.
"""
import argparse
import json
import logging
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import jsonschema
import pandas as pd

from src import ee_client, evidence, extract, mwp, panelmask, params, sites, stage, timelapse
from src.log import LOG_DIR, setup_logging

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs"
SCHEMA = ROOT / "CONTRACT.schema.json"
log = logging.getLogger(__name__)


def git_commit() -> str:
    run = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    try:
        return (run("rev-parse", "--short", "HEAD") or "unknown") + ("-dirty" if run("status", "--porcelain", ".") else "")
    except FileNotFoundError:  # git not on PATH: the output still gets written
        return "unknown"


def build_output(site: dict, df, meta: dict, res: dict, area, est: dict | None, commit: str, phash: str,
                 timelapse_path: str | None = None) -> dict:
    series, ev = evidence.build(df, res)
    if res["modules_date"] is None:  # no modules seen: report no MWp rather than one from mask noise
        est = None
    trained_on = meta.get("classifier_trained_on", [])
    held_out = site["id"] not in trained_on and (est is None or site["id"] not in est["train_parks"])
    interval = lambda e: {"from": e["from"], "to": e["to"]} if e else None
    return {
        "site_id": site["id"], "atr_id": site.get("atr_id"), "role": site["role"],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provenance": {"git_commit": commit, "params_hash": phash, "collections": meta.get("collections", []),
                       "date_range": meta.get("date_range"), "held_out": held_out,
                       "classifier_trained_on": trained_on,  # additive to CONTRACT.md: what "held_out" rests on
                       "density_mwp_per_ha": est["density"] if est else None,
                       "density_train_parks": est["train_parks"] if est else []},
        "current_stage": res["current_stage"],
        "clearing_date": interval(res["clearing_date"]), "modules_date": interval(res["modules_date"]),
        "mwp": est["mwp"] if est else None, "mwac": est["mwac"] if est else None,
        "panel_area_ha": area, "stage_series": series, "evidence": ev,
        "timelapse": timelapse_path,
    }


def calibration_table(p: dict, scored_id: str) -> pd.DataFrame:
    """Panel area (panelmask.for_mwp) and calibration MWp of every park, same rows as `python -m src.mwp`."""
    rows = []
    for s in sites.load_all():  # CALIB parks calibrate the density too
        rows.append({"site_id": s["id"], "panel_area_ha": panelmask.area_ha(panelmask.for_mwp(s["id"], scored_id, p), p),
                     "reported_mwp": mwp.calibration_mwp(s)})
    return pd.DataFrame(rows, columns=["site_id", "panel_area_ha", "reported_mwp"])


def main(argv=None, log_dir: Path = LOG_DIR, out_dir: Path = OUT_DIR) -> None:
    ap = argparse.ArgumentParser(prog="src.run")
    ap.add_argument("--site", required=True)
    ap.add_argument("--dry", action="store_true", help="init EE and report the AOI, extract no data")
    ap.add_argument("--refresh", action="store_true", help="re-extract instead of using cache")
    args = ap.parse_args(argv)
    try:
        site = sites.get(args.site)  # before logging: the id becomes part of the log file name
    except KeyError as e:
        ap.error(str(e))
    if site["role"] == "CALIB":
        ap.error(f"{site['id']} is a calibration-only park (role CALIB): no output")
    try:
        project = ee_client.init()  # before logging: a failed start leaves no empty log
    except RuntimeError as e:
        raise SystemExit(str(e))

    path = setup_logging(args.site, log_dir)
    log.info("site=%s (%s, %s) dry=%s refresh=%s log=%s",
             site["id"], site["name"], site["role"], args.dry, args.refresh, path)
    log.info("params_hash=%s", params.hash_())
    log.info("ee_project=%s", project)
    log.info("aoi_area_ha=%.1f", sites.area_ha(site))
    if args.dry:
        log.info("dry run: stopping before data extraction")
        return

    p = params.load()
    df = extract.extract(site, p["start_date"], str(date.today() + timedelta(days=1)), p, refresh=args.refresh)
    _, meta = extract.load(site["id"])
    log.info("%s: %s", site["id"], extract.summary(df))
    res = stage.decide(df, p)
    table = calibration_table(p, site["id"])
    mine = table.loc[table["site_id"] == site["id"], "panel_area_ha"].dropna()
    area = float(mine.iloc[0]) if len(mine) else None
    est = mwp.estimate(site["id"], area, table, p)
    gif = timelapse.path(site["id"])  # made by python -m src.timelapse; path relative to pipeline/
    out = build_output(site, df, meta, res, area, est, git_commit(), params.hash_(),
                       gif.relative_to(ROOT).as_posix() if gif.exists() else None)
    jsonschema.validate(out, json.loads(SCHEMA.read_text(encoding="utf-8")))

    for s in out["stage_series"]:
        log.info("stage %s from %s evidence=%s", s["stage"], s["date"], ",".join(s["evidence_ids"]))
    log.info("clearing=%s modules=%s current=%s panel_area_ha=%s mwp=%s mwac=%s held_out=%s",
             out["clearing_date"], out["modules_date"], out["current_stage"], area, out["mwp"], out["mwac"],
             out["provenance"]["held_out"])
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{site['id']}.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("wrote %s (%d stage changes, %d evidence rows)", dest, len(out["stage_series"]), len(out["evidence"]))


if __name__ == "__main__":
    main()
