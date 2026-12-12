"""Leave-one-park-out self-check (P11, /check-run): pipeline outputs vs the validation team's ground truth.

Lives outside src/, labels/, config/ on purpose: this is the ONLY pipeline code allowed to read ground truth,
read-only, and nothing it reads flows back into the pipeline. Every fitted part is already leave-one-park-out
(classify.for_site, mwp.estimate); this script only checks provenance.held_out and scores.
Ground truth format: ../validare/schema_csv.md (parcuri.csv, stadii_lunare.csv); park link: checks/parc_ids.yaml.
CLI: python -m checks.check_run [--run]   (--run first writes outputs/<site>.json for every park via src.run)
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from src import extract, params, run, sites
from src.log import setup_logging
from src.stage import BUILDING, BUILT, NOT, UNSURE

ROOT = Path(__file__).resolve().parents[1]
GT_DIR = ROOT.parent / "validare"
OUT_DIR = ROOT / "data" / "check_runs"
GT_STAGE = {"teren_gol": NOT, "santier": BUILDING, "panouri": BUILDING, "gata": BUILT, "nesigur": UNSURE}
PARC_IDS = Path(__file__).with_name("parc_ids.yaml")
log = logging.getLogger(__name__)


def stage_at(series: list[dict], day: pd.Timestamp) -> str | None:
    """Stage on `day` from a change-only stage_series; None before the first entry."""
    past = [s for s in series if pd.Timestamp(s["date"]) <= day]
    return past[-1]["stage"] if past else None


def gt_day(r) -> pd.Timestamp:
    """The day GT judged a month: its image date, else month end."""
    return pd.Timestamp(r["data_imagine"]) if pd.notna(r["data_imagine"]) else pd.Period(r["luna"], "M").end_time.normalize()


def gt_first(gt: pd.DataFrame, stadii: set[str]) -> pd.Timestamp | None:
    """Date of the first GT month in `stadii`: its image date, else mid-month. None when GT never reaches it, or
    when the first decided GT month is already in `stadii` (event before GT starts: date unknown, censored)."""
    known = gt[gt["stadiu"] != "nesigur"].sort_values("luna")
    hit = known[known["stadiu"].isin(stadii)]
    if hit.empty or known["stadiu"].iloc[0] in stadii:
        return None
    r = hit.iloc[0]
    return pd.Timestamp(r["data_imagine"]) if pd.notna(r["data_imagine"]) else pd.Timestamp(f"{r['luna']}-15")


def score(out: dict, gt: pd.DataFrame, reported_mwp: float | None, max_rel_err: float) -> dict:
    known = gt[gt["stadiu"] != "nesigur"]
    pred = [stage_at(out["stage_series"], gt_day(r)) for _, r in known.iterrows()]
    right = [p == GT_STAGE[s] for p, s in zip(pred, known["stadiu"])]

    def err(event, stadii):
        g = gt_first(gt, stadii)
        return (pd.Timestamp(event["to"]) - g).days if event and g is not None else None

    mwp = out.get("mwp")
    rel = ((mwp["low"] + mwp["high"]) / 2 - reported_mwp) / reported_mwp if mwp and reported_mwp else None
    return {"months": len(known), "stage_acc": sum(right) / len(right) if right else None,
            "clearing_err_days": err(out["clearing_date"], {"santier", "panouri", "gata"}),
            "modules_err_days": err(out["modules_date"], {"panouri", "gata"}),
            "mwp": mwp, "reported_mwp": reported_mwp, "mwp_rel_err": rel,
            "within_8pct": None if rel is None else abs(rel) <= max_rel_err}


def flags(rows: list[dict], max_rel_err: float, max_date_err: int) -> list[str]:
    f = []
    for r in rows:
        p = r["park"]
        if r.get("held_out") is False:
            f.append(f"{p}: not held out (a fitted part saw this park): metrics invalid")
        if r.get("mwp_rel_err") is not None and abs(r["mwp_rel_err"]) > max_rel_err:
            f.append(f"{p}: MWp rel err {r['mwp_rel_err']:.0%} > ±{max_rel_err:.0%}")
        for k, name in (("clearing_err_days", "clearing"), ("modules_err_days", "modules")):
            if r.get(k) is not None and abs(r[k]) > max_date_err:
                f.append(f"{p}: {name} date off by {r[k]} days")
        if r.get("stage_acc") == 1.0 and r.get("months", 0) >= 6:
            f.append(f"{p}: stage accuracy 100% over {r['months']} months: suspiciously perfect, run tests/test_no_leakage.py")
    return f


def read_gt(gt_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ground truth CSVs, read-only; empty frames when the validation team hasn't delivered them yet."""
    def csv(name, cols):
        p = gt_dir / name
        return pd.read_csv(p, encoding="utf-8", dtype=str) if p.exists() else pd.DataFrame(columns=cols)
    return (csv("parcuri.csv", ["parc_id", "mwp"]),
            csv("stadii_lunare.csv", ["parc_id", "luna", "stadiu", "data_imagine"]))


