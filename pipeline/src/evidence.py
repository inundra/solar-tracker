"""Pure: stage.decide() result + time series -> contract `stage_series` and `evidence` (P9).

stage_series holds one entry per stage CHANGE (stages are a step function, so this is lossless). Each change cites
every scene on its date (the S2 scene, cloudy or not, and/or the S1 pass that made the date) plus, for a known
stage, the clear S2 observation(s) behind it. Clearing / modules events cite their confirming images.
"""
from __future__ import annotations

import pandas as pd

from src import s1, s2

S2_VALUES = s2.FRAC + ["ndvi", "ndbi", "bsi"]
S1_VALUES = ["vv_lr", "vh_lr", "vv_db", "vh_db", "cover_frac"]


def _num(v):
    return None if pd.isna(v) else float(v)


def row(eid: str, claim: str, r: pd.Series) -> dict:
    opt = r["sensor"] == "S2"
    vals = {k: float(r[k]) for k in (S2_VALUES if opt else S1_VALUES) if k in r and pd.notna(r[k])}
    return {"id": eid, "claim": claim, "image_date": r["date"].strftime("%Y-%m-%d"),
            "product": s2.S2 if opt else s1.S1, "image_id": str(r["system_index"]),
            "tile": str(r["tile"]) if opt and pd.notna(r["tile"]) else None,
            "clear_frac": _num(r["clear_frac"]) if opt else None, "values": vals}


def build(df: pd.DataFrame, res: dict) -> tuple[list[dict], list[dict]]:
    s2_by_id = {r["system_index"]: r for _, r in df[df["sensor"] == "S2"].iterrows()}
    ev, seen = [], {}

    def cite(claim: str, r: pd.Series) -> str:
        key = (claim, r["sensor"], r["system_index"])
        if key not in seen:
            seen[key] = f"e{len(ev) + 1}"
            ev.append(row(seen[key], claim, r))
        return seen[key]

    for claim in ("clearing", "modules"):
        e = res[f"{claim}_date"]
        for i in (e["image_ids"] if e else []):
            cite(claim, s2_by_id[i])

    series, prev = [], None
    for _, s in res["series"].iterrows():
        if s["stage"] == prev:
            continue
        prev = s["stage"]
        ids = [cite("stage", r) for _, r in df[df["date"] == s["date"]].iterrows()]
        if s["stage"] != "nesigur" and s["image_id"]:
            ids += [cite("stage", s2_by_id[i]) for i in s["image_id"].split("|")]
        series.append({"date": s["date"].strftime("%Y-%m-%d"), "stage": s["stage"], "evidence_ids": list(dict.fromkeys(ids))})
    return series, ev