def fmt(v, spec=""):
    return "–" if v is None or (isinstance(v, float) and pd.isna(v)) else format(v, spec)


def table(rows: list[dict]) -> str:
    head = ("| park | role | stage acc | clearing err (days) | modules err (days) | MWp est [low, high] | MWp reported "
            "| rel err | within ±8% | panel IoU | # clear obs | current stage | GT now | GT |")
    lines = [head, "|" + "---|" * 14]
    for r in rows:
        m = r.get("mwp")
        lines.append(f"| {r['park']} | {r['role']} | {fmt(r.get('stage_acc'), '.0%')} | {fmt(r.get('clearing_err_days'))} "
                     f"| {fmt(r.get('modules_err_days'))} | {f'[{m['low']:.1f}, {m['high']:.1f}]' if m else '–'} "
                     f"| {fmt(r.get('reported_mwp'), '.2f')} | {fmt(r.get('mwp_rel_err'), '+.1%')} | {fmt(r.get('within_8pct'))} "
                     f"| n/a | {r['clear_obs']} | {r['current_stage']} | {r.get('gt_now', '–')} | {r['gt']} |")
    mean = lambda k: pd.Series([r.get(k) for r in rows], dtype=float).abs().mean()
    lines += ["", f"Means: stage acc {fmt(mean('stage_acc'), '.0%')}, |clearing err| {fmt(mean('clearing_err_days'), '.0f')} d, "
                  f"|modules err| {fmt(mean('modules_err_days'), '.0f')} d, |MWp rel err| {fmt(mean('mwp_rel_err'), '.1%')}. "
                  f"Parks ending nesigur: {sum(r['current_stage'] == UNSURE for r in rows)}/{len(rows)}. "
                  f"Current stage = GT now (parcuri.csv stadiu_curent): {sum(r.get('gt_now') == r['current_stage'] for r in rows)}/{sum('gt_now' in r for r in rows)}.",
              "Panel IoU: n/a (the pipeline outputs panel fractions, not a panel polygon)."]
    return "\n".join(lines)


def main(argv=None, gt_dir: Path = GT_DIR, out_dir: Path = OUT_DIR) -> str:
    ap = argparse.ArgumentParser(prog="checks.check_run")
    ap.add_argument("--run", action="store_true", help="first run src.run for every park (needs EE)")
    args = ap.parse_args(argv)
    p = params.load()
    rel_max, date_max = p["mwp"]["target_rel_error"], p["check"]["max_date_err_days"]
    if args.run:
        for s in sites.load():
            try:
                run.main(["--site", s["id"]])
            except SystemExit as e:  # one park failing (EE, missing orbit) must not stop the others
                log.error("%s: src.run failed: %s", s["id"], e)
    setup_logging("check_run")
    ids = yaml.safe_load(PARC_IDS.read_text(encoding="utf-8")) or {}
    parks, months = read_gt(gt_dir)
    rows = []
    for s in sites.load():
        r = {"park": s["id"], "role": s["role"], "current_stage": "–", "clear_obs": "–", "gt": "no GT"}
        out_path = run.OUT_DIR / f"{s['id']}.json"
        if not out_path.exists():
            rows.append({**r, "current_stage": "no output"})
            continue
        out = json.loads(out_path.read_text(encoding="utf-8"))
        df, _ = extract.load(s["id"])
        r.update(current_stage=out["current_stage"], held_out=out["provenance"]["held_out"],
                 clear_obs=int(df.loc[df["sensor"].eq("S2") & df["obs"], "date"].dt.normalize().nunique()))  # one per day, as stage.py
        pid = ids.get(s["id"])
        gt = months[months["parc_id"] == pid] if pid else months.iloc[0:0]
        gt_mwp = parks.loc[parks["parc_id"] == pid, "mwp"].dropna() if pid else pd.Series(dtype=str)
        reported = float(gt_mwp.iloc[0]) if len(gt_mwp) else s.get("reported_mwp")
        now = parks.loc[parks["parc_id"] == pid, "stadiu_curent"].dropna() if pid and "stadiu_curent" in parks else pd.Series(dtype=str)
        if len(now) and now.iloc[0] in GT_STAGE:
            r["gt_now"] = GT_STAGE[now.iloc[0]]
        r["gt"] = (f"{len(gt)} months" if len(gt) else "no GT months") + ("" if pid else ", no parc_id")
        rows.append({**r, **score(out, gt, reported, rel_max)})
    flagged = flags(rows, rel_max, date_max)
    report = table(rows) + "\n\nFlags:\n" + ("\n".join(f"- {f}" for f in flagged) if flagged else "- none")
    log.info("check-run:\n%s", report)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{date.today():%Y-%m-%d}_{run.git_commit()}.md"
    dest.write_text(f"# Check-run {date.today():%Y-%m-%d} ({run.git_commit()})\n\n{report}\n", encoding="utf-8")
    log.info("saved %s", dest)
    return report


if __name__ == "__main__":
    main()
